"""Loading screen of the startup: the engine, the save, the game's resources and the first map load before anything is shown (several seconds; much longer on a first launch of a game or
a language, when the title images, the portraits, the menu resources and the data pack are read from the APK files). On a black screen, the game's launch banner (the picture the phone shows
as the game starts), and at the bottom right a small slime of the game at rest, as in its battles (a slime, a she-slime or a metal slime, drawn at each launch), above "Loading", whose three
dots come one by one, then go. The normal game: the phone's launch picture alone. Not drawn over the entry logos. A game started by the hub: the hub's own loading screen, this window
hidden meanwhile.

The long steps that draw nothing run in a thread while the screen goes on (`in_background`); the others show it again when they can (`show_loading`: drawn only when it changes)."""
import io, os, random, struct, sys, threading, time, zipfile
import numpy as np
import pyglet
from pyglet import gl
from ports.dq456 import games as GM
from ports.dq456 import language as LG
from ports.dq456.language import N_, tr
from ports.dq456.menus import pre_game as AP
from ports.dq456.menus import ui_menu as UI

LOADING_TEXT = N_('window.loading')
DOT_TIME = 0.4                      # seconds between two dots
FRAME_RATE = 30                     # frames of the animation per second (the engine's steps)
TEXT = (200, 200, 200, 255)
# the slimes share their pieces and animation, only the colors differ (DQ V has no she-slime: DQ IV's and VI's colors)
COLORS = {'slime': (0x180838, 0x181818, 0x301868, 0x482080, 0x6838a8, 0x8858d8, 0xb088e8, 0xe06838, 0xe0c8f8, 0xf0f8f8),
          'she': (0x300810, 0x301030, 0x582018, 0x882820, 0xb84818, 0xd88030, 0xf0b048, 0x5068c0, 0xf8e0a0, 0xe8f0f8),
          'metal': (0x181808, 0x301030, 0x282818, 0x383828, 0x505040, 0x707060, 0x989890, 0xc82048, 0xd0d0c8, 0xf8f8f8)}
CHANCES = {'slime': 4, 'she': 3, 'metal': 1}
SPLASH = 'res/drawable/unity_static_splash.png'          # in base.apk: the phone's whole screen (720 x 1280), black but for the banner
BANNER_WIDTH = 0.5625                                     # of the window's width (720 pixels of 1280, 1440 of 2560: the banner's own or whole times them)


def recolor(sheet, kind):
    """The slime's sheet (RGBA array) in the colors of the slime `kind`."""
    rgb = sheet[..., :3].astype(np.uint32); code = rgb[..., 0] << 16 | rgb[..., 1] << 8 | rgb[..., 2]; out = sheet.copy()
    for a, b in zip(COLORS['slime'], COLORS[kind]): out[code == a, :3] = (b >> 16, b >> 8 & 255, b & 255)
    return out


def rest_frames(data, sheet):
    """The pictures (RGBA arrays of the same size) of the animation at rest, the first one of a monster's animation file: each frame's pieces of its sheet, the last over the others.
    shortcut: pieces placed only (what a slime's are); another monster's may be flipped, scaled, turned or faded."""
    block = sum(struct.unpack_from('<4xI8xI', data, 0x10)); n_cells, n_frames = struct.unpack_from('<2I', data, block + 0x10)
    cells = [struct.unpack_from('<8H', data, block + 0x20 + 16 * i) for i in range(n_cells)]
    frames = []
    for i in range(n_frames):
        f = block + struct.unpack_from('<I', data, block + 0x28 + 16 * n_cells + 8 * i)[0]
        parts = [struct.unpack_from('<B3xhh7xB', data, f + 16 + 16 * k) for k in range(struct.unpack_from('<I', data, f + 8)[0])]
        pieces = []
        for c, x, y, _order in sorted(parts, key=lambda p: p[3]):
            kind, _, y0, x0, y1, x1, my, mx = cells[c]
            if kind == 0: pieces.append((x - mx, y - my, sheet[y0:y1, x0:x1]))
        frames.append(pieces)
    every = [p for pieces in frames for p in pieces]
    left, top = min(p[0] for p in every), min(p[1] for p in every); w, h = max(p[0] + p[2].shape[1] for p in every) - left, max(p[1] + p[2].shape[0] for p in every) - top
    out = []
    for pieces in frames:
        im = np.zeros((h, w, 4), np.uint8)
        for x, y, a in pieces:
            place = im[y - top:y - top + a.shape[0], x - left:x - left + a.shape[1]]; place[a[..., 3] > 0] = a[a[..., 3] > 0]
        out.append(im)
    return out


def dots(t): return int(t / DOT_TIME) % 4


