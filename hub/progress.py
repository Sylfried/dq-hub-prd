"""What the player has seen of a game, and the state of its saves (the gallery becomes a part of bonuses
unlocked by playing; its maps as the latest save shows them). Dragon Warrior, and Dragon Quest (Famicom: the same port, a
game of its own: its own files, written as the US game's), from the port's files (projects/dw-nes-portage/data), only read:
- data/progress.json (Dragon Quest: data/progress-ja.json), written by the port as it is played (dw_pc/progress.py): the enemies
  met, the maps entered, the squares of the overworld seen, the musics and sound effects heard, the doors and chests opened;
- the saves themselves, for what they show even when the port did not see it (a save made elsewhere, or before the port noted
  anything): the adventure logs of the battery save (data/saves/<ROM name>.sav: the story's flags, the bosses defeated) and the
  savestates of each adventure (data/savestates/<ROM name>/<ID>/slot<N>.dwstate: the map and the square where it was made).

What the saves show, for the maps (names of the community disassembly: the maps as everything played left
them, whichever save, the hero where the latest save has him): an adventure log holds no place (the game always starts again
before the king: the throne room, as a new quest), its equipment (EqippedItems: the hero's look) and its flags (ModsnSpells: the
rainbow bridge, the passage behind the Dragonlord's throne; PlayerFlags: Gwaelin carried, brought back; StoryFlags: the
Dragonlord defeated); a savestate holds the whole console: the map, the hero's square and the way he faces, the flags, the doors
opened and the chests taken on its map. Dragon Quest: the same zero page; its logs are the port's (dw_pc/japanese.py: the US
game's layout), its heroes' names in kana, its doors and chests in the zero page, its hero always facing down.
"""

import base64
import functools
import hashlib
import json
import os
import struct
import sys
import zlib
from pathlib import Path

from translation import sources

ROOT = Path(__file__).resolve().parents[1]
DW_DATA = ROOT / "projects" / "dw-nes-portage" / "data"
GAMES = ("nes/dq1", "famicom/dq1")
DQ456_DATA = ROOT / "projects" / "dq456-portage" / "data"
DQ456_PROGRESS = ("mobile/dq4", "mobile/dq5", "mobile/dq6")     # the games the dq456 port notes what was seen of (its core/progress.py)
DQ456_TIMED = DQ456_PROGRESS                                  # those it times (its core/speedrun.py GAMES)
PORT_FILES = {"nes/dq1": "progress.json", "famicom/dq1": "progress-ja.json"}    # (the port's: dw_pc/paths.py)
JAPANESE = "famicom/dq1"
DOORS_JP, TREASURES_JP, NAME_JP = 0x1A, 0x2A, 0xB5     # (Dragon Quest: dw_pc/versions.py DOORS_AND_CHESTS_JP; its hero's 4 letters)
WORLD = 120                                 # the overworld: 120 x 120 squares (one bit each, row by row)
DISCOVERED = 5                              # (as the port: the overworld discovered 5 blocks around where the hero walked)
AROUND = [(dx, dy) for dy in range(-DISCOVERED, DISCOVERED + 1) for dx in range(-DISCOVERED, DISCOVERED + 1)
          if dx * dx + dy * dy <= DISCOVERED * DISCOVERED + DISCOVERED]
# the cartridge RAM (offsets from $6000): ValidSave1-3 ($C8: a log), SavedGame1-3 (each log's 32 bytes, 10 times), the doors
# opened and the chests taken on the current map (DoorXPos-DoorYPos, TrsrXPos-TrsrYPos: 8 x and y each), CharDirection
VALID_SAVE, VALID, SAVED_GAME, LOG_SIZE, LOGS = 0x35, 0xC8, 0x68, 320, 3
DOORS, TREASURES, CHAR_DIRECTION = 0x0C, 0x1C, 0x2F
# a log's 32 bytes: EqippedItems, ModsnSpells, PlayerFlags, StoryFlags; the internal RAM holds them too
LOG_EQUIPMENT, LOG_MODS, LOG_PLAYER, LOG_STORY = 10, 11, 12, 13
RAM_EQUIPMENT, RAM_MODS, RAM_PLAYER, RAM_STORY = 0xBE, 0xCF, 0xDF, 0xE4
MAP_NUMBER, CHAR_X, CHAR_Y = 0x45, 0x3A, 0x3B
OVERWORLD, THRONE_ROOM, SWAMP_CAVE, CHARLOCK, CHARLOCK_LORD = 0x01, 0x05, 0x15, 0x02, 0x06
START = {"map": THRONE_ROOM, "x": 3, "y": 4, "dir": "up"}     # (hub/gallery.py DW_START: a new quest, a log continued)
DIRECTIONS = ("up", "right", "down", "left")
# the flags -> the gallery's triggers (hub/gallery.py _dw_triggers): (byte, bit, trigger)
STORY = (("mods", 0x08, "bridge"), ("mods", 0x04, "passage"), ("player", 0x03, "gwaelin"), ("player", 0x02, "gwaelin_back"),
         ("story", 0x04, "dragonlord"))
