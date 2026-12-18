"""A patched ROM of Dragon Warrior (USA, PRG0): the game with its texts in a translation, for emulators and real consoles, without
the port (the hub's "Patch the ROM"). Made at the player's, from his ROM and a language pack: nothing of the game is in the
repository. Names of the community disassembly; every change is listed in CLAUDE.md (Dragon Warrior port, patched ROM).

    python -m ports.dw.patched_rom <ROM .nes or .zip> <language pack .json> <patched ROM .nes or .zip>

What the port does at runtime (translation.py), written into the ROM:
- The program grows from 64 to 128 KB (MMC1, 8 banks of 16 KB): banks 0-3 the game's, 4 and 5 the dialogs, 6 the names, 7 the
  fixed bank (a copy of bank 3, as bank 3 itself: the game maps bank 3 at $8000 at its start). Each switched bank keeps the
  game's reset routine and vectors ($BFD8-$BFFF).
- Dialogs: banks 4 and 5 (BankPointers at $8000, then the blocks), the first blocks in bank 4. FindDialogEntry chooses the bank
  of the block it finds (a routine of the fixed bank, which keeps it in the cartridge RAM, $7FF0: the game never uses that
  byte) and its two reads (GetBankDataByte) take it from there instead of bank 2. No limit of length but the two banks.
- Names (spells, items, enemies): bank 6, each name as the port gives it (WndBuildTempBuf: the room the game gives it cuts it
  as before). WndBuildTempBuf jumps to a routine of the fixed bank that maps bank 6, runs the game's routine there (a copy of
  it before the names), and maps bank 1 again.
- Windows: their data rebuilt with the translated texts (translation.window_data, as the port does), in bank 1.
- {a_enemy}: in a translated dialog, the code $ED (its article in lower case) or $EE (with a capital: at a sentence's start,
  translation.article_capital), read by a routine that writes the enemy's article (enemy.NN.article; its table in bank 1),
  a blank and its name. The game's own $F1 (a / an) stays for a dialog left in English.
- A name whose first part ends with "-": one word in dialogs (GetDescHalves, GetEnName: no blank, the second part over the "-").
- Font (CHR bank 1): the accented letters the port draws (translation.LETTERS); the dialog window's scroll limit raised.
- Title screen (bank 0, IntroGFXTbl) and end credits (bank 1, EndCreditDat): each text row the translation's, centred where
  the game centred it (else at its own column); two letters they lack (such as É and ’) drawn in two blank tiles of CHR bank 0
  ($56, $57: no screen shows them).
- A title screen of the hub's Studio, when the hub gives it (studio_title.py): its name table, its new tiles in CHR bank 0, its
  colours (IntroPalTbl1 and 2, bank 2), instead of the translated rows.
- The last battle shows CHR bank 0 at both pattern tables (its letters are bank 0's): the CHR grows to 32 KB, its bank 4 a copy
  of bank 0 with the accented letters, shown instead by that battle.
"""

import io
import json
import sys
import unicodedata
import zipfile
import zlib
from pathlib import Path

import numpy as np

from . import texts, translation

BANK = 0x4000
BANKS = 8
DIALOG_BANKS = (4, 5)
NAMES_BANK = 6
NAMES_START = 0x8000                  # bank 6: a copy of WndBuildTempBuf, then the names
FIXED = BANKS - 1
TAIL = 0x3FD8                         # $BFD8-$BFFF of each switched bank: the game's reset routine and vectors
POINTERS = 0x8000                     # BankPointers: block n's address at $8000 + 2n (entry 0: the intro routine, bank 2 only)
BLOCKS = 19

