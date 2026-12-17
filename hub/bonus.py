"""Bonus's points (Sylfried, 2026-11-29): the achievements of a game give points, its bonuses cost points. Everything can be
bought: the tabs (the Designer, the battles, the jukebox, the glossary, the map, the quizzes), the journal's history and each next step
(JOURNALS), and each map, monster, music and sound effect; nothing is open for nothing, but what was met playing (hub/progress.py seen:
the maps entered, the enemies met, the musics and sounds heard) is free. The achievements
pay for the tabs and the journal, not for everything: the rushes' and the quizzes' points, and more ways later for the
rest. Their name follows the game and its platform (POINTS_NAMES, 2026-12-02: DW1N, DQ1F, DQ4M). The hub's battles one at a
time (its Bestiary tab, the hero of the save chosen there) give none (Sylfried, 2026-11-29), the hero dead there costs 10
points (2026-12-02: at most those left; "duel": {fees, count}, duel_lost); its rushes, battles in a row, their points by the battles passed and how the rush ended, each rush paid first
("rush": {points, runs, fees, heals}; rush_start, rush_heal, rush_end); its quizzes, their points by the right answers, each set paid first
("quiz": {points, runs, fees}; quiz_start, quiz_end).

Dragon Warrior and Dragon Quest (Famicom: the same port, a game of its own): their achievements are the port's (projects/
dw-nes-portage/dw_pc/achievements.py: what unlocks each and its points; their names in the port's language files), noted by the
port in data/progress.json (Dragon Quest: progress-ja.json); the bonuses bought are the hub's (data/progress/<platform>.<game>.json,
"bought": {bonus: when}). The progression reset empties both: the port follows it (a new "reset" mark in its file).
An achievement obtained in an adventure where a cheat was used gives no points ("unearned": shown dashed, its points
still to win); until the game is finished once, the contents of those not obtained stay hidden, each one's to buy for 5
points ("ach.<id>"; Sylfried, 2026-12-01).
"""

import base64
import importlib.util
import json
import os
import re
import time

from . import edition, progress
from .gallery import DW_BLOCKS, DW_BOSSES, DW_CHARACTERS, DW_ITEM_NAMES, japanese_names

PORT = progress.ROOT / "projects" / "dw-nes-portage"
# what each bonus costs (Sylfried, 2026-11-29: everything to buy, the achievements no longer paying for all of it): the
# Designer, the battles of the monsters' close-ups, the resources, the messages, the quizzes (their tab; each set paid too:
# quiz_start), the journal (JOURNALS: its history, each next step), their sum less than the
# achievements' (tests: translation/tests/test_progress.py); the maps' tab (60: Sylfried, 2026-12-01), each map not explored
# (10 points, his price: bought in its Libre display only), monster (a boss 20, his price)
# and music, each sound effect (shorter: 5).
# Their keys: map.<MAP_* of the community disassembly, the overworld 1 to the last cave 29>, enemy.<its index, 0 to 39>,
# music.<the jukebox's BGM number, its jingles too>, sound.<its SE number>; the Designer's blocks and characters (Sylfried,
# 2026-12-01: 5 points each, free once shown in the game; tile.<block>, char.<its model>); the glossary's items (2026-12-07:
# 5 points each, free once owned in the game; item.<its index, hub/gallery.py DW_ITEM_NAMES; DQ IV: its number>).
ITEM_PRICE = 5
ITEMS = {"map": (range(0x01, 0x1D + 1), 10), "enemy": (range(40), 10), "music": (range(1, 27), 10), "sound": (range(1, 23), 5),
         "tile": (range(DW_BLOCKS), 5), "char": (tuple(c[0] for c in DW_CHARACTERS), 5), "item": (range(len(DW_ITEM_NAMES)), ITEM_PRICE)}
BOSS_PRICE = 20                            # (a boss, hub/gallery.py DW_BOSSES: twice a monster's; Sylfried, 2026-11-29)
SOUND_BASE = 0x7F                          # (SE<n>: the sound effect $7F + n the port notes heard)
# (reviewed, Sylfried, 2026-11-29 night: no farming; a first adventure's achievements, about 460 to 700 points, open every
# tab; the battles and the quizzes first and cheap, as they earn the points of the rest: rushes and quiz sets)
# (2026-12-01, his list: the battles 100; the quizzes with their first module, the silhouettes, each other module 20; the
# messages one of the Designer's parts; 2026-12-08: the Designer 30, the quizzes 60, the map 50, the jukebox 30, the glossary
# 40, the journal's history 20; the Resources removed, what they cost given back)
QUIZ_MODULES = ("silhouette", "sound", "monsters", "items")
TABS = {"designer": 30, "battles": 100, "quiz": 60, "maps": 50, "jukebox": 30, "glossary": 40, **{f"quiz.{m}": 20 for m in QUIZ_MODULES[1:]}}     # (every game's)
PRICES = {"nes/dq1": {**TABS, **{f"{kind}.{n}": BOSS_PRICE if kind == "enemy" and n in DW_BOSSES else price
                                 for kind, (numbers, price) in ITEMS.items() for n in numbers}}}
