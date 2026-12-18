"""Dragon Quest IV's part of the gallery (hub/gallery.py): its monsters, their battles' scenery, its places, items, boss fights, pictures, read from
the player's own files."""

import re, struct

from translation import sources


# --- Dragon Quest IV (mobile: all the game's resources in its Bonus, its monsters first;
# its Bestiary as Dragon Warrior's, each monster on its battle's scenery), from the player's files (read in
# libdq4core.so and the game files; the port draws them through the engine, its battle_scene.py):
# - a monster's graphic, by its own number: libdq4core.so's table DQ4_GRAPHICS, 4 bytes a row: its texture m<n> (none: 0 for
#   another number than 0), its animation file assets/monster/m<n>.dssa (GameMonsterData::getAnimationFileIndex);
# - the texture: datapack.unity3d's picture m<n> (256 x 256, the monster's pieces);
# - the animation file: "MonsterAnimation", 14 animations (from 0x20: offset from 0x90 and size; size 0: none; the first, at
#   rest), each a DSSA block: its cells and frames counted at 0x10, its cells from 0x20 (16 bytes: kind (0 a piece of the
#   texture, 1 the monster's own place, 2 points), 0, then y0, x0, y1, x1, the piece's middle y, x), 8 bytes, its frames'
#   table (8 bytes a frame: offset from the block, size), its frames ('FRAM', its number, its parts counted, 0; 16 bytes a
#   part: cell, flags (the low 4 bits: the kind of cell it shows; 0x10 mirrored left to right, 0x20 upside down, 0x40 a
#   piece of another texture: its effects), 0, its frame, x, y, scale x and y (4096: 1), rotation (radians x 4096, counterclockwise,
#   around the piece's middle),
#   opacity (31: opaque), order (the highest over)). The part of kind 1 moves the whole monster (its jumps: checked against
#   the engine's own vertices, a battle of the port). One frame an engine step (1/30 s);
# - its stats: param_monster_monster.dat (60 bytes a row after 4: its number, gold, experience, MP, HP, attack, defence,
#   agility, 16 bits each);
# - where it is met: libdq4core.so's tables DQ4_TABLES (the encounters' rows: 12 monsters from + 2, 1000 none, the special
#   party at + 26; the maps' rows of a row: param::MonsterMap, its row at + 0, its map at + 3; each map's battle scenery and
#   event one: param::FloorParam, at + 2, + 10, + 21; the world's rows: those of no map, the sea's those of
#   EncountSeaTile) and, for a boss, the map whose script starts its fight (DQ4_FIGHT_OPS, its row at + 8; the special
#   party's monsters: 6 bytes from + 2);
# - its battle's scenery: the port's own map (its cache, made from the APK), drawn at the battle camera's rest (the port's
#   camera.py: position, angle, field of view, the scenery's scale) on the DS's screen (DQ4_SCENE), the monster's feet at
#   DQ4_FEET (the monsters stand 9.95 units from the camera, a pixel of theirs a pixel of the screen); one for each time of
#   day (DQ4_TIMES: day, evening, night; the dawn has the night's). Without the port's cache: no scenery.
# Its name: the game's (b1002000, its number; hub/sound_contexts.py game_names); a boss: no indefinite article in its English
# name (a name of its own). The graphics without a name (parts of the last boss's forms) and those without an animation:
# not yet. shortcut: the effects of another texture (flag 0x40) are not drawn; their texture's choice still to read.
DQ456_GALLERY = ("mobile/dq4",)
DQ4_GRAPHICS = (0xC94F8, 326)
DQ4_TABLES = {"encount": (0xEA198, 256, 40, 168480), "monster_map": (0xED834, 201, 12, 636), "floor": (0xE297C, 544, 42, 256728),
              "special": (0xECB30, 128, 32, 73332), "sea": (0xFD019, 1, 256, 396)}
DQ4_FIGHT_OPS = (120, 136, 270, 356)
DQ4_ANIM_FIRST = 0xC9CDC                                    # MonsterAnim::getDataIndex: a monster's first row (u16)
DQ4_FPS = 30
DQ4_NAMES = "b1002000"
DQ4_SCENE, DQ4_FEET, DQ4_SCENE_K = (256, 192), (128, 114), 4      # (the DS's screen; a monster's feet; the sceneries' pictures: so many times larger)
# the ground of a world's tile (FieldPlayerManager::getLandType: 1 grass, 2 flowers, 3 sand, 4 forest, 5 hills, 7 the coast, 8 and 9 the sea, 10 a
# swamp) -> its battle scenery
DQ4_LANDS = {1: "pl", 2: "pl", 3: "sd", 4: "wd", 5: "mt", 7: "pl", 8: "se", 9: "se", 10: "po"}
DQ4_PHASE_AFTER = {205: 174}                                 # (Psaro the Manslayer's second form: after his first, far in the list)
DQ4_CHANGES = {174, 304}                                     # the bosses whose later forms come by the game's own change of form (the port's engine.TRANSFORMS: Psaro's, Aamon's); the others' are stances of the same monster (Foo Yung's, Chow Mein's: an action of their own swaps them, the same stats and look, other moves)
# their order: the game's book's (param::BookData: a page 8 bytes, its monster the first u16; the monsters, then
# the bosses), those it lacks after another (Attila the Two to Knight Samson after Master Kung...); the mimic's copies of the party:
# its looks (one card); "Monsters" (the arena's group) not shown
DQ4_BOOK = (0xE22E8, 210)
DQ4_AFTER = {175: 35, 176: 175, 177: 176, 178: 177, 171: 170, 194: 181, 174: 188, 304: 302, 212: 28, 213: 137, 214: 113, 173: 167}
DQ4_LOOKS, DQ4_HIDDEN = {n: 122 for n in range(215, 225)}, {310}
# met as another one is: Aamon's forms, the king slime (slimes together), the doubles of the party (mimics')
DQ4_AS = {306: 304, 307: 304, 308: 304, 309: 304, 107: 0, 214: 113, **dict.fromkeys(range(215, 225), 122)}
# the fights whose scenery the engine chooses (BattleScriptManager::setEncountMap): Foo Yung and Chow Mein's, another each time they are beaten; the wells'
DQ4_FIGHT_SCENES = {243: tuple("btldpou%d" % n for n in range(1, 10))}
DQ4_TIMES = {1: "n", 2: "d", 3: "e", 4: "n"}                # a battle's scenery by the time of day (StageStatus::getBtlMapName): dawn, day, evening, night
DQ4_STATS = ("gold", "exp", "mp", "hp", "atk", "def", "agi")
DQ4_DROP, DQ4_DROP_RATE, DQ4_RATES = 0x10, 0x1F, (1, 8, 16, 32, 64, 128, 256, 4096)       # (its row: the item it may drop, its chance, one in these, none above; MonsterStatus::getDropItem)
# its Resources (all the game's pictures): its 2D textures by group (gl.<group>: the title screens and
# logos, the characters' sheets, the maps, the other sheets: windows, menus, spells' effects), its 3D ones (.tim) left out
DQ4_RESOURCES = (("titles", r"retro4_splash_1536x2048|taptostart|Retro4_copyright|sqex|arte_logo720_240|warning"),
                 ("pal.sprites", r"h\d{3}"), ("maps", r"\w\w_map\d|dsdq4wmap01|gw|yw"),
                 ("sheets", r"MenuTexture|Button|PotalButton|waku3?|common|shop|encyclopedia|field|bgkm|tama|m[589]\d{3}"))
# its Maps (hub/maps4.py; the port's own 3D maps, its cache): each named by its place as the game's saves name it
# (profile::SaveLoad::getPlaceNameNo of libdq4core.so: a map's first two letters -> b1007000#<n>; the castles of Burland,
# Endor and Canalot, entered from their towns: by them)
DQ4_PLACE_OF = {"ca": 31, "cb": 26, "cc": 16, "cd": 17, "ce": 23, "cf": 15, "cg": 22, "ch": 30, "ci": 33, "cj": 36, "ck": 39, "dp": 41, "fk": 39, "ha": 31, "hc": 16, "hh": 30,
                "ma": 32, "mb": 49, "mc": 27, "md": 4, "me": 28, "mf": 7, "mh": 25, "mi": 11, "mj": 24, "mk": 37, "mm": 18, "mn": 19,
                "mo": 21, "mq": 34, "mr": 35, "ms": 38, "sh": 20, "sm": 40, "ss": 50}
