"""The game's window (pyglet): the NES picture as in its 4:3 mode (its pixel size, its top and bottom edges), and in the extended
picture the map all around it to fill the window; the sound; keyboard, mouse and gamepad; the NES frame rate; the port's menu (Esc,
or the gamepad's View button) and the savestates (those of the adventure played: they follow the adventure logs, adventures.py).

The menu never pauses the game: it runs behind it (darkened), without any key, button or click (as in dq456).
Keys of the port (never given to the game): Esc = menu, F11 or Alt + Enter = full screen, digit = save in that savestate slot,
special key (Ctrl by default) + digit = load it, special key + Shift = undo the last load. The game's keys are in the settings (Controls page). Mouse: the option of the game's windows under the
pointer is selected; left button = A, right button = B, side buttons: forward = Start, back = Select.
"""

import time

import numpy as np

import pyglet
pyglet.options["debug_gl"] = False     # (before pyglet.gl: it checked every OpenGL call with glGetError, a cost on the CPU and a wait for the graphics card)
from pyglet import gl
from pyglet.window import key, mouse

from .. import hub_card, hub_window
from . import achievements, adventures, battery, cheats, colours, editing, fullscreen, game, game_rules, history, inputs, japanese, language, marks, menu as port_menu, pacing, paths, pointer, progress, randomizer, rom, rules, savestates, screen, script, settings as settings_file, sound, speedrun, translation, versions, wide
from .core.ppu import NES_COLOURS
from .core.nes import NES, UP, DOWN, LEFT, RIGHT, A, B, START, SELECT
from .language import tr
from .menu_view import MenuView

MAX_FRAMES_PER_TICK = 8              # a late tick catches up at most this many frames (then the game slows down instead)
HEARD_FAST = 2                       # with the accelerator, the sound of the last frames of each tick only (the rest would be dropped)
MIN_PERIOD = 1 / 250                 # without vsync, the window does not draw more often than this
SAVE_EVERY = 2.0                     # seconds between two checks of the battery RAM
DARK_AT_MOST = 4.0                   # seconds the window of a game started by the hub waits for a picture before it shows anyway
WIDTH = 256
DIGITS = {getattr(key, f"_{n}"): n for n in range(1, 10)} | {getattr(key, f"NUM_{n}"): n for n in range(1, 10)}
PAD_REPEAT = (0.4, 0.12)             # gamepad in the menu: delay before a held direction repeats, then its period
MOUSE_BUTTONS = {mouse.LEFT: A, mouse.RIGHT: B, mouse.MOUSE5: START, mouse.MOUSE4: SELECT}    # (MOUSE5: forward side button)
CLICK_FRAMES = 4                     # a quick click holds its button at least this many frames (so that the game sees it)


