"""The achievements of Dragon Quest IV (every game gets what Dragon Warrior has, the same way): global, whatever the
adventure; once unlocked, for good. The RetroAchievements set's moments (the DS game's), his list (every item, every monster and its loot, every
destination of Zoom, the mini medal king's last reward, every character at level 99, everything found), the Dragon Warrior port's equivalents (the
level, the first victory, an excellent move, the difficulty, the challenges, the randomizer modes, its own: no wipe-out, a low level, a swift end)
and their points (the hub's DQ4M, hub/bonus.py). Their names and descriptions are in the language files
(`achievements.<id>`, `achievements.<id>.desc`); here, what unlocks each one and its points.

Kept with what the player has seen (core/progress.py, <saves>/progress.json): `facts` only ever grow, `achievements` {id: time}. Read by the hub
too: this module imports nothing of the port.

Kinds (the facts: core/progress.py):
- ("joined", n): character n in the party once; ("joined_all", (n, ...), chapter): all of them in the party during that chapter (None: any);
- ("chapter", n): chapter n reached (chapter n - 1 completed);
- ("beaten", m) / ("beaten_any", (m, ...)) / ("beaten_all", (m, ...)): a battle won with that monster in it (a boss), any or all of them;
- ("owned", i) / ("owned_any", (i, ...)) / ("owned_all", (i, ...)): an item owned once (in a member's items or the bag);
- ("message", (mid, ...)): one of these messages shown (its numbers in the game's files: the same scene in several maps); ("messages", (...)): all;
- ("level", n): the hero's level reached; ("level_of", n): character n at level 99 (then DQ V's and VI's: the numbers it may have, the last level it reaches); ("gold", n): gold held at once;
- ("event", name): something done once (core/progress.py: victory, excellent, by_a_thread, zoom_all, bare_psaro, foo_chow_two, jackpot, long_shot,
  double_limit, town.<stage>, migrant_town, cursed, uncursed); ("events", prefix, total): that many events of that prefix ("spell.<n>", "knows.<member>.<n>"; DQ V's "tnt.<board>", "kind.<monster>");
- DQ V's: ("joined_any", (n, ...)) one of these characters;
- ("count", what, total): an incremental one (the treasures found, the bestiary's pages, the monsters defeated, their loot, the items owned, the
  medals given to the mini medal king, the characters at level 99);
- ("end", condition): Psaro the Manslayer defeated in an adventure that kept `condition` from its start (game_rules.py).
"""

POINTS_NAME = "DQ4M"                                          # (the hub's: hub/bonus.py POINTS_NAMES)
FINAL = (174, 205, 206, 207, 208, 209, 210)                  # Psaro the Manslayer's forms: the game's end (its credits)
AAMON = (304, 305, 306, 307, 308, 309)                        # the last chapter's last fight
FOO_CHOW = (300, 301, 302, 303)                               # Foo Yung and Chow Mein (the bestiary's, and the second fight's)
BOSSES_OUTSIDE = (175, 176, 177, 178, 194, 205, 304)          # the bosses the bestiary leaves out (the tourney's four, Kirk Buzzer, Psaro, Aamon)
BOSSES = frozenset(BOSSES_OUTSIDE + FINAL + AAMON + FOO_CHOW + (35, 143, 144, 146, 147, 171, 179, 180, 181, 188, 190, 191, 192, 193))       # every boss, each of its forms: its battles are never forgotten (core/history.py)
PAGES, LOOT_PAGES = 210, 202                                  # the bestiary's pages, those whose monster has an item to drop
TREASURES = 413                                               # the containers (chests, jars, barrels, drawers, wardrobes, the floor's sparkles)
NOWHERE = frozenset(range(163, 174))                          # (the items the game gives nowhere: the DS game's players exchanged them)
NOT_ITEMS = frozenset({0, 34, 158, 159, 160, 161, 162}) | NOWHERE       # (no item; the Zenithian sword's second form, the duplicate strongbox, unused entries)
ITEMS = tuple(i for i in range(1, 174) if i not in NOT_ITEMS)  # every item that can be owned
HEROES = (1, 2)                                               # the hero, either form
PERMANENT = (3, 4, 5, 6, 7, 8, 9, 25)                         # with the hero: the characters who stay (level 99 for every one of them)
ZENITH_SWORD = (33, 34)
SPELLS = 59                                                   # the spells its characters learn
KNOWN = {1: 21, 5: 13, 6: 17, 7: 4, 8: 13, 9: 15, 25: 22}     # what each member learns (spells and abilities; the hero's under 1; two learn nothing)
LOW_LEVEL = 30                                                # "low_level": Psaro defeated with the hero at this level or below
SWIFT = 20 * 3600                                             # "swift": within this much play (the game's own play time, seconds)

