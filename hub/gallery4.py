"""Dragon Quest IV, V and VI's part of the gallery (hub/gallery.py): their monsters, their battles' scenery, their places, items, boss fights,
pictures, read from the player's own files (what DQ V and VI keep elsewhere than DQ IV: hub/gallery56.py)."""

import functools, json, re, struct, threading

from translation import sources
from translation.pack import pack_path


# --- Dragon Quest IV (mobile): its Bestiary as Dragon Warrior's, each monster on its battle's scenery, from the player's files (read in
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
#   FEET (the monsters stand 9.95 units from the camera, a pixel of theirs a pixel of the screen); one for each time of
#   day (TIMES: day, evening, night; the dawn has the night's). Without the port's cache: no scenery.
# Its name: the game's (b1002000, its number; hub/sound_contexts.py game_names); a boss: no indefinite article in its English
# name (a name of its own). The graphics without a name (parts of the last boss's forms) and those without an animation:
# not yet. shortcut: the effects of another texture (flag 0x40) are not drawn; their texture's choice still to read.
DQ4 = "mobile/dq4"
DQ456_GALLERY = (DQ4, "mobile/dq5", "mobile/dq6")
DQ4_GRAPHICS = (0xC94F8, 326)
DQ4_TABLES = {"encount": (0xEA198, 256, 40, 168480), "monster_map": (0xED834, 201, 12, 636), "floor": (0xE297C, 544, 42, 256728),
              "special": (0xECB30, 128, 32, 73332), "sea": (0xFD019, 1, 256, 396)}
DQ4_FIGHT_OPS = (120, 136, 270, 356)
DQ4_FPS = 30
DQ4_NAMES = "b1002000"
DQ4_SCENE, DQ4_SCENE_K = (256, 192), 4                       # (the DS's screen; the sceneries' pictures: so many times larger)
PITCH = {DQ4: 0.703125}                                      # (the battle camera's: DQ V's and VI's level)
FEET = {DQ4: (128, 114), "mobile/dq5": (128, 117), "mobile/dq6": (128, 117)}      # (where a monster's feet are on that screen)
# the ground of a world's tile (FieldPlayerManager::getLandType: 1 grass, 2 flowers, 3 sand, 4 forest, 5 hills, 7 the coast, 8 and 9 the sea, 10 a
# swamp) -> its battle scenery
DQ4_LANDS = {1: "pl", 2: "pl", 3: "sd", 4: "wd", 5: "mt", 7: "pl", 8: "se", 9: "se", 10: "po"}
# the bosses whose later forms come by the game's own change of form (Psaro, Aamon, Kon the Knight, Nimzo, Murdaw, Mortamor): {the first: the numbers after it, one after the
# other}; the others' are stances of the same monster (Foo Yung's, Chow Mein's: an action of their own swaps them, the same stats and look, other moves)
CHANGES = {DQ4: {174: range(205, 211), 304: range(305, 310), 28: (212,), 137: (213,), 113: (214,)}, "mobile/dq5": {17: (35,), 231: range(232, 235)}, "mobile/dq6": {210: (211,), 238: range(239, 244)}}
PLAYED = {"mobile/dq5": {35}, "mobile/dq6": {240, 242}}         # (those DQ V's and VI's battles play; the others: a scene of the story between two battles)
TOLD = {"mobile/dq5": {232: ("dnboss", 320, 0)}}             # (that scene, played too: its map, the step of the story, the switch of its map that begins it; Nimzo's)
LIVES = {"mobile/dq5": {233: 232, 234: 232}}                 # (the same form with its HP again: Nimzo's second falls three times, BattleActorManager::execEndOfTurn)
# their order: the game's book's (param::BookData: a page 8 bytes, its monster the first u16; the monsters, then
# the bosses), those it lacks after another (Attila the Two to Knight Samson after Master Kung...); the mimic's copies of the party:
# its looks (one card); "Monsters" (the arena's group) not shown
DQ4_BOOK = (0xE22E8, 210)
AFTER = {DQ4: {175: 35, 176: 175, 177: 176, 178: 177, 171: 170, 194: 181, 174: 188, 304: 302, 212: 28, 213: 137, 214: 113, 173: 167},
         "mobile/dq5": {106: 222}, "mobile/dq6": {132: 15, 169: 69, 244: 238, 245: 238}}      # (DQ V, VI: stronger ones out of the book, met as those of the book: not bosses; Mortamor's hands)
DQ4_LOOKS, HIDDEN = {n: 122 for n in range(215, 225)}, {DQ4: {310}, "mobile/dq5": {224}, "mobile/dq6": set()}      # (DQ V's 224: a living statue met nowhere)
# met as another one is: Aamon's forms, the king slime (slimes together), the doubles of the party (mimics')
MET_AS = {DQ4: {306: 304, 307: 304, 308: 304, 309: 304, 107: 0, 214: 113, **dict.fromkeys(range(215, 225), 122)}, "mobile/dq5": {}, "mobile/dq6": {244: 238, 245: 238}}
# the fights whose scenery the engine chooses (BattleScriptManager::setEncountMap): Foo Yung and Chow Mein's, another each time they are beaten
DQ4_FIGHT_SCENES = {243: tuple("btldpou%d" % n for n in range(1, 10))}
# a battle's scenery by the time of day (StageStatus::getBtlMapName, DQ V's and VI's StageAttribute): dawn, day, evening, night
TIMES = {DQ4: {1: "n", 2: "d", 3: "e", 4: "n"}, "mobile/dq5": {1: "d", 2: "d", 3: "e", 4: "n"}, "mobile/dq6": {1: "d", 2: "d", 3: "d", 4: "n"}}
# the sceneries that have something before the monsters: a point of its top, how far under their feet it shows (DQ V: Bjørn the Behemoose behind the rampart; every scenery of the three games looked at)
FRONTS = {"btltd1": {"at": (0, 0.635, -5.948), "down": 22}}
AIR = 64                                                      # how high the monsters that fly stand, lined up apart from the others (DQ V, BattleMonsterDraw2::setAirMonsterHeight; DQ VI has none)
# the music of a battle where its row (+ 0) says none; that of a boss's last form, from the form it begins at (SoundManager::lastBossPlay; DQ VI: assets/script/battle.bin, its commands 452)
MUSICS = {DQ4: {0: 30, 210: 33, 306: 33}, "mobile/dq5": {0: 10}, "mobile/dq6": {0: 26, 240: 28, 242: 29}}
DQ4_STATS = ("gold", "exp", "mp", "hp", "atk", "def", "agi")
DQ4_DROP, DQ4_DROP_RATE, DQ4_RATES = 0x10, 0x1F, (1, 8, 16, 32, 64, 128, 256, 4096)       # (its row: the item it may drop, its chance, one in these, none above; MonsterStatus::getDropItem)
# its Maps (hub/maps4.py; the port's own 3D maps, its cache): each named by its place as the game's saves name it
# (profile::SaveLoad::getPlaceNameNo of libdq4core.so: a map's first two letters -> b1007000#<n>; the castles of Burland,
# Endor and Canalot, entered from their towns: by them)
DQ4_PLACE_OF = {"ca": 31, "cb": 26, "cc": 16, "cd": 17, "ce": 23, "cf": 15, "cg": 22, "ch": 30, "ci": 33, "cj": 36, "ck": 39, "dp": 41, "fk": 39, "ha": 31, "hc": 16, "hh": 30,
                "ma": 32, "mb": 49, "mc": 27, "md": 4, "me": 28, "mf": 7, "mh": 25, "mi": 11, "mj": 24, "mk": 37, "mm": 18, "mn": 19,
                "ml": 52, "mo": 21, "mq": 34, "mr": 35, "ms": 38, "sh": 20, "sm": 40, "ss": 50, "ss0": 28}      # (the town Hoffman builds: first the bazaar again)
_STATE = {k: {} for k in FEET}                    # (what was read of each game)
_DQ4_LOCK = __import__("threading").RLock()                 # (the models and the prices read at once: read once)
_DQ4_TEXTURES = __import__("threading").RLock()             # (its textures: UnityPy reads one thing at a time)
_DQ4_DRAWING = __import__("threading").Lock()


