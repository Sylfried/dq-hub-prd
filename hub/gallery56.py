"""What DQ V's and DQ VI's gallery reads of its own (hub/gallery4.py, hub/maps4.py): their tables (assets/leveldata), where their
monsters are met, their items and shops, from the player's own files; a number that is not in them is named with the function of the
engine it was read in."""

import functools
import re
import struct

from translation import sources

from . import odds

V_GAMES = {"mobile/dq5": 5, "mobile/dq6": 6}
# a monster's row (table "monster"): HP, MP, attack, defence, gold, experience, agility (its format: status::HaveStatus::setupMonster), the item it may
# drop, how often (its low 4 bits, one in RATES: MonsterStatus::getDropItem)
STATS = {5: (("hp", 2, "H"), ("mp", 4, "H"), ("atk", 6, "H"), ("def", 8, "H"), ("gold", 0xA, "H"), ("exp", 0xC, "H"), ("agi", 0x1F, "B")),
         6: (("hp", 0, "H"), ("mp", 2, "H"), ("atk", 4, "H"), ("def", 6, "H"), ("gold", 8, "H"), ("exp", 0xA, "H"), ("agi", 0x1C, "H"))}
ACTIONS = {5: 0xE, 6: 0xC}                                    # (its six actions)
DROP, RATES = {5: (0x1A, 0x32), 6: (0x18, 0x33)}, (None, 1, 8, 16, 32, 64, 128, 256, 4096)
GRAPHICS5 = 0x14ACF0                                          # (libdq5core.so: GameMonsterData::getAnimationFileIndex; DQ VI's: assets/monster/link_list.dat)
JOINS5 = (256, 64, 32, 16, 4, 2, 2), (1024, 128, 64, 64, 64, 64, 32), (1024, 256, 128, 64, 64, 64, 16)
FLOOR_BATTLE = {5: (2, 3), 6: (1, 2)}                         # (floor_param: a map's battle scenery, its events' one)
FIGHTS = {5: (157, 158, 159), 6: (96, 97, 98)}                # (the commands of the scripts that start a fight: its kind, its row)
# the ground of a world's tile (FieldPlayerManager::getLandType) -> its battle scenery (StageAttribute::setBtlMapNameOnField), by the world: DQ V's human
# world, the fairies' in winter, in spring, the dark one; DQ VI's upper one, lower one, the bottom of the sea, the one between
LANDS5 = {1: "btl_pl", 2: "btl_pl", 3: "btl_sd", 4: "btl_wd", 5: "btl_mt", 7: "btl_pl", 8: "btl_se", 9: "btl_se", 10: "btl_po"}
LANDS = {5: (LANDS5, dict.fromkeys((1, 2, 3, 4, 5, 7, 10), "btl_sn"), {k: v for k, v in LANDS5.items() if v != "btl_se"},
             {1: "btl_dk1", 2: "btl_dk1", 3: "btl_dk2", 4: "btl_dk1", 5: "btl_dk1", 7: "btl_dk1", 10: "btl_dk3"}),
         6: ({**LANDS5, 7: "btl_se"},) * 2 + (dict.fromkeys((*range(1, 11),), "btl_ds01"),
              {1: "btl_dk01", 2: "btl_dk01", 3: "btl_dk02", 4: "btl_dk05", 5: "btl_dk03", 10: "btl_dk04"})}
# the places of a world whose scenery is another one (FieldSystemEncount::execute, in tiles: x, y, their ends): DQ V's island, DQ VI's snow
ISLES5, SNOW6 = ((122, 230, 132, 238), (131, 226, 165, 243)), ((24, 136, 38, 138), (21, 137, 38, 148), (20, 147, 31, 157))
# the encounters' rows of a world, a byte a block of 16 tiles, 16 blocks a row (DQ V's other worlds': the middle, 4 a row; DQ VI's between: 12): on land, at sea
TILES5 = ({"land": (0x14BB54, 0x14B71C, 0x14B820), "sea": (0x14B924, 0x14BA28)}, {"land": (0x14BB40,)}, {"land": (0x14BB40,)}, {"land": (0x14BB2C,)})
TILES6 = ({"land": "up", "sea": "upsea"}, {"land": "down", "sea": "downsea"}, {"land": "bottomsea"}, {"land": "middle1"})
BOARDS5 = {"mdc1b1": 0, "spb2a": 12, "stout": 24, "suf2": 36, "svb1": 48}      # (the T'n'T boards: their first row of sugoroku_data: TownSugorokuManager::startSugoroku)
BOARD_ROWS5 = (0xB, 0xC, 0xD, 0xE)                            # (its fights' rows: SugorokuPanelChanceCard::getSugorokuEncountTileID)


