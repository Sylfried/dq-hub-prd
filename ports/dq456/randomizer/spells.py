"""Randomizer, spells (the Dragon Warrior port's "Spell levels" and "Spell order" settings): the levels the party's
characters learn their spells at.

Where the game keeps them (read in libdq4core.so): status::ExcelParam::getHeroData, getWarriorData, getPrincessData, getPriestData, getMageData, getTraderData,
getDancerData, getWarlockData (HaveStatus::getLevelupInfo: a character's table), 100 rows of 0x18 bytes, one a level: + 0x10 the spell (u16, its battle form), + 0x12
(u16, its field form), + 0x14 the level, + 0x15 how it is learned (1: at that level; 2: at that level or one or two later, the game draws it: Action::learnTypeA).
HaveAction::levelup reads the row of the level reached. The plan rewrites the tables loaded in memory (Engine._randomizer_table_hooks, at getLevelupInfo), the game's
own tables put back for a game without it. A spell already learned stays. The first level's spells (known from the start) and Psaro's (he joins grown) never move.

DQ V: `assets/leveldata/dq5ds_player_level<n>.dat`, one a character or kind of monster (a 0x14-byte header, a row of 36 bytes a level), a row's spells and abilities: four pairs of u16 (+ 0x10 the
battle form, + 0x18 the field one). Its adventure logs do not keep the spells: the engine learns them again from the tables when it loads one (HaveAction::loadLevelup), so the plan's hold whatever
was learned. The engine reads them in the files: Engine._randomizer_files. Zoom and Hocus Pocus, which the story teaches the hero, never move.

DQ VI: the same, rows of 40 bytes, five pairs (+ 0x10 the battle form, + 0x1a the field one); and its vocations (`dq6ds_player_job.dat`: a row of 56 bytes each), each vocation's eight ranks as a
character's levels: what a rank teaches, three bytes (two battle forms, a field one), the first rank's never moving.

Settings: 'spell_levels' 0 unchanged, 1 random: each character's spells at levels drawn between 2 and the level of its last spell, one a level; 'spell_order' 0 kept
(the first spell at the lowest level, as in the game), 1 shuffled. The same seed gives the same levels again.
"""
import random, struct

TABLES = ('_ZN6status10ExcelParam11getHeroDataEv', '_ZN6status10ExcelParam14getWarriorDataEv', '_ZN6status10ExcelParam15getPrincessDataEv',
          '_ZN6status10ExcelParam13getPriestDataEv', '_ZN6status10ExcelParam11getMageDataEv', '_ZN6status10ExcelParam13getTraderDataEv',
          '_ZN6status10ExcelParam13getDancerDataEv', '_ZN6status10ExcelParam14getWarlockDataEv')
ROW, ROWS, SPELL, TYPE = 0x18, 100, 0x10, 0x15


def spells_of(table):
    """[(level, spell bytes: + 0x10 to + 0x13, its learning type)] of a table's rows from level 2 that teach a spell."""
    out = []
    for level in range(2, ROWS):
        r = table[ROW * level:ROW * (level + 1)]
        if len(r) == ROW and any(r[SPELL:SPELL + 4]): out.append((level, bytes(r[SPELL:SPELL + 4]), r[TYPE]))
    return out


def plan(tables, number, levels, order):
    """{table index: its rows rewritten (bytes)}, or {} (both settings unchanged / kept)."""
    if not levels and not order: return {}
    r = random.Random(number * 17 + 5); out = {}
    for i, t in enumerate(tables):
        got = spells_of(t)
        if not got: continue
        old = [lv for lv, _s, _k in got]
        new = sorted(r.sample(range(2, max(old) + 1), len(got))) if levels else old
        taught = [(s, k) for _lv, s, k in got]
        if order: r.shuffle(taught)
        t = bytearray(t)
        for lv in old: t[ROW * lv + SPELL:ROW * lv + SPELL + 4] = bytes(4)
        for lv, (s, k) in zip(new, taught): t[ROW * lv + SPELL:ROW * lv + SPELL + 4] = s; t[ROW * lv + TYPE] = k
        out[i] = bytes(t)
    return out


