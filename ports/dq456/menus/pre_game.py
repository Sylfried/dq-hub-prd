"""What the game's Unity layer does BEFORE the game starts: entry logos, the title's "Touchez l'ecran", resources.

Everything comes from the original code (Boot, TapToStart, ApplicationQuit... of libil2cpp.so, re-read instruction by instruction: values and addresses below). This module depends neither on the engine nor on OpenGL apart from drawing the images (pyglet.sprite)."""
import math, os
import pyglet
from ports.dq456 import games as GM
from ports.dq456.language import N_, wrap

# cache files -> (archive, Unity object type, resource name)
RESOURCES = {
    'ap_sqex.png': ('base', 'Texture2D', 'sqex'),                      # SQUARE ENIX logo (Boot.m_logoTexture[1])
    'ap_arte.png': ('base', 'Texture2D', 'arte_logo720_240'),          # ArtePiazza logo (Boot.m_logoTexture[2])
    'ap_taptostart.png': ('pack', 'Texture2D', 'taptostart'),         # "Touchez l'ecran" (Resources/Title/TapToStart)
    'ap_copyright.png': ('pack', 'Texture2D', 'Retro%d_copyright'),   # title copyright line (DQ IV: Resources/Title/Retro4_copyright; DQ V / VI: boot/Retro5_copyright, boot/Retro6_copyright)
    'ap_licence.txt': ('pack', 'TextAsset', 'License_list_A'),         # text of the License screen (Android variant)
    'ap_hyodai1.png': ('pack', 'Texture2D', 'hyodai1'),               # chapter title banner (Menu/map/hyodai1, 256 x 128, Make_Chapter)
    'ap_encyclopedia.png': ('pack', 'Texture2D', 'encyclopedia'),     # the bestiary's parchment (Menu/map/encyclopedia, 256 x 256, Make_MonsterEncyclopedia; window/backdrop.py)
}
SLIME_SHEET, SLIME = 'ap_slime.png', {'dq4': 0, 'dq5': 222, 'dq6': 15}          # the slime of the loading screen (window/loading_screen.py): its number, of its sheet (m<number>) and of its animation file
PACK = 'split_UnityDataAssetPack.apk'
ONLY = {'ap_hyodai1.png': ('dq4',)}                                     # resources that only some games have (DQ V / VI have no chapters)


def resources():
    """RESOURCES of the running game."""
    g = GM.profile().key
    return {SLIME_SHEET: ('pack', 'Texture2D', 'm%03d' % SLIME[g]), **{n: r for n, r in RESOURCES.items() if g in ONLY.get(n, (g,))}}          # (the slime first: the loading screen shows it)


# ---- Boot.Logo (MoveNext 0xCC5618): constants of the Boot class
LOGO_FADE_IN, LOGO_HOLD, LOGO_FADE_OUT = 1.0, 3.0, 1.0          # c_fadeTime, c_waitTime, c_fadeTime (real seconds: Time.deltaTime)
LOGO_SIDE = 450.0                                                  # the logo quad is a square of 450 units (720 x 720 texture), centered, in the 450 x 800 interface

# ---- TapToStart (interface class of port 12, type 73): constants from the dump
TT_ACC, TT_WAIT = 0.025, 20                                         # c_acc, c_cwait (frames)
TT_L, TT_H, TT_BOTTOM = 223.04001, 41.48, 228.0                       # c_width, c_height; center 228 units BELOW the screen center
CP_ACC = 0.0625                                                    # c_copyrightAcc
# c_firstWait, c_copyrightFirstWait, c_copyrightSecondWait of each game (frames; DQ V / VI: the copyright never fades out again)
TT_WAITS = {'dq4': (720, 690, 2508), 'dq5': (799, 767, 999999), 'dq6': (810, 760, 999999)}
TITLE_TOUCH_TYPE = 73                                              # Make_TitleTouch: port 12 in DQ IV / V, port 13 in DQ VI (port 12 holds its type 113 there)
CP_L, CP_H, CP_TOP = 450.0, 40.0005, 25.0003                      # c_copyrightWidth / Height; center 25 units above the bottom edge


