"""The fonts of the games as web fonts, made from the player's files (never in git: kept in data/cache/fonts): the
workshop's list draws each text in the font of its game. A glyph of the consoles is the squares of its pixels; one of DQ IV-VI's
fonts, which the phone draws with smooth edges, is the curve of its edge (_curves; 2027-01-02, his request: as squares they
looked jagged), so a text keeps the game's letters and widths at any size.

    font_file(project, kind) -> Path of a .ttf, or None (the player's files or a module missing)
    kinds: "message" (DQ IV-VI: English.font, with the patch's letters), "menu" (DQ IV-VI: SE-GARRIR), "ja-jp", "ko-kr", "zh-cn", "zh-tw" (DQ IV-VI: the messages' font of that
    language, the characters its texts use), "nes" (Dragon Warrior: the ROM's 8x8 letters and the accented ones the port draws), "famicom" (Dragon Quest: its kana, ゛ ゜ above)

Sizes: 64 units a pixel; the em is 24 pixels for DQ IV-VI (a line of English.font) and 8 for Dragon Warrior (a tile),
so a CSS size of 24px draws DQ IV-VI's letters pixel for pixel, 8px Dragon Warrior's."""
import hashlib
import math

from . import charset, sources

U = 64                                                  # font units a pixel
OWN = [c for c in sources.MSG_FOLDERS if c != "en-us"]
EM = {"message": 24, "menu": 24, **dict.fromkeys(OWN, 24), "nes": 8, "famicom": 8}             # the em, in the game's pixels
INK = 128                                               # (an anti-aliased pixel: ink from half)
FINE, NEAR, ROUND = 3, 0.09, 0.6                        # a smooth glyph is read at three times its size, its edge kept to within so much of a pixel, its corners rounded over so much
KINDS = tuple(EM)


def _glyphs(project, kind):
    """{char: (alpha image, x offset, top offset, advance)}, the line's height and its baseline (pixels from its top)."""
    if kind == "message" or kind in OWN:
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


def _edges(img):
    """The edge of a smooth glyph, [[(x, y)...]...] closed lines in pixels from its top left: where its picture, enlarged, is half as full as it gets a pixel around (a hairline is never
    more than a faint gray there: kept whole all the same)."""
    import numpy as np
    from PIL import Image, ImageFilter, ImageOps
    big = ImageOps.expand(img, 2)                                           # (empty around it: every line closes)
    big = big.resize((big.width * FINE, big.height * FINE), Image.Resampling.BICUBIC).filter(ImageFilter.GaussianBlur(.3 * FINE))
    most = np.asarray(big.filter(ImageFilter.MaxFilter(2 * FINE + 1)), np.float32)
    ink = np.asarray(big, np.float32) - np.clip(most * .52, 25, 128)
    over = ink >= 0
    # marching squares: the edge through each square of four points, from one of its sides to another (0 its top, 1 its right, 2 its bottom, 3 its left), the ink on the same hand all along
    code = over[:-1, :-1] * 1 + over[:-1, 1:] * 2 + over[1:, 1:] * 4 + over[1:, :-1] * 8
    ways = {1: [(3, 0)], 2: [(0, 1)], 3: [(3, 1)], 4: [(1, 2)], 5: [(3, 0), (1, 2)], 6: [(0, 2)], 7: [(3, 2)], 8: [(2, 3)], 9: [(2, 0)], 10: [(0, 1), (2, 3)], 11: [(2, 1)],
            12: [(1, 3)], 13: [(1, 0)], 14: [(0, 3)]}
    after = {}
    for i, j in zip(*(x.tolist() for x in np.nonzero((code > 0) & (code < 15)))):
        sides = (0, i, j), (1, i, j + 1), (0, i + 1, j), (1, i, j)
        after.update((sides[start], sides[end]) for start, end in ways[int(code[i, j])])

    def point(side):
        down, i, j = side
        p, q = ink[i, j], ink[i + down, j + 1 - down]
        t = float(p / (p - q))
        return ((j + (0 if down else t) + .5) / FINE - 2, (i + (t if down else 0) + .5) / FINE - 2)
    lines = []
    while after:
        side, line = next(iter(after)), []
        while side in after:
            line.append(point(side))
            side = after.pop(side)
        lines.append(line)
    return lines


