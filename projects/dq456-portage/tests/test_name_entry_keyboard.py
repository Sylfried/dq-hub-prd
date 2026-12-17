"""The game's own name entry keyboard (name_entry.GameKeyboard, layout from tools/ui_il2cpp/input_name.py), on a made-up layout of the same shape:

1. the letters in 6 columns and 6 lines of 66 units in the frames' letter area (the game's viewport), each label on its cell; the scroll track's quads left out of the frames;
2. the page: the upper frame of the page (its number + page), the page's tab flat (its button not drawn, its name drawn), Maj. held, OK grayed without a name, OK and back
   not in the panel, the Japanese marks' buttons hidden, the name line as the game writes it ("A<tab>b<tab>_...");
3. the arrows: the other page's tab above the letters, Maj. / Suppr. under them, then OK and back (not in the panel);
4. the labels of the files played: those the layout was read with (Shift, Delete, Enter; or a patch's) replaced by the literals of the base.apk played.

    python3 tests/test_name_entry_keyboard.py"""
import os, shutil, struct, sys, tempfile, types, unittest, zipfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
try:
    from dq456_pc.menus import name_entry as SN, ui_menu as UI
except Exception as ex:          # (pyglet needs a display library)
    SN = None; WHY = str(ex)


def quad(x0, z0, x1, z1):
    return [[x0, z0], [x1, z0], [x1, z1], [x0, z1]]


def border(*rects):
    vtx, tri = [], []
    for r in rects:
        k = len(vtx); vtx += quad(*r); tri += [k, k + 1, k + 2, k, k + 2, k + 3]
    return dict(vtx=vtx, uv=[[0.0, 0.0]] * len(vtx), tri=tri)


TRACK, PANEL, NAME_BOX = (386.2, 196.0, 398.2, 566.0), (30.0, 196.0, 428.0, 566.0), (396.0, 684.0, 408.0, 696.0)


