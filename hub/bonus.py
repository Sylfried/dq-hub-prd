"""The Bonus: each game's achievements and their points, its journal, its quizzes' best scores, what is unlocked for good. Nothing costs points, and the
achievements alone give some: what was not met playing yet (hub/progress.py seen) is hidden, never closed, shown by hand in the page. The points' name follows the
game and its platform (POINTS_NAMES: DW1N, DQ1F, DQ4M).

Dragon Warrior and Dragon Quest (Famicom: the same port, a game of its own): their achievements are the port's (ports/dw/
achievements.py: what unlocks each and its points; their names in the port's language files), noted by the
port in data/progress.json (Dragon Quest: progress-ja.json); the rest is the hub's (data/progress/<platform>.<game>.json).
The progression reset empties both: the port follows it (a new "reset" mark in its file).
An achievement obtained in an adventure where a cheat was used gives no points ("unearned": shown dashed, its points
still to win).
"""

import functools
import importlib.util
import json
import operator
import os
import re
import time

from translation import sources
from . import progress
from .gallery import japanese_names

PORT = sources.PORTS / "dw"
# The journal (the walkthrough becomes a journal, Dragon Warrior and Dragon Quest first; its content
# checked against the game: the community disassembly's TreasureTbl, MapEntryTbl, searches (DoSearch), fixed fights and old
# men, the hub's maps read from the ROM, and mikesrpgcenter.com's walkthrough): the quest's steps in order, each done by
# what the adventure played last did (its record, the port's ports/dw/progress.py: its facts, flags and maps, and when they
# came), one not done passed once its `until` is (an optional one, or one the game let the player go round); the next
# step: the first neither done nor passed. Hub texts gl.journal.<step> (done) and gl.journal.<step>.do (what to do).
# Conditions: ("owned", key), ("flag", byte, mask), ("map", its number), ("any", conditions...); Dragon Quest IV's: ("switches", n), ("joined", a character), ("chapter", n reached).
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
# Dragon Quest IV (its Bonus, DQ4M): its achievements first (the dq456 port's persistence/achievements.py, noted in its
# data/saves/mobile/dq4/progress.json, their descriptions with the game's names kept there by the port, "texts").
DQ456 = sources.PORTS / "dq456"
# Its journal (the walkthrough made Dragon Warrior's journal): the steps of each chapter, done by the game's own story switches (the port
# notes them, core/progress.py; each one read in the game's scripts: what sets it), a step passed once the next chapter began or its `until` came (an optional one);
# its texts gl.journal.dq4.<step>, the game's names in them ({bXXXXXXX#N}: journal_names).
_on = lambda n: ("switches", n)                             # noqa: E731
_story = lambda *chapters: tuple((step, done, _any(("chapter", chapter + 1), *until)) for chapter, steps in enumerate(chapters, 1) for step, done, *until in steps)      # noqa: E731
DQ4_JOURNAL = _story(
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
    (("fungeon", _on(424)), ("flower", _on(426)), ("rose", _on(427)), ("psaro", _on(431)), ("aamon", _on(448))))