HEADER_V2, SPELLS_V2 = 0x14, 0x10
TABLE = {'dq5': (36, 4), 'dq6': (40, 5)}                # a row's size, its pairs
FILE = 'leveldata/%sds_player_level%d.dat'
JOBS = {'dq6': 'leveldata/dq6ds_player_job.dat'}
JOB_READ, JOB_KEPT = '_ZN3dq65level16LevelDataUtility17getPlayerJobMagicENS_14DQ6_PLAYER_JOBEibRiS3_', '_ZN3dq65level9PlayerJob7binary_E'          # where the engine reads them, the rows it keeps
JOB, JOB_ROW, RANKS = 100, 56, (14, 20, 25, 30, 35, 40, 45, 49)          # (a vocation's table: number 100 + its row); what its ranks 1 to 8 teach, in its row


def read(fs, key):
    """{n: the rows' spells, [[(form, form), ...] for each level]} of DQ V / VI's level-up tables that teach something from level 2 (DQ VI's vocations too: [[their three bytes]] for each rank)."""
    out = {}; size, pairs = TABLE[key]
    for n in range(1, 100):
        raw = fs.open(FILE % (key, n))
        if raw is None: continue
        rows = []
        for i in range((len(raw) - HEADER_V2) // size):
            v = struct.unpack_from('<%dH' % (2 * pairs), raw, HEADER_V2 + size * i + SPELLS_V2)
            rows.append([(v[j], v[pairs + j]) for j in range(pairs) if v[j] or v[pairs + j]])
        if any(rows[2:]): out[n] = rows
    raw = (key in JOBS and fs.open(JOBS[key])) or b''
    for n in range(1, (len(raw) - HEADER_V2) // JOB_ROW):
        row = raw[HEADER_V2 + JOB_ROW * n:]; rows = [[]] + [[bytes(row[x:x + 3])] if any(row[x:x + 3]) else [] for x in RANKS]
        if any(rows[2:]): out[JOB + n] = rows
    return out


def plan_v2(tables, number, levels, order):
    """{n: {level: its spells}} for the levels from 2 on, or {} (both settings unchanged / kept)."""
    if not levels and not order: return {}
    r = random.Random(number * 17 + 5); out = {}
    for n, rows in sorted(tables.items()):
        taught = [(lv, s) for lv in range(2, len(rows)) for s in rows[lv]]
        old = [lv for lv, _s in taught]; spells = [s for _lv, s in taught]; top = range(2, max(old) + 1)
        new = old
        if levels:
            room = [lv for lv in top for _ in range(1 if len(old) <= len(top) else 4)]          # (one a level; a table that teaches more than it has levels: several)
            new = sorted(r.sample(room, len(old)))
        if order: r.shuffle(spells)
        out[n] = {lv: [s for x, s in zip(new, spells) if x == lv] for lv in range(2, len(rows))}
    return out


def written(data, rows, key):
    """The bytes of a level-up table with the plan's rows ({level: its spells}; None: as it is)."""
    if not rows: return data
    out = bytearray(data); size, pairs = TABLE[key]
    for lv, spells in rows.items():
        v = spells + [(0, 0)] * (pairs - len(spells))
        struct.pack_into('<%dH' % (2 * pairs), out, HEADER_V2 + size * lv + SPELLS_V2, *[a for a, _b in v], *[b for _a, b in v])
    return bytes(out)


def written_jobs(data, tables):
    """The bytes of the vocations' table with the plan's."""
    out = bytearray(data)
    for n, ranks in tables.items():
        if n < JOB: continue
        for rank, taught in ranks.items():
            x = HEADER_V2 + JOB_ROW * (n - JOB) + RANKS[rank - 1]; out[x:x + 3] = taught[0] if taught else bytes(3)
    return bytes(out)


_plans = {}


def plan_for_code(code, tables):
    """{table index: rows} of a game's seed code (`tables`: the game's own, Engine.spell_tables), or {} (no randomizer, both settings unchanged)."""
    from ports.dq456.randomizer import seed as SD
    s = SD.parse(code) if code else None
    if not s or not tables: return {}
    o = s['options']; levels, order = o.get('spell_levels', 0), o.get('spell_order', 0)
    if not levels and not order: return {}
    key = (s['code'], id(tables))
    if key not in _plans: _plans[key] = (plan_v2 if isinstance(tables, dict) else plan)(tables, s['number'], levels, order)
    return _plans[key]
