"""The game in Japanese, Korean and Chinese (the published APKs hold the texts of the five languages, assets/msg/ja, en, ko, tl, sl):

1. the engine's language from the APK folder's code (DevInit; TextCanvas::LoadFonts: 0 Large.font, 1 English.font, 2 Korea.font, 3 ChinaTL.font, 4 ChinaSL.font in the three
   games), any other code: 1 (English, or a language patched over it);
2. the game windows' font of each: SE-GARRIR (ui_garrir.*), the Korean and Chinese bitmap fonts (ui_<name>.*), none in Japanese (GMaruGoPro-M);
3. a bitmap font whose glyph tops are given from the baseline (the Korean and Chinese ones) or from the ascent line (SE-GARRIR), in an atlas of any size.

    python3 tests/test_game_languages.py"""
import json, os, sys, tempfile, unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from dq456_pc import language as LG
try:
    import numpy as np
    from PIL import Image
    from dq456_pc.menus import ui_menu as UI
except Exception as ex:          # (pyglet needs a display library)
    UI = None; WHY = str(ex)


class EngineLanguage(unittest.TestCase):
    def test_codes(self):
        for code, n in (('ja-jp', 0), ('en-us', 1), ('fr-fr', 1), ('de-de', 1), ('ko-kr', 2), ('zh-tw', 3), ('zh-hk', 3), ('zh-cn', 4), ('zh-sg', 4), (None, 1), ('', 1)):
            self.assertEqual(LG.engine_language(code), n, code)
        self.assertEqual(LG.ENGINE_FONTS[LG.engine_language('ko-kr')], 'Korea.font'); self.assertEqual(LG.ENGINE_FONTS[LG.engine_language('zh-tw')], 'ChinaTL.font')

    @unittest.skipIf(UI is None, 'pyglet needed')
    def test_window_fonts(self):
        self.assertEqual(UI.window_font_files('c', 1), (os.path.join('c', 'ui_garrir.json'), os.path.join('c', 'ui_garrir.png')))
        self.assertEqual(UI.window_font_files('c', 2), (os.path.join('c', 'ui_FOTK-YDHopeL.json'), os.path.join('c', 'ui_FOTK-YDHopeL.png')))
        self.assertEqual(UI.window_font_files('c', 4)[0], os.path.join('c', 'ui_FZHTK_SL.json'))
        self.assertIsNone(UI.window_font_files('c', 0))                     # (Japanese: GMaruGoPro-M, the TrueType font)


@unittest.skipIf(UI is None, 'pyglet needed')
class Bitmap(unittest.TestCase):
    def font(self, size, glyphs, ascent):
        """A font of `size` x `size` whose glyphs are (code, vy) 4 x 6 px squares, side by side at the top of the atlas."""
        d = tempfile.mkdtemp(); a = np.zeros((size, size, 4), np.uint8); out = []
        for k, (code, vy) in enumerate(glyphs):
            a[0:6, 8 * k:8 * k + 4, 3] = 255
            out.append([code, 0.0, vy, 4.0, -6.0, 5.0, 0, 8 * k / size, 1.0, 4 / size, -6 / size])
        Image.fromarray(a).save(os.path.join(d, 'f.png'))
        with open(os.path.join(d, 'f.json'), 'w') as f: json.dump(dict(name='f', fontSize=19.0, lineSpacing=21.0, ascent=ascent, descent=-4.0, pixelScale=0.1, glyphes=out), f)
        return UI.BitmapFont(os.path.join(d, 'f.json'), os.path.join(d, 'f.png'))

    def test_from_the_baseline(self):
        f = self.font(1024, [(65, 15.0), (66, 15.0), (32, 1.0)], 17.0)          # (FZHTK_TL: "A" from the baseline, 15 px above it)
        adv, vx, top, b = f.G[65]
        self.assertEqual((adv, top, b.shape), (5, -15, (6, 4))); self.assertEqual(int(b.min()), 255)

    def test_from_the_ascent_line(self):
        f = self.font(256, [(65, -3.9), (66, -4.9), (32, 1.0)], 18.9)           # (SE-GARRIR: "A" 3.9 px under the ascent line)
        self.assertEqual(f.G[65][2], -15); self.assertEqual(f.G[65][3].shape, (6, 4))


if __name__ == '__main__':
    unittest.main(verbosity=1)
