"""What the player has seen of a game, and the state of its saves (the gallery becomes a part of bonuses
unlocked by playing; its maps as the latest save shows them). Dragon Warrior, and Dragon Quest (Famicom: the same port, a
game of its own: its own files, written as the US game's), from the port's files (data/saves/nes/dq1, data/saves/famicom/dq1), only read:
- data/progress.json (Dragon Quest: data/progress-ja.json), written by the port as it is played (ports/dw/progress.py): the enemies
  met, the maps entered, the squares of the overworld seen, the musics and sound effects heard, the doors and chests opened;
- the saves themselves, for what they show even when the port did not see it (a save made elsewhere, or before the port noted
  anything): the adventure logs of the battery save (data/saves/<ROM name>.sav: the story's flags, the bosses defeated) and the
  savestates of each adventure (data/savestates/<ROM name>/<ID>/slot<N>.dwstate: the map and the square where it was made).

What the saves show, for the maps (names of the community disassembly: the maps as everything played left
them, whichever save, the hero where the latest save has him): an adventure log holds no place (the game always starts again
before the king: the throne room, as a new quest), its equipment (EqippedItems: the hero's look) and its flags (ModsnSpells: the
rainbow bridge, the passage behind the Dragonlord's throne; PlayerFlags: Gwaelin carried, brought back; StoryFlags: the
Dragonlord defeated); a savestate holds the whole console: the map, the hero's square and the way he faces, the flags, the doors
opened and the chests taken on its map. Dragon Quest: the same zero page; its logs are the port's (ports/dw/japanese.py: the US
game's layout), its heroes' names in kana, its doors and chests in the zero page, its hero always facing down.
"""

import base64
import functools
import hashlib
import json
import os
import struct
import zlib
from pathlib import Path

from translation import sources

ROOT = Path(__file__).resolve().parents[1]
SAVES = sources.DATA / "saves"              # each game its folder, <platform>/<game>: its saves, what was seen of it (progress.json)
GAMES = ("nes/dq1", "famicom/dq1")
DQ456_PROGRESS = ("mobile/dq4", "mobile/dq5", "mobile/dq6")     # the games the dq456 port notes what was seen of (its core/progress.py)
DQ456_TIMED = DQ456_PROGRESS                                  # those it times (its core/speedrun.py GAMES)
JAPANESE = "famicom/dq1"
# One game on two machines, each with its own saves: Dragon Warrior (NES) and Dragon Quest (Famicom). What is known, done or shown in one is in the other (app.js TWIN); what the hub keeps of them is in the first's file
TWIN = {"famicom/dq1": "nes/dq1", "nes/dq1": "famicom/dq1"}
DOORS_JP, TREASURES_JP, NAME_JP = 0x1A, 0x2A, 0xB5     # (Dragon Quest: ports/dw/versions.py DOORS_AND_CHESTS_JP; its hero's 4 letters)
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


def port_file(key):
    """The port's file of what was seen of a game."""
    return SAVES / key / "progress.json"


def port_data(key):
    """What the port noted of a game, both machines' together (ports/dw/achievements.py together), or {}."""
    data = _json(port_file(key)) or {}
    other = _json(port_file(TWIN[key])) if key in TWIN else None
    if not other:
        return data
    from . import bonus
    return bonus.achievements(key).together(data, other)


def since(key):
    """The mark of a game's last reset: nothing its saves held then counts any more, only what is discovered since (the ports' progress.py `strict`); None: never reset."""
    data = _json(port_file(key)) or {}
    return data.get("reset") if data.get("strict") is True else None


def _record(key, got):
    """What an adventure did itself as its port noted it (its rules' "achievements"); of one not played since the last reset, its seeds alone."""
    got, mark = got if isinstance(got, dict) else {}, since(key)
    return got if mark is None or got.get("reset") == mark else {"maps": [], **{k: got[k] for k in ("seeds", "seeds_since") if k in got}}


def record(platform, game, adventure):
    return _record(f"{platform}/{game}", _rules(platform, game, adventure).get("achievements"))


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
    """A savestate's document (ports/dw/savestates.py: JSON compressed with zlib, bytes as {"bytes": base64}), or None."""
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


