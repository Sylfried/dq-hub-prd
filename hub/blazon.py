"""The medals the achievements' pictures are set in (hub/medals.py), drawn here in the pixels of the games' art, 48 by 48, each two of the picture's: a shape in a metal (SHAPES, METALS: by what it is
worth), its field's colours and pattern (COLOURS, PATTERNS), what goes on it or behind it (ornament: a ribbon and what it says, a laurel, a crown, swords...). Nothing of a game in it."""

import math

import numpy as np
from PIL import Image

N, K = 48, 2                                                   # (a medal's pixels; a pixel of it, of the picture's)
_Y, _X = np.mgrid[0:N, 0:N] + .5
_BAYER = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]])[np.arange(N) % 4][:, np.arange(N) % 4] / 16
METALS = {"bronze": ("#3a1a10", "#7a3b1e", "#b8683a", "#e9a06c", "#ffd9b0"), "silver": ("#20283a", "#56637c", "#93a2b8", "#c9d5e4", "#ffffff"),
          "gold": ("#40240a", "#8a5510", "#d89b24", "#ffd75e", "#fff6c0"), "royal": ("#1c1038", "#4b3a8c", "#8f7ad6", "#cdbcff", "#ffffff")}
COLOURS = {"red": ("#2a0a12", "#6e1626", "#b8323c", "#f0735a"), "blue": ("#0c1440", "#1d3f8c", "#3d7fd0", "#8fd0ff"), "green": ("#0a2a1c", "#1b6a44", "#3aa868", "#a6e88c"),
           "violet": ("#24103c", "#5a2a86", "#9a54c8", "#e2a4ff"), "pink": ("#38102c", "#8c2a62", "#d8568e", "#ffb0c4"), "orange": ("#3a1408", "#8c3a12", "#dc7a24", "#ffc868"),
           "teal": ("#062a34", "#0e6070", "#2aa8a8", "#9cf0d8"), "gold": ("#3a2208", "#80500e", "#c89020", "#fbe07a"), "night": ("#08081c", "#1a1c44", "#34387a", "#7078c0"),
           "ash": ("#14141c", "#33343f", "#5c5e6c", "#9a9cac"), "blood": ("#16040a", "#420a14", "#7c1420", "#c83a2e"), "sky": ("#103058", "#2a78b8", "#6cc0e8", "#d8f8ff")}


def _rgb(c):
    return [int(c[i:i + 2], 16) for i in (1, 3, 5)]


def _inside(points):
    """How far each pixel is inside a polygon (outside: below 0)."""
    p, far, within = np.array(points, float), np.full((N, N), 1e9), np.zeros((N, N), bool)
    for (x0, y0), (x1, y1) in zip(p, np.roll(p, -1, 0)):
        ex, ey = x1 - x0, y1 - y0
        if not ex and not ey:
            continue
        t = np.clip(((_X - x0) * ex + (_Y - y0) * ey) / (ex * ex + ey * ey), 0, 1)
        far = np.minimum(far, np.hypot(_X - x0 - t * ex, _Y - y0 - t * ey))
        if ey:
            within ^= ((y0 > _Y) != (y1 > _Y)) & (_X < ex * (_Y - y0) / ey + x0)
    return np.where(within, far, -far)


def _turned(n, big, small=None, start=0.0):
    """The corners of a polygon of n sides (a star: 2 n corners, one out of two at `small`)."""
    k = 2 * n if small else n
    return [(24 + r * math.sin(a), 24 - r * math.cos(a)) for i in range(k) for a, r in [(math.pi * 2 * (i + start) / k, small if small and i % 2 else big)]]


def _shield():
    right = [(24 + 18 * math.cos(a) ** .8, 4 + 41 * (.45 + .55 * math.sin(a))) for a in (math.pi / 2 * i / 40 for i in range(40))] + [(24, 45)]
    return [(6, 5), (24, 3), (42, 5), *right, *((48 - x, y) for x, y in reversed(right[:-1]))]


SHAPES = {"shield": _inside(_shield()), "round": 21 - np.hypot(_X - 24, _Y - 24), "hex": _inside(_turned(6, 22)), "octagon": _inside(_turned(8, 22, start=.5)), "diamond": _inside(_turned(4, 23)),
          "pennon": _inside([(8, 3), (40, 3), (40, 45), (24, 38), (8, 45)]), "star": _inside(_turned(8, 23, 17.5)), "token": 20.6 - 1.3 * np.cos(10 * np.arctan2(_Y - 24, _X - 24)) - np.hypot(_X - 24, _Y - 24),
          "arch": _inside([(7, 45), (7, 20), *((24 - 17 * math.cos(a), 20 - 17 * math.sin(a)) for a in (math.pi * i / 40 for i in range(41))), (41, 45)])}