# Bank 1 (the game's code changed there; each with the bytes it must find)
DESC_TABLES = 0xA830                  # DescPtrTbl: 0 windows, 1 spells, 2-5 items (two tables, two halves), 6 costs, 7-8 enemies
NAME_TABLES = (1, 2, 3, 4, 5, 7, 8)
BUILD_TEMP_BUF, BUILD_TEMP_BUF_END = 0xA842, 0xA879   # WndBuildTempBuf: TAX / LDY #$00 -> JMP build_names (fixed bank)
FIND_BANK = 0xB548                    # FindDialogEntry: LDA #PRG_BANK_2 / STA NewPRGBank
FIND_READ = 0xB55E                    # its LDA #PRG_BANK_2 / JSR GetBankDataByte
ROM_BYTE = 0xB679                     # GetROMByte: LDA #PRG_BANK_2 / LDX #DialogPtr / LDY #$00 / JSR GetBankDataByte
ENEMY_CODE = 0xB6AD                   # GetROMByte's last test: CMP #TXT_ENM2 / BEQ JmpDoENM2 / RTS
ITEM_BLANK = 0xB768                   # GetDescHalves: LDA #TL_BLANK_TILE1 / STA WorkBuffer,Y
ENEMY_BLANK = 0xB8B9                  # GetEnName: LDA #TL_BLANK_TILE1 / STA NameBuffer,Y
CREDITS_PTR, CREDITS = 0x948B, 0x948D  # EndCreditDatPtr, EndCreditDat
EXPECTED = {
    BUILD_TEMP_BUF: bytes.fromhex("aaa000"),
    FIND_BANK: bytes.fromhex("a9028530"),
    FIND_READ: bytes.fromhex("a902201cfd"),
    ROM_BYTE: bytes.fromhex("a902a29fa000201cfd"),
    ENEMY_CODE: bytes.fromhex("c9f1f01060"),
    ITEM_BLANK: bytes.fromhex("a95f992c65"),
    ENEMY_BLANK: bytes.fromhex("a95f995465"),
}
# The game's routines and RAM the new code uses
DO_ENM2, GET_EN_NAME, NAME_TO_WORK, WORK_SHIFT, BUF_FINISHED = 0xB80F, 0xB89F, 0xB81D, 0xB7CB, 0xB7FF
GET_BANK_BYTE, SET_BANK = 0xFD1C, 0xFF91           # GetBankDataByte, SetPRGBankAndSwitch (fixed bank)
NEW_PRG_BANK, DESC_PTR, EN_NUMBER = 0x30, 0xA1, 0xE0
TEMP_BUFFER, SUB_BUF_LENGTH, WORK_BUFFER, NAME_BUFFER = 0x64CA, 0x64E2, 0x652C, 0x6554
DIALOG_BANK = 0x7FF0
FIXED_FREE = ((0xFF54, 0xFF74), (0xFF7D, 0xFF8D))  # unused bytes of the fixed bank
FREE = (translation.FREE[0], 0xBFD8)                # unused bytes of bank 1 after the spell names

ART_LOWER, ART_CAPITAL = 0xED, 0xEE

# Title screen (bank 0) and credits: CHR bank 0's own letters (no lower case: its other tiles are pictures)
TITLE_PTR, TITLE_END = 0xBDCA, 0xBFD8               # IntroGFXTblPtr; the unused bytes after the table up to the bank's tail
TITLE_LETTERS = {**{str(d): d for d in range(10)}, **{chr(65 + i): 0x24 + i for i in range(26)}, " ": 0x5F, ".": 0x61,
                 "©": 0x62, "-": 0x63}
TITLE_EXTRA = (0x56, 0x57)                          # blank tiles of CHR bank 0 that no screen shows
REPEAT, ROW_END, SCREEN_END = 0xF7, 0xFC, 0xFD
# The last battle (LoadEndBossGFX, bank 0) shows CHR bank 0 at both pattern tables: its windows' letters are bank 0's, where the
# accented letters' tiles are the title's and credits' pictures. A CHR bank of its own (4: bank 0 with the accented letters)
# shown instead: JSR Bank0ToCHR0 / JSR Bank0ToCHR1 -> JSR boss_chr (after the title's data).
BOSS_CHR, BOSS_CHR_AT, BOSS_CHR_CODE = translation.BOSS_CHR, translation.BOSS_CHR_AT, bytes.fromhex("20a3fc20a8fc")
ACTIVE_NT0, ACTIVE_NT1, LOAD_NT0, LOAD_NT1 = 0x6002, 0x6003, 0xFFAC, 0xFFC2
CHR_BANKS = 8                         # 32 KB: the game's 4, the last battle's, 3 unused


class RoomError(ValueError):
    """The translation does not fit where the patched ROM keeps it."""


# --- a few 6502 instructions ---
class Code:
    """6502 code with labels; symbols (addresses outside it, numbers) resolved when it is linked at its address."""

    def __init__(self, name):
        self.name, self.items, self.size = name, [], 0

    def _add(self, item, size):
        self.items.append(item)
        self.size += size
        return self

    def op(self, *data):
        return self._add(("bytes", bytes(data)), len(data))

    def imm(self, opcode, value):                     # value: a number or a symbol (a number)
        return self._add(("imm", opcode, value), 2)

    def abs(self, opcode, target, offset=0):          # target: an address or a symbol / label
        return self._add(("abs", opcode, target, offset), 3)

    def rel(self, opcode, label):
        return self._add(("rel", opcode, label), 2)

    def label(self, name):
        return self._add(("label", name), 0)

    def link(self, org, symbols):
        labels, at = {}, org
        for item in self.items:
            if item[0] == "label":
                labels[item[1]] = at
            at += {"bytes": len(item[1]) if item[0] == "bytes" else 0, "imm": 2, "abs": 3, "rel": 2}.get(item[0], 0)
        value = lambda v: v if isinstance(v, int) else labels[v] if v in labels else symbols[v]   # noqa: E731
        out, at = bytearray(), org
        for item in self.items:
            kind = item[0]
            if kind == "bytes":
                out += item[1]
            elif kind == "imm":
                out += bytes((item[1], value(item[2]) & 0xFF))
            elif kind == "abs":
                target = value(item[2]) + item[3]
                out += bytes((item[1], target & 0xFF, target >> 8))
            elif kind == "rel":
                distance = value(item[2]) - (at + 2)
                if not -128 <= distance <= 127:
                    raise ValueError(f"{self.name}: branch too far")
                out += bytes((item[1], distance & 0xFF))
            at = org + len(out)
        assert len(out) == self.size
        return bytes(out)


