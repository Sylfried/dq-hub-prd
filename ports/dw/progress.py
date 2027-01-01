"""What the player has seen of the game, whichever adventure (requested: the hub's gallery and jukebox unlock it as it is played):
the enemies met, the maps entered, the squares of the overworld the hero discovered (5 blocks around where he walked), the musics
and sound effects heard, the doors and treasure chests opened, the story's flags ever set (the hub's maps
show them); and the achievements (achievements.py: what was done, `facts`, and what it unlocked, with when). Kept in
data/progress.json; only ever grows (a lost adventure keeps what it showed). The hub may empty it (its progression reset: a
new "reset" mark), which the port then follows instead of writing back what it had.

Nothing is noted while a battle is replayed (`paused`). An adventure where a cheat was used (`cheated`: even turned off since) notes what it does for itself only: an achievement it reaches that was not unlocked
is unlocked without points (`unearned`, its card dashed; unlocked later in an adventure without cheats, it gives them).

Each adventure keeps what it did itself too (`mine`, the same facts, and `done`: the achievements its facts reached; kept
in its rules' file, game_rules.py "achievements"; `times`: when each of its facts, flags and maps first came, for the hub's
journal: "owned.item.10", "flags.player.2", "maps.9"...): an achievement already unlocked that the adventure reaches again
calls `on_again` (its card again, dashed, no points). An adventure played before this was kept
counts what its hero holds at its first check as done, and the achievements of an event or a count already unlocked.

No achievement is retroactive: it is unlocked when the adventure reaches it, as it happens; what a save or a savestate held when
it was loaded (`priming`) unlocks nothing, but an enemy defeated again then does (`happened`).

After a reset (`strict`, in the file), what a save holds as it is loaded (`held`) is not noted either, only what comes then: an item
more, a level, a flag it had not. The adventure's record begins again too, with the mark of the reset; what it had done before stays
apart in it (`before`: "held"), for what something new completes, and for the earlier steps of the hub's journal (the dq456 port's: the same).

Hooks (names of the community disassembly; hooks listed in CLAUDE.md): InitFight (fixed bank, A = the enemy), DoEndFight's second form of the
Dragonlord (bank 0), InitMusicSFX (bank 1, A = the music, or the sound effect from $80). The map, the hero's square, the doors
opened and the chests picked up on the current map are read in the RAM after each frame (frame()).
"""

import base64
import json
import time
from collections import Counter
from pathlib import Path


from . import achievements, paths, script, versions

FORMAT = 1
INIT_FIGHT = 0xE4DF                       # (fixed) A = the enemy number
END_BOSS, END_BOSS_BANK = 0xBB8D, 0       # (bank 0, DoEndFight) A = EN_DRAGONLORD2, stored in EnNumber
INIT_MUSIC, INIT_MUSIC_BANK = 0x81A0, 1   # (bank 1, InitMusicSFX) A = the music (1 to $1A) or the sound effect ($80 and more)
MAP_NUMBER, CHAR_X, CHAR_Y = 0x45, 0x3A, 0x3B
DOORS, TREASURES = 0x0C, 0x1C             # (cartridge RAM, DoorXPos-DoorYPos, TrsrXPos-TrsrYPos) 8 x and y of the doors opened and
                                          # the chests picked up on the current map
DOORS_JP, TREASURES_JP = versions.DOORS_AND_CHESTS_JP, versions.DOORS_AND_CHESTS_JP + 0x10      # (the Japanese: in the zero page)
OVERWORLD, WORLD = 1, 120                 # the overworld is 120 x 120 squares
DISCOVERED = 5                            # the overworld discovered around where the hero walked: 5 blocks
AROUND = [(dx, dy) for dy in range(-DISCOVERED, DISCOVERED + 1) for dx in range(-DISCOVERED, DISCOVERED + 1)
          if dx * dx + dy * dy <= DISCOVERED * DISCOVERED + DISCOVERED]          # (a round patch)
