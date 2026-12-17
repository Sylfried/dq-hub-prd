"""The port's menu logic with a fake window (no display)."""

import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import tempfile  # noqa: E402
from types import SimpleNamespace  # noqa: E402

from dw_pc import game_rules, language, menu, settings, speedrun  # noqa: E402


class FakeProgress:
    unlocked = {"first_victory": 0}

    def progress_of(self, name):
        return (3, 40) if name == "bestiary" else None


class FakeTranslation:
    def name(self, key):
        return key


class Recorder:
    def __init__(self):
        self.calls = []

    def __getattr__(self, name):
        return lambda *args, **kwargs: self.calls.append((name, *args))


class FakeHost:
    def __init__(self, in_adventure=True, full_slots=()):
        self.settings = copy.deepcopy(settings.DEFAULTS)
        self.calls = []
        self.in_adventure = lambda: in_adventure
        self.full_slots = full_slots
        self.game_rules = game_rules.Rules(tempfile.mkdtemp())
        banks = [object() for _ in range(4)]
        machine = SimpleNamespace(cpu=SimpleNamespace(hooks={}), mapper=SimpleNamespace(prg_banks=banks, prg_slots=[banks[1], banks[3]]))
        self.speedrun = speedrun.Speedrun(machine, self.game_rules)
        self.progress, self.translation, self.cheats = FakeProgress(), FakeTranslation(), Recorder()
        self.history = SimpleNamespace(dialogs=[{"t": 0, "text": "Welcome to Tantegel."}],
                                       battles=[{"id": 1, "t": 0, "enemy": 0, "result": "victory", "messages": ["A Slime draws near!"]}])
        if in_adventure:
            self.game_rules.play("0123abcd", True, dict(self.settings, next={"lock": False, "challenges": ["no_magic"], "randomizer": {}}))

    def slot_status(self, n):
        return ("01/01/26 10:00", {"time": 0}) if n in self.full_slots else ("vide", None)

    def __getattr__(self, name):
        def record(*args):
            self.calls.append((name, *args))
        return record