class GameWindow(pyglet.window.Window):
    debug = None                         # the debug mode (--debug: debug.py)

    def __init__(self, machine, writer, logs, audio, rom_path, rom_crc, settings, us_rom=None):
        """`us_rom`: for the Japanese version, a ROM of Dragon Warrior (rom.Rom: the letters and names of the port's menu), or None."""
        size = settings["window"]
        self.japanese = versions.japanese(machine)
        super().__init__(size["width"], size["height"], caption="Dragon Quest" if self.japanese else "Dragon Warrior", resizable=True,
                         vsync=True, visible=not hub_window.waits())
        self.set_minimum_size(WIDTH, wide.HEIGHT)
        at = hub_window.place()
        if at is None:
            fullscreen.place_on_screen(self, size.get("place"))      # (where it was: its monitor for the full screen too)
        self.to_maximize = hub_window.take(self, at) and not settings["display"]["fullscreen"]          # (in the hub's place)
        self.machine, self.writer, self.audio = machine, writer, audio
        self.logs = logs                 # the adventure of each adventure log (adventures.Adventures): the savestates follow them
        self.rom_path, self.rom_crc, self.settings = rom_path, rom_crc, settings
        self.keys = key.KeyStateHandler()
        self.push_handlers(self.keys)
        self.texture = self.texture_kind = None
        self.quad = screen.Screen()       # the picture's quad and its filter shader (not `screen`: pyglet's monitor)
        self.own = screen.Screen(self.quad)                   # the NES picture's own place (the zoom moves neither the game's windows nor its battles)
        self.own_texture = pyglet.image.Texture.create(WIDTH, wide.HEIGHT, min_filter=gl.GL_NEAREST, mag_filter=gl.GL_NEAREST)
        self.zoom = 1.0                  # the "Zoom level" shown (_zoom_wanted)
        self.palettes = {"standard": NES_COLOURS, "ntsc": colours.ntsc_palette()}
        self.picture_size = None         # (columns, rows) of the picture in NES pixels
        self.picture_rect = (0, 0, self.width, self.height)    # (its place in the window: _layout)
        self.original = False            # the original (4:3) picture
        self.wide = wide.WideView(machine)
        self.pointer = pointer.for_version(machine)
        self.marks = marks.Marks(self)                        # (what the Difficulty page's options show over the enemy of a battle)
        self.marks_texture, self.marks_shown = pyglet.image.Texture.create(WIDTH, wide.HEIGHT, min_filter=gl.GL_NEAREST, mag_filter=gl.GL_NEAREST), None
        self.normal = settings_file.normal(settings)                  # the normal game (the hub's Play tab): as on a NES
        self.game_rules = game_rules.Rules(logs.path.parent)            # the adventure's own rules: difficulty, challenges
        self.game_rules.normal = self.normal
        self.rules = rules.Rules(machine, settings, self.game_rules)
        self.speedrun = speedrun.Speedrun(machine, self.game_rules)    # the adventure's timer, when it is timed
        self.speedrun.on_moment = lambda name, seconds, since: self.overlay.moment(name, f"{speedrun.clock(seconds)} (+{speedrun.clock(since)})")
        self.speedrun.on_end = lambda run: self.toast(tr("speedrun.done") % speedrun.clock(run["end"]))
        self.progress = progress.Progress(machine, paths.saves() / "progress.json")  # what the player has seen (the hub's gallery and jukebox)
        self.play_time = progress.PlayTime(paths.saves() / "play_time.json")  # the port's running time (the hub)
        self.cheats = cheats.Cheats(machine, self.rules)
        self.randomizer = randomizer.Randomizer(machine)               # the adventure's (its tables in the ROM's copy)
        self.rules.enemy_choice = self.randomizer.enemy
        self.history = history.History(machine)          # the messages and battles of the adventure played (_play; a battle replayed: self.replay)
        self.replay = None
        self.history.paused = lambda: self.replay is not None
        self.history.settings = lambda: {"game": dict(self.settings["game"]), "cheats": dict(self.settings["cheats"]),
                                         "language": self.translation.code,
                                         "challenges": [c for c in game_rules.CHALLENGES if self.game_rules.challenge_on(c)]}
        self.progress.paused = lambda: self.replay is not None
        self.progress.off = settings.get("play", {}).get("mode") == "normal"      # (the normal game: no achievement, no bonus)
        # (a cheat used in the adventure, even turned off since: its achievements give no points)
        self.progress.cheated = lambda: game_rules.cheating(self.settings) or self.game_rules.cheated()
        # an achievement unlocked: a card in the hub's look, at the bottom right (a click: its achievements in the hub)
        self.cards = hub_card.Cards(self, "famicom/dq1" if self.japanese else "nes/dq1", "DQ1F" if self.japanese else "DW1N",
                                    on_show=lambda full: self.audio.chime(sound.chime(full)) if self.audio is not None and self.machine.sound else None)
        card = lambda name, points: self.cards.push(tr("achievements.toast"), tr(f"achievements.{name}"), tr(f"achievements.{name}.desc"), points,      # noqa: E731
                                                    [a for a, _, _ in achievements.LIST].index(name))
        self.progress.on_unlock = lambda name: card(name, achievements.POINTS.get(name, 0))
        # (one unlocked before, done again in this adventure: its card dashed, no points)
        self.progress.on_again = lambda name: card(name, None)
        self.progress.on_end = self._adventure_end
        logs.on_play = self._play
        logs.on_new_quest = self._new_quest_panel
        self.new_quest = False           # the menu shown is a new game's pages (menu.build, menu.wizard)
        self.new_game = None             # a new game's pages open, the game waiting: {"a": its A, "go": None, "on" or "back"}
        self.translation = translation.Translation(machine, rom_crc, us_rom.prg if us_rom else None)    # the game's texts in the language of the settings
        self.translation.plain = self.normal
        self.japanese_logs = None        # the Japanese version: its adventure logs beside its passwords (japanese.py)
        if self.japanese:
            self.japanese_logs = japanese.Logs(machine, logs)
            self.japanese_logs.on_password_screen = self._offer_logs
            self.japanese_logs.on_new_game = self._new_quest_panel
            self.japanese_logs.on_saved = lambda n: self.toast(tr("japanese.saved") % (n + 1) if n is not None else tr("japanese.no_free_log"))
        self.other_state = None          # the console's state before the last savestate loaded (special key + Shift swaps it with the current one)
        self.combo = False               # special key + Shift pressed without a digit since: the swap happens on their release
        self.mouse_down = 0              # game buttons held with the mouse
        self.mouse_hold = {}             # game button -> frame until which a click holds it
        self.mouse_given = {}            # mouse button -> the game button its click gave (not its own: pointer.button)
        self.picture = None              # RGB array of the last picture shown (savestate thumbnails)
        self.want_picture = False
        machine.on_vblank = self._on_vblank
        self.pacer = pacing.Pacer()      # frames owed to each refresh of the screen
        self.last_tick, self.dark = time.perf_counter(), 0.0
        self.last_save_check = time.monotonic()
        self.controllers = []
        self.focused = True
        self._open_controllers()
        self.overlay = MenuView(self, *menu_font(machine, us_rom))
        self.menu = None                 # the port's menu when open (the game runs on behind it, without the player's buttons)
        self.binding = None              # action waiting for its key (Controls page)
        self.edit_mode = False           # F4: a click opens the text under it (editing.py)
        self.edit_menu = False           # the menu was opened for a text of the game: it closes with it
        self.hovered = self.hover_hint = None    # what the pointer is over in the menu; the help of a grayed line under it
        self.slot_cache = {}             # (adventure, slot) -> slot_status
        self.pad_previous = 0
        self.pad_menu_previous = False
        self.pad_repeat_at = 0.0
        self.apply_settings(save=False)
        pyglet.clock.schedule(self.tick)

    # --- settings ---

    def apply_settings(self, save=True):
        s = self.settings
        banks = list(self.machine.mapper.prg_banks)
        code = language.choose(s["language"])
        self.translation.apply(code)          # (the normal game too: its only change)
        if any(a is not b for a, b in zip(banks, self.machine.mapper.prg_banks)):
            self.randomizer.apply()                      # (another language's banks: the adventure's tables on them again)
        self.game_rules.sync(s, self.in_adventure())
        self.key_mapping = inputs.key_map(s["keys"])
        if bool(s["display"]["fullscreen"]) != self.fullscreen:            # (on the window's monitor: fullscreen.py)
            on = bool(s["display"]["fullscreen"])
            self.set_fullscreen(on, screen=fullscreen.screen_of(self) if on else None)
            fullscreen.row_above_screen(self)    # (Windows: the system's overlays, screenshots included, still open over the game)
        self.machine.sound = bool(self.audio) and s["sound"]["enabled"]
        self.machine.apu.levels = tuple(s["sound"][c] / 100 if s["sound"][f"{c}_enabled"] else 0.0 for c in settings_file.CHANNELS)
        self._set_volume()
        display = s["display"]
        self.machine.ppu.rgb = colours.adjust(self.palettes[display["palette"]], display["brightness"], display["contrast"], display["colours"])
        self._layout()
        if self.picture_size:
            self.refresh_picture()                       # (the new colours at once)
        if save:
            settings_file.save(s)
        self._refresh_menu()

    def _set_volume(self):
        """The volume of the settings; none while another window has the focus."""
        if self.audio:
            sound_settings = self.settings["sound"]
            on = sound_settings["enabled"] and self.focused
            self.audio.volume = sound_settings["volume"] / 100 if on else 0.0

    def on_activate(self):
        self.focused = True
        self._set_volume()

    def on_deactivate(self):
        self.focused = False
        self._set_volume()

    # --- input ---

    def _open_controllers(self):
        try:
            manager = pyglet.input.ControllerManager()
        except Exception:
            return
        for controller in manager.get_controllers():
            self._add_controller(controller)

        @manager.event
        def on_connect(controller):
            self._add_controller(controller)

        @manager.event
        def on_disconnect(controller):
            if controller in self.controllers:
                self.controllers.remove(controller)
        self.controller_manager = manager

    def _add_controller(self, controller):
        try:
            controller.open()
            self.controllers.append(controller)
        except Exception:
            pass

    def held_buttons(self):
        if self.menu or self.replay is not None:
            return 0, False                              # (the menu has the keys, the buttons and the mouse: the game none)
        names = [key.symbol_string(symbol) for symbol, down in self.keys.data.items() if down]
        buttons = inputs.keyboard_buttons(names, self.key_mapping)
        fast = inputs.fast_held(names, self.settings["keys"])
        for controller in self.controllers:
            buttons |= inputs.pad_buttons(controller)
            fast = fast or inputs.pad_fast(controller)
        frame = self.machine.frame
        buttons |= self.mouse_down
        for button, until in self.mouse_hold.items():
            if frame < until:
                buttons |= button
        return inputs.without_opposites(buttons), fast

    def on_key_press(self, symbol, modifiers):
        if self.menu and self.menu.edit:
            self._edit_key(symbol, modifiers)
            return True
        if self.debug and not self.menu and self.debug.key(symbol, modifiers):
            return True
        if symbol == key.F4 and not modifiers & key.MOD_ALT and not self.binding:      # (as the hub's: no notice; Alt + F4 closes the window)
            self.edit_mode = not self.edit_mode
            return True
        if self.binding:
            name = key.symbol_string(symbol)
            if symbol != key.ESCAPE and settings_file.bind_key(self.settings, self.binding, name):
                self.binding = None
                self.apply_settings()
            elif symbol == key.ESCAPE:
                self.binding = None
                self._refresh_menu()
            return True
        if (symbol in (key.LSHIFT, key.RSHIFT) and self.special_held()) or (self.is_special(symbol) and modifiers & key.MOD_SHIFT):
            self.combo = True                            # (special key + Shift: the swap on release, unless a digit comes meanwhile)
            return True
        if symbol in DIGITS:
            self.combo = False
        if symbol == key.F11 or (symbol in (key.RETURN, key.ENTER) and modifiers & key.MOD_ALT):
            self.settings["display"]["fullscreen"] = not self.fullscreen
            self.apply_settings()
            return True
        if self.replay is not None:
            if symbol == key.ESCAPE:
                self.end_replay()
            return True                                  # (a battle replayed: its own buttons only)
        if symbol == key.ESCAPE:
            if self.menu:
                self._menu_back()
            else:
                self.open_menu()
            return True                   # (Esc never closes the window: the close button or the menu does)
        if self.menu:
            self._menu_key(symbol)
            return True
        if symbol in DIGITS:
            if not self.in_adventure():
                return True                              # (no savestate outside an adventure: nothing happens, nothing shown)
            if self.special_held():
                self.load_slot(DIGITS[symbol])
            else:
                self.save_slot(DIGITS[symbol])
            return True

    def _menu_key(self, symbol):
        name = key.symbol_string(symbol)
        game_button = self.key_mapping.get(name, 0)
        if symbol == key.UP or game_button == UP:
            self.menu.move(-1)
        elif symbol == key.DOWN or game_button == DOWN:
            self.menu.move(1)
        elif symbol == key.LEFT or game_button == LEFT:
            self.menu.change(-1)                         # (in a list over the page: nothing)
        elif symbol == key.RIGHT or game_button == RIGHT:
            self.menu.change(1)
        elif symbol in (key.RETURN, key.ENTER, key.SPACE) or game_button == A:
            self.menu.activate()
        elif symbol == key.BACKSPACE or game_button == B:
            self._menu_back()
            return
        else:
            return
        self._refresh_menu()

    def _menu_back(self):
        if self.menu and not self.menu.back():
            self.resume()
        else:
            self._refresh_menu()

    def nes_point(self, x, y):
        """The NES pixel (column, row) of the game's windows under the window point (x, y), or None outside the picture."""
        left, bottom, width, height = self.picture_rect
        if self.texture is None or not (left <= x < left + width and bottom <= y < bottom + height):
            return None
        own = self.own
        return (x - own.x) * WIDTH / own.width, wide.BOTTOM - (y - own.y) * wide.HEIGHT / own.height     # (rows from the top)

    def on_mouse_motion(self, x, y, dx, dy):
        hand = self.cards.at(x, y)                       # (over an achievement's card: the hand, it opens the hub)
        if hand != getattr(self, "_hand", False):
            self._hand = hand
            self.set_mouse_cursor(self.get_system_mouse_cursor(self.CURSOR_HAND) if hand else None)
        if self.menu:
            if not self.binding:
                where = self.overlay.at(x, y)
                hint = None
                if where and where[0] == "list" and where[1] != self.menu.popup.cursor:
                    self.menu.popup.cursor = where[1]
                elif where and where[0] == "page" and not self.menu.popup:
                    item = self.menu.page.items[where[1]]
                    if item.selectable() and where[1] != self.menu.page.cursor:
                        self.menu.page.cursor = where[1]
                    elif not item.selectable():
                        hint = item.hint                 # (a grayed line: why, under the pointer)
                if where != self.hovered or hint != self.hover_hint:
                    self.hovered, self.hover_hint = where, hint
                    self._refresh_menu()
            return
        point = self.nes_point(x, y)
        if point:
            self.pointer.hover(*point)

    def on_mouse_scroll(self, x, y, scroll_x, scroll_y):
        """In the menu, the wheel over a page longer than its window shows its other lines; over a line
        of a page all in sight it goes through its values (a slider: its steps), as left / right; over a list, through its
        entries."""
        if not self.menu or self.binding or not scroll_y:
            return
        delta = 1 if scroll_y > 0 else -1
        where = self.overlay.at(x, y)
        if self.menu.popup:
            self.menu.move(-delta)
        elif self.menu.scroll(-delta):
            pass
        elif where and where[0] == "page" and self.menu.page.items[where[1]].selectable():
            self.menu.page.cursor = where[1]
            self.menu.change(delta)
        else:
            return
        self._refresh_menu()

    def on_mouse_drag(self, x, y, dx, dy, buttons, modifiers):
        self.on_mouse_motion(x, y, dx, dy)

    def on_mouse_release(self, x, y, button, modifiers):
        self.mouse_down &= ~self.mouse_given.pop(button, MOUSE_BUTTONS.get(button, 0))

    def on_text(self, text):
        if self.menu and self.menu.edit:
            self.menu.edit.type(text)
            self._refresh_menu()
            return True

    def on_mouse_press(self, x, y, button, modifiers):
        if button == mouse.LEFT and self.cards.at(x, y):          # (an achievement's card: the hub, on the game's achievements)
            self.cards.click()
            return
        if self.edit_mode and not self.binding and not (self.menu and self.menu.edit) and button == mouse.LEFT and self._edit_at(x, y):
            return
        if not self.menu:
            game_button = MOUSE_BUTTONS.get(button)
            if game_button:
                if button == mouse.LEFT:
                    point = self.nes_point(x, y)
                    if point:
                        self.pointer.hover(*point)       # (the option clicked is selected first)
                    game_button = self.mouse_given[button] = self.pointer.button(game_button)   # (Dragon Quest's title: START)
                self.mouse_down |= game_button
                self.mouse_hold[game_button] = self.machine.frame + CLICK_FRAMES
            return
        if self.binding:
            return
        if button == mouse.RIGHT:
            self._menu_back()
            return
        where = self.overlay.at(x, y)
        if where is None:
            return
        if where[0] == "outside":                        # (a click beside the list: it closes, the page has the focus again)
            self.menu.back()
        elif where[0] == "list":
            self.menu.popup.cursor = where[1]
            self.menu.activate()
        else:
            item = self.menu.page.items[where[1]]
            if not item.selectable():
                return
            self.menu.page.cursor = where[1]
            self.menu.activate()
        if self.menu:
            self._refresh_menu()

    def _poll_pad_for_menu(self):
        """The gamepad in the menu: d-pad / stick move and change, A confirms, B goes back (repeat when held)."""
        held = 0
        for controller in self.controllers:
            held |= inputs.pad_buttons(controller)
        pressed = held & ~self.pad_previous
        now = time.monotonic()
        directions = held & (UP | DOWN | LEFT | RIGHT)
        if directions and not pressed & directions and now >= self.pad_repeat_at:
            pressed |= directions
            self.pad_repeat_at = now + PAD_REPEAT[1]
        elif pressed & directions:
            self.pad_repeat_at = now + PAD_REPEAT[0]
        self.pad_previous = held
        if not pressed or self.binding:
            return
        if pressed & UP:
            self.menu.move(-1)
        elif pressed & DOWN:
            self.menu.move(1)
        elif pressed & LEFT:
            self.menu.change(-1)
        elif pressed & RIGHT:
            self.menu.change(1)
        elif pressed & A:
            self.menu.activate()
        elif pressed & B:
            self._menu_back()
            return
        if self.menu:
            self._refresh_menu()

    # --- the menu ---

    def open_menu(self, new_quest=False):
        self.new_quest = new_quest
        self.menu = port_menu.build(self, new_quest)
        self.hovered = self.hover_hint = None
        self.mouse_down, self.mouse_hold = 0, {}          # (a button held for the game is let go)
        self.pad_previous = -1 & 0xFF                # the buttons held now do not count as pressed in the menu
        self._refresh_menu()

    def resume(self):
        if self.new_quest:                           # (a new game's pages confirmed: the game goes on, to its name entry)
            self.new_quest = False
            if self.new_game:
                self.new_game["go"] = "on"
        self.menu = None
        self.binding = None
        self.keys.data.clear()
        self.pacer.reset()

    def quit(self):
        self.close()

    # --- texts changed where they show (editing.py) ---

    def _edit_at(self, x, y):
        """The edit mode's click: the text under it opened (a line of the menu; in a game, the message being written). True
        when the click was the edit mode's."""
        if self.menu:
            where = self.overlay.at(x, y)
            entries = self.menu.popup.entries if self.menu.popup else []
            label = (self.menu.page.items[where[1]].label if where and where[0] == "page" else
                     entries[where[1]][0] if where and where[0] == "list" else None)
            if not isinstance(label, str) or label not in language._english:
                return False
            code = language.current()

            def save(value):
                editing.write(code, "menus", label, value)
                language.choose(self.settings["language"])
                self.toast(tr("edit.saved"))
            self.menu.edit = port_menu.TextEdit("edit.title", editing.text(code, "menus", label) or tr(label), save)
            self._refresh_menu()
            return True
        if not self.nes_point(x, y):
            return False
        key_ = self.translation.key
        if not key_:
            self.toast(tr("edit.nothing"))
            return True
        code, own = self.translation.source(key_)        # (`own`: the ROM's text, corrected in its own language)
        if self.normal if own is not None else not editing.editable(code, "game"):
            self.toast(tr("edit.source"))
            return True

        def save(value):
            editing.write(code, "game", key_, None if value == own else value)
            translation._CACHE.pop(code, None)
            self.translation.apply(self.translation.code, force=True)
            self.randomizer.apply()
            editing.follow_pack()
            self.toast(tr("edit.saved"))
        self.open_menu()
        self.edit_menu = True
        self.menu.edit = port_menu.TextEdit("edit.title", editing.text(code, "game", key_) or own or self.translation.items[key_].english, save)
        self._refresh_menu()
        return True

    def _edit_key(self, symbol, modifiers):
        edit = self.menu.edit
        if symbol in (key.RETURN, key.ENTER) and modifiers & key.MOD_SHIFT:
            edit.key("NEWLINE")
        elif symbol in (key.RETURN, key.ENTER) or symbol == key.ESCAPE:
            self.menu.edit = None
            if symbol != key.ESCAPE:
                try:
                    edit.save(edit.text)
                except (OSError, ValueError, KeyError):
                    self.toast(tr("edit.failed"))
            if self.edit_menu:
                self.edit_menu = False
                self.resume()
                return
        else:
            names = {key.BACKSPACE: "BACKSPACE", key.DELETE: "DELETE", key.LEFT: "LEFT", key.RIGHT: "RIGHT", key.HOME: "HOME",
                     key.END: "END"}
            if symbol in names:
                edit.key(names[symbol])
        self._refresh_menu()

    def _offer_logs(self):
        """The Japanese version's password screen: the adventure logs it can continue, or the password (japanese.py)."""
        def chosen(n):
            self.japanese_logs.choose(n)
            self.resume()
        entries = [((lambda n=n, name=name: tr("japanese.log") % (n + 1, name)), (lambda n=n: chosen(n)))
                   for n, name in self.japanese_logs.held()]
        entries.append(("japanese.password", lambda: chosen(None)))
        self.open_menu()
        self.menu.popup = port_menu.Popup("japanese.continue", entries)
        self._refresh_menu()

    def _new_quest_panel(self, cpu):
        """A new game begins: between "Begin a new quest" (its log chosen) and the name entry, its pages
        one after another, on the whole screen (menu.wizard): display, sound, controls, difficulty, challenges, randomizer,
        speedrun, cheats. The game waits there, a frame at a time, until they are confirmed (then its name entry), or left from
        the first one (its title menu again, as B on the logs). The Japanese version: the same, before its name entry (japanese.py; the same experience in both), back to its title screen. A hook: True when the CPU was moved."""
        hold = self.new_game
        if hold is None:
            if self.replay is not None or self.normal:          # (the normal game: no rule to choose)
                return False
            self.new_game = hold = {"a": cpu.a, "go": None}
            settings_file.new_adventure(self.settings)          # (its pages from the defaults: what the hub keeps stays; the rules
            settings_file.save(self.settings)                   # read them as they are)
            self.open_menu(new_quest=True)
        if hold["go"] is None:
            return script.wait_here(self.machine, japanese.NEW_GAME, native=True) if self.japanese else \
                script.wait_here(self.machine, adventures.NAMING)
        self.new_game = None
        if hold["go"] == "back":
            cpu.pc = adventures.BACK_TO_MAIN
            return True
        cpu.a = hold["a"]
        return False

    def new_game_back(self):
        """Back from a new game's first page: the game's title menu (Dragon Quest: its title screen)."""
        self.menu, self.new_quest = None, False
        if self.japanese:
            self.new_game = None
            self.back_to_title()
        elif self.new_game:
            self.new_game["go"] = "back"

    def back_to_title(self):
        """The console's Reset button: the game starts again from its title screen (what was not saved is lost: the menu asked)."""
        self.machine.reset()
        self.other_state = None
        self._state_changed()

    def start_binding(self, action):
        self.binding = action
        self._refresh_menu()

    def _refresh_menu(self):
        if not self.menu:
            return
        item = self.menu.page.item
        thumbnail = None
        if item.slot:
            thumbnail = savestates.thumbnail_rgb(self.slot_status(item.slot)[1])
        prompt = tr("controls.press") if self.binding else None
        self.overlay.refresh(self.menu, thumbnail, prompt, getattr(self, "hover_hint", None))

    def toast(self, text):
        self.overlay.toast(text)

    # --- the adventure played: its rules, its end ---

    def _play(self, game, new):
        self._keep_adventure_progress()
        self.speedrun.stop()                             # (the adventure left: its timer stops, written)
        self.game_rules.play(game, new, self.settings)
        self.history.use(savestates.folder(self.rom_path) / game / "history" if game else None)     # (its own: gone with it)
        self.speedrun.play(new)
        self.progress.adventure((self.game_rules.data or {}).get("achievements"), new, self.speedrun.run() is not None)
        settings_file.save(self.settings)
        wanted = self.game_rules.randomizer()
        if wanted or self.randomizer.settings:
            self.translation.apply(self.translation.code, force=True)      # (the ROM's copy as it is: the tables drawn from it)
            self.randomizer.set(wanted)
            self.randomizer.apply()

    def _keep_adventure_progress(self):
        """What the adventure played did for the achievements, into its rules' file (progress.py)."""
        record = self.progress.adventure_record()
        if record is not None and self.game_rules.data is not None:
            self.game_rules.data["achievements"] = record
            self.game_rules.changed = True

    def _adventure_end(self):
        """The Dragonlord defeated: the "end" conditions the adventure met (its achievements)."""
        self.game_rules.finished(self.machine.ram[cheats.LEVEL])
        return achievements.ends(self.game_rules, self.machine.ram[progress.EQUIPMENT] >> 5, self.speedrun.state())

    def _permadeath(self):
        """The hero died with the permadeath challenge: the adventure is over, its logs and savestates erased."""
        self.rules.dead = False
        if self.logs.current:
            self.logs.erase(self.logs.current)
        self.other_state = None
        self.toast(tr("challenges.permadeath_end"))
        self.back_to_title()

    def _no_load(self):
        """Savestates are not loaded in an adventure with the permadeath challenge."""
        if self.game_rules.challenge_on("permadeath"):
            self.toast(tr("challenges.no_load"))
            return True
        return False

    # --- a battle replayed (the History page; history.py) ---

    def start_replay(self, battle):
        """The battle again: the console at its start (the current adventure logs kept), the buttons of each of its frames, its
        rules and language as they were; the game as it was is back at its end or with Esc."""
        state = self.history.battle_state(battle)
        if state is None or not battle.get("buttons"):
            self.toast(tr("history.battle_cannot_replayed_was_recorded"))
            return
        self.speedrun.broke("replay")
        s, kept = self.settings, battle.get("settings") or {}
        self.replay = {"buttons": list(history.frames(battle["buttons"])), "i": 0, "live": self.machine.state(),
                       "game": dict(s["game"]), "cheats": dict(s["cheats"]), "language": self.translation.code}
        s["game"].update(kept.get("game", {}))
        s["cheats"].update(kept.get("cheats", {}))
        self.rules.snapshot = {"challenges": kept.get("challenges", [])}
        self._language(kept.get("language", self.translation.code))
        self.machine.set_state(adventures.keep_logs(history.decode(state), self.machine.prg_ram))
        self.progress.loaded()
        self.menu = None
        self._reset_view()
        self.toast(tr("history.replaying"))

    def end_replay(self):
        r, self.replay = self.replay, None
        if r is None:
            return
        self.settings["game"].update(r["game"])
        self.settings["cheats"].update(r["cheats"])
        self.rules.snapshot = None
        self._language(r["language"])
        self.machine.set_state(r["live"])
        self.progress.loaded()
        self._reset_view()
        self.toast(tr("history.end_battle"))

    def _language(self, code):
        if code != self.translation.code:
            self.translation.apply(code, force=True)
            self.randomizer.apply()

    def _reset_view(self):
        if self.audio:
            self.audio.keep_newest(0)
        self.wide.reset()
        self.pointer.reset()
        self.marks.reset()
        self.pacer.reset()

    # --- savestates ---

    def in_adventure(self):
        """An adventure is played (a log continued or a new quest begun, its map loaded): the only time there are savestates."""
        return bool(self.logs.current) and bool(self.machine.ram[wide.MAP_NUMBER])

    def slot_path(self, n):
        """Slot n of the adventure played."""
        return savestates.slot_path(self.rom_path, n, self.logs.current)

    def savestates_title(self):
        """The savestates page's title: the hero of the adventure whose savestates they are."""
        name = self.logs.hero_played()
        return tr("savestates.of") % name if name else tr("menu.savestates")

    def slot_status(self, n):
        """(text shown for the slot, its document or None)."""
        cache = (self.logs.current, n)
        if cache not in self.slot_cache:
            try:
                document = savestates.read(self.slot_path(n))
            except ValueError:
                self.slot_cache[cache] = (tr("savestates.unreadable"), None)
            else:
                if document is None:
                    self.slot_cache[cache] = (tr("savestates.empty"), None)
                else:
                    pattern = "%d/%m/%y %H:%M" if language.current().startswith("fr") else "%y-%m-%d %H:%M"
                    self.slot_cache[cache] = (time.strftime(pattern, time.localtime(document["time"])), document)
        return self.slot_cache[cache]

    def save_slot(self, n):
        if not self.in_adventure():
            return
        picture = self.wide.nes_picture(clip=self.original) if self.picture is not None else None
        try:
            savestates.save(self.slot_path(n), self.machine, self.rom_crc, picture, self.logs.current)
        except OSError:
            self.overlay.toast(tr("savestates.save_error") % n)
            return
        self.slot_cache.pop((self.logs.current, n), None)
        self.overlay.toast(tr("savestates.saved") % n)

    def load_slot(self, n):
        if not self.in_adventure() or self._no_load():
            return
        before = self.machine.state()
        try:
            loaded = savestates.load(self.slot_path(n), self.machine, self.rom_crc)
        except ValueError:
            self.overlay.toast(tr("savestates.error") % n)
            return
        if not loaded:
            self.overlay.toast(tr("savestates.is_empty") % n)
            return
        self.other_state = before
        self.speedrun.broke("savestate")
        self.progress.loaded()
        self._state_changed()
        self.overlay.toast(tr("savestates.loaded") % n)

    def is_special(self, symbol):
        """The key is one of the "Special key"s (Ctrl by default): with a digit, it loads a savestate; with Shift, it undoes the last load."""
        return key.symbol_string(symbol) in self.settings["keys"]["special"]

    def special_held(self):
        return any(down and self.is_special(symbol) for symbol, down in self.keys.data.items())

    def on_key_release(self, symbol, modifiers):
        if (symbol in (key.LSHIFT, key.RSHIFT) or self.is_special(symbol)) and self.combo:
            self.combo = False
            if not self.menu:
                self.undo_load()

    def undo_load(self):
        """Special key + Shift (as in dq456): the console as it was before the last savestate loaded (the current adventure logs kept);
        again, back to the state left: the two states swap. Nothing loaded yet: nothing happens."""
        if self.other_state is None or self._no_load():
            return
        current = self.machine.state()
        self.machine.set_state(adventures.keep_logs(self.other_state, self.machine.prg_ram))
        self.progress.loaded()
        self.other_state = current
        self.speedrun.broke("savestate")
        self._state_changed()
        self.overlay.toast(tr("savestates.undone"))

    def _state_changed(self):
        if self.audio:
            self.audio.keep_newest(0)
        self.wide.reset()
        self.pointer.reset()
        self.marks.reset()
        self.save_battery()
        if self.menu:
            self.resume()

    def delete_slot(self, n):
        if not self.in_adventure():
            return
        if savestates.delete(self.slot_path(n)):
            self.overlay.toast(tr("savestates.deleted") % n)
        self.slot_cache.pop((self.logs.current, n), None)

    def save_battery(self):
        """The battery RAM written when it changed, then the adventures of its logs followed: the savestates of an adventure no log
        holds any more go (as in dq456). What the player has seen, when it grew. Not during a battle replayed (its state is
        another moment's). The play time."""
        try:
            self.play_time.save()
        except OSError:
            pass
        if self.replay is not None:
            return
        try:                                             # (a file that cannot be written now: tried again at the next check;
            self.writer.flush()                          # the game never stops on it)
            if self.logs.follow():
                savestates.prune(self.rom_path, savestates.kept(self.rom_path, settings_file.saves_mode(self.settings), self.logs))
            self.progress.save()
            self._keep_adventure_progress()
            self.speedrun.keep(self.logs.hero_played())
            self.game_rules.save()
            self.history.save()
        except OSError:
            pass                                         # (seen again at the next check)

    # --- running the game ---

    def tick(self, dt):
        """Once per refresh of the screen: the frames owed (pacing.py), then the drawing (its flip waits for the screen's vsync)."""
        pad_menu = any(inputs.pad_menu(c) for c in self.controllers)
        if pad_menu and not self.pad_menu_previous and not self.new_quest:     # (a new game's pages: only their Confirm closes them)
            if self.menu:
                self.resume()
            else:
                self.open_menu()
        self.pad_menu_previous = pad_menu
        if self.menu:
            self._poll_pad_for_menu()
        self._run_frames(dt)                             # (the menu never pauses the game)
        self.play_time.add(dt)
        self.speedrun.tick(dt)                           # (real time: the menu, the waits, all of it)
        self.speedrun.follow(self.settings, game_rules.cheating(self.settings) or self.game_rules.cheated())
        self.speedrun.reach(self.progress.mine)
        self.draw(dt)
        self.dark += dt
        if not self.visible and (self.dark > DARK_AT_MOST or (self.picture != self.picture[0, 0]).any()):       # (started by the hub, whose loading screen went on until this first picture)
            self.set_visible(True)
            if self.to_maximize:
                self.maximize()
            self.activate()
        now = time.perf_counter()
        if now - self.last_tick < MIN_PERIOD:          # (no vsync: not more than 250 drawings per second)
            time.sleep(MIN_PERIOD - (now - self.last_tick))
            now = time.perf_counter()
        self.last_tick = now
        if time.monotonic() - self.last_save_check >= SAVE_EVERY:
            self.last_save_check = time.monotonic()
            self.save_battery()

    def _run_frames(self, dt):
        buttons, fast = self.held_buttons()
        battle = self.settings["speed"]["battle"] if self.history.battle is not None else 1       # (Battle speed: its battles faster)
        speed = self.settings["speed"]["accelerator"] if fast else battle
        if self.normal:                                  # (the normal game: the console's speed)
            fast, speed = False, 1
        if speed > 1:                                    # (the speedrun's rules: the game's own speed)
            self.speedrun.broke("accelerator" if fast else "battle_speed")
        if self.debug:
            speed *= self.debug.speed
        fast = fast or speed > 1
        frames = self.pacer.frames(dt, speed)
        sounding = self.audio is not None and self.machine.sound
        factor = 1.0
        if sounding and not fast:
            level = self.audio.buffered()
            factor = sound.stretch(level)                 # (the sound card's clock and the screen's drift apart: the sound follows)
            if level < sound.EMPTY:
                frames += 1
            elif level > sound.FULL and frames:
                frames -= 1
        frames = min(frames, MAX_FRAMES_PER_TICK)
        if self.debug:
            frames = self.debug.gate(frames)             # (its commands; paused: the frames asked for)
        self.machine.buttons = buttons
        for i in range(frames):
            self.want_picture = i == frames - 1
            self.machine.heard = not fast or i >= frames - HEARD_FAST
            if self.replay is not None:                  # (a battle replayed: the buttons of each of its frames)
                r = self.replay
                if r["i"] >= len(r["buttons"]):
                    self.end_replay()
                    break
                self.machine.buttons = r["buttons"][r["i"]]
                r["i"] += 1
            self.machine.run_frame()
            if self.replay is None:
                self.history.frame(self.machine.buttons)
            self.rules.frame()
            self.progress.frame()
            if self.logs.current and self.machine.ram[wide.MAP_NUMBER] and self.replay is None:
                self.game_rules.tick(1 / 60)
            if self.rules.dead:
                self._permadeath()
                break
            if sounding and self.machine.audio is not None:
                self.audio.push(self.machine.audio, factor)
        if sounding and fast:
            self.audio.keep_newest(sound.HIGH)

    def _on_vblank(self):
        if self.want_picture:
            self.refresh_picture()

    def refresh_picture(self):
        """The picture of the console's current state, as shown: the extended picture or the original one (both drawn by
        wide.py: the map in the top and bottom 8 lines when they are shown)."""
        if self.zoom != self._zoom_wanted():
            self._layout()                               # (which comes back here for a picture of another size)
        self.picture = self.wide.picture(*self.picture_size, original=self.original, apart=self.zoom != 1.0)
        self._show(self.picture, self.texture)
        if self.wide.windows is not None:
            self._show(self.wide.windows, self.own_texture)

    def _zoom_wanted(self):
        """The player's "Zoom level", where the screen shows the map all around."""
        display = self.settings["display"]
        return display["zoom"] if display["picture"] == "extended" and self.wide.shows_map() else 1.0

    @staticmethod
    def _show(picture, texture):
        shown = np.ascontiguousarray(picture)
        if shown.shape[:2] != (texture.height, texture.width):
            return                                       # (made before a change of size: the next frame comes)
        data = pyglet.image.ImageData(shown.shape[1], shown.shape[0], "RGBA"[:shown.shape[2]], shown.tobytes(), pitch=-shown.shape[1] * shown.shape[2])
        texture.blit_into(data, 0, 0, 0)

    # --- drawing ---

    def _layout(self):
        """Size of a NES pixel in the window, size of the picture in NES pixels, its place in the window (see `wide.layout`)."""
        width, height = self.width, self.height          # (window units: pyglet's projection; the viewport follows the framebuffer)
        display = self.settings["display"]
        self.zoom = self._zoom_wanted()
        pixel, aspect, columns, rows = wide.layout(width, height, display, self.zoom)
        kind = (columns, rows, display["picture"])
        if self.texture_kind != kind:                    # (read pixel by pixel by the filter shader: screen.py)
            self.texture = pyglet.image.Texture.create(columns, rows, min_filter=gl.GL_NEAREST, mag_filter=gl.GL_NEAREST)
            self.texture_kind, self.picture_size, self.original = kind, (columns, rows), display["picture"] == "original"
            self.refresh_picture()

        def place(pixel, aspect, columns, rows):         # (in the middle, on the window's pixels)
            width_shown, height_shown = columns * aspect * pixel, rows * pixel
            return (width - width_shown) // 2, (height - height_shown) // 2, width_shown, height_shown
        self.picture_rect = place(pixel, aspect, columns, rows)
        self.quad.place(*self.picture_rect)
        self.own.place(*place(*wide.layout(width, height, dict(display, picture="original"))))

    def on_resize(self, width, height):
        fullscreen.keep_row_above(self)
        super().on_resize(width, height)
        self._layout()
        self.overlay.reset_layout()
        self._refresh_menu()

    def on_draw(self):
        gl.glClearColor(0, 0, 0, 1)
        self.clear()
        self.quad.draw(self.texture, self.settings["display"]["filter"], self.get_pixel_ratio())
        if self.wide.windows is not None:
            self.own.draw(self.own_texture, self.settings["display"]["filter"], self.get_pixel_ratio())
        over = self.marks.picture()
        if over is not None:
            if over is not self.marks_shown:
                self._show(over, self.marks_texture)
                self.marks_shown = over
            self.own.draw(self.marks_texture, self.settings["display"]["filter"], self.get_pixel_ratio())
        run = self.speedrun.run()
        if run and self.logs.current and not self.menu:  # (the speedrun option: always, at the picture's top left)
            x, y, w, h = self.picture_rect
            self.overlay.draw_timer(speedrun.clock(run["time"] if run.get("end") is None else run["end"]), run.get("end") is not None, x, y + h)
        if self.menu:
            self.overlay.draw()
        self.overlay.draw_toast(in_menu=bool(self.menu))
        self.cards.draw()
        if self.debug:
            self.debug.draw()

    def on_close(self):
        self.end_replay()                                # (the game as it was: the battery written from it)
        self.speedrun.stop()
        self.save_battery()
        try:
            self.play_time.save(force=True)
        except OSError:
            pass
        if not self.fullscreen:                         # (the window's size and place, for the next session)
            self.settings["window"] = {"width": int(self.width), "height": int(self.height), "place": [int(v) for v in self.get_location()]}
        else:                                           # (full screen: the next session opens on the same monitor)
            screen, size = self.screen, self.settings["window"]
            size["place"] = [int(screen.x + max(0, screen.width - size["width"]) // 2), int(screen.y + max(0, screen.height - size["height"]) // 2)]
        settings_file.save(self.settings)
        if self.audio:
            self.audio.close()
        super().on_close()


def menu_font(machine, us_rom=None):
    """(tiles, extra) of the port's menu: the game's font (CHR bank game.FONT_BANK); for the Japanese version, Dragon Warrior's
    when its ROM is there (else letters drawn by font.py in the Japanese game's own windows), and the Japanese game's kana (its heroes' names)."""
    if not versions.japanese(machine):
        return machine.ppu.tiles[game.FONT_BANK * 256:(game.FONT_BANK + 1) * 256], None
    from .core.ppu import decode_tiles
    from .font import drawn_tiles
    tiles = decode_tiles(us_rom.chr)[game.FONT_BANK * 256:(game.FONT_BANK + 1) * 256] if us_rom else drawn_tiles(game.FONT)
    kana = machine.ppu.tiles[japanese.FONT_BANK * 256:(japanese.FONT_BANK + 1) * 256]
    if not us_rom:
        for side, tile in japanese.FRAME.items():
            tiles[game.FRAME[side]] = kana[tile]
    return tiles, {char: kana[tile] != 0 for char, tile in japanese.GLYPHS.items() if not char.isdigit() and char != " "}


def run(rom_path, game_rom, chosen=None, debugging=False):
    """`chosen`: the language asked on the command line (the hub's game sheet), or None; `debugging`: the debug mode."""
    settings = settings_file.load()
    machine = NES(game_rom)
    jp = versions.japanese(machine)
    paths.GAME = paths.JAPANESE if jp else paths.US          # (each game its own saves)
    language.only(language.JAPANESE if jp else None)         # (the Japanese version: in Japanese, menus included)
    if chosen and not jp:
        settings["language"] = chosen.lower()                # (the game sheet's: kept as if chosen in the menu)
    language.choose(settings["language"])
    game.install_idle_skip(machine)
    game.install_text_speed(machine, lambda: settings["display"]["text_speed"])
    if not settings_file.normal(settings):          # (the normal game asks its message speed, as the NES did)
        game.install_no_speed_window(machine)
    us_path = paths.companion(rom_path, versions.US_VERSIONS) if jp else None     # (the letters of the port's menu)
    us_rom = rom.load(us_path) if us_path else None
    cartridge = bytearray(battery.SIZE) if jp else machine.prg_ram               # (the Japanese version's logs: japanese.py)
    mode = settings_file.saves_mode(settings)          # (each game mode, timed or not, its own saves)
    save_path = paths.battery_file(rom_path, mode)
    battery.load(save_path, cartridge)
    writer = battery.Writer(save_path, cartridge)
    logs = adventures.Adventures(machine, savestates.logs_file(rom_path, mode), cartridge if jp else None,
                                 japanese.hero_text if jp else None)
    if not jp and mode == "enhanced":                   # (the savestates of before the logs: the enhanced game's)
        savestates.sort_by_game(rom_path, logs)
    savestates.prune(rom_path, savestates.kept(rom_path, mode, logs))
    window = GameWindow(machine, writer, logs, sound.open_output(), rom_path, game_rom.crc, settings, us_rom)
    if debugging:
        from . import debug
        window.debug = debug.Debug(window)
        window.progress.off = True                       # (no achievement, nothing noted)
    try:
        pyglet.app.run(None)                    # (the window draws itself in tick, once per refresh)
    finally:
        try:
            writer.flush()
        except OSError as error:
            print(f"The battery save could not be written: {error}")
