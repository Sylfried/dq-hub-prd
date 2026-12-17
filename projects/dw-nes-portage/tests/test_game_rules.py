"""The adventure's rules (game_rules.py: kept per adventure, locked, challenges given up), the cheats and challenges in the game
(rules.py, cheats.py: with the game, DW_ROM set): a level added through the game's LoadStats, an item refused (the cursed music,
"But nothing happened", the herb kept), a spell refused in a battle, an enemy in one blow, a first victory noted (progress.py:
its achievement), the hero dead with the permadeath challenge."""

import copy
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dw_pc import achievements, cheats, game_rules, progress, rules, script, settings  # noqa: E402


class AdventureRulesTest(unittest.TestCase):
    def test_kept_locked_and_given_up(self):
        with tempfile.TemporaryDirectory() as folder:
            s = copy.deepcopy(settings.DEFAULTS)
            s["next"] = {"lock": True, "challenges": ["no_magic", "permadeath"], "randomizer": {}}
            s["game"]["difficulty"] = 4
            s["game"].update(settings.difficulty_rates(4))
            r = game_rules.Rules(folder)
            r.play("0123abcd", True, s)
            self.assertEqual(s["next"]["challenges"], [])                  # (used: the next adventure starts without)
            s["game"]["exp_rate"] = 1.5
            r.sync(s, True)
            self.assertEqual(s["game"]["exp_rate"], 0.5)                   # (locked: back to the adventure's)
            r.abandon("no_magic")
            r.save()
            again = game_rules.Rules(folder)
            s2 = copy.deepcopy(settings.DEFAULTS)
            again.play("0123abcd", False, s2)
            self.assertEqual(s2["game"]["difficulty"], 4)
            self.assertEqual(again.challenges(), {"no_magic": "abandoned", "permadeath": "on"})
            again.finished(18)
            self.assertEqual(achievements.ends(again) & {"dragon_god", "hard_exp", "permadeath", "no_magic", "low_level", "no_death"},
                             {"dragon_god", "hard_exp", "permadeath", "low_level", "no_death"})
            s2["cheats"]["one_shot"] = True
            again.sync(s2, True)
            self.assertEqual(achievements.ends(again), set())             # (a cheat: nothing at the end)

    def test_points(self):
        self.assertEqual(len(achievements.LIST), len(achievements.POINTS))
        self.assertEqual(achievements.TOTAL, 1285)          # (the hub's prices: hub/bonus.py)