# Dragon Quest V's: its chapters are the hero's three ages (the port's core/progress_v2.py); what comes after the end is in the last one
DQ5_JOURNAL = _story(
    (("harbour", _on(51)), ("home", _on(56)), ("rock", _on(61)), ("roundbeck", _on(64)), ("cat", _on(65)), ("count", _on(76)), ("ghosts", _on(80)), ("sabrecub", _on(83)),
     ("faerie", _on(89)), ("locks", _on(92)), ("queen", _on(96)), ("spring", _on(101)), ("coburg", _on(105)), ("kidnapped", _on(107)), ("ruins", ("chapter", 2))),
    (("escape", _on(131)), ("abbey", _on(133)), ("wagon", _on(137)), ("monty", _on(138), _on(143)), ("sword", _on(143)), ("checkpoint", _on(153)), ("cell", _on(160), _on(164)),
     ("ckey", _on(164)), ("maria", _on(169)), ("mirror", _on(172)), ("dowager", _on(174)), ("lodestar", _on(180)), ("beast", _any(_on(191), _on(472)), _on(212)),
     ("zoom", _on(200), _on(212)), ("harry", _on(203), _on(212)), ("suitors", _on(212)), ("fire", _on(215)), ("bianca", _on(218)), ("water", _on(227)), ("proposal", _on(230)),
     ("veil", _on(231)), ("wedding", _on(300)), ("ship", _on(242)), ("helmunaptra", _on(249)), ("batten", _on(268)), ("gotha", _on(275)), ("insignia", _on(283)),
     ("coronation", _on(335)), ("shoes", ("owned", 192)), ("nightmare", _any(_on(296), ("chapter", 3)))),
    (("albert", _on(353)), ("helm", _on(359), _on(376)), ("lofty", _on(370)), ("carpet", ("owned", 190)), ("staff", _on(373)), ("mine", _on(376)), ("sunken", _on(382)),
     ("glade", _on(396)), ("horn", _on(399)), ("palace", _on(402)), ("past", _on(406)), ("flight", _on(410)), ("hook", ("owned", 199)), ("urn", _on(419), _on(422)),
     ("bjorn", _on(422)), ("talon", _on(438)), ("dragon", _on(440)), ("armour", _on(442), _on(450)), ("ferz", _on(445)), ("korol", _on(450)), ("wife", _on(451)),
     ("portal", _on(481)), ("precaria", _on(18)), ("ladja", _on(488)), ("nimzo", _any(_on(496), _on(550))), ("estark", _on(551))))
# Dragon Quest VI's: its chapters end with Murdaw's defeat, the harp received, the way to the dread realm and Mortamor's defeat; the fifth is what comes after the end
DQ6_JOURNAL = _story(
    (("mayor", _on(54)), ("haggleton", _on(2)), ("rift", _on(68)), ("dog", _on(69)), ("crown", _on(71)), ("festival", _on(75)), ("somnia", _on(3)), ("trial", _on(86)),
     ("tower", _any(("owned", 204), _on(104))), ("soldier", _on(104)), ("horse", _on(107)), ("king", _on(108)), ("woodcutter", _on(114)), ("chasm", _on(255)), ("haven", _on(16)),
     ("poison", _on(122)), ("luca", _on(125)), ("dew", _on(128)), ("visible", _on(129)), ("crossing", _on(19)), ("prince", _on(148)), ("kidnap", _on(155), _on(165)),
     ("desmodia", _on(165)), ("cave", _on(173)), ("mirrorkey", _on(176)), ("mirror", _on(193)), ("zoom", _on(195), _on(199)), ("apnea", _on(199)), ("illusion", _on(209)),
     ("missive", _on(216)), ("ship", _on(219)), ("murdaw", ("chapter", 2))),
    (("queen", _on(301)), ("abbey", _on(5)), ("seeds", _on(322), _on(335)), ("amos", _on(323), _on(335)), ("brutus", _on(335)), ("pass", _on(348)), ("aridea", _on(361)),
     ("jamirus", _on(365)), ("howell", _on(371)), ("howard", _on(379)), ("baptism", _on(386)), ("magickey", _on(389)), ("courage", _on(397)), ("bed", _on(400)),
     ("princess", _on(413)), ("spiegel", _on(414)), ("floodkey", _on(416)), ("unda", _on(429)), ("harp", ("chapter", 3))),
    (("ukey", ("owned", 253), _on(512)), ("gracos", _on(512)), ("burst", _on(520)), ("rug", _any(("owned", 248), _on(529))), ("carpet", _on(529)), ("ceremony", _on(530)),
     ("armour", _on(531)), ("shield", _on(541)), ("self", _on(547)), ("demon", _on(562)), ("helm", _on(570)), ("frozen", _on(578)), ("rusted", _on(586)), ("pendant", _on(587)),
     ("mo", _on(600)), ("welda", _on(604)), ("sword", _on(607)), ("legend", _on(609)), ("dhuran", _on(616)), ("zenith", _on(618)), ("pegasus", _on(622)), ("dread", ("chapter", 4))),
    (("pipe", _on(704)), ("tools", _on(706)), ("hope", _on(711)), ("greed", _on(718)), ("chest", _on(721)), ("giant", _on(724)), ("uniform", _on(726)), ("revolt", _on(734)),
     ("blackmar", _on(738)), ("orb", _on(740)), ("isaac", _on(742)), ("benjamin", _on(743)), ("portal", _on(747)), ("mortamor", _any(_on(750), ("chapter", 5)))),
    (("fungeon", _on(802)), ("nokturnus", _on(825))))
