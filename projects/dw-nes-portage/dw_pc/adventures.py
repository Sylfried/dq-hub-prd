"""Which adventure each adventure log holds, so that the savestates follow the adventure logs (as in dq456): each adventure has its
own savestates (data/savestates/<ROM name>/<ID>/), and an adventure that no log holds any more (its log erased, or written over by
another adventure's save) loses them; the adventure played, or the last one played in this session, keeps its own.

The game keeps no identity of an adventure in its logs (32 bytes: experience, gold, items, flags, name, HP, MP...), so the port gives
each one an ID (8 hexadecimal digits) and follows the logs with hooks on the game's title menus and its save (fixed bank; names of the
community disassembly; hooks listed in CLAUDE.md): a new quest gets a new ID, a copied log the ID of its source, an erased log loses its own;
continuing a log plays its adventure; the king's save puts the adventure played in its log. The IDs are kept in
data/savestates/<ROM name>/logs.json with the hero's name of each log: a log changed outside the port (an emulator's .sav copied in)
whose name differs is another adventure.

A savestate holds the whole cartridge RAM, adventure logs included: loading one keeps the current logs (keep_logs), only the
game's working memory comes back.

The Japanese version has no cartridge RAM: the port keeps its logs in a file of the same layout (japanese.py: `prg_ram`, no hooks
here; it tells the adventure begun, continued or saved: new_quest, continue_log, saved_in), its names in kana (`text`).
"""

import json
import re
import secrets
import time
from pathlib import Path

from . import paths

LOGS = 3
VALID = 0xC8
# In the cartridge RAM (offsets from $6000): OpnSltSelected, ValidSave1-3, SaveNumber, CurrentGameDat (the 32 bytes of the adventure
# played), SavedGame1-3 (each log: its 32 bytes 10 times).
OPEN_SLOT, VALID_SAVE, SAVE_BIT_MASK, SAVE_NUMBER, CURRENT_GAME, SAVED_GAME, LOG_SIZE = 0x31, 0x35, 0x38, 0x39, 0x48, 0x68, 320
NAME_LOW, NAME_HIGH = slice(14, 18), slice(18, 22)         # the hero's name in the 32 bytes: letters 4 to 1, then 8 to 5
# The parts of the cartridge RAM that are the adventure logs: ValidSave1-3 and SaveBitMask, Ken Masuta's name (the game's check
# of the battery RAM) and StartStatus1-3, SavedGame1-3, Ken Masuta's name again and the CRC failures. The rest is working memory.
LOG_PARTS = ((0x35, 0x39), (0x3B, 0x48), (0x68, 0x435))
# Hooks (bank 3, fixed): PrepContinueGame (A: the log chosen), InitNewGame, EraseGame, DoCopyGameDat (from SaveNumber to
# OpnSltSelected), PrepSaveGame (the king's save, in log SaveNumber).
CONTINUE, NEW_QUEST, ERASE, COPY, SAVE = 0xF8BB, 0xF8E3, 0xF932, 0xF964, 0xF148
# NewQuest: the log of a new quest chosen, before its name entry (a new game's pages there, the game waiting);
# WndBackToMain: back to the title menu (as B on the logs)
NAMING, BACK_TO_MAIN = 0xF8CE, 0xF96A
ID = re.compile(r"[0-9a-f]{8}")


def keep_logs(state, prg_ram):
    """`state` (NES.state()) with the adventure logs of `prg_ram` (the current cartridge RAM) instead of its own."""
    if "prg_ram" not in state:
        return state
    kept = bytearray(state["prg_ram"])
    for start, end in LOG_PARTS:
        kept[start:end] = prg_ram[start:end]
    return dict(state, prg_ram=bytes(kept))


def hero(record):
    """The hero's name in an adventure's 32 bytes (the game's tile numbers, in order), as hexadecimal."""
    return bytes(reversed(record[NAME_LOW])).hex() + bytes(reversed(record[NAME_HIGH])).hex()


def hero_text(name):
    """A hero's name (hero()) as text: the game's letters (font tiles, game.FONT), the blank tiles at its end dropped."""
    from .game import FONT
    glyphs = {}
    for char, tile in FONT.items():
        glyphs.setdefault(tile, char)
    return "".join(glyphs.get(tile, "") for tile in bytes.fromhex(name or "")).strip()


