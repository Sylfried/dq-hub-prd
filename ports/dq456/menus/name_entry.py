"""Entry of the hero's name (InputName class of the original Unity layer, "Enter a name" screen of adventure log creation).

In the game, Unity holds this keyboard: the engine opens the type 55 window (port 15), sends `[12,0,8]` (8 characters at most) then `[12,1,1]` (keyboard visible) and waits:
  - OK: `[2, n]` then the n UTF-8 bytes of the name packed two by two (little-endian), sent in the SAME frame (otherwise the engine crashes);
  - Back: `[1, -1, 32]` (B key on the window).
The character sets are those of InputName (cctor) for the French language: alphabet (lowercase / uppercase, + space - , . ! ?) and accented letters, pages of 35 cells.
With the game's window layout (ui_layout.json, generation 4): the game's own keyboard (GameKeyboard: InputName's frames, tabs, letter cells and buttons, read from its code by
tools/ui_il2cpp/input_name.py; its labels those of the language played: NameEntry.labels), its letters in 6 columns so that they all fit without its scrollbar;
without it, the keyboard drawn here in the style of the game windows.
The computer keyboard also works (any character of the grid), like the mouse and the arrows + Enter."""
import os
import struct
import time
import zipfile
import pyglet
from pyglet import gl
from ports.dq456.language import N_
from ports.dq456.menus import ui_menu as UI

EMPTY_CELL = '＠'                           # empty grid cell (C_NA)
ALPHABET = ('abcdefghijklmnopqrstuvwxyz -,.!?' + EMPTY_CELL * 3, 'ABCDEFGHIJKLMNOPQRSTUVWXYZ -,.!?' + EMPTY_CELL * 3)       # C_ALPHABET: lowercase, uppercase
ACCENTS = ('àáâäçèéêëìíîïñòóôöùúûüß' + EMPTY_CELL * 12, 'ÀÁÂÄÇÈÉÊËÌÍÎÏÑÒÓÔÖÙÚÛÜß' + EMPTY_CELL * 12)                      # C_AA
PAGES = (ALPHABET, ACCENTS)           # C_LOCALIZE
FUNCTIONS = ('Alphabet', 'à À', 'Maj.', 'Suppr.', 'OK')                   # C_ALPHABET_ETC (not localized in the game)
TITLE = N_('new_game.enter_name')                      # (drawn by Pause._label, which translates them; the FUNCTIONS labels are the game's and stay untouched)
KEYBOARD_HELPTEXT = (N_('new_game.keyboard_type_name'), N_('new_game.enter_confirm_esc_back'))
COLS, LINES = 5, 7
SFX_BUTTON = 300                       # press sound effect of a menu button (like window.SFX_BUTTON)
GRID_COUNT = COLS * LINES               # 35 cells; then 35 to 39 = function buttons; 40 = Back
I_ALPHA, I_ACC, I_SHIFT, I_DELETE, I_OK, I_BACK = 35, 36, 37, 38, 39, 40
CHARS = {c for p in PAGES for page in p for c in page if c != EMPTY_CELL}      # characters accepted from the keyboard

# layout (interface units, origin at the center of the 450 x 800 column, Y upward)
BORDER = (-215.0, -345.0, 215.0, 330.0)
TITLE_Y = 292.0
SLOTS_Y, SLOT_L, SLOT_H, SLOT_STEP = 238.0, 40.0, 46.0, 46.0
GRID_Y0, GRID_STEP_Y, GRID_STEP_X, CELL_L, CELL_H = 172.0, 45.0, 72.0, 64.0, 37.0
FUNC_Y, FUNC_STEP, FUNC_L, FUNC_H = -158.0, 83.0, 79.0, 40.0
BACK_WIDTH, BACK_HEIGHT, BACK_GAP = 62.0, 52.0, 8.0          # (the back button is outside the frame, right of its bottom right corner: the frame takes almost the whole height)
PANEL_TOP, PANEL_BOTTOM, PANEL_WIDTH = SLOTS_Y + SLOT_H / 2, FUNC_Y - FUNC_H / 2, 400.0          # in the "new game" panel: from the slots to the function buttons (no title, help nor OK), the arrow left of the grid included
PANEL_FUNCTIONS = 4                                         # (there, "Start the adventure" does what OK did)
WHITE = (255, 255, 255, 255); GOLD = (255, 235, 4, 255); GRAY = (128, 128, 128, 255); HELPTEXT = (170, 170, 170, 255); RED = (255, 90, 90, 255)
YELLOW = (255, 235, 4)


