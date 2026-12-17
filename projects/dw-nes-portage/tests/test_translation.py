"""A translation applied to the game (dw_pc/translation.py): accented letters drawn from the font's letters, the translation files'
letters all in the game's font (no game needed); with the game (DW_ROM set): the windows rebuilt with rows of the same width, the
names and dialogs given in the translation, a name in two parts joined at its hyphen, the dialog being read kept by savestates,
the last battle's letters (CHR bank 4), back to the ROM's texts in English."""

import os
import re
import sys
import unicodedata
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from dw_pc import texts, translation  # noqa: E402


class GlyphTest(unittest.TestCase):
    def setUp(self):
        self.e = np.zeros((8, 8), dtype=np.uint8)           # an "e" of 5 rows (rows 2-6), as the game's lowercase letters
        for r, row in enumerate(("..###...", ".#...#..", ".#####..", ".#......", "..####.."), 2):
            self.e[r] = [3 if c == "#" else 0 for c in row]

    def test_accent_above_the_letter(self):
        tile = translation.glyph(self.e, "é")
        self.assertTrue(tile[:2].any())                       # (the accent in rows 0-1)
        self.assertFalse(tile[7].any())                       # (the letter still ends on row 6)
        self.assertTrue((tile[2:7] == self.e[2:7]).all())
        self.assertEqual(int(tile.max()), 3)                  # (the letter's colour)

    def test_cedilla_below(self):
        tile = translation.glyph(self.e, "ç")
        self.assertTrue((tile[:7] == self.e[:7]).all())
        self.assertTrue(tile[7].any())

    def test_tall_letter_squeezed(self):
        tall = np.zeros((8, 8), dtype=np.uint8)
        tall[0:7, 2] = 3                                      # (a capital: 7 rows)
        tile = translation.glyph(tall, "É")
        self.assertTrue(tile[:2].any())
        self.assertEqual(int(tile[2:7, 2].sum()), 3 * 5)     # (squeezed to 5 rows, ending on row 6)


class FilesTest(unittest.TestCase):
    def test_every_letter_has_a_tile(self):
        """Every letter of the translation files is a letter of the font, an accented letter the port draws, or one that loses its
        accent (a capital): none becomes the unknown sign."""
        for path in sorted(translation.FOLDER.glob("*.json")):
            for key, text in translation.read(path.stem).items():
                plain = re.sub(r"\{[^}]*\}", "", text)
                for char in set(plain) - set("\n"):
                    base = unicodedata.normalize("NFD", char)[0]
                    font = texts.TITLE_CHARS if key.startswith(("title.", "credits.")) else texts.CHARS     # (their own letters)
                    known = char in translation.LETTERS or char in font.values() or base in font.values() \
                        or char in "'’;«»…\u00a0"
                    self.assertTrue(known, f"{path.name} {key}: {char!r}")

    def test_letters_are_free_tiles(self):
        self.assertEqual(len(set(translation.LETTERS.values())), len(translation.LETTERS))
        self.assertTrue(all(tile < 0x80 for tile in translation.LETTERS.values()))   # (window data: letters under $80)


