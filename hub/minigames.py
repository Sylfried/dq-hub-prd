"""The minigames and the casinos of Dragon Quest IV, V and VI, for the hub's Tips tab (hub/web/minigames.js):
where each is played, what it pays and how often, read in the player's files (libdq4core.so, scripts, maps; assets/leveldata).
Their rules and tips are the hub's texts (mg.<rules>.rules, mg.<rules>.tips); a number that is not in the files is named below
with the function of the engine it was read in."""
import functools
import itertools
import re
import struct
import zipfile
from collections import Counter

from translation import sources

from . import encounters, gallery4, maps4, sound_contexts

DQ4_ODDS, DQ4_PAYS, DQ4_CARDS = (0x246D00, 5, 9), 0x246E14, (0x24407E, 46)      # (libdq4core.so: Casino_Slot::avesTable_, Casino_SlotMachine::bingoBonusTable_, FightStadiumManager::cardDataList_)
DQ4_OPEN = ((0, 18), ("ch5", 23), (15, 28), (25, 34), (30, 37), (35, 46))      # (FightStadiumManager::getCardCount: from the start, in chapter 5, then by the highest level of the party)
# where to look and who stands there (a sheet of characters, its place, its side) when a game's scene is not its map as one enters it: the shop's work, Torneko at the counter
SCENES = {"contest": {"x": 0, "y": 1, "z": -0.5}, "slimopolis": {"x": 0, "z": 0.2}, "job": {"x": 0, "y": 0, "z": 1.35, "cast": [[118, 0, 0, 1.6, 0], [67, 0, 0, 0.1, 2]]}, "tourney": {"x": 0, "y": -1.5, "z": 1.5, "cast": [[109, 0, -1.5, -0.5, 2]]}}
JOB_SOLD = (10, 9, 5, 4, 2, 2)                                # (of 32: what a seller brings, one visitor in 8: MaterielMenu_EXTRA_SIDEJOB_SELL::getSellItem)
DQ4_FOES = (175, 176, 177, 178, 170)                          # (the Endor Tourney's: script cccf2)
# the poker's hands, from the highest, as the game names them: the first one's text; what each pays, and what it gives back played at
# best before Double or Nothing (the 2 869 685 hands of 53 cards, every way to keep them)
HANDS = {4: ("b1006000", 299), 5: ("b1010000", 864), 6: ("b1004000", 864)}
HAND_PAYS = {4: (500, 250, 100, 20, 10, 8, 5, 4, 2, 1), 5: (500, 100, 50, 20, 10, 5, 4, 2, 1, 1), 6: (500, 100, 50, 20, 10, 5, 4, 2, 1, 1)}
POKER_BACK = {4: 82.5, 5: 55.9, 6: 55.9}
REELS = ((100, 20, 10, 8, 5, 3), (1000, 200, 100, 50, 20, 6), (10000, 2000, 1000, 200, 100, 20))      # (three, four, five symbols in a row)
REELS3 = {7: 1000, 1: 500, 2: 200, 3: 100, 4: 50, 5: 20, 6: 10}                # (three of a kind; two cherries, 6, from the left: 5)
TOMBOLA = ((1, 256, 252), (1, 128, 167), (1, 36, 182), (1, 16, 181), (1, 8, 177), (1, 2, 178))       # (MaterielMenu_HUKUBIKI_ROOT::setHukubikiPrize: drawn one after another)


# DQ V's and VI's: the games their scripts open (a command and its first number), the furniture that opens one, by the game's name
V_COMMANDS = {5: {(54, 0): "poker", (54, 2): "race", (54, 3): "arena", (54, 5): "tnt", (176, 24): "tombola"},
              6: {(66, 0): "poker", (66, 2): "slimopolis", (339, 2): "contest"}}
V_FURNITURE = {5: {1: "slots", 2: "slots", 3: "slots", 4: "touch"}, 6: {1: "slots", 2: "slots", 3: "slots", 4: "slots", 40: "curling"}}
V_BOARDS = {"mdc1b1": 0, "spb2a": 12, "stout": 24, "suf2": 36, "svb1": 48}      # (the T'n'T boards: their first row of sugoroku_data, their die rolls in it: TownSugorokuManager::startSugoroku)
V_PLACES = "b1007000"                                         # (the name of the map n: #n - 1)


def _files(key):
    return gallery4._dq456_files(key)


