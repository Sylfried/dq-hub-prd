"""The game's texts, read from the player's ROM (never stored in the repository): each has a key, where it is shown and its room.

A translation (the "game" part of languages/<code>.json) holds only keys and their texts in another language; the port applies it to its copy of
the ROM in memory when it starts (the player's file is never changed). Addresses are for Dragon Warrior (USA); names from the
community disassembly.

Texts are written with the game's letters and a few codes in braces for what the game puts in itself:
{hero} the hero's name, {enemy} / {a_enemy} an enemy's name (with "a" / "an"), {item} / {a_item} an item, {spell} a spell,
{amount} a number, {amount_points} a number and "Point(s)", {points} "Point(s)", {s} the plural s, {wait} the ▼ waiting for a
button, {blank} the game's other blank, {indent} lines after it indented; a new line is a line break. Bytes without a letter are
written {xx} (hexadecimal). In a translation, {empty} is a text left empty on purpose (an empty text stays in English: an item or
enemy name on one line where the English has two).
"""

import re
from dataclasses import dataclass, field

BANK = 0x4000

# Letters: the font tiles of the game (game.FONT for those the port draws too).
CHARS = {**{d: str(d) for d in range(10)},
         **{0x0A + i: chr(ord("a") + i) for i in range(26)},
         **{0x24 + i: chr(ord("A") + i) for i in range(26)},
         0x3E: "“", 0x3F: "”", 0x40: "’", 0x41: "*", 0x42: "▶", 0x43: "▼", 0x44: ":", 0x45: "‥", 0x47: ".", 0x48: ",", 0x49: "-",
         0x4B: "?", 0x4C: "!", 0x4D: ";", 0x4E: ")", 0x4F: "(", 0x50: "‘", 0x51: "‘", 0x52: ".’", 0x53: "’", 0x54: "’",
         0x5F: " "}
# Codes of the dialog texts (TXT_* of the disassembly).
CODES = {0x57: "{indent}", 0x60: "{blank}", 0xEF: "{s}", 0xF0: "{points}", 0xF1: "{a_enemy}", 0xF2: "{a_item}",
         0xF3: "{amount_points}", 0xF4: "{enemy}", 0xF5: "{amount}", 0xF6: "{spell}", 0xF7: "{item}", 0xF8: "{hero}",
         0xF9: "{copy}", 0xFA: "{end_sub}", 0xFB: "{wait}", 0xFD: "\n", 0xFE: "{nop}"}
END = (0xFC, 0xFF)
EMPTY = "{empty}"                    # (translations only: nothing, where the English has something)
TITLE_CHARS = {**{b: c for b, c in CHARS.items() if not 0x0A <= b <= 0x23}, 0x60: " ", 0x61: ".", 0x62: "©", 0x63: "-"}
# (the title screen and the credits: capitals only, their own tiles; their lowercase tiles are pictures)

# Where the texts are (bank, address).
DIALOG_BLOCKS = (2, 0x8002)          # BankPointers + 2: the 19 text blocks of 16 entries; BankPointers ($8000) = the intro routine
DIALOG_LINE = 22                     # letters per line of the dialog window (CalcWndYByteNum)
DESCRIPTIONS = (1, 0xA830)           # DescPtrTbl: windows, spell names, item names (2 tables, 2 halves), costs, enemy names (2 halves)
CREDITS = (1, 0x948B)                # EndCreditDatPtr
CREDITS_END = 0x994F                 # (CopyTrsrTbl follows them)
TITLE = (0, 0xBDCA)                  # IntroGFXTblPtr
SCREEN = 32                          # tiles in a row of the screen

WINDOW_NAMES = ("popup", "status", "dialog", "command", "command_battle", "spell", "spell_2", "inventory", "shop", "yes_no",
                "buy_sell", "alphabet", "message_speed", "input_name", "name_entry", "continue_change_erase", "full_menu",
                "new_quest", "logs_1", "logs_2", "logs_12", "logs_3", "logs_13", "logs_23", "logs_123", "logs_1_b", "logs_2_b",
                "logs_12_b", "logs_3_b", "logs_13_b", "logs_23_b", "logs_123_b", "erase_log", "yes_no_2")
