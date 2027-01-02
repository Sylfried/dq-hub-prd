"""The achievements of Dragon Quest VI (achievements.py: DQ IV's, the kinds and what unlocks them; every game gets what another has, the same way): its story's moments told by the party's members,
the bosses beaten and the items owned; the rest (each vocation mastered, all of them by one character, by everyone; the slime arena, the best dresser contest, slime curling, the dreams; everything
found, every item, monster, loot and Zoom destination; the casino); Dragon Warrior's equivalents (levels, difficulty, challenges, randomizer modes, the port's own) at the same points. Points: the hub's
DQ6M. Read by the hub too: this module imports nothing of the port.

Its counts (core/progress_v2.py): "arena" the slime arena's wins (each rank twice, the last one once), "contest" the best dresser contest's ranks, "curling" the courses whose score to beat was beaten,
"dreams" those found; its events: "vocation" (one taken up), "job.<vocation>" (mastered), "master.<character>", "jobs.<character>" (every vocation mastered: the hero and his six companions, all those who join)."""

FINAL = (242, 243)                                            # Mortamor's head, his third battle: the game's end
BOSSES_OUTSIDE = tuple(range(200, 235)) + (236, 237, 238, 246)          # the bosses the bestiary leaves out
BOSSES = frozenset(BOSSES_OUTSIDE + tuple(range(239, 246)))          # every boss, each of its forms (achievements.py)
PAGES, LOOT_PAGES = 197, 197                                  # the bestiary's pages, those whose monster has an item to drop
TREASURES = 396                                               # the containers (chests, jars, barrels, drawers, wardrobes, the floor's sparkles; not those of the game's own test map)
NOWHERE = frozenset({50, 243, 270, 271, *range(257, 269)})     # (the items the game gives nowhere: most of them, the DS game's players exchanged them)
ITEMS = tuple(i for i in range(1, 272) if i not in NOWHERE)
HEROES = (1,)
PARTY = (1, 2, 3, 4, 5, 6, 7)                                 # the hero, Carver, Milly, Nevan, Ashlynn, Terry, Amos
LEVEL_99 = tuple((n,) for n in PARTY)                         # (level 99 for each of them)
SLIMES = (9, 23, 24, 25, 26, 27, 28, 29)                      # the slimes that join
ZENITH_SWORD = (64, 65, 66)                                   # (the Sword of Ramias: its part)
ARENA, CONTEST, CURLING, DREAMS, MEDALS = 15, 8, 6, 16, 100
LOW_LEVEL = 30
SWIFT = 20 * 3600
POINTS_NAME = 'DQ6M'
BASIC, ADVANCED, LAST = 5, 10, 15                             # a vocation mastered: the first nine, those they lead to, the hero's and the two monsters'
SPELLS = 60                                                   # the spells its characters learn
# who joins, the hero with them, in the order they do (Terry before the monsters): (the character's number, the last level it reaches, 0: a name of its own, what it learns by itself, no vocation needed)
COMPANIONS = (
    (1, 99, 0, (33, 45, 179, 181)), (2, 99, 0, (78, 130, 146)), (3, 99, 0, (7, 13, 24, 27, 35, 38, 45, 48, 59, 180)),
    (5, 99, 0, (1, 4, 5, 24, 27, 28, 30, 33, 34, 179, 180)), (4, 99, 0, (10, 11, 19, 22, 26, 45, 48, 51, 56, 59, 60)), (7, 99, 0, (45, 154)),
    (6, 99, 0, (2, 4, 5, 6, 8, 10, 11, 14, 19, 20, 22, 24, 25, 26, 27, 28, 30, 31, 34, 35, 38, 45, 48, 51, 56, 59, 60, 74, 79, 104, 107, 128, 131, 132, 133, 134, 137, 138, 144, 147, 148, 149)),
    (24, 99, 0, (30, 38, 45, 74, 83, 134)), (26, 99, 0, (45, 48, 51, 54, 55)), (25, 16, 0, (4, 43, 122, 126, 179)), (28, 99, 0, (38, 113, 114, 115, 117)),
    (29, 99, 0, (45, 48, 56, 57, 61, 73, 103, 129, 155)), (23, 99, 0, (82, 100, 130, 187, 191, 192)), (9, 99, 0, (5, 24, 38, 48, 112)),
    (8, 99, 0, (57, 110, 111, 112, 133, 134, 141)), (27, 99, 0, (48, 51, 54, 55, 57)),
)
OWN = {n: frozenset(learns) for n, _top, _monster, learns in COMPANIONS}


def each():
    """Each companion's own: its last level (the hero's: level_99), everything it learns by itself, every vocation mastered."""
    for n, top, _monster, learns in COMPANIONS:
        if n != 1: yield "max_%d" % n, 5 if top <= 30 else 20, ("level_of", n, top)
        yield "knows_%d" % n, 5 if top <= 30 else 10, ("events", "knows.%d." % n, len(learns))
        yield "jobs_%d" % n, 30, ("event", "jobs.%d" % n)