# The journal (Sylfried, 2026-12-07: the walkthrough becomes a journal, Dragon Warrior and Dragon Quest first; its content
# checked against the game: the community disassembly's TreasureTbl, MapEntryTbl, searches (DoSearch), fixed fights and old
# men, the hub's maps read from the ROM, and mikesrpgcenter.com's walkthrough): the quest's steps in order, each done by
# what the adventure played last did (its record, the port's dw_pc/progress.py: its facts, flags and maps, and when they
# came), one not done passed once its `until` is (an optional one, or one the game let the player go round); the next
# step: the first neither done nor passed. Its history 20 points, each next step 20, bought again for each new one: hub
# texts gl.journal.<step> (done) and gl.journal.<step>.do (what to do). Conditions: ("owned", key), ("flag", byte, mask),
# ("map", its number), ("any", conditions...); Dragon Quest IV's: ("switches", n), ("joined", a character), ("chapter", n reached).
JOURNAL_PRICE, JOURNAL_STEP_PRICE = 20, 20
_any = lambda *c: ("any", *c)                              # noqa: E731
_GOT = lambda *items: _any(*[("owned", f"item.{n}") for n in items], ("flag", "mods", 0x08))   # noqa: E731  (an item or what it led to: the bridge)
_DRAGONLORD = ("flag", "story", 0x04)
DW_JOURNAL = (
    ("throne", ("flag", "player", 0x08), None),                        # the throne room left
    ("equip", _any(*[("owned", f"weapon.{n}") for n in range(1, 8)]), ("map", 0x09)),   # a weapon bought (Brecconary)
    ("tablet", ("map", 0x1D), ("map", 0x09)),                           # Erdrick's cave B2 (its tablet)
    ("garinham", ("map", 0x09), None),
    ("flute", ("owned", "item.5"), _any(("flag", "story", 0x02), ("map", 0x0A))),    # Kol's fairy flute (for the golem)
    ("rimuldar", ("map", 0x0B), _GOT(10, 12, 13, 14)),                  # its keys (the harp or the stones: keys from elsewhere)
    ("stones", _GOT(12, 14), None),
    ("harp", _GOT(10, 13, 14), None),
    ("staff", _GOT(13, 14), None),
    ("green_dragon", ("flag", "story", 0x40), _DRAGONLORD),
    ("gwaelin", ("flag", "player", 0x02), _DRAGONLORD),                 # brought back to the king
    ("cantlin", _any(("flag", "story", 0x02), ("map", 0x0A)), _GOT(7, 14)),
    ("armor", ("owned", "armor.7"), _DRAGONLORD),                       # Hauksness: Erdrick's armour
    ("token", _GOT(7, 14), None),
    ("drop", _GOT(14), None),
    ("bridge", ("flag", "mods", 0x08), None),
    ("passage", ("flag", "mods", 0x04), None),                         # behind the Dragonlord's throne
    ("sword", ("owned", "weapon.7"), _DRAGONLORD),
    ("dragonlord", _DRAGONLORD, None))
JOURNALS = {"nes/dq1": DW_JOURNAL, "famicom/dq1": DW_JOURNAL}
PRICES["nes/dq1"].update({"journal": JOURNAL_PRICE, **{f"journal.{s}": JOURNAL_STEP_PRICE for s, _, _ in DW_JOURNAL}})
PRICES["famicom/dq1"] = dict(PRICES["nes/dq1"])          # (the same game, the same achievements)
# Dragon Quest IV (Sylfried's plan, issue #280: its Bonus, DQ4M): its achievements first (the dq456 port's persistence/achievements.py, noted in its
# data/saves/dq4/progress.json, their descriptions with the game's names kept there by the port, "texts"); its other bonuses to come (no price: open).
DQ456 = progress.ROOT / "projects" / "dq456-portage"
# Its journal (Sylfried, 2026-12-08: the walkthrough made Dragon Warrior's journal): the steps of each chapter, done by the game's own story switches (the port
# notes them, core/progress.py; each one read in the game's scripts: what sets it), a step passed once the next chapter began or its `until` came (an optional one);
# its texts gl.journal.dq4.<step>, the game's names in them ({bXXXXXXX#N}: journal_names). (Its tracks' prices: the jukebox's list, _dq456_prices.)
_on = lambda n: ("switches", n)                             # noqa: E731
DQ4_JOURNAL = tuple((step, done, _any(("chapter", chapter + 1), *until)) for chapter, steps in enumerate((
    (("prologue", _any(("joined", 3), _on(51))), ("angus", _on(54), _on(57)), ("agnes", _on(56), _on(57)), ("healie", _any(("joined", 12), _on(58)), _on(60)), ("talaria", _on(57), _on(60)),
     ("pawn", _on(60)), ("children", ("chapter", 2))),
    (("escape", _on(84)), ("kung", _on(87)), ("vrenor", _on(90)), ("armlet", _on(92)), ("anya", _on(94)), ("bazaar", _on(95)), ("elder", _on(97)), ("poet", _on(98)),
     ("nectar", _on(99)), ("tsar", _on(101)), ("endor", _on(102)), ("tourney", _on(103)), ("zamoksva", ("chapter", 3))),
    (("strongbox", _on(158), _on(140)), ("prisoner", _on(137)), ("fox", _on(140)), ("scroll", _on(144)), ("peace", _on(145)), ("permit", _on(146)),
     ("statue", _on(147), _on(149)), ("shop", _on(149)), ("order", _on(151), _on(153)), ("tunnel", _on(153)), ("east", ("chapter", 4))),
    (("hometown", _on(194), _on(196)), ("oojam", _on(196), _on(198)), ("silence", _on(195), _on(198)), ("powder", _on(197), _on(198)), ("balzack", _on(198)),
     ("pass", ("owned", 144)), ("voyage", ("chapter", 5))),
    (("village", _on(303)), ("mina", _on(306)), ("maya", _on(307)), ("faith", _on(309)), ("wagon", _on(310)), ("lighthouse", _on(316)), ("ship", _on(317)),
     ("mintos", _on(319), _on(326)), ("seed", _on(322)), ("root", _on(323)), ("kiryl", _on(326)), ("magic_key", _on(327)), ("ragnar", _on(330)), ("baalzack", _on(333)),
     ("magma", _on(334)), ("canalot", _on(336), _on(338)), ("tom", _on(337), _on(338)), ("helm", _on(338)), ("volcano", _on(340)), ("thief", _on(350)),
     ("ultimate_key", _on(351)), ("shield", _on(352)), ("armour", _on(358)), ("rosehill", _on(355), _on(362)), ("mod_rod", _on(359)), ("colossus", _on(360), _on(362)),
     ("council", _on(362)), ("estark", _on(365)), ("gas", _on(366)), ("balloon", _on(370)), ("orifiela", _on(371)), ("sword", _on(372)),
     ("bugle", ("owned", 155), _on(374)), ("zenithia", _on(374)), ("dragon", _on(377)), ("haven", _on(378)), ("barriers", _on(384)), ("manslayer", _on(386))),
    (("fungeon", _on(424)), ("flower", _on(426)), ("rose", _on(427)), ("psaro", _on(431)), ("aamon", _on(448)))), 1) for step, done, *until in steps)