class MenuTest(unittest.TestCase):
    def setUp(self):
        language.choose("en-us")
        self.host = FakeHost(full_slots=(2,))
        self.menu = menu.build(self.host)

    def go(self, label):
        page = self.menu.page
        page.cursor = [item.text() for item in page.items].index(label)
        self.menu.activate()

    def texts(self):
        return [item.text() for item in self.menu.page.items]

    def test_main_page_as_in_dq456(self):
        self.assertEqual(self.texts(), ["Resume", "Display", "Sound", "Controls", "Save states", "History", "Achievements", "Difficulty",
                                        "Challenges", "Randomizer", "Return to title screen", "Quit the game"])     # (the cheats: once on)
        self.assertEqual(self.menu.page.recap, "Rules changed: Challenges")     # (its rules not the game's)
        self.assertEqual(language.tr(self.menu.page.title), "Menu")
        chosen = []
        for _ in range(12):
            chosen.append(self.menu.page.item.text())
            self.menu.move(1)
        self.assertEqual(chosen, self.texts())                           # (every page there: nothing "coming later" left)

    def test_a_choice_opens_its_list_over_the_page(self):
        self.go("Display")
        self.assertEqual(self.menu.page.item.text(), "Language")         # (first, as in dq456)
        self.assertEqual(self.texts(), ["Language", "Fullscreen", "Picture", "Pixel shape", "Palette", "Brightness", "Contrast", "Colors",
                                        "Screen filter", "Text speed"])
        self.go("Screen filter")
        popup = self.menu.popup
        self.assertEqual(popup.texts()[popup.cursor], "None")
        self.menu.move(4)
        self.menu.activate()                                             # (an entry: chosen, the list closes)
        self.assertIsNone(self.menu.popup)
        self.assertEqual(self.host.settings["display"]["filter"], "crt")
        self.assertIn(("apply_settings",), self.host.calls)
        self.go("Colors")
        self.assertEqual(self.menu.popup.texts()[:4], ["Original", "Sepia", "Black and white", "Vivid"])
        self.menu.move(1)
        self.assertTrue(self.menu.back())                                # (Esc, B, a click outside: closed, nothing chosen)
        self.assertIsNone(self.menu.popup)
        self.assertEqual(self.host.settings["display"]["colours"], "none")
        self.assertEqual(self.menu.page.title, "menu.display")           # (the page has the focus again)
        self.menu.change(1)                                              # (left / right still go through the values)
        self.assertEqual(self.host.settings["display"]["colours"], "sepia")
        self.go("Fullscreen")                                           # (Yes / No: switched, no list)
        self.assertTrue(self.host.settings["display"]["fullscreen"])
        self.assertIsNone(self.menu.popup)

    def test_language_list(self):
        self.go("Display")
        self.go("Language")
        self.assertEqual(self.menu.popup.texts()[0], "System")
        self.menu.move(1 + list(language.available()).index("fr-fr"))
        self.menu.activate()
        self.assertEqual(self.host.settings["language"], "fr-fr")

    def test_the_japanese_version_in_japanese_alone(self):
        """The Japanese version: its menus in Japanese, no language to choose."""
        language.only(language.JAPANESE)
        self.addCleanup(lambda: (language.only(None), language.choose("en-us")))
        self.assertEqual(language.choose("fr-fr"), "ja-jp")
        self.menu = menu.build(self.host)
        self.assertEqual(self.texts()[0], "再開")
        self.go("表示")
        self.assertNotIn("言語", self.texts())
        language.only(None)
        self.assertNotIn("ja-jp", language.available())          # (never Dragon Warrior's)

    def test_difficulty_and_cheats(self):
        self.go("Difficulty")
        self.assertEqual(self.texts(), ["HP and MP restored on level up", "HP and MP restored after a battle", "Difficulty level",
                                        "Experience gained", "Gold gained", "Damage taken by the party", "Damage taken by enemies",
                                        "Encounter rate", "Cheats", "Difficulty options locked"])
        self.menu.move(2)
        self.assertEqual(self.menu.page.item.value(), "Dragon")
        self.menu.change(1)                                              # (a level sets the notched lines, as in dq456)
        self.assertEqual(self.host.settings["game"]["difficulty"], 3)
        self.assertEqual((self.host.settings["game"]["exp_rate"], self.host.settings["game"]["party_damage_rate"]), (0.75, 1.25))
        self.menu.move(1)
        self.assertEqual(self.menu.page.item.text(), "Cheats")            # (the rates grayed: set by the level)
        self.go("Difficulty level")
        self.menu.move(2)
        self.menu.activate()                                             # (Custom: each rate by hand)
        self.menu.move(1)
        self.assertEqual(self.menu.page.item.text(), "Experience gained")
        self.menu.change(1)
        self.assertEqual(self.host.settings["game"]["exp_rate"], 1.25)
        self.assertNotIn("Cheats", [item.text() for item in self.menu.stack[0].items], "off: no page of them")
        self.go("Cheats")                                                # (turned on: asked first, then for good)
        self.assertEqual(self.menu.popup.texts()[-2:], ["Yes", "No"])
        self.menu.move(-1)
        self.menu.activate()
        self.assertTrue(self.host.game_rules.cheats_on() and self.host.game_rules.cheated())
        self.assertTrue(self.menu.page.items[8].inactive(), "never off again")
        self.assertIn("Cheats", [item.text() for item in self.menu.stack[0].items], "its page in the menu")
        self.menu.back()
        self.go("Cheats")
        self.menu.activate()                                             # (random encounters off: no warning any more)
        self.assertIsNone(self.menu.popup)
        self.assertFalse(self.host.settings["game"]["encounters"])

    def test_the_lock_keeps_the_cheats_choice(self):
        self.host.game_rules.data["locked"] = True
        self.menu = menu.build(self.host)
        self.go("Difficulty")
        self.assertTrue(self.menu.page.items[8].inactive())
        self.host.game_rules.enable_cheats()
        self.assertFalse(self.host.game_rules.cheats_on())

    def test_challenges_and_achievements(self):
        self.go("Challenges")
        values = [item.value() for item in self.menu.page.items]
        self.assertEqual(self.texts(), ["No purchases", "No weapons", "No armour", "No items", "No magic", "Permadeath", "Speedrun"])  # (his order)
        self.assertEqual(values[4], "Active")                            # (no magic: chosen for this adventure)
        self.assertEqual(values[6], "No")                                # (not timed)
        self.assertTrue(self.menu.page.items[0].inactive())              # (the others: not part of it)
        self.menu.activate()
        self.assertEqual(self.menu.popup.texts(), ["Yes", "No"])
        self.menu.move(-1)
        self.menu.activate()
        self.assertEqual(self.menu.page.items[4].value(), "Given up")
        self.assertTrue(self.menu.page.items[4].inactive())             # (never taken again)
        self.menu.back()
        self.go("Achievements")
        self.assertEqual(language.tr(self.menu.page.title) if not callable(self.menu.page.title) else self.menu.page.title(), "Achievements (1/52)")
        lines = {item.text(): item for item in self.menu.page.items}
        self.assertEqual((lines["First victory"].value(), lines["Bestiary"].value()), ("Done", "3/40"))
        self.assertEqual([item.text() for item in self.menu.page.items if item.kind == "header"],        # (by section)
                         ["Story", "Battles", "Levels and spells", "Collection", "Feats", "Difficulty", "Challenges", "Randomizer"])
        self.go("Bestiary")                                              # (its text in a window: no help window)
        self.assertTrue(self.menu.popup.texts())

    def test_controls_sections(self):
        self.go("Controls")
        self.assertEqual(self.menu.page.items[0].kind, "header")
        self.assertEqual(self.menu.page.item.text(), "Up")
        self.assertIn("left click = A", language.tr(self.menu.page.note))
        self.go("A button")
        self.assertIn(("start_binding", "a"), self.host.calls)
        self.assertEqual(self.texts()[-3:], ["Other", "Special key", "Restore default keys"])         # (as in dq456: with a digit, loads a savestate)
        self.assertEqual(self.menu.page.items[-2].value(), "L Ctrl / R Ctrl")
        self.go("Special key")
        self.assertIn(("start_binding", "special"), self.host.calls)

    def test_slots(self):
        self.go("Save states")
        self.go("Slot 1")                                                # (empty: saved at once)
        self.assertIn(("save_slot", 1), self.host.calls)
        self.assertIsNone(self.menu.popup)
        self.go("Slot 2")                                                # (full: its actions)
        self.assertEqual(self.menu.popup.texts(), ["Load", "Save", "Delete"])
        self.menu.move(2)
        self.menu.activate()
        self.assertEqual(self.menu.popup.texts(), ["Yes", "No"])         # (deleting asks, "No" chosen first)
        self.assertEqual(self.menu.popup.cursor, 1)
        self.menu.activate()
        self.assertNotIn(("delete_slot", 2), self.host.calls)
        self.go("Slot 2")
        self.menu.move(2)
        self.menu.activate()
        self.menu.move(-1)
        self.menu.activate()
        self.assertIn(("delete_slot", 2), self.host.calls)
        self.assertTrue(self.menu.back())
        self.assertFalse(self.menu.back())                               # main page: the menu closes

    def test_outside_an_adventure(self):
        main = menu.build(FakeHost(in_adventure=False)).page
        texts = [item.text() for item in main.items]
        self.assertNotIn("Save states", texts)
        self.assertTrue(main.items[texts.index("Return to title screen")].inactive())
        self.assertEqual(menu.build(FakeHost(in_adventure=False)).page.recap, "")     # (none before an adventure is begun)

    def test_the_speedrun_a_challenge(self):
        # (the Challenges page's Speedrun line times the next adventure; given up as the others)
        host = FakeHost(in_adventure=False)
        m = menu.build(host, new_quest=True)
        m.page.cursor = len(m.page.items) - 1
        m.activate()                                                     # (Difficulty confirmed: the challenges)
        line = next(item for item in m.page.items if item.text() == "Speedrun")
        self.assertEqual(line.kind, "toggle")
        line.activate(m)
        self.assertTrue(host.settings["next"]["speedrun"])
        host.game_rules.play("0123abcd", True, host.settings)
        host.speedrun.play(True)
        host.in_adventure = lambda: True
        m = menu.build(host)
        self.assertEqual(m.page.recap, "Rules changed: Speedrun")
        m.page.cursor = [item.text() for item in m.page.items].index("Challenges")
        m.activate()
        m.page.cursor = 6
        self.assertEqual(m.page.item.value(), "Active")
        m.activate()
        m.move(-1)
        m.activate()                                                     # (given up: Yes)
        self.assertEqual(m.page.item.value(), "Given up")
        self.assertIsNone(host.speedrun.run())                           # (its timer gone)
        self.assertTrue(host.game_rules.data["speedrun"]["abandoned"])
        self.assertEqual(menu.build(host).page.recap, "")

    def test_the_normal_game_shows_only_its_timer(self):
        host = FakeHost(in_adventure=False)
        host.settings["play"].update(mode="normal", speedrun=True)
        settings._as_normal(host.settings)
        host.game_rules.normal = True
        host.game_rules.play("0123abcd", True, host.settings)
        host.speedrun.play(True)
        host.in_adventure = lambda: True
        main = menu.build(host).page
        self.assertNotIn("Challenges", [item.text() for item in main.items])
        self.assertEqual(main.recap, "Rules changed: Speedrun")

    def test_new_game_panel(self):
        # (a new game: its pages one after another, each confirmed, back to the one before; the rules of the
        # adventure about to begin, even when one is played: the Japanese version begins it before)
        host = FakeHost(in_adventure=True)
        m = menu.build(host, new_quest=True)
        titles = []
        for n in range(3):
            titles.append(language.text(m.page.title))
            self.assertEqual([item.text() for item in m.page.items[-3:]], ["", "Back", "Confirm"])     # (a line apart from the settings)
            self.assertEqual(m.page.item.text(), "Confirm")              # (Enter goes on)
            if n == 0:
                self.assertEqual(m.page.items[8].text(), "Cheats")        # (turned on there, for good)
            if n == 1:
                self.assertEqual(m.page.items[0].kind, "toggle")        # (challenges to choose, not to give up)
            if n == 2:
                self.assertEqual([i.text() for i in m.page.items[:3]], ["Safety", "", "Randomizer mode"])     # (Safety apart, at the top)
                m.change(-1)                                              # (left: Back)
                self.assertEqual(m.page.item.text(), "Back")
                m.activate()
                self.assertEqual(language.text(m.page.title), "Challenges 2/3")
                self.assertTrue(m.back())                                 # (Esc: the one before too)
                self.assertEqual(language.text(m.page.title), "Difficulty 1/3")
                m.page.cursor = len(m.page.items) - 1
                m.activate()
                m.page.cursor = len(m.page.items) - 1
                m.activate()
                m.page.cursor = len(m.page.items) - 1
            m.activate()
        self.assertEqual(titles, ["Difficulty 1/3", "Challenges 2/3", "Randomizer 3/3"])
        self.assertIn(("resume",), host.calls)                          # (after the last: the game's name entry)
        self.assertTrue(m.full)                                           # (on the whole screen)
        first = menu.build(host, new_quest=True)
        self.assertTrue(first.back())                                     # (Esc on the first page: the game's title menu)
        self.assertIn(("new_game_back",), host.calls)
        host.calls.clear()
        first = menu.build(host, new_quest=True)
        first.page.cursor = len(first.page.items) - 2
        first.activate()                                                  # (its Back button: the same)
        self.assertEqual(host.calls, [("new_game_back",)])

    def test_text_and_battle_speeds(self):
        self.go("Display")
        item = next(i for i in self.menu.page.items if i.label == "display.text_speed")
        self.assertFalse(item.inactive())
        self.assertEqual([item.value_name(v) for v in item.values], ["Normal", "Fast", "Very fast", "Instant"])
        item.change(1)
        self.assertEqual(self.host.settings["display"]["text_speed"], "fast")
        self.menu.back()
        self.go("Controls")
        item = next(i for i in self.menu.page.items if i.label == "controls.battle_speed")
        self.assertEqual([item.value_name(v) for v in item.values], ["Normal", "Fast", "Very fast"])
        item.change(1)
        self.assertEqual(self.host.settings["speed"]["battle"], 2)

    def test_quit_and_title_ask_first(self):
        self.go("Quit the game")
        self.assertEqual(self.menu.popup.texts(), ["Yes", "No"])
        self.menu.activate()                                             # ("No")
        self.assertNotIn(("quit",), self.host.calls)
        self.go("Return to title screen")
        self.menu.move(1)
        self.menu.activate()
        self.assertIn(("back_to_title",), self.host.calls)

    def test_sound_sliders(self):
        self.go("Sound")
        self.assertEqual(self.texts(), ["General", "NES channels", "Pulse 1", "Pulse 2", "Triangle", "Noise", "Samples (DPCM)"])   # (all five)
        sound = self.host.settings["sound"]
        self.assertEqual(self.menu.page.item.value(), "80 %")
        self.menu.change(-1)                                             # (5 % a step, no list)
        self.assertIsNone(self.menu.popup)
        self.assertEqual((sound["volume"], sound["enabled"]), (75, True))
        self.menu.activate()                                             # (Enter: muted, the volume kept)
        self.assertEqual((sound["volume"], sound["enabled"]), (75, False))
        self.assertEqual(self.menu.page.item.value(), "Muted")
        self.menu.activate()
        self.assertTrue(sound["enabled"])
        for _ in range(30):
            self.menu.change(1)
        self.assertEqual(sound["volume"], 100)                           # (never past 100 %)
        self.go("Triangle")
        self.menu.change(-1)
        self.assertEqual(sound["triangle"], 95)
        self.menu.activate()
        self.assertFalse(sound["triangle_enabled"])
        self.menu.change(1)                                              # (a volume changed is heard again)
        self.assertEqual((sound["triangle"], sound["triangle_enabled"]), (100, True))

    def test_brightness_and_contrast_sliders(self):
        self.go("Display")
        self.go("Brightness")
        self.assertIsNone(self.menu.popup)
        self.menu.change(1)
        self.assertEqual(self.host.settings["display"]["brightness"], 1.05)
        self.assertEqual(self.menu.page.item.value(), "105 %")
        self.go("Contrast")
        self.menu.change(-1)
        self.assertEqual(self.host.settings["display"]["contrast"], 0.0)     # (never under 0 %)


    def test_randomizer(self):
        main = menu.build(FakeHost(in_adventure=False))
        main.page.cursor = [item.text() for item in main.page.items].index("Randomizer")
        main.activate()
        self.assertEqual(main.page.item.text(), "Randomizer mode")      # (Safety at the top, grayed with the mode off)
        self.assertTrue(main.page.items[0].inactive() and main.page.items[3].inactive())     # (the mode off: its settings grayed)
        main.activate()
        host_next = main.page.items[2].get()
        self.assertTrue(host_next)
        self.go("Randomizer")
        self.assertEqual(self.texts(), ["Adventure started without the randomizer"])

    def test_the_wheel_shows_a_long_pages_other_lines(self):
        self.go("Achievements")
        page = self.menu.page
        self.assertFalse(self.menu.scroll(1), "the whole page in sight (menu_view.py: fits)")
        page.fits, page.body = 10, len(page.items)
        self.assertTrue(self.menu.scroll(3))
        self.assertEqual((page.top, page.cursor), (3, 3))                 # (the cursor among the lines in sight)
        self.menu.scroll(100)
        self.assertEqual((page.top, page.cursor), (len(page.items) - 10, len(page.items) - 10))

    def test_history(self):
        self.go("History")
        self.assertEqual([item.value() for item in self.menu.page.items], ["1", "1"])
        self.go("Battles")
        self.assertEqual((self.texts(), self.menu.page.item.value()), (["enemy.00"], "Victory"))
        self.menu.activate()
        self.assertEqual(self.menu.popup.texts(), ["Battle replay", "Its messages"])
        self.menu.activate()
        self.assertEqual(self.host.calls[-1][0], "start_replay")