# ---- Title logo: the three games' "DRAGON QUEST" as wide as DQ V's (392 px at 1280 x 720)
# The logo is an engine mesh (packets 21 / 22): model 8901 = "DRAGON QUEST", the number, "TM", the subtitle, model 8900 = the animated glint on it. DQ IV's (398 px) and DQ V's are the APK's. DQ VI's
# (the orthographic layer, 249 units wide at (0, 8)) is smaller in its APK: DELIBERATE DEVIATION, enlarged around its own position (the projections follow the window's shape the same way, so the
# three stay equal).
LOGO_MODELS = (8900, 8901)
LOGO_WIDTH_MARGIN = 0.96              # the enlarged logo never exceeds 96% of the window width (very narrow window); it never becomes smaller than the APK's
ORTHO_LOGO_SCALE = {'dq6': 1.085}


def ortho_logo(loc, half_width, game):
    """Local vertices (n, 3) of a title logo of the orthographic layer, enlarged around its own position (local origin) by its game's factor (ORTHO_LOGO_SCALE), reduced (down to 1) so that it
    keeps within LOGO_WIDTH_MARGIN of the window's width. `half_width`: half the window's width in the layer's units. The same array when the game has no factor."""
    import numpy as np
    k = ORTHO_LOGO_SCALE.get(game)
    if not k or len(loc) == 0: return loc
    width = (float(np.max(loc[:, 0])) - float(np.min(loc[:, 0]))) / (2.0 * half_width) if half_width > 0 else 0.0
    if width > 0.0: k = max(1.0, min(k, LOGO_WIDTH_MARGIN / width))
    out = np.array(loc, np.float32, copy=True); out[:, :2] *= k
    return out


def moved_piece(P, piece, place):
    """Vertices P (n, 5: u, v, x, y, z) of the title's logo, its piece `piece` (where it is in the picture, from 0 to 1, then on the phone's screen) drawn at `place` on that screen, the others as they
    are. (v: from the bottom, below 0, in DQ IV.)"""
    import numpy as np
    u0, v0, u1, v1, x0, y0, x1, y1 = piece; Q = np.array(P, np.float32, copy=True).reshape(-1, 6, 5)          # (two triangles a piece)
    u, v = Q[:, :, 0], np.abs(Q[:, :, 1])
    mine = (np.abs(u.min(1) - u0) < 0.004) & (np.abs(u.max(1) - u1) < 0.004) & (np.abs(v.min(1) - v0) < 0.004) & (np.abs(v.max(1) - v1) < 0.004)
    for q in (Q[k] for k in np.nonzero(mine)[0]):
        for of, at, (a, b), (s0, s1), (t0, t1) in ((q[:, 0], 2, (u0, u1), (x0, x1), (place[0], place[2])), (np.abs(q[:, 1]), 3, (v0, v1), (y0, y1), (place[1], place[3]))):
            f = (of - a) / (b - a); was, want = s0 + f * (s1 - s0), t0 + f * (t1 - t0)          # (on the phone's screen)
            i, j = int(np.argmin(f)), int(np.argmax(f))
            q[:, at] = q[i, at] + (want - was[i]) / (was[j] - was[i]) * (q[j, at] - q[i, at])
    return Q.reshape(-1, 5)


def prepare(apk_folder, cache, log=print):
    """Extracts from the APKs (only once) the images and text specific to the pre-game. -> True if everything is in the cache. Without UnityPy or without an APK: False (the game does without)."""
    res = resources(); dest = {n: os.path.join(cache, n) for n in res}
    missing = [n for n, p in dest.items() if not os.path.exists(p)]
    if not missing: return True
    try:
        import UnityPy, zipfile
        os.makedirs(cache, exist_ok=True)
        log('Reading the title images (once)...')
        archives = {}
        for lookup_key in {res[n][0] for n in missing}:
            if lookup_key == 'base': archives[lookup_key] = UnityPy.load(os.path.join(apk_folder, 'base.apk'))
            else: archives[lookup_key] = UnityPy.load(zipfile.ZipFile(os.path.join(apk_folder, PACK)).read('assets/bin/Data/datapack.unity3d'))
        for file_name in missing:
            lookup_key, kind, name_str = res[file_name]
            if '%d' in name_str: name_str = name_str % int(GM.profile().key[2:])
            for o in archives[lookup_key].objects:
                if o.type.name != kind or o.peek_name() != name_str: continue
                d = o.read()
                if kind == 'Texture2D': d.image.convert('RGBA').save(dest[file_name])
                else:
                    raw = d.m_Script; open(dest[file_name], 'wb').write(raw.encode('utf-8', 'surrogateescape') if isinstance(raw, str) else bytes(raw))
                break
        return all(os.path.exists(p) for p in dest.values())
    except Exception as ex:
        log('Title images unavailable: %r' % (ex,)); return False


