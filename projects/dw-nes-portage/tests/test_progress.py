"""What the player has seen (no game needed: the hooks and the frame on a fake console): enemies, maps, the overworld's squares around
the hero, musics and sound effects, doors opened and chests picked up, the story's flags; kept from one session to the next; the
adventure played for the hub's maps (its doors and chests, the live file). With the game (DW_ROM set): a new quest
shows the throne room and plays the title's and the throne room's musics."""

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dw_pc import progress  # noqa: E402


def fake_machine():
    banks = [object() for _ in range(4)]
    return SimpleNamespace(cpu=SimpleNamespace(hooks={}, a=0), ram=bytearray(0x800), prg_ram=bytearray(0x2000),
                           mapper=SimpleNamespace(prg_banks=banks, prg_slots=[banks[0], banks[3]]))


class ProgressTest(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.path = Path(self.folder.name) / "progress.json"
        self.machine = fake_machine()
        self.seen = progress.Progress(self.machine, self.path)

    def tearDown(self):
        self.folder.cleanup()

    def hook(self, address, a, bank=None):
        machine = self.machine
        if bank is not None:
            machine.mapper.prg_slots[0] = machine.mapper.prg_banks[bank]
        machine.cpu.a = a
        self.assertFalse(machine.cpu.hooks[address](machine.cpu))          # (the game's code always goes on)

    def test_enemies_musics_and_sounds(self):
        self.hook(progress.INIT_FIGHT, 0x00)
        self.hook(progress.END_BOSS, 0x27, bank=0)
        self.hook(progress.END_BOSS, 0x27, bank=2)                          # (another bank's code at that address)
        self.hook(progress.INIT_MUSIC, 0x05, bank=1)
        self.hook(progress.INIT_MUSIC, 0x85, bank=1)
        self.hook(progress.INIT_MUSIC, 0x06, bank=0)
        self.assertEqual((self.seen.enemies, self.seen.musics, self.seen.sounds), ({0x00, 0x27}, {0x05}, {0x85}))

    def test_the_normal_game_notes_nothing(self):
        """The normal game gives nothing to the bonus (no enemy, map or music seen, no achievement)."""
        self.seen.off = True
        self.hook(progress.INIT_FIGHT, 0x00)
        self.hook(progress.INIT_MUSIC, 0x05, bank=1)
        self.machine.ram[progress.MAP_NUMBER], self.machine.ram[progress.CHAR_X] = 1, 43
        self.seen.adventure(None, new=True)
        for _ in range(progress.CHECK_EVERY):
            self.seen.frame()
        self.assertEqual((self.seen.enemies, self.seen.musics, self.seen.maps, self.seen.unlocked, self.seen.changed), (set(), set(), set(), {}, False))
        self.assertIsNone(self.seen.adventure_record())
        self.machine.ram[progress.FLAGS["player"]] = 0x08                    # (timed: its own facts, for the speedrun's key moments)
        self.seen.adventure(None, new=True, timed=True)
        for _ in range(progress.CHECK_EVERY):
            self.seen.frame()
        self.assertEqual((self.seen.mine["flags"]["player"], self.seen.facts["flags"]["player"], self.seen.flags["player"], self.seen.unlocked, self.seen.changed),
                         (0x08, 0, 0, {}, False))

    def test_maps_world_doors_and_chests(self):
        ram, cart = self.machine.ram, self.machine.prg_ram
        self.seen.frame()                                                    # (the title screen: no map)
        self.assertEqual(self.seen.maps, set())
        ram[progress.MAP_NUMBER], ram[progress.CHAR_X], ram[progress.CHAR_Y] = 1, 43, 43
        self.seen.frame()
        self.assertEqual(self.seen.maps, {1})
        self.assertTrue(self.seen.seen(43 - 5, 43) and self.seen.seen(43 + 3, 43 + 4) and self.seen.seen(43, 43 + 5))     # (5 blocks around him)
        self.assertFalse(self.seen.seen(43 + 6, 43) or self.seen.seen(43 + 4, 43 + 4) or self.seen.seen(43, 43 - 6))
        ram[progress.CHAR_X], ram[progress.CHAR_Y] = 2, 118                 # (an edge: only the squares of the map)
        self.seen.frame()
        self.assertTrue(self.seen.seen(0, 119))
        ram[progress.MAP_NUMBER] = 4
        cart[progress.TREASURES], cart[progress.TREASURES + 1] = 1, 13
        cart[progress.DOORS + 2], cart[progress.DOORS + 3] = 4, 6
        self.seen.frame()
        self.assertEqual((self.seen.maps, self.seen.chests, self.seen.doors), ({1, 4}, {(4, 1, 13)}, {(4, 4, 6)}))
        ram[progress.MAP_NUMBER] = 1                                         # (another map, the lists not cleared yet: not its)
        self.seen.frame()
        self.assertEqual((self.seen.chests, self.seen.doors), ({(4, 1, 13)}, {(4, 4, 6)}))
        self.assertFalse(self.seen.seen(60, 60))

    def test_a_curse_lifted_and_a_battle_won_by_a_thread(self):
        """A curse lifted (the same adventure, no state loaded since), a battle won with 1 HP; the Dragonlord
        without Erdrick's Sword."""
        from dw_pc import achievements
        ram = self.machine.ram
        ram[progress.MAP_NUMBER] = 1
        ram[progress.FLAGS["mods"]] = progress.CURSED
        for _ in range(progress.CHECK_EVERY):
            self.seen.frame()
        self.seen.loaded()                                                  # (a state loaded: not lifted)
        ram[progress.FLAGS["mods"]] = 0
        for _ in range(progress.CHECK_EVERY):
            self.seen.frame()
        self.assertNotIn("uncursed", self.seen.facts["events"])
        ram[progress.FLAGS["mods"]] = progress.CURSED
        for _ in range(2 * progress.CHECK_EVERY):
            self.seen.frame()
        ram[progress.FLAGS["mods"]] = 0
        for _ in range(progress.CHECK_EVERY):
            self.seen.frame()
        self.assertIn("uncursed", self.seen.facts["events"])
        ram[progress.HIT_POINTS], ram[progress.EN_NUMBER] = 1, 0
        self.hook(progress.ENEMY_DEFEATED, 0)
        self.assertIn("by_a_thread", self.seen.facts["events"])
        rules = SimpleNamespace(locked_difficulty=lambda: None, challenges=lambda: {}, randomizer_modes=lambda: set(), deaths=lambda: 1,
                                level_at_end=lambda: 30, played=lambda: 99999)
        self.assertEqual((achievements.ends(rules, 7), achievements.ends(rules, 6)), (set(), {"no_erdrick_sword"}))

    def test_the_play_time(self):
        path = Path(self.folder.name) / "play_time.json"
        clock = progress.PlayTime(path)
        clock.add(0.5)
        clock.add(30)                                                       # (a long stall: a second)
        self.assertFalse(clock.save(), "not yet")
        self.assertTrue(clock.save(force=True))
        self.assertEqual(progress.PlayTime(path).seconds, 1.5)

    def test_the_adventure_for_the_hubs_maps(self):
        """The adventure's doors and chests opened, its maps and overworld explored, kept in its record (the hub's maps show a
        save's adventure); the story's flags ever set (cheats or not)."""
        ram, cart = self.machine.ram, self.machine.prg_ram
        self.seen.cheated = lambda: True
        self.seen.adventure(None, True)
        ram[progress.MAP_NUMBER], ram[progress.FLAGS["mods"]] = 4, 0x08
        cart[progress.TREASURES], cart[progress.TREASURES + 1] = 1, 13
        for _ in range(progress.CHECK_EVERY):
            self.seen.frame()
        ram[progress.MAP_NUMBER], ram[progress.CHAR_X], ram[progress.CHAR_Y] = 1, 20, 20
        self.seen.frame()
        self.assertEqual((self.seen.flags["mods"], self.seen.facts["flags"]["mods"]), (0x08, 0), "cheated: the map's flags only")
        record = self.seen.adventure_record()
        self.assertEqual((record["opened"], record["explored"]["maps"]), ({"doors": [], "chests": [[4, 1, 13]]}, [1, 4]))
        self.seen.adventure(None, True)                                     # (another adventure: none opened, none explored)
        self.assertEqual((self.seen.opened["chests"], self.seen.explored["maps"]), (set(), set()))
        self.seen.adventure(record, False)                                  # (the first one again: its own)
        n = 20 * progress.WORLD + 20
        self.assertEqual((self.seen.opened["chests"], self.seen.explored["maps"], bool(self.seen.explored["world"][n >> 3] & (0x80 >> (n & 7)))),
                         ({(4, 1, 13)}, {1, 4}, True))
        self.seen.save()
        self.assertEqual(progress.Progress(fake_machine(), self.path).flags["mods"], 0x08, "kept")

    def test_when_the_adventure_did_things(self):
        """The hub's journal: when each of an adventure's items, flags and maps first came, kept in its
        record; an adventure kept before: none for what it held then."""
        ram = self.machine.ram
        self.seen.adventure(None, True)
        ram[progress.MAP_NUMBER], ram[progress.FLAGS["player"]], ram[progress.BAG] = 9, 0x08, 0x0A     # (Garinham, the throne room left, the harp)
        for _ in range(progress.CHECK_EVERY):
            self.seen.frame()
        times = self.seen.adventure_record()["times"]
        self.assertEqual(sorted(times), ["flags.player.8", "maps.9", "owned.item.10"])
        self.seen.adventure({"facts": {}, "times": {"maps.9": 5}}, False)
        self.assertEqual(self.seen.times, {"maps.9": 5}, "kept")
        self.seen.adventure(None, False)                                    # (an adventure kept before: what it holds, undated)
        for _ in range(progress.CHECK_EVERY):
            self.seen.frame()
        self.assertEqual(self.seen.times, {})

    def test_kept_from_one_session_to_the_next(self):
        self.hook(progress.INIT_FIGHT, 0x18)
        ram = self.machine.ram
        ram[progress.MAP_NUMBER], ram[progress.CHAR_X], ram[progress.CHAR_Y] = 1, 10, 10
        self.seen.frame()
        self.assertTrue(self.seen.save())
        self.assertFalse(self.seen.save())                                  # (nothing new)
        data = json.loads(self.path.read_text("utf-8"))
        self.assertEqual((data["enemies"], data["maps"]), ([0x18], [1]))
        again = progress.Progress(fake_machine(), self.path)
        self.assertEqual((again.enemies, again.maps, again.seen(10, 10), again.seen(30, 30)), ({0x18}, {1}, True, False))
        self.path.write_text("not json", "utf-8")
        self.assertEqual(progress.Progress(fake_machine(), self.path).enemies, set())

    def test_achievements_and_the_hubs_reset(self):
        ram = self.machine.ram
        ram[progress.EN_NUMBER], ram[progress.MAP_NUMBER] = 0x10, 1
        unlocked = []
        self.seen.on_unlock = unlocked.append
        self.seen.adventure(None, True)
        self.hook(progress.ENEMY_DEFEATED, 0)
        self.assertEqual(unlocked, ["first_victory", "metal_slime"])
        ram[progress.LEVEL] = 12
        for _ in range(progress.CHECK_EVERY):
            self.seen.frame()
        self.assertIn("level_10", unlocked)
        self.seen.paused = lambda: True                                     # (a battle replayed: nothing noted)
        ram[progress.LEVEL] = 30
        for _ in range(progress.CHECK_EVERY):
            self.seen.frame()
        self.assertNotIn("level_30", unlocked)
        self.seen.paused = lambda: False
        self.assertTrue(self.seen.save())
        self.assertIn("first_victory", json.loads(self.path.read_text("utf-8"))["achievements"])
        self.path.write_text(json.dumps({"format": 1, "reset": 5.0}), "utf-8")    # (the hub's reset)
        self.seen.changed = True
        self.assertFalse(self.seen.save())
        self.assertEqual((self.seen.unlocked, self.seen.facts["defeated"], self.seen.reset_mark), ({}, set(), 5.0))

    def test_a_cheat_used_no_points(self):
        """An adventure where a cheat was used: what it reaches is unlocked without points (its card as one done again),
        the progression's facts untouched; unlocked later without cheats, it gives them."""
        ram = self.machine.ram
        ram[progress.MAP_NUMBER], ram[progress.LEVEL] = 1, 12
        unlocked, again = [], []
        self.seen.on_unlock, self.seen.on_again = unlocked.append, again.append
        self.seen.cheated = lambda: True
        self.seen.adventure(None, True)
        for _ in range(progress.CHECK_EVERY):
            self.seen.frame()
        self.assertEqual((unlocked, again, list(self.seen.unearned), self.seen.facts["level"]), ([], ["level_10"], ["level_10"], 0))
        self.assertTrue(self.seen.save())
        self.assertEqual(list(progress.Progress(fake_machine(), self.path).unearned), ["level_10"], "kept")
        self.seen.cheated = lambda: False                                   # (another adventure, without cheats)
        self.seen.adventure(None, True)
        for _ in range(progress.CHECK_EVERY):
            self.seen.frame()
        self.assertEqual((unlocked, self.seen.unearned), (["level_10"], {}))

    def test_nothing_retroactive(self):
        """What a quest or a savestate held when it was loaded unlocks nothing; what is reached then does, and an enemy defeated
        again too."""
        ram = self.machine.ram
        unlocked, again = [], []
        self.seen.on_unlock, self.seen.on_again = unlocked.append, again.append

        def frames():
            for _ in range(progress.CHECK_EVERY):
                self.seen.frame()
        ram[progress.MAP_NUMBER], ram[progress.LEVEL], ram[progress.KEYS] = 1, 12, 1
        self.seen.adventure({"facts": {"events": ["victory"]}, "done": []}, False)
        frames()
        self.assertEqual((unlocked, again), ([], []))
        self.hook(progress.ENEMY_DEFEATED, 0)
        ram[progress.LEVEL] = 20
        frames()
        self.assertEqual(unlocked, ["first_victory", "level_20"])
        ram[progress.LEVEL] = 30
        self.seen.loaded()                                                  # (a savestate further on)
        frames()
        self.assertEqual(unlocked, ["first_victory", "level_20"])
        ram[progress.BAG] = 0x0A
        frames()
        self.assertEqual((unlocked[2:], again), (["silver_harp"], []))

    def test_done_again_in_an_adventure(self):
        """An achievement unlocked before, reached again by the adventure played: on_again, once in that adventure; what the
        adventure did kept with it (its record); an adventure kept before this was: what it holds counts as done."""
        ram = self.machine.ram
        ram[progress.EN_NUMBER], ram[progress.MAP_NUMBER] = 0x00, 1
        unlocked, again = [], []
        self.seen.on_unlock, self.seen.on_again = unlocked.append, again.append
        self.seen.adventure(None, True)                                     # (a new quest)
        self.hook(progress.ENEMY_DEFEATED, 0)
        self.hook(progress.ENEMY_DEFEATED, 0)
        self.assertEqual((unlocked, again), (["first_victory"], []))
        record = self.seen.adventure_record()
        self.assertEqual(record["done"], ["first_victory"])
        self.assertIsNone(self.seen.adventure_record(), "nothing new: nothing to keep")
        self.seen.adventure(None, True)                                     # (another new quest: done again)
        self.hook(progress.ENEMY_DEFEATED, 0)
        self.hook(progress.ENEMY_DEFEATED, 0)
        self.assertEqual((unlocked, again), (["first_victory"], ["first_victory"]))
        self.seen.adventure(record, False)                                  # (the first one continued: done already)
        self.hook(progress.ENEMY_DEFEATED, 0)
        self.assertEqual(again, ["first_victory"])
        for _ in range(2 * progress.CHECK_EVERY):                           # (the key: unlocked, then again elsewhere)
            self.seen.frame()
            ram[progress.KEYS] = self.seen.priming is None
        self.assertEqual(unlocked, ["first_victory", "magic_key"])
        self.seen.adventure(None, False)                                    # (an adventure kept before: what it holds is done)
        for _ in range(progress.CHECK_EVERY):
            self.seen.frame()
        self.hook(progress.ENEMY_DEFEATED, 0)
        self.assertEqual(again, ["first_victory"])
        self.seen.adventure(None, True)
        for _ in range(progress.CHECK_EVERY):
            self.seen.frame()
        self.assertEqual(again, ["first_victory", "magic_key"])


@unittest.skipUnless(os.environ.get("DW_ROM"), "DW_ROM not set")
class ProgressGameTest(unittest.TestCase):
    def test_a_new_quest(self):
        from dw_pc import game, rom
        from dw_pc.core import nes
        machine = nes.NES(rom.load(os.environ["DW_ROM"]))
        game.install_idle_skip(machine)
        with tempfile.TemporaryDirectory() as folder:
            seen = progress.Progress(machine, Path(folder) / "progress.json")

            def press(buttons):
                for button, after in buttons:
                    machine.buttons = button
                    for _ in range(4):
                        machine.run_frame()
                        seen.frame()
                    machine.buttons = 0
                    for _ in range(after):
                        machine.run_frame()
                        seen.frame()

            press([(0, 900)])
            press([(nes.START, 70), (nes.A, 70), (nes.A, 70)] + [(nes.A, 10)] * 3 + [(nes.DOWN, 10)] * 5          # (as test_adventures)
                  + [(nes.RIGHT, 10), (nes.A, 10)] + [(nes.RIGHT, 10)] * 6 + [(nes.A, 70), (nes.A, 40)] + [(0, 300)])
            self.assertIn(5, seen.maps)                                     # (the throne room)
            self.assertTrue({0x01, 0x02} <= seen.musics, seen.musics)        # (the title's, the throne room's)
            self.assertEqual(seen.enemies, set())


if __name__ == "__main__":
    unittest.main()