WINDOW_WHERE = {
    "popup": "Status window always shown while walking (name, level, HP, MP, gold, experience)",
    "status": "STATUS command: the hero's full status",
    "command": "Command window (A button while walking)",
    "command_battle": "Command window in battle",
    "talk": "TALK command: which way",
    "spell": "SPELL command: list of spells",
    "inventory": "ITEM command: the hero's items",
    "shop": "Shop: what is for sale and its price",
    "yes_no": "Yes / no choice",
    "buy_sell": "Shop: buy or sell",
    "alphabet": "Name entry: the letters",
    "message_speed": "Message speed choice (new quest, title menu)",
    "input_name": "Name entry: title of the window",
    "name_entry": "Name entry: the name typed",
    "continue_change_erase": "Title menu (some adventure logs used)",
    "full_menu": "Title menu (all three adventure logs used, or some free)",
    "new_quest": "Title menu (no adventure log yet)",
    "erase_log": "Title menu: erasing an adventure log",
    "yes_no_2": "Yes / no choice (title menu)",
}
# Window fields filled by the game: control code (bits 6-3 of a byte $80-$FF) -> tiles they take (None: lists, rows of their own).
FIELDS = {2: 3, 3: 5, 4: 2, 5: 5, 7: None, 8: None, 9: 5, 10: 0, 11: 3, 13: None}


@dataclass
class Text:
    key: str
    english: str
    kind: str                         # dialog, item, spell, enemy, window, credits, title
    where: str
    limit: int = None                 # letters at most (None: no limit; dialogs: per_line)
    per_line: int = None              # letters per line (dialogs: the game breaks lines itself)
    note: str = ""
    raw: bytes = field(default=b"", repr=False)


def _offset(bank, address):
    return (3 if address >= 0xC000 else bank) * BANK + (address & 0x3FFF)


def _word(prg, bank, address):
    o = _offset(bank, address)
    return prg[o] | (prg[o + 1] << 8)


def encode(text, letters=None):
    """The game's bytes of a text (the reverse of decode). `letters`: more letters (char -> tile), the accented ones a translation
    adds to the font. A letter the font lacks loses its accent, else becomes "?"; ’ between two letters is the apostrophe that does
    not end a word (the game breaks lines after its other ’); “...” is three periods."""
    import unicodedata
    taken = set((letters or {}).values()) | {0x51, 0x53, 0x54}
    chars = {c: b for b, c in CHARS.items() if b not in taken}
    chars.update({"'": 0x40, ";": 0x48, "«": 0x50, "»": 0x40, "\u00a0": 0x5F})
    chars.update(letters or {})
    codes = {c: b for b, c in CODES.items()}
    out, i = bytearray(), 0
    while i < len(text):
        c = text[i]
        if c == "{":
            j = text.find("}", i)
            name = text[i:j + 1]
            if name in codes:
                out.append(codes[name])
            elif name != EMPTY and re.fullmatch(r"\{[0-9a-f]{2}\}", name):
                out.append(int(name[1:3], 16))
            i = j + 1
            continue
        if c == "\n":
            out.append(0xFD)
        elif c == "…":
            out += b"\x47\x47\x47"
        elif c in ("’", "'") and 0 < i < len(text) - 1 and text[i - 1].isalpha() and text[i + 1].isalpha():
            out.append(0x53)                                     # (apostrophe inside a word)
        elif c in ("’", "'") and out and out[-1] == 0x47 and not (0 < i < len(text) - 1 and text[i + 1].isalpha()):
            out[-1] = 0x52                                       # (".’" in one tile, as the game writes it)
        elif c in chars:
            out.append(chars[c])
        else:
            base = unicodedata.normalize("NFD", c)[0]
            out.append(chars.get(base, 0x4B))
        i += 1
    return bytes(out)


