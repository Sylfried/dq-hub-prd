"""The groups of monsters met at random, by place, and how often each comes, for the hub's Groups tab (hub/web/groups.js): read in the player's
files, drawn as the game draws them. DQ IV (libdq4core.so): a zone is a row of the encounters (hub/gallery4.py DQ4_TABLES "encount": twelve slots of a monster, A to L, two
special parties, M and N; + 0x1e its level, + 0x1f its rate, + 0x20 its form); the zone of a block of 16 x 16 tiles of a world by the chapter (Encount::setBlock), of a map
(MonsterMap; 0: none). Encount::brew: the form's weights draw one slot (FormationId::select): one of A to E, then a second group of them, often a third, a fourth; one of F to J,
alone, in number; K, with a group of A to E; L, alone; M or N, the whole party. A, F and M come by day only, E, J and N by night only. DQ V and VI: dq56()."""
import base64
import functools
import struct
from collections import Counter
from itertools import product

import numpy as np

from translation import sources

from . import gallery4, gallery56, maps4

NONE = 1000                                                   # (an empty slot)
# FormationId::setup: a form (28 bytes: + 0 a third group's chance and + 1 a fourth's, of 256, + 2 the weights of A to E, + 7 F to J's: a weight, the least, the most, + 0x16 K's to N's);
# FormationId::getMonsterCountA_E: how many in a group of A to E (8 bytes: + 0 one more, so many times in 256, three times at most, + 4 the chapter, + 5 the party's number, + 6 the most)
FORMS, COUNTS = (0xEC99C, 9, 28, 224532), (0xECA9C, 18, 8, 1670)
WIDTHS = 0xFE204, 0xFE71C                                     # getMonsterWidthInt: a monster's row (+ 4 n + 2), its width (10 bytes a row)
ROOM = 255                                                    # Encount::checkScreenOver: the widths of a battle's monsters together
ANY_TIME = 8                                                  # (the form that does not follow the time of day)
ALONE = 0x1C, 0x89                                            # (Encount::checkFiveGroup)
LEAST = 1e-4                                                  # (a group that comes less often is left out)
# CountDown: from START, a call takes 2 x (the zone's rate x the ground's >> 8), a dungeon's x 6 / 5; a call: 2 steps walked (Encount::execWalk: 16 pictures of the engine; a step: 8, PlayerStatus::walkNormal)
START, RATES, GROUNDS = 0x1E00, (96, 160, 192, 256, 480, 576, 672, 768), (353, 102, 384, 640, 461, 256, 256, 307)
GROUND_OF = {1: 6, 2: 5, 3: 2, 4: 7, 5: 3, 7: 6, 8: 1, 9: 1, 10: 4}      # (FieldPlayerManager::getLandType: a tile's kind -> its ground)
LANDS = {1: "pl", 2: "pl", 3: "sd", 4: "wd", 5: "mt", 7: "pl", 8: "se", 9: "se", 10: "po"}
TILES = (("tile1", (1, 2, 4)), ("tile2", (3,)), ("tile3", (5, 6)))      # (Encount::setBlock: the chapters of each)


def _pick(weights):
    """[the chance of each]: a number under their sum, the first whose own share reaches it, its end counted in (FormationId::select)."""
    total, low, out, first = sum(weights), 0, [], True
    for w in weights:
        out.append(max(0, min(low + w, total - 1) - (-1 if first and w else low)) / total if w and total else 0.0)
        first, low = first and not w, low + w
    return out


def _thinned(many, widths):
    """As many of each group (a row a battle, a column a group) as fit on the screen (Encount::execThinning: one less of the largest, the last of them, again and again)."""
    turn = 0
    while len(over := np.flatnonzero(many @ widths > ROOM)) and turn < 99:
        some = many[over]
        most = some.max(1)
        many[over, some.shape[1] - 1 - (some[:, ::-1] == most[:, None]).argmax(1)] -= (most > 1) | (turn >= 5)
        turn += 1
    return many