_A, _DX, _DY = np.arctan2(_Y - 24, _X - 24), _X - 24, _Y - 24
PATTERNS = {"rays": np.sin(8 * _A + .2) > 0, "fine": np.sin(12 * _A) > 0, "chevron": (np.abs(_DX) * .9 + _DY) % 14 < 7, "bend": (_DX + _DY) % 16 < 8, "checks": (np.floor(_DX / 6) + np.floor(_DY / 6)) % 2 < 1,
            "waves": (_DY + 2.2 * np.sin(_DX / 3.2)) % 9 < 4.5, "rings": np.hypot(_DX, _DY) % 9 < 4.5, "quarters": (_DX < 0) != (_DY < 0), "pale": _DX < 0,
            "lozenges": (np.floor((_DX + _DY) / 9) + np.floor((_DX - _DY) / 9)) % 2 < 1, "flames": _DY - 8 + 5 * np.abs((_X % 12 - 6) / 3) > 0, "bricks": (_Y % 8 < 1.01) | ((_X + np.floor(_Y / 8) % 2 * 6) % 12 < 1.01),
            "plain": np.zeros((N, N), bool)}


def _ramp(colours, t):
    """Each pixel's colour, from the first to the last by `t` (0 to 1), the steps between two dithered."""
    return np.array([_rgb(c) for c in colours])[np.clip(np.floor(np.clip(t, 0, 1) * (len(colours) - 1) + _BAYER * .999), 0, len(colours) - 1).astype(int)]


def _big(a, mode="RGBA"):
    return Image.fromarray(a.astype(np.uint8), mode).resize((K * a.shape[1], K * a.shape[0]), Image.Resampling.NEAREST)


def medal(shape, metal, colour, pattern):
    """(The medal alone, its field: what shows inside its edge)."""
    d, m, out = SHAPES[shape], METALS[metal], np.zeros((N, N, 4))
    down, right = np.gradient(d)
    light, field = .6 * right + .8 * down, d >= 3.6           # (from the top left)
    out[field, :3] = _ramp(COLOURS[colour], .95 - .9 * _Y / N + np.where(PATTERNS[pattern], .22, -.06))[field]
    for least, most, c in ((0, 1, np.broadcast_to(_rgb(m[0]), (N, N, 3))), (1, 2.3, _ramp(m[1:], .5 + .55 * light)), (2.3, 3.6, _ramp(m[1:], .42 - .5 * light))):
        k = (d >= least) & (d < most)
        out[k, :3] = c[k]
    out[field & (d < 4.7), :3] *= .55                          # (the edge's shadow on it)
    out[d >= 0, 3] = 255
    return _big(out), _big(field * 255, "L")


def outlined(img, edge="#0c0810"):
    """A picture of the whole medal's size, a dark line of a pixel around what is on it, its shadow under it."""
    a = np.array(img.getchannel("A")) > 60
    moved = lambda s, x, y: np.roll(np.roll(s, K * y, 0), K * x, 1)      # noqa: E731
    line = np.any([moved(a, x, y) for x in (-1, 0, 1) for y in (-1, 0, 1)], axis=0)
    out = np.zeros((*a.shape, 4), np.uint8)
    out[moved(line, 1, 1) | moved(line, 1, 2)] = (0, 0, 0, 110)
    out[line] = (*_rgb(edge), 255)
    out = Image.fromarray(out)
    out.alpha_composite(img)
    return out


