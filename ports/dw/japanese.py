"""The Japanese version (Dragon Quest, 1986), played as a game of its own (its own section in the hub, its
own adventures). It has no battery: its game is saved as a password the king gives, and continued from a password. The port
gives it adventure logs too, so that its adventures have savestates, rules and achievements of their own and are continued
without a password: 3 logs, kept as the US game keeps its own (the same 32 bytes, the same 10 copies with their CRC, so
adventures.py follows them), in the port's file of this ROM (data/saves/<ROM name>.sav; the game never reads it).

- CONTINUE: when the game opens its password screen and a log holds an adventure, the port's menu offers the logs (or the
  password, as the game asks: `on_password_screen`). A log chosen is loaded where the game waits for the password's letters:
  the hero written in the memory as a right password does (a log keeps more than a password: every flag, the HP and MP), then
  the password screen ends as after a right password.
- The king's password: the adventure is also saved in its log: the one it was continued from, else the first free one (none
  free: the password only).
- A new game, or a password's: a new adventure, in no log until the king saves it; a new game's pages before its name entry.
- What was corrected of its texts (the "game" of languages/ja-jp.json, the hub's translator): given to the game as it reads
  them, in the port's copy (`Corrections`).

Addresses of the Japanese program (names of the community disassembly of Dragon Quest, segaloco/dq1disasm; hooks listed in CLAUDE.md).
"""

from . import adventures, script, versions

START_PW_CHR = 0x625F                 # start_pw in the CHR ROM (bank 3), copied to $0360 when the player chooses CONTINUE
START_PW, PW_LOOP = 0x0360, 0x0384    # its start; the top of its loop (start_pw_check_ctrl: the stack as at its start)
SIGNATURE = 9                         # bytes of start_pw that tell it is in the RAM (other code is copied there at other times)
START_ROOM, AFTER_START_ROOM = 0xC880, 0xC883     # JSR game_set_start_room (stats, HP and MP, the throne room), and after it
NEW_GAME = 0xC806                     # START chosen on the title screen, before the name entry's screen is drawn
NAME_ENTRY = 0x0400                   # start_new (a new game's name entry: copied from the CHR ROM into the RAM, GAME_BUFFER)
NAME_SIGNATURE = bytes.fromhex("a95fa20395b5ca10fb")      # (its first bytes: other code is copied there at other times)
# The title screen (title, CHR ROM bank 3, copied to $0380): START and CONTINUE (its arrow's row sprite_char_y, at column 11),
# the message speed (its arrow's column sprite_x, on row 23: slow, normal, fast; msg_speed 2, 1, 0), each move a write of the
# arrow's tile (title's arrow_show_*: the name table at $2000, the screen not scrolled).
TITLE_CHR, TITLE, TITLE_LOOP = 0x7B68, 0x0380, 0x03C1     # its copy; its loop (after the wait for START)
TITLE_START_X, TITLE_ROW, TITLE_SPEED_X, TITLE_SPEED_ROW = 0x8E, 0x8F, 0x90, 23
TITLE_STARTS = {16: 6, 18: 9}                             # START, CONTINUE: their row, their tiles (the arrow's included)
TITLE_SPEEDS = {5: (2, 5), 12: (1, 7), 21: (0, 5)}        # SLOW, NORMAL, FAST: the arrow's column, msg_speed and tiles
TITLE_ARROW, TITLE_SPEED_TEXT = 0x26, (21, 23)            # (the rows of MESSAGE SPEED and its choices)
TITLE_LEFT, TITLE_RIGHT = 0x04AA, 0x04CC                  # its AND #left's operand; its LDA joypad_state before BPL (right)
MESSAGE_SPEED = 0xE5


def title_shown(machine):
    """True while the title screen's loop is in the RAM."""
    at = TITLE_CHR + TITLE_LOOP - TITLE
    return bytes(machine.ram[TITLE_LOOP:TITLE_LOOP + SIGNATURE]) == bytes(machine.ppu.chr_rom[at:at + SIGNATURE])


def install_no_speed_choice(machine):
    """The enhanced game asks no message speed (as Dragon Warrior's, game.install_no_speed_window): the title's MESSAGE SPEED
    rows blanked, its left and right ignored (msg_speed stays the title's normal)."""
    def hook(cpu):
        ram = machine.ram
        if ram[TITLE_LEFT] and title_shown(machine):
            ram[TITLE_LEFT] = 0                                  # (AND #0: never left)
            ram[TITLE_RIGHT:TITLE_RIGHT + 2] = bytes((0xA9, 0x00))   # (LDA #0: never right)
            for row in TITLE_SPEED_TEXT:
                for x in range(32):
                    machine.ppu.vram_write(0x2000 + row * 32 + x, BLANK)
        return False
    return script.chain(machine, TITLE_LOOP, hook, native=True)


