"""Pictures of the characters a game shows to the player, drawn with its own fonts in a window like the game's: the
"Characters" section of the translation guide. Made from the player's files (never kept in git); needs Pillow.

    charset(project) -> [{"kind": "message" | "menu" | "dialog", "png": data URL, "chars": the characters}]

DQ IV-VI (the game's code: libdqNcore.so): the messages are drawn with English.font (and the letters the
patch adds to it), the menus and lists with the Unity bitmap font SE-GARRIR (base.apk). Dragon Warrior: the 8x8 letters
of the ROM (pattern table 1) and the accented letters the port draws from them (ports.dw.translation)."""
import base64, io, struct, unicodedata, zipfile

from . import sources

HIDDEN = {" ", " ", "­", "　"}               # (nothing shown: spaces, soft hyphen)


def _png(img):
    buf = io.BytesIO()
    img.save(buf, "PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()


def _lines(chars):
    """The characters in groups, one line or more each: capitals, small letters, digits, signs, accented capitals,
    accented small letters, other signs, the rest (other alphabets, pictures)."""
    def group(c):
        o, cat = ord(c), unicodedata.category(c)
        if "A" <= c <= "Z":
            return 0
        if "a" <= c <= "z":
            return 1
        if "0" <= c <= "9":
            return 2
        if o < 0x80:
            return 3
        if o < 0x250 and cat == "Lu":
            return 4
        if o < 0x250 and cat.startswith("L"):
            return 5
        if o < 0x250 or 0x2000 <= o < 0x2070:
            return 6
        return 7
    out = {}
    for c in sorted(chars, key=ord):
        out.setdefault(group(c), []).append(c)
    return [out[k] for k in sorted(out)]


def _window(glyphs, width, line, gap, style, scale=1):
    """A window with the glyphs ({char: (alpha image, x offset, y offset, advance)}) in lines of at most width,
    each group on a new line. style: "dq" (a window of DQ IV-VI mobile) or "nes" (black, white frame)."""
    from PIL import Image, ImageDraw
    groups = _lines(glyphs)
    width = max([width] + [sum(glyphs[c][3] + gap for c in g) - gap for g in groups if g[0].isascii() and g[0].isalnum()])
    placed, x, y = [], 0, 0
    for group in groups:
        if x:
            x, y = 0, y + line
        for c in group:
            img, dx, dy, adv = glyphs[c]
            if x and x + adv > width:
                x, y = 0, y + line
            placed.append((img, x + dx, y + dy))
            x += adv + gap
    pad = 22 if style == "dq" else 12
    w, h = width + 2 * pad, y + line + 2 * pad
    canvas = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(canvas)
    if style == "dq":
        canvas = _dq_frame(w, h)
    else:
        d.rectangle((0, 0, w - 1, h - 1), fill=(0, 0, 0, 255))
        d.rounded_rectangle((3, 3, w - 4, h - 4), radius=4, outline=(252, 252, 252, 255), width=2)
    white = Image.new("RGBA", (1, 1), (255, 255, 255, 255))
    for img, gx, gy in placed:
        canvas.paste(white.resize(img.size), (pad + gx, pad + gy), img)
    if scale != 1:
        canvas = canvas.resize((w * scale, h * scale), Image.NEAREST)
    return canvas


# The windows of DQ IV-VI mobile, as the port's Escape menu draws them (ports/dq456/menus/hud_mobile.border, measured on the
# game): black (68 % opaque over the scenery in the game; here nothing is behind: opaque), a frame of five strokes
# (outside to inside) of 1.25 px at 720p, corners of 9 px at 720p.
_EDGES = ((138, 138, 138), (205, 205, 205), (255, 255, 255), (132, 132, 132), (41, 41, 41))
_K = 2.0                                                    # (the scale of a 24-pixel font against 720p)


def _dq_frame(w, h):
    import numpy as np
    from PIL import Image
    yy, xx = np.mgrid[0:h, 0:w] + 0.5
    r, b = 9.0 * _K, 1.25 * _K
    px, py = np.abs(xx - w / 2) - (w / 2 - r), np.abs(yy - h / 2) - (h / 2 - r)
    d = -(np.hypot(np.maximum(px, 0), np.maximum(py, 0)) + np.minimum(np.maximum(px, py), 0) - r)   # (distance to the edge, inside > 0)
    ring = np.clip(np.floor(d / b), 0, len(_EDGES)).astype(int)
    a = np.zeros((h, w, 4), np.float32)
    for i, c in enumerate(_EDGES):
        a[ring == i, :3] = c
    a[..., 3] = 255 * np.clip(d + 0.5, 0, 1)
    return Image.fromarray(a.astype(np.uint8), "RGBA")


def _dq_message(project):
    """English.font: every glyph the game draws, the patch's letters too; the font of another of the game's languages: those its texts use (thousands of others)."""
    from PIL import Image
    font = project.font
    P = project.P
    G, high = struct.unpack_from("<I", font, 12)[0], struct.unpack_from("<H", font, 24)[0] or 24

    def glyphs(data, chars):
        tab = struct.unpack_from("<65536I", data, 28)
        out = {}
        for c in chars:
            v = tab[ord(c)]
            adv = (v >> 24) & 0x7F
            if not adv:
                continue
            px, _ = P["_rle_dec"](data, G + (v & 0xFFFFFF))
            if len(px) != adv * high or not any(px):
                continue
            img = Image.frombytes("L", (adv, high), bytes(min(255, p) for p in px))
            flag = (v >> 24) & 0x80                         # (TextCanvas::PutChar: a glyph marked 0x80 is 2 narrower)
            out[c] = (img, -1 if flag else 0, 0, adv - 2 if flag else adv)
        return out
    tab = struct.unpack_from("<65536I", font, 28)
    own = project.original and project.language != "en-us" and set("".join(project.source.values()))
    chars = [chr(c) for c in range(0x21, 65536) if tab[c] and chr(c) not in HIDDEN and unicodedata.category(chr(c))[0] != "C" and (not own or chr(c) in own or c < 0x7F)]
    out = glyphs(font, chars)
    try:
        patched, added = P["add_russian_letters"](font, b"")
        out.update(glyphs(patched, sorted(added)))
    except Exception:
        pass
    return out


def _dq_menu(project):
    """SE-GARRIR, the menus' font, from the Unity data of base.apk."""
    import UnityPy
    from PIL import Image
    base = sources.mobile_files(project.n)["base"]
    with zipfile.ZipFile(base) as z:
        env = UnityPy.load(z.read("assets/bin/Data/data.unity3d"))
    named = {o.type.name: o for o in env.objects if o.type.name in ("Font", "Texture2D") and o.read_typetree().get("m_Name") == "SE-GARRIR"}
    if "Font" not in named or "Texture2D" not in named:     # (the texture by its name: DQ VI's font does not point to it)
        return {}
    tex = named["Texture2D"].read().image.convert("RGBA")
    W, H = tex.size
    out = {}
    for r in named["Font"].read_typetree()["m_CharacterRects"]:
        c = chr(r["index"])
        if c in HIDDEN or unicodedata.category(c)[0] == "C":
            continue
        uv, vert = r["uv"], r["vert"]
        x0, x1 = uv["x"] * W, (uv["x"] + uv["width"]) * W
        y0, y1 = (1 - uv["y"]) * H, (1 - uv["y"] - uv["height"]) * H
        box = tuple(round(v) for v in (min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)))
        if box[2] <= box[0] or box[3] <= box[1]:
            continue
        img = tex.crop(box).getchannel("A")                 # (stored upside down, or turned a quarter when "flipped")
        img = img.transpose(Image.Transpose.ROTATE_90 if r.get("flipped") else Image.Transpose.FLIP_TOP_BOTTOM)
        if img.getbbox():
            out[c] = (img, round(vert["x"]), round(-vert["y"]), round(r["advance"]))
    return out


