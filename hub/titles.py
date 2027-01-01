"""The Studio of DQ IV, V and VI (Dragon Warrior's and Dragon Quest's: hub/studio.py): a language's title screen, by its three parts: the
subtitle (one of the player's own files: the phone's game, the DS cartridge; written as the phone's is; or drawn), the "Tap to Start" (written in the game's own letters
with its effects, or drawn), the rights at the bottom (written); each moved, resized, turned.

data/studio/mobile.dqN/<language>.json {format: 2, language, updated, drawings: {part: {png, size, off, design}}, <part>: {id, text, style, place, shown}}: a
part only when it is changed. id: a subtitle ("mobile.en", "ds.fr"...), "text", "drawn" (its drawing), "own" (the game's); place: PLACE, from where
the part is by itself; shown {png, box}: the part as the game shows it, its box on the phone's screen (450 x 800): all that the port and the patched
files take (`shown`, `for_phone`). A language the patch makes has parts of its own without a change (OWN): its DS cartridge's subtitle, its text written.
The games in Japanese, Korean and Chinese have a logo of their own: their subtitle does not change."""
import base64
import io
import json
import math
import os
import re
import struct
import time
import zipfile
from pathlib import Path

from translation import gamefont, sources
from . import gallery4, games, studio

GAMES = ("mobile/dq4", "mobile/dq5", "mobile/dq6")
PARTS = ("subtitle", "tap", "rights")
FORMAT, MAX_TEXT, UNIT = 2, {"subtitle": 60, "tap": 60, "rights": 400}, 4      # (UNIT: the pixels of a picture made here, a unit of the phone's screen)
OWN = {"fr-fr": {"subtitle": "ds.fr", "tap": "Touchez l'écran"}}
TEXTS = {"tap": "Tap to Start", "rights": "©ARMOR PROJECT/BIRD STUDIO/SPIKE CHUNSOFT/SQUARE ENIX All Rights Reserved.\n©SUGIYAMA KOBO\nDeveloped by ArtePiazza"}      # (what the game's own pictures say)
PLACE = {"x": 0, "y": 0, "kx": 1, "ky": 1, "turn": 0, "opacity": 100}
LIMITS = {"x": (-450, 450), "y": (-800, 800), "kx": (0.1, 8), "ky": (0.1, 8), "turn": (-180, 180), "opacity": (0, 100)}
# the game's own pictures: where their middle is, their size (TapToStart: c_width, c_height...; ports/dq456/menus/pre_game.py)
QUADS = {"tap": (225, 628, 223.04001, 41.48), "rights": (225, 775, 450, 40.0005)}
PICTURES = {"tap": "taptostart", "rights": "Retro{0}_copyright"}
# its letters: their size (units), their colour, their edge's and their halo's, how wide they are (measured on the game's own pictures)
STYLE = {"tap": {"font": "title", "size": 33.3, "color": "#FFFFFF", "edge": "#3E3E3E", "edge_w": 1.9, "glow": "#FFFFFF", "glow_w": 1.5},
         "rights": {"font": "title", "size": 9.9, "color": "#FFFFFF", "edge": "#1C1C1C", "edge_w": 1.1, "glow": "#FFFFFF", "glow_w": 0}}
# the letters of the games' logos in English, measured on them: the nearest of the free ones (hub/fonts: tools/web_fonts.py), their colours from the ends of a line to its middle (_mid), how much
# they stand out (relief, of 100), where the middle of the line and its letters' foot are; the game's names in the languages of the DS's
LETTERS = Path(__file__).resolve().parent / "fonts"
SUBTITLE = {4: ({"font": "logo", "size": 33.1, "color": "#F0F0F0", "relief": 100, "edge": "#1D1414", "edge_mid": "#A8074A", "edge_w": 2.1, "glow": "#961345", "glow_mid": "#CD0253", "glow_w": 1.75}, (222.85, 478.6)),
            5: ({"font": "logo", "size": 33.2, "color": "#F0F0F0", "relief": 100, "edge": "#101011", "edge_mid": "#2850A2", "edge_w": 2.1, "glow": "#26388D", "glow_mid": "#13A4E5", "glow_w": 1.75}, (222.3, 470.35)),
            6: ({"font": "logo", "size": 29.6, "color": "#020202", "relief": 0, "edge": "#FFFFFF", "edge_mid": "#FFFFFF", "edge_w": 0.8, "glow": "#FFFFFF", "glow_mid": "#FFFFFF", "glow_w": 0.7}, (232.33, 451.17))}
NAMES = {4: {"en": "Chapters of the Chosen", "fr": "L'épopée des Élus", "de": "Die Chronik der Erkorenen", "es": "Capítulos de los Elegidos", "it": "Le cronache dei prescelti"},
         5: {"en": "Hand of the Heavenly Bride", "fr": "La Fiancée céleste", "de": "Die Hand der Himmelsbraut", "es": "La prometida celestial", "it": "La sposa del Destino"},
         6: {"en": "Realms of Revelation", "fr": "Le Royaume des songes", "de": "Geistige Gefilde", "es": "Los reinos del ensueño", "it": "Viaggio nella terra delle illusioni"}}
FONTS = ("logo", "title", "message", "menu")                  # (the subtitle's letters, the title's, the dialogues', the menus')
SIZES, WIDTHS = (4, 200), (0, 20)
SPACING = {"tap": 0.027, "rights": -0.03, "subtitle": 0.02}                     # (between two letters, in sizes)
BOLD, LINE = 0.0125, 1.137                                    # (how much wider the letters are than the font's; a line, in sizes)
WIDEST = {"tap": 440, "rights": 442, "subtitle": 440}                          # (a longer text is written smaller)
LINES_AT = {"tap": (225, 638.47), "rights": (3.5, 790.2)}      # (where a text written is: the middle, or the left, of its last line, its letters' foot)
ANCHORS = {"subtitle": (0.5, 0.5), "tap": (0.5, 0.5), "rights": (0, 1)}      # (what stays in place as a part is resized)
DRAWING = (440, 120, 3)                                       # (the drawing tool's picture: the screen around the part, in units; its pixels a unit)