def paths(cache):
    """Cache paths -> dict short name -> path (only those that exist)."""
    return {n[3:].rsplit('.', 1)[0]: os.path.join(cache, n) for n in resources() if os.path.exists(os.path.join(cache, n))}


class Logos:
    """Boot.Logo: one logo after the other, on a black background. Fade-in (1 s), hold (3 s), fade-out (1 s). A touch during the fade-in skips the hold,
    during the hold it starts the fade-out right away. French / English: SQUARE ENIX then ArtePiazza (the Japanese warning is shown only in language 0)."""
    def __init__(self, files):
        self.entries = [files[n] for n in ('sqex', 'arte') if n in files]
        self.i = 0; self.phase = 0; self.t = 0.0; self.alpha = 0.0; self.skip = False; self.sprites = {}
    @property
    def finished(self): return self.i >= len(self.entries)
    @property
    def ok(self): return bool(self.entries)

    def touch(self):
        """A press (click, key): skips the hold of the current logo."""
        if self.finished: return
        if self.phase == 0: self.skip = True
        elif self.phase == 1: self.phase = 2; self.t = 0.0

    def do_update(self, dt):
        """Advances by dt real seconds."""
        if self.finished: return
        self.t += dt
        if self.phase == 0:
            self.alpha = min(1.0, self.t / LOGO_FADE_IN)
            if self.t >= LOGO_FADE_IN:
                self.alpha = 1.0; self.t = 0.0; self.phase = 2 if self.skip else 1; self.skip = False
        elif self.phase == 1:
            if self.t >= LOGO_HOLD: self.phase = 2; self.t = 0.0
        else:
            self.alpha = max(0.0, 1.0 - self.t / LOGO_FADE_OUT)
            if self.t >= LOGO_FADE_OUT: self.i += 1; self.phase = 0; self.t = 0.0; self.alpha = 0.0; self.skip = False

    def draw_all(self, width_px, height_px):
        """Square of 450 units (window height = 800 units) at the center of the screen, alpha blending."""
        if self.finished: return
        import pyglet
        sp = self.sprites.get(self.i)
        if sp is None:
            img = pyglet.image.load(self.entries[self.i]); sp = self.sprites[self.i] = pyglet.sprite.Sprite(img)
        side = LOGO_SIDE * height_px / 800.0
        sp.update(x=(width_px - side) / 2, y=(height_px - side) / 2, scale_x=side / sp.image.width, scale_y=side / sp.image.height)
        sp.opacity = int(round(255 * self.alpha)); sp.draw()


