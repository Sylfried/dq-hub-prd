"""Dragon Quest IV's, V's and VI's maps, for the hub's Maps tab (hub/web/maps4.js draws and walks them): their towns, castles and
dungeons in 3D (the port's own 3D maps, its cache: hub/gallery4.py), their floors, walls, exits, chests, doors and characters, their
worlds, and what an adventure log says of its party. Everything is read from the player's files (what DQ V and VI keep
elsewhere: hub/maps56.py); coordinates are the port's (x east, y up, z north: the game's z the other way)."""
import functools
import importlib.util
import json
import math
import re
import struct
import subprocess
import sys
import threading

from ports.dq456.core.progress import WORLD_SIZES
from ports.dq456.world.place_icons import CH_ICONS_DQ4, CH_ICONS_V2
from translation import sources
from . import allies, gallery4, progress

DQ4 = "mobile/dq4"
WORLDS = {DQ4: ("field", "field_gott", "field_yami"),         # (the main world, the island of Zenithia's tower, Nadiria)
          "mobile/dq5": ("field", "fairy_a", "fairy_b", "evil"),           # (the human world, the fairies' in winter and in spring, the dark one)
          "mobile/dq6": ("fieldu", "fieldd", "fields", "fieldm")}          # (the upper one, the lower one, the bottom of the sea, the one between)
TILE_BASE = ((1, 327, 936), (1, 327, 936), (1033, 1196, 1709))        # DQ IV: a world's first tile of each kind (0, 8, 0x18)
WORLD_STEPS = {DQ4: (17, 17, 17), "mobile/dq6": (8, 8, 4, 4)}      # how many steps of the game (30 a second) each picture of the sea lasts (FieldData::draw; DQ IV: Field.UpdatePattern)
WELL, SLOT = 5, 9                                            # (a polygon's surface; a kind of furniture: the casinos' machines)
EXITS, NOT_FLOOR = (1, WELL, 7), (1, WELL, 7, 11)             # a polygon's surface (its high four bits): a door or stairs, a well, the map's edge; a hole
SHEET_COFFIN = 83
MEMBERS = {1: 100, 2: 103, 3: 106, 4: 109, 5: 112, 6: 115, 7: 118, 8: 121, 9: 124, 10: 5, 11: 1, 12: 130, 13: 7, 14: 7, 15: 131, 16: 15, 17: 31,
           18: 44, 19: 132, 20: 133, 21: 134, 22: 149, 23: 138, 24: 135, 25: 127}        # a member of the party -> its sheet (HaveStatus + 2)
CHOICE = {1: (3, 11, 12), 2: (4, 5, 6), 3: (7, 15, 16, 17), 4: (8, 9, 19), 5: (1, 2, 3, 4, 5, 6, 7, 8, 9, 20, 21, 22, 23), 6: (1, 2, 3, 4, 5, 6, 7, 8, 9, 24, 25)}      # those of each chapter (6: after the end)
LINE = 4                                                      # the party's front line
# an adventure log (profile::Profile::collectDATA_PARTY, _PLAYER; decrypted: the port's persistence/logfile_format.py)
LOG = 0x10                                                    # its party block: + 0 its map, + 0x20 the chapter, + 0x21 the wagon owned, + 0x22 its way
                                                              # (u16, a turn: 65536, 0 south), + 0x24 its place (3 fx32), + 0xc4 its front line (4 u32),
                                                              # + 0xd4 its guests (2 u32), + 0xdc the story's switches, + 0x19c the world's veil (16 u16,
                                                              # 1: veiled), + 0x1bc the containers taken, + 0x23c its members' numbers (14 bytes, in the
                                                              # order of their own blocks), + 0x256 the time of day (NIGHT), + 0x4b0 the world
LOG_PLAYERS, LOG_PLAYER, LOG_HP = 0x1088, 0xC8, 4
LOG_SWITCHES, LOG_TAKEN = 64, 128
NIGHT = (1, 4)                                                # the time of day: 1 dawn, 2 day, 3 evening, 4 night (its people: the night's at dawn)


def _apk(key):
    return gallery4._dq456_files(key)[0]


def world_ids(key):
    return tuple(f"world{n}" for n in range(len(WORLDS[key])))


def _own(key):
    """What reads what DQ V and VI keep elsewhere; none for DQ IV."""
    from . import maps56
    return None if key == DQ4 else maps56


@functools.lru_cache(maxsize=64)
def _asset_at(path, mtime, name):
    with sources.Zip(path) as z:
        return z.read(name) if name in z.NameToInfo else None


def _asset(key, name):
    f = _apk(key)
    return _asset_at(str(f), f.stat().st_mtime, "assets/" + name)


def _there(key, name):
    with sources.Zip(_apk(key)) as z:
        return "assets/" + name in z.NameToInfo


# --- a map's floors, walls, exits (assets/map/<map>.stg) ---
def _blocks(data):
    return struct.unpack_from("<3I", data, 4)                # (its furniture, its objects, its collision)


def polygons(key, data):
    """The collision's polygons: [(its 3 or 4 points, its normal, kind (0 floor, 1 wall, 2 an object's wall), surface, its object)]."""
    at = _blocks(data)[2] + 0x10
    count, off = struct.unpack_from("<H", data, at)[0], struct.unpack_from("<I", data, at + 0x24)[0]
    out = []
    for i in range(count):
        p = at + off + 0x60 * i
        v = [x / 4096 for x in struct.unpack_from("<15i", data, p)]
        flags, surface, _, obj = struct.unpack_from("<4H", data, p + 0x3C)
        if key != DQ4:                                        # (its object, a number, its surface: a kind and a number, 16 bits each)
            obj, _, number, kind = struct.unpack_from("<4H", data, p + 0x40)
            surface = 0xFFFF if number == 0xFFFF else exit_id(kind << 16 | number)
        points = [(v[3 * k], v[3 * k + 1], -v[3 * k + 2]) for k in range(3 + (flags & 1))]
        out.append((points, (v[12], v[13], -v[14]), flags >> 8, surface, obj))
    return out


def exit_id(surface):
    """A surface of DQ V or VI (its kind << 16 | its number) as DQ IV writes its own (kind << 12 | number)."""
    return surface >> 16 << 12 | surface & 0xFFF


def furniture(key, data):
    """{uid: its row} of the doors and containers: [.., item, gold, formation, monster, message, door, taken flag, kind]."""
    if _own(key):
        return _own(key).furniture(data)
    at = _blocks(data)[0] + 4
    if data[at - 4:at - 2] != b"\x32\xbc":
        return {}
    rows = [struct.unpack_from("<10H4B", data, at + 0x18 * i) for i in range(data[at + 0x16])]
    return {r[2]: {"item": r[3], "gold": r[4], "monster": r[6], "flag": r[9], "kind": r[10], **({"type": r[13] >> 1} if r[10] == SLOT else {})} for r in rows if r[2]}


@functools.lru_cache(maxsize=3)
def furniture_sounds(key):
    """{a kind of furniture: the sound it makes, opened or broken} (assets/param/param_map_common_param.dat: rows of 24 bytes)."""
    if _own(key):
        return _own(key).furniture_sounds(key)
    d = _asset(key, "param/param_map_common_param.dat")
    return {i: se for i, se in enumerate(struct.unpack_from("<H", d, at + 0x14)[0] for at in range(4, len(d) - 23, 24)) if se}


@functools.lru_cache(maxsize=3)
def links(key):
    """{a map: {an exit: (where it arrives, its map)}} (assets/map/map_link.bin)."""
    if _own(key):
        return _own(key).links(key)
    d, at, p = _asset(key, "map/map_link.bin"), {}, 0             # (chunks: a tag, its size, its data)
    while p + 8 <= len(d) and d[p:p + 4].strip(b"\0"):
        at[d[p:p + 4].decode()] = p
        p += 8 + struct.unpack_from("<I", d, p + 4)[0]
    base, table = at["DATA"] + 8, at["HASH"] + 8
    name = lambda o: d[o:d.index(b"\0", o)].decode("latin1")  # noqa: E731
    out = {}
    for i in range(struct.unpack_from("<H", d, table)[0]):
        r = base + struct.unpack_from("<H", d, table + 2 + 2 * i)[0]
        where, n = struct.unpack_from("<HH", d, r)
        rows = [struct.unpack_from("<3H", d, r + 4 + 6 * k) for k in range(n)]
        out[name(where)] = {a: (b, name(c)) for a, b, c in rows if c}
    return out