JOURNALS["mobile/dq4"], JOURNAL_TEXTS = DQ4_JOURNAL, {"mobile/dq4": "gl.journal.dq4"}
PRICES["mobile/dq4"] = {**TABS, "journal": JOURNAL_PRICE, **{f"journal.{s}": JOURNAL_STEP_PRICE for s, _, _ in DQ4_JOURNAL}}
# Dragon Quest V and VI (Sylfried, 2026-12-07: the rules the same for the three games at once, their bonuses added one by one): the same prices; their jukebox for now
# (_dq456_prices), free once heard in the enhanced game; a tab shows once the game has it (CLAUDE.md, the rules every game follows)
PRICES["mobile/dq5"], PRICES["mobile/dq6"] = dict(TABS), dict(TABS)
MODULES = {"nes/dq1": PORT / "dw_pc" / "achievements.py", "famicom/dq1": PORT / "dw_pc" / "achievements.py",
           **{f"mobile/dq{n}": DQ456 / "dq456_pc" / "persistence" / f"achievements{'' if n == 4 else f'_dq{n}'}.py" for n in (4, 5, 6)}}
FINISHED = "dragonlord"                                    # (the game finished once: the achievements' contents shown)
FINISHED_OF = {"mobile/dq4": "psaro", "mobile/dq5": "nimzo", "mobile/dq6": "mortamor"}
ULTIMATE_OF = {"mobile/dq4": "aamon", "mobile/dq5": "estark_5", "mobile/dq6": "nokturnus"}     # (the last hidden boss: the published edition's jukebox whole)
POINTS_NAMES = {"nes/dq1": "DW1N", "famicom/dq1": "DQ1F", "mobile/dq4": "DQ4M", "mobile/dq5": "DQ5M", "mobile/dq6": "DQ6M"}
_modules = {}


def achievements(key="nes/dq1"):
    """The port's achievements module of a game (imports nothing of the port); DQ V's and VI's: their list, DQ IV's rules."""
    path = MODULES[key]
    if path not in _modules:
        spec = importlib.util.spec_from_file_location(f"achievements_{len(_modules)}", path)
        m = _modules[path] = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        if not hasattr(m, "reached"):
            m.reached, m.progress_of = achievements("mobile/dq4").reached, achievements("mobile/dq4").progress_of
    return _modules[path]


def _names(lang, key="nes/dq1"):
    """{key: text} of the port's achievements in a language (its files: en-us, fr-fr), English where it has none; the dq456 port's
    ("entries", a description's key ending in _desc) with the Dragon Warrior port's names (".desc")."""
    if key in DQ456_GAMES:
        out = {}
        for code in ("en-us", lang):
            try:
                doc = json.loads((DQ456 / "dq456_pc" / "languages" / key.split("/")[1] / f"{code}.json").read_text("utf-8"))   # (each game its own texts)
            except (OSError, ValueError):
                continue
            out.update({e["key"].replace("_desc", ".desc") if e["key"].endswith("_desc") else e["key"]: e.get("text") or e.get("en")
                        for e in doc.get("entries", ()) if e.get("key", "").startswith("achievements.") and (e.get("text") or e.get("en"))})
        return out
    out = {}
    for code in ("en-us", lang):
        try:
            doc = json.loads((PORT / "languages" / f"{code}.json").read_text("utf-8"))
        except (OSError, ValueError):
            continue
        out.update({e["key"]: e.get("text") or e.get("en") for e in doc.get("menus", ()) if e.get("key", "").startswith("achievements.")
                    and (e.get("text") or e.get("en"))})
    return out


DQ456_GAMES = progress.DQ456_PROGRESS
NAMED = re.compile(r"\{([a-z_]+(?:\.\w+)+)\|([^{}]*)\}")     # (a game's thing in a text: {item.06|Erdrick's Sword}, dw_pc/language.py)


def _port(key):
    return progress._json(progress.port_file(key)) or {}