PASSWORD_CALC, KINGS_CALL = 0xEF69, 0xD244        # password_calc; the return address of the king's call (the other: the bad end)
STACK = 0x100
# The hero (the same zero page in both versions; names of Dragon Warrior's disassembly)
NAME, EXP, GOLD, BAG, KEYS, HERBS, EQUIPMENT = 0xB5, 0xBA, 0xBC, 0xC1, 0xBF, 0xC0, 0xBE
HP, MP, MODS, PLAYER_FLAGS, STORY_FLAGS = 0xC5, 0xC6, 0xCF, 0xDF, 0xE4
LEFT_THRONE_ROOM = 0x08               # PlayerFlags: the game begun (a password's or a log's)
# The logs (offsets in the file, as the US game's cartridge RAM: adventures.py)
START_STATUS, FULL, KEEP = 0x045, 0x78, 0xAB      # StartStatus1-3: HP and MP restored at the next start, or kept
COPIES, RECORD = 10, 32
MAX_KEYS = 6

# The Japanese name's characters (tiles; the game's font, CHR bank 0): the hiragana, the small ones, the marks, the digits
KANA = "あいうえおかきくけこさしすせそたちつてとなにぬねのはひふへほまみむめもやゆよらりるれろわをん"
GLYPHS = {**{c: 0x0A + i for i, c in enumerate(KANA)}, "っ": 0x38, "ゃ": 0x39, "ゅ": 0x3A, "ょ": 0x3B, "ー": 0x4E, "゛": 0x53,
          "゜": 0x54, " ": 0x5F, **{str(d): d for d in range(10)}}
FONT_BANK = 0
FRAME = {"top_left": 0x59, "top": 0x3D, "top_right": 0x5A, "left": 0x3C, "right": 0x5B, "bottom_left": 0x5C, "bottom": 0x5D, "bottom_right": 0x5E}      # (its windows' border: game.FRAME's)
BLANK = 0x5F
# Every letter of its texts (tile -> character; names of the disassembly's charmap): the hiragana, the katakana it has (へ and
# り serve both: _kana), the marks; ゛ ゜ follow their letter in a text ($F8, $F9), the game writing them on the row above.
LETTERS = {0x52: "。", **{t: c for c, t in GLYPHS.items() if c not in "゛゜"}, **{0x3F + i: c for i, c in enumerate("メラロドルレコンタシホイマカム")},
           0x4F: "。", 0x50: "、", 0x55: "*", 0x58: ":", 0x60: "?", 0x61: "!", 0x62: "「",
           **{0x63 + i: c for i, c in enumerate("HMPGE")}, **{0x68 + i: c for i, c in enumerate("ミスキト")}, 0x6C: "…"}
BOTH = {"へ": "ヘ", "り": "リ", "べ": "ベ", "ぺ": "ペ"}
# Its texts (its program and CHR ROM; names of the disassembly): the dialogs (window_show_common: tbl_string_offsets, 2 bytes a
# text, in the CHR ROM's bank 3; the texts in its bank 1), numbered as Dragon Warrior's (dialog.<block>.<n>: block * 16 + n - 16);
# the common words ($6D and up: tbl_str_common_start, each ended by $FA; the spells', items' names among them); the monsters
# (tbl_enemy_props, bank 3: 16 bytes each, their name after 8 bytes of stats).
TEXT_OFFSETS, TEXT_BANK, COMMON, COMMON_CODE = 0x76F3, 0x2000, 0x8858, 0x6D
ENEMIES, ENEMY_SIZE, ENEMY_NAME, ENEMY_COUNT, LONG_NAME = 0x723C, 16, 8, 40, 37
BASE_STATS = 0x3F00                                        # (the levels' table, after the texts in their bank)
DIALOGS = 19 * 16
SPELLS, ITEMS = 0x13, 0x1E                                 # (common words: the 10 spells; the weapons, armour and shields)
TOOLS = {17: 0x33, 18: 0x35, 19: 0x38, 20: 0x37, 21: 0x34, 22: 0x36, 25: 0x39, 26: 0x3E, 27: 0x41, 28: 0x40, 29: 0x3C, 30: 0x42}
TOOLS_B = {0: 0x3D, 1: 0x3F, 2: 0x3A, 3: 0x3B}           # (Dragon Warrior's item_b: the cursed belt, the necklace, the ring, the token)
WORDS = {**{"spell.%02d" % n: SPELLS + n for n in range(10)}, **{"item.%02d.1" % n: ITEMS + n for n in range(17)},
         **{"item.%02d.1" % n: w for n, w in TOOLS.items()}, **{"item_b.%02d.1" % n: w for n, w in TOOLS_B.items()}}