JSR, JMP, LDA_IMM, LDA_ABS, LDA_ABS_Y, LDY_ABS_X, STA_ABS, STA_ABS_X, STA_ABS_Y = 0x20, 0x4C, 0xA9, 0xAD, 0xB9, 0xBC, 0x8D, 0x9D, 0x99
CMP, CPY, ADC, BEQ, BNE, BCC = 0xC9, 0xC0, 0x69, 0xF0, 0xD0, 0x90


def boss_code():
    """The last battle's CHR bank (after the title's data, bank 0): bank 4 at both pattern tables."""
    return (Code("boss_chr").imm(LDA_IMM, BOSS_CHR).abs(STA_ABS, ACTIVE_NT0).abs(JSR, LOAD_NT0).imm(LDA_IMM, BOSS_CHR)
            .abs(STA_ABS, ACTIVE_NT1).abs(JMP, LOAD_NT1))


def _routines():
    """The new code: {name: Code}, those of the fixed bank and those of bank 1."""
    fixed, bank1 = {}, {}
    # FindDialogEntry, A = the block (1-19): the bank that holds it (bank 4 below the first block of bank 5)
    fixed["select_bank"] = (Code("select_bank").imm(CMP, "first_of_5").imm(LDA_IMM, DIALOG_BANKS[0]).imm(ADC, 0)
                            .op(0x85, NEW_PRG_BANK).abs(STA_ABS, DIALOG_BANK).op(0x60))
    fixed["dialog_byte"] = Code("dialog_byte").abs(LDA_ABS, DIALOG_BANK).abs(JMP, GET_BANK_BYTE)
    # WndBuildTempBuf (its JMP here): the game's routine run in bank 6, a copy of it before the names; X and Y as it leaves them
    fixed["build_names"] = (Code("build_names").op(0x48).imm(LDA_IMM, NAMES_BANK).abs(JSR, SET_BANK).op(0x68)
                            .abs(JSR, NAMES_START).imm(LDA_IMM, 1).abs(JSR, SET_BANK).op(0x60))
    # The blank between a name's two parts, unless the first ends with "-" (one word: the second over the "-")
    for name, buffer in (("join_item", WORK_BUFFER), ("join_enemy", NAME_BUFFER)):
        c = Code(name).imm(CPY, 0).rel(BEQ, "blank").abs(LDA_ABS_Y, buffer - 1).imm(CMP, translation.DASH).rel(BNE, "blank")
        c.op(0x88, 0x88, 0x60).label("blank").imm(LDA_IMM, 0x5F).abs(STA_ABS_Y, buffer).op(0x60)
        bank1[name] = c
    # GetROMByte's codes of an enemy's name: $F1 the game's (a / an), $ED / $EE the translation's article
    c = Code("enemy_code").imm(CMP, 0xF1).rel(BNE, "ours").abs(JMP, DO_ENM2)
    c.label("ours").imm(CMP, ART_LOWER).rel(BEQ, "article").imm(CMP, ART_CAPITAL).rel(BEQ, "article").op(0x60)
    c.label("article").op(0x48, 0xA5, EN_NUMBER).abs(JSR, GET_EN_NAME).abs(JSR, NAME_TO_WORK)
    c.op(0xA6, EN_NUMBER).abs(LDY_ABS_X, "articles").op(0x68).imm(CMP, ART_LOWER).rel(BEQ, "lower")
    c.op(0x98, 0x18).imm(ADC, "pool_size").op(0xA8)
    c.label("lower").abs(LDA_ABS_Y, "pool").imm(CMP, 0xFF).rel(BEQ, "end").imm(LDA_IMM, 0x5F)
    c.label("insert").op(0x48).abs(JSR, WORK_SHIFT).op(0x88, 0x68).abs(STA_ABS, WORK_BUFFER).abs(LDA_ABS_Y, "pool").op(0x88)
    c.imm(CMP, 0xFF).rel(BNE, "insert")
    c.label("end").abs(JMP, BUF_FINISHED)
    bank1["enemy_code"] = c
    return fixed, bank1


# --- CHR tiles ---
def tile_pixels(chr_rom, index):
    """The 8x8 2-bit pixels of CHR tile `index` (0-1023)."""
    o = index * 16
    lo, hi = np.unpackbits(np.frombuffer(chr_rom[o:o + 8], np.uint8)), np.unpackbits(np.frombuffer(chr_rom[o + 8:o + 16], np.uint8))
    return (lo | (hi << 1)).reshape(8, 8).astype(np.uint8)


