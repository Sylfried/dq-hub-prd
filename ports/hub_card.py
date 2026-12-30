"""An achievement unlocked, shown as the hub shows its own things: a small card at the bottom right of the
window in the hub's look (its colours and corners those of the hub's theme as its settings choose it, data/settings/hub.json:
its mode, accent and theme, read from the hub's hub/web/theme.css; its font, Barlow, shipped in ports/fonts under the SIL Open
Font License), for 5 seconds, one after another; a click on it opens the game's
achievements in the hub (#/library/<platform>/<game>/achievements: the hub's address and key given by the hub when it launched
the port, DQ_HUB_URL and DQ_HUB_TOKEN) and brings the hub's window to the front. An achievement unlocked before and done
again in the adventure played: its card in a dashed frame, without points. The card against the
window's bottom and right edges (only its top left corner rounded, its frame on those two sides), a short chime when it
shows (sound.chime: a full one with points, a softer one without); its fonts and letters made when the port starts, so
that it shows without a halt.
"""

import ctypes
import json
import os
import re
import threading
import time
import traceback
import urllib.request
from pathlib import Path

import pyglet
from pyglet import gl, shapes

from translation import sources

FONTS = Path(__file__).with_name("fonts")
PICTURES = sources.DATA / "cache" / "gallery"              # (each game's achievements' pictures, one sheet: hub/medals.py)
PICTURE, PICTURE_STEP, PICTURES_A_ROW = 96, 100, 16
ROOT = Path(__file__).resolve().parents[1]
HUB_SETTINGS = sources.DATA / "settings" / "hub.json"
THEME_CSS = ROOT / "hub" / "web" / "theme.css"
SECONDS, FADE = 5.0, 0.25
WIDTH, HEIGHT, PAD, ICON = 360, 78, 14, 48                 # (at 720 lines of window; larger windows, in proportion)
LETTERS = ("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789 .,;:!?'’\"()+-–—…/%&«»"
           "ÀÂÄÇÉÈÊËÎÏÔÖÙÛÜŒàâäçéèêëîïôöùûüœÿßÑñÁÍÓÚáíóú")   # (made when the port starts: the card shows without a halt)
SEGMENTS = (1, 12, 1, 1)                                   # (the rounded corner's triangles; the square ones: one)
DASH, GAP = 6, 4                                           # (the dashed frame of an achievement done again)
# the hub's colours without its theme file (hub/web/theme.css: its root rule, the Custom theme's night and gold)
BASE = {"surface": (0x17, 0x1C, 0x2B), "line": (0x32, 0x36, 0x44), "text": (0xEE, 0xF1, 0xF7), "muted": (0xA3, 0xAB, 0xBF),
        "accent": (0xE8, 0xB5, 0x4A), "radius": 3}
# theme.css's rules of the root: .dq, then .dq with attributes ([data-mode=clair][data-ground=nuit]...: all must match; the same
# weight: the last wins), and those of the attributes alone ([data-contrast=high][data-mode=sombre][data-ground]: one there)
RULE = re.compile(r"(?:\.dq((?:\[data-[a-z]+(?:=[\w-]+)?\])*)|(?:(?<=[}\n])|^)((?:\[data-[a-z]+(?:=[\w-]+)?\])+))\{([^}]*)\}", re.M)
ATTR = re.compile(r"\[data-([a-z]+)(?:=([\w-]+))?\]")
LOOK_VALUE = re.compile(r"[\w-]{1,40}")
VAR = re.compile(r"--(bg|surface|line|text|muted|accent|radius):\s*([^;}]+)")
MIX = re.compile(r"color-mix\(in srgb,\s*([^,]+?),\s*(\S+)\s+(\d+)%\)")
_fonts = []


def _value(v, found):
    """A value of theme.css: #hex, Npx, var(--name) or color-mix(in srgb, a, b N%) (what the hub's look writes)."""
    v = v.strip()
    if v.endswith("px"):
        return int(v[:-2])
    if v.startswith("var(--"):
        return _value(found[v[6:-1]], found)
    m = MIX.fullmatch(v)
    if m:
        a, b, k = _value(m.group(1), found), _value(m.group(2), found), int(m.group(3)) / 100
        return tuple(round(x * (1 - k) + y * k) for x, y in zip(a, b))
    v = v[1:]
    if len(v) == 3:
        v = "".join(c * 2 for c in v)
    return tuple(int(v[i: i + 2], 16) for i in (0, 2, 4))