WORD_COUNT = 0x83
LINE = 18                                                  # letters in a line of the dialogs' window (the game does not break them)
NAME_BYTES, NAME_LETTERS = 11, 9                           # (a name's buffer, $A3 to $AE with its end: its ゛ ゜ count; letters: the widest the game has, two more)
END, NEWLINE, WAIT, SCROLL, WORD_END, RUN, DAKUTEN, HANDAKUTEN, PRINT_NAME, BUFFER = 0xFF, 0xFE, 0x57, 0xFB, 0xFA, 0xF7, 0xF8, 0xF9, 0xF2, 0xFD
END_ROW = bytes((END,))
WINDOW_NEWLINE, NUMBERS = 0xFC, (0xF0, 0xF1, 0xF3)       # (print3, print5, skipfield: 2 bytes of address after them)
# Its windows (tbl_windows: 7 bytes each, their text's address after the first; rows of tiles ended by $FF, a blank one, the
# frame's bottom, the title, the others; the popup's twice): their words, in their order, by Dragon Warrior's keys for those it has.
WINDOWS, WINDOW_SIZE, WINDOW_COUNT, WINDOWS_END = 0x827F, 7, 12, 0x8714
STATUS = 1                                                 # (the status window: its rows a piece of equipment each)
WINDOW_TEXTS = {0: [None] + ["window.popup.%02d" % n for n in range(1, 6)],
                1: ["window.status.title", "window.status.level"] + ["window.status.%02d" % n for n in range(2, 8)],
                3: ["window.command.%02d" % n for n in (1, 2, 3, 4, 5, 6, 8, 7, 9)],
                4: ["window.command_battle.%02d" % n for n in range(1, 6)],
                5: ["window.talk.title"] + ["window.talk.%02d" % n for n in range(1, 5)],
                6: ["window.spell.01"], 7: ["window.inventory.title"], 8: ["window.shop.title"],
                9: ["window.yes_no.title", "window.yes_no.01", "window.yes_no.02"],
                10: ["window.buy_sell.title", "window.buy_sell.01", "window.buy_sell.02"]}


def _kana(chars):
    """へ, り (one tile for the hiragana and the katakana) as katakana beside a katakana."""
    kata = lambda c: c and ("\u30A1" <= c[0] <= "\u30FA" or c[0] == "ー")
    for i, c in enumerate(chars):
        if c[:1] in BOTH and (kata(chars[i - 1] if i else "") or kata(chars[i + 1] if i + 1 < len(chars) else "")):
            chars[i] = BOTH[c[0]] + c[1:]
    return chars


def decode(data, at, prg, word=False, values=(), exact=False):
    """A text of the game from data[at] as it shows it: its letters with their marks, a new line where it goes on below
    (a wait: {wait}), the hero's name {hero}, what the game puts in it ({amount}: or the next of `values`, a placeholder of
    Dragon Warrior's same text); `word`: a common word (ended by $FA). `exact`: as `encode` takes it back (a new line only where
    the game goes to one, its pauses {pause}, a number {amount} and a name one of `values`' names, {name} when they say none)."""
    import unicodedata
    values, out = list(values), []
    while at < len(data):
        c = data[at]
        at += 1
        if c in (END, WINDOW_NEWLINE) and not word or c == WORD_END and word:
            break
        if c == RUN:
            out += [LETTERS.get(data[at + 1], "")] * data[at]
            at += 2
        elif c in (DAKUTEN, HANDAKUTEN) and out:
            out[-1] = unicodedata.normalize("NFC", out[-1] + ("\u3099" if c == DAKUTEN else "\u309A"))
        elif c == PRINT_NAME:
            out.append("{hero}")
        elif c in NUMBERS or c == BUFFER:
            at += 2 if c in NUMBERS else 0
            if exact:
                out.append("{amount}" if c in NUMBERS else next((v for v in values if v != "{amount}"), "{name}"))
                values = values[values.index(out[-1]) + 1:] if out[-1] in values else values
            else:
                out.append(values.pop(0) if values else "{amount}")
        elif c == WAIT:
            out.append("{wait}" if exact else "{wait}\n")
        elif c in (NEWLINE, SCROLL):
            out.append("{pause}" if exact and c == SCROLL else "\n")
        elif c >= COMMON_CODE and c < 0xF0:
            out += list(decode(prg, common(prg, c - COMMON_CODE), prg, True))
        elif c in LETTERS:
            out.append(LETTERS[c])
    return "".join(_kana(out)) if exact else "".join(_kana(out)).strip("\n")