class TitleTouch:
    """TapToStart (window type 73): blinking "Touchez l'ecran" and copyright line. Counts game frames (30 Hz).
    Without the engine's CountReset message (code 0), the first display only happens after c_firstWait frames (TT_WAITS); with it, it starts right away and the copyright stays fully opaque."""
    def __init__(self, image0, files, places=None):
        self.places = places or {}                                # {picture: where it is on the phone's screen (450 x 800)}, those moved or of another size (language_files.title_screen)
        self.first_wait, self.cp_first, self.cp_second = TT_WAITS.get(GM.profile().key, TT_WAITS['dq4'])
        self.begin = image0; self.acc = TT_ACC; self.alpha = 0.0; self.first = True; self.waiting = self.first_wait
        self.alpha_c = 0.0; self.state_c = 0; self.sprites = {}; self.files = files

    def reset(self):
        """TapToStart.CountReset: the engine announces the end of the first phase of the title."""
        if self.first: self.waiting = 0
        self.state_c = 5; self.alpha_c = 1.0

    def do_update(self, image):
        """One game frame (TapToStart.Update, once per rendered frame)."""
        f = image - self.begin
        if f >= self.waiting:
            self.first = False; self.alpha += self.acc
            if self.alpha > 1.0 or self.alpha < 0.0:
                self.waiting = f + TT_WAIT; self.alpha = 1.0 if self.acc > 0 else 0.0; self.acc = -self.acc
        c = self.state_c
        if c == 0 and f >= self.cp_first: self.state_c = 1
        elif c == 1:
            self.alpha_c = min(1.0, self.alpha_c + CP_ACC)
            if self.alpha_c >= 1.0: self.state_c = 2
        elif c == 2 and f >= self.cp_second: self.state_c = 3
        elif c == 3:
            self.alpha_c = max(0.0, self.alpha_c - CP_ACC)
            if self.alpha_c <= 0.0: self.state_c = 4

    def draw_all(self, cx, cy, ui_scale, height_px):
        """(cx, cy, ui_scale) = reference frame of the interface column (see Game._ui_reference); height_px = window height."""
        import pyglet
        for name_str, alpha, w, h, x, y in (('taptostart', self.alpha, TT_L, TT_H, cx, cy - TT_BOTTOM * ui_scale), ('copyright', self.alpha_c, CP_L, CP_H, cx, CP_TOP * ui_scale)):
            if alpha <= 0.001 or name_str not in self.files: continue
            if name_str in self.places:          # (from the screen's middle, from its bottom edge: as the game's own)
                x0, y0, x1, y1 = self.places[name_str]; w, h = x1 - x0, y1 - y0
                x = cx + ((x0 + x1) / 2 - 225) * ui_scale; y = cy - ((y0 + y1) / 2 - 400) * ui_scale if name_str == 'taptostart' else (800 - (y0 + y1) / 2) * ui_scale
            size, sp = (max(1, round(w * ui_scale)), max(1, round(h * ui_scale))), self.sprites.get(name_str)
            if sp is None or sp.shown_at != size:          # (a picture finer than the screen: reduced by Pillow, the sprite would leave pixels out; an empty pixel around it: nothing of an edge comes back at the other)
                from PIL import Image, ImageOps
                with Image.open(self.files[name_str]) as im: im = im.convert('RGBA')
                if size[0] < im.width: im = im.resize(size, Image.LANCZOS)
                around = ImageOps.expand(im, 1, (0, 0, 0, 0)).transpose(Image.FLIP_TOP_BOTTOM)
                sp = self.sprites[name_str] = pyglet.sprite.Sprite(pyglet.image.ImageData(around.width, around.height, 'RGBA', around.tobytes(), pitch=around.width * 4)); sp.shown_at = size; sp.ink = im.size
            kx, ky = size[0] / sp.ink[0], size[1] / sp.ink[1]
            sp.update(x=round(x - size[0] / 2) - kx, y=round(y - size[1] / 2) - ky, scale_x=kx, scale_y=ky)
            sp.opacity = int(round(255 * min(1.0, alpha))); sp.draw()


# ---- "License" screen (type 80, Make_License / LicensePolicy / LicenseNobu)
PRIVACY_URL = 'https://square-enix-games.com/en_US/documents/privacy'       # LicensePolicy.OnMouseUpAsButton: language != 0 (Japanese opens https://www.jp.square-enix.com/privacy/)
LICENSE_BORDER = (-215.0, -345.0, 215.0, 330.0)
LICENSE_TEXT = (-198.0, -262.0, 186.0, 272.0)                  # text area (x0, y0, x1, y1), interface units
LICENSE_POLICY = (-198.0, -334.0, 90.0, -284.0)              # "Privacy Policy" button
LICENSE_BACK = (136.0, -337.0, 198.0, -285.0)
LICENSE_TITLE_Y = 302.0
LICENSE_TITLE = N_('menu.license')                    # (drawn by Pause._label, which translates it; "Privacy Policy" is the game's text)