def state(platform, game, lang="en-us"):
    """{achievements: [{id, points, name, desc, done (when) or None, progress [done, total] or None, section}], earned (the
    achievements', the rushes' and the quizzes'), spent, left, total (the achievements'), prices, bought: {bonus: when}, rush,
    quiz (their points), finished, free} or None for a game without points."""
    key = f"{platform}/{game}"
    if key not in PRICES:
        return None
    a = achievements(key)
    data = _port(key)
    unlocked = data.get("achievements") if isinstance(data.get("achievements"), dict) else {}
    unearned = data.get("unearned") if isinstance(data.get("unearned"), dict) else {}
    facts = data.get("facts") if isinstance(data.get("facts"), dict) else {}
    names = _names(lang, key)
    texts = data.get("texts") if isinstance(data.get("texts"), dict) else {}
    texts = next((t for t in (texts.get(lang), texts.get("en-us"), *texts.values()) if isinstance(t, dict)), {})   # (the port's, with the game's names)
    refs = japanese_names() if key == "famicom/dq1" else {}
    named = lambda text: NAMED.sub(lambda m: refs.get(m[1]) or m[2], text)     # noqa: E731  (the game's things: its names)

    def desc(n, kind):
        own = names.get(f"achievements.{n}.desc")                             # (its own words first: the port's copy may be older)
        if not own and kind[0] in ("chapter", "level") and f"achievements.desc_{kind[0]}" in names:
            own = names[f"achievements.desc_{kind[0]}"] % (kind[1] - (kind[0] == "chapter"))
        text = named(own or texts.get(n) or "")
        counted = a.progress_of(kind, {}) if "%d" in text else None          # (the dq456 port's: its total in the text)
        return text % counted[1] if counted else text
    section = None
    sections = {n: (section := a.SECTIONS.get(n, section)) for n, _, _ in a.LIST}       # (the one each is in: the ports' SECTIONS)
    items = [{"id": n, "section": sections[n], "points": p, "name": named(names.get(f"achievements.{n}", n)), "desc": desc(n, kind),
              "done": unlocked.get(n), "unearned": None if n in unlocked else unearned.get(n), "progress": a.progress_of(kind, facts)}
             for n, p, kind in a.LIST]
    done = FINISHED_OF.get(key, FINISHED)
    finished = done in unlocked or done in unearned
    price, full = prices(key, finished), prices(key)
    hub = progress._hub(platform, game)
    every = hub.get("bought") or {}
    bought = {b: t for b, t in every.items() if b in price}
    paid = hub.get("paid") if isinstance(hub.get("paid"), dict) else {}
    cost = lambda b: paid[b] if isinstance(paid.get(b), int) else LEGACY.get(b, full.get(b, 0))    # noqa: E731
    if "messages" in every and "designer" not in bought:      # (the messages bought: now a part of the Designer)
        bought["designer"], paid = every["messages"], {**paid, "designer": 0}
    rush = _rush(hub).get("points", 0)
    quiz = _rush(hub, "quiz").get("points", 0)
    free = _dq456_free(data, facts) if key in DQ456_GAMES else _free(platform, game, set(unlocked) | set(unearned), facts)
    ultimate = ULTIMATE_OF.get(key, FINISHED)
    opened = (("map.", "ach.") if finished else ()) + (("music.", "sound.") if edition.PRD and (ultimate in unlocked or ultimate in unearned) else ())
    if opened:                                                # (the game finished once: every map and hidden achievement, Sylfried, 2026-12-08)
        free = list(dict.fromkeys([*free, *(b for b in price if b.startswith(opened))]))
    earned = sum(a.POINTS.get(n, 0) for n in unlocked) + (0 if edition.PRD else rush + quiz)     # (the published edition: the achievements' points alone)
    purchases = [[when, b, cost(b)] for b, when in {**every, **bought}.items() if b in price or b in LEGACY]
    spent = sum(c for _, _, c in purchases) + sum(_rush(hub, k).get("fees", 0) for k in ("rush", "quiz", "reveal", "duel")) + _rush(hub).get("heals", 0)
    if edition.PRD:                                           # (nothing spent: what is revealed costs nothing)
        purchases, spent = [], 0
    return {"achievements": items, "earned": earned, "spent": spent, "left": earned - spent, "total": a.TOTAL,
            "purchases": purchases,
            "prices": price, "bought": bought, "rush": rush, "quiz": quiz, "finished": finished, "free": free,
            "reveal": 0 if edition.PRD else _sale(REVEAL, finished), "revealed": _revealed(hub), "points_name": POINTS_NAMES.get(key), "journal": journal(platform, game),
            "journal_texts": JOURNAL_TEXTS.get(key, "gl.journal"), "names": journal_names(key, lang) if key in JOURNAL_TEXTS else refs,
            "quiz_scores": _quiz_scores(hub)}


def sp():
    """The SP (Sylfried, 2026-12-07: success points): the points of the achievements unlocked, every game's together (not the
    rushes' nor the quizzes'). -> {earned, total, games: [{key, earned, total, done, count: its achievements unlocked, all of them}]}"""
    games = []
    for key in MODULES:
        a, data = achievements(key), _port(key)
        unlocked = [n for n in (data.get("achievements") if isinstance(data.get("achievements"), dict) else {}) if n in a.POINTS]
        games.append({"key": key, "earned": sum(a.POINTS[n] for n in unlocked), "total": a.TOTAL, "done": len(unlocked), "count": len(a.LIST)})
    return {"earned": sum(g["earned"] for g in games), "total": sum(g["total"] for g in games), "games": games}


def _dq456_free(data, facts):
    """DQ IV-VI: the monsters met, the musics and sound effects heard playing, the items owned (the port's progress.json)."""
    return [f"{kind}.{n}" for kind, key in (("enemy", "enemies"), ("music", "musics"), ("sound", "sounds")) for n in data.get(key, ()) if isinstance(n, int)] + \
        [f"item.{n}" for n in facts.get("owned", ()) if isinstance(n, int) and not isinstance(n, bool)]


def journal_names(key, lang):
    """{bXXXXXXX#N: the game's name in `lang`} of the names a game's journal uses (its hub texts in that language and in English)."""
    import re
    from translation.pack import Pack, fields, pack_path
    from . import sound_contexts
    refs = set()
    for code in dict.fromkeys((lang, "en-us")):
        path = pack_path("hub/ui", code)
        texts = Pack.load(path).texts if path.exists() else {}
        for k, v in texts.items():
            if k.startswith(JOURNAL_TEXTS[key] + "."):
                refs.update(re.findall(r"\{(b\d{7}#\d+)\}", fields(v).get("text") or ""))
    return sound_contexts.game_names(key, lang, refs) if refs else {}


def _free(platform, game, obtained, facts):
    """The bonuses the game gives for free: what was met playing (the maps, the enemies, the musics and sounds)."""
    seen = progress.seen(platform, game) or {}
    given = {"map": seen.get("maps", ()), "enemy": seen.get("enemies", ()), "music": seen.get("musics", ()),
             "sound": [n - SOUND_BASE for n in seen.get("sounds", ())], "item": seen.get("items", ())}
    items = [f"{kind}.{n}" for kind, numbers in given.items() for n in sorted(numbers) if n in ITEMS[kind][0]]
    return items + _designer_free(platform, game, seen, set(facts.get("owned", ())), FINISHED in obtained)


