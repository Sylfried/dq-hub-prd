"""The debug mode (dw_pc/debug.py), with the game (DW_ROM set): the hero put on another map, a battle started where he
is, his level and items changed, the pause and the frames one by one."""

import os
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("PYGLET_HEADLESS", "1")


@unittest.skipUnless(os.environ.get("DW_ROM"), "DW_ROM not set")
class DebugTest(unittest.TestCase):
    def play(self, rom_path):
        from dw_pc import cheats, debug, game, rom
        from dw_pc.core import nes
        machine = nes.NES(rom.load(rom_path))
        game.install_idle_skip(machine)
        debug.Debug._serve = lambda self: None
        done = cheats.Cheats(machine, SimpleNamespace(forced=None))
        window = SimpleNamespace(machine=machine, cheats=done, pacer=SimpleNamespace(reset=lambda: None), japanese=False, in_adventure=lambda: True,
                                 history=SimpleNamespace(battle=None), translation=SimpleNamespace(name=str))
        return machine, window, debug.Debug(window), nes

    def test_map_battle_and_hero(self):
        machine, window, d, nes = self.play(os.environ["DW_ROM"])

        def frames(count, button=0):
            for _ in range(count):
                machine.buttons = button
                machine.run_frame()
        frames(900)
        for button, after in ([(nes.START, 70), (nes.A, 70), (nes.A, 70)] + [(nes.A, 10)] * 3 + [(nes.DOWN, 10)] * 5 + [(nes.RIGHT, 10), (nes.A, 10)]
                              + [(nes.RIGHT, 10)] * 6 + [(nes.A, 70), (nes.A, 40)] + [(nes.A, 60)] * 30):          # (as test_progress: a new quest, the king's speech)
            frames(4, button)
            frames(after)
        ram = machine.ram
        self.assertEqual(ram[0x45], 5)
        for button, after in [(nes.B, 60)] * 4:                             # (the hero waits for the player)
            frames(4, button)
            frames(after)
        d.go(9)
        frames(300)
        self.assertEqual((ram[0x45], ram[0x3A], ram[0x3B]), (9, 0, 14))
        before = ram[0x3A]
        frames(40, nes.RIGHT)
        frames(20)
        self.assertNotEqual((ram[0x3A], ram[0x3B]), (before, 14), "he walks there")
        self.assertEqual(ram[0x45], 9)
        d.set_hero("level", 10)
        d.set_hero("bag.3", 8)
        d.set_hero("weapon", 7)
        frames(30)
        self.assertEqual((ram[0xC7], ram[0xC2] >> 4, d.state()["equipment"]["weapon"], d.state()["bag"][3]), (10, 8, 7, 8))
        d.fight(0x10)
        frames(400)
        self.assertEqual(ram[0xE0], 0x10)
        with self.assertRaises(ValueError):
            d.go(40)
        self.assertEqual(d.gate(3), 3)
        d.step(2)
        self.assertEqual((d.paused, d.gate(3), d.gate(3)), (True, 2, 0))


if __name__ == "__main__":
    unittest.main()
