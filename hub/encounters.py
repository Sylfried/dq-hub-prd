"""The groups of monsters met at random, by place, and how often each comes, for the hub's Groups tab (hub/web/groups.js): read in the player's
files, drawn as the game draws them. DQ IV (libdq4core.so): a zone is a row of the encounters (hub/gallery4.py DQ4_TABLES "encount": twelve slots of a monster, A to L, two
special parties, M and N; + 0x1e its level, + 0x1f its rate, + 0x20 its form); the zone of a block of 16 x 16 tiles of a world by the chapter (Encount::setBlock), of a map
(MonsterMap; 0: none). Encount::brew: the form's weights draw one slot (FormationId::select): one of A to E, then a second group of them, often a third, a fourth; one of F to J,
alone, in number; K, with a group of A to E; L, alone; M or N, the whole party. A, F and M come by day only, E, J and N by night only."""
import functools
import struct
from collections import Counter

from . import gallery4, maps4

NONE = 1000                                                   # (an empty slot)
# FormationId::setup: a form (28 bytes: + 0 a third group's chance and + 1 a fourth's, of 256, + 2 the weights of A to E, + 7 F to J's: a weight, the least, the most, + 0x16 K's to N's);
# FormationId::getMonsterCountA_E: how many in a group of A to E (8 bytes: + 0 one more, so many times in + 2, three times at most, + 4 the chapter, + 5 the party's number, + 6 the most)
FORMS, COUNTS = (0xEC99C, 9, 28, 224532), (0xECA9C, 18, 8, 1670)
WIDTHS = 0xFE204, 0xFE71C                                     # getMonsterWidthInt: a monster's row (+ 4 n + 2), its width (10 bytes a row)
ROOM = 255                                                    # Encount::checkScreenOver: the widths of a battle's monsters together
ANY_TIME = 8                                                  # (the form that does not follow the time of day)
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


