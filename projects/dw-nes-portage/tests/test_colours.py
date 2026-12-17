"""Colour tables (no display): the NTSC palette computed from the signal is near the measured one; the monochrome presets."""

import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dw_pc import colours  # noqa: E402
from dw_pc.core.ppu import NES_COLOURS  # noqa: E402


class ColoursTest(unittest.TestCase):
    def test_ntsc_palette_near_the_measured_one(self):
        ntsc = colours.ntsc_palette()
        self.assertEqual(ntsc.shape, (64, 3))
        self.assertLess(np.abs(ntsc.astype(int) - NES_COLOURS.astype(int)).mean(), 20)
        self.assertEqual(ntsc[0x0F].tolist(), [0, 0, 0])

    def test_normal_settings_change_nothing(self):
        self.assertTrue(np.array_equal(colours.adjust(NES_COLOURS), NES_COLOURS))

    def test_monochrome(self):
        game_boy = colours.adjust(NES_COLOURS, colours="game_boy")
        self.assertEqual(len({tuple(c) for c in game_boy}), 4)              # 4 shades of green
        amber = colours.adjust(NES_COLOURS, colours="amber")
        self.assertTrue((amber[:, 2] == 0).all())                         # no blue in amber


if __name__ == "__main__":
    unittest.main()