JOURNAL_TEXTS = {f"mobile/dq{n}": f"gl.journal.dq{n}" for n in (4, 5, 6)}
JOURNALS.update({"mobile/dq4": DQ4_JOURNAL, "mobile/dq5": DQ5_JOURNAL, "mobile/dq6": DQ6_JOURNAL})
MODULES = {"nes/dq1": PORT / "achievements.py", "famicom/dq1": PORT / "achievements.py",
           **{f"mobile/dq{n}": DQ456 / "persistence" / f"achievements{'' if n == 4 else f'_dq{n}'}.py" for n in (4, 5, 6)}}
FINISHED = "dragonlord"                                    # (the game finished once: the achievements' contents shown)
FINISHED_OF = {"mobile/dq4": "psaro", "mobile/dq5": "nimzo", "mobile/dq6": "mortamor"}
ULTIMATE_OF = {"mobile/dq4": "aamon", "mobile/dq5": "estark_5", "mobile/dq6": "nokturnus"}     # (the last hidden boss: once beaten, the jukebox whole)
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
                doc = json.loads((DQ456 / "languages" / key.split("/")[1] / f"{code}.json").read_text("utf-8"))   # (each game its own texts)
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
NAMED = re.compile(r"\{([a-z_]+(?:\.\w+)+)\|([^{}]*)\}")     # (a game's thing in a text: {item.06|Erdrick's Sword}, ports/dw/language.py)


def _port(key):
    return progress.port_data(key)


# (An achievement's text with a name of the game, in the hub's language; the port's copy, in the language the game was played in, only where the name
# is not found: the message file of what it speaks of; the engine's number n is there at n - 1, DQ V's characters at n)
CALLED = {"joined": "b1001000", "beaten": "b1002000", "owned": "b1000000", "job": "b1006000"}
SAME_TEXT = {"treasure_c": "treasure", "treasure_b": "treasure", "treasure_a": "treasure", "mortamor": "nimzo"}     # (the dq456 port's DESCRIPTIONS: one text for several)
SAME_NAME = {"medal_prizes": "mini_medals"}      # (its TITLES: one name for several)


def _companion(key, a, name):
    """(The start of its texts' keys, the key of its name in the game's messages: none, the hero's) of a companion's own achievement (the dq456 port's `each`), else None."""
    who = achievements("mobile/dq4").companion(name) if key in DQ456_GAMES else None
    if who is None:
        return None
    what, n = who
    monster = next(m for i, _, m, _ in a.COMPANIONS if i == n)
    return (f"achievements.{'spells' if what == 'knows' else what}_hero", None) if n in a.HEROES else (f"achievements.{what}_of", f"b1002000#{monster - 1}" if monster else f"b1001000#{n - (key != 'mobile/dq5')}")


def _called(key, kind):
    """(Of what an achievement asks for: its kind in CALLED, the keys of its names in the game's messages), None without a name."""
    how, what = ("job", int(kind[1][4:])) if kind[0] == "event" and str(kind[1]).startswith("job.") else kind[:2]
    of = how.split("_")[0]
    if key not in DQ456_GAMES or of not in CALLED:
        return None
    what = what if isinstance(what, tuple) else (what,)
    first = (key, of) != ("mobile/dq5", "joined")
    return of, [f"{CALLED[of]}#{n - first}" for n in (what if how.endswith("_all") else what[:1])]