# the small things drawn by hand: a letter a pixel (o the edge; d m l w the metal's, from the darkest; r R g G b B red, green, blue, dark then light; . nothing)
DRAWN = {"crown": """
...o.....o.....o...
..owo...owo...owo..
...o.....o.....o...
.o.oo...olo...oo.o.
olooloololooolooloo
olmlolomlmlololmlo.
.olmlmlmRmlmlmlmo..
.ommmmmmRmmmmmmmo..
.odrdgdrBrdgdrddo..
..ooooooooooooooo..
""", "skull": """
..ooooooo..
.owwwwwlmo.
owwwwwwwlmo
owoowwoolmo
owoowwoolmo
owwwoowwlmo
.owwwwwlmo.
..owowolo..
..owowolo..
...ooooo...
""", "glass": """
ooooooooo
olmmmmmdo
.owwwwwo.
.owlllwo.
..owlwo..
...owo...
..owlwo..
.owwlwwo.
.owlllwo.
olmmmmmdo
ooooooooo
""", "die": """
.ooooooooo.
owwwwwwwwlo
owoowwwoolo
owoowwwoolo
owwwwwwwwlo
owwwwoowwlo
owwwwoowwlo
owwwwwwwwlo
owoowwwoolo
owoowwwoolo
.ooooooooo.
""", "heart": """
.oo...oo.
oRRo.oRro
oRwRoRRro
oRRRRRRro
.oRRRRro.
..oRRro..
...oro...
....o....
""", "flame": """
....oo....
...oRo.o..
..oRRooRo.
.oRRmRoRo.
.oRmmRRRo.
oRRmlmRRRo
oRmlwlmRRo
oRmlwwlmRo
.oRmlwlRo.
..ooooooo.
"""}
_LETTERS = {"r": "#8c1830", "R": "#f0506a", "g": "#1b6a44", "G": "#6ee08c", "b": "#1d3f8c", "B": "#7cc4ff"}


def drawn(name, metal="gold"):
    """One of them."""
    rows, m = DRAWN[name].strip("\n").split("\n"), METALS[metal]
    colours = {**{k: _rgb(c) for k, c in _LETTERS.items()}, **{k: _rgb(c) for k, c in zip("odmlw", m)}}
    out = np.zeros((len(rows), max(map(len, rows)), 4))
    for y, row in enumerate(rows):
        for x, c in enumerate(row):
            if c != ".":
                out[y, x] = (*colours[c], 255)
    return _big(out)


def _over(img, x, y):
    """A thing drawn, its middle at (x, y) of a medal."""
    out = Image.new("RGBA", (K * N, K * N))
    out.paste(img, (round(K * x - img.width / 2), round(K * y - img.height / 2)))
    return out


def _leaves(metal):
    """A laurel around the bottom of a medal."""
    out, c = np.zeros((N, N, 4)), [_rgb(x) for x in (("#4a2c08", "#a86c10", "#e8b030", "#fff0a0") if metal in ("gold", "royal") else ("#082414", "#1c7038", "#4cb84c", "#c8f090"))]
    for side in (-1, 1):
        for i in range(6):
            a = math.radians(163 - 19 * i)
            x, y = 24 + side * 21.6 * math.sin(a), 24.5 - 21.6 * math.cos(a)
            lean = math.atan2(-math.sin(a) + .55 * math.cos(a), side * (-math.cos(a) - .55 * math.sin(a))) if i < 6 else 0      # (along the medal's edge, its point outwards)
            lean = math.atan2(-math.sin(a) * 1.0 - .5 * math.cos(a), side * (.75 * math.sin(a) - .9 * math.cos(a)))
            u, v = (_X - x) * math.cos(lean) + (_Y - y) * math.sin(lean), (_Y - y) * math.cos(lean) - (_X - x) * math.sin(lean)
            wide = 2.7 * np.sqrt(np.clip(1 - (u / 5.4) ** 2, 0, 1))
            out[np.abs(v) < wide + .9 * (np.abs(u) < 6)] = (*c[0], 255)
            leaf = (np.abs(v) < wide) & (np.abs(u) < 5)
            out[leaf] = (*c[2], 255); out[leaf & (v * side > .3)] = (*c[1], 255); out[leaf & (v * side < -.9)] = (*c[3], 255)
    return _big(out)


def _swords(metal):
    """Two swords crossed, their points and their hilts out of the medal."""
    out, m = np.zeros((N, N, 4)), [_rgb(c) for c in METALS["silver"]]
    g = [_rgb(c) for c in METALS["gold" if metal != "gold" else "bronze"]]
    for side in (-1, 1):
        u, v = (_DX * side - _DY) / math.sqrt(2), (_DX * side + _DY) / math.sqrt(2)      # (along it, towards its point; across it)
        blade = (u > -20) & (u < 31 - np.abs(v) * 1.4) & (np.abs(v) < 2.9)
        out[blade] = (*m[0], 255); out[blade & (np.abs(v) < 2) & (u < 29.5 - np.abs(v) * 1.4)] = (*m[3], 255); out[blade & (v > 0) & (v < 2) & (u < 29)] = (*m[2], 255); out[blade & (np.abs(v) < .7) & (u < 28)] = (*m[4], 255)
        guard, hilt = (np.abs(u + 20) < 2.2) & (np.abs(v) < 6.5), (u > -29) & (u < -20) & (np.abs(v) < 2.2)
        out[hilt] = (*g[0], 255); out[hilt & (np.abs(v) < 1.3)] = (*g[1], 255)
        out[guard] = (*g[0], 255); out[guard & (np.abs(u + 20) < 1.3) & (np.abs(v) < 5.6)] = (*g[3], 255)
        end = np.hypot(u + 29.5, v)
        out[end < 3] = (*g[0], 255); out[end < 2] = (*g[3], 255)
    return _big(out)


