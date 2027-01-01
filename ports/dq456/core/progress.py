"""What the player has seen of a game (DQ IV, V or VI), whichever adventure (what Dragon Warrior has, the same way, ports/dw/progress.py: the hub's
gallery and jukebox unlock it as it is played; and the achievements): the monsters met, the maps entered, the musics and sound effects heard, and the facts
of the achievements (persistence/achievements.py: what was done, `facts`, and what it unlocked, with when; their descriptions with the game's names in
each language played, `texts`, for the hub; achievements.of: each game's; DQ V and VI: core/progress_v2.py). Kept in
<saves>/progress.json (the game's saves folder: data/saves/dq4); only ever grows (a lost adventure keeps what it showed). The hub may empty it (its progression reset: a new "reset" mark), which
the port then follows instead of writing back what it had.

Nothing is noted while a battle is replayed (`paused`), nor in the normal game (`off`: only its run's end told, `on_final`, and, timed, what it did itself, `mine`: its speedrun's moments). An adventure where a cheat was used (`cheated`) notes what it does for itself only: an
achievement it reaches that was not unlocked is unlocked without points (`unearned`, its card dashed; unlocked later in an adventure without cheats, it
gives them). Each adventure keeps what it did itself too (`mine`, the same facts, and `done`: the achievements its facts reached; kept in its rules'
file, game_rules "achievements"; `times`: when the facts of the hub's journal first came; `explored`, the maps it entered, `opened`, what it opened there, empty containers too, and `worlds`, the tiles of
the world maps its party came near: the hub's maps): an achievement already unlocked that the adventure reaches again calls
`on_again` (its card again, dashed, no points).

No achievement is retroactive: it is unlocked when the adventure reaches it, as it happens; what a save or a savestate held when it was loaded (`priming`) unlocks
nothing, but a battle won or a message shown again then does (`happened`).

After a reset (`strict`, in the file), what a save holds as it is loaded (`held`) is not noted either, only what comes then: an item more, a level, a count or a switch it had not; and with it what leads to it (a
companion's level: the companion; what it learns: all it knows; a count, a level: the achievements of the lower ones). The adventure's record begins again too, with the mark of the reset; what it had done
before stays apart in it (`before`: "held"), for what something new completes, and for the earlier steps of the hub's journal.

Where it comes from (the window gives it, Game._step):
- the battles finished (core/history.py: the battle sensor's report, its monsters and whether each was defeated; a monster arena fight is not the party's)
  and the messages shown (their numbers; only those an achievement needs are kept);
- the engine's packets of the step (its sounds: 35 a sound effect, 37 a music), its map;
- every CHECK_EVERY steps, the game's own state (DQ IV's; DQ V and VI: core/progress_v2.py): the chapter, the story's switches (g_GlobalFlag: the hub's journal), the party's members, their levels and items, the bag, the gold,
  the medals given to the mini medal king (g_Party + 0x2f0), the containers taken (the "taken" flags, StageStatus + 0x15a, of the randomizer's catalog's
  containers), the bestiary (g_BattleResult: a page met, defeated, its item obtained), the destinations of Zoom (StageStatus + 0x118, the chapter 5 ones of
  cmn::CommonRuraData::storyFlagCompare);
- an excellent move: its message in a battle, then the damage it does (EXCELLENT: the engine draws it before the target dodges);
- the casino (Engine.casino_events): the slot machine's jackpot, a monster arena bet won on the highest odds, poker's double or nothing to its end;
  Pioneer Town's stages (its maps ss1out to ss5out).
"""
import base64
import json
import os
import struct
import time
import zlib
from collections import Counter

from ports.dq456.persistence import achievements as A
from ports.dq456.persistence.write_dir import atomic_write

FORMAT = 1
FILE = 'progress.json'
# a member's own statistics, its equipment left out, in HaveStatus: where each is, its size (strength, agility, resilience, wisdom, luck or style, HP and MP at most)
STATISTICS = {'dq4': ((0x1c, 2), (0x20, 1), (0x1e, 2), (0x21, 1), (0x2a, 1), (0x24, 2), (0x28, 2)), 'dq5': ((0x28, 2), (0x34, 1), (0x2a, 2), (0x35, 1), (0x36, 1), (0x2e, 2), (0x32, 2)),
              'dq6': ((0x28, 2), (0x38, 2), (0x2a, 2), (0x3a, 2), (0x3c, 2), (0x2e, 2), (0x34, 2))}
CHECK_EVERY = 30
G_PARTY, ORIGINAL, G_STORY, G_STAGE, G_GAME = ('_ZN6status7g_PartyE', '_ZN6status9PartyData15originalPlayer_E', '_ZN6status7g_StoryE',
                                              '_ZN6status7g_StageE', '_ZN6status6g_GameE')
