"""A translation of the game's texts (the "game" part of languages/<code>.json; in English, what was corrected of the ROM's own), applied to
the port's copy of the ROM when the port starts or the language changes; the player's ROM file is never changed. Dragon Warrior (USA), first version (PRG0); names of the community
disassembly; see the hooks listed in CLAUDE.md.

- Dialogs: the game finds a text (FindDialogEntry) then reads it a letter at a time (GetROMByte); the port gives it the translated
  letters instead (no limit of length: the dialog bank is full).
- Names (items, spells, enemies): every name the game shows goes through WndBuildTempBuf; the port fills its buffer itself.
- Windows: their data rebuilt with the translated texts (same rows), in bank 1 of the copy (the window data and the unused bytes
  after the spell names), their pointers updated.
- Font: accented letters drawn in tiles the game does not show (duplicates of blank tiles, signs no French text uses), from the
  ROM's own letters (the letter a row lower or squeezed by a row, the accent above). Other accented letters lose their accent.
  The dialog window's scroll (Scroll1Line) moves only the bytes it takes for text, below $76: its limit is raised so that the
  letters in $78-$7A scroll with the others ("où" stayed in place and blocked the letters written after it).
- {a_enemy}: the article of the enemy's name in the translation (enemy.NN.article), then its name.
- A name on two lines (items, enemies) whose first line ends with "-" is one word: in dialogs its two parts are joined without the
  hyphen and the space.
- The last battle (LoadEndBossGFX) shows CHR bank 0 at both pattern tables: its letters are bank 0's, where the accented
  letters' tiles are pictures of the title and the credits. The port adds a CHR bank (4: bank 0 with the accented letters)
  and shows it instead, as the patched ROM does (patched_rom.py).
- The title screen and the end credits (screens.py): their rows of tiles rebuilt, the credits' read at an address of the port's
  (NES.given: longer than the game's), their letters in a CHR bank of their own (5).
- The dialog being read (its key and the letters read) is part of the savestates (machine.extras).
The Japanese version has no translation: what was corrected of its own texts alone (the "game" of ja-jp.json: japanese.Corrections), and
the names the port's menu shows (its own in Japanese, else those of the US ROM, `names`, or of the language's file).
"""

import json
import re
from pathlib import Path

import numpy as np

from . import japanese, screens, script, texts, versions
from .screens import ACCENTS, CEDILLA

FOLDER = Path(__file__).resolve().parent / "languages"
PRG0 = 0xCAAF5C6B                     # the version the addresses are for
OWN, JAPANESE = "en-us", "ja-jp"      # the ROMs' own languages
GIVEN = 0x5000                        # where the end credits of a translation are read (NES.given)
FONT_TABLE = 1                        # the 256 background tiles with the letters

# Hooks (bank 1).
FIND_DIALOG, GET_ROM_BYTE, AFTER_ROM_BYTE = 0xB532, 0xB679, 0xB685
BUILD_TEMP_BUF, TEMP_BUF_DONE = 0xA842, 0xA878
ITEM_HALVES_BLANK, ITEM_SECOND_HALF = 0xB768, 0xB76E    # GetDescHalves: the blank between an item's two parts (dialogs)
ENEMY_HALVES_BLANK, ENEMY_SECOND_HALF = 0xB8B9, 0xB8BF  # GetEnName: the blank between an enemy's two parts
WINDOW_POINTERS, WINDOW_COUNT = 0xAF6C, 34
SCROLL_TEXT_LIMIT = (0xB96F, 0xB979)  # Scroll1Line: CMP #$76 (is it a text byte?), twice
FREE = (0xBE9F, 0xBFD8)               # unused bytes after the spell names (bank 1)
# RAM: EnNumber; cartridge RAM (offsets from $6000): DescPtr is in RAM ($A1), TempBuffer, SubBufLength.
EN_NUMBER, DESC_PTR, TEMP_BUFFER, SUB_BUF_LENGTH = 0xE0, 0xA1, 0x4CA, 0x4E2
WORK_BUFFER, NAME_BUFFER = 0x52C, 0x554
DASH = 0x49
# The last battle (bank 0): LoadEndBossGFX's JSR Bank0ToCHR0 / JSR Bank0ToCHR1, then on; ActiveNT0 and ActiveNT1 (cartridge RAM)
BOSS_CHR, BOSS_CHR_AT, BOSS_CHR_DONE = 4, 0xBB14, 0xBB1A
ACTIVE_NT0, ACTIVE_NT1 = 0x002, 0x003