_DQ4 = {}
_DQ4_LOCK = __import__("threading").RLock()                 # (the models and the prices read at once: read once)
_DQ4_TEXTURES = __import__("threading").RLock()             # (its textures: UnityPy reads one thing at a time)
_DQ4_DRAWING = __import__("threading").Lock()
_DQ4_KEPT = {}                                              # (what is kept on the disk: a lock each)
_DQ4_KEPT_MEM = {}                                          # (and in memory once read: {name: (stamp, value)})


def _dq456_files(key):
    folder = sources.DATA / "games" / key
    return folder / "split_UnityDataAssetPack.apk", folder / "split_config.arm64_v8a.apk"


def _dq456_ready(key):
    from . import games as GAMES_
    return all(f.is_file() for f in _dq456_files(key)) and GAMES_.title_ready()


def _dq4_width(data, fallback):
    """A DQ IV monster's width in a battle's row (BattleMonsterDraw2::setup: the monsters side by side, each as wide as DSSACharacter::getWidth, the row centred): its
    null points 7 and 8 (cells of kind 2, their number + 2, their origin + 14) in the first of its animations that has them; else `fallback`."""
    for k in range(14):
        off, size = struct.unpack_from("<II", data, 0x20 + 8 * k)
        if not size:
            continue
        at = 0x90 + off
        nulls = {}
        for i in range(struct.unpack_from("<I", data, at + 0x10)[0]):
            kind, n, *_, x = struct.unpack_from("<8h", data, at + 0x20 + 16 * i)
            if kind == 2:
                nulls[n] = x
        if 7 in nulls and 8 in nulls and nulls[8] > nulls[7]:
            return nulls[8] - nulls[7]
    return fallback


def _dssa(data, at):
    """A DSSA block -> (cells: {index: [x, y, w, h, middle x, middle y]} of the texture's pieces, frames: [[part]]: [cell,
    flags, x, y, scale x, scale y, rotation (radians x 4096, counterclockwise), opacity (0 to 31)] in their order; nulls: {a place
    for an effect: (x, y)})."""
    ncell, nframe = struct.unpack_from("<II", data, at + 0x10)
    cells, nulls, p = {}, {}, at + 0x20
    for i in range(ncell):
        kind, row, y0, x0, y1, x1, my, mx = struct.unpack_from("<8H", data, p + 16 * i)
        if kind == 0 and x1 > x0 and y1 > y0:
            cells[i] = [x0, y0, x1 - x0, y1 - y0, (x1 - x0) / 2, (y1 - y0) / 2]          # (turned and scaled around its middle)
        elif kind == 2:
            nulls[row] = (mx - 65536 * (mx >> 15), my - 65536 * (my >> 15))
    frames, table = [], p + 16 * ncell + 8           # (8 bytes, then the frames' table: offset from the block, size)
    for i in range(nframe):
        q = at + struct.unpack_from("<I", data, table + 8 * i)[0]
        if data[q:q + 4] != b"FRAM":
            raise ValueError("DSSA: no frame at %#x" % q)
        n = struct.unpack_from("<I", data, q + 8)[0]
        parts = [struct.unpack_from("<BBBBhhhhhBB", data, q + 16 + 16 * k) for k in range(n)]
        frames.append([[c, fl, x, y, sx, sy, rot, alpha] for c, fl, _, _, x, y, sx, sy, rot, alpha, _ in sorted(parts, key=lambda p: p[10])])
    return cells, frames, nulls


def _dq4_pieces(cells, frame):
    """A frame's pieces of its own texture, the whole monster moved by its part of kind 1 (its pieces flagged 0x40, glows such
    as the flamethrower's flames, of the same texture: drawn added, hub/web/models.js glParts)."""
    dx, dy = next(((x, y) for c, fl, x, y, *_ in frame if fl & 0xF == 1), (0, 0))
    return [[c, fl, x + dx, y + dy, *rest] for c, fl, x, y, *rest in frame if not fl & 0x0F and c in cells]


def _dq4_box(cells, frames):
    """(x0, y0, x1, y1) around all the frames' pieces, from their place (rotated and scaled)."""
    import math
    xs, ys = [], []
    for parts in frames:
        for c, fl, x, y, sx, sy, rot, _a in parts:
            _, _, w, h, mx, my = cells[c]
            if fl & 0x10:
                mx = w - mx
            if fl & 0x20:
                my = h - my
            r = -rot / 4096
            co, si = math.cos(r), math.sin(r)
            for px, py in ((-mx, -my), (w - mx, -my), (-mx, h - my), (w - mx, h - my)):
                px, py = px * sx / 4096, py * sy / 4096
                xs.append(x + px * co - py * si); ys.append(y + px * si + py * co)
    if not xs:
        return 0, 0, 1, 1
    return math.floor(min(xs)), math.floor(min(ys)), math.ceil(max(xs)), math.ceil(max(ys))


def _dq4_parts(frame, index, x0=0, y0=0):
    """A frame's pieces for the page: [cell, flags, x, y, scale x, scale y, rotation (radians, clockwise), opacity (0 to 1)]."""
    return [[index[c], fl, x - x0, y - y0, round(sx / 4096, 4), round(sy / 4096, 4), round(-rot / 4096, 4), round(a / 31, 3)] for c, fl, x, y, sx, sy, rot, a in frame]


