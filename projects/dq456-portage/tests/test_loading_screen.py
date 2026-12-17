"""The loading screen of the startup (window/loading_screen.py): the slime's pictures read from its animation file, its colors, its dots, its text in every language, the steps run in
a thread.

    python3 tests/test_loading_screen.py"""
import os, struct, sys, types, unittest
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..'))
from dq456_pc import language as LG
try:
    import pyglet
    pyglet.options['shadow_window'] = False
    from dq456_pc.window import loading_screen as LS
    ERROR = None
except Exception as ex:                       # (no pyglet here)
    LS = None; ERROR = ex


def animation(cells, frames):
    """A monster's animation file holding one animation: `cells` [(kind, x0, y0, x1, y1, middle x, middle y)], `frames` [[(cell, x, y, order)]]."""
    table = 0x28 + 16 * len(cells); at = table + 8 * len(frames); rows, body = b'', b''
    for parts in frames:
        f = b'FRAM' + struct.pack('<3I', 0, len(parts), 0) + b''.join(struct.pack('<4B5h2B', c, 0, 0, 0, x, y, 4096, 4096, 0, 31, o) for c, x, y, o in parts)
        rows += struct.pack('<2I', at + len(body), len(f)); body += f
    block = b'DSSA'.ljust(16, b'\0') + struct.pack('<4I', len(cells), len(frames), 0, 0) + b''.join(struct.pack('<8H', k, 0, y0, x0, y1, x1, my, mx) for k, x0, y0, x1, y1, mx, my in cells) + bytes(8) + rows + body
    return b'MonsterAnimation' + struct.pack('<4I', 1, 0x40, 0x10, 0) + struct.pack('<2I', 0, len(block)).ljust(0x20, b'\0') + block


@unittest.skipIf(LS is None, 'pyglet not importable here: %r' % (ERROR,))
class Screen(unittest.TestCase):
    def test_rest_animation(self):
        sheet = np.zeros((8, 8, 4), np.uint8); sheet[0:2, 0:2] = (1, 1, 1, 255); sheet[0, 4] = (2, 2, 2, 255)          # (a body of 2 x 2, an eye of 1 x 1 in a piece of 2 x 2)
        a, b = LS.rest_frames(animation([(1, 0, 0, 0, 0, 0, 0), (0, 0, 0, 2, 2, 1, 1), (0, 4, 0, 6, 2, 0, 0)], [[(2, 0, 0, 9), (1, 1, 1, 1), (0, 5, 5, 0)], [(1, 2, 1, 1)]]), sheet)
        self.assertEqual(a.shape, (2, 3, 4)); self.assertEqual(a.shape, b.shape)
        self.assertEqual(a[..., 0].tolist(), [[2, 1, 0], [1, 1, 0]]); self.assertEqual(b[..., 0].tolist(), [[0, 1, 1], [0, 1, 1]]); self.assertEqual(b[0, 0, 3], 0)

    def test_colors(self):
        sheet = np.array([[(0x68, 0x38, 0xa8, 255), (0xf8, 0xf8, 0xf8, 255)]], np.uint8)
        self.assertEqual(LS.recolor(sheet, 'slime').tolist(), sheet.tolist())
        self.assertEqual(LS.recolor(sheet, 'she').tolist(), [[[0xb8, 0x48, 0x18, 255], [0xf8, 0xf8, 0xf8, 255]]]); self.assertEqual(LS.recolor(sheet, 'metal')[0, 0].tolist(), [0x50, 0x50, 0x40, 255])
        self.assertTrue(all(len(c) == len(LS.COLORS['slime']) for c in LS.COLORS.values())); self.assertEqual(LS.CHANCES, {'slime': 4, 'she': 3, 'metal': 1})

    def test_menu_frames_made_faster(self):          # (hud_mobile._frame: the Esc menu's windows, made ahead behind the loading screen)
        from dq456_pc.menus import hud_mobile as HM
        for w, h, k in ((300, 200, 1.2), (30, 220, 1.0), (12, 9, 2.4)):
            a = HM._frame(w, h, k, 0.3, (0, 0, 0), 0.68); d = HM._distance(w, h, 9.0 * k); n = len(HM.DQ_EDGES); ring = np.clip(np.floor(d / max(1.0, 1.25 * k)), 0, n)
            self.assertEqual(a.shape, (h, w, 4))
            for i, c in enumerate(HM.DQ_EDGES): self.assertTrue((a[ring == i, :3] == c).all())
            self.assertTrue((a[ring == n] == (27, 27, 27, int(255 * (0.68 + 0.32 * 0.3)))).all())

    def test_dots(self):
        self.assertEqual([LS.dots(LS.DOT_TIME * (k + 0.5)) for k in range(9)], [0, 1, 2, 3, 0, 1, 2, 3, 0])

    def test_text_in_every_language(self):
        for lg in LG.LANGUAGES:
            t = LG.catalog(lg).get(LS.LOADING_TEXT); self.assertTrue(t, lg); self.assertNotIn('%', t, lg); self.assertFalse(t.endswith(('.', '\u2026')), lg)

    def test_steps_in_a_thread(self):
        j = types.SimpleNamespace(_closed=False, shown=0)
        def show(): j.shown += 1
        j.show_loading = show
        import time
        wait = LS.LoadingScreenMixin.in_background(j, lambda: time.sleep(0.1) or 42); self.assertEqual(wait(), 42); self.assertGreater(j.shown, 1)
        with self.assertRaises(ZeroDivisionError): LS.LoadingScreenMixin.in_background(j, lambda: 1 / 0)()
        j._closed = True
        with self.assertRaises(SystemExit): LS.LoadingScreenMixin.in_background(j, lambda: time.sleep(0.2))()


class Order(unittest.TestCase):
    """Everything loads behind the loading screen, before the entry logos: no black loading screen after them (read as text: no window here)."""
    def setUp(self):
        import ast
        src = open(os.path.join(HERE, '..', 'dq456_pc', 'window', 'game.py'), encoding='utf-8').read(); tree = ast.parse(src)
        game = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == 'Game')
        self.f = {n.name: ast.get_source_segment(src, n) for n in game.body if isinstance(n, ast.FunctionDef)}

    def test_logos_after_the_loads(self):
        init = self.f['__init__']; at = [init.index(x) for x in ('self._start_engine(', 'self._init_ui()', 'self._preload_first_scene()', 'self.loading = False', 'self._play_logos()')]
        self.assertEqual(at, sorted(at))

    def test_engine_loading_plays_no_logo(self):
        self.assertNotIn('draw_all', self.f['_start_engine']); self.assertIn('draw_all', self.f['_play_logos'])

    def test_first_scene_preloaded(self):
        pre = self.f['_preload_first_scene']; self.assertIn('self._load_map(TITLE_MAP)', pre); self.assertIn('self._warm_up_gl()', pre)


if __name__ == '__main__':
    unittest.main(verbosity=1)