def _dq456_files(key):
    folder = sources.DATA / "games" / key
    return folder / "split_UnityDataAssetPack.apk", folder / "split_config.arm64_v8a.apk"


def _dq456_ready(key):
    from . import games as GAMES_
    return all(f.is_file() for f in _dq456_files(key)) and GAMES_.title_ready()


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


def _finer(cell):
    """A piece's picture made 4 times bigger, its edges followed (Scale2x, twice): what it is drawn from turned or scaled, so that its outlines stay whole (hub/web/models.js glFiner)."""
    import numpy as np
    from PIL import Image
    a = np.array(cell)
    a[a[..., 3] == 0] = 0
    a = a.reshape(-1, 4).view(np.uint32).reshape(a.shape[:2])
    for _ in range(2):
        p = np.pad(a, 1, "edge")
        up, down, left, right, out = p[:-2, 1:-1], p[2:, 1:-1], p[1:-1, :-2], p[1:-1, 2:], a.repeat(2, 0).repeat(2, 1)
        for (i, j), side, near, far, other in (((0, 0), left, up, down, right), ((0, 1), right, up, down, left), ((1, 0), left, down, up, right), ((1, 1), right, down, up, left)):
            out[i::2, j::2] = np.where((side == near) & (side != far) & (near != other), near, a)
        a = out
    return Image.fromarray(a.view(np.uint8).reshape(*a.shape, 4))


def draw_parts(out, sheet, cells, parts, k=1):
    """The pieces of a frame (_dq4_parts) drawn into a picture, on its own pixels, the gaps between them filled, as hub/web/models.js glParts and glJoined do; k: how many times larger the picture is, the
    pieces' pixels then clean squares, turned and scaled as they are."""
    import math
    import numpy as np
    from PIL import Image
    X, Y = np.meshgrid((np.arange(out.width) + 0.5) / k, (np.arange(out.height) + 0.5) / k)
    rim = np.zeros((out.height, out.width, 4), np.uint8)
    for ci, fl, x, y, sx, sy, rot, alpha in parts:
        u, v, w, h, mx, my = cells[ci]
        kx, ky, co, si = sx * (-1 if fl & 0x10 else 1), sy * (-1 if fl & 0x20 else 1), math.cos(rot), math.sin(rot)
        a, b, c, d = kx * co, kx * si, -ky * si, ky * co
        e, f, area = x - mx * a - my * c, y - mx * b - my * d, a * d - b * c
        if abs(area) < 1e-9 or not alpha:
            continue
        xs, ys = ([o + i * p * w + j * q * h for i in (0, 1) for j in (0, 1)] for o, p, q in ((e, a, c), (f, b, d)))      # (its corners: the part of the picture it covers)
        x0, y0, x1, y1 = max(0, int(min(xs) * k) - 2), max(0, int(min(ys) * k) - 2), min(out.width, int(max(xs) * k) + 3), min(out.height, int(max(ys) * k) + 3)
        if x0 >= x1 or y0 >= y1:
            continue
        P, Q = X[y0:y1, x0:x1], Y[y0:y1, x0:x1]
        piece, n = sheet.crop((u, v, u + w, v + h)), 1
        if k == 1 and abs(abs(a) - 1) + abs(abs(d) - 1) > 1e-3:
            piece, n = _finer(piece), 4
        across, down = ((P - e) * d - (Q - f) * c) / area, ((Q - f) * a - (P - e) * b) / area      # (from the picture's pixels to the piece's)
        texel = np.array(piece)[np.clip(np.floor(down * n), 0, piece.height - 1).astype(int), np.clip(np.floor(across * n), 0, piece.width - 1).astype(int)]
        more, less = (abs(c) + abs(d)) / 2 / k / abs(area), (abs(a) + abs(b)) / 2 / k / abs(area)
        on = (across >= 0) & (down >= 0) & (across < w) & (down < h)
        near = ~on & (across >= -more) & (down >= -less) & (across <= w + more) & (down <= h + less) & (texel[..., 3] > 200)
        rim[y0:y1, x0:x1][near] = texel[near]
        texel[~on] = 0
        texel[..., 3] = np.round(texel[..., 3] * alpha)
        out.alpha_composite(Image.fromarray(texel), (x0, y0))
    img = np.array(out)
    full = np.pad(img[..., 3] > 200, 1)
    gap = (img[..., 3] < 128) & (rim[..., 3] > 0) & ((full[:-2, 1:-1] & full[2:, 1:-1]) | (full[1:-1, :-2] & full[1:-1, 2:]))
    img[gap] = rim[gap]
    out.paste(Image.fromarray(img))


def _table_at(lib, table):
    """The rows of a table of libdq4core.so: where it starts, how many, their size, its ID just before."""
    start, n, size, ident = table
    if struct.unpack_from("<I", lib, start - 4)[0] != ident:
        raise ValueError(f"libdq4core.so: no table at {start:#x} (another version of the game?)")
    return [lib[start + size * i: start + size * (i + 1)] for i in range(n)]


def _dq4_table(lib, name):
    return _table_at(lib, DQ4_TABLES[name])


def _text(b):
    return b.split(b"\0")[0].decode("ascii", "replace")


def _scenery_of(name):
    """A battle scenery without its time of day; none for another map."""
    return re.sub(r"_[den]$", "", name) if name.startswith("btl") else None


def _dq4_field():
    """{an encounters' row: {battle scenery: the world's blocks it has it on}} of the worlds (param_map_tile1.dat to 3: chapters 1, 2 and 4, 3,
    5; seatile at sea: a row a block of 16 tiles; gottile and yamitile: the other two worlds' one row, never at sea; the scenery by the ground:
    FieldPlayerManager::getLandType, StageStatus::setBtlMapNameOnField)."""
    import numpy as np
    from . import maps4
    out, rows = {}, lambda name: maps4._asset(DQ4, f"param/param_map_{name}.dat")[4:]
    for n in range(3):
        c = maps4._field(DQ4, n)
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


def _dq4_places(lib, z, names):
    """{monster: {battle scenery: {where: how many}}}: its rows' maps' sceneries, the worlds' (where: ""), and those of the fights the maps'
    scripts start (cmd_encount: the scenery of the events, or the map's own; the two that BattleScriptManager::setEncountMap changes)."""
    from . import encounters
    rows, special = _dq4_table(lib, "encount"), _dq4_table(lib, "special")
    maps, field = {}, _dq4_field()
    for r in _dq4_table(lib, "monster_map"):
        maps.setdefault(struct.unpack_from("<H", r, 0)[0], set()).add(_text(r[3:11]))
    floor, out = _dq4_floors(lib), {}

    def met(row, scene, where, count=1):
        party = struct.unpack_from("<H", rows[row], 26)[0]
        mons = {m for m in struct.unpack_from("<12H", rows[row], 2) if m != 1000}
        if 0 < party < len(special):
            mons |= {m for m in (struct.unpack_from("<H", special[party], 2 + 6 * k)[0] for k in range(4)) if m and m != 1000}
        for m in mons if scene else ():
            places = out.setdefault(m, {}).setdefault(scene, {})
            places[where] = places.get(where, 0) + count
    for n in range(len(rows)):
        for name in maps.get(n, ()) if n else ():              # (a map of the row 0, the sea's first: none met there)
            met(n, floor.get(name, (None, None))[0], name)
        for scene, count in field.get(n, {}).items():
            met(n, scene, "", count)
    for row, _, name, sceneries in encounters.told(DQ4, z, len(rows), floor):
        for scene in sceneries:
            met(row, scene, name)
    return out


def _dq4_floors(lib):
    """{a map: (its battles' scenery, its events' one)}."""
    return {_text(r[2:10]): (_scenery_of(_text(r[10:21])), _scenery_of(_text(r[21:32]))) for r in _dq4_table(lib, "floor")}


def _places(key, lib, z, names, english):
    """_dq4_places, or DQ V's and VI's (hub/gallery56.py). Another form of a boss (the same name), those met with it: its own."""
    from . import gallery56
    out = _dq4_places(lib, z, names) if key == DQ4 else gallery56.places(key, z, lib)
    for m in sorted(english):
        first = MET_AS[key][m] if m in MET_AS[key] else next((k for k in sorted(out) if english.get(k) == english[m]), None)
        if m not in out and first in out:
            out[m] = out[first]
    return out


