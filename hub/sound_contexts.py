"""Where DQ IV, V and VI play their sound effects, read from the player's own files, and the titles the jukebox makes
from it (a title for every sound, from where the game plays it).

The game code plays about a hundred sounds itself (their titles are hub texts, sfx.mobile.<game>.<n>); the others come
from the game's data, read here:
- the monsters' animations (param::MonsterAnim: DQ IV in libdq4core.so, DQ V / VI leveldata/dq?ds_monster_anim.dat;
  rows of 0x18 bytes: + 4 the monster, for the one above 1000 in DQ IV and 0 in DQ V / VI, + 6 its action, + 8 the
  sound; btl::getMonsterAnimIndex): a monster's sound when it attacks, casts, breathes... (the monster named as the game
  names it, b1002000: its number in DQ IV, its number less one in DQ V / VI);
- the battle effects (param::EffectParam: rows of 0x14 / 0x18 bytes, + 4 the effect, + 0xa its sound) and the actions
  that use them (param::ActionParam: DQ IV rows of 0x48 bytes, + 0x26 the effect; DQ V + 0x1e, DQ VI + 0x28; + 0 its
  message, two after the one the game shows): a spell's or a skill's sound, named as the game names the action
  (b1003000, the action's number less one); effects 300 and up are the weapons' (300 + the weapon,
  BattleEffectManager::getWeaponEffectID; an item whose kind is 1 in the item table, DQ IV's in libdq4core.so, DQ V /
  VI leveldata/dq?ds_item_list.dat), the weapon named as the game names the item (b1000000, the item less one);
- the scripts of the maps (assets/script/*.bin; cmd_set_se: command 98 in DQ IV, 208 in DQ V, 68 in DQ VI, 411 and 78 a second one, the sound
  at + 4): their titles are hub texts too.
Names in the hub's language: the game's own texts (English, Japanese, Korean, Chinese: the APK's assets/msg), or the
official texts of the European DS ROM with the language pack's corrections (French, German, Spanish, Italian: the
translation's cache, data/cache/translation), else English. A monster's action without a name of its own is named by
its kind (hub texts jb.sfx.k.<kind>), found from the game's English message for it ("... calls for backup!").
Nothing is written anywhere; nothing of the game is in the repository.
"""
import re, struct, zipfile

from ports.dq456.randomizer.items import script_commands
from translation import sources
from translation.pack import Pack, apply_edits, corrected, fields, official_key, pack_path

GAMES = {"mobile/dq4": 4, "mobile/dq5": 5, "mobile/dq6": 6}
SE_COMMAND = {4: (98,), 5: (208, 411), 6: (68, 78)}      # cmd_set_se in each game's CommandFunction, cmdSetSe2 (a second sound, beside it)
EFFECT_COMMANDS = {4: (171, 172, 173), 5: (192, 193, 194, 358), 6: (240, 241, 355)}      # the battles' effects a map shows (their number; their own sound with them)
ATTACK = {4: 71, 5: 71, 6: 70}                          # the action of a plain attack
SAME_MONSTER = {4: 1000, 5: 0, 6: 0}                     # MonsterAnim: a row of the monster above
MONSTER_NAME = {4: 0, 5: 1, 6: 1}                        # b1002000: the monster less this
ACTION_EFFECTS = {4: (0x26, 0x2a), 5: (0x1e, 0x20, 0x22), 6: (0x28, 0x2a)}      # ActionParam: where its effects are (its own, then those over the party)
ACTION_SOUNDS = {4: (), 5: (0x2e, 0x2c), 6: (0x3c, 0x38)}      # its own sounds: as it begins (under 3: any action's), as it takes effect
DQ4_RESULTS = {2: 501, 4: 553, 8: 547, 12: 544, 13: 543, 14: 541, 15: 559, 17: 618, 24: 502, 25: 506}      # DQ IV: the second by its kind (BattleActorAnimation::setPlayerSE)
DQ4_SAPS = {37: 503, 38: 503}
ANIM_EFFECT = 0xe                                        # MonsterAnim of DQ V and VI: the effect of a monster's own move
BARE_HANDS = {4: 343, 5: 366, 6: 382}                   # the weapon effect without a weapon
DQ5_WEAPONS = {368: 258, 369: 259, 370: 264, 371: 265, 372: 266}     # DQ V's weapon effects that are not 300 + the item
# DQ IV's tables in libdq4core.so: file offset of the first row, rows, row size, the table's ID just before it
DQ4_TABLES = {"anim": (0xff55c, 1123, 0x18, 0x100a4), "effect": (0x244e4c, 201, 0x14, 78204), "action": (0xd2868, 602, 0x48, 12362976),
              "item": (0xd0f3c, 174, 0x20, 1187934), "opinion": (0xef2f1, 174, 0x1c, 4284), "shop": (0xfa361, 19, 208, 26), "shop5": (0xfb2d5, 36, 208, 26)}
