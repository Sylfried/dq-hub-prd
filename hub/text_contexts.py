"""Where DQ IV, V and VI use the texts of their messages' files, for the translator (translation/workshop.py where), read from the player's own files:
- the maps' scripts (assets/script: hub/maps4.py people): the map, the chapter, who says it (the sheet of who one talks to, none for a scene or a thing examined);
- the party's talks (assets/param/param_player_talk1-6.dat in DQ IV, leveldata/dq?ds_partytalk_*.dat in V and VI: cmn::PartyTalk::getPartyTalk): the map, the chapter, the message just read they answer to;
- the tables of the items and of the battles' actions (param::ItemList, ActionParam, AppriseItem): the message of each action, the description of each item and spell, what Torneko says of an item.
Keys and numbers only, kept in data/cache/translation/<game>; nothing of the game is in the repository.
"""
import re, struct
from collections import Counter, defaultdict

from translation import sources
from translation.pack import pack_path

from . import gallery4, gallery56, maps4, sound_contexts

GAMES = sound_contexts.GAMES
# the commands that say something (the engines' CommandFunction): a message and how many there are from it; one alone; several (zeros after them)
COUNTED = {4: (3, 5), 5: (7, 9, 218, 220, 355, 373), 6: (8, 10, 12, 14, 55, 56)}
ALONE = {4: (21,), 5: (271, 281, 415), 6: (51, 53, 54)}
LISTED = {4: (4, 6, 219), 5: (8, 10, 219, 221, 268, 269, 317, 410), 6: (9, 11, 13, 15, 110, 111, 381)}
# the party's talks: a row's size, where its message is, the one it answers to, its map's number (DQ IV: a row of param_map_floor); each file's chapter
TALKS = {4: (44, 0x10, 0, 0x18), 5: (44, 4, 0, 0x20), 6: (36, 0x10, 0, 0x18)}
TALK_FILES = {4: {f"param/param_player_talk{n}": n for n in range(1, 7)},
              5: {f"leveldata/dq5ds_partytalk_{name}": n for n, name in enumerate(("younen", "seinen", "sounen", "ending"), 1)},
              6: {f"leveldata/dq6ds_partytalk_chapter{name}": n for n, name in enumerate(("1", "2", "3", "4", "_ending"), 1)}}
WORLD_FLOOR = {4: {0x220: "field", 0x221: "field_yami"}, 5: {901: "field", 902: "fairy_b", 903: "fairy_a", 904: "evil"}}       # (setPartyTalkMessage: outside, by Global::getFieldType)
# the rows of the items' and the actions' tables: where the number of what describes one is (an item's: in the menus, then what is said of its use); the file of the same descriptions in a battle
ITEM_TOLD, ACTION_TOLD = {4: (4,), 5: (4, 12), 6: (4, 8)}, {4: 32, 5: 24, 6: 8}
IN_BATTLE = {"mobile/dq4": ("b0831000", "b0835000"), "mobile/dq5": ("b0836000", "b0840000"), "mobile/dq6": ("b0836000", "b0842000")}
SCENES = {"battle": "{@ctx.battle}", "z": "{@ctx.tests}"}       # (the scripts of the maps that no name says: a battle's; the developers' own rooms; the others, what a scene shows)
BOARDS = ("sq", "sr", "ss")                                   # (DQ V: the rooms of treasure of its T 'n' T boards)
NEAR = 30                                                     # a text nothing was found to use: where the one used at most so many numbers before it in its file is


def used(game):
    """{"at": {key: [[a map, its chapters, the sheet of who one talks to or None]]}, "after": {key: [[a map, its chapter, the key of the message it answers to or None]]}, "who": {a name over a
    message, or its code: the sheet of who has it}, "acts": {key: [the actions of the battles that say it]}, "about", "use": {the key of a description, of what is said of an item's use: [those of the
    names it is about]}, "told": {the key of a name: that of its description}, "near": {key: the key of the one before it}, "place": [the messages that say where the party is]}."""
    files = sound_contexts._files(game)
    if not all(f.is_file() for f in files):                  # (its texts are kept: the translator goes on without the game)
        return {**dict.fromkeys(("at", "after", "who", "acts", "about", "use", "told", "near"), {}), "place": []}
    return sources.kept(f"translation/{game}/used", [sources.texts_stamp(game)[1], *map(sources.stamp, files), sources.code_mark("hub/text_contexts.py")], lambda: _used(game))