LIST = (
    # --- the story ---
    ("spirit_crown", 5, ("owned", 228)),
    ("tower_sentry", 5, ("beaten", 200)),
    ("carver", 5, ("joined", 2)),
    ("bloodcreeper", 10, ("beaten", 202)),
    ("dream_dew", 5, ("owned", 231)),
    ("milly", 5, ("joined_any", (3, 11))),
    ("grrrgoyle", 10, ("beaten", 203)),
    ("ashlynn", 5, ("joined_any", (5, 12))),
    ("ras_mirror", 10, ("owned", 234)),
    ("murdaw_dream", 15, ("beaten", 207)),
    ("nevan", 5, ("joined", 4)),
    ("murdaw", 25, ("beaten_all", (211,))),
    ("vocation", 5, ("event", "vocation")),
    ("amos", 5, ("joined", 7)),
    ("brutus", 10, ("beaten", 216)),
    ("jamirus", 15, ("beaten", 217)),
    ("tests", 15, ("beaten_all", (218, 219, 220))),
    ("flying_bed", 5, ("message", (31072,))),
    ("spiegel", 15, ("beaten", 221)),
    ("loreleis_harp", 10, ("owned", 241)),
    ("ultimate_key", 5, ("owned", 253)),
    ("gracos", 15, ("beaten", 222)),
    ("flying_carpet", 5, ("owned", 238)),
    ("orgo", 10, ("owned_any", (102, 138))),
    ("valora", 10, ("owned", 155)),
    ("demons_at_arms", 10, ("beaten_all", (223, 224, 225))),
    ("sebath", 10, ("owned_any", (173, 186))),
    ("ramias", 15, ("owned_any", ZENITH_SWORD)),
    ("stormsgate", 15, ("beaten", 226)),
    ("dhuran", 20, ("beaten", 228)),
    ("terry", 10, ("joined", 6)),
    ("lizzie", 10, ("joined", 8)),
    ("celestial_reins", 10, ("owned", 246)),
    ("averill", 10, ("beaten", 229)),
    ("blackmar", 20, ("beaten", 234)),
    ("sages_stone", 10, ("owned", 218)),
    ("metal_king_sword", 10, ("owned", 21)),
    ("mortamor", 60, ("beaten_any", FINAL)),
    ("nokturnus", 40, ("beaten", 246)),
    ("nokturnus_mortamor", 50, ("message", (99190,))),        # (Nokturnus beaten fast enough, he beats Mortamor himself)
    # --- the vocations ---
    ("job_1", BASIC, ("event", "job.1")),
    ("job_2", BASIC, ("event", "job.2")),
    ("job_3", BASIC, ("event", "job.3")),
    ("job_4", BASIC, ("event", "job.4")),
    ("job_5", BASIC, ("event", "job.5")),
    ("job_6", BASIC, ("event", "job.6")),
    ("job_7", BASIC, ("event", "job.7")),
    ("job_8", BASIC, ("event", "job.8")),
    ("job_9", BASIC, ("event", "job.9")),
    ("job_10", ADVANCED, ("event", "job.10")),
    ("job_11", ADVANCED, ("event", "job.11")),
    ("job_12", ADVANCED, ("event", "job.12")),
    ("job_13", ADVANCED, ("event", "job.13")),
    ("job_14", ADVANCED, ("event", "job.14")),
    ("job_15", ADVANCED, ("event", "job.15")),
    ("job_16", LAST, ("event", "job.16")),
    ("job_17", LAST, ("event", "job.17")),
    ("job_18", LAST, ("event", "job.18")),
    ("all_jobs", 60, ("events", "master.", 1)),
    ("all_jobs_all", 100, ("events", "master.", len(PARTY))),
    # --- the casino, the minigames, the dreams ---
    ("jackpot", 15, ("event", "jackpot")),
    ("double_or_nothing", 20, ("event", "double_limit")),
    ("slime_arena", 40, ("count", "arena", ARENA)),
    ("best_dresser", 40, ("count", "contest", CONTEST)),
    ("curling", 30, ("count", "curling", CURLING)),
    ("dreams", 20, ("count", "dreams", DREAMS)),
    # --- the battles (the Dragon Warrior port's) ---
    ("first_victory", 5, ("event", "victory")),
    ("excellent", 10, ("event", "excellent")),
    ("by_a_thread", 30, ("event", "by_a_thread")),
    ("metal_slime", 10, ("beaten", 69)),
    ("metal_king", 15, ("beaten", 151)),
    ("cursed", 5, ("event", "cursed")),
    ("uncursed", 10, ("event", "uncursed")),
    # --- the levels, the spells ---
    ("level_20", 10, ("level", 20)),
    ("level_40", 25, ("level", 40)),
    ("level_99", 40, ("level", 99)),
    ("party_99", 60, ("count", "level99", len(LEVEL_99))),
    ("all_spells", 30, ("events", "spell.", SPELLS)),
    # --- each companion ---
    *each(),
    # --- everything ---
    ("treasure_c", 5, ("count", "treasures", 100)),
    ("treasure_b", 10, ("count", "treasures", 200)),
    ("treasure_a", 15, ("count", "treasures", 300)),
    ("treasure_s", 40, ("count", "treasures", TREASURES)),
    ("mini_medals", 20, ("count", "medals", MEDALS)),
    ("collector", 60, ("count", "owned", len(ITEMS))),
    ("rich", 15, ("gold", 100000)),
    ("zoom_all", 20, ("event", "zoom_all")),
    ("slime_friends", 30, ("joined_all", SLIMES, None)),
    ("big_book", 60, ("count", "bestiary", PAGES)),
    ("all_defeated", 80, ("count", "beaten_all", PAGES + len(BOSSES_OUTSIDE))),
    ("all_loot", 40, ("count", "loot", LOOT_PAGES)),
    # --- feats: the end reached another way ---
    ("no_ramias", 30, ("end", "no_zenith_sword")),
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
    ("ch_vocations", 30, ("end", "vocations")),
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
SECTIONS = {"spirit_crown": "story", "job_1": "jobs", "jackpot": "games", "first_victory": "battles", "level_20": "levels", "knows_1": "companions",
            "treasure_c": "collection", "no_ramias": "feats", "hard_exp": "difficulty", "ch_no_purchases": "challenges", "rd_items": "randomizer"}
POINTS = {a: p for a, p, _ in LIST}
TOTAL = sum(POINTS.values())
WATCHED = frozenset(m for _a, _p, k in LIST if k[0] == "message" for m in k[1])     # (the messages the port notes)