# id, points, kind (in the order of the list shown)
LIST = (
    # --- chapter 1: the story in its order (the RetroAchievements set's moments, and the steps they leave out) ---
    ("prologue", 5, ("joined", 3)),
    ("angus", 5, ("message", (760,))),
    ("healie", 5, ("joined", 12)),
    ("talaria", 5, ("owned", 133)),
    ("psaros_pawn", 15, ("beaten", 179)),
    ("chapter_1", 15, ("chapter", 2)),
    # --- chapter 2 ---
    ("castle_escape", 5, ("message", (2505, 2507))),
    ("master_kung", 10, ("beaten", 35)),
    ("armlet", 10, ("message", (8015, 8032))),
    ("nectar", 5, ("owned", 135)),
    ("tsar_voice", 10, ("message", (12508, 12522))),
    ("tourney", 15, ("message", (17085,))),
    ("chapter_2", 15, ("chapter", 3)),
    # --- chapter 3 ---
    ("old_man_finn", 5, ("message", (25040, 26032, 29020, 30020, 39017))),
    ("strongbox", 10, ("owned", 137)),
    ("finn_junior", 5, ("message", (28103,))),
    ("fox", 10, ("message", (29534, 29536))),
    ("war", 10, ("message", (32507, 32509))),
    ("statue", 10, ("message", (31064, 37584, 40064))),
    ("mercenaries", 10, ("joined_all", (16, 17), None)),
    ("own_shop", 10, ("message", (37011,))),
    ("takings", 5, ("message", (38004,))),
    ("royal_order", 10, ("message", (38539,))),
    ("tunnel", 10, ("message", (39510,))),
    ("chapter_3", 15, ("chapter", 4)),
    # --- chapter 4 ---
    ("oojam", 10, ("joined", 19)),
    ("silence", 5, ("owned", 142)),
    ("powder_keg", 5, ("owned", 143)),
    ("secret_door", 5, ("message", (53013,))),
    ("balzack", 15, ("beaten", 180)),
    ("boarding_pass", 5, ("owned", 144)),
    ("oojam_farewell", 5, ("message", (54003,))),
    ("chapter_4", 15, ("chapter", 5)),
    # --- chapter 5 ---
    ("village", 5, ("message", (65543,))),
    ("token_gesture", 5, ("message", (67006,))),
    ("sisters_join", 5, ("joined_all", (8, 9), 5)),
    ("wagon", 10, ("message", (75013,))),
    ("holy_embers", 10, ("message", (77543,))),
    ("torneko_joins", 5, ("joined_all", (7,), 5)),
    ("feverfew", 5, ("owned", 149)),
    ("three_lights", 10, ("joined_all", (4, 5, 6), 5)),
    ("magic_key", 5, ("owned", 124)),
    ("marquis", 15, ("beaten", 190)),
    ("ragnar_joins", 5, ("joined_all", (3,), 5)),
    ("baalzack", 20, ("beaten", 181)),
    ("magma_staff", 10, ("owned", 30)),
    ("zenith_helm", 10, ("owned", 89)),
    ("thief", 10, ("beaten", 194)),
    ("zenith_shield", 10, ("owned", 80)),
    ("fire_claw", 5, ("owned", 26)),
    ("zenith_armour", 10, ("owned", 62)),
    ("liquid_metal_sword", 10, ("owned", 15)),
    ("roseguardin", 15, ("beaten", 193)),
    ("mod_rod", 5, ("owned", 152)),
    ("colossus", 5, ("message", (112510,))),
    ("demon_council", 5, ("message", (113517, 113518, 113519, 113520, 113521))),
    ("estark", 25, ("beaten", 188)),
    ("balloon", 10, ("message", (120004,))),
    ("orifiela", 5, ("message", (121055,))),
    ("zenith_sword", 15, ("owned_any", ZENITH_SWORD)),
    ("barons_bugle", 10, ("owned", 155)),
    ("zenithia", 10, ("message", (124126, 124147))),
    ("sparkie", 5, ("joined", 23)),
    ("nadiria_guardians", 20, ("beaten_all", (143, 144, 146, 147))),
    ("sages_stone", 10, ("owned", 153)),
    ("psaro", 60, ("beaten_any", FINAL)),
    # --- the last chapter ---
    ("foo_chow", 15, ("beaten_any", FOO_CHOW)),
    ("rose", 10, ("message", (150003, 150025))),
    ("psaro_joins", 15, ("joined", 25)),
    ("waaargh", 5, ("message", (155551,))),
    ("aamon", 40, ("beaten_any", AAMON)),
    ("eggquality", 15, ("event", "foo_chow_two")),
    ("pandemonium", 15, ("owned_all", (42, 72, 82, 94))),
    # --- Pioneer Town: each of its stages, its last settler ---
    ("town_1", 5, ("event", "town.1")),
    ("town_2", 10, ("event", "town.2")),
    ("town_3", 10, ("event", "town.3")),
    ("town_4", 15, ("event", "town.4")),
    ("migrant_town", 30, ("event", "migrant_town")),
    ("old_psaro", 20, ("message", (148105, 148106, 148107))),
    # --- the casino ---
    ("jackpot", 15, ("event", "jackpot")),
    ("long_shot", 15, ("event", "long_shot")),
    ("double_or_nothing", 20, ("event", "double_limit")),
    ("liquid_metal_helm", 10, ("owned", 93)),
    # --- the battles (the Dragon Warrior port's) ---
    ("first_victory", 5, ("event", "victory")),
    ("excellent", 10, ("event", "excellent")),
    ("by_a_thread", 30, ("event", "by_a_thread")),
    ("metal_slime", 10, ("beaten", 68)),
    ("metal_king", 15, ("beaten", 140)),
    ("cursed", 5, ("event", "cursed")),
    ("uncursed", 10, ("event", "uncursed")),
    # --- the levels, the spells of each ---
    ("level_20", 10, ("level", 20)),
    ("level_40", 25, ("level", 40)),
    ("level_99", 40, ("level", 99)),
    ("max_ragnar", 20, ("level_of", 3)),
    ("max_alena", 20, ("level_of", 4)),
    ("max_kiryl", 20, ("level_of", 5)),
    ("max_borya", 20, ("level_of", 6)),
    ("max_torneko", 20, ("level_of", 7)),
    ("max_meena", 20, ("level_of", 8)),
    ("max_maya", 20, ("level_of", 9)),
    ("max_psaro", 20, ("level_of", 25)),
    ("level_99_all", 60, ("count", "level99", 1 + len(PERMANENT))),
    ("spells_hero", 15, ("events", "knows.1.", KNOWN[1])),
    ("spells_kiryl", 15, ("events", "knows.5.", KNOWN[5])),
    ("spells_borya", 15, ("events", "knows.6.", KNOWN[6])),
    ("spells_torneko", 5, ("events", "knows.7.", KNOWN[7])),
    ("spells_meena", 15, ("events", "knows.8.", KNOWN[8])),
    ("spells_maya", 15, ("events", "knows.9.", KNOWN[9])),
    ("spells_psaro", 15, ("events", "knows.25.", KNOWN[25])),
    ("all_spells", 30, ("events", "spell.", SPELLS)),
    # --- everything (the RetroAchievements set's, and more) ---
    ("treasure_c", 5, ("count", "treasures", 100)),
    ("treasure_b", 10, ("count", "treasures", 200)),
    ("treasure_a", 15, ("count", "treasures", 300)),
    ("treasure_s", 40, ("count", "treasures", TREASURES)),
    ("mini_medals", 20, ("count", "medals", 60)),
    ("collector", 60, ("count", "owned", len(ITEMS))),
    ("rich", 15, ("gold", 100000)),
    ("rowand", 10, ("messages", (804096, 804103, 804114, 804122, 804137))),
    ("zoom_all", 20, ("event", "zoom_all")),
    ("big_book", 60, ("count", "bestiary", PAGES)),
    ("all_defeated", 80, ("count", "beaten_all", PAGES + len(BOSSES_OUTSIDE))),
    ("all_loot", 40, ("count", "loot", LOOT_PAGES)),
    # --- feats: the end reached another way ---
    ("bare_minimalist", 30, ("event", "bare_psaro")),
    ("no_zenith_sword", 30, ("end", "no_zenith_sword")),      # (Psaro defeated with no one holding the Zenithian sword)
    ("no_death", 30, ("end", "no_death")),
    ("low_level", 40, ("end", "low_level")),
    ("swift", 30, ("end", "swift")),
    # --- the difficulty: locked from the start of the adventure, at its hardest at the end ---
    ("hard_exp", 20, ("end", "hard_exp")),
    ("hard_gold", 15, ("end", "hard_gold")),
    ("hard_casino", 10, ("end", "hard_casino")),
    ("hard_party", 25, ("end", "hard_party")),
    ("hard_enemies", 25, ("end", "hard_enemies")),
    ("hard_encounters", 15, ("end", "hard_encounters")),
    ("dragon_god", 50, ("end", "dragon_god")),
    # --- the challenges, kept from the start to the end ---
    ("ch_no_purchases", 30, ("end", "no_purchases")),
    ("ch_no_weapons", 30, ("end", "no_weapons")),
    ("ch_no_armor", 25, ("end", "no_armor")),
    ("ch_no_items", 20, ("end", "no_items")),
    ("ch_no_magic", 25, ("end", "no_magic")),
    ("ch_no_church", 20, ("end", "no_church")),
    ("ch_no_bank", 10, ("end", "no_bank")),
    ("ch_leader_down", 30, ("end", "leader_down")),
    ("ch_permadeath", 40, ("end", "permadeath")),
    ("ch_speedrun", 10, ("end", "speedrun")),
    # --- the randomizer: each mode to the end ---
    ("rd_items", 20, ("end", "rd_items")),
    ("rd_loot", 15, ("end", "rd_loot")),
    ("rd_shops", 15, ("end", "rd_shops")),
    ("rd_spells", 15, ("end", "rd_spells")),
    ("rd_encounters", 20, ("end", "rd_encounters")),
    ("rd_boss_encounters", 25, ("end", "rd_boss_encounters")),
    ("rd_bosses", 15, ("end", "rd_bosses")),
    ("rd_two_bosses", 30, ("end", "rd_two_bosses")),
    ("rd_musics", 5, ("end", "rd_musics")),
)
# the sections of the list shown: the achievement each one begins with
SECTIONS = {"prologue": "chapter_1", "castle_escape": "chapter_2", "old_man_finn": "chapter_3", "oojam": "chapter_4", "village": "chapter_5",
            "foo_chow": "chapter_6", "town_1": "town", "jackpot": "casino", "first_victory": "battles", "level_20": "levels", "treasure_c": "collection",
            "bare_minimalist": "feats", "hard_exp": "difficulty", "ch_no_purchases": "challenges", "rd_items": "randomizer"}