def state(platform, game, lang="en-us"):
    """{achievements: [{id, points, name, desc, done (when) or None, progress [done, total] or None, section}], earned, total (their points),
    finished, opened: [the parts the game itself opened whole], official: {a part unlocked for good by its button: when}, quiz_scores, points_name,
    journal, journal_texts, names: the game's, for the journal's texts} or None for a game without achievements."""
    key = f"{platform}/{game}"
    if key not in MODULES:
        return None
    a = achievements(key)
    data = _port(key)
    unlocked = data.get("achievements") if isinstance(data.get("achievements"), dict) else {}
    unearned = data.get("unearned") if isinstance(data.get("unearned"), dict) else {}
    facts = data.get("facts") if isinstance(data.get("facts"), dict) else {}
    hub = progress._hub(platform, game)
    official = _part(hub, "official")
    names = _names(lang, key)
    texts = data.get("texts") if isinstance(data.get("texts"), dict) else {}
    texts = next((t for t in (texts.get(lang), texts.get("en-us"), *texts.values()) if isinstance(t, dict)), {})   # (the port's, with the game's names)
    refs = japanese_names() if key == "famicom/dq1" else {}
    named = lambda text: NAMED.sub(lambda m: refs.get(m[1]) or m[2], text)     # noqa: E731  (the game's things: its names)

    called = {n: c for n, _, kind in a.LIST for c in [_called(key, kind)] if c}
    each = {n: c for n, _, _ in a.LIST for c in [_companion(key, a, n)] if c}
    words = _game_names(key, lang, {k for _, keys in called.values() for k in keys} | {k for _, k in each.values() if k})

    def of_companion(n, kind, more=""):
        start, ref = each[n]
        text, who = names.get(start + more) or "", words.get(ref) or ""
        return text.replace("%s", who[:1].upper() + who[1:]).replace("%d", str(kind[-1]))

    def desc(n, kind):
        if n in each:
            return of_companion(n, kind, ".desc")
        own = names.get(f"achievements.{n}.desc") or names.get(f"achievements.{SAME_TEXT.get(n)}.desc")          # (its own words first: the port's copy may be older)
        said = ", ".join(dict.fromkeys(words[k] for k in called[n][1] if words.get(k))) if not own and n in called else ""
        if said and f"achievements.desc_{called[n][0]}" in names:
            own = names[f"achievements.desc_{called[n][0]}"] % said
        if not own and kind[0] in ("chapter", "level") and f"achievements.desc_{kind[0]}" in names:
            own = names[f"achievements.desc_{kind[0]}"] % (kind[1] - (kind[0] == "chapter"))
        text = named(own or texts.get(n) or "")
        counted = a.progress_of(kind, {}) if "%d" in text else None          # (the dq456 port's: its total in the text)
        return text % counted[1] if counted else text
    section = None
    sections = {n: (section := a.SECTIONS.get(n, section)) for n, _, _ in a.LIST}       # (the one each is in: the ports' SECTIONS)
    items = [{"id": n, "section": sections[n], "points": p, "name": of_companion(n, kind) if n in each else named(names.get(f"achievements.{SAME_NAME.get(n, n)}", n)), "desc": desc(n, kind),
              "done": unlocked.get(n) or official.get("achievements"), "unearned": None if n in unlocked or "achievements" in official else unearned.get(n), "progress": a.progress_of(kind, facts)}
             for n, p, kind in a.LIST]
    beaten = lambda n: n in unlocked or n in unearned      # noqa: E731
    finished = beaten(FINISHED_OF.get(key, FINISHED))
    from . import medals
    return {"achievements": items, "medals": medals.url(key), "earned": _earned(a, unlocked, official), "total": a.TOTAL, "finished": finished,
            "opened": [*(("achievements", "maps") if finished else ()), *(("jukebox",) if beaten(ULTIMATE_OF.get(key, FINISHED)) else ())],
            "official": official, "quiz_scores": _quiz_scores(hub), "points_name": POINTS_NAMES.get(key), "journal": journal(platform, game), "furthest": furthest(platform, game),
            "journal_texts": JOURNAL_TEXTS.get(key, "gl.journal"), "names": journal_names(key, lang) if key in JOURNAL_TEXTS else refs}