# The game's keyboard (GameKeyboard). Its letters scroll in 5 columns of 69 x 82 units with a scrollbar; here (the window and the keys may change so that
# the scrollbar goes) they are 6 columns and 6 lines of 66 units, the game's cell size, in the frames' letter area (frameData x 30 to 428, the height of the game's viewport),
# and the scroll track's quads (x 386 to 428 of the frames) are left out.
GAME_COLUMNS, GAME_STEP = 6, 66.0
GAME_AREA_X = 229.0                       # middle of the frames' letter area (frameData x)
GAME_TRACK = (386.0, 428.0, 170.0, 600.0)   # x and z of the scroll track in the frames (frameData): its quads are not drawn
GAME_BUTTONS = {1: 35, 2: 36, 3: 37, 6: 38}     # the game's button numbers -> this keyboard's: Alphabet, à À, Maj., Suppr. (4 and 5: the Japanese marks, not shown)
GAME_CUT = 66.5                           # in the "new game" panel: what is under the main frame's bottom line (frameData z 68: the OK and back buttons' box) is not drawn


METADATA = 'assets/bin/Data/Managed/Metadata/global-metadata.dat'          # (in base.apk: the string literals of the game's code)


def literals(source):
    """The string literals of the game's code (IL2CPP global-metadata.dat), in their order: of the base.apk of an APK folder, or of a global-metadata.dat file; [] when it is not
    a metadata file."""
    from ports.dq456.core import language_files as LF
    if os.path.isdir(source):
        with zipfile.ZipFile(os.path.join(source, 'base.apk')) as z: data = z.read(METADATA)
    else:
        with open(source, 'rb') as f: data = f.read()
    return LF.literals(data)


def changed_literals(layout_source, folder):
    """{text the layout was read with: text of the files played} for the literals that differ (the keyboard's labels: Shift -> Maj. when the layout was read from the original
    files and a patch is played, the other way round when it was read from patched files); {} when they are the same or cannot be compared. `layout_source`: the metadata the
    layout was made from (<cache>/il2cpp/entrees/global-metadata.dat) or an APK folder."""
    if not folder or not layout_source: return {}
    try: a, b = literals(layout_source), literals(folder)
    except (OSError, KeyError, ValueError, zipfile.BadZipFile, struct.error): return {}
    return {x: y for x, y in zip(a, b) if x != y} if len(a) == len(b) else {}