ITEM_KIND = {4: 26, 5: 32, 6: 33}                       # where an item's kind is in its row (1: a weapon); its name: b1000000, the item less one
MSG_FOLDERS = sources.MSG_FOLDERS
MONSTERS, SPELLS, ITEMS, MAPS = "b1002000", "b1003000", "b1000000", "b1007000"
# The kind of a monster's action without a name, from the game's English message for it (the first that matches).
KINDS = (("backup", r"calls for backup|shouts for|calls for \w+ servants"),
         ("defend", r"\bdefends\b"), ("curse", r"\bcurse\b"), ("dance", r"\bdanc"),
         ("power", r"musters|meditate|deep breath|gets serious|turns pale|eyes gleam|roars|cries out|scream|flashes brightly|closes \w+ eyes|releases all"),
         ("spell", r"\bcasts\b"),
         ("item", r"\buses\b|wields|brandishes|waves|holds|raises the|herb|Yggdrasil|war drum|mashes|sprinkles|scatters"),
         ("fire", r"fireball|hot gas|flames|blazing fire|searing flame"),
         ("cold", r"cool breath|chilly breath|cold breath|frigid ice"),
         ("gas", r"mist|vapour|saliva|dust|haze|feathers|breath|exhales"),
         ("lightning", r"lightning"),
         ("throw", r"hurls|tosses|throws|flings|arrow|crossbow|stones|boulder"),
         ("claws", r"claws|talons"), ("bite", r"bites|teeth|fangs|jugular|gnashes"),
         ("stomp", r"stamps on|stomps|foot high"),
         ("slash", r"slash|stabs|flails|thrusts|sword dance"),
         ("tackle", r"slams?\b|launches \w+self|smothers|charges|pounces|lowers \w+ head|grabs|tail|spikes"),
         ("attack", r"(?<!panic )attack"))


def _files(game):
    folder = sources.DATA / "games" / game
    return folder / "split_UnityDataAssetPack.apk", folder / "split_config.arm64_v8a.apk"


def _stamp(*paths):
    return tuple((str(p), p.stat().st_size, p.stat().st_mtime) for p in paths if p.is_file())


def _rows(d, start, n, size):
    return [d[start + size * i: start + size * (i + 1)] for i in range(n)]


def _excel(z, name):
    """The rows of an args::ExcelBinaryData file (a header of 20 bytes: ID, rows, row size)."""
    d = z.read(name)
    _, n, size = struct.unpack_from("<3I", d, 0)
    return _rows(d, 20, n, size)


def _dq4_table(lib, name):
    start, n, size, ident = DQ4_TABLES[name]
    if struct.unpack_from("<I", lib, start - 4)[0] != ident:
        raise ValueError(f"libdq4core.so: no {name} table where it should be (another version of the game?)")
    return _rows(lib, start, n, size)


def _script_commands(data, length=8):
    """The commands of a script file: [(command number, its first `length` bytes)], twenty at most."""
    return [(op, raw[:length]) for _, op, raw in script_commands(data) if len(raw) >= length]


