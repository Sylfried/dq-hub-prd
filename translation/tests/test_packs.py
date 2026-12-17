"""Language packs: format, corrections of an official text, and the Dragon Warrior packs against the port's files.

    python -m unittest discover -s translation/tests -t .
"""
import json, unittest

from translation import legacy as L
from translation.pack import PACKS, Pack, apply_edits, make_edits, normalize, sort_key


class Format(unittest.TestCase):
    def test_a_pack_reads_back_as_written(self):
        p = Pack("mobile/dq5", "fr-fr", {"b1#10": "B", "b1#9": {"official": True}, "b2#1": {"proposal": "C", "note": "à voir"},
                                         "b2#2": None, "b2#3": {"official": "b9#1", "edits": [["un", "deux"]]}}, "ds/dq5")
        self.assertEqual(p.validate(), [])
        again = Pack.loads(p.dumps())
        self.assertEqual((again.texts, again.official), (p.texts, p.official))
        self.assertEqual(list(again.texts), ["b1#10", "b1#9", "b2#1", "b2#2", "b2#3"])       # the order given: the game's
        self.assertIn('  "b1#9": {"official": true},\n', p.dumps())

    def test_shortest_form(self):
        self.assertEqual(normalize({"text": "x"}), "x")
        self.assertIsNone(normalize({}))
        self.assertIsNone(normalize(""))
        self.assertEqual(normalize({"official": True, "edits": []}), {"official": True})

    def test_wrong_entries_are_reported(self):
        p = Pack("mobile/dq5", "fr-fr", {"a": {"text": "x", "official": True}, "c": {"official": "d", "ton": 1},
                                         "e": {"text": "y", "edits": [["a", "b"]]}, "f": {"official": True, "edits": [["", "b"]]}, "g": 3})
        problems = "\n".join(p.validate())
        for part in ("a: text and official together", "c: unknown fields", "c: official text, but the pack names no official version",
                     "e: edits without an official text", "f: edits must be", "g: null, a text or an object expected"):
            self.assertIn(part, problems)

    def test_natural_order(self):
        self.assertEqual(sorted(["b1#10", "b1#9", "b10#1", "b2#1"], key=sort_key), ["b1#9", "b1#10", "b2#1", "b10#1"])


class Edits(unittest.TestCase):
    def test_corrections_are_found_and_applied(self):
        cases = [("Bonjour, mon ami.", "Salut, mon ami."), ("Le roi est là.\nIl attend.", "Le roi est là. Il attend."),
                 ("Un, un, deux.", "Un, trois, deux."), ("Prenez ceci.", "Prenez ceci, vite !"), ("a b a b", "a c a b")]
        for base, text in cases:
            edits = make_edits(base, text)
            self.assertEqual(apply_edits(base, edits), text, (base, edits))
            for old, _ in edits:
                self.assertEqual(base.count(old), 1, (base, old))
        self.assertEqual(make_edits("Même texte.", "Même texte."), [])

    def test_an_official_text_that_changed_is_refused(self):
        self.assertIsNone(apply_edits("Bonsoir, mon ami.", [["Bonjour", "Salut"]]))
        self.assertIsNone(apply_edits("ami, ami", [["ami", "copain"]]))           # found twice
        self.assertIsNone(apply_edits("abc", [["ab", "x"], ["bc", "y"]]))         # overlapping


class Packs(unittest.TestCase):
    def test_the_packs_are_valid(self):
        for path in PACKS.rglob("*.json"):
            self.assertEqual(Pack.load(path).validate(), [], path)

    def test_the_ports_files_hold_what_the_packs_say(self):
        self.assertEqual(L.check(), [])

    def test_dragon_warrior_round_trip(self):
        f = L.DW_LANGUAGES / "fr-fr.json"
        doc = json.loads(f.read_text("utf-8"))
        self.assertEqual(L.dw_into_document(L.dw_to_pack(doc, "fr-fr"), doc), doc)
        self.assertEqual(L.dw_dumps(doc), f.read_text("utf-8"))

    def test_dragon_warrior_menus_from_the_pack(self):
        # (the port's own texts in the pack as "port.<key>", 2026-12-03: a change there goes to the file's "menus", never to its "game")
        doc = {"name": "x", "help": "", "menus": [{"key": "menu.title", "en": "Menu", "text": ""}], "game": [{"key": "dialog.01.00", "text": "A"}]}
        p = L.dw_to_pack(doc, "fr-fr")
        self.assertEqual(p.texts, {"dialog.01.00": "A", "port.menu.title": None})
        p.set("port.menu.title", "Menu FR")
        new = L.dw_into_document(p, doc)
        self.assertEqual(new["menus"], [{"key": "menu.title", "en": "Menu", "text": "Menu FR"}])
        self.assertEqual(new["game"], doc["game"])


if __name__ == "__main__":
    unittest.main()