def _dw(project):
    """Dragon Warrior: the ROM's letters (pattern table 1) and the accented letters the port draws."""
    from PIL import Image
    from ports.dw import rom as ROM, texts as T, translation as TR
    import numpy as np
    rom = ROM.load(sources.nes_rom())
    table = rom.chr[0x1000 * TR.FONT_TABLE:0x1000 * (TR.FONT_TABLE + 1)]

    def tile(i):
        b = table[16 * i:16 * i + 16]
        return np.array([[((b[r] >> (7 - c)) & 1) | (((b[r + 8] >> (7 - c)) & 1) << 1) for c in range(8)] for r in range(8)], dtype=np.uint8)
    taken = set(TR.LETTERS.values()) | {0x51, 0x53, 0x54}
    tiles, base = {}, {}
    for b, c in T.CHARS.items():
        if len(c) == 1 and b not in taken and c not in HIDDEN:
            tiles[c] = tile(b)
            base.setdefault(c, b)
    for c in TR.LETTERS:
        root = unicodedata.normalize("NFD", c)[0]
        if root in base:
            tiles[c] = TR.glyph(tile(base[root]), c)
    out = {}
    for c, t in tiles.items():
        if t.any():
            out[c] = (Image.fromarray(np.where(t != 0, 255, 0).astype(np.uint8), "L"), 0, 0, 8)
    return out


