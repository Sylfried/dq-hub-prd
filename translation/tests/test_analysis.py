"""The states of the texts: their English against the official version's, their translation (no game file needed)."""
import json, re, unittest
from pathlib import Path

from translation.analysis import english, translation

ROOT = Path(__file__).resolve().parents[2]


class States(unittest.TestCase):
    def test_english_against_the_official_version(self):
        source = {"a#1": "Hello.", "a#2": "Bye now.", "a#3": "New text.", "a#4": "Hello.", "a#5": "Hi.", "a#6": "@1@"}
        official_en = {"a#1": "Hello.", "a#2": "Bye.", "a#5": "Hello!", "b#9": "Hi."}
        self.assertEqual(english(source, official_en), {"a#1": "unchanged", "a#2": "changed", "a#3": "added",
                                                        "a#4": "moved", "a#5": "moved", "a#6": "no text"})

    def test_canonical_form_decides(self):
        self.assertEqual(english({"a#1": "Hi  there"}, {"a#1": "Hi there"}, canon=lambda t: " ".join(t.split())),
                         {"a#1": "unchanged"})

    def test_translation(self):
        cases = {"a#1": {"official": True}, "a#2": "Salut.", "a#3": {"proposal": "Nouveau."}, "a#4": {"official": "b#9"},
                 "a#5": None, "a#6": "@", "a#7": {"official": True, "edits": [["!", "."]]}}
        got = {k: translation(e, k, empty={"a#5"}, silent={"b#9"}) for k, e in cases.items()}
        self.assertEqual(got, {"a#1": "done", "a#2": "done", "a#3": "to do", "a#4": "to do", "a#5": "nothing",
                               "a#6": "done", "a#7": "done"})          # (a#6: an own text left empty on purpose, done)


class Catalog(unittest.TestCase):
    def test_every_translatable_game_has_a_known_method(self):
        cat = json.loads((ROOT / "games" / "catalog.json").read_text("utf-8"))
        for p in cat["platforms"]:
            for g in p["games"]:
                if "translation" in g:
                    self.assertIn(g["translation"]["method"], cat["methods"], g["id"])

    def test_every_game_is_described_and_its_languages_are_its_versions(self):
        cat = json.loads((ROOT / "games" / "catalog.json").read_text("utf-8"))
        texts = json.loads((ROOT / "translation" / "packs" / "hub" / "ui" / "en-us.json").read_text("utf-8"))["texts"]
        for p in cat["platforms"]:
            self.assertTrue(p.get("short") and len(p.get("box", [])) == 3, p["id"])
            for g in p["games"]:
                key = f"{p['id']}/{g['id']}"
                self.assertIn("about." + g.get("description", g["id"]), texts, key)
                codes = [c for v in g["versions"] for c in v["languages"]]
                self.assertEqual(len(codes), len(set(codes)), key)          # a language belongs to one version
                self.assertEqual(len({v["id"] for v in g["versions"]}), len(g["versions"]), key)
                self.assertTrue(re.fullmatch(r"\d{4}-\d{2}(-\d{2})?", g["released"]), key)
                self.assertIn(g["region"], ("na", "eu", "west", "ww", "jp"), key)
        # the library's families of platforms, each one's platforms one after the other, its name a hub text
        groups = [p["group"] for p in cat["platforms"]]
        self.assertEqual([g for i, g in enumerate(groups) if i == 0 or groups[i - 1] != g], ["nintendo", "playstation", "other"])
        for g in set(groups):
            self.assertIn("group." + g, texts)


if __name__ == "__main__":
    unittest.main()