def tile_bytes(pixels):
    """The 16 CHR bytes of 8x8 2-bit pixels."""
    pixels = np.asarray(pixels, dtype=np.uint8)
    return bytes(np.packbits(pixels & 1, axis=1).ravel()) + bytes(np.packbits((pixels >> 1) & 1, axis=1).ravel())


# --- reading a language pack ---
def pack_texts(path):
    """{key: text} of a language pack (dq-language-pack/2): the texts translated only."""
    doc = json.loads(Path(path).read_text("utf-8"))
    out = {}
    for key, entry in doc.get("texts", {}).items():
        text = entry.get("text") if isinstance(entry, dict) else entry
        if text:
            out[key] = text
    return out


# --- the patched ROM ---
def parse(data):
    """(header, PRG, CHR) of an iNES file."""
    if data[:4] != b"NES\x1a":
        raise ValueError("not an iNES file")
    header = bytearray(data[:16])
    trainer = 512 if header[6] & 0x04 else 0
    prg_size, chr_size = header[4] * BANK, header[5] * 0x2000
    body = data[16 + trainer:16 + trainer + prg_size + chr_size]
    return header, bytes(body[:prg_size]), bytes(body[prg_size:])


def version_crc(prg, chr_rom):
    from .rom import CANONICAL_HEADER
    return zlib.crc32(CANONICAL_HEADER + prg + chr_rom)