# the musics the scripts ask for (cmd_set_music, cmd_play_music)
SONG_COMMANDS = {4: (134,), 5: (210, 214), 6: (70, 74)}
# the jingles by what makes the engines play them (MenuSoundManager, cmn::CommonSoundManager setPlaySound), the hub's texts music.j.*; one with a name of its own that nothing plays
JINGLES = {4: {39: "save", 40: "church", 41: "inn", 43: "cursed", 44: "win1", 45: "win2", 46: "win3"}, 5: {36: "save", 37: "church", 38: "inn", 39: "win1", 40: "win2", 41: "win3", 45: "cursed"},
           6: {36: "save", 37: "church", 38: "inn", 39: "win1", 40: "win2", 41: "win3", 45: "cursed"}}
UNUSED = {4: ("BGM49",), 5: (), 6: ()}
# the sound effects the engines play themselves, by the function that does (SoundManager::playSe) and the furniture's table: {what: numbers}, the hub's
# texts jb.sfx.<what>; the same numbers in the three games (0), then each game's own; those an action has out of a battle are named as it
ENGINE = {0: {"menu": (300, 304), "high": (301,), "voice": (302,), "deep": (303,), "jar": (319,), "barrel": (320,), "wardrobe": (322,), "drawer": (323,), "rise": (326,),
              "ally.attack": (400,), "foe.attack": (401,), "foe.hurt": (402,), "ally.hurt": (403,), "foe.miss": (404,), "ally.miss": (405,), "foe.desperate": (406,)},
          4: {"flail": (457,), "stagger": (459,), "scream": (461,), "k.backup": (646,), "form": (*range(1028, 1037),), "traveldoor": (1124,), "heal": (1129,), "settle": (1133,)},
          5: {"dragon": (363,), "traveldoor": (1105,), "settle": (1110,), "slide": (1137,), "use": (1115,), "way": (1136,), "truck": (1146, 1147, 1148, 1149, 1177, 1178)},
          6: {"ice": (1192,)}}
ENGINE_ACTIONS = {4: {572: 216, 573: 208}, 5: {}, 6: {}}
# those the stories' scripts play, by what they show as they do (someone who jumps, a wall that slides...), or heard the same in another of the three games (docs/research.md)
SCENES = {0: {"npcdoor": (308,), "rumble": (311,), "leap": (318,)},
          4: {"morph": (616,), "wallbreak": (1100,), "cheers": (1101,), "sparkle": (1103, 1128, 1148, 1168), "torrent": (1106, 1130), "lever": (1107,), "giant": (1109, 1110, 1112, 1113),
              "birds": (1114, 1115), "lift.start": (1117,), "lift": (1118,), "lift.stop": (1119,), "rockfall": (1120,), "slide": (1121, 1131, 1138), "hatch": (1122,), "lava": (1123,),
              "vanish": (1126, 1140), "appear": (1127,), "stonedoor": (1134, 1146), "elsewhere": (1135,), "smoke": (1136,), "splash": (1137,), "waves": (1142,), "blaze": (1143,),
              "doorbreak": (1144, 1145), "hop": (1147,), "takeoff": (1149,), "platform": (1152, 1153), "barrier": (1155,), "wings": (1158,), "dragoncry": (1159,), "land": (1166,)},
          5: {"baby": (101,), "clock": (102,), "bell": (103,), "horn": (105,), "birds": (107, 108), "lift": (109,), "scream": (111, 646), "sparkle": (113, 119), "whet": (115,), "torrent": (1100,),
              "lever": (1101,), "stonedoor": (1103,), "hop": (1104,), "vanish": (1106,), "appear": (1107, 1167), "slide": (1109, 1113), "wings": (1114, 1173), "hatch": (1116,), "thud": (1117,),
              "lift.stop": (1118,), "rumble": (118,), "unstone": (116,), "soul": (1119,), "wallbreak": (1121,), "shake": (1122,), "burst": (1123,), "clang": (1124,), "darkgate": (1126, 1140), "cheers": (1131, 1132), "barrier": (1138,),
              "platform": (1152,), "elsewhere": (1153,), "smoke": (1163,), "bright": (1165,), "dragoncry": (1166,)},
          6: {"thunder": (102, 103, 104), "bell": (105,), "firework": (106, 1121, 1122), "birds": (107,), "wood": (108,), "stew": (109,), "pegasus": (114,), "blizzard": (115,), "dragoncry": (116,),
              "dog": (117,), "blaze": (119,), "sparkle": (120, 1124, 1147, 1150, 1195), "lever": (1101,), "hop": (1104,), "vanish": (1106,), "appear": (1107,), "burst": (1110,), "smoke": (1111,),
              "morph": (1112,), "thud": (1114,), "wings": (1117,), "demonhere": (1119,), "pay": (1123,), "fairy": (1129, 1136), "press": (1140,), "stonedoor": (1141,), "bright": (1146,),
              "gonelight": (1151,), "demonform": (1154, 1166), "elsewhere": (1158, 1196), "splash": (1160, 1162), "secret": (1161,), "grind": (1164,), "hatch": (1165,), "blows": (1168,),
              "platform": (1169,), "bed": (1170, 1171), "darkmagic": (1172,), "torrent": (1178,), "summon": (1181, 1182), "bones": (1183,), "mirror": (1184, 1187), "lift.start": (1207,),
              "lift": (1208,), "lift.stop": (1209,)}}