LOGO = "m8901"                                                # the logo of the game in English and in the patch's languages
BOX = {4: (5, 453, 316, 512), 5: (8, 468, 378, 526), 6: (4, 233, 301, 264)}      # where its subtitle is in it
SIDE = {4: 512, 5: 1024, 6: 1024}
# the logo's animations: the one at rest and its frame, those that show the subtitle, the side of the picture they count with; where their middle is on the phone's screen, how big a unit of
# theirs is (measured in the running games)
LOGOS = {4: ("logo2", 0, ("logo1", "logo2", "logo3"), 256, (224.8, 418.32, 1.7387, 1.7477)), 5: ("logo1", -1, ("logo1",), 1024, (224.96, 400.07, 0.8775, 0.8785)),
         6: ("dq6ds_logo2", 0, ("dq6ds_logo1", "dq6ds_logo2", "dq6ds_logo5"), 512, (224.86, 385.68, 1.758, 1.7699))}
FOLDERS = {4: {"en": "EN/", "ja": "", "ko": "KO/", "zh-tw": "TL/", "zh-cn": "SL/"}, 5: {"en": "en/", "ja": "ja/", "ko": "ko/", "zh-tw": "tl/", "zh-cn": "sl/"},
           6: {"en": "en/", "ja": "ja/", "ko": "ko/", "zh-tw": "tl/", "zh-cn": "tl/"}}
# the DS cartridge's: the file of its logo, where its subtitle is, how many times bigger it may show (their letters as tall in the three games)
DS = {4: ("data/OPENING/EU/{0}/logo.tex.lz", (0, 214, 256, 234), 2.48), 5: ("data/OPENING/EU/{0}/logo_eu_{0}.tex.lz", (18, 211, 220, 230), 2.58),
      6: ("data/OPENING/EU/{0}/dq6ds_logo.tex.lz", (256, 195, 448, 211), 2.07)}
DS_LANGUAGES = {"en": "en-us", "fr": "fr-fr", "de": "de-de", "es": "es-es", "it": "it-it"}
# the phone's: their picture, where their subtitle is in it, the languages that show it
MOBILE = {4: {"ja": ("m8900", (160, 328, 288, 376), ("ja-jp",)), "ko": ("m8902", (188, 448, 388, 512), ("ko-kr",)), "zh": ("m8903", (188, 448, 388, 512), ("zh-tw", "zh-cn"))},
          5: {"ja": ("m8900", (32, 416, 160, 464), ("ja-jp",)), "ko": ("m8902", (176, 232, 392, 296), ("ko-kr",)), "zh": ("m8903", (176, 232, 392, 296), ("zh-tw", "zh-cn"))},
          6: {"ja": ("m8900", (304, 144, 432, 192), ("ja-jp",)), "ko": ("m8902", (296, 466, 480, 526), ("ko-kr",)), "zh": ("m8903", (296, 466, 480, 526), ("zh-tw", "zh-cn"))}}
# the title screens as the phone shows them: their map, the colour of its light, the camera it is seen with (a 4 x 4 matrix, column by column)
# (wide: what of the map goes on beyond the phone's edges, as in a mirror: the port's EXTENDED_SKIES)
SCENES = {4: {"map": "ev01", "wide": ("kumo",), "tint": (1.0496, 1.1995, 1.2), "camera": (8.5555, 0, 0, 0, 0, 3.8931, -0.6284, -0.5879, 0, 2.8291, 0.8648, 0.809, 0, -11.1533, 32.3473, 39.9378)},
          5: {"map": "ev17", "wide": ("ev17km",), "tint": (0.5574, 0.6067, 0.9998), "camera": (9.0098, 0, 0, 0, 0, 5.0604, 0.0606, 0.0548, 0, -0.2777, 1.1036, 0.9985, 0, 0, 31.7339, 38.2354)},
          6: {"map": "e02din1", "wide": ("e01d5dt", "e02dt3", "e02wt03", "e02km01a", "e02km01b", "e02stkm"), "tint": (1, 1, 1), "camera": (9.0098, 0, 0, 0, 0, 4.7626, -0.3433, -0.3419, 0, 1.7328, 0.9435, 0.9397, 0, 0.139, 52.3181, 54.1053)}}


def _n(key):
    if key not in GAMES:
        raise LookupError(f"{key}: not in the Studio")
    return int(key[-1])


def languages(key):
    """The languages the game can be played in: the published game's, those the patch makes."""
    return [*games.status(key)["patch_languages"], *games.official_languages(key)]


def _logo_of(language):
    """The logo a language shows: its own (ja, ko, zh-tw, zh-cn), the English one for any other."""
    return language if language.startswith("zh") else language[:2] if language[:2] in ("ja", "ko") else "en"


def _png(im):
    buf = io.BytesIO(); im.save(buf, "PNG")
    return buf.getvalue()


def _url(png):
    return studio.PNG + base64.b64encode(png).decode()


def _image(url):
    from PIL import Image
    return Image.open(io.BytesIO(base64.b64decode(studio._picture(url).split(",", 1)[1]))).convert("RGBA")


# --- the logo: its pieces on the screen ---
def _animation(n, logo, name):
    """The bytes of an animation of the logo ("en", "ja"...), where it is in the game's files."""
    where = f"assets/opening/{FOLDERS[n][logo]}{name}.dssa"
    with zipfile.ZipFile(gallery4._dq456_files(f"mobile/dq{n}")[0]) as z:
        return where, z.read(where)


def _screen(n, x, y, w, h):
    """Where a piece of w x h, its middle at x, y of its animation, shows on the phone's screen."""
    ox, oy, kx, ky = LOGOS[n][4]
    return [round(v, 3) for v in (ox + (x - w / 2) * kx, oy + (y - h / 2) * ky, ox + (x + w / 2) * kx, oy + (y + h / 2) * ky)]


