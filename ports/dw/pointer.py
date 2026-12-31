"""The mouse pointer over the game's selection windows (commands, yes / no, lists, shops, name entry...): the option under the pointer
becomes the game's selected option, as if the player had moved the cursor there.

The game waits for a choice in its routine WndGetButtons (a loop: wait for the next frame, draw the blinking cursor, read the pad);
a hook at its start tells that a selection window is waiting. Its options are where the game's cursor goes: from the cursor's home
position in the window, 2 tile rows per row, the window's column width per column (the name entry's bottom row has BACK and END
only). The move is made by the port in the loop, right after the frame's PPU updates and before the cursor is drawn: the old cursor
tile is blanked in the name table (as the game's WndClearCursor does), the game's column, row and cursor position are set, and the
cursor shows at once (FrameCounter = 5, as the game's WndUpdateCrsrPos does).

The Japanese version (Dragon Quest) has other code for the same windows
(JapanesePointer): they wait in its window_chooser, the name entry in its start_new, the password's letters in its start_pw
(both copied into the RAM, the same cursor); its title screen chooses START or CONTINUE and the message speed (a click on START
or CONTINUE: START, as its pad), where Dragon Warrior has windows.
"""

from . import japanese, script
from .core.nes import A, START

# Game code and data (Dragon Warrior (USA), PRG0; names of the community disassembly). The selection routines are in bank 1.
SELECT_BANK = 1
WND_GET_BUTTONS = 0xA8ED                 # its loop: JSR WaitForNMI, then (AFTER_FRAME) JSR UpdateCursorGFX, then the pad
AFTER_FRAME = 0xA8F0
SCROLL_X, ACTIVE_NAME_TABLE, SCROLL_Y = 0x05, 0x06, 0x07
FRAME_COUNTER = 0x4F
WND_COL_POS, WND_ROW_POS, WND_COL, WND_ROW = 0x97, 0x98, 0xD8, 0xD9
# in the cartridge RAM ($6000-$7FFF):
WINDOW_TYPE, WND_WIDTH, WND_HEIGHT, WND_COLUMNS, WND_CURSOR_HOME = 0x64DC, 0x64E3, 0x64E5, 0x64E7, 0x64EB
WND_CURSOR_X, WND_CURSOR_Y, WND_SEL_NUM_COLS = 0x64F2, 0x64F3, 0x6506
WND_ALPHABET, ALPHABET_BOTTOM, ALPHABET_BACK, ALPHABET_END = 0x0B, 5, 6, 9
WND_SPELL1 = 0x05                        # (never used by the game: its cursor moves its own way)
BLANK_TILE = 0x5F