def _groups(slots, parties, form, number, count, width, time):
    """[[the chance of a group, [[a monster, the least, the most], ...], [[the chance that it comes in these numbers, [how many of each]], ...]], ...], the most likely first: a zone's, at a time of day
    ("d", "n", none), for a party of a number of people (count: its row of COUNTS). Encount::brew draws the monsters, then how many come of each."""
    third, fourth = form[0], form[1]
    weights = [*form[2:7], *form[7:22:3], *form[22:26]]
    if number != ANY_TIME and time:
        for i in (4, 9, 13) if time == "d" else (0, 5, 12):
            weights[i] = 0
    weights = [w if (slots[i] != NONE if i < 12 else parties[i - 12]) else 0 for i, w in enumerate(weights)]
    if not sum(weights):
        return []
    first, more = _pick(weights), _pick(weights[:5]) if sum(weights[:5]) else [0.0] * 5
    three, four = (third + 1) / 256 if third else 0.0, (fourth + 1) / 256 if fourth else 0.0
    out = {}

    def add(group, chance):
        """A battle of these ([a monster, how many], from left to right)."""
        kinds = list(dict.fromkeys(m for m, n in group if n))
        order, many = out.setdefault(tuple(sorted(kinds)), (kinds, Counter()))
        many[tuple(sum(n for m, n in group if m == kind) for kind in order)] += chance

    # (one of A to E, then one more each time it is under + 0 of 256, three times: getMonsterCountA_E; + 6 at most)
    again, size = count[0] / 256, Counter()
    for n, p in enumerate((1 - again, again * (1 - again), again ** 2 * (1 - again), again ** 3), 1):
        size[min(n, count[6])] += p
    numbers = [(np.array(list(product(size, repeat=n))), np.array(list(product(size.values(), repeat=n))).prod(1)) for n in range(5)]
    codes, chances = [], []

    def mixed(kinds, chance):
        """These groups of A to E, each its own number of monsters."""
        if not chance:
            return
        many = _thinned(numbers[len(kinds)][0].copy(), np.array([width(slots[i]) for i in kinds]))
        for g, i in enumerate(kinds) if len(kinds) > 2 else ():      # (Encount::checkFiveGroup: these two come alone in three groups)
            if slots[i] in ALONE:
                many[:, g] = np.where(many[:, 2] > 0, np.minimum(many[:, g], 1), many[:, g])
        codes.append(many @ (1 << 6 * np.array(kinds)))
        chances.append(chance * numbers[len(kinds)][1])
    for i, j in product(range(5), repeat=2):
        two = first[i] * more[j]
        mixed((i, j), two * (1 - three))
        for k in range(5) if two and three else ():
            mixed((i, j, k), two * three * more[k] * (1 - four))
            for m in range(5) if four else ():
                mixed((i, j, k, m), two * three * more[k] * four * more[m])
    if codes:
        found, at = np.unique(np.concatenate(codes), return_inverse=True)
        for code, chance in zip(found.tolist(), np.bincount(at, np.concatenate(chances)).tolist()):
            add([(slots[i], code >> 6 * i & 63) for i in range(5)], chance)
    for i in range(5, 10) if any(first[5:10]) else ():
        least, most = form[7 + 3 * (i - 5) + 1], form[7 + 3 * (i - 5) + 2]
        for n in range(least, most + 1) if first[i] else ():
            add(_thin([[slots[i], n]], width), first[i] / (most - least + 1))
    for j in range(5) if first[10] else ():
        for n in range(3, 8) if more[j] else ():
            add(_thin([[slots[10], 1], [slots[j], min(n, count[6])]], width), first[10] * more[j] / 5)
    if first[11]:
        add([[slots[11], 1]], first[11])
    for i in (12, 13):
        party = list(product(*(range(least, most + 1) for _, least, most in parties[i - 12]))) if first[i] else []
        for some in party:
            add(_thin([[m, n] for (m, _, _), n in zip(parties[i - 12], some)], width), first[i] / len(party))
    groups = [(sum(many.values()), order, sorted(many.items(), key=lambda x: (-x[1], x[0]))) for order, many in out.values()]
    return [[round(p, 4), [[m, min(n[i] for n, _ in many), max(n[i] for n, _ in many)] for i, m in enumerate(order)], [[round(q / p, 4), list(n)] for k, (n, q) in enumerate(many) if not k or q >= LEAST]]
            for p, order, many in sorted(groups, key=lambda g: (-g[0], sorted(g[1])))]