def _at_rest(n, logo="en"):
    """The pieces of a logo at rest: [left, top, width, height in its picture, x, y of its middle, how much larger it is drawn], in its animation's units (DQ V's letters: a unit larger, so
    that nothing is left between them)."""
    name, frame, *_ = LOGOS[n]
    cells, frames, _ = gallery4._dssa(_animation(n, logo, name)[1], 0)
    return [[*cells[c][:4], x, y, flags >> 6 & 1] for c, flags, x, y, *_sizes, alpha in frames[frame] if not flags & 0xF and c in cells and alpha]


def pieces(n, logo="en"):
    """A logo at rest without its subtitle's piece (the English one's: a part of the title screen), for the page: {pieces: [left, top, width, height in its picture, left, top, width, height in the logo],
    size, all in its picture's pixels, box: where it is on the phone's screen}."""
    k, sub = SIDE[n] / LOGOS[n][3], _cell(n) if logo == "en" else None
    all_ = [(u, v, w, h, x - (w + m) / 2, y - (h + m) / 2, w + m, h + m) for u, v, w, h, x, y, m in (p for p in _at_rest(n, logo) if p != sub)]
    x0, y0, x1, y1 = min(p[4] for p in all_), min(p[5] for p in all_), max(p[4] + p[6] for p in all_), max(p[5] + p[7] for p in all_)
    return {"pieces": [[q * k for q in (u, v, w, h, x - x0, y - y0, a, b)] for u, v, w, h, x, y, a, b in all_], "size": [math.ceil((x1 - x0) * k), math.ceil((y1 - y0) * k)],
            "box": _screen(n, (x0 + x1) / 2, (y0 + y1) / 2, x1 - x0, y1 - y0)}


def _cell(n):
    """The piece of the English logo that holds its subtitle (_at_rest)."""
    x, y = (v * LOGOS[n][3] / SIDE[n] for v in ((BOX[n][0] + BOX[n][2]) / 2, (BOX[n][1] + BOX[n][3]) / 2))
    return next(p for p in _at_rest(n) if p[0] <= x <= p[0] + p[2] and p[1] <= y <= p[1] + p[3])


def cell(n):
    """The same: [where it is in the logo's picture (left, top, right, bottom, from 0 to 1), then on the phone's screen]."""
    (u, v, w, h, x, y, *_), side = _cell(n), LOGOS[n][3]
    return [*(q / side for q in (u, v, u + w, v + h)), *_screen(n, x, y, w, h)]


def _unit(n):
    """How big a pixel of the logo's picture is on the phone's screen: across, down."""
    _name, _frame, _names, side, (_x, _y, kx, ky) = LOGOS[n]
    return kx * side / SIDE[n], ky * side / SIDE[n]


# --- the subtitles ---
def _unpacked(b):
    """A packed file of the DS cartridge (its two ways: 0x10, 0x11)."""
    if b[0] not in (0x10, 0x11):
        return b
    size, p, out = int.from_bytes(b[1:4], "little"), 4, bytearray()
    while len(out) < size:
        flags = b[p]; p += 1
        for i in range(8):
            if len(out) >= size:
                break
            if not flags & (0x80 >> i):
                out.append(b[p]); p += 1
                continue
            high = b[p] >> 4
            if b[0] == 0x11 and high < 2:
                more = 1 + high                                # (a longer copy: 8 or 16 bits of length)
                v = int.from_bytes(b[p:p + 2 + more], "big"); p += 2 + more
                length, back = ((v >> 12) & (0xFF if high == 0 else 0xFFFF)) + (0x11 if high == 0 else 0x111), (v & 0xFFF) + 1
            else:
                v = int.from_bytes(b[p:p + 2], "big"); p += 2
                length, back = high + (1 if b[0] == 0x11 else 3), (v & 0xFFF) + 1
            for _ in range(length):
                out.append(out[-back])
    return bytes(out)