def _dq4_actions(n):
    """What the game's book of monsters plays at its Action button (BookMonsterDraw::startAnimation), for the page: [{the monster's animation:
    its cells, its frames ([pieces], from where it stands), its sound effect, its effect (its texture, cells and frames, where it
    is, after how many frames)}], those of its six actions, each once (the monster's row: the actions at + 0x12, u16, their kind at
    + 0x28; libdq4core.so's MonsterAnim: 24 bytes a row: + 4 the monster, 1000 any, + 6 the action, + 8 the sound, + 0xc twice the
    effect's delay, + 0x10 the kind, + 0x11 the effect, + 0x12 the animation, + 0x15 the place of the effect)."""
    import zipfile
    from . import sound_contexts
    apk, libs = _dq456_files("mobile/dq4")
    with zipfile.ZipFile(libs) as z:
        lib = z.read("lib/arm64-v8a/libdq4core.so")
    rows, first = sound_contexts._dq4_table(lib, "anim"), struct.unpack_from("<H", lib, DQ4_ANIM_FIRST + 2 * n)[0]
    anim = struct.unpack_from("<Hh", lib, DQ4_GRAPHICS[0] + 4 * n)[1]

    def row_of(action, kind):
        for i in range(first, len(rows)):
            mon, act, _ = struct.unpack_from("<3H", rows[i], 4)
            if i > first and mon not in (n, 1000):
                return None
            if act == action and rows[i][0x10] == kind:
                return rows[i]
        return None

    def play(cells, frames):
        used = sorted({c for f in frames for c, *_ in f})
        index = {c: i for i, c in enumerate(used)}
        return {"cells": [cells[c] for c in used], "frames": [_dq4_parts(f, index) for f in frames]}
    out, seen = [], set()
    with zipfile.ZipFile(apk) as z:
        data = z.read(f"assets/monster/m{anim:03d}.dssa")
        block = lambda k: struct.unpack_from("<II", data, 0x20 + 8 * k)      # noqa: E731
        monster = z.read("assets/param/param_monster_monster.dat")[4 + 60 * n:64 + 60 * n]
        for k in range(6):
            r = row_of(struct.unpack_from("<H", monster, 0x12 + 2 * k)[0], monster[0x28 + k])
            if r is None or r[0x12] > 13 or not block(r[0x12])[1] or (r[0x12], r[0x11]) in seen:
                continue
            seen.add((r[0x12], r[0x11]))
            cells, frames, nulls = _dssa(data, 0x90 + block(r[0x12])[0])
            a = {**play(cells, [_dq4_pieces(cells, f) for f in frames]), "sound": struct.unpack_from("<H", r, 8)[0] or None}
            effect = 42 if r[0x11] == 241 else r[0x11]
            file = f"assets/effect/e{effect:03d}.dssa"
            if effect not in (0, 217) and file in z.namelist():
                ecells, eframes, _ = _dssa(z.read(file), 0)
                place = r[0x15] >> 2 & 15
                x, y = nulls.get(place) or (_dssa(data, 0x90 + block(1)[0])[2].get(place & 3) if block(1)[1] else None) or (0, 0)
                a["fx"] = {**play(ecells, [_dq4_pieces(ecells, f) for f in eframes]), "atlas": f"/gallery/mobile/dq4/res.m5{effect:03d}.png", "at": [x, y],
                           "wait": struct.unpack_from("<H", r, 0xC)[0] // 2, "scale": struct.unpack_from("<i", r)[0] / 4096}
            out.append(a)
    return out


def _dq4_table(lib, name):
    start, n, size, ident = DQ4_TABLES[name]
    if struct.unpack_from("<I", lib, start - 4)[0] != ident:
        raise ValueError(f"libdq4core.so: no {name} table where it should be (another version of the game?)")
    return [lib[start + size * i: start + size * (i + 1)] for i in range(n)]


def _dq4_field():
    """{an encounters' row: {battle scenery: the world's blocks it has it on}} of the worlds (param_map_tile1.dat to 3: chapters 1, 2 and 4, 3,
    5; seatile at sea: a row a block of 16 tiles; gottile and yamitile: the other two worlds' one row, never at sea; the scenery by the ground:
    FieldPlayerManager::getLandType, StageStatus::setBtlMapNameOnField)."""
    import numpy as np
    from . import maps4
    out, rows = {}, lambda name: maps4._asset(f"param/param_map_{name}.dat")[4:]
    for n in range(3):
        c = maps4._field(n)
        w, h, bw, bh = c["WSYN"][:4]
        kinds = np.frombuffer(c["WTEX"][:len(c["WTEX"]) // 6 * 6], np.uint8).reshape(-1, 6)[:, 0]
        cells = np.minimum((np.frombuffer(c["WMAP"], "<u2")[:w * bw * h * bh].astype(int) - 1) & 0x3FF, len(kinds) - 1)
        ground = kinds[cells].reshape(h * bh, w * bw)
        for y in range(0, ground.shape[0], 16):
            for x in range(0, ground.shape[1], 16):
                lands = {DQ4_LANDS[a] for a in set(ground[y:y + 16, x:x + 16].flat) if a in DQ4_LANDS} - ({"se"} if n else set())  # (no ship in the other two worlds: no battle at sea there)
                block = y + x // 16
                for land in lands:
                    if n:
                        of = [rows("yamitile" if n == 2 else "gottile")[0]]
                    else:
                        of = [rows("seatile")[block]] if land == "se" else [r for r in {rows(f"tile{k}")[block] for k in (1, 2, 3)} if r != 0xFF]
                    for r in of:
                        name = f"btl_{land}" + ("_dk" if n == 2 else "")
                        out.setdefault(r, {})[name] = out.get(r, {}).get(name, 0) + 1
    return out


def _dq4_places(lib, z, names, english):
    """{monster: {battle scenery: {where: how many}}}: its rows' maps' sceneries, the worlds' (where: ""), and those of the fights the maps'
    scripts start (cmd_encount: the scenery of the events, or the map's own; the two that BattleScriptManager::setEncountMap
    changes). Another form of a boss (the same name, the next number): the first one's. Its row too (_DQ4 "rows"): that of its
    own fight, with its music."""
    from .sound_contexts import _script_commands
    text = lambda b: b.split(b"\0")[0].decode("ascii", "replace")          # noqa: E731
    base = lambda n: re.sub(r"_[den]$", "", n) if n.startswith("btl") else None    # noqa: E731
    rows, special = _dq4_table(lib, "encount"), _dq4_table(lib, "special")
    maps, field = {}, _dq4_field()
    for r in _dq4_table(lib, "monster_map"):
        maps.setdefault(struct.unpack_from("<H", r, 0)[0], set()).add(text(r[3:11]))
    floor = {text(r[2:10]): (base(text(r[10:21])), base(text(r[21:32]))) for r in _dq4_table(lib, "floor")}
    out, rows_of = {}, {}

    def met(row, scene, where, count=1):
        party = struct.unpack_from("<H", rows[row], 26)[0]
        mons = {m for m in struct.unpack_from("<12H", rows[row], 2) if m != 1000}
        if 0 < party < len(special):
            mons |= {m for m in (struct.unpack_from("<H", special[party], 2 + 6 * k)[0] for k in range(4)) if m and m != 1000}
        for m in mons if scene else ():
            places = out.setdefault(m, {}).setdefault(scene, {})
            places[where] = places.get(where, 0) + count
        return mons
    for n, r in enumerate(rows):
        for m in struct.unpack_from("<12H", r, 2):
            if m != 1000:
                rows_of.setdefault(m, n)
        for name in maps.get(n, ()):
            met(n, floor.get(name, (None, None))[0], name)
        for scene, count in field.get(n, {}).items():
            met(n, scene, "", count)
    for name in names:                                          # (the fights of the story)
        if not name.startswith("assets/script/"):
            continue
        for op, raw in _script_commands(z.read(name), 12):
            kind, row = struct.unpack_from("<2i", raw, 4)
            if op not in DQ4_FIGHT_OPS or not 0 <= row < len(rows):
                continue
            own, event = floor.get(name[14:-4], (None, None))
            for scene in DQ4_FIGHT_SCENES.get(row) or ((event or own) if kind else (own or event),):
                for m in met(row, scene, name[14:-4]):
                    rows_of.setdefault(m, row)
    for m in sorted(english):
        first = DQ4_AS[m] if m in DQ4_AS else next((k for k in sorted(out) if english.get(k) == english[m]), None)
        if m not in out and first in out:
            out[m], rows_of[m] = out[first], rows_of.get(first, 0)
    _DQ4["rows"] = rows_of
    return out


def _dq4_cache_folders():
    import glob, os
    from . import progress
    return [os.environ["DQ_MAP_CACHE"]] if os.environ.get("DQ_MAP_CACHE") else glob.glob(str(progress.ROOT / "projects" / "dq456-portage" / "data" / "cache" / "dq4" / "*"))


def _dq4_map_cache(name, day_first=True):
    """The port's own map `name` (its cache: the maps the port made from the APK; a battle scenery its day's first), None without it."""
    import os, pickle
    folders = _dq4_cache_folders()
    for base in (f"{name}_d", name, f"{name}_e", f"{name}_n") if day_first else (name, f"{name}_d", f"{name}_e", f"{name}_n"):
        for d in folders:
            f = os.path.join(d, f"map15_{base}.pkl")
            if os.path.isfile(f):
                with open(f, "rb") as fh:
                    return pickle.load(fh)
    return None


def _dq4_camera(aspect):
    """The battle camera at rest (the port's camera.py _battle_camera, its constants): (its matrix, the scenery's)."""
    import math
    import numpy as np
    ex, ey = 0.703125, -360.0                               # (the engine's angle (-0.703125, 180, 0): euler (-x, -(y + 180), z))
    cx, sx, cy, sy = math.cos(math.radians(ex)), math.sin(math.radians(ex)), math.cos(math.radians(ey)), math.sin(math.radians(ey))
    R = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]]) @ np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]])
    pos, fw, top = np.array([0.0, 4.75, -39.8125]), R @ np.array([0.0, 0.0, 1.0]), R @ np.array([0.0, 1.0, 0.0])
    right = np.cross(top, fw); right /= np.linalg.norm(right); top = np.cross(fw, right)
    th = math.tan(math.atan(math.tan(math.radians(48.0 * 4 / 3) / 2) / (4 / 3)))      # (its field of view: 48 x 4/3 across a 4/3 screen)
    n, f = 0.25, 500.0
    M = np.zeros((4, 4))
    M[0, :3], M[0, 3] = right / (th * aspect), -pos @ right / (th * aspect)
    M[1, :3], M[1, 3] = top / th + 0.04 * fw, -pos @ top / th - 0.04 * (pos @ fw)     # (SceneCamera.s_yOffset: the image 0.04 higher)
    M[2, :3], M[2, 3] = fw * (f + n) / (f - n), -pos @ fw * (f + n) / (f - n) - 2 * f * n / (f - n)
    M[3, :3], M[3, 3] = fw, -pos @ fw
    return M, M @ np.diag([6.0, 6.0, 6.0, 1.0])


