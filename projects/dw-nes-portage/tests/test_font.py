"""The font built on the game's tiles: accents added above, signs the game lacks, unknown characters (fake tiles, no game)."""

import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dw_pc import game  # noqa: E402
from dw_pc.font import Font  # noqa: E402


class FontTest(unittest.TestCase):
    def setUp(self):
        tiles = np.zeros((256, 8, 8), dtype=np.uint8)
        tiles[game.FONT["e"], 1:7, 1:6] = 1            # a letter on rows 1 to 6, like the game's lowercase letters
        tiles[game.FONT["?"], 0:7, 2:5] = 1
        self.font = Font(tiles, game.FONT)

    def test_accent_above_the_letter(self):
        cell, extra = self.font.glyph("é")
        self.assertTrue(cell.any())
        self.assertTrue(extra and all(row < 1 for row, _ in extra))       # above the letter's first row
        self.assertNotEqual(self.font.glyph("è")[1], extra)

    def test_signs_unknown_and_drawing(self):
        self.assertTrue(self.font.glyph("/")[0].any())
        self.assertTrue(np.array_equal(self.font.glyph("☃")[0], self.font.glyph("?")[0]))
        self.assertEqual(self.font.width("cœur"), 8 * 5)                  # œ is written oe
        canvas = np.zeros((16, 40, 4), dtype=np.uint8)
        self.font.draw(canvas, 0, 4, "é?", (255, 255, 255, 255))
        self.assertTrue(canvas[:4, :8, 3].any())                          # the accent drawn over the letter's cell
        self.assertTrue(canvas[4:, 8:16, 3].any())

    def test_japanese_characters_drawn_by_misaki(self):
        """The Japanese version's menus: what its own font lacks drawn by the Misaki font, 8x8."""
        font = Font(np.zeros((256, 8, 8), dtype=np.uint8), game.FONT, {}, japanese=True)
        self.assertTrue(font.glyph("難")[0].any())
        self.assertEqual(font.glyph("ス")[0].shape, (8, 8))
        self.assertTrue(np.array_equal(self.font.glyph("難")[0], self.font.glyph("?")[0]))      # (Dragon Warrior: no Japanese)
        self.assertTrue(np.array_equal(font.glyph("☃")[0], font.glyph("?")[0]))


if __name__ == "__main__":
    unittest.main()