@unittest.skipUnless(os.environ.get("DW_ROM"), "DW_ROM not set")
class GameTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from dw_pc import rom
        from dw_pc.core import nes
        cls.rom = rom.load(os.environ["DW_ROM"])
        cls.nes = nes

    def setUp(self):
        self.machine = self.nes.NES(self.rom)
        self.tr = translation.Translation(self.machine, self.rom.crc)
        self.found = translation.read("fr-fr")

    @staticmethod
    def rows(prg):
        """Each window's rows: their widths (letters, blanks and fields)."""
        widths = {}
        for name, _, _, items, _ in texts.windows(prg):
            row_widths = widths.setdefault(name, {})
            for item in items:
                row_widths[item["row"]] = row_widths.get(item["row"], 0) + item["n"]
        return widths

    def test_windows_keep_their_rows(self):
        before = self.rows(self.rom.prg)
        self.assertTrue(self.tr.apply("fr-fr"))
        banks = self.machine.mapper.prg_banks
        self.assertNotEqual(bytes(banks[1]), self.tr.banks[1])
        self.assertEqual(self.rows(b"".join(bytes(b) for b in banks)), before)

    def test_too_long_window_text_is_cut(self):
        self.tr.code = "xx-xx"
        self.tr.done = {"window.command.09": texts.encode("PRENDRE")}             # (room: 5 letters)
        counts = {}
        for name, _, _, items, _ in texts.windows(self.tr.prg):
            if name == "command":
                data = self.tr._window(name, items, counts)
                self.assertIn(texts.encode("PREND"), data)
                self.assertNotIn(texts.encode("PRENDR"), data)

    def test_back_to_english(self):
        self.tr.apply("fr-fr")
        self.assertFalse(self.tr.apply("en-us"))
        self.assertEqual([bytes(b) for b in self.machine.mapper.prg_banks], [bytes(b) for b in self.tr.banks])
        self.assertTrue((self.machine.ppu.tiles[256:512] == self.tr.tiles).all())

    def test_letters_scroll_with_the_others(self):
        """The dialog's scroll moves the letters drawn in $78-$7A too ("où" stayed in place, the letters after it
        hidden)."""
        limit = lambda: [self.machine.mapper.prg_banks[1][at - 0x8000] for at in translation.SCROLL_TEXT_LIMIT]   # noqa: E731
        self.assertEqual(limit(), [0x76, 0x76])
        self.tr.apply("fr-fr")
        self.assertEqual(limit(), [max(translation.LETTERS.values()) + 1] * 2)
        self.tr.apply("en-us")
        self.assertEqual(limit(), [0x76, 0x76])

    def test_accented_letters_drawn(self):
        self.tr.apply("fr-fr")
        tiles = self.machine.ppu.tiles[256:512]
        for char, tile in translation.LETTERS.items():
            self.assertFalse((tiles[tile] == self.tr.tiles[tile]).all(), char)

    def test_last_battle_letters(self):
        """The last battle shows CHR bank 4, bank 0 with the accented letters, when a translation is applied (else bank 0)."""
        tiles, mapper, cpu = self.machine.ppu.tiles, self.machine.mapper, self.machine.cpu
        self.assertEqual(mapper.chr_count, 5)
        self.tr.apply("fr-fr")
        for tile in translation.LETTERS.values():
            self.assertTrue((tiles[4 * 256 + tile] == tiles[256 + tile]).all())
        self.assertTrue((tiles[4 * 256 + 0x24] == tiles[0x24]).all())                # (bank 0's letters: an A)
        mapper.control = 0x1E                                   # (4 KB CHR banks, as the game sets the MMC1 at its start)
        mapper.prg_slots[0] = mapper.prg_banks[0]
        self.assertTrue(self.tr._boss_chr(cpu))
        self.assertEqual((mapper.chr_slots, cpu.pc), ([4, 4], translation.BOSS_CHR_DONE))
        self.tr.apply("en-us")
        self.assertFalse(self.tr._boss_chr(cpu))
        self.assertTrue((tiles[4 * 256:5 * 256] == tiles[:256]).all())

    def call_name(self, table, index, length):
        """WndBuildTempBuf through the hook: the name `index` (1-based) of description table `table`, as the game reads it."""
        cpu, ram, prg_ram = self.machine.cpu, self.machine.ram, self.machine.prg_ram
        self.machine.mapper.prg_slots[0] = self.machine.mapper.prg_banks[1]
        address = texts._description_table(self.tr.prg, table)
        ram[translation.DESC_PTR], ram[translation.DESC_PTR + 1] = address & 0xFF, address >> 8
        prg_ram[translation.SUB_BUF_LENGTH] = length
        prg_ram[translation.TEMP_BUFFER:translation.TEMP_BUFFER + length] = b"\x5f" * length
        cpu.a = index
        self.assertTrue(self.tr._name(cpu))
        self.assertEqual(cpu.pc, translation.TEMP_BUF_DONE)
        data = bytes(reversed(prg_ram[translation.TEMP_BUFFER:translation.TEMP_BUFFER + length]))
        return data[:cpu.y]

    def test_names(self):
        self.tr.apply("fr-fr")
        letters = translation.LETTERS
        self.assertEqual(self.call_name(2, 18, 9), texts.encode(self.found["item.17.1"], letters))     # (item 17, line 1)
        self.assertEqual(self.call_name(1, 3, 9), texts.encode(self.found["spell.02"], letters))       # (spell 2)
        self.assertEqual(self.call_name(7, 1, 11), texts.encode(self.found["enemy.00.1"], letters))    # (enemy 0, part 1)

    def test_hyphen_joins_the_parts(self):
        self.tr.apply("fr-fr")
        cpu, prg_ram = self.machine.cpu, self.machine.prg_ram
        self.machine.mapper.prg_slots[0] = self.machine.mapper.prg_banks[1]
        first = texts.encode("Prestidi-")
        prg_ram[translation.NAME_BUFFER:translation.NAME_BUFFER + len(first)] = first
        cpu.y = len(first)
        self.assertTrue(self.tr._join(cpu, translation.NAME_BUFFER, translation.ENEMY_SECOND_HALF))
        self.assertEqual((cpu.y, cpu.pc), (len(first) - 1, translation.ENEMY_SECOND_HALF))
        first = texts.encode("Herbe")
        prg_ram[translation.WORK_BUFFER:translation.WORK_BUFFER + len(first)] = first
        cpu.y = len(first)
        self.assertFalse(self.tr._join(cpu, translation.WORK_BUFFER, translation.ITEM_SECOND_HALF))

    def test_dialog_read_and_kept_by_savestates(self):
        self.tr.apply("fr-fr")
        cpu = self.machine.cpu
        self.machine.mapper.prg_slots[0] = self.machine.mapper.prg_banks[1]
        cpu.a, cpu.x = 0x01, 0                                 # (dialog.01.01)
        self.tr._find_dialog(cpu)
        expected = texts.encode(self.found["dialog.01.01"], translation.LETTERS)
        read = []
        for _ in range(3):
            self.assertTrue(self.tr._rom_byte(cpu))
            read.append(cpu.a)
        state = self.machine.state()
        self.assertEqual(state["extras"]["translation"], {"key": "dialog.01.01", "position": 3})
        cpu.a, cpu.x = 0x02, 0
        self.tr._find_dialog(cpu)                              # (another dialog, then the savestate loaded)
        self.machine.set_state(state)
        self.machine.mapper.prg_slots[0] = self.machine.mapper.prg_banks[1]
        while self.tr._rom_byte(cpu) and cpu.a != 0xFC:
            read.append(cpu.a)
        self.assertEqual(bytes(read), expected)

    def test_untranslated_rom(self):
        """Another version of the game: nothing applied, the hooks let the game's code run."""
        tr = translation.Translation(self.machine, 0)
        self.assertFalse(tr.apply("fr-fr"))
        self.machine.cpu.a, self.machine.cpu.x = 0x01, 0
        self.assertFalse(tr._find_dialog(self.machine.cpu))
        self.assertFalse(tr._rom_byte(self.machine.cpu))


if __name__ == "__main__":
    unittest.main()