def decode(data, chars=CHARS):
    """The text of the game's bytes (codes in braces, unknown bytes as {xx})."""
    return "".join(chars.get(b) or CODES.get(b) or f"{{{b:02x}}}" for b in data)


def _entries(prg, bank, address, count, stop=None):
    """`count` texts that follow each other from `address`, each ended by $FC or $FF: [(address, bytes)]."""
    out, o = [], _offset(bank, address)
    for _ in range(count):
        if stop is not None and address >= stop:
            break
        start = o
        while prg[o] not in END:
            o += 1
        out.append((address, bytes(prg[start:o])))
        address += o + 1 - start
        o += 1
    return out


def dialogs(prg):
    """The dialog texts: TextBlock1 to 19, 16 entries each: {(block 1-19, entry 0-15): bytes}."""
    bank, table = DIALOG_BLOCKS
    starts = [_word(prg, bank, table + 2 * i) for i in range(19)]
    intro = _word(prg, bank, table - 2)
    out = {}
    for block, start in enumerate(starts, 1):
        stop = starts[block] if block < 19 else intro
        for entry, (_, data) in enumerate(_entries(prg, bank, start, 16, stop)):
            out[(block, entry)] = data
    return out


def _description_table(prg, n):
    bank, table = DESCRIPTIONS
    return _word(prg, bank, table + 2 * n)


def _table(prg, n):
    """The names of description table n (up to the next table in the ROM)."""
    starts = sorted(_description_table(prg, i) for i in range(1, 9))
    start = _description_table(prg, n)
    later = [s for s in starts if s > start]
    names = [data for _, data in _entries(prg, 1, start, 64, later[0] if later else start + 0x100)]
    if not later:                                       # (the last table: up to the unused bytes after it)
        names = names[:names.index(b"")] if b"" in names else names
    return names


def _names(prg, first, second):
    """A table of names in two halves (the game shows them on two lines in its windows, joined by a space in dialogs)."""
    one = _table(prg, first)
    two = _table(prg, second) if second is not None else []
    return [(a, two[i] if i < len(two) else b"") for i, a in enumerate(one)]


def windows(prg):
    """The windows' data: [(name, start address, header bytes, items, tail bytes)]. A window: options, height, width, position
    (+ columns and cursor home for a selection window), then its rows (width - 2 tiles: the borders are the game's) of letters and
    control bytes $80-$FF: blanks or border (bits 2-0: how many, 0 = to the end of the row) and fields the game fills. Items (in
    order): {"kind": "text" | "blank" | "field", "row", "x", "n" (tiles)} with "data" (letters; one blank between two words is kept
    in the text, as a space), "code" and "count" (blank: 0 blanks / 1 border, count 0 = to the end of the row) or "byte" (field).
    The tail: from a list (rows the game builds itself) to the end of the window's data, kept as it is."""
    table = _description_table(prg, 0)
    starts = [_word(prg, 1, table + 2 * i) for i in range(len(WINDOW_NAMES))]
    out, done = [], set()
    for name, start in zip(WINDOW_NAMES, starts):
        if start in done:
            continue
        done.add(start)
        later = [t for t in set(starts) if t > start]
        o = _offset(1, start)
        end = _offset(1, min(later)) if later else o + 0x100
        options, height, width = prg[o], prg[o + 1], prg[o + 2]
        rows = height * 2 - 1 if options & 0x20 else height     # (rows of data: single spaced, or one per block)
        size = 6 if options & 0x80 else 4
        header = bytes(prg[o:o + size])
        o += size
        inner, row, x, items, run, listed = width - 2, 0, 0, [], None, False
        while o < end and row < rows:
            b = prg[o]
            if b < 0x80:
                o += 1
                last = items[-1] if items else None
                if run is None and name != "alphabet" and last and last["kind"] == "blank" and last["code"] == 0 \
                        and last["count"] == 1 and last["row"] == row and len(items) > 1 and items[-2]["kind"] == "text" \
                        and items[-2]["row"] == row:
                    run = items[-2]                             # (one blank between two words: one text)
                    items.pop()
                    run["data"].append(0x5F)
                    run["n"] += 1
                if run is None:
                    run = {"kind": "text", "row": row, "x": x, "data": bytearray(), "n": 0}
                    items.append(run)
                run["data"].append(b)
                run["n"] += 1
                x += 1
            else:
                run = None
                code, count = (b & 0x7F) >> 3, b & 0x07
                if code in (0, 1):
                    n = count or max(0, inner - x)
                    items.append({"kind": "blank", "row": row, "x": x, "code": code, "count": count, "n": n})
                elif code == 7 and name == "status":
                    n = inner - x                               # (the equipment: a half of its name, to the end of the row)
                    items.append({"kind": "field", "row": row, "x": x, "byte": b, "n": n})
                elif code in FIELDS and FIELDS[code] is None:
                    listed = True
                    break                                       # (a list: the game builds its rows)
                else:
                    n = FIELDS.get(code) or ((8 if count in (1, 4) else 4) if code == 6 else 0)   # (names: WndShowName)
                    items.append({"kind": "field", "row": row, "x": x, "byte": b, "n": n})
                o += 1
                x += n
            if x >= inner:
                row, x, run = row + 1, 0, None
        out.append((name, start, header, items, bytes(prg[o:end]) if listed or later else b""))
    return out