def _steps(rate, ground):
    """How many steps from a battle to the next, on average."""
    loss = RATES[rate] * GROUNDS[ground] >> 8
    return round(2 * (START / (2 * (loss * 6 // 5 if ground == 0 else loss)) + 1))


def _near(key, world, squares):
    """The places a zone of a world is around (their maps), the nearest first, three at most."""
    at = [(16 * (x + .5), 16 * (y + .5)) for x, y in sorted(set().union(*squares.values()))]
    places = [(p["map"], p["x"] / 16, p["y"] / 16) for p in maps4.symbols(key, world) if p["map"] and not p["map"].startswith("ev")]      # (ev: a scene of the story)
    near = Counter()
    for x, y in at:
        for name, _ in sorted(((n, (px - x) ** 2 + (py - y) ** 2) for n, px, py in places), key=lambda v: v[1])[:1]:
            near[maps4.place_code(key, name), name] += 1
    return [name for (_, name), _ in near.most_common(3)]


def dq4(key):
    """{zones: [{id, level, ch: the chapters, world and squares ({a table: [[x, y], 16 x 16 tiles]}, none: everywhere), or maps; near: the places it is around; walk: {a ground, "" in a dungeon: how many steps
    from a battle to the next}, scenes: its battles' sceneries, by: {"d", "n" or "a" (any time): _groups()}}],
    tables: [the chapters of each], widths: {a monster: the room it takes in a battle, in pixels of the game}}."""
    lib = gallery4._library(key, gallery4._dq456_files(key)[1])
    rows, special = gallery4._dq4_table(lib, "encount"), gallery4._dq4_table(lib, "special")
    forms, counts = (gallery4._table_at(lib, t) for t in (FORMS, COUNTS))
    width = lambda n: struct.unpack_from("<h", lib, WIDTHS[1] + 10 * struct.unpack_from("<h", lib, WIDTHS[0] + 4 * n + 2)[0])[0]      # noqa: E731
    whole = lambda ch: max((c for c in counts if c[4] in {min(x, 5) for x in ch}), key=lambda c: (c[6], c[0]))      # noqa: E731  (a whole party's: the most come)
    zones, scenes = {}, gallery4._dq4_field()

    def grounds(n):
        c = maps4._field(key, n)
        w, h, bw, bh = c["WSYN"][:4]
        kinds = np.frombuffer(c["WTEX"][:len(c["WTEX"]) // 6 * 6], np.uint8).reshape(-1, 6)[:, 0]
        return kinds[np.minimum((np.frombuffer(c["WMAP"], "<u2")[:w * bw * h * bh].astype(int) - 1) & 0x3FF, len(kinds) - 1)].reshape(h * bh, w * bw)

    def world(t, table, sea=False):
        ground, n = land[0], 0
        for i, r in enumerate(maps4._asset(key, f"param/param_map_{table}.dat")[4:4 + 256]):
            x, y = i % 16, i // 16
            here = {int(a) for a in np.unique(ground[16 * y:16 * y + 16, 16 * x:16 * x + 16])} & set(LANDS)
            here = {a for a in here if (LANDS[a] == "se") == sea}
            if r == 0xFF or not here:
                continue
            z = zones.setdefault((n, r), {"id": f"w{n}.{r}", "row": r, "world": n, "squares": {}, "ch": set(), "on": set()})
            z["squares"].setdefault(t, set()).add((x, y)); z["ch"].update(TILES[t][1]); z["on"].update(here)
    land = {n: grounds(n) for n in range(3)}
    for t, (table, _) in enumerate(TILES):
        world(t, table)
    world(2, "seatile", sea=True)
    for n, table in ((1, "gottile"), (2, "yamitile")):        # (one zone, everywhere)
        r = maps4._asset(key, f"param/param_map_{table}.dat")[4]
        on = {int(a) for a in np.unique(land[n])} & set(LANDS) - {8, 9}
        zones[n, r] = {"id": f"w{n}.{r}", "row": r, "world": n, "squares": {}, "ch": {5, 6}, "on": on}
    chapter, floor = 1, {gallery4._text(r[2:10]): gallery4._scenery_of(gallery4._text(r[10:21])) for r in gallery4._dq4_table(lib, "floor")}
    for r in gallery4._dq4_table(lib, "monster_map"):         # (+ 2 the chapter, at a dungeon's first map; a row of 0: no monster)
        row, chapter, name = struct.unpack_from("<H", r)[0], r[2] or chapter, gallery4._text(r[3:11])
        if row and name in maps4.links(key):
            z = zones.setdefault(("m", row, maps4.place_code(key, name)), {"id": f"m{row}.{maps4.place_code(key, name)}", "row": row, "maps": [], "ch": set(), "on": {0}})
            z["ch"].add(chapter)
            if name not in z["maps"]:
                z["maps"].append(name)
    out = []
    for z in zones.values():
        r = rows[z["row"]]
        slots, number = struct.unpack_from("<12H", r, 2), r[0x20]
        parties = [[(m, a, b) for m, a, b in struct.iter_unpack("<3H", special[p][2:26]) if m not in (0, NONE) and b] if p else [] for p in struct.unpack_from("<2H", r, 26)]
        by = {time: _groups(slots, parties, forms[number], number, whole(z["ch"]), width, time if "world" in z else None) for time in ("d", "n")}
        by = {"a": by["d"]} if by["d"] == by["n"] else by
        if not any(by.values()):
            continue
        kept = {k: z[k] for k in ("id", "world", "maps") if k in z}
        out.append({**kept, "ch": sorted(z["ch"]), "level": r[0x1E], "music": r[0], "by": by,
                    "squares": {t: sorted(on) for t, on in z.get("squares", {}).items()}, "near": _near(key, z["world"], z["squares"]) if z.get("squares") else [],
                    "walk": {LANDS.get(a, ""): _steps(r[0x1F], GROUND_OF.get(a, 0)) for a in sorted(z["on"])},
                    "scenes": {l: "btl_" + l if "btl_" + l in scenes[z["row"]] else max(scenes[z["row"]], key=scenes[z["row"]].get) for a in z["on"] for l in [LANDS[a]]} if "world" in z
                    else {"": s for s in sorted({floor.get(m) for m in z["maps"]} - {None}, reverse=True)}})
    out.sort(key=lambda z: ("maps" in z, z.get("world", 0), "se" in z["walk"], z["ch"][:1 if "maps" in z else None], z["level"], z["id"]))
    return {"zones": out, "tables": [ch for _, ch in TILES], "widths": {n: width(n) for z in out for groups in z["by"].values() for _, group, *_ in groups for n, _, _ in group}}, width


# --- DQ V and VI (btl::EncountData): a row (encount_data) of ten monsters, A to J (+ 2), a special party (+ 0xc: encount_special), its level (+ 0xd), its rate (+ 0xf, 3 bits from
# the fifth), the weights of the ten and of the party (3 bits each from + 0x10), how many of each come (4 bits each from + 0x15, 3 bits further: MANY); selectGroup draws one: F to J
# alone, in number; the party, whole; A to E: two groups to four (GROUPS: a weight each, where they are), filled one monster at a time, drawn among A to E, until one finds no room.
MANY = ((0, 0), (1, 1), (2, 2), (3, 3), (1, 2), (2, 3), (2, 4), (4, 7), (8, 8))      # (getAppearCount: the least, the most)
GROUPS = {5: 6, 6: 5}                                         # (selectAE_GroupCount: the bit of + 0xe of the first weight)
NIGHT5 = 1                                                    # (DQ V, selectSpecialParty: the party that comes from dusk on in place of a row's, where its bit 1 of + 0xe is set)
# CountDown: START, a call takes 2 x (the rate x the ground's >> 8): LandSubtractValue, and each kind of tile's ground (getLandType), a dungeon's the last
RATES56, GROUNDS56 = tuple(range(64, 513, 64)), (153, 576, 960, 960, 691, 384, 384, 460, 353)
GROUND_OF56 = {5: (6, 5, 1, 7, 2, 3, 6, 0, 0, 4), 6: (6, 5, 1, 7, 2, 3, 0, 0, 0, 4)}
CHAPTERS5 = None, (1,), (3,), (3,)                            # (EncountTile::setupField: the human world's tables a chapter each; the others: when the scripts put someone there)
WIDTHS5 = 0x14D84C, 0x14CC24                                  # (libdq5core.so getMonsterWidthInt, as WIDTHS; DQ VI's: assets/monster/link_list.dat, monster_at.bin)


def _thin(groups, width):
    """The groups ([a monster, how many]) as many as fit on the screen (EncountScreenOver::execThinning: one less of the largest, the last of them, again and again)."""
    turn = 0
    while sum(width(m) * n for m, n in groups) > ROOM and turn < 99:
        most = max(n for _, n in groups)
        g = [g for g in groups if g[1] == most][-1]
        if most > 1 or turn >= 5:
            g[1] -= 1
        turn += 1
    return [g for g in groups if g[1]]


@functools.lru_cache(maxsize=4096)
def _filled(chances, most, places):
    """{((a slot, how many), ...): the chance}: monsters of A to E drawn one by one until one finds no room: a group holds `most` of its slot, there are `places` groups."""
    used = lambda t: sum(-(-n // most[i]) for i, n in enumerate(t) if n)      # noqa: E731
    out, layer = Counter(), Counter({tuple(int(j == i) for j in range(5)): p for i, p in enumerate(chances) if p})
    while layer:
        after = Counter()
        for t, p in layer.items():
            free = used(t) < places
            for i, q in enumerate(chances):
                if q and (free or t[i] % most[i]):
                    after[t[:i] + (t[i] + 1,) + t[i + 1:]] += p * q
                elif q:
                    out[tuple((j, n) for j, n in enumerate(t) if n)] += p * q
        layer = after
    return dict(out)


def _groups56(r, party, shift, width):
    """{((a monster, how many), ...): the chance of that group}: a row's of DQ V or VI, which draws its monsters one at a time."""
    slots, weights = r[2:12], [r[0x10 + i // 2] >> 3 * (i % 2) & 7 for i in range(11)]
    many = [MANY[c] for c in (r[0x15] >> 3 & 15, *(r[0x16 + i // 2] >> 4 * (i % 2) & 15 for i in range(9)))]
    total, out = sum(weights), Counter()

    def add(groups, chance):
        got = {}
        for m, n in _thin([list(x) for x in groups], width):
            got[m] = got.get(m, 0) + n
        out[tuple(got.items())] += chance
    if not total:
        return {}
    for i in range(5, 10):
        for n in many[i] if weights[i] else ():
            add([(slots[i], n)], weights[i] / total / 2)
    if weights[10]:
        p = [(m, *MANY[party[4 + i // 2] >> 3 * (i % 2) & 7]) for i, m in enumerate(party[:4]) if m]
        for ends in {tuple(x[1] for x in p), tuple(x[2] for x in p)}:
            add([(x[0], n) for x, n in zip(p, ends) if n], weights[10] / total / (1 if all(x[1] == x[2] for x in p) else 2))
    mixed = sum(weights[:5])
    if mixed:
        chances, how = tuple(w / mixed for w in weights[:5]), [r[0xE] >> shift & 3, r[0xF] & 3, r[0xF] >> 2 & 3]
        numbers = [range(max(1, a), max(1, b) + 1) if w else (1,) for w, (a, b) in zip(weights, many[:5])]
        share = mixed / total / len(list(product(*numbers)))
        for most in product(*numbers):
            for places, w in enumerate(how, 2):
                for groups, p in _filled(chances, most, places).items() if w else ():
                    split = [(slots[i], k) for i, n in groups for k in [most[i]] * (n // most[i]) + [n % most[i]] if k]
                    add(split, share * w / sum(how) * p)
    return out


def fights(key, zones):
    """The monsters of rows that always send the same ones ([[a monster, how many]] each: an arena's)."""
    rows, special = gallery56.rows(key, "encount_data"), gallery56.rows(key, "encount_special")
    teams = [_groups56(rows[z], special[rows[z][0xC]], GROUPS[gallery56.V_GAMES[key]], lambda m: 0) for z in zones]
    return [[list(x) for x in max(team, key=team.get)] for team in teams]


def dq56(key):
    """The same of DQ V or VI."""
    v = gallery56.V_GAMES[key]
    lib = gallery4._library(key, gallery4._dq456_files(key)[1])
    rows, special, zones = gallery56.rows(key, "encount_data"), gallery56.rows(key, "encount_special"), {}
    with sources.Zip(gallery56._apk(key)) as z:
        for n, how, table, square, grounds in gallery56.blocks(key, z, lib):
            for i, r in enumerate(table):
                if r and grounds:
                    x = zones.setdefault((n, r, how), {"id": f"w{n}.{r}" + (".se" if how == "sea" else ""), "row": r, "world": n, "squares": {}, "ch": set(), "on": Counter()})
                    ch = CHAPTERS5[n] or (i + 1 + (how == "sea"),) if v == 5 else (1,)
                    x["squares"].setdefault(ch[0] - 1, set()).add(square); x["on"].update(grounds); x["ch"].update(ch if v == 5 else ())
        scenes = gallery56._field(key, z, lib)
        link, at = (None, None) if v == 5 else (z.read("assets/monster/link_list.dat"), z.read("assets/monster/monster_at.bin"))
    if v == 5:
        width = lambda m: struct.unpack_from("<h", lib, WIDTHS5[1] + 10 * struct.unpack_from("<h", lib, WIDTHS5[0] + 4 * m)[0])[0]      # noqa: E731
    else:
        width = lambda m: (lambda w: w + (w & 1))(struct.unpack_from("<h", at, 8 * struct.unpack_from("<h", link, 4 * m + 2)[0])[0])      # noqa: E731
    names, floor = gallery56.floors(key), gallery56.floor_sceneries(key)
    for r in gallery56.rows(key, "encount_layout"):
        name, chapter, row = names.get(struct.unpack_from("<H", r)[0]), r[2] if v == 5 else None, r[3 if v == 5 else 2]
        if row and name in maps4.links(key):
            place = maps4.place_code(key, name)
            x = zones.setdefault(("m", row, place), {"id": f"m{row}.{place}", "row": row, "maps": [], "ch": set(), "on": {0}})
            x["ch"].update({chapter} - {None})
            if name not in x["maps"]:
                x["maps"].append(name)

    def scene(x, kind):
        """The scenery of a ground of a zone: its world's, another one where the zone is all on the island, in the snow."""
        s, at_ = gallery56.LANDS[v][x["world"]][kind], scenes[x["row"]]
        snow = "btl_sn02" if s == "btl_wd" else "btl_sn01"
        return max(at_, key=at_.get) if s not in at_ else snow if at_.get(snow) == at_[s] else s
    out = []
    for x in zones.values():
        r, n = rows[x["row"]], x.get("world")
        party = lambda i: special[i] if 0 < i < len(special) else bytes(8)      # noqa: E731
        by = {"a": _groups56(r, party(r[0xC]), GROUPS[v], width)}
        if v == 5 and r[0xE] & 2:
            by = {"d": by["a"], "n": _groups56(r, party(NIGHT5), GROUPS[v], width)}
        if not any(by.values()):
            continue
        loss = lambda kind: RATES56[r[0xF] >> 4 & 7] * GROUNDS56[GROUND_OF56[v][kind - 1] if kind else -1] >> 8      # noqa: E731, B023
        land = lambda kind: "se" if gallery56.LANDS[v][0].get(kind) == "btl_se" else LANDS.get(kind, "")      # noqa: E731
        order = lambda g: [[round(p, 4), [[m, many, many] for m, many in group]] for group, p in sorted(g.items(), key=lambda i: (-i[1], i[0])) if p >= LEAST]      # noqa: E731
        out.append({**{k: x[k] for k in ("id", "world", "maps") if k in x}, "ch": sorted(x["ch"]), "level": r[0xD], "music": r[0], "by": {t: order(g) for t, g in by.items()},
                    "squares": {t: sorted(on) for t, on in x.get("squares", {}).items()}, "near": _near(key, n, x["squares"]) if n is not None else [],
                    "walk": {land(a): round(2 * (START / (2 * loss(a)) + 1)) for a in sorted(x["on"])},
                    "scenes": {land(a): scene(x, a) for a in sorted(x["on"])} if n is not None else {"": s for m in x["maps"][::-1] for s in floor[m][:1] if s}})
    out.sort(key=lambda x: ("maps" in x, x.get("world", 0), "se" in x["walk"], x["ch"][:1 if "maps" in x else None], x["level"], x["id"]))
    return {"zones": out, "tables": [(1,), (2,), (3,)] if v == 5 else [()], "widths": {n: width(n) for x in out for groups in x["by"].values() for _, group in groups for n, _, _ in group}}, width


# Dragon Warrior and Dragon Quest (the same code): a battle is one monster, one of the five of a row of EnemyGroupsTbl, each as likely (GetEnemyInRow); a zone is a row: the
# one of some of the world's squares of 15 x 15 blocks (OvrWrldEnGrid), of a place's floors (ChkDungeonFights; from map 0x0F on CaveEnIndexTbl). A step meets one 1 time in 8 on the
# sand and the hills, in 16 in the trees, the swamps, on a floor; elsewhere in 16 on a square in two, in 32 on the other (ChkFight to ChkFight6). In the row 0, around the first
# castle, one in two of them is fought, one in four on the hills (NormFightModifier, HighFightModifier)
DW_SIDE, DW_ROWS, DW_CAVES = 15, {0x02: 0x10, 0x03: 0x0D, 0x06: 0x12}, range(0x0F, 0x1C)
DW_ODDS = {0x00: 3 / 64, 0x01: 1 / 8, 0x02: 1 / 8, 0x04: 1 / 16, 0x06: 1 / 16, 0x0A: 3 / 64, 0x0B: 1 / 16, 0x0D: 1 / 16}
DW_LANDS = {0x00: "pl", 0x01: "sd", 0x02: "mt", 0x06: "po", 0x0B: "wd"}
# the fights of the story (CheckFights): the golem on the world, before a town (EN_GOLEM), the green dragon in a cave, the axe knight in ruins, the Dragonlord on his last floor: (a monster, a map's number or a place of the world)
DW_FIGHTS = (0x1E, 0x15), (0x21, 0x03), (0x18, (73, 100)), (0x26, 0x06), (0x27, 0x06)      # (the Dragonlord, then his true form)


def dw(prg, at, maps):
    """The same of Dragon Warrior or Dragon Quest: `at`, where its tables are, `maps`, its maps (hub/gallery.py)."""
    every = {m["number"]: m for g in maps["groups"] for m in g["maps"]}
    world, squares, floors = next(m for m in every.values() if m["id"] == "world"), {}, {}

    def zone(ident, row, walk, **more):
        foes = Counter(prg[at["en_groups"] + 5 * row: at["en_groups"] + 5 * row + 5])
        return {"id": ident, "ch": [], "by": {"a": [[many / 5, [[n, 1, 1]]] for n, many in foes.most_common()]}, "walk": walk, **more}
    for y, x in product(range(8), range(8)):
        squares.setdefault(prg[at["en_grid"] + 4 * y + x // 2] >> (0 if x & 1 else 4) & 0x0F, []).append((x, y))
    cells, out = base64.b64decode(world["cells"]), []
    ways = [(z["to"][0], z["x"], z["y"]) for z in maps["zones"]["world"]]
    for row, here in sorted(squares.items()):
        lands = {q: {DW_LANDS[c] for i, c in enumerate(cells) if c in DW_LANDS and (i % world["w"] // DW_SIDE, i // world["w"] // DW_SIDE) == q} for q in here}
        here = [q for q in here if lands[q]]
        far = lambda w: min(max(abs(w[1] - x * DW_SIDE - DW_SIDE // 2), abs(w[2] - y * DW_SIDE - DW_SIDE // 2)) for x, y in here)      # noqa: E731, B023
        near = [w[0] for w in ways if (w[1] // DW_SIDE, w[2] // DW_SIDE) in here] or [min(ways, key=far)[0]] if here and ways else []
        walk = {land: round(1 / (DW_ODDS[c] * (1 if row else 0.25 if land == "mt" else 0.5))) for c, land in DW_LANDS.items() if any(land in lands[q] for q in here)}
        if here:
            out.append(zone(f"w0.{row}", row, walk, world=0, squares={0: here}, near=list(dict.fromkeys(near)), scenes={"": "outside"}))
    for n, m in every.items():
        if n in DW_ROWS or n in DW_CAVES:
            floors.setdefault((m["name"], DW_ROWS[n] if n in DW_ROWS else prg[at["en_caves"] + n - DW_CAVES[0]]), []).append(m)
    for (name, row), on in sorted(floors.items(), key=lambda f: sum(prg[at["en_groups"] + 5 * f[0][1]: at["en_groups"] + 5 * f[0][1] + 5])):      # (the monsters: from the weakest on)
        odds = [DW_ODDS[c] for m in on for c in base64.b64decode(m["cells"]) if c in DW_ODDS]
        out.append(zone(f"m{row}.{name}", row, {"": round(len(odds) / sum(odds)) if odds else 16}, maps=[m["id"] for m in on], scenes={"": "dungeon"}))
    for n, at_ in DW_FIGHTS:
        on = every.get(at_, {}).get("id") if isinstance(at_, int) else min(ways, key=lambda w: (w[1] - at_[0]) ** 2 + (w[2] - at_[1]) ** 2)[0] if ways else None      # noqa: B023
        if on:
            out.append({"id": f"b{n}", "event": 1, "ch": [], "maps": [on], "line": [n], "by": {"a": [[1, [[n, 1, 1]]]]}, "walk": {}, "scenes": {"": "dungeon" if isinstance(at_, int) else "outside"}})
    return {"zones": out, "tables": [()], "side": DW_SIDE}


# --- the fights the maps' scripts start (gallery4.DQ4_FIGHT_OPS, gallery56.FIGHTS: + 4 its kind, 1 as an event, + 8 its row): the bosses', and the others of the story ---
FOLLOWED = {"mobile/dq6": {171: (172, 173)}}                 # the fights another one goes on with, started by no script of a map (Mortamor's next forms, the last one with its hands)


def told(key, z, most, floors=None):
    """Each of them: (its row, its kind, the map whose script starts it, its sceneries); most: how many rows there are, floors: {a map: (its battles' scenery, its events' one)}."""
    from .sound_contexts import _script_commands
    ops, scenes = (gallery4.DQ4_FIGHT_OPS, gallery4.DQ4_FIGHT_SCENES) if key == gallery4.DQ4 else (gallery56.FIGHTS[gallery56.V_GAMES[key]], {})
    for file in z.namelist():
        name = file[14:-4]
        if not file.startswith("assets/script/") or name.startswith("z"):      # (z...: the game's own tests)
            continue
        own, event = (floors or {}).get(name, (None, None))
        for op, raw in _script_commands(z.read(file), 12):
            kind, row = struct.unpack_from("<2i", raw, 4)
            if op in ops and 0 < row < most:
                yield row, kind, name, scenes.get(row) or ((event or own) if kind else (own or event),)


def story(key, width):
    """They as zones: {id, row, event: its kind, maps: where, line: its monsters, from left to right, by: {"a": [[1, the group]]}, music: its row's, walk: none, scenes}."""
    lib = gallery4._library(key, gallery4._dq456_files(key)[1])
    v = gallery56.V_GAMES.get(key)
    rows, special = (gallery56.rows(key, "encount_data"), gallery56.rows(key, "encount_special")) if v else (gallery4._dq4_table(lib, "encount"), gallery4._dq4_table(lib, "special"))
    links, out = maps4.links(key), {}
    first = {maps4.place_code(key, m): m for m in sorted(links, reverse=True)}      # (a map of the story's scenes: its place's)

    def line(row):
        if v:
            p = special[rows[row][0xC]] if 0 < rows[row][0xC] < len(special) else bytes(8)
            return [m for i, m in enumerate(p[:4]) if m for _ in range(MANY[p[4 + i // 2] >> 3 * (i % 2) & 7][1])]
        p = struct.unpack_from("<H", rows[row], 26)[0]
        return [m for m, _, most in struct.iter_unpack("<3H", special[p][2:26]) if m not in (0, NONE) for _ in range(most)] if p else []
    with sources.Zip(gallery56._apk(key) if v else gallery4._dq456_files(key)[0]) as z:
        for row, kind, name, sceneries in told(key, z, len(rows), gallery56.floor_sceneries(key) if v else gallery4._dq4_floors(lib)):
            at = name if name in links else first.get(maps4.place_code(key, name))
            f = out.setdefault(row, {"id": f"b{row}", "row": row, "event": kind, "maps": [], "line": line(row), "music": rows[row][0], "scenes": {}})
            f["maps"] += [at] if at and at not in f["maps"] else []
            f["scenes"].update({str(i): s for i, s in enumerate(dict.fromkeys([*f["scenes"].values(), *(sceneries if sceneries[0] else ("btl_pl",))]))})
    for row, then in FOLLOWED.get(key, {}).items():
        for r in then if row in out else ():
            out[r] = {**out[row], "id": f"b{r}", "row": r, "line": line(r), "music": rows[r][0]}
    out = [{**f, "walk": {}, "by": {"a": [[1, [[m, n, n] for m, n in Counter(f["line"]).items()]]]}} for _, f in sorted(out.items()) if f["line"]]
    return out, {m: width(m) for f in out for m in f["line"]}


# the fights the game numbers otherwise than they come: {a row: where it comes among the others} (DQ IV: Lord Lionel once his servant has fallen; Aamon after the two of the last dungeon)
LATER = {gallery4.DQ4: {169: 170.5, 241: 243.5}}
LAST_CHAPTER = 185                                            # (DQ IV: the row of its fifth chapter's last boss; a boss after it: the sixth)


def dated(key, found, groups):
    """The groups with the chapter of each fight of the story, told by its place's (hub/maps4.py _story: {a chapter: the step of the story that first goes there}) and by the order of the fights:
    never before the one of the fight before it, but where its place is known to be of an earlier one alone. One that is no event: any time from there on (no place known: since its monsters come
    at random). All in the order of the story: the worlds' zones as they are, the dungeons' (_dungeons), the fights by their rows, the game's own order; those that are no event and whose rows are
    not among those of their chapter's events: after the last one the story had come to at their place."""
    every = [dict(z) for z in found["zones"]]                 # (what is found is kept: never changed)
    rank = lambda f: LATER.get(key, {}).get(f["row"], f["row"])      # noqa: E731
    zones, fights = [z for z in every if "line" not in z], sorted((z for z in every if "line" in z), key=lambda z: rank(z))
    of, now, step = {m["id"]: {int(n): s for n, s in g["story"].items()} for g in groups for m in g["maps"]}, 1, 0
    wild = {}
    for z in zones:
        for n in {n for by in z["by"].values() for _, group, *_ in by for n, _, _ in group} if z["ch"] else ():
            wild[n] = min(wild.get(n, 99), z["ch"][0])
    for f in fights:
        steps = {n: s for m in f["maps"] for n, s in of.get(m, {}).items()}
        after = [n for n in steps if n >= now and (n == 6) == (key == gallery4.DQ4 and f["row"] > LAST_CHAPTER and f["event"] and 6 in steps)]
        sure = [n for n, s in steps.items() if s == int(s)]
        here = min(after) if after else max(sure) if sure else now if f["event"] else max((wild.get(n, 0) for n in f["line"]), default=0) or now
        f["ch"] = [here] if f["event"] or not steps else sorted(n for n in steps if n >= min(now, 5)) or [max(steps)]      # (6: DQ IV's fifth chapter too)
        now = max(now, here) if f["event"] else now
        step = f["step"] = steps.get(f["ch"][0], step if f["event"] else 999)
    events = [f for f in fights if f["event"]]

    def order(f):
        around = [next((e for e in side if (rank(e) < rank(f)) == before), None) for side, before in ((reversed(events), True), (events, False))]
        if f["event"] or all(e and e["ch"] == f["ch"][:1] for e in around):
            return rank(f)
        return max((rank(e) for e in events if e["ch"] == f["ch"][:1] and e["step"] <= f["step"]), default=0) + 0.5

    fights.sort(key=lambda f: (f["ch"][0], order(f), rank(f)))
    return {**found, "zones": [z for z in zones if "maps" not in z] + _dungeons([z for z in zones if "maps" in z], of, lambda m: maps4.place_code(key, m)) + fights}


def _dungeons(zones, of, code):
    """The dungeons' zones by the chapter one first goes there in (DQ VI, whose zones say none: their place's own when it has a single one, else by their level), those of a place together, from
    the weakest; the places by the step of the story that goes there, or by their level: those without a step, and those far stronger than what comes next (their depths, for later)."""
    steps = {z["id"]: of.get(z["maps"][0], {}) for z in zones}
    sure = sorted((next(iter(s.values())), z["level"], next(iter(s))) for z in zones for s in [steps[z["id"]]] if len(s) == 1 and all(v == int(v) for v in s.values()))
    for z in zones:
        if not z["ch"] and sure:
            mine = steps[z["id"]]
            z["ch"] = [next(iter(mine)) if len(mine) == 1 and all(v == int(v) for v in mine.values()) else max((x for x in sure if x[1] <= z["level"]), default=sure[0])[2]]
    out = []
    for ch in sorted({z["ch"][0] if z["ch"] else 0 for z in zones}):
        places = {}
        for z in (z for z in zones if (z["ch"][0] if z["ch"] else 0) == ch):
            places.setdefault(code(z["maps"][0]), []).append(z)
        level, at = {p: min(z["level"] for z in own) for p, own in places.items()}, {p: steps[own[0]["id"]].get(ch) for p, own in places.items()}
        order = sorted((p for p in places if at[p] == int(at[p] or 0) and at[p]), key=lambda p: at[p])
        late = [p for i, p in enumerate(order) if (then := sorted(level[q] for q in order[i + 1:i + 4])) and level[p] > then[len(then) // 2] + 4]
        order = [p for p in order if p not in late]
        for p in sorted(late + [p for p in places if p not in order and p not in late], key=lambda p: level[p]):
            order.insert(max((i + 1 for i, q in enumerate(order) if level[q] <= level[p]), default=0), p)
        out += [z for p in order for z in sorted(places[p], key=lambda z: (z["level"], z["id"]))]
    return out


@functools.lru_cache(maxsize=3)
def listing(key):
    """A game's groups."""
    out, width = dq4(key) if key == gallery4.DQ4 else dq56(key)
    fights, wide = story(key, width)
    return {**out, "zones": out["zones"] + fights, "widths": {**out["widths"], **wide}}