POINTS = {a: p for a, p, _ in LIST}
TOTAL = sum(POINTS.values())
WATCHED = frozenset(m for _a, _p, k in LIST if k[0] in ("message", "messages") for m in k[1])     # (the messages the port notes)


def of(game):
    """The achievements module of a game (this one: DQ IV's), None for another."""
    import sys
    if game == "dq4":
        return sys.modules[__name__]
    if game == "dq5":
        from ports.dq456.persistence import achievements_dq5
        return achievements_dq5
    if game == "dq6":
        from ports.dq456.persistence import achievements_dq6
        return achievements_dq6
    return None


def companion(name):
    """(What a companion's own achievement asks, "max", "knows" or "jobs"; its number) by its identifier (DQ V's and VI's `each`), else None."""
    what, _, n = name.partition("_")
    return (what, int(n)) if what in ("max", "knows", "jobs") and n.isdigit() else None


def _level_of(kind, facts):
    levels, top = facts.get("levels", {}), kind[2] if len(kind) > 2 else 99
    return min(max(levels.get(str(n), 0) for n in (kind[1] if isinstance(kind[1], tuple) else kind[1:2])), top), top


def progress_of(kind, facts):
    """(done, total) of an incremental achievement, else None."""
    if kind[0] == "events" and kind[2] > 1:
        return min(sum(1 for e in facts.get("events", ()) if str(e).startswith(kind[1])), kind[2]), kind[2]
    if kind[0] == "count":
        return min(facts.get("counts", {}).get(kind[1], 0), kind[2]), kind[2]
    if kind[0] in ("level", "level_of"):
        return (min(facts.get("level", 0), kind[1]), kind[1]) if kind[0] == "level" else _level_of(kind, facts)
    if kind[0] == "messages":
        seen = facts.get("events", ())
        return sum(1 for m in kind[1] if f"msg.{m}" in seen), len(kind[1])
    return None


