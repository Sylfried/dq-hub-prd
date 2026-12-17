"""Rules of the game (no game needed: the hooks on a fake console): Normal changes nothing, the other settings act where the game
decides. Checked with the game too (encounters, a battle won with x1.5 experience: 300 shown and added)."""

import copy
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dw_pc import rules, settings  # noqa: E402


class RulesTest(unittest.TestCase):
    def setUp(self):
        self.settings = copy.deepcopy(settings.DEFAULTS)
        self.cpu = SimpleNamespace(hooks={}, a=0, pc=0)
        self.machine = SimpleNamespace(cpu=self.cpu, ram=bytearray(0x800))
        self.rules = rules.Rules(self.machine, self.settings)
        self.rules.random.seed(1)

    def hook(self, address):
        self.cpu.pc = address
        return self.cpu.hooks[address](self.cpu)

    def test_normal_changes_nothing(self):
        ram = self.machine.ram
        ram[0], ram[rules.RAND_NUM], self.cpu.a = 200, 0x10, 0x0F
        for address in (rules.CHK_FIGHT, rules.EXP_SHOWN, rules.EXP_ADDED, rules.GOLD_SHOWN, rules.GOLD_ADDED, rules.DO_LEVEL_UP):
            self.assertFalse(self.hook(address))
            self.assertEqual(self.cpu.pc, address)
        self.assertEqual(ram[0], 200)

    def test_no_random_encounter(self):
        self.settings["game"]["encounters"] = False
        self.machine.ram[rules.RAND_NUM], self.cpu.a = 0x00, 0x0F          # (the game would start a fight)
        self.assertTrue(self.hook(rules.CHK_FIGHT))
        self.assertEqual(self.cpu.pc, rules.NO_FIGHT)

    def test_encounter_rate(self):
        def fights(rate):
            self.settings["game"]["encounter_rate"] = rate
            count = 0
            for value in range(256):
                for _ in range(20):
                    self.machine.ram[rules.RAND_NUM], self.cpu.a = value, 0x0F
                    taken = self.hook(rules.CHK_FIGHT)
                    fight = self.cpu.pc == rules.DO_RANDOM_FIGHT if taken else not value & 0x0F
                    count += fight
            return count / (256 * 20)
        self.assertAlmostEqual(fights(1.0), 1 / 16)
        self.assertAlmostEqual(fights(0.5), 0.5 / 16, delta=0.005)
        self.assertAlmostEqual(fights(1.5), 1.5 / 16, delta=0.005)

    def test_experience_and_gold(self):
        ram = self.machine.ram
        self.settings["game"]["exp_rate"] = 1.5
        ram[0], ram[1] = 200, 0
        ram[rules.EXP], ram[rules.EXP + 1] = 0xF0, 0x00
        self.hook(rules.EXP_SHOWN)
        self.assertEqual(ram[0] | ram[1] << 8, 300)                         # (shown by the game's message, 16 bits)
        self.assertTrue(self.hook(rules.EXP_ADDED))
        self.assertEqual(self.cpu.pc, rules.AFTER_EXP)
        self.assertEqual(ram[rules.EXP] | ram[rules.EXP + 1] << 8, 0xF0 + 300)
        self.settings["game"]["gold_rate"] = 0.5
        ram[0], ram[1] = 3, 0
        ram[rules.GOLD], ram[rules.GOLD + 1] = 0xFF, 0xFF
        self.hook(rules.GOLD_SHOWN)
        self.assertEqual(ram[0], 2)
        self.hook(rules.GOLD_ADDED)
        self.assertEqual(ram[rules.GOLD] | ram[rules.GOLD + 1] << 8, 0xFFFF)  # (at most 65535, as the game)

    def test_level_up_heal(self):
        ram = self.machine.ram
        ram[rules.HIT_POINTS], ram[rules.MAX_HP], ram[rules.MAGIC_POINTS], ram[rules.MAX_MP] = 3, 38, 0, 12
        self.hook(rules.DO_LEVEL_UP)
        self.assertEqual(ram[rules.HIT_POINTS], 3)
        self.settings["game"]["level_up_heal"] = True
        self.hook(rules.DO_LEVEL_UP)
        self.assertEqual((ram[rules.HIT_POINTS], ram[rules.MAGIC_POINTS]), (38, 12))


if __name__ == "__main__":
    unittest.main()
