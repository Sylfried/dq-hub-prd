"""The Studio of DQ IV, V and VI (Dragon Warrior's and Dragon Quest's: hub/studio.py): a language's title screen, its "Tap to Start" written
again and its subtitle taken among those of the player's own files (the phone's game: English, Japanese, Korean, Chinese; the DS
cartridge: German, English, Spanish, French, Italian).

data/studio/mobile.dqN/<language>.json {format, language, tap: {text, png}, subtitle: {id, png, box}, updated}: a part only when it is
changed. The subtitle's picture is as big as its place (box) in the logo's, `m8901`; the text's is drawn by the page in the game's own font,
twice as big as the game shows it. The port takes them for the language it plays (ports/dq456/core/language_files.py studio_title), the
patched files for a phone hold them (hub/games.py build). The games in Japanese, Korean and Chinese have a logo of their own, with no room
for another subtitle: their text alone changes."""
import io
import json
import os
import struct
import time

from translation import sources
from . import gallery4, games, studio

GAMES = ("mobile/dq4", "mobile/dq5", "mobile/dq6")
FORMAT, MAX_TEXT, TAP = 1, 60, (656, 122)
LOGO = "m8901"                                                # the logo of the game in English and in the patch's languages
OWN = {"fr-fr": "ds.fr", "en-us": "mobile.en"}                # the subtitle a language has by itself
# the DS cartridge's: the file of its logo, where its subtitle is, how many times bigger it may show (their letters as tall in the three games)
DS = {4: ("data/OPENING/EU/{0}/logo.tex.lz", (0, 214, 256, 234), 2.48), 5: ("data/OPENING/EU/{0}/logo_eu_{0}.tex.lz", (18, 211, 220, 230), 2.58),
      6: ("data/OPENING/EU/{0}/dq6ds_logo.tex.lz", (256, 195, 448, 211), 2.07)}
DS_LANGUAGES = {"fr": "fr-fr", "en": "en-us", "de": "de-de", "es": "es-es", "it": "it-it"}
# the phone's: their picture, where their subtitle is in it, the languages that show it
MOBILE = {4: {"ja": ("m8900", (160, 328, 288, 376), ("ja-jp",)), "ko": ("m8902", (188, 448, 388, 512), ("ko-kr",)), "zh": ("m8903", (188, 448, 388, 512), ("zh-tw", "zh-cn"))},
          5: {"ja": ("m8900", (32, 416, 160, 464), ("ja-jp",)), "ko": ("m8902", (176, 232, 392, 296), ("ko-kr",)), "zh": ("m8903", (176, 232, 392, 296), ("zh-tw", "zh-cn"))},
          6: {"ja": ("m8900", (304, 144, 432, 192), ("ja-jp",)), "ko": ("m8902", (296, 466, 480, 526), ("ko-kr",)), "zh": ("m8903", (296, 466, 480, 526), ("zh-tw", "zh-cn"))}}