def _dq4_raster(c, W, H, project, img):
    """A 3D map's triangles drawn into `img` (H x W x 3 floats): textured, their vertices' colours, their alpha cut at a half;
    project(positions) -> (x, y on the picture, w: perspective, depth: nearer smaller). -> the depth of each pixel (inf: none)."""
    import math
    import numpy as np
    depth = np.full((H, W), np.inf, np.float32)
    for key, (pos, uv, col) in c["groups"].items():
        tex = c["textures"].get(key)
        if tex is None or uv is None or col is None:
            continue
        th, tw = tex.shape[:2]; tex = tex.astype(np.float32) / 255.0
        X, Y, Wp, D = project(pos)
        for t in range(0, len(pos) - 2, 3):
            w = Wp[t:t + 3]
            if (w <= 1e-4).any():
                continue
            xs, ys = X[t:t + 3], Y[t:t + 3]
            x0, x1 = max(int(xs.min()), 0), min(int(math.ceil(xs.max())), W - 1)
            y0, y1 = max(int(ys.min()), 0), min(int(math.ceil(ys.max())), H - 1)
            area = (xs[1] - xs[0]) * (ys[2] - ys[0]) - (xs[2] - xs[0]) * (ys[1] - ys[0])
            if x0 > x1 or y0 > y1 or abs(area) < 1e-9:
                continue
            gx, gy = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
            l0 = ((xs[1] - gx) * (ys[2] - gy) - (xs[2] - gx) * (ys[1] - gy)) / area
            l1 = ((xs[2] - gx) * (ys[0] - gy) - (xs[0] - gx) * (ys[2] - gy)) / area
            l2 = 1 - l0 - l1
            inside = (l0 >= -1e-6) & (l1 >= -1e-6) & (l2 >= -1e-6)
            if not inside.any():
                continue
            b = np.stack([l0, l1, l2], -1) / w                 # (perspective: each vertex's share over its depth)
            z = 1 / b.sum(-1)
            near = (b @ D[t:t + 3]) * z
            u, v = (b @ uv[t:t + 3, 0]) * z, (b @ uv[t:t + 3, 1]) * z
            sub = depth[y0:y1 + 1, x0:x1 + 1]
            ok = inside & (near < sub)
            if not ok.any():
                continue
            tx, ty = u[ok] * tw - 0.5, (1 - v[ok]) * th - 0.5   # (its texture smoothed between its points, as the game's)
            ix, iy = np.floor(tx).astype(int), np.floor(ty).astype(int)
            fx, fy = (tx - ix)[:, None].astype(np.float32), (ty - iy)[:, None].astype(np.float32)
            whole = uv[t:t + 3].min() >= -1e-3 and uv[t:t + 3].max() <= 1 + 1e-3          # (not repeated: nothing of its other edge)
            X0, X1, Y0, Y1 = ((np.clip(a, 0, n - 1) if whole else a % n) for a, n in ((ix, tw), (ix + 1, tw), (iy, th), (iy + 1, th)))
            px = (tex[Y0, X0] * (1 - fx) + tex[Y0, X1] * fx) * (1 - fy) + (tex[Y1, X0] * (1 - fx) + tex[Y1, X1] * fx) * fy
            rgba = np.zeros((*ok.shape, 4), np.float32)
            rgba[ok] = px * ((b @ col[t:t + 3]) * z[..., None])[ok]
            ok &= rgba[..., 3] > 0.5
            sub[ok] = near[ok]
            img[y0:y1 + 1, x0:x1 + 1][ok] = rgba[..., :3][ok]
    return depth


def _dq4_near(pos, uv, col, plane, near=0.25):
    """Triangles cut where they pass behind the camera (plane: a point's distance before it), as the graphics card does."""
    import numpy as np
    d = np.c_[pos, np.ones(len(pos))] @ plane - near
    n = len(pos) // 3 * 3
    front = (d[:n] >= 0).reshape(-1, 3)
    keep = np.repeat(front.all(1), 3)
    out = [[a[:n][keep]] for a in (pos, uv, col)]
    for t in np.nonzero(front.any(1) & ~front.all(1))[0]:
        poly = []
        for k in range(3):
            a, b = 3 * t + k, 3 * t + (k + 1) % 3
            if d[a] >= 0:
                poly.append([x[a] for x in (pos, uv, col)])
            if (d[a] >= 0) != (d[b] >= 0):
                f = d[a] / (d[a] - d[b])
                poly.append([x[a] + (x[b] - x[a]) * f for x in (pos, uv, col)])
        for k in range(1, len(poly) - 1):
            for m in range(3):
                out[m].append(np.array([poly[0][m], poly[k][m], poly[k + 1][m]]))
    return [np.concatenate(x) if x else a[:0] for x, a in zip(out, (pos, uv, col))]


def _dq4_scene(c, k=1):
    """A battle scenery drawn (_dq4_raster, at the battle camera; the sky its FETC colour) -> RGB picture of DQ4_SCENE, DQ4_SCENE_K times
    larger (drawn k times larger still)."""
    import numpy as np
    from PIL import Image
    size = [v * DQ4_SCENE_K for v in DQ4_SCENE]
    W, H = size[0] * k, size[1] * k
    _, MS = _dq4_camera(W / H)
    img = np.zeros((H, W, 3), np.float32); img[:] = c.get("background") or (0, 0, 0)

    def project(pos):
        P = np.c_[pos, np.ones(len(pos))] @ MS.T
        w = P[:, 3]
        return (P[:, 0] / w * 0.5 + 0.5) * W, (0.5 - P[:, 1] / w * 0.5) * H, w, w
    groups = {g: _dq4_near(*a, MS[3]) for g, a in c["groups"].items() if a[1] is not None and a[2] is not None}
    _dq4_raster({**c, "groups": {g: a for g, a in groups.items() if len(a[0])}}, W, H, project, img)
    return Image.fromarray((np.clip(img, 0, 1) * 255).astype(np.uint8)).resize(size, Image.BOX)


# the version of what each reading of DQ IV keeps (_dq4_kept): raised when the code that makes it changes (this file, hub/maps4.py,
# hub/sound_contexts.py, the port's core/rush.py), so that an update of the hub does not read DQ IV again, many seconds, when it
# changes something else (the game's page long to come after each update)
DQ4_KEPT = {"monsters": 3, "resources": 1, "sold": 1, "found": 1, "anim": 1}


def _dq4_kept(name, files, make):
    """What `make` reads of DQ IV's files (many seconds), kept on the disk until they, or its version (DQ4_KEPT), change; and in
    memory once read (a monster's actions and the gallery's models were read from the disk again each time they were asked).
    Its value is shared: never changed by those who ask for it."""
    import pickle
    f = sources.DATA / "cache" / "gallery" / "mobile-dq4" / f"{name}.pickle"
    stamp = [(str(x), x.stat().st_size, x.stat().st_mtime) for x in files] + [("version", DQ4_KEPT[name.split("-")[0]])]
    with _DQ4_KEPT.setdefault(name, __import__("threading").RLock()):              # (asked twice at once: read once)
        if name in _DQ4_KEPT_MEM and _DQ4_KEPT_MEM[name][0] == stamp:
            return _DQ4_KEPT_MEM[name][1]
        try:
            with f.open("rb") as h:
                was, value = pickle.load(h)
            if was == stamp:
                _DQ4_KEPT_MEM[name] = (stamp, value)
                return value
        except (OSError, EOFError, ValueError, TypeError, pickle.UnpicklingError):
            pass
        value = make()
        _DQ4_KEPT_MEM[name] = (stamp, value)
        try:
            f.parent.mkdir(parents=True, exist_ok=True)
            tmp = f.with_suffix(".tmp")
            tmp.write_bytes(pickle.dumps((stamp, value)))
            tmp.replace(f)
        except OSError:                                      # (the disk's: made again the next time)
            pass
        return value


def _dq4_read(key):
    """(models without their names, {texture: PNG bytes}) of DQ IV, read once (again when its files change)."""
    with _DQ4_LOCK:
        return _dq4_read_now(key)


