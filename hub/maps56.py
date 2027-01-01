"""What DQ V's and DQ VI's maps keep elsewhere than DQ IV's (hub/maps4.py): their links, their floors' music, their furniture, their shops' prices,
their names, from the player's own files (hub/gallery56.py reads the tables)."""

import functools
import re
import struct
import unicodedata

from . import gallery56, maps4

STORAGE = {"mobile/dq5": 999, "mobile/dq6": 9999}             # (the number of the world in the links)
# what a character offers (its command's first number: MaterielMenu_WINDOW_MANAGER::openMaterielWindow, one less), where its goods are in its town's rows
# (ShopList::getDataIndex: 64 rows a town, a price and an item; the inn's first row: the price of a night, a person)
SERVICES = {1: ("inn", 0), 2: ("save", None), 3: ("arms", 2), 4: ("armour", 8), 5: ("tools", 14), 6: ("general", 20), 7: ("prizes", 26), 8: ("inn", 32), 9: ("save", None),
            10: ("arms", 34), 11: ("armour", 40), 14: ("prizes", 58), 15: ("medals", None), 16: ("bank", None), 17: ("coins", None)}
OWN_SERVICES = {"mobile/dq5": {12: ("general", 52), 13: ("tools", 46), 22: ("keeper", None), 23: ("party", None), 24: ("tombola", None), 25: ("museum", None), 26: ("museum", None)},
                "mobile/dq6": {12: ("tools", 46), 13: ("general", 52), 19: ("party", None), 20: ("naming", None), 21: ("jobhelp", None), 22: ("smith", None), 23: ("abbey", None), 24: ("mastery", None)}}
SLOTS = 6
COIN = 20                                                     # (a casino's coin: MaterielMenu_COINSALEROOM_ROOT::menuSetup)
SECTIONS = {"mobile/dq5": (("shop_index_1", "shop_data_1"), ("shop_Index_2", "shop_data_2"), ("shop_index_3", "shop_data_3")), "mobile/dq6": (("shop_index", "shop_data"),)}


def furniture(data):
    """{uid: its row} of the doors and containers (hub/maps4.py furniture; monster: its fight's row): rows of 20 bytes, counted in the first."""
    at = struct.unpack_from("<I", data, 4)[0]
    if not at or at + 20 > len(data):
        return {}
    out = {}
    for i in range(data[at + 0x12]):
        _, uid, item, gold, fight, _, flag, kind = struct.unpack_from("<I6HB", data, at + 20 * i)
        if uid:
            out[uid] = {"item": item, "gold": gold, "monster": fight, "flag": flag, "kind": kind}
    return out


def furniture_sounds(key):
    return {i: se for i, r in enumerate(gallery56.rows(key, "furniture_param")) for se in struct.unpack_from("<H", r, 0x14) if se}


def links(key):
    """{a map: {an exit: (where it arrives, its map)}} (assets/map/map_link.bin: its maps by their numbers; the exits as DQ IV's: maps4.exit_id)."""
    d, at, p = maps4._asset(key, "map/map_link.bin"), {}, 0
    while p + 8 <= len(d) and d[p:p + 4].strip(b"\0"):
        at[d[p:p + 4].decode()] = p
        p += 8 + struct.unpack_from("<I", d, p + 4)[0]
    names = {**gallery56.floors(key), STORAGE[key]: "world"}
    base, table, out = at["DATA"] + 8, at["INDX"] + 8, {}
    for i in range(struct.unpack_from("<H", d, table)[0]):
        where, n, off = struct.unpack_from("<3H", d, table + 2 + 6 * i)
        rows = [struct.unpack_from("<3I", d, base + off + 12 * k) for k in range(n)]
        if where in names:
            out[names[where]] = {maps4.exit_id(a): (maps4.exit_id(b), names[c]) for a, b, c in rows if c in names}
    return out


def floors(key):
    """{a map: {music: [by day, by night], wagon}} (floor_param: DQ VI's has one music)."""
    five = key == "mobile/dq5"
    return {gallery56._text(r[4:]): {"music": [p[0], p[1 if five else 0]], "wagon": False}
            for r, p in zip(gallery56.rows(key, "floor_list"), gallery56.rows(key, "floor_param")) if r[4]}


