"""The achievements of Dragon Quest V (achievements.py: DQ IV's, the kinds and what unlocks them; every game gets what another has, the same way): its story's moments told by the party's members,
the bosses beaten, the items owned and the generation reached; the rest (every monster recruited, the museum at its best, the slime races, the T'n'T boards, Slime Touch; everything found, every
item, monster, loot and Zoom destination; the casino); Dragon Warrior's equivalents (levels, difficulty, challenges, randomizer modes, the port's own) at the same points. Points: the hub's DQ5M.
Read by the hub too: this module imports nothing of the port.

Its "chapter": the generation (1 the childhood, 2 ten years later, 3 eight years later)."""

FINAL = (232, 233, 234)                                       # Grandmaster Nimzo's last forms: the game's end
BOSSES_OUTSIDE = (225, 226, 227, 61, 64, 67, 76, 141, 165, 17, 228, 82, 87, 88, 230, 235, 231, 232, 229)          # the bosses the bestiary leaves out, in the story's order
PAGES, LOOT_PAGES = 202, 202                                  # the bestiary's pages, those whose monster has an item to drop
TREASURES = 582                                               # the containers (chests, jars, barrels, drawers, wardrobes, the floor's sparkles)
NOT_ITEMS = frozenset({0, 220, 224, 231, 232, 241, 249, 256, 262, 263})          # (no item; the second copies of the quests' items, unused entries)
ITEMS = tuple(i for i in range(1, 275) if i not in NOT_ITEMS)
HEROES = (1,)
WIVES = (4, 9, 10)                                            # Bianca, Nera, Debora
ZENITH_SWORD = (27,)
LEVEL_99 = (HEROES, WIVES, (13,), (14,))                      # (level 99 for each of them)
KINDS = 67                                                    # the monsters that can be recruited
BOARDS = 6                                                    # the T'n'T boards (their maps' first two letters)
MUSEUM = 5                                                    # the museum's best level
LOW_LEVEL = 30
SWIFT = 20 * 3600
POINTS_NAME = 'DQ5M'
SPELLS = 56                                                   # the spells its characters learn

