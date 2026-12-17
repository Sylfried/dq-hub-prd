"""Text drawn with the game's own font (8x8 tiles of the ROM) in a canvas, the way the game draws its windows.

The ROM has no accented letters: they are its letters with an accent drawn above (or a cedilla below), in the space between two lines.
A few signs the game lacks (/ % × = + arrows ●) are drawn here; any other character shows as "?".
"""

import unicodedata
from pathlib import Path

import numpy as np

MISAKI = Path(__file__).with_name("fonts") / "misaki_gothic.ttf"   # 8x8 Japanese (fonts/MISAKI.txt)

# Accents, two rows (columns of the 8-pixel cell); drawn above the letter's top row with one row of gap.
ACCENTS = {
    "́": ("....##..", "...##..."),       # acute
    "̀": ("..##....", "...##..."),       # grave
    "̂": ("...##...", "..#..#.."),       # circumflex
    "̈": ("........", ".##..##."),       # diaeresis
}
CEDILLA = ("...##...", "..##....")           # under the letter
SUBSTITUTES = {"œ": "oe", "Œ": "OE", "æ": "ae", "Æ": "AE", "…": "...", "–": "-", "—": "-", " ": " ", " ": " "}

SIGNS = {
    "/": ("......##", ".....##.", "....##..", "...##...", "..##....", ".##.....", "##......", "........"),
    "%": ("##...##.", "##..##..", "...##...", "..##....", ".##..##.", "##...##.", "........", "........"),
    "×": ("........", ".##..##.", "..####..", "...##...", "..####..", ".##..##.", "........", "........"),
    "=": ("........", "........", "#######.", "........", "#######.", "........", "........", "........"),
    "+": ("........", "...##...", "...##...", ".######.", "...##...", "...##...", "........", "........"),
    "↑": ("...##...", "..####..", ".######.", "...##...", "...##...", "...##...", "...##...", "........"),
    "↓": ("...##...", "...##...", "...##...", "...##...", ".######.", "..####..", "...##...", "........"),
    "←": ("........", "..##....", ".##.....", "#######.", ".##.....", "..##....", "........", "........"),
    "→": ("........", "....##..", ".....##.", "#######.", ".....##.", "....##..", "........", "........"),
    "▲": ("........", "...#....", "..###...", ".#####..", "#######.", "........", "........", "........"),
    "●": ("........", "..###...", ".#####..", ".#####..", ".#####..", "..###...", "........", "........"),
    "&": (".###....", "##.##...", ".###....", "####.##.", "##.###..", "##..##..", ".###.##.", "........"),
    "_": ("........", "........", "........", "........", "........", "........", "........", "#######."),
}


def _bits(rows):
    return np.array([[c == "#" for c in row] for row in rows], dtype=bool)


def drawn_tiles(charmap):
    """A font bank (256, 8, 8) with the characters of `charmap` drawn by Pillow's own font, when no ROM has the letters (the
    Japanese version alone: its font has kana only)."""
    from PIL import Image, ImageDraw, ImageFont
    tiles = np.zeros((256, 8, 8), dtype=np.uint8)
    face = ImageFont.load_default()
    for char, tile in charmap.items():
        picture = Image.new("1", (8, 8))
        ImageDraw.Draw(picture).text((1, -2), char, fill=1, font=face)
        tiles[tile] = np.array(picture, dtype=np.uint8)
    return tiles


class Font:
    def __init__(self, tiles, charmap, extra=None, japanese=False):
        """`tiles`: the font's CHR bank as an array (256, 8, 8) of 2-bit pixels (the letters are pixels 1); `charmap`: char -> tile;
        `extra`: char -> 8x8 bool array, more characters (the Japanese version's kana); `japanese`: the Japanese characters
        none of them has (kanji, katakana, signs: the Japanese version's menus) drawn by the Misaki font,
        made for 8x8 dots."""
        self.tiles = tiles != 0
        self.charmap = charmap
        self.extra = extra or {}
        self.cache = {}
        self.face = None
        if japanese:
            from PIL import ImageFont
            self.face = ImageFont.truetype(str(MISAKI), 8, layout_engine=ImageFont.Layout.BASIC)

    def _japanese(self, char):
        """A full-width character of the Misaki font (8 dots wide; the characters it lacks are narrower), or None."""
        if self.face is None or self.face.getlength(char) != 8:
            return None
        from PIL import Image, ImageDraw
        picture = Image.new("1", (8, 8))
        ImageDraw.Draw(picture).text((0, 0), char, fill=1, font=self.face)
        return np.array(picture, dtype=bool)

    def glyph(self, char):
        """(8x8 bool array, extra pixels [(row, column)] outside or over the cell)."""
        if char in self.cache:
            return self.cache[char]
        if char in self.extra:
            result = (self.extra[char], [])
        elif char in self.charmap:
            result = (self.tiles[self.charmap[char]], [])
        elif char in SIGNS:
            result = (_bits(SIGNS[char]), [])
        elif (cell := self._japanese(char)) is not None:
            result = (cell, [])
        else:
            base, *marks = unicodedata.normalize("NFD", char)
            if base in self.charmap and marks:
                cell = self.tiles[self.charmap[base]].copy()
                extra = []
                rows = np.nonzero(cell.any(axis=1))[0]
                top, bottom = (int(rows[0]), int(rows[-1])) if len(rows) else (0, 7)
                if base in "ij":
                    cell[:3] = False          # the dot goes, the accent takes its place
                    top = 3
                for mark in marks:
                    if mark in ACCENTS:
                        for r, row in enumerate(ACCENTS[mark]):
                            extra += [(top - 3 + r, c) for c, x in enumerate(row) if x == "#"]
                    elif mark == "̧":
                        for r, row in enumerate(CEDILLA):
                            extra += [(bottom + 1 + r, c) for c, x in enumerate(row) if x == "#"]
                result = (cell, extra)
            else:
                result = (self.tiles[self.charmap["?"]], [])
        self.cache[char] = result
        return result

    @staticmethod
    def prepare(text):
        return "".join(SUBSTITUTES.get(c, c) for c in text)

    def draw(self, canvas, x, y, text, colour):
        """Draw `text` in the canvas (H, W, 4) with its top left corner at (x, y) (pixels, rows from the top)."""
        h, w = canvas.shape[:2]
        for char in self.prepare(text):
            if x >= w:
                break
            cell, extra = self.glyph(char)
            if char != " ":
                region = canvas[max(0, y):y + 8, max(0, x):x + 8]
                mask = cell[max(0, -y):max(0, -y) + region.shape[0], max(0, -x):max(0, -x) + region.shape[1]]
                region[mask] = colour
                for r, c in extra:
                    if 0 <= y + r < h and 0 <= x + c < w:
                        canvas[y + r, x + c] = colour
            x += 8

    def width(self, text):
        return 8 * len(self.prepare(text))