def reached(kind, facts):
    """Whether `facts` (the dict kept in progress.json) unlock an achievement of this kind ("end": never from facts)."""
    what, events = kind[0], facts.get("events", ())
    beaten, owned, joined = facts.get("beaten", ()), facts.get("owned", ()), facts.get("joined", ())
    if what == "joined":
        return kind[1] in joined
    if what == "joined_all":
        return all((n if kind[2] is None else f"{n}@{kind[2]}") in joined for n in kind[1])
    if what == "chapter":
        return facts.get("chapter", 0) >= kind[1]
    if what == "beaten":
        return kind[1] in beaten
    if what == "joined_any":
        return any(n in joined for n in kind[1])
    if what in ("beaten_any", "owned_any"):
        return any(x in (beaten if what == "beaten_any" else owned) for x in kind[1])
    if what in ("beaten_all", "owned_all"):
        return all(x in (beaten if what == "beaten_all" else owned) for x in kind[1])
    if what == "owned":
        return kind[1] in owned
    if what == "message":
        return any(f"msg.{m}" in events for m in kind[1])
    if what == "messages":
        return all(f"msg.{m}" in events for m in kind[1])
    if what == "level":
        return facts.get("level", 0) >= kind[1]
    if what == "level_of":
        level, top = _level_of(kind, facts)
        return level >= top
    if what == "gold":
        return facts.get("gold", 0) >= kind[1]
    if what == "event":
        return kind[1] in events
    if what == "events":
        return sum(1 for e in events if str(e).startswith(kind[1])) >= kind[2]
    if what == "count":
        done, total = progress_of(kind, facts)
        return done >= total
    return False