def _dq4_cache_folders(key="mobile/dq4"):
    import os
    return [os.environ.get("DQ_MAP_CACHE") if key == "mobile/dq4" and os.environ.get("DQ_MAP_CACHE") else str(sources.DATA / "cache" / "ports" / key.split("/")[1])]


def _dq4_map_cache(key, name, day_first=True):
    """The port's own map `name` (its cache: the maps the port made from the APK; a battle scenery its day's first), None without it."""
    import os, pickle
    folders = _dq4_cache_folders(key)
    for base in (f"{name}_d", name, f"{name}_e", f"{name}_n") if day_first else (name, f"{name}_d", f"{name}_e", f"{name}_n"):
        for d in folders:
            f = os.path.join(d, f"map15_{base}.pkl")
            if os.path.isfile(f):
                with open(f, "rb") as fh:
                    return pickle.load(fh)
    return None


def _dq4_camera(key, aspect):
    """The battle camera at rest (the port's camera.py _battle_camera, its constants): (its matrix, the scenery's)."""
    import math
    import numpy as np
    ex, ey = PITCH.get(key, 0.0), -360.0                    # (the engine's angle (-0.703125, 180, 0): euler (-x, -(y + 180), z))
    cx, sx, cy, sy = math.cos(math.radians(ex)), math.sin(math.radians(ex)), math.cos(math.radians(ey)), math.sin(math.radians(ey))
    R = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]]) @ np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]])
    pos, fw, top = np.array([0.0, 4.75, -39.8125]), R @ np.array([0.0, 0.0, 1.0]), R @ np.array([0.0, 1.0, 0.0])
    right = np.cross(top, fw); right /= np.linalg.norm(right); top = np.cross(fw, right)
    th = math.tan(math.atan(math.tan(math.radians(48.0 * 4 / 3) / 2) / (4 / 3)))      # (its field of view: 48 x 4/3 across a 4/3 screen)
    n, f = 0.25, 2000.0                                      # (500 in the game's own settings: the sky of fifteen sceneries goes further, cut there)
    M = np.zeros((4, 4))
    M[0, :3], M[0, 3] = right / (th * aspect), -pos @ right / (th * aspect)
    M[1, :3], M[1, 3] = top / th + 0.04 * fw, -pos @ top / th - 0.04 * (pos @ fw)     # (SceneCamera.s_yOffset: the image 0.04 higher)
    M[2, :3], M[2, 3] = fw * (f + n) / (f - n), -pos @ fw * (f + n) / (f - n) - 2 * f * n / (f - n)
    M[3, :3], M[3, 3] = fw, -pos @ fw
    return M, M @ np.diag([6.0, 6.0, 6.0, 1.0])


def _dq4_raster(c, W, H, project, img, sharp=False):
    """A 3D map's triangles drawn into `img` (H x W x 3 floats): textured, their vertices' colours, their alpha cut at a half;
    project(positions) -> (x, y on the picture, w: perspective, depth: nearer smaller); sharp: each shows one pixel of a texture. -> the depth of each pixel (inf: none)."""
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
            if sharp:
                tx, ty = np.floor(tx + 0.5), np.floor(ty + 0.5)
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


def _dq4_scene(key, c, k, sharp=False):
    """A battle scenery drawn (_dq4_raster, at the battle camera; the sky its FETC colour) -> RGB picture of DQ4_SCENE, k times larger."""
    import numpy as np
    from PIL import Image
    W, H = (v * k for v in DQ4_SCENE)
    _, MS = _dq4_camera(key, W / H)
    img = np.zeros((H, W, 3), np.float32); img[:] = c.get("background") or (0, 0, 0)

    def project(pos):
        P = np.c_[pos, np.ones(len(pos))] @ MS.T
        w = P[:, 3]
        return (P[:, 0] / w * 0.5 + 0.5) * W, (0.5 - P[:, 1] / w * 0.5) * H, w, w
    groups = {g: _dq4_near(*a, MS[3]) for g, a in c["groups"].items() if a[1] is not None and a[2] is not None}
    _dq4_raster({**c, "groups": {g: a for g, a in groups.items() if len(a[0])}}, W, H, project, img, sharp)
    return Image.fromarray((np.clip(img, 0, 1) * 255).astype(np.uint8))


# the version of what each reading of DQ IV keeps (_dq4_kept): raised when the code that makes it changes (this file, hub/maps4.py,
# hub/sound_contexts.py), so that an update of the hub does not read DQ IV again, many seconds, when it
# changes something else (the game's page long to come after each update)
TAKES, SCENES = "take3", ("scene4", "scene6s")               # (what a container shows, a scenery as large as the game's own, a small one: their files' names)
DQ4_KEPT = {"monsters": 10, "sold": 2, "found": 2, "given": 2, "games": 3, "groups": 7, "holds": 3}


ASLEEP = {DQ4: 801485, "mobile/dq5": 801662, "mobile/dq6": 801997}      # (the message of one that sleeps)


def _dozed(key):
    """A monster that slept as its actions were recorded (before 0.16.0, none of them awake): recorded again. -> their names"""
    import zlib
    out = []
    for f in _kept_folder(key).glob(f"view{BEFORE}-*.z"):
        name = f.name[len(f"view{BEFORE}-"):-2]
        try:
            acts = json.loads(zlib.decompress(f.read_bytes())).get("acts", ()) if name.isdigit() else ()
        except (ValueError, zlib.error):                     # (a file cut short)
            continue
        if any("state" not in a and [m[1] for m in a.get("said", ())[:1] if len(m) > 1] == [ASLEEP[key]] for a in acts):
            f.unlink()
            out.append(name)
    for f in _kept_folder(key).glob(f"said{VIEWS}-*.json") if out else ():
        kept = json.loads(f.read_text("utf-8"))
        f.write_text(json.dumps({**kept, "views": {k: v for k, v in kept["views"].items() if k not in out}}, ensure_ascii=False, separators=(",", ":")), "utf-8")
    return out


def tidy():
    """What an older version of the hub kept and nothing reads any more (drawn or recorded otherwise since: another number in its name), deleted."""
    for key in ASLEEP:
        for f in _kept_folder(key).glob(f"said{BEFORE}-*.json"):      # (the same texts, but those out of a battle: each recorded again, for someone who needs it)
            kept = json.loads(f.read_text("utf-8"))
            kept["views"] = {name: texts for name, texts in kept.get("views", {}).items() if name[0] != "f"}
            f.with_name(f.name.replace(str(BEFORE), str(VIEWS), 1)).write_text(json.dumps(kept, ensure_ascii=False, separators=(",", ":")), "utf-8")
            f.unlink()
        for f in _kept_folder(key).glob(f"view{BEFORE}-f*.z"):
            f.unlink()
        for f in _kept_folder(key).glob("view*-*-[13]*.z"):
            if cast_name(name := f.stem.split("-", 1)[1]) != name:
                f.unlink()
        for f in _kept_folder(key).glob(f"said{VIEWS}-*.json"):      # (before 0.18.0, the name of an item used in DQ VI was not there)
            if "<ERR" in (text := f.read_text("utf-8")):
                kept = json.loads(text)
                kept["views"] = {name: texts for name, texts in kept["views"].items() if "<ERR" not in json.dumps(texts)}
                f.write_text(json.dumps(kept, ensure_ascii=False, separators=(",", ":")), "utf-8")
        _dozed(key)
    now, cache = (TAKES, *SCENES, f"view{VIEWS}", f"view{BEFORE}", f"said{VIEWS}", SHEETS), sources.DATA / "cache"
    for f in (cache / "gallery").glob("mobile-*/*"):
        if f.suffix == ".pickle" and f.stem.split("-")[0] not in DQ4_KEPT or re.match(r"(take|scene|view|said|sheet)\d|res-h\d", f.name) and f.name.split("-")[0] not in now:
            f.unlink()
    for f in (*(cache / "gallery").glob("slime-*.png"), *(cache / "gallery").glob("slime2-*.png"), cache / "hub-battles.json"):
        f.unlink(missing_ok=True)