def _dq_fc(project=None):
    """Dragon Quest (Famicom): the ROM's letters (its CHR bank 0: ports/dw/japanese.py LETTERS), and those that take ゛ ゜ with
    their mark above, as the game writes it on the row above (16 pixels high, 8 of them above the line)."""
    from PIL import Image
    from ports.dw import rom as ROM, japanese as J
    import numpy as np
    table = ROM.load(sources.famicom_rom()).chr[0x1000 * J.FONT_BANK:0x1000 * (J.FONT_BANK + 1)]

    def tile(i):
        b = table[16 * i:16 * i + 16]
        return np.array([[((b[r] >> (7 - c)) & 1) | (((b[r + 8] >> (7 - c)) & 1) << 1) for c in range(8)] for r in range(8)], dtype=np.uint8)
    tiles = {c: tile(t) for t, c in J.LETTERS.items()}
    tiles.update({katakana: tiles[c] for c, katakana in J.BOTH.items() if c in tiles})     # (へ り: both scripts)
    image = lambda t: Image.fromarray(np.where(t != 0, 255, 0).astype(np.uint8), "L")     # noqa: E731
    out = {c: (image(t), 0, 0, 8) for c, t in tiles.items() if t.any()}
    for c, t in tiles.items():
        for mark, at in (("\u3099", 0x51), ("\u309A", 0x52)):
            both = unicodedata.normalize("NFC", c + mark)
            if len(both) == 1 and both not in out:
                out[both] = (image(np.vstack((tile(at), t))), 0, -8, 8)
    return out


def charset(project):
    """[{kind, png, chars}] of a project; [] when its files (or Pillow) are missing."""
    import importlib.util
    if not importlib.util.find_spec("PIL"):
        return []
    out = []
    try:
        if project.method == "official-alignment" and project.font:
            g = _dq_message(project)
            out.append({"kind": "message", "png": _png(_window(g, 410, 30, 2, "dq")), "chars": "".join(sorted(g, key=ord))})
            try:
                g = _dq_menu(project)
                if g:
                    out.append({"kind": "menu", "png": _png(_window(g, 410, 26, 2, "dq")), "chars": "".join(sorted(g, key=ord))})
            except ImportError:
                pass
        elif project.game == "nes/dq1" and sources.nes_rom():
            g = _dw(project)
            out.append({"kind": "dialog", "png": _png(_window(g, 22 * 8, 12, 0, "nes", scale=3)), "chars": "".join(sorted(g, key=ord))})
    except Exception as e:                                  # (a file that cannot be read: the guide goes without)
        print("charset:", e)
    return out
