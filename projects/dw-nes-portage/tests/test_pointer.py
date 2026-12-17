"""The mouse pointer over the game's selection windows, with the game (DW_ROM set): the options are where the game draws them, and the
option under the pointer becomes the game's selected one (the old cursor blanked, as the game does)."""

import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


@unittest.skipUnless(os.environ.get("DW_ROM"), "DW_ROM not set")
class PointerTest(unittest.TestCase):
    def setUp(self):
        from dw_pc import game, pointer, rom
        from dw_pc.core import nes
        self.nes, self.pointer_module = nes, pointer
        self.machine = nes.NES(rom.load(os.environ["DW_ROM"]))
        game.install_idle_skip(self.machine)
        self.pointer = pointer.Pointer(self.machine)
        self.frames(900)
        self.press(nes.START, 70)
        self.press(nes.A, 70)                                    # BEGIN A NEW QUEST: the adventure logs

    def frames(self, n):
        for _ in range(n):
            self.machine.run_frame()

    def press(self, button, after=10):
        self.machine.buttons = button
        self.frames(4)
        self.machine.buttons = 0
        self.frames(after)

    def centre(self, column, row):
        (left, top, right, bottom), _, _ = next(o for o in self.pointer.options() if o[1:] == (column, row))
        return (left + right) // 2, (top + bottom) // 2

    def tile_at(self, x, y):
        """Name table tile under the NES pixel (x, y)."""
        ppu = self.machine.ppu
        sx, sy = ppu.scroll()
        plane_x, plane_y = (sx + x) % 512, (sy + y) % 480
        return ppu.vram_read(0x2000 + (plane_y // 240) * 0x800 + (plane_x // 256) * 0x400 + ((plane_y % 240) // 8) * 32 + (plane_x % 256) // 8)

    def test_adventure_logs(self):
        self.assertEqual([o[1:] for o in self.pointer.options()], [(0, 0), (0, 1), (0, 2)])
        (left, top, _, _), _, _ = self.pointer.options()[0]
        self.assertTrue(self.pointer.hover(*self.centre(0, 2)))
        self.frames(3)
        self.assertEqual((self.machine.ram[0xD8], self.machine.ram[0xD9]), (0, 2))
        self.assertEqual(self.tile_at(left + 4, top + 8), self.pointer_module.BLANK_TILE)     # the old cursor is blanked
        self.assertIsNone(self.pointer.option_at(0, 0))

    def test_name_entry(self):
        self.press(self.nes.A, 70)                               # adventure log 1: the name entry
        options = [o[1:] for o in self.pointer.options()]
        self.assertEqual(len(options), 5 * 11 + 8)               # 5 rows of 11 letters, then 6 letters, BACK and END
        self.assertIn((9, 5), options)
        self.assertNotIn((7, 5), options)
        self.pointer.hover(*self.centre(9, 5))
        self.frames(3)
        self.assertEqual((self.machine.ram[0xD8], self.machine.ram[0xD9]), (9, 5))


if __name__ == "__main__":
    unittest.main()