MUSIC_LAST, SOUND_FIRST = 0x1A, 0x80
# For the achievements: an enemy defeated (EnemyDefeated, EnNumber; the Dragonlord's second form: the end), an excellent move drawn, the blow that lands (PlyrHitEn: the enemy may dodge that
# move too, StartEnemyTurn then); what the hero is and holds (the internal RAM), read every CHECK_EVERY frames.
ENEMY_DEFEATED, EXCELLENT_MOVE, PLYR_HIT_EN, START_ENEMY_TURN = 0xE96B, 0xE628, 0xE69A, 0xEB1B
# What is said, noted for the achievements: the byte after the call (DoDialogHiBlock: $100 more), the same in the Japanese program: Erdrick's tablet, "But thou must!", the half of the world taken from the
# Dragonlord, the morning after a night at the inn with the princess, the golem asleep.
SAID = frozenset((0x103, 0xB6, 0xCA, 0x08, 0xF3))
EN_NUMBER, DRAGONLORD2, AXE_KNIGHT, HAUKSNESS = 0xE0, 0x27, 0x21, 0x03
LEVEL, GOLD, EQUIPMENT, KEYS, HERBS, BAG, SPELLS, HIT_POINTS = 0xC7, 0xBC, 0xBE, 0xBF, 0xC0, 0xC1, 0xCE, 0xC5
FLAGS = {"mods": 0xCF, "player": 0xDF, "story": 0xE4}
GOT_GWAELIN, CURSED = 0x01, 0xC0
CHECK_EVERY = 30
SETS = ("defeated", "owned", "events")    # the facts that are sets


SAVE_PLAY_TIME = 30                       # seconds between two writes of the play time


class PlayTime:
    """data/play_time.json (play_time-ja.json): how long the port ran, every session together (the whole
    time the game was open, not one save's), {format, seconds}; written every SAVE_PLAY_TIME seconds and when it closes."""
    def __init__(self, path):
        self.path, self.seconds, self.saved = Path(path), 0.0, time.monotonic()
        try:
            got = json.loads(self.path.read_text("utf-8")).get("seconds")
            self.seconds = float(got) if isinstance(got, (int, float)) and got >= 0 else 0.0
        except (OSError, ValueError, AttributeError):
            pass

    def add(self, seconds):
        self.seconds += max(0.0, min(seconds, 1.0))       # (a frame; a long stall: one second)

    def save(self, force=False):
        if not force and time.monotonic() - self.saved < SAVE_PLAY_TIME:
            return False
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_suffix(".tmp")
        temporary.write_text(json.dumps({"format": FORMAT, "seconds": round(self.seconds, 1)}), "utf-8")
        paths.replace(temporary, self.path)
        self.saved = time.monotonic()
        return True