def journal(platform, game, adventure=None):
    """{adventure: its id (`adventure`, else the one played last) or None, steps: [{id, done, at (when, or None: before the
    port kept it), passed}], next: the next step's id or None (the quest accomplished)} of a game with a journal (JOURNALS),
    else None."""
    steps = JOURNALS.get(f"{platform}/{game}")
    if not steps:
        return None
    if adventure is None:
        ident, record = progress.last_adventure(platform, game)
    else:                                                    # (the one chosen: Sylfried, 2026-12-07)
        ident, record = adventure, progress._rules(platform, game, adventure).get("achievements")
        record = record if isinstance(record, dict) else {}
    facts = record.get("facts") if isinstance(record.get("facts"), dict) else {}
    explored = record.get("explored") if isinstance(record.get("explored"), dict) else {}
    times = record.get("times") if isinstance(record.get("times"), dict) else {}
    flags = facts.get("flags") if isinstance(facts.get("flags"), dict) else {}
    held = {**{k: set(facts.get(k) or ()) for k in ("owned", "joined", "switches")}, "map": set(explored.get("maps") or ()),
            "chapter": range(facts["chapter"] + 1 if isinstance(facts.get("chapter"), int) else 0)}

    def met(c):
        if c[0] == "any":
            return any(met(x) for x in c[1:])
        if c[0] in held:
            return c[1] in held[c[0]]
        v = flags.get(c[1], 0)
        return isinstance(v, int) and bool(v & c[2])

    def when(c):                                             # (the first of its conditions met, by the adventure's times)
        if c[0] == "any":
            return min((t for t in map(when, c[1:]) if t is not None), default=None)
        t = met(c) and times.get(f"flags.{c[1]}.{c[2]}" if c[0] == "flag" else f"{'maps' if c[0] == 'map' else c[0]}.{c[1]}")
        return t if isinstance(t, (int, float)) and not isinstance(t, bool) else None
    out, upcoming = [], None
    for name, done, until in steps:
        d = met(done)
        passed = not d and until is not None and met(until)
        out.append({"id": name, "done": d, "at": when(done) if d else None, "passed": passed})
        if upcoming is None and not d and not passed:
            upcoming = name
    return {"adventure": ident, "steps": out, "next": upcoming}


def _designer_free(platform, game, seen, owned, finished):
    """The Designer's blocks shown in the game (on the maps entered; the overworld's where it was discovered) and characters
    loaded (on the maps entered; the hero's looks as he was equipped, carrying Gwaelin, at the end), all of them once the
    game is finished (Sylfried, 2026-12-01)."""
    if finished:
        return [f"{kind}.{n}" for kind in ("tile", "char") for n in ITEMS[kind][0]]
    try:
        from . import gallery
        maps = gallery._read(platform, game)[1]
    except Exception:                                              # (no ROM: only what does not need it)
        maps = None
    blocks, chars = set(), {"hero"}
    numbers, story = set(seen.get("maps", ())), set(seen.get("story", ()))
    try:
        world = base64.b64decode(seen.get("world") or "")
    except (ValueError, TypeError):
        world = b""
    for m in (g for group in (maps or {}).get("groups", ()) for g in group["maps"]):
        if m["number"] not in numbers:
            continue
        cells = base64.b64decode(m["cells"])
        if m["number"] == progress.OVERWORLD:
            cells = bytes(c for i, c in enumerate(cells) if i >> 3 < len(world) and world[i >> 3] & (0x80 >> (i & 7)))
        blocks.update(cells)
        chars.update(n["model"] for n in m.get("npcs", ()) if not n.get("when") or n["when"] in story)   # (there as things were then)
    water = (maps or {}).get("editor", {}).get("water") or []
    if water and blocks & set(water):
        blocks.add(water[0])                                        # (the shores: water)
    weapon, shield = any(o.startswith("weapon.") for o in owned), any(o.startswith("shield.") for o in owned)
    chars.update(k for k, on in (("hero_weapon", weapon), ("hero_shield", shield), ("hero_both", weapon and shield),
                                 ("hero_gwaelin", "gwaelin" in story), ("trumpeter", "dragonlord" in story)) if on)
    return [f"tile.{b}" for b in sorted(blocks) if b in ITEMS["tile"][0]] + [f"char.{c}" for c in ITEMS["char"][0] if c in chars]


def _revealed(hub):
    keys = hub.get("reveal", {}).get("keys") if isinstance(hub.get("reveal"), dict) else None
    return [k for k in keys if isinstance(k, str)] if isinstance(keys, list) else []


def _rush(hub, kind="rush"):
    r = hub.get(kind)
    return {k: v for k, v in r.items() if isinstance(v, int)} if isinstance(r, dict) else {}


# The points' history (Sylfried, 2026-12-07: clicking a game's points, what gave them and what they paid, when): the
# achievements and purchases carry their time; the rushes', quizzes', maps' and Bestiary's points are noted as they change
# ("log": [time, kind, points]); what they came to before that, undated.
LOGGED = {"rush": ("rush", "points", 1), "rush.fee": ("rush", "fees", -1), "rush.heal": ("rush", "heals", -1), "quiz": ("quiz", "points", 1), "quiz.fee": ("quiz", "fees", -1),
          "reveal": ("reveal", "fees", -1), "duel": ("duel", "fees", -1)}


def _log(data, kind, points):
    log = data.get("log") if isinstance(data.get("log"), list) else []
    data["log"] = [*log, [round(time.time(), 3), kind, points]]