def _used(game):
    n, src = GAMES[game], sources.load(game)["source"]
    with sources.Zip(sound_contexts._files(game)[0]) as z:
        first = {f[14:-4]: struct.unpack_from("<I", z.read(f), 8)[0] for f in z.namelist() if re.fullmatch(r"assets/msg/en/b0\d+\.mpt", f)}
        keys = {first[k.split("#")[0]] + int(k.split("#")[1]): k for k in src if k.split("#")[0] in first}
        order = sorted(keys)
        place = {m: i for i, m in enumerate(order)}
        at, who, names = defaultdict(dict), defaultdict(Counter), {}
        sheets, later = set(gallery4.sheets(game) or ()), maps4.chapters(list(maps4.links(game))) if n == 4 else {}
        for f in z.namelist():
            if not f.startswith("assets/script/") or not f.endswith(".bin"):
                continue
            name, d = f[14:-4], z.read(f)
            try:
                for chapter, (group, _) in enumerate(maps4._parts(d, 0)[n == 6:]):
                    if later.get(chapter, {}).get("maps") and name[:2] not in later[chapter]["maps"]:      # (DQ IV: a chapter that never goes there, its characters left)
                        continue
                    for i, (o, _) in enumerate(maps4._parts(d, group)):
                        head, *parts = maps4._parts(d, o)
                        sheet = struct.unpack_from("<2i", d, head[0])[1] if i and head[1] >= 24 else None
                        for m in (m for p, _ in parts for m in _said(n, maps4._commands(d, p), order, place)):
                            key = keys[m]
                            at[key].setdefault((name, sheet if sheet in sheets else None), set()).add(chapter)
                            named = re.match(r"@a([^@]+)@b", src[key])
                            if named and sheet in sheets:
                                who[named.group(1).strip()][sheet] += 1
            except struct.error:                              # (a file of tests, cut)
                pass
        floors = ({i: r for i, r in enumerate(_floors(game))} if n == 4 else gallery56.floors(game)) | WORLD_FLOOR.get(n, {})
        after = defaultdict(list)
        for f, chapter in TALK_FILES[n].items():
            d, (size, message, before, floor) = z.read(f"assets/{f}.dat"), TALKS[n]
            for p in range(4 if n == 4 else 20, len(d) - size + 1, size):
                m, b = struct.unpack_from("<I", d, p + message)[0], struct.unpack_from("<I", d, p + before)[0]
                row = [floors.get(struct.unpack_from("<H", d, p + floor)[0]), chapter, keys.get(b) if b else None]
                if m in keys and row not in after[keys[m]]:
                    after[keys[m]].append(row)
    _goes_on(after, order, keys)
    acts, about, use, named, tables = defaultdict(list), defaultdict(list), defaultdict(list), {}, _tables(game)
    for a, r in enumerate(tables["action"]):
        m, told = (struct.unpack_from("<I", r, p)[0] for p in (0, ACTION_TOLD[n]))
        if m and m in keys:
            acts[keys[m]].append(a)
        if told in keys and keys[told].startswith("b083"):    # (not a spell's: nothing there)
            about[keys[told]].append(f"{sound_contexts.SPELLS}#{a - 1}")
            named[f"{sound_contexts.SPELLS}#{a - 1}"] = keys[told]
    for i, r in enumerate(tables["item"]):
        for said, p in zip((about, use), ITEM_TOLD[n]):
            told = struct.unpack_from("<I", r, p)[0]
            if told in keys:
                said[keys[told]].append(f"{sound_contexts.ITEMS}#{i - 1}")
                named.setdefault(f"{sound_contexts.ITEMS}#{i - 1}", keys[told])
    for i, r in enumerate(tables["opinion"]):
        for m in struct.unpack("<7I", r):
            if m in keys:
                about[keys[m]].append(f"{sound_contexts.ITEMS}#{i - 1}")
    menus, battle = IN_BATTLE[game]
    for said in (about, use):
        said.update({k.replace(menus, battle): names for k, names in said.items() if k.startswith(menus)})
    real = lambda v: {w: ch for w, ch in v.items() if w[0][0] != "z"} or v      # (a test's only when nothing else says it)      # noqa: E731
    at = {k: [[name, sorted(ch), sheet] for (name, sheet), ch in real(v).items()] for k, v in at.items()}
    near, last = {}, None
    for m in order:
        k = keys[m]
        if k in at or k in after:
            last = m, k
        elif last and m - last[0] <= NEAR and last[1].split("#")[0] == k.split("#")[0] and k not in acts:
            near[k] = last[1]
    looks = {name: c.most_common(1)[0][0] for name, c in who.items() if c.most_common(1)[0][1] * 5 >= sum(c.values()) * 3}
    members = {sound_contexts.name(src.get(f"b1001000#{m - 1}")): h for m, h in maps4.MEMBERS.items() if m > 2} if n == 4 else {}
    return {"at": at, "after": dict(after), "who": {**looks, **members}, "acts": dict(acts), "about": dict(about), "use": dict(use), "told": named, "near": near,
            "place": [k for k, t in src.items() if "%a001300" in t] if n > 4 else []}