class GameKeyboard:
    """The game's own keyboard (InputName): its nodes (ui_layout.json 'input_name') drawn by the window renderer, the letters of the page and the name of NameEntry. `rename`:
    {label of the layout: label of the files played} (changed_literals)."""
    def __init__(self, ml, data, rename=None):
        self.d = data; self.ml = ml; rename = rename or {}
        self.win = UI.Window(ml, None, t=data['type']); N = self.win.N
        roles = {int(k): v for k, v in data['roles'].items()}
        self.frames = [(i, no) for i, no in data['frames']]; self.upper = data.get('upper')
        self.cells = {v['no']: i for i, v in roles.items() if v['role'] == 'cell'}
        self.label = {v['of']: i for i, v in roles.items() if v['role'] == 'label'}
        self.buttons = {v['no']: i for i, v in roles.items() if v['role'] in ('tab', 'function', 'ok', 'back')}
        self.ok = next((i for i, v in roles.items() if v['role'] == 'ok'), None); self.back = next((i for i, v in roles.items() if v['role'] == 'back'), None)
        self.name = next((i for i, v in roles.items() if v['role'] == 'name'), None)
        for i, v in roles.items():
            if v['role'] == 'knob': N[i]['act'] = False
        frame_x = N[self.frames[0][0]]['pos'][0] if self.frames else -225.0
        vp = data['viewport']; cx, cz = frame_x + GAME_AREA_X, (vp[0] + vp[1]) / 2.0
        for k, i in self.cells.items():                                       # the 6 x 6 grid; the labels keep their place on their cell
            r, c = divmod(k, GAME_COLUMNS); x, z = cx + (c - (GAME_COLUMNS - 1) / 2.0) * GAME_STEP, cz + ((GAME_COLUMNS - 1) / 2.0 - r) * GAME_STEP
            dx, dz = x - N[i]['pos'][0], z - N[i]['pos'][2]; N[i]['pos'][0] = x; N[i]['pos'][2] = z
            t = self.label.get(i)
            if t is not None: N[t]['pos'][0] += dx; N[t]['pos'][2] += dz
        for no, i in self.buttons.items():
            t = self.label.get(i); lb = data['labels'][no - 1] if 0 < no <= len(data['labels']) else None
            lb = rename.get(lb, lb)
            if t is not None: N[t]['text']['text'] = lb or ''
            if no in (4, 5) or (lb is None and i not in (self.ok, self.back)): N[i]['act'] = False
        self.mode = None; self.zones = []

    def _frame(self, i, no, track=True):
        b = self.ml.borders
        if not 0 <= no < len(b): return
        c = b[no]; v, uv, tri = c['vtx'], c['uv'], c['tri']
        if track:                                                             # (the scroll track's quads: both triangles inside its x band)
            keep = []
            for j in range(0, len(tri), 3):
                xs = [v[k][0] for k in tri[j:j + 3]]; zs = [v[k][2] if len(v[k]) > 3 else v[k][1] for k in tri[j:j + 3]]
                if not (min(xs) >= GAME_TRACK[0] - 0.01 and max(xs) <= GAME_TRACK[1] - 0.99 and min(zs) >= GAME_TRACK[2] and max(zs) <= GAME_TRACK[3]): keep += tri[j:j + 3]
            tri = keep
        node = self.win.N[i]; node['vtx'] = [list(x) for x in v]; node['uv'] = [list(x) for x in uv]; node['sub'] = {'0': tri}

    def update(self, e, panel):
        """The window as NameEntry `e` is: the frame of its page (the upper frame's number + page), the tab of the page flat, the letters, the name, Maj. held, OK grayed without a name."""
        N = self.win.N
        if self.mode != e.mode:
            self.mode = e.mode
            for i, no in self.frames: self._frame(i, no + (e.mode if i == self.upper else 0))
        page = e.page()
        for k, i in self.cells.items():
            ch = page[k] if k < len(page) else EMPTY_CELL; on = ch != EMPTY_CELL; N[i]['act'] = on
            t = self.label.get(i)
            if t is not None and on: N[t]['text']['text'] = '' if ch == ' ' else ch
        for no, i in self.buttons.items():
            st = 0
            if (no == 1 and e.mode == 0) or (no == 2 and e.mode == 1): st = 2          # (the page's tab is the frame's: its button is not drawn, its name is)
            elif no == 3 and e.upper(): st = 1                                    # (Maj. held: pressed)
            elif i == self.ok and not e.text: st = UI.STATE_GRAYED
            N[i]['state'] = st
            t = self.label.get(i)
            if t is not None: N[t]['tcol'] = UI.TEXT_GRAY if st == UI.STATE_GRAYED else 0
            if i in (self.ok, self.back): N[i]['act'] = not panel
        if self.name is not None:
            t = N[self.name]['text']; chars = list(e.text[:e.max]) + ['_'] * max(0, e.max - len(e.text))
            t['text'] = UI.expand_tabs('\t'.join(chars), t.get('tabSize'))

    def index_of(self, i):
        """Node -> the keyboard's number (cell of the page, function button, OK, back), or None."""
        for k, n in self.cells.items():
            if n == i: return k
        if i == self.ok: return I_OK
        if i == self.back: return I_BACK
        return next((GAME_BUTTONS[no] for no, n in self.buttons.items() if n == i and no in GAME_BUTTONS), None)

    def node_of(self, idx):
        if idx < GRID_COUNT: return self.cells.get(idx)
        if idx == I_OK: return self.ok
        if idx == I_BACK: return self.back
        return next((self.buttons.get(no) for no, v in GAME_BUTTONS.items() if v == idx), None)

    def extent(self, panel):
        """(x0, z0, x1, z1) of what is drawn, in interface units."""
        x0, x1, z0, z1 = self.win.visible_extent() or (-225.0, 225.0, -402.0, 334.0)
        if panel and self.frames: z0 = max(z0, self.win.N[self.frames[0][0]]['pos'][2] + GAME_CUT)
        return x0, z0, x1, z1

    def draw(self, e, render, cx, cy, s, vp, panel, chosen=None):
        """Draws the keyboard (frame of reference (cx, cy, s); `chosen`: the number of the button lit, pointed or under the cursor); -> the zones [(x0, y0, x1, y1, number)]
        of its buttons, in pixels."""
        self.update(e, panel)
        self.win.selected = None; self.win.selected_node = self.node_of(chosen) if chosen is not None else None
        cut = None
        if panel and self.frames:
            cut = int(cy + (self.win.N[self.frames[0][0]]['pos'][2] + GAME_CUT) * s)
            gl.glEnable(gl.GL_SCISSOR_TEST); gl.glScissor(0, cut, int(vp[0]), max(0, int(vp[1]) - cut))
        try: render.draw_all([self.win], cx, cy, s, vp)
        finally:
            if cut is not None: gl.glDisable(gl.GL_SCISSOR_TEST)
        zones = []
        for i, node in self.win.N.items():
            idx = self.index_of(i)
            if idx is None or not self.win.visible(i) or not node['vtx'] or node['state'] == 2: continue
            xs = [node['pos'][0] + v[0] for v in node['vtx']]; zs = [node['pos'][2] + v[1] for v in node['vtx']]
            zones.append((cx + min(xs) * s, cy + min(zs) * s, cx + max(xs) * s, cy + max(zs) * s, idx))
        return zones