DIFFICULTY_HARD = {"hard_exp": ("exp_rate", 0.5), "hard_gold": ("gold_rate", 0.5), "hard_casino": ("casino_rate", 0.5), "hard_party": ("party_damage_rate", 1.5),
                   "hard_enemies": ("enemy_damage_rate", 0.5), "hard_encounters": ("encounter_rate", 1.5)}
DRAGON_GOD = 4
RANDOMIZER_MODES = {"rd_items": "items", "rd_loot": "loot", "rd_shops": "shops", "rd_spells": ("spell_levels", "spell_order"), "rd_encounters": "encounters",
                    "rd_boss_encounters": "boss_encounters", "rd_bosses": "bosses", "rd_two_bosses": "two_bosses", "rd_musics": "musics"}


def _mode_on(randomizer, mode):
    """A randomizer mode on in its settings (`mode`: a setting, or several: one of them)."""
    return any((randomizer or {}).get(m) for m in ((mode,) if isinstance(mode, str) else mode))


def ends(locked_difficulty, challenges, randomizer, deaths, played, hero_level, zenith_sword):
    """The "end" conditions an adventure meets when Psaro is defeated: its difficulty kept locked (None otherwise), its challenges
    {name: "on" / "abandoned"} (its speedrun too), its randomizer's settings {mode: value} ({}: none), its wipe-outs, its play time (seconds; None: unknown), the
    hero's level, whether someone holds the Zenithian sword."""
    met = set()
    d = locked_difficulty
    if d:
        if d.get("difficulty") == DRAGON_GOD:
            met.add("dragon_god")
        met |= {name for name, (key, value) in DIFFICULTY_HARD.items() if d.get(key) == value}
    met |= {name for name, state in (challenges or {}).items() if state == "on"}
    met |= {name for name, mode in RANDOMIZER_MODES.items() if _mode_on(randomizer, mode)}
    if not deaths:
        met.add("no_death")
    if hero_level and hero_level <= LOW_LEVEL:
        met.add("low_level")
    if played is not None and played <= SWIFT:
        met.add("swift")
    if not zenith_sword:
        met.add("no_zenith_sword")
    return met


def in_reach(name, kind, challenges, randomizer, locked):
    """Whether an achievement can still be reached in the adventure played (those of a challenge not taken, a randomizer mode
    off, a difficulty not locked: shown grayed, left out of its percentage)."""
    if kind[0] != "end":
        return True
    cond = kind[1]
    if cond in RANDOMIZER_MODES:
        return _mode_on(randomizer, RANDOMIZER_MODES[cond])
    if cond in DIFFICULTY_HARD or cond == "dragon_god":
        return bool(locked)
    if cond in ("no_death", "low_level", "swift", "no_zenith_sword"):
        return True
    return (challenges or {}).get(cond) == "on"