# Accented letters -> tiles they are drawn in (none of them is shown by the game: “ ” and ‥ are in no text, $51 / $53 / $54 are
# other quote tiles, $55 / $56 / $78-$7A copies of the blank tile, ; is in no French text). Window data needs tiles under $80.
LETTERS = {"é": 0x3E, "è": 0x3F, "à": 0x45, "ê": 0x51, "î": 0x54, "â": 0x55, "ô": 0x56, "û": 0x78, "ù": 0x79, "ç": 0x7A,
           "É": 0x4D}


GLUED = re.compile(r" (?=[!?:;»])|(?<=«) ")       # (French: a space that never ends a line)


def dialog_bytes(text):
    """The game's bytes of a dialog's text: a space that never ends a line is the game's other blank, which does not end a word."""
    return texts.encode(GLUED.sub("{blank}", text), LETTERS)


def available(code):
    path = FOLDER / f"{code}.json"
    return path if path.is_file() else None


def read(code):
    """{key: text} of a translation (the texts done only)."""
    path = available(code)
    if not path:
        return {}
    return {e["key"]: e["text"] for e in json.loads(path.read_text("utf-8")).get("game", []) if e.get("text")}


def glyph(tile, char):
    """The 8x8 tile of an accented letter, from its letter's tile (pixel values kept)."""
    import unicodedata
    import numpy as np
    base, *marks = unicodedata.normalize("NFD", char)
    value = int(tile.max()) or 1
    rows = [r for r in range(8) if tile[r].any()]
    out = np.zeros((8, 8), dtype=tile.dtype)
    if marks and marks[0] == "̧":
        out[:] = tile
        out[7] = [value if c == "#" else 0 for c in CEDILLA]
        return out
    accent = ACCENTS.get(marks[0]) if marks else None
    if accent is None:
        return tile.copy()
    if base in "ij":
        out[3:] = tile[3:]                                      # (the dot goes, the accent takes its place)
    else:
        body = [tile[r] for r in rows]
        while len(body) > 5:                                    # (squeezed to 5 rows: one of two equal rows goes)
            same = [i for i in range(1, len(body)) if (body[i] == body[i - 1]).all()]
            body.pop(same[0] if same else len(body) // 2)
        for i, row in enumerate(body):
            out[7 - len(body) + i] = row                        # (its last row where the letters end: row 6)
    for r, row in enumerate(accent):
        out[r] = [value if c == "#" else 0 for c in row]
    return out


def article_capital(before):
    """{a_enemy} at a sentence's start (its article with a capital): nothing but codes and blanks before it in the text, or the
    end of a sentence."""
    plain = re.sub(r"\{[a-z_]+\}|\s", "", before)
    return not plain or plain[-1] in ".!?‘"


def window_data(prg, items, text_bytes):
    """The windows' data rebuilt with the translated texts (`text_bytes(key)`: a text's game bytes in the language applied): rows
    of the same width. -> ([(start address, data, None for a window that cannot be rebuilt)], (first, last): the space of the
    original data in bank 1). Shared by the port and the patched ROM (patched_rom.py)."""
    layouts = texts.windows(prg)
    counts, built = {}, []
    for name, start, header, rows, tail in layouts:
        try:
            data = header + build_window(name, rows, counts, items, text_bytes) + tail
        except ValueError:
            data = None
        built.append((start, data))
    first = min(start for start, _ in built)
    last = max(start + len(header) + _original_size(rows) + len(tail) for (_, start, header, rows, tail) in layouts)
    return built, (first, last)


def window_pointers(bank, moved):
    """WndwDataPtrTbl of bank 1 (a bytearray of the bank) pointing at the windows' new places (`moved`: old start -> new).
    -> False when a window has no new place."""
    for i in range(WINDOW_COUNT):
        o = WINDOW_POINTERS - 0x8000 + 2 * i
        new = moved.get(bank[o] | (bank[o + 1] << 8))
        if new is None:
            return False
        bank[o], bank[o + 1] = new & 0xFF, new >> 8
    return True


def _original_size(items):
    size = 0
    for item in items:
        if item["kind"] == "text":
            size += len(item["data"])                           # (words joined by one blank: the blank was a byte too)
        else:
            size += 1
    return size


def build_window(name, items, counts, known, text_bytes):
    """The rows of a window with its texts translated: each text's length change taken from the blanks after it (or before it,
    a label just before a field). A text longer than its room is cut (the workbook's Check shows it). `known`: the game's texts
    by key (texts.extract)."""
    items = [dict(item, rest=item.get("count") == 0) for item in items]
    for i, item in enumerate(items):
        if item["kind"] != "text" or (name == "alphabet" and len(item["data"]) == 1):
            continue
        counts[name] = counts.get(name, 0) + 1
        key = f"window.{name}.{counts[name]:02}"
        new = bytearray(text_bytes(key) if key in known else bytes(item["data"]))
        limit = known[key].limit if key in known else None
        if limit is not None and len(new) > limit:
            del new[limit:]                                     # (too long for its room: cut, the window stays translated)
        change = len(item["data"]) - len(new)
        row = item["row"]
        after = items[i + 1] if i + 1 < len(items) and items[i + 1]["row"] == row else None
        before = items[i - 1] if i > 0 and items[i - 1]["row"] == row else None
        if change and after and after["kind"] == "field" and before and before["kind"] == "blank" and before["count"]:
            before["count"] += change
            if before["count"] < 0:
                raise ValueError(key)
        elif change and after and after["kind"] == "blank" and after["count"]:
            after["count"] += change
            if after["count"] < 0:
                raise ValueError(key)
        elif change and after and after["kind"] == "blank":
            after["n"] += change                                # (blanks to the end of the row: none left, none written)
            if after["n"] < 0:
                raise ValueError(key)
            after["dropped"] = after["n"] == 0
        elif change > 0:
            new += b"\x5f" * change
        elif change < 0:
            raise ValueError(key)
        item["data"] = new
    out = bytearray()
    for item in items:
        if item["kind"] == "text":
            out += item["data"]
        elif item["kind"] == "field":
            out.append(item["byte"])
        elif item.get("dropped"):
            continue
        elif item["rest"]:
            out.append(0x80 | (item["code"] << 3))              # (to the end of the row)
        else:
            count = item["count"]
            while count > 7:
                out.append(0x80 | (item["code"] << 3) | 7)
                count -= 7
            if count:
                out.append(0x80 | (item["code"] << 3) | count)
    return bytes(out)


class Translation:
    def __init__(self, machine, rom_crc, names=None):
        """`names`: for the Japanese version, the US program (the names of the menu), or None."""
        self.machine, self.rom_crc = machine, rom_crc
        self.japanese = versions.japanese(machine)
        self.code = None
        self.plain = False                                      # the normal game: the ROM's own texts as they are, without what was corrected of them
        mapper = machine.mapper
        self.banks = list(mapper.prg_banks)                     # (the ROM as it is)
        self.prg = (names or b"") if self.japanese else b"".join(self.banks)
        self.items = {t.key: t for t in texts.extract(self.prg)} if self.prg else {}
        self.tiles = machine.ppu.tiles[FONT_TABLE * 256:(FONT_TABLE + 1) * 256].copy()
        self.tiles0 = machine.ppu.tiles[:256].copy()            # (CHR bank 0 as it is: the Studio's title screen changes it, studio_title.py)
        self.done = {}                                          # key -> game bytes of the translation applied
        self.key = None                                         # the dialog the game is reading (its key, its letters, the next one)
        self.dialog = None
        self.position = 0
        machine.extras["translation"] = (self._state, self._set_state)
        if self.japanese:
            self.own = japanese.Corrections(machine, lambda key: setattr(self, "key", key))
            return
        table = texts._description_table
        self.names = {table(self.prg, 1): ("spell.{:02}", None), table(self.prg, 2): ("item.{:02}.1", 1),
                      table(self.prg, 3): ("item.{:02}.2", 2), table(self.prg, 4): ("item_b.{:02}.1", 1),
                      table(self.prg, 5): ("item_b.{:02}.2", 2), table(self.prg, 7): ("enemy.{:02}.1", 1),
                      table(self.prg, 8): ("enemy.{:02}.2", 2)}
        hooks = machine.cpu.hooks
        hooks[FIND_DIALOG] = self._find_dialog
        hooks[GET_ROM_BYTE] = self._rom_byte
        hooks[BUILD_TEMP_BUF] = self._name
        hooks[ITEM_HALVES_BLANK] = lambda cpu: self._join(cpu, WORK_BUFFER, ITEM_SECOND_HALF)
        hooks[ENEMY_HALVES_BLANK] = lambda cpu: self._join(cpu, NAME_BUFFER, ENEMY_SECOND_HALF)
        self._add_banks()
        script.chain(machine, BOSS_CHR_AT, self._boss_chr, bank=0)
        script.chain(machine, screens.CREDITS_CHR_AT, self._credits_chr, bank=1)

    # --- applying a language ---
    def apply(self, code, force=False):
        """The game in language `code` (its file in languages/), or as the ROM has it (no file, another version of the game).
        `force`: the banks made again even for the same language (the randomizer's patches go on them after). -> True when a
        translation is applied."""
        found = ({} if self.plain and (self.japanese or code == OWN) else read(JAPANESE) if self.japanese else
                 read(code) if self.rom_crc == PRG0 else {})
        if code == self.code and bool(found) == bool(self.done) and not force:
            return bool(self.done)
        self.code, self.done = code, {}
        mapper, ppu = self.machine.mapper, self.machine.ppu
        mapper.prg_banks[:] = self.banks
        ppu.tiles[FONT_TABLE * 256:(FONT_TABLE + 1) * 256] = self.tiles
        ppu.tiles[:256] = self.tiles0
        boss = mapper.chr_count > BOSS_CHR and not self.japanese
        if boss:
            ppu.tiles[BOSS_CHR * 256:(BOSS_CHR + 1) * 256] = ppu.tiles[:256]
        if self.japanese:
            mapper.prg_banks[:], self.done = self.own.apply(found), found
        elif found:
            self.done = {key: self._bytes(key, text) for key, text in found.items() if key in self.items}
            for char, tile in LETTERS.items():
                base = texts.encode(__import__("unicodedata").normalize("NFD", char)[0])
                ppu.tiles[FONT_TABLE * 256 + tile] = glyph(self.tiles[base[0]], char)
                if boss:
                    ppu.tiles[BOSS_CHR * 256 + tile] = ppu.tiles[FONT_TABLE * 256 + tile]
            bank = bytearray(self._windows(bytearray(self.banks[1])))
            for at in SCROLL_TEXT_LIMIT:
                if bank[at - 0x8000 - 1: at - 0x8000 + 1] == b"\xc9\x76":       # (CMP #$76, as the ROM has it)
                    bank[at - 0x8000] = max(LETTERS.values()) + 1
            self._screens(found, bank)
            mapper.prg_banks[1] = bytes(bank)
        from . import studio_title
        studio_title.apply(self, code)                          # (the hub's Studio: the language's title screen, when it asks for it)
        mapper.update()
        if self.dialog is not None:                             # (a dialog being read goes on in the new language)
            self.dialog = self._dialog(self.key)
        return bool(self.done)

    def _screens(self, found, bank1):
        """The title screen and the end credits in the translation (`bank1`: the program's, being made)."""
        mapper, ppu = self.machine.mapper, self.machine.ppu
        rows = screens.Screens(self.prg, lambda n: (self.tiles0 if n < 256 else self.tiles)[n & 0xFF], self.items, found)
        if rows.translated("credits."):
            data, o = rows.credits(), screens.CREDITS_PTR - 0x8000
            self.machine.given[:len(data)] = data
            bank1[o], bank1[o + 1] = GIVEN & 0xFF, GIVEN >> 8
        if mapper.chr_count > screens.CREDITS_CHR:
            ppu.tiles[screens.CREDITS_CHR * 256:(screens.CREDITS_CHR + 1) * 256] = self.tiles0
            for tile, pixels in rows.drawn(rows.credits_letters).items():
                ppu.tiles[screens.CREDITS_CHR * 256 + tile] = pixels
        if rows.translated("title."):
            ptr, table = rows.title()
            stream, bank0 = screens.run_length(table), bytearray(self.banks[0])
            if ptr + len(stream) <= screens.TITLE_END:
                bank0[ptr - 0x8000:ptr - 0x8000 + len(stream)] = stream
                mapper.prg_banks[0] = bytes(bank0)
                for tile, pixels in rows.drawn(rows.title_letters).items():
                    ppu.tiles[tile] = pixels

    def name(self, key):
        """A name of the game (item.NN, item_b.NN, enemy.NN: its two parts joined; spell.NN) in the language applied."""
        if self.japanese and self.code == JAPANESE:
            key += "" if key.startswith("spell.") else ".1"
            return self.done.get(key) or self.own.texts.get(key, "")
        found = read_cache(self.code) if self.done or self.japanese else {}
        parts = []
        for k in ((key,) if key.startswith("spell.") else (key + ".1", key + ".2")):
            text = found.get(k) or (self.items[k].english if k in self.items else "")
            parts.append("" if text == texts.EMPTY else text)
        return " ".join(p for p in parts if p)

    def source(self, key):
        """(the language whose file holds what the game shows at `key`, the ROM's own text there when that language is the ROM's)."""
        if self.japanese:
            return JAPANESE, self.own.texts.get(key, "")
        return self.code, self.items[key].english if self.code == OWN else None

    def _bytes(self, key, text):
        if text == texts.EMPTY:
            return b""
        return texts.encode(text, LETTERS)

    def text_bytes(self, key):
        """The game bytes of a text in the language applied (its translation, else the ROM's text with the same letters)."""
        if key in self.done:
            return self.done[key]
        item = self.items.get(key)
        return texts.encode(item.english, LETTERS) if item and self.done else (item.raw if item else b"")

    # --- windows ---
    def _windows(self, bank):
        """Bank 1 with the windows' data rebuilt with the translated texts (rows of the same width), packed in the space of the
        original data then in the unused bytes; WndwDataPtrTbl updated. A window that cannot be rebuilt stays as it is."""
        built, (first, last) = window_data(self.prg, self.items, self.text_bytes)
        regions = [[first, last], list(FREE)]
        moved = {}
        for start, data in built:
            if data is None:
                continue
            for region in regions:
                if region[0] + len(data) <= region[1]:
                    o = region[0] - 0x8000
                    bank[o:o + len(data)] = data
                    moved[start] = region[0]
                    region[0] += len(data)
                    break
            else:
                return bytes(self.banks[1])                     # (no room: the windows stay as they are)
        if not window_pointers(bank, moved):
            return bytes(self.banks[1])
        return bytes(bank)

    def _window(self, name, items, counts):
        return build_window(name, items, counts, self.items, self.text_bytes)

    # --- hooks (bank 1; they let the game's code go on when nothing is translated) ---
    def _bank1(self):
        mapper = self.machine.mapper
        return mapper.prg_slots[0] is mapper.prg_banks[1]

    def _find_dialog(self, cpu):
        self.key = self.dialog = None
        if not self._bank1():
            return False
        block = ((cpu.x & 1) << 4) + (cpu.a >> 4) + 1
        key = f"dialog.{block:02}.{cpu.a & 0x0F:02}"
        if key in self.items:
            self.key, self.dialog, self.position = key, self._dialog(key) if self.done else None, 0      # (the key alone without a translation: the edit mode)
        return False

    def _dialog(self, key):
        """The letters of a dialog in the language applied (the ROM's own when no translation is)."""
        if key in self.done:
            text = self._articles(self._source(key))
            return dialog_bytes(text) if text != texts.EMPTY else b""
        return self.text_bytes(key) if self.done else self.items[key].raw

    def _state(self):
        return {"key": self.key, "position": self.position} if self.dialog is not None else None

    def _set_state(self, state):
        self.key = state.get("key") if state else None
        if self.key not in self.items:
            self.key = None
        self.dialog = self._dialog(self.key) if self.key else None
        self.position = state.get("position", 0) if self.key else 0

    def _source(self, key):
        return read_cache(self.code).get(key, "")

    def _articles(self, text):
        """{a_enemy}: the article of the enemy shown (its translation, else "a" / "an"), then its name; capital at a sentence's start."""
        if "{a_enemy}" not in text:
            return text
        n = self.machine.ram[EN_NUMBER]
        key = f"enemy.{n:02}.article"
        article = read_cache(self.code).get(key) or (self.items[key].english if key in self.items else "")
        article = "" if article == texts.EMPTY else article
        parts = text.split("{a_enemy}")
        out = parts[0]
        for part in parts[1:]:
            word = article[:1].upper() + article[1:] if article_capital(out) else article
            out += (f"{word} {{enemy}}" if word else "{enemy}") + part
        return out

    def _rom_byte(self, cpu):
        if self.dialog is None or not self._bank1():
            return False
        cpu.a = self.dialog[self.position] if self.position < len(self.dialog) else 0xFC
        self.position += 1
        cpu.pc = AFTER_ROM_BYTE
        return True

    def _add_banks(self):
        """CHR banks 4 and 5 (the game has 0-3): two copies of bank 0, where apply() draws the accented letters (the last battle's,
        the end credits')."""
        ppu, mapper = self.machine.ppu, self.machine.mapper
        if mapper.chr_count != BOSS_CHR:
            return
        ppu.tiles = np.concatenate([ppu.tiles, ppu.tiles[:256], ppu.tiles[:256]])
        ppu.chr_rom = mapper.chr_rom = bytes(ppu.chr_rom) + 2 * bytes(ppu.chr_rom[:0x1000])
        mapper.chr_count += 2

    def _boss_chr(self, cpu):
        """LoadEndBossGFX, a translation applied: CHR bank 4 at both pattern tables instead of bank 0 (as the game's own
        routines leave them: ActiveNT0, ActiveNT1, the MMC1's registers)."""
        mapper = self.machine.mapper
        if not self.done or mapper.chr_count <= BOSS_CHR:
            return False
        prg_ram = self.machine.prg_ram
        prg_ram[ACTIVE_NT0] = prg_ram[ACTIVE_NT1] = BOSS_CHR
        mapper.chr0 = mapper.chr1 = BOSS_CHR
        mapper.update()
        cpu.pc = BOSS_CHR_DONE
        return True

    def _credits_chr(self, cpu):
        """DoEndCredits, a translation applied: its CHR bank instead of bank 0 (as Bank0ToCHR0 would leave it)."""
        mapper = self.machine.mapper
        if not self.done or mapper.chr_count <= screens.CREDITS_CHR:
            return False
        self.machine.prg_ram[ACTIVE_NT0] = mapper.chr0 = screens.CREDITS_CHR
        mapper.update()
        cpu.pc = screens.CREDITS_CHR_AT + len(screens.CREDITS_CHR_CODE)
        return True

    def _join(self, cpu, buffer, second_half):
        """An item's or enemy's name whose first part ends with "-": its second part replaces the hyphen (no blank between)."""
        if not self.done or not self._bank1() or cpu.y == 0 or self.machine.prg_ram[buffer + cpu.y - 1] != DASH:
            return False
        cpu.y -= 1
        cpu.pc = second_half
        return True

    def _name(self, cpu):
        if not self.done or not self._bank1():
            return False
        ram = self.machine.ram
        base = ram[DESC_PTR] | (ram[DESC_PTR + 1] << 8)
        if base not in self.names or cpu.a == 0:
            return False
        pattern, _ = self.names[base]
        key = pattern.format(cpu.a - 1)
        if key not in self.items:
            return False
        data = self.text_bytes(key)
        prg_ram = self.machine.prg_ram
        length = prg_ram[SUB_BUF_LENGTH]
        data = data[:length]
        for i, b in enumerate(data):
            prg_ram[TEMP_BUFFER + length - 1 - i] = b
        cpu.x, cpu.y = length - len(data), len(data)
        cpu.pc = TEMP_BUF_DONE
        return True


_CACHE = {}


def read_cache(code):
    if code not in _CACHE:
        _CACHE[code] = read(code)
    return _CACHE[code]