GOT_GWAELIN = 0x01                          # (PlayerFlags: carrying her)
# what a log's flags tell was met and entered: the golem, the green dragon, the Dragonlord's two forms defeated; Gwaelin rescued
# in the swamp cave; the passage found and the Dragonlord defeated in his castle
MET = (("story", 0x02, (0x18,)), ("story", 0x40, (0x1E,)), ("story", 0x04, (0x26, 0x27)))
ENTERED = (("player", 0x03, (SWAMP_CAVE,)), ("mods", 0x04, (CHARLOCK,)), ("story", 0x04, (CHARLOCK, CHARLOCK_LORD)))
# (what the game never plays, SFX_PLYR_HIT2 ($8B): no longer open for nothing: everything to buy,
# what was met playing free)


def port_file(key):
    """The port's file of what was seen of a game (data/progress.json, or progress-ja.json; DQ IV-VI: the dq456 port's data/saves/dqN/progress.json)."""
    if key in DQ456_PROGRESS:
        return DQ456_DATA / "saves" / key.split("/")[1] / "progress.json"
    return DW_DATA / PORT_FILES[key]


def _rom_name(key):
    rom = sources.famicom_rom() if key == JAPANESE else sources.nes_rom()
    return rom.stem if rom else None


def _json(path):
    try:
        data = json.loads(Path(path).read_text("utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def _state(path):
    """A savestate's document (dw_pc/savestates.py: JSON compressed with zlib, bytes as {"bytes": base64}), or None."""
    try:
        document = json.loads(zlib.decompress(Path(path).read_bytes()))
    except (OSError, ValueError, zlib.error):
        return None
    if not isinstance(document, dict) or document.get("format") != 1 or not isinstance(document.get("state"), dict):
        return None
    raw = lambda v: base64.b64decode(v["bytes"]) if isinstance(v, dict) and "bytes" in v else b""
    state = document["state"]
    ram, cart = raw(state.get("ram")), raw(state.get("prg_ram"))
    if len(ram) < 0x800 or len(cart) < 0x2000:
        return None
    return {"time": document.get("time"), "thumbnail": raw(document.get("thumbnail")), "ram": ram, "cart": cart}


# each game mode its own saves (the speedrun an option of either mode, 4 folders): the enhanced
# game's where they always were, the others' in a folder of their own (the ports' settings.saves_mode, paths.battery_file,
# savestates.logs_file; dq456: paths.mode_key, Folders.mode_saves); the hub follows every mode's
MODES = ("enhanced", "normal", "enhanced_speedrun", "normal_speedrun")
# the normal game, timed or not, gives nothing to the bonus: no achievement, nothing seen, its adventures in no
# journal, map or battle; the modes whose saves count
BONUS_MODES = ("enhanced", "enhanced_speedrun")


def _battery_file(name, mode):
    return DW_DATA / "saves" / ("" if mode == "enhanced" else mode) / f"{name}.sav"


def _dq456_saves(game, mode):
    return DQ456_DATA / "saves" / game / ("" if mode == "enhanced" else mode)


def _dq456_logs(game):
    """The adventure logs of a game of the dq456 port that count for the bonus (BONUS_MODES): [(mode, number, file)]."""
    return [(mode, n, f) for mode in BONUS_MODES for n in range(1, 6) for f in [_dq456_saves(game, mode) / f"data{n}.dat"] if f.is_file()]


def _dq456_shown(game):
    """The adventure logs 1 to 3 of a game of the dq456 port as the hub's menus show them (the logs only, an
    automatic save in place of the log whose adventure it holds, not beside it): [(mode, the log's number, the number of the file shown,
    that file)], the file shown the most recent automatic save (4: suspend, 5: auto-save) of the log's adventure, else the log."""
    logs = _dq456_logs(game)
    uid = lambda f: _dq456_uid(str(f), f.stat().st_mtime, game)          # noqa: E731
    out = []
    for mode, n, f in logs:
        if n <= 3:
            autos = [(k, g) for m, k, g in logs if m == mode and k > 3 and uid(g) is not None and uid(g) == uid(f)]
            out.append((mode, n, *max(autos, key=lambda x: x[1].stat().st_mtime, default=(n, f))))
    return out


def _dq456_id(mode, n):
    return ("" if mode == "enhanced" else mode + ".") + f"slot{n}"


def port_path():
    """The dq456 port's modules, to import."""
    port = str(ROOT / "projects" / "dq456-portage")
    if port not in sys.path:
        sys.path.append(port)


@functools.lru_cache(maxsize=64)
def _dq456_uid(path, mtime, game):
    """The adventure's ID in a log of the dq456 port (its persistence/logfile_format.py), or None; read once."""
    port_path()
    from dq456_pc.persistence import logfile_format
    try:
        return logfile_format.game_uid(Path(path).read_bytes(), game)
    except (OSError, ValueError):
        return None


DQ456_HERO = {"dq5": 0x478, "dq6": 0x468}      # (the hero's name in a log's plain text, his PlayerData's; DQ IV's: hub/maps4.py log)


@functools.lru_cache(maxsize=64)
def _dq456_hero(path, mtime, game):
    """The hero's name in an adventure log of DQ V or VI, or None (an empty bank, a file not read); read once."""
    port_path()
    from dq456_pc.persistence import logfile_format as L
    try:
        plain = L.decrypt(Path(path).read_bytes())
    except OSError:
        return None
    if struct.unpack_from("<I", plain, L.FORMATS[game].header)[0] != L.MAGIC1:
        return None
    return plain[DQ456_HERO[game]:DQ456_HERO[game] + 32].split(b"\0")[0].decode("utf-8", "replace").strip() or None


def _dq456_cheated(game, mode, log):
    """A cheat used in the adventure a log of the dq456 port holds (its rules' file)."""
    uid = _dq456_uid(str(log), log.stat().st_mtime, game)
    return uid is not None and bool((_json(_dq456_saves(game, mode) / "rules" / f"{uid:08x}.json") or {}).get("cheated"))


def _battery(key, mode="enhanced"):
    name = _rom_name(key)
    try:
        cart = _battery_file(name, mode).read_bytes() if name else b""
    except OSError:
        cart = b""
    return cart if len(cart) >= 0x2000 else None


def _logs(cart):
    """The valid adventure logs of a battery save: {n: their 32 bytes}."""
    if not cart:
        return {}
    return {n: cart[SAVED_GAME + n * LOG_SIZE: SAVED_GAME + n * LOG_SIZE + 32] for n in range(LOGS) if cart[VALID_SAVE + n] == VALID}


def _flags(mods, player, story):
    return {"mods": mods, "player": player, "story": story}


def _see(world, x, y):
    for dx, dy in AROUND:
        column, row = x + dx, y + dy
        if 0 <= column < WORLD and 0 <= row < WORLD:
            n = row * WORLD + column
            world[n >> 3] |= 0x80 >> (n & 7)


def _states(key):
    """Every savestate of every adventure: [(adventure ID, slot, document)]."""
    name, out = _rom_name(key), []
    base = DW_DATA / "savestates" / name if name else None
    if not base or not base.is_dir():
        return out
    for folder in sorted(p for p in base.iterdir() if p.is_dir()):
        for slot in range(1, 10):
            doc = _state(folder / f"slot{slot}.dwstate")
            if doc:
                out.append((folder.name, slot, doc))
    return out


def stamp(platform, game):
    """A mark of the port's files of a game: what it notes, its battery save, its adventures' logs, savestates and rules (another
    mark: something was played or saved; the hub follows it at once). None for a game nothing notes."""
    key, dq456 = f"{platform}/{game}", f"{platform}/{game}" in DQ456_PROGRESS
    if key not in GAMES and not dq456:
        return None
    name, marks = None if dq456 else _rom_name(key), []
    logs = [f for _, _, f in _dq456_logs(game)] if dq456 else [_battery_file(name, mode) for mode in MODES] if name else []
    for path in [port_file(key)] + logs:
        try:
            st = path.stat()
            marks.append((st.st_mtime_ns, st.st_size))
        except OSError:
            marks.append(None)
    base = DW_DATA / "savestates" / name if name else None
    if base and base.is_dir():
        for root, dirs, files in sorted(os.walk(base)):
            dirs[:] = [d for d in dirs if d != "history"]          # (an adventure's history: what it played, not saved)
            for f in sorted(files):
                try:
                    st = os.stat(os.path.join(root, f))
                    marks.append((root[len(str(base)):], f, st.st_mtime_ns, st.st_size))
                except OSError:
                    pass
    return hashlib.md5(repr(marks).encode()).hexdigest()


def seen(platform, game):
    """{enemies, maps, musics, sounds: [numbers of the game], chests, doors: [[map, x, y]] opened, story: [the triggers ever
    made, whichever adventure, deleted or not], world: base64 of the overworld's squares discovered (a bit each) or "",
    achievements: [unlocked]}: what the port noted, and what the saves show. None for a game nothing
    notes."""
    key = f"{platform}/{game}"
    if key in DQ456_PROGRESS:                                    # (DQ IV-VI: the dq456 port's progress.json; their maps by name, their sounds by their own numbers)
        data = _json(port_file(key)) or {}
        ints = lambda k: sorted({n for n in data.get(k, ()) if isinstance(n, int) and not isinstance(n, bool)})      # noqa: E731
        done = data.get("achievements") if isinstance(data.get("achievements"), dict) else {}
        facts = data.get("facts") if isinstance(data.get("facts"), dict) else {}
        return {"enemies": ints("enemies"), "maps": sorted({m for m in data.get("maps", ()) if isinstance(m, str)}), "musics": ints("musics"),
                "sounds": ints("sounds"), "chests": [], "doors": [], "story": [], "world": "", "achievements": sorted(done), "sound_base": 0,
                "items": sorted({n for n in facts.get("owned", ()) if isinstance(n, int) and not isinstance(n, bool)}),
                "drops": sorted({n for n in facts.get("dropped", ()) if isinstance(n, int) and not isinstance(n, bool)})}
    if key not in GAMES:
        return None                                              # (nothing noted of it: all of it open)
    data = _json(port_file(key)) or {}
    numbers = lambda k: {n for n in data.get(k, ()) if isinstance(n, int)}
    enemies, maps, musics, sounds = numbers("enemies"), numbers("maps"), numbers("musics"), numbers("sounds")
    places = lambda k: {tuple(c) for c in data.get(k, ()) if isinstance(c, list) and len(c) == 3 and all(isinstance(n, int) for n in c)}
    chests, doors = places("chests"), places("doors")
    world = bytearray(WORLD * WORLD // 8)
    try:
        given = base64.b64decode(data.get("world") or "")
    except (ValueError, TypeError):
        given = b""
    if len(given) == len(world):
        world[:] = given
    logs = [r for mode in BONUS_MODES for r in _logs(_battery(key, mode)).values()]
    flags = [_flags(r[LOG_MODS], r[LOG_PLAYER], r[LOG_STORY]) for r in logs]
    facts = data.get("facts") if isinstance(data.get("facts"), dict) else {}
    items = {_item_of(f) for f in facts.get("owned", ()) if isinstance(f, str)} - {None}
    for r in logs:
        items |= _items(r[LOG_EQUIPMENT], r[LOG_KEYS], r[LOG_HERBS], r[LOG_BAG:LOG_BAG + 4])
    if flags:
        maps.add(THRONE_ROOM)                                     # (an adventure begun: the throne room)
    for noted in (data.get("flags"), data.get("facts", {}).get("flags") if isinstance(data.get("facts"), dict) else None):
        if isinstance(noted, dict):                              # (every flag ever set, deleted adventures' too)
            flags.append(_flags(*(noted.get(k) if isinstance(noted.get(k), int) else 0 for k in ("mods", "player", "story"))))
    jp = key == JAPANESE
    for ident, _, doc in _states(key):
        if _normal(platform, game, ident):
            continue
        ram = doc["ram"]
        flags.append(_flags(ram[RAM_MODS], ram[RAM_PLAYER], ram[RAM_STORY]))
        items |= _items(ram[RAM_EQUIPMENT], ram[HERO_RAM["keys"]], ram[HERO_RAM["herbs"]], ram[RAM_BAG:RAM_BAG + 4])
        if ram[MAP_NUMBER]:
            maps.add(ram[MAP_NUMBER])
            if ram[MAP_NUMBER] == OVERWORLD:
                _see(world, ram[CHAR_X], ram[CHAR_Y])
            where = ram if jp else doc["cart"]
            for found, at in ((doors, DOORS_JP if jp else DOORS), (chests, TREASURES_JP if jp else TREASURES)):
                found.update((ram[MAP_NUMBER], where[i], where[i + 1]) for i in range(at, at + 16, 2) if where[i] or where[i + 1])
    for f in flags:
        for byte, bit, numbers_ in MET:
            if f[byte] & bit:
                enemies.update(numbers_)
        for byte, bit, numbers_ in ENTERED:
            if f[byte] & bit:
                maps.update(numbers_)
    unlocked = data.get("achievements") if isinstance(data.get("achievements"), dict) else {}
    return {"enemies": sorted(enemies), "maps": sorted(maps), "musics": sorted(musics), "sounds": sorted(sounds),
            "chests": sorted(map(list, chests)), "doors": sorted(map(list, doors)), "story": sorted({t for f in flags for t in _done(f)}), "world": base64.b64encode(bytes(world)).decode() if any(world) else "",
            "achievements": sorted(unlocked), "items": sorted(items)}


# the items a hero holds (the glossary): their index in ItemCostTbl's order (hub/gallery.py
# DW_ITEM_NAMES): his weapon, armour and shield (0-6, 7-13, 14-16), herbs (17), keys (18), the bag's (its codes 1-14: 19-32)
def _items(equipment, keys, herbs, bag):
    out = set()
    for v, first in ((equipment >> 5, -1), ((equipment >> 2) & 7, 6), (equipment & 3, 13)):
        if v:
            out.add(v + first)
    out |= {17} if herbs else set()
    out |= {18} if keys else set()
    return out | {18 + n for n in _bag(bag)}


def _item_of(fact):
    """The port's "owned" fact (dw_pc/progress.py: weapon.N, armor.N, shield.N, herb, key, item.N) -> its item, else None."""
    kind, _, n = fact.partition(".")
    first = {"weapon": -1, "armor": 6, "shield": 13, "item": 18}.get(kind)
    return {"herb": 17, "key": 18}.get(fact) if first is None else int(n) + first if n.isdigit() else None


def _look(equipment, player):
    """The hero's model as the game draws him (hub/gallery.py: hero, hero_weapon, hero_shield, hero_both, hero_gwaelin)."""
    if player & GOT_GWAELIN:
        return "hero_gwaelin"
    weapon, shield = equipment & 0xE0, equipment & 0x03
    return "hero_both" if weapon and shield else "hero_weapon" if weapon else "hero_shield" if shield else "hero"


def _done(f):
    """The triggers the flags made: Gwaelin rescued when carried or brought back."""
    out = []
    for byte, bit, trigger in STORY:
        if f[byte] & bit:
            out.append(trigger)
    return out


# --- the hero of a save (the hub's battles take the chosen save's): {level, strength, agility, max_hp,
# max_mp, attack, defense, equipment, keys, herbs, mods (ModsnSpells), spells (SpellFlags, then ModsnSpells' 2 bits), exp,
# gold, items: [the bag's items]}. A savestate's: its RAM (the same zero page in both versions; names of the community
# disassembly: DisplayedLevel... ExpLB/UB); a log's: as the game makes him when it continues (LoadStats: his level by his
# experience, its stats, the name's penalties and bonus, his equipment's bonuses; its tables: hub/gallery.py _dw_hero) ---
HERO_RAM = {"level": 0xC7, "strength": 0xC8, "agility": 0xC9, "max_hp": 0xCA, "max_mp": 0xCB, "attack": 0xCC, "defense": 0xCD,
            "equipment": 0xBE, "keys": 0xBF, "herbs": 0xC0, "mods": 0xCF}
RAM_EXP, RAM_GOLD, RAM_BAG, RAM_SPELLS = 0xBA, 0xBC, 0xC1, 0xCE
LOG_BAG, LOG_KEYS, LOG_HERBS, LOG_NAME = 4, 8, 9, slice(14, 18)       # (the log's 32 bytes: LoadSavedData; the name's first 4 letters)
DRAGON_SCALE = 0x10


def _bag(four):
    return [n for b in four for n in (b & 0x0F, b >> 4) if n]


def hero_of_state(ram):
    hero = {k: ram[a] for k, a in HERO_RAM.items()}
    return dict(hero, spells=ram[RAM_SPELLS] | (hero["mods"] & 0x03) << 8, exp=ram[RAM_EXP] | ram[RAM_EXP + 1] << 8,
                gold=ram[RAM_GOLD] | ram[RAM_GOLD + 1] << 8, items=_bag(ram[RAM_BAG:RAM_BAG + 4]))


def hero_of_log(record, tables):
    exp = record[0] | record[1] << 8
    level = max([n + 1 for n, need in enumerate(tables["levels"]) if exp >= need] or [1])
    strength, agility, max_hp, max_mp, mods, spells = tables["stats"][level - 1]
    total = sum(record[LOG_NAME]) & 0xFF                          # (the first 4 letters: their penalties, their bonus)
    bonus = (total >> 2) & 3
    less = lambda v: min(255, v * 9 // 10 + bonus)                # (ReduceStat: 9 / 10, the bonus added)
    if total & 1:
        max_mp = less(max_mp) if max_mp else 0
    else:
        strength = less(strength)
    if total & 2:
        max_hp = less(max_hp)
    else:
        agility = less(agility)
    equipment, mods = record[LOG_EQUIPMENT], record[LOG_MODS] | mods
    defense = agility // 2 + tables["armors"][(equipment >> 2) & 7] + tables["shields"][equipment & 3] + (2 if mods & DRAGON_SCALE else 0)
    return {"level": level, "strength": strength, "agility": agility, "max_hp": max_hp, "max_mp": max_mp,
            "attack": min(255, strength + tables["weapons"][equipment >> 5]), "defense": min(255, defense), "equipment": equipment,
            "keys": record[LOG_KEYS], "herbs": record[LOG_HERBS], "mods": mods, "spells": spells | (mods & 0x03) << 8, "exp": exp,
            "gold": record[2] | record[3] << 8, "items": _bag(record[LOG_BAG:LOG_BAG + 4])}


def _dq456_rules(game):
    """{an adventure's id (saves): the rules' file of the adventure its log holds} of a game of the dq456 port, the log written last at the end."""
    out = {}
    for mode, n, f in sorted(_dq456_logs(game), key=lambda log: log[2].stat().st_mtime):
        uid = _dq456_uid(str(f), f.stat().st_mtime, game)
        if uid is not None:
            out[_dq456_id(mode, n)] = _dq456_saves(game, mode) / "rules" / f"{uid:08x}.json"
    return out


def _rules(platform, game, adventure):
    """The port's rules of an adventure (its ID): data/savestates/<ROM name>/rules/<ID>.json (the dq456 port's: _dq456_rules), or {}."""
    if f"{platform}/{game}" in DQ456_PROGRESS:
        f = _dq456_rules(game).get(adventure)
        data = _json(f) if f else None
        return data if isinstance(data, dict) else {}
    name = _rom_name(f"{platform}/{game}") if f"{platform}/{game}" in GAMES else None
    if not name or not isinstance(adventure, str) or not adventure.isalnum():
        return {}
    data = _json(DW_DATA / "savestates" / name / "rules" / f"{adventure}.json")
    return data if isinstance(data, dict) else {}


def _normal(platform, game, adventure):
    """An adventure of the normal game (its rules: begun there)."""
    return _rules(platform, game, adventure).get("mode") == "normal"


def last_adventure(platform, game):
    """(id, its record: what it did, the port's game_rules.py "achievements") of the adventure played last (its rules' file
    written last), or (None, {}); the dq456 port's: the id of the log that holds it, if any (saves)."""
    key, logs = f"{platform}/{game}", {}
    if key in DQ456_PROGRESS:
        folders, logs = [_dq456_saves(game, mode) / "rules" for mode in BONUS_MODES], {f: i for i, f in _dq456_rules(game).items()}
        shown = {_dq456_id(mode, x): _dq456_id(mode, k) for mode, n, k, _ in _dq456_shown(game) for x in (n, k)}
        logs = {f: shown.get(i, i) for f, i in logs.items()}      # (the log as the menus show it)
    else:
        name = _rom_name(key) if key in GAMES else None
        folders = [DW_DATA / "savestates" / name / "rules"] if name else []
    try:
        files = sorted((f for folder in folders for f in folder.glob("*.json") if f.stem.isalnum()), key=lambda f: f.stat().st_mtime, reverse=True)
    except OSError:
        files = []
    for f in files:
        doc = _json(f)
        record = doc.get("achievements") if isinstance(doc, dict) else None
        if isinstance(record, dict) and doc.get("mode") != "normal":
            return logs.get(f, f.stem), record
    return None, {}


def cheated(platform, game, adventure):
    """A cheat used in the adventure `adventure`."""
    return bool(_rules(platform, game, adventure).get("cheated"))




def speedruns(platform, game):
    """The timed adventures of a game (the ports' speedrun.py, in their rules' files): [{id, hero, started, time,
    end (seconds; none: not reached), broken: [the rules broken], mode: "enhanced" or "normal" (the game it was played in), saved_at,
    moments: [{name, time (seconds)}] (its key moments, as they came)}], the newest first; None for a game no port times."""
    key = f"{platform}/{game}"
    if key in GAMES:
        name = _rom_name(key)
        folders = [DW_DATA / "savestates" / name / "rules"] if name else []
    elif key in DQ456_TIMED:
        folders = [_dq456_saves(game, mode) / "rules" for mode in MODES]          # (each mode its rules)
    else:
        return None
    runs = []
    seconds = lambda v: float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else None      # noqa: E731
    for path in [p for folder in folders if folder.is_dir() for p in sorted(folder.glob("*.json"))]:
        rules = _json(path) or {}
        run = rules.get("speedrun")
        if not isinstance(run, dict) or seconds(run.get("time")) is None or run.get("abandoned"):      # (given up: no time)
            continue
        one = {"id": path.stem, "hero": str(run.get("hero") or ""), "started": str(run.get("started") or ""), "time": seconds(run["time"]),
               "end": seconds(run.get("end")), "broken": [str(x) for x in run.get("broken") or [] if isinstance(x, str)],
               "mode": "normal" if rules.get("mode") == "normal" else "enhanced", "saved_at": seconds(run.get("saved_at"))}
        moments = run.get("moments") if isinstance(run.get("moments"), dict) else {}
        one["moments"] = sorted(({"name": str(m.get("name") or n), "time": seconds(m.get("time"))} for n, m in moments.items()
                                 if isinstance(m, dict) and seconds(m.get("time")) is not None), key=lambda m: m["time"])
        runs.append(one)
    runs.sort(key=lambda r: r["started"], reverse=True)
    return runs


PLAY_TIME_FILES = {"nes/dq1": "play_time.json", "famicom/dq1": "play_time-ja.json"}     # (the port's: dw_pc/paths.py)


def _resume(game, mode):
    """The newest save of a game of the dq456 port in a game mode, to go on from it at once (its launcher's --slot): {slot (1 to 5), hero, chapter
    (DQ IV) or none, time}, or None."""
    files = [(f.stat().st_mtime, n, f) for n in range(1, 6) for f in [_dq456_saves(game, mode) / f"data{n}.dat"] if f.is_file()]
    for mtime, n, f in sorted(files, reverse=True):
        if _dq456_uid(str(f), mtime, game) is None:              # (not a log the game would load)
            continue
        if game == "dq4":
            from . import maps4
            state = maps4.log(str(f), mtime) or {}
            return {"slot": n, "hero": state.get("hero"), "chapter": state.get("chapter"), "time": mtime}
        return {"slot": n, "hero": _dq456_hero(str(f), mtime, game), "chapter": None, "time": mtime}
    return None


def play_options(platform, game):
    """The Play tab's choices of a game a port plays and times: {mode: "enhanced" or "normal", speedrun: its option
    (of either mode, its new adventures timed), key: the mode whose saves are played (MODES), best: {mode: the fastest run over
    within the rules (seconds) or none}, runs: its timed adventures (speedruns), timed: the speedrun option is the game's (not yet DQ V's and VI's), played: the port's running time
    (seconds, every session) or none, resume: its newest save (_resume) or none}; None for another game. The dq456
    port: one settings file for its three games (their mode and timer together), its running time in data/saves/<game>/play_time.json."""
    key = f"{platform}/{game}"
    if key not in GAMES and key not in DQ456_PROGRESS:
        return None
    from . import ports
    port = ports._read(ports._port(key)[2])
    best = {}
    runs = speedruns(platform, game) or []
    for run in runs:
        if run["end"] is not None and not run["broken"] and (best.get(run["mode"]) is None or run["end"] < best[run["mode"]]):
            best[run["mode"]] = run["end"]
    if key in GAMES:
        played = (_json(DW_DATA / PLAY_TIME_FILES[key]) or {}).get("seconds")
        mode, speedrun = ports._get(port, "play.mode"), ports._get(port, "play.speedrun")
    else:
        played = (_json(DQ456_DATA / "saves" / game / "play_time.json") or {}).get("seconds")
        mode, speedrun = port.get("play_mode"), port.get("play_speedrun")
    mode, speedrun = ("normal", True) if mode == "speedrun" else ("normal" if mode == "normal" else "enhanced", speedrun is True)   # (the speedrun mode until 2026-12-07)
    timed = key in GAMES or key in DQ456_TIMED
    speedrun = speedrun and timed
    played_mode = mode + ("_speedrun" if speedrun else "")
    return {"mode": mode, "speedrun": speedrun, "timed": timed, "key": played_mode, "resume": _resume(game, played_mode) if key in DQ456_PROGRESS else None,
            "best": {m: best.get(m) for m in ("enhanced", "normal")}, "runs": runs,
            "played": float(played) if isinstance(played, (int, float)) and not isinstance(played, bool) else None}


def _hero_tables(key):
    try:
        from . import gallery
        return gallery._read(*key.split("/"))[1]["battle"]["hero"]
    except Exception:                                              # (no ROM to read them from: no hero for the logs)
        return None


def _from_state(doc, japanese=False):
    ram, cart = doc["ram"], doc["cart"]
    return {"map": ram[MAP_NUMBER], "x": ram[CHAR_X], "y": ram[CHAR_Y], "dir": "down" if japanese else DIRECTIONS[cart[CHAR_DIRECTION] & 3],
            "look": _look(ram[RAM_EQUIPMENT], ram[RAM_PLAYER]), "story": _done(_flags(ram[RAM_MODS], ram[RAM_PLAYER], ram[RAM_STORY]))}


def _explored(platform, game, adventure, flags, states, jp):
    """What an adventure explored and opened (the hub's maps show a save's): {maps: [numbers], world:
    base64 of its overworld's squares or "", doors, chests: [[map, x, y]]}: its record (the port's, its rules' file), and what its
    logs' flags and savestates show (an adventure played before the port kept it)."""
    record = (_rules(platform, game, adventure).get("achievements") or {})
    got = record.get("explored") if isinstance(record.get("explored"), dict) else {}
    opened = record.get("opened") if isinstance(record.get("opened"), dict) else {}
    maps = {n for n in got.get("maps", ()) if isinstance(n, int)}
    places = lambda k: {tuple(c) for c in opened.get(k, ()) if isinstance(c, list) and len(c) == 3 and all(isinstance(n, int) for n in c)}   # noqa: E731
    doors, chests = places("doors"), places("chests")
    world = bytearray(WORLD * WORLD // 8)
    try:
        given = base64.b64decode(got.get("world") or "")
    except (ValueError, TypeError):
        given = b""
    if len(given) == len(world):
        world[:] = given
    for f in flags:
        for byte, bit, numbers in ENTERED:
            if f[byte] & bit:
                maps.update(numbers)
    for doc in states:
        ram = doc["ram"]
        if not ram[MAP_NUMBER]:
            continue
        maps.add(ram[MAP_NUMBER])
        if ram[MAP_NUMBER] == OVERWORLD:
            _see(world, ram[CHAR_X], ram[CHAR_Y])
        where = ram if jp else doc["cart"]
        for found, at in ((doors, DOORS_JP if jp else DOORS), (chests, TREASURES_JP if jp else TREASURES)):
            found.update((ram[MAP_NUMBER], where[i], where[i + 1]) for i in range(at, at + 16, 2) if where[i] or where[i + 1])
    return {"maps": sorted(maps), "world": base64.b64encode(bytes(world)).decode() if any(world) else "",
            "doors": sorted(map(list, doors)), "chests": sorted(map(list, chests))}


def _story(platform, game, adventure):
    """The triggers an adventure made (its save or a savestate, the most advanced; a savestate deleted
    takes nothing away): its saves' and what its record noted (the port's, every flag it ever set)."""
    record = _rules(platform, game, adventure["id"]).get("achievements") or {}
    noted = (record.get("facts") or {}).get("flags") if isinstance(record.get("facts"), dict) else None
    made = {t for s in adventure["saves"] if s.get("state") for t in s["state"].get("story", ())}
    if isinstance(noted, dict):
        made.update(_done(_flags(*(noted.get(k) if isinstance(noted.get(k), int) else 0 for k in ("mods", "player", "story")))))
    return sorted(made)


def _randomized(platform, game, adventure, lang):
    """What the adventure's randomizer changed on its maps (hub/gallery.py randomized), or none."""
    try:
        from . import gallery
        return gallery.randomized(platform, game, _rules(platform, game, adventure).get("randomizer"), lang) or None
    except Exception:                                              # (no ROM to read the tables from)
        return None


def saves(platform, game, lang="en-us"):
    """The adventures and their saves, for the maps and the battles: {adventures: [{id, log (1 to 3, or none: no log holds it
    any more), hero, cheated, saves: [{id: "king" or "slot<N>", time (seconds since 1970, or none), picture (a data URL, or
    none), state: {map (the game's number), x, y, dir, look, story: [the triggers made]}, hero (hero_of_state, hero_of_log; or
    none)}], explored: what it explored and opened (_explored), randomized: what its randomizer changed on the maps (named in
    `lang`) or none}], latest: [adventure id, save id] of the most recent save, or none}."""
    key = f"{platform}/{game}"
    if key in DQ456_PROGRESS:                                    # (DQ IV-VI: their adventure logs, the port's data<n>.dat; DQ IV: the hub's battles start from one)
        shown = _dq456_shown(game)
        out = [{"id": _dq456_id(mode, k), "log": n, "mode": mode, "hero": None, "cheated": _dq456_cheated(game, mode, f),
                "saves": [{"id": f"slot{k}", "time": f.stat().st_mtime, "picture": None, "state": None, "hero": None}]}
               for mode, n, k, f in shown]
        if key == "mobile/dq4":                                  # (its maps: where each party is, hub/maps4.py)
            from . import maps4
            for a, (mode, n, k, f) in zip(out, shown):
                state = a["saves"][0]["state"] = maps4.log(str(f), f.stat().st_mtime)
                a.update(hero=state["hero"] if state else None, explored=maps4.explored(_rules(platform, game, a["id"]).get("achievements"), state))
        else:                                                    # (DQ V, VI: their hero's name, the adventure's in the menus)
            for a, (mode, n, k, f) in zip(out, shown):
                a["hero"] = _dq456_hero(str(f), f.stat().st_mtime, game)
        latest = max(out, key=lambda a: a["saves"][0]["time"]) if out else None
        return {"adventures": out, "latest": [latest["id"], latest["id"]] if latest else None}
    if key not in GAMES:
        return None
    sources.dw_port()
    from dw_pc import adventures as ADV, japanese as JA
    jp = key == JAPANESE
    text = JA.hero_text if jp else ADV.hero_text
    name = _rom_name(key)
    out, by, tables = [], {}, None
    logs = [(mode, n, record) for mode in BONUS_MODES for n, record in sorted(_logs(_battery(key, mode)).items())]
    for mode, n, record in logs:
        known = (_json(DW_DATA / "savestates" / name / ("logs.json" if mode == "enhanced" else f"logs-{mode}.json")) or {}).get("logs", {})
        entry = known.get(str(n + 1)) if isinstance(known, dict) and isinstance(known.get(str(n + 1)), dict) else {}
        hero = ADV.hero(record)
        ident = entry.get("game") if entry.get("name") == hero and ADV.ID.fullmatch(str(entry.get("game"))) else ("" if mode == "enhanced" else mode + ".") + f"log{n + 1}"
        f = _flags(record[LOG_MODS], record[LOG_PLAYER], record[LOG_STORY])
        king = {"id": "king", "time": entry.get("saved") if isinstance(entry.get("saved"), (int, float)) else None, "picture": None,
                "state": dict(START, dir="down" if jp else START["dir"], look=_look(record[LOG_EQUIPMENT], record[LOG_PLAYER]), story=_done(f)),
                "_flags": f}
        adventure = by.get(ident)
        if adventure:                                              # (a log copied: the same adventure)
            continue
        tables = tables or _hero_tables(key)
        king["hero"] = hero_of_log(record, tables) if tables else None
        adventure = by[ident] = {"id": ident, "log": n + 1, "mode": mode, "hero": text(hero), "cheated": cheated(platform, game, ident), "saves": [king]}
        out.append(adventure)
    for ident, slot, doc in _states(key):
        if not doc["ram"][MAP_NUMBER] or _normal(platform, game, ident):
            continue
        adventure = by.get(ident)
        if not adventure:
            start = 0x48                                         # (CurrentGameDat: the adventure played, its hero's name)
            hero = doc["ram"][NAME_JP:NAME_JP + 4].hex() if jp else ADV.hero(doc["cart"][start:start + 32])
            adventure = by[ident] = {"id": ident, "log": None, "mode": None, "hero": text(hero), "cheated": cheated(platform, game, ident), "saves": []}
            out.append(adventure)
        picture = "data:image/png;base64," + base64.b64encode(doc["thumbnail"]).decode() if doc["thumbnail"] else None
        adventure["saves"].append({"id": f"slot{slot}", "time": doc["time"], "picture": picture, "state": _from_state(doc, jp),
                                   "hero": hero_of_state(doc["ram"])})
    states = {}
    for ident, _, doc in _states(key):
        states.setdefault(ident, []).append(doc)
    for adventure in out:
        flags = [s.pop("_flags") for s in adventure["saves"] if "_flags" in s]
        adventure["explored"] = _explored(platform, game, adventure["id"], flags, states.get(adventure["id"], []), jp)
        adventure["story"] = _story(platform, game, adventure)
        adventure["randomized"] = _randomized(platform, game, adventure["id"], lang)
    timed = [(s["time"], a["id"], s["id"]) for a in out for s in a["saves"] if isinstance(s["time"], (int, float))]
    latest = max(timed)[1:] if timed else ([out[0]["id"], out[0]["saves"][0]["id"]] if out and out[0]["saves"] else None)
    return {"adventures": out, "latest": list(latest) if latest else None}


# --- what the player has looked at in the hub (what is new shown as new, until seen or "everything
# discovered"): data/progress/<platform>.<game>.json, the hub's own (data: sources.DATA) ---
VIEWED_KINDS = ("enemies", "musics", "sounds", "achievements")


def _hub_file(platform, game):
    return sources.DATA / "progress" / f"{platform}.{game}.json"


def _hub(platform, game):
    data = _json(_hub_file(platform, game)) or {}
    viewed = data.get("viewed") if isinstance(data.get("viewed"), dict) else {}
    data["viewed"] = {k: sorted({n for n in viewed.get(k, ()) if isinstance(n, (int, str))}, key=str) for k in VIEWED_KINDS}
    return data


def _hub_write(platform, game, data):
    path = _hub_file(platform, game)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(data, ensure_ascii=False, indent=1), "utf-8")
    import os
    os.replace(temporary, path)


def viewed(platform, game):
    """{kind: [what was looked at]} (VIEWED_KINDS)."""
    return _hub(platform, game)["viewed"]


def view(platform, game, kind, ids):
    """Notes `ids` (numbers or names) of `kind` as looked at; ids None: everything that is new now, of every kind."""
    data = _hub(platform, game)
    if ids is None:
        now = seen(platform, game) or {}
        for k in VIEWED_KINDS:
            data["viewed"][k] = sorted(set(data["viewed"][k]) | set(now.get(k, ())), key=str)
    elif kind in VIEWED_KINDS:
        data["viewed"][kind] = sorted(set(data["viewed"][kind]) | {n for n in ids if isinstance(n, (int, str))}, key=str)
    _hub_write(platform, game, data)
    return data["viewed"]