def battery_file(key, mode):
    """The battery save of Dragon Warrior or Dragon Quest in a game mode, or None without its ROM."""
    name = _rom_name(key)
    return SAVES / key / ("" if mode == "enhanced" else mode) / f"{name}.sav" if name else None


def _dq456_saves(game, mode):
    return SAVES / "mobile" / game / ("" if mode == "enhanced" else mode)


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
        if n <= 3 and uid(f) is not None:                   # (none: an empty bank)
            autos = [(k, g) for m, k, g in logs if m == mode and k > 3 and uid(g) is not None and uid(g) == uid(f)]
            out.append((mode, n, *max(autos, key=lambda x: x[1].stat().st_mtime, default=(n, f))))
    return out


def _dq456_id(mode, n):
    return ("" if mode == "enhanced" else mode + ".") + f"slot{n}"


@functools.lru_cache(maxsize=64)
def _dq456_uid(path, mtime, game):
    """The adventure's ID in a log of the dq456 port (its persistence/logfile_format.py), or None; read once."""
    from ports.dq456.persistence import logfile_format
    try:
        return logfile_format.game_uid(Path(path).read_bytes(), game)
    except (OSError, ValueError):
        return None


DQ456_HERO = {"dq5": 0x478, "dq6": 0x468}      # (the hero's name in a log's plain text, his PlayerData's; DQ IV's: hub/maps4.py log)


@functools.lru_cache(maxsize=64)
def _dq456_hero(path, mtime, game):
    """The hero's name in an adventure log of DQ V or VI, or None (an empty bank, a file not read); read once."""
    from ports.dq456.persistence import logfile_format as L
    try:
        plain = L.decrypt(Path(path).read_bytes())
    except OSError:
        return None
    if struct.unpack_from("<I", plain, L.FORMATS[game].header)[0] != L.MAGIC1:
        return None
    return plain[DQ456_HERO[game]:DQ456_HERO[game] + 32].split(b"\0")[0].decode("utf-8", "replace").strip() or None


def _battery(key, mode="enhanced"):
    name = _rom_name(key)
    try:
        cart = battery_file(key, mode).read_bytes() if name else b""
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
    base = SAVES / key / "savestates" / name if name else None
    if not base or not base.is_dir():
        return out
    for folder in sorted(p for p in base.iterdir() if p.is_dir()):
        for slot in range(1, 10):
            doc = _state(folder / f"slot{slot}.dwstate")
            if doc:
                out.append((folder.name, slot, doc))
    return out


def stamp(platform, game, alone=False):
    """A mark of the port's files of a game: what it notes, its battery save, its adventures' logs, savestates and rules (another
    mark: something was played or saved; the hub follows it at once). None for a game nothing notes."""
    key, dq456 = f"{platform}/{game}", f"{platform}/{game}" in DQ456_PROGRESS
    if key not in GAMES and not dq456:
        return None
    if key in TWIN and not alone:
        return "".join(stamp(*k.split("/"), alone=True) for k in (key, TWIN[key]))
    name, marks = None if dq456 else _rom_name(key), []
    logs = [f for _, _, f in _dq456_logs(game)] if dq456 else [battery_file(key, mode) for mode in MODES] if name else []
    for path in [port_file(key)] + logs:
        try:
            st = path.stat()
            marks.append((st.st_mtime_ns, st.st_size))
        except OSError:
            marks.append(None)
    base = SAVES / key / "savestates" / name if name else None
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