class Pointer:
    def __init__(self, machine):
        self.machine = machine
        self.waiting = -10                   # frame when the game last waited for a choice
        self.target = None                   # (column, row) the cursor goes to at the next loop
        script.chain(machine, WND_GET_BUTTONS, self._game_waits, bank=SELECT_BANK)
        script.chain(machine, AFTER_FRAME, self._move_cursor, bank=SELECT_BANK)

    def _cart(self, address):
        return self.machine.prg_ram[address - 0x6000]

    def _game_waits(self, cpu):
        self.waiting = self.machine.frame
        return False

    # --- the options ---

    def options(self):
        """The options of the selection window waiting for a choice: [((left, top, right, bottom) in NES pixels, column, row)];
        [] when none waits."""
        if self.machine.frame - self.waiting > 2 or self._cart(WINDOW_TYPE) == WND_SPELL1:
            return []
        ram = self.machine.ram
        home, spacing = self._cart(WND_CURSOR_HOME), self._cart(WND_COLUMNS) & 0x0F
        columns = self._cart(WND_SEL_NUM_COLS) if self._cart(WND_COLUMNS) else 1
        rows = max(0, (self._cart(WND_HEIGHT) - 3) // 2 + 1)
        width = spacing if columns > 1 else max(1, self._cart(WND_WIDTH) - (home & 0x0F) - 1)
        alphabet = self._cart(WINDOW_TYPE) == WND_ALPHABET
        found = []
        for row in range(rows):
            for column in range(columns):
                if alphabet and row == ALPHABET_BOTTOM and column > ALPHABET_BACK and column != ALPHABET_END:
                    continue                 # (the bottom row: BACK spans 3 columns, END 2)
                tiles = width * (3 if alphabet and row == ALPHABET_BOTTOM and column == ALPHABET_BACK else
                                 2 if alphabet and row == ALPHABET_BOTTOM else 1)
                x = ram[WND_COL_POS] + (home & 0x0F) + column * spacing
                y = ram[WND_ROW_POS] + (home >> 4) + 2 * row
                right = min(x + tiles, ram[WND_COL_POS] + self._cart(WND_WIDTH) - 1)      # (not over the window's frame)
                found.append(((x * 8, y * 8 - 4, right * 8, y * 8 + 12), column, row))
        return found

    def chosen(self):
        """The option the cursor is on, in the selection window waiting for a choice: (the window's type, column, row, the window's
        left edge in NES pixels), or None."""
        options = self.options()
        return (self._cart(WINDOW_TYPE), self.machine.ram[WND_COL], self.machine.ram[WND_ROW], options[0][0][0] - 16) if options else None

    def option_at(self, x, y):
        """The option under the NES pixel (x, y): (column, row), or None."""
        for (left, top, right, bottom), column, row in self.options():
            if left <= x < right and top <= y < bottom:
                return column, row
        return None

    def hover(self, x, y):
        """The pointer is at the NES pixel (x, y): the option under it becomes the selected one. -> True if there is one."""
        option = self.option_at(x, y)
        if option and option != (self.machine.ram[WND_COL], self.machine.ram[WND_ROW]):
            self.target = option
        return option is not None

    # --- the move, in the game's loop ---

    def _tile_address(self, x, y):
        """Name table address of the screen tile (x, y), as the game's WndCalcPPUAddr computes it."""
        ram = self.machine.ram
        high = 0x20 | ((ram[ACTIVE_NAME_TABLE] << 2) & 0x04)
        pixel_x = x * 8 + ram[SCROLL_X]
        if pixel_x > 0xFF:
            high ^= 0x04
        tile_y = (ram[SCROLL_Y] >> 3) + y
        if tile_y >= 30:
            tile_y -= 30
        return (high << 8) + tile_y * 32 + ((pixel_x & 0xFF) >> 3)

    def _move_cursor(self, cpu):
        target, self.target = self.target, None
        if not target or target not in [(c, r) for _, c, r in self.options()]:
            return False
        ram, cart = self.machine.ram, self.machine.prg_ram
        old = (ram[WND_COL_POS] + self._cart(WND_CURSOR_X), ram[WND_ROW_POS] + self._cart(WND_CURSOR_Y))
        self.machine.ppu.vram_write(self._tile_address(*old), BLANK_TILE)
        column, row = target
        home = self._cart(WND_CURSOR_HOME)
        ram[WND_COL], ram[WND_ROW] = column, row
        cart[WND_CURSOR_X - 0x6000] = (home & 0x0F) + column * (self._cart(WND_COLUMNS) & 0x0F)
        cart[WND_CURSOR_Y - 0x6000] = (home >> 4) + 2 * row
        ram[FRAME_COUNTER] = 5
        return False

    def button(self, button):
        """The game's button a click gives (the left one: A) where the pointer was last."""
        return button

    def reset(self):
        self.waiting, self.target = -10, None


# --- the Japanese version (names of the community disassembly of Dragon Quest, segaloco/dq1disasm) ---
JP_CHOOSER_WAIT = 0xC627                 # window_chooser's loop, after JSR ppu_nmi_wait and window_chooser_blank (the cursor blanked)
JP_COL, JP_ROW = 0x97, 0x98              # window_block_col (name table column, 0-63), window_block_count (row, 0-29): the cursor
JP_ROWS, JP_COLUMN, JP_CHOSEN = 0xD7, 0xD8, 0xD9     # window_choice (the rows while it waits), window_column, window_row
JP_START, JP_CENTRE = 0x9D, 0x9E         # window_start_pos (the cursor's home column), window_block_width (the talk window's centre row)
JP_ONE, JP_TALK = 0xFF, 5                # window_column: one column; the talk directions (up 0, right 1, down 2, left 3)
JP_WINDOWS, JP_WINDOW_SIZE, JP_WIDTH = 0x827F, 7, 5   # tbl_windows (mirror, text, x, y, width, height); its id under the call
JP_COLUMN_STEP = 6                       # the two-column windows: the second column 6 tiles to the right
JP_NAME_LOOP = 0x0425                    # start_new_check_ctrl in the RAM (start_new: japanese.NAME_ENTRY)
JP_NAME_X, JP_NAME_Y = 0x8E, 0x8F        # sprite_char_x, sprite_char_y: the cursor (name table column and row)
JP_NAME_COLUMNS, JP_NAME_ROWS = range(7, 27, 2), range(13, 25, 2)
JP_NAME_HOLES = {(19, 17), (23, 17), (19, 21), (23, 21), (21, 23), (25, 23)}     # (start_new_poscheck; the bottom row's commands)
JP_NAME_COMMANDS = {(19, 23), (23, 23)}  # もどる, おわり: 3 letters each
JP_PW_ROWS = range(13, 27, 2)            # start_pw: the same cursor, a row more (TBL_ROW_MAX); its bottom row's commands
JP_PW_HOLES, JP_PW_COMMANDS = {(17, 25), (21, 25), (25, 25)}, {(15, 25), (19, 25), (23, 25)}   # もどる, すすむ, おわり


class JapanesePointer(Pointer):
    def __init__(self, machine):
        self.machine = machine
        self.waiting, self.target, self.mode, self.window, self.over = -10, None, None, None, None
        script.chain(machine, JP_CHOOSER_WAIT, self._chooser_waits, native=True)
        script.chain(machine, JP_NAME_LOOP, self._name_waits, native=True)
        script.chain(machine, japanese.PW_LOOP, self._password_waits, native=True)
        script.chain(machine, japanese.TITLE_LOOP, self._title_waits, native=True)
        self.start_pw = bytes(machine.ppu.chr_rom[japanese.START_PW_CHR:japanese.START_PW_CHR + japanese.SIGNATURE])

    def _chooser_waits(self, cpu):
        self.waiting, self.mode = self.machine.frame, "window"
        self.window = self.machine.ram[0x100 + ((cpu.s + 3) & 0xFF)]       # (window_function's: pushed before its call)
        self._move_window()
        return False

    def _name_waits(self, cpu):
        ram = self.machine.ram
        if bytes(ram[japanese.NAME_ENTRY:japanese.NAME_ENTRY + len(japanese.NAME_SIGNATURE)]) != japanese.NAME_SIGNATURE:
            return False
        self.waiting, self.mode = self.machine.frame, "name"
        self._move_name()
        return False

    def _password_waits(self, cpu):
        if bytes(self.machine.ram[japanese.START_PW:japanese.START_PW + japanese.SIGNATURE]) != self.start_pw:
            return False
        self.waiting, self.mode = self.machine.frame, "password"
        self._move_name()
        return False

    def _title_waits(self, cpu):
        if not japanese.title_shown(self.machine):
            return False
        self.waiting, self.mode = self.machine.frame, "title"
        self._move_title()
        return False

    def _screen(self, column, row, tiles):
        """(left, top, right, bottom) in NES pixels of `tiles` tiles from the name table's (column, row); None off the screen."""
        sx, sy = self.machine.ppu.scroll()
        x, y = (column * 8 - sx) % 512, (row * 8 - sy) % 240
        return (x, y - 4, min(x + tiles * 8, 256), y + 12) if x < 256 else None

    def _places(self):
        """[((column, row) of the cursor, tiles, (column, row) of the option)] of the window waiting."""
        ram, table = self.machine.ram, self.machine.mapper.prg_slots[0]      # ($8000-$BFFF)
        if self.mode in ("name", "password"):
            rows, holes, commands = (JP_NAME_ROWS, JP_NAME_HOLES, JP_NAME_COMMANDS) if self.mode == "name" else \
                (JP_PW_ROWS, JP_PW_HOLES, JP_PW_COMMANDS)
            return [((x, y), 4 if (x, y) in commands else 2, (x, y)) for y in rows for x in JP_NAME_COLUMNS if (x, y) not in holes]
        if self.mode == "title":
            found = [((11, y), tiles, (11, y)) for y, tiles in japanese.TITLE_STARTS.items()]
            if ram[japanese.TITLE_LEFT]:                     # (the message speed shown: the normal game)
                found += [((x, japanese.TITLE_SPEED_ROW), tiles, (x, japanese.TITLE_SPEED_ROW))
                          for x, (_, tiles) in japanese.TITLE_SPEEDS.items()]
            return found
        column, row, rows = ram[JP_COLUMN], ram[JP_CHOSEN], ram[JP_ROWS]
        if column == JP_TALK:
            start, centre = ram[JP_START], ram[JP_CENTRE]
            return [((start, (centre - 2) % 30), 3, (5, 0)), ((start + 2, centre), 4, (5, 1)),       # (the cursor and
                    ((start, (centre + 2) % 30), 4, (5, 2)), ((start - 2, centre), 3, (5, 3))]       # the direction's letters)
        right = ram[JP_START] + table[(JP_WINDOWS & 0x3FFF) + JP_WINDOW_SIZE * (self.window or 0) + JP_WIDTH] - 2
        first = ram[JP_COL] - (JP_COLUMN_STEP if column == 1 else 0)
        columns = (0, 1) if column in (0, 1) else (JP_ONE,)
        found = []
        for r in range(rows):
            y = (ram[JP_ROW] + 2 * (r - row)) % 30
            for c in columns:
                x = first + (JP_COLUMN_STEP if c == 1 else 0)
                end = x + JP_COLUMN_STEP if c == 0 else right
                found.append(((x & 0x3F, y), max(1, end - x), (c, r)))
        return found

    def chosen(self):
        options, column = self.options() if self.mode == "window" else None, self.machine.ram[JP_COLUMN]
        return (self.window, column if column < 2 else 0, self.machine.ram[JP_CHOSEN], options[0][0][0] - 16) if options else None

    def options(self):
        if self.machine.frame - self.waiting > 2:
            return []
        found = []
        for (x, y), tiles, option in self._places():
            rect = self._screen(x, y, tiles)
            if rect:
                found.append((rect, *option))
        return found

    def hover(self, x, y):
        option = self.option_at(x, y)
        ram = self.machine.ram
        self.over = option
        now = (ram[JP_NAME_X], ram[JP_NAME_Y]) if self.mode in ("name", "password") else \
            (11, ram[japanese.TITLE_ROW]) if self.mode == "title" and option and option[1] != japanese.TITLE_SPEED_ROW else \
            (ram[japanese.TITLE_SPEED_X], japanese.TITLE_SPEED_ROW) if self.mode == "title" else \
            ((JP_TALK if ram[JP_COLUMN] == JP_TALK else ram[JP_COLUMN] if ram[JP_COLUMN] != JP_ONE else JP_ONE), ram[JP_CHOSEN])
        if option and option != now:
            self.target = option
        return option is not None

    def _move_window(self):
        target, self.target = self.target, None
        places = {option: place for place, _, option in self._places()} if target else {}
        if target not in places:
            return
        ram = self.machine.ram
        column, row = target
        if column != JP_ONE:
            ram[JP_COLUMN] = column if column != JP_TALK else JP_TALK
        ram[JP_CHOSEN] = row
        ram[JP_COL], ram[JP_ROW] = places[target][0] & 0x3F, places[target][1]
        ram[FRAME_COUNTER] = 0                   # (the cursor shows at once at its new place: the loop's @cont)

    def _move_name(self):
        target, self.target = self.target, None
        if not target or target not in {option for _, _, option in self._places()}:
            return
        ram = self.machine.ram
        self.machine.ppu.vram_write(0x2000 + ram[JP_NAME_Y] * 32 + ram[JP_NAME_X], BLANK_TILE)   # (start_new_charinit's)
        ram[JP_NAME_X], ram[JP_NAME_Y] = target
        ram[FRAME_COUNTER] = 0

    def _move_title(self):
        target, self.target = self.target, None
        if not target or target not in {option for _, _, option in self._places()}:
            return
        ram, write = self.machine.ram, self.machine.ppu.vram_write
        x, y = target
        if y == japanese.TITLE_SPEED_ROW:                    # (title's arrow_hide_msg_speed, then arrow_show_msg_speed)
            write(0x2000 + y * 32 + ram[japanese.TITLE_SPEED_X], BLANK_TILE)
            ram[japanese.TITLE_SPEED_X], ram[japanese.MESSAGE_SPEED] = x, japanese.TITLE_SPEEDS[x][0]
        else:                                                # (arrow_hide_start_type, arrow_show_start_type)
            write(0x2000 + ram[japanese.TITLE_ROW] * 32 + x, BLANK_TILE)
            ram[japanese.TITLE_ROW] = y
        write(0x2000 + y * 32 + x, japanese.TITLE_ARROW)

    def button(self, button):
        if button == A and self.mode == "title" and self.machine.frame - self.waiting <= 2 and self.over \
                and self.over[1] in japanese.TITLE_STARTS:
            return START                                     # (START or CONTINUE clicked: chosen, as START does)
        return button

    def reset(self):
        self.waiting, self.target, self.mode, self.over = -10, None, None, None


def for_version(machine):
    """The pointer of the version played."""
    from . import versions
    return JapanesePointer(machine) if versions.japanese(machine) else Pointer(machine)
