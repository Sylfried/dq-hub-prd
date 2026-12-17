"""A title screen of the hub's Studio made the game's (dw_pc/studio_title.py): the picture the game draws is the Studio's (its
tiles, the game's where the same, the others in free tiles of CHR bank 0, the letters and credits' tiles kept; its colours in 4
palettes), what breaks the NES's rules said (no game needed); with the game (DW_ROM set), the French title screen of the
Studio in the patched ROM: its name table, tiles and colours draw it."""

import base64
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from dw_pc import patched_rom, studio_title as S  # noqa: E402
from dw_pc.core.ppu import NES_COLOURS, decode_tiles  # noqa: E402


def rgba(codes):
    out = np.zeros(codes.shape + (4,), np.uint8)
    out[..., :3] = np.asarray(NES_COLOURS)[codes]
    out[..., 3] = 255
    return out


class ConvertTest(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(7)
        self.tiles = rng.integers(0, 4, (256, 8, 8), dtype=np.uint8)
        self.parts = {"tiles": self.tiles, "pal1": bytes([0x30, 0x10, 0x00, 0x27, 0x37, 0x17] + [0x0F] * 6),
                      "pal2": bytes([0x30, 0x10, 0x00, 0x27, 0x37, 0x17, 0x0F, 0x27, 0x27, 0x0F, 0x24, 0x24]),
                      "attrs": {(r, c): 0 for r in range(15) for c in range(16)}, "reserved": set(range(10)), "ptr": 0xBDCC}
        self.table = bytearray(rng.choice([i for i in range(200) if i not in patched_rom.TITLE_EXTRA], 1024).astype(np.uint8))   # (not the letters' blank tiles)
        self.table[960:] = bytes(64)                     # (every area palette 0)

    def test_the_games_own_tiles(self):
        codes = S.render(self.table, self.tiles, self.parts["pal2"])
        out = S.convert(rgba(codes), self.parts)
        self.assertEqual(out["tiles"], {})
        self.assertTrue((S.render(out["table"], self.tiles, out["pal2"]) == codes).all())
        self.assertEqual(out["pal1"], self.parts["pal1"])

    def test_new_tiles_and_colours(self):
        codes = S.render(self.table, self.tiles, self.parts["pal2"])
        codes[0:8, 0:8] = 0x30                           # (a new tile: white, palette 0)
        codes[16:32, 16:32] = 0x24                       # (palette 3's pink, in an area of palette 0)
        codes[32:48, 32:48] = np.where(np.arange(16) % 2, 0x11, 0x2A)[None, :]     # (two colours of no palette: one made)
        out = S.convert(rgba(codes), self.parts)
        tiles = self.tiles.copy()
        for i, pixels in out["tiles"].items():
            self.assertNotIn(i, self.parts["reserved"])
            tiles[i] = pixels
        self.assertTrue((S.render(out["table"], tiles, out["pal2"]) == codes).all())
        made = [p for p in range(4) if out["pal2"][3 * p:3 * p + 3] != self.parts["pal2"][3 * p:3 * p + 3]]
        self.assertEqual([set(out["pal2"][3 * p:3 * p + 3]) for p in made], [{0x11, 0x2A}])
        self.assertEqual(out["pal1"][3 * made[0]:3 * made[0] + 3], out["pal2"][3 * made[0]:3 * made[0] + 3])     # (shown at once)

    def test_rules(self):
        codes = np.full((240, 256), 0x0F, np.uint8)
        codes[0:16, 0:16] = np.array([0x11, 0x12, 0x13, 0x14])[np.arange(16) % 4][None, :]
        with self.assertRaises(S.TitleError):                # (5 colours, black too, in an area of 16 x 16)
            S.convert(rgba(codes), self.parts)
        codes = np.full((240, 256), 0x0F, np.uint8)
        for k, c in enumerate(range(0x11, 0x1D)):            # (12 colours of no palette, one an area: 4 palettes of 3)
            codes[0:16, 16 * k:16 * k + 16] = c
        S.convert(rgba(codes), self.parts)
        codes[16:32, 0:16] = 0x21                            # (a 13th: no room)
        with self.assertRaises(S.TitleError):
            S.convert(rgba(codes), self.parts)


@unittest.skipUnless(os.environ.get("DW_ROM"), "DW_ROM not set")
class GameTest(unittest.TestCase):
    def test_french_title_in_the_patched_rom(self):
        from PIL import Image
        data = patched_rom.read_rom(os.environ["DW_ROM"])[0]
        _, prg, chr_rom = patched_rom.parse(data)
        tiles = decode_tiles(chr_rom)
        parts = S.game_parts(prg, tiles)
        lines = {19: "-APPUYEZ SUR START-", 25: "SOUS LICENCE NINTENDO", 27: "TM MARQUE DE NINTENDO"}
        b0, o, table = prg[:0x4000], parts["ptr"] - 0x8000, bytearray()
        while len(table) < 1024:
            b, o = b0[o], o + 1
            if b == patched_rom.REPEAT:
                table += bytes((b0[o + 1],)) * b0[o]
                o += 2
            elif b != patched_rom.ROW_END:
                table.append(b)
        for r, text in lines.items():
            row = bytes(patched_rom.TITLE_LETTERS[ch] for ch in text)
            c0 = (32 - len(row)) // 2
            table[r * 32:r * 32 + 32] = b"\x5f" * 32
            table[r * 32 + c0:r * 32 + c0 + len(row)] = row
        codes = S.render(table, tiles, parts["pal2"])
        buffer = io.BytesIO()
        Image.fromarray(rgba(codes)).save(buffer, "PNG")
        png = "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode()
        with tempfile.TemporaryDirectory() as tmp:
            design = Path(tmp) / "fr-fr.json"
            design.write_text(json.dumps({"w": 256, "h": 240, "layers": [{"id": 1}], "frames": [{"cels": {"1": png}, "ms": 100, "items": []}]}))
            patched = patched_rom.build(data, {"title.01": "-APPUYEZ SUR START-", "dialog.01.00": "Bonjour"}, design)
        _, prg2, chr2 = patched_rom.parse(patched)
        art = S.game_parts(prg2, decode_tiles(chr2))
        b0, o, table2 = prg2[:0x4000], art["ptr"] - 0x8000, bytearray()
        while len(table2) < 1024:
            b, o = b0[o], o + 1
            if b == patched_rom.REPEAT:
                table2 += bytes((b0[o + 1],)) * b0[o]
                o += 2
            elif b != patched_rom.ROW_END:
                table2.append(b)
        self.assertTrue((S.render(table2, decode_tiles(chr2), art["pal2"]) == codes).all())


if __name__ == "__main__":
    unittest.main()