def _window_texts(prg):
    """The texts of the windows: [(window name, row, column, room, bytes)]."""
    out = []
    for name, _, _, items, _ in windows(prg):
        for i, item in enumerate(items):
            if item["kind"] != "text":
                continue
            r, data = item["row"], item["data"]
            room = len(data)
            following = items[i + 1] if i + 1 < len(items) else None
            if following and following["row"] == r and following["kind"] == "field":
                for before in reversed(items[:i]):              # (a label just before a field: it may begin further left)
                    if before["row"] != r or before["kind"] != "blank":
                        break
                    room += before["n"]
                room -= 1 if room > len(data) else 0
            else:
                for after in items[i + 1:]:
                    if after["row"] != r or after["kind"] != "blank":
                        if after["row"] == r:
                            room -= 1                           # (a blank kept before what follows on the row)
                        break
                    room += after["n"]
            out.append((name, r, item["x"], max(room, len(data)), bytes(data)))
    return out


def _screen_rows(prg, bank, address, end=None, ppu=True, spans=None):
    """Rows of tiles sent to the screen: [(column, bytes)] (credits: PPU address then bytes; title: rows of 32 tiles), $F7 n t =
    n times tile t, $FC end of a row ($FD end of a screen of credits). `spans`: a list that gets, for each row, the offsets in
    `prg` of its data (from its PPU address for the credits) and of its end byte."""
    o = _offset(bank, _word(prg, bank, address))
    stop = _offset(bank, end) if end else None
    rows = []
    while stop is None or o < stop:
        begin = o
        column = 0
        if ppu:
            target = prg[o] | (prg[o + 1] << 8)
            o += 2
            column = target & 0x1F if target < 0x23C0 else None
        data, x = bytearray(), 0
        while prg[o] not in (0xFC, 0xFD):
            if prg[o] == 0xF7:
                count, tile = prg[o + 1], prg[o + 2]
                if tile in TITLE_CHARS and tile != 0x5F:
                    data += bytes([tile]) * count
                elif data:
                    data += b"\x5f" * count if tile == 0x5F else b""
                else:
                    x += count
                o += 3
            else:
                if not data and prg[o] == 0x5F:
                    x += 1
                else:
                    data.append(prg[o])
                o += 1
        o += 1
        if column is not None:
            rows.append(((column if ppu else 0) + x, bytes(data).rstrip(b"\x5f\x60")))
            if spans is not None:
                spans.append((begin, o - 1))
        if not ppu and len(rows) >= 40:
            break
        if not ppu and _offset(bank, address) <= o and prg[o] == 0xFF:
            break
    return rows