def layout():
    """Frames 1 (upper, frameData 5 + page), 2 and 3; 32 cells and their labels; tabs 1-2, functions 3-6, OK 7, back 8; the name line; the knob."""
    nodes = []; roles = {}
    def node(i, par=None, pos=(0.0, 0.0, 0.0), mesh=None, text=None, button=None, sheet=1):
        n = dict(id=i, par=par, pos=list(pos), scale=[1, 1, 1], act=True, mats=[dict(sheet=sheet, part=7 if sheet == 1 else 4, color=None)])
        if mesh: n['mesh'] = dict(vtx=mesh, uv=[[0.0, 0.0]] * len(mesh), sub={'0': [0, 1, 2, 0, 2, 3]})
        if text is not None: n['text'] = dict(text=text, characterSize=10.0, anchor=4, alignment=1, lineSpacing=1.0, tabSize=6.0); n['mats'] = [dict(sheet='font')]
        if button is not None: n['parts'] = dict(nowParts=7, buttonId=button, gamepad=0)
        nodes.append(n); return i
    for i in (1, 2, 3): node(i, pos=(-225.0, 0.0, -402.0), sheet=0, button=0); roles[str(i)] = dict(role='frame')
    for k in range(32):
        node(100 + k, pos=(-162.0 + 69 * (k % 5), 0.0, -38.5 - 82 * (k // 5)), mesh=quad(-31, -31, 31, 31), button=k); roles[str(100 + k)] = dict(role='cell', no=k)
        node(200 + k, par=100 + k, pos=(-162.0 + 69 * (k % 5), 4.0, -18.0 - 82 * (k // 5)), text=''); roles[str(200 + k)] = dict(role='label', of=100 + k)
    for no, (x, z) in {1: (-101.5, 214.0), 2: (103.0, 214.0), 3: (-165.0, -277.0), 4: (-75.0, -277.0), 5: (15.0, -277.0), 6: (150.0, -277.0), 7: (96.0, -366.0), 8: (187.5, -366.0)}.items():
        node(300 + no, pos=(x, 8.0, z), mesh=quad(-34, -34, 34, 34), button=no); roles[str(300 + no)] = dict(role='tab' if no < 3 else 'ok' if no == 7 else 'back' if no == 8 else 'function', no=no)
        if no != 8: node(400 + no, par=300 + no, pos=(x, 12.0, z + 20), text=''); roles[str(400 + no)] = dict(role='label', of=300 + no)
    node(500, pos=(-3.0, 4.0, 327.0), text=''); roles['500'] = dict(role='name')
    node(600, pos=(177.5, 0.0, 10.0), mesh=quad(-18, 0, 18, 112), button=0); roles['600'] = dict(role='knob')
    data = dict(type=dict(name='InputName', nodes=nodes, parts=[], params=[], codes=[]), roles=roles, frames=[[1, 5], [2, 0], [3, 0]], upper=1, viewport=[-221.5, 178.5],
                letters=''.join(SN.ALPHABET), accents=''.join(SN.ACCENTS), labels=['Alphabet', 'à À', 'Maj.', None, None, 'Suppr.', 'OK'], max=8)
    borders = [border(PANEL, TRACK)] * 5 + [border(PANEL, TRACK, NAME_BOX), border(PANEL, NAME_BOX)]
    return types.SimpleNamespace(borders=borders, types={}), data


def entry(text='', mode=0, panel=False):
    ml, data = layout()
    e = SN.NameEntry.__new__(SN.NameEntry); e.J = types.SimpleNamespace(); e.text = text; e.max = 8; e.mode = mode; e.do_update = 0; e.cur = 0; e.mouse = None
    e.on_ok = (lambda: None) if panel else None; e._game_kb = SN.GameKeyboard(ml, data)
    return e, e._game_kb


@unittest.skipIf(SN is None, 'pyglet needed')
class Layout(unittest.TestCase):
    def test_six_columns_in_the_viewport(self):
        e, kb = entry(); N = kb.win.N
        for k in (0, 5, 6, 31):
            r, c = divmod(k, 6)
            self.assertEqual((N[100 + k]['pos'][0], N[100 + k]['pos'][2]), (4.0 + (c - 2.5) * 66, -21.5 + (2.5 - r) * 66), k)
            self.assertEqual((N[200 + k]['pos'][0] - N[100 + k]['pos'][0], N[200 + k]['pos'][2] - N[100 + k]['pos'][2]), (0.0, 20.5), k)          # (the label on its cell)
        self.assertFalse(N[600]['act'])                                                                                                       # (no scroll knob)
        tops = [N[100 + k]['pos'][2] + 31 for k in range(6)]; bottoms = [N[100 + k]['pos'][2] - 31 for k in range(30, 32)]
        self.assertLessEqual(max(tops), 178.5); self.assertGreaterEqual(min(bottoms), -221.5)                                                 # (every line inside the game's viewport)

    def test_track_left_out_of_the_frames(self):
        e, kb = entry(); kb.update(e, False); N = kb.win.N
        for i in (1, 2, 3):
            xs = sorted({round(N[i]['vtx'][j][0], 1) for j in N[i]['sub']['0']})
            self.assertNotIn(386.2, xs, i); self.assertIn(30.0, xs, i)
        self.assertIn(396.0, {round(N[1]['vtx'][j][0], 1) for j in N[1]['sub']['0']})                                                        # (the name box's border, higher than the track: kept)


@unittest.skipIf(SN is None, 'pyglet needed')
class Page(unittest.TestCase):
    def test_states(self):
        e, kb = entry(); kb.update(e, False); N = kb.win.N
        self.assertEqual(len(N[1]['vtx']), 12)                                                                                                # (upper frame of page 0: frameData 5 + 0)
        self.assertEqual((N[301]['state'], N[302]['state']), (UI.STATE_INVISIBLE, 0)); self.assertEqual(N[401]['text']['text'], 'Alphabet')
        self.assertEqual((N[307]['state'], N[407]['tcol']), (UI.STATE_GRAYED, UI.TEXT_GRAY))                                                 # (no name: OK grayed)
        self.assertFalse(N[304]['act']); self.assertFalse(N[305]['act']); self.assertTrue(N[303]['act'] and N[306]['act'])
        self.assertEqual(N[500]['text']['text'], '      '.join('_' * 8))
        self.assertEqual([N[200 + k]['text']['text'] for k in (0, 25, 26, 31)], ['a', 'z', '', '?']); self.assertTrue(N[100 + 26]['act'])     # (the space: an empty cell)
        e.mode = 1; e.do_update = 1; e.text = 'Ab'; kb.update(e, True)
        self.assertEqual(len(N[1]['vtx']), 8)                                                                                                 # (page 1: frameData 6, with the name box)
        self.assertEqual((N[301]['state'], N[302]['state'], N[303]['state']), (0, UI.STATE_INVISIBLE, UI.STATE_PRESSED))
        self.assertFalse(N[307]['act']); self.assertFalse(N[308]['act'])                                                                       # (the panel: its own button starts the adventure, its own back)
        self.assertEqual(N[200]['text']['text'], 'À'); self.assertFalse(N[100 + 23]['act'])                                                   # (23 accented letters)
        self.assertEqual(N[500]['text']['text'], '      '.join(['A', 'b'] + ['_'] * 6))

    def test_numbers(self):
        e, kb = entry()
        for idx in list(range(32)) + [SN.I_ALPHA, SN.I_ACC, SN.I_SHIFT, SN.I_DELETE, SN.I_OK, SN.I_BACK]: self.assertEqual(kb.index_of(kb.node_of(idx)), idx)
        self.assertIsNone(kb.index_of(304))


@unittest.skipIf(SN is None, 'pyglet needed')
class Arrows(unittest.TestCase):
    def moves(self, e, start, *steps):
        e.cur = start; out = []
        for d in steps: e.move_by(*d); out.append(e.cur)
        return out

    def test_around_the_letters(self):
        e, kb = entry(); L, R, U, D = (-1, 0), (1, 0), (0, 1), (0, -1)
        self.assertEqual(self.moves(e, 0, U, D), [SN.I_ACC, 4])                     # (above: the other page's tab; under it, its column)
        self.assertEqual(self.moves(e, 30, R, R, L), [31, 30, 31])                    # (the last line: "!" and "?" only)
        self.assertEqual(self.moves(e, 25, D), [31])                                  # ("z", under it "?")
        self.assertEqual(self.moves(e, 29, D, R, D, R, U), [SN.I_DELETE, SN.I_SHIFT, SN.I_OK, SN.I_BACK, SN.I_DELETE])
        self.assertEqual(self.moves(e, SN.I_SHIFT, U), [31])                          # (up: the last line's letter above Maj.'s side)
        e, kb = entry(mode=1)
        self.assertEqual(self.moves(e, 2, U), [SN.I_ALPHA])
        e, kb = entry(panel=True)
        self.assertEqual(self.moves(e, SN.I_DELETE, D), [SN.I_DELETE])                # (the panel: nothing under Maj. and Suppr.)


def base_apk(folder, texts):
    """A base.apk whose global-metadata.dat holds these string literals."""
    blob = b''.join(t.encode('utf-8') for t in texts); entries, at = b'', 0
    for t in texts: entries += struct.pack('<Ii', len(t.encode('utf-8')), at); at += len(t.encode('utf-8'))
    meta = struct.pack('<Ii4i', 0xFAB11BAF, 31, 24, len(entries), 24 + len(entries), len(blob)) + entries + blob
    os.makedirs(folder, exist_ok=True)
    with zipfile.ZipFile(os.path.join(folder, 'base.apk'), 'w') as z: z.writestr(SN.METADATA, meta)


@unittest.skipIf(SN is None, 'pyglet needed')
class Labels(unittest.TestCase):
    def test_labels_of_the_files_played(self):
        t = tempfile.mkdtemp(prefix='kb_lit_'); self.addCleanup(shutil.rmtree, t, True)
        base_apk(os.path.join(t, 'orig'), ['Alphabet', 'Shift', 'Delete', 'Enter', 'Shift X']); base_apk(os.path.join(t, 'fr'), ['Alphabet', 'Maj.', 'Suppr.', 'OK', 'Shift X'])
        self.assertEqual(SN.literals(os.path.join(t, 'orig')), ['Alphabet', 'Shift', 'Delete', 'Enter', 'Shift X'])
        rename = SN.changed_literals(os.path.join(t, 'orig'), os.path.join(t, 'fr')); self.assertEqual(rename, {'Shift': 'Maj.', 'Delete': 'Suppr.', 'Enter': 'OK'})
        self.assertEqual(SN.changed_literals(os.path.join(t, 'orig'), os.path.join(t, 'orig')), {}); self.assertEqual(SN.changed_literals(os.path.join(t, 'orig'), os.path.join(t, 'none')), {})
        with zipfile.ZipFile(os.path.join(t, 'fr', 'base.apk')) as z: meta = z.read(SN.METADATA)
        with open(os.path.join(t, 'layout.dat'), 'wb') as f: f.write(meta)                                  # (a layout read from the patched files, the original files played)
        self.assertEqual(SN.changed_literals(os.path.join(t, 'layout.dat'), os.path.join(t, 'orig')), {'Maj.': 'Shift', 'Suppr.': 'Delete', 'OK': 'Enter'})
        ml, data = layout(); data['labels'] = ['Alphabet', 'à À', 'Shift', None, None, 'Delete', 'Enter']
        N = SN.GameKeyboard(ml, data, rename).win.N
        self.assertEqual([N[400 + no]['text']['text'] for no in (1, 3, 6, 7)], ['Alphabet', 'Maj.', 'Suppr.', 'OK'])
        N = SN.GameKeyboard(ml, data).win.N; self.assertEqual(N[403]['text']['text'], 'Shift')


if __name__ == '__main__':
    unittest.main(verbosity=1)