def _earned(a, unlocked, official):
    """The points of a game's achievements unlocked by playing; all of them once unlocked for good."""
    return a.TOTAL if "achievements" in official else sum(a.POINTS.get(n, 0) for n in unlocked)


def sp():
    """The SP (success points): the points of the achievements unlocked, every game's together. -> {earned, total, games: [{key, earned, total, done, count: its achievements unlocked, all of them}]}"""
    games = []
    for key in (k for k in MODULES if k != progress.JAPANESE):      # (one game on two machines: once)
        a, data, official = achievements(key), _port(key), _part(progress._hub(*key.split("/")), "official")
        unlocked = [n for n in (data.get("achievements") if isinstance(data.get("achievements"), dict) else {}) if n in a.POINTS]
        games.append({"key": key, "earned": _earned(a, unlocked, official), "total": a.TOTAL, "done": len(a.LIST) if "achievements" in official else len(unlocked), "count": len(a.LIST)})
    return {"earned": sum(g["earned"] for g in games), "total": sum(g["total"] for g in games), "games": games}


def _game_names(key, lang, refs):
    from . import sound_contexts
    return sound_contexts.game_names(key, lang, refs) if refs else {}


def journal_names(key, lang):
    """{bXXXXXXX#N: the game's name in `lang`} of the names a game's journal uses (its hub texts in that language and in English), a map's (b1007000, b1008000) its place's: cut at its colon."""
    import re
    from translation.pack import Pack, fields, pack_path
    refs = set()
    for code in dict.fromkeys((lang, "en-us")):
        path = pack_path("hub/ui", code)
        texts = Pack.load(path).texts if path.exists() else {}
        for k, v in texts.items():
            if k.startswith(JOURNAL_TEXTS[key] + "."):
                refs.update(re.findall(r"\{(b\d{7}#\d+)\}", fields(v).get("text") or ""))
    names = _game_names(key, lang, refs)
    return {k: re.split(r"\s*[:：]", v)[0] if k.startswith(("b1007", "b1008")) else v for k, v in names.items()}


def _adventure_log(platform, game, adventure):
    """What the adventure log that holds an adventure says (hub/maps4.py log; DQ IV, V, VI), or {}: what it did where the port noted nothing (before it did, on the phone)."""
    key = f"{platform}/{game}"
    if key not in JOURNAL_TEXTS:
        return {}
    from . import maps4
    file = next((f for mode, n, f in progress._dq456_logs(game) if progress._dq456_id(mode, n) == adventure), None)
    return file and maps4.log(key, str(file), file.stat().st_mtime) or {}