def action_sounds(n, action, row):
    """[the sound an action begins with, the one it takes effect with] when they are its own, 0 for none (its row of ActionParam)."""
    begins, takes = (struct.unpack_from("<H", row, at)[0] for at in ACTION_SOUNDS[n]) if n > 4 else (0, DQ4_SAPS.get(action) or DQ4_RESULTS.get(row[0x38], 0))
    return [begins if begins > 2 else 0, takes]


def contexts(game):
    """{sound effect number: [context]} of a game: ("monster", monster, action), ("action", action), ("weapon", item),
    ("bare",), ("event", script file), ("effect", a battle's effect no action has); with {action: its message id} (DQ IV-VI's own numbers, nothing of their texts)."""
    return sources.latest(("contexts", game), _stamp(*_files(game)), lambda: _contexts(game))


def _contexts(game):
    n = GAMES[game]
    apk, lib = _files(game)
    out, messages = {}, {}
    add = lambda se, c: se and out.setdefault(se, []).append(c)
    with sources.Zip(apk) as z:
        if n == 4:
            with sources.Zip(lib) as zl:
                so = zl.read("lib/arm64-v8a/libdq4core.so")
            anim, effects, actions, items = (_dq4_table(so, x) for x in ("anim", "effect", "action", "item"))
        else:
            level = f"assets/leveldata/dq{n}ds_"
            anim, effects, actions = _excel(z, level + "monster_anim.dat"), _excel(z, level + "effect_param.dat"), _excel(z, level + "action.dat")
            items = _excel(z, level + "item_list.dat")
        weapon = lambda i: 0 < i < len(items) and len(items[i]) > ITEM_KIND[n] and items[i][ITEM_KIND[n]] == 1
        monster, moves, by_effect = None, {}, {}
        for r in anim:
            m, action, se = struct.unpack_from("<3H", r, 4)
            monster = monster if m == SAME_MONSTER[n] and monster is not None else m
            add(se, ("monster", monster, action))
            if n > 4:
                moves.setdefault(struct.unpack_from("<H", r.ljust(16, b"\0"), ANIM_EFFECT)[0], []).append(("monster", monster, action))
        for i, r in enumerate(actions):
            messages[i] = struct.unpack_from("<I", r, 0)[0]
            for e in {struct.unpack_from("<H", r, at)[0] for at in ACTION_EFFECTS[n]} - {0}:
                by_effect.setdefault(e, []).append(i)
        shown = {}                                          # {an effect: the maps whose scripts show it}
        for name in sorted(x for x in z.namelist() if x.startswith("assets/script/") and x.endswith(".bin")):
            for op, raw in _script_commands(z.read(name)):
                what = struct.unpack_from("<I", raw, 4)[0]
                if op in SE_COMMAND[n]:
                    add(what, ("event", name[14:-4]))
                elif op in EFFECT_COMMANDS[n]:
                    shown.setdefault(what, []).append(("event", name[14:-4]))
        for r in effects:
            e, se = struct.unpack_from("<H", r, 4)[0], struct.unpack_from("<H", r, 0xa)[0]
            if not se:
                continue
            for a in by_effect.get(e, []):
                add(se, ("action", a))
            for c in moves.get(e, []):
                add(se, c)
            if e == BARE_HANDS[n]:
                add(se, ("bare",))
            elif e not in by_effect and weapon(DQ5_WEAPONS.get(e, e - 300) if n == 5 else e - 300):      # (300 + an armour: another effect)
                add(se, ("weapon", DQ5_WEAPONS.get(e, e - 300) if n == 5 else e - 300))
            elif e not in by_effect and e not in moves:
                for c in shown.get(e, [("effect", e)]):
                    add(se, c)
        for i, r in enumerate(actions):
            for se in action_sounds(n, i, r):
                add(se, ("action", i))
    return out, messages