def _groups(slots, parties, form, number, limit, width, time):
    """{((a monster, the least, the most), ...): the chance of that group}: a zone's, at a time of day ("d", "n", none)."""
    third, fourth = form[0], form[1]
    weights = [*form[2:7], *form[7:22:3], *form[22:26]]
    if number != ANY_TIME and time:
        for i in (4, 9, 13) if time == "d" else (0, 5, 12):
            weights[i] = 0
    weights = [w if (slots[i] != NONE if i < 12 else parties[i - 12]) else 0 for i, w in enumerate(weights)]
    if not sum(weights):
        return {}
    out, first, more = Counter(), _pick(weights), _pick(weights[:5]) if sum(weights[:5]) else [0.0] * 5
    three, four = (third + 1) / 256 if third else 0.0, (fourth + 1) / 256 if fourth else 0.0

    def room(n, others):                                      # (Encount::execThinning: as many as fit on the screen)
        return max(1, (ROOM - sum(width(m) for m in others)) // max(1, width(n)))

    def add(kinds, chance):
        """A battle of these groups of A to E."""
        many = Counter(slots[i] for i in kinds)
        out[tuple(sorted((n, min(g, most), most) for n, g in many.items() for most in [min(g * limit, room(n, [m for m, k in many.items() if m != n for _ in range(k)]))]))] += chance
    for i in range(5):
        for j in range(5):
            two = first[i] * more[j]
            if not two:
                continue
            add((i, j), two * (1 - three))
            for k in range(5) if three else ():
                add((i, j, k), two * three * more[k] * (1 - four))
                for m in range(5) if four else ():
                    add((i, j, k, m), two * three * more[k] * four * more[m])
    for i in range(5, 10):
        if first[i]:
            least, most = form[7 + 3 * (i - 5) + 1], form[7 + 3 * (i - 5) + 2]
            most = min(most, room(slots[i], ()))
            out[((slots[i], min(least, most), most),)] += first[i]
    for j in range(5) if first[10] else ():
        n = min(limit, room(slots[j], (slots[10],)))
        if more[j]:
            out[tuple(sorted([(slots[10], 1, 1), (slots[j], min(3, n), n)]))] += first[10] * more[j]
    if first[11]:
        out[((slots[11], 1, 1),)] += first[11]
    for i in (12, 13):
        if first[i]:
            party = {}
            for n, least, most in parties[i - 12]:            # (the same monster twice: together)
                party[n] = [a + b for a, b in zip(party.get(n, (0, 0)), (least, most))]
            out[tuple(sorted((n, a, max(a, min(b, room(n, [m for m, (k, _) in party.items() if m != n for _ in range(k)])))) for n, (a, b) in party.items()))] += first[i]
    return out


def _steps(rate, ground):
    """How many steps from a battle to the next, on average."""
    loss = RATES[rate] * GROUNDS[ground] >> 8
    return round(2 * (START / (2 * (loss * 6 // 5 if ground == 0 else loss)) + 1))


def _near(key, world, squares):
    """The places a zone of a world is around (their maps), the nearest first, three at most."""
    at = [(16 * (s[0] + .5), 16 * (s[1] + .5)) for s in squares]
    places = [(p["map"], p["x"] / 16, p["y"] / 16) for p in maps4.symbols(key, world) if p["map"] and not p["map"].startswith("ev")]      # (ev: a scene of the story)
    near = Counter()
    for x, y in at:
        for name, _ in sorted(((n, (px - x) ** 2 + (py - y) ** 2) for n, px, py in places), key=lambda v: v[1])[:1]:
            near[maps4.place_code(key, name), name] += 1
    return [name for (_, name), _ in near.most_common(3)]


def dq4(key):
    """{zones: [{id, level, ch: the chapters, world and squares ([x, y], 16 x 16 tiles), or maps; near: the places it is around; walk: {a ground, "" in a dungeon: how many steps
    from a battle to the next}, scenes: its battles' sceneries, by: {"d", "n" or "a" (any time): [[its chance, [[a monster, the least, the most]]]], the most likely first}}],
    widths: {a monster: the room it takes in a battle, in pixels of the game}}."""
    import numpy as np
    lib = gallery4._library(key, gallery4._dq456_files(key)[1])
    rows, special = gallery4._dq4_table(lib, "encount"), gallery4._dq4_table(lib, "special")
    forms, counts = (gallery4._table_at(lib, t) for t in (FORMS, COUNTS))
    width = lambda n: struct.unpack_from("<h", lib, WIDTHS[1] + 10 * struct.unpack_from("<h", lib, WIDTHS[0] + 4 * n + 2)[0])[0]      # noqa: E731
    most = lambda ch: max((c[6] for c in counts if c[4] in {min(x, 5) for x in ch}), default=1)      # noqa: E731
    zones, scenes = {}, gallery4._dq4_field()

    def grounds(n):
        c = maps4._field(key, n)
        w, h, bw, bh = c["WSYN"][:4]
        kinds = np.frombuffer(c["WTEX"][:len(c["WTEX"]) // 6 * 6], np.uint8).reshape(-1, 6)[:, 0]
        return kinds[np.minimum((np.frombuffer(c["WMAP"], "<u2")[:w * bw * h * bh].astype(int) - 1) & 0x3FF, len(kinds) - 1)].reshape(h * bh, w * bw)

    def world(n, table, side, chapters, sea=False, first=0):
        ground = land[n]
        for i, r in enumerate(maps4._asset(key, f"param/param_map_{table}.dat")[4:4 + side * side]):
            x, y = first + i % side, first + i // side
            here = {int(a) for a in np.unique(ground[16 * y:16 * y + 16, 16 * x:16 * x + 16])} & set(LANDS)
            here = {a for a in here if (LANDS[a] == "se") == sea}
            if r == 0xFF or not here:
                continue
            z = zones.setdefault((n, r), {"id": f"w{n}.{r}", "row": r, "world": n, "squares": set(), "ch": set(), "on": set()})
            z["squares"].add((x, y)); z["ch"].update(chapters); z["on"].update(here)
    land = {n: grounds(n) for n in range(3)}
    for table, chapters in TILES:
        world(0, table, 16, chapters)
    world(0, "seatile", 16, (5, 6), sea=True)
    for n, table in ((1, "gottile"), (2, "yamitile")):        # (one zone, everywhere)
        r = maps4._asset(key, f"param/param_map_{table}.dat")[4]
        on = {int(a) for a in np.unique(land[n])} & set(LANDS) - {8, 9}
        zones[n, r] = {"id": f"w{n}.{r}", "row": r, "world": n, "squares": set(), "ch": {5, 6}, "on": on}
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
        by = {time: _groups(slots, parties, forms[number], number, most(z["ch"]), width, time if "world" in z else None) for time in ("d", "n")}
        by = {"a": by["d"]} if by["d"] == by["n"] else by
        if not any(by.values()):
            continue
        in_order = lambda g: [[round(p, 4), [list(x) for x in m]] for m, p in sorted(g.items(), key=lambda v: (-v[1], v[0])) if p > 0]      # noqa: E731
        kept = {k: z[k] for k in ("id", "world", "maps") if k in z}
        out.append({**kept, "ch": sorted(z["ch"]), "level": r[0x1E], "by": {t: in_order(g) for t, g in by.items()},
                    "squares": sorted(z.get("squares", ())), "near": _near(key, z["world"], z["squares"]) if "world" in z and z["squares"] else [],
                    "walk": {LANDS.get(a, ""): _steps(r[0x1F], GROUND_OF.get(a, 0)) for a in sorted(z["on"])},
                    "scenes": sorted(scenes.get(z["row"], {}), key=lambda s: -scenes[z["row"]][s]) if "world" in z else sorted({floor.get(m) for m in z["maps"]} - {None})})
    out.sort(key=lambda z: ("maps" in z, z.get("world", 0), "se" in z["walk"], z["ch"][:1 if "maps" in z else None], z["level"], z["id"]))
    return {"zones": out, "widths": {n: width(n) for z in out for groups in z["by"].values() for _, group in groups for n, _, _ in group}}


@functools.lru_cache(maxsize=3)
def listing(key):
    """A game's groups (dq4()), none of a game whose tables are not read."""
    return dq4(key) if key == gallery4.DQ4 else None