def _kept_folder(key):
    return sources.DATA / "cache" / "gallery" / key.replace("/", "-")


def _dq4_kept(key, name, files, make):
    """What `make` reads of a game's files (many seconds), kept on the disk until they, or its version (DQ4_KEPT), change; and in
    memory once read (a monster's actions and the gallery's models were read from the disk again each time they were asked).
    Its value is shared: never changed by those who ask for it."""
    now = [(str(x), x.stat().st_size, x.stat().st_mtime) for x in files] + [("version", DQ4_KEPT[name.split("-")[0]])]
    return sources.kept(f"gallery/{key.replace('/', '-')}/{name}", now, make)


def _dq4_read(key):
    """(models without their names, {texture: PNG bytes}) of a game, read once (again when its files change)."""
    with _DQ4_LOCK:
        return _dq4_read_now(key)


def _dq4_read_now(key):
    (apk, libs), kept = _dq456_files(key), _STATE[key]
    stamp = tuple((str(f), f.stat().st_size, f.stat().st_mtime) for f in (apk, libs))
    if kept.get("stamp") != stamp:
        out, pictures, shops = _dq4_kept(key, "monsters", (apk, libs), lambda: _dq4_monsters(key, apk, libs))
        kept.update(stamp=stamp, read=(out, pictures), shops=shops)
    return kept["read"]


def _library(key, libs):
    def read():
        with sources.Zip(libs) as z:
            return z.read(f"lib/arm64-v8a/lib{key.split('/')[1]}core.so")
    return sources.latest(("library", key), sources.stamp(libs), read)


def _name(key, n):
    """The message of a monster's name (DQ V, VI: its number less one)."""
    from . import sound_contexts
    return f"{DQ4_NAMES}#{n - sound_contexts.MONSTER_NAME[int(key[-1])]}"


def _stats(key, params, n):
    """(A monster's stats, the item it may drop or none, one time in how many)."""
    if key != DQ4:
        from . import gallery56
        return gallery56.stats(key, n)
    if 4 + 60 * (n + 1) > len(params):
        return {}, None, None
    rate = params[4 + 60 * n + DQ4_DROP_RATE]
    drop = struct.unpack_from("<H", params, 4 + 60 * n + DQ4_DROP)[0] if rate < len(DQ4_RATES) else 0
    return dict(zip(DQ4_STATS, struct.unpack_from("<7H", params, 4 + 60 * n + 2))), drop or None, DQ4_RATES[rate] if drop else None


def _resists(key, params, n):
    """A monster's level of resistance to each family of spells (hub/odds.py FAMILIES), 0 none to 3 the most."""
    from . import gallery56, odds
    row = params[4 + 60 * n:4 + 60 * n + 60] if key == DQ4 else gallery56.rows(key, "monster")[n]
    of = odds.levels(key, row) if len(row) > 0x31 else {}
    return [of.get(f, 0) for f in range(len(odds.FAMILIES[odds.V[key]]))]


def _dq4_monsters(key, apk, libs):
    """A game's monsters: (models without their names, {texture: PNG bytes}, {an item sold: its price})."""
    import io
    from . import gallery56, games as GAMES_, sound_contexts
    GAMES_._sound_stand_in()
    import UnityPy
    lib = _library(key, libs)
    at, rows = DQ4_GRAPHICS
    english = sound_contexts._apk_texts(key, "en", [DQ4_NAMES])
    pictures, out = {}, []
    with sources.Zip(apk) as z:
        names = z.namelist()
        graphics = [struct.unpack_from("<Hh", lib, at + 4 * n) for n in range(rows)] if key == DQ4 else gallery56.graphics(key, z, lib)
        says = lambda n: english.get(_name(key, n), "")       # noqa: E731
        places = _places(key, lib, z, names, {n: says(n) for n, g in enumerate(graphics) if g != (0, 0)})
        book, air = (set(), ()) if key == DQ4 else (set(gallery56.book(key)), [n for n, r in enumerate(gallery56.rows(key, "monster")) if r[0x28] & 1])
        params = z.read("assets/param/param_monster_monster.dat") if key == DQ4 else None
        env = UnityPy.load(z.read("assets/bin/Data/datapack.unity3d"))
        textures = {o.peek_name(): o for o in env.objects if o.type.name == "Texture2D"}
        for n, (tex, anim) in enumerate(graphics):
            raw = says(n)
            file = f"assets/monster/m{anim:03d}.dssa"
            if (tex, anim) == (0, 0) and n or "@4" not in raw or "DUMMY" in raw or file not in names or f"m{tex:03d}" not in textures or n in HIDDEN[key]:
                continue
            if key != DQ4 and n not in book and n not in places:      # (met nowhere: the game's own tests)
                continue
            data = z.read(file)
            head, off, size = struct.unpack_from("<I", data, 0x14)[0], *struct.unpack_from("<II", data, 0x20)
            if not size:
                continue
            cells, frames, _ = _dssa(data, head + off)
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
            drawn, steps, times = [], [], []                    # (each picture of its moves once, how long it stays)
            for f in frames:
                f = _dq4_parts(f, index, x0, y0)
                if f not in drawn:
                    drawn.append(f)
                if steps and steps[-1] == drawn.index(f):
                    times[-1] += 1
                else:
                    steps.append(drawn.index(f))
                    times.append(1)
            stats, drop, rate = _stats(key, params, n)
            where = sorted(places.get(n, {}).items(), key=lambda kv: -sum(kv[1].values())) or [("btl_pl", {"": 1})]      # (the most met first)
            out.append({"id": f"m{n:03d}", "kind": "monsters", "n": n, "key": _name(key, n), "boss": "@3" not in raw or n in DQ4_BOSSES if key == DQ4 else n not in book and AFTER[key].get(n) not in book, "stats": stats, "drop": drop, "rate": rate, **({"air": AIR} if n in air else {}), "joins": gallery56.joins(key, n), "resist": _resists(key, params, n),
                        "scenes": [{"id": scene, "at": sorted(at, key=lambda k: -at[k])} for scene, at in where],
                        "at": [FEET[key][0] + x0, FEET[key][1] + y0], "feet": list(FEET[key]), "atlas": f"/gallery/{key}/m{tex:03d}.png", "cells": [cells[c] for c in used],
                        "frames": [{"w": x1 - x0, "h": y1 - y0, "parts": f} for f in drawn],
                        "shape": anim, "orients": ["down"], "front": "down", "poses": {"down": 0}, "idle": "idle",
                        "anims": [{"id": "idle", "steps": [{"orient": "down", "frames": steps, "times": times}]}]})
    return _dq4_order(key, out, lib), pictures, _dq4_shops(key, lib)


# --- what a monster does in its battle, as the game's own engine plays it (the port's core/battle_view.py, in the process of hub/maps4.py): its actions, a boss's changes of
# form, a monster's of a fight of the story among those it is met with, each recorded once, kept (VIEWS: raised when what is recorded changes; BEFORE: those recorded without what their numbers may be,
# shown as they are until it is added: counted) ---
VIEWS, BEFORE = 8, 7


def _action_row(key, n):
    from . import gallery56, sound_contexts
    return sound_contexts._dq4_table(_library(key, _dq456_files(key)[1]), "action")[n] if key == DQ4 else gallery56.rows(key, "action")[n]


def _actions(key):
    """The numbers of every action a monster of a game has (param_monster_monster.dat: + 0x12, six of them; DQ V and VI: gallery56.ACTIONS)."""
    from . import gallery56, maps4
    if key != DQ4:
        return sorted({a for r in gallery56.rows(key, "monster") for a in struct.unpack_from("<6H", r, gallery56.ACTIONS[gallery56.V_GAMES[key]])})
    d = maps4._asset(key, "param/param_monster_monster.dat")
    return sorted({a for at in range(4, len(d) - 59, 60) for a in struct.unpack_from("<6H", d, at + 0x12)})