# What the game puts in a text, its waits: as the translator writes them. *「 and ローラ「 are codes of their own (who speaks:
# the letters' sound, the lines after them under the first).
CODES = {"{hero}": bytes((PRINT_NAME,)), "{wait}": bytes((WAIT,)), "{pause}": bytes((SCROLL,)), "{amount}": bytes((0xF3, 0, 0)), "\n": bytes((NEWLINE,)),
         **dict.fromkeys(("{enemy}", "{item}", "{spell}", "{name}"), bytes((BUFFER,))), "ローラ「": bytes((0x6E,)), "*「": bytes((0x6D,))}
TILES = {**{c: t for t, c in LETTERS.items()}, **{kata: t for t, c in LETTERS.items() for hira, kata in BOTH.items() if c == hira}, "\u3000": BLANK}


def encode(text):
    """The game's bytes of a text (the reverse of `decode`, exact; a letter it does not have: "?"), without its end."""
    import re
    import unicodedata
    out = bytearray()
    for c in re.findall("|".join(map(re.escape, CODES)) + r"|\{[^}]*\}|.", text, re.S):
        base, *marks = unicodedata.normalize("NFD", c)
        if c in CODES or c in TILES:                             # (ド: a tile of its own)
            out += CODES.get(c) or bytes((TILES[c],))
        elif len(c) == 1:
            out += bytes((TILES.get(base, TILES["?"]), *({"\u3099": DAKUTEN, "\u309A": HANDAKUTEN}[m] for m in marks if base in TILES and m in "\u3099\u309A")))
    return bytes(out)


def window_rows(prg, n):
    """The rows of tiles of the window `n` (bytes each, without their $FF), up to the next window's."""
    at = [prg[WINDOWS - 0x8000 + WINDOW_SIZE * i + 1] | prg[WINDOWS - 0x8000 + WINDOW_SIZE * i + 2] << 8 for i in range(WINDOW_COUNT)]
    return bytes(prg[at[n] - 0x8000:min(a for a in [*at, WINDOWS_END] if a > at[n]) - 0x8000]).split(b"\xff")[:-1]


def _words(data, prg):
    """The words of a window's tiles: [(start, end, text)]; between them a blank, its frame, a row's end, what the game puts there."""
    out, start, i = [], None, 0
    while i <= len(data):
        c = data[i] if i < len(data) else END
        apart = c in (END, RUN, PRINT_NAME, *NUMBERS) or c < COMMON_CODE and LETTERS.get(c, " ") == " "
        if apart and start is not None:
            out.append((start, i, decode(data[start:i], 0, prg, True)))
            start = None
        elif not apart and start is None:
            start = i
        if c == PRINT_NAME:
            out.append((i, i + 1, "{hero}"))
        i += 3 if c in NUMBERS or c == RUN else 1
    return out


def window_words(prg, n, limit):
    """The first `limit` words of the window `n` (its title first), in its lines' order."""
    return [text for _, _, text in _words(END_ROW.join(window_rows(prg, n)), prg)][:limit]


def _blanks(data, at, step=1):
    """The tiles of one kind (a blank, or the frame's top) that follow a window's word, or come before it (`step` -1: from the byte
    before `at`): (how many, where they end, the kind)."""
    count, here, first = 0, at, None
    while True:
        run = here if step > 0 else here - 3                     # (RUN, how many, the tile)
        if 0 <= run < len(data) - 2 and data[run] == RUN:
            n, kind, size = data[run + 1], data[run + 2], 3
        else:
            n, kind, size = 1, data[here if step > 0 else here - 1], 1
        if kind not in (BLANK, FRAME["top"]) or count and kind != first:
            return (count, here, first) if count else (0, at, BLANK)
        count, here, first = count + n, here + step * size, kind


def _named(data):
    """[(place, key)] of the names (WORDS) in a window's tiles: common words, a byte each."""
    keys, out, i = {COMMON_CODE + n: key for key, n in WORDS.items()}, [], 0
    while i < len(data):
        if data[i] in keys:
            out.append((i, keys[data[i]]))
        i += 3 if data[i] in (*NUMBERS, RUN) else 1
    return out