def _both(a, b):
    """What was seen on either machine (seen)."""
    known = lambda x, y: sorted({*map(_still, x), *map(_still, y)}, key=lambda v: (isinstance(v, str), v))      # noqa: E731
    worlds = [base64.b64decode(x["world"]) or bytes(WORLD * WORLD // 8) for x in (a, b)]
    world = bytes(x | y for x, y in zip(*worlds))
    return {**{k: [list(v) if isinstance(v, tuple) else v for v in known(a[k], b[k])] for k in a if isinstance(a[k], list)}, "world": base64.b64encode(world).decode() if any(world) else "",
            "members": {n: max(a["members"].get(n, 0), b["members"].get(n, 0)) for n in {**a["members"], **b["members"]}}}


_still = lambda v: tuple(v) if isinstance(v, list) else v      # noqa: E731


def seen(platform, game, alone=False):
    """{enemies, maps, musics, sounds: [numbers of the game], members: {who joined the party (hub/allies.py): the highest level reached}, skills: [the actions learnt], jobs: [the vocations mastered, 0: someone has one], had: [those someone has had] (DQ IV-VI), chests, doors: [[map, x, y]] opened, story: [the triggers ever
    made, whichever adventure, deleted or not], world: base64 of the overworld's squares discovered (a bit each) or "",
    achievements: [unlocked]}: what the port noted, and what the saves show. None for a game nothing
    notes. A game on two machines (TWIN): what was seen on either (alone: on this one)."""
    key = f"{platform}/{game}"
    if key in DQ456_PROGRESS:                                    # (DQ IV-VI: the dq456 port's progress.json; their maps by name, their sounds by their own numbers)
        from . import allies
        data = _json(port_file(key)) or {}
        ints = lambda k: sorted({n for n in data.get(k, ()) if isinstance(n, int) and not isinstance(n, bool)})      # noqa: E731
        done = data.get("achievements") if isinstance(data.get("achievements"), dict) else {}
        facts = data.get("facts") if isinstance(data.get("facts"), dict) else {}
        events = [e.split(".") for e in facts.get("events", ()) if isinstance(e, str)]
        number = lambda what: {int(e[1]) for e in events if len(e) == 2 and e[0] in what and e[1].isdigit()}      # noqa: E731
        levels, members = facts.get("levels") if isinstance(facts.get("levels"), dict) else {}, {}
        for n in facts.get("joined", ()):
            if isinstance(n, int) and not isinstance(n, bool):
                who = str(allies.member(key, n))
                members[who] = max(members.get(who, 1), levels.get(str(n), 1))
        for kind in number(("kind",)):                           # (DQ V's monsters recruited, those at the monster keeper's too)
            members.setdefault(str(allies.FIRST_RECRUIT + kind), 1)
        return {"enemies": ints("enemies"), "maps": sorted({m for m in data.get("maps", ()) if isinstance(m, str)}), "musics": ints("musics"),
                "sounds": ints("sounds"), "chests": [], "doors": [], "story": [], "world": "", "achievements": sorted(done), "sound_base": 0,
                "items": sorted({n for n in facts.get("owned", ()) if isinstance(n, int) and not isinstance(n, bool)}),
                "drops": sorted({n for n in facts.get("dropped", ()) if isinstance(n, int) and not isinstance(n, bool)}),
                "members": members, "skills": sorted(number(("spell", "skill"))), "jobs": sorted(number(("job",)) | ({0} if "vocation" in facts.get("events", ()) else set())), "had": sorted(number(("had",)))}
    if key not in GAMES:
        return None                                              # (nothing noted of it: all of it open)
    if not alone:
        return _both(seen(platform, game, True), seen(*TWIN[key].split("/"), True))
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
    told = since(key) is None                                     # (after a reset: nothing of what the saves show)
    logs = [r for mode in BONUS_MODES for r in _logs(_battery(key, mode)).values()] if told else []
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
    for ident, _, doc in _states(key) if told else ():
        if _normal(platform, game, ident):
            continue
        ram = doc["ram"]
        flags.append(_flags(ram[RAM_MODS], ram[RAM_PLAYER], ram[RAM_STORY]))
        items |= _items(ram[RAM_EQUIPMENT], ram[RAM_KEYS], ram[RAM_HERBS], ram[RAM_BAG:RAM_BAG + 4])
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
            "achievements": sorted(unlocked), "items": sorted(items), "members": {"1": max(1, facts.get("level") if isinstance(facts.get("level"), int) else 1)} if maps else {}, "skills": [], "jobs": [], "had": []}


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
    """The port's "owned" fact (ports/dw/progress.py: weapon.N, armor.N, shield.N, herb, key, item.N) -> its item, else None."""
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


# the bag and the keys of a save: a savestate's RAM (the same zero page in both versions), a log's 32 bytes (LoadSavedData)
RAM_KEYS, RAM_HERBS, RAM_BAG = 0xBF, 0xC0, 0xC1
LOG_BAG, LOG_KEYS, LOG_HERBS, LOG_NOW = 4, 8, 9, 23             # (its HP and MP)


def _bag(four):
    return [n for b in four for n in (b & 0x0F, b >> 4) if n]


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
    data = _json(SAVES / platform / game / "savestates" / name / "rules" / f"{adventure}.json")
    return data if isinstance(data, dict) else {}


def adventures(platform, game):
    """The ids of the adventures of the enhanced game the port notes."""
    key = f"{platform}/{game}"
    if key in DQ456_PROGRESS:
        return [i for i in _dq456_rules(game) if not _normal(platform, game, i)]
    name = _rom_name(key) if key in GAMES else None
    return [f.stem for f in (SAVES / key / "savestates" / name / "rules").glob("*.json") if f.stem.isalnum() and not _normal(platform, game, f.stem)] if name else []


def _normal(platform, game, adventure):
    """An adventure of the normal game (its rules: begun there)."""
    return _rules(platform, game, adventure).get("mode") == "normal"


def last_adventure(platform, game):
    """(id, its record: what it did, the port's game_rules.py "achievements") of the adventure played last (its rules'
    file written last, one that did nothing left out), or (None, {}); the dq456 port's: the id of the log that holds it,
    if any (saves), and with nothing noted of any, the log written last."""
    key, logs, newest = f"{platform}/{game}", {}, None
    if key in DQ456_PROGRESS:
        folders, logs, kept = [_dq456_saves(game, mode) / "rules" for mode in BONUS_MODES], {f: i for i, f in _dq456_rules(game).items()}, _dq456_shown(game)
        shown = {_dq456_id(mode, x): _dq456_id(mode, k) for mode, n, k, _ in kept for x in (n, k)}
        logs = {f: shown.get(i, i) for f, i in logs.items()}      # (the log as the menus show it)
        newest = max(((f.stat().st_mtime, _dq456_id(mode, k)) for mode, _, k, f in kept), default=(0, None))[1]
    else:
        name = _rom_name(key) if key in GAMES else None
        folders = [SAVES / key / "savestates" / name / "rules"] if name else []
    try:
        files = sorted((f for folder in folders for f in folder.glob("*.json") if f.stem.isalnum()), key=lambda f: f.stat().st_mtime, reverse=True)
    except OSError:
        files = []
    for f in files:
        doc = _json(f) or {}
        kept = _record(key, doc.get("achievements"))
        if doc.get("mode") != "normal" and isinstance(kept.get("facts"), dict) and any(kept["facts"].values()):
            return logs.get(f, f.stem), kept
    return newest, {}


def speedruns(platform, game):
    """The timed adventures of a game (the ports' speedrun.py, in their rules' files): [{id, hero, started, time,
    end (seconds; none: not reached), broken: [the rules broken], mode: "enhanced" or "normal" (the game it was played in), saved_at,
    moments: [{name, time (seconds)}] (its key moments, as they came)}], the newest first; None for a game no port times."""
    key = f"{platform}/{game}"
    if key in GAMES:
        name = _rom_name(key)
        folders = [SAVES / key / "savestates" / name / "rules"] if name else []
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


def _resume(game, mode):
    """The newest save of a game of the dq456 port in a game mode, to go on from it at once (its launcher's --slot): {slot (1 to 5), hero, chapter
    (DQ IV) or none, time}, or None."""
    files = [(f.stat().st_mtime, n, f) for n in range(1, 6) for f in [_dq456_saves(game, mode) / f"data{n}.dat"] if f.is_file()]
    for mtime, n, f in sorted(files, reverse=True):
        if _dq456_uid(str(f), mtime, game) is None:              # (not a log the game would load)
            continue
        if game == "dq4":
            from . import maps4
            state = maps4.log("mobile/dq4", str(f), mtime) or {}
            return {"slot": n, "hero": state.get("hero"), "chapter": state.get("chapter"), "time": mtime}
        return {"slot": n, "hero": _dq456_hero(str(f), mtime, game), "chapter": None, "time": mtime}
    return None


def play_options(platform, game):
    """The Play tab's choices of a game a port plays and times: {mode: "enhanced" or "normal", speedrun: its option
    (of either mode, its new adventures timed), key: the mode whose saves are played (MODES), best: {mode: the fastest run over
    within the rules (seconds) or none}, runs: its timed adventures (speedruns), timed: the speedrun option is the game's (not yet DQ V's and VI's), played: the port's running time
    (seconds, every session) or none, resume: its newest save (_resume) or none}; None for another game. The dq456
    port: one settings file for its three games (their mode and timer together), its running time in its game's play_time.json."""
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
    played = (_json(SAVES / key / "play_time.json") or {}).get("seconds")
    if key in GAMES:
        mode, speedrun = ports._get(port, "play.mode"), ports._get(port, "play.speedrun")
    else:
        mode, speedrun = port.get("play_mode"), port.get("play_speedrun")
    mode, speedrun = ("normal", True) if mode == "speedrun" else ("normal" if mode == "normal" else "enhanced", speedrun is True)   # (the speedrun mode until 2026-12-07)
    timed = key in GAMES or key in DQ456_TIMED
    speedrun = speedrun and timed
    played_mode = mode + ("_speedrun" if speedrun else "")
    return {"mode": mode, "speedrun": speedrun, "timed": timed, "key": played_mode, "resume": _resume(game, played_mode) if key in DQ456_PROGRESS else None,
            "best": {m: best.get(m) for m in ("enhanced", "normal")}, "runs": runs,
            "played": float(played) if isinstance(played, (int, float)) and not isinstance(played, bool) else None}


def _from_state(doc, japanese=False):
    ram, cart = doc["ram"], doc["cart"]
    return {"map": ram[MAP_NUMBER], "x": ram[CHAR_X], "y": ram[CHAR_Y], "dir": "down" if japanese else DIRECTIONS[cart[CHAR_DIRECTION] & 3],
            "look": _look(ram[RAM_EQUIPMENT], ram[RAM_PLAYER]), "story": _done(_flags(ram[RAM_MODS], ram[RAM_PLAYER], ram[RAM_STORY]))}


def _explored(platform, game, adventure, flags, states, jp):
    """What an adventure explored and opened (the hub's maps show a save's): {maps: [numbers], world:
    base64 of its overworld's squares or "", doors, chests: [[map, x, y]]}: its record (the port's, its rules' file), and what its
    logs' flags and savestates show (an adventure played before the port kept it), nothing of these after a reset (`since`)."""
    kept, told = record(platform, game, adventure), since(f"{platform}/{game}") is None
    got = kept.get("explored") if isinstance(kept.get("explored"), dict) else {}
    opened = kept.get("opened") if isinstance(kept.get("opened"), dict) else {}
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
    for f in flags if told else ():
        for byte, bit, numbers in ENTERED:
            if f[byte] & bit:
                maps.update(numbers)
    for doc in states if told else ():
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
            "doors": sorted(map(list, doors)), "chests": sorted(map(list, chests)), "since": not told}