SWITCHES, SWITCHES_SIZE = '_ZN6status12g_GlobalFlagE', 128      # the story's switches, one bit each (the scripts' cmd_set_flag)
RESULT, EXCEL = '_ZN6status14g_BattleResultE', '_ZN6status10excelParamE'
RURA_TABLE = '_ZN3cmn14CommonRuraData16storyFlagCompareE'
PARTY_MEMBERS, PARTY_SLOTS, STRIDE, HAVE_STATUS, HAVE_STATUS_INFO = 0x304, 13, 0x530, 0x58, 0x10
LEVEL = 0xe                                                   # HaveStatus + 0xe: the level (byte)
GUEST = 0xf                                                   # HaveStatus + 0xf: 0 for a guest (the game does not level it up)
GOLD, MEDALS_GIVEN, BAG = 0x2e0, 0x2f0, 0x10                   # g_Party + ...: the gold, the medals given to the mini medal king, the bag (BaseHaveItem)
INVENTORY, WORN = 0x78, 0x150 + 0xc                            # HaveStatusInfo + 0x78: the items (BaseHaveItem: + 8 the slots, 4 bytes each, + 0x10 their number);
                                                               # + 0x15c: the weapon, armour, shield, helmet and accessory worn
CURSED = '_ZNK6status14HaveStatusInfo7isSpellEv'
ACTIONS = {'dq4': (0xc0, 24), 'dq5': (0x138, 18)}             # HaveStatusInfo + ...: what a member has learned, 6 bytes each (u16 its battle form, its field form)
FURN_FLAGS, RURA_FLAGS, RURA_ENTRIES = 0x15a, 0x118, 0x2a      # StageStatus; the Zoom table's 42 (bit, chapter) pairs
CHAPTER = 4                                                    # g_Story + 4
PLAY_TIME = 4                                                  # g_Game + 4: play time, 1/60 s
BOOK_SEEN, BOOK_MONSTERS, BOOK_ENTRY = 0x4ec, 0x51c, 6         # g_BattleResult: the "met" bits, the pages' monsters (u16), 6 bytes a page (defeated u16, item u16)
MONSTER_ROW, MONSTER_DROP = 0x3c, 0x10                         # excelParam + 0x80 -> the monsters' table: + 0x10 the item they drop
GLOBAL_STADIUM = 0x1c
TOWN_STAGES = tuple('ss%dout' % n for n in range(6))           # Pioneer Town's maps, one a stage: the empty land, its four stages, the castle
SETS = ("beaten", "owned", "joined", "events", "switches", "dropped")      # the facts that are sets (dropped: the monsters whose item the party got)
DATED = ("owned", "joined", "chapter", "switches")             # the facts whose time is kept (the journal's)
WORLD_SIZES = {'dq4': (256, 192, 192), 'dq5': (256, 192, 192, 192), 'dq6': (256, 256, 256, 192)}      # the world maps' sizes (tiles)
SIGHT, FIELD_TYPE = 6, 4                                       # how far around the party they are explored; g_Global + 4: the one shown
OPENS = 2                                                      # an object's animation as it is opened or broken (TownFurnitureObject::openObject; one opened before is loaded with 3)
WORLDS_EVERY = 300                                             # the steps between two writes of the tiles explored
EXCELLENT = {'dq4': 801052, 'dq5': 801046, 'dq6': 801140}      # "an excellent move!", said of the party alone (an enemy's: 3 further); the damage it does: 6 further
DOUBLE_OVER, DOUBLE_TWELFTH, DOUBLE_WON = 824035, 824039, 824049        # poker's double or nothing: over 10000 tokens; its twelfth round; a round won