def _apk(key):
    return sources.DATA / "games" / key / "split_UnityDataAssetPack.apk"


@functools.lru_cache(maxsize=96)
def _rows_at(path, mtime, n, name):
    with sources.Zip(path) as z:
        d = z.read(f"assets/leveldata/dq{n}ds_{name}.dat")
    _, count, size = struct.unpack_from("<3I", d)
    return [d[20 + size * i:20 + size * (i + 1)] for i in range(count)]


def rows(key, name):
    """The rows of a table of DQ V or VI (assets/leveldata: args::ExcelBinaryData, a header of 20 bytes: its ID, its rows, their size)."""
    f = _apk(key)
    return _rows_at(str(f), f.stat().st_mtime, V_GAMES[key], name)


def _text(b):
    return b.split(b"\0")[0].decode("ascii", "replace")


def floors(key):
    """{a map's number: its name}."""
    return {n: _text(r[4:]) for r in rows(key, "floor_list") for n in struct.unpack_from("<H", r) if r[4]}


def scenery(name):
    """A battle scenery without its time of day; none for another map."""
    return re.sub(r"_[den]$", "", name) if name and name.startswith("btl") else None


def floor_sceneries(key):
    """{a map: (its battles' scenery, its events' one)}."""
    n = V_GAMES[key]
    maps = {r[3]: scenery(_text(r[4:16])) for r in rows(key, "battle_map")}
    of = lambda r, at: maps.get(struct.unpack_from("b", r, at)[0])      # noqa: E731
    return {_text(r[4:]): tuple(of(p, at) for at in FLOOR_BATTLE[n]) for r, p in zip(rows(key, "floor_list"), rows(key, "floor_param")) if r[4]}


def graphics(key, z, lib):
    """[(a monster's texture, its animation)] by its number."""
    n = len(rows(key, "monster"))
    data, at = (lib, GRAPHICS5) if V_GAMES[key] == 5 else (z.read("assets/monster/link_list.dat"), 0)
    return [struct.unpack_from("<Hh", data, at + 4 * i) for i in range(n)]


def stats(key, n):
    """(A monster's stats, the item it may drop or none, one time in how many)."""
    v, r = V_GAMES[key], rows(key, "monster")[n]
    item, rate = struct.unpack_from("<H", r, DROP[v][0])[0], r[DROP[v][1]] & 15
    rate = RATES[rate] if rate < len(RATES) and item else None
    return {k: struct.unpack_from("<" + f, r, at)[0] for k, at, f in STATS[v]}, item if rate else None, rate


def joins(key, n):
    """How often a beaten monster of DQ V asks to join: one time in how many, the first of its kind, the second, the third (MonsterStatus::isAddParty, by its rank: + 0x20 of its row); none for another."""
    rank = rows(key, "monster")[n][0x20] if V_GAMES.get(key) == 5 else 0
    return [chances[rank - 1] for chances in JOINS5] if rank else None


def book(key):
    """The monsters of the game's book, in its order (the others: its bosses, fought in the story)."""
    return [n for r in rows(key, "book_data") for n in struct.unpack_from("<H", r) if n]


def _party(key, row):
    """The monsters of an encounters' row, its special party's with them."""
    r, special = rows(key, "encount_data")[row], rows(key, "encount_special")
    return {*r[2:0xC], *(special[r[0xC]][:4] if 0 < r[0xC] < len(special) else b"")} - {0}