def history(platform, game, lang="en-us"):
    """{entries: [{at (seconds, or None: before the history was kept), kind (ach, buy, LOGGED's), id,
    points (+ or -)}], newest first, earned, spent, left}: the entries add up to the points left."""
    s = state(platform, game, lang)
    if s is None:
        raise LookupError(game)
    hub = progress._hub(platform, game)
    log = [x for x in (hub.get("log") if isinstance(hub.get("log"), list) else []) if isinstance(x, list) and len(x) == 3 and x[1] in LOGGED and isinstance(x[2], int)]
    out = [{"at": x["done"], "kind": "ach", "id": x["id"], "points": x["points"]} for x in s["achievements"] if x["done"]]
    out += [{"at": at, "kind": "buy", "id": b, "points": -c} for at, b, c in s["purchases"]]
    out += [{"at": at, "kind": k, "id": "", "points": p} for at, k, p in log]
    for k, (field, part, sign) in LOGGED.items():
        rest = _rush(hub, field).get(part, 0) - sum(abs(p) for _, kind, p in log if kind == k)
        if rest:
            out.append({"at": None, "kind": k, "id": "", "points": sign * rest})
    if edition.PRD:                                           # (the published edition: the achievements' alone)
        out = [e for e in out if e["kind"] == "ach"]
    out.sort(key=lambda e: (e["at"] is not None, e["at"] if isinstance(e["at"], (int, float)) else 0), reverse=True)
    return {"entries": out, "earned": s["earned"], "spent": s["spent"], "left": s["left"]}


# What a map shows when asked (Sylfried, 2026-11-29; 11-30: always paid): a chest's content or what a character offers (a shop,
# an inn...), 5 points each; since 2026-12-07 once only, each thing revealed kept ("reveal": {fees, count, keys}: the page's
# names of them, a randomized adventure's its own)
REVEAL = 5


def reveal(platform, game, key=None):
    """One thing of a map revealed (`key`: its name; one revealed before: free): its price paid with the points left. -> state()."""
    s = state(platform, game)
    if s is None:
        raise LookupError(game)
    if key is not None and (not isinstance(key, str) or len(key) > 120):
        raise ValueError(key)
    if key in s["revealed"]:
        return s
    if s["left"] < s["reveal"]:
        raise ValueError("not enough points")
    data = progress._hub(platform, game)
    r = _rush(data, "reveal")
    data["reveal"] = {**r, "fees": r.get("fees", 0) + s["reveal"], "count": r.get("count", 0) + 1,
                      "keys": _revealed(data) + ([key] if key else [])}
    _log(data, "reveal", -s["reveal"])
    progress._hub_write(platform, game, data)
    return state(platform, game)


DUEL_LOSS = 10


def duel_lost(platform, game):
    """The hero dead in a battle of the Bestiary alone (not a rush): DUEL_LOSS points lost, at most those left. -> state() and "lost"."""
    _dev_only()
    s = state(platform, game)
    if s is None:
        raise LookupError(game)
    data = progress._hub(platform, game)
    r = _rush(data, "duel")
    lost = max(0, min(DUEL_LOSS, s["left"]))
    data["duel"] = {**r, "fees": r.get("fees", 0) + lost, "count": r.get("count", 0) + 1}
    _log(data, "duel", -lost)
    progress._hub_write(platform, game, data)
    return {**state(platform, game), "lost": lost}


def _port_battles(key):
    """What the dq456 port's battles came to (DQ IV's are fought there: its progress.json): {rush: the rushes' points, lost: the battles lost alone, heals: the points their healings cost}."""
    data = _port(key) if key in DQ456_GAMES else {}
    return {"rush": _rush(data).get("points", 0), "lost": _rush(data, "duels").get("lost", 0), "heals": _rush(data).get("heals", 0)}


def unsettled(platform, game):
    """Battles of the port the hub has not counted yet (settle; the published edition has none)."""
    if edition.PRD:
        return False
    known = progress._hub(platform, game).get("port")
    return _port_battles(f"{platform}/{game}") != {"rush": 0, "lost": 0, "heals": 0, **(known if isinstance(known, dict) else {})}


def settle(platform, game):
    """The port's battles since the last time counted as the hub's own are (Dragon Warrior's): a rush's points, DUEL_LOSS lost a battle alone lost,
    at most the points left then; in the points' history."""
    data, now = progress._hub(platform, game), _port_battles(f"{platform}/{game}")
    before = data.get("port") if isinstance(data.get("port"), dict) else {}
    gained, battles, heals = (max(0, now[k] - before.get(k, 0)) for k in ("rush", "lost", "heals"))
    lost = max(0, min(DUEL_LOSS * battles, state(platform, game)["left"] + gained - heals))
    data["port"] = now
    for kind, part, points in (("rush", "points", gained), ("rush.heal", "heals", heals), ("duel", "fees", lost)):
        if points:
            field = LOGGED[kind][0]
            r = _rush(data, field)
            data[field] = {**r, part: r.get(part, 0) + points}
            _log(data, kind, points if part == "points" else -points)
    progress._hub_write(platform, game, data)


def rush_start(platform, game, fee):
    """A rush begins: its entry `fee` paid with the points left (Sylfried, 2026-11-29: as at the casino, by what it can win;
    hub/web/gallery.js glRushFee). -> state()."""
    _dev_only()
    s = state(platform, game)
    if s is None or not isinstance(fee, int) or isinstance(fee, bool) or fee < 0:
        raise LookupError(fee)
    if fee > s["left"]:
        raise ValueError("not enough points")
    data = progress._hub(platform, game)
    r = _rush(data)
    data["rush"] = {**r, "fees": r.get("fees", 0) + fee}
    _log(data, "rush.fee", -fee)
    progress._hub_write(platform, game, data)
    return state(platform, game)


# A rush (Sylfried, 2026-11-29, his rules of the evening, as "Who wants to be a millionaire"): the battle at position k of the
# session gives 5 x k points; every 5 battles a step secures what was won so far; it can be stopped only there (all of it
# kept), or at its end (all of it); the hero dead or the rush given up (RUN): half of what the last step secured. The hero
# healed at each battle: half the points; at each step: three quarters; never: all of them. In a random order: half as much
# again (its entry too; his rule, the same evening).
RUSH_STEP, RUSH_GAIN, RUSH_RANDOM = 5, 5, 150
RUSH_OUTCOMES = ("end", "stop", "out")
RUSH_HEALS = {"none": 100, "five": 75, "each": 50, "choice": 100}
# (2026-12-08: healed as the player chooses, "choice": asked between two battles, 5 points at first, 5 more every 5 battles;
# all the points: "rush": {heals}; DQ IV's: its port's core/rush.py)
RUSH_HEAL = 5


