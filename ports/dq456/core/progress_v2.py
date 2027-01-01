"""What the player has seen of Dragon Quest V and VI (core/progress.py, in their newer engine): the game's own state and its battles won, for the achievements of persistence/achievements_dq5.py and
achievements_dq6.py.

DQ V's "chapter" is the generation (g_Story + 4); the monsters that joined are PlayerDataAll's flags (wherever they are kept: the party, the wagon, the monster keeper's); a guest's items are not the
party's (Pankraz carries his sword from the start). The casino, the slime races, Slime Touch and the T'n'T boards: Engine.casino_events (core/minigames_v2.py), as DQ IV's casino.

DQ VI's chapters: g_Story + 4, less one (script::cmdSetChapter): 1 until Murdaw is defeated, 4 in the Dread Realm, 5 its end. Its switches (g_GlobalFlag): Zoom's destinations, the ranks of the best
dresser contest won, the dreams found (the scripts that free a dream from a bookshelf set them); the slime arena's wins (g_ArenaData, a bit each: a rank won once, twice; the last one once), the best
score of each slime curling course (g_CurlingData), the vocations' levels (HaveJob, in a member's status)."""
import struct
from collections import Counter

from ports.dq456.core import progress as PR
from ports.dq456.core.challenges_v2 import EVENT_MONSTERS, FIRST_MONSTER, FLAGS, INVENTORY

SLOT = 4                                                       # an item's slot (u16 the item, its count, bit 0 of byte 3: worn)
STAGE, TAKEN = '_ZN6status11g_StageInfoE', {'dq5': 0x30, 'dq6': 0x72}          # the containers' "taken" flags
BOOK_SEEN, BOOK_ENTRY = {'dq5': 0x4bc, 'dq6': 0x4a0}, 6        # g_BattleResult: the "met" bits, 6 bytes a page (defeated u16, item u16)
PAGE_MONSTER = '_ZN6status12BattleResult15getMonsterIndexEi'
GLOBAL_FLAGS, ZOOM = '_ZN6status12g_GlobalFlagE', {'dq5': range(1, 21), 'dq6': range(1, 39)}          # Zoom's destinations, each a flag
MUSEUM, MUSEUM_LEVEL = '_ZN6status14g_MuseumStatusE', 0x1e88
TOUCH, TOUCH_LAST = '_ZN6status11g_TouchDataE', 0xdc           # Slime Touch: the best scores (8 bytes each), the last one
STADIUM = 'g_StadiumData'                                      # + 8: 1 during a monster arena fight
CURSED = {'dq5': '_ZN6status14HaveStatusInfo7isSpellEv', 'dq6': '_ZNK6status8HaveItem7isSpellEv'}          # (a HaveStatusInfo; DQ VI: its items)
# DQ VI's
CONTEST = range(0x209, 0x211)                                  # the best dresser contest: a rank won, each a flag
DREAMS = (0x386, 0x389, 0x38a, 0x38c, 0x38d, 0x38f, 0x390, 0x391, 0x392, 0x393, 0x394, 0x396, 0x398, 0x399, 0x39a, 0x39b)          # the dreams found
ARENA, ARENA_WINS, ARENA_FIGHT = '_ZN6status11g_ArenaDataE', 0x7fff, 0xc          # the slime arena's wins (u16), 1 during a fight of it (byte)
CURLING, CURLING_BEST, CURLING_GOALS = '_ZN6status13g_CurlingDataE', 8, (100, 100, 200, 300, 300, 400)          # the courses' best scores (u16), those the game asks for (dq6ds_curling_cource.dat)
MEDALS = 0x20                                                  # g_Party: the medals given to their king
ACTION_BITS, FIELD_FORMS = 0x160, frozenset(range(171, 179))  # HaveStatusInfo + ...: what a member has learned, a bit an action; the field forms of battle spells
HAVE_JOB, JOB, JOB_LEVELS, JOBS, MASTERED = 0x12c, 4, 8, range(1, 19), 8          # HaveJob, from a HaveStatus; the vocation (u32), their levels (a byte each)