class LoadingScreenMixin:
    loading = True                      # the startup's loading (False once the game runs)
    _splash = None                      # the launch picture's texture (None: not read yet, False: not found)
    _slime = None                       # pictures of the slime at rest, one per frame (None: not read yet)
    _loading_shown = None               # (frame, dots) shown
    _loading_labels = None              # (window's size, the text with 0 to 3 dots)

    def _slime_frames(self):
        """The slime's pictures, () as long as its sheet is not in the cache (a first launch reads it with the title images)."""
        if self._slime is None:
            f = os.path.join(self.args.cache, AP.SLIME_SHEET)
            if not os.path.exists(f): return ()
            from PIL import Image
            with zipfile.ZipFile(os.path.join(self.args.apk, AP.PACK)) as z: data = z.read('assets/monster/m%03d.dssa' % AP.SLIME[GM.profile().key])
            sheet = recolor(np.array(Image.open(f).convert('RGBA')), random.choices(list(CHANCES), list(CHANCES.values()))[0])
            made = {}; out = []
            for a in rest_frames(data, sheet):
                key = a.tobytes()
                if key not in made:
                    t = made[key] = pyglet.image.ImageData(a.shape[1], a.shape[0], 'RGBA', a[::-1].tobytes()).get_texture()
                    gl.glBindTexture(t.target, t.id)
                    for p in (gl.GL_TEXTURE_MIN_FILTER, gl.GL_TEXTURE_MAG_FILTER): gl.glTexParameteri(t.target, p, gl.GL_NEAREST)
                out.append(made[key])
            self._slime = out
        return self._slime

    def _draw_splash(self):
        """The game's launch banner in the middle of the screen; the normal game: the phone's launch picture over the whole of it."""
        if self._splash is None:
            self._splash = False
            try:
                from PIL import Image
                with zipfile.ZipFile(os.path.join(self.args.apk, 'base.apk')) as z: a = np.array(Image.open(io.BytesIO(z.read(SPLASH))).convert('RGB'))
                if not self.phone: rows = np.flatnonzero(a.max((1, 2)) > 8); a = a[rows[0]:rows[-1] + 1]
                self._splash = pyglet.image.ImageData(a.shape[1], a.shape[0], 'RGB', a[::-1].tobytes()).get_texture()
            except Exception as ex: print('Launch picture not read (%r)' % (ex,), flush=True)
        if not self._splash: return
        t = self._splash; w = float(self.width) if self.phone else min(max(BANNER_WIDTH * self.width, 720.0), float(self.width)); k = w / t.width
        s = pyglet.sprite.Sprite(t); s.update(x=round((self.width - w) / 2), y=round((self.height - t.height * k) / 2), scale=k); s.draw()

    def _draw_loading(self, picture, n):
        """The launch banner, the slime's `picture` (or None) above the text with `n` dots, at the bottom right."""
        self._draw_splash()
        if self.phone: return
        margin = round(self.height * 0.04); size = (self.width, self.height)
        if self._loading_labels is None or self._loading_labels[0] != size:          # (made once: a label takes longer to make than to draw)
            font = UI.window_font(self.args.cache, LG.engine_language(getattr(self.args, 'game_language', None))); size_value = max(11.0, self.height / 48.0)
            labels = [UI.FontLabel(font, text, size_value, TEXT, LG.font_families()) if font else pyglet.text.Label(text, font_name=LG.font_families(), font_size=size_value, color=TEXT, anchor_x='left', anchor_y='baseline')
                      for text in (tr(LOADING_TEXT) + '.' * k for k in range(4))]
            for l in labels: l.y = margin; l.x = self.width - margin - labels[3].content_width          # (the text stays in place while the dots come)
            self._loading_labels = (size, labels)
        l = self._loading_labels[1]; l[n].draw()
        if picture is None: return
        k = max(1, round(self.height / 300))          # (above the middle of the text)
        s = pyglet.sprite.Sprite(picture); s.update(x=l[0].x + (l[3].content_width - picture.width * k) // 2, y=margin + l[3].content_height, scale=k); s.draw()

    def show_loading(self):
        """The loading screen as it is now, shown at once if it changed; the window stays alive between two loads of the startup."""
        if not self.window_shown: self.dispatch_events(); return          # (the hub's loading screen goes on: full_screen.show_window)
        t = time.perf_counter()
        try:
            pictures = self._slime_frames(); picture = pictures[int(t * FRAME_RATE) % len(pictures)] if pictures else None
            now = (picture and picture.id, dots(t))
            if now == self._loading_shown: return
            self.switch_to(); scissor = gl.glIsEnabled(gl.GL_SCISSOR_TEST); gl.glDisable(gl.GL_SCISSOR_TEST)          # (the Esc menu's warm-up draws under an empty scissor box)
            gl.glClearColor(0, 0, 0, 1); self.clear(); gl.glViewport(0, 0, *self.get_framebuffer_size())
            self._draw_loading(picture, now[1]); self.flip(); self.dispatch_events()
            if scissor: gl.glEnable(gl.GL_SCISSOR_TEST)
            self._loading_shown = now
        except Exception: pass

    def in_background(self, f):
        """Runs `f` in a thread (nothing drawn by it). -> a function that waits for its end, the loading screen going on, and returns what it returned (or raises its error)."""
        res = {}
        def run():
            try: res['r'] = f()
            except BaseException as ex: res['e'] = ex
        thread = threading.Thread(target=run, daemon=True, name='loading'); thread.start()
        def wait():
            while thread.is_alive():
                if self._closed: sys.exit(0)
                self.show_loading(); time.sleep(0.02)
            if 'e' in res: raise res['e']
            return res['r']
        return wait
