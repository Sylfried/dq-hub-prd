"""The members of the party of DQ IV, V and VI, and what they learn: the games' own tables (DQ IV's in its library, DQ V's and VI's in assets/leveldata), numbers alone, their names read in the
game's messages; Dragon Warrior's and Dragon Quest's hero (nes: its tables, its spells' code). A level's row: the experience, the planned strength, agility, resilience, wisdom, luck (DQ VI: style), HP and MP, what is learned then."""
import functools
import struct

from . import gallery4, gallery56, odds, sound_contexts

DQ4 = gallery4.DQ4
# DQ IV (libdq4core.so): status::ExcelParam::setup's tables, each after its number; CharaInitData: 88 bytes a member; one of 100 rows of 24 bytes for those who gain levels (HaveStatus::getLevelupInfo)
INIT4, LEVELS4 = (0xCB16C, 0x21866C, 88), ({n: 0xCBAB8 for n in (1, 2)} | {3: 0xCC41C, 4: 0xCCD80, 5: 0xCD6E4, 6: 0xCE048, 7: 0xCE9AC, 8: 0xCF310, 9: 0xCFC74, 25: 0xD05D8}, 0x5730, 24)
GUESTS4 = (12, 16, 17, 19, 20, 21, 22, 23)                   # (they fight beside the party and never gain a level)
CHILDREN = {7: 6}                                            # (DQ V: Harry's levels, a child and grown up)
FIRST_RECRUIT = 16                                           # (DQ V: from there on, the engine has three members of each: its number 16 + 3 k + 0 to 2 is the row 16 + k: member())
RECRUITS = range(121, 389)                                   # DQ V: the names a monster that joins may be given (b1001000), four each
# an action's row, by the game: its MP, its description's message, whether a battle's menu and the one outside have it, whether it is a spell (what stops magic stops it), what it does to a
# monster, to the party (the least, the most)
ACTION = {4: (0x3A, 0x20, (0x42, 5), (0x42, 6), (0x42, 4), 0x2C, 0x30), 5: (0x32, 0x18, (0x3B, 5), (0x3B, 7), (0x3B, 4), 0x24, 0x28), 6: (0x40, 8, (0x4B, 5), (0x4B, 7), (0x4B, 4), 0x2C, 0x30)}
# DQ VI's vocations (player_job: 56 bytes): what each rank teaches in a battle, twice, then outside (LevelDataUtility::getPlayerJobMagic); what one asks for (MenuStatusInfo::isEnableSelectJob:
# vocations mastered, or an item)
TAUGHT = (0x0E, 0x14, 0x19, 0x1E, 0x23, 0x28, 0x2D, 0x31), (0x0F, 0x15, 0x1A, 0x1F, 0x24, 0x29, 0x2E, 0x32), (0x10, 0x16, 0x1B, 0x20, 0x25, 0x2A, 0x2F, 0x33)
RANKS, WON = (0x12, 0x13, 0x18, 0x1D, 0x22, 0x27, 0x2C, 0x30), (0x11, 0x17, 0x1C, 0x21, 0x26, 0x2B)      # the message of a rank's name (b1006000), the battles won for the 2nd to the 7th (the 8th: u16 at 0)
ASKS = {10: (1, 2), 11: (1, 3), 12: (2, 4), 13: (3, 4), 14: (6, 7, 8), 15: (5, 9)}
ANY, SCROLLS = {16: (10, 13, 14, 15)}, {17: 0xFE, 18: 0xFF}  # (the hero's: one of them for the hero of the game, all for the others)

