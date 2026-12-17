"""The picture as the NES draws it: the background from the tiles in sight only (the same as from the whole plane of the four name
tables), at most 8 sprites on a line, and a frame changed during its picture drawn line by line."""

import random
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dw_pc.core.mmc1 import MMC1  # noqa: E402
from dw_pc.core.ppu import PPU  # noqa: E402


def ppu_with(chr_rom):
    return PPU(MMC1(bytes(0x10000), chr_rom), chr_rom)


class PictureTest(unittest.TestCase):
    def test_background_from_the_tiles_in_sight(self):
        rng = random.Random(2)
        chr_rom = bytes(rng.randrange(256) for _ in range(0x4000))
        ppu = ppu_with(chr_rom)
        for _ in range(40):
            ppu.ciram[:] = bytes(rng.randrange(256) for _ in range(0x800))
            ppu.mapper.control = rng.choice((0x0E, 0x0F, 0x1C, 0x1D))     # (vertical, horizontal, one screen; the CHR modes)
            ppu.mapper.chr0, ppu.mapper.chr1 = rng.randrange(4), rng.randrange(4)
            ppu.mapper.update()
            ppu.ctrl, ppu.mask = rng.choice((0x00, 0x10, 0x88, 0x98)), rng.choice((0x08, 0x0A, 0x18, 0x1E))
            ppu.frame_t, ppu.frame_x = rng.randrange(0x8000), rng.randrange(8)
            plane, (sx, sy) = ppu.background_indices(), ppu.scroll()
            expected = plane[((np.arange(240) + sy) % 480)][:, (np.arange(256) + sx) % 512]
            if not ppu.mask & 0x02:
                expected[:, :8] = 0
            self.assertTrue(np.array_equal(ppu.background_view(), expected))

    def test_eight_sprites_a_line(self):
        ppu = ppu_with(bytes([0xFF] * 0x4000))
        ppu.mask = 0x1E
        for i in range(64):
            ppu.oam[4 * i:4 * i + 4] = bytes([99 if i < 12 else 0xF0, 1, 0, 16 * i if i < 12 else 0])
        ppu.oam[4 * 3] = 95                       # (sprite 3: lines 96 to 103; the others 100 to 107)
        out = np.zeros((240, 256), dtype=np.uint8)
        ppu.draw_sprites(out, ppu.oam_sprites())
        shown = [[i for i in range(12) if out[line, 16 * i]] for line in (97, 100, 105)]
        self.assertEqual(shown[0], [3])
        self.assertEqual(shown[1], list(range(8)))                    # (the first 8 of the OAM, sprite 3 among them)
        self.assertEqual(shown[2], [0, 1, 2, 4, 5, 6, 7, 8])         # (sprite 3 gone below line 103: the 9th one shows)

    def test_split_during_the_picture(self):
        """$2006 written at line 100 (dot 10): the lines up to 100 as the frame started, then the picture of the new address, its
        first line skipped (the PPU steps to its next line at dot 256)."""
        rng = random.Random(4)
        chr_rom = bytes(rng.randrange(256) for _ in range(0x4000))
        ppu = ppu_with(chr_rom)
        ppu.ciram[:] = bytes(rng.randrange(256) for _ in range(0x800))
        ppu.mask = 0x0A
        cycle = [0.0]
        ppu.now = lambda: cycle[0]
        ppu.t, ppu.x = 0x0000, 0
        ppu.start_frame(0.0)
        before = ppu.background_view()
        ppu.t = 0x0C00 | (12 << 5) | 5                         # (another name table, coarse Y 12, coarse X 5)
        ppu.start_frame(0.0)
        after = ppu.background_view()
        ppu.t = 0
        ppu.start_frame(0.0)
        cycle[0] = (100 * 341 + 10) / 3
        ppu.write_reg(6, 0x0C | (12 >> 3))
        ppu.write_reg(6, ((12 & 7) << 5) | 5)
        split = ppu.background_view()
        self.assertEqual(len(ppu.events), 2)
        self.assertTrue(np.array_equal(split[:101], before[:101]))
        self.assertTrue(np.array_equal(split[101:], after[1:140]))

    def test_sprite_bank_changed_during_the_picture(self):
        """The sprites' CHR bank switched at line 50: a sprite across that line takes its rows above from the old bank, below
        from the new one."""
        chr_rom = b"".join(bytes([0xFF if c & 1 else 0] * 8 + [0xFF if c & 2 else 0] * 8) * 256 for c in range(4))   # (banks of colour 0-3)
        ppu = ppu_with(chr_rom)
        ppu.mask, ppu.ctrl = 0x1E, 0x08                          # (sprites from $1000: CHR slot 1)
        ppu.mapper.control = 0x10
        ppu.mapper.chr0, ppu.mapper.chr1 = 0, 1
        ppu.mapper.update()
        ppu.oam[:] = bytes([0xF0, 0, 0, 0] * 64)
        ppu.oam[0:4] = bytes([45, 7, 0, 100])                    # (lines 46 to 53)
        cycle = [0.0]
        ppu.now = lambda: cycle[0]
        ppu.start_frame(0.0)
        cycle[0] = (49 * 341 + 300) / 3                         # (line 49, after dot 257: counts from line 50)
        ppu.mapper.chr1 = 2
        ppu.mapper.update()                                      # (noted by the PPU: its mapper reports the change)
        self.assertEqual(len(ppu.events), 1)
        out = np.zeros((240, 256), dtype=np.uint8)
        ppu.draw_sprites(out, ppu.oam_sprites())
        self.assertEqual([int(out[line, 100]) & 3 for line in range(46, 54)], [1, 1, 1, 1, 2, 2, 2, 2])


if __name__ == "__main__":
    unittest.main()