def _story(platform, game, adventure):
    """The triggers an adventure made (its save or a savestate, the most advanced; a savestate deleted
    takes nothing away): its saves' and what its record noted (the port's, every flag it ever set)."""
    kept = _rules(platform, game, adventure["id"]).get("achievements") or {}
    made = {t for s in adventure["saves"] if s.get("state") for t in s["state"].get("story", ())}
    for facts in (kept.get("facts"), kept.get("held")):      # (held: of before a reset)
        noted = facts.get("flags") if isinstance(facts, dict) else None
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
    """The adventures and their saves, for the maps: {adventures: [{id, log (1 to 3, or none: no log holds it
    any more), hero, saves: [{id: "king" or "slot<N>", time (seconds since 1970, or none), picture (a data URL, or
    none), state: {map (the game's number), x, y, dir, look, story: [the triggers made]}}], explored: what it explored and opened (_explored), randomized: what its randomizer changed on the maps (named in
    `lang`) or none}], latest: [adventure id, save id] of the most recent save, or none}."""
    key = f"{platform}/{game}"
    if key in DQ456_PROGRESS:                                    # (DQ IV-VI: their adventure logs, the port's data<n>.dat)
        shown = _dq456_shown(game)
        out = [{"id": _dq456_id(mode, k), "log": n, "mode": mode, "hero": None,
                "saves": [{"id": f"slot{k}", "time": f.stat().st_mtime, "picture": None, "state": None}]}
               for mode, n, k, f in shown]
        from . import maps4
        for a, (mode, n, k, f) in zip(out, shown):               # (its maps: where each party is, hub/maps4.py)
            state = a["saves"][0]["state"] = maps4.log(key, str(f), f.stat().st_mtime)
            a.update(hero=state["hero"] if state else None, explored={**maps4.explored(key, record(platform, game, a["id"]), state if since(key) is None else None), "since": since(key) is not None})
        latest = max(out, key=lambda a: a["saves"][0]["time"]) if out else None
        return {"adventures": out, "latest": [latest["id"], latest["id"]] if latest else None}
    if key not in GAMES:
        return None
    from ports.dw import adventures as ADV, japanese as JA
    jp = key == JAPANESE
    text = JA.hero_text if jp else ADV.hero_text
    name = _rom_name(key)
    out, by = [], {}
    logs = [(mode, n, held) for mode in BONUS_MODES for n, held in sorted(_logs(_battery(key, mode)).items())]
    for mode, n, held in logs:
        known = (_json(SAVES / key / "savestates" / name / ("logs.json" if mode == "enhanced" else f"logs-{mode}.json")) or {}).get("logs", {})
        entry = known.get(str(n + 1)) if isinstance(known, dict) and isinstance(known.get(str(n + 1)), dict) else {}
        hero = ADV.hero(held)
        ident = entry.get("game") if entry.get("name") == hero and ADV.ID.fullmatch(str(entry.get("game"))) else ("" if mode == "enhanced" else mode + ".") + f"log{n + 1}"
        f = _flags(held[LOG_MODS], held[LOG_PLAYER], held[LOG_STORY])
        king = {"id": "king", "time": entry.get("saved") if isinstance(entry.get("saved"), (int, float)) else None, "picture": None,
                "state": dict(START, dir="down" if jp else START["dir"], look=_look(held[LOG_EQUIPMENT], held[LOG_PLAYER]), story=_done(f)),
                "_flags": f}
        adventure = by.get(ident)
        if adventure:                                              # (a log copied: the same adventure)
            continue
        adventure = by[ident] = {"id": ident, "log": n + 1, "mode": mode, "hero": text(hero), "saves": [king]}
        out.append(adventure)
    for ident, slot, doc in _states(key):
        if not doc["ram"][MAP_NUMBER] or _normal(platform, game, ident):
            continue
        adventure = by.get(ident)
        if not adventure:
            start = 0x48                                         # (CurrentGameDat: the adventure played, its hero's name)
            hero = doc["ram"][NAME_JP:NAME_JP + 4].hex() if jp else ADV.hero(doc["cart"][start:start + 32])
            adventure = by[ident] = {"id": ident, "log": None, "mode": None, "hero": text(hero), "saves": []}
            out.append(adventure)
        picture = "data:image/png;base64," + base64.b64encode(doc["thumbnail"]).decode() if doc["thumbnail"] else None
        adventure["saves"].append({"id": f"slot{slot}", "time": doc["time"], "picture": picture, "state": _from_state(doc, jp)})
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