def journal(platform, game, adventure=None):
    """{adventure: its id (`adventure`, else the one of the newest save, as the game's page shows, else the one played last) or None, steps: [{id, done, at (when, or None: before the
    port kept it), passed, ch: its chapter (0: a game without any)}], next: the next step's id or None (the quest accomplished)} of a game with
    a journal (JOURNALS), else None. Unlocked for good: every step done. After a reset (progress.since), what the adventure did since alone, and the steps before the last of these but those it is known to have left
    undone (what it had done before: its record's `held`)."""
    key = f"{platform}/{game}"
    steps = JOURNALS.get(key)
    if not steps:
        return None
    adventure = adventure or ((progress.saves(platform, game) or {}).get("latest") or [None])[0]
    ident, record = (adventure, progress.record(platform, game, adventure)) if adventure else progress.last_adventure(platform, game)
    facts = record.get("facts") if isinstance(record.get("facts"), dict) else {}
    explored = record.get("explored") if isinstance(record.get("explored"), dict) else {}
    times = record.get("times") if isinstance(record.get("times"), dict) else {}
    again = progress.since(key) is not None
    log = {} if again else _adventure_log(platform, game, ident)
    number = lambda x, k: x[k] if isinstance(x.get(k), int) else 0      # noqa: E731
    whole = lambda *all_: {**{k: {n for x in all_ for n in x.get(k) or ()} for k in ("owned", "joined", "switches", "map")}, "chapter": range(max(number(x, "chapter") for x in all_) + 1),      # noqa: E731
                           "flags": {k: functools.reduce(operator.or_, (number(x.get("flags") or {}, k) for x in all_)) for k in ("mods", "player", "story")}}
    now = whole(facts, log, {"map": explored.get("maps")})
    held = record.get("held") if isinstance(record.get("held"), dict) else {}
    before = whole(facts, held) if again and any(any(v.values()) if isinstance(v, dict) else v for v in held.values()) else None      # (none: begun since)

    def met(c, held=now):
        if c[0] == "any":
            return any(met(x, held) for x in c[1:])
        return bool(held["flags"].get(c[1], 0) & c[2]) if c[0] == "flag" else c[1] in held[c[0]]

    def unsure(c):                                           # (what an adventure had before it does not always say: an item used since, a place)
        return any(map(unsure, c[1:])) if c[0] == "any" else c[0] in ("owned", "joined", "map")

    def when(c):                                             # (the first of its conditions met, by the adventure's times)
        if c[0] == "any":
            return min((t for t in map(when, c[1:]) if t is not None), default=None)
        t = met(c) and times.get(f"flags.{c[1]}.{c[2]}" if c[0] == "flag" else f"{'maps' if c[0] == 'map' else c[0]}.{c[1]}")
        return t if isinstance(t, (int, float)) and not isinstance(t, bool) else None
    out, upcoming, given = [], None, "journal" in _part(progress._hub(platform, game), "official")          # (given: unlocked for good)
    last = max((i for i, (_, done, _) in enumerate(steps) if met(done)), default=-1) if before else -1
    for i, (name, done, until) in enumerate(steps):
        d = met(done) or given or i < last and (met(done, before) or unsure(done))
        passed = not d and until is not None and (met(until) or i < last)
        out.append({"id": name, "done": d, "at": when(done) if d else None, "passed": passed, "ch": until[1][1] - 1 if key in JOURNAL_TEXTS else 0})      # (its chapter: the one before the one that passes it, _story)
        if upcoming is None and not d and not passed:
            upcoming = name
    return {"adventure": ident, "steps": out, "next": upcoming}


def furthest(platform, game, alone=False):
    """How far the adventure that went the furthest is in the journal: [its steps done, all of them], or None without a journal."""
    key = f"{platform}/{game}"
    if key not in JOURNALS:
        return None
    if key in progress.TWIN and not alone:
        return max(filter(None, (furthest(*k.split("/"), True) for k in (key, progress.TWIN[key]))), default=None)
    ids = progress.adventures(platform, game)
    return max(([sum(s["done"] for s in j["steps"]), len(j["steps"])] for j in (journal(platform, game, i) for i in (None, *ids)) if j), default=None)


def _part(hub, kind):
    r = hub.get(kind)
    return {k: v for k, v in r.items() if isinstance(v, int)} if isinstance(r, dict) else {}


# The quizzes: a set of 5, 10, 15... questions (at most as many as what was discovered; hub/web/quiz.js), its score: each right answer 5, more with more
# answers to choose from (2: x0.75, 3: as they are, 6: x1.25, 9: x1.5), and all of them right x1.5. Timed (5 to 30 seconds a question): always more, the more the
# shorter (30 s: x1.25, 5 s: x2.5). Each quiz's best scores are kept.
QUIZ_MODULES = ("mix", "silhouette", "zoom", "pixels", "duel", "sound", "cast", "place", "monsters", "items", "allies", "truth")
QUIZ_STEP, QUIZ_MOST, QUIZ_GAIN, QUIZ_PERFECT = 5, 100, 5, 150
QUIZ_CHOICES = {2: 75, 3: 100, 6: 125, 9: 150}
QUIZ_LEVELS = {1: 100, 2: 150, 3: 200}
QUIZ_TIMER = range(5, 31)


