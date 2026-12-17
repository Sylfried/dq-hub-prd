"""The speedrun's timer (no game needed: its hooks on a fake console): a new quest timed when chosen, real time counted, its key
moments, the end on the first button after the king's last dialog, the rules broken and an interrupted run. With
the games (DW_ROM, DW_ROM_JA): the hooks' addresses are the routines meant."""

import copy
import os
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dw_pc import game_rules, settings, speedrun  # noqa: E402


def fake_machine():
    banks = [object() for _ in range(4)]
    return SimpleNamespace(cpu=SimpleNamespace(hooks={}, a=0), ram=bytearray(0x800), prg_ram=bytearray(0x2000),
                           mapper=SimpleNamespace(prg_banks=banks, prg_slots=[banks[1], banks[3]]))


class SpeedrunTest(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.machine = fake_machine()
        self.rules = game_rules.Rules(self.folder.name)
        self.run = speedrun.Speedrun(self.machine, self.rules)
        self.ended = []
        self.run.on_end = self.ended.append
        self.settings = copy.deepcopy(settings.DEFAULTS)

    def tearDown(self):
        self.folder.cleanup()

    def play(self, game, new, timed=True):
        self.settings["next"]["speedrun"] = timed
        self.run.stop()
        self.rules.play(game, new, self.settings)
        self.run.play(new)

    def hook(self, address):
        self.assertFalse(self.machine.cpu.hooks[address](self.machine.cpu))      # (the game's code always goes on)

    def test_the_speedrun_option_times_every_new_adventure(self):
        # (the speedrun an option of the enhanced game as of the normal one)
        self.settings["play"]["speedrun"] = True
        self.play("0123abcd", True, timed=False)
        self.assertIsNotNone(self.rules.data["speedrun"])
        self.play("4567abcd", True, timed=False)
        self.assertIsNotNone(self.rules.data["speedrun"])
        self.settings["play"]["speedrun"] = False
        self.play("89ababcd", True, timed=False)
        self.assertIsNone(self.rules.data["speedrun"])

    def test_a_timed_run(self):
        self.play("0123abcd", True)
        self.assertFalse(self.settings["next"]["speedrun"])                      # (a challenge: chosen again for the next one)
        moments = []
        self.run.on_moment = lambda name, seconds, since: moments.append((seconds, since))
        facts = {"flags": {"player": 0x08, "mods": 0, "story": 0}, "owned": set(), "events": set()}
        self.run.tick(60.0)
        self.run.reach(None)                                                      # (what it did not known yet)
        self.run.reach(facts)
        self.run.tick(5.5)
        facts["owned"].add("item.10")
        self.run.reach(facts)
        self.run.reach(facts)                                                     # (each once)
        self.assertEqual(moments, [(60.0, 60.0), (65.5, 5.5)])
        self.hook(speedrun.PRESSED)                                              # (a button in a dialog: not the end yet)
        self.assertEqual(self.ended, [])
        self.hook(speedrun.KING_END)
        self.hook(speedrun.PRESSED)
        run = self.rules.data["speedrun"]
        self.assertEqual((run["end"], run["broken"], run["live"]), (65.5, [], False))
        self.assertEqual({n: m["time"] for n, m in run["moments"].items()}, {"leave_throne": 60.0, "silver_harp": 65.5})
        self.assertTrue(all(m["name"] and not m["name"].startswith("achievements.") for m in run["moments"].values()))
        self.assertEqual(self.ended, [run])
        self.run.tick(10.0)
        self.assertEqual(run["time"], 65.5)                                      # (over: the timer stops)
        self.assertEqual(speedrun.clock(65.5), "1:05.5")
        self.assertEqual(speedrun.clock(3725.25), "1:02:05.2")

    def test_a_run_begun_before_the_moments(self):
        self.play("0123abcd", True)
        run = self.rules.data["speedrun"]
        del run["moments"]
        self.run.reach({"flags": {"player": 0x08}})
        self.assertNotIn("moments", run)

    def test_the_moments_are_achievements(self):
        self.assertTrue(all(n in speedrun.KINDS and speedrun.KINDS[n][0] != "end" for n in speedrun.MOMENTS))

    def test_not_timed(self):
        self.play("0123abcd", True, timed=False)
        self.assertIsNone(self.rules.data["speedrun"])
        self.run.tick(5.0)
        self.hook(speedrun.KING_END)
        self.hook(speedrun.PRESSED)
        self.assertEqual(self.ended, [])

    def test_the_rules(self):
        self.play("0123abcd", True)
        self.run.follow(self.settings, False)
        self.assertEqual(self.rules.data["speedrun"]["broken"], [])
        self.settings["display"]["text_speed"] = "fast"
        self.settings["game"]["exp_rate"] = 1.5
        self.run.follow(self.settings, True)
        self.run.broke("savestate")
        self.run.broke("savestate")
        self.assertEqual(self.rules.data["speedrun"]["broken"], ["text_speed", "cheats", "difficulty", "savestate"])

    def test_interrupted(self):
        self.play("0123abcd", True)
        self.run.tick(10.0)
        self.play("0123abcd", False)                                             # (a reset, the same adventure continued)
        self.assertEqual(self.rules.data["speedrun"]["broken"], [])
        self.play("89abcdef", True, timed=False)                                 # (another adventure)
        self.run.tick(10.0)
        self.play("0123abcd", False)
        run = self.rules.data["speedrun"]
        self.assertEqual((run["time"], run["broken"], run["live"]), (10.0, ["interrupted"], True))
        later = speedrun.Speedrun(fake_machine(), self.rules)                     # (the port closed, opened again)
        self.run.stop()
        later.play(False)
        self.assertEqual(run["broken"], ["interrupted"])


@unittest.skipUnless(os.environ.get("DW_ROM") and os.environ.get("DW_ROM_JA"), "DW_ROM or DW_ROM_JA not set")
class WithTheGamesTest(unittest.TestCase):
    def test_the_hooks(self):
        from dw_pc import rom, versions
        us, jp = rom.load(os.environ["DW_ROM"]), rom.load(os.environ["DW_ROM_JA"])

        def us_at(bank, address, size):
            start = bank * 0x4000 + address - (0xC000 if address >= 0xC000 else 0x8000)
            return us.prg[start:start + size]

        def jp_at(address, size):
            return jp.prg[address - 0x8000:address - 0x8000 + size]
        # after DoDialogHiBlock $1B (the king's end): LDA PlayerFlags / AND #F_RTN_GWAELIN
        self.assertEqual(us_at(3, speedrun.KING_END - 4, 8).hex(), "20c5c71ba5df2902")
        self.assertEqual(jp_at(versions.CODE[speedrun.KING_END] - 4, 8).hex(), "2010c41ba5df2902")
        # TxtBtnPressed: JSR TxtClearArrow; the Japanese wait left: LDA #sfx_menu / JSR apu_play
        self.assertEqual(us_at(1, speedrun.PRESSED, 3).hex(), "2080ba")
        self.assertEqual(jp_at(versions.CODE[(speedrun.PRESSED_BANK, speedrun.PRESSED)], 5).hex(), "a9852031f4")


if __name__ == "__main__":
    unittest.main()