# in the order they join (DQ V's monsters after them, in the order of the bestiary; DQ VI's: the chapter and the place of the command that has each join, 308, Lizzie once Terry has; Terry, a man, before the monsters)
ORDER = {4: (1, 3, 12, 4, 5, 6, 7, 16, 17, 8, 9, 19, 20, 21, 22, 23, 25), 5: (1, 2, 3, 16, 5, 6, 7, 17, 4, 9, 10, 11, 13, 14, 12, 58, 59, 82), 6: (1, 2, 3, 5, 4, 7, 6, 24, 26, 25, 28, 29, 23, 9, 8, 27)}
YOUNG = {5: (3, 6, 16)}                                      # (those one meets again grown up)
UNNAMED = {202: 64}                                          # (DQ IV: a spell without a name out of battle, the one of battle it is)
# what the party's actions show in a battle: the monster they are shown on, the nearest to a dummy; the action's kind in its row; the kinds that hurt, that knock down, that send away (DQ IV's: its
# number), that heal, that bring back to life (those that do it without being of that kind), that cure
OUT = {4: ("mlout1", "dob1"), 5: ("caout2", "daf1"), 6: ("c01uout", "d01uin1")}      # (where what is used out of a battle is seen: a town, a cave with monsters about; the world: that of the town)
DUMMY, KIND = {4: 29, 5: 80, 6: 25}, {4: 0x38, 5: 0x36, 6: 0x44}
HURTS, KILLS, SENDS, ZAP4, CURES, DRAINS = 1, 3, {5: 11, 6: 11}, 23, (2, 4, 7), 6
REVIVES, REVIVE_ALL, CURES_ILLS = 4, {4: (63,), 5: (63,)}, 7
BATTLE, NO_USE = {4: 0x12, 5: 0x1A, 6: 0x12}, {4: (0, 327), 5: (0, 219, 220), 6: (0, 273, 274)}      # (what an item does used in a battle, in its row: an action's number; those that do nothing)
WEAPON, FISTS = 300, {4: 343, 5: 366, 6: 382}                # (an effect that is the weapon's: 300 + it; none held)


def _v(key):
    return 4 if key == DQ4 else gallery56.V_GAMES[key]


def _library(at, ident):
    lib = gallery4._library(DQ4, gallery4._dq456_files(DQ4)[1])
    if struct.unpack_from("<I", lib, at - 4)[0] != ident:
        raise ValueError("libdq4core.so: a table is not where it should be (another version of the game?)")
    return lib


def dummy(key):
    return DUMMY[_v(key)]


def _table(key, name):
    return sound_contexts._dq4_table(_library(*INIT4[:2]), name) if key == DQ4 else gallery56.rows(key, {"item": "item_list"}.get(name, name))


def _message(key, n):
    return n and (f"b{n // 1000 * 1000:07d}#{n % 1000 - 2}" if key == DQ4 else gallery56.message(key, n))