@functools.lru_cache(maxsize=3)
def _areas(key):
    """{a map: its town's number}, [{a town's number: its first row}] a section of the shops."""
    towns = {gallery56._text(r[4:]): struct.unpack_from("<H", r, 2)[0] for r in gallery56.rows(key, "floor_list") if r[4]}
    return towns, [{struct.unpack_from("<H", r)[0]: 64 * i for i, r in enumerate(gallery56.rows(key, index))} for index, _ in SECTIONS[key]]


def medals(key):
    """[[an item, how many mini medals it takes]]."""
    return [[n, c] for r in gallery56.rows(key, "medal_prize")[1:] for n, c in struct.iter_unpack("<HB", r[:3])]


def service(key, name, chapter, kind):
    """What a character of a map offers (hub/maps4.py service)."""
    what, first = SERVICES.get(kind) or OWN_SERVICES[key].get(kind) or (None, None)
    if what is None:
        return None
    if what == "coins":
        return {"kind": what, "price": COIN}
    if what == "medals":
        return {"kind": what, "items": medals(key)}
    if what == "smith":
        return {"kind": what, "items": [[n, x["forge"]] for n, x in gallery56.forged(key).items() if "of" in x]}
    if first is None:
        return {"kind": what}
    towns, sections = _areas(key)
    section = min(max(chapter, 1), len(sections)) - 1
    at = sections[section].get(towns.get(name))
    if at is None:
        return None
    rows = [struct.unpack_from("<IH", r) for r in gallery56.rows(key, SECTIONS[key][section][1])[at + first:at + first + (1 if what == "inn" else SLOTS)]]
    if what == "inn":
        return {"kind": what, "price": rows[0][0]}
    items = [[n, price] for price, n in rows if n]
    return {"kind": what, "items": items} if items else None


# a world's tiles (FieldData::setupBlock): its first tile of each kind (0, 8, 0x18), and how far its coasts are walked on (FieldData::isEnable: from, to; DQ VI: reached)
TILE_BASE = {"mobile/dq5": ((0, 373, 877), (973, 1149, 1461), (1557, 1733, 2045), (2141, 2330, 2762)), "mobile/dq6": ((0, 441, 617), (0, 420, 572), (0, 242, 0), (0, 221, 309))}
COASTS = ((3, 25), (0, 35), (0, 35), (0, 36))
NOT_WALKED = (6, 8, 9, 11, 12, 13)                            # (the ground of a tile: mountains, the sea...)


