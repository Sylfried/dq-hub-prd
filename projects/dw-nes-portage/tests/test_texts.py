"""The game's texts: their codes, the translation files (keys and texts only, valid codes), the translation workbook's import
(no game needed); with the game (DW_ROM set): every text read, keys unique, the same keys as the translation files, every window
text within its room, the contexts of tools/text_contexts.json on dialog keys."""

import json
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
from dw_pc import texts  # noqa: E402

LANGUAGES = sorted((ROOT / "languages").glob("*.json"))
TRANSLATIONS = [p for p in LANGUAGES if "game" in json.loads(p.read_text("utf-8"))]       # (English: the ROM's)
CODE = re.compile(r"\{[^}]*\}")


class TextFilesTest(unittest.TestCase):
    def test_decode(self):
        self.assertEqual(texts.decode(bytes([0xF8, 0x5F, 0x0A, 0x24, 0x47, 0xFD, 0xFB, 0x99])), "{hero} aA.\n{wait}{99}")

    def test_translation_files(self):
        self.assertTrue(TRANSLATIONS)
        known = set(texts.CODES.values()) - {"\n"} | {texts.EMPTY}
        for path in TRANSLATIONS:
            self.assertRegex(path.name, r"^[a-z]{2}-[a-z]{2}\.json$")
            document = json.loads(path.read_text("utf-8"))
            self.assertEqual(set(document), {"name", "help", "menus", "game"}, path.name)
            keys = [e["key"] for e in document["game"]]
            self.assertEqual(len(keys), len(set(keys)), path.name)
            for entry in document["game"]:
                self.assertEqual(set(entry), {"key", "text"}, entry)          # (never the English: it is the ROM's)
                for code in CODE.findall(entry["text"]):
                    self.assertIn(code, known, entry["key"])

    def test_workbook_import(self):
        try:
            from openpyxl import Workbook
        except ImportError:
            self.skipTest("openpyxl not installed")
        import translation_sheet as sheet
        with tempfile.TemporaryDirectory() as folder:
            book = Workbook()
            book.active.title = sheet.SHEET
            rows = [sheet.COLUMNS, ("dialog.01.00", "", "", "", "", "{enemy} s’est réveillé."),
                    ("window.a.01", "", "", "", "", "OUI"), ("window.b.01", "", "", "", "", '=IF(F3="","",F3)'),
                    ("dialog.01.01", "", "", "", "", None)]
            for row in rows:
                book.active.append(row)
            path = Path(folder) / "xx-xx.xlsx"
            book.save(path)
            sheet.translation_path = lambda code: Path(folder) / f"{code}.json"
            written, count = sheet.import_sheet("xx-xx", path)
            entries = json.loads(written.read_text("utf-8"))["game"]
            self.assertEqual(count, 3)
            self.assertEqual([e["text"] for e in entries], ["{enemy} s’est réveillé.", "OUI", "OUI", ""])


@unittest.skipUnless(os.environ.get("DW_ROM"), "DW_ROM not set")
class GameTextsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from dw_pc import rom
        cls.texts = texts.extract(rom.load(os.environ["DW_ROM"]).prg)

    def test_every_text(self):
        kinds = {}
        for text in self.texts:
            kinds[text.kind] = kinds.get(text.kind, 0) + 1
        self.assertEqual(kinds, {"dialog": 298, "item": 72, "spell": 10, "enemy": 80, "article": 40, "window": 84, "credits": 53,
                                 "title": 5})
        keys = [t.key for t in self.texts]
        self.assertEqual(len(keys), len(set(keys)))
        for text in self.texts:
            self.assertNotRegex(text.english, r"\{[0-9a-f]{2}\}", text.key)          # (every byte has its letter or code)
            if text.limit is not None:
                self.assertLessEqual(len(text.english), text.limit, text.key)

    def test_translation_files_have_the_games_keys(self):
        keys = [t.key for t in self.texts]
        for path in TRANSLATIONS:
            self.assertEqual([e["key"] for e in json.loads(path.read_text("utf-8"))["game"]], keys, path.name)

    def test_contexts(self):
        contexts = json.loads((ROOT / "tools" / "text_contexts.json").read_text("utf-8"))
        dialogs = {t.key for t in self.texts if t.kind == "dialog"}
        self.assertEqual(set(contexts), dialogs)


if __name__ == "__main__":
    unittest.main()