def bosses(key):
    """Its bosses: out of the book, fought in the story (the maps' scripts start their fight), in the story's order (their fights' rows)."""
    from . import encounters
    had, first = set(book(key)), {}
    with sources.Zip(_apk(key)) as z:
        for row, *_ in encounters.told(key, z, len(rows(key, "encount_data"))):
            for m in _party(key, row) - had:
                first[m] = min(row, first.get(m, row))
    return sorted(first, key=lambda m: (first[m], m))


def blocks(key, z, lib):
    """The worlds' blocks of 16 tiles: (a world, "land" or "sea", the encounters' rows, one a table of TILES5 or TILES6, its place (x, y), in blocks, the grounds it has there)."""
    import numpy as np
    from . import maps4, maps56
    v = V_GAMES[key]
    for n, tiles in enumerate(TILES5 if v == 5 else TILES6):
        c = maps4._field(key, n)
        w, h, bw, bh = c["WSYN"][:4]
        kinds = np.frombuffer(c["WTEX"][:len(c["WTEX"]) // 6 * 6], np.uint8).reshape(-1, 6)[:, 0]
        ground = kinds[np.minimum((np.frombuffer(c["WMAP"], "<u2")[:w * bw * h * bh].astype(int) - 1) & 0x3FF, len(kinds) - 1)].reshape(h * bh, w * bw)
        if v == 6:                                            # (only where one walks, or sails: assets/field/coll)
            on = {how: maps56.reached(n, vehicle) for how, vehicle in (("land", "bbl" if n == 2 else "wlk"), ("sea", "shp")) if how in tiles}
        for y in range(h * bh // 16):
            for x in range(w * bw // 16):
                here = np.s_[16 * y:16 * y + 16, 16 * x:16 * x + 16]
                for how, table in tiles.items():
                    if v == 6:
                        rows_ = (z.read(f"assets/leveldata/dq6ds_encount_tile_{table}.dat")[4 + y * (w * bw // 16) + x],)
                        mine = ground[here][on[how][here]]
                    else:
                        side = 16 if n == 0 else 4
                        bx, by = (x, y) if n == 0 else (min(max(x - 4, 0), 3), min(max(y - 4, 0), 3))
                        rows_, mine = tuple(lib[at + by * side + bx] for at in table), ground[here]
                    grounds = {int(a) for a in set(mine.flat)} & set(LANDS[v][n])
                    yield n, how, rows_, (x, y), {a for a in grounds if len(tiles) == 1 or (LANDS[v][n][a] == "btl_se") == (how == "sea")}


def _field(key, z, lib):
    """{an encounters' row: {battle scenery: the world's blocks it has it on}} of the worlds."""
    v, out = V_GAMES[key], {}
    for n, how, zones, (x, y), grounds in blocks(key, z, lib):
        names = {LANDS[v][n][a] for a in grounds}
        other = lambda x0, y0, x1, y1: x0 < 16 * x + 16 and 16 * x < x1 and y0 < 16 * y + 16 and 16 * y < y1      # noqa: E731, B023
        if names and how == "land" and (n == 0 and v == 5 and any(other(*r) for r in ISLES5)):
            names = {"btl_is"}
        if names and how == "land" and (n == 1 and v == 6 and any(other(*r) for r in SNOW6)):
            names |= {"btl_sn02" if s == "btl_wd" else "btl_sn01" for s in names}
        for zone in {*zones} - {0}:
            for s in names:
                out.setdefault(zone, {})[s] = out.get(zone, {}).get(s, 0) + 1
    return out


def places(key, z, lib):
    """{monster: {battle scenery: {where: how many}}}: its maps' (their encounters' row: encount_layout), the worlds' (where: ""), the fights the maps' scripts
    start, a mimic's in its chest, the T'n'T boards'."""
    from . import encounters, maps4
    v, names = V_GAMES[key], floors(key)
    data, own = rows(key, "encount_data"), floor_sceneries(key)
    out = {}

    def met(row, scene, where, count=1):
        for m in _party(key, row) if scene else ():
            at = out.setdefault(m, {}).setdefault(scene, {})
            at[where] = at.get(where, 0) + count
    event = lambda name: (lambda own, ev: ev or own)(*own.get(name, (None, None)))       # noqa: E731
    for r in rows(key, "encount_layout"):
        name, zone = names.get(struct.unpack_from("<H", r)[0]), r[3 if v == 5 else 2]
        if name and 0 < zone < len(data):
            met(zone, own[name][0], name)
    for zone, scenes in _field(key, z, lib).items():
        for scene, count in scenes.items():
            met(zone, scene, "", count)
    for row, _, name, sceneries in encounters.told(key, z, len(data), own):
        met(row, sceneries[0], name)
    for n in z.namelist():
        if n.startswith("assets/map/") and n.endswith(".stg"):
            for f in maps4.furniture(key, z.read(n)).values():
                if 0 < f["monster"] < len(data):
                    met(f["monster"], own.get(n[11:-4], (None,))[0], n[11:-4])
    for name, first in BOARDS5.items() if v == 5 else ():
        for r in rows(key, "sugoroku_data")[first:first + 12]:
            for zone in {r[at] for at in BOARD_ROWS5} - {0}:
                met(zone, event(name), name)
    return out


# --- their items (the table "item_list", by the functions of status::UseItem): what a casino asks for one, its description's message, its price, what a shop gives
# for it, how much it raises what (RAISES), what it does used out of battle, in battle (rows of the table "action"), who may wear it (WEARERS), cursed (bit 2 of a byte), its type
ITEM = {5: {"casino": 0, "about": 4, "price": 0x10, "sell": 0x12, "value": 0x16, "used": 0x18, "battle": 0x1A, "cursed": 0x27, "type": 0x23},
        6: {"casino": 0, "about": 4, "price": 0xC, "sell": 0xE, "value": 0x1E, "used": 0x10, "battle": 0x12, "cursed": 0x27, "type": 0x24}}
TYPES = {1: "weapon", 2: "armor", 3: "helmet", 4: "shield", 5: "accessory", 6: "tool", 7: "key", 8: "key", 9: "key", 10: "key"}      # (11: unused)
RAISES = {5: {1: "atk", 2: "def", 3: "str", 4: "agi", 5: "wis", 6: "luck"}, 6: {1: "atk", 2: "def", 3: "agi"}}
TWICE = 10000                                                 # (the meteorite bracer: agility doubled)
# what they do more (the hub's texts gl.ifx.<effect>, its numbers after it: hub/gallery4.py DQ4_FX), as the engines' code does it: DQ V's status::ActionCheckActor, ActionCheckTarget,
# ActionExecItem, ActionEffectValue (setEffectValueWithDoubleAttack, ...EquipmentAttack, ...EquipmentDefence, ...EquipmentActionDefence), HaveStatusInfo, cmn::WalkEffect,
# MonsterStatus::isAddParty, btl::BattleTaskLifeRing; DQ VI's ActionExecAdd::isAddActionType* too, its damage taken off by its items' rows (LESS6). A list: families of spells (hub/odds.py)
_SPELLS, _BREATHS, _WARDS = (0, 1, 3, 4), (16, 17), ["ward.all", 1, 2]
WORN = {5: {16: [["sleep", 4]], 17: [["twice"], ["part", 75]], 18: [["dizzy", 4]], 19: [["add.ice", 50]], 20: [["undead"]], 21: [["use.like", 43]], 22: [["dragons"]], 23: [["bare"], ["all"], ["fades"]], 24: [["recoil"]], 25: [["leech"]],
            26: [["add.ice", 50]], 27: [["use.dispelg"]], 35: [["use.fizzle"]], 36: [["cost", 3]], 39: [["use.like", 61]], 40: [["use.like", 48]], 44: [["wild", 1, 2]], 46: [["add.fire", 50]], 47: [["poison", 4]], 50: [["numb", 6]], 51: [["one"], ["kill", 6]], 52: [["twice"]], 53: [["all"], ["fades"]], 54: [["all"], ["fades"]], 55: [["all"], ["fades"]], 56: [["group"], ["fades"]], 57: [["group"], ["fades"]], 58: [["group"], ["fades"]], 59: [["group"], ["fades"]], 60: [["group"], ["fades"]], 61: [["all"], ["fades"]], 64: [["kill", 6]],
            66: [["fixed", 69, 54, 43]], 87: [["dodge", 6]], 90: [["calm"]], 92: [["absorb", 6]], 93: [["less", 15, (0, 1)]], 97: [["awake"]], 99: [["reflect", 3]], 100: [["less", 15, (16,)]],
            101: [["less", 15, _SPELLS]], 102: [["spikes"]], 103: [["less", 25, (0, 1, 16)]], 104: [["less", 20, _SPELLS]], 105: [["less", 10, _SPELLS]], 108: [["less", 15, (3, 17)]],
            109: [["less", 25, (3, 17)], ["ward.d", 2]], 111: [["reflect", 3]], 112: [["less", 40, _BREATHS]], 113: [["slow"], ["less", 20, (1, 16, 17)]], 114: [["less", 30, _SPELLS + _BREATHS]],
            115: [["less", 30, _SPELLS + _BREATHS]], 117: [["bare"], ["more", 20, _SPELLS]], 122: [["less", 4, _BREATHS]], 123: [["less", 7, (0, 1, 16)]], 124: [["less", 10, _BREATHS]],
            125: [["less", 10, _BREATHS], ["use.like", 23]], 126: [["use.nospell"]], 127: [["less", 15, (3, 17)]], 129: [["less", 10, _BREATHS]], 130: [["less", 15, (0, 1, 16)]], 131: [["less", 15, _BREATHS], ["use.bounce"]], 132: [["less", 20, _BREATHS]],
            133: [["ward.dazed", 1, 2]], 147: [["walkmp", 4]], 149: [_WARDS], 152: [["ward.from", (7,)]], 156: [["dying", (7,)]], 157: [["ward.all", 3, 4]], 158: [["less", 10, (2, 3)]],
            159: [["less", 10, (0, 1, 4)]], 160: [["walkhp1"], ["roundhp", 10]], 258: [["twice"], ["part", 75]], 259: [["twice"], ["part", 75]], 265: [["use.like", 43]], 266: [["numb", 6]], 267: [["less", 20, _BREATHS]],
            268: [["less", 30, _SPELLS + _BREATHS]], 271: [["walkexp"]], 273: [["joins"]]},
        6: {10: [["numb", 6]], 13: [["dragons"]], 14: [["dizzy", 4]], 15: [["asleep", (11,)]], 16: [["twice"], ["part", 75]], 17: [["leech"]], 18: [["undead"]], 19: [["add.ice", 50]], 22: [["use.like", 37]], 23: [["add.fire", 50]],
            24: [["group"], ["fades"]], 25: [["group"], ["fades"]], 26: [["group"], ["fades"]], 27: [["group"], ["fades"]], 28: [["group"], ["fades"]], 29: [["group"], ["fades"]], 31: [["group"], ["fades"]], 32: [["all"], ["fades"]], 33: [["all"], ["fades"]], 34: [["bare"], ["all"], ["fades"]], 35: [["all"], ["fades"]], 38: [["use.fizzle"]], 41: [["use.like", 56]], 43: [["all"], ["fades"]], 45: [["add.fire", 50]], 46: [["add.ice", 50]], 50: [["poison", 6]], 51: [["numb", 6]], 56: [["wild", 3, 8]], 59: [["one"], ["kill", 6]], 60: [["twice"]], 61: [["kill", 6]],
            64: [["add.bolt", 50], ["use.like", 40]], 65: [["add.bolt", 50], ["use.like", 40]], 66: [["add.bolt", 50], ["use.like", 40]], 67: [["dragons"]], 68: [["twice"], ["part", 75]], 69: [["leech"]], 70: [["undead"]], 71: [["add.fire", 50]], 73: [["group"], ["fades"]], 74: [["group"], ["fades"]], 75: [["all"], ["fades"]], 76: [["all"], ["fades"]], 79: [["kill", 6]],
            81: [["use.like", 37]], 97: [["spikes"]], 102: [["walkhp", 8]], 103: [["roundhp", 30]], 105: [["reflect", 3]], 117: [["dodge", 6]], 119: [["absorb", 6]], 120: [["reflect", 3]], 121: [["ward.d", 2]], 128: [["charm", 10]],
            138: [["walkhp", 8]], 147: [["use.like", 22]], 155: [["use.bounce"]], 159: [["use.like", 22]], 173: [["ward.all", 7, 8]], 175: [["walkmp", 8]], 177: [["ward.all", 7, 8]], 179: [["ward.all", 3, 4]], 180: [["echo"]], 186: [["ward.all", 7, 8]], 191: [["use.like", 29]], 192: [["dying", (7,)]],
            193: [["dying", 58]], 256: [["alone"]], 259: [["use.like", 60]], 260: [["use.like", 37]], 264: [["walkhp", 8], ["roundhp", 30]], 266: [["walkexp"]]}}
MORE = {5: {148: {"wis": 15}}, 6: {}}                         # (what they raise too: HaveStatusInfo::getWisdom)
LESS6 = {0: (0x29, 6), 1: (0x29, 7), 2: (0x2A, 0), 3: (0x2A, 1), 4: (0x2A, 2), 16: (0x2A, 3), 17: (0x2A, 4)}      # (DQ VI, + 0x26 how much, a bit a family: getDamageValueWithEquipmentDefence)
COPIES = {5: (220, 224, 231, 232, 241, 249), 6: ()}           # (a second one of an item, for a step of the story)
NO_USE = {5: (0x119, 0xDC), 6: (0x145, 0x112)}                # (UseItem::isUsuallyUse, isBattleUse)
SEEDS = {12: "str", 13: "agi", 14: "res", 15: "wis", 16: "hp", 17: "mp"}      # (what an action that raises for good raises)
STATS_NAMES = {5: ("b1010000", {"str": 283, "agi": 216, "res": 285, "wis": 217, "luck": 218, "atk": 24, "def": 25, "hp": 294, "mp": 295}),
               6: ("b1004000", {"str": 283, "agi": 216, "res": 285, "wis": 217, "style": 218, "atk": 24, "def": 25, "hp": 294, "mp": 295})}
# who wears (the table "character_init"): its rows (the monsters that join too), where a row says its group and its icon (MenuTexture's cell, from FACES), its monster; the bit of
# an item each group has (UseItem::isEquipEnable: a byte, a bit); the message of its name (the hero's: none)
FACES = 352
WEARERS = {5: ((1, 3, 4, 7, 9, 10, 11, 12, 13, 14, *range(17, 91)), 78, 56, {g: (0x24 + (g - 1) // 8, (g - 1) % 8) for g in range(1, 26)}, 0),
           6: ((*range(1, 10), *range(23, 30)), 147, None, {1: (0x27, 0), 2: (0x27, 5), 3: (0x27, 6), 4: (0x27, 7), 5: (0x28, 0), 6: (0x28, 1), 7: (0x28, 2), 8: (0x29, 4), 9: (0x29, 5), 10: (0x2A, 5)}, 1)}


@functools.lru_cache(maxsize=16)
def _first(path, mtime, file):
    with sources.Zip(path) as z:
        return struct.unpack_from("<I", z.read(f"assets/msg/en/{file}.mpt"), 8)[0]


def message(key, n):
    """A message of the game by its number (its file's first, then its place in it): <file>#<place>."""
    f, file = _apk(key), f"b{n // 1000 * 1000:07d}"
    return f"{file}#{n - _first(str(f), f.stat().st_mtime, file)}"


def prices(key):
    """{an item: its price in the shops}."""
    from . import maps4
    return {n: price for s in maps4.shops(key) if s["kind"] in ("arms", "armour", "tools", "general") for x in s["lists"] for n, price in x["items"]}


def wearers(key):
    """[(a member's icon, its group, the message of its name, its number)]: the people, then the monsters that join."""
    v = V_GAMES[key]
    ids, at, monster, _, first = WEARERS[v]
    out = []
    for i in ids:
        r = rows(key, "character_init")[i]
        beast = struct.unpack_from("<H", r, monster)[0] if monster and i > 16 else 0
        if r[at]:
            out.append((FACES + r[at + 1], r[at], None if i == 1 else f"b1002000#{beast - 1}" if beast else f"b1001000#{i - first}", i))
    return out


def _used(key, action, anywhere):
    """What an item's action does that is told in numbers (hub/gallery4.py _dq4_used): to the monsters and to the party, the least and the most, what it does, for whom (1 its
    bearer, 2 an ally, 3 an enemy), for how many (1 one, 2 a group, 3 and 4 all)."""
    r, five = rows(key, "action")[action], key == "mobile/dq5"
    least, most, mine, ours = struct.unpack_from("<4H", r, 0x24 if five else 0x2C)
    what = r[0x36 if five else 0x44]
    who, many = (r[0x3D] & 7, r[0x3D] >> 3) if five else (r[0x4E] >> 3 & 3, r[0x4F] & 7)
    many = 0 if who == 1 else min(many, 3)
    if what in SEEDS:
        return ["raise", SEEDS[what], mine, ours]
    if what == 1 and most:
        return [f"use.hit{many}", least, most]
    if what == 2 and ours < 1000 and (many != 1 or not anywhere):
        return [f"use.heal{many}", mine, ours]
    return ["heal1", mine, ours] if what == 2 and ours < 1000 else [f"mp{min(many, 1)}", mine, ours] if what == 5 and ours < 1000 else None


@functools.lru_cache(maxsize=2)
def forged(key):
    """What DQ VI's smith works on (status::UseItem::getBlacksmithItem, getBlacksmithPrice): {an item: {better: the one he makes of it, of: the one he made it of, stars: how many times he worked on it, forge: his
    price for it}}."""
    out = {}
    for n, r in enumerate(rows(key, "item_list") if V_GAMES[key] == 6 else ()):
        better, price = struct.unpack_from("<2H", r, 0x18)
        if better:                                           # (always after the one it comes from in the table)
            out.setdefault(n, {})["better"] = better
            out[better] = {"of": n, "stars": out[n].get("stars", 0) + 1, "forge": price}
    return out


def items(key):
    """The items the glossary lists (hub/gallery4.py dq4_items), with what forged() says of them."""
    v = V_GAMES[key]
    at, medals = ITEM[v], {n: c for n, c in _medals(key)}
    _, _, _, bits, _ = WEARERS[v]
    out, who = [], wearers(key)
    for n, r in enumerate(rows(key, "item_list")):
        kind = TYPES.get(r[at["type"]])
        if not kind or n in COPIES[v]:
            continue
        u16 = lambda k: struct.unpack_from("<H", r, at[k])[0]      # noqa: E731
        value = struct.unpack_from("<h", r, at["value"])[0]
        raises = RAISES[v].get(r[0x28] >> 2 & 7 if v == 5 else r[0x2B] >> 4 & 3)
        casino, about = struct.unpack_from("<2I", r)
        less = [f for f, (b, bit) in LESS6.items() if r[b] >> bit & 1] if v == 6 and r[0x26] else []
        fx = [["agi2"]] * (value == TWICE) + WORN[v].get(n, []) + ([["less", r[0x26], less]] if less else [])
        used, battle = u16("used") != NO_USE[v][0], u16("battle")
        does = battle and battle != NO_USE[v][1]
        use = _used(key, battle, used) if does else None
        worn = [k for k, (_, g, *_) in enumerate(who) if r[bits[g][0]] >> bits[g][1] & 1] if kind not in ("tool", "key") else []
        out.append({"n": n, "kind": kind, "icon": n, "wear": worn, "sell": u16("sell") or None, "tokens": casino or None, "medals": medals.get(n), "about": message(key, about) if about else None, "said": [],
                    "fx": fx + ([use] if use else []) + (odds.told(key, rows(key, "action")[battle]) if does else []) + ([["cursed"]] if r[at["cursed"]] & 4 else []), **({raises: value} if raises and value and value != TWICE else {}), **MORE[v].get(n, {}),
                    **({"style": struct.unpack_from("<b", r, 0x25)[0]} if v == 6 and r[0x25] else {}), **forged(key).get(n, {})})
    return out


def _medals(key):
    from . import maps56
    return maps56.medals(key)