# --- how an adventure stands: its party, its bag, what it beat (the Follow tab's parts, for the adventure chosen) ---
@functools.lru_cache(maxsize=8)
def _usual_names(key):
    """{a name the game itself gives a character, in any of its languages: the message it is}: what a log holds of one's name, in the language it was saved in."""
    from . import allies, sound_contexts
    keys = [k for m in allies.members(key) for k in (m["name"], *m["names"]) if k]
    return {name: k for x in sources.languages() for k, name in sound_contexts.game_names(key, x["code"], keys).items() if name}


def standing(platform, game, adventure, lang="en-us"):
    """How an adventure stands, as its log has it: {gold, members: {a companion of the gallery's (hub/allies.py): [{name: the one it was given, or none, level, exp, now: [its HP, its MP], stats: [strength, agility,
    resilience, wisdom, the last (luck, style), HP and MP at most], shown: those of its sheet (none: not in the party), seeds: what seeds gave to each, worn, has: items, knows: actions, face: where its
    face is (hub/allies.py face), waits: not in the party, job, jobs: DQ VI's (the port's core/map_state.py standing)}]}, bag: {an item: how
    many}, book: {a monster: [times beaten, times its item was obtained]}, or none where the game counts none}; None for an adventure without a log."""
    key = f"{platform}/{game}"
    if key in DQ456_PROGRESS:
        from . import allies, maps4, sound_contexts
        f = next((f for mode, _, k, f in _dq456_shown(game) if _dq456_id(mode, k) == adventure), None)
        if f is None:
            return None
        now = (str(f), f.stat().st_mtime_ns, f.stat().st_size, sources.code_mark("ports/dq456/core/map_state.py"))
        got = sources.kept(f"standing/{game}-{adventure}", now, lambda: maps4.ENGINES[key].ask({"log": str(f), "standing": True}))
        if not got:
            return None
        usual, members = _usual_names(key), {}
        here = sound_contexts.game_names(key, lang, sorted(set(usual.values())))
        icons = {m["n"]: m["icon"] for m in allies.members(key)}
        for m in [*got["party"], *({**m, "waits": True} for m in got["waits"])]:
            name, n = (m["name"] or "").strip(), allies.member(key, m["n"])
            if n in icons:                                   # (who follows without fighting, DQ IV's Rose: no companion)
                members.setdefault(str(n), []).append({**m, "name": here.get(usual.get(name)) or name or None, "face": allies.face(key, allies.first_face(key) + m["icon"] if "icon" in m else icons[n])})
        kept = record(platform, game, adventure)
        for m in (m for all_ in members.values() for m in all_):      # (what its seeds gave by then, as its port noted them: core/progress.py _seeds)
            m["seeds"] = [sum(x[3] for x in kept.get("seeds") or () if x[0] <= (got["played"] or 0) + 1 and x[1] == m["n"] and x[2] == i) for i in range(7)]
        return {"gold": got["gold"], "members": members, "bag": got["bag"], "book": got["book"], "seeds_since": kept.get("seeds_since")}
    if key not in GAMES:
        return None
    found = next((a for a in saves(platform, game)["adventures"] if a["id"] == adventure and a["log"]), None)
    log = found and _logs(_battery(key, found["mode"])).get(found["log"] - 1)
    if not log:
        return None
    from . import gallery
    rows = gallery.models(platform, game)["allies"][0]["rows"]
    exp, gold = struct.unpack_from("<2H", log)
    row, worn = max((x for x in rows if x[1] <= exp), key=lambda x: x[0]), sorted(_items(log[LOG_EQUIPMENT], 0, 0, bytes(4)))
    bag = {str(n): 1 for n in _items(0, 0, 0, log[LOG_BAG:LOG_BAG + 4])} | {k: v for k, v in (("17", log[LOG_HERBS]), ("18", log[LOG_KEYS])) if v}
    hero = {"name": found["hero"], "level": row[0], "exp": exp, "now": list(log[LOG_NOW:LOG_NOW + 2]), "stats": None, "worn": worn, "has": worn, "knows": []}
    return {"gold": gold, "members": {"1": [hero]}, "bag": bag, "book": None}