@functools.lru_cache(maxsize=64)
def _rows_at(path, mtime, n, name):
    with sources.Zip(path) as z:
        d = z.read(f"assets/leveldata/dq{n}ds_{name}.dat")
    _, count, size = struct.unpack_from("<3I", d)
    return [d[20 + size * i:20 + size * (i + 1)] for i in range(count)]


def _rows(key, name):
    """The rows of a table of DQ V or VI (assets/leveldata)."""
    f = _files(key)[0]
    return _rows_at(str(f), f.stat().st_mtime, int(key[-1]), name)


def _share(p):                                                # (one in ...)
    return round(1 / p, 1) if p else None


@functools.lru_cache(maxsize=32)
def five_reels(columns):
    """(What a line gives back for a token, how often it pays) of a machine of five reels stopped at random: `columns` its reels'
    symbols; three or more of a symbol next to each other pay (casino::Casino_SlotMachine::getResultCoin)."""
    counts, back, hits = [Counter(c) for c in columns], 0, 0
    for line in itertools.product(range(6), repeat=5):
        ways = 1
        for c, s in zip(counts, line):
            ways *= c[s]
        run = max((sum(1 for _ in g), -s) for s, g in ((s, list(g)) for s, g in itertools.groupby(line))) if ways else (0, 0)
        if run[0] >= 3:
            back, hits = back + ways * REELS[run[0] - 3][-run[1]], hits + ways
    total = 1
    for c in columns:
        total *= len(c)
    return back / total, hits / total


@functools.lru_cache(maxsize=32)
def three_reels(columns):
    """The same of a machine of three reels (casino::CasinoSlotCalc::getResult3ReelLine)."""
    counts, back, hits = [Counter(c) for c in columns], 0, 0
    for line in itertools.product(range(1, 8), repeat=3):
        ways = counts[0][line[0]] * counts[1][line[1]] * counts[2][line[2]]
        pays = REELS3[line[0]] if len(set(line)) == 1 else 5 if line[0] == line[1] == 6 else 0
        back, hits = back + ways * pays, hits + ways * bool(pays)
    total = len(columns[0]) * len(columns[1]) * len(columns[2])
    return back / total, hits / total


def _hands(key, n, lang):
    file, first = HANDS[n]
    names = sound_contexts.game_names(key, lang, [f"{file}#{first + i}" for i in range(10)])
    return [[(names.get(f"{file}#{first + i}") or "").lstrip("\ufffd"), pay] for i, pay in enumerate(HAND_PAYS[n])]


def _amid(machines):
    """The middle of machines side by side (four steps across from one to the next, three in depth at most), of the largest group of them; none: None."""
    left, most = [tuple(m) for m in machines], []
    while left:
        group = [left.pop(0)]
        for a in group:
            near = [b for b in left if abs(a[0] - b[0]) < 4.1 and abs(a[2] - b[2]) < 3.1]
            group += near
            left = [b for b in left if b not in near]
        most = max(most, group, key=len)
    return tuple(round(sum(p[i] for p in most) / len(most), 2) for i in range(3)) if most else None


def places4():
    """{a game of DQ IV: [{map, x, y, z, h: its character's sheet, ch: [the chapters], or for the slot machines: types]}]} (its scripts and maps)."""
    key, out = maps4.DQ4, {}
    for name in maps4.links(key):
        there = maps4._there(key, f"script/{name}.bin") and not name.startswith(("ev", "za"))      # (the story's scenes, the game's own test map)
        chapters = maps4.people(key, maps4._asset(key, f"script/{name}.bin"), name) if there else []
        for chapter, objects in enumerate(chapters):
            for p in (p for p in objects if "game" in p and chapter):
                every = out.setdefault(p["game"], [])
                at = next((x for x in every if x["map"] == name), None)
                if at is None:
                    every.append(at := {"map": name, "ch": [], **{k: p[k] for k in ("h", "x", "y", "z")}})
                at["ch"] = sorted({*at["ch"], chapter})
        d = maps4._asset(key, f"map/{name}.stg") if chapters and maps4._there(key, f"map/{name}.stg") else None
        slots = {uid: r["type"] for uid, r in (maps4.furniture(key, d) if d else {}).items() if r["kind"] == maps4.SLOT}
        if slots:
            pos = _amid(o["pos"] for o in (gallery4._dq4_map_cache(key, name, day_first=False) or {}).get("objects", ()) if o["uid"] in slots) or (0, 0, 0)
            out.setdefault("slots", []).append({"map": name, "ch": [c for c, x in enumerate(chapters) if c and x], "x": pos[0], "y": pos[1], "z": pos[2], "types": sorted(slots.values())})
    return out