# Text added at the top of the License screen (in English, like the original list): what the port is and what it uses ({name}, {library}: the running game, games.py). The original list (TextAsset
# Menu/License_list_A) follows, unchanged.
PROJECT_LICENSE = (
    "<color=orange>{name} PC port (unofficial)</color>\n"
    "--------------------------------------------------\n"
    "This project is unofficial and non-commercial. It is not affiliated with, endorsed by or sponsored by SQUARE ENIX CO., LTD., ArtePiazza or any other rights holder. DRAGON QUEST is a trademark of SQUARE ENIX CO., LTD.\n"
    "\n"
    "This program contains no game content. It runs the original game engine ({library}) and reads the game data from the Android version of {name} that you own (the APK files and the save files on your own computer). Nothing from the game is copied, modified or distributed by this program, and your original files are never changed.\n"
    "\n"
    "The French text comes from an unofficial French translation patch that the user applied to those APK files.\n"
    "\n"
    "How it works: the original ARM64 game engine runs unmodified inside a CPU emulator (Unicorn). The Unity layer of the Android game (display, menus, input and sound) is re-implemented in Python (pyglet), following the behavior of the original game code. The 16:9 display, the mouse and keyboard controls, the on-screen buttons, the settings menu, the instant save states and the save export / import tool are additions of this port.\n"
    "\n"
    "Your save files, save states and settings stay on your computer (in the \"data\" folder of this project). This program does not send any data over the Internet; only the launcher downloads the components listed below, once, the first time it runs. The \"Privacy Policy\" button opens the publisher's web page in your browser.\n"
    "\n"
    "<color=orange>Components used by this port</color>\n"
    "--------------------------------------------------\n"
    "The Python packages below are downloaded by the launcher from the Python Package Index; none of them is distributed with this program.\n"
    "\n"
    "Python - PSF License - python.org\n"
    "Unicorn Engine (CPU emulator) - GNU GPL v2 - unicorn-engine.org\n"
    "pyglet (window, graphics, input) - BSD 3-Clause License - pyglet.org\n"
    "NumPy - BSD 3-Clause License - numpy.org\n"
    "Pillow (images) - MIT-CMU License - python-pillow.org\n"
    "UnityPy (reading the game data) - MIT License - github.com/K0lb3/UnityPy\n"
    "Capstone (reading the menu layout from the game code, once) - BSD License - capstone-engine.org\n"
    "SoundFile (music) - BSD 3-Clause License; its libsndfile library - LGPL 2.1 - github.com/bastibe/python-soundfile\n"
    "\n"
    "Key and gamepad button pictures of the Controls menu: \"Input Prompts\" by Kenney - CC0 1.0 (public domain) - kenney.nl (included with this program, in ports/dq456/assets/input_prompts)\n"
    "\n"
    "<color=orange>Original game notices</color>\n"
    "--------------------------------------------------\n"
    "The notices below are those of the original Android game. They are kept unchanged.\n"
    "\n\n")