def outside_first(m):
    """The order of a place's maps: its outside, then by their name, its numbers as numbers (the 2nd floor before the 10th)."""
    return m["label"]["part"] != "out", [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", m["id"])]


def wells(key):
    """{a map: [those with a well that leads to it]}."""
    out = {}
    for name, to in links(key).items():
        for a, (_, there) in to.items():
            if a >> 12 == WELL:
                out.setdefault(there, []).append(name)
    return out


def outside(key):
    """{a map: [its world, its place there]}: the place it leads out to or is entered from, else that of the nearest map that has one."""
    worlds = range(len(WORLDS[key]))
    on = {p["id"]: n for n in worlds for p in symbols(key, n)}
    out = {}
    for name, to in links(key).items():
        at = next((b & 0xFFF for b, there in to.values() if there == "world" and b & 0xFFF in on), None)
        if at is not None and name != "world":
            out[name] = [on[at], at]
    for n in worlds:
        for p in symbols(key, n):
            if p["map"]:
                out.setdefault(p["map"], [n, p["id"]])
    near = {}
    for name, to in links(key).items():
        for _, there in to.values():
            if "world" not in (name, there):
                near.setdefault(name, []).append(there)
                near.setdefault(there, []).append(name)
    todo = list(out)
    for name in todo:                                        # (it grows as it is read)
        for x in near.get(name, ()):
            if x not in out:
                out[x] = out[name]
                todo.append(x)
    town = {place_code(key, name): at for name, at in out.items()}      # (Pioneer Town's first stages: the game changes where its place leads)
    return {**{name: town[place_code(key, name)] for name in links(key) if place_code(key, name) in town}, **out}


def place_code(key, name):
    """The letters of a map's name that say its place (DQ VI: a kind, its number, its world)."""
    return name[:4 if key == "mobile/dq6" else 2]


@functools.lru_cache(maxsize=3)
def floors(key):
    """{a map: {music: [by day, by night], wagon: it may enter}} (assets/param/param_map_floor.dat: rows of 42 bytes)."""
    if _own(key):
        return _own(key).floors(key)
    d = _asset(key, "param/param_map_floor.dat")
    rows = [d[4 + 42 * i:46 + 42 * i] for i in range((len(d) - 4) // 42)]
    return {r[2:10].split(b"\0")[0].decode("latin1"): {"music": [r[0], r[1]], "wagon": bool(r[37] & 15)} for r in rows}


# --- its characters (assets/script/<map>.bin: a group of objects a chapter, the first the root whose first commands show the
# others, each under its conditions) ---
# the commands read, by the game (the engine's CommandFunction): shows a character; asks a switch, the time of day; draws an object, makes it a wall; strolls;
# opens a shop
OPS = {DQ4: {"show": 7, "switch": 24, "time": 25, "objects": (29, 30), "stroll": 91, "shop": 152},
       "mobile/dq5": {"show": 5, "switch": 3, "time": 86, "objects": (163, 166), "stroll": 21, "shop": 176},
       "mobile/dq6": {"show": 5, "switch": 3, "time": 93, "objects": (180, 183), "stroll": 28, "shop": 16}}
GLINTS = {DQ4: 325, "mobile/dq5": 542, "mobile/dq6": 606}     # (its picture, m<n>: core/map_state.py)
OP_GROUND = {DQ4: 43, "mobile/dq5": 171, "mobile/dq6": 188}   # (where a piece of furniture without an object is: its uid, its place)
OP_OTHER_SHOP, OP_FAMILY = 60, 140                            # (DQ IV, chapter 3: 0 the foxes' shop, 1 who buys only; Torneko's own, kept by his wife)
# the minigame a character opens: its command, its first number (hub/minigames.py)
GAMES = {DQ4: {(17, 0): "poker", (17, 2): "arena", (152, 28): "job", **{(61, n): "tourney" for n in range(1, 6)}},
         "mobile/dq5": {(54, 0): "poker", (54, 2): "race", (54, 3): "arena", (54, 5): "tnt", (176, 24): "tombola"},
         "mobile/dq6": {(66, 0): "poker", (66, 2): "slimopolis"}}
# what a character of DQ IV offers (its shop's first number: MaterielMenu_WINDOW_MANAGER::openMaterielWindow), and the rows of its town's prices
# (libdq4core.so's param::ShopDataFirst, chapters 1 to 4, and ShopDataSecond, from chapter 5: u16, + 1 a night at the inn, pairs of an
# item and its price: the weapons, the armours, the items, the casino's prizes, then another shop's of each), by the map's first letters
# (their getIndex; the first row: the others')
SERVICES = {0: "inn", 1: "save", 2: "arms", 3: "armour", 4: "tools", 5: "prizes", 6: "inn", 7: "save", 8: "arms", 9: "armour", 10: "tools", 12: "coins", 16: "bank", 17: "medals"}
SHOP_PAIRS = {2: (4, 16), 3: (16, 28), 4: (28, 40), 5: (40, 52), 8: (56, 68), 9: (68, 80), 10: (80, 92)}
SHOP_NIGHT = {0: 1, 6: 53}
COIN = {2: 10, 3: 200}                                        # (a coin's price, by chapter: MaterielMenu_COINSALEROOM_ROOT::menuSetup; the others: 20)
TEN_TIMES = "ss5b1b"                                          # (its prizes ten times dearer: MaterielMenu_SHOP_MANAGER::initializeShopItem)
SHOP_ROWS = (dict(zip("ma mb mc md me sb hc cc tb mf mg cd mh mi ce mj mk en".split(), range(1, 19))),
             dict(zip("hc sb cd mf se mm mn mo cg mj mk mi mh hh mb mc md tb ma ha mq mp ci td sh ms ck sm dp mr ss1 ss2 ss3 ss4 ss5".split(), range(1, 36))))


@functools.lru_cache(maxsize=1)
def _shops():
    """DQ IV's rows of prices (V's and VI's: hub/maps56.py)."""
    from . import sound_contexts
    lib = gallery4._library(DQ4, gallery4._dq456_files(DQ4)[1])
    return [[struct.unpack("<104H", r) for r in sound_contexts._dq4_table(lib, x)] for x in ("shop", "shop5")]


@functools.lru_cache(maxsize=1)
def medals():
    """[[an item of DQ IV, how many mini medals it takes]] (MaterielMenu_MEDAL_KING: its counts, then its items, 11 of each, the last ones -1)."""
    lib = gallery4._library(DQ4, gallery4._dq456_files(DQ4)[1])
    at = lib.find(struct.pack("<11i", 15, 20, 25, 30, 34, 38, 43, 47, 52, 60, -1))
    return [] if at < 0 else [[n, c] for c, n in zip(*(struct.unpack_from("<11i", lib, at + 44 * k) for k in (0, 1))) if n > 0]


def service(key, name, chapter, kind):
    """What a character of a map offers: {kind, price (a night at the inn, a person; a casino's coin) or items: [[an item, its price]]}, or none."""
    if _own(key):
        return _own(key).service(key, name, chapter, kind)
    what = SERVICES.get(kind)
    if what in (None, "save", "bank"):
        return what and {"kind": what}
    if what == "coins":
        return {"kind": what, "price": COIN.get(chapter, 20)}
    if what == "medals":
        return {"kind": what, "items": medals()}
    second = chapter >= 5
    row = _shops()[second][SHOP_ROWS[second].get(name[:3] if name[:2] == "ss" else name[:2], 0)]
    if what == "inn":
        return {"kind": what, "price": row[SHOP_NIGHT[kind]]}
    if (name[:2], kind, second) in (("mj", 2, True), ("cd", 3, False)):      # (nothing to sell then: status::ShopList::getShopCount)
        return None
    a, b = SHOP_PAIRS[kind]
    items = [[n, price * (10 if name == TEN_TIMES else 1)] for n, price in zip(row[a:b:2], row[a + 1:b:2]) if n and price]
    return {"kind": what, "items": items} if items else None


@functools.lru_cache(maxsize=3)
def shops(key):
    """Every shop of the game, the special ones too: [{id, map, kind, h: its keeper's sheet, x, y, z, lists: [{ch: [the chapters], items or
    price (service)}]}]."""
    out = {}
    for name in links(key):
        script = _asset(key, f"script/{name}.bin") if _there(key, f"script/{name}.bin") and not name.startswith(("ev", "za")) else None      # (the story's scenes, the game's own test map)
        for chapter, objects in enumerate(people(key, script, name) if script else ()):
            for p, s in ((p, s) for p in objects for s in p["svc"]) if chapter else ():      # (0: no chapter, the game's own tests)
                have, every = {k: s[k] for k in ("items", "price") if k in s}, out.setdefault((name, s["kind"]), [])
                same = next((x for shop in every for x in shop["lists"] if {k: v for k, v in x.items() if k != "ch"} == have), None)
                if same is not None:                         # (the same one, at another chapter or time of day)
                    same["ch"] = sorted({*same["ch"], chapter})
                    continue
                shop = next((x for x in every if all(chapter not in y["ch"] for y in x["lists"])), None)      # (its goods changed)
                if shop is None:
                    every.append(shop := {"id": f"{name}.{s['kind']}" + (f".{len(every) + 1}" if every else ""), "map": name, "kind": s["kind"], "h": p["h"], "x": p["x"], "y": p["y"], "z": p["z"], "lists": []})
                shop["lists"].append({"ch": [chapter], **have})
    return [shop for every in out.values() for shop in every]


def sold(key):
    """{an item: [the maps where a shop sells it]}."""
    out = {}
    for s in shops(key):
        for n, _ in (x for y in s["lists"] if s["kind"] in ("arms", "armour", "tools", "general") for x in y["items"]):
            out.setdefault(n, {})[s["map"]] = True
    return {n: list(maps) for n, maps in out.items()}


def found(key):
    """{an item: [the maps where a chest, a jar or a drawer holds it]}."""
    out = {}
    for name in links(key):
        d = _asset(key, f"map/{name}.stg") if _there(key, f"map/{name}.stg") else None
        for row in (furniture(key, d) if d else {}).values():
            if row["item"]:
                out.setdefault(row["item"], {})[name] = True
    from . import minigames
    for n, name in minigames.dug(key) if key != DQ4 else ():
        out.setdefault(n, {})[name] = True
    return {n: list(maps) for n, maps in out.items()}


# the commands of the scripts by which the story gives an item (or takes it: another number than 0 there): (the command, where the item is among its numbers, where that is told, none: it always gives)
GIVES = {DQ4: ((18, 0, 2),), "mobile/dq5": ((55, 1, 3), (309, 0, 1)), "mobile/dq6": ((150, 1, 3), (161, 0, 1), (325, 0, None))}
PUTS_ON = {"mobile/dq5": 260}                                 # (the one that has a member wear things: its number, then five of them)
BROUGHT = {"mobile/dq5": {255: "caout1", 258: "mjout", 260: "mjout"}}      # (worn by those who join, found nowhere else: Harry's clothes, Debora's whip and dress; where they join)


def given(key):
    """{an item: [the maps whose story gives it, or a minigame there; "world0": the world itself]}."""
    from . import minigames, sound_contexts
    out, ops = {n: {name: True} for n, name in BROUGHT.get(key, {}).items()}, {op: (i, take) for op, i, take in GIVES[key]}
    for name in [*links(key), "field"]:
        d = _asset(key, f"script/{name}.bin") if _there(key, f"script/{name}.bin") else b""
        for p, op, raw in sound_contexts.script_commands(d):
            if op in ops:
                i, take = ops[op]
                v = struct.unpack_from("<4i", raw.ljust(20, b"\0"), 4)
                got = [v[i]] if take is None or not v[take] else []
            else:
                got = struct.unpack_from("<5i", d, p + 8) if op == PUTS_ON.get(key) else ()
            for n in got:
                if n > 0:
                    out.setdefault(n, {})["world0" if name == "field" else re.sub(r"(?<=\w\w)ev\d+$", "", name)] = True      # (a place's copy for a scene of the story: the place)
    for n, name in minigames.prizes(key) if key != DQ4 else ():
        out.setdefault(n, {})[name] = True
    return {n: list(maps) for n, maps in out.items()}


def _commands(d, at):
    body = struct.unpack_from("<I", d, at + 0x14)[0]
    n, table, _, code, size = struct.unpack_from("<5I", d, at + 0x24)
    if not n:
        return []
    base, offs = at + body + (code & ~3), struct.unpack_from("<%dI" % n, d, at + body + (table & ~3))
    out = []
    for i, o in enumerate(offs):
        raw = d[base + o:base + (offs[i + 1] if i + 1 < n else size)]
        out.append((struct.unpack_from("<H", raw)[0],) + struct.unpack_from("<%di" % ((len(raw) - 4) // 4), raw, 4))
    return out


def _parts(d, at):
    """The parts of a block: their places and sizes."""
    n, head = struct.unpack_from("<2I", d, at + 0x10)
    return [(at + head + o, s) for o, s in (struct.unpack_from("<2I", d, at + 0x20 + 8 * i) for i in range(n))]


def people(key, d, name):
    """A map's characters (its script): [a chapter's: [{h: its sheet, d: its way (0 south, 1 east, 2 north, 3 west), x, y, z,
    when: [its conditions: [[a switch, its value] or ["time", t]], one list enough], stroll, k: its number, svc: its services}]]."""
    chapters, ops, games = [], OPS[key], GAMES[key]
    for chapter, (g, _) in enumerate(_parts(d, 0)[key == "mobile/dq6":]):      # (DQ VI's first chapter: its third group, the two before the game's own tests)
        objects = []
        for o, _ in _parts(d, g):
            secs = _parts(d, o)
            lines = [_commands(d, at) for at, _ in secs[1:]] or [[]]
            objects.append((d[secs[0][0]:sum(secs[0])], *lines))
        shown, stack, acted = {}, [], False
        for op, *a in objects[0][1] if objects else ():
            if op in (ops["switch"], ops["time"]):
                what = (op, a[1]) if op == ops["switch"] else (op,)
                if acted:                                        # (a condition after what another one did: that one over)
                    i = next((i for i, (k, _) in enumerate(stack) if k == what), 0)
                    stack, acted = stack[:i], False
                stack.append((what, [a[1], a[2]] if op == ops["switch"] else ["time", a[0]]))
            else:
                acted = True
                if op == ops["show"]:
                    shown.setdefault(a[0] + 1, []).append([c for _, c in stack])
        out = []
        for k, when in sorted(shown.items()):
            if k >= len(objects) or len(objects[k][0]) < 24:
                continue
            head = struct.unpack_from("<6i", objects[k][0])
            if 0 <= head[1] < 0x400 and 0 <= head[2] < 4:
                game, svc = next((games[c[:2]] for part in objects[k][1:] for c in part if c[:2] in games), None), {}
                for c in (c for part in objects[k][1:] for c in part if c[0] == ops["shop"] or key == DQ4 and c[0] in (OP_OTHER_SHOP, OP_FAMILY)):
                    s = service(key, name, chapter, c[1]) if c[0] == ops["shop"] else {"kind": "family"} if c[0] == OP_FAMILY else {"kind": "buyer"} if c[1] else {**service(key, name, chapter, 4), "kind": "foxes"}
                    if s:
                        svc.setdefault(s["kind"], s)
                out.append({**({"game": game} if game else {}), "h": head[1], "d": head[2], "x": head[3] / 4096, "y": head[4] / 4096, "z": -head[5] / 4096,
                            "when": [] if [] in when else when, "stroll": any(c[0] == ops["stroll"] for c in objects[k][1]), "k": k,
                            "svc": list(svc.values())})
        chapters.append(out)
    return chapters


# a door or a container, by what its objects are called: a jar, a barrel; a wardrobe, a chest of drawers
THINGS = (("door", "door"), ("tbox", "chest"), ("tubo", "jar"), ("taru", "jar"), ("tansu", "drawer"), ("hikidashi", "drawer"))


LEAF, FOLIAGE = 44, 0xD001                                    # (the leaves of DQ IV's World Tree, a kind of furniture: found anywhere on its foliage, a surface: TownActionWalk::getSekaijyuUid)


def _squares(key, d, rows):
    """{uid: its place} of the containers nothing draws: a square of a T'n'T board of DQ V (its uid on its polygon), the foliage (the piece of it nearest to its middle)."""
    at = _blocks(d)[2] + 0x10
    count, off = struct.unpack_from("<H", d, at)[0], struct.unpack_from("<I", d, at + 0x24)[0]
    middle = lambda points: [sum(v) / len(points) for v in zip(*points)]      # noqa: E731
    if key == DQ4:
        leaf = next((uid for uid, r in rows.items() if r["kind"] == LEAF), None)
        on = [middle(points) for points, _, _, surface, _ in polygons(key, d) if surface == FOLIAGE] if leaf else []
        amid = middle(on) if on else None
        return {leaf: min(on, key=lambda p: math.dist(p, amid))} if on else {}
    uids = [struct.unpack_from("<H", d, at + off + 0x60 * i + 0x42)[0] for i in range(count)]
    return {uid: middle(points) for uid, (points, *_) in zip(uids, polygons(key, d)) if uid in rows} if key == "mobile/dq5" else {}


def things(key, d, c, script=None):
    """The doors and containers (the empty ones too) of a map (its .stg, its picture's objects: the port's cache), what shines on its ground (its script's): [{i: its objects, kind (THINGS; other;
    ground), n, x, y, z, item, gold, monster, flag}], and {an object (uid): the sound it makes, opened}."""
    rows, r3 = furniture(key, d), lambda v: round(v, 3)
    sounds = {uid: furniture_sounds(key)[r["kind"]] for uid, r in rows.items() if r["kind"] in furniture_sounds(key)}
    out = {}
    for o in (c or {}).get("objects", ()):
        row = rows.get(o["uid"]) if o["uid"] else None
        label = c["names"].get(o["i"], "")
        if row is None and "door" not in label:
            continue
        kind = next((k for part, k in THINGS if part in label), "other")
        t = out.setdefault((kind, o["uid"] or -1 - o["i"]), {**(row or {}), "i": [], "kind": kind, "x": r3(o["pos"][0]), "y": r3(o["pos"][1]), "z": r3(o["pos"][2])})
        t["i"].append(o["i"])
    of = {o["uid"] for o in (c or {}).get("objects", ())}
    for uid, x, y, z in (a for g, _ in (_parts(script, 0) if script else ()) for o, _ in _parts(script, g) for at, _ in _parts(script, o)[1:] for op, *a in _commands(script, at) if op == OP_GROUND[key] and len(a) == 4):
        row = rows.get(uid)
        if row and uid not in of and (row["item"] or row["gold"]):
            out.setdefault(("ground", uid), {**row, "i": [], "kind": "ground", "x": r3(x / 4096), "y": r3(y / 4096), "z": r3(-z / 4096)})
    for uid, (x, y, z) in _squares(key, d, rows).items():
        if uid not in of and (rows[uid]["item"] or rows[uid]["gold"]):
            out.setdefault(("square", uid), {**rows[uid], "i": [], "kind": "other" if key == DQ4 else "chest", "x": r3(x), "y": r3(y), "z": r3(z)})
    return [dict(t, n=n) for (_, n), t in out.items() if t["kind"] in ("door", "chest") or n in sounds or t.get("item") or t.get("gold") or t.get("monster")], sounds


def holds(key, names):
    """What there is to take on each map: {a map: [[its kind (THINGS), its taken flag] or, with nothing in it, [its kind, 0, its objects]]}."""
    out = {}
    for name in names:
        have, _ = things(key, _asset(key, f"map/{name}.stg"), gallery4._dq4_map_cache(key, name, day_first=False), _asset(key, f"script/{name}.bin"))
        out[name] = [[t["kind"], t["flag"]] if t.get("flag") else [t["kind"], 0, *t["i"]] for t in have if t["kind"] != "door"]
    return {name: have for name, have in out.items() if have}


TAKE_FINE, TAKE_LEAN, TAKE_ICON = 32, 46.8, 40                 # the pixels of the containers' textures for a step of the map; how much a town is seen from above (degrees); how wide an icon is
TAKE_FROM = {("mobile/dq5", "drawer"): "cef2c"}                 # a kind whose first one is not as most of them are: the map to take it from


def container(key, kind, icon=False):
    """A kind of container (THINGS), as its game draws it: the first one of its maps by itself, seen as in a town (PNG, a pixel of its texture each, see-through around), or (icon) from its front, in the
    middle of a square, the same for them all; drawn once; None without the port's maps."""
    import io
    import numpy as np
    from PIL import Image
    f = gallery4._kept_folder(key) / f"{gallery4.TAKES}-{'icon-' * icon}{kind}.png"
    if f.is_file():
        return f.read_bytes()

    def squared(img):
        out = Image.new("RGBA", (TAKE_ICON, TAKE_ICON))
        out.paste(img, ((TAKE_ICON - img.width) // 2, (TAKE_ICON - img.height) // 2))
        return out
    if kind == "ground":                                      # (what shines there: the largest of its pictures)
        glint = gallery4._dq4_picture_res(key, f"m{GLINTS[key]}")
        img = Image.open(io.BytesIO(glint)) if glint else None
        buf = io.BytesIO()
        if img:
            img = img.crop((img.width // 2, 0, img.width, img.height // 2))
            (squared(img.resize((2 * img.width, 2 * img.height), Image.NEAREST)) if icon else img).save(buf, "PNG")
        return buf.getvalue() or None
    lean = 0 if icon else math.radians(TAKE_LEAN)
    if kind not in ("chest", "jar", "drawer"):
        return None
    for name in [n] if (n := TAKE_FROM.get((key, kind))) else links(key):
        c = gallery4._dq4_map_cache(key, name, day_first=False) if _there(key, f"map/{name}.stg") else None
        every = next((t["i"] for t in things(key, _asset(key, f"map/{name}.stg"), c)[0] if t["kind"] == kind and t["i"] and all(math.dist(c["objects"][i]["pos"], c["objects"][t["i"][0]]["pos"]) < 1 for i in t["i"])), ()) if c else ()      # (its lid, its drawers with it)
        groups = {}
        for g, first, n in (s for i in every for s in c["spans"].get(i, ())):
            groups.setdefault(g, []).append([a[first:first + n] if a is not None else None for a in c["groups"][g]])
        groups = {g: [np.concatenate(x) if x[0] is not None else None for x in zip(*all_)] for g, all_ in groups.items()}
        ct, st = math.cos(lean), math.sin(lean)
        seen = lambda p: (p[:, 0], p[:, 1] * ct + p[:, 2] * st, p[:, 2] * ct - p[:, 1] * st)      # noqa: E731
        for g, (pos, *more) in groups.items():                # (its front alone, as the game shows it)
            x, y = (v[:len(v) // 3 * 3].reshape(-1, 3) for v in seen(pos)[:2])
            front = np.repeat((x[:, 1] - x[:, 0]) * (y[:, 2] - y[:, 0]) - (x[:, 2] - x[:, 0]) * (y[:, 1] - y[:, 0]) < 0, 3)
            groups[g] = [a[:len(front)][front] if a is not None else None for a in (pos, *more)]
        groups = {g: a for g, a in groups.items() if len(a[0])}
        if not groups:
            continue
        xs, ys = (np.concatenate(v) for v in zip(*(seen(pos)[:2] for pos, *_ in groups.values())))
        w, h = math.ceil(np.ptp(xs) * TAKE_FINE), math.ceil(np.ptp(ys) * TAKE_FINE)
        img = np.zeros((h, w, 3), np.float32)
        far = gallery4._dq4_raster({**c, "groups": groups}, w, h, lambda p: (lambda x, y, z: ((x - xs.min()) * TAKE_FINE, (ys.max() - y) * TAKE_FINE, np.ones(len(p)), z))(*seen(p)), img, sharp=True)
        if not np.isfinite(far).any():
            continue
        rgba = np.dstack([np.clip(img, 0, 1), np.isfinite(far)])
        buf, img = io.BytesIO(), Image.fromarray((rgba * 255).astype(np.uint8))
        (squared(img) if icon else img).save(buf, "PNG")
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(buf.getvalue())
        return buf.getvalue()
    return None


def stage(key, name):
    """What a map has beside its picture (JSON): {floors: [[x, y, z, ...] a polygon], walls: [[x, z, x, z, lowest, highest,
    its object or -1]], exits: [{id, to: [where it arrives, its map] or none, p: its points, n: its normal, flat}],
    things, sounds: (things), people, shown: [the objects (uid) its script shows or hides], music, wagon}."""
    d, r3 = _asset(key, f"map/{name}.stg"), lambda v: round(v, 3)
    if d is None:
        raise LookupError(name)
    out = {"name": name, "floors": [], "walls": [], "exits": [], "things": [], "people": [], **floors(key).get(name, {"music": [0, 0], "wagon": False})}
    to, c = links(key).get(name, {}), gallery4._dq4_map_cache(key, name, day_first=False)
    for points, normal, kind, surface, obj in polygons(key, d):
        what = surface >> 12 if surface != 0xFFFF else 0
        flat = abs(normal[1]) > 0.3
        if what in EXITS:
            out["exits"].append({"id": surface, "to": list(to[surface]) if surface in to else None, "p": [[r3(c) for c in p] for p in points],
                                 "n": [r3(c) for c in normal], "flat": flat})
        elif flat and kind == 0 and what not in NOT_FLOOR:
            out["floors"].append([r3(c) for p in points for c in p])
        elif not flat:
            (ax, _, az), (bx, _, bz) = max(((p, q) for p in points for q in points), key=lambda s: (s[0][0] - s[1][0]) ** 2 + (s[0][2] - s[1][2]) ** 2)
            ys = [p[1] for p in points]
            out["walls"].append([r3(ax), r3(az), r3(bx), r3(bz), r3(min(ys)), r3(max(ys)), obj if kind == 2 and obj != 0xFFFF else -1])
    script = _asset(key, f"script/{name}.bin")
    out["things"], out["sounds"] = things(key, d, c, script)
    out["people"] = people(key, script, name) if script else []
    uids = {o["uid"] for o in (c or {}).get("objects", ()) if o["uid"]}
    out["shown"] = sorted(uids & set(_hidden(key, script))) if script else []
    return out


def _hidden(key, d):
    """The objects (uid) a map's script shows or hides."""
    for g, _ in _parts(d, 0):
        for o, _ in _parts(d, g):
            for at, _ in _parts(d, o)[1:]:
                yield from (a[0] for op, *a in _commands(d, at) if op in OPS[key]["objects"] and a)


# --- its picture, for the page's graphics card: a header (JSON), its vertices (VERTEX), its textures, its meshes' images ---
VERTEX = [("pos", "<f4", 3), ("uv", "<f4", 2), ("col", "u1", 4), ("pivot", "<f4", 3), ("turn", "<f4")]        # (turn: 0 fixed, 1 faces the camera upright, 2 faces it)
FAR = 1e6
PANEL_UP, PANEL = 4, 32                                       # an object's flags: it faces the camera (the port's world/map_objects.py)


def _turn(x, y, z):
    """An object's turn (degrees; the port's world/data.py euler_mat)."""
    import numpy as np
    (cx, sx), (cy, sy), (cz, sz) = ((np.cos(a), np.sin(a)) for a in np.radians((-x, y, -z)))
    return np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]]) @ np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]]) @ np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]])


def _untinted(key):
    """The textures the time of day does not tint (the port's world/map_tint.py)."""
    for d in gallery4._dq4_cache_folders(key):
        try:
            with open(f"{d}/tz_cles.json", encoding="utf-8") as f:
                return set(json.load(f)["ids"])
        except (OSError, ValueError, KeyError):
            pass
    return set()


def _cuts(pos, uv):
    """Where each triangle's piece of the texture stops (a vertex: the least u and v, the most, far when it goes on): on a side where the triangle beside it takes
    another piece, or the same one mirrored, or none is there. Smoothed, a piece takes nothing of the ones beside it in the texture (thin lines on the ground of the battles)."""
    import numpy as np
    n = len(pos) // 3
    P, T = np.round(pos[:3 * n], 3).reshape(n, 3, 3), np.round(uv[:3 * n], 5).reshape(n, 3, 2)
    sides = {}
    for t in range(n):
        for a, b in ((0, 1), (1, 2), (2, 0)):
            ends = sorted((tuple(P[t, k]), tuple(T[t, k])) for k in (a, b))
            sides.setdefault(tuple(ends), []).append(t)
    out = np.tile(np.array([-FAR, -FAR, FAR, FAR], np.float32), (n, 1))
    for ends, of in sides.items():
        (u0, v0), (u1, v1) = ends[0][1], ends[1][1]
        beside = [(u1 - u0) * (T[t, :, 1].mean() - v0) - (v1 - v0) * (T[t, :, 0].mean() - u0) > 0 for t in of]
        for i in (0, 1) if len(set(beside)) == 1 else ():     # (nothing on the other side of it in the texture: a stop, along u or v)
            at = ends[0][1][i]
            for t in of if abs(at - ends[1][1][i]) < 1e-4 else ():
                out[t, i + (0 if at <= T[t, :, i].mean() else 2)] = at
    for of in (x for x in sides.values() if len(x) == 2):     # (the other half of a square: the same stops, where it reaches them)
        for t, o in (of, of[::-1]):
            for i in (0, 1):
                if abs(out[o, i]) < FAR and abs(T[t, :, i].min() - out[o, i]) < 1e-4:
                    out[t, i] = out[o, i]
                if abs(out[o, i + 2]) < FAR and abs(T[t, :, i].max() - out[o, i + 2]) < 1e-4:
                    out[t, i + 2] = out[o, i + 2]
    cuts = np.tile(np.array([-FAR, -FAR, FAR, FAR], np.float32), (len(pos), 1))
    cuts[:3 * n] = np.repeat(out, 3, 0)
    return cuts


# what an object of a way out is, by its name: a door, stairs, a well (not its shadow), a travel door, a ladder or a bridge, a lid, bars or a gate, a lift, what one leaves on, the pillars beside it
WAYS = re.compile(r"door|kd|ido(?!ka|kg)|_tb(tb|daiza)|hasi|futa|tetugo|gt\d|elv|ikada|toroco|fune|hsr", re.I)
WAY_NEAR, WAY_SMALL, WAY_MORE = 0.4, 5, 1.7                  # (units of the map: how far from it its middle is; an object that is one thing; how much wider than the way out its piece of a big one is)


def _ways(key, name, every, groups, names):
    """What each way out of a map is in its picture, for the page to light it whole (as many as stage's exits, in their order; those of one place side by side: one): [[its objects], [[a group, an object,
    first vertex, count] the pieces of its big objects, without one of its own: steps in the floor, a frame]]; neither: an opening."""
    import numpy as np
    to, d = links(key).get(name, {}), _asset(key, f"map/{name}.stg")
    exits = [(to.get(s), np.array(p), abs(n[1]) > 0.3) for p, n, _, s, _ in polygons(key, d) if (s >> 12 if s != 0xFFFF else 0) in EXITS] if d else []
    sides, small, big = [], {}, []
    for n, (where, p, flat) in enumerate(exits):
        by = [s for s in sides if where and s[0] == where and min(np.linalg.norm(a - b) for a in s[1] for b in p) < 1]
        sides = [s for s in sides if all(s is not x for x in by)] + [(where, np.concatenate([p, *(s[1] for s in by)]), flat, [n, *(m for s in by for m in s[3])])]
    spans = {}
    for g, group in enumerate(groups):
        for i, first, count, m in group["parts"]:
            if m < 0 and count:
                spans.setdefault(i, []).append((g, first, count))
    for i, of in spans.items():
        p = np.concatenate([every["pos"][f:f + n] for _, f, n in of])
        if i >= 0 and np.ptp(p, 0).max() < WAY_SMALL:
            if WAYS.search(names.get(i, "")):
                small[i] = (p.min(0), p.max(0))
            continue
        for g, first, count in of:                            # (its pieces: the triangles that share a point)
            at = every["pos"][first:first + count // 3 * 3]
            _, ids = np.unique(np.round(at, 2), axis=0, return_inverse=True)
            ids, piece = ids.reshape(-1, 3), np.arange(len(at))
            while True:
                least = piece.copy()
                np.minimum.at(least, ids.ravel(), np.repeat(piece[ids].min(1), 3))
                if (least == piece).all():
                    break
                piece = least[least]
            of_, at = piece[ids[:, 0]], at.reshape(-1, 3, 3)
            for n in np.unique(of_):
                mine = np.flatnonzero(of_ == n)
                runs = np.split(mine, np.flatnonzero(np.diff(mine) > 1) + 1)
                big.append((at[mine].min((0, 1)), at[mine].max((0, 1)), [[g, i, first + 3 * int(r[0]), 3 * len(r)] for r in runs]))
    out = [[[], []] for _ in exits]
    for where, p, flat, mine in sides:
        lo, hi = p.min(0), p.max(0)
        there = lambda a, b: all(lo[k] - WAY_NEAR <= (a[k] + b[k]) / 2 <= hi[k] + WAY_NEAR for k in (0, 2)) and b[1] > lo[1] - 0.6 and a[1] < hi[1] + 0.6        # noqa: E731, B023
        own = [i for i, (a, b) in small.items() if there(a, b)]
        found = [] if own else [(a, b) for a, b, _ in big if there(a, b) and (flat or b[1] - a[1] > 0.1) and all(b[k] - a[k] < hi[k] - lo[k] + WAY_MORE for k in (0, 2))]
        bits = []
        if found:                                             # (with what else stands in the same place: the steps, the rail and the posts of a stairwell)
            a0, b0 = np.min([a for a, _ in found], 0) - 0.2, np.max([b for _, b in found], 0) + 0.2
            bits = [r for a, b, runs in big if all(a[k] >= a0[k] and b[k] <= b0[k] for k in (0, 2)) and b[1] > lo[1] - 0.6 and a[1] < hi[1] + 0.6 for r in runs]
        for n in mine:
            out[n] = [own, bits]
    return out


def geometry(key, name):
    """A 3D map: 4 bytes (the header's length), the header, the vertices, the textures and meshes' images. The header:
    groups: [{t: its texture, or pam: [an animated palette's number, its event, its textures], blend, late (drawn after the
    characters), z (hides what is behind), lit (never tinted), parts: [[an object, first vertex, count, its model or -1 the
    object's own]]}], textures: [[w, h, where]], vertices, box, objects: [{p, r, s: its place, turn, size; flag, model, tab,
    seq, pmv, uid}], base: how many of them are there at first, tabs, motions, sequences, entries, events, palettes: the port's
    world/map_objects.py, whose rules the page follows, images: [[an object, its model or -1, first vertex, count, frames, where its
    places are, its uv or -1, its colours or -1]], ways: _ways, cuts: a battle's scenery's, where its vertices' are (_cuts), colours: [{event, delay, loop_delay, repeat, end, keys, parts: [[first vertex, count, its alpha]]}]."""
    import numpy as np
    c = gallery4._dq4_map_cache(key, name, day_first=False)
    if c is None:
        raise LookupError(name)
    objects, untinted, game = c["objects"], _untinted(key), key
    of = {}                                                  # (a group's vertices: those of its objects, then of their other models)
    for i, spans in c["spans"].items():
        for k, (key, first, count) in enumerate(spans):
            of.setdefault(key, []).append((first, count, i, -1, (c["imgobj"].get(i) or {k: None})[k]))
    for (i, m), v in c["var"].items():
        for k, (key, first, count) in enumerate(v["spans"]):
            of.setdefault(key, []).append((first, count, i, m, v["images"][k] if v["images"] else None))
    upright = {}                                             # (a panel's vertices before its own turn)

    def stand(i, v):
        o = objects[i]
        if i not in upright:
            s = np.diag(o["scl"]).astype(float)
            try:
                upright[i] = s @ np.linalg.inv(_turn(*o["rot"]) @ s)
            except np.linalg.LinAlgError:
                upright[i] = np.eye(3)
        return (v - np.array(o["pos"])) @ upright[i].T + np.array(o["pos"])

    turn = lambda i: 0 if i < 0 else 2 if objects[i]["flag"] & PANEL else 1 if objects[i]["flag"] & PANEL_UP else 0        # noqa: E731
    seethrough = lambda k: isinstance(k, tuple) and k[0] == "tr"        # noqa: E731
    groups, chunks, textures, blob, at, seen, images, first_of, cuts = [], [], [], [], 0, {}, [], {}, []
    here = lambda: sum(map(len, blob))          # noqa: E731

    def texture(tex):
        raw = np.ascontiguousarray(tex).tobytes()
        if raw not in seen:
            seen[raw] = here(); blob.append(raw)
        textures.append([tex.shape[1], tex.shape[0], seen[raw]])
        return len(textures) - 1

    for key in sorted(c["groups"], key=lambda k: (seethrough(k), k[1] if seethrough(k) else 0)):
        pos, uv, col = c["groups"][key]
        pam = c["pamdef"].get(key)
        tex = c["textures"].get(key)
        if (tex is None and not pam) or uv is None or col is None or not len(pos):
            continue
        v = np.zeros(len(pos), dtype=VERTEX)
        v["pos"], v["uv"][:, 0], v["uv"][:, 1] = pos, uv[:, 0], 1 - uv[:, 1]
        v["col"] = np.clip(col * 255 + 0.5, 0, 255).astype(np.uint8)
        rest, parts, slides = 0, [], []
        for first, count, i, m, img in sorted(of.get(key, ()), key=lambda x: x[0]):
            if first > rest:
                parts.append([-1, at + rest, first - rest, -1])
            rest = first + count
            parts.append([i, at + first, count, m])
            if turn(i):
                v["pos"][first:rest] = stand(i, v["pos"][first:rest])
                v["pivot"][first:rest], v["turn"][first:rest] = objects[i]["pos"], turn(i)
            if img:
                places = np.stack([stand(i, f) for f in img["pos"]]) if turn(i) else img["pos"]
                row = [i, m, at + first, count, len(places), here()]; blob.append(places.astype("<f4").tobytes())
                row.append(here() if img["uv"] is not None else -1)
                if img["uv"] is not None:
                    slides.append((first, rest))
                    blob.append(np.stack([img["uv"][..., 0], 1 - img["uv"][..., 1]], -1).astype("<f4").tobytes())
                row.append(here() if img["col"] is not None else -1)
                if img["col"] is not None:
                    blob.append(img["col"].astype("<f4").tobytes())
                images.append(row)
        if rest < len(pos):
            parts.append([-1, at + rest, len(pos) - rest, -1])
        core = key[2] if seethrough(key) else key
        g = {"t": texture(tex) if tex is not None else 0, "blend": seethrough(key), "late": seethrough(key) and key[1] > 0, "z": seethrough(key) and len(key) == 4 or key in c.get("transz", ()),
             "lit": "tz_" in str(core[1]) if isinstance(core, tuple) else core in untinted, "parts": parts}
        if pam:
            g["pam"] = [pam["pam"], pam["event"], [texture(x) for x in pam["images"]]]
            g["t"] = g["pam"][2][0]
        first_of[key] = at
        chunks.append(v); at += len(v)
        if name.startswith("btl"):
            cuts.append(_cuts(v["pos"], v["uv"]))
            for a, b in slides:                              # (what slides over its texture: water, never stopped)
                cuts[-1][a:b] = (-FAR, -FAR, FAR, FAR)
        groups.append(g)
    every = np.concatenate(chunks) if chunks else np.zeros(0, dtype=VERTEX)
    shown = [every["pos"][a:a + n] for g in groups for i, a, n, m in g["parts"] if m < 0 and i < c["nobj"]] or [np.zeros((1, 3))]
    colours = [{**{k: s[k] for k in ("event", "delay", "loop_delay", "repeat", "end", "keys")}, "parts": [[first_of[k] + d, n, a] for k, d, n, a in spans if k in first_of]}
               for s, spans in zip(c["sra"], c["sra_plages"])]
    stops = here()
    blob.extend(x.tobytes() for x in cuts)
    head = {"groups": groups, "ways": _ways(game, name, every, groups, c["names"]), "cuts": stops if cuts else -1, "textures": textures, "vertices": len(every), "box": [np.min([p.min(0) for p in shown], 0).tolist(), np.max([p.max(0) for p in shown], 0).tolist()],
            "background": c.get("background"), "base": c["nobj"], "tabs": c["tabs"], "motions": c["motions"], "sequences": c["sequences"], "entries": c["sequence_entries"],
            "events": c["ean"], "palettes": [p["durations"] for p in c["pam"]], "images": images, "colours": colours,
            "objects": [{"p": o["pos"], "r": o["rot"], "s": o["scl"], "flag": o["flag"], "model": o["model"], "tab": o["canim"], "seq": o["sequence_object"], "pmv": o["pmv"], "uid": o["uid"],
                         "name": c["names"].get(o["i"], "")[4:]} for o in objects]}
    head = json.dumps(head, default=float).encode()
    head += b" " * (-len(head) % 4)
    return struct.pack("<I", len(head)) + head + every.tobytes() + b"".join(blob)


# --- the worlds (assets/field/*.bin: chunks; WSYN its size, WMAP its tiles, WTEX what each is, SDAT its places) ---
def _field(key, n, name=None):
    """The parts of a world's file (name: another one's)."""
    d, p, c = _asset(key, f"field/{name or WORLDS[key][n]}.bin"), 16, {}
    while p + 8 <= len(d) and d[p:p + 4].strip(b"\0"):
        size = struct.unpack_from("<I", d, p + 4)[0]
        c[d[p:p + 4].decode()] = d[p + 8:p + 8 + size]
        p += 8 + size
    return c


@functools.lru_cache(maxsize=11)
def field(key, n):
    """A world: {w, h (tiles), tiles: each one's number in the texture (u16), kinds: each one's bits: 1 walked on, 2 sailed on, 4 the sea, 8 a coast}."""
    import numpy as np
    if _own(key):
        return _own(key).field(key, n)
    c = _field(key, n)
    w, h, bw, bh = c["WSYN"][:4]
    w, h = w * bw, h * bh
    rows = np.frombuffer(c["WTEX"][:len(c["WTEX"]) // 6 * 6], np.uint8).reshape(-1, 6)
    cells = np.minimum((np.frombuffer(c["WMAP"], "<u2")[:w * h].astype(int) - 1) & 0x3FF, len(rows) - 1)
    attr, kind = rows[:, 0], rows[:, 1]
    s2, s4 = rows[:, 2:4].copy().view("<i2").ravel().astype(int), rows[:, 4:6].copy().view("<i2").ravel().astype(int)
    b0, b1, b2 = TILE_BASE[n]
    tile = np.where(kind == 0, s4 + b0, np.where(kind == 8, s2 + b1, s2 + b2))
    shore = np.where(kind == 0, np.arange(len(rows)), s2)          # (FieldData::isEnable: the coasts walked on)
    walked = np.where(np.isin(attr, (6, 8, 9)), False, np.where(attr == 7, shore < 0x22 if n == 2 else (shore >= 3) & (shore < 40), True))
    bits = walked * 1 + ((attr == 8) | (attr == 7) & ~walked) * 2 + (attr == 8) * 4 + (attr == 7) * 8
    return {"w": w, "h": h, "tiles": tile[cells].astype("<u2"), "kinds": bits[cells].astype(np.uint8)}


def symbols(key, n):
    """A world's places: [{id, icon, x, y (pixels, their middle), w, h, map: the one one enters, at: where}]; holes: those the story gives back alone (DQ VI), once that many holes are filled."""
    to, out = links(key).get("world", {}), {}
    for filled, name in enumerate([None] + (["fieldu_" + v for v in "abcd"] if key == "mobile/dq6" and not n else [])):
        d = _field(key, n, name)["SDAT"]
        for i in range(len(d) // 10):
            _, icon, ident, x, y, w, h = struct.unpack_from("<BBHhhBB", d, 10 * i)
            at, name = to.get(0x7000 | ident, (None, None))
            out.setdefault(ident or -1 - i, {"id": ident, "icon": icon, "x": x, "y": y, "w": w, "h": h, "map": name, "at": at, **({"holes": filled} if filled else {})})
    return list(out.values())


def atlas(key, n):
    """The texture of a world's tiles (DQ VI: one a world)."""
    return f"field{n}" if key == "mobile/dq6" else "field"


@functools.lru_cache(maxsize=6)
def tints(key, name):
    """The mean colour of each tile of a worlds' texture (RGB, row after row, the first at its bottom): a world seen from afar."""
    import numpy as np
    with gallery4._DQ4_TEXTURES:
        px = np.asarray(gallery4._dq4_textures(key)[name].read().image.convert("RGBA"))[::-1, :, :3]
    h, w = px.shape[0] // 16, px.shape[1] // 16
    return px[:16 * h, :16 * w].reshape(h, 16, w, 16, 3).mean((1, 3)).round().astype(np.uint8).reshape(-1, 3)


def world(key, n):
    """A world for the page (JSON): its size, its tiles, their colours and kinds (base64), its places, the textures of its tiles and of its places; moves: its tiles that move: [the first, how many,
    their pictures, one after another in the texture, how many steps each lasts]; DQ VI: what shows through it and what the story changes (hub/maps56.py under)."""
    import base64
    f = field(key, n)
    b64 = lambda a: base64.b64encode(a.tobytes()).decode()     # noqa: E731
    _, first, last = TILE_BASE[n] if key == gallery4.DQ4 else _own(key).TILE_BASE[key][n]
    more = _own(key).under(key, n) if key == "mobile/dq6" else {}
    return {"w": f["w"], "h": f["h"], "tiles": b64(f["tiles"]), "moves": [[first, (last - first) // 8 if last else 44, 8, 17 if key == gallery4.DQ4 else 16], *([[last, 16 if more and n == 3 else 4, 24, WORLD_STEPS.get(key, (16,) * 4)[n]]] if last else [])],
            **{k: {**v, "tiles": b64(v["tiles"])} if k == "under" else v for k, v in more.items()}, "tints": b64(tints(key, atlas(key, n))), "atlas": atlas(key, n), "symbols": "symbol" if key == "mobile/dq6" else "field", "icons": CH_ICONS_V2.get(key[7:], CH_ICONS_DQ4), "kinds": b64(f["kinds"]), "places": symbols(key, n), **floors(key).get(WORLDS[key][n], {"music": [0, 0]})}


# --- the towns the games have a drawn map of (the phone's map button): the textures "<stem>_map<n>", 256 x 256 (DQ V, VI: their first 192 rows), by the stem of
# their maps' names, ":" how many when there are several (as the town grows, or later in the story) ---
PLANS = {4: "cb cd cf cg ha hc:3 hh ma mb:2 mc md me mf mh mi mj mm mn mo mp mq mr ms",
         5: "cbout:2 ccout cdout:2 maout1 maout2:2 mbout mcout1 mcout2 mdout meout mfout mgout mhout miout mjout mkout mlout",
         6: "c03dout c08dout h01dout h01uout h02dout m01dout m01uout m02uout m03dout:2 m04dout m05dout:2 m06dout m06uout m07dout m08dout m09dout m10dout m10uout m11uout "
            "m12uout m13dout m14dout:2 m19dout"}


# --- the list of its maps, for their menu ---
def listing(key, lang):
    """The Maps tab: {worlds: [{id, music}], groups: [{place: its name in the game, or kind and x (gl.map4.<kind>), maps: [{id,
    label (hub/gallery4.py dq4_map_label)}], story: when it is reached (_story)}], members: {a member's number: its name in the game}, chapters: (chapters), wells, outside, shops, holds, plans: [[a stem, how many]] (PLANS),
    sheets: the characters' it has, none as long as they were not drawn}; none without the port's maps."""
    from . import sound_contexts
    all_ = gallery4.dq4_map_names(key)
    names = [n for n in all_ if n in links(key) and not n.startswith("ev" if _own(key) else ("ev", "z")) and _there(key, f"map/{n}.stg")]      # (ev: the story's scenes, z: DQ IV's tests)
    if not names:
        return None
    named = lambda keys: {**sound_contexts.game_names(key, "en-us", keys), **{k: v for k, v in sound_contexts.game_names(key, lang, keys).items() if v}}     # noqa: E731  (a language not read yet: in English)
    common = {"worlds": list(world_ids(key)), "wells": wells(key), "outside": outside(key), "shops": shops(key), "sheets": gallery4.sheets(key),
              "plans": [[stem, int(n or 1)] for stem, _, n in (p.partition(":") for p in PLANS[int(key[-1])].split())],
              "holds": gallery4._dq4_kept(key, f"holds-{len(names)}", gallery4._dq456_files(key), lambda: holds(key, names))}      # (more maps drawn since: read again)
    if _own(key):
        groups, worlds = _own(key).groups(key, lang, names)
        _story(key, groups, _own(key).steps(key))
        return {**common, "names": worlds, "groups": groups, "members": {}, "chapters": _own(key).chapters(key, {m["id"] for g in groups for m in g["maps"]})}
    places = named([f"b1007000#{n}" for n in gallery4.DQ4_PLACE_OF.values()])
    groups = {}
    for name in names:
        n = gallery4.DQ4_PLACE_OF.get(name[:3], gallery4.DQ4_PLACE_OF.get(name[:2]))
        place = places.get(f"b1007000#{n}") if n is not None else None
        label = gallery4.dq4_map_label(name, all_)
        if place:
            label["place"] = place[:1].upper() + place[1:]
            label["stage"] = label.get("stage") or None
        elif gallery4.DQ4_NAMED.get(name[:2]):                 # (named by the place beside it)
            label["x"] = places[f"b1007000#{gallery4.DQ4_PLACE_OF[gallery4.DQ4_NAMED[name[:2]]]}"]
        g = groups.setdefault(n if place else name[:2], {"place": label.get("place"), "kind": label["kind"], "x": label["x"], "maps": []})
        g["maps"].append({"id": name, "label": label})
    kept, homes = {}, gallery4.DQ4_HOMES
    building = lambda name: re.match(r"..\d?[a-z]?\d?", name)[0]                # noqa: E731
    for s in common["shops"]:                                # (a house or a building called by what is sold there, else by who lives there)
        if s["kind"] != "save" and s["kind"] not in kept.setdefault(building(s["map"]), []):
            kept[building(s["map"])].append(s["kind"])
    said = {**sound_contexts.game_texts(key, "en-us", homes.values()), **sound_contexts.game_texts(key, lang, homes.values())}
    for g in groups.values():                                # (a castle and its town: which of the two)
        if any(m["label"]["part"] in ("inn", "church", "house", "building") for m in g["maps"]):
            for m in g["maps"]:
                if m["id"][0] == "c" and (m["label"]["part"] is None or m["label"]["part"] == "out" and any(x["id"][0] == "h" and x["label"]["part"] == "out" for x in g["maps"])):
                    m["label"]["castle"] = True
    for m in (m for g in groups.values() for m in g["maps"]):
        b, label = building(m["id"]), m["label"]
        if label.get("part") in ("house", "building"):
            letter = gallery4.DQ4_SHOP_BUILDINGS.get(b.rstrip("0123456789")[-1])
            label["sold"] = kept.get(b, [letter] if letter else [])[:2]
        if b in homes and "@b" in said.get(homes[b], ""):
            label["home"] = said[homes[b]].split("@b")[0][2:]
        if m["id"].startswith("ss0"):
            label["chapter"] = 5
    for g in groups.values():                                # (the houses no one's: numbered among themselves)
        left = {}
        for m in g["maps"]:
            if m["label"].get("part") in ("house", "building") and not m["label"].get("sold") and "home" not in m["label"]:
                left.setdefault((m["label"].get("stage"), m["label"]["part"]), {}).setdefault(building(m["id"]), []).append(m["label"])
        for houses in left.values():
            for n, (_, labels) in enumerate(sorted(houses.items()), 1):
                for label in labels:
                    label["n"] = n if len(houses) > 1 else 0
    for g in groups.values():                                # (a place's outside first)
        g["maps"].sort(key=outside_first)
    _story(key, list(groups.values()), ((step, n, name) for step, n, name in sorted(_steps()) if step))      # (0: the prologue)
    members = named([f"b1001000#{n - 1}" for n in MEMBERS if n > 2])
    return {**common, "groups": [g for _, g in sorted(groups.items(), key=lambda kv: (not isinstance(kv[0], int), str(kv[0]).zfill(3)))],
            "members": {n: {"h": h, "name": members.get(f"b1001000#{n - 1}")} for n, h in MEMBERS.items()}, "chapters": chapters(names)}


def map_names(key, lang):
    """{a map: its name as the Maps tab says it, in a language of the hub (hub/web/gallery.js gl4MapName); "of.<the letters of a place>": the place's alone}."""
    from . import library
    L, texts = listing(key, lang) or {"groups": []}, library.ui_texts(lang)
    say = lambda k, **v: functools.reduce(lambda t, x: t.replace("{%s}" % x[0], str(x[1])), v.items(), texts.get(k, "")).strip()      # noqa: E731
    place = lambda g: g["place"] or say("gl.map4." + g["kind"], x=g["x"])                          # noqa: E731

    def name(m):
        if "text" in m:                                      # (DQ V, VI: the game names each map)
            at, part = m["place"], m["text"]
        else:
            at = (m.get("place") or say("gl.map4." + m["kind"], x=m["x"])) + (f" ({say('gl.map4.stage', n=m['stage'])})" if m.get("stage") is not None else "")
            what = say("gl.map4.home", name=m["home"]) if m.get("home") else ", ".join(say("gl.svc." + k) for k in m["sold"]) if m.get("sold") else say("gl.map4." + m["part"], n=m.get("n") or "") if m.get("part") else ""
            floor = m.get("level") == "floor"
            level = m.get("level") and say("gl.map4." + ("ground" if floor and m["ln"] == 1 else m["level"]), n=m["ln"] - 1 + int(texts["gl.map4.first"]) if floor else m["ln"] or "")
            part = ", ".join(filter(None, [m.get("castle") and say("gl.map4.palace"), what, level]))
            part = part[:1].upper() + part[1:]
        return (say("gl.map4.of", place=at, part=part) if part else at) + (f" ({m['var']})" if m.get("var") else "")
    worlds = L.get("names") or [say("gl.map4.world"), say("gl.map4.world"), say("gl.map4.nadiria")]
    return {**{m["id"]: name(m["label"]) for g in L["groups"] for m in g["maps"]}, **dict(zip(WORLDS[key], worlds)), **{"of." + place_code(key, g["maps"][0]["id"]): place(g) for g in L["groups"]}}


def _story(key, groups, steps):
    """Each place's "story": {a chapter: the first of the story's steps there}; one it does not go to: just after the nearest place of its world."""
    of = {place_code(key, m["id"]): g for g in groups for m in g["maps"]}
    for g in groups:
        g["story"] = {}
    for step, chapter, name in steps:
        if place_code(key, name) in of:
            of[place_code(key, name)]["story"].setdefault(chapter, step)
    on, spots = outside(key), {(n, p["id"]): (p["x"], p["y"]) for n in range(len(WORLDS[key])) for p in symbols(key, n)}
    at = lambda g: next(((on[m["id"]][0], *spots[tuple(on[m["id"]])]) for m in g["maps"] if m["id"] in on and tuple(on[m["id"]]) in spots), None)      # noqa: E731
    known = [(at(g), g["story"]) for g in groups if g["story"] and at(g)]
    for g in groups:
        here = None if g["story"] else at(g)
        near = min(((x - here[1]) ** 2 + (y - here[2]) ** 2, i) for i, ((n, x, y), _) in enumerate(known) if n == here[0]) if here and any(p[0] == here[0] for p, _ in known) else None
        if near:
            g["story"] = {chapter: step + 0.5 for chapter, step in known[near[1]][1].items()}


# --- the story: what each chapter holds (assets/param/param_player_event1-4.dat: the game's own steps, rows of 156 bytes: + 0 its
# number (ffff: another member of its party), + 0x93 its map, + 0x9b its chapter; param_player_flag.dat: rows of 16 bytes, the
# switches a step leaves on (3), those on at that step only (2)) ---
def _steps():
    for n in range(1, 5):
        d = _asset(DQ4, f"param/param_player_event{n}.dat")
        for at in range(4, len(d) - 155, 156):
            step, r = struct.unpack_from("<H", d, at)[0], d[at:at + 156]
            if step != 0xFFFF and 1 <= r[0x9B] <= 6:
                yield step, r[0x9B], r[0x93:0x9B].split(b"\0")[0].decode("latin1").lower()


def chapters(names):
    """{a chapter (6: after the end): {maps: the first two letters of those it goes to (none: every one), start: the map it starts on, choice: its
    characters, steps: [[a step of the game, what was just done: a step of the hub's journal (hub/bonus.py), or none: its start]]}}."""
    d, on, at = _asset(DQ4, "param/param_player_flag.dat"), set(), []
    for i in range((len(d) - 4) // 16):
        r = struct.unpack_from("<5H", d, 4 + 16 * i)
        on = on | set(r[:3]) - {0xFFFF}
        at.append(on | set(r[3:]) - {0xFFFF})
    out, codes = {}, {}
    for step, n, name in sorted(_steps()):
        if step == 0:                                        # (the prologue)
            continue
        c = out.setdefault(n, {"start": name if name in names else names[0], "choice": list(CHOICE[n]), "steps": [[step, None]], "last": step})
        c["last"] = step
        codes.setdefault(n, set()).add(name[:2])
    journal_steps(DQ4, at, out)
    later = codes[6] - set().union(*(v for k, v in codes.items() if k < 6))
    for n, c in out.items():
        c["maps"] = sorted(codes[n]) if n < 5 else sorted({x[:2] for x in names} - later) if n == 5 else None
        if n >= 5 and "hcout" in names:
            c["start"] = "hcout"
    return out


def journal_steps(key, at, chapters):
    """Adds to each chapter's steps ([its first one], up to its "last", taken out) those of the hub's journal, each at the first of the game's
    steps whose switches (`at`: a set a step) hold its own."""
    from . import bonus
    first = {n: c["steps"][0][0] for n, c in chapters.items()}
    switch = lambda done: done[1] if done[0] == "switches" else next(filter(None, map(switch, done[1:])), None) if done[0] == "any" else None      # noqa: E731
    for name, done, _ in bonus.JOURNALS.get(key, ()):
        n = switch(done)
        step = next((i for i, flags in enumerate(at) if n in flags), None) if n is not None else None
        c = next((c for k, c in chapters.items() if step is not None and first[k] <= step <= c["last"]), None)
        if c is None or step < c["steps"][-1][0] or step == c["steps"][0][0]:
            continue
        if step == c["steps"][-1][0]:                        # (two things done at once: the last one)
            c["steps"].pop()
        c["steps"].append([step, name])
    for c in chapters.values():
        del c["last"]


# --- a map as the game has it at a moment of the story: asked to the game's own engine, the port's (its core/map_state.py), a
# process of its own kept ready ---
ENGINE_WAIT = 180                                             # (seconds: its start can be long)
EXTRA_EXITS, LINK_WORLDS, LINK_NONE = 400, (2, 9), 4            # cmn::ExtraMapLink (9: from a world of DQ VI to another)


class _Engine:
    def __init__(self, key, n=0):                            # (n: one of several at work at once: gallery.record)
        self.key, self.n, self.lock, self.proc = key, n, threading.Lock(), None

    def ask(self, question):
        with self.lock:
            for _ in range(2):                               # (one that stopped: another one)
                if self.proc is None or self.proc.poll() is not None:
                    self.proc = self.start()
                if self.proc is None:
                    return None
                late = threading.Timer(ENGINE_WAIT, self.proc.kill)
                late.start()
                try:
                    self.proc.stdin.write(json.dumps(question) + "\n")
                    self.proc.stdin.flush()
                    answer = json.loads(self.proc.stdout.readline())
                    return None if "error" in answer else answer
                except (OSError, ValueError):
                    self.proc.kill()
                    self.proc = None
                finally:
                    late.cancel()
        return None

    def warm(self):
        """Started ahead of the first question."""
        with self.lock:
            if self.proc is None or self.proc.poll() is not None:
                self.proc = self.start()

    def stop(self):
        with self.lock:
            if self.proc is not None:
                self.proc.kill()
                self.proc.wait()
                self.proc = None

    def start(self):
        apk, name, more = _apk(self.key).parent, self.key.replace("/", "-"), f"-{self.n}" if self.n else ""
        if not importlib.util.find_spec("unicorn") or not (apk / "split_config.arm64_v8a.apk").is_file():
            return None
        folder = sources.DATA / "cache" / "gallery" / name / f"engine{more}"
        folder.mkdir(parents=True, exist_ok=True)
        (sources.DATA / "logs").mkdir(parents=True, exist_ok=True)
        with open(sources.DATA / "logs" / f"{name}-maps{more}.log", "w", encoding="utf-8") as notes:
            return subprocess.Popen([sys.executable, "-u", "-m", "ports.dq456.core.map_state", str(apk), str(folder), self.key[7:]], cwd=sources.ROOT, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=notes,
                                    text=True, encoding="utf-8", creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0) | (getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0) if self.n else 0))


ENGINES = {key: _Engine(key) for key in WORLDS}
OWN = threading.local()                                       # (engine: the one of this thread: gallery.record)


def engine(key):
    return getattr(OWN, "engine", None) or ENGINES[key]


def state(key, map, adventure=None, at=None, step=None, time=None):
    """A map as a log's adventure has it, or (Libre) as the game has it at a step of its story and a time of day: {music, tint, top,
    bottom, me, people: [{h, x, y, z, a, s: its size, o: its opacity, lying, shadow}], objects, event (the port's core/map_state.py),
    exits: {an exit, or a place of a world: where it leads, none: nowhere}, places: [those of a world shown], line: the sheets of its party, party: who travels then: DQ IV's members' numbers, DQ V's and VI's [[a member, its sheet]], glints: where something shines on the ground, shows: the battles' models it shows}; none without
    the engine."""
    logs = [(progress._dq456_id(mode, n), f, log(key, str(f), f.stat().st_mtime)) for mode, n, f in progress._dq456_logs(key[7:])]
    logs = [x for x in logs if x[2] and (adventure is None or x[0] == adventure)]
    if map not in world_ids(key) and not (map in links(key) and _there(key, f"map/{map}.stg")):
        return None
    logs.sort(key=lambda x: (-x[2]["chapter"], -x[1].stat().st_mtime))      # (Libre: the furthest one, any would do)
    world = world_ids(key).index(map) if map in world_ids(key) else -1
    if world >= 0 and at is None:
        at = next(0x7000 | p["id"] for p in symbols(key, world) if p["map"])
    for _, f, have in logs:
        go = step is not None or have["map"] != map
        a = ENGINES[key].ask({"log": str(f), "map": map, "at": at, "go": go, "step": step, "time": time})
        if a and (a["part"] == 14 if world >= 0 else a["map"] == map):
            break
    else:
        return None
    exits = {}
    for where, kind, to, here, there in a["links"]:          # (a map's: asked for the exits from EXTRA_EXITS on only, unless it takes one away)
        if world >= 0 or here == map and (kind == LINK_NONE or where & 0xFFF >= EXTRA_EXITS):
            exits[where] = None if kind == LINK_NONE else [to | 0x7000, "world"] if kind in LINK_WORLDS else [to, there] if there else None
    if _own(key):                                            # (a monster that joined: its kind)
        a["party"] = [[allies.member(key, n), h] for n, h in a["party"] or []]
    return {**moment(a), "exits": exits}


def moment(a):
    """What a map holds (core/map_state.py state), for the page."""
    people = [dict(zip(("h", "x", "y", "z", "a", "s", "o", "lying", "shadow"), p), h=p[0] & 0xFFF) for p in a["people"]]
    return {**{k: a[k] for k in ("music", "tint", "top", "bottom", "me", "objects", "event", "places", "chapter", "line", "party", "shows", "glints", "solids", "holes")}, "people": people}


# --- an adventure log: where its party is, who it is, what it did ---
@functools.lru_cache(maxsize=48)
def log(key, path, mtime):
    """What an adventure log says (the port's data<n>.dat): {map (or world<n>), x, y, z (a world: x, y in pixels), a:
    its way (a turn: 1; 0 south, a quarter east; the log's own on a world: 0 to 7, from north by east), chapter, night, wagon, party: [{n: a member, h: its sheet, dead}], switches,
    taken: [numbers], veil: [[16 numbers] a world the game veils], hero: its name}; none when it cannot be read."""
    from ports.dq456.persistence import logfile_format
    try:
        with open(path, "rb") as f:
            d = logfile_format.decrypt(f.read())
        if _own(key):
            return _own(key).log(key, d)
        if struct.unpack_from("<I", d)[0] in (logfile_format.NEW, logfile_format.DELETED):      # (an empty bank)
            return None
        u32 = lambda at, n: struct.unpack_from("<%dI" % n, d, LOG + at)        # noqa: E731
        text = lambda at, n: d[at:at + n].split(b"\0")[0].decode("utf-8", "replace")     # noqa: E731
        hp = {n: struct.unpack_from("<H", d, LOG_PLAYERS + LOG_PLAYER * k + LOG_HP)[0] for k, n in enumerate(d[LOG + 0x23C:LOG + 0x24A]) if n}
        name = text(LOG, 16)
        x, y, z = (v / 4096 for v in struct.unpack_from("<3i", d, LOG + 0x24))
        line = [n for n in u32(0xC4, LINE) + u32(0xD4, 2) if n in MEMBERS]
        bits = d[LOG + 0xDC:LOG + 0xDC + LOG_SWITCHES]
        taken = d[LOG + 0x1BC:LOG + 0x1BC + LOG_TAKEN]
        outside, way = name == "field", struct.unpack_from("<H", d, LOG + 0x22)[0]
        return {"map": world_ids(DQ4)[d[LOG + 0x4B0] % 3] if outside else name, "x": x, "y": y, "z": z if outside else -z,
                "a": (4 - way) % 8 / 8 if outside else way / 65536, "chapter": d[LOG + 0x20], "night": d[LOG + 0x256] in NIGHT, "wagon": bool(d[LOG + 0x21]),
                "party": [{"n": n, "h": SHEET_COFFIN if hp.get(n) == 0 else MEMBERS[n], "dead": hp.get(n) == 0} for n in dict.fromkeys(line)],
                "switches": [8 * i + k for i, b in enumerate(bits) for k in range(8) if b & 0x80 >> k],
                "taken": [8 * i + k for i, b in enumerate(taken) for k in range(8) if b >> k & 1],
                "veil": [list(struct.unpack_from("<16H", d, LOG + 0x19C))], "hero": text(LOG + 0x487, 32)}
    except (OSError, ValueError, struct.error, IndexError):
        return None


def explored(key, record, state):
    """What an adventure explored: {maps: the port's notes (its rules' file), none: kept before them, opened: {a map: [its objects
    opened, an empty container too]}, worlds: [the tiles of each world it saw, a bit each, base64, with the game's own veil], won: its
    last boss defeated}."""
    import base64
    import zlib
    import numpy as np
    from . import bonus
    record = record if isinstance(record, dict) else {}
    noted = record.get("worlds") if isinstance(record.get("worlds"), dict) else {}
    worlds = []
    for n, side in enumerate(WORLD_SIZES[key.split("/")[1]]):
        size = side * side
        try:
            raw = zlib.decompress(base64.b64decode(noted.get(str(n)) or ""))
        except (ValueError, TypeError, zlib.error):
            raw = b""
        seen = np.unpackbits(np.frombuffer(raw[:size // 8].ljust(size // 8, b"\0"), np.uint8)).reshape(side, side)
        if state and n < len(state["veil"]):                 # (the veil: 16 x 16 squares of 16 tiles)
            veil = np.array([[row >> x & 1 for x in range(16)] for row in state["veil"][n]], np.uint8)
            seen = seen | np.repeat(np.repeat(1 - veil, 16, 0), 16, 1)
        worlds.append(base64.b64encode(np.packbits(seen).tobytes()).decode())
    maps, opened = record.get("maps"), record.get("opened")
    return {"maps": [m for m in maps if isinstance(m, str)] if isinstance(maps, list) else None, "opened": opened if isinstance(opened, dict) else {}, "worlds": worlds,
            "won": bool(set(bonus.achievements(key).FINAL) & {n for n in (record.get("facts") or {}).get("beaten", ()) if isinstance(n, int)})}


def solid(key, n):
    """A character of a town that is a 3D model (DQ V's rocks to push, Estark...: the port's world/fbx.py), facing south, as the game shows it there: its first animation over and over, else at rest.
    4 bytes (the header's length), the header {frames (30 a second), points: how many, parts: [{w, h, at: its picture, first, count: its triangles' corners}], corners: where their points' numbers
    are (2 bytes each), uv, poses: x, y, z and the colour (4 bytes) of each point, a frame after another}, all of it."""
    import numpy as np
    from ports.dq456.core.map_state import SOLID
    from ports.dq456.world import fbx
    from ports.dq456.world.data import Data
    m = fbx.FbxModel(Data(str(gallery4._dq456_files(key)[0]), gallery4._dq4_cache_folders(key)[0]).fbx_model(SOLID + n))
    clip = next((c for c, x in m.clips.items() if x["wrap"] == fbx.LOOP), None)
    frames, stand = round(m.clips[clip]["dur"] * fbx.ENGINE_FPS) if clip else 1, fbx.object_matrix((0, 0, 0), (0, 180, 0), (1, 1, 1))
    used = [np.unique(tri, return_inverse=True) for _, tri in m.groups]
    poses, blob, parts, corners, before = [], [], [], [], 0
    for f in range(frames):
        at = [(clip, f / fbx.ENGINE_FPS, 1.0)] if clip else []
        points, turned = m.posed(stand, at)
        for g, ((which, _), (colour, _)) in enumerate(zip(used, m.materials(at))):
            v = np.zeros(len(which), [("p", "<f4", 3), ("c", "u1", 4)])
            v["p"], v["c"] = points[which], np.round(m.colors(g, which, colour, turned) * 255)
            poses.append(v.tobytes())
    here = lambda: sum(map(len, blob))          # noqa: E731
    for (tex, _), (which, index) in zip(m.groups, used):
        parts.append({"w": tex.shape[1], "h": tex.shape[0], "at": here(), "first": sum(map(len, corners)), "count": index.size})
        blob.append(np.ascontiguousarray(tex).tobytes()); corners.append(index.ravel() + before); before += len(which)
    head = {"frames": frames, "points": before, "parts": parts}
    for name, data in (("poses", b"".join(poses)), ("uv", np.concatenate([m.uv[w] for w, _ in used]).astype("<f4").tobytes()), ("corners", np.concatenate(corners).astype("<u2").tobytes())):
        head[name] = here(); blob.append(data)
    head = json.dumps(head).encode(); head += b" " * (-len(head) % 4)
    return struct.pack("<I", len(head)) + head + b"".join(blob)


def file(key, name):
    """(bytes, type) of a file of the Maps tab: stage.<map>.json, map.<map>.bin, world.<n>.json, solid.<n>.bin, take.<a kind of container>.png (its icon)."""
    kind, what = name.split(".")[:2]
    if kind == "take":
        data = container(key, what, icon=True)
        if data is None:
            raise LookupError(name)
        return data, "image/png"
    if kind in ("map", "solid"):
        return geometry(key, what) if kind == "map" else solid(key, int(what)), "application/octet-stream"
    return json.dumps(stage(key, what) if kind == "stage" else world(key, int(what))).encode(), "application/json"