def _fewer(line):
    """The points of a closed line that are enough to stay within NEAR of it (Douglas and Peucker)."""
    import numpy as np
    p = np.array(line)
    far = int(np.argmax(((p - p[0]) ** 2).sum(1)))
    q, keep, todo = np.vstack((p, p[:1])), {0, far}, [(0, far), (far, len(p))]
    while todo:
        a, b = todo.pop()
        if b - a < 2:
            continue
        way, m = q[b] - q[a], q[a + 1:b] - q[a]
        off = np.abs(m[:, 0] * way[1] - m[:, 1] * way[0]) / (np.hypot(*way) + 1e-9)
        k = int(np.argmax(off))
        if off[k] > NEAR:
            keep.add(a + 1 + k)
            todo += [(a, a + 1 + k), (a + 1 + k, b)]
    return [line[k] for k in sorted(keep)]


def _curves(pen, img, left, top):
    """A smooth glyph drawn as its edge: straight lines, each corner a curve over ROUND of a pixel at most on both sides (left, top: where its picture starts from the baseline)."""
    unit = lambda x, y: (round((left + x) * U), round((top - y) * U))              # noqa: E731
    for line in _edges(img):
        points = _fewer(line)
        if len(points) < 3:
            continue
        turns = []
        for k, (x, y) in enumerate(points):
            near = []
            for a, b in (points[k - 1], points[(k + 1) % len(points)]):
                t = min(ROUND / (math.hypot(a - x, b - y) + 1e-9), .5)
                near.append(unit(x + (a - x) * t, y + (b - y) * t))
            turns.append((near[0], unit(x, y), near[1]))
        pen.moveTo(turns[0][2])
        for before, at, then in turns[1:] + turns[:1]:
            pen.lineTo(before)
            pen.qCurveTo(at, then)
        pen.closePath()


def _squares(pen, img, left, top):
    """A glyph of a console drawn as its pixels: each row's runs of ink, as rectangles."""
    px = img.load()
    for r in range(img.height):
        c0 = None
        for col in range(img.width + 1):
            ink = col < img.width and px[col, r] >= INK
            if ink and c0 is None:
                c0 = col
            elif not ink and c0 is not None:
                x0, x1, y1 = (left + c0) * U, (left + col) * U, (top - r) * U
                pen.moveTo((x0, y1 - U)); pen.lineTo((x0, y1)); pen.lineTo((x1, y1)); pen.lineTo((x1, y1 - U)); pen.closePath()
                c0 = None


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
    stamp = hashlib.sha1(repr([4] + [(str(f), f.stat().st_size, f.stat().st_mtime_ns) for f in files]).encode()).hexdigest()[:10]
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
    space = widths.get(" ") or {"nes": 8, "famicom": 8}.get(kind, 6)
    glyf["space"], metrics["space"] = empty, (space * U, 0)
    if kind in OWN:                                     # (the wide space, as wide as the other; a tab, drawn as an em space: the port's menus/message_font.py)
        for c, name, wide in ((0x3000, "wide", space), (0x2003, "tab", 15)):
            order.append(name)
            cmap[c], glyf[name], metrics[name] = name, empty, (wide * U, 0)
    glyf["nbsp"], metrics["nbsp"] = empty, ((widths.get("\u00a0") or space) * U, 0)
    for c, (img, dx, dy, adv) in sorted(g.items()):
        if ord(c) in cmap:
            continue
        pen = TTGlyphPen(None)
        (_squares if em == 8 else _curves)(pen, img, dx, baseline - dy)
        name = "uni%04X" % ord(c)
        order.append(name)
        cmap[ord(c)] = name
        glyf[name] = pen.glyph()
        metrics[name] = (max(0, adv) * U, 0)
    ascent, descent = baseline * U, (height - baseline) * U
    family = f"gf-{project.game.replace('/', '-')}-{kind}"
    fb = FontBuilder(em * U, isTTF=True)
    fb.setupGlyphOrder(order)
    fb.setupCharacterMap(cmap)
    fb.setupGlyf(glyf)
    fb.setupHorizontalMetrics({n: (wide, getattr(glyf[n], "xMin", 0)) for n, (wide, _) in metrics.items()})
    fb.setupHorizontalHeader(ascent=ascent, descent=-descent)
    fb.setupNameTable({"familyName": family, "styleName": "Regular"})
    fb.setupOS2(sTypoAscender=ascent, sTypoDescender=-descent, sTypoLineGap=0, usWinAscent=ascent, usWinDescent=descent)
    fb.setupPost()
    out.parent.mkdir(parents=True, exist_ok=True)
    for old in out.parent.glob(f"{project.game.replace('/', '-')}-{kind}-*.ttf"):
        old.unlink()                                    # (the font of older files)
    fb.save(str(out))
    return out