class NameEntry:
    on_ok = None; typed = False; handed = False                # (see __init__)

    def __init__(self, game):
        self.J = game; self.active = False; self.text = ''; self.max = 8; self.mode = 0; self.do_update = 0; self.cur = 0
        self.zones = []; self.mouse = None; self.t0 = 0.0
        self.on_ok = None                                   # set while the entry is in the "new game" panel (Pause._focus_start): no OK button there, Enter after typing on the keyboard calls it
        self.typed = False                                  # the last input was typing on the keyboard (in the panel, Enter then goes to "Start the adventure")
        self.handed = False                                 # the name (or Back) has been sent to the engine from the panel: nothing more is drawn or read until the engine closes the keyboard

    # ---- state
    def open_menu(self, maximum=8):
        self.active = True; self.text = ''; self.max = max(1, min(30, maximum)); self.mode = 0; self.do_update = 0; self.cur = 0; self.t0 = time.time(); self.mouse = None; self.handed = False; self.typed = False

    def in_panel(self): return self.on_ok is not None

    def shutdown(self): self.active = False

    def upper(self):
        """The uppercase page: Maj. pressed on the screen, or the computer's Shift key for as long as it is held."""
        K = pyglet.window.key; held = getattr(self.J, 'key_list', None)
        return int(bool(self.do_update or held and (held[K.LSHIFT] or held[K.RSHIFT])))

    def page(self): return PAGES[self.mode][self.upper()]

    def _add(self, c):
        if c == EMPTY_CELL or len(self.text.encode('utf-8')) + len(c.encode('utf-8')) > 30 or len(self.text) >= self.max: return False
        self.text += c; return True

    def _delete(self):
        if not self.text: return False
        self.text = self.text[:-1]; return True

    def _draw_game(self, kb, cx, cy, ui_scale, place):
        """The game's keyboard: in the column (its place in the game's portrait screen), or in the panel's frame (`place`), as large as it allows, without OK and back."""
        J = self.J; panel = place is not None; x0, z0, x1, z1 = kb.extent(panel)
        if panel:
            px, ptop, pw_, _pk, ph = place; s = min(0.94 * pw_ / (x1 - x0), 0.94 * ph / (z1 - z0))
            cx = px + pw_ / 2 - (x0 + x1) / 2 * s; cy = ptop - ph / 2 - (z0 + z1) / 2 * s
        else:
            s = min(ui_scale, 0.97 * J.height / (z1 - z0))
            if s < ui_scale: cy = J.height / 2 - (z0 + z1) / 2 * s
        mouse_mode = J.last_device == 'mouse'
        gl.glDisable(gl.GL_DEPTH_TEST); gl.glEnable(gl.GL_BLEND); gl.glBlendFunc(gl.GL_SRC_ALPHA, gl.GL_ONE_MINUS_SRC_ALPHA)
        self.zones = kb.draw(self, J.ui_render, cx, cy, s, (J.width, J.height), panel, self.mouse if mouse_mode else self.cur)          # (keyboard / gamepad: the chosen key lit, as in the game's other windows)
        J.pause._restore_blend()

    def _validate(self):
        if not self.text: return False
        self.J._name_entry_ok(self.text)
        return True

    def press(self, i):
        """Press on cell i (grid, function button or Back). -> true if something changed (button sound)."""
        if i < GRID_COUNT: return self._add(self.page()[i])
        if i == I_ALPHA: ok = self.mode != 0; self.mode = 0; return ok
        if i == I_ACC: ok = self.mode != 1; self.mode = 1; return ok
        if i == I_SHIFT: self.do_update ^= 1; return True
        if i == I_DELETE: return self._delete()
        if i == I_OK and not self.in_panel(): return self._validate()
        if i == I_BACK and not self.in_panel(): self.J._name_entry_back(); return True
        return False

    # ---- inputs
    _game_kb = None                                          # GameKeyboard (the game's own keyboard), False without the game's layout

    def game(self):
        """The game's keyboard when the window has the game's layout with it (ui_layout.json, generation 4), otherwise None; its labels those of the files played."""
        if self._game_kb is None:
            g = getattr(self.J, 'ui_g', None); data = getattr(getattr(g, 'ml', None), 'input_name', None)
            if data and getattr(self.J, 'ui_render', None) is not None:
                self._game_kb = GameKeyboard(g.ml, data, self.labels(data['labels']))
            else: self._game_kb = False
        return self._game_kb or None

    def labels(self, labels):
        """{label of the layout: label of the language played}: the layout's labels (read with the metadata of tools/dump_il2cpp.py: the original files', or a patch's) brought
        back to the original files', then to the language's (its patch's literals: Shift -> Maj.)."""
        from ports.dq456 import paths as CH
        a = getattr(self.J, 'args', None); files = getattr(a, 'files', None)
        meta = os.path.join(CH.FOLDERS.cache, 'il2cpp', 'entrees', 'global-metadata.dat')          # (the code the layout was read from)
        to_original = changed_literals(meta, getattr(a, 'apk', None) or CH.FOLDERS.originals) if os.path.isfile(meta) else {}
        language = files.literals if files is not None else {}
        return {x: language.get(to_original.get(x, x), to_original.get(x, x)) for x in labels if x}

    def _step(self, i, dx, dy):
        """Neighbor cell of i in the direction (dx, dy; dy > 0 = upward): the 5 x 7 grid, then the row of function buttons, then Back; it wraps around. In the panel: 4 function buttons, no Back."""
        if self.game(): return self._step_game(i, dx, dy)
        if self.in_panel(): return self._step_panel(i, dx, dy)
        if i < GRID_COUNT:
            r, c = divmod(i, COLS)
            if dx: return r * COLS + (c + dx) % COLS
            r -= dy
            return I_ALPHA + c if (r < 0 or r >= LINES) else r * COLS + c
        if i < I_BACK:
            f = i - I_ALPHA
            if dx: return I_ALPHA + (f + dx) % 5
            if dy > 0: return (LINES - 1) * COLS + f
            return I_BACK if f >= 3 else f                         # downward: Back (on the right) or the top of the grid
        return I_OK if dy > 0 else (I_ALPHA + 3 if dx < 0 else (I_ALPHA if dx > 0 else 0))

    def _step_game(self, i, dx, dy):
        """The game's keyboard: the 6 columns of letters, the other page's tab above them, Maj. and Suppr. under them, then OK and back (not in the panel)."""
        C = GAME_COLUMNS; rows = (GRID_COUNT + C - 1) // C; other = I_ACC if self.mode == 0 else I_ALPHA
        if i < GRID_COUNT:
            r, c = divmod(i, C)
            if dx: n = min(C, GRID_COUNT - r * C); return r * C + (c + dx) % n
            r -= dy
            if r < 0: return other
            return r * C + c if r * C + c < GRID_COUNT else (I_SHIFT if c < C // 2 else I_DELETE)
        if i in (I_ALPHA, I_ACC): return 1 if (dy < 0 and i == I_ALPHA) else (C - 2 if dy < 0 else other)
        if i in (I_SHIFT, I_DELETE):
            if dx: return I_DELETE if i == I_SHIFT else I_SHIFT
            if dy > 0: return (rows - 1) * C + (1 if i == I_SHIFT else C - 2)
            return i if self.in_panel() else I_OK
        if dx: return I_BACK if i == I_OK else I_OK
        return I_DELETE if dy > 0 else i

    def _step_panel(self, i, dx, dy):
        near = lambda xs, x: min(range(len(xs)), key=lambda j: (abs(xs[j] - x), j))          # (the nearest button of a row, the leftmost on a tie)
        cols = [(c - 2) * GRID_STEP_X for c in range(COLS)]; funcs = [(f - (PANEL_FUNCTIONS - 1) / 2) * FUNC_STEP for f in range(PANEL_FUNCTIONS)]
        if i < GRID_COUNT:
            r, c = divmod(i, COLS)
            if dx: return r * COLS + (c + dx) % COLS
            r -= dy
            return I_ALPHA + near(funcs, cols[c]) if (r < 0 or r >= LINES) else r * COLS + c
        f = min(i - I_ALPHA, PANEL_FUNCTIONS - 1)
        if dx: return I_ALPHA + (f + dx) % PANEL_FUNCTIONS
        return (LINES - 1 if dy > 0 else 0) * COLS + near(cols, funcs[f])

    def move_by(self, dx, dy):
        """Arrows: skips the empty cells of the page."""
        i = self.cur
        for _ in range(GRID_COUNT + 2):
            i = self._step(i, dx, dy)
            if i >= GRID_COUNT or self.page()[i] != EMPTY_CELL: break
        self.cur = i

    def key_press(self, symbol, modifiers=0):
        """Physical key. -> true if it was taken (letters arrive through text())."""
        K = pyglet.window.key
        d = {K.LEFT: (-1, 0), K.RIGHT: (1, 0), K.UP: (0, 1), K.DOWN: (0, -1)}.get(symbol)
        if d: self.mouse = None; self.typed = False; self.move_by(*d); return True
        if symbol in (K.RETURN, K.ENTER):
            if self.in_panel() and self.typed and self.text: self.typed = False; self.on_ok(); return True
            if self.press(self.cur): self.J.sound.play_sfx(SFX_BUTTON)
            return True
        if symbol == K.BACKSPACE:
            if self._delete(): self.J.sound.play_sfx(SFX_BUTTON)
            return True
        if symbol == K.ESCAPE and not self.in_panel(): self.J._name_entry_back(); self.J.sound.play_sfx(SFX_BUTTON); return True
        if symbol == K.TAB: self.mouse = None; self.mode = 1 - self.mode; return True
        return True                                             # the keyboard is in text entry: no other key acts on the game

    def text_entered(self, t):
        """Characters typed on the keyboard: those of the grid are added (the cursor moves to OK so that a single Enter confirms; in the panel, Enter goes to "Start the adventure");
        each added letter plays the button sound effect, like the click on the letter."""
        for c in t:
            if c in CHARS and self._add(c):
                self.mouse = None; self.J.sound.play_sfx(SFX_BUTTON)
                if self.in_panel(): self.typed = True
                else: self.cur = I_OK
        return True

    def click(self, x, y, button):
        M = pyglet.window.mouse
        if button == M.RIGHT: self._delete() and self.J.sound.play_sfx(SFX_BUTTON); return
        for x0, y0, x1, y1, i in self.zones:
            if x0 <= x <= x1 and y0 <= y <= y1:
                self.cur = i; self.mouse = i; self.typed = False
                if self.press(i): self.J.sound.play_sfx(SFX_BUTTON)
                return

    def hovered(self, x, y):
        for x0, y0, x1, y1, i in self.zones:
            if x0 <= x <= x1 and y0 <= y <= y1:
                if self.mouse != i: self.mouse = i; self.cur = i
                return
        self.mouse = None

    # ---- drawing
    def draw_all(self, cx, cy, ui_scale, place=None):
        """(cx, cy, scale): frame of the interface column (Game._ui_reference); the window is reduced to fit the height of the screen. `place` = (x, top, width, k, height): drawn inside that frame
        (the "Game rules" panel of a new game, on the right of its list; `height`: the frame's): the slots, the grid and 4 function buttons as big as the frame allows,
        centered in it; no frame, title, help, OK nor back button (the panel's own)."""
        kb = self.game()
        if kb: return self._draw_game(kb, cx, cy, ui_scale, place)
        if place is not None:
            px, ptop, pw_, pk, ph = place; ui_scale = min(0.92 * pw_ / PANEL_WIDTH, 0.84 * ph / (PANEL_TOP - PANEL_BOTTOM))
            cx = px + pw_ / 2; cy = ptop - ph / 2 - (PANEL_TOP + PANEL_BOTTOM) / 2 * ui_scale
        else: ui_scale = min(ui_scale, 0.97 * self.J.height / (BORDER[3] - BORDER[1]))
        P = self.J.pause; k = ui_scale * 800.0 / 900.0
        U = lambda x, y: (cx + x * ui_scale, cy + y * ui_scale)
        gl.glDisable(gl.GL_DEPTH_TEST); gl.glEnable(gl.GL_BLEND); gl.glBlendFunc(gl.GL_SRC_ALPHA, gl.GL_ONE_MINUS_SRC_ALPHA)
        x0, y0 = U(BORDER[0], BORDER[1]); x1, y1 = U(BORDER[2], BORDER[3])
        if place is None: P._border(x0, y0, x1 - x0, y1 - y0, k)
        def text(t, x, y, size_value, clr=WHITE, anchor=1):
            """Text of `size_value` units high, centered (anchor 1), left-aligned (0) or right-aligned (2) at (x, y) (units)."""
            label = P._label(t, size_value * ui_scale * 0.75, clr); w = label.content_width; px, py = U(x, y)
            label.x = px - (w / 2 if anchor == 1 else (w if anchor == 2 else 0)); label.y = py - size_value * ui_scale * 0.30; label.draw()
        P._restore_blend()
        if place is None: text(TITLE, 0, TITLE_Y, 26)
        # field: one slot per possible character
        n = self.max; x_begin = -(n * SLOT_STEP - (SLOT_STEP - SLOT_L)) / 2
        t = time.time() - self.t0
        for j in range(n):
            xc = x_begin + j * SLOT_STEP + SLOT_L / 2; a, b = U(xc - SLOT_L / 2, SLOTS_Y - SLOT_H / 2)
            r = pyglet.shapes.BorderedRectangle(a, b, SLOT_L * ui_scale, SLOT_H * ui_scale, border=max(1, int(1.5 * ui_scale)), color=(14, 16, 22), border_color=(200, 200, 196) if j == len(self.text) else (112, 114, 110)); r.draw()
            if j < len(self.text): text(self.text[j], xc, SLOTS_Y, 28)
            elif j == len(self.text) and int(t * 2) % 2 == 0:
                u, v = U(xc - 10, SLOTS_Y - SLOT_H / 2 + 6); pyglet.shapes.Rectangle(u, v, 20 * ui_scale, max(2, 2.5 * ui_scale), color=YELLOW).draw()
        P._restore_blend()
        zones = []; page = self.page()
        mouse_mode = self.J.last_device == 'mouse'       # last device used: mouse = yellow outline on the hovered key; keyboard / gamepad = gold cursor (arrow) on the chosen key
        def button(i, xc, yc, w, h, tag_label, size_value, pressed=False, grayed=False):
            a, b = U(xc - w / 2, yc - h / 2); selected = (i == self.cur) and not mouse_mode; over = mouse_mode and self.mouse == i
            P._plate(a, b, w * ui_scale, h * ui_scale, k, pressed or selected or over)                  # (mouse: the plate under the pointer darkens, no yellow outline)
            if selected: P._cursor(max(a - 24 * ui_scale, U(BORDER[0] + 3, 0)[0]), b + h * ui_scale / 2, 28 * ui_scale)          # (the arrow does not leave the frame: "Alphabet" sits flush against its edge)
            P._restore_blend(); text(tag_label, xc, yc, size_value, GRAY if grayed else WHITE)
            zones.append((a, b, a + w * ui_scale, b + h * ui_scale, i))
        for i in range(GRID_COUNT):
            r, c = divmod(i, COLS); ch = page[i]
            if ch == EMPTY_CELL: continue
            button(i, (c - 2) * GRID_STEP_X, GRID_Y0 - r * GRID_STEP_Y, CELL_L, CELL_H, ch if ch != ' ' else '␣', 22, False, len(self.text) >= self.max)
        nf = len(FUNCTIONS) if place is None else PANEL_FUNCTIONS
        for f, lib in enumerate(FUNCTIONS[:nf]):
            i = I_ALPHA + f; active = (f == 0 and self.mode == 0) or (f == 1 and self.mode == 1) or (f == 2 and self.upper())
            button(i, (f - (nf - 1) / 2) * FUNC_STEP, FUNC_Y, FUNC_L, FUNC_H, lib, 16, active, f == 4 and not self.text)
        if place is None:
            a, b = U(BORDER[2] + BACK_GAP, BORDER[1]); w, h = BACK_WIDTH * ui_scale, BACK_HEIGHT * ui_scale
            over = mouse_mode and self.mouse == I_BACK; selected = self.cur == I_BACK and not mouse_mode
            P._back_button(a, b, w, h, selected or over)
            if selected: P._cursor(a - 24 * ui_scale, b + h / 2, 28 * ui_scale)
            zones.append((a, b, a + w, b + h, I_BACK))
        self.zones = zones
        if place is None: P._restore_blend(); text(KEYBOARD_HELPTEXT[0], BORDER[0] + 18, BORDER[1] + 44, 13, HELPTEXT, 0); text(KEYBOARD_HELPTEXT[1], BORDER[0] + 18, BORDER[1] + 26, 13, HELPTEXT, 0)