def dq4_view(key, n, to=None, fight=None, quick=False):
    """A monster's actions, its change into the form `to`, or those of the nth monster of a fight of the story (its row), for the page (hub/web/fights.js), JSON bytes compressed: {cells, acts}, {cells, to, frames, sounds}
    or {cells, acts, troop: [[a monster, its feet from the middle: x, y]]}, null for a change no battle plays; None without the engine. (quick: the engine's answer, what its numbers may be alone.)"""
    import zlib
    from . import maps4
    f = view_file(key, f"{n if fight is None else f'b{fight}-{n}'}{f'-{to}' if to else ''}")
    if not quick and _view_kept(f):
        return _view_kept(f)
    known = {m["n"]: m for m in _dq4_read(key)[0]}
    fights = [z for z in _dq4_kept(key, "groups", _dq456_files(key), lambda: None)["zones"] if "line" in z] if fight is not None or to else []
    line = next((z["line"] for z in fights if z["id"] == f"b{fight}"), []) if fight is not None else None
    if n >= len(line) if line is not None else n not in known or to is not None and to not in known:
        return None
    told = TOLD.get(key, {}).get(to)
    if to is not None and not told and to not in PLAYED.get(key, known):
        return zlib.compress(b"null")
    if told:
        got = maps4.engine(key).ask({"between": told, "sizes": _view_sizes(key)})
        return got and _keep_view(f, {**got, "scene": {"map": told[0], **got["scene"], "moment": {**maps4.moment(got["scene"]["moment"]), "exits": {}}}})
    chain = next(({c, *later} for c, later in CHANGES[key].items() if to in later), ())
    row, sizes = next((z["row"] for z in fights if len(z["line"]) == 1 and z["line"][0] in chain), None), _view_sizes(key)      # (a boss's change: in its own fight)
    got = maps4.engine(key).ask({"view": n, "fight": fight, "sizes": sizes, "quick": quick} if line else {"view": n, "stances": [] if to else [n], "changes": [[_before(key, to), to]] if to else [], "row": row, "sizes": sizes, "quick": quick})
    return got if quick else got and _keep_view(f, got if line else {**{k: got[k] for k in ("cells", "solids") if k in got}, **(got["changes"][0] if to else {"acts": got["acts"]})})


def cast_name(name):
    """The name what dq4_cast makes is kept under: aimed at the second of a group, another one than before 0.18.0 (a blow went to the first all the same)."""
    return re.sub(r"^([swcu]\d+-[13])(?!x)", r"\1x", name)