# the title screens as the phone shows them (450 x 800): their map, the colour of its light, the camera it is seen with (a 4 x 4 matrix, column by
# column), the logo's pieces: where each is in its picture (left, top, right, bottom, from 0 to 1), then on the screen (measured in the running games)
SCENES = {
    4: {"map": "ev01", "tint": (1.0496, 1.1995, 1.2),
        "camera": (8.5555, 0, 0, 0, 0, 3.8931, -0.6284, -0.5879, 0, 2.8291, 0.8648, 0.809, 0, -11.1533, 32.3473, 39.9378),
        "pieces": ((0.0007, 0.3131, 1, 0.625, 2.5, 292.8, 447.5, 433.1), (0.0007, 0.6256, 0.3125, 0.8438, 154.9, 417.5, 295.1, 516.2),
                   (0.3132, 0.7193, 0.375, 0.7812, 404.2, 395, 433.7, 424.4), (0.0007, 0.8756, 0.625, 1, 83.6, 438.4, 362.9, 495.6))},
    5: {"map": "ev17", "tint": (0.5574, 0.6067, 0.9998),
        "camera": (9.0098, 0, 0, 0, 0, 5.0604, 0.0606, 0.0548, 0, -0.2777, 1.1036, 0.9985, 0, 0, 31.7339, 38.2354),
        "pieces": ((0.5939, 0.2345, 0.6562, 0.3125, 218.4, 298.9, 275.3, 369.8), (0.5002, 0.3126, 0.5938, 0.4688, 133.5, 368.9, 218.4, 509.9),
                   (0.0002, 0.4064, 0.0312, 0.4375, 378.6, 396.9, 407.5, 425.8), (0.7346, 0.1251, 0.8125, 0.2344, 132.7, 380.3, 203.6, 479.2),
                   (0.8752, 0.0001, 0.8906, 0.0625, 259.6, 267.4, 274.4, 324.3), (0.8127, 0.0314, 0.875, 0.0938, 202.7, 296.3, 259.6, 353.2),
                   (0.5158, 0.1408, 0.5781, 0.2344, 131.8, 361.1, 188.7, 445.9), (0.6252, 0.047, 0.6406, 0.0938, 230.7, 277, 245.6, 319.9),
                   (0.5627, 0.047, 0.625, 0.125, 173.8, 277, 230.7, 347.9), (0.0002, 0.0001, 0.5, 0.1562, 0.5, 286.6, 449.5, 427.6),
                   (0.5939, 0.3439, 0.6406, 0.4375, 218.4, 396.9, 261.3, 481.8), (0.6408, 0.297, 0.7188, 0.3906, 261.3, 354.9, 332.2, 439.8),
                   (0.6564, 0.2345, 0.7188, 0.2969, 275.3, 298, 332.2, 354.9), (0.8127, 0.1408, 0.8438, 0.2188, 203.6, 394.3, 232.4, 465.2),
                   (0.8439, 0.0939, 0.8906, 0.1875, 232.4, 352.3, 275.3, 437.2), (0.8908, 0.0001, 0.9531, 0.125, 274.4, 268.3, 331.4, 381.2),
                   (0.5783, 0.172, 0.5938, 0.2344, 188.7, 389.1, 203.6, 445.9), (0.5939, 0.1251, 0.6406, 0.2188, 203.6, 347.1, 246.4, 431.9),
                   (0.6408, 0.0001, 0.7344, 0.1719, 245.6, 235, 330.5, 389.9), (0.0002, 0.1564, 0.1406, 0.2812, 154.5, 404.8, 281.5, 517.7),
                   (0.0002, 0.4533, 0.375, 0.5156, 53.9, 431.1, 390.9, 488))},
    6: {"map": "e02din1", "tint": (1, 1, 1),
        "camera": (9.0098, 0, 0, 0, 0, 4.7626, -0.3433, -0.3419, 0, 1.7328, 0.9435, 0.9397, 0, 0.139, 52.3181, 54.1053),
        "pieces": ((0.0004, 0.2659, 0.4844, 0.4062, 12.3, 304.6, 448.2, 432.4), (0.0004, 0.0003, 0.4844, 0.1406, 12.3, 304.6, 448.2, 432.4),
                   (0.2191, 0.1409, 0.25, 0.1719, 371.2, 402.6, 400.9, 432.4), (0.0004, 0.1409, 0.1094, 0.2188, 180.4, 409.6, 280.1, 481.4),
                   (0.2191, 0.1722, 0.2969, 0.2188, 197.9, 423.6, 269.6, 467.4), (0.0004, 0.219, 0.2969, 0.2656, 98.1, 418.4, 365.9, 462.1))}}


def _n(key):
    if key not in GAMES:
        raise LookupError(f"{key}: not in the Studio")
    return int(key[-1])


def _box(n):
    return tuple(sources.patch(n)["SUBTITLE_BOX"])


def languages(key):
    """The languages the game can be played in: the published game's, those the patch makes."""
    return [*games.status(key)["patch_languages"], *games.official_languages(key)]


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