def _dq4_read_now(key):
    apk, libs = _dq456_files(key)
    stamp = tuple((str(f), f.stat().st_size, f.stat().st_mtime) for f in (apk, libs))
    if _DQ4.get("stamp") == stamp:
        return _DQ4["read"]
    out, pictures, shops = _dq4_kept("monsters", (apk, libs), lambda: _dq4_monsters(key, apk, libs))
    _DQ4.update(stamp=stamp, read=(out, pictures), scenes={}, shops=shops)
    return _DQ4["read"]


def _dq4_monsters(key, apk, libs):
    """DQ IV's monsters: (models without their names, {texture: PNG bytes}, {an item sold: its price})."""
    import io, zipfile
    from . import games as GAMES_, sound_contexts
    GAMES_._sound_stand_in()
    import UnityPy
    with zipfile.ZipFile(libs) as z:
        lib = z.read("lib/arm64-v8a/libdq4core.so")
    at, rows = DQ4_GRAPHICS
    graphics = [struct.unpack_from("<Hh", lib, at + 4 * n) for n in range(rows)]
    english = sound_contexts._apk_texts(key, "en", [DQ4_NAMES])
    pictures, out = {}, []
    with zipfile.ZipFile(apk) as z:
        names = z.namelist()
        places = _dq4_places(lib, z, names, {n: english.get(f"{DQ4_NAMES}#{n}", "") for n, g in enumerate(graphics) if g != (0, 0)})
        params = z.read("assets/param/param_monster_monster.dat")
        env = UnityPy.load(z.read("assets/bin/Data/datapack.unity3d"))
        textures = {o.peek_name(): o for o in env.objects if o.type.name == "Texture2D"}
        fights, parties = dq4_bosses(), _dq4_parties(lib)
        for n, (tex, anim) in enumerate(graphics):
            raw = english.get(f"{DQ4_NAMES}#{n}", "")
            file = f"assets/monster/m{anim:03d}.dssa"
            if (tex, anim) == (0, 0) and n or "@4" not in raw or "DUMMY" in raw or file not in names or f"m{tex:03d}" not in textures or n in DQ4_HIDDEN:
                continue
            data = z.read(file)
            off, size = struct.unpack_from("<II", data, 0x20)
            if not size:
                continue
            cells, frames, _ = _dssa(data, 0x90 + off)
            frames = [_dq4_pieces(cells, f) for f in frames]
            x0, y0, x1, y1 = _dq4_box(cells, frames)
            reach = max(-x0, x1, 1)                             # (its middle in the middle)
            x0, x1, y1 = -reach, reach, max(y1, 1)
            used = sorted({c for f in frames for c, *_ in f})
            index = {c: i for i, c in enumerate(used)}
            if f"m{tex:03d}" not in pictures:
                buf = io.BytesIO()
                textures[f"m{tex:03d}"].read().image.convert("RGBA").save(buf, "PNG", compress_level=1)
                pictures[f"m{tex:03d}"] = buf.getvalue()
            stats = dict(zip(DQ4_STATS, struct.unpack_from("<7H", params, 4 + 60 * n + 2))) if 4 + 60 * (n + 1) <= len(params) else {}
            rate = params[4 + 60 * n + DQ4_DROP_RATE] if stats else len(DQ4_RATES)
            drop = struct.unpack_from("<H", params, 4 + 60 * n + DQ4_DROP)[0] if rate < len(DQ4_RATES) else 0
            where = sorted(places.get(n, {}).items(), key=lambda kv: -sum(kv[1].values())) or [("btl_pl", {"": 1})]      # (the most met first)
            out.append({"id": f"m{n:03d}", "kind": "monsters", "n": n, "key": f"{DQ4_NAMES}#{n}", "boss": "@3" not in raw or n in fights, "stats": stats, "drop": drop or None, "rate": DQ4_RATES[rate] if drop else None,
                        "scenes": [{"id": scene, "at": sorted(at, key=lambda k: -at[k])} for scene, at in where],
                        "at": [DQ4_FEET[0] + x0, DQ4_FEET[1] + y0], "feet": list(DQ4_FEET), "atlas": f"/gallery/{key}/m{tex:03d}.png", "cells": [cells[c] for c in used],
                        "frames": [{"w": x1 - x0, "h": y1 - y0, "parts": _dq4_parts(f, index, x0, y0)} for f in frames],
                        "shape": anim, "width": _dq4_width(data, x1 - x0), "row": _DQ4["rows"].get(n, 0), "orients": ["down"], "front": "down", "poses": {"down": 0}, "idle": "idle",
                        "anims": [{"id": "idle", "steps": [{"orient": "down", "frames": list(range(len(frames))), "times": [1] * len(frames)}]}]})
    by = {m["n"]: m for m in out}
    for m in out:                                               # (a boss: its fight's monsters, as the game's; an ally that is a boss too, on its sheet alone)
        m["party"] = [{"n": n, "count": c} for n, c in parties.get(m["n"], [])] or None
        for n, _ in parties.get(m["n"], []):
            if n != m["n"] and n in by and by[n]["boss"] and n not in fights: by[n]["ally_of"] = m["n"]
    return _dq4_order(out, lib), pictures, _dq4_shops(lib)


def _dq4_order(models, lib):
    """`models` in the order of the game's book (DQ4_BOOK, DQ4_AFTER); the others (later forms, looks) at the end."""
    at, pages = DQ4_BOOK
    after, order = {}, []
    for n, a in sorted(DQ4_AFTER.items()):
        after.setdefault(a, []).append(n)

    def put(n):
        order.append(n)
        for x in after.get(n, ()):
            put(x)
    for p in range(pages):
        put(struct.unpack_from("<H", lib, at + 8 * p)[0])
    rank = {n: i for i, n in enumerate(order)}
    return sorted(models, key=lambda m: rank.get(m["n"], len(rank) + m["n"]))


def _dq4_shops(lib):
    """{item number: price} of what DQ IV's shops sell (param::ShopDataFirst, chapters 1 to 4, and ShopDataSecond: a row a town, 52
    pairs of u16, an item and its price: hub/maps4.py; the casinos' prizes, the pairs 20 to 25 and 46 to 51, left out)."""
    from . import sound_contexts
    out = {}
    for table in ("shop", "shop5"):
        for r in sound_contexts._dq4_table(lib, table):
            pairs = struct.unpack("<104H", r)
            for i in (*range(2, 20), *range(28, 46)):
                if pairs[2 * i] and pairs[2 * i + 1]:
                    out.setdefault(pairs[2 * i], pairs[2 * i + 1])
    return out


def _dq4_scenes(names):
    """{a battle scenery of `names` the port's cache has: its pictures by the time of day ({2: its address}: the same at any time, also when the game has
    a file for each time that holds the same scenery, indoors: no choice of the time shown)}."""
    import os
    have = {f: os.path.join(d, f) for d in _dq4_cache_folders() if os.path.isdir(d) for f in os.listdir(d) if f.startswith("map15_btl")}
    has = lambda n: f"map15_{n}.pkl" in have                  # noqa: E731
    out = {}
    for name in names:
        times = {t: f"{name}_{x}" for t, x in DQ4_TIMES.items() if has(f"{name}_{x}")}
        if len(set(times.values())) > 1 and len({_same_file(have[f"map15_{x}.pkl"]) for x in times.values()}) == 1:
            out[name] = {2: times.get(2) or next(iter(times.values()))}       # (the day's, as the sheets' battles kept by the preparation)
        elif times or has(name):
            out[name] = times if len(set(times.values())) > 1 else {2: name}
    return out


_SAME = {}                                                  # (a file, its size, its date): its digest (read once a run)


def _same_file(path):
    import hashlib, os
    st = os.stat(path)
    key = (path, st.st_size, st.st_mtime_ns)
    if key not in _SAME:
        with open(path, "rb") as f:
            _SAME[key] = hashlib.md5(f.read()).digest()
    return _SAME[key]