class Progress:
    _cursed = frozenset()                                         # (the members wearing something cursed at the last check)

    def __init__(self, folder, game='dq4'):
        self.path = os.path.join(folder, FILE) if folder else None
        self.A = A.of(game)                                       # the game's achievements
        self.game, self.list, self.points = game, self.A.LIST, self.A.POINTS
        self.off = False                                          # the normal game: nothing noted at all (the Dragon Warrior port's `off`)
        self.enemies, self.maps, self.musics, self.sounds = set(), set(), set(), set()
        self.facts = self._no_facts()
        self.unlocked, self.unearned = {}, {}                    # achievement -> when (seconds since 1970); unlocked without points
        self.reset_mark, self.strict = None, False
        self.held, self.before = self._no_facts(), self._no_facts()
        self._forget()
        self.texts = {}                                           # {language: {achievement: its description with the game's names}} (the hub shows them: it has no engine)
        self.paused = lambda: False                              # (a battle replayed: nothing noted)
        self.cheated = lambda: False                              # a cheat used in the adventure: no points
        self.settled = lambda: True                               # what was loaded is whole: the player moves, or fights
        self.on_unlock = lambda name: None
        self.on_again = lambda name: None                         # an achievement reached again by the adventure (or without points)
        self.on_wipe = lambda: None                               # the party wiped out (the adventure's rules count it)
        self.end_conditions = lambda engine: set()                # Psaro defeated: the "end" conditions the adventure met (achievements.ends)
        self.on_final = lambda: None                               # Psaro the Manslayer defeated (core/speedrun.py: the run's end)
        self.mine, self.done, self.priming, self.mine_changed = None, set(), None, False      # (priming: until the first check, 'new' game, 'held' by what was loaded, 'untold')
        self.happened = self._no_facts()                          # what happened since the last check, whether the adventure had done it before or not
        self.explored, self.worlds, self._tile, self._worlds_changed = set(), {}, None, False      # the adventure's: its maps; world -> its tiles explored (a bit each)
        self.opened = {}                                          # the adventure's: map -> its objects opened or broken (their numbers), a container with nothing in it too (the game keeps the others alone)
        self.seeds, self.seeds_since, self._stats = [], None, {}   # the adventure's: what its seeds gave (_seeds), noted from that play time on (none: not yet), the statistics at the last check
        self.times = {}                                           # the adventure's: fact -> when it first came (seconds since 1970); none for what was loaded with it (`priming`)
        self.changed = False
        self.steps = 0
        self._arena = False                                       # (the battle played is a monster arena fight)
        self._excellent = False                                   # (an excellent move said, its damage not yet)
        self._twelfth = False                                     # (poker: the twelfth round of double or nothing under way)
        self._catalog = None                                      # (the containers' "taken" flags; the bestiary's pages with an item to drop)
        self._read()

    @staticmethod
    def _no_facts():
        return {**{name: set() for name in SETS}, "chapter": 0, "level": 0, "gold": 0, "levels": {}, "counts": {}}

    @classmethod
    def _all(cls, *some):
        """Several facts as one: whatever one of them has, the highest of their numbers."""
        out = cls._no_facts()
        for facts in some:
            for name, v in facts.items():
                if name in SETS: out[name] |= v
                elif isinstance(v, dict): out[name] = {k: max(v.get(k, 0), out[name].get(k, 0)) for k in {**v, **out[name]}}
                else: out[name] = max(v, out[name])
        return out

    def _forget(self):
        """What was loaded is looked at anew; the last check's: the items carried, the party, what each knows, its vocation."""
        self.held = self._no_facts(); self._carried, self._party, self._known, self._jobs = None, None, {}, {}

    @classmethod
    def _facts_of(cls, facts):
        """Facts as kept in a file (lists) -> as kept here (sets), what is not valid dropped."""
        out = cls._no_facts(); facts = facts if isinstance(facts, dict) else {}
        for name in SETS:
            out[name] = {x for x in facts.get(name, ()) if isinstance(x, (int, str)) and not isinstance(x, bool)}
        for name in ("chapter", "level", "gold"):
            if isinstance(facts.get(name), int) and not isinstance(facts.get(name), bool): out[name] = facts[name]
        for name in ("levels", "counts"):
            got = facts.get(name) if isinstance(facts.get(name), dict) else {}
            out[name] = {str(k): v for k, v in got.items() if isinstance(v, int) and not isinstance(v, bool)}
        return out

    @staticmethod
    def _kept(facts):
        return {k: sorted(v, key=str) if isinstance(v, set) else dict(v) if isinstance(v, dict) else v for k, v in facts.items()}

    # --- the adventure played: what it did itself ---
    def adventure(self, record, new):
        """The adventure played: its record ({"facts", "done", "times"}, its rules' file), None for one played before it was kept (what was unlocked counts as
        done, without a date); `new`: a new game (nothing done)."""
        self.mine, self.done, self.mine_changed = self._no_facts(), set(), True; self._cursed = frozenset(); self._forget()
        if self.strict and not new and not (isinstance(record, dict) and record.get("reset") == self.reset_mark):          # (of before the reset: it begins again; its seeds stay, the game keeps nothing of them)
            record = record if isinstance(record, dict) else {}
            record = {"maps": [], "held": self._kept(self._all(*(self._facts_of(record.get(k)) for k in ("facts", "held")))), **{k: record[k] for k in ("seeds", "seeds_since") if k in record}}
        self.before = self._facts_of(record.get("held")) if self.strict and not new else self._no_facts()
        self.priming = 'new' if new else 'held' if isinstance(record, dict) else 'untold'
        self.times = {}
        record_ = record if isinstance(record, dict) and not new else {}
        self.explored = set() if new else {m for m in record_["maps"] if isinstance(m, str)} if isinstance(record_.get("maps"), list) else set(self.maps)      # (kept before: all those seen)
        self.worlds, self._tile, self._worlds_changed = self._worlds_of(record_.get("worlds")), None, False
        seeds = record_.get("seeds") if isinstance(record_.get("seeds"), list) else None
        self.seeds, self._stats = [list(x) for x in seeds or () if isinstance(x, list) and len(x) == 4 and all(isinstance(v, (int, float)) for v in x)], {}
        self.seeds_since = 0 if new else record_.get("seeds_since") if seeds is not None and isinstance(record_.get("seeds_since"), (int, float)) else None
        opened = record_.get("opened") if isinstance(record_.get("opened"), dict) else {}
        self.opened = {m: {i for i in v if isinstance(i, int)} for m, v in opened.items() if isinstance(v, list)}
        if new: return
        if isinstance(record, dict):
            times = record.get("times")
            if isinstance(times, dict): self.times = {k: v for k, v in times.items() if isinstance(v, (int, float))}
            self.mine = self._facts_of(record.get("facts")); self.done = {n for n in record.get("done", ()) if n in self.points}; self.mine_changed = "facts" not in record

    def loaded(self):
        """A savestate loaded: what it holds unlocks nothing."""
        self._cursed = frozenset(); self._stats = {}; self.steps = CHECK_EVERY - 1; self._forget()          # (checked at the next step)
        if self.mine is not None and self.priming != 'untold': self.priming = 'held'

    def set_texts(self, language, texts):
        """The achievements' descriptions in `language`, with the game's names (the window: once per language)."""
        if self.texts.get(language) != texts: self.texts[language] = dict(texts); self.changed = True

    def adventure_record(self):
        """The adventure's record to keep, when it changed since the last call; else None."""
        if self.mine is None or not self.mine_changed: return None
        self.mine_changed = False
        record = {"facts": self._kept(self.mine), "done": sorted(self.done), "times": dict(self.times)}
        record.update(maps=sorted(self.explored), opened={m: sorted(v) for m, v in self.opened.items()}, worlds={str(n): base64.b64encode(zlib.compress(bytes(b))).decode() for n, b in self.worlds.items()})
        if self.seeds_since is not None: record.update(seeds=self.seeds, seeds_since=self.seeds_since)
        if self.strict: record.update(reset=self.reset_mark, held=self._kept(self.before))
        self._worlds_changed = False
        return record

    def _seeds(self, engine, members):
        """The seeds eaten: a statistic higher out of a battle with the level unchanged, [the game's play time, the member, which of STATISTICS, by how much]; those of a later moment than now (an older save
        taken again) forgotten. shortcut: an adventure kept in two logs that went each its own way shares one list, a list a log if he plays so."""
        now = play_seconds(engine)
        if now is None or engine.state.part == _part_battle(engine): return
        if self.seeds_since is None: self.seeds_since = round(now); self.mine_changed = True
        kept = [x for x in self.seeds if x[0] <= now + 1]
        if len(kept) < len(self.seeds): self.seeds, self.mine_changed = kept, True
        was, self._stats = self._stats, {}
        for n, hs in members:
            raw = bytes(engine.core.mem(hs, 0x40)); here = [int.from_bytes(raw[at:at + size], 'little') for at, size in STATISTICS[self.game]]; level = raw[engine.cheats.LEVEL]
            self._stats[n] = (level, here)
            if was.get(n, (None,))[0] != level: continue
            for i, (a, b) in enumerate(zip(was[n][1], here)):
                if b > a: self.seeds.append([round(now), n, i, b - a]); self.mine_changed = True

    def _worlds_of(self, kept):
        """The tiles of the worlds as kept in a file -> as kept here, what is not valid dropped."""
        out = {}
        for n, size in enumerate(WORLD_SIZES[self.game]):
            try: raw = zlib.decompress(base64.b64decode(kept[str(n)]))
            except (KeyError, TypeError, ValueError, zlib.error): continue
            if len(raw) == size * size // 8: out[n] = bytearray(raw)
        return out

    def _explore(self, engine, st, game_map):
        """What the adventure explores: the map it is on, what it opens there; on a world map, the tiles around its party (written every WORLDS_EVERY steps)."""
        if isinstance(game_map, str) and game_map:
            if game_map not in self.explored: self.explored.add(game_map); self.mine_changed = True
            opens = set()
            for kind, *v in getattr(st, 'object_cmds', ()):
                if kind == 'map': opens = set()                   # (what comes before: the map left's)
                elif kind == 'anim' and v[1] == OPENS: opens.add(v[0])
            if opens - self.opened.get(game_map, set()): self.opened.setdefault(game_map, set()).update(opens); self.mine_changed = True
        if self._worlds_changed and self.steps % WORLDS_EVERY == 0: self.mine_changed = True
        cam = (getattr(st, 'field', None) or {}).get('cam') if st.part == _part_field() else None
        tile = (int(cam[0]) >> 4, int(cam[1]) >> 4) if cam else None
        if tile == self._tile: return
        self._tile = tile
        if tile is None: self.mine_changed = self.mine_changed or self._worlds_changed; return          # (the world map left)
        n = struct.unpack('<I', engine.core.mem(engine._global() + FIELD_TYPE, 4))[0]
        if n >= len(WORLD_SIZES[self.game]): return
        size = WORLD_SIZES[self.game][n]; bits = self.worlds.setdefault(n, bytearray(size * size // 8))
        for dy in range(-SIGHT, SIGHT + 1):
            for dx in range(-SIGHT, SIGHT + 1):
                if dx * dx + dy * dy > SIGHT * SIGHT + 4: continue
                i = (tile[1] + dy) % size * size + (tile[0] + dx) % size
                if not bits[i >> 3] & 0x80 >> (i & 7): bits[i >> 3] |= 0x80 >> (i & 7); self._worlds_changed = True

    def _read(self):
        try:
            with open(self.path, encoding='utf-8') as f: data = json.load(f)
        except (OSError, ValueError, TypeError): return
        if not isinstance(data, dict): return
        self.reset_mark, self.strict = data.get("reset"), data.get("strict") is True
        self.facts = self._facts_of(data.get("facts"))
        got = data.get("achievements") if isinstance(data.get("achievements"), dict) else {}
        self.unlocked = {k: v for k, v in got.items() if k in self.points and isinstance(v, (int, float))}
        got = data.get("unearned") if isinstance(data.get("unearned"), dict) else {}
        self.unearned = {k: v for k, v in got.items() if k in self.points and k not in self.unlocked and isinstance(v, (int, float))}
        numbers = lambda name: {n for n in data.get(name, ()) if isinstance(n, int) and not isinstance(n, bool)}
        self.enemies, self.musics, self.sounds = numbers("enemies"), numbers("musics"), numbers("sounds")
        self.maps = {n for n in data.get("maps", ()) if isinstance(n, str)}
        texts = data.get("texts") if isinstance(data.get("texts"), dict) else {}
        self.texts.update({lang: {k: v for k, v in t.items() if isinstance(v, str)} for lang, t in texts.items() if isinstance(t, dict)})

    def _add(self, found, value):
        if value not in found and not self.off: found.add(value); self.changed = True

    # --- what unlocks the achievements ---
    def _was_held(self, name, value):
        """Whether what was loaded had this fact (after a reset: nothing new); as long as it is looked at, it does."""
        held, at, v = (self.held[name], *value) if name in ("levels", "counts") else (self.held, name, value)
        if name in SETS:
            if self.priming: held[name].add(v)
            return v in held[name]
        if self.priming: held[at] = max(v, held.get(at, 0))
        return v <= held.get(at, 0)

    def _fact(self, name, value, now=False):
        """Notes a fact (now: it has just come, whatever was loaded). -> whether it was new."""
        if self.paused() or self.strict and self.priming != 'new' and not now and self._was_held(name, value): return False
        came = False
        for facts, mine in ((None if self.cheated() or self.off else self.facts, False), (self.mine, True)):          # (a cheat, the normal game: the adventure's own facts only)
            if facts is None: continue
            if name in SETS: new = value not in facts[name]
            elif name in ("levels", "counts"): new = value[1] > facts[name].get(value[0], 0)
            else: new = value > facts[name]
            if not new: continue
            came = True
            if name in SETS: facts[name].add(value)
            elif name in ("levels", "counts"): facts[name][value[0]] = value[1]
            else: facts[name] = value
            if mine:
                self.mine_changed = True
                if self.priming not in ('held', 'untold') and name in DATED: self.times.setdefault("%s.%s" % (name, value), round(time.time()))
            else: self.changed = True
        return came

    def _event(self, name, now=False):
        self._fact("events", name, now)

    def _happen(self, name, value):
        """A fact that has just happened (`_fact`: one that is so)."""
        self._fact(name, value, now=True); self.happened[name].add(value)

    def _joined(self, members, chapter):
        """The party ({a member: its level, 0: it gains none}): who joins it, the level each one reaches, and with it that it is there."""
        was, self._party = self._party, members
        for n, level in members.items():
            comes = was is not None and self.priming is None and n not in was; here = (n, "%d@%d" % (n, chapter))
            for x in here: self._fact("joined", x, now=comes)
            if not level: continue
            if self._fact("levels", (str(n), level), now=comes):
                for x in here: self._fact("joined", x, now=True)
            if n in self.A.HEROES: self._fact("level", level)

    def _carries(self, items):
        """What the party carries ({an item: how many}): one more of an item than at the last check: it has just been had."""
        was, self._carried = self._carried, items
        for i, n in items.items():
            if 0 < i < 0x400: self._fact("owned", i, now=was is not None and self.priming is None and n > was.get(i, 0))

    def _learns(self, member, known):
        """Whether a member has just learnt something (known: all it knows), or just come: then all of it is told."""
        was, self._known[member] = self._known.get(member), known
        return self.priming is None and (was is None or bool(known - was))

    def _check(self):
        """Unlocks what the adventure reaches, as it happens; what was unlocked before: on_again. What it had reached when it was loaded, and, in a new game, the counts
        made of every adventure's: done, without a word."""
        happened, self.happened = self.happened, self._no_facts()
        if self.paused() or self.off: return
        cheated = self.cheated(); whole = None
        if self.strict and self.mine is not None and self.priming != 'new':          # (after a reset: what the new facts complete, with what was there before)
            before = self._all(self.before, self.held)
            if self.priming and before != self.before: self.before, self.mine_changed = before, True
            whole = self._all(before, self.mine)
        for name, _, kind in self.list:
            now = A.reached(kind, happened) or whole is not None and not self.priming and name not in self.done and A.reached(kind, whole) and not A.reached(kind, before)
            if (name in self.done or self.mine is None) and (not now or cheated or name in self.unlocked): continue
            if not now and not A.reached(kind, self.mine): continue
            if not now and (self.priming in ('held', 'untold') or self.priming == 'new' and kind[0] == 'count'): self._done(name, again=False)
            elif name in self.unlocked: self._done(name, again=True)
            elif cheated: self._done(name, again=False); self._unearn(name)
            else: self._unlock(name)
        if self.priming == 'untold':                              # (an adventure kept before: what it did and cannot tell, done)
            for name, _, kind in self.list:
                if kind[0] not in ("end",) and name in self.unlocked and name not in self.done: self._done(name, again=False)

    def _done(self, name, again):
        self.done.add(name); self.mine_changed = True
        if again: self.on_again(name)

    def _unearn(self, name):
        """Unlocked without points (a cheat used in the adventure): its card dashed."""
        if name not in self.unearned: self.unearned[name] = round(time.time(), 3); self.changed = True
        self.on_again(name)

    def _unlock(self, name):
        self.unlocked[name] = round(time.time(), 3); self.unearned.pop(name, None); self.changed = True
        if self.mine is not None: self.done.add(name); self.mine_changed = True
        self.on_unlock(name)

    def _end(self, met):
        if self.paused() or self.off: return
        for name, _, kind in self.list:
            if kind[0] != "end" or kind[1] not in met: continue
            if name not in self.unlocked and self.cheated():
                if self.mine is not None: self.done.add(name); self.mine_changed = True
                self._unearn(name)
            elif name not in self.unlocked: self._unlock(name)
            elif self.mine is not None and name not in self.done: self._done(name, again=True)

    def progress_of(self, name):
        """(done, total) of an incremental achievement, else None."""
        kind = next(k for n, _, k in self.list if n == name)
        return A.progress_of(kind, self.facts)

    # --- what the window gives ---
    def message(self, mid):
        """A message shown (its number in the game's files)."""
        said, self._excellent = self._excellent, mid == EXCELLENT.get(self.game)
        if said and mid == EXCELLENT[self.game] + 6 and not self._arena: self._happen("events", "excellent"); self._check()
        if mid in self.A.WATCHED: self._happen("events", "msg.%d" % mid); self._check()

    def battle(self, b, engine=None):
        """A battle finished (core/history.py's report, with 'monsters': [(number, defeated, gone: fled or vanished)] and 'outcome'). Beaten: in a battle won, all but those gone (a form that
        changed into the next one is not "defeated"); in one left, those defeated; in one lost, none."""
        if self.paused() or self._arena: self._arena = False; return
        monsters = [m for m in b.get('monsters', ()) if isinstance(m[0], int)]
        for n, *_ in monsters: self._add(self.enemies, n)
        won = b.get('outcome') == 'victory'
        if b.get('outcome') == 'defeat': self.on_wipe()
        nums = {n for n, defeated, gone in monsters if defeated or won and not gone} if b.get('outcome') != 'defeat' else set()
        for n in nums: self._happen("beaten", n)
        if won:
            self._happen("events", "victory")
            if engine is not None and self.list: self._won(engine, nums)
        self._check()

    def _won(self, engine, nums):
        """What a battle won tells: a member standing with 1 HP; Foo Yung and Chow Mein beaten by two; Psaro beaten (with no one's equipment: Bare
        Minimalist), the game's end."""
        try:
            members = self._members(engine)
            if 1 in engine.battle_hp: self._happen("events", "by_a_thread")
            if nums & set(A.FOO_CHOW) and len(members) == 2: self._happen("events", "foo_chow_two")
            if nums & set(A.FINAL):
                self.on_final()
                worn = [bytes(engine.core.mem(hs - HAVE_STATUS + HAVE_STATUS_INFO + WORN, 5)) for _n, hs in members]
                if not any(any(w) for w in worn): self._happen("events", "bare_psaro")
                self._end(self.end_conditions(engine))
        except Exception: pass

    def step(self, engine):
        """After each engine step (the window, after the history): its sounds and map; every CHECK_EVERY steps, the game's state."""
        if self.paused(): return
        st = engine.state
        for t, v in getattr(st, 'sounds', ()) or ():
            if t == 35 and v > 0: self._add(self.sounds, v)
            elif t == 37 and 0 <= v < 0x4000: self._add(self.musics, v & (0xfff if self.game == 'dq4' else 0xff))          # (DQ V / VI: bits 8-11 a fade, sound.py)
        game_map = getattr(st, 'game_map', None)
        if isinstance(game_map, str) and game_map: self._add(self.maps, game_map)
        if self.mine is not None:
            try: self._explore(engine, st, game_map)
            except Exception: pass
        if self.game == 'dq4' and game_map in TOWN_STAGES:
            stage = TOWN_STAGES.index(game_map); seen = [n for n in range(stage) if TOWN_STAGES[n] in self.explored]          # (its stages since the last one the adventure saw; after a reset, all of those before)
            reached = ['town.%d' % n for n in range(seen[-1] + 1 if seen else 1 if self.strict else max(1, stage), stage + 1)] + ['migrant_town'] * (game_map == TOWN_STAGES[-1])
            if any(f is not None and not (f['events'] | self.held['events']).issuperset(reached) for f in (self.facts, self.mine)):
                for e in reached: self._event(e)
                if not self.strict or not self.priming: self._check()
        if getattr(engine, 'casino_events', None): self._casino(engine.casino_events)
        if engine.cheats is None: return
        try:
            if st.part == _part_battle(engine): self._arena = self._arena_fight(engine)
        except Exception: pass
        self.steps += 1
        if self.steps % CHECK_EVERY or not engine.in_game(): return
        try: self._state(engine)
        except Exception: return
        self._check()
        if self.settled(): self.priming = None          # (a log loaded: its party is whole only once the priest's words are over)

    def _arena_fight(self, engine):
        """The battle under way is a monster arena fight (not the party's)."""
        return struct.unpack('<I', engine.core.mem(engine._global() + GLOBAL_STADIUM, 4))[0] == 1

    def _casino(self, events):
        """What the casino did (Engine._casino_watch_hooks): the slot machine's jackpot, a monster arena bet won on the highest odds, poker's double or nothing
        played to its end (over 10000 tokens, or its twelfth round won)."""
        while events:
            e = events.pop(0)
            if isinstance(e, str): self._happen("events", e)
            elif e == DOUBLE_OVER or (e == DOUBLE_WON and self._twelfth): self._happen("events", 'double_limit')
            if e == DOUBLE_TWELFTH: self._twelfth = True
            elif isinstance(e, int): self._twelfth = False
        self._check()

    @staticmethod
    def chapter(engine):
        """The chapter played (DQ IV; the prologue is chapter 1), or None."""
        if getattr(engine, 'cheats', None) is None or not engine.in_game(): return None
        try:
            c = engine.core; ch = struct.unpack('<I', c.mem(c.export(G_STORY) + CHAPTER, 4))[0]
            return ch if 1 <= ch <= 9 else None
        except Exception: return None

    @staticmethod
    def _members(engine):
        return engine.cheats.members()

    def _state(self, engine):
        """The game's own state (DQ IV's; DQ V and VI: core/progress_v2.py)."""
        c = engine.core; X = c.export; u32 = lambda a: struct.unpack('<I', c.mem(a, 4))[0]
        party = X(G_PARTY)
        if not party: return
        chapter = u32(X(G_STORY) + CHAPTER)
        if not 1 <= chapter <= 9: return
        self._fact("chapter", chapter)
        switches = int.from_bytes(c.mem(X(SWITCHES), SWITCHES_SIZE), 'little')
        for n in range(8 * SWITCHES_SIZE):
            if switches >> n & 1: self._fact("switches", n)
        members = self._members(engine)
        if self.mine is not None and self.priming is None: self._seeds(engine, members)
        owned, cursed, levels = Counter(), set(), {n: c.mem(hs + LEVEL, 2) for n, hs in members}
        self._joined({n: level if grows and 0 < level <= 99 else 0 for n, (level, grows) in levels.items()}, chapter)
        for n, hs in members:
            grows = levels[n][1]; info = hs - HAVE_STATUS + HAVE_STATUS_INFO
            if n not in A.HEROES or chapter >= 5:               # (before chapter 5, the hero's items are the last adventure loaded's: not the player's)
                owned += self._items(c, info + INVENTORY)
                if grows: self._spells(engine, n, info)
            if grows and c.call(X(CURSED), info, label='isSpell') & 1: cursed.add(n)
        owned += self._items(c, party + BAG)
        self._curses({n for n, _hs in members}, cursed)
        self._carries(owned)
        self._fact("gold", u32(party + GOLD))
        counts = {"medals": min(u32(party + MEDALS_GIVEN), 99)}
        stage = X(G_STAGE); flags = bytes(c.mem(stage + FURN_FLAGS, 64))
        cat = self._catalog_of(engine)
        counts["treasures"] = sum(1 for f in cat['flags'] if f >> 3 < len(flags) and flags[f >> 3] >> (f & 7) & 1)
        br = X(RESULT); seen = bytes(c.mem(br + BOOK_SEEN, 28)); entries = bytes(c.mem(br, BOOK_ENTRY * A.PAGES))
        met = [p for p in range(A.PAGES) if seen[p >> 3] >> (p & 7) & 1]
        counts["bestiary"] = len(met)
        for p in met if not self.strict else (): self._add(self.enemies, cat['pages'][p])          # (the book of the adventure: met in it, before the port too)
        beaten_pages = sum(1 for p in range(A.PAGES) if struct.unpack_from('<H', entries, BOOK_ENTRY * p)[0])
        dropped = [p for p in cat['loot'] if struct.unpack_from('<H', entries, BOOK_ENTRY * p + 2)[0]]
        counts["loot"] = len(dropped)
        for p in dropped: self._fact("dropped", cat['pages'][p])
        counts["beaten_all"] = beaten_pages + sum(1 for m in A.BOSSES_OUTSIDE if m in self.facts["beaten"])
        counts["owned"] = len(self.facts["owned"] & set(A.ITEMS))
        levels = self.facts["levels"]
        counts["level99"] = int(any(levels.get(str(h), 0) >= 99 for h in A.HEROES)) + sum(1 for n in A.PERMANENT if levels.get(str(n), 0) >= 99)
        for k, v in counts.items(): self._fact("counts", (k, v))
        if chapter >= 5 and cat['zoom']:
            bits = u32(stage + RURA_FLAGS)
            if all(bits >> b & 1 for b in cat['zoom']): self._event("zoom_all")

    def _curses(self, members, cursed):
        """The members wearing something cursed: one does; one who did no longer does."""
        if cursed: self._event("cursed")
        if self._cursed & members - cursed: self._event("uncursed")
        self._cursed = frozenset(cursed)

    def _spells(self, engine, member, info):
        """The spells a member knows ("spell.<n>": n its battle form, or its field one if it has no other), its other abilities ("skill.<n>"), and all it learned ("knows.<member>.<n>")."""
        at, slots = ACTIONS[self.game]; v = struct.unpack('<%dH' % (3 * slots), engine.core.mem(info + at, 6 * slots))
        known = {a or b for a, b in zip(v[::3], v[1::3])} - {0}; now = self._learns(member, known)
        for n in known: self._event(("spell.%d" if n in engine.challenges.spells else "skill.%d") % n, now)
        who = 1 if member in self.A.HEROES else getattr(self.A, 'row', int)(member)
        if who in getattr(self.A, 'KNOWN', ()):
            for n in known: self._event("knows.%d.%d" % (who, n), now)

    def hero_level(self, engine):
        try: return max((engine.core.mem(hs + engine.cheats.LEVEL, 1)[0] for n, hs in engine.cheats.members() if n in self.A.HEROES), default=0)
        except Exception: return 0

    def zenith_sword_held(self, engine):
        """Someone of the party wields the Zenithian sword."""
        try: return any(engine.core.mem(hs - HAVE_STATUS + HAVE_STATUS_INFO + WORN, 1)[0] in self.A.ZENITH_SWORD for _n, hs in engine.cheats.members())
        except Exception: return False

    @staticmethod
    def _items(c, have):
        """The items of a BaseHaveItem (a member's, or the bag): {an item: how many}."""
        slots, count = struct.unpack('<Q', c.mem(have + 8, 8))[0], struct.unpack('<i', c.mem(have + 0x10, 4))[0]; out = Counter()
        if not slots or not 0 < count <= 256: return out
        raw = bytes(c.mem(slots, 4 * count))
        for i in range(0, 4 * count, 4):
            if raw[i]: out[raw[i]] += max(1, raw[i + 2])
        return out

    def _catalog_of(self, engine):
        """The containers' "taken" flags (randomizer/items.py's catalog of the game files), the bestiary's pages whose monster drops an item, the bits
        of the chapter 5 Zoom destinations; read once."""
        if self._catalog is None:
            c = engine.core; X = c.export
            from ports.dq456.randomizer import items as IT
            flags = sorted(IT.Catalog.from_fs(c.fs, 'dq4').slots)
            table = struct.unpack('<Q', c.mem(X(EXCEL) + 0x80, 8))[0]
            pages = struct.unpack('<%dH' % A.PAGES, c.mem(X(RESULT) + BOOK_MONSTERS, 2 * A.PAGES))
            loot = [p for p, m in enumerate(pages) if table and struct.unpack('<H', c.mem(table + MONSTER_ROW * m + MONSTER_DROP, 2))[0]]
            rura = X(RURA_TABLE)
            pairs = [struct.unpack('<2i', c.mem(rura + 8 * i, 8)) for i in range(RURA_ENTRIES)] if rura else []
            self._catalog = {'flags': flags, 'loot': loot, 'pages': pages, 'zoom': sorted({b for b, ch in pairs if ch == 5 and 0 <= b < 32})}
        return self._catalog

    # --- the file ---
    def _follow_reset(self):
        """The hub emptied the progression since it was read: the port starts again from the file (what it noted since is lost)."""
        try:
            with open(self.path, encoding='utf-8') as f: mark = json.load(f).get("reset")
        except (OSError, ValueError, AttributeError, TypeError): mark = None
        if mark == self.reset_mark: return False
        self.enemies, self.maps, self.musics, self.sounds = set(), set(), set(), set()
        self.facts, self.unlocked, self.unearned, self.strict = self._no_facts(), {}, {}, False
        was = {"facts": self._kept(self.mine), "held": self._kept(self.before), "seeds": self.seeds, "seeds_since": self.seeds_since} if self.mine is not None else None
        self._read(); self.reset_mark = mark
        if self.strict and was is not None: self.adventure(was, False)          # (the adventure played begins again too)
        return True

    def save(self):
        """Writes progress.json when something new was seen. True when it was written."""
        if not self.path or self._follow_reset() or not self.changed: self.changed = False; return False
        data = {"format": FORMAT, "game": self.game, "enemies": sorted(self.enemies), "maps": sorted(self.maps), "musics": sorted(self.musics),
                "sounds": sorted(self.sounds), "facts": self._kept(self.facts), "achievements": self.unlocked,
                **({"unearned": self.unearned} if self.unearned else {}), **({"reset": self.reset_mark} if self.reset_mark is not None else {}), **({"strict": True} if self.strict else {}),
                **({"texts": self.texts} if self.texts else {})}
        if atomic_write(self.path, json.dumps(data, separators=(",", ":")).encode('utf-8')) is not None: return False
        self.changed = False
        return True


def _part_field():
    from ports.dq456.core.engine import PART_FIELD
    return PART_FIELD


def _part_battle(engine):
    from ports.dq456.core.engine import PART_BATTLE
    return PART_BATTLE


def play_seconds(engine):
    """The game's own play time (seconds), or None."""
    try: return struct.unpack('<I', engine.core.mem(engine.core.export(G_GAME) + PLAY_TIME, 4))[0] / 60.0
    except Exception: return None


SAVE_PLAY_TIME = 30.0


class PlayTime:
    """<saves>/play_time.json: how long the port ran this game, every session together (the Dragon Warrior port's: the whole time the game was open, not one
    save's; the hub's Play tab), {format, seconds}; written every SAVE_PLAY_TIME seconds and when it closes."""
    def __init__(self, folder):
        self.path, self.seconds, self.saved = (os.path.join(folder, 'play_time.json') if folder else None), 0.0, time.monotonic()
        try:
            with open(self.path, encoding='utf-8') as f: got = json.load(f).get('seconds')
            self.seconds = float(got) if isinstance(got, (int, float)) and not isinstance(got, bool) and got >= 0 else 0.0
        except (OSError, ValueError, TypeError, AttributeError): pass

    def add(self, seconds):
        self.seconds += max(0.0, min(seconds, 1.0))              # (a frame; a long stall: one second)

    def save(self, force=False):
        if self.path is None or (not force and time.monotonic() - self.saved < SAVE_PLAY_TIME): return False
        self.saved = time.monotonic()
        return atomic_write(self.path, json.dumps({'format': FORMAT, 'seconds': round(self.seconds, 1)}).encode('utf-8')) is None
