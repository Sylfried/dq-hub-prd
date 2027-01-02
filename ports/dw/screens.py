"""The title screen's and the end credits' rows in a translation ("title.NN", "credits.NN"), as the port (translation.py) and the patched
ROM (patched_rom.py) both show them: each row the translation's, centred where the game centred it, else at its own column.
Names of the community disassembly: IntroGFXTbl (bank 0), EndCreditDat (bank 1).

Their letters are CHR bank 0's: capitals alone, its other tiles pictures. Those a translation adds (É, ’...): the title's in two
tiles that no screen shows (the two most used), the credits' in a CHR bank of their own (CREDITS_CHR: bank 0 with these letters in
the tiles the credits do not show), which they show instead of bank 0.
"""

import unicodedata

import numpy as np

from . import texts

BANK = 0x4000
TITLE_PTR, TITLE_END = 0xBDCA, 0xBFD8  # IntroGFXTblPtr (bank 0); the unused bytes after the table up to the bank's tail
CREDITS_PTR, CREDITS = 0x948B, 0x948D  # EndCreditDatPtr, EndCreditDat (bank 1)
CREDITS_CHR, CREDITS_CHR_AT, CREDITS_CHR_CODE = 5, 0x93B0, bytes.fromhex("20a3fc")      # DoEndCredits' JSR Bank0ToCHR0
TITLE_LETTERS = {**{str(d): d for d in range(10)}, **{chr(65 + i): 0x24 + i for i in range(26)}, " ": 0x5F, ".": 0x61,
                 "©": 0x62, "-": 0x63}
TITLE_EXTRA = (0x56, 0x57)            # blank tiles of CHR bank 0 that no screen shows
REPEAT, ROW_END, SCREEN_END = 0xF7, 0xFC, 0xFD
CREDITS_BANG = 0x60                   # (the "!" after some of the credits' rows: a tile of its own, kept)


# The marks the port draws above a letter (two rows of pixels), or under it (one).
ACCENTS = {"́": ("....##..", "...##..."), "̀": ("..##....", "...##..."), "̂": ("...##...", "..#..#..")}
CEDILLA = "...##..."
# The signs of the dialogs' font (bank 1) these screens can show too, and the marks a capital can have.
SIGNS, MARKS = "’:,?!()", {**ACCENTS, "̈": ("..#..#..", "........"), "̃": ("..##.#..", "..#.##.."), "̧": None}


def _written(text):
    """A text as these screens write it."""
    return text.upper().replace("'", "’").replace("…", "...")


def added(found, kind):
    """The letters that the rows `kind` ("title.", "credits.") of a translation need and CHR bank 0 lacks, the most used first."""
    counts = {}
    for key, text in found.items():
        for char in _written(text) if key.startswith(kind) and text and text != texts.EMPTY else "":
            if char not in TITLE_LETTERS and not char.isspace():
                counts[char] = counts.get(char, 0) + 1
    return sorted(counts, key=lambda c: -counts[c])


def unshown(char):
    """These screens cannot draw `char` (it loses its mark, or is left out)."""
    base, *marks = unicodedata.normalize("NFD", _written(char)[0])
    return base not in SIGNS if base not in TITLE_LETTERS else any(m not in MARKS for m in marks)


def credit_tiles(prg):
    """The tiles the end credits show."""
    bank1, out = prg[BANK:2 * BANK], set()
    o, end = CREDITS - 0x8000, texts.CREDITS_END - 0x8000
    while o < end:
        o += 2
        while bank1[o] not in (ROW_END, SCREEN_END):
            out.add(bank1[o + 2] if bank1[o] == REPEAT else bank1[o])
            o += 3 if bank1[o] == REPEAT else 1
        o += 1
    return out


def accented_capital(tile, char):
    """A capital of these screens' font (8 rows, its shadow on the last) with its accent: the letter squeezed to 6 rows (5 for
    one that ends in a point, A: the accent would be lost in it; a row that repeats another goes first, then the one closest to
    its neighbour), the accent the port draws above it."""
    accent = MARKS.get(unicodedata.normalize("NFD", char)[1:2])
    if accent is None:                                           # (a cedilla: under the letter, in its shadow's row)
        out = tile.copy()
        out[7] = [int(tile.max()) if c == "#" else 0 for c in CEDILLA]
        return out
    body = [tile[r] for r in range(8)]
    while len(body) > (5 if (tile[0] > 0).sum() <= 3 else 6):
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
    out[8 - len(body):] = body
    return out


def run_length(table):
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