def _tiles(key, n, c):
    """(The tile of each cell of a world's file, turned: the high four bits: CWorldMap::getUV; each cell's row, each row's ground, kind and number)."""
    import numpy as np
    w, h, bw, bh = c["WSYN"][:4]
    w, h = w * bw, h * bh
    rows = np.frombuffer(c["WTEX"][:len(c["WTEX"]) // 6 * 6], np.uint8).reshape(-1, 6)
    cells = np.minimum((np.frombuffer(c["WMAP"], "<u2")[:w * h].astype(int) - 1) & 0x3FF, len(rows) - 1)
    attr, kind = rows[:, 0], rows[:, 1]
    s2, s4 = rows[:, 2:4].copy().view("<i2").ravel().astype(int), rows[:, 4:6].copy().view("<i2").ravel().astype(int)
    b0, b8, b24 = TILE_BASE[key][n]
    tile = np.where(kind == 0, s4 + b0, np.where(kind == 8, s2 + b8, np.where(kind == 0x18, s2 + b24, s2)))
    turns = np.frombuffer(c["WUVT"][:128], np.uint8).reshape(16, 8)[:, 0]
    half = np.frombuffer(c["WUVT"][128:128 + w * h // 2], np.uint8)
    turn = turns[np.stack([half >> 4, half & 15], 1).ravel()].astype(int)
    return w, h, (tile[cells] | turn << 12).astype("<u2"), cells, attr, kind, s2


def field(key, n, name=None):
    """A world (hub/maps4.py field; name: DQ VI's upper one as the story changed it)."""
    import numpy as np
    w, h, tiles, cells, attr, kind, s2 = _tiles(key, n, maps4._field(key, n, name))
    if key == "mobile/dq6":
        walked = reached(n, "bbl" if n == 2 else "wlk", name).ravel()      # (the bottom of the sea: in the ship's bubble)
        sailed = reached(n, "shp", name).ravel() & ~walked if n < 2 else np.zeros(w * h, bool)
        flown = reached(n, "jyu", name).ravel() if n < 2 else np.zeros(w * h, bool)      # (the carpet, the bed)
    else:
        shore, (first, last) = np.where(kind == 0, np.arange(len(kind)), s2), COASTS[n]
        walked = np.where(np.isin(attr, NOT_WALKED), False, np.where(attr == 7, (shore >= first) & (shore < last), True))[cells]
        sailed = np.isin(attr, (7, 8))[cells] & ~walked
        flown = ~np.isin(attr, (7, 8, 9))[cells]               # (the carpet: FieldStage::isCarpetColl)
    bits = walked * 1 + sailed * 2 + (attr == 8)[cells] * 4 + (attr == 7)[cells] * 8 + flown * 16
    return {"w": w, "h": h, "tiles": tiles, "kinds": bits.astype(np.uint8)}


def under(key, n):
    """What shows through a world of DQ VI where its tiles are empty: {under: {w, h, tiles: again and again}}; the upper one: the lower world from far above, slid as the sight moves
    (FieldUnderWorld: holes: the middle of each), and "changes": what the story gives back, one hole after another (FieldData::setupBlock, StageInfo::setFieldChange: 1 to 4): [cells, their tiles, their
    kinds], from the world as it is at first. The bottom of the sea: the light that moves over it (over); the one between: its clouds (FieldData::setMeshInfo 0x201)."""
    import numpy as np
    if n == 1:
        return {}
    if n == 3:
        return {"under": {"w": 4, "h": 4, "tiles": (TILE_BASE[key][n][2] + np.arange(16)).astype("<u2")}}
    w, h, tiles, *_ = _tiles(key, n, maps4._field(key, n, "fields2" if n else "under0"))
    out = {"under": {"w": w, "h": h, "tiles": tiles, **({"over": True} if n else {})}}
    if not n:
        first = field(key, n)
        out["under"]["holes"] = [list(struct.unpack_from("<2H", r)) for r in gallery56.rows(key, "field_ana_data")]
        out["changes"] = []
        for v in "abcd":
            f = field(key, n, "fieldu_" + v)
            at = np.nonzero((f["tiles"] != first["tiles"]) | (f["kinds"] != first["kinds"]))[0]
            out["changes"].append([at.tolist(), f["tiles"][at].tolist(), f["kinds"][at].tolist()])
    return out


@functools.lru_cache(maxsize=24)
def reached(n, how, name=None):
    """Where one goes in a world of DQ VI on foot (wlk), by ship (shp)...: a bit a tile (assets/field/coll: two sizes, 4 bytes each, less
    one, then its bits)."""
    import numpy as np
    d = maps4._asset("mobile/dq6", f"field/coll/{how}_{name or maps4.WORLDS['mobile/dq6'][n]}.bin")
    bits = np.unpackbits(np.frombuffer(d[8:], np.uint8))
    side = 256 if len(bits) == 256 * 256 else 192
    return bits[:side * side].reshape(side, side).astype(bool)


# --- their names ---
WORLD_NAMES = {"mobile/dq5": ("gl.map4.world", "gl.map4.winter", "gl.map4.spring", "gl.map4.nadiria"), "mobile/dq6": tuple(f"gl.map6.world{n}" for n in range(4))}
FAIRIES = "mc"                                                # (DQ V: the place whose name is the fairies' world's)
HOME = "%a000090"                                             # (the hero's name, in the name of his house)


def labels(key, lang):
    """{a map: {place, text: its part of the place, none for the place itself, part: "out" where it is outdoors, var: its letter among those of the same
    name}}: its name in the game (a message a map, by its number), cut at its colon; a language that writes none there: the name whole."""
    from . import library, sound_contexts
    home = library.ui_texts(lang)["gl.map6.home"]
    of = {name: gallery56.message(key, 1007000 + n) for n, name in gallery56.floors(key).items() if not name.startswith(("ev", "za"))}
    said, out = sound_contexts.game_texts(key, lang, list(of.values())), {}
    for name, k in of.items():
        whole = home if HOME in said.get(k, "") else sound_contexts.name(said.get(k, "").replace(";", " "))
        if whole:
            place, _, text = (x.strip() for x in re.sub(r"\s*[::\u3000]\s*", ":", whole, count=1).partition(":"))
            out[name] = {"place": place, "text": text or None, "part": "out" if "out" in name else None, "var": ""}
    same = {}
    for name in sorted(out):
        same.setdefault((maps4.place_code(key, name), out[name]["place"], out[name]["text"]), []).append(name)
    for names in same.values():
        for i, name in enumerate(names if len(names) > 1 else ()):
            out[name]["var"] = chr(65 + i) if len(names) < 27 else str(i + 1)
    return out


def groups(key, lang, names):
    """The places of these maps (those the game names), in the alphabet's order: [{place: its name in the game (that of its map outdoors, else of most of its maps; its world's added where
    another place has the same), maps: [{id, label}]}], and the worlds' names."""
    from . import library
    texts, named, of = library.ui_texts(lang), labels(key, lang), {}
    for name in names:
        if name in named:
            of.setdefault(maps4.place_code(key, name), []).append({"id": name, "label": named[name]})
    title = {}
    for code, maps in of.items():
        maps.sort(key=maps4.outside_first)
        called = [m["label"]["place"] for m in maps]
        title[code] = called[0] if maps[0]["label"]["part"] else max(called, key=called.count)
    worlds = [texts[k].replace("{place}", title.get(FAIRIES, "")) for k in WORLD_NAMES[key]]
    twice = [t for t in title.values() if sum(t == x for x in title.values()) > 1]
    if key == "mobile/dq6":
        title = {code: f"{t} ({worlds['udsm'.index(code[3])]})" if t in twice else t for code, t in title.items()}
    plain = lambda t: unicodedata.normalize("NFD", t).encode("ascii", "ignore").decode().lower() or t      # noqa: E731
    return [{"place": title[code], "maps": of[code]} for code in sorted(of, key=lambda c: (plain(title[c]), c))], worlds


# the story's steps (the table "event_list"): where a row says its step, the map it is at, its chapter (Status::setEventParty: DQ V's childhood, youth, the rest; 5: the end)
STEPS = {"mobile/dq5": (0, 0x10, 152), "mobile/dq6": (4, 0x16, 0xA2)}
# the switches of each step (the table "event_flag", a row a step; Status::setEventFlag): how many it leaves on, then with those on at that step only
SWITCHES = {"mobile/dq5": (12, 18), "mobile/dq6": (16, 22)}


def steps(key):
    """(a step, its chapter, its map or "") of the story, in its order."""
    at, name, chapter = STEPS[key]
    for r in sorted(gallery56.rows(key, "event_list"), key=lambda r: struct.unpack_from("<H", r, at)[0]):
        step, n = struct.unpack_from("<H", r, at)[0], r[chapter] & 15
        if step and r[name] and 0 < n < 5:
            yield step, n, next((m.decode("ascii").lower() for m in re.findall(rb"[A-Z][A-Z0-9_]{2,}", r[r.find(b"\0", name):])), "")


def chapters(key, names):
    """{a chapter: {start: the first of these maps its story goes to, steps: [[a step, what was just done: a step of the hub's journal, or none: its first one, its
    last one]], maps: none (every one), choice: []}} (hub/maps4.py chapters)."""
    out, on, at, (kept, every) = {}, set(), [], SWITCHES[key]
    for step, n, where in steps(key):
        c = out.setdefault(n, {"start": None, "steps": [[step, None]], "maps": None, "choice": []})
        c["start"], c["last"] = c["start"] or (where if where in names else None), step
    for r in gallery56.rows(key, "event_flag"):
        numbers = struct.unpack_from(f"<{every}H", r)
        on = on | set(numbers[:kept]) - {0}
        at.append(on | set(numbers[kept:]) - {0})
    ends = {n: c["last"] for n, c in out.items()}
    maps4.journal_steps(key, at, out)
    for n, c in out.items():
        if ends[n] > c["steps"][-1][0]:
            c["steps"].append([ends[n], None])
    return out


# --- an adventure log (its blocks: profile::Profile::setup): where its party is (collect_PROFILE_LOCATION: its way, its place, its map, its world), what it did
# (collect_PROFILE_PARTY: + 4 the switches, + 0x84 the containers taken, a bit each from the high one, + 0x108 its chapter, the time of day, the worlds' veils) ---
LOG = {"mobile/dq5": {"way": 0x1E14, "at": 0x1E18, "map": 0x1E64, "world": 0x1E84, "party": 0x1F10, "time": 0x122, "veil": (0x134,), "first": 0},
       "mobile/dq6": {"way": 0x2114, "at": 0x2118, "map": 0x20F4, "world": 0x20DD, "outside": 0x20DC, "party": 0x222C, "time": None, "veil": (0x110, 0x130), "first": 1}}
# DQ VI's vocations (status::HaveJob, in the PlayerData of each of its 17 members: from its name, what it is now, the rank of each, the battles won in each); just before the name, whose it is
JOBS = {"members": (0x468, 0xF4, 17), "now": 0x80, "ranks": 0x84, "won": 0x98, "all": 19}


def log(key, d):
    """What an adventure log says, its plain text (hub/maps4.py log); its party: the engine's answer alone."""
    from . import progress
    from ports.dq456.persistence import logfile_format
    L, game = LOG[key], key[7:]
    if struct.unpack_from("<I", d, logfile_format.FORMATS[game].header)[0] != logfile_format.MAGIC1:
        return None
    text = lambda at, n: d[at:at + n].split(b"\0")[0].decode("utf-8", "replace")      # noqa: E731
    bits = lambda at: [8 * i + k for i, b in enumerate(d[at:at + 128]) for k in range(8) if b & 0x80 >> k]      # noqa: E731
    name, (x, y, z), way, party = text(L["map"], 16), (v / 4096 for v in struct.unpack_from("<3i", d, L["at"])), struct.unpack_from("<H", d, L["way"])[0], L["party"]
    outside = d[L["outside"]] == 1 if "outside" in L else name == "field"      # (DQ VI: on a world, the last map's name stays)
    return {"map": maps4.world_ids(key)[d[L["world"]] % 4] if outside else name, "x": x, "y": y, "z": z if outside else -z, "a": (4 - way) % 8 / 8 if outside else way / 65536,
            "chapter": d[party + 0x108] - L["first"], "night": bool(L["time"]) and d[party + L["time"]] in maps4.NIGHT, "wagon": False, "party": [], "switches": bits(party + 4),
            "taken": bits(party + 0x84), "veil": [list(struct.unpack_from("<16H", d, party + at)) for at in L["veil"]],
            "hero": text(progress.DQ456_HERO[game], 32).strip(), **({"jobs": jobs(d)} if key == "mobile/dq6" else {})}


def jobs(d):
    """{a member's number: [the vocation it has (0: none), [[the rank it reached in one, the battles won in it], from the first vocation on]]} of a log of DQ VI."""
    first, size, many = JOBS["members"]
    return {d[at - 1]: [struct.unpack_from("<I", d, at + JOBS["now"])[0], [list(x) for x in zip(d[at + JOBS["ranks"] + 1:at + JOBS["ranks"] + JOBS["all"]], struct.unpack_from(f"<{JOBS['all'] - 1}H", d, at + JOBS["won"] + 2))]]
            for at in range(first, first + size * many, size)}