def dq4_cast(key, name, quick=False):
    """What an action of the party's ("s<it>"), a weapon ("w<item>", "c<item>": a critical hit) or an item used ("u<item>") does, as dq4_view gives a monster's, with what may come with it: "-<which of
    the dummies it is aimed at>", then "-a<the additions that come, a bit each>" or "-p<which of its outcomes>" (adds: how many each is drawn among: it comes once in so many; picks: how many outcomes,
    each as often). None: no engine. (quick: as dq4_view.)"""
    from . import allies, maps4
    what, aim, how, which = re.fullmatch(r"([swcu]\d+)(?:-([0-3]))?(?:-([ap])(\d+))?", name).groups()
    reach = allies.reach(key, what)
    aim = {1: int(aim or 0), 2: int(aim or 0) // 2 * 2}.get(reach, 0)
    f = view_file(key, cast_name(f"{what}-{aim}" + (f"-{how}{which}" if how else "")))
    if not quick and _view_kept(f):
        return _view_kept(f)
    more = {"adds" if how == "a" else "pick": int(which)} if how else {}
    got = maps4.engine(key).ask({"view": allies.dummy(key), "party": {**allies.turn(key, what, aim), **more}, "sizes": _view_sizes(key), "quick": quick})
    return got if quick else got and _keep_view(f, got)


def counted(key, name):
    """A view recorded before what its numbers may be was (BEFORE), with it, under its new name; those aimed at another of the dummies with the first one's. A change of form: as it was."""
    import zlib
    party = re.fullmatch(r"([swcu]\d+)-(\d)(.*)", name)
    if party and party[2] != "0":
        return
    fight, n, to = re.fullmatch(r"(?:b(\d+)-)?(\d+)(-\d+)?", name).groups() if not party else (None, None, None)
    acts = []
    if not to:
        got = dq4_cast(key, name, True) if party else dq4_view(key, int(n), fight=fight and int(fight), quick=True)
        if not got:
            return
        acts = got["acts"]
    for n in [f"{party[1]}-{i}{party[3]}" for i in range(4)] if party else [name]:
        was, left = view_file(key, n, BEFORE), list(acts)
        if was.is_file():
            view = json.loads(zlib.decompress(was.read_bytes()))
            for a in (view or {}).get("acts", ()):
                same = next((i for i, b in enumerate(left) if all(a.get(k) == b.get(k) for k in ("of", "action", "state"))), None) if a.get("said") else None
                a["numbers"] = left.pop(same)["numbers"] if same is not None else []
            view_file(key, n).write_bytes(zlib.compress(json.dumps(view, separators=(",", ":")).encode(), 6))
            was.unlink()


def outside(key):
    """What of the Skills tab is used out of a battle, in one too or not: {its number there: [the action a menu has of it, what the one it is for needs (allies.turn), whether it is for everyone]}."""
    from . import allies
    return {s["n"]: [s["out"] or s["n"], allies.turn(key, f"s{s['n']}")["needs"], s["many"] > 2] for s in allies.listing(key, "en-us")["skills"] if s["field"]}


def dq4_out(key, name):
    """What an action of outside() ("f<it>-<where: 0 a town, 1 a cave, 2 a world>") says and sounds out of a battle: one act, as dq4_view gives a monster's; those of the game asked together, a few seconds."""
    from . import allies, maps4
    f = view_file(key, name)
    if not f.is_file():
        town, cave = allies.OUT[allies._v(key)]
        casts, (world, place) = outside(key), maps4.outside(key)[town]
        got = maps4.engine(key).ask({"casts": list(casts.values()), "places": [[town, None], [cave, None], [f"world{world}", 0x7000 | place]]})
        if not got:
            return None
        for where, rows in enumerate(got["casts"]):
            for n, act in zip(casts, rows):
                _keep_view(view_file(key, f"f{n}-{where}"), {"cells": [], "acts": [act]})
    return f.read_bytes() if f.is_file() else None


def said(key, lang):
    """{a view (dq4_view's, dq4_cast's name): [[what the game's window says, one message after another] an action]} of those recorded, in the language the game shows for this one of the hub (NOBODY: what its
    hero is called), written by the game's own engine; kept, those not read yet added. An action of the party's is its first member's who has it."""
    reads = saying(key, lang)
    while True:
        try:
            next(reads)
        except StopIteration as end:
            return end.value


def saying(key, lang):
    """said(), its views read a hundred at a time. -> (how many are, out of how many), as it goes"""
    import zlib
    from . import allies, games, maps4
    with _SAID:
        f, patched = _kept_folder(key) / f"said{VIEWS}-{lang}.json", lang in games.status(key)["patch_languages"]
        stamp = games._stamp(key, lang) if patched else str(sources.stamp(pack_path(key, lang)) or "")      # (a language of the game: what was corrected in it)
        kept = json.loads(f.read_text("utf-8")) if f.is_file() else {}
        if kept.get("stamp") != stamp:
            kept = {"stamp": stamp, "views": {}}
        views, first = kept["views"], f"view{VIEWS}-"
        new = sorted({x.name[len(first):-2] for v in (VIEWS, BEFORE) for x in f.parent.glob(f"view{v}-*.z")} - set(views)) if f.parent.is_dir() else []
        if new:
            has = {f"s{s['n']}": s["by"][0][0] for s in allies.listing(key, "en-us")["skills"] if s["by"]}
            folder = str(games.build(key, lang, games.patched_dir(key, lang))) if patched else None
            for i in range(0, len(new), 100):
                yield i, len(new)
                rows, ask = {}, []
                for name in new[i:i + 100]:
                    got, who = json.loads(zlib.decompress((view_file(key, name) if view_file(key, name).is_file() else view_file(key, name, BEFORE)).read_bytes())) or {}, has.get(re.sub("^f", "s", name.split("-")[0]), 1) if name[0] in "swcuf" else None
                    rows[name] = [[[n, [[*m[:3], who, *m[4:]] if who and m[2] == PARTY_NAME and m[3] == 1 else m for m in made if m[3] or m[2] != ITEM_NAME]] for _, n, made in (x for x in a.get("said", ()) if len(x) > 1)] for a in got.get("acts", ())]
                    ask += [x for a in rows[name] for x in a]
                texts = iter((maps4.engine(key).ask({"said": ask, "language": lang, "folder": folder, "hero": NOBODY}) or {}).get("said") or [None] * len(ask))
                views.update({name: [[next(texts) for _ in a] for a in acts] for name, acts in rows.items()})
            f.write_text(json.dumps(kept, ensure_ascii=False, separators=(",", ":")), "utf-8")
        return views


_SAID, NOBODY, PARTY_NAME, ITEM_NAME = threading.Lock(), "\u00a4", 0x5000000, 0x4000000      # (what makes a name of the party in a message, the port's core/battle_view.py MEMBER (1: who acts), or an item's: 0, none)


def view_file(key, name, version=VIEWS):
    return _kept_folder(key) / f"view{version}-{name}.z"


def _view_kept(f):
    """A view's file, or the one of BEFORE; None: not recorded."""
    return next((x.read_bytes() for x in (f, f.with_name(f.name.replace(f"view{VIEWS}", f"view{BEFORE}", 1))) if x.is_file()), None)


def _view_sizes(key):
    """{a texture m<n>: [its width, its height]}, read once."""
    with _DQ4_TEXTURES:
        textures, kept = _dq4_textures(key), _STATE[key]
        if "sizes" not in kept:
            kept["sizes"] = {int(name[1:]): [d.m_Width, d.m_Height] for name, o in textures.items() if re.fullmatch(r"m\d+", name) for d in [o.read()]}
        return kept["sizes"]


def _keep_view(f, got):
    import zlib
    out = zlib.compress(json.dumps({"name": f.name[len(f"view{VIEWS}-"):-2], **got}, separators=(",", ":")).encode(), 6)
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_bytes(out)
    return out


def _dq4_order(key, models, lib):
    """`models` in the order of the game's book, its bosses after (DQ IV: DQ4_BOOK; DQ V, VI: hub/gallery56.py), AFTER; the others (later forms, looks) at the end."""
    from . import gallery56
    at, pages = DQ4_BOOK
    after, order = {}, []
    for n, a in sorted(AFTER[key].items()):
        after.setdefault(a, []).append(n)

    def put(n):
        order.append(n)
        for x in after.get(n, ()):
            put(x)
    for n in (struct.unpack_from("<H", lib, at + 8 * p)[0] for p in range(pages)) if key == DQ4 else [*gallery56.book(key), *gallery56.bosses(key)]:
        put(n)
    rank = {n: i for i, n in enumerate(order)}
    return sorted(models, key=lambda m: rank.get(m["n"], len(rank) + m["n"]))


def _dq4_shops(key, lib):
    """{item number: price} of what a game's shops sell; DQ IV's (param::ShopDataFirst, chapters 1 to 4, and ShopDataSecond: a row a town, 52
    pairs of u16, an item and its price: hub/maps4.py; the casinos' prizes, the pairs 20 to 25 and 46 to 51, left out)."""
    from . import gallery56, sound_contexts
    if key != DQ4:
        return gallery56.prices(key)
    out = {}
    for table in ("shop", "shop5"):
        for r in sound_contexts._dq4_table(lib, table):
            pairs = struct.unpack("<104H", r)
            for i in (*range(2, 20), *range(28, 46)):
                if pairs[2 * i] and pairs[2 * i + 1]:
                    out.setdefault(pairs[2 * i], pairs[2 * i + 1])
    return out


def _dq4_scenes(key, names):
    """{a battle scenery of `names` the port's cache has: its maps by the time of day ({2: its map}: the same at any time, also when the game has
    a file for each time that holds the same scenery, indoors: no choice of the time shown)}."""
    import os
    have = {f: os.path.join(d, f) for d in _dq4_cache_folders(key) if os.path.isdir(d) for f in os.listdir(d) if f.startswith("map15_btl")}
    has = lambda n: f"map15_{n}.pkl" in have                  # noqa: E731
    out = {}
    for name in names:
        times = {t: f"{name}_{x}" for t, x in TIMES[key].items() if has(f"{name}_{x}")}
        if len(set(times.values())) > 1 and _alike([have[f"map15_{x}.pkl"] for x in times.values()]):
            out[name] = {2: times.get(2) or next(iter(times.values()))}       # (the day's)
        elif times or has(name):
            out[name] = times if len(set(times.values())) > 1 else {2: name}
    return out


@functools.lru_cache(maxsize=256)
def _alike_at(files):
    import numpy as np
    first, *rest = (np.fromfile(path, np.uint8) for path, _, _ in files)
    return all((r != first).sum() < 8 for r in rest)


def _alike(paths):
    """Whether these files hold the same thing: to a byte or two (a colour one of 255 apart). Read once a run."""
    import os
    files = tuple((str(p), s.st_size, s.st_mtime_ns) for p, s in ((p, os.stat(p)) for p in paths))
    return len({size for _, size, _ in files}) == 1 and _alike_at(files)


def _dq4_picture_scene(key, name, small=False):
    """A battle scenery as JPEG bytes (drawn once, kept in data/cache/gallery; small: for the bestiary's choice of sceneries and
    the cards of the groups' zones, a wide picture), None without the port's map."""
    import io
    if not re.fullmatch(r"btl\w{1,12}", name):
        return None
    folder = _kept_folder(key)
    f = folder / f"{SCENES[small]}-{name}.jpg"
    if f.is_file():
        return f.read_bytes()
    c = _dq4_map_cache(key, name, day_first=False)
    if c is None:
        return None
    buf = io.BytesIO()
    with _DQ4_DRAWING:                                        # (one at a time: the page asks for many)
        img = _dq4_scene(key, c, 2 if small else DQ4_SCENE_K)
    if small:
        img = img.crop((0, 48, img.width, 48 + img.width * 9 // 16))
    img.save(buf, "JPEG", quality=90)
    folder.mkdir(parents=True, exist_ok=True)
    f.write_bytes(buf.getvalue())
    return buf.getvalue()


def dq4_map_names(key):
    """The names of a game's maps the port's cache has (not its battle sceneries; a map of several times of day once)."""
    import os, re
    out = set()
    for d in _dq4_cache_folders(key):
        for f in os.listdir(d) if os.path.isdir(d) else ():
            m = re.fullmatch(r"map15_(\w+?)(?:_[den])?\.pkl", f)
            if m and not m.group(1).startswith("btl"):
                out.add(m.group(1))
    return sorted(out)


DQ4_MAP_CODE = re.compile(r"(?P<place>[a-z]{2})(?P<stage>\d)?(?:(?P<out>out)(?P<on>\d*)|(?P<well>ido)(?P<wn>\d*)|(?P<top>top)|"
                          r"(?P<bld>[ac-eg-mo-z](?=\d?[fbn]\d))?(?P<bn>\d)?(?P<lv>[fbn])(?P<ln>\d+)(?P<var>[a-z])?)")
DQ4_BUILDINGS = {"y": "inn", "k": "church", "m": "house", "p": "prison", "g": "theater", "c": "colosseum", "t": "keep", "z": "statue"}      # (the others: a building)
DQ4_PARTS = {"cccido": ("colosseum", 0, "well"), "mjf1b1": ("ship", 0, "hold"), "mjf1f1": ("dock", 0, None), "mjf1n1": ("ship", 0, "cabin"), "mndoc": ("dock", 0, None),
             "mnf1b1": ("ship", 1, "hold"), "mnf1n1": ("ship", 1, "cabin"), "mnf2b1": ("ship", 2, "hold"), "mnf2n1": ("ship", 2, "cabin")}      # (maps named their own way: part, n, level)
DQ4_SHOP_BUILDINGS = {"a": "armour", "h": "inn", "i": "tools", "w": "arms"}      # (gl.svc.*: what is sold there, inside or over a counter that opens outside)
DQ4_HOMES = {"ham1": "b0000000#565", "mam2": "b0001000#75", "mfm1": "b0077000#26", "mqt": "b0103000#509"}      # a house's people: a message of theirs (their name before it)
# the places the game's list of names has not, as those who live there call them, else as the game's own table of its story's steps does (param_player_event*.dat, in Japanese):
# the hub's texts gl.map4.at.<their maps' code>; {x}: a place beside them
DQ4_NAMED = {**dict.fromkeys(("cl", "cm", "da", "db", "de", "df", "dg", "dh", "di", "dk", "dl", "dm", "dn", "mg", "mp", "sc", "sd", "se", "sg", "sj", "sk", "sl", "sn", "so", "sp", "sq", "sr",
                              "ta", "tb", "tc", "td", "te")),
             "dc": "md", "dd": "mf", "dj": "ci", "do": "mk", "sa": "cc", "sb": "cc", "sf": "mo", "si": "mr"}
DQ4_PLACE_KINDS = {"c": "castle", "h": "castle", "m": "town", "d": "cave", "t": "tower", "z": "tower", "s": "place"}


def dq4_map_label(name, names):
    """What a map of DQ IV is, read from its name (gl.map4.* names it: the place, the part of it, its level, its area):
    {place: True (named by the game) or its kind (gl.map4.<kind>) and x (its letter), part, n, level, ln, var}; `names`: all
    the maps' (a number or a level shown only when the place has more than one)."""
    m = re.fullmatch(r"ev(\d+)", name)
    if m:
        return {"kind": "scene", "x": str(int(m.group(1))), "part": None}
    m = DQ4_MAP_CODE.match(name)
    if name in DQ4_PARTS:
        part, n, level = DQ4_PARTS[name]
        return {"x": name[1].upper(), "kind": None, "part": part, "n": n, "level": level, "ln": 0}
    if not m:
        return {"kind": "place", "x": name, "part": None}
    g = m.groupdict()
    out = {"x": g["place"][1].upper(), "kind": None if g["place"] in DQ4_PLACE_OF else "at." + g["place"] if g["place"] in DQ4_NAMED else DQ4_PLACE_KINDS.get(g["place"][0], "place"),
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




def _before(key, n):
    """The number a boss's form comes after: CHANGES, else the one before."""
    return next((s[s.index(n) - 1] for c, later in CHANGES[key].items() for s in [[c, *later]] if n in later), n - 1)


def _dq4_phases(key, models):
    """A boss's forms after the first (the same name in the game, _before: Psaro's, Aamon's...): their phase
    (gl.phase.<n>), as Dragon Warrior's. One card a monster: its later forms and the mimic's looks (DQ4_LOOKS)
    in its own, "forms" its numbers (the first its own), they of the kind "forms" ("of": its number). A number with the look and the
    stats of the one before is no form of its own (Aamon's 307 and 309: other actions alone): left out; nor is one of LIVES, its HP added."""
    by, same, looks = {m["n"]: m for m in models}, ("name", "stats", "cells", "frames"), DQ4_LOOKS if key == DQ4 else {}
    for b in sorted(models, key=lambda m: m["n"]):
        a = by.get(_before(key, b["n"]))
        life = by.get(LIVES.get(key, {}).get(b["n"]))
        if life:
            life["stats"] = {**life["stats"], "hp": life["stats"]["hp"] + b["stats"]["hp"]}
        if life or a and b["boss"] and b["name"] and all(a.get(k) == b.get(k) for k in same):
            models.remove(b)
            by[b["n"]] = life or a
            continue
        if a and a["name"] and b["name"] == a["name"] and (b["boss"] or b["n"] in CHANGES[key].get(a.get("of", a["n"]), ())):
            b["phase"], b["of"] = a.get("phase", 1) + 1, a.get("of", a["n"])
        b["of"] = looks.get(b["n"], b.get("of"))
        if b["of"] is None or b["of"] not in by:
            b.pop("of")
            continue
        b["kind"] = "forms"
        by[b["of"]].setdefault("forms", [b["of"]]).append(b["n"])
        if b["n"] in looks:
            by[b["of"]]["looks"] = True
    for m in models:                                        # (a monster of two stances: one sheet, no phase, the sceneries of both)
        if m.get("forms") and not m.get("looks") and m["n"] not in CHANGES[key]:
            m["stances"], seen = True, {}
            for n in m["forms"][1:]:
                by[n].pop("phase", None)                    # (its name alone: not a phase)
            for n in m["forms"]:
                for x in by[n].get("scenes", []):
                    seen.setdefault(x["id"], x)
            m["scenes"] = list(seen.values())
    return models


# the monsters of DQ IV's boss fights, in the story's order (the port's randomizer/encounters.py BOSS_ROWS); with those whose English name is their
# own (no indefinite article: "@3"), its bosses (one rule: their price)
DQ4_BOSSES = (179, 35, 180, 192, 191, 190, 181, 194, 193, 188, 143, 147, 146, 144, 174, 300, 304)


def dq4_groups(key, groups):
    """The groups of monsters met at random, the fights of the story after them, each with its chapter by the places of the Maps tab (hub/encounters.py)."""
    from . import encounters
    return encounters.dated(key, _dq4_kept(key, "groups", _dq456_files(key), lambda: encounters.listing(key)), groups)


def _dq4_models(key, lang):
    """models() of DQ IV, V or VI: its monsters, each on its battles' sceneries (battle: {scenes: {name: {times: {a time of the day: its map}}}, w, h: the
    battle's screen, feet: where the monsters stand on it, camera: its matrix, by columns: hub/web/maps4.js m4Battle}), its items, its shops, its games, its maps."""
    from . import allies, bonus, gallery56, maps4, minigames, odds, sound_contexts, tips
    items, _ = _dq4_read(key)
    names = sound_contexts.game_names(key, lang, [m["key"] for m in items])
    up = lambda s: s[:1].upper() + s[1:] if s else None      # noqa: E731
    scenes = _dq4_scenes(key, {x["id"] for m in items for x in m["scenes"]})
    shops = _STATE[key].get("shops", {})
    things = dq4_items(key)
    items_ = sound_contexts.game_names(key, lang, [f"b1000000#{n - 1}" for n in set(shops) | {i["n"] for i in things}])
    texts = sound_contexts.game_texts(key, lang, [k for i in things for k in (i["about"], *i["said"]) if k] + [f"b1000000#{i['n'] - 1}" for i in things])
    spells = sound_contexts.game_names(key, lang, [f[1] for i in things for f in i["fx"] if f[0] == "ondeath"])
    cast = sound_contexts.action_names(key, lang, range(1, 75))

    def told(effect):                                        # (its families of spells and its spells by their names)
        what, *of = effect
        family = lambda f: {16: "@fire", 17: "@ice"}.get(f) or cast[odds.FAMILIES[odds.V[key]][f]]      # noqa: E731
        return [what, spells.get(of[0])] if what == "ondeath" else [what, cast[of[0]]] if what in ("use.like", "dying") and isinstance(of[0], int) else [
            what, *([family(f) for f in v] if isinstance(v, tuple) or what == "less" and isinstance(v, list) else v for v in of)]
    wearers = [(c, None if n < 3 else f"b1001000#{n - 1}", n) for c, n in DQ4_WEARERS] if key == DQ4 else [(c, name, n) for c, _, name, n in gallery56.wearers(key)]
    worn = sound_contexts.game_names(key, lang, [name for _, name, _ in wearers if name])
    file, numbers = ("b1006000", DQ4_STAT_NAMES) if key == DQ4 else gallery56.STATS_NAMES[gallery56.V_GAMES[key]]
    stats = sound_contexts.game_names(key, lang, [f"{file}#{n}" for n in numbers.values()])
    maps = maps4.listing(key, lang)
    sold = _dq4_kept(key, "sold", _dq456_files(key), lambda: maps4.sold(key)) if maps else {}
    found = _dq4_kept(key, "found", _dq456_files(key), lambda: maps4.found(key)) if maps else {}
    given = _dq4_kept(key, "given", _dq456_files(key), lambda: maps4.given(key)) if maps else {}
    nowhere = bonus.achievements(key).NOWHERE                # (the page shows one only once it is had: by the randomizer, a cheat)

    def item(i):                                             # (an important item: the hub's words too, by its name's gender)
        name = f"b1000000#{i['n'] - 1}"
        out = {k: v for k, v in i.items() if k not in ("about", "said")}
        out.update(name=up(items_.get(name)) and up(items_[name]) + (" " + "✨" * i["stars"] if "stars" in i else ""), price=[shops[i["n"]]] * 2 if i["n"] in shops else None, desc=_dq4_words(texts.get(i["about"])),
                   said=[w for w in (_dq4_words(texts.get(k)) for k in i["said"]) if w], found=found.get(i["n"], []), given=given.get(i["n"], []),
                   fx=[told(f) for f in i["fx"]])
        if i["kind"] == "key":
            out["use"] = "moment.f" if re.match("@0F", texts.get(name) or "") else "moment"
        if i["n"] in nowhere:
            out["none"] = True
        return out
    out = {"fps": DQ4_FPS, "kinds": ["monsters", "tiles"] + (["maps"] if maps else []), "maps": None, "maps4": maps, "messages4": True, "games": minigames.listing(key, lang),
           "tips": tips.listing(key, lambda keys: sound_contexts.game_names(key, lang, keys)), "groups": dq4_groups(key, maps["groups"]) if maps else None,
           "shops": [{"name": up(items_[f"b1000000#{n - 1}"]), "price": v, "sold": sold.get(n, [])} for n, v in shops.items() if items_.get(f"b1000000#{n - 1}")],
           "items": [item(i) for i in things], "icons": f"/gallery/{key}/res.MenuTexture.png",
           "stats": {k: stats[f"{file}#{n}"] for k, n in numbers.items() if stats.get(f"{file}#{n}")},
           "actions": sound_contexts.action_names(key, lang, _actions(key)), "families": [{"name": cast[n], **odds.works(key, _action_row(key, n))[1]} for n in odds.FAMILIES[odds.V[key]]],
           "wearers": [{"n": n, "icon": c, "name": worn.get(name)} for c, name, n in wearers], **allies.listing(key, lang),
           "battle": {"w": DQ4_SCENE[0], "h": DQ4_SCENE[1], "feet": list(FEET[key]), "camera": _dq4_camera(key, DQ4_SCENE[0] / DQ4_SCENE[1])[1].T.ravel().tolist(), "exact": True, "music": MUSICS[key], "texts": {}, "bosses": [m["n"] for m in items if m["boss"]],
                      "scenes": {n: {"w": DQ4_SCENE[0], "h": DQ4_SCENE[1], "times": times, **({"front": FRONTS[n]} if n in FRONTS else {})} for n, times in scenes.items()}},
           "models": _dq4_phases(key, [{**m, "name": up(names.get(m["key"])), "scenes": [x for x in m["scenes"] if x["id"] in scenes],
                                        "battle": next((x["id"] for x in m["scenes"] if x["id"] in scenes), None)} for m in items])}
    dummy = next(m["key"] for m in items if m["n"] == out["dummy"])
    out["dummy_as"] = list(dict.fromkeys(sound_contexts.game_names(key, code, [dummy])[dummy] for code in (lang, "en-us")))      # (how the game names it: a language it does not show is in English there)
    if maps:                                                 # (the bosses in the order they are met)
        met, models = {}, out["models"]
        for i, z in enumerate(out["groups"]["zones"]):
            for n in z.get("line", ()):
                met.setdefault(n, i)
        at = [i for i, m in enumerate(models) if m["boss"] and m["kind"] == "monsters" and m["n"] in met]
        for i, m in zip(at, sorted((models[i] for i in at), key=lambda m: met[m["n"]])):
            models[i] = m
    return out


def _dq4_textures(key):
    """{name: Texture2D object} of a game's 2D textures (its two Unity files), read once (again when its files change); read
    under _DQ4_TEXTURES."""
    files, kept = (sources.DATA / "games" / key / "base.apk", _dq456_files(key)[0]), _STATE[key]
    stamp = tuple((str(f), f.stat().st_size, f.stat().st_mtime) for f in files)
    if kept.get("tex_stamp") != stamp:
        from . import games as GAMES_
        GAMES_._sound_stand_in()
        import UnityPy
        out = {}
        for f, inner in zip(files, ("assets/bin/Data/data.unity3d", "assets/bin/Data/datapack.unity3d")):
            with sources.Zip(f) as z:
                env = UnityPy.load(z.read(inner))
            for o in env.objects:
                if o.type.name == "Texture2D" and not re.search(r"\.(tim|tm2|\d+)$", o.peek_name()):
                    out.setdefault(o.peek_name(), o)
        kept.update(tex_stamp=stamp, textures=out)
    return kept["textures"]


def sheets(key):
    """The numbers of the characters' sheets a game has, once drawn (_dq4_picture_res: all of them at once); None before. (Some characters have none:
    the game does not draw them, or as a monster.)"""
    try:
        return json.loads((_kept_folder(key) / "sheets.json").read_text())
    except (OSError, ValueError):
        return None


# the characters' sheets (HERO: their names; SHEETS: what they are kept under, its number raised when they are drawn otherwise), those with soft edges of their own (a cloud)
HERO, SHEETS, SOFT = r"h\d+", "sheet1", {"mobile/dq5": ("h307",)}


def _body(im):
    """A character's sheet without what its files have around it: a faint halo of another colour; its body, slightly seen through, whole: as the port draws it (ports/dq456/world/hd.py clean_sheet)."""
    import numpy as np
    from PIL import Image
    from ports.dq456.world import hd
    return Image.fromarray(hd.clean_sheet(np.asarray(im))[0])


def _dq4_picture_res(key, name):
    """A texture of a game as PNG bytes (drawn once, kept in data/cache/gallery), None if the game has none of that name."""
    import io
    file = lambda n: _kept_folder(key) / f"{SHEETS if re.fullmatch(HERO, n) else 'res'}-{n}.png"      # noqa: E731
    if file(name).is_file():
        return file(name).read_bytes()
    sheet = re.fullmatch(HERO, name)
    if sheet and int(name[1:]) not in (sheets(key) or [int(name[1:])]):
        return None
    with _DQ4_TEXTURES:
        textures = _dq4_textures(key)
        if name not in textures and not sheet:
            return None
        names = [n for n in textures if re.fullmatch(HERO, n)] if sheet else [name]      # (a character's sheet: all of them at once, a map asks for many)
        for n in names:
            if not file(n).is_file():
                buf = io.BytesIO(); im = textures[n].read().image.convert("RGBA"); (_body(im) if sheet and n not in SOFT.get(key, ()) else im).save(buf, "PNG", compress_level=1)
                file(n).parent.mkdir(parents=True, exist_ok=True); file(n).write_bytes(buf.getvalue())
        if sheet:
            (_kept_folder(key) / "sheets.json").write_text(json.dumps(sorted(int(n[1:]) for n in names)))
    return file(name).read_bytes() if name in names else None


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
DQ4_FX = {9: [["use.cards"]], 13: [["use.banish"]], 15: [["metal"]], 16: [["one"], ["kill", 8]], 17: [["cost", 3]], 19: [["wild", 1, 3]], 20: [["recoil"]],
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


def dq4_items(key):
    """A game's items the glossary lists: [{n, kind, icon, wear: who may (DQ4_WEARERS, hub/gallery56.py wearers), atk, def...: its bonus, sell, tokens, medals, fx: [[an
    effect, its numbers]], about: its description's key, said: the keys of what Torneko says of it}] ([] without the game's files), read once."""
    from . import gallery56, odds, sound_contexts
    try:
        if not _dq456_ready(key):
            return []
        libs, kept = _dq456_files(key)[1 if key == DQ4 else 0], _STATE[key]
        stamp = (str(libs), libs.stat().st_size, libs.stat().st_mtime)
        if kept.get("items", (None,))[0] != stamp and key != DQ4:
            kept["items"] = (stamp, gallery56.items(key))
        if kept.get("items", (None,))[0] != stamp:
            lib = _library(key, libs)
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
                                "fx": DQ4_FX.get(n, []) + ([use] if use else []) + odds.told(key, actions[battle]) + ([["cursed"]] if r[0x1D] & 8 else []),
                                **({raises: value} if raises and value else {})})
            kept["items"] = (stamp, out)
        return kept["items"][1]
    except Exception:
        return []