def _dq4_picture_scene(name):
    """A battle scenery as JPEG bytes (drawn once, kept in data/cache/gallery), None without the port's map."""
    import io
    if not re.fullmatch(r"btl\w{1,12}", name):
        return None
    folder = sources.DATA / "cache" / "gallery" / "mobile-dq4"
    f = folder / f"scene4-{name}.jpg"                         # (scene4: as large as the game's own)
    if f.is_file():
        return f.read_bytes()
    c = _dq4_map_cache(name, day_first=False)
    if c is None:
        return None
    buf = io.BytesIO()
    with _DQ4_DRAWING:                                        # (one at a time: the page asks for many)
        _dq4_scene(c).save(buf, "JPEG", quality=90)
    folder.mkdir(parents=True, exist_ok=True)
    f.write_bytes(buf.getvalue())
    return buf.getvalue()


def dq4_map_names():
    """The names of DQ IV's maps the port's cache has (not its battle sceneries; a map of several times of day once)."""
    import os, re
    out = set()
    for d in _dq4_cache_folders():
        for f in os.listdir(d) if os.path.isdir(d) else ():
            m = re.fullmatch(r"map15_(\w+?)(?:_[den])?\.pkl", f)
            if m and not m.group(1).startswith("btl"):
                out.add(m.group(1))
    return sorted(out)


DQ4_MAP_CODE = re.compile(r"(?P<place>[a-z]{2})(?P<stage>\d)?(?:(?P<out>out)(?P<on>\d*)|(?P<well>ido)(?P<wn>\d*)|(?P<top>top)|"
                          r"(?P<bld>[ac-eg-mo-z](?=\d?[fbn]\d))?(?P<bn>\d)?(?P<lv>[fbn])(?P<ln>\d+)(?P<var>[a-z])?)")
DQ4_BUILDINGS = {"y": "inn", "k": "church", "m": "house", "p": "prison", "g": "theater"}      # (the others: a building)
DQ4_PLACE_KINDS = {"c": "castle", "h": "castle", "m": "town", "d": "cave", "t": "tower", "z": "tower", "s": "place"}


def dq4_map_label(name, names):
    """What a map of DQ IV is, read from its name (gl.map4.* names it: the place, the part of it, its level, its area):
    {place: True (named by the game) or its kind (gl.map4.<kind>) and x (its letter), part, n, level, ln, var}; `names`: all
    the maps' (a number or a level shown only when the place has more than one)."""
    m = re.fullmatch(r"ev(\d+)", name)
    if m:
        return {"kind": "scene", "x": str(int(m.group(1))), "part": None}
    m = DQ4_MAP_CODE.match(name)
    if not m:
        return {"kind": "place", "x": name, "part": None}
    g = m.groupdict()
    out = {"x": g["place"][1].upper(), "kind": None if g["place"] in DQ4_PLACE_OF else DQ4_PLACE_KINDS.get(g["place"][0], "place"),
           "stage": int(g["stage"]) if g["stage"] else None, "part": None, "n": 0, "level": None, "ln": 0, "var": ""}
    same = [x for x in names if x.startswith(g["place"] + (g["stage"] or ""))]
    if g["out"]:
        out["part"], out["n"] = "out", int(g["on"] or 0) if len([x for x in same if "out" in x]) > 1 else 0
    elif g["well"]:
        out["part"], out["n"] = "well", int(g["wn"] or 0) if len([x for x in same if "ido" in x]) > 1 else 0
    elif g["top"]:
        out["level"] = "top"
    else:
        bld, codes = g["bld"], [c for c in map(DQ4_MAP_CODE.match, same) if c]
        if bld:
            out["part"] = DQ4_BUILDINGS.get(bld, "building")
            if out["part"] == "building":                       # (the buildings of no known kind: numbered in the place)
                kin = sorted({(c.group("bld"), c.group("bn") or "") for c in codes if c.group("bld") and c.group("bld") not in DQ4_BUILDINGS})
                out["n"] = kin.index((bld, g["bn"] or "")) + 1 if len(kin) > 1 else 0
            else:
                kin = {c.group("bn") for c in codes if c.group("bld") == bld}
                out["n"] = int(g["bn"] or 0) if len(kin) > 1 else 0
        prefix = name[:m.start("lv")]
        levels = {(c.group("lv"), c.group("ln")) for c in codes if c.string.startswith(prefix) and c.group("lv")}
        if len(levels) > 1 or not bld:
            out["level"], out["ln"] = "basement" if g["lv"] in "bn" else "floor", int(g["ln"])
        out["var"] = (g["var"] or "").upper()
    return out




def _dq4_phases(models):
    """A boss's forms after the first (the same name in the game, numbers that follow: Psaro's, Aamon's...): their phase
    (gl.phase.<n>), as Dragon Warrior's. One card a monster: its later forms and the mimic's looks (DQ4_LOOKS)
    in its own, "forms" its numbers (the first its own), they of the kind "forms" ("of": its number)."""
    by = {m["n"]: m for m in models}
    for b in sorted(models, key=lambda m: m["n"]):
        a = by.get(DQ4_PHASE_AFTER.get(b["n"], b["n"] - 1))
        if a and a["name"] and b["name"] == a["name"] and b["boss"]:
            b["phase"], b["of"] = a.get("phase", 1) + 1, a.get("of", a["n"])
        b["of"] = DQ4_LOOKS.get(b["n"], b.get("of"))
        if b["of"] is None or b["of"] not in by:
            b.pop("of")
            continue
        b["kind"] = "forms"
        by[b["of"]].setdefault("forms", [b["of"]]).append(b["n"])
        if b["n"] in DQ4_LOOKS:
            by[b["of"]]["looks"] = True
    for m in models:                                        # (a monster of two stances: one sheet, no phase, the sceneries and the actions of both)
        if m.get("forms") and not m.get("looks") and m["n"] not in DQ4_CHANGES:
            m["battles"], seen = True, {}
            for n in m["forms"][1:]:
                by[n].pop("phase", None)                    # (its name alone: not a phase)
            for n in m["forms"]:
                for x in by[n].get("scenes", []):
                    seen.setdefault(x["id"], x)
            m["scenes"] = list(seen.values())
    return models


def dq4_boss_fights():
    """DQ IV's boss fights, [(row, boss, place)] (the dq456 port's core/rush.py BOSS_FIGHTS: its Boss Rush), [] without it."""
    import importlib.util
    from . import progress
    try:
        spec = importlib.util.spec_from_file_location("dq456_rush", progress.ROOT / "projects" / "dq456-portage" / "dq456_pc" / "core" / "rush.py")
        mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
        return list(mod.BOSS_FIGHTS)
    except (OSError, ImportError, AttributeError):
        return []


def dq4_bosses():
    """The monsters of DQ IV's boss fights (dq4_boss_fights), [] without them; with those whose English name is their own (no indefinite article:
    "@3"), its bosses (one rule: their price, a rush's entry, the Boss Rush)."""
    return sorted({boss for _, boss, _ in dq4_boss_fights()})


def _dq4_parties(lib):
    """{boss: [(monster, how many)]} of DQ IV's boss fights: their special party (DQ4_TABLES: the encounters' row + 26, the special party's groups from + 2, 6
    bytes each: the monster, the least and the most of it), its groups in the game's order (their places in the row, left to right); a boss alone: none."""
    rows, special = _dq4_table(lib, "encount"), _dq4_table(lib, "special")
    out = {}
    for row, boss, _ in dq4_boss_fights():
        party = struct.unpack_from("<H", rows[row], 26)[0] if row < len(rows) else 0
        groups = []
        for k in range(4) if 0 < party < len(special) else ():
            n, _least, most = struct.unpack_from("<3H", special[party], 2 + 6 * k)
            if n != 1000 and most: groups.append((n, most))
        if len(groups) > 1 or sum(c for _, c in groups) > 1: out[boss] = groups
    return out