class ProgressV2(PR.Progress):
    def _arena_fight(self, engine):
        c = engine.core; a = c.export(STADIUM)
        return bool(a) and struct.unpack('<i', c.mem(a + 8, 4))[0] == 1

    def _won(self, engine, nums):
        try:
            if 1 in engine.battle_hp: self._happen("events", "by_a_thread")
            if nums & set(self.A.FINAL): self.on_final(); self._end(self.end_conditions(engine))
        except Exception as ex: engine._record_missing('progress: the battle won not noted: %r' % (ex,))

    def _slots(self, c, have):
        """[(item, how many, worn)] of a BaseHaveItem (a member's, or the bag)."""
        slots, count = struct.unpack('<Qi', c.mem(have + 8, 12))
        if not slots or not 0 < count <= 512: return []
        raw = bytes(c.mem(slots, SLOT * count))
        return [(struct.unpack_from('<H', raw, SLOT * i)[0], max(1, raw[SLOT * i + 2]), raw[SLOT * i + 3] & 1) for i in range(count) if raw[SLOT * i] | raw[SLOT * i + 1]]

    def _items(self, c, have):
        out = Counter()
        for i, n, _worn in self._slots(c, have): out[i] += n
        return out

    def zenith_sword_held(self, engine):
        try: return any(i in self.A.ZENITH_SWORD and w for _n, hs in engine.cheats.members() for i, _many, w in self._slots(engine.core, hs - engine.cheats.STATUS_IN_INFO + INVENTORY[self.game]))
        except Exception: return False

    LAST_CHAPTER = 3

    def _state(self, engine):
        c, ch, A = engine.core, engine.cheats, self.A; X = c.export; u32 = lambda a: struct.unpack('<I', c.mem(a, 4))[0]
        party = X(PR.G_PARTY); chapter = self.chapter(engine)
        if not party or not chapter or chapter > self.LAST_CHAPTER: return
        self._fact("chapter", chapter)
        owned, cursed = Counter(), set()
        members = ch.members()
        if self.mine is not None and self.priming is None: self._seeds(engine, members)
        self._joined({n: 0 if ch.guest(n) else c.mem(hs + ch.LEVEL, 1)[0] for n, hs in members}, chapter)
        for n, hs in members:
            if ch.guest(n): continue
            info = hs - ch.STATUS_IN_INFO
            owned += self._items(c, info + INVENTORY[self.game])
            if c.call(X(CURSED[self.game]), info if self.game == 'dq5' else info + INVENTORY[self.game], label='isSpell') & 1: cursed.add(n)
            self._spells(engine, n, info)
        owned += self._items(c, party + ch.SACK)
        self._carries(owned)
        self._curses({n for n, _hs in members}, cursed)
        self._fact("gold", u32(party + ch.GOLD))
        cat = self._catalog_of(engine)
        flags = bytes(c.mem(X(STAGE) + TAKEN[self.game], 0x100))
        br = X(PR.RESULT); seen = bytes(c.mem(br + BOOK_SEEN[self.game], 32)); page = lambda p: struct.unpack('<2H', c.mem(br + BOOK_ENTRY * p, 4))
        pages = {p: page(p) for p in cat['pages']}
        for p, (_d, i) in pages.items():
            if i: self._fact("dropped", cat['pages'][p])
        counts = {"treasures": sum(1 for f in cat['flags'] if f >> 3 < len(flags) and flags[f >> 3] >> (f & 7) & 1),
                  "bestiary": sum(1 for p in pages if seen[p >> 3] >> (p & 7) & 1), "loot": sum(1 for _d, i in pages.values() if i),
                  "beaten_all": sum(1 for d, _i in pages.values() if d) + sum(1 for m in A.BOSSES_OUTSIDE if m in self.facts["beaten"]),
                  "owned": len(self.facts["owned"] & set(A.ITEMS))}
        levels = self.facts["levels"]; counts["level99"] = sum(any(levels.get(str(n), 0) >= 99 for n in who) for who in A.LEVEL_99)
        bits = bytes(c.mem(X(GLOBAL_FLAGS), 0x80)); flag = lambda n: bits[n >> 3] >> (n & 7) & 1
        for n in range(8 * len(bits)):
            if flag(n): self._fact("switches", n)
        if all(flag(n) for n in ZOOM[self.game]): self._event("zoom_all")
        counts.update(self._own(engine, members, flag))
        for k, v in counts.items(): self._fact("counts", (k, v))

    def _own(self, engine, members, flag):
        """The game's own state. -> {count: how many}."""
        c = engine.core; X = c.export; u32 = lambda a: struct.unpack('<I', c.mem(a, 4))[0]
        raw = c.mem(X(FLAGS), 0xe8)
        for n in range(FIRST_MONSTER, 0xe8):
            if raw[n] & 1 and n not in EVENT_MONSTERS: self._event("kind.%d" % ((n - FIRST_MONSTER) // 3))
        if u32(X(MUSEUM) + MUSEUM_LEVEL) >= self.A.MUSEUM: self._event("museum")
        first, last = u32(X(TOUCH)), u32(X(TOUCH) + TOUCH_LAST)
        if last and first == last: self._event("slime_touch")
        return {}

    def _catalog_of(self, engine):
        """The containers' "taken" flags (randomizer/items.py's catalog of the game files), the bestiary's pages that have a monster, {a page: its monster}; read once."""
        if self._catalog is None:
            c = engine.core
            from ports.dq456.debug.book import PAGES
            from ports.dq456.randomizer import items as IT
            f, br = c.export(PAGE_MONSTER), c.export(PR.RESULT); pages = range(PAGES[self.game])
            named = {p: m for p in pages for m in [c.call(f, br, p, label='getMonsterIndex') & 0xffffffff] if m not in (0, 0xffffffff)}
            self._catalog = {'flags': sorted(IT.Catalog.from_fs(c.fs, self.game).slots), 'pages': named}
        return self._catalog


class ProgressDQ6(ProgressV2):
    LAST_CHAPTER = 5

    @staticmethod
    def chapter(engine):
        ch = PR.Progress.chapter(engine)
        return ch - 1 if ch else None

    def _arena_fight(self, engine):
        c = engine.core; return c.mem(c.export(ARENA) + ARENA_FIGHT, 1)[0] == 1

    def _spells(self, engine, member, info):
        bits = int.from_bytes(engine.core.mem(info + ACTION_BITS, 28), 'little')
        known = {n for n in range(1, 224) if bits >> n & 1 and n not in FIELD_FORMS}; now = self._learns(member, known)
        for n in known:
            self._event(("spell.%d" if n in engine.challenges.spells else "skill.%d") % n, now)
            if n in self.A.OWN.get(member, ()): self._event("knows.%d.%d" % (member, n), now)

    def _own(self, engine, members, flag):
        c = engine.core; X = c.export
        for n, hs in members:
            job = struct.unpack('<I', c.mem(hs + HAVE_JOB + JOB, 4))[0]; levels = bytes(c.mem(hs + HAVE_JOB + JOB_LEVELS, 19))
            done = [j for j in JOBS if levels[j] == MASTERED]; full = len(done) == len(JOBS)
            was, self._jobs[n] = self._jobs.get(n), (job, levels); comes = self.priming is None and was != (job, levels)          # (a vocation taken, a rank reached)
            if job in JOBS: self._event("vocation", comes); self._event("had.%d" % job, comes)
            for j in done: self._event("job.%d" % j, comes and full)
            if full:
                self._event("jobs.%d" % n)
                if n in self.A.PARTY: self._event("master.%d" % n)
        best = struct.unpack('<6H', c.mem(X(CURLING) + CURLING_BEST, 12))
        return {"medals": struct.unpack('<I', c.mem(X(PR.G_PARTY) + MEDALS, 4))[0], "contest": sum(flag(n) for n in CONTEST), "dreams": sum(flag(n) for n in DREAMS),
                "arena": bin(struct.unpack('<H', c.mem(X(ARENA), 2))[0] & ARENA_WINS).count('1'), "curling": sum(b >= g for b, g in zip(best, CURLING_GOALS))}


def of(folder, game):
    """The progress of a game, by its engine."""
    return {'dq4': PR.Progress, 'dq6': ProgressDQ6}.get(game, ProgressV2)(folder, game)