def rooms(prg):
    """{key: letters at most} of its texts but the dialogs: a window's word with the blanks after it (one left before another word of
    its row), a name where its windows have the least room for it (the equipment's: with the blanks before it too)."""
    out = {key: NAME_LETTERS for key in (*WORDS, *("enemy.%02d.1" % n for n in range(ENEMY_COUNT)))}
    for n in range(WINDOW_COUNT):
        data = END_ROW.join([*window_rows(prg, n), b""])
        for key, (_, end, text) in zip(WINDOW_TEXTS.get(n, ()), _words(data, prg)):
            count, after, _ = _blanks(data, end)
            out[key] = max(len(text), len(text) + count - (data[after] in LETTERS or COMMON_CODE <= data[after] < NUMBERS[0]))
        for i, key in _named(data):
            room = len(decode(data[i:i + 1], 0, prg, True)) + _blanks(data, i + 1)[0] + (_blanks(data, i, -1)[0] if n == STATUS else 0)
            out[key] = min(out[key], room)
    return {k: n for k, n in out.items() if k}


def common(prg, n):
    """Where the common word `n` is in the program (prg: its 32 KB at $8000)."""
    at = COMMON - 0x8000
    for _ in range(n):
        at = prg.index(WORD_END, at) + 1
    return at


def dialog_at(chr_rom, n):
    """Where the dialog `n` is in the CHR ROM, or None (its table's last entries lead nowhere)."""
    at = TEXT_BANK + (chr_rom[TEXT_OFFSETS + 2 * n] | chr_rom[TEXT_OFFSETS + 2 * n + 1] << 8)
    return at if at < BASE_STATS else None


def enemy_name(chr_rom, n):
    """An enemy's name in the game's bytes: 8 at most in its table, the program adding the ninth of one of them."""
    at = ENEMIES + n * ENEMY_SIZE + ENEMY_NAME
    return bytes(chr_rom[at:at + ENEMY_SIZE - ENEMY_NAME]).split(bytes((WORD_END,)))[0] + (bytes((0x46,)) if n == LONG_NAME else b"")


def texts(prg, chr_rom, english=None, exact=False):
    """The game's texts, with Dragon Warrior's keys (ports/dw/texts.py: dialog.<block>.<n>, enemy.<n>.1, item.<n>.1, item_b.<n>.1,
    spell.<n>; the second half of a name empty): what the gallery and the hub show of it (the game's own
    texts, in Japanese). `english`: Dragon Warrior's texts, whose placeholders the Japanese ones take in their order. `exact`: as the
    translator takes them (decode; the keys of its own texts alone)."""
    import re
    out = {}
    for n in range(DIALOGS):
        key, at = dialog_key(n), dialog_at(chr_rom, n)
        values = [{"{a_enemy}": "{enemy}", "{a_item}": "{item}", "{amount_points}": "{amount}"}.get(v, v) for v in re.findall(r"\{[a-z_]+\}", (english or {}).get(key, ""))
                  if v not in ("{hero}", "{wait}", "{blank}", "{indent}", "{points}", "{s}")]
        out[key] = decode(chr_rom, at, prg, values=values, exact=exact) if at is not None else ""
    for n in range(ENEMY_COUNT):
        out["enemy.%02d.1" % n], out["enemy.%02d.2" % n] = decode(enemy_name(chr_rom, n), 0, prg, True), ""
    for key, w in WORDS.items():
        out[key] = decode(prg, common(prg, w), prg, True)
        if key.endswith(".1"):
            out[key[:-1] + "2"] = ""
    for n, keys in WINDOW_TEXTS.items():
        out.update((k, w) for k, w in zip(keys, window_words(prg, n, len(keys))) if k)
    return {k: t for k, t in out.items() if t} if exact else out