def _floors(game):
    d = maps4._asset(game, "param/param_map_floor.dat")
    return [d[4 + 42 * i + 2:4 + 42 * i + 10].split(b"\0")[0].decode("latin1") for i in range((len(d) - 4) // 42)]


def _said(n, commands, order, place):
    """The numbers of the messages some commands say."""
    for op, *a in commands:
        if op in COUNTED[n] and a and a[0] in place:
            yield from order[place[a[0]]:place[a[0]] + (a[1] if 0 < a[1] < 20 else 1)]
        elif op in ALONE[n] and a and a[0] in place:
            yield a[0]
        elif op in LISTED[n]:
            yield from (m for m in a if m > 9 and m in place)  # (a small number among them: what is asked, not a message)


def _goes_on(after, order, keys):
    """The messages that follow one of the party's, said with it: the next numbers, until one is missing."""
    last = None
    for m in order:
        if keys[m] in after:
            last = m, after[keys[m]]
        elif last and m - last[0] <= 2 and keys[m].startswith(("b05", "b06", "b07")):
            after[keys[m]], last = last[1], (m, last[1])
        else:
            last = None


def _tables(game):
    if GAMES[game] > 4:
        return {"item": gallery56.rows(game, "item_list"), "action": gallery56.rows(game, "action"), "opinion": ()}
    with sources.Zip(sound_contexts._files(game)[1]) as z:
        lib = z.read("lib/arm64-v8a/libdq4core.so")
    return {name: sound_contexts._dq4_table(lib, name) for name in ("item", "action", "opinion")}


def names(game, lang):
    """A map's name in a language of the hub, as the Maps tab says it (f(map); what it is where it has none, as texts of the hub): a place's copy for a scene, the place; the rest, the letters of its place."""
    of = sources.latest(("map names", game, lang), [*sources.texts_stamp(game), sources.stamp(pack_path(game, lang))], lambda: maps4.map_names(game, lang))

    def name(m):
        return "" if not m else (of.get(m) or of.get(re.sub(r"ev\d*$", "", m)) or of.get("of." + maps4.place_code(game, m)) or of.get(m.rstrip("0123456789"))
                                 or ("{@mg.tnt}" if GAMES[game] == 5 and m.startswith(BOARDS) else SCENES.get(m) or SCENES.get(m[0]) or "{@ctx.cutscene}"))
    return name


def chapters(game, which):
    """What chapters are called (DQ V: its ages), as texts of the hub ({@key|value}: translation/workshop.py hub_words)."""
    n = GAMES[game]
    told = [c for c in which if 0 < c < {4: 7, 5: 4, 6: 5}[n]]
    end = ["{@gl.map4.end}"] if n > 4 and any(c >= 6 - (n == 5) * 2 or c == 5 for c in which) else []
    if n == 5:
        return ", ".join(["{@gl.map5.chapter%d}" % c for c in told] + end)
    one, many = ("gl.map4.chapter", "gl.shop.when") if n == 4 else ("gl.map6.chapter", "gl.map6.chapters")
    return ", ".join((["{@%s|list=%s}" % (many, ", ".join(map(str, told)))] if len(told) > 1 else ["{@%s|n=%d}" % (one, c) for c in told]) + end)