def rush_points(done, heal, random=False):
    """What `done` battles of a rush have won (5 x 1 + 5 x 2 + ...), by its healing (RUSH_HEALS) and its order."""
    return RUSH_GAIN * done * (done + 1) // 2 * RUSH_HEALS[heal] * (RUSH_RANDOM if random else 100) // 10000


def rush_kept(done, outcome, heal, random=False):
    """What a rush gives: all it won at its end or stopped at a step, else half of what its last step secured."""
    if outcome == "out":
        return rush_points(done // RUSH_STEP * RUSH_STEP, heal, random) // 2
    return rush_points(done, heal, random)


def rush_heal(platform, game, done):
    """The hero healed in a rush after `done` battles: its price paid with the points left. -> state()."""
    _dev_only()
    s = state(platform, game)
    if s is None or not isinstance(done, int) or isinstance(done, bool) or done < 1:
        raise LookupError(done)
    price = RUSH_HEAL * (1 + done // RUSH_STEP)
    if price > s["left"]:
        raise ValueError("not enough points")
    data = progress._hub(platform, game)
    r = _rush(data)
    data["rush"] = {**r, "heals": r.get("heals", 0) + price}
    _log(data, "rush.heal", -price)
    progress._hub_write(platform, game, data)
    return state(platform, game)


def rush_end(platform, game, done, outcome, heal="none", random=False, adventure=None):
    """A rush ended (hub/web/gallery.js): `done` battles passed, `outcome` how (RUSH_OUTCOMES: "stop" only at a step), `heal`
    its healing (RUSH_HEALS), `random` its order shuffled, `adventure` its hero's (the ID of the save's adventure, or none:
    the game's start). -> state() and "gained". A hero of an adventure where a cheat was used: none (the port's rule)."""
    _dev_only()
    key = f"{platform}/{game}"
    if key not in PRICES or outcome not in RUSH_OUTCOMES or heal not in RUSH_HEALS or not isinstance(done, int) or \
            isinstance(done, bool) or done < 0 or (outcome == "stop" and done % RUSH_STEP):
        raise LookupError(outcome)
    gained = 0 if progress.cheated(platform, game, adventure) else rush_kept(done, outcome, heal, bool(random))
    data = progress._hub(platform, game)
    r = _rush(data)
    data["rush"] = {**r, "points": r.get("points", 0) + gained, "runs": r.get("runs", 0) + 1}
    _log(data, "rush", gained)
    progress._hub_write(platform, game, data)
    return {**state(platform, game), "gained": gained}


# The quizzes (Sylfried, 2026-11-29, his rules of the evening): a set of 5, 10, 15... questions (at most as many as what was
# discovered; hub/web/gallery.js) costs a point a question; each right answer 5 points, more with more answers to choose
# from (3: as they are, 6: x1.25, 9: x1.5), and all of them right x1.5. Timed (2026-12-01: 5 to 30 seconds a question, his
# choice): always more, the more the shorter (30 s: x1.25, 5 s: x2.5).
QUIZ_STEP, QUIZ_MOST, QUIZ_GAIN, QUIZ_PERFECT = 5, 100, 5, 150
QUIZ_CHOICES = {3: 100, 6: 125, 9: 150}
QUIZ_TIMER = range(5, 31)


def quiz_timed(timer):
    """The factor (%) of a timed quiz: none, or 5 to 30 seconds a question."""
    return 100 if timer is None else 125 + 5 * (QUIZ_TIMER[-1] - timer)


def quiz_points(questions, good, choices=3, timer=None):
    points = QUIZ_GAIN * good * QUIZ_CHOICES[choices] * quiz_timed(timer) // 100
    return (points * QUIZ_PERFECT // 100 if good == questions else points) // 100


QUIZ_KEPT = 10                               # (the published edition: each quiz's best scores, no points)


def _quiz_scores(hub):
    """{module: [[score, when, right answers, questions, choices, timer]...]}: each quiz's best scores, the best first."""
    kept = hub.get("quiz_scores") if isinstance(hub.get("quiz_scores"), dict) else {}
    return {m: [x for x in kept[m] if isinstance(x, list) and len(x) == 6][:QUIZ_KEPT] for m in QUIZ_MODULES if isinstance(kept.get(m), list)}


def _dev_only():
    if edition.PRD:
        raise LookupError("not in this edition")


def _quiz_set(questions):
    return isinstance(questions, int) and not isinstance(questions, bool) and 0 < questions <= QUIZ_MOST and not questions % QUIZ_STEP


def _unlocked(key, tab):
    """A tab of the game open whatever was played (the hub's settings: "Unlock everything", Sylfried, 2026-11-29)."""
    from . import library
    return tab in ((library.settings().get("unlocked") or {}).get(key) or [])


def quiz_start(platform, game, questions, module=QUIZ_MODULES[0]):
    """A quiz's set begins: its price paid (a point a question), the quizzes bought (their first module), or the module.
    -> state()."""
    key = f"{platform}/{game}"
    s = state(platform, game)
    if s is None or not _quiz_set(questions) or module not in QUIZ_MODULES:
        raise LookupError(questions)
    if edition.PRD:                                           # (the published edition: every quiz open, nothing to pay)
        return s
    if not _unlocked(key, "quiz") and ("quiz" not in s["bought"] or (module != QUIZ_MODULES[0] and f"quiz.{module}" not in s["bought"])):
        raise ValueError("the quizzes are not bought")
    if questions > s["left"]:
        raise ValueError("not enough points")
    data = progress._hub(platform, game)
    q = _rush(data, "quiz")
    data["quiz"] = {**q, "fees": q.get("fees", 0) + questions}
    _log(data, "quiz.fee", -questions)
    progress._hub_write(platform, game, data)
    return state(platform, game)


def quiz_end(platform, game, questions, good, choices=3, timer=None, module=None):
    """A quiz's set answered: `good` right answers of `questions`, `choices` answers offered each, `timer` seconds a question
    or none, `module` which quiz. -> state() and "gained" (the published edition: its score, kept among the quiz's best, no point)."""
    if f"{platform}/{game}" not in PRICES or not _quiz_set(questions) or choices not in QUIZ_CHOICES or not isinstance(good, int) \
            or isinstance(good, bool) or not 0 <= good <= questions or not (timer is None or (type(timer) is int and timer in QUIZ_TIMER)) \
            or not (module is None or module in QUIZ_MODULES):
        raise LookupError(good)
    gained = quiz_points(questions, good, choices, timer)
    data = progress._hub(platform, game)
    if edition.PRD:
        best = _quiz_scores(data)
        mine = [gained, round(time.time(), 3), good, questions, choices, timer]
        best[module or QUIZ_MODULES[0]] = sorted([*best.get(module or QUIZ_MODULES[0], []), mine], key=lambda x: (-x[0], x[1]))[:QUIZ_KEPT]
        data["quiz_scores"] = best
        progress._hub_write(platform, game, data)
        return {**state(platform, game), "gained": gained, "kept": mine in best[module or QUIZ_MODULES[0]]}
    q = _rush(data, "quiz")
    data["quiz"] = {**q, "points": q.get("points", 0) + gained, "runs": q.get("runs", 0) + 1}
    _log(data, "quiz", gained)
    progress._hub_write(platform, game, data)
    return {**state(platform, game), "gained": gained}


ACHIEVEMENT_PRICE = 5                       # (a hidden achievement's content: Sylfried, 2026-12-01)


# Every price 25 % off once the game is finished (the Dragonlord defeated once: Sylfried, 2026-12-01); what was bought keeps
# what it cost ("paid": {bonus: points}; bought before: its price then, LEGACY for those that changed)
SALE = 75
LEGACY = {"battles": 50, "designer": 150, "messages": 60}


def _sale(price, finished):
    return (price * SALE + 50) // 100 if finished else price


_tracks = {}


def _dq456_prices(key):
    """DQ IV's (V's and VI's: their jukebox alone for now) jukebox, monsters and items, at Dragon Warrior's prices (a music 10, a sound effect 5, a monster 10, a boss 20,
    an item 5, a monster's drop 5): music.<its BGM number>, sound.<its SE number>, enemy.<its number>, item.<its number>, drop.<its monster's number>
    (hub/jukebox.py's list and hub/gallery.py's, read
    once; no game files: none)."""
    if key not in _tracks:
        try:
            from . import gallery, jukebox
            platform, game = key.split("/")
            listed = jukebox.tracks(platform, game, "en-us")["tracks"]
            _tracks[key] = {("music." if t["id"].startswith("BGM") else "sound.") + str(t["n"]): ITEMS["music" if t["id"].startswith("BGM") else "sound"][1] for t in listed}
            if key in gallery.DQ456_GALLERY:
                _tracks[key].update({f"enemy.{n}": BOSS_PRICE if boss else ITEMS["enemy"][1] for n, boss in gallery.dq4_monsters()})
                _tracks[key].update({f"drop.{n}": ITEM_PRICE for n, _ in gallery.dq4_monsters()})     # (what it drops: 2026-12-09)
                _tracks[key].update({f"item.{i['n']}": ITEM_PRICE for i in gallery.dq4_items()})
        except Exception:
            return {}
    return _tracks[key]


def prices(key, finished=False):
    """What each bonus of a game costs: PRICES, and seeing a hidden achievement's content (ACHIEVEMENT_PRICE); 25 % off once
    the game is finished."""
    own = {**PRICES[key], **(_dq456_prices(key) if key in DQ456_GAMES else {})}
    every = {b: _sale(p, finished) for b, p in {**own, **{f"ach.{n}": ACHIEVEMENT_PRICE for n, _, _ in achievements(key).LIST}}.items()}
    if edition.PRD:                       # (the published edition: no tab to open, what is not open yet waits to be met, revealed for free or the game finished)
        return {b: 0 for b in every if b not in TABS and b != "journal"}
    return every


def buy(platform, game, bonus):
    """Buys a bonus with the points left. -> state()."""
    s = state(platform, game)
    if s is None or bonus not in s["prices"] or (edition.PRD and not bonus.startswith(REVEALED)):
        raise LookupError(bonus)
    if bonus not in s["bought"] and bonus not in s["free"]:
        if s["left"] < s["prices"][bonus]:
            raise ValueError("not enough points")
        data = progress._hub(platform, game)
        data["bought"] = {**(data.get("bought") or {}), bonus: round(time.time(), 3)}
        data["paid"] = {**(data.get("paid") if isinstance(data.get("paid"), dict) else {}), bonus: s["prices"][bonus]}
        progress._hub_write(platform, game, data)
    return state(platform, game)


REVEALED = ("ach.", "journal.")            # (the published edition: what is revealed for free, the rest only met)


def reveal_all(platform, game):
    """The published edition: every achievement's content revealed at once. -> state()."""
    s = state(platform, game)
    if s is None or not edition.PRD:
        raise LookupError(game)
    now, data = round(time.time(), 3), progress._hub(platform, game)
    hidden = [b for b in s["prices"] if b.startswith("ach.") and b not in s["bought"] and b not in s["free"]]
    data["bought"] = {**(data.get("bought") or {}), **{b: now for b in hidden}}
    data["paid"] = {**(data.get("paid") if isinstance(data.get("paid"), dict) else {}), **{b: 0 for b in hidden}}
    progress._hub_write(platform, game, data)
    return state(platform, game)


def reset(platform, game):
    """The progression of a game back to nothing: what the port noted (seen, achievements; it follows the new mark) and what
    the hub keeps (viewed, bought)."""
    if f"{platform}/{game}" not in PRICES:
        raise LookupError(game)
    path = progress.port_file(f"{platform}/{game}")
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps({"format": 1, "reset": round(time.time(), 3)}), "utf-8")
    os.replace(temporary, path)
    progress._hub_write(platform, game, {})
    return state(platform, game)