class EditTest(unittest.TestCase):
    """The edit mode (editing.py): a text typed in at its cursor, a new line, kept or not; written in a language file as
    the port writes it."""

    def test_text_edit(self):
        kept = []
        edit = menu.TextEdit("edit.title", "Bonjour", kept.append)
        edit.type(" !")
        edit.key("HOME")
        edit.type("«")
        edit.key("END")
        edit.key("BACKSPACE")
        edit.key("NEWLINE")
        edit.type("Ça va\r")
        self.assertEqual((edit.text, edit.cursor), ("«Bonjour \nÇa va", 15))
        edit.key("LEFT")
        edit.key("DELETE")
        self.assertEqual(edit.text, "«Bonjour \nÇa v")
        m = menu.Menu(menu.Page("menu.title", [menu.Item("menu.resume")]))
        m.edit = edit
        self.assertTrue(m.back())                                     # (Esc: the text left as it was)
        self.assertIsNone(m.edit)

    def test_language_file_written(self):
        from dw_pc import editing
        with tempfile.TemporaryDirectory() as folder:
            source = Path(editing.FOLDER) / "fr-fr.json"
            copy_ = Path(folder) / "fr-fr.json"
            copy_.write_text(source.read_text("utf-8"), "utf-8")
            self.assertEqual(editing.dumps(__import__("json").loads(source.read_text("utf-8"))), source.read_text("utf-8"))
            real, editing.FOLDER = editing.FOLDER, Path(folder)
            try:
                editing.write("fr-fr", "menus", "menu.resume", "Reprendre !")
                editing.write("fr-fr", "game", "dialog.01.00", "{enemy} ouvre les yeux.")
                self.assertEqual((editing.text("fr-fr", "menus", "menu.resume"), editing.text("fr-fr", "game", "dialog.01.00")),
                                 ("Reprendre !", "{enemy} ouvre les yeux."))
                self.assertTrue(editing.editable("fr-fr", "game"))
                with self.assertRaises(KeyError):
                    editing.write("fr-fr", "menus", "no.such.key", "x")
            finally:
                editing.FOLDER = real


if __name__ == "__main__":
    unittest.main()
