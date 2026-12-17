"""The edit mode (F4: window/text_editing.py, language.set_text), without a screen or a game:

1. the text typed: letters, new lines, the cursor, the erasing keys;
2. a label of the menus: written in the file of each game where it read the same, refused when its placeholders change, the English followed by every language's reference;
3. a message: its pack key, written in the hub's language pack.

    python3 tests/test_text_editing.py
"""
import json, os, shutil, struct, sys, tempfile, types, unittest

import pyglet
pyglet.options['shadow_window'] = False

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
sys.path.insert(0, os.path.join(HERE, '..')); sys.path.insert(0, ROOT)
from dq456_pc import language as LG
from dq456_pc.window import text_editing as TE


class Typing(unittest.TestCase):
    def test_keys(self):

        K = pyglet.window.key; e = TE.TextEdit('abc', None)
        e.key(K.LEFT); e.type('X\r'); e.put('\n'); self.assertEqual((e.text, e.place), ('abX\nc', 4))
        e.key(K.BACKSPACE); e.key(K.DELETE); self.assertEqual(e.text, 'abX'); e.key(K.HOME); e.key(K.BACKSPACE); self.assertEqual((e.text, e.place), ('abX', 0))
        e.key(K.END); self.assertEqual(e.place, 3)


class Labels(unittest.TestCase):
    def setUp(self):
        self.folder, self.current = LG.FOLDER, LG.current_language
        self.tmp = tempfile.mkdtemp(); shutil.copytree(os.path.dirname(LG.FOLDER), os.path.join(self.tmp, 'languages'))
        LG.FOLDER = os.path.join(self.tmp, 'languages', os.path.basename(self.folder)); LG.refresh()

    def tearDown(self):
        LG.FOLDER, LG.current_language = self.folder, self.current; LG.refresh(); shutil.rmtree(self.tmp)

    def entry(self, game, code, key):
        with open(os.path.join(self.tmp, 'languages', game, code + '.json'), encoding='utf-8') as f: return next(e for e in json.load(f)['entries'] if e['key'] == key)

    def test_every_game_that_read_the_same(self):
        LG.current_language = lambda: 'fr-fr'
        path = os.path.join(self.tmp, 'languages', 'dq6', 'fr-fr.json')
        with open(path, encoding='utf-8') as f: text = f.read()
        own = self.entry('dq6', 'fr-fr', 'menu.difficulty')['text']
        with open(path, 'w', encoding='utf-8') as f: f.write(text.replace('"key": "menu.difficulty", "en": "Difficulty", "text": %s' % json.dumps(own, ensure_ascii=False), '"key": "menu.difficulty", "en": "Difficulty", "text": "Autre"'))
        self.assertIsNone(LG.set_text('menu.difficulty', 'Défi'))
        self.assertEqual([self.entry(g, 'fr-fr', 'menu.difficulty')['text'] for g in ('dq4', 'dq5', 'dq6')], ['Défi', 'Défi', 'Autre'])
        self.assertEqual(self.entry('dq4', 'fr-fr', 'menu.difficulty')['en'], 'Difficulty')
        self.assertIsNotNone(LG.set_text('speedrun.done', 'Fini'), 'its %s is missing')

    def test_english(self):
        LG.current_language = lambda: 'en-us'
        self.assertIsNone(LG.set_text('menu.difficulty', 'Hardness'))
        self.assertEqual((self.entry('dq4', 'en-us', 'menu.difficulty')['text'], self.entry('dq4', 'en-us', 'menu.difficulty')['en'], self.entry('dq4', 'fr-fr', 'menu.difficulty')['en']), ('Hardness',) * 3)
        self.assertNotEqual(self.entry('dq4', 'fr-fr', 'menu.difficulty')['text'], 'Hardness')


@unittest.skipUnless(os.path.isfile(os.path.join(ROOT, 'translation', 'pack.py')), 'the port within the hub')
class Messages(unittest.TestCase):
    def test_key(self):
        data = lambda first: b'MPT0' + struct.pack('<2I', 0, first)
        self.assertEqual((TE.message_key(4891, data(4000)), TE.message_key(818038, data(818002))), ('b0004000#891', 'b0818000#36'), "from the file's first number")

    def test_pack(self):
        from translation.pack import Pack
        with tempfile.TemporaryDirectory() as t:
            path = os.path.join(t, 'fr-fr.json'); Pack('mobile/dq5', 'fr-fr', {'b0004000#891': {'text': 'avant', 'note': 'une note'}}).save(path)
            w = types.SimpleNamespace(_pack=lambda: (Pack.load(path), path))
            self.assertEqual(TE.TextEditingMixin._message_text(w, 'b0004000#891', b''), 'avant')
            self.assertIsNone(TE.TextEditingMixin._save_message(w, 'b0004000#891', 'après')); self.assertTrue(w._language_again)
            self.assertEqual(Pack.load(path).texts['b0004000#891'], {'text': 'après', 'note': 'une note'})


if __name__ == '__main__':
    unittest.main(verbosity=2)