# --- what the player has looked at in the hub (what is new shown as new, until seen or "everything
# discovered"): data/progress/<platform>.<game>.json, the hub's own (data: sources.DATA) ---
VIEWED_KINDS = ("enemies", "musics", "sounds", "achievements")


def _hub_file(platform, game):
    platform = "nes" if f"{platform}/{game}" == JAPANESE else platform      # (the two machines' together)
    return sources.DATA / "progress" / f"{platform}.{game}.json"


def _hub(platform, game):
    data = _json(_hub_file(platform, game)) or {}
    old = f"{platform}/{game}" in TWIN and _json(sources.DATA / "progress" / f"{JAPANESE.replace('/', '.')}.json")      # (kept apart before 0.14.0: put with the other one's, then gone at the first write)
    if old:
        part = lambda x, k: x.get(k) if isinstance(x.get(k), dict) else {}      # noqa: E731
        rows = lambda x, k: x.get(k) if isinstance(x.get(k), list) else []      # noqa: E731
        both = lambda k, join: {n: join(part(data, k), part(old, k), n) for n in {**part(old, k), **part(data, k)}}      # noqa: E731
        data = {**old, **data, "viewed": both("viewed", lambda a, b, n: rows(a, n) + rows(b, n)), "quiz_scores": both("quiz_scores", lambda a, b, n: sorted((x for x in rows(a, n) + rows(b, n) if isinstance(x, list) and x), key=lambda x: -x[0])),
                "official": {**part(old, "official"), **part(data, "official")}}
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
    if f"{platform}/{game}" in TWIN:
        (sources.DATA / "progress" / f"{JAPANESE.replace('/', '.')}.json").unlink(missing_ok=True)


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