class Screens:
    def __init__(self, prg, tile, items, found):
        """`prg`: the ROM's program; `tile(n)`: its CHR's tile n (8 x 8 pixels); `items`: its texts by key (texts.extract); `found`:
        {key: text} of the translation."""
        self.prg, self.tile, self.items = prg, tile, items
        self.found = {k: v for k, v in found.items() if k.startswith(("title.", "credits.")) and k in items}
        self.title_letters = dict(zip(added(self.found, "title."), TITLE_EXTRA))
        shown = credit_tiles(prg) | set(TITLE_LETTERS.values()) | {CREDITS_BANG}
        self.credits_letters = dict(zip(added(self.found, "credits."), [i for i in range(256) if i not in shown and i not in (REPEAT, ROW_END, SCREEN_END)]))

    def translated(self, kind):
        return any(k.startswith(kind) for k in self.found)

    def drawn(self, letters):
        """{tile: pixels} of the letters added: the base letter of bank 0 with the accent the port draws, or the font's sign (bank 1)
        in the colour of bank 0's letters."""
        colour, out = int(self.tile(TITLE_LETTERS["A"]).max()), {}
        for char, tile in letters.items():
            base = unicodedata.normalize("NFD", char)[0]
            out[tile] = (accented_capital(self.tile(TITLE_LETTERS[base]), char) if base in TITLE_LETTERS and base != char else
                         np.where(self.tile(256 + texts.encode(char)[0]) > 0, colour, 0).astype(np.uint8))
        return out

    def _encode(self, text, letters):
        out = bytearray()
        for char in _written(text):
            base = unicodedata.normalize("NFD", char)[0]
            tile = TITLE_LETTERS.get(char, letters.get(char, TITLE_LETTERS.get(base)))
            if tile is not None:
                out.append(tile)
        return bytes(out)

    def _column(self, column, key, width, others=()):
        """Where a translated row begins: centred when the game centred it (a title, a heading), else at its own column (a list
        of names, the copyright's table; `others`: the rows of its screen, [(column, length)]: one of those, at the same column
        and not centred, makes it a list)."""
        middle = lambda at, length: abs(at - (texts.SCREEN - length) // 2) <= 1        # noqa: E731
        if middle(column, len(self.items[key].raw)) and not any(at == column and not middle(at, length) for at, length in others):
            return max(0, (texts.SCREEN - width) // 2)
        return max(0, min(column, texts.SCREEN - width))

    def _row(self, key, letters):
        """The bytes of a translated row (cut to the screen), None for one left as it is."""
        text = self.found.get(key)
        if text is None or text == self.items[key].english:
            return None
        return b"" if text == texts.EMPTY else self._encode(text, letters)[:texts.SCREEN - 2]

    def _readable_rows(self, where, **options):
        """{offset in the program where a row begins: its number} of the rows texts.extract gives a key."""
        spans, out, n = [], {}, 0
        rows = texts._screen_rows(self.prg, *where, spans=spans, **options)
        for (_, data), (begin, _) in zip(rows, spans):
            if texts._readable(data):
                n += 1
                out[begin] = n
        return out

    def credits(self):
        """EndCreditDat with the translated rows (a row's own trailing "!" kept)."""
        original, numbers = self.prg[BANK:2 * BANK], self._readable_rows(texts.CREDITS, end=texts.CREDITS_END)
        o, end = CREDITS - 0x8000, texts.CREDITS_END - 0x8000
        screens, rows = [], []                                  # [[(its place on the screen, its bytes, its end, its key)]]
        while o < end:
            begin, target = BANK + o, original[o] | (original[o + 1] << 8)
            start = o = o + 2
            while original[o] not in (ROW_END, SCREEN_END):
                o += 3 if original[o] == REPEAT else 1
            rows.append((target, original[start:o], original[o], f"credits.{numbers[begin]:02}" if begin in numbers else None))
            if original[o] == SCREEN_END:
                screens.append(rows)
                rows = []
            o += 1
        out = bytearray()
        for rows in [*screens, rows]:
            lead = lambda data: len(data) - len(data.lstrip(b"\x5f"))                # noqa: E731
            placed = [((t & 0x1F) + lead(d), len(self.items[k].raw)) for t, d, _, k in rows if k]
            for target, data, stop, key in rows:
                text = self._row(key, self.credits_letters) if key else None
                if text is not None:
                    target = (target & ~0x1F) + self._column((target & 0x1F) + lead(data), key, len(text), placed)
                    data = text + (bytes((CREDITS_BANG,)) if data.endswith(bytes((CREDITS_BANG,))) else b"")
                out += bytes((target & 0xFF, target >> 8)) + data + bytes((stop,))
        return bytes(out)

    def title(self):
        """(IntroGFXTbl's address, its name table of 1024 tiles) with the translated rows."""
        bank0, numbers = self.prg[:BANK], self._readable_rows(texts.TITLE, ppu=False)
        ptr = bank0[TITLE_PTR - 0x8000] | (bank0[TITLE_PTR - 0x8000 + 1] << 8)
        o, table, chunks = ptr - 0x8000, bytearray(), []
        begin, first = o, 0
        while True:
            b = bank0[o]
            o += 1
            if b == ROW_END:
                chunks.append((begin, first, len(table)))
                begin, first = o, len(table)
                if len(table) >= 0x400:
                    break
            elif b == REPEAT:
                table += bytes((bank0[o + 1],)) * bank0[o]
                o += 2
            else:
                table.append(b)
        if len(table) != 0x400:
            raise ValueError("the title screen's data is not the game's")
        for begin, first, last in chunks:
            key = f"title.{numbers[begin]:02}" if begin in numbers else None
            text = self._row(key, self.title_letters) if key else None
            if text is None:
                continue
            if first % 32 or last - first != 32:
                raise ValueError("a title row that is not one row of the screen")
            row = bytes(table[first:last])
            table[first:last] = b"\x5f" * 32
            x = first + self._column(len(row) - len(row.lstrip(b"\x5f")), key, len(text))
            table[x:x + len(text)] = text
        return ptr, table