LIST = (
    # --- the story ---
    ("gold_orb", 10, ("owned", 203)),
    ("sabrecub", 5, ("joined_any", (16, 17, 18))),
    ("winter_queen", 15, ("beaten", 227)),
    ("herald", 5, ("owned", 195)),
    ("generation_2", 15, ("chapter", 2)),
    ("first_recruit", 5, ("events", "kind.", 1)),
    ("pankraz_letter", 10, ("owned", 211)),
    ("zenith_sword", 15, ("owned_any", ZENITH_SWORD)),
    ("ras_mirror", 10, ("owned", 193)),
    ("faux_dowager", 15, ("beaten", 64)),
    ("sabrecat", 15, ("joined_any", (19, 20, 21))),
    ("pankraz_sword", 10, ("owned", 13)),
    ("zoombloom", 5, ("owned", 196)),
    ("circle_fire", 10, ("owned", 158)),
    ("circle_water", 10, ("owned", 159)),
    ("zenith_shield", 10, ("owned", 131)),
    ("sancho", 5, ("joined", 11)),
    ("royal_insignia", 10, ("owned", 197)),
    ("pawns", 10, ("beaten_all", (141, 165))),
    ("kon", 15, ("beaten", 17)),
    ("generation_3", 15, ("chapter", 3)),
    ("twins", 10, ("joined_all", (13, 14), None)),
    ("zenith_helm", 10, ("owned", 151)),
    ("flying_carpet", 5, ("owned", 190)),
    ("dr_agon", 5, ("joined", 15)),
    ("faerie_horn", 5, ("owned", 198)),
    ("bjorn", 20, ("beaten", 228)),
    ("dragon_eyes", 10, ("owned_all", (201, 202))),
    ("slon", 15, ("beaten", 82)),
    ("ladja_1", 20, ("beaten", 87)),
    ("past", 15, ("message", (23725,))),                      # (the gold orb exchanged with the child the hero was)
    ("dragon_orb", 15, ("owned", 205)),
    ("tintinnabulum", 10, ("owned", 191)),
    ("zenith_armour", 10, ("owned", 114)),
    ("queen_ferz", 15, ("beaten", 88)),
    ("korol", 20, ("beaten", 230)),
    ("bianca", 15, ("joined_all", (4,), 3)),
    ("nera", 15, ("joined_all", (9,), 3)),
    ("debora", 15, ("joined_all", (10,), 3)),
    ("circle_life", 10, ("owned", 160)),
    ("ultimate_key", 5, ("owned", 208)),
    ("sages_stone", 10, ("owned", 171)),
    ("metal_king_sword", 10, ("owned", 29)),
    ("ladja_2", 25, ("beaten", 235)),
    ("nimzo", 60, ("beaten_any", FINAL)),
    ("estark_5", 40, ("beaten", 229)),
    # --- the casino, the minigames, the museum ---
    ("jackpot", 15, ("event", "jackpot")),
    ("long_shot", 15, ("event", "long_shot")),
    ("double_or_nothing", 20, ("event", "double_limit")),
    ("race_first", 15, ("event", "race_first")),
    ("race_win", 15, ("event", "race_win")),
    ("boards", 40, ("events", "tnt.", BOARDS)),
    ("slime_touch", 20, ("event", "slime_touch")),
    ("museum", 40, ("event", "museum")),
    # --- the battles (the Dragon Warrior port's) ---
    ("first_victory", 5, ("event", "victory")),
    ("excellent", 10, ("event", "excellent")),
    ("by_a_thread", 30, ("event", "by_a_thread")),
    ("metal_slime", 10, ("beaten", 45)),
    ("metal_king", 15, ("beaten", 162)),
    ("cursed", 5, ("event", "cursed")),
    ("uncursed", 10, ("event", "uncursed")),
    # --- the levels, the spells ---
    ("level_20", 10, ("level", 20)),
    ("level_40", 25, ("level", 40)),
    ("level_99", 40, ("level", 99)),
    ("family_99", 60, ("count", "level99", len(LEVEL_99))),
    ("all_spells", 30, ("events", "spell.", SPELLS)),
    # --- everything ---
    ("treasure_c", 5, ("count", "treasures", 150)),
    ("treasure_b", 10, ("count", "treasures", 300)),
    ("treasure_a", 15, ("count", "treasures", 450)),
    ("treasure_s", 40, ("count", "treasures", TREASURES)),
    ("medal_prizes", 20, ("owned_all", (97, 92, 25, 110, 17, 133))),
    ("collector", 60, ("count", "owned", len(ITEMS))),
    ("rich", 15, ("gold", 100000)),
    ("zoom_all", 20, ("event", "zoom_all")),
    ("recruits_20", 15, ("events", "kind.", 20)),
    ("starkers", 30, ("message", (30104, 30114, 30120))),    # (Estark's son joins the party)
    ("recruits_all", 60, ("events", "kind.", KINDS)),
    ("big_book", 60, ("count", "bestiary", PAGES)),
    ("all_defeated", 80, ("count", "beaten_all", PAGES + len(BOSSES_OUTSIDE))),
    ("all_loot", 40, ("count", "loot", LOOT_PAGES)),
    # --- feats: the end reached another way ---
    ("no_zenith_sword", 30, ("end", "no_zenith_sword")),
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
    ("ch_no_recruit", 30, ("end", "no_recruit")),
    ("ch_recruit_limit", 10, ("end", "recruit_limit")),
    ("ch_leader_down", 30, ("end", "leader_down")),
    ("ch_monster_death", 30, ("end", "monster_death")),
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
SECTIONS = {"gold_orb": "story", "jackpot": "games", "first_victory": "battles", "level_20": "levels", "treasure_c": "collection",
            "no_zenith_sword": "feats", "hard_exp": "difficulty", "ch_no_purchases": "challenges", "rd_items": "randomizer"}
POINTS = {a: p for a, p, _ in LIST}
TOTAL = sum(POINTS.values())
WATCHED = frozenset(m for _a, _p, k in LIST if k[0] == "message" for m in k[1])     # (the messages the port notes)