def _texture(b):
    """A picture of the DS cartridge (TextureObject, 256 colours, the first one transparent) -> a PIL image."""
    import numpy as np
    from PIL import Image
    kind, w, h = struct.unpack_from("<3I", b, 0x20)
    _size, at, colours, palette = struct.unpack_from("<4I", b, 0x30)
    if kind != 4:
        raise ValueError(f"a picture of kind {kind}")
    c = np.frombuffer(b, "<u2", colours // 2, palette).astype(np.uint32)
    table = np.zeros((256, 4), np.uint8)
    table[:len(c)] = np.stack([(c >> s & 31) * 255 // 31 for s in (0, 5, 10)] + [np.full(len(c), 255)], 1)
    table[0, 3] = 0
    return Image.fromarray(table[np.frombuffer(b, np.uint8, (8 << w) * (8 << h), at).reshape(8 << h, 8 << w)], "RGBA")


def idents(n):
    """The subtitles of DQ n's files: {id: the languages that have it}, the phone's first, its English one before the others."""
    return {"mobile.en": ["en-us"], **{f"mobile.{c}": list(codes) for c, (_t, _b, codes) in MOBILE[n].items()},
            **({f"ds.{c}": [code] for c, code in DS_LANGUAGES.items()} if sources.ds_rom(n) else {})}


def _subtitle(n, ident):
    """A subtitle of the player's files: its picture (the DS's pixels four times bigger, square ones), its size on the phone's screen."""
    from PIL import Image
    (where, code), (kx, ky), room = ident.split("."), _unit(n), (BOX[n][2] - BOX[n][0], BOX[n][3] - BOX[n][1])
    if ident == "mobile.en":
        im = Image.open(io.BytesIO(gallery4._dq4_picture_res(f"mobile/dq{n}", LOGO))).convert("RGBA").crop(BOX[n])
        return im, (im.width * kx, im.height * ky)
    if where == "ds":
        name, place, most = DS[n]
        P = sources.patch(n)
        im = _texture(_unpacked(P["nds_files"](P["load_rom"](sources.ds_rom(n)))[name.format(code)])).crop(place)
    else:
        name, place, _languages = MOBILE[n][code]
        im, most = Image.open(io.BytesIO(gallery4._dq4_picture_res(f"mobile/dq{n}", name))).convert("RGBA").crop(place), 1
    im = im.crop(im.getchannel("A").getbbox())
    k = min(most, room[0] / im.width, room[1] / im.height)
    size = (im.width * k * kx, im.height * k * ky)
    return im.resize((im.width * 4, im.height * 4), Image.NEAREST) if where == "ds" else im, size


def _subtitles(n):
    """{id: (its picture as PNG bytes, its size on the phone's screen)} of the subtitles of the player's files, read once."""
    key, rom = f"mobile/dq{n}", sources.ds_rom(n)

    def make():
        return {i: (_png(im), [round(v, 3) for v in size]) for i in idents(n) for im, size in [_subtitle(n, i)]}
    now = [(str(f), f.stat().st_size, f.stat().st_mtime) for f in (gallery4._dq456_files(key)[0], rom) if f] + [("code", sources.code_mark("hub/titles.py"))]
    return sources.kept(f"gallery/{key.replace('/', '-')}/subtitles", now, make)


def picture(key, name):
    """PNG bytes of a subtitle (its id), or "logo", the game's English one whole; None if the game has none of that name."""
    n = _n(key)
    if name == "logo":
        from PIL import Image
        sheet, whole = Image.open(io.BytesIO(gallery4._dq4_picture_res(key, LOGO))).convert("RGBA"), pieces(n)
        out = Image.new("RGBA", tuple(whole["size"]))
        for u, v, w, h, *at in whole["pieces"]:
            x, y = math.floor(at[0]), math.floor(at[1])
            a, b = math.ceil(at[0] + at[2]) - x, math.ceil(at[1] + at[3]) - y      # (no line left between two pieces)
            out.alpha_composite(sheet.crop((round(u), round(v), round(u + w), round(v + h))).resize((a, b), Image.NEAREST), (x, y))
        return _png(out.crop(out.getbbox()))
    return _subtitles(n)[name][0] if name in idents(n) else None


# --- the texts, in the game's own letters ---
def font_file(key, kind="title"):
    """The file of a font of the game: "title", GMaruGoPro-M, the letters of "Tap to Start", read by the ports the first time they were prepared (DQ VI's file holds
    another one in its place: DQ V's or IV's when they are there); "message", "menu": the translator's. None before."""
    n = _n(key)
    if kind == "logo":
        return LETTERS / ("reverie.ttf" if n == 6 else "chosen.ttf")
    if kind != "title":
        from translation import workshop
        return gamefont.font_file(workshop.Project(key, "fr-fr"), kind)
    found = [f for d in dict.fromkeys((n, 5, 4)) if (f := sources.DATA / "cache" / "ports" / f"dq{d}" / "ui_font.otf").is_file()]
    return next((f for f in found if b"MaruGo" in f.read_bytes()[:20000]), found[0] if found else None)


def font(key):
    f = font_file(key)
    return f.read_bytes() if f else None


def _style(style, base):
    """A text's look checked, what it does not say the part's own."""
    out = {**base, **(style if isinstance(style, dict) else {})}
    if set(out) != set(base) or out["font"] not in FONTS or not all(isinstance(out[k], str) and re.fullmatch(r"#[0-9A-Fa-f]{6}", out[k]) for k in set(base) & {"color", "edge", "edge_mid", "glow", "glow_mid"}):
        raise ValueError("wrong look")
    return {**out, "size": _between(out["size"], *SIZES), **{k: _between(out[k], *WIDTHS) for k in ("edge_w", "glow_w")}, **({"relief": _between(out["relief"], 0, 100)} if "relief" in base else {})}


def _drawn(style):
    """The look of a text of a drawing: as the "Tap to Start", or as the subtitle (the one that says its relief)."""
    return _style(style, SUBTITLE[4][0] if isinstance(style, dict) and "relief" in style else STYLE["tap"])


def _looks(n):
    """The look of each part's letters, as the game's own."""
    return {**STYLE, "subtitle": SUBTITLE[n][0]}


def _across(w, h, ends, middle):
    """A colour from the ends of a line to its middle."""
    from PIL import Image, ImageColor, ImageOps
    there = ImageOps.mirror(half := Image.linear_gradient("L").rotate(90).resize((w - w // 2, h))).resize((w // 2, h))      # (0 at the left)
    mask = Image.new("L", (w, h))
    mask.paste(half, (0, 0))
    mask.paste(there, (w - w // 2, 0))
    return Image.composite(Image.new("RGBA", (w, h), ImageColor.getrgb(middle)), Image.new("RGBA", (w, h), ImageColor.getrgb(ends)), mask)


def _relief(mask, colour, much, soft):
    """Letters lit from the top left: their colour lighter on that side, darker on the other (much: of 100; soft: how wide their edges are, in pixels)."""
    import numpy as np
    from PIL import Image, ImageColor, ImageFilter
    down, right = np.gradient(np.asarray(mask.filter(ImageFilter.GaussianBlur(soft)), np.float32) / 255 * soft * 2.5)
    rgb = np.array(ImageColor.getrgb(colour), np.float32)[None, None] + (down + right)[..., None] * 0.8 * much
    return Image.fromarray(np.dstack([rgb.clip(0, 255), np.full(mask.size[::-1], 255)]).astype(np.uint8), "RGBA")


def _between(v, low, high):
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
        raise ValueError("wrong number")
    return round(min(high, max(low, v)), 4)


def letters(key, text, style, part="tap", unit=UNIT):
    """`text` written in the game's letters as its "Tap to Start" is (a halo, an edge, the letters) -> {im, size (units), foot (the foot of its last line, units from
    its top), lacks (the letters the font has not)}; None without the font."""
    from PIL import Image, ImageDraw, ImageFilter, ImageFont
    file = font_file(key, style["font"])
    if file is None:
        return None
    lines, middle = (text.split("\n") or [""]), part != "rights"

    def laid(size):
        """[(letter, x, line)], how wide each line is."""
        f = ImageFont.truetype(str(file), size * unit, layout_engine=ImageFont.Layout.BASIC)
        out, widths, wide = [], [], {}
        length = lambda s: wide.setdefault(s, f.getlength(s))        # noqa: E731
        for i, line in enumerate(lines):
            x = 0.0
            for j, c in enumerate(line):
                out.append((c, x, i))
                after = line[j + 1:j + 2]
                x += length(c) + (length(c + after) - length(c) - length(after) + SPACING.get(part, SPACING["tap"]) * size * unit if after else 0)
            widths.append(x)
        return f, out, widths
    size, edge, glow, logo = style["size"], style["edge_w"] * unit, style["glow_w"] * unit, "relief" in style
    bold = 0 if style["font"] == "logo" else BOLD                # (its letters are as wide as the logo's)
    f, placed, widths = laid(size)
    around = math.ceil(max(edge, bold * size * unit) + 3.5 * glow) + 2
    if part in WIDEST and max(widths) + 2 * around > WIDEST[part] * unit:
        size *= max(0.05, (WIDEST[part] * unit - 2 * around) / max(widths))
        f, placed, widths = laid(size)
    up, down = f.getmetrics()
    step = LINE * size * unit
    w, h = math.ceil(max(widths)) + 2 * around, math.ceil(up + down + step * (len(lines) - 1)) + 2 * around

    def mask(width):
        m = Image.new("L", (w, h), 0)
        d = ImageDraw.Draw(m)
        for c, x, i in placed:
            if not c.isspace():
                d.text((around + x + ((w - 2 * around - widths[i]) / 2 if middle else 0), around + up + i * step), c, font=f, fill=255, anchor="ls", stroke_width=width)
        return m
    out = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    outline = mask(max(edge, bold * size * unit))
    inside = mask(bold * size * unit)
    of = lambda k: _across(w, h, style[k], style[k + "_mid"]) if logo else Image.new("RGBA", (w, h), style[k])        # noqa: E731
    layers = ([(of("glow"), (mask(edge + glow) if logo else outline).filter(ImageFilter.GaussianBlur(glow)))] if glow else []) + ([(of("edge"), outline)] if edge else []) \
        + [(_relief(inside, style["color"], style["relief"], 1.04 * unit) if logo and style["relief"] else Image.new("RGBA", (w, h), style["color"]), inside)]
    for layer, m in layers:
        layer.putalpha(m)
        out.alpha_composite(layer)
    has = _has(file)
    lacks = "".join(dict.fromkeys(c for c in text if not c.isspace() and has is not None and ord(c) not in has))
    box = out.getchannel("A").getbbox() or (0, 0, w, h)
    return {"im": out.crop(box), "size": [round((box[2] - box[0]) / unit, 3), round((box[3] - box[1]) / unit, 3)],
            "foot": round((around + up + step * (len(lines) - 1) - box[1]) / unit, 3), "lacks": lacks}


_HAS = {}


def _has(file):
    """The letters a font has (its table of characters, read once), None when it cannot be read."""
    if file not in _HAS:
        try:
            from fontTools.ttLib import TTFont
            with TTFont(file, lazy=True) as f:
                _HAS[file] = frozenset(f.getBestCmap())
        except Exception:                                    # (fontTools missing, another kind of file: nothing told)
            _HAS[file] = None
    return _HAS[file]


def text(platform, game, text, style=None, part="tap"):
    """A text drawn for the page (letters; part "drawing": the drawing tool's, of any size): {png, size, foot, lacks}."""
    if part not in (*PARTS, "drawing") or not isinstance(text, str) or len(text) > 500:
        raise ValueError("wrong text")
    key = f"{platform}/{game}"
    got = letters(key, text, _drawn(style) if part == "drawing" else _style(style, _looks(_n(key))[part]), part)
    if got is None:
        raise FileNotFoundError("the game's letters are not read yet")
    return {"png": _url(_png(got["im"])), "size": got["size"], "foot": got["foot"], "lacks": got["lacks"]}


# --- a part: what it shows, where ---
def _own(n, language):
    """The parts a language has by itself: {part: {id, text}}; no subtitle for one with a logo of its own."""
    has = OWN.get(language, {})
    mine = has.get("subtitle") or next((i for i, codes in idents(n).items() if language in codes), "mobile.en")      # (the phone's first: the English of the game itself)
    return {**({"subtitle": {"id": mine if mine in idents(n) else "mobile.en"}} if _logo_of(language) == "en" else {}),
            "tap": {"id": "text", "text": has["tap"]} if "tap" in has else {"id": "own"}, "rights": {"id": "own"}}


def _middle(n, part):
    """Where the middle of the game's own subtitle, or of its "Tap to Start", is on the phone's screen."""
    if part != "subtitle":
        return QUADS[part][:2]
    at = cell(n)
    return [round(at[4 + i] + ((BOX[n][i] + BOX[n][i + 2]) / 2 / SIDE[n] - at[i]) / (at[2 + i] - at[i]) * (at[6 + i] - at[4 + i]), 3) for i in (0, 1)]


def _look(n, part, data, drawings):
    """What a part shows -> (its picture as PNG bytes, where it is by itself [left, top, right, bottom], what the font lacks); None without its files."""
    key, ident = f"mobile/dq{n}", data["id"]
    if ident == "text":
        got = letters(key, data["text"], _style(data.get("style"), _looks(n)[part]), part)
        if got is None:
            return None
        (w, h), (x, y) = got["size"], LINES_AT.get(part) or SUBTITLE[n][1]
        left = x if part == "rights" else x - w / 2
        return _png(got["im"]), [left, y - got["foot"], left + w, y - got["foot"] + h], got["lacks"]
    if ident == "own":
        x, y, w, h = QUADS[part]
        return gallery4._dq4_picture_res(key, PICTURES[part].format(n)), [x - w / 2, y - h / 2, x + w / 2, y + h / 2], ""
    x, y = _middle(n, part)
    if ident == "drawn":
        d = drawings[part]
        (w, h), x, y, png = d["size"], x + d["off"][0], y + d["off"][1], base64.b64decode(d["png"].split(",", 1)[1])
    else:
        png, (w, h) = _subtitles(n)[ident]
    return png, [x - w / 2, y - h / 2, x + w / 2, y + h / 2], ""


def _place(place):
    place = place if isinstance(place, dict) else {}
    if set(place) - set(PLACE):
        raise ValueError("wrong place")
    return {k: _between(place.get(k, v), *LIMITS[k]) for k, v in PLACE.items()}


def _shown(part, png, home, place):
    """A part as the game shows it: {png, box}: resized, turned around its middle, seen through."""
    from PIL import Image
    im = Image.open(io.BytesIO(png)).convert("RGBA")
    (ax, ay), w, h = ANCHORS[part], (home[2] - home[0]) * place["kx"], (home[3] - home[1]) * place["ky"]
    x, y = home[0] + ax * (home[2] - home[0]) + place["x"] - ax * w, home[1] + ay * (home[3] - home[1]) + place["y"] - ay * h
    im = im.resize((max(1, round(w * UNIT)), max(1, round(h * UNIT))), Image.LANCZOS)
    if place["turn"]:
        im = im.convert("RGBa").rotate(-place["turn"], Image.BICUBIC, expand=True).convert("RGBA")
        x, y, w, h = x + w / 2 - im.width / UNIT / 2, y + h / 2 - im.height / UNIT / 2, im.width / UNIT, im.height / UNIT
    if place["opacity"] < 100:
        im.putalpha(im.getchannel("A").point(lambda a: round(a * place["opacity"] / 100)))
    return {"png": _url(_png(im)), "box": [round(v, 3) for v in (x, y, x + w, y + h)]}


def _untouched(n, language, part, data):
    """`data` is what the language has by itself."""
    own = _own(n, language).get(part, {})
    return data["id"] == own.get("id") and data.get("text") == own.get("text") and not data.get("style") and _place(data.get("place")) == PLACE


# --- the title screens made ---
def _path(key, language, folder=None):
    if language not in {x["code"] for x in sources.languages()}:
        raise ValueError("unknown language")
    return (folder or studio.folder(key)) / f"{language}.json"


def load(key, language, folder=None):
    """The title screen of a language, None if none was made."""
    n, path = _n(key), _path(key, language, folder)
    try:
        d = json.loads(path.read_text("utf-8"))
        if d["format"] == 1:                                  # (before 0.12.0: a text and a subtitle, at their own places)
            d = {"format": FORMAT, "language": language, "updated": d["updated"], "drawings": {}, **({"tap": {"id": "text", "text": d["tap"]["text"]}} if d.get("tap") else {}),
                 **({"subtitle": {"id": d["subtitle"]["id"]}} if d.get("subtitle") else {})}
            for part in PARTS:
                if part in d and (look := _look(n, part, d[part], {})):
                    d[part]["shown"] = _shown(part, *look[:2], PLACE)
            _write(path, d)
        return d if any(p in d for p in PARTS) or d["drawings"] else None
    except (OSError, ValueError, KeyError, TypeError, AttributeError):      # (a file broken or not one of them)
        return None


def _write(path, d):
    if not d["drawings"] and not any(p in d for p in PARTS):
        path.unlink(missing_ok=True)
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(d, separators=(",", ":")), "utf-8")
    os.replace(temporary, path)


# --- what was changed, step by step, while the hub is open: each one the file before it ---
STEPS, ONE_STEP = 100, 1.2                                    # (how many are kept; the changes of the same thing that follow each other within so many seconds: one)
_HISTORY = {}


def _before(path, what):
    """The file kept as it is, before a change (what: of what, told apart from the last one)."""
    h, now = _HISTORY.setdefault(path, {"undo": [], "redo": [], "last": (None, 0)}), time.monotonic()
    if h["last"][0] != what or now - h["last"][1] > ONE_STEP:
        h["undo"].append(path.read_bytes() if path.is_file() else None)
        del h["undo"][:-STEPS]
    h["redo"].clear()
    h["last"] = (what, now)


def step(platform, game, language, back=True):
    """The last change undone (back), or done again -> state."""
    path = _path(f"{platform}/{game}", language)
    h = _HISTORY.get(path) or {"undo": [], "redo": []}
    there, here = (h["undo"], h["redo"]) if back else (h["redo"], h["undo"])
    if there:
        here.append(path.read_bytes() if path.is_file() else None)
        was = there.pop()
        h["last"] = (None, 0)
        if was is None:
            path.unlink(missing_ok=True)
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.with_suffix(".tmp").write_bytes(was)
            os.replace(path.with_suffix(".tmp"), path)
    return state(platform, game, language)


def state(platform, game, language=None):
    """What the Studio shows of a game: its languages, those changed (made: {language: its parts}); with a language: the pictures of its title screen (its scene, its logo's pieces, the subtitles),
    its parts (now: what each is, its picture, home: where it is by itself, place, own: not changed, drawing: it has one), how many changes can be undone, done again."""
    key = f"{platform}/{game}"
    n, codes = _n(key), languages(key)
    out = {"languages": codes, "made": {c: found for c in codes if (found := [p for p in PARTS if p in (load(key, c) or {})])}}
    if language is None:
        return out
    if language not in codes:
        raise ValueError("not a language of the game")
    d, logo, now, texts = load(key, language) or {"drawings": {}}, _logo_of(language), {}, {**TEXTS, "subtitle": NAMES[n].get(language[:2], NAMES[n]["en"])}
    for part, own in _own(n, language).items():
        data = d.get(part) or own
        look = _look(n, part, data, d["drawings"])
        if look:
            now[part] = {"id": data["id"], "text": data.get("text", texts[part]), "style": _style(data.get("style"), _looks(n)[part]), "place": _place(data.get("place")),
                         "own": part not in d, "png": _url(look[0]), "home": [round(v, 3) for v in look[1]], "lacks": look[2], "drawing": part in d["drawings"]}
    sizes = _subtitles(n)
    return {**out, "now": now, "scene": SCENES[n], "logo": {"picture": LOGO if logo == "en" else MOBILE[n][logo[:2]][0], **pieces(n, logo)},
            "subtitles": [{"id": i, "languages": xs, "size": sizes[i][1]} for i, xs in idents(n).items()], "texts": texts, "looks": _looks(n), "anchors": ANCHORS, "limits": LIMITS,
            "drawing": DRAWING, "middles": {p: _middle(n, p) for p in ("subtitle", "tap")}, "drawings": {p: x["png"] for p, x in d["drawings"].items()},
            "offs": {p: x["off"] for p, x in d["drawings"].items()}, **{k: len(_HISTORY.get(_path(key, language), {}).get(k, ())) for k in ("undo", "redo")}}


def save(platform, game, language, part, data=None, drawn=False):
    """A part of a language's title screen ({id, text, style, place}); None: the language's own again -> state. (drawn: with its drawing, draw's)"""
    key = f"{platform}/{game}"
    n, path = _n(key), _path(key, language)
    if part not in _own(n, language) or language not in languages(key):
        raise ValueError("no such part")
    d = load(key, language) or {"format": FORMAT, "language": language, "drawings": {}}
    was = d.pop(part, None) or _own(n, language)[part]
    if data is not None:
        ident = data.get("id")
        if ident not in {"subtitle": (*idents(n), "text", "drawn"), "tap": ("own", "text", "drawn"), "rights": ("own", "text")}[part] or (ident == "drawn" and part not in d["drawings"]):
            raise ValueError("wrong part")
        new = {"id": ident, "place": _place(data.get("place"))}
        if ident == "text":
            words = data.get("text")
            if not isinstance(words, str) or not words.strip() or len(words) > MAX_TEXT[part]:
                raise ValueError("wrong text")
            base = _looks(n)[part]
            new.update(text=words.strip(), style={k: v for k, v in _style(data.get("style"), base).items() if v != base[k]})
        look = _look(n, part, new, d["drawings"])
        if look is None:
            raise FileNotFoundError("the game's letters are not read yet")
        if not _untouched(n, language, part, new):
            d[part] = {**new, "shown": _shown(part, *look[:2], new["place"])}
    if not drawn:
        of = lambda x: {"id": x.get("id"), "text": x.get("text"), **(x.get("style") or {}), **_place(x.get("place"))}      # noqa: E731
        a, b = of(was), of(d.get(part) or {})
        _before(path, "own" if data is None else [part, *(sorted(k for k in {*a, *b} if a.get(k) != b.get(k) and k not in ("kx", "ky", "x", "y")) or ["place"])])
    _write(path, {**d, "updated": round(time.time(), 3)})
    return state(platform, game, language)


def draw(platform, game, language, part, drawing=None, place=None):
    """A part drawn: its picture (png, its size and where its middle is from the middle of the tool's, in units) and what it is made of (design: hub/studio.py), then shown there (save);
    None: the drawing removed -> state."""
    key = f"{platform}/{game}"
    n, path = _n(key), _path(key, language)
    if part not in ("subtitle", "tap") or part not in _own(n, language) or language not in languages(key):
        raise ValueError("no such part")
    d = load(key, language) or {"format": FORMAT, "language": language, "drawings": {}}
    if drawing is None:
        d["drawings"].pop(part, None)
        if (d.get(part) or {}).get("id") == "drawn":
            del d[part]
        _before(path, "drawing")
        _write(path, {**d, "updated": round(time.time(), 3)})
        return state(platform, game, language)
    size, off = ([_between(v, low, high) for v in drawing[k]] for k, low, high in (("size", 0.1, 900), ("off", -900, 900)))
    if len(size) != 2 or len(off) != 2:
        raise ValueError("wrong drawing")
    _image(drawing["png"])
    d["drawings"][part] = {"png": drawing["png"], "size": size, "off": off, "design": studio.checked(drawing["design"], smooth=True)}
    d.pop(part, None)
    _before(path, time.time())
    _write(path, d)
    return save(platform, game, language, part, {"id": "drawn", "place": place}, True)


def drawing(platform, game, language, part):
    """What a part's drawing is made of, to change it again."""
    return ((load(f"{platform}/{game}", language) or {"drawings": {}})["drawings"].get(part) or {}).get("design")


def shown(key, language, folder=None):
    """The parts of a language that the game's own files do not show: {part: {png: its bytes, box: where on the phone's screen}}: those made in the Studio (folder: where
    they are, None: none of them), else the language's own (OWN: kept in data/cache/gallery)."""
    n = _n(key)
    made = (load(key, language, folder) or {}) if folder else {}

    def make():
        out = {}
        for part, own in _own(n, language).items():
            if own["id"] not in ("own", "mobile.en") and (look := _look(n, part, own, {})):
                out[part] = _shown(part, *look[:2], PLACE)
        return out
    by_itself = {}
    if language in OWN:
        files = [f for f in (sources.ds_rom(n), font_file(key)) if f]
        by_itself = sources.kept(f"gallery/{key.replace('/', '-')}/title-{language}", [(str(f), f.stat().st_size, f.stat().st_mtime) for f in files] + [("code", sources.code_mark("hub/titles.py"))], make)
    out = {p: x["shown"] for p, x in made.items() if p in PARTS and x.get("shown")}
    out = {**{p: x for p, x in by_itself.items() if p not in out}, **out}
    return {p: {"png": base64.b64decode(x["png"].split(",", 1)[1]), "box": x["box"]} for p, x in out.items()}


def in_game(key, language):
    """What the patched files of a game take of a language's title screen (shown), the Studio's when its game mode takes it (studio.in_game_on)."""
    from . import progress
    mode = (progress.play_options(*key.split("/")) or {}).get("key", "enhanced")
    return shown(key, language, studio.folder(key) if studio.in_game_on(key, mode) else None)


# --- given to the games ---
def logo(n, part, piece, picture=None):
    """The logo's picture (`picture`: its PNG bytes, the game's own when None), twice finer, its subtitle replaced by the part `part` ({png, box}) so that it shows at its box when its
    piece (cell) is drawn at `piece` on the phone's screen -> a PIL image."""
    from PIL import Image
    im = Image.open(io.BytesIO(picture or gallery4._dq4_picture_res(f"mobile/dq{n}", LOGO))).convert("RGBA")
    if im.size != (SIDE[n], SIDE[n]):
        raise ValueError(f"the logo's picture is not the one expected: {im.size}")
    im = im.resize((2 * im.width, 2 * im.height), Image.BILINEAR)
    left, top, right, bottom = (round(v * im.width) for v in cell(n)[:4])
    x0, y0, x1, y1 = part["box"]
    kx, ky = (right - left) / (piece[2] - piece[0]), (bottom - top) / (piece[3] - piece[1])
    sub = Image.open(io.BytesIO(part["png"])).convert("RGBA").resize((max(1, round((x1 - x0) * kx)), max(1, round((y1 - y0) * ky))), Image.LANCZOS)
    room = Image.new("RGBA", (right - left, bottom - top), (0, 0, 0, 0))
    room.paste(sub, (round((x0 - piece[0]) * kx), round((y0 - piece[1]) * ky)))
    im.paste(room, (left, top))
    return im


def around(box, more=1.0):
    """A box a little larger on every side."""
    return [box[0] - more, box[1] - more, box[2] + more, box[3] + more]


def _animations(n, box):
    """The logo's animations with its subtitle's piece around `box` -> ({file of the data pack: its bytes}, where the piece then is)."""
    _name, _frame, names, _side, (ox, oy, kx, ky) = LOGOS[n]
    u, v, w, h = _cell(n)[:4]
    x, y = round(((box[0] + box[2]) / 2 - ox) / kx), round(((box[1] + box[3]) / 2 - oy) / ky)      # (whole ones there: the rest is in the picture)
    off = abs(ox + x * kx - (box[0] + box[2]) / 2), abs(oy + y * ky - (box[1] + box[3]) / 2)
    sx, sy = (min(32767, math.ceil(4096 * (box[2 + i] - box[i] + 2 * off[i]) / (size * k))) for i, size, k in ((0, w, kx), (1, h, ky)))
    out = {}
    for name in names:
        where, data = _animation(n, "en", name)
        b = bytearray(data)
        cells, frames, _ = gallery4._dssa(data, 0)
        mine = {c for c, q in cells.items() if q[:4] == [u, v, w, h]}
        if not mine:
            raise ValueError(f"{where}: no subtitle in it")
        ncell, nframe = struct.unpack_from("<II", b, 0x10)
        for i in range(nframe):
            q = struct.unpack_from("<I", b, 0x20 + 16 * ncell + 8 + 8 * i)[0]
            for k in range(struct.unpack_from("<I", b, q + 8)[0]):
                if b[q + 16 + 16 * k] in mine and not b[q + 17 + 16 * k] & 0xF:
                    struct.pack_into("<4h", b, q + 20 + 16 * k, x, y, sx, sy)
        out[where] = bytes(b)
    return out, _screen(n, x, y, w * sx / 4096, h * sy / 4096)


# where the phone's code keeps the size of its two pictures (libil2cpp.so of each game: c_width and c_height of "Tap to Start", c_copyrightHeight)
SIZES_AT = {4: {"tap": (0x4C1484, 0x4C1270), "rights": (None, 0x4C1314)}, 5: {"tap": (0x4C5A44, 0x4C57D0), "rights": (None, 0x4C58A4)},
            6: {"tap": (0x4DD8D8, 0x4DD604), "rights": (None, 0x4DD6EC)}}
CODE = "lib/arm64-v8a/libil2cpp.so"


def for_phone(n, title, code):
    """What a title screen (shown) changes in the files of a phone's game -> ({texture of the data pack: its picture}, {file of the data pack's APK: its bytes}, the phone's code changed, None when it is
    not). `code`: the bytes of libil2cpp.so. "Tap to Start" and the rights are drawn around a middle the game keeps: their pictures are as large as it takes to have them where they were moved."""
    from PIL import Image
    pictures, files, code = {}, {}, bytearray(code)
    before = bytes(code)
    if "subtitle" in title:
        files, piece = _animations(n, around(title["subtitle"]["box"]))
        pictures[LOGO] = logo(n, title["subtitle"], piece)
    for part, name in PICTURES.items():
        if part not in title:
            continue
        x, y, w, h = QUADS[part]
        x0, y0, x1, y1 = title[part]["box"]
        half = [max(w / 2, x - x0, x1 - x), max(h / 2, y - y0, y1 - y)]
        for i, (at, was) in enumerate(zip(SIZES_AT[n][part], (w, h))):
            if half[i] > was / 2 + 0.05 and at is None:
                half[i] = was / 2                              # (as wide as the screen already: what goes past it is cut)
            elif half[i] > was / 2 + 0.05:
                if bytes(code[at:at + 4]) != struct.pack("<f", was):
                    raise ValueError("libil2cpp.so: another version of the game")
                struct.pack_into("<f", code, at, 2 * half[i])
        im = Image.new("RGBA", (round(2 * half[0] * 3), round(2 * half[1] * 3)), (0, 0, 0, 0))
        own = Image.open(io.BytesIO(title[part]["png"])).convert("RGBA").resize((max(1, round((x1 - x0) * 3)), max(1, round((y1 - y0) * 3))), Image.LANCZOS)
        im.paste(own, (round((x0 - x + half[0]) * 3), round((y0 - y + half[1]) * 3)))
        pictures[name.format(n)] = im
    return pictures, files, bytes(code) if bytes(code) != before else None