def grows(key, n, table):
    """[[a level, the experience, strength, agility, resilience, wisdom, luck or style, HP, MP]], [[a level, what is learned for battle, for outside]] of a member, by its table."""
    v, rows, learned = _v(key), [], []
    if v == 4:
        at, ident, size = LEVELS4
        lib = _library(at[table], ident)
        all_ = [lib[at[table] + size * i:at[table] + size * (i + 1)] for i in range(100)]
    else:
        all_ = gallery56.rows(key, f"player_level{table}")
    for r in all_[1:]:
        level, (exp, a, b, c, d, e, f) = r[{4: 0x14, 5: 0x22, 6: 0x24}[v]], struct.unpack_from("<I6H", r)
        if not e:
            continue                                         # (a level it never has)
        rows.append([level, exp, a, b, b // 2, c, d, e, f] if v == 4 else [level, exp, a, b, r[0x20], c, d, e, f] if v == 5 else [level, exp, a, b, c, d, r[0x25], e, f])
        fight, out = ([struct.unpack_from("<H", r, at)[0]] for at in (0x10, 0x12)) if v == 4 else (list(struct.unpack_from("<4H", r, at)) for at in (0x10, 0x18))
        if any(fight + out):
            learned.append([level, [x for x in fight if x], [x for x in out if x]])
    return rows, learned


@functools.lru_cache(maxsize=3)
def members(key):
    """[{n, name: its message (none: the hero), names: those a monster may be given, icon, sheet, monster: its number among the monsters, first: its level when it joins, last: its highest,
    guest, rows, learned: grows(), knows: what it has when it joins}], the people first."""
    v, out = _v(key), []
    if v == 4:
        at, ident, size = INIT4
        lib = _library(at, ident)
        for n in (*range(1, 10), 25, *GUESTS4):
            u = struct.unpack_from("<44H", lib, at + size * n)
            rows, learned = grows(key, n, n) if n in LEVELS4[0] else ([[0, 0, u[1], u[2], u[3], u[4], u[5], u[6], u[7]]], [])
            out.append({"n": n, "name": None if n < 3 else f"b1001000#{n - 1}", "names": [], "icon": 191 + (u[41] >> 8), "sheet": u[41] & 255, "monster": 0, "first": next((x[0] for x in rows if x[2:9] == list(u[1:8])), rows[0][0]), "last": rows[-1][0],
                        "guest": n in GUESTS4, "rows": rows, "learned": learned, "knows": [[x for x in u[15:28] if x], [x for x in u[28:41] if x]]})
        return out
    for n, r in enumerate(gallery56.rows(key, "character_init")):
        u = struct.unpack_from(f"<{len(r) // 2}H", r)
        if v == 5:
            stats, last, first, icon, sheet, monster, table, name = u[4:11], r[80], r[81], r[79], u[24], u[28] if n > 15 else 0, CHILDREN.get(n, n), f"b1001000#{n}"
            fight, away = u[16:20], u[20:24]
        else:
            stats, last, first, icon, sheet, monster, table, name = u[3:10], r[149], r[150], r[148], u[23], u[25] if n > 7 else 0, r[148], f"b1001000#{n - 1}"
            fight, away = u[15:19], u[19:23]
            if n not in gallery56.WEARERS[6][0]:
                continue
        if not n or not stats[0] or not last:
            continue
        rows, learned = grows(key, n, table)
        names = [f"b1001000#{100 + u[2] + k}" for k in range(4) if 100 + u[2] + k in RECRUITS] if v == 5 and u[2] and n > 17 else []
        out.append({"n": n, "name": None if n == 1 else f"b1002000#{monster - 1}" if names and monster else name, "names": names, "icon": gallery56.FACES + icon, "sheet": sheet, "monster": monster,
                    "first": first, "last": last, "guest": False, "rows": [x for x in rows if x[0] <= last], "learned": learned, "knows": [[x for x in fight if x], [x for x in away if x]]})
    return out


def member(key, n):
    """The row of members() a number of the party the port notes is (the engine's)."""
    return FIRST_RECRUIT + (n - FIRST_RECRUIT) // 3 if _v(key) == 5 and n >= FIRST_RECRUIT else n


FACES = {4: (576, 96, 10, 192), 5: (768, 48, 21, 352), 6: (768, 48, 21, 352)}      # (the faces of the battles' windows, on the icons' sheet: from which row of pixels, a face's side, how many a row, the icon of the first one)


def face_at(key, n):
    """Where the face n is on the sheet of the icons: x, y, its side."""
    y, side, row, _ = FACES[_v(key)]
    return n % row * side, y + n // row * side, side


def face_of(key, icon):
    """A member's face in the battles' windows, in pixels, by its icon; None without one (DQ VI: Amos, those after him one before)."""
    n = icon - FACES[_v(key)][3]
    return None if _v(key) == 6 and n == 7 else n - (_v(key) == 6 and n > 7)


def first_face(key):
    """The icon of the first face."""
    return FACES[_v(key)][3]


def face(key, icon):
    """Where one's face is, by its icon: x, y, its side; DQ V, VI: then the number of the same drawn (the texture f<n>, 128 x 128). DQ VI's Amos has the drawn one alone: 0, 0."""
    if key == DQ4:
        return face_at(key, face_of(key, icon))
    n = face_of(key, icon)
    return (*((0, 0, FACES[_v(key)][1]) if n is None else face_at(key, n)), icon - FACES[_v(key)][3])


def listing(key, lang):
    """What the Companions and Skills tabs show of a game, in a language: {allies: members() in the order they join, skills: skills(), jobs: jobs(), arms: [[a weapon whose blow shows (0: bare hands), 1: it may hit critically, 1: it does something used in a battle]], things: [the other items that do], dummy}."""
    v, up = _v(key), lambda s: s[:1].upper() + s[1:] if s else None      # noqa: E731
    all_, book = members(key), gallery56.book(key) if v == 5 else []
    rank = {n: i for i, n in enumerate(ORDER[v])}
    all_ = sorted((m for m in all_ if v != 4 or m["n"] != 2), key=lambda m: (rank.get(m["n"], 999), book.index(m["monster"]) if m["monster"] in book else 999, m["n"]))
    can, work = skills(key), jobs(key)
    names = sound_contexts.game_names(key, lang, [k for m in all_ for k in (m["name"], *m["names"]) if k] + [s["name"] for s in can] + [k for j in work for k in (j["name"], *(r[0] for r in j["ranks"]))])
    about = sound_contexts.game_texts(key, lang, [s["about"] for s in can if s["about"]])
    look = lambda m: {"face": face(key, m["icon"]), **{k: m[k] for k in ("n", "icon", "monster", "sheet", "first", "last", "guest", "rows")}, "name": up(names.get(m["name"])), "names": [names[k] for k in m["names"] if names.get(k)],      # noqa: E731
                      "young": m["n"] in YOUNG.get(v, ()), "joins": gallery56.joins(key, m["monster"]) if m["names"] else None}
    return {"allies": [look(m) for m in all_], "arms": [[n, int(reach(key, f"c{n}") == 1), int(bool(n and _use(key, n)))] for n in arms(key)], "dummy": dummy(key), "out": OUT[_v(key)],      # (BaseAction::checkActorKaishin: no critical hit against several)
            "things": [n for n in range(1, len(_table(key, "item"))) if n not in arms(key) and _use(key, n)],
            "skills": [{**s, "shows": _effect(key, s["n"]), "name": up(names.get(s["name"])), "about": gallery4._dq4_words(about.get(s["about"]))} for s in can],      # (shows: its effect, if it has one)
            "jobs": [{**j, "name": up(names.get(j["name"])), "ranks": [[names.get(k), won, fight, out] for k, won, fight, out in j["ranks"]]} for j in work]}


def jobs(key):
    """DQ VI's vocations: [{n, name, asks: the vocations to master first, any: one of them is enough for the hero, item, share: what it leaves of each statistic, in percent (HP, wisdom,
    strength, agility, resilience, MP, style), ranks: [[its name, the battles won to reach it, what it teaches for battle, for outside]]}]."""
    if key != "mobile/dq6":
        return []
    out = []
    for n, r in enumerate(gallery56.rows(key, "player_job")):
        if not n:
            continue
        won = [0, *(r[at] for at in WON), struct.unpack_from("<H", r)[0]]
        ranks = [[f"b1006000#{r[at] - 1}", won[k], [x for x in (r[TAUGHT[0][k]], r[TAUGHT[1][k]]) if x], [x for x in (r[TAUGHT[2][k]],) if x]] for k, at in enumerate(RANKS)]
        out.append({"n": n, "name": f"b1006000#{n - 1}", "asks": list(ASKS.get(n) or ANY.get(n, ())), "any": n in ANY, "item": SCROLLS.get(n, 0), "share": list(r[3:10]), "ranks": ranks})
    return out


def skills(key):
    """[{n: its action (its battle form, else the one outside), sort: attack, heal, aid (other spells), away (out of battle only), feat (no spell), out: the one outside, name, about: its description's message, mp, spell, fight, field: where a menu has it, to: who it is for (1 oneself,
    2 the party, 3 the monsters), many (1 one, 2 a group, 3 and 4 all), hits, cures: [least, most] (drains: of MP), odds: gl.ifx's, family: whose resistance counts, turns: how long it lasts (0: the battle), fx: what it does (hub/odds.py), by: [[a member, the level it learns it at, 0: as it joins]], jobs: [[a
    vocation, its rank]]}], in the order of their numbers."""
    v = _v(key)
    mp, about, fight, field, spell, hits, cures = ACTION[v]
    table = _table(key, "action")
    names = sound_contexts.names(key, "en-us")[0]
    called = lambda a: names.get(f"{sound_contexts.SPELLS}#{a - 1}") or ""      # noqa: E731
    by, taught, twin = {}, {}, {}

    def learnt(pair, to):
        """(The actions of one spell: its battle form, the one outside.)"""
        battle, out = pair
        same = {called(a): a for a in battle if called(a)}
        for a in battle:
            to(a)
        for a in out:
            b = twin.get(a) or (battle[0] if v == 4 and battle else same.get(called(a), next((x for x in everyone if called(x) and called(x) == called(a)), None)))
            if b:
                twin[a] = b
            to(b or a)
    all_ = [(m["n"], [[0, *m["knows"]], *m["learned"]]) for m in members(key) if v != 4 or m["n"] != 2]      # (DQ IV's heroine: as the hero)
    everyone = sorted({a for _, steps in all_ for _, battle, _ in steps for a in battle} | {a for j in jobs(key) for _, _, battle, _ in j["ranks"] for a in battle})
    for n, steps in all_:
        for level, battle, out in steps:
            learnt((battle, out), lambda a: by.setdefault(a, {}).setdefault(n, level))
    for j in jobs(key):
        for rank, (_, _, battle, out) in enumerate(j["ranks"], 1):
            learnt((battle, out), lambda a: taught.setdefault(a, {}).setdefault(j["n"], rank))
    outside = {b: a for a, b in twin.items() if a != b}
    of = lambda r, bit: r[bit[0]] >> bit[1] & 1                 # noqa: E731
    result = []
    for a in sorted({*by, *taught}):
        r = table[a]
        o = table[outside[a]] if a in outside else r
        who, many = _aimed(v, r)
        said = struct.unpack_from("<I", r, about)[0] or struct.unpack_from("<I", o, about)[0]
        kind = r[KIND[v]]
        sort = "away" if not of(r, fight) else "feat" if not (of(r, spell) | of(o, spell)) else "attack" if who > 2 and (kind in (HURTS, KILLS, SENDS.get(v)) or v == 4 and a == ZAP4) else "heal" if who < 3 and kind in CURES else "aid"
        result.append({"n": a, "sort": sort, "out": outside.get(a, 0), "name": f"{sound_contexts.SPELLS}#{(a if called(a) else UNNAMED.get(a, outside.get(a, a))) - 1}", "about": _message(key, said), "mp": r[mp] or o[mp], "spell": of(r, spell) | of(o, spell),
                       "fight": of(r, fight), "field": of(o, field), "to": who, "many": many, "hits": list(struct.unpack_from("<2H", r, hits)), "cures": list(struct.unpack_from("<2H", r, cures)),
                       "odds": odds.told(key, r), "family": next((f for f in [odds.works(key, r)[0]] if f is not None and f < len(odds.FAMILIES[v])), None), "turns": odds.LASTS[v].get(a), "fx": odds.DOES[v].get(a, []),
                       "drains": kind == DRAINS, "by": sorted(map(list, by.get(a, {}).items())), "jobs": sorted(map(list, taught.get(a, {}).items()))})
    return result


def arms(key):
    """{a weapon (0: bare hands): the effect of its blow}."""
    v = _v(key)
    own = {item: effect for effect, item in sound_contexts.DQ5_WEAPONS.items()} if v == 5 else {}
    effects = {struct.unpack_from("<H", r, 4)[0] for r in _table(key, "effect" if v == 4 else "effect_param")}
    at = sound_contexts.ITEM_KIND[v]
    return {0: FISTS[v]} | {n: e for n, r in enumerate(_table(key, "item")) if n and r[at] == 1 for e in [own.get(n, WEAPON + n)] if e in effects}


def _effect(key, n):
    """The effect of an action of the party's, 0: none."""
    v, r = _v(key), _table(key, "action")[n]
    return next((FISTS[v] if e == WEAPON else e for e in (struct.unpack_from("<H", r, at)[0] for at in sound_contexts.ACTION_EFFECTS[v][:1 if v == 4 else 2]) if e), 0)


def _aimed(v, r):
    """Who an action is for (1 oneself, 2 the party, 3 the monsters), how many (1 one, 2 a group, 3 and 4 all)."""
    return (r[0x43] >> 5, r[0x44] & 7) if v == 4 else (r[0x3D] & 7, r[0x3D] >> 3 & 7) if v == 5 else (r[0x4E] >> 3 & 7, r[0x4F] & 7)


def _use(key, item):
    """What an item does used in a battle: an action's number, 0: nothing."""
    v = _v(key)
    n = struct.unpack_from("<H", _table(key, "item")[item], BATTLE[v])[0]
    return 0 if n in NO_USE[v] else n


def reach(key, what):
    """How many an action of the party's ("s<its number>"), a weapon's blow ("w<item>", 0: bare hands; "c<item>": a critical hit) or an item's use ("u<item>") reaches: 1 one of the enemies, 2 a group
    of them, 3 all, 0 none (the party, or nothing)."""
    v, n = _v(key), int(what[1:])
    if what[0] in "wc":
        does = {x[0] for i in gallery4.dq4_items(key) if i["n"] == n for x in i["fx"]}
        return 3 if "all" in does else 2 if "group" in does else 1
    n = _use(key, n) if what[0] == "u" else n
    who, many = _aimed(v, _table(key, "action")[n])
    return max(1, min(many, 3)) if n and who > 2 else 0


def turn(key, what, aim=0):
    """The same, as the engine is asked to play it on one of the dummies (ports/dq456/core/battle_view.py answer_party)."""
    v, n = _v(key), int(what[1:])
    does = n if what[0] == "s" else _use(key, n) if what[0] == "u" else 0
    row = _table(key, "action")[does]
    kind = row[KIND[v]] if does else HURTS
    return {"kind": {"s": 2, "u": 3}.get(what[0], 0), "n": n, "aim": aim, "ally": bool(does) and _aimed(v, row) == (2, 1), "hard": what[0] == "c", "needs": "dead" if kind == REVIVES or does in REVIVE_ALL.get(v, ()) else "ill" if kind == CURES_ILLS else None}


# --- Dragon Warrior, Dragon Quest: the hero alone. LevelUpTbl, BaseStatsTbl, ChkNewSpell's levels: a bank and a place in it (ports/dw/versions.py: where Dragon Quest has them); by the version, from the
# program's start: SpellCostTbl (bank 0), the code of the spells whose numbers are drawn (AND #mask, CLC, ADC #least): HEAL, HURT, HEALMORE, HURTMORE ---
NES_LEVELS, NES_STATS, NES_LEARNT, NES_HIGHEST = (3, 0x335B), (1, 0x20CD), (3, 0x2AE9), 30
NES_COSTS, NES_DRAWN = (0x1D53, 0x084D), {0: (0xDBBD, 0x59AD), 1: (0xE749, 0x658E), 8: (0xDBDC, 0x59CC), 9: (0xE764, 0x65A9)}
NES_SORTS = ("heal", "attack", "aid", "away", "aid", "away", "away", "away", "heal", "attack")
# (an enemy's resistances, 0 to 15, to SLEEP, STOPSPELL, HURT and HURTMORE: ChkSpellFail: a spell fails when a number drawn from 0 to 15 is under it)
NES_RESISTED = {2: 0, 4: 1, 1: 2, 9: 2}                      # (the spells they are against: which of the families below)
NES_DUMMY = 0x18                                             # (the golem)


def nes(rom, japanese, colours):
    """listing() of Dragon Warrior or Dragon Quest, the names as keys of the game's texts; grows: what a level's row holds after its experience; mono: {a colour: its grey, as a spell flashes the screen}."""
    from ports.dw import versions
    prg, chr_rom = bytes(rom.prg), bytes(rom.chr)

    def table(where, size):
        bank, at = versions.TABLES[where] if japanese else where
        return chr_rom[at:at + size] if bank == "chr" else prg[0x4000 * bank + at:0x4000 * bank + at + size]
    needs, base, learnt = struct.unpack(f"<{NES_HIGHEST}H", table(NES_LEVELS, 2 * NES_HIGHEST)), table(NES_STATS, 6 * NES_HIGHEST), table(NES_LEARNT, 4 * len(NES_SORTS))[::4]
    costs = prg[NES_COSTS[japanese]:][:len(NES_SORTS)]
    drawn = {n: [prg[at[japanese] + 4], prg[at[japanese] + 4] + prg[at[japanese] + 1]] for n, at in NES_DRAWN.items() if prg[at[japanese]] == 0x29}
    name = lambda n: [f"spell.{n:02d}"]                       # noqa: E731
    return {"grows": ["str", "agi", "hp", "mp"], "dummy": NES_DUMMY, "arms": [], "jobs": [], "mono": {colours[i]: colours[i & 0x30] for i in range(64)},
            "families": [{"name": name(n), "often": [round(100 * (16 - r) / 16, 2) for r in range(16)]} for n in (2, 4, 1)],
            "allies": [{"n": 1, "name": None, "names": [], "icon": None, "sheet": None, "monster": 0, "first": 1, "last": NES_HIGHEST, "guest": False, "young": False, "joins": None,
                        "rows": [[i + 1, needs[i], *base[6 * i:6 * i + 4]] for i in range(NES_HIGHEST)]}],
            "skills": [{"n": n, "sort": sort, "out": 0, "name": name(n), "about": None, "mp": costs[n], "spell": 1, "fight": int(sort != "away"), "field": int(sort in ("away", "heal")), "to": 3 if n in (1, 2, 4, 9) else 1, "many": 1,
                        "hits": drawn.get(n, [0, 0]) if sort == "attack" else [0, 0], "cures": drawn.get(n, [0, 0]) if sort == "heal" else [0, 0], "odds": [["often", [100, 6.25]]] if n in NES_RESISTED else [], "family": NES_RESISTED.get(n),
                        "turns": None, "fx": [[f"nes.{n}"]], "drains": False, "by": [[1, learnt[n]]], "jobs": [], "acts": 2} for n, sort in enumerate(NES_SORTS)]}