def theme():
    """The hub's colours and corners as its settings choose them (every element of its look: its mode, background,
    accent, corners... and its contrast), from its theme.css."""
    try:
        s = json.loads(HUB_SETTINGS.read_text("utf-8"))
    except (OSError, ValueError):
        s = {}
    try:
        css = THEME_CSS.read_text("utf-8")
    except OSError:
        css = ""
    s = s if isinstance(s, dict) else {}
    # (as the hub's page sets them on its own element: hub/web/app.js applyTheme, lookOf; the PC's mode: Windows' apps')
    attrs = {k: v for k, v in s.items() if isinstance(v, str) and LOOK_VALUE.fullmatch(v)}
    mode = _pc_mode() if attrs.get("mode") == "systeme" else attrs.get("mode")
    attrs.update(mode=mode, light="1" if mode == "clair" else "", contrast="high" if s.get("contrast") else "")
    found = {}
    for root, alone, body in RULE.findall(css):
        if all(attrs.get(k) == v if v else attrs.get(k) for k, v in ATTR.findall(root or alone)):
            found.update((k, v) for k, v in VAR.findall(body))
    out = dict(BASE)
    for k in out:
        try:
            if k in found:
                out[k] = _value(found[k], found)
        except (KeyError, ValueError, IndexError):
            pass                                            # (a value it cannot read: the hub's default)
    return out


def shown():
    """The achievements' cards on (the hub's settings: "achievement_cards", on by default)."""
    try:
        s = json.loads(HUB_SETTINGS.read_text("utf-8"))
    except (OSError, ValueError):
        return True
    return not isinstance(s, dict) or s.get("achievement_cards", True) is not False


def _pc_mode():
    """The PC's mode, for the hub's look that follows it: Windows' apps' mode, else light."""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as key:
            return "clair" if winreg.QueryValueEx(key, "AppsUseLightTheme")[0] else "sombre"
    except (ImportError, OSError):
        return "clair"


def _load_fonts():
    """Barlow loaded, and how this system names its two weights: {"normal": (name, weight), "semibold": ...}. FreeType keeps a
    family per file (Barlow SemiBold); DirectWrite (Windows) one family, Barlow, with its weights. Neither: the default font."""
    if not _fonts:
        for f in sorted(FONTS.glob("Barlow-*.ttf")):
            try:
                pyglet.font.add_file(str(f))
            except Exception:                                  # (a font that cannot be loaded: the default one)
                pass
        found = {}
        for weight, tries in (("normal", (("Barlow", "normal"),)), ("semibold", (("Barlow SemiBold", "normal"), ("Barlow", "semibold")))):
            found[weight] = (None, "bold" if weight == "semibold" else "normal")
            for name, w in tries:
                try:
                    if pyglet.font.have_font(name):
                        pyglet.font.load(name, 12, weight=w)
                        found[weight] = (name, w)
                        break
                except Exception:
                    pass
        _fonts.append(found)
    return _fonts[0]


def hub_target(game):
    """The address of the game's achievements in the hub."""
    return f"#/library/{game}/achievements"


def raise_hub():
    """The hub's window brought to the front (Windows: its window titled DQ HUB, not its console)."""
    if os.name != "nt":
        return
    user32 = ctypes.windll.user32
    found = []
    proc = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)

    def each(hwnd, _):
        if user32.IsWindowVisible(hwnd):
            title, kind = ctypes.create_unicode_buffer(256), ctypes.create_unicode_buffer(64)
            user32.GetWindowTextW(hwnd, title, 256)
            user32.GetClassNameW(hwnd, kind, 64)
            if title.value.startswith("DQ HUB") and kind.value != "ConsoleWindowClass":
                found.append(hwnd)
        return True
    user32.EnumWindows(proc(each), 0)
    for hwnd in found[:1]:
        if user32.IsIconic(hwnd):
            user32.ShowWindow(hwnd, 9)                     # (SW_RESTORE)
        user32.SetForegroundWindow(hwnd)


def open_hub(game):
    """The game's achievements in the hub (when the hub launched the port), its window in front."""
    url, token = os.environ.get("DQ_HUB_URL"), os.environ.get("DQ_HUB_TOKEN")
    if url and token:
        def send():
            req = urllib.request.Request(url.rstrip("/") + "/api/goto", data=json.dumps({"hash": hub_target(game)}).encode(),
                                         headers={"X-Token": token, "Content-Type": "application/json"}, method="POST")
            try:
                urllib.request.urlopen(req, timeout=3).read()
            except OSError:
                pass
        threading.Thread(target=send, daemon=True).start()
    try:
        raise_hub()
    except (OSError, AttributeError):
        pass