def quiz_timed(timer):
    """The factor (%) of a timed quiz: none, or 5 to 30 seconds a question."""
    return 100 if timer is None else 125 + 5 * (QUIZ_TIMER[-1] - timer)


def quiz_score(questions, good, choices=3, timer=None, level=1):
    points = QUIZ_GAIN * good * QUIZ_CHOICES[choices] * quiz_timed(timer) * QUIZ_LEVELS[level] // 10000
    return (points * QUIZ_PERFECT // 100 if good == questions else points) // 100


QUIZ_KEPT = 10                               # (each quiz's best scores)


def _quiz_scores(hub):
    """{module: [[score, when, right answers, questions, choices, timer, level (none: made before there were any)]...]}: each quiz's best scores, the best first."""
    kept = hub.get("quiz_scores") if isinstance(hub.get("quiz_scores"), dict) else {}
    return {m: [x for x in kept[m] if isinstance(x, list) and len(x) in (6, 7)][:QUIZ_KEPT] for m in QUIZ_MODULES if isinstance(kept.get(m), list)}


def quiz_end(platform, game, questions, good, choices=3, timer=None, module=QUIZ_MODULES[0], level=1):
    """A quiz's set answered: `good` right answers of `questions`, `choices` answers offered each, `timer` seconds a question
    or none, `module` which quiz, `level` how hard. -> state(), "gained": its score."""
    if f"{platform}/{game}" not in MODULES or type(questions) is not int or questions not in range(QUIZ_STEP, QUIZ_MOST + 1, QUIZ_STEP) or choices not in QUIZ_CHOICES \
            or type(good) is not int or not 0 <= good <= questions or not (timer is None or (type(timer) is int and timer in QUIZ_TIMER)) or module not in QUIZ_MODULES or type(level) is not int or level not in QUIZ_LEVELS:
        raise LookupError(good)
    data = progress._hub(platform, game)
    best, mine = _quiz_scores(data), [quiz_score(questions, good, choices, timer, level), round(time.time(), 3), good, questions, choices, timer, level]
    best[module] = sorted([*best.get(module, []), mine], key=lambda x: (-x[0], x[1]))[:QUIZ_KEPT]
    data["quiz_scores"] = best
    progress._hub_write(platform, game, data)
    return {**state(platform, game), "gained": mine[0]}


UNLOCKS = ("achievements", "journal", "maps", "jukebox", "allies", "skills", "items", "shops", "monsters")     # (the parts a button unlocks for good, the groups with the monsters)


def unlock(platform, game, tab=None):
    """A part of a game (none: all of them) unlocked for good by its button, as if the game had given it (the points, the journal's steps, the highest levels
    too): noted in the hub's own file (the port's keeps what was played alone), until the reset. -> state()."""
    if f"{platform}/{game}" not in MODULES or tab not in (None, *UNLOCKS):
        raise LookupError(tab or game)
    data = progress._hub(platform, game)
    data["official"] = {**dict.fromkeys(UNLOCKS if tab is None else (tab,), round(time.time())), **_part(data, "official")}
    progress._hub_write(platform, game, data)
    return state(platform, game)


def reset(platform, game):
    """The progression of a game back to nothing: what the port noted (seen, achievements, what each adventure did; it follows the new mark) and what
    the hub keeps (viewed, the quizzes' scores, what was unlocked for good). What the saves hold then counts no more: only what is discovered from now on (strict)."""
    if f"{platform}/{game}" not in MODULES:
        raise LookupError(game)
    key = f"{platform}/{game}"
    for path in (progress.port_file(k) for k in (key, progress.TWIN.get(key)) if k):      # (both machines')
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_suffix(".tmp")
        temporary.write_text(json.dumps({"format": 1, "reset": round(time.time(), 3), "strict": True}), "utf-8")
        os.replace(temporary, path)
    progress._hub_write(platform, game, {})
    return state(platform, game)