# --- the game's names, in a language ---
def _mpt(n):
    return sources.patch(n)["mpt_parse"]


def _apk_texts(game, folder, files):
    n, apk, out = GAMES[game], _files(game)[0], {}

    def read(f):
        name = f"assets/msg/{folder}/{f}.mpt"
        with sources.Zip(apk) as z:
            return {f"{f}#{mid}": data.decode("utf-8", "replace") for mid, data, _ in _mpt(n)(z.read(name))["msgs"]} if name in z.NameToInfo else {}
    for f in files:
        out.update(sources.latest(("messages", game, folder, f), _stamp(apk), lambda f=f: read(f)))
    return out


def _corrected(game, code):
    """{key: text} of what the player corrected in one of the game's own languages (the translator), read once until it changes."""
    path = pack_path(game, code)
    return sources.latest(("corrected", game, code), sources.stamp(path), lambda: corrected(game, code)) if code in MSG_FOLDERS else {}


def _ds_key(game, key):
    """The DS ROM's key of a name: the same number, but DQ VI's items and maps, one further."""
    file, n = key.split("#")
    return f"{file}#{int(n) + 1}" if game == "mobile/dq6" and file in (ITEMS, MAPS) else key


def _official(game, code):
    """(The official texts of a game in a language, its language pack's entries), read once until they change; none without the translation's cache."""
    path = pack_path(game, code)
    try:
        texts = sources.kept(f"translation/{game}/official-{code}", sources.texts_stamp(game), lambda: sources.load(game).get("official", {}).get("texts", {}).get(code, {}))
    except (OSError, ValueError):
        return None
    return texts, sources.latest(("pack", game, code), _stamp(path), lambda: Pack.load(path).texts if path.exists() else {})


def _official_texts(game, code, keys):
    """{key: text} in a language of the European DS ROM, as the language pack takes it (its own texts, the official text
    of the key it names, with its corrections; a name it leaves out: the DS ROM's); {} without the translation's cache (the hub's "Read my files")."""
    read, out = _official(game, code), {}
    if not read:
        return out
    official, pack = read
    for k in keys:
        e = pack.get(k, {"official": True})
        f = fields(e)
        if f.get("text"):
            out[k] = f["text"]
            continue
        ref = official_key(e, k) if e is not None else _ds_key(game, k)
        text = official.get(ref) if ref else None
        if text and f.get("edits"):
            text = apply_edits(text, f["edits"]) or text
        if text:
            out[k] = text
    return out


def names(game, code):
    """{key: text} of the game's names (monsters, actions, items) in a language, English where it has none; and the
    English messages of the actions (to find the kind of those without a name)."""
    en = _apk_texts(game, "en", (MONSTERS, SPELLS, ITEMS, "b0801000", "b0802000"))
    mine = dict(en)
    if code in MSG_FOLDERS and code != "en-us":
        mine.update(_apk_texts(game, MSG_FOLDERS[code], (MONSTERS, SPELLS, ITEMS)))
    elif code not in MSG_FOLDERS:
        mine.update(_official_texts(game, code, [k for k in en if k.startswith((MONSTERS, SPELLS, ITEMS))]))
    mine.update({k: t for k, t in _corrected(game, code).items() if k in mine})
    return mine, en