def _readable(data):
    return any(0x24 <= b <= 0x3D for b in data) and all(b in TITLE_CHARS for b in data)


COUNTED_ITEMS = (17, 21)                 # herbs and keys: their count after line 1 in the inventory (WndDecDescLength)


def extract(prg):
    """Every text of the game, in order: [Text]."""
    texts = []
    for (block, entry), data in dialogs(prg).items():
        texts.append(Text(f"dialog.{block:02}.{entry:02}", decode(data), "dialog", "Dialog window", per_line=DIALOG_LINE, raw=data,
                          note="The game breaks the lines itself (22 letters per line); a line break forces one."))
    for n, (one, two) in enumerate(_names(prg, 2, 3)):
        counted = n in COUNTED_ITEMS
        for half, data, room in ((1, one, 8 if counted else 9), (2, two, 8)):
            note = "In dialogs the two lines are joined by a space."
            if counted and half == 1:
                note += " The inventory shows how many after line 1 (its 9th column)."
            texts.append(Text(f"item.{n:02}.{half}", decode(data), "item", f"Item name, line {half} (inventory, shops, equipment)",
                              limit=room, raw=data, note=note))
    for n, (one, two) in enumerate(_names(prg, 4, 5)):
        for half, data, room in ((1, one, 9), (2, two, 8)):
            texts.append(Text(f"item_b.{n:02}.{half}", decode(data), "item", f"Item name, line {half} (inventory)",
                              limit=room, raw=data, note="In dialogs the two lines are joined by a space."))
    for n, (data, _) in enumerate(_names(prg, 1, None)):
        texts.append(Text(f"spell.{n:02}", decode(data), "spell", "Spell name (SPELL window, dialogs)", limit=9, raw=data))
    for n, (one, two) in enumerate(_names(prg, 7, 8)):
        for half, data, room in ((1, one, 11), (2, two, 9)):     # (GetEnName: 11 letters, then 9)
            texts.append(Text(f"enemy.{n:02}.{half}", decode(data), "enemy", f"Enemy name, part {half} (battle messages)",
                              limit=room, raw=data, note="Shown in dialogs only: part 1 and part 2 joined by a space."))
    for n, (one, _) in enumerate(_names(prg, 7, 8)):
        article = "an" if decode(one[:1]) in "AEIOU" else "a"   # (the game's own rule: CheckAToAn)
        texts.append(Text(f"enemy.{n:02}.article", article, "article", "Article of the enemy's name in {a_enemy} (when it appears)",
                          limit=4, note="The game adds “a” or “an” itself; a translation gives its own (un / une)."))
    counts = {}
    for name, row, column, room, data in _window_texts(prg):
        if name == "alphabet" and len(data) == 1:
            continue                                            # (the letters of the name entry: kept)
        counts[name] = counts.get(name, 0) + 1
        texts.append(Text(f"window.{name}.{counts[name]:02}", decode(data), "window",
                          f"{WINDOW_WHERE.get(name, 'Title menu: adventure logs')}, row {row + 1}, column {column + 1}",
                          limit=room, raw=data))
    n = 0
    for column, data in _screen_rows(prg, *CREDITS, end=CREDITS_END):
        if _readable(data):
            n += 1
            texts.append(Text(f"credits.{n:02}", decode(data, TITLE_CHARS), "credits", "End credits", limit=SCREEN - 2, raw=data,
                              note="Centred on the screen by the port."))
    n = 0
    for column, data in _screen_rows(prg, *TITLE, ppu=False):
        if _readable(data):
            n += 1
            texts.append(Text(f"title.{n:02}", decode(data, TITLE_CHARS), "title", "Title screen", limit=SCREEN - 2, raw=data,
                              note="Centred on the screen by the port."))
    return texts
