"""What DQ V's and DQ VI's maps keep elsewhere than DQ IV's (hub/maps4.py): their links, their floors' music, their furniture, their shops' prices,
their names, from the player's own files (hub/gallery56.py reads the tables)."""

import functools
import struct

from . import gallery56, maps4

STORAGE = {"mobile/dq5": 999, "mobile/dq6": 9999}             # (the number of the world in the links)
# what a character offers (its command's first number: MaterielMenu_WINDOW_MANAGER::openMaterielWindow, one less), where its goods are in its town's rows
# (ShopList::getDataIndex: 64 rows a town, a price and an item; the inn's first row: the price of a night, a person)
SERVICES = {1: ("inn", 0), 2: ("save", None), 3: ("arms", 2), 4: ("armour", 8), 5: ("tools", 14), 6: ("general", 20), 7: ("prizes", 26), 8: ("inn", 32), 9: ("save", None),
            10: ("arms", 34), 11: ("armour", 40), 14: ("prizes", 58), 15: ("medals", None), 16: ("bank", None), 17: ("coins", None)}
OWN_SERVICES = {"mobile/dq5": {12: ("general", 52), 13: ("tools", 46), 22: ("keeper", None), 23: ("party", None)},
                "mobile/dq6": {12: ("tools", 46), 13: ("general", 52), 19: ("party", None), 20: ("naming", None), 22: ("smith", None), 23: ("abbey", None)}}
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


@functools.lru_cache(maxsize=8)
def reached(n, how):
    """Where one goes in a world of DQ VI on foot (wlk), by ship (shp)...: a bit a tile (assets/field/coll: two sizes, 4 bytes each, less
    one, then its bits)."""
    import numpy as np
    d = maps4._asset("mobile/dq6", f"field/coll/{how}_{maps4.WORLDS['mobile/dq6'][n]}.bin")
    bits = np.unpackbits(np.frombuffer(d[8:], np.uint8))
    side = 256 if len(bits) == 256 * 256 else 192
    return bits[:side * side].reshape(side, side).astype(bool)