class Patcher:
    def __init__(self, data, found, studio=None):
        self.header, self.prg, self.chr = parse(data)
        if len(self.prg) != 4 * BANK or version_crc(self.prg, self.chr) != translation.PRG0:
            raise ValueError("not Dragon Warrior (USA), first version (PRG0): the only one the patch is made for")
        self.found = {k: v for k, v in found.items() if v}
        self.items = {t.key: t for t in texts.extract(self.prg)}
        if not any(k in self.items for k in self.found):
            raise ValueError("nothing of this game translated in this language")
        self.banks = [bytearray(self.prg[i * BANK:(i + 1) * BANK]) for i in range(4)]
        self.studio, self.title_art = studio, None    # (a title screen of the hub's Studio: studio_title.py)
        self.places = {}                              # what went where (the checks): name -> (bank, address, size)

    def text_bytes(self, key):
        """A text's game bytes as the port gives them: its translation, else the ROM's text with the same letters."""
        if key in self.found:
            return b"" if self.found[key] == texts.EMPTY else texts.encode(self.found[key], translation.LETTERS)
        return texts.encode(self.items[key].english, translation.LETTERS)

    def dialog_bytes(self, key):
        if key not in self.found:
            return self.text_bytes(key)
        text = self.found[key]
        if text == texts.EMPTY:
            return b""
        parts = text.split("{a_enemy}")
        out = parts[0]
        for part in parts[1:]:
            out += "{%02x}" % (ART_CAPITAL if translation.article_capital(out) else ART_LOWER) + part
        return texts.encode(out, translation.LETTERS)

    def build(self):
        banks = self.banks
        new = [bytearray(b"\xff" * BANK) for _ in range(BANKS)]
        for i in range(4):
            new[i] = banks[i]
        for i in (4, 5, 6):
            new[i][TAIL:] = banks[0][TAIL:]
        self.new = new
        self._dialogs()
        self._names()
        self._bank1()
        self._title()
        fixed = bytearray(banks[3])
        self._fixed(fixed)
        new[3] = fixed
        new[FIXED] = bytearray(fixed)
        prg = b"".join(bytes(b) for b in new)
        header = bytearray(self.header)
        header[4], header[5] = BANKS, CHR_BANKS // 2
        return bytes(header) + prg + self._chr()

    # dialogs: banks 4 and 5
    def _dialogs(self):
        blocks = {}
        for key, item in self.items.items():
            if item.kind == "dialog":
                block, entry = int(key[7:9]), int(key[10:12])
                blocks.setdefault(block, {})[entry] = self.dialog_bytes(key) + b"\xfc"
        room = TAIL - (POINTERS - 0x8000) - 2 * (BLOCKS + 1)
        sizes = {b: sum(len(d) for d in entries.values()) for b, entries in blocks.items()}
        first_of_5, used = BLOCKS + 1, 0
        for b in range(1, BLOCKS + 1):
            if used + sizes[b] > room:
                first_of_5 = b
                break
            used += sizes[b]
        if sum(sizes[b] for b in range(first_of_5, BLOCKS + 1)) > room:
            raise RoomError(f"the dialogs take {sum(sizes.values())} bytes: more than two banks")
        self.first_of_5 = first_of_5
        for n, bank in enumerate(DIALOG_BANKS):
            at = POINTERS + 2 * (BLOCKS + 1)
            data = self.new[bank]
            data[:2 * (BLOCKS + 1)] = bytes(2 * (BLOCKS + 1))
            for b in (range(1, first_of_5) if n == 0 else range(first_of_5, BLOCKS + 1)):
                data[2 * b], data[2 * b + 1] = at & 0xFF, at >> 8
                for entry in sorted(blocks[b]):
                    d = blocks[b][entry]
                    data[at - 0x8000:at - 0x8000 + len(d)] = d
                    self.places[f"dialog.{b:02}.{entry:02}"] = (bank, at, len(d) - 1)
                    at += len(d)

    # names: bank 6
    def _names(self):
        bank = self.new[NAMES_BANK]
        routine = self.banks[1][BUILD_TEMP_BUF - 0x8000:BUILD_TEMP_BUF_END - 0x8000]
        bank[:len(routine)] = routine
        at = NAMES_START + len(routine)
        tables = {1: ("spell.{:02}",), 2: ("item.{:02}.1",), 3: ("item.{:02}.2",), 4: ("item_b.{:02}.1",),
                  5: ("item_b.{:02}.2",), 7: ("enemy.{:02}.1",), 8: ("enemy.{:02}.2",)}
        pointers = {}
        for n, (pattern,) in tables.items():
            pointers[n] = at
            i = 0
            while pattern.format(i) in self.items:
                key = pattern.format(i)
                d = self.text_bytes(key)
                if 0xFF in d:
                    raise ValueError(f"{key}: a letter the game cannot show")
                bank[at - 0x8000:at - 0x8000 + len(d) + 1] = d + b"\xff"
                self.places[key] = (NAMES_BANK, at, len(d))
                at += len(d) + 1
                i += 1
        if at > 0x8000 + TAIL:
            raise RoomError("the names do not fit their bank")
        self.name_pointers = pointers

    # bank 1: windows, credits, the new routines and the articles, in the space of the data they replace
    def _bank1(self):
        b1 = self.banks[1]
        original = bytes(b1)
        # the space of the names (all moved to bank 6), of the windows, of the credits, the unused bytes
        spans = []
        for n in NAME_TABLES:
            start = original[DESC_TABLES - 0x8000 + 2 * n] | (original[DESC_TABLES - 0x8000 + 2 * n + 1] << 8)
            size = sum(len(d) + 1 for d in texts._table(self.prg, n))
            spans.append([start, start + size])
        built, (first, last) = translation.window_data(self.prg, self.items, self.text_bytes)
        spans += [[first, last], [CREDITS, texts.CREDITS_END], list(FREE)]
        regions = []
        for s in sorted(spans):
            if regions and s[0] <= regions[-1][1]:
                regions[-1][1] = max(regions[-1][1], s[1])
            else:
                regions.append(list(s))
        layouts = {start: (header, rows, tail) for _, start, header, rows, tail in texts.windows(self.prg)}
        blocks = []                                   # (name, data or Code)
        for start, data in built:
            if data is None:                          # (cannot be rebuilt: as it was)
                header, rows, tail = layouts[start]
                data = original[start - 0x8000:start - 0x8000 + len(header) + translation._original_size(rows) + len(tail)]
            blocks.append((f"window@{start:04X}", data))
        blocks.append(("credits", self._credits(original)))
        fixed_code, bank1_code = _routines()
        self.fixed_code = fixed_code
        for name, code in bank1_code.items():
            blocks.append((name, code))
        articles, pool, pool_size = self._articles()
        blocks += [("articles", articles), ("pool", pool)]
        self.pool_size = pool_size
        # place them (the largest first), then write them
        size = lambda x: x.size if isinstance(x, Code) else len(x)   # noqa: E731
        where = {}
        for name, data in sorted(blocks, key=lambda b: -size(b[1])):
            for region in regions:
                if region[0] + size(data) <= region[1]:
                    where[name] = region[0]
                    region[0] += size(data)
                    break
            else:
                raise RoomError(f"bank 1 is full ({name}: {size(data)} bytes)")
        self.where = where
        symbols = dict(where, **self._fixed_places(), pool_size=pool_size, first_of_5=self.first_of_5)
        self.symbols = symbols
        for s in spans:                               # (the old data gone: unused bytes)
            b1[s[0] - 0x8000:s[1] - 0x8000] = b"\xff" * (s[1] - s[0])
        for name, data in blocks:
            out = data.link(where[name], symbols) if isinstance(data, Code) else data
            o = where[name] - 0x8000
            b1[o:o + len(out)] = out
            self.places[name] = (1, where[name], len(out))
        moved = {int(name[7:], 16): at for name, at in where.items() if name.startswith("window@")}
        if not translation.window_pointers(b1, moved):
            raise RoomError("a window without its data")
        b1[CREDITS_PTR - 0x8000:CREDITS_PTR - 0x8000 + 2] = bytes((where["credits"] & 0xFF, where["credits"] >> 8))
        for n, at in self.name_pointers.items():
            o = DESC_TABLES - 0x8000 + 2 * n
            b1[o], b1[o + 1] = at & 0xFF, at >> 8
        # the game's code: its new routines called
        self._change(b1, BUILD_TEMP_BUF, bytes((JMP,)) + _word(symbols["build_names"]))
        self._change(b1, FIND_BANK, bytes((JSR,)) + _word(symbols["select_bank"]) + b"\xea")
        self._change(b1, FIND_READ, bytes((JSR,)) + _word(symbols["dialog_byte"]) + b"\xea\xea")
        self._change(b1, ROM_BYTE, bytes.fromhex("a29fa000") + bytes((JSR,)) + _word(symbols["dialog_byte"]) + b"\xea\xea")
        self._change(b1, ENEMY_CODE, bytes((JMP,)) + _word(where["enemy_code"]) + b"\xea\xea")
        self._change(b1, ITEM_BLANK, bytes((JSR,)) + _word(where["join_item"]) + b"\xea\xea")
        self._change(b1, ENEMY_BLANK, bytes((JSR,)) + _word(where["join_enemy"]) + b"\xea\xea")
        for at in translation.SCROLL_TEXT_LIMIT:         # (CMP #$76: the letters drawn in $78-$7A scroll too)
            if b1[at - 0x8000 - 1:at - 0x8000 + 1] != b"\xc9\x76":
                raise ValueError(f"${at:04X}: not the game's code")
            b1[at - 0x8000] = max(translation.LETTERS.values()) + 1

    @staticmethod
    def _change(bank, at, data):
        o = at - 0x8000
        if bytes(bank[o:o + len(EXPECTED[at])]) != EXPECTED[at] or len(data) != len(EXPECTED[at]):
            raise ValueError(f"${at:04X}: not the game's code")
        bank[o:o + len(data)] = data

    def _fixed_places(self):
        """Where the fixed bank's routines go: {name: address}."""
        out, regions = {}, [list(r) for r in FIXED_FREE]
        for name, code in sorted(self.fixed_code.items(), key=lambda x: -x[1].size):
            for region in regions:
                if region[0] + code.size <= region[1]:
                    out[name] = region[0]
                    region[0] += code.size
                    break
            else:
                raise RoomError(f"the fixed bank is full ({name})")
        return out

    def _fixed(self, bank):
        places = self._fixed_places()
        for name, code in self.fixed_code.items():
            out = code.link(places[name], self.symbols)
            o = places[name] - 0xC000
            if any(b != 0xFF for b in bank[o:o + len(out)]):
                raise ValueError(f"${places[name]:04X}: not unused")
            bank[o:o + len(out)] = out
            self.places[name] = (FIXED, places[name], len(out))

    def _articles(self):
        """(the enemies' table: the offset of their article's last letter in the pool, the pool: the articles in lower case
        then with a capital, each after a $FF, its size: the offset of the capitals)."""
        lower, capital, offsets, seen = bytearray(), bytearray(), [], {}
        n = 0
        while f"enemy.{n:02}.article" in self.items:
            key = f"enemy.{n:02}.article"
            article = self.found.get(key) or self.items[key].english
            article = "" if article == texts.EMPTY else article
            if article not in seen:
                a = texts.encode(article, translation.LETTERS)
                cap = texts.encode(article[:1].upper() + article[1:], translation.LETTERS)
                if len(cap) != len(a):
                    cap = a
                lower += b"\xff" + a
                capital += b"\xff" + cap
                seen[article] = len(lower) - 1
            offsets.append(seen[article])
            n += 1
        if 2 * len(lower) > 256:
            raise RoomError("the enemies' articles are too long")
        return bytes(offsets), bytes(lower + capital), len(lower)

    # credits (bank 1) and title screen (bank 0)
    def _title_encode(self, text, extra):
        out = bytearray()
        for char in text.upper().replace("'", "’"):
            if char in TITLE_LETTERS:
                out.append(TITLE_LETTERS[char])
            elif char in extra:
                out.append(extra[char])
            else:
                base = unicodedata.normalize("NFD", char)[0]
                if base in TITLE_LETTERS:
                    out.append(TITLE_LETTERS[base])
        return bytes(out)

    def _title_texts(self):
        """{key: text} of the title screen and credits rows the translation changes."""
        return {k: v for k, v in self.found.items() if k.startswith(("title.", "credits.")) and k in self.items}

    def _extra_letters(self):
        """The letters the title screen and credits need that CHR bank 0 lacks: the two most used ({char: tile})."""
        counts = {}
        for text in self._title_texts().values():
            for char in text.upper().replace("'", "’"):
                if char not in TITLE_LETTERS and not char.isspace() and char != "{":
                    counts[char] = counts.get(char, 0) + 1
        chosen = sorted(counts, key=lambda c: -counts[c])[:len(TITLE_EXTRA)]
        return {c: TITLE_EXTRA[i] for i, c in enumerate(chosen)}

    def _column(self, column, key, width):
        """Where a translated title / credits row begins: centred when the game centred it (a title, a heading), else at its
        own column (a list of names, the copyright's table)."""
        english = len(self.items[key].raw)
        if abs(column - (texts.SCREEN - english) // 2) <= 1:
            return max(0, (texts.SCREEN - width) // 2)
        return max(0, min(column, texts.SCREEN - width))

    def _row(self, key, english_data):
        """The bytes of a title / credits row: its translation (cut to the screen) or as it is."""
        if key not in self.found or self.found[key] == self.items[key].english:
            return english_data
        text = self.found[key]
        if text == texts.EMPTY:
            return b""
        return self._title_encode(text, self.extra)[:texts.SCREEN - 2]

    def _readable_rows(self, where, **options):
        """{offset in the PRG where a title / credits row begins: its number} of the rows texts.extract gives a key."""
        spans, out, n = [], {}, 0
        rows = texts._screen_rows(self.prg, *where, spans=spans, **options)
        for (_, data), (begin, _) in zip(rows, spans):
            if texts._readable(data):
                n += 1
                out[begin] = n
        return out

    def _credits(self, original):
        """EndCreditDat with the translated rows, centred (a row's own trailing $60 kept)."""
        self.extra = self._extra_letters()
        numbers = self._readable_rows(texts.CREDITS, end=texts.CREDITS_END)
        o, end = CREDITS - 0x8000, texts.CREDITS_END - 0x8000
        out = bytearray()
        while o < end:
            begin = BANK + o
            target = original[o] | (original[o + 1] << 8)
            start = o = o + 2
            while original[o] not in (ROW_END, SCREEN_END):
                o += 3 if original[o] == REPEAT else 1
            data, stop = original[start:o], original[o]
            o += 1
            key = f"credits.{numbers[begin]:02}" if begin in numbers else None
            text = self._row(key, None) if key else None
            if text is not None:
                tail = b"\x60" if data.endswith(b"\x60") else b""
                lead = len(data) - len(data.lstrip(b"\x5f"))
                target = (target & ~0x1F) + self._column((target & 0x1F) + lead, key, len(text))
                data = text + tail
            out += bytes((target & 0xFF, target >> 8)) + data + bytes((stop,))
        return bytes(out)

    def _title(self):
        b0 = self.banks[0]
        numbers = self._readable_rows(texts.TITLE, ppu=False)
        ptr = b0[TITLE_PTR - 0x8000] | (b0[TITLE_PTR - 0x8000 + 1] << 8)
        o, table, chunks = ptr - 0x8000, bytearray(), []
        begin, chunk_start = o, 0
        while True:
            b = b0[o]
            o += 1
            if b == ROW_END:
                chunks.append((begin, chunk_start, len(table)))
                begin, chunk_start = o, len(table)
                if len(table) >= 0x400:
                    break
                continue
            if b == REPEAT:
                table += bytes((b0[o + 1],)) * b0[o]
                o += 2
            else:
                table.append(b)
        if len(table) != 0x400:
            raise ValueError("the title screen's data is not the game's")
        boss = boss_code()
        if self.studio:                                 # (the Studio's title screen: its own rows, its tiles and colours)
            from . import studio_title
            from .core.ppu import decode_tiles
            self.title_art = studio_title.build(self.studio, self.prg, decode_tiles(self.chr), patched=True)
            table[:] = self.title_art["table"]
            for at, data in ((studio_title.PAL1, self.title_art["pal1"]), (studio_title.PAL2, self.title_art["pal2"])):
                self.banks[studio_title.PAL_BANK][at - 0x8000:at - 0x8000 + 12] = data
            chunks = []
        for begin, first, last in chunks:
            if begin not in numbers:
                continue
            text = self._row(f"title.{numbers[begin]:02}", None)
            if text is None:
                continue
            if first % 32 or last - first != 32:
                raise ValueError("a title row that is not one row of the screen")
            row = bytes(table[first:last])
            column = len(row) - len(row.lstrip(b"\x5f"))
            table[first:last] = b"\x5f" * 32
            x = first + self._column(column, f"title.{numbers[begin]:02}", len(text))
            table[x:x + len(text)] = text
        stream = _run_length(table)
        at = ptr + len(stream)
        if at + boss.size > TITLE_END:
            raise RoomError("the title screen does not fit")
        b0[ptr - 0x8000:TITLE_END - 0x8000] = stream + boss.link(at, {}) + b"\xff" * (TITLE_END - at - boss.size)
        self.places["title"] = (0, ptr, len(stream))
        self.places["boss_chr"] = (0, at, boss.size)
        o = BOSS_CHR_AT - 0x8000
        if bytes(b0[o:o + len(BOSS_CHR_CODE)]) != BOSS_CHR_CODE:
            raise ValueError(f"${BOSS_CHR_AT:04X}: not the game's code")
        b0[o:o + len(BOSS_CHR_CODE)] = bytes((JSR,)) + _word(at) + b"\xea\xea\xea"

    # CHR: the accented letters (bank 1, as the port draws them), the title screen's letters (bank 0)
    def _chr(self):
        out = bytearray(self.chr) + bytearray(b"\xff" * (CHR_BANKS * 0x1000 - len(self.chr)))
        boss = bytearray(self.chr[:0x1000])                       # (the last battle's: bank 0 with the accented letters)
        for char, tile in translation.LETTERS.items():
            base = texts.encode(unicodedata.normalize("NFD", char)[0])[0]
            pixels = tile_bytes(translation.glyph(tile_pixels(self.chr, 256 + base), char))
            out[(256 + tile) * 16:(256 + tile + 1) * 16] = pixels
            boss[tile * 16:(tile + 1) * 16] = pixels
        for char, tile in getattr(self, "extra", {}).items():
            out[tile * 16:(tile + 1) * 16] = tile_bytes(self._title_glyph(char))
        for tile, pixels in (self.title_art or {}).get("tiles", {}).items():
            out[tile * 16:(tile + 1) * 16] = tile_bytes(pixels)
        out[BOSS_CHR * 0x1000:(BOSS_CHR + 1) * 0x1000] = boss
        return bytes(out)

    def _title_glyph(self, char):
        """A letter for CHR bank 0: its base letter of bank 0 with the accent the port draws, or the font's sign (bank 1) in the
        colour of bank 0's letters."""
        base = unicodedata.normalize("NFD", char)[0]
        colour = int(tile_pixels(self.chr, TITLE_LETTERS["A"]).max())
        if base in TITLE_LETTERS and base != char:
            return _accented_capital(tile_pixels(self.chr, TITLE_LETTERS[base]), char)
        sign = texts.encode(char)[0]
        pixels = tile_pixels(self.chr, 256 + sign)
        return np.where(pixels > 0, colour, 0).astype(np.uint8)


def _accented_capital(tile, char):
    """A capital of the title screen's font (8 rows, its shadow on the last) with its accent: the letter squeezed to 6 rows (a
    row that repeats another goes first, then the one closest to its neighbour), the accent the port draws above it."""
    marks = unicodedata.normalize("NFD", char)[1:]
    accent = translation.ACCENTS.get(marks[:1])
    if accent is None:
        return tile.copy()
    body = [tile[r] for r in range(8)]
    while len(body) > 6:
        inner = range(1, len(body) - 1)
        same = [i for i in inner if any((body[i] == body[j]).all() for j in range(len(body)) if j != i)]
        if same:
            body.pop(same[0])
        else:
            body.pop(min(inner, key=lambda i: min(int((body[i] != body[i - 1]).sum()), int((body[i] != body[i + 1]).sum()))))
    value = int(tile.max()) or 1
    out = np.zeros((8, 8), dtype=tile.dtype)
    for r, row in enumerate(accent):
        out[r] = [value if c == "#" else 0 for c in row]
    out[2:] = body
    return out


def _word(value):
    return bytes((value & 0xFF, value >> 8))


def _run_length(table):
    """The title's name table as IntroGFXTbl writes it: repeats ($F7 count tile) for 4 identical tiles or more (and for the
    bytes $F7 and $FC themselves), the end ($FC) after the 1024 bytes."""
    out, i = bytearray(), 0
    while i < len(table):
        j = i
        while j < len(table) and table[j] == table[i] and j - i < 255:
            j += 1
        if j - i >= 4 or table[i] in (REPEAT, ROW_END):
            out += bytes((REPEAT, j - i, table[i]))
        else:
            out += table[i:j]
        i = j
    return bytes(out) + bytes((ROW_END,))


def build(data, found, studio=None):
    """The patched ROM (an iNES file) of `data` (the player's ROM, an iNES file) with the texts `found` ({key: text}), and the
    title screen of the hub's Studio `studio` (its file) when given."""
    return Patcher(data, found, studio).build()


def read_rom(path):
    """(the ROM's iNES bytes, the name of the .nes inside a .zip or None) of the player's file."""
    path = Path(path)
    data = path.read_bytes()
    if data[:2] == b"PK":
        with zipfile.ZipFile(path) as archive:
            names = [n for n in archive.namelist() if n.lower().endswith(".nes")]
            if not names:
                raise ValueError(f"{path.name}: no .nes file in the archive")
            return archive.read(names[0]), names[0]
    return data, None


def write(src, dest, found, studio=None):
    """The patched ROM of the player's file `src` written at `dest`, in the same format: a .zip (holding the .nes under its own
    name) for a .zip, else the .nes. -> dest"""
    data, inner = read_rom(src)
    patched = build(data, found, studio)
    dest = Path(dest)
    tmp = dest.with_name(dest.name + ".tmp")
    if inner is not None:
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.writestr(inner, patched)
        tmp.write_bytes(buffer.getvalue())
    else:
        tmp.write_bytes(patched)
    tmp.replace(dest)
    return dest


def main(argv):
    if len(argv) != 4:
        print(__doc__.split("\n\n")[1])
        return 2
    print(write(argv[1], argv[3], pack_texts(argv[2])))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