def _dq4_models(key, lang):
    """models() of DQ IV: its monsters, each on its battle's scenery (battle: {scenes: {name: its picture's address}, w, h})."""
    from . import sound_contexts
    items, _ = _dq4_read(key)
    names = sound_contexts.game_names(key, lang, [m["key"] for m in items])
    up = lambda s: s[:1].upper() + s[1:] if s else None      # noqa: E731
    scenes = _dq4_scenes({x["id"] for m in items for x in m["scenes"]})
    shops = _DQ4.get("shops", {})
    things = dq4_items()
    items_ = sound_contexts.game_names(key, lang, [f"b1000000#{n - 1}" for n in set(shops) | {i["n"] for i in things}])
    texts = sound_contexts.game_texts(key, lang, [k for i in things for k in (i["about"], *i["said"])] + [f"b1000000#{i['n'] - 1}" for i in things])
    spells = sound_contexts.game_names(key, lang, [f[1] for i in things for f in i["fx"] if f[0] == "ondeath"])
    worn = sound_contexts.game_names(key, lang, [f"b1001000#{n - 1}" for _, n in DQ4_WEARERS])
    stats = sound_contexts.game_names(key, lang, [f"b1006000#{n}" for n in DQ4_STAT_NAMES.values()])
    from . import maps4
    maps = maps4.listing(lang)
    sold = _dq4_kept("sold", _dq456_files(key), maps4.sold) if maps else {}
    found = _dq4_kept("found", _dq456_files(key), maps4.found) if maps else {}

    def item(i):                                             # (an important item: the hub's words too, by its name's gender)
        name = f"b1000000#{i['n'] - 1}"
        out = {k: v for k, v in i.items() if k not in ("about", "said")}
        out.update(name=up(items_.get(name)), price=[shops[i["n"]]] * 2 if i["n"] in shops else None, desc=_dq4_words(texts.get(i["about"])),
                   said=[w for w in (_dq4_words(texts.get(k)) for k in i["said"]) if w], sold=sold.get(i["n"], []), found=found.get(i["n"], []),
                   fx=[[f[0], spells.get(f[1])] if f[0] == "ondeath" else f for f in i["fx"]])
        if i["kind"] == "key":
            out["use"] = "moment.f" if re.match("@0F", texts.get(name) or "") else "moment"
        return out
    return {"fps": DQ4_FPS, "kinds": ["monsters", "tiles"] + (["maps"] if maps else []), "maps": None, "maps4": maps, "messages4": True,
            "shops": [{"name": up(items_[f"b1000000#{n - 1}"]), "price": v, "sold": sold.get(n, [])} for n, v in shops.items() if items_.get(f"b1000000#{n - 1}")],
            "items": [item(i) for i in things], "icons": f"/gallery/{key}/res.MenuTexture.png",
            "stats": {k: stats[f"b1006000#{n}"] for k, n in DQ4_STAT_NAMES.items() if stats.get(f"b1006000#{n}")},
            "wearers": [{"icon": c, "name": None if n < 3 else worn.get(f"b1001000#{n - 1}")} for c, n in DQ4_WEARERS],
            "battle": {"w": DQ4_SCENE[0], "h": DQ4_SCENE[1], "exact": True, "texts": {}, "bosses": [m["n"] for m in items if m["boss"]],
                       "scenes": {n: {"w": DQ4_SCENE[0], "h": DQ4_SCENE[1], "times": {t: f"/gallery/{key}/scene.{x}.jpg" for t, x in times.items()}} for n, times in scenes.items()}},
            "models": _dq4_phases([{**m, "name": up(names.get(m["key"])), "scenes": [x for x in m["scenes"] if x["id"] in scenes],
                                    "battle": next((x["id"] for x in m["scenes"] if x["id"] in scenes), None)} for m in items])
            + _dq4_kept("resources", (sources.DATA / "games" / key / "base.apk", _dq456_files(key)[0]), lambda: _dq4_resources(key))}


def _dq4_textures(key):
    """{name: Texture2D object} of DQ IV's 2D textures (its two Unity files), read once (again when its files change); read
    under _DQ4_TEXTURES."""
    import re, zipfile
    files = (sources.DATA / "games" / key / "base.apk", _dq456_files(key)[0])
    stamp = tuple((str(f), f.stat().st_size, f.stat().st_mtime) for f in files)
    if _DQ4.get("tex_stamp") != stamp:
        from . import games as GAMES_
        GAMES_._sound_stand_in()
        import UnityPy
        out = {}
        for f, inner in zip(files, ("assets/bin/Data/data.unity3d", "assets/bin/Data/datapack.unity3d")):
            with zipfile.ZipFile(f) as z:
                env = UnityPy.load(z.read(inner))
            for o in env.objects:
                if o.type.name == "Texture2D" and not re.search(r"\.(tim|tm2|\d+)$", o.peek_name()):
                    out.setdefault(o.peek_name(), o)
        _DQ4.update(tex_stamp=stamp, textures=out, res={})
    return _DQ4["textures"]


def _dq4_resources(key):
    """DQ IV's Resources tab: a model per texture of DQ4_RESOURCES (one piece: the whole picture, its address)."""
    import re
    with _DQ4_TEXTURES:
        textures, out = _dq4_textures(key), []
    for group, pattern in DQ4_RESOURCES:
        order = pattern.split("|")
        for name in sorted((n for n in textures if re.fullmatch(pattern, n)), key=lambda n: (next(i for i, p in enumerate(order) if re.fullmatch(p, n)), n)):
            with _DQ4_TEXTURES:
                d = textures[name].read()
            w, h = d.m_Width, d.m_Height
            if not w or not h:
                continue
            ident = "title.title_screen" if name.startswith("retro4_splash") else "res." + name
            out.append({"id": ident, "kind": "resources", "group": group, "name": None if ident == "title.title_screen" else name, "fit": True,
                        "atlas": f"/gallery/{key}/res.{name}.png", "cells": [[0, 0, w, h, 0, 0]],
                        "frames": [{"w": w, "h": h, "parts": [[0, 0, 0, 0, 1, 1, 0, 1]]}],
                        "orients": ["down"], "front": "down", "poses": {"down": 0}, "anims": [], "idle": None})
    return out


def _dq4_picture_res(key, name):
    """A texture of DQ IV as PNG bytes (drawn once, kept in data/cache/gallery), None if the game has none of that name."""
    import io
    file = lambda n: sources.DATA / "cache" / "gallery" / "mobile-dq4" / f"res-{n}.png"        # noqa: E731
    if file(name).is_file():
        return file(name).read_bytes()
    sheet = re.fullmatch(r"h\d+", name)
    with _DQ4_TEXTURES:
        textures = _dq4_textures(key)
        if name not in textures:
            return None
        for n in [n for n in textures if re.fullmatch(r"h\d+", n)] if sheet else [name]:      # (a character's sheet: all of them at once, a map asks for many)
            if not file(n).is_file():
                buf = io.BytesIO(); textures[n].read().image.convert("RGBA").save(buf, "PNG", compress_level=1)
                file(n).parent.mkdir(parents=True, exist_ok=True); file(n).write_bytes(buf.getvalue())
    return file(name).read_bytes()