def _dashes(x, y, w, h, r, u, colour, batch, group):
    """A dashed line along the card's top and left sides (its other sides the window's edges), its rounded corner whole."""
    out, t = [], u
    for (x0, y0, x1, y1) in ((x + r, y + h - t / 2, x + w, y + h - t / 2), (x + t / 2, y, x + t / 2, y + h - r)):
        length = max(abs(x1 - x0), abs(y1 - y0))
        n = max(1, int((length + GAP * u) // ((DASH + GAP) * u)))
        step = length / n                                          # (the dashes spread evenly over the side)
        for i in range(n):
            a, b = i * step + (step - DASH * u) / 2, i * step + (step + DASH * u) / 2
            if y0 == y1:
                out.append(shapes.Line(x0 + a, y0, x0 + b, y0, thickness=t, color=colour, batch=batch, group=group))
            else:
                out.append(shapes.Line(x0, y0 + a, x0, y0 + b, thickness=t, color=colour, batch=batch, group=group))
    out.append(shapes.Arc(x + r, y + h - r, r - t / 2, angle=90, start_angle=90, thickness=t, color=colour, batch=batch, group=group))
    return out


class Cards:
    """The achievements unlocked, one card at a time."""

    def __init__(self, window, game, points_name, on_show=None):
        """`game`: the hub's key of the game played (nes/dq1, mobile/dq4...); `points_name`: DW1N, DQ4M...; `on_show(full)`: a
        card shows (full: with points)."""
        self.window, self.game, self.points_name, self.on_show = window, game, points_name, on_show
        self.queue, self.shown, self.ready, self.ready_size, self.sheet = [], None, [], None, None
        pyglet.clock.schedule_once(lambda dt: self.prepare(), 0.5)

    def prepare(self):
        """Its fonts loaded, their letters made at the window's scale and the achievements' pictures read (kept: not made again when a card shows)."""
        try:
            sheets = sorted((PICTURES / self.game.replace("/", "-")).glob("medals-*.png"))
            if sheets and self.sheet is None:
                self.sheet = pyglet.image.load(str(sheets[0]))
            fonts, u = _load_fonts(), max(1.0, self.window.height / 720)
            batch = pyglet.graphics.Batch()
            self.ready = [pyglet.text.Label(LETTERS + LETTERS.upper(), font_name=f[0], weight=f[1], font_size=size * u, batch=batch)
                          for f, size in ((fonts["semibold"], 9), (fonts["semibold"], 11), (fonts["semibold"], 13), (fonts["normal"], 10.5))]
            self.ready_size = self.window.height
        except Exception:
            traceback.print_exc()

    def push(self, label, title, text, points, number):
        """`points`: None for an achievement done again (a dashed frame, no points); `number`: its place in the game's list (its picture's). None at all when the hub's
        settings turn them off."""
        if shown():
            self.queue.append((label, title, text, points, number))

    def picture(self, number):
        """An achievement's picture; None before the hub made them."""
        x, y = number % PICTURES_A_ROW * PICTURE_STEP, number // PICTURES_A_ROW * PICTURE_STEP + PICTURE
        return self.sheet.get_region(x, self.sheet.height - y, PICTURE, PICTURE) if self.sheet and y <= self.sheet.height else None

    def _build(self, label, title, text, points, number):
        fonts = _load_fonts()
        c, u = theme(), max(1.0, self.window.height / 720)
        w, h, pad, icon = WIDTH * u, HEIGHT * u, PAD * u, ICON * u
        x, y = self.window.width - w, 0                            # (against the window's bottom and right edges)
        batch = pyglet.graphics.Batch()
        back, front = pyglet.graphics.Group(order=0), pyglet.graphics.Group(order=1)
        ix, iy = x + pad, y + (h - icon) / 2                       # (its border, its ground; the star on its accent's tint)
        r = max(1, min(c["radius"], 16)) * u
        corner = lambda v: (0.01, v, 0.01, 0.01)                   # (bottom left, top left, top right, bottom right: the top left only)
        if points is None:                                         # (done again: its ground, a dashed line on its two free sides)
            items = [(shapes.RoundedRectangle(x, y, w, h, corner(r), SEGMENTS, color=c["surface"], batch=batch, group=back), 255)]
            items += [(d, 255) for d in _dashes(x, y, w, h, r, u, c["muted"], batch, front)]
        else:
            items = [(shapes.RoundedRectangle(x, y, w, h, corner(r), SEGMENTS, color=c["line"], batch=batch, group=back), 255),
                     (shapes.RoundedRectangle(x + u, y, w - u, h - u, corner(max(1, r - u)), SEGMENTS, color=c["surface"], batch=batch, group=back), 255)]
        picture = self.picture(number)
        if picture:                                            # (a pixel of the game a whole number of the screen's: it is two of the picture's)
            icon = PICTURE * max(1, round(2 * icon / PICTURE)) / 2
            sprite = pyglet.sprite.Sprite(picture, round(ix), round(y + (h - icon) / 2), batch=batch, group=front)
            sprite.scale, t = icon / PICTURE, sprite.image.get_texture()
            gl.glBindTexture(t.target, t.id)
            for which in (gl.GL_TEXTURE_MIN_FILTER, gl.GL_TEXTURE_MAG_FILTER):
                gl.glTexParameteri(t.target, which, gl.GL_NEAREST)
            items.append((sprite, 255))
        else:
            items += [(shapes.RoundedRectangle(ix, iy, icon, icon, min(r, icon / 4), color=c["accent"], batch=batch, group=front), 40),
                      (shapes.Star(ix + icon / 2, iy + icon / 2, icon * 0.32, icon * 0.14, 5, rotation=-90, color=c["accent"], batch=batch, group=front), 255)]
        tx, right = round(ix + icon + 12 * u), round(x + w - pad)      # (texts on whole pixels: else a line of their letters is lost)
        bold, plain = fonts["semibold"], fonts["normal"]
        score = pyglet.text.Label(f"+{points} {self.points_name}" if points is not None else "", font_name=bold[0], weight=bold[1],
                                  font_size=11 * u, x=right, y=round(y + h - pad), anchor_x="right", anchor_y="top", color=(*c["accent"], 255),
                                  batch=batch, group=front)
        room = right - tx

        def line(s, font, size, top, colour, width):
            label = pyglet.text.Label(s, font_name=font[0], weight=font[1], font_size=size, x=tx, y=round(top), anchor_y="top", color=(*colour, 255), batch=batch, group=front)
            while label.content_width > width and len(s) > 1:
                s = s[:-2].rstrip() + "…"
                label.text = s
            return label
        labels = [score, line(label.upper(), bold, 9 * u, y + h - pad, c["muted"], room - score.content_width - 8 * u),
                  line(title, bold, 13 * u, y + h - pad - 17 * u, c["text"], room),
                  line(text, plain, 10.5 * u, y + h - pad - 39 * u, c["muted"], room)]
        return {"batch": batch, "items": items, "labels": labels, "rect": (x, y, w, h), "start": time.monotonic(), "size": self.window.get_size(),
                "what": (label, title, text, points, number), "k": None}

    def _make(self, what):
        """A card ready to draw; none when it cannot be drawn (the game goes on, the error in the console)."""
        try:
            return self._build(*what)
        except Exception:
            traceback.print_exc()
            return None

    def draw(self):
        now = time.monotonic()
        if not self.shown and not self.queue and self.ready and getattr(self, "ready_size", None) != self.window.height:
            self.prepare()                                         # (the window's size changed: the letters at the new scale, at rest)
        if self.shown and now - self.shown["start"] > SECONDS:
            self.shown = None
        if self.shown and self.shown["size"] != self.window.get_size():   # (the window resized: the card where it goes now)
            start = self.shown["start"]
            self.shown = self._make(self.shown["what"])
            if self.shown:
                self.shown["start"] = start
        if not self.shown and self.queue:
            self.shown = self._make(self.queue.pop(0))
            if self.shown and self.on_show:
                self.on_show(self.shown["what"][3] is not None)
        if not self.shown:
            return
        age = now - self.shown["start"]
        k = round(max(0.0, min(1.0, age / FADE, (SECONDS - age) / FADE)), 2)     # (it comes in and goes away fading)
        if k != self.shown["k"]:                                   # (still: nothing to change)
            self.shown["k"] = k
            for shape, full in self.shown["items"]:
                shape.opacity = int(full * k)
            for label in self.shown["labels"]:
                label.color = (*label.color[:3], int(255 * k))
        self.shown["batch"].draw()

    def at(self, x, y):
        """Whether (x, y) is on the card shown."""
        if not self.shown:
            return False
        cx, cy, w, h = self.shown["rect"]
        return cx <= x < cx + w and cy <= y < cy + h

    def click(self):
        self.shown = None
        open_hub(self.game)