@unittest.skipUnless(os.environ.get("DW_ROM"), "DW_ROM not set")
class InGameTest(unittest.TestCase):
    def test_cheats_and_challenges(self):
        from dw_pc import game, rom
        from dw_pc.core import nes
        machine = nes.NES(rom.load(os.environ["DW_ROM"]))
        game.install_idle_skip(machine)
        with tempfile.TemporaryDirectory() as folder:
            s = copy.deepcopy(settings.DEFAULTS)
            adventure = game_rules.Rules(folder)
            the_rules = rules.Rules(machine, s, adventure)
            seen = progress.Progress(machine, Path(folder) / "progress.json")
            done = cheats.Cheats(machine, the_rules)
            unlocked = []
            seen.on_unlock, seen.paused = unlocked.append, lambda: any(s["cheats"].values())
            waiting, fight = [], [None]
            script.chain(machine, cheats.CHECK_INPUTS, lambda cpu: waiting.append(1) and False)

            def start_fight(cpu):                     # (a fight where the hero stands: the game's InitFight, as a random one)
                if fight[0] is None:
                    return False
                fight[0], routine = None, script.Routine()
                routine.load_a(start_fight.enemy)
                return routine.call(0xE4DF).jump(cheats.CHECK_INPUTS).run(machine, 0x07E8)
            script.chain(machine, cheats.CHECK_INPUTS, start_fight)

            def run(frames):
                for _ in range(frames):
                    machine.run_frame()
                    the_rules.frame()
                    seen.frame()

            def press(buttons):
                for button, after in buttons:
                    machine.buttons = button
                    run(4)
                    machine.buttons = 0
                    run(after)

            def control():
                for _ in range(80):
                    waiting.clear()
                    run(5)
                    if waiting:
                        return True
                    press([(nes.A, 20)])
                return False

            def battle(enemy):
                start_fight.enemy, fight[0] = enemy, True
                run(210)

            ram = machine.ram
            press([(0, 900)])
            press([(nes.START, 70), (nes.A, 70), (nes.A, 70)] + [(nes.A, 10)] * 3 + [(nes.DOWN, 10)] * 5          # (as test_adventures)
                  + [(nes.RIGHT, 10), (nes.A, 10)] + [(nes.RIGHT, 10)] * 6 + [(nes.A, 70), (nes.A, 40)] + [(0, 300)])
            adventure.play("0123abcd", True, s)
            self.assertTrue(control())
            done.add_levels(5)
            run(20)
            self.assertEqual((ram[cheats.LEVEL], ram[0xCE]), (6, 0x03))    # (LoadStats: level 6, HEAL and HURT)
            adventure.data["challenges"]["no_items"] = "on"
            done.add_item("herb")
            heard = set(seen.musics)
            press([(nes.A, 30), (nes.DOWN, 10), (nes.RIGHT, 10), (nes.A, 40), (nes.A, 200)])
            self.assertEqual((ram[cheats.HERBS], set(seen.musics) - heard), (1, {0x17}))
            self.assertTrue(control())
            battle(0)
            press([(nes.A, 120)] * 6)
            self.assertEqual((seen.facts["defeated"], unlocked), ({0}, ["first_victory"]))
            self.assertTrue(control())
            adventure.data["challenges"]["no_magic"] = "on"
            battle(0x0C)
            ram[cheats.MAGIC_POINTS] = 10
            press([(nes.RIGHT, 20), (nes.A, 60), (nes.A, 200)])
            self.assertEqual(ram[cheats.MAGIC_POINTS], 10)                  # (refused: no MP spent)
            s["cheats"]["one_shot"] = True
            press([(nes.LEFT, 20), (nes.A, 200)])
            self.assertEqual(machine.ram[0x00], 0xFF)
            self.assertTrue(control())
            self.assertEqual(seen.facts["defeated"], {0})                  # (a cheat on: not noted)
            s["cheats"]["one_shot"] = False
            adventure.data["challenges"]["permadeath"] = "on"
            ram[cheats.HIT_POINTS] = 1
            battle(0x22)
            for _ in range(40):
                press([(nes.A, 60)])
                if the_rules.dead:
                    break
            self.assertTrue(the_rules.dead)
            self.assertEqual(adventure.data["deaths"], 1)

    def test_history_and_a_battle_replayed(self):
        from dw_pc import adventures, game, history, rom
        from dw_pc.core import nes
        machine = nes.NES(rom.load(os.environ["DW_ROM"]))
        game.install_idle_skip(machine)
        with tempfile.TemporaryDirectory() as folder:
            past = history.History(machine, Path(folder) / "history")
            waiting = []
            script.chain(machine, cheats.CHECK_INPUTS, lambda cpu: waiting.append(1) and False)
            fight = [0x00]

            def start_fight(cpu):
                if fight[0] is None or not waiting:
                    return False
                routine, fight[0] = script.Routine(), None
                machine.ram[cheats.HIT_POINTS] = 200                       # (the hero cannot fall)
                routine.load_a(0x00)
                return routine.call(0xE4DF).jump(cheats.CHECK_INPUTS).run(machine, 0x07E8)
            script.chain(machine, cheats.CHECK_INPUTS, start_fight)

            def press(buttons, record=True):
                for button, after in buttons:
                    for frame in range(4 + after):
                        machine.buttons = button if frame < 4 else 0
                        machine.run_frame()
                        past.frame(machine.buttons)
            press([(0, 900)])
            press([(nes.START, 70), (nes.A, 70), (nes.A, 70)] + [(nes.A, 10)] * 3 + [(nes.DOWN, 10)] * 5
                  + [(nes.RIGHT, 10), (nes.A, 10)] + [(nes.RIGHT, 10)] * 6 + [(nes.A, 70), (nes.A, 40)] + [(0, 300)])
            press([(nes.A, 40)] * 90)                                       # (the king's words, then the fight, won or not)
            self.assertIn("Descendant of Erdrick", " ".join(d["text"] for d in past.dialogs))
            battle = past.battles[-1]
            self.assertEqual((battle["enemy"], battle["result"], battle["messages"][0]), (0x00, "victory", "A Slime draws near!"))
            ram = machine.ram
            after = bytes(ram[0xBA:0xC7])                                   # (experience, gold, items, HP...)
            machine.set_state(adventures.keep_logs(history.decode(past.battle_state(battle)), machine.prg_ram))
            past.paused = lambda: True
            for buttons in history.frames(battle["buttons"]):
                machine.buttons = buttons
                machine.run_frame()
            self.assertEqual(bytes(ram[0xBA:0xC7]), after)                  # (the same battle again, to the end)
            past.save()                                                      # (each adventure its own history)
            past.use(Path(folder) / "other" / "history")
            self.assertEqual((past.dialogs, past.battles), ([], []))
            past.use(Path(folder) / "history")
            self.assertEqual(past.battles[-1]["id"], battle["id"])
            past.use(None)                                                   # (no adventure: nothing kept)
            past.dialogs.append({"t": 0, "text": "x"})
            past.changed = True
            self.assertFalse(past.save())


    def test_randomizer_rules(self):
        """Its rules on made-up tables: reversed shops, none keeping its own list; drawn shops, what
        they did not sell first, never Erdrick's equipment; drawn chests, each important item once."""
        from dw_pc import randomizer as R
        lists = [[0, 1], [2, 3, 4], [0, 1], [5, 7], [8, 9], [10, 11], [12, 14], [0x11, 0x13, 0x15, 0x16], [0x11, 0x13], [0x11, 0x13], [0x15], [0x16]]
        _, out = R.tables({"seed": 1, "shops": 1}, [], lists)
        self.assertTrue(all(sorted(a) != sorted(b) for a, b in zip(lists, out)))
        _, out = R.tables({"seed": 1, "shops": 2}, [], lists)
        self.assertFalse(set(R.ERDRICK_EQUIPMENT) & {x for shop in out for x in shop})
        self.assertEqual((len(out[7]), set(out[3]) & {5, 7}), (3, set()))        # (one that sold all its tools: one less)
        contents = [R.HERB] * 20 + [R.KEY, *R.QUEST, *R.UNIQUE, R.TORCH, R.WINGS, R.BELT, R.GOLD[0]]
        for safety in (True, False):
            out, _ = R.tables({"seed": 4, "items": 2, "safety": safety}, contents, lists)
            self.assertEqual(sorted(c for c in out if c in (*R.QUEST, *R.UNIQUE)), sorted((*R.QUEST, *R.UNIQUE)))

    def test_randomizer_tables(self):
        from dw_pc import game, randomizer, rom
        from dw_pc.core import nes
        machine = nes.NES(rom.load(os.environ["DW_ROM"]))
        game.install_idle_skip(machine)
        r = randomizer.Randomizer(machine)
        chests = lambda: [machine.mapper.prg_banks[1][0x1DCD + 4 * i + 3] for i in range(randomizer.CHESTS)]     # noqa: E731
        before = chests()
        r.set({"seed": 7, "items": 1, "safety": True, "shops": 1, "spell_levels": 1, "spell_order": 1})
        r.apply()
        after = chests()
        self.assertEqual(sorted(before), sorted(after))                    # (shuffled: the same contents)
        self.assertNotEqual(before, after)
        for i, c in enumerate(before):
            if c in randomizer.NEEDED or i == randomizer.THRONE_KEY:
                self.assertEqual(after[i], c)                              # (Safety: what the quest needs stays)
        shops = bytes(machine.mapper.prg_banks[0][0x1991:0x1991 + 6])
        self.assertEqual(shops, bytes((2, 3, 4, 0x0A, 0x0B, 0x0C)))           # (reversed: Kol sells Rimuldar's)
        stats = machine.mapper.prg_banks[1]
        known = [stats[0x20CD + 6 * (lv - 1) + 4] << 8 | stats[0x20CD + 6 * (lv - 1) + 5] for lv in range(1, 31)]
        self.assertEqual(bin(known[-1]).count("1"), 10)                    # (every spell at level 30)
        levels = [machine.mapper.prg_banks[3][0x2AE9 + 4 * k] for k in range(10)]
        self.assertEqual([lv for lv in range(1, 31) if known[lv - 1] != (known[lv - 2] if lv > 1 else 0)], levels)
        self.assertEqual(r.set({}), {})                                    # (another adventure: none)
        self.assertEqual(randomizer.modes({"items": 2, "spell_order": 1}), {"items", "spells"})


if __name__ == "__main__":
    unittest.main()