def dialog_key(n):
    return "dialog.%02d.%02d" % (n // 16 + 1, n % 16)


# Where the game reads its texts: a dialog asked ($3C: its place in TEXT_OFFSETS, read into TEXT_AT) and its next 8 bytes just
# read into TEXT_BYTES; an enemy just read ($0100: its name at ENEMY_RAM); where its code says that the common words begin (LDA #low,
# STA, LDA #high; the second looks for them from the byte before).
TEXT_ASKED, TEXT_FOUND, TEXT_READ, TEXT_BYTES, TEXT_AT = 0xC454, 0xC457, 0xC4C0, 0x03B0, 0xDC
ENEMY_FOUND, ENEMY_RAM, ENEMY_NUMBER = 0xE38A, 0x0108, 0xE0
WORDS_AT = ((0xBE73, 0), (0xD9E6, -1))
OURS = 0x80                           # (TEXT_AT's high byte: a text given by the port, no place of the CHR ROM)
GIVEN = 0x5000                        # where the words and the windows changed are read (NES.given)


class Corrections:
    """What the player corrected of its texts, given to the game as it reads them: the dialogs and the enemies' names a few bytes at
    a time, its common words (the spells, the items) and its windows from an address of the port's (NES.given), its code and its
    windows' table sent there. The ROM stays as it is."""

    def __init__(self, machine, on_dialog=lambda key: None):
        """`on_dialog`: told the key of each dialog the game begins (the edit mode)."""
        self.machine, self.on_dialog = machine, on_dialog
        self.prg, self.chr_rom = b"".join(machine.mapper.prg_banks), bytes(machine.ppu.chr_rom)
        self.texts, self.rooms = texts(self.prg, self.chr_rom, exact=True), rooms(self.prg)
        self.done = {}                    # key -> game bytes of what was corrected
        self.reading, self.key = None, None       # the bytes of the dialog the port gives, its key
        for address, hook in ((TEXT_ASKED, self._asked), (TEXT_READ, self._read), (ENEMY_FOUND, self._enemy)):
            script.chain(machine, address, hook, native=True)
        machine.extras["corrections"] = (lambda: {"key": self.key} if self.reading is not None else None, self._set_state)

    def apply(self, found):
        """The game with the texts `found` ({key: text}) -> its program's banks."""
        self.done = {k: encode(t) if k.startswith("dialog.") else self._name(t[:self.rooms[k]]) for k, t in found.items() if k in self.texts}
        prg, given = bytearray(self.prg), b""
        if any(k in WORDS for k in self.done):
            words = self.prg[COMMON - 0x8000:common(self.prg, WORD_COUNT)].split(bytes((WORD_END,)))[:-1]
            for key, n in WORDS.items():
                words[n] = self.done.get(key, words[n])
            given = self.prg[COMMON - 0x8001:COMMON - 0x8000] + bytes((WORD_END,)).join([*words, b""])       # (the byte before them as it was)
            for at, before in WORDS_AT:
                prg[at - 0x8000], prg[at - 0x8000 + 4] = (GIVEN + 1 + before) & 0xFF, (GIVEN + 1 + before) >> 8
        for n in range(WINDOW_COUNT):
            data = END_ROW.join([*window_rows(self.prg, n), b""])
            changed = self._window(n, data)
            if changed != data:
                o = WINDOWS - 0x8000 + WINDOW_SIZE * n + 1
                prg[o], prg[o + 1] = (GIVEN + len(given)) & 0xFF, (GIVEN + len(given)) >> 8
                given += changed
        self.machine.given[:len(given)] = given
        return [bytes(prg[:0x4000]), bytes(prg[0x4000:])]

    @staticmethod
    def _name(text):
        """A name or a window's word in the game's bytes, no more than its buffer takes (its last letter whole)."""
        while len(encode(text)) > NAME_BYTES:
            text = text[:-1]
        return encode(text)

    def _window(self, n, data):
        """A window's tiles (`data`) with its words corrected and the names it shows, each row as wide as it was."""
        said = lambda b: len(decode(b + bytes((WORD_END,)), 0, self.prg, True))          # noqa: E731
        edits = [(start, end, self.done[key], len(text)) for key, (start, end, text) in zip(WINDOW_TEXTS.get(n, ()), _words(data, self.prg)) if key in self.done]
        edits += [(i, i + 1, data[i:i + 1], said(data[i:i + 1]) - (said(self.done[key]) - said(data[i:i + 1]))) for i, key in _named(data) if key in self.done]
        for start, end, new, was in sorted(edits, reverse=True):
            count, after, kind = _blanks(data, end)
            left = was + count - said(new)
            if left < 0:                                        # (the equipment's names: as far right as they go)
                front, start, kind = _blanks(data, start, -1)
                new, left = bytes((kind,)) * max(0, front + left) + new, 0
            data = data[:start] + new + bytes((kind,)) * left + data[after:]
        return data

    # --- the game reads them ---
    def _bytes(self, key):
        """A dialog in the game's bytes: as corrected, ended as the ROM's, else the ROM's own (one a savestate was reading)."""
        block, n = int(key[7:9]), int(key[10:12])
        at = dialog_at(self.chr_rom, block * 16 + n - 16)
        end = at
        while self.chr_rom[end] not in (END, WINDOW_NEWLINE):
            end += 3 if self.chr_rom[end] in (*NUMBERS, RUN) else 1
        return (self.done[key] if key in self.done else self.chr_rom[at:end]) + self.chr_rom[end:end + 1]

    def _asked(self, cpu):
        ram = self.machine.ram
        self.key, self.reading = dialog_key(((ram[0x3C] | ram[0x3D] << 8) - TEXT_OFFSETS) // 2), None
        self.on_dialog(self.key)
        if self.key not in self.done:
            return False
        self.reading, ram[TEXT_AT], ram[TEXT_AT + 1] = self._bytes(self.key), 0, OURS
        cpu.pc = TEXT_FOUND
        return True

    def _read(self, cpu):
        ram = self.machine.ram
        if self.reading is not None and ram[TEXT_AT + 1] >= OURS:
            at = ram[TEXT_AT] | (ram[TEXT_AT + 1] - OURS) << 8
            ram[TEXT_BYTES:TEXT_BYTES + 8] = (self.reading[at:at + 8] + END_ROW * 8)[:8]
        return False

    def _enemy(self, cpu):
        ram = self.machine.ram
        name = self.done.get("enemy.%02d.1" % ram[ENEMY_NUMBER])
        if name:
            ram[ENEMY_RAM:ENEMY_RAM + len(name) + 1] = name + bytes((WORD_END,))
        return False

    def _set_state(self, state):
        self.key = state.get("key") if state else None
        self.reading = self._bytes(self.key) if self.key in self.texts else None


def hero_text(name):
    """A hero's name as a log holds it (adventures.hero(): hexadecimal tiles) as text, its blanks at the end dropped."""
    chars = {tile: c for c, tile in GLYPHS.items()}
    return "".join(chars.get(tile, "") for tile in bytes.fromhex(name or "")).rstrip()


def crc(record):
    """The US save's CRC of a log's first 30 bytes (DoCRC: an LFSR seeded with $1D, the bytes from the last to the first)."""
    lo = hi = 0x1D
    for value in reversed(record[:30]):
        for _ in range(8):
            carry = ((hi ^ value) & 0x80) != 0
            hi = ((hi << 1) | (lo >> 7)) & 0xFF
            lo = (lo << 1) & 0xFF
            value = (value << 1) & 0xFF
            if carry:
                lo ^= 0x21
                hi ^= 0x10
    return lo, hi


def read_log(prg_ram, n):
    """The 32 bytes of log n (its first copy whose CRC is right), or None."""
    if prg_ram[adventures.VALID_SAVE + n] != adventures.VALID:
        return None
    base = adventures.SAVED_GAME + n * adventures.LOG_SIZE
    for copy in range(COPIES):
        record = bytes(prg_ram[base + copy * RECORD:base + (copy + 1) * RECORD])
        if crc(record) == (record[30], record[31]):
            return record
    return None


def write_log(prg_ram, n, record):
    """Log n holds `record` (32 bytes: its CRC put in), as the US game's SaveCurrentGame writes its own."""
    record = bytearray(record)
    record[30], record[31] = crc(record)
    prg_ram[adventures.CURRENT_GAME:adventures.CURRENT_GAME + RECORD] = record
    base = adventures.SAVED_GAME + n * adventures.LOG_SIZE
    for copy in range(COPIES):
        prg_ram[base + copy * RECORD:base + (copy + 1) * RECORD] = record
    prg_ram[adventures.VALID_SAVE + n] = adventures.VALID
    prg_ram[adventures.SAVE_BIT_MASK] = (prg_ram[adventures.SAVE_BIT_MASK] | (1 << n)) & 0x07
    prg_ram[START_STATUS + n] = record[25]


class Logs:
    """The Japanese version's adventures (see the top): its logs and the hooks that follow its passwords."""

    def __init__(self, machine, logs):
        """`logs`: adventures.Adventures on the port's file of this ROM (`hero_text` of this module for its names)."""
        self.machine, self.logs, self.prg_ram = machine, logs, logs.prg_ram
        self.start_pw = bytes(machine.ppu.chr_rom[START_PW_CHR:START_PW_CHR + SIGNATURE])
        self.log = None                   # the log the adventure played was continued from or saved in
        self.pending = None               # the log to load at the password screen
        self.loaded = None                # the record loaded, until the throne room
        self.on_password_screen = lambda: None    # (the window: its menu offers the logs)
        self.on_saved = lambda n: None            # (the window: a toast; n None: no free log)
        self.on_new_game = lambda cpu: False      # (the window: a new game's pages, before it begins; True: the game waits)
        hooks = ((START_PW, self._password_screen), (PW_LOOP, self._waiting_letters), (NEW_GAME, lambda cpu: self.on_new_game(cpu)), (START_ROOM, self._start),
                 (AFTER_START_ROOM, self._started), (PASSWORD_CALC, self._password))
        for address, hook in hooks:
            script.chain(machine, address, hook, native=True)
        machine.extras["japanese"] = (self._state, self._set_state)

    def held(self):
        """[(n, hero's name as text)] of the logs that hold an adventure."""
        return [(n, hero_text(adventures.hero(record))) for n in range(adventures.LOGS) if (record := read_log(self.prg_ram, n))]

    def choose(self, n):
        """Log n is loaded at the password screen (None: the password, as the game asks)."""
        self.pending = n

    def _in_ram(self):
        ram = self.machine.ram
        return bytes(ram[START_PW:START_PW + SIGNATURE]) == self.start_pw

    # --- continue ---
    def _password_screen(self, cpu):
        if self._in_ram():
            self.pending = None
            if self.held():
                self.on_password_screen()
        return False

    def _waiting_letters(self, cpu):
        if self.pending is None or not self._in_ram():
            return False
        n, self.pending = self.pending, None
        record = read_log(self.prg_ram, n)
        if record is None:
            return False
        ram = self.machine.ram
        ram[EXP], ram[EXP + 1], ram[GOLD], ram[GOLD + 1] = record[0], record[1], record[2], record[3]
        ram[BAG:BAG + 4] = record[4:8]
        ram[KEYS], ram[HERBS], ram[EQUIPMENT] = record[8], record[9], record[10]
        ram[MODS], ram[PLAYER_FLAGS], ram[STORY_FLAGS] = record[11], record[12] | LEFT_THRONE_ROOM, record[13]
        ram[NAME:NAME + 4] = bytes(reversed(record[adventures.NAME_LOW]))
        self.log, self.loaded = n, record
        self.logs.continue_log(n)
        cpu.pc = versions.RTS_JP                     # (start_pw returns, as after a right password)
        return True

    # --- a new game or a password's: a new adventure ---
    def _start(self, cpu):
        if self.loaded is None:
            self.log = None
            self.logs.new_quest()
        return False

    def _started(self, cpu):
        record, self.loaded = self.loaded, None
        if record is not None and record[25] == KEEP and record[23]:
            ram = self.machine.ram
            ram[HP], ram[MP] = record[23], record[24]  # (the log's HP and MP: the adventure goes on as it was saved)
        return False

    # --- the king's password ---
    def _password(self, cpu):
        s = cpu.s
        ram = self.machine.ram
        back = ram[STACK | ((s + 1) & 0xFF)] | (ram[STACK | ((s + 2) & 0xFF)] << 8)
        if back != KINGS_CALL:
            return False                              # (the bad end's password: nothing saved)
        n = self.log
        if n is None or self.logs.games.get(n) != self.logs.current:
            free = [k for k in range(adventures.LOGS) if read_log(self.prg_ram, k) is None]
            n = free[0] if free else None
        if n is None:
            self.on_saved(None)
            return False
        before = read_log(self.prg_ram, n)
        record = bytearray(RECORD)
        record[0:4] = ram[EXP], ram[EXP + 1], ram[GOLD], ram[GOLD + 1]
        record[4:8] = ram[BAG:BAG + 4]
        record[8], record[9], record[10] = min(ram[KEYS], MAX_KEYS), ram[HERBS], ram[EQUIPMENT]
        record[11], record[12], record[13] = ram[MODS], ram[PLAYER_FLAGS], ram[STORY_FLAGS]
        record[adventures.NAME_LOW] = bytes(reversed(ram[NAME:NAME + 4]))
        record[adventures.NAME_HIGH] = bytes((BLANK,)) * 4
        record[22] = before[22] if before and self.logs.games.get(n) == self.logs.current else 1    # (as the US game's logs)
        record[23], record[24], record[25] = ram[HP], ram[MP], KEEP
        record[26:30] = bytes((adventures.VALID,)) * 4
        write_log(self.prg_ram, n, record)
        self.log = n
        self.logs.saved_in(n)
        self.on_saved(n)
        return False

    # --- savestates ---
    def _state(self):
        return {"log": self.log}

    def _set_state(self, state):
        state = state or {}
        self.log = state.get("log") if state.get("log") in range(adventures.LOGS) else None
        self.pending = self.loaded = None