def dq4(key, lang):
    """DQ IV's: [{id, tab: "casino" or "minigames", rules, tips: the hub's texts (mg.<...>.rules, mg.<...>.tips; mg.<...> alone: a rule), at: [places4()],
    and what it has: plates (plate()), machines, hands, fights, foes, stock...}]."""
    import json
    files = _files(key)
    lib = gallery4._library(key, files[1])
    at = json.loads(json.dumps(gallery4._dq4_kept(key, "games", files, places4)))
    first, types, n = DQ4_ODDS
    odds = [struct.unpack_from(f"<{n}i", lib, first + 4 * n * t) for t in range(types)]
    pays = struct.unpack_from("<8i", lib, DQ4_PAYS)
    first, cards = DQ4_CARDS
    if sum(odds[0]) != 10000 or pays[-1] != 1000 or struct.unpack_from("<H", lib, first)[0] != 1:
        raise ValueError("libdq4core.so: no casino where it should be (another version of the game?)")
    machines = []
    for place in at.get("slots", ()):
        for t, many in sorted(Counter(place.pop("types")).items()):
            back, none = sum(a * b for a, b in zip(odds[t][1:], pays)) / 50000, odds[t][0] / 10000       # (its five lines bet: one of them drawn)
            same = next((m for m in machines if m["map"] == place["map"] and (m["back"], m["hit"]) == (round(100 * back, 1), _share(1 - none))), None)
            if same:
                same["n"] += many
            else:
                machines.append({"map": place["map"], "n": many, "cost": 1, "most": 5, "back": round(100 * back, 1), "hit": _share(1 - none)})
    fights, had = [], 0
    for level, upto in DQ4_OPEN:
        for c in range(had, upto):
            row = struct.unpack_from("<9H", lib, first + 18 * c)
            fights.append({"lv": level, "m": [[m, o + .1, o + .9] for m, o in zip(row[1::2], row[2::2]) if m != 0xFFFF]})
        had = upto
    names = _names(key, lang, sound_contexts.MONSTERS, {m[0] for f in fights for m in f["m"]} | set(DQ4_FOES))
    for f in fights:
        f["m"] = [[*m, names[m[0]]] for m in f["m"]]
    a, b = maps4.SHOP_PAIRS[2]
    row = maps4._shops()[0][maps4.SHOP_ROWS[0]["mf"]]
    pairs = list(zip(row[a:b:2], row[a + 1:b:2]))
    items = _names(key, lang, sound_contexts.ITEMS, {i for i, _ in pairs})
    monsters = maps4._asset(key, "param/param_monster_monster.dat")
    does = lambda n: list(dict.fromkeys(struct.unpack_from("<6H", monsters, 4 + 60 * n + 0x12)))      # noqa: E731 (its actions: gallery4 _actions)
    for place in at.get("slots", ()):                         # (open when the casino is: its other games')
        place["ch"] = next((x["ch"] for x in at.get("poker", ()) if x["map"] == place["map"]), place["ch"])
    out = [{"id": "slots", "tab": "casino", "rules": ["reels3"], "tips": ["slots3"], "plates": ["slots3"], "machines": machines},
           {"id": "poker", "tab": "casino", "rules": ["poker", "poker.pick", "poker.stop"], "tips": ["poker.keep4", "poker.joker", "poker.pick", "poker"], "hands": _hands(key, 4, lang), "back": POKER_BACK[4]},
           {"id": "arena", "tab": "casino", "rules": ["arena"], "tips": ["arena"], "fights": fights},
           {"id": "tourney", "tab": "minigames", "rules": ["tourney"], "tips": ["tourney"], "foes": [[n, names[n], does(n)] for n in DQ4_FOES]},
           {"id": "job", "tab": "minigames", "rules": ["job"], "tips": ["job"], "stock": [[n, price, price // 16, i < 3, _share(sold / 32 / 8), items[n]] for i, ((n, price), sold) in enumerate(zip(pairs, JOB_SOLD))]}]
    return [{**g, "at": [{**p, **SCENES.get(g["id"], {})} for p in at.get(g["id"], [])]} for g in out]


def _maps(key):
    """{a map's number: its name} of DQ V or VI."""
    return {struct.unpack_from("<H", r)[0]: r[4:].split(b"\0")[0].decode("ascii", "replace") for r in _rows(key, "floor_list")}


@functools.lru_cache(maxsize=4)
def _places(key, stamp):
    n, maps, out = int(key[-1]), _maps(key), {}
    number = {name: i for i, name in maps.items()}
    with sources.Zip(_files(key)[0]) as z:
        for f in z.namelist():
            name = f[14:-4]
            if f.startswith("assets/script/") and f.endswith(".bin") and not name.startswith("z"):       # (z...: the games' own test maps)
                for op, raw in sound_contexts._script_commands(z.read(f), 16):
                    first, _, kind = struct.unpack_from("<3i", raw, 4)
                    game = V_COMMANDS[n].get((op, first))
                    if game:
                        place = out.setdefault(game, {}).setdefault(number.get(name, 0), {})
                        if game == "poker":
                            place.setdefault("double", set()).add("pick" if n == 6 and kind == 1 else "hilo")
    slots = {}
    for row, at in zip(_rows(key, "furniture_data"), _rows(key, "furniture_list")):
        game, there = V_FURNITURE[n].get(row[16]), struct.unpack_from("<H", at)[0]
        if game == "slots" and not maps.get(there, "z").startswith("z"):
            kind = row[19] >> 1 & 15 if n == 5 else row[19] >> 3
            slots.setdefault(there, Counter())[kind] += 1
        elif game and not maps.get(there, "z").startswith("z"):
            out.setdefault(game, {}).setdefault(there, {})
    out["slots"] = {m: {"types": c} for m, c in slots.items()}
    return out


def dug(key):
    """[(An item, the T'n'T board of DQ V where it is dug up)]: the twelve rows of sugoroku_data a board has, an item in each."""
    rows = _rows(key, "sugoroku_data") if key == "mobile/dq5" else []
    return [(struct.unpack_from("<H", r, 4)[0], name) for name, first in V_BOARDS.items() for r in rows[first:first + 12]]


def prizes(key):
    """[(An item, the map where a minigame of DQ V or VI gives it)]: the tombola's, the slimes' arena's, the style contest's."""
    f = _files(key)[0]
    at, maps = _places(key, (str(f), f.stat().st_mtime)), _maps(key)
    given = {"tombola": [x[2] + 1 for x in TOMBOLA]} if key == "mobile/dq5" else {
        "slimopolis": [r[12] for r in _rows(key, "arena_param")[1:]], "contest": [r[4] for r in _rows(key, "dresser_rank_list")[1:]]}
    return [(n, maps[m]) for game, items in given.items() for n in items if n for m in at.get(game, ()) if m in maps]


def _machines(key, places):
    """The slot machines of DQ V or VI, by casino: their price, their lines, what they give back, how often they pay."""
    n = int(key[-1])
    five = _rows(key, "slot_drum" if n == 5 else "slot_drum_5reel")
    drums = {five[i][1]: tuple(tuple(r[b] for r in five[i:i + 16]) for b in (2, 3, 4, 5, 0)) for i in range(0, len(five), 16)}
    three = _rows(key, "slot_drum_3reel") if n == 6 else []
    out = []
    for m, place in sorted(places.items()):
        for kind, many in sorted(place["types"].items()):
            if kind > 9:                                      # (three reels, the last machine's of 32 symbols)
                rows = three[16 * (kind - 10):16 * (kind - 10) + (32 if kind == 14 else 16)]
                (back, hit), cost, most, reels = three_reels(tuple(tuple(r[b] for r in rows) for b in (1, 2, 3))), 1, 5, 3
            else:
                (back, hit), cost, most, reels = five_reels(drums[5 if kind in (0, 9) else (kind - 1) % 4 + 1]), 100 if kind in (0, 9) else 10 if kind > 4 else 1, 9, 5
            out.append({"map": m, "n": many, "cost": cost, "most": most, "reels": reels, "back": round(100 * back, 1), "hit": _share(hit)})
    return out


def _names(key, lang, file, ids):
    """{a number: its name in the game} of things of `file` (b1000000 its items, from 1, V_PLACES its maps, from 1, b1002000 its monsters: from 0 in DQ IV, else 1)."""
    first = sound_contexts.MONSTER_NAME[int(key[-1])] if file == sound_contexts.MONSTERS else 1
    names = sound_contexts.game_names(key, lang, [f"{file}#{n - first}" for n in set(ids) if n >= first])
    up = lambda s: s[:1].upper() + s[1:] if s else None       # noqa: E731
    return {n: up(re.sub(r"\s+", " ", re.sub(r"\s*:\s*", " : " if lang == "fr-fr" else ": ", names.get(f"{file}#{n - first}") or "")).strip()) for n in set(ids)}


def _where(key, name, game):
    """Where a game of DQ V or VI is played on a map: {ch: the chapters it is, x, y, z: its character's place (h: its sheet), else the middle of its machines}."""
    chapters = maps4.people(key, maps4._asset(key, f"script/{name}.bin"), name) if maps4._there(key, f"script/{name}.bin") else []
    who = [(c, p) for c, there in enumerate(chapters) if c for p in there if p.get("game") == game]
    if who:
        return {"ch": sorted({c for c, _ in who}), **{k: who[0][1][k] for k in ("h", "x", "y", "z")}, **SCENES.get(game, {})}
    machines = {uid for uid, r in maps4.furniture(key, maps4._asset(key, f"map/{name}.stg")).items() if V_FURNITURE[int(key[-1])].get(r["kind"]) == game}
    at = _amid(o["pos"] for o in (gallery4._dq4_map_cache(key, name, day_first=False) or {}).get("objects", ()) if o["uid"] in machines)
    if at is None and game not in SCENES:
        return None                                          # (a character the map never shows)
    x, y, z = at or (0, 0, 0)
    return {"ch": [c for c, there in enumerate(chapters) if c and there] or [1], "x": x, "y": y, "z": z, **SCENES.get(game, {})}


def _placed(key, lang, games, at):
    """`games` with where each is played ("at": [{map, name, _where()}]), the maps' numbers of `at` and of their tables by their maps' names."""
    maps, names = _maps(key), _names(key, lang, V_PLACES, {m for places in at.values() for m in places})
    for g in games:
        g["at"] = [{"map": maps[m], "name": names[m], **where, **({"double": sorted(p["double"])} if "double" in p else {})}
                   for m, p in sorted(at.get(g["id"], {}).items()) if m in maps for where in [_where(key, maps[m], g["id"])] if where]
        for row in g.get("machines", []) + g.get("boards", []):
            row["map"] = maps[row["map"]]
    return games


def _draws(items):
    """The tombola's prizes drawn one after another ([ways, of how many, item]): [the item, one time in how many it comes], the last none."""
    out, left = [], 1.0
    for ways, of, item in items:
        out.append([item, _share(left * ways / of)])
        left *= 1 - ways / of
    return out + [[None, _share(left)]]


def dq5(key, lang):
    """DQ V's (dq4())."""
    f = _files(key)[0]
    at, maps = _places(key, (str(f), f.stat().st_mtime)), _maps(key)
    cards = [(r[14], [[m, o, round(o + .2, 1)] for m, o in zip(struct.unpack_from("<4H", r), (r[11], r[12], r[13], r[10])) if m]) for r in _rows(key, "stadium_card")[1:]]
    beasts = _names(key, lang, sound_contexts.MONSTERS, {m[0] for _, row in cards for m in row})
    prizes, data = _names(key, lang, sound_contexts.ITEMS, {x[2] + 1 for x in TOMBOLA}), _rows(key, "sugoroku_data")
    boards = [{"map": m, "rolls": data[V_BOARDS[maps[m]]][9]} for m in sorted(at.get("tnt", {}), key=lambda m: V_BOARDS.get(maps[m], 0)) if maps[m] in V_BOARDS]
    return _placed(key, lang, [
        {"id": "slots", "tab": "casino", "rules": ["reels5"], "tips": ["slots5"], "plates": ["slots5"], "machines": _machines(key, at["slots"])},
        {"id": "poker", "tab": "casino", "rules": ["poker", "poker.hilo"], "tips": ["poker.keep", "poker.joker", "poker.hilo", "poker"], "hands": _hands(key, 5, lang), "back": POKER_BACK[5]},
        {"id": "race", "tab": "casino", "rules": ["race"], "tips": ["race"]},
        {"id": "arena", "tab": "casino", "rules": ["arena"], "tips": ["arena"], "fights": [{"lv": lv, "m": [[*m, beasts[m[0]]] for m in row]} for lv, row in cards]},
        {"id": "tnt", "tab": "minigames", "rules": ["tnt"], "tips": ["tnt"], "boards": boards},
        {"id": "touch", "tab": "minigames", "rules": ["touch"], "tips": ["touch"]},
        {"id": "tombola", "tab": "minigames", "rules": ["tombola"], "tips": ["tombola"], "draw": [[n and n + 1, odds, n and prizes[n + 1]] for n, odds in _draws(TOMBOLA)]}], at)


def dq6(key, lang):
    """DQ VI's (dq4())."""
    f = _files(key)[0]
    at = _places(key, (str(f), f.stat().st_mtime))
    ranks, levels = _rows(key, "arena_param")[1:], _rows(key, "dresser_rank_list")[1:]
    sets = sorted(([r[6], [x for x in r[1:6] if x]] for r in _rows(key, "dresser_bonus_equipment")[1:] if r[7] & 7 and r[6]), key=lambda x: (-x[0], len(x[1])))
    items = _names(key, lang, sound_contexts.ITEMS, {r[12] for r in ranks} | {r[4] for r in levels} | {x for _, row in sets for x in row})
    fights = [encounters.fights(key, [z for z in r[8:12] if z]) for r in ranks]      # (three a rank, the champion after the last one's)
    beasts = _names(key, lang, sound_contexts.MONSTERS, {n for rank in fights for team in rank for n, _ in team})
    return _placed(key, lang, [
        {"id": "slots", "tab": "casino", "rules": ["reels5", "reels3"], "tips": ["slots5"], "plates": ["slots5", "slots3"], "machines": _machines(key, at["slots"])},
        {"id": "poker", "tab": "casino", "rules": ["poker", "poker.hilo", "poker.pick"], "tips": ["poker.keep", "poker.joker", "poker.hilo", "poker.pick", "poker"], "hands": _hands(key, 6, lang), "back": POKER_BACK[6]},
        {"id": "slimopolis", "tab": "minigames", "rules": ["slimopolis"], "tips": ["slimopolis"], "ranks": [[struct.unpack_from("<H", r)[0], r[12], items[r[12]], [[[n, many, beasts[n]] for n, many in team] for team in rank]] for r, rank in zip(ranks, fights)]},
        {"id": "contest", "tab": "minigames", "rules": ["contest"], "tips": ["contest"], "levels": [[struct.unpack_from("<H", r)[0], r[5] & 3, r[4], items[r[4]]] for r in levels],
         "sets": [[bonus, [[x, items[x]] for x in row]] for bonus, row in sets]},
        {"id": "curling", "tab": "minigames", "rules": ["curling"], "tips": ["curling"], "courses": [struct.unpack_from("<H", r, 12)[0] for r in _rows(key, "curling_cource_menu")[1:]]}], at)


GAMES = {"mobile/dq4": dq4, "mobile/dq5": dq5, "mobile/dq6": dq6}


def listing_ready(key):
    return key in GAMES and all(f.is_file() for f in _files(key))


def listing(key, lang):
    """The minigames of a game (DQ IV, V, VI), [] of another or without its files."""
    try:
        return GAMES[key](key, lang) if listing_ready(key) else []
    except (OSError, KeyError, StopIteration, zipfile.BadZipFile):
        return []


PLATES = {"slots3": "dq4slot2c.tim", "slots5": "dq5slykbn1.tim"}      # (what the machines pay, on their front: three reels, five)


def plate(key, name):
    """A machine's plate as PNG bytes (drawn once, kept in data/cache/gallery), None if the game has none."""
    import io
    folder = gallery4.sources.DATA / "cache" / "gallery" / key.replace("/", "-")
    f = folder / f"plate-{name}.png"
    if name not in PLATES or not listing_ready(key):
        return None
    if not f.is_file():
        from . import games
        games._sound_stand_in()
        import UnityPy
        from PIL import Image
        with sources.Zip(_files(key)[0]) as z:
            env = UnityPy.load(z.read("assets/bin/Data/datapack.unity3d"))
        o = next((o for o in env.objects if o.type.name == "Texture2D" and o.peek_name() == PLATES[name]), None)
        if o is None:
            return None
        buf, im = io.BytesIO(), o.read().image.convert("RGBA").transpose(Image.Transpose.FLIP_TOP_BOTTOM)
        flat = lambda y: all(b - a < 24 for a, b in im.crop((0, y, im.width, y + 1)).convert("RGB").getextrema())      # noqa: E731 (a row of one colour: below the plate, its frame)
        drawn = [y for y in range(im.height) if not flat(y)]
        im.crop((0, drawn[0], im.width, drawn[-1] + 1)).save(buf, "PNG")
        folder.mkdir(parents=True, exist_ok=True)
        f.write_bytes(buf.getvalue())
    return f.read_bytes()
