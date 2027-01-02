"""The history (as the dq456 port's): the messages the game's dialog window showed, and the battles with
their messages; a battle can be replayed: its start is kept as a savestate (taken after the frame where the fight began), then
the buttons of each frame until its end, and the game runs again from that state with those buttons, its rules as they were
(the window: GameWindow.replay). Each adventure its own (as dq456: one history per game, gone with it):
in its savestates' folder (data/savestates/<ROM name>/<ID>/history/: history.json, battle-<n>.dwstate), the last ones only;
outside an adventure, nothing kept.

The text is taken where the game writes it (bank 1; names of the community disassembly): DoDialog starts a message,
WordToScreen sends each letter to TextToPPU (A: its tile; the names and amounts included), TxtCntrlChars meets the line
breaks and the waits. The Japanese version (everything Dragon Warrior has; names of the community
disassembly of Dragon Quest): window_show_loaded starts a text, window_show_loop sends each letter to window_putc (its
character read at JP_PUTC_CHAR; written by window_putc_cont, its ゛ ゜ in the byte after it), the text ends when the loop
returns; only the letters of that loop's call are its (the window's other letters: its frames, its menus, the lines it
draws again when it scrolls). A battle: InitFight (fixed bank) to ExitFight, an enemy defeated (EnemyDefeated: a victory; the
Dragonlord's first form goes on into the second) or the hero dead (DeathText).
"""

import json
import time
import zlib
from pathlib import Path


from . import japanese, paths, rules, script, texts, translation, versions

DO_DIALOG, TEXT_TO_PPU, TEXT_CONTROL, DIALOG_BANK = 0xB51D, 0xB5F9, 0xB603, 1
JP_TEXT_START, JP_TEXT_END, JP_PUTC_CHAR, JP_PUTC_LETTER, JP_LOOP_CALL = 0xC45F, 0xC475, 0xBD27, 0xBEF0, 0xC4E4
JP_TEXT_AT = 0x99                     # window_block_addr: where the text's character is
JP_NEWLINES = (japanese.NEWLINE, japanese.SCROLL, japanese.WAIT)
INIT_FIGHT, EXIT_FIGHT, ENEMY_DEFEATED, DEATH = 0xE4DF, 0xEE54, 0xE96B, 0xEDCB
TXT_WAIT, TXT_END, TXT_NEWLINE = 0xFB, 0xFC, 0xFD
EN_NUMBER, DRAGONLORD1 = 0xE0, 0x26
MAX_DIALOGS, MAX_BATTLES = 200, 30     # (the bosses' battles apart: none of them is ever forgotten)
BOSSES = (0x18, DRAGONLORD1, rules.DRAGONLORD2)      # the golem and the Dragonlord, never met at random (the green dragon and the axe knight are: told by where their battle begins)
LETTERS = {**texts.CHARS, **{tile: char for char, tile in translation.LETTERS.items()}, 0x60: " ", 0x57: " "}


def is_boss(battle):
    return bool(battle.get("boss")) or battle.get("enemy") in BOSSES