class Adventures:
    def __init__(self, machine, path, prg_ram=None, text=None):
        """`path`: the file of the IDs (logs.json). The cartridge RAM (or `prg_ram`: the logs of the Japanese version) must hold
        the battery save already. `text`: a hero's name (hero()) as text (default: the US game's letters, hero_text)."""
        self.prg_ram, self.path = machine.prg_ram if prg_ram is None else prg_ram, Path(path)
        self.text = text or hero_text
        self.games = {}                  # log (0 to 2) -> ID of its adventure
        self.names = {}                  # log -> the hero's name when last seen
        self.saved = {}                  # log -> when the king last saved it (seconds since 1970: the hub shows the latest save)
        self.current = None              # ID of the adventure played, or of the last one played in this session
        self.on_play = lambda game, new: None          # (the window: the adventure's rules, game_rules.py)
        self.on_new_quest = lambda cpu: False          # (the window: a new game's pages, before the name entry; True: the game waits)
        self.changed = False
        self._read()
        if prg_ram is not None:
            return
        hooks = machine.cpu.hooks
        hooks[CONTINUE] = lambda cpu: self._continue(cpu.a)
        hooks[NEW_QUEST] = lambda cpu: self._new_quest()
        hooks[NAMING] = lambda cpu: self.on_new_quest(cpu)
        hooks[ERASE] = lambda cpu: self._erase()
        hooks[COPY] = lambda cpu: self._copy()
        hooks[SAVE] = lambda cpu: self._save()

    # --- the logs as the cartridge RAM holds them ---
    def valid(self, n):
        return self.prg_ram[VALID_SAVE + n] == VALID

    def name(self, n):
        start = SAVED_GAME + n * LOG_SIZE
        return hero(self.prg_ram[start:start + 32])

    def _log(self):
        n = self.prg_ram[SAVE_NUMBER] & 7
        return n if n < LOGS else None

    # --- the IDs ---
    def _read(self):
        try:
            logs = json.loads(self.path.read_text("utf-8")).get("logs", {})
        except (OSError, ValueError, AttributeError):
            logs = {}
        for n in range(LOGS):
            entry = logs.get(str(n + 1)) if isinstance(logs, dict) else None
            if not self.valid(n):
                continue
            if isinstance(entry, dict) and ID.fullmatch(str(entry.get("game"))) and entry.get("name") == self.name(n):
                self.games[n], self.names[n] = entry["game"], entry["name"]
                if isinstance(entry.get("saved"), (int, float)):
                    self.saved[n] = entry["saved"]
            else:                                         # (no ID yet, or the log changed outside the port: another adventure)
                self.games[n], self.names[n] = self._new_id(), self.name(n)
                self.changed = True
        if len(logs) != len(self.games):
            self.changed = True
        self.follow()

    def _new_id(self):
        taken = set(self.games.values()) | {self.current}
        while True:
            game = secrets.token_hex(4)
            if game not in taken:
                return game

    def game(self, n):
        """The ID of log n's adventure (a new one when it has none)."""
        if n not in self.games:
            self.games[n] = self._new_id()
            self.changed = True
        return self.games[n]

    def hero_played(self):
        """The hero's name of the adventure played or last played ("" when none, or no log holds it any more)."""
        names = [self.names.get(n) for n, game in sorted(self.games.items()) if game == self.current]
        return self.text(names[0]) if names else ""

    def kept(self):
        """The adventures whose savestates stay: those of the logs, and the one played or last played."""
        return set(self.games.values()) | ({self.current} - {None})

    def follow(self):
        """After the battery RAM was written: the heroes' names as the logs hold them now, and the file written when something
        changed. True when it was (then the savestates of the adventures no log holds any more can go: kept())."""
        for n in self.games:
            if self.valid(n) and self.names.get(n) != self.name(n):
                self.names[n] = self.name(n)
                self.changed = True
        if not self.changed:
            return False
        logs = {str(n + 1): {"game": self.games[n], "name": self.names.get(n), **({"saved": self.saved[n]} if n in self.saved else {})}
                for n in sorted(self.games)}
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_suffix(".tmp")
        temporary.write_text(json.dumps({"format": 1, "logs": logs}, indent=1), "utf-8")
        paths.replace(temporary, self.path)
        self.changed = False
        return True

    # --- the hooks (they let the game's code go on) ---
    def _continue(self, n):
        if n < LOGS:
            self.continue_log(n)
        return False

    def continue_log(self, n):
        self.current = self.game(n)
        self.on_play(self.current, False)

    def _new_quest(self):
        n = self._log()
        if n is not None:
            self.games[n] = self.current = self._new_id()
            self.names.pop(n, None)
            self.saved.pop(n, None)
            self.changed = True
            self.on_play(self.current, True)
        return False

    def new_quest(self):
        """A new adventure in no log yet (the Japanese version: a new game, or a password's)."""
        self.current = self._new_id()
        self.on_play(self.current, True)

    def erase(self, game):
        """The adventure `game` ends for good (the permadeath challenge): the logs that hold it are erased as the game's EraseGame
        does (ValidSave and SaveBitMask), and it is no longer the one played (its savestates go: kept())."""
        for n in [n for n, g in self.games.items() if g == game]:
            self.prg_ram[VALID_SAVE + n] = 0
            self.prg_ram[SAVE_BIT_MASK] &= ~(1 << n) & 0xFF
            del self.games[n]
            self.names.pop(n, None)
            self.saved.pop(n, None)
        if self.current == game:
            self.current = None
        self.changed = True

    def _erase(self):
        n = self._log()
        if n is not None and n in self.games:
            del self.games[n]
            self.names.pop(n, None)
            self.saved.pop(n, None)
            self.changed = True
        return False

    def _copy(self):
        source, target = self._log(), self.prg_ram[OPEN_SLOT] & 7
        if source is not None and target < LOGS:
            self.games[target] = self.game(source)
            self.names.pop(target, None)
            if source in self.saved:
                self.saved[target] = self.saved[source]
            self.changed = True
        return False

    def _save(self):
        n = self._log()
        if n is not None:
            self.saved_in(n)
        return False

    def saved_in(self, n):
        """The adventure played was just saved in log n."""
        if self.current is None:                          # (a state of no known adventure: it is the log's)
            self.current = self.game(n)
        elif self.games.get(n) != self.current:           # (another adventure's log written over)
            self.games[n] = self.current
        self.saved[n] = round(time.time(), 3)
        self.changed = True
