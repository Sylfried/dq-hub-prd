"""The fonts of the games as web fonts, made from the player's files (never in git: kept in data/cache/fonts): the
workshop's list draws each text in the font of its game. Each glyph is the squares of its pixels (an anti-aliased
pixel of DQ IV-VI's fonts counts from half its ink), so a text keeps the game's letters and widths at any size.

    font_file(project, kind) -> Path of a .ttf, or None (the player's files or a module missing)
    kinds: "message" (DQ IV-VI: English.font, with the patch's letters), "menu" (DQ IV-VI: SE-GARRIR), "nes" (Dragon
    Warrior: the ROM's 8x8 letters and the accented ones the port draws), "famicom" (Dragon Quest: its kana, ゛ ゜ above)

Sizes: 64 units a pixel; the em is 24 pixels for DQ IV-VI (a line of English.font) and 8 for Dragon Warrior (a tile),
so a CSS size of 24px draws DQ IV-VI's letters pixel for pixel, 8px Dragon Warrior's."""
import hashlib

from . import charset, sources

U = 64                                                  # font units a pixel
EM = {"message": 24, "menu": 24, "nes": 8, "famicom": 8}             # the em, in the game's pixels
INK = 128                                               # (an anti-aliased pixel: ink from half)
KINDS = tuple(EM)


def _glyphs(project, kind):
    """{char: (alpha image, x offset, top offset, advance)}, the line's height and its baseline (pixels from its top)."""
    if kind == "message":
        g = charset._dq_message(project)
    elif kind == "menu":
        g = charset._dq_menu(project)
    elif kind == "famicom":
        g = charset._dq_fc(project)
    else:
        g = charset._dw(project)
    if not g:
        return None, 0, 0
    height = max(dy + img.height for img, _, dy, _ in g.values())
    ref = g.get("H") or next(iter(g.values()))
    img, _, dy, _ = ref
    box = img.point(lambda v: 255 if v >= INK else 0).getbbox()
    baseline = dy + (box[3] if box else img.height)
    if kind == "famicom":                              # (Dragon Warrior's: the two share a line, their tiles on the same rows)
        baseline = 7
    return g, height, baseline


def place(game, kind):
    """Where the font of a game is kept: its name tells the files it is made from (their sizes and dates: a new file, a new font); None without them."""
    if kind not in KINDS:
        return None
    if kind in ("nes", "famicom"):
        files = [sources.nes_rom() if kind == "nes" else sources.famicom_rom()]
    else:
        m = sources.mobile_files(int(game.rsplit("dq", 1)[1]))
        files = [m["apk"], m["base"]] if kind == "menu" else [m["apk"]]
    files = [f for f in files if f]
    stamp = hashlib.sha1(repr([3] + [(str(f), f.stat().st_size, f.stat().st_mtime_ns) for f in files]).encode()).hexdigest()[:10]
    return sources.DATA / "cache" / "fonts" / f"{game.replace('/', '-')}-{kind}-{stamp}.ttf" if files else None


def font_file(project, kind):
    out = place(project.game, kind)
    if not out or out.is_file():
        return out
    try:
        from fontTools.fontBuilder import FontBuilder
        from fontTools.pens.ttGlyphPen import TTGlyphPen
    except ImportError:
        return None
    try:
        g, height, baseline = _glyphs(project, kind)
    except Exception as e:                              # (a file that cannot be read: the list keeps the hub's font)
        print("gamefont:", e)
        return None
    if not g:
        return None
    em = EM[kind]
    order, cmap, glyf, metrics = [".notdef", "space", "nbsp"], {0x20: "space", 0xA0: "nbsp"}, {}, {}
    empty = TTGlyphPen(None).glyph()
    glyf[".notdef"], metrics[".notdef"] = empty, (em // 2 * U, 0)
    widths = {} if kind in ("nes", "famicom") else (project.fonts().get(kind) or {})
    space = widths.get(" ") or {"message": 6, "menu": 6, "nes": 8, "famicom": 8}[kind]
    glyf["space"], metrics["space"] = empty, (space * U, 0)
    glyf["nbsp"], metrics["nbsp"] = empty, ((widths.get("\u00a0") or space) * U, 0)
    for c, (img, dx, dy, adv) in sorted(g.items()):
        if ord(c) in cmap:
            continue
        pen, xmin = TTGlyphPen(None), None
        px = img.load()
        for r in range(img.height):                     # each row's runs of ink, as rectangles
            c0 = None
            for col in range(img.width + 1):
                ink = col < img.width and px[col, r] >= INK
                if ink and c0 is None:
                    c0 = col
                elif not ink and c0 is not None:
                    x0, x1 = (dx + c0) * U, (dx + col) * U
                    y1 = (baseline - dy - r) * U
                    y0 = y1 - U
                    pen.moveTo((x0, y0)); pen.lineTo((x0, y1)); pen.lineTo((x1, y1)); pen.lineTo((x1, y0)); pen.closePath()
                    xmin = x0 if xmin is None else min(xmin, x0)
                    c0 = None
        name = "uni%04X" % ord(c)
        order.append(name)
        cmap[ord(c)] = name
        glyf[name] = pen.glyph()
        metrics[name] = (max(0, adv) * U, xmin or 0)
    ascent, descent = baseline * U, (height - baseline) * U
    family = f"gf-{project.game.replace('/', '-')}-{kind}"
    fb = FontBuilder(em * U, isTTF=True)
    fb.setupGlyphOrder(order)
    fb.setupCharacterMap(cmap)
    fb.setupGlyf(glyf)
    fb.setupHorizontalMetrics(metrics)
    fb.setupHorizontalHeader(ascent=ascent, descent=-descent)
    fb.setupNameTable({"familyName": family, "styleName": "Regular"})
    fb.setupOS2(sTypoAscender=ascent, sTypoDescender=-descent, sTypoLineGap=0, usWinAscent=ascent, usWinDescent=descent)
    fb.setupPost()
    out.parent.mkdir(parents=True, exist_ok=True)
    for old in out.parent.glob(f"{project.game.replace('/', '-')}-{kind}-*.ttf"):
        old.unlink()                                    # (the font of older files)
    fb.save(str(out))
    return out
