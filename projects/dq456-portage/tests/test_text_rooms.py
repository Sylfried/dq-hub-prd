"""tools/text_rooms.py: the place of each menu text in the game's windows, for the translation workshop of the hub.

1. Without the game: the key of a text number (its kind, its file, its first number), the menu item names of both engine versions, the
   message file headers read from an APK.
2. Real files (DQ_APK, a folder with the APKs, and ui_layout.json: DQ_UI_CACHE or the port's cache): the battle menu's first button is "Fight",
   in a plate wider than the English word.
    DQ_GAME=dq4 DQ_APK=<APK folder> python3 tests/test_text_rooms.py
"""
import os, struct, sys, tempfile, unittest, zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'tools'))
sys.path.insert(0, os.path.join(HERE, '..'))
import text_rooms as TR
APK = os.environ.get('DQ_APK')


class WithoutGame(unittest.TestCase):
    BASES = {1: 0, 8: 1004000, 10: 1006000}
    FIRSTS = {'b1004000': 1004000, 'b1006000': 1006001, 'b0801000': 801000}

    def test_keys(self):
        self.assertEqual(TR.text_key(0x08000000, self.BASES, self.FIRSTS), 'b1004000#0')       # "Fight": kind 8, the file's first number 1004000
        self.assertEqual(TR.text_key(0x0a000005, self.BASES, self.FIRSTS), 'b1006000#4')       # a file whose first text is number 1006001
        self.assertEqual(TR.text_key(801012, self.BASES, self.FIRSTS), 'b0801000#12')          # no kind: a message number
        self.assertIsNone(TR.text_key(0x0c000001, self.BASES, self.FIRSTS))                    # a kind the engine does not turn into a number
        self.assertIsNone(TR.text_key(0x0a100000, self.BASES, self.FIRSTS))                    # a file the game does not have

    def test_item_names(self):
        self.assertEqual(TR.item_name('gMI_BattleRoot'), 'gMI_BattleRoot')
        self.assertEqual(TR.item_name('_ZN4ardq14gMI_BattleRootE'), 'gMI_BattleRoot')

    def test_first_numbers(self):
        d = tempfile.mkdtemp(prefix='rooms_')
        with zipfile.ZipFile(os.path.join(d, 'split_UnityDataAssetPack.apk'), 'w') as z:
            z.writestr('assets/msg/en/b1006000.mpt', b'MPT0' + struct.pack('<2I', 64, 1006001) + b'\0' * 20)
        self.assertEqual(TR.first_numbers(d), {'b1006000': 1006001})


def layout_cache():
    """The folder of ui_layout.json: DQ_UI_CACHE, otherwise the port's cache (once the game has run); None without one."""
    from dq456_pc import paths as CH
    for d in (os.environ.get('DQ_UI_CACHE'), CH.FOLDERS.cache):
        if d and os.path.isfile(os.path.join(d, 'ui_layout.json')): return d


@unittest.skipUnless(APK, 'DQ_APK: the APK folder of a game whose port has run once (ui_layout.json)')
class RealGame(unittest.TestCase):
    def test_fight(self):
        import json, shutil
        src = layout_cache()
        if src is None: self.skipTest('no ui_layout.json (DQ_UI_CACHE, or the port started once)')
        cache = tempfile.mkdtemp(prefix='rooms_'); self.addCleanup(shutil.rmtree, cache, True)                  # (the player's cache is left as it is)
        for f in ('ui_layout.json', 'ui_frameData.bin'):
            if os.path.isfile(os.path.join(src, f)): shutil.copy(os.path.join(src, f), cache)
        TR.main.__globals__['sys'].argv = ['text_rooms.py', APK, cache]
        TR.main()
        texts = json.load(open(os.path.join(cache, 'ui_text_rooms.json'), encoding='utf-8'))['texts']
        place = next(p for p in texts['b1004000#0'] if p['window'] == 'BattleRoot')
        self.assertEqual((place['kind'], place['cell']), ('button', [0, 1]))
        self.assertGreater(place['width'], 100)


if __name__ == '__main__':
    unittest.main()