def name(text, capital=True):
    """A name as a title shows it: the singular of a noun (its @4 part, else a label's @1), without the codes and the
    marks of a line break (;, in Korean in place of a space); `capital`: its first letter a capital (a title's; not a sentence's words)."""
    if not text:
        return ""
    m = re.search(r"@4([^@]*)", text) or re.search(r"@1([^@]*)", text)
    s = m.group(1) if m else re.sub(r"@[0-9a-z]", "", text)
    s = re.sub(r"(?<=[가-힣]);(?=[가-힣])", " ", s)
    s = re.sub(r"%[a-z]", "", s).replace("@", "").replace("$", "").replace(";", "").replace("\n", " ")
    s = re.sub(r"\s+", " ", s).strip()
    return s[:1].upper() + s[1:] if capital and s and s[0].isalpha() and s[0].islower() else s


def game_texts(game, code, keys):
    """{key: text, its codes in it} of some of the game's texts (bXXXXXXX#N) in a language, English where it has none; {} without
    the game's files."""
    keys = sorted(set(keys))
    files = sorted({k.split("#")[0] for k in keys})
    try:
        mine = _apk_texts(game, "en", files)
        if code in MSG_FOLDERS and code != "en-us":
            mine.update(_apk_texts(game, MSG_FOLDERS[code], files))
        elif code not in MSG_FOLDERS:
            mine.update(_official_texts(game, code, keys))       # (not read yet, or no DS ROM to read them in: the English)
        mine.update(_corrected(game, code))
    except (OSError, KeyError, ValueError, zipfile.BadZipFile):
        return {}
    return {k: mine[k] for k in keys if mine.get(k)}


def game_names(game, code, keys):
    """game_texts' names (places, characters, items, monsters), as a sentence writes them (hub/bonus.py: a walkthrough's)."""
    return {k: name(v, False) for k, v in game_texts(game, code, keys).items()}


def _kind(message):
    text = re.sub(r"@[0-9a-z]|%[0-9A-Za-z]+", " ", message or "")
    for k, pattern in KINDS:
        if re.search(pattern, text, re.I):
            return k
    return "special"


