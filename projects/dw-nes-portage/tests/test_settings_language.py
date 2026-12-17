"""Settings file (defaults, invalid values) and language files (same keys and codes as English)."""

import copy
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dw_pc import language, paths, settings  # noqa: E402


class SettingsTest(unittest.TestCase):
    def test_round_trip_and_invalid_values(self):
        with tempfile.TemporaryDirectory() as folder:
            old = paths.DATA
            paths.DATA = Path(folder)
            try:
                self.assertEqual(settings.load(), settings.DEFAULTS)               # no file: defaults
                values = settings.load()
                values["display"]["aspect"] = "tv"
                values["sound"]["volume"] = 40
                settings.save(values)
                self.assertEqual(settings.load(), values)
                broken = json.loads(settings.file().read_text())
                broken["display"]["brightness"] = 9
                broken["sound"]["volume"] = 400
                broken["sound"]["noise"] = True
                broken["display"]["contrast"] = 0.33                          # (a slider: any value in its range)
                broken["keys"]["a"] = ["ESCAPE"]
                broken["window"]["place"] = [-1600, 120]                       # (a monitor left of the main one)
                settings.file().write_text(json.dumps(broken))
                loaded = settings.load()
                self.assertEqual(loaded["display"]["brightness"], 1.0)
                self.assertEqual(loaded["sound"]["volume"], 80)
                self.assertEqual(loaded["sound"]["noise"], 100)
                self.assertEqual(loaded["display"]["contrast"], 0.33)
                self.assertEqual(loaded["keys"]["a"], ["SPACE"])
                self.assertFalse(settings.bind_key(loaded, "a", "_3"))           # digits: the savestate keys
                self.assertEqual(loaded["display"]["aspect"], "tv")                # the valid values stay
                self.assertEqual(loaded["window"]["place"], [-1600, 120])
                broken["window"]["place"] = [10, "a"]
                settings.file().write_text(json.dumps(broken))
                self.assertEqual(settings.load()["window"]["place"], [])
            finally:
                paths.DATA = old


    def test_the_normal_game(self):
        """The normal game: the console's picture, the game's rules and speeds; what the enhanced game set
        written back as it was, but the full screen and the timer."""
        folder, old = tempfile.TemporaryDirectory(), paths.DATA
        paths.DATA = Path(folder.name)
        self.addCleanup(lambda: (setattr(paths, "DATA", old), folder.cleanup()))
        values = copy.deepcopy(settings.DEFAULTS)
        values["display"]["colours"], values["game"]["difficulty"], values["next"]["randomizer"] = "sepia", 4, {"on": True}
        values["play"]["mode"] = "normal"
        settings.save(values)
        got = settings.load()
        self.assertEqual((got["display"]["colours"], got["display"]["picture"], got["game"]["difficulty"], got["next"]["randomizer"]),
                         ("none", "original", 2, {}))
        self.assertFalse(got["next"]["speedrun"])
        got["display"]["fullscreen"], got["display"]["colours"] = True, "gray"
        settings.save(got)
        stored = json.loads(settings.file().read_text("utf-8"))
        self.assertEqual((stored["display"]["colours"], stored["display"]["fullscreen"], stored["game"]["difficulty"], stored["next"]["randomizer"]),
                         ("sepia", True, 4, {"on": True}))
        self.assertNotIn("_kept", stored)
        stored["play"]["mode"] = "speedrun"                              # (an older setting, the speedrun mode: the normal game, timed)
        settings.file().write_text(json.dumps(stored), "utf-8")
        got = settings.load()
        self.assertTrue(settings.normal(got))
        self.assertEqual((got["display"]["picture"], got["display"]["aspect"], got["play"]), ("original", "tv", {"mode": "normal", "speedrun": True}))
        self.assertEqual(settings.saves_mode(got), "normal_speedrun")
        got["play"].update(mode="enhanced")                              # (the speedrun an option of either mode)
        self.assertEqual(settings.saves_mode(got), "enhanced_speedrun")
        self.assertFalse(settings.normal(got))

    def test_a_new_adventure(self):
        # A new adventure log: what the hub does not keep back to its default
        values = copy.deepcopy(settings.DEFAULTS)
        values["game"]["difficulty"], values["cheats"]["one_shot"], values["next"]["challenges"] = 4, True, ["no_magic"]
        values["next"]["speedrun"], values["display"]["aspect"], values["sound"]["volume"] = True, "tv", 40
        values["keys"]["a"], values["speed"]["accelerator"] = ["X"], 8
        settings.new_adventure(values)
        self.assertEqual((values["game"], values["cheats"]), (settings.DEFAULTS["game"], settings.DEFAULTS["cheats"]))
        self.assertEqual(values["next"], {"lock": False, "challenges": [], "randomizer": {}, "cheats": False, "speedrun": False})
        self.assertEqual((values["display"]["aspect"], values["sound"]["volume"], values["keys"]["a"], values["speed"]["accelerator"]),
                         ("tv", 40, ["X"], 8))


class LanguageFilesTest(unittest.TestCase):
    def test_same_keys_and_codes_as_english(self):
        files = sorted(language.FOLDER.glob("*.json"))
        self.assertIn("en-us", [f.stem for f in files])
        reference = [e["key"] for e in json.loads((language.FOLDER / "en-us.json").read_text(encoding="utf-8"))["menus"]]
        for path in files:
            data = json.loads(path.read_text(encoding="utf-8"))
            self.assertTrue(data["name"])
            self.assertEqual([e["key"] for e in data["menus"]], reference, path.name)
            for entry in data["menus"]:
                if entry["text"]:
                    self.assertEqual(language.CODES.findall(entry["text"]), language.CODES.findall(entry["en"]), entry["key"])

    def test_keys_used_in_the_code_exist(self):
        known = {e["key"] for e in json.loads((language.FOLDER / "en-us.json").read_text(encoding="utf-8"))["menus"]}
        source = "".join(p.read_text(encoding="utf-8") for p in (Path(__file__).resolve().parents[1] / "dw_pc").rglob("*.py"))
        used = set(re.findall(r"""tr\(\s*["']([a-z_]+\.[a-z_]+)["']""", source)) | set(re.findall(r"""N_\(\s*["']([a-z_]+\.[a-z_]+)["']""", source))
        self.assertFalse(used - known, f"keys without a text: {sorted(used - known)}")

    def test_french(self):
        language.choose("fr-fr")
        try:
            self.assertEqual(language.tr("menu.resume"), "Reprendre")
            self.assertEqual(language.tr("not.a_key"), "not.a_key")
            self.assertEqual(language.tr("achievements.golem.desc"), "Vaincre le Golem qui garde Cantelin")   # (its names marked: their words)
        finally:
            language.choose("en-us")


if __name__ == "__main__":
    unittest.main()