def _wings(metal):
    """A wing on each side of a medal."""
    out, m = np.zeros((N, N, 4)), [_rgb(c) for c in METALS["silver" if metal != "silver" else "gold"]]
    for side in (-1, 1):
        for i, (long, a) in enumerate(((26, -.62), (25, -.32), (23, -.02), (20, .28))):
            x, y = _DX * side, _DY + 2
            u, v = x * math.cos(a) + y * math.sin(a), y * math.cos(a) - x * math.sin(a)
            e = np.where((u > 4) & (u < long), np.abs(v - .05 * (u - 14) ** 2 * .12) - 2.9 * np.sqrt(np.clip(1 - ((u - 15) / (long - 14)) ** 2, 0, 1)), 9)
            out[e < .9] = (*m[0], 255); out[e < 0] = (*m[3 if i % 2 else 4], 255); out[(e < 0) & (v > .8)] = (*m[2], 255)
    return _big(out)


def _barred():
    """A red ring and its bar: without what is on the medal."""
    r, across = np.hypot(_DX, _DY), np.abs(_DX - _DY) / math.sqrt(2)
    out, d = np.zeros((N, N, 4)), np.minimum(np.abs(r - 17), np.where(r < 17, across, 9))
    out[d < 2.1] = (*_rgb("#2a040c"), 255); out[d < 1.2] = (*_rgb("#c01c34"), 255); out[(d < 1.2) & (_DX + _DY < 0)] = (*_rgb("#f0506a"), 255)
    return _big(out)


def _ribbon(words, colour, y=40.5):
    """A ribbon across the bottom, `words` (a picture, or none) in its middle."""
    c, half = [_rgb(x) for x in COLOURS[colour]], max(13, (words.width / K / 2 + 4) if words else 0)
    out, dx, dy = np.zeros((N, N, 4)), np.abs(_DX), _Y - y
    tail = (dx > half - 3) & (dx < min(23.5, half + 6) - np.where(np.abs(dy - 2.5) < 4.6, 3.2 - .8 * np.abs(dy - 2.5), 0)) & (np.abs(dy - 2.5) < 4.6)
    inner = tail & (np.abs(dy - 2.5) < 3.6) & (dx < min(22.5, half + 5) - np.where(np.abs(dy - 2.5) < 4, 3.2 - .8 * np.abs(dy - 2.5), 0))
    out[tail] = (*_rgb("#0c0810"), 255); out[inner] = (*c[1], 255); out[inner & (dx < half + 1)] = (*c[0], 255)
    band = (dx < half) & (np.abs(dy) < 5)
    out[band] = (*_rgb("#0c0810"), 255)
    k = (dx < half - 1) & (np.abs(dy) < 4)
    out[k] = (*c[2], 255); out[k & (dy < -3)] = (*c[3], 255); out[k & (dy > 2)] = (*c[1], 255)
    img = _big(out)
    if words:
        img.alpha_composite(_over(words, 24, y))
    return img


def _sparks():
    out = np.zeros((N, N, 4))
    for x, y, r in ((9.5, 11.5, 4), (39.5, 33.5, 4), (37.5, 8.5, 2.5)):
        d = np.sqrt(np.abs(_X - x)) + np.sqrt(np.abs(_Y - y))
        out[d < math.sqrt(r) + .25] = (255, 246, 192, 255); out[d < math.sqrt(r) * .62] = (255, 255, 255, 255)
    return _big(out)


BEHIND = ("swords", "wings")                                   # (those behind the medal)


def ornament(name, metal, colour, words=None, at=None):
    """A thing that goes with a medal, on a picture of its whole size: ribbon (words: what it says), laurel, swords, wings, barred, sparks, one of DRAWN (at: where its middle is)."""
    if name == "ribbon":
        return _ribbon(words, colour)
    made = {"laurel": lambda: _leaves(metal), "swords": lambda: _swords(metal), "wings": lambda: _wings(metal), "barred": _barred, "sparks": _sparks}.get(name)
    if made:
        return made()
    return _over(drawn(name, "gold" if name == "crown" and metal != "royal" else "silver" if name in ("skull", "die") else "gold"), *(at or {"crown": (24, 5)}.get(name, (38, 38))))