def _action(game, mine, en, messages, a):
    """(The name an action has in the game, none; its kind: KINDS, "attack" the plain one, "special" no other)."""
    if a == ATTACK[GAMES[game]]:
        return "", "attack"
    m, key = messages.get(a, 0), f"{SPELLS}#{a - 1}"
    return name(mine.get(key)) if name(en.get(key)) else "", _kind(en.get("b%04d000#%d" % (m // 1000, m % 1000 - 2), "") if m else "")


def action_names(game, code, numbers):
    """{an action: its name in the game, else "k.<its kind>" (the hub's texts jb.sfx.k.*)}."""
    messages, (mine, en) = contexts(game)[1], names(game, code)
    return {a: called or f"k.{kind}" for a in numbers for called, kind in [_action(game, mine, en, messages, a)]}


def _places(game, code, words):
    """{a map: its place, as the Maps tab names it in a language} ({} without the port's maps)."""
    from . import maps4
    try:
        groups = (maps4.listing(game, code) or {}).get("groups", ())
    except (OSError, KeyError, ValueError, struct.error):
        return {}
    return {m["id"]: g["place"] or words.get("gl.map4." + g["kind"], "").replace("{x}", g["x"]) for g in groups for m in g["maps"]}


def _most(maps, places):
    """The places of these maps, that which has the most of them first (a map of the story alone, "sfoutev": its map's, "sfout")."""
    named = [p for p in (places.get(m) or places.get(re.sub(r"ev\d*$", "", m)) for m in maps) if p]
    return sorted(dict.fromkeys(named), key=lambda p: -named.count(p))


def songs(game, code, words):
    """{a music's number: the place that plays it the most, "" a scene without a place} (the hub's texts name the others: music.*): the maps' own, else the scripts'."""
    from . import maps4
    n, (apk, _), at = GAMES[game], _files(game), {}
    for name, f in maps4.floors(game).items():
        for song in set(f["music"]) - {0}:
            at.setdefault(song, []).append(name)

    def told():
        out = {}
        with sources.Zip(apk) as z:
            for name in z.namelist():
                for op, raw in _script_commands(z.read(name), 16) if name.startswith("assets/script/") and name.endswith(".bin") and name[14] != "z" else ():
                    if op in SONG_COMMANDS[n]:
                        song = next((v for v in struct.unpack("<4i", raw.ljust(16, b"\0")) if 0 < v < 100), None)
                        out.setdefault(song, []).append(name[14:-4])
        return out
    for song, names_ in sources.latest(("songs", game), _stamp(apk), told).items():
        at.setdefault(song, names_)
    places = _places(game, code, words)
    return {song: next(iter(_most(maps, places)), "") for song, maps in at.items()}


def titles(game, code, words):
    """{sound effect number: title} of the sounds whose title comes from the game's data, in a language (words: the
    hub's texts, jb.sfx.*). What the engine itself plays it for first; an action's name, else its kind; a weapon; the monsters
    that play it, for the action most of them play it for; what the scene that plays it shows, else the places of its scenes."""
    out_ctx, messages = contexts(game)
    mine, en = names(game, code)
    n = GAMES[game]
    named = lambda f, i: name(mine.get(f"{f}#{i}")) if name(en.get(f"{f}#{i}")) else ""
    first = lambda xs, k=2: list(dict.fromkeys(x for x in xs if x))[:k]

    def action(a):
        called, kind = _action(game, mine, en, messages, a)
        return called or words.get("jb.sfx.k." + kind, "")

    def several(xs):                                        # (two of them, then how many more)
        return ", ".join(xs[:2]) + (" +%d" % (len(xs) - 2) if len(xs) > 2 else "")

    capital = lambda t: t[:1].upper() + t[1:]
    own = {se: capital(words.get("jb.sfx." + what, "")) for table in (ENGINE[0], ENGINE[n]) for what, numbers in table.items() for se in numbers}
    own.update({se: action(a) for se, a in ENGINE_ACTIONS[n].items()})
    told = {se: words.get("jb.sfx." + what, "") for table in (SCENES[0], SCENES[n]) for what, numbers in table.items() for se in numbers}
    out, places = {}, _places(game, code, words)
    for se, cs in out_ctx.items():
        acts = first(named(SPELLS, c[1] - 1) for c in cs if c[0] == "action")
        weapons = first(named(ITEMS, c[1] - 1) for c in cs if c[0] == "weapon")
        monster = lambda m: named(MONSTERS, m - MONSTER_NAME[n])
        mons = [c for c in cs if c[0] == "monster" and monster(c[1])]
        title = ""
        kinds = first(k for k in (_action(game, mine, en, messages, c[1])[1] for c in cs if c[0] == "action") if k != "special")
        if acts:
            title = " / ".join(acts)
        elif kinds:                                         # (an action without a name of its own: its kind)
            title = capital(words.get("jb.sfx.k." + kinds[0], ""))
        elif weapons:
            title = words.get("jb.sfx.weapon", "{weapon}").replace("{weapon}", " / ".join(weapons))
        elif any(c[0] == "bare" for c in cs):
            title = words.get("jb.sfx.bare", "")
        elif mons:
            counts = {}
            for c in mons:
                counts[c[2]] = counts.get(c[2], 0) + 1
            a = max(counts, key=lambda x: (counts[x], x == ATTACK[n]))     # (the action most of them play it for)
            who = several(first((monster(c[1]) for c in mons if c[2] == a), 99))
            what = action(a)
            title = words.get("jb.sfx.monster", "{monster}: {action}").replace("{monster}", who).replace("{action}", what) if what else who
        elif any(c[0] == "event" for c in cs):
            at = _most([c[1] for c in cs if c[0] == "event"], places)
            title = told.get(se) or (words.get("jb.sfx.scene", "").replace("{place}", several(at)) if at else words.get("jb.sfx.story", ""))
        elif any(c[0] in ("effect", "action") for c in cs):
            title = words.get("jb.sfx.fight", "")
        if title:
            out[se] = title
    return {**out, **own}