class Progress:
    def __init__(self, machine, path):
        self.machine, self.path = machine, Path(path)
        folder = self.path.parent                         # (the other machine's file, .../nes/dq1 or .../famicom/dq1: one game, what was done in it is done here)
        self.twin = next((folder.parents[1] / b / folder.name / self.path.name for a, b in (("nes", "famicom"), ("famicom", "nes")) if folder.parent.name == a), None)
        self.enemies, self.maps, self.musics, self.sounds, self.chests, self.doors = set(), set(), set(), set(), set(), set()
        self.world = bytearray(WORLD * WORLD // 8)        # one bit a square of the overworld, row by row
        self.place = None                                 # (map, x, y) of the last frame
        self.listed = set()                               # (chest?, x, y) of the doors and chests in the lists at the last frame
        self.facts = self._no_facts()
        self.flags = {k: 0 for k in FLAGS}                # every flag the game set, whichever adventure, cheats or not (the hub's maps)
        self.opened = None                                # the adventure played: {"doors", "chests": {(map, x, y)}} it opened
        self.explored = None                              # and {"maps": {its numbers}, "world": the overworld's squares} (the hub's maps)
        self.was_cursed = False                           # (the hero cursed at the last check: its curse lifted since?)
        self.unlocked = {}                                # achievement -> when (seconds since 1970)
        self.reset_mark, self.strict = None, False        # the hub's last reset of the progression, as read; what a save holds tells nothing since
        self.held, self.before, self.carried = self._no_facts(), self._no_facts(), None      # (carried: what the hero held at the last check, how many)
        self.paused = lambda: False                       # (a cheat on: nothing noted for the achievements)
        self.off = False                                  # the normal game: nothing noted (no bonus from it), but a speedrun's own facts
        self.on_unlock = lambda name: None
        self.on_again = lambda name: None                  # an achievement unlocked before, reached again by the adventure (or without points)
        self.cheated = lambda: False                        # a cheat used in the adventure: no points
        self.unearned = {}                                  # achievement -> when, unlocked without points
        # (priming: until the first check, a "new" quest, "held" by what was loaded, or "untold")
        self.mine, self.done, self.priming, self.mine_changed = None, set(), None, False
        self.happened = self._no_facts()                  # what happened since the last check, done before by the adventure or not
        self.times = {}                                   # the adventure's: fact -> when it first came (seconds since 1970)
        self.on_end = lambda: set()                       # the Dragonlord defeated: the "end" conditions the adventure met
        self.frames = 0
        self.changed = False
        self._read()
        script.chain(machine, INIT_FIGHT, lambda cpu: self._enemy(cpu.a))
        script.chain(machine, END_BOSS, lambda cpu: self._enemy(cpu.a), bank=END_BOSS_BANK)
        script.chain(machine, INIT_MUSIC, lambda cpu: self._sound(cpu.a), bank=INIT_MUSIC_BANK)
        script.chain(machine, ENEMY_DEFEATED, self._defeated, first=True)     # (before the randomizer puts a boss back)
        self.excellent = False                            # (the blow under way is an excellent move)
        script.chain(machine, EXCELLENT_MOVE, lambda cpu: self._blow(True))
        script.chain(machine, PLYR_HIT_EN, lambda cpu: self._blow(False, landed=True))
        script.chain(machine, START_ENEMY_TURN, lambda cpu: self._blow(False))
        script.chain(machine, script.DIALOG_LO, lambda cpu: self._said(cpu, 0))
        script.chain(machine, script.DIALOG_HI, lambda cpu: self._said(cpu, 0x100))

    @staticmethod
    def _no_facts():
        return {"defeated": set(), "owned": set(), "level": 0, "spells": 0, "gold": 0, "flags": {k: 0 for k in FLAGS}, "events": set()}

    @classmethod
    def _all(cls, *some):
        """Several facts as one: whatever one of them has, the highest of their numbers."""
        out = cls._no_facts()
        for facts in some:
            out.update({k: out[k] | facts[k] for k in SETS}, **{k: max(out[k], facts[k]) for k in ("level", "spells", "gold")}, flags={k: out["flags"][k] | facts["flags"][k] for k in FLAGS})
        return out

    @classmethod
    def _facts_of(cls, facts):
        """Facts as kept in a file (lists) -> as kept here (sets), what is not valid dropped."""
        out = cls._no_facts()
        facts = facts if isinstance(facts, dict) else {}
        for name in SETS:
            out[name] = {x for x in facts.get(name, ()) if isinstance(x, (int, str))}
        for name in ("level", "spells", "gold"):
            if isinstance(facts.get(name), int):
                out[name] = facts[name]
        flags = facts.get("flags") if isinstance(facts.get("flags"), dict) else {}
        out["flags"] = {k: flags.get(k, 0) if isinstance(flags.get(k), int) else 0 for k in FLAGS}
        return out

    @staticmethod
    def _kept(facts):
        return {k: sorted(v, key=str) if isinstance(v, set) else dict(v) if isinstance(v, dict) else v for k, v in facts.items()}

    # --- the adventure played: what it did itself ---
    def adventure(self, record, new, timed=False):
        """The adventure played: its record ({"facts", "done"}, its rules' file), None for one played before it was kept (its
        first check counts as done); `new`: a new quest (nothing done); `timed`: a speedrun (the normal game's too: its moments)."""
        if self.off and not timed:
            self.mine, self.opened, self.explored = None, None, None
            return
        self.mine, self.done, self.mine_changed = self._no_facts(), set(), True
        self.held, self.carried = self._no_facts(), None
        if self.strict and not new and not (isinstance(record, dict) and record.get("reset") == self.reset_mark):     # (of before the reset: it begins again)
            record = {"held": self._kept(self._all(*(self._facts_of((record or {}).get(k)) for k in ("facts", "held"))))}
        self.before = self._facts_of(record.get("held")) if self.strict and not new else self._no_facts()
        self.priming = "new" if new else "held" if isinstance(record, dict) else "untold"
        self.opened, self.was_cursed, self.times = {"doors": set(), "chests": set()}, False, {}
        self.explored = {"maps": set(), "world": bytearray(WORLD * WORLD // 8)}
        if new:
            return
        if isinstance(record, dict):
            got = record.get("opened") if isinstance(record.get("opened"), dict) else {}
            self.opened = {k: {tuple(c) for c in got.get(k, ()) if isinstance(c, list) and len(c) == 3 and all(isinstance(n, int) for n in c)}
                           for k in ("doors", "chests")}
            got = record.get("explored") if isinstance(record.get("explored"), dict) else {}
            self.explored["maps"] = {n for n in got.get("maps", ()) if isinstance(n, int)}
            try:
                world = base64.b64decode(got.get("world") or "")
            except (ValueError, TypeError):
                world = b""
            if len(world) == len(self.explored["world"]):
                self.explored["world"][:] = world
            self.mine = self._facts_of(record.get("facts"))
            self.done = {n for n in record.get("done", ()) if n in achievements.POINTS}
            times = record.get("times") if isinstance(record.get("times"), dict) else {}
            self.times = {k: v for k, v in times.items() if isinstance(k, str) and isinstance(v, (int, float))}
            self.mine_changed = "facts" not in record

    def adventure_record(self):
        """The adventure's record to keep, when it changed since the last call; else None."""
        if self.mine is None or not self.mine_changed:
            return None
        self.mine_changed = False
        return {"facts": self._kept(self.mine), "done": sorted(self.done), "times": dict(self.times),
                "opened": {k: sorted(list(c) for c in v) for k, v in (self.opened or {}).items()},
                **({"explored": {"maps": sorted(self.explored["maps"]), "world": base64.b64encode(bytes(self.explored["world"])).decode("ascii")}}
                   if self.explored else {}), **({"reset": self.reset_mark, "held": self._kept(self.before)} if self.strict else {})}

    def loaded(self):
        """A state loaded (a savestate, a battle replayed): what the hero was before it says nothing of this moment, and what it
        holds unlocks nothing."""
        self.was_cursed = False
        self.held, self.carried = self._no_facts(), None
        self.frames = CHECK_EVERY - 1                     # (checked at the next frame)
        if self.mine is not None and self.priming != "untold":
            self.priming = "held"

    def _read(self):
        data, other = self._file(self.path), self._file(self.twin) if self.twin else {}
        if not data and not other:
            return
        reset, self.strict = data.get("reset"), data.get("strict") is True
        data = achievements.together(data, other) if other else data
        self.reset_mark = reset
        self.facts = self._facts_of(data.get("facts"))
        got = data.get("flags") if isinstance(data.get("flags"), dict) else {}
        self.flags = {k: got[k] if isinstance(got.get(k), int) else 0 for k in FLAGS}
        got = data.get("achievements") if isinstance(data.get("achievements"), dict) else {}
        self.unlocked = {k: v for k, v in got.items() if k in achievements.POINTS and isinstance(v, (int, float))}
        got = data.get("unearned") if isinstance(data.get("unearned"), dict) else {}
        self.unearned = {k: v for k, v in got.items() if k in achievements.POINTS and k not in self.unlocked and isinstance(v, (int, float))}
        numbers = lambda name: {n for n in data.get(name, ()) if isinstance(n, int)}
        self.enemies, self.maps, self.musics, self.sounds = numbers("enemies"), numbers("maps"), numbers("musics"), numbers("sounds")
        places = lambda name: {tuple(c) for c in data.get(name, ()) if isinstance(c, list) and len(c) == 3 and all(isinstance(n, int) for n in c)}
        self.chests, self.doors = places("chests"), places("doors")
        self.facts["events"] |= self._places(self.maps, self.chests)      # (those of before they were noted one by one)
        try:
            world = base64.b64decode(data.get("world", ""))
        except (ValueError, TypeError):
            world = b""
        if len(world) == len(self.world):
            self.world[:] = world

    @staticmethod
    def _file(path):
        try:
            data = json.loads(path.read_text("utf-8"))
        except (OSError, ValueError):
            return {}
        return data if isinstance(data, dict) else {}

    @staticmethod
    def _places(maps, chests):
        """The facts of the towns visited and the chests opened."""
        return {f"town.{n}" for n in maps if n in achievements.TOWNS} | {"chest.{}.{}.{}".format(*c) for c in chests}

    def _add(self, found, value):
        if value not in found and not self.off:
            found.add(value)
            self.changed = True

    # --- the hooks (the game's code goes on) ---
    def _enemy(self, number):
        self._add(self.enemies, number)
        return False

    def _sound(self, number):
        if 0 < number <= MUSIC_LAST:
            self._add(self.musics, number)
        elif number >= SOUND_FIRST:
            self._add(self.sounds, number)
        return False

    # --- what unlocks the achievements ---
    def _was_held(self, name, value):
        """Whether what was loaded had this fact (after a reset: nothing new); as long as it is looked at, it does."""
        if name in SETS:
            if self.priming:
                self.held[name].add(value)
            return value in self.held[name]
        if self.priming:
            self.held[name] = max(value, self.held[name])
        return value <= self.held[name]

    def _fact(self, name, value, now=False):
        """Notes a fact (now: it has just come, whatever was loaded)."""
        if self.paused() or self.strict and self.priming != "new" and not now and self._was_held(name, value):
            return
        if self.cheated() or self.off:                    # (the adventure's own facts only)
            pass
        elif name in SETS:
            self._add(self.facts[name], value)
        elif value > self.facts[name]:
            self.facts[name] = value
            self.changed = True
        mine = self.mine
        if mine is not None and (value not in mine[name] if name in SETS else value > mine[name]):
            if name in SETS:
                mine[name].add(value)
                self._stamp(f"{name}.{value}")
            else:
                mine[name] = value
            self.mine_changed = True

    def _stamp(self, fact):
        """When the adventure first had `fact` (its journal's dates; an adventure kept before: none for what it held then)."""
        if self.mine is not None and fact not in self.times and self.priming != "untold":
            self.times[fact] = round(time.time())

    def _happen(self, name, value):
        """A fact that has just happened (`_fact`: one that is so)."""
        self._fact(name, value, now=True)
        self.happened[name].add(value)

    def _event(self, name):
        self._happen("events", name)
        self._check()
        return False

    def _blow(self, excellent, landed=False):
        if landed and self.excellent:
            self._event("excellent")
        self.excellent = excellent
        return False

    def _said(self, cpu, block):
        back = self.machine.ram[0x100 + (cpu.s + 1 & 0xFF)] | self.machine.ram[0x100 + (cpu.s + 2 & 0xFF)] << 8      # (the call's last byte: the number is the one after it)
        n = block + cpu.read(back + 1 & 0xFFFF)
        return self._event(f"said.{n:x}") if n in SAID else False

    def _defeated(self, cpu):
        ram = self.machine.ram
        enemy = ram[EN_NUMBER]
        self._happen("defeated", enemy)
        self._happen("events", "victory")
        self._happen("events", f"defeated.{enemy}")
        if enemy == AXE_KNIGHT and ram[MAP_NUMBER] == HAUKSNESS:
            self._happen("events", "axe_knight")
        if ram[HIT_POINTS] == 1:                            # (by a thread: won with 1 HP left)
            self._happen("events", "by_a_thread")
        if enemy == DRAGONLORD2:
            if ram[FLAGS["player"]] & GOT_GWAELIN:
                self._happen("events", "dragonlord_gwaelin")
            self._end(self.on_end())
        self._check()
        return False

    def _hero(self):
        ram = self.machine.ram
        for name, address in FLAGS.items():
            bits = ram[address]
            if self.strict and self.priming != "new":
                if self.priming:
                    self.held["flags"][name] |= bits
                bits &= ~self.held["flags"][name]
            if bits & ~self.flags[name] and not self.paused() and not self.off:
                self.flags[name] |= bits
                self.changed = True
            if bits & ~self.facts["flags"][name] and not self.paused() and not self.cheated() and not self.off:
                self.facts["flags"][name] |= bits
                self.changed = True
            if self.mine is not None and bits & ~self.mine["flags"][name] and not self.paused():
                for bit in (1 << b for b in range(8)):
                    if bits & ~self.mine["flags"][name] & bit:
                        self._stamp(f"flags.{name}.{bit}")
                self.mine["flags"][name] |= bits
                self.mine_changed = True
        self._fact("level", ram[LEVEL])
        self._fact("spells", bin(ram[SPELLS]).count("1") + bin(ram[FLAGS["mods"]] & 0x03).count("1"))
        self._fact("gold", ram[GOLD] | (ram[GOLD + 1] << 8))
        equipment = ram[EQUIPMENT]
        carried = Counter({f"{key}.{value}": 1 for key, value in (("weapon", equipment >> 5), ("armor", (equipment >> 2) & 7), ("shield", equipment & 3)) if value})
        carried.update({k: ram[at] for k, at in (("key", KEYS), ("herb", HERBS)) if ram[at]})
        carried.update(f"item.{item}" for i in range(4) for item in (ram[BAG + i] & 0x0F, ram[BAG + i] >> 4) if item)
        was, self.carried = self.carried, carried
        for item, many in carried.items():                # (one more of it than at the last check: it has just been had)
            self._fact("owned", item, now=was is not None and not self.priming and many > was.get(item, 0))
        cursed = bool(ram[FLAGS["mods"]] & CURSED)
        if cursed:
            self._fact("events", "cursed")
        elif self.was_cursed and not self.paused():          # (the curse lifted: the same adventure, no state loaded since)
            self._fact("events", "uncursed")
        self.was_cursed = cursed

    def _check(self):
        """Unlocks what the adventure reaches, as it happens; what was unlocked before: on_again. What it had reached when it was
        loaded, and, in a new quest, the counts (every adventure's): done, without a word."""
        happened, self.happened = self.happened, self._no_facts()
        if self.paused() or self.off:
            return
        cheated, whole = self.cheated(), None
        if self.strict and self.mine is not None and self.priming != "new":     # (after a reset: what the new facts complete, with what was there before)
            before = self._all(self.before, self.held)
            if self.priming and before != self.before:
                self.before, self.mine_changed = before, True
            whole = self._all(before, self.mine)
        for name, _, kind in achievements.LIST:
            count = kind[0] in ("count", "events")
            now = not count and achievements.reached(kind, happened) or whole is not None and not self.priming and name not in self.done and achievements.reached(kind, whole) and not achievements.reached(kind, before)
            if (name in self.done or self.mine is None) and (not now or cheated or name in self.unlocked):
                continue
            if not now and not achievements.reached(kind, self.facts if count and not cheated else self.mine):
                continue
            if not now and (self.priming in ("held", "untold") or self.priming == "new" and count):
                self._done(name, again=False)
            elif name in self.unlocked:
                self._done(name, again=True)
            elif cheated:
                self._done(name, again=False)
                self._unearn(name)
            else:
                self._unlock(name)
        if self.priming == "untold":                                  # (an adventure kept before: what it did and cannot tell, done)
            for name, _, kind in achievements.LIST:
                if kind[0] in ("event", "events", "count") and name in self.unlocked and name not in self.done:
                    self._done(name, again=False)

    def _done(self, name, again):
        self.done.add(name)
        self.mine_changed = True
        if again:
            self.on_again(name)

    def _unearn(self, name):
        """Unlocked without points (a cheat used in the adventure): its card dashed."""
        if name not in self.unearned:
            self.unearned[name] = round(time.time(), 3)
            self.changed = True
        self.on_again(name)

    def _unlock(self, name):
        self.unlocked[name] = round(time.time(), 3)
        self.unearned.pop(name, None)
        self.changed = True
        if self.mine is not None:
            self.done.add(name)
            self.mine_changed = True
        self.on_unlock(name)

    def _end(self, met):
        if self.off:
            return
        for name, _, kind in achievements.LIST:
            if kind[0] == "end" and kind[1] in met:
                if name not in self.unlocked and self.cheated():
                    if self.mine is not None:
                        self.done.add(name)
                    self._unearn(name)
                elif name not in self.unlocked:
                    self._unlock(name)
                elif self.mine is not None and name not in self.done:
                    self._done(name, again=True)

    def progress_of(self, name):
        """(done, total) of an incremental achievement, else None."""
        kind = next(k for n, _, k in achievements.LIST if n == name)
        return achievements.progress_of(kind, self.facts)

    # --- after each frame ---
    def frame(self):
        if self.off and self.mine is None:
            return
        ram, cart = self.machine.ram, self.machine.prg_ram
        doors, chests = DOORS, TREASURES
        if versions.japanese(self.machine):
            cart, doors, chests = ram, DOORS_JP, TREASURES_JP
        self.frames += 1
        if self.frames % CHECK_EVERY == 0 and ram[MAP_NUMBER]:
            self._hero()
            self._check()
            if not self.paused():
                self.priming = None
        place = (ram[MAP_NUMBER], ram[CHAR_X], ram[CHAR_Y])
        if place[0] and place != self.place:
            self.place = place
            self._add(self.maps, place[0])
            if place[0] in achievements.TOWNS:
                self._fact("events", f"town.{place[0]}", now=not self.priming)
            if place[0] == OVERWORLD and not self.off:
                self._see(place[1], place[2])
            if self.explored is not None and not self.paused():     # (the adventure's own: its maps, its overworld)
                if place[0] not in self.explored["maps"]:
                    self.explored["maps"].add(place[0])
                    self._stamp(f"maps.{place[0]}")
                    self.mine_changed = True
                if place[0] == OVERWORLD and self._see(place[1], place[2], self.explored["world"]):
                    self.mine_changed = True
        # (a door or chest that enters the lists: the current map's; those already there belong to the map before, the game
        # clearing its lists only after it changed the map number)
        listed = {(found is self.chests, cart[i], cart[i + 1]) for found, at in ((self.doors, doors), (self.chests, chests))
                  for i in range(at, at + 16, 2) if cart[i] or cart[i + 1]}
        if place[0] and not (self.strict and self.priming == "held"):            # (after a reset: those of what was loaded are not opened now)
            for chest, x, y in listed - self.listed:
                self._add(self.chests if chest else self.doors, (place[0], x, y))
                if chest:
                    self._fact("events", f"chest.{place[0]}.{x}.{y}", now=True)
                if self.opened is not None and not self.paused():          # (the adventure's too)
                    self.opened["chests" if chest else "doors"].add((place[0], x, y))
                    self.mine_changed = True
        self.listed = listed

    def _see(self, x, y, world=None):
        """The squares around (x, y) discovered (in `world`: an adventure's; else the progression's). -> whether one was new."""
        bits, new = self.world if world is None else world, False
        for dx, dy in AROUND:
            column, row = x + dx, y + dy
            if 0 <= column < WORLD and 0 <= row < WORLD:
                n = row * WORLD + column
                if not bits[n >> 3] & (0x80 >> (n & 7)):
                    bits[n >> 3] |= 0x80 >> (n & 7)
                    new = True
        if new and world is None:
            self.changed = True
        return new

    def seen(self, x, y):
        n = y * WORLD + x
        return bool(self.world[n >> 3] & (0x80 >> (n & 7)))

    def _follow_reset(self):
        """The hub emptied the progression since it was read: the port starts again from the file (what it noted since is lost)."""
        try:
            mark = json.loads(self.path.read_text("utf-8")).get("reset")
        except (OSError, ValueError, AttributeError):
            mark = None
        if mark == self.reset_mark:
            return False
        self.enemies, self.maps, self.musics, self.sounds, self.chests, self.doors = set(), set(), set(), set(), set(), set()
        self.world = bytearray(WORLD * WORLD // 8)
        self.facts, self.unlocked, self.unearned, self.flags, self.strict = self._no_facts(), {}, {}, {k: 0 for k in FLAGS}, False
        was = {"facts": self._kept(self.mine), "held": self._kept(self.before)} if self.mine is not None else None
        self._read()
        self.reset_mark = mark
        if self.strict and was is not None:               # (the adventure played begins again too)
            self.adventure(was, False, timed=True)
        return True

    def save(self):
        """Writes data/progress.json when something new was seen. True when it was written."""
        if self._follow_reset() or not self.changed:
            self.changed = False
            return False
        facts = {k: sorted(v, key=str) if isinstance(v, set) else v for k, v in self.facts.items()}
        data = {"format": FORMAT, "enemies": sorted(self.enemies), "maps": sorted(self.maps), "musics": sorted(self.musics),
                "sounds": sorted(self.sounds), "chests": sorted(list(c) for c in self.chests),
                "doors": sorted(list(c) for c in self.doors), "flags": self.flags,
                "world": base64.b64encode(bytes(self.world)).decode("ascii"), "facts": facts, "achievements": self.unlocked, **({"unearned": self.unearned} if self.unearned else {}),
                **({"reset": self.reset_mark} if self.reset_mark is not None else {}), **({"strict": True} if self.strict else {})}
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_suffix(".tmp")
        temporary.write_text(json.dumps(data, separators=(",", ":")), "utf-8")
        paths.replace(temporary, self.path)
        self.changed = False
        return True