def _fitted(im, size, most):
    """What `im` shows, `most` times bigger at most, in the middle of a picture of `size`."""
    from PIL import Image
    im = im.crop(im.getchannel("A").getbbox())
    k = min(most, size[0] / im.width, size[1] / im.height)
    if k > 1:                                                 # (its pixels stay square ones)
        im = im.resize((im.width * 4, im.height * 4), Image.NEAREST); k /= 4
    if k != 1:
        im = im.resize((max(1, round(im.width * k)), max(1, round(im.height * k))), Image.LANCZOS)
    out = Image.new("RGBA", size, (0, 0, 0, 0))
    out.alpha_composite(im, ((size[0] - im.width) // 2, (size[1] - im.height) // 2))
    return out


def _art(n):
    """The patch's French title pictures, at their places' sizes: their folder."""
    folder = gallery4._kept_folder(f"mobile/dq{n}") / "title-art"
    return games._title_art(sources.PATCHES / f"dq{n}" / "title_art", sources.patch(n), folder)


def _made(n, ident):
    from PIL import Image
    where, code = ident.split(".")
    box = _box(n)
    size = (box[2] - box[0], box[3] - box[1])
    if ident == OWN["fr-fr"]:                                 # (the cartridge's, as the patch has it)
        return Image.open(_art(n) / "subtitle_fr-fr.png").convert("RGBA")
    if where == "ds":
        rom, (name, place, most) = sources.ds_rom(n), DS[n]
        if rom is None:
            return None
        P = sources.patch(n)
        return _fitted(_texture(_unpacked(P["nds_files"](P["load_rom"](rom))[name.format(code)])).crop(place), size, most)
    texture, place, _languages = MOBILE[n].get(code, (LOGO, box, ()))
    return _fitted(Image.open(io.BytesIO(gallery4._dq4_picture_res(f"mobile/dq{n}", texture))).convert("RGBA").crop(place), size, 1)


def idents(n):
    """The subtitles of DQ n: {id: the languages that have it}."""
    return {"ds.fr": ["fr-fr"], "mobile.en": ["en-us"],
            **({f"ds.{c}": [code] for c, code in DS_LANGUAGES.items() if c != "fr"} if sources.ds_rom(n) else {}),
            **{f"mobile.{c}": list(codes) for c, (_t, _b, codes) in MOBILE[n].items()}}


def picture(key, name):
    """PNG bytes (made once, kept in data/cache/gallery): a subtitle (its id), `tap.fr-fr` (the patch's text), `banner` (the picture the
    phone shows as the game starts, its banner alone), None if the game has none of that name."""
    n = _n(key)
    f = gallery4._kept_folder(key) / f"title-{name}.png"
    if f.is_file():
        return f.read_bytes()
    from PIL import Image
    if name == "tap.fr-fr":
        im = Image.open(_art(n) / "tap_to_start_fr-fr.png").convert("RGBA")
    elif name in idents(n):
        im = _made(n, name)
    else:
        return None
    buf = io.BytesIO(); im.save(buf, "PNG")
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_bytes(buf.getvalue())
    return buf.getvalue()


def font(key):
    """The game's own font (GMaruGoPro-M, the letters of "Tap to Start"), read by its port the first time it was prepared; None before."""
    f = sources.DATA / "cache" / "ports" / f"dq{_n(key)}" / "ui_font.otf"
    return f.read_bytes() if f.is_file() else None


# --- the title screens made ---
def _path(key, language):
    if language not in {x["code"] for x in sources.languages()}:
        raise ValueError("unknown language")
    return studio.folder(key) / f"{language}.json"


def load(key, language):
    """The title screen of a language, None if none was made."""
    try:
        d = json.loads(_path(key, language).read_text("utf-8"))
        return d if d.get("tap") or d.get("subtitle") else None
    except (OSError, ValueError, AttributeError):             # (a file broken or not one of them)
        return None


def state(platform, game):
    """What the Studio shows of a game: its languages (own: the subtitle each has by itself, None: one that cannot change), its subtitles, its
    title screens made."""
    key = f"{platform}/{game}"
    n = _n(key)
    codes = languages(key)
    return {"languages": [{"code": c, "own": OWN.get(c) if c not in {x for _t, _b, xs in MOBILE[n].values() for x in xs} else None} for c in codes],
            "subtitles": [{"id": i, "languages": xs} for i, xs in idents(n).items()], "box": _box(n), "scene": SCENES[n],
            "made": {c: {"tap": (d.get("tap") or {}).get("text"), "subtitle": (d.get("subtitle") or {}).get("id")} for c in codes if (d := load(key, c))}}


def save(platform, game, language, text=None, png=None, subtitle=None):
    """The title screen of a language: its text (`text`, drawn: `png`) and its subtitle (its id), None: the game's own; both: the game's title screen again."""
    key = f"{platform}/{game}"
    n, path, out = _n(key), _path(key, language), {}
    if text is not None:
        if not isinstance(text, str) or not text.strip() or len(text) > MAX_TEXT:
            raise ValueError("wrong text")
        out["tap"] = {"text": text.strip(), "png": studio._picture(png)}
    if subtitle is not None:
        if subtitle not in idents(n) or language not in (*OWN, *games.status(key)["patch_languages"]):
            raise ValueError("wrong subtitle")
        import base64
        out["subtitle"] = {"id": subtitle, "png": studio.PNG + base64.b64encode(picture(key, subtitle)).decode(), "box": _box(n)}
    if out:
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_suffix(".tmp")
        temporary.write_text(json.dumps({"format": FORMAT, "language": language, **out, "updated": round(time.time(), 3)}, separators=(",", ":")), "utf-8")
        os.replace(temporary, path)
    else:
        path.unlink(missing_ok=True)
    return state(platform, game)["made"]


def in_game(key, language):
    """The title screen of `language` for the patched files of a game (load), None when its game mode does not take it (studio.in_game_on)."""
    from . import progress
    mode = (progress.play_options(*key.split("/")) or {}).get("key", "enhanced")
    return load(key, language) if studio.in_game_on(key, mode) else None