# DQ IV's items: its item table (libdq4core.so, sound_contexts.DQ4_TABLES "item", 32 bytes a row: + 0 what a casino asks for it, + 4 its
# description's message (831002 the first one's, b0831000#0), + 0xa what a shop gives for it, + 0xc the mini medals it costs, + 0xe by
# how much it raises what + 0x1a says when worn, + 0x12 what it does used in battle (a row of the actions, below), + 0x18 its icon
# (MenuTexture, cells of 32 x 32, 32 a row), + 0x19 its kind, + 0x1c who may wear it, a bit each, + 0x1d its bit 3: cursed, 5: used out of battle): kinds 0
# weapons, 1 armour, 2 shields, 3 helmets, 4 accessories, 5, 6, 8 and 9 tools (Ra's mirror, the packed lunch and the mini medal apart:
# important), 7 and 10 important items, 11 unused (left out); the second steel strongbox (158: a copy of 137 for a step of the story)
# left out too. What Torneko says of it (param::AppriseItem, "opinion": messages from 806002, b0806000#0), but what he says of others too.
DQ4_ITEM_KINDS = {0: "weapon", 1: "armor", 2: "shield", 3: "helmet", 4: "accessory", 5: "tool", 6: "tool", 7: "key", 8: "tool", 9: "tool", 10: "key"}
DQ4_KEY_ITEMS, DQ4_NOT_ITEMS = (127, 128, 132), (0, 158)
DQ4_RAISES = {1: "atk", 2: "def", 3: "str", 4: "agi", 5: "wis", 6: "luck"}     # (status::HaveEquipment::calcEffect)
DQ4_STAT_NAMES = {"str": 6, "agi": 7, "res": 8, "wis": 9, "luck": 10, "atk": 11, "def": 12, "hp": 13, "mp": 14}      # (b1006000#<n>)
DQ4_WEARERS = ((192, 1), (193, 2), (194, 3), (195, 4), (196, 5), (197, 6), (198, 7), (199, 8), (200, 9), (209, 25))      # (their icons, their numbers: maps4.MEMBERS)
# what they do (the hub's texts gl.ifx.<effect>, its numbers after it), as the game's code does it: status::BaseAction (checkActorDouble,
# checkActorKaishin, checkItem*, checkTarget*, execAddDamageItemForceE, execActionDefenceException), HaveStatusInfo (getBaseAgility,
# getBaseDefence, addHp), PlayerStatus::setWalkEffect*, Encount::exec; a battle's use. in its actions: the damage, the HP and the MP
# read from the actions' table (dq4_items)
DQ4_FX = {9: [["use.cards"]], 13: [["use.banish"]], 15: [["metal"]], 16: [["one"], ["kill", 8]], 17: [["cost", 3]], 19: [["wild"]], 20: [["recoil"]],
          21: [["dragons"]], 22: [["twice"]], 24: [["sleep", 3], ["use.sleep"]], 25: [["numb", 8]], 28: [["leech"]], 29: [["drain", 8], ["use.fizzle"]],
          31: [["bare"], ["use.sap"]], 34: [["use.dispel"]], 35: [["use.laugh", 8]], 37: [["twice"], ["part", 75]], 38: [["kill", 8]], 39: [["group"]],
          40: [["all"]], 41: [["poison", 6]], 42: [["leech"]], 53: [["magic"]], 57: [["breath", 20]], 58: [["dodge", 8]], 59: [["magic"]], 60: [["fires"]],
          61: [["absorb", 8]], 62: [["magic"], ["ward.dc", 2]], 63: [["spikes"]], 65: [["fires"]], 66: [["magic"]], 67: [["calm"]], 68: [["walkhurt", 4]],
          69: [["reflect", 3]], 70: [["fire"], ["slow"]], 72: [["magic"]], 75: [["breath", 5]], 76: [["breath", 15]], 77: [["magic"], ["mirror"]],
          78: [["use.banish"]], 79: [["breath", 25]], 80: [["breath", 30], ["use.bounce"]], 81: [["breath", 40], ["use.nospell"]], 82: [["breath", 30]],
          89: [["ward.scp", 3]], 90: [["mad"]], 91: [["ward.c", 3]], 92: [["walkmp", 2]], 93: [["ward.scp", 3]], 94: [["ward.sdp", 3]], 95: [["agi2"]],
          96: [["use.clear"]], 97: [["ondeath", "b1003000#26"]], 98: [["ondeath", "b1003000#62"]], 102: [["breaks"]], 103: [["walkmp", 4], ["ward.scp", 3]],
          104: [["alone"]], 105: [["walkexp"]], 106: [["walkhp", 2]], 142: [["use.fizzle"]], 163: [["breath", 40]], 164: [["fires"]], 165: [["fire"]],
          166: [["fire"]], 168: [["breath", 15]], 171: [["ward.scp", 3]]}
DQ4_SEEDS = {117: "str", 118: "agi", 119: "wis", 120: "res", 121: "hp", 122: "mp"}


def _dq4_words(text):
    """A message of the game in one line, without its codes and who says it (none: one whose words the game fills in)."""
    from translation.analysis import DS_GLYPHS
    text = re.sub(r"@a.*?@b|@c.*|@[a-z0-9]?", "", text or "", flags=re.S)
    for glyph, char in DS_GLYPHS.items():                    # (the European DS games' marks: the French one's after a space)
        text = text.replace(glyph, "\xa0" + char if glyph in "ⓠⓡⓢⓣ" else char)
    return "" if "%" in text else re.sub(r"^[^\s「：]{1,9}[「：]", "", re.sub(r"[^\S\xa0]+", " ", text).strip())


def _dq4_used(row, anywhere):
    """What an action of DQ IV's does that is told in numbers: [an effect of gl.ifx, its least, its most] (`anywhere`: not in battle only; param::ActionParam: + 0x2c to
    the monsters, + 0x30 to the party, the least and the most, + 0x38 what it does, + 0x43's bits 5-7 for whom, + 0x44's 0-2 for how many)."""
    least, most, mine, ours = struct.unpack_from("<4H", row, 0x2C)
    what, alone, many = row[0x38], row[0x43] >> 5 == 1, row[0x44] & 7
    if what == 1 and most:
        return [f"use.hit{many}", least, most]
    if what == 2 and ours < 1000:
        return [f"heal{many}" if anywhere else f"use.heal{0 if alone else many}", mine, ours]
    return ["mp0" if alone else "mp1", mine, ours] if what == 5 else None


def dq4_items():
    """DQ IV's items the glossary lists: [{n, kind, icon, wear: who may (DQ4_WEARERS), atk, def...: its bonus, sell, tokens, medals, fx: [[an
    effect, its numbers]], about: its description's key, said: the keys of what Torneko says of it}] ([] without the game's files), read once."""
    import zipfile
    from . import sound_contexts
    key = "mobile/dq4"
    try:
        if not _dq456_ready(key):
            return []
        libs = _dq456_files(key)[1]
        stamp = (str(libs), libs.stat().st_size, libs.stat().st_mtime)
        if _DQ4.get("items", (None,))[0] != stamp:
            with zipfile.ZipFile(libs) as z:
                lib = z.read("lib/arm64-v8a/libdq4core.so")
            rows, actions, opinions = (sound_contexts._dq4_table(lib, x) for x in ("item", "action", "opinion"))
            opinions = [struct.unpack("<7I", r) for r in opinions]
            often = [m for r in opinions for m in r]
            out = []
            for n, r in enumerate(rows):
                kind = "key" if n in DQ4_KEY_ITEMS else DQ4_ITEM_KINDS.get(r[0x19])
                if kind and n not in DQ4_NOT_ITEMS:
                    tokens, about, sell, medals, value, battle, who = struct.unpack_from("<IIxxHHHxxHxxxxxxxxH", r)
                    raises = DQ4_RAISES.get(r[0x1A])
                    use = ["raise", DQ4_SEEDS[n], *struct.unpack_from("<2H", actions[battle], 0x30)] if n in DQ4_SEEDS else _dq4_used(actions[battle], r[0x1D] & 0x20)
                    out.append({"n": n, "kind": kind, "icon": r[0x18], "wear": [k for k in range(len(DQ4_WEARERS)) if who >> k & 1], "sell": sell or None,
                                "tokens": tokens or None, "medals": medals or None, "about": f"b0831000#{about - 831002}",
                                "said": [f"b0806000#{m - 806002}" for m in opinions[n] if m and often.count(m) == 1],
                                "fx": DQ4_FX.get(n, []) + ([use] if use else []) + ([["cursed"]] if r[0x1D] & 8 else []),
                                **({raises: value} if raises and value else {})})
            _DQ4["items"] = (stamp, out)
        return _DQ4["items"][1]
    except Exception:
        return []


def dq4_monsters():
    """DQ IV's monsters the gallery shows: [(number, boss)] ([] without the game's files); read from its tables and names
    alone (its pictures not drawn: the prices at once)."""
    import zipfile
    from . import sound_contexts
    key = "mobile/dq4"
    try:
        if not _dq456_ready(key):
            return []
        if _DQ4.get("read"):
            return [(m["n"], m["boss"]) for m in _DQ4["read"][0]]
        apk, libs = _dq456_files(key)
        with zipfile.ZipFile(libs) as z:
            lib = z.read("lib/arm64-v8a/libdq4core.so")
        english = sound_contexts._apk_texts(key, "en", [DQ4_NAMES])
        with zipfile.ZipFile(apk) as z:
            names = set(z.namelist())
        at, rows = DQ4_GRAPHICS
        out, fights = [], dq4_bosses()
        for n in range(rows):
            tex, anim = struct.unpack_from("<Hh", lib, at + 4 * n)
            raw = english.get(f"{DQ4_NAMES}#{n}", "")
            if not ((tex, anim) == (0, 0) and n or "@4" not in raw or "DUMMY" in raw or f"assets/monster/m{anim:03d}.dssa" not in names or n in DQ4_HIDDEN):
                out.append((n, "@3" not in raw or n in fights))
        return out
    except Exception:
        return []