class History:
    def __init__(self, machine, folder=None):
        self.machine, self.folder = machine, Path(folder) if folder else None
        self.dialogs = []                 # [{"t": time, "text"}], the newest last
        self.battles = []                 # [{"id", "t", "enemy", "result", "messages", "frames", "settings"}]
        self.text = None                  # the message being written (letters)
        self.battle = None                # the battle being played: its record, its buttons (run lengths)
        self.start = False                # a battle began in this frame: its state taken after it
        self.told = False                 # the story begins the battle that comes
        self.paused = lambda: False       # (a replay: nothing noted)
        self.settings = lambda: {}        # the rules of the moment (kept with a battle: its replay plays them again)
        self.changed = False
        self._read()
        self.japanese = versions.japanese(machine)
        if self.japanese:                                # (another text engine: its own addresses)
            for address, hook in ((JP_TEXT_START, self._message), (JP_TEXT_END, lambda cpu: self._flush()),
                                  (JP_PUTC_CHAR, self._jp_control), (JP_PUTC_LETTER, self._jp_letter)):
                script.chain(machine, address, hook, native=True)
        else:
            script.chain(machine, DO_DIALOG, self._message, bank=DIALOG_BANK)
            script.chain(machine, TEXT_TO_PPU, self._letter, bank=DIALOG_BANK)
            script.chain(machine, TEXT_CONTROL, self._control, bank=DIALOG_BANK)
        for address in rules.BOSS_FIGHTS:
            script.chain(machine, address, self._boss_fight)
        script.chain(machine, INIT_FIGHT, self._fight)
        script.chain(machine, ENEMY_DEFEATED, self._won, first=True)
        script.chain(machine, DEATH, lambda cpu: self._end("defeat"))
        script.chain(machine, EXIT_FIGHT, lambda cpu: self._end(None))

    # --- the file ---
    def use(self, folder):
        """The adventure played changes: its own history (None: none kept)."""
        if folder and self.folder and Path(folder) == self.folder:
            return
        self.save()
        self.folder = Path(folder) if folder else None
        self.dialogs, self.battles, self.text, self.battle, self.changed = [], [], None, None, False
        self._read()

    def _read(self):
        if not self.folder:
            return
        try:
            data = json.loads((self.folder / "history.json").read_text("utf-8"))
        except (OSError, ValueError):
            return
        self.dialogs = [d for d in data.get("dialogs", ()) if isinstance(d, dict) and isinstance(d.get("text"), str)][-MAX_DIALOGS:]
        self.battles = [b for b in data.get("battles", ()) if isinstance(b, dict) and isinstance(b.get("id"), int)]

    def save(self):
        if not self.changed or not self.folder:
            return False
        self.folder.mkdir(parents=True, exist_ok=True)
        path = self.folder / "history.json"
        temporary = path.with_suffix(".tmp")
        temporary.write_text(json.dumps({"format": 1, "dialogs": self.dialogs, "battles": self.battles}, ensure_ascii=False), "utf-8")
        paths.replace(temporary, path)
        kept = {f"battle-{b['id']}.dwstate" for b in self.battles}
        for old in self.folder.glob("battle-*.dwstate"):
            if old.name not in kept:
                old.unlink(missing_ok=True)
        self.changed = False
        return True

    def battle_state(self, battle):
        """The console's state at a battle's start (None: not kept)."""
        if not self.folder:
            return None
        try:
            return json.loads(zlib.decompress((self.folder / f"battle-{battle['id']}.dwstate").read_bytes()))
        except (OSError, ValueError, zlib.error):
            return None

    # --- the messages ---
    def _flush(self):
        if self.text is None:
            return False
        text = "".join(japanese._kana(self.text) if self.japanese else self.text).strip()
        self.text = None
        if not text or self.paused():
            return False
        if self.battle:                                  # (a battle's messages: with it, not among the dialogues)
            self.battle["record"]["messages"].append(text)
            return False
        self.dialogs.append({"t": round(time.time()), "text": text})
        del self.dialogs[:-MAX_DIALOGS]
        self.changed = True
        return False

    def _message(self, cpu):
        self._flush()
        self.text = []
        return False

    def _letter(self, cpu):
        if self.text is not None:
            self.text.append(LETTERS.get(cpu.a, ""))
        return False

    def _control(self, cpu):
        if self.text is not None and cpu.a in (TXT_WAIT, TXT_NEWLINE) and self.text and self.text[-1] != "\n":
            self.text.append("\n")
        elif self.text is not None and cpu.a == TXT_END:
            self._flush()
        return False

    # the Japanese version's
    def _peek(self, address):
        return self.machine.cpu.read(address) if address < 0x2000 or address >= 0x5000 else 0

    def _jp_char(self, cpu):
        """The character window_putc is at, when the text's loop called it (else None: the window's other letters)."""
        ram = self.machine.ram
        if self.text is None or (ram[0x100 + ((cpu.s + 1) & 0xFF)] | ram[0x100 + ((cpu.s + 2) & 0xFF)] << 8) != JP_LOOP_CALL:
            return None
        return ram[JP_TEXT_AT] | ram[JP_TEXT_AT + 1] << 8

    def _jp_control(self, cpu):
        at = self._jp_char(cpu)
        if at is not None and self._peek(at) in JP_NEWLINES and self.text and self.text[-1] != "\n":
            self.text.append("\n")
        return False

    def _jp_letter(self, cpu):
        import unicodedata
        at = self._jp_char(cpu)
        if at is not None:
            letter, mark = japanese.LETTERS.get(self._peek(at), ""), self._peek(at + 1)
            if letter and mark in (japanese.DAKUTEN, japanese.HANDAKUTEN):
                letter = unicodedata.normalize("NFC", letter + ("\u3099" if mark == japanese.DAKUTEN else "\u309A"))
            self.text.append(letter)
        return False

    # --- the battles ---
    def _boss_fight(self, cpu):
        self.told = True
        return False

    def _fight(self, cpu):
        if self.battle is None and not self.paused():
            self.battle = {"record": {"id": int(time.time() * 1000), "t": round(time.time()), "enemy": cpu.a, "result": None,
                                      "messages": [], "frames": 0, "settings": self.settings(), **({"boss": True} if self.told else {})}, "buttons": []}
            self.start = True
        self.told = False
        return False

    def _won(self, cpu):
        if self.battle and self.machine.ram[EN_NUMBER] != DRAGONLORD1:
            self.battle["record"]["result"] = "victory"
        return False

    def _end(self, result):
        if not self.battle:
            return False
        record = self.battle["record"]
        record["result"] = record["result"] or result or "escaped"
        self._flush()
        if self.battle.get("state") is not None and self.folder:
            record["buttons"] = self.battle["buttons"]
            self.folder.mkdir(parents=True, exist_ok=True)
            (self.folder / f"battle-{record['id']}.dwstate").write_bytes(zlib.compress(json.dumps(self.battle["state"]).encode()))
            self.battles.append(record)
            others = [b for b in self.battles if not is_boss(b)]
            if len(others) > MAX_BATTLES:
                self.battles.remove(others[0])
            self.changed = True
        self.battle = None
        return False

    def frame(self, buttons):
        """After each frame: the battle's start state, then the buttons of each frame (as run lengths)."""
        if not self.battle:
            return
        if self.start:
            self.start = False
            self.battle["state"] = _encode(self.machine.state())
            return
        record = self.battle["record"]
        record["frames"] += 1
        runs = self.battle["buttons"]
        if runs and runs[-1][0] == buttons:
            runs[-1][1] += 1
        else:
            runs.append([buttons, 1])


def _encode(value):
    from .savestates import _encode as encode
    return encode(value)


def decode(value):
    from .savestates import _decode as decode_
    return decode_(value)


def frames(buttons):
    """The buttons of each frame from their run lengths."""
    for value, count in buttons:
        for _ in range(count):
            yield value