class License:
    """License text (TextAsset Menu/License_list_A) in a scrolling window, with the <color=orange> titles in orange. The exact positions of the original window were not recovered
    (they depend on the screen's aspect ratio): layout drawn here, scrolling with the wheel, the arrow keys, PageUp/PageDown, or by dragging the bar."""
    def __init__(self, path, phone=False):
        import re
        self.lines_cache = None; self.zones = []; self.topmost = 0.0; self.dragging = None; self.bar_zone = None; self.hovered = None; self.geom = None
        game = GM.profile()
        txt = ('' if phone else PROJECT_LICENSE.replace('{name}', game.name).replace('{library}', game.library.rsplit('/', 1)[-1])) + (          # (the normal game: the game's own list alone)
            open(path, 'rb').read().decode('utf-8', 'replace').replace('\r\n', '\n').replace('\ufeff', '') if path else '')
        self.text = [('', False)]; orange = False                       # [(line, orange)]
        for m in re.split(r'(<color=orange>|</color>|\n)', txt):
            if m == '\n': self.text.append(('', False))
            elif m.startswith('<color') or m == '</color>': orange = m != '</color>'
            elif m: self.text[-1] = (self.text[-1][0] + m, orange)

    def _lines(self, J, ui_scale):
        """The text's lines (text, orange), cut to the window's width (again if the scale changes)."""
        lookup_key = round(ui_scale, 3)
        if self.lines_cache is None or self.lines_cache[0] != lookup_key:
            size_value = 11.0 * ui_scale * 0.75; wid = (LICENSE_TEXT[2] - LICENSE_TEXT[0]) * ui_scale
            measure = lambda t: J.pause._label(t, size_value, translate=False).content_width
            self.lines_cache = (lookup_key, [(part, orange) for text, orange in self.text for part in (wrap(text, wid, measure) or [''])], size_value * 1.8, (LICENSE_TEXT[3] - LICENSE_TEXT[1]) * ui_scale)
        return self.lines_cache[1]

    def maximum(self):
        """How far the text scrolls, pixels."""
        if self.lines_cache is None: return 0.0
        _, lines, step, height = self.lines_cache; return max(0.0, len(lines) * step - height)

    def scroll_by(self, delta):
        self.topmost = min(self.maximum(), max(0.0, self.topmost + delta))

    def on_bar(self, x, y):
        zb = self.bar_zone
        return zb is not None and self.maximum() > 0 and zb[0] <= x <= zb[2] and zb[1] <= y <= zb[3]

    def drag_to(self, y):
        """The scrollbar thumb follows the pointer (LicenseNobu: thumb position -> proportion of the text); y in pixels (pyglet, upward)."""
        if self.geom is None: return
        by0, bh, th = self.geom; free = bh - th
        if free <= 0: return
        self.topmost = min(1.0, max(0.0, (by0 + bh - th / 2 - y) / free)) * self.maximum()

    def draw_all(self, J, cx, cy, ui_scale):
        pg = pyglet; from pyglet import gl as g
        P = J.pause; k = ui_scale * 800.0 / 900.0
        ui_scale = min(ui_scale, 0.97 * J.height / (LICENSE_BORDER[3] - LICENSE_BORDER[1])); k = ui_scale * 800.0 / 900.0
        U = lambda x, y: (cx + x * ui_scale, cy + y * ui_scale)
        g.glDisable(g.GL_DEPTH_TEST); g.glEnable(g.GL_BLEND); g.glBlendFunc(g.GL_SRC_ALPHA, g.GL_ONE_MINUS_SRC_ALPHA)
        x0, y0 = U(LICENSE_BORDER[0], LICENSE_BORDER[1]); x1, y1 = U(LICENSE_BORDER[2], LICENSE_BORDER[3]); P._border(x0, y0, x1 - x0, y1 - y0, k)
        P._restore_blend()
        label = P._label(LICENSE_TITLE, 24 * ui_scale * 0.75); label.x = cx - label.content_width / 2; label.y = cy + LICENSE_TITLE_Y * ui_scale - 9 * ui_scale; label.draw()
        lines = self._lines(J, ui_scale); self.topmost = min(self.topmost, self.maximum()); step, height = self.lines_cache[2:]
        tx, ty = U(LICENSE_TEXT[0], LICENSE_TEXT[1]); first = int(math.ceil(self.topmost / step))
        for i in range(first, min(len(lines), int((self.topmost + height) // step))):          # (the lines wholly in the window)
            line = P._label(lines[i][0], 11.0 * ui_scale * 0.75, (255, 160, 40, 255) if lines[i][1] else (235, 235, 235, 255), translate=False)
            line.x = tx; line.y = ty + height + self.topmost - (i + 0.8) * step; line.draw()
        # scrollbar
        bx0, by0 = U(LICENSE_TEXT[2] + 4, LICENSE_TEXT[1]); bw, bh = 8 * ui_scale, (LICENSE_TEXT[3] - LICENSE_TEXT[1]) * ui_scale; m = self.maximum()
        pg.shapes.Rectangle(bx0, by0, bw, bh, color=(34, 36, 42)).draw()
        if m > 0:
            th = max(26 * ui_scale, bh * height / (len(lines) * step)); hau = by0 + bh - th - (bh - th) * (self.topmost / m)
            P._plate(bx0 - 1, hau, bw + 2, th, k * 0.6, self.dragging is not None); self.geom = (by0, bh, th)
        self.bar_zone = (bx0 - 4, by0, bx0 + bw + 4, by0 + bh)
        px0, py0 = U(LICENSE_POLICY[0], LICENSE_POLICY[1]); px1, py1 = U(LICENSE_POLICY[2], LICENSE_POLICY[3])
        P._plate(px0, py0, px1 - px0, py1 - py0, k, self.hovered == 'politique'); P._restore_blend()          # (hover: darkened plate, no yellow outline)
        e2 = P._label('Privacy Policy', 16 * ui_scale * 0.75); e2.x = (px0 + px1) / 2 - e2.content_width / 2; e2.y = (py0 + py1) / 2 - 5 * ui_scale; e2.draw()
        rx0, ry0 = U(LICENSE_BACK[0], LICENSE_BACK[1]); rx1, ry1 = U(LICENSE_BACK[2], LICENSE_BACK[3])
        P._back_button(rx0, ry0, rx1 - rx0, ry1 - ry0, self.hovered == 'retour')
        self.zones = [(px0, py0, px1, py1, 'politique'), (rx0, ry0, rx1, ry1, 'retour')]

    def zone(self, x, y):
        for a, b, c, d, name_str in self.zones:
            if a <= x <= c and b <= y <= d: return name_str
        return None
