"""The achievements in the window (Dragon Quest IV; the Dragon Warrior port's way): what the player has seen and done is noted as it is played
(core/progress.py, told by the history of each message and battle, and after each engine step), an achievement unlocked shows its card at the bottom
right with the port's chime (ports/hub_card.py, sound.chime: its points in DQ4M; dashed, without points, when done again or in an adventure where a
cheat was used), the adventure's own record goes to its rules' file and the progression to <saves>/progress.json (every SAVE_EVERY seconds, and when
the window closes). Their texts: a title each (`achievements.<id>`), a description of their own (`achievements.<id>_desc`) or one of the kinds' (`achievements.desc_*`), with
the game's names of what they speak of (the language played: TextAPI).

With them, the adventure's speedrun (core/speedrun.py: when the hub's Play tab times the new adventures; its timer at the top left of the screen, each
chapter a split, Psaro the Manslayer defeated its end) and the port's running time (<saves>/play_time.json: the hub's Play tab)."""
import time

import pyglet
from pyglet import gl

from ports.dq456 import games as GM
from ports.dq456.core import progress as PR
from ports.dq456.core import progress_v2 as P2
from ports.dq456.core import speedrun as SP
from ports.dq456.core.cheats import PLAYER_NAME, engine_text
from ports.dq456.core.cheats_v2 import JOB_NAME
from ports.dq456.debug.catalog import ITEM_TEXT, MONSTER_TEXT
from ports.dq456.language import N_, tr
from ports.dq456.persistence import achievements as A
from ports.dq456.persistence import settings as RG

SAVE_EVERY = 2.0
MOMENT_SECONDS = 8.0                                           # a speedrun's key moment, under its timer
HUB_KEY = {'dq4': 'mobile/dq4', 'dq5': 'mobile/dq5', 'dq6': 'mobile/dq6'}
TITLES = {
    'jackpot': N_('achievements.jackpot'), 'long_shot': N_('achievements.long_shot'), 'double_or_nothing': N_('achievements.double_or_nothing'),
    'migrant_town': N_('achievements.migrant_town'),
    'prologue': N_('achievements.prologue'), 'healie': N_('achievements.healie'), 'psaros_pawn': N_('achievements.psaros_pawn'), 'chapter_1': N_('achievements.chapter_1'),
    'master_kung': N_('achievements.master_kung'), 'tsar_voice': N_('achievements.tsar_voice'), 'tourney': N_('achievements.tourney'), 'chapter_2': N_('achievements.chapter_2'),
    'old_man_finn': N_('achievements.old_man_finn'), 'strongbox': N_('achievements.strongbox'), 'mercenaries': N_('achievements.mercenaries'), 'takings': N_('achievements.takings'),
    'own_shop': N_('achievements.own_shop'), 'chapter_3': N_('achievements.chapter_3'), 'oojam': N_('achievements.oojam'), 'balzack': N_('achievements.balzack'),
    'chapter_4': N_('achievements.chapter_4'), 'token_gesture': N_('achievements.token_gesture'), 'sisters_join': N_('achievements.sisters_join'),
    'torneko_joins': N_('achievements.torneko_joins'), 'three_lights': N_('achievements.three_lights'), 'ragnar_joins': N_('achievements.ragnar_joins'),
    'holy_embers': N_('achievements.holy_embers'), 'marquis': N_('achievements.marquis'), 'baalzack': N_('achievements.baalzack'), 'rowand': N_('achievements.rowand'),
    'magma_staff': N_('achievements.magma_staff'), 'fire_claw': N_('achievements.fire_claw'), 'roseguardin': N_('achievements.roseguardin'), 'estark': N_('achievements.estark'),
    'zenith_helm': N_('achievements.zenith_helm'), 'zenith_shield': N_('achievements.zenith_shield'), 'zenith_armour': N_('achievements.zenith_armour'),
    'zenith_sword': N_('achievements.zenith_sword'), 'nadiria_guardians': N_('achievements.nadiria_guardians'), 'sages_stone': N_('achievements.sages_stone'),
    'barons_bugle': N_('achievements.barons_bugle'), 'powder_keg': N_('achievements.powder_keg'), 'liquid_metal_sword': N_('achievements.liquid_metal_sword'),
    'liquid_metal_helm': N_('achievements.liquid_metal_helm'), 'waaargh': N_('achievements.waaargh'), 'psaro': N_('achievements.psaro'), 'bare_minimalist': N_('achievements.bare_minimalist'),
    'psaro_joins': N_('achievements.psaro_joins'), 'foo_chow': N_('achievements.foo_chow'), 'eggquality': N_('achievements.eggquality'), 'pandemonium': N_('achievements.pandemonium'),
    'aamon': N_('achievements.aamon'), 'treasure_c': N_('achievements.treasure_c'), 'treasure_b': N_('achievements.treasure_b'), 'treasure_a': N_('achievements.treasure_a'),
    'treasure_s': N_('achievements.treasure_s'), 'mini_medals': N_('achievements.mini_medals'), 'big_book': N_('achievements.big_book'),
    'all_defeated': N_('achievements.all_defeated'), 'all_loot': N_('achievements.all_loot'), 'collector': N_('achievements.collector'), 'zoom_all': N_('achievements.zoom_all'),
    'level_99_all': N_('achievements.level_99_all'), 'first_victory': N_('achievements.first_victory'), 'level_20': N_('achievements.level_20'), 'level_40': N_('achievements.level_40'),
    'level_99': N_('achievements.level_99'), 'all_spells': N_('achievements.all_spells'), 'rich': N_('achievements.rich'), 'excellent': N_('achievements.excellent'), 'metal_slime': N_('achievements.metal_slime'),
    'metal_king': N_('achievements.metal_king'), 'by_a_thread': N_('achievements.by_a_thread'), 'hard_exp': N_('achievements.hard_exp'), 'hard_gold': N_('achievements.hard_gold'), 'hard_casino': N_('achievements.hard_casino'),
    'hard_party': N_('achievements.hard_party'), 'hard_enemies': N_('achievements.hard_enemies'), 'hard_encounters': N_('achievements.hard_encounters'),
    'dragon_god': N_('achievements.dragon_god'), 'ch_no_purchases': N_('achievements.ch_no_purchases'), 'ch_no_weapons': N_('achievements.ch_no_weapons'),
    'ch_no_armor': N_('achievements.ch_no_armor'), 'ch_no_items': N_('achievements.ch_no_items'), 'ch_no_magic': N_('achievements.ch_no_magic'),
    'ch_permadeath': N_('achievements.ch_permadeath'), 'ch_leader_down': N_('achievements.ch_leader_down'), 'ch_no_church': N_('achievements.ch_no_church'),
    'ch_no_bank': N_('achievements.ch_no_bank'), 'ch_speedrun': N_('achievements.ch_speedrun'), 'rd_items': N_('achievements.rd_items'), 'rd_loot': N_('achievements.rd_loot'), 'rd_encounters': N_('achievements.rd_encounters'),
    'rd_bosses': N_('achievements.rd_bosses'), 'rd_shops': N_('achievements.rd_shops'), 'rd_spells': N_('achievements.rd_spells'), 'rd_boss_encounters': N_('achievements.rd_boss_encounters'),
    'rd_two_bosses': N_('achievements.rd_two_bosses'), 'rd_musics': N_('achievements.rd_musics'), 'no_death': N_('achievements.no_death'), 'low_level': N_('achievements.low_level'), 'swift': N_('achievements.swift'),
    'no_zenith_sword': N_('achievements.no_zenith_sword'),
    'angus': N_('achievements.angus'), 'talaria': N_('achievements.talaria'), 'castle_escape': N_('achievements.castle_escape'), 'armlet': N_('achievements.armlet'),
    'nectar': N_('achievements.nectar'), 'finn_junior': N_('achievements.finn_junior'), 'fox': N_('achievements.fox'), 'war': N_('achievements.war'),
    'statue': N_('achievements.statue'), 'royal_order': N_('achievements.royal_order'), 'tunnel': N_('achievements.tunnel'), 'silence': N_('achievements.silence'),
    'secret_door': N_('achievements.secret_door'), 'boarding_pass': N_('achievements.boarding_pass'), 'oojam_farewell': N_('achievements.oojam_farewell'),
    'village': N_('achievements.village'), 'wagon': N_('achievements.wagon'), 'feverfew': N_('achievements.feverfew'), 'magic_key': N_('achievements.magic_key'),
    'thief': N_('achievements.thief'), 'mod_rod': N_('achievements.mod_rod'), 'colossus': N_('achievements.colossus'), 'demon_council': N_('achievements.demon_council'),
    'balloon': N_('achievements.balloon'), 'orifiela': N_('achievements.orifiela'), 'zenithia': N_('achievements.zenithia'), 'sparkie': N_('achievements.sparkie'),
    'rose': N_('achievements.rose'),
    'town_1': N_('achievements.town_1'), 'town_2': N_('achievements.town_2'), 'town_3': N_('achievements.town_3'), 'town_4': N_('achievements.town_4'),
    'old_psaro': N_('achievements.old_psaro'), 'max_ragnar': N_('achievements.max_ragnar'), 'max_alena': N_('achievements.max_alena'),
    'max_kiryl': N_('achievements.max_kiryl'), 'max_borya': N_('achievements.max_borya'), 'max_torneko': N_('achievements.max_torneko'),
    'max_meena': N_('achievements.max_meena'), 'max_maya': N_('achievements.max_maya'), 'max_psaro': N_('achievements.max_psaro'),
    'spells_hero': N_('achievements.spells_hero'), 'spells_kiryl': N_('achievements.spells_kiryl'), 'spells_borya': N_('achievements.spells_borya'),
    'spells_torneko': N_('achievements.spells_torneko'), 'spells_meena': N_('achievements.spells_meena'), 'spells_maya': N_('achievements.spells_maya'),
    'spells_psaro': N_('achievements.spells_psaro'),
    # Dragon Quest V's
    'sabrecub': N_('achievements.sabrecub'), 'gold_orb': N_('achievements.gold_orb'), 'winter_queen': N_('achievements.winter_queen'), 'herald': N_('achievements.herald'),
    'generation_2': N_('achievements.generation_2'), 'ras_mirror': N_('achievements.ras_mirror'), 'faux_dowager': N_('achievements.faux_dowager'),
    'pankraz_letter': N_('achievements.pankraz_letter'), 'first_recruit': N_('achievements.first_recruit'), 'sabrecat': N_('achievements.sabrecat'),
    'pankraz_sword': N_('achievements.pankraz_sword'), 'zoombloom': N_('achievements.zoombloom'), 'circle_fire': N_('achievements.circle_fire'),
    'circle_water': N_('achievements.circle_water'), 'sancho': N_('achievements.sancho'), 'royal_insignia': N_('achievements.royal_insignia'), 'pawns': N_('achievements.pawns'),
    'kon': N_('achievements.kon'), 'generation_3': N_('achievements.generation_3'), 'twins': N_('achievements.twins'), 'flying_carpet': N_('achievements.flying_carpet'),
    'faerie_horn': N_('achievements.faerie_horn'), 'dr_agon': N_('achievements.dr_agon'), 'dragon_eyes': N_('achievements.dragon_eyes'), 'bjorn': N_('achievements.bjorn'),
    'slon': N_('achievements.slon'), 'dragon_orb': N_('achievements.dragon_orb'), 'tintinnabulum': N_('achievements.tintinnabulum'), 'ladja_1': N_('achievements.ladja_1'),
    'queen_ferz': N_('achievements.queen_ferz'), 'korol': N_('achievements.korol'), 'bianca': N_('achievements.bianca'), 'nera': N_('achievements.nera'), 'debora': N_('achievements.debora'),
    'circle_life': N_('achievements.circle_life'), 'ultimate_key': N_('achievements.ultimate_key'), 'metal_king_sword': N_('achievements.metal_king_sword'),
    'ladja_2': N_('achievements.ladja_2'), 'nimzo': N_('achievements.nimzo'), 'estark_5': N_('achievements.estark_5'), 'recruits_20': N_('achievements.recruits_20'),
    'recruits_all': N_('achievements.recruits_all'), 'family_99': N_('achievements.family_99'), 'race_first': N_('achievements.race_first'), 'race_win': N_('achievements.race_win'),
    'boards': N_('achievements.boards'), 'slime_touch': N_('achievements.slime_touch'), 'museum': N_('achievements.museum'), 'cursed': N_('achievements.cursed'),
    'uncursed': N_('achievements.uncursed'), 'ch_no_recruit': N_('achievements.ch_no_recruit'), 'ch_monster_death': N_('achievements.ch_monster_death'),
    'ch_recruit_limit': N_('achievements.ch_recruit_limit'),
    # Dragon Quest VI's
    'spirit_crown': N_('achievements.spirit_crown'), 'carver': N_('achievements.carver'), 'tower_sentry': N_('achievements.tower_sentry'), 'bloodcreeper': N_('achievements.bloodcreeper'),
    'dream_dew': N_('achievements.dream_dew'), 'milly': N_('achievements.milly'), 'grrrgoyle': N_('achievements.grrrgoyle'), 'murdaw_dream': N_('achievements.murdaw_dream'),
    'nevan': N_('achievements.nevan'), 'murdaw': N_('achievements.murdaw'), 'vocation': N_('achievements.vocation'), 'ashlynn': N_('achievements.ashlynn'), 'amos': N_('achievements.amos'),
    'brutus': N_('achievements.brutus'), 'jamirus': N_('achievements.jamirus'), 'tests': N_('achievements.tests'), 'spiegel': N_('achievements.spiegel'),
    'loreleis_harp': N_('achievements.loreleis_harp'), 'gracos': N_('achievements.gracos'), 'lizzie': N_('achievements.lizzie'), 'ramias': N_('achievements.ramias'),
    'orgo': N_('achievements.orgo'), 'valora': N_('achievements.valora'), 'sebath': N_('achievements.sebath'), 'demons_at_arms': N_('achievements.demons_at_arms'),
    'stormsgate': N_('achievements.stormsgate'), 'dhuran': N_('achievements.dhuran'), 'terry': N_('achievements.terry'), 'celestial_reins': N_('achievements.celestial_reins'),
    'averill': N_('achievements.averill'), 'blackmar': N_('achievements.blackmar'), 'mortamor': N_('achievements.mortamor'), 'nokturnus': N_('achievements.nokturnus'),
    'slime_friends': N_('achievements.slime_friends'), 'party_99': N_('achievements.party_99'), 'job_1': N_('achievements.job_1'), 'job_2': N_('achievements.job_2'),
    'job_3': N_('achievements.job_3'), 'job_4': N_('achievements.job_4'), 'job_5': N_('achievements.job_5'), 'job_6': N_('achievements.job_6'), 'job_7': N_('achievements.job_7'),
    'job_8': N_('achievements.job_8'), 'job_9': N_('achievements.job_9'), 'job_10': N_('achievements.job_10'), 'job_11': N_('achievements.job_11'), 'job_12': N_('achievements.job_12'),
    'job_13': N_('achievements.job_13'), 'job_14': N_('achievements.job_14'), 'job_15': N_('achievements.job_15'), 'job_16': N_('achievements.job_16'), 'job_17': N_('achievements.job_17'),
    'job_18': N_('achievements.job_18'), 'all_jobs': N_('achievements.all_jobs'), 'all_jobs_all': N_('achievements.all_jobs_all'), 'slime_arena': N_('achievements.slime_arena'),
    'best_dresser': N_('achievements.best_dresser'), 'curling': N_('achievements.curling'), 'dreams': N_('achievements.dreams'), 'ch_vocations': N_('achievements.ch_vocations'),
    'no_ramias': N_('achievements.no_ramias'), 'flying_bed': N_('achievements.flying_bed'), 'nokturnus_mortamor': N_('achievements.nokturnus_mortamor'),
    'past': N_('achievements.past'), 'medal_prizes': N_('achievements.mini_medals'), 'starkers': N_('achievements.starkers')}
# the descriptions of their own (the others: their kind's, below)
DESCRIPTIONS = {'jackpot': N_('achievements.jackpot_desc'), 'long_shot': N_('achievements.long_shot_desc'), 'double_or_nothing': N_('achievements.double_or_nothing_desc'),
    'migrant_town': N_('achievements.migrant_town_desc'),
    'prologue': N_('achievements.prologue_desc'), 'tsar_voice': N_('achievements.tsar_voice_desc'), 'tourney': N_('achievements.tourney_desc'),
    'old_man_finn': N_('achievements.old_man_finn_desc'), 'mercenaries': N_('achievements.mercenaries_desc'), 'takings': N_('achievements.takings_desc'),
    'own_shop': N_('achievements.own_shop_desc'), 'token_gesture': N_('achievements.token_gesture_desc'), 'sisters_join': N_('achievements.sisters_join_desc'),
    'torneko_joins': N_('achievements.torneko_joins_desc'), 'three_lights': N_('achievements.three_lights_desc'), 'ragnar_joins': N_('achievements.ragnar_joins_desc'),
    'holy_embers': N_('achievements.holy_embers_desc'), 'rowand': N_('achievements.rowand_desc'), 'nadiria_guardians': N_('achievements.nadiria_guardians_desc'),
    'waaargh': N_('achievements.waaargh_desc'), 'psaro': N_('achievements.psaro_desc'), 'bare_minimalist': N_('achievements.bare_minimalist_desc'),
    'foo_chow': N_('achievements.foo_chow_desc'), 'eggquality': N_('achievements.eggquality_desc'), 'pandemonium': N_('achievements.pandemonium_desc'),
    'aamon': N_('achievements.aamon_desc'), 'treasure_c': N_('achievements.treasure_desc'), 'treasure_b': N_('achievements.treasure_desc'),
    'treasure_a': N_('achievements.treasure_desc'), 'treasure_s': N_('achievements.treasure_s_desc'),
    'mini_medals': N_('achievements.mini_medals_desc'), 'big_book': N_('achievements.big_book_desc'), 'all_defeated': N_('achievements.all_defeated_desc'),
    'all_loot': N_('achievements.all_loot_desc'), 'collector': N_('achievements.collector_desc'), 'zoom_all': N_('achievements.zoom_all_desc'),
    'level_99_all': N_('achievements.level_99_all_desc'), 'first_victory': N_('achievements.first_victory_desc'), 'all_spells': N_('achievements.all_spells_desc'), 'rich': N_('achievements.rich_desc'),
    'excellent': N_('achievements.excellent_desc'), 'by_a_thread': N_('achievements.by_a_thread_desc'), 'hard_exp': N_('achievements.hard_exp_desc'),
    'hard_gold': N_('achievements.hard_gold_desc'), 'hard_casino': N_('achievements.hard_casino_desc'), 'hard_party': N_('achievements.hard_party_desc'), 'hard_enemies': N_('achievements.hard_enemies_desc'),
    'hard_encounters': N_('achievements.hard_encounters_desc'), 'dragon_god': N_('achievements.dragon_god_desc'), 'ch_no_purchases': N_('achievements.ch_no_purchases_desc'),
    'ch_no_weapons': N_('achievements.ch_no_weapons_desc'), 'ch_no_armor': N_('achievements.ch_no_armor_desc'), 'ch_no_items': N_('achievements.ch_no_items_desc'),
    'ch_no_magic': N_('achievements.ch_no_magic_desc'), 'ch_permadeath': N_('achievements.ch_permadeath_desc'), 'ch_leader_down': N_('achievements.ch_leader_down_desc'),
    'ch_no_church': N_('achievements.ch_no_church_desc'), 'ch_no_bank': N_('achievements.ch_no_bank_desc'), 'ch_speedrun': N_('achievements.ch_speedrun_desc'), 'rd_items': N_('achievements.rd_items_desc'), 'rd_shops': N_('achievements.rd_shops_desc'), 'rd_spells': N_('achievements.rd_spells_desc'),
    'rd_boss_encounters': N_('achievements.rd_boss_encounters_desc'), 'rd_two_bosses': N_('achievements.rd_two_bosses_desc'), 'rd_musics': N_('achievements.rd_musics_desc'),
    'rd_loot': N_('achievements.rd_loot_desc'), 'rd_encounters': N_('achievements.rd_encounters_desc'), 'rd_bosses': N_('achievements.rd_bosses_desc'),
    'no_death': N_('achievements.no_death_desc'), 'low_level': N_('achievements.low_level_desc'), 'swift': N_('achievements.swift_desc'),
    'no_zenith_sword': N_('achievements.no_zenith_sword_desc'),
    'angus': N_('achievements.angus_desc'), 'healie': N_('achievements.healie_desc'), 'talaria': N_('achievements.talaria_desc'),
    'psaros_pawn': N_('achievements.psaros_pawn_desc'), 'castle_escape': N_('achievements.castle_escape_desc'), 'master_kung': N_('achievements.master_kung_desc'),
    'armlet': N_('achievements.armlet_desc'), 'nectar': N_('achievements.nectar_desc'), 'strongbox': N_('achievements.strongbox_desc'),
    'finn_junior': N_('achievements.finn_junior_desc'), 'fox': N_('achievements.fox_desc'), 'war': N_('achievements.war_desc'), 'statue': N_('achievements.statue_desc'),
    'royal_order': N_('achievements.royal_order_desc'), 'tunnel': N_('achievements.tunnel_desc'), 'oojam': N_('achievements.oojam_desc'),
    'silence': N_('achievements.silence_desc'), 'powder_keg': N_('achievements.powder_keg_desc'), 'secret_door': N_('achievements.secret_door_desc'),
    'balzack': N_('achievements.balzack_desc'), 'boarding_pass': N_('achievements.boarding_pass_desc'), 'oojam_farewell': N_('achievements.oojam_farewell_desc'),
    'village': N_('achievements.village_desc'), 'wagon': N_('achievements.wagon_desc'), 'feverfew': N_('achievements.feverfew_desc'),
    'magic_key': N_('achievements.magic_key_desc'), 'marquis': N_('achievements.marquis_desc'), 'baalzack': N_('achievements.baalzack_desc'),
    'magma_staff': N_('achievements.magma_staff_desc'), 'thief': N_('achievements.thief_desc'), 'fire_claw': N_('achievements.fire_claw_desc'),
    'liquid_metal_sword': N_('achievements.liquid_metal_sword_desc'), 'roseguardin': N_('achievements.roseguardin_desc'), 'mod_rod': N_('achievements.mod_rod_desc'),
    'colossus': N_('achievements.colossus_desc'), 'demon_council': N_('achievements.demon_council_desc'), 'estark': N_('achievements.estark_desc'),
    'balloon': N_('achievements.balloon_desc'), 'orifiela': N_('achievements.orifiela_desc'), 'barons_bugle': N_('achievements.barons_bugle_desc'),
    'zenithia': N_('achievements.zenithia_desc'), 'sparkie': N_('achievements.sparkie_desc'), 'rose': N_('achievements.rose_desc'),
    'psaro_joins': N_('achievements.psaro_joins_desc'), 'liquid_metal_helm': N_('achievements.liquid_metal_helm_desc'),
    'metal_slime': N_('achievements.metal_slime_desc'), 'metal_king': N_('achievements.metal_king_desc'), 'sages_stone': N_('achievements.sages_stone_desc'),
    'zenith_shield': N_('achievements.zenith_shield_desc'), 'zenith_armour': N_('achievements.zenith_armour_desc'), 'zenith_sword': N_('achievements.zenith_sword_desc'),
    'zenith_helm': N_('achievements.zenith_helm_desc'),
    'town_1': N_('achievements.town_1_desc'), 'town_2': N_('achievements.town_2_desc'), 'town_3': N_('achievements.town_3_desc'),
    'town_4': N_('achievements.town_4_desc'), 'old_psaro': N_('achievements.old_psaro_desc'), 'spells_hero': N_('achievements.spells_hero_desc'),
    'spells_psaro': N_('achievements.spells_psaro_desc'), 'spells_torneko': N_('achievements.spells_torneko_desc'), 'max_ragnar': N_('achievements.max_ragnar_desc'),
    'max_alena': N_('achievements.max_alena_desc'), 'max_kiryl': N_('achievements.max_kiryl_desc'), 'spells_kiryl': N_('achievements.spells_kiryl_desc'),
    'max_borya': N_('achievements.max_borya_desc'), 'spells_borya': N_('achievements.spells_borya_desc'), 'max_torneko': N_('achievements.max_torneko_desc'),
    'max_meena': N_('achievements.max_meena_desc'), 'spells_meena': N_('achievements.spells_meena_desc'), 'max_maya': N_('achievements.max_maya_desc'),
    'spells_maya': N_('achievements.spells_maya_desc'), 'max_psaro': N_('achievements.max_psaro_desc'),
    # Dragon Quest V's
    'sabrecub': N_('achievements.sabrecub_desc'), 'generation_2': N_('achievements.generation_2_desc'), 'first_recruit': N_('achievements.first_recruit_desc'),
    'sabrecat': N_('achievements.sabrecat_desc'), 'generation_3': N_('achievements.generation_3_desc'), 'twins': N_('achievements.twins_desc'), 'nimzo': N_('achievements.nimzo_desc'),
    'recruits_20': N_('achievements.recruits_20_desc'), 'recruits_all': N_('achievements.recruits_all_desc'), 'family_99': N_('achievements.family_99_desc'),
    'race_first': N_('achievements.race_first_desc'), 'race_win': N_('achievements.race_win_desc'), 'boards': N_('achievements.boards_desc'),
    'slime_touch': N_('achievements.slime_touch_desc'), 'museum': N_('achievements.museum_desc'), 'cursed': N_('achievements.cursed_desc'), 'uncursed': N_('achievements.uncursed_desc'),
    'ch_no_recruit': N_('achievements.ch_no_recruit_desc'), 'ch_monster_death': N_('achievements.ch_monster_death_desc'), 'ch_recruit_limit': N_('achievements.ch_recruit_limit_desc'),
    # Dragon Quest VI's
    'vocation': N_('achievements.vocation_desc'), 'slime_friends': N_('achievements.slime_friends_desc'), 'party_99': N_('achievements.party_99_desc'),
    'all_jobs': N_('achievements.all_jobs_desc'), 'all_jobs_all': N_('achievements.all_jobs_all_desc'), 'slime_arena': N_('achievements.slime_arena_desc'),
    'best_dresser': N_('achievements.best_dresser_desc'), 'curling': N_('achievements.curling_desc'), 'dreams': N_('achievements.dreams_desc'),
    'ch_vocations': N_('achievements.ch_vocations_desc'), 'no_ramias': N_('achievements.no_ramias_desc'), 'flying_bed': N_('achievements.flying_bed_desc'),
    'nokturnus_mortamor': N_('achievements.nokturnus_mortamor_desc'), 'past': N_('achievements.past_desc'), 'medal_prizes': N_('achievements.medal_prizes_desc'), 'starkers': N_('achievements.starkers_desc'), 'mortamor': N_('achievements.nimzo_desc')}
KIND_DESCRIPTIONS = {'joined': N_('achievements.desc_joined'), 'chapter': N_('achievements.desc_chapter'), 'beaten': N_('achievements.desc_beaten'),
                     'owned': N_('achievements.desc_owned'), 'owned_any': N_('achievements.desc_owned'), 'level': N_('achievements.desc_level'),
                     'beaten_all': N_('achievements.desc_beaten'), 'owned_all': N_('achievements.desc_owned'), 'joined_all': N_('achievements.desc_joined'), 'joined_any': N_('achievements.desc_joined')}
SECTIONS = {'story': N_('achievements.s_story'), 'chapter': N_('achievements.s_chapter'), 'town': N_('achievements.s_town'), 'casino': N_('achievements.s_casino'),
            'games': N_('achievements.s_games'), 'jobs': N_('achievements.s_jobs'), 'battles': N_('achievements.s_battles'), 'levels': N_('achievements.s_levels'),
            'companions': N_('achievements.s_companions'), 'collection': N_('achievements.s_collection'), 'feats': N_('achievements.s_feats'), 'difficulty': N_('menu.difficulty'), 'challenges': N_('menu.challenges'),
            'randomizer': N_('menu.randomizer')}


def achievements(): return A.of(GM.profile().key)


def points_name(): return achievements().POINTS_NAME


# each companion's own: their title and their text, with its name (the hero's have their own words)
OF_COMPANIONS = {'max': (N_('achievements.max_of'), N_('achievements.max_of_desc')), 'knows': (N_('achievements.knows_of'), N_('achievements.knows_of_desc')), 'jobs': (N_('achievements.jobs_of'), N_('achievements.jobs_of_desc'))}
OF_HERO = {'knows': (N_('achievements.spells_hero'), N_('achievements.spells_hero_desc')), 'jobs': (N_('achievements.jobs_hero'), N_('achievements.jobs_hero_desc'))}


def _companion(name, core, which):
    """The title (which: 0) or the text (1) of a companion's own achievement, else None."""
    who = A.companion(name)
    if who is None: return None
    what, n = who; of = achievements(); kind = next(k for a, _p, k in of.LIST if a == name); many = kind[2] if what != 'jobs' else None
    if n in of.HEROES: text = tr(OF_HERO[what][which]); return text % many if '%d' in text else text
    monster = next(m for i, _top, m, _learns in of.COMPANIONS if i == n)
    called = (engine_text(core, MONSTER_TEXT if monster else PLAYER_NAME, monster or n) if core is not None else None) or '#%d' % n
    called = called[:1].upper() + called[1:]; text = tr(OF_COMPANIONS[what][which])
    return text % ((called, many) if '%d' in text else called)


def title(name, core=None): return _companion(name, core, 0) or tr(TITLES.get(name, name))


def section(name):
    """The title of the section the achievement begins, else None."""
    s = achievements().SECTIONS.get(name)
    if s is None: return None
    kind, _, n = s.partition('_')
    return tr(SECTIONS[kind]) % int(n) if n else tr(SECTIONS[kind])


def description(name, core=None):
    """The achievement's description in the language played; the game's names of the monster, the item or the character it speaks of (TextAPI)."""
    kind = next((k for n, _p, k in achievements().LIST if n == name), None)
    if kind is None: return ''
    if A.companion(name): return _companion(name, core, 1)
    own = DESCRIPTIONS.get(name)
    if own:
        text = tr(own)
        counted = A.progress_of(kind, {}) if kind[0] in ('count', 'events') else None
        return text % counted[1] if counted and '%d' in text else text
    if kind[0] == 'event': return tr('achievements.desc_job') % ((engine_text(core, JOB_NAME, int(kind[1][4:])) if core is not None else None) or '')          # ("job.<vocation>")
    template = tr(KIND_DESCRIPTIONS.get(kind[0], ''))
    what = kind[1] if isinstance(kind[1], tuple) else (kind[1],)
    if not kind[0].endswith('_all'): what = what[:1]
    if kind[0] in ('chapter',): return template % (what[0] - 1)
    if kind[0] == 'level': return template % what[0]
    text_kind = {'joined': PLAYER_NAME, 'beaten': MONSTER_TEXT, 'owned': ITEM_TEXT}[kind[0].split('_')[0]]
    names = [(engine_text(core, text_kind, n) if core is not None else None) or '#%d' % n for n in what]
    return template % ', '.join(n.replace('$', '').replace(';', ' ') for n in dict.fromkeys(names))          # (several of the same name: once)


class AchievementsMixin:
    """For the game window (window/game.py): `_progress_setup` once its history and rules exist, `_progress_step` after each engine step,
    `_progress_save` when it closes, `cards.paint()` above everything."""

    def _progress_setup(self, folder):
        self.progress = self.cards = self.tracker = None
        self._speedrun_setup(folder)
        game = GM.profile().key
        if game not in HUB_KEY: return
        pr = self.tracker = P2.of(folder, game); self._progress_uid = self._recruits_uid = None; self._texts_kept = set(); self._progress_saved = time.monotonic()
        pr.paused = lambda: self.history.replaying          # (a battle replayed: nothing noted)
        pr.cheated = lambda: self.game_rules.cheated()
        pr.settled = lambda: self.player_control() or self.engine.state.part == PR._part_battle(self.engine)
        pr.on_unlock = lambda name: self._achievement_card(name, pr.points[name])
        pr.on_again = lambda name: self._achievement_card(name, None)
        pr.on_wipe = self.game_rules.died
        pr.end_conditions = self._end_conditions
        pr.on_final = lambda: (self._reach_moments(), self.speedrun.end())
        self.history.observers.append(pr)
        if RG.normal(getattr(self, 'reg', None)) or getattr(getattr(self, 'args', None), 'debug', False): pr.off = True; return          # (the normal game, timed or not, the debug mode: no achievement, nothing seen noted)
        self.progress = pr
        if pr.list:
            from ports import hub_card as HC
            self.cards = HC.Cards(self, HUB_KEY[game], pr.A.POINTS_NAME, on_show=lambda full: self.sound.play_chime(full) if getattr(self, 'sound', None) else None)

    def _achievement_card(self, name, points):
        core = getattr(getattr(self, 'engine', None), 'core', None)
        self.cards.push(tr('achievements.toast'), title(name, core), description(name, core), points, [a for a, _, _ in self.progress.list].index(name))

    def _challenges_taken(self):
        """The adventure's challenges, {name: 'on' / 'abandoned'}, its speedrun with them."""
        return dict(self.game_rules.challenges(), speedrun=self.speedrun.state())

    def _end_conditions(self, eng):
        gr = self.game_rules
        if self.progress is None: return set()
        return A.ends(gr.locked_difficulty(), self._challenges_taken(), gr.randomizer_options(), gr.deaths(), PR.play_seconds(eng), self.progress.hero_level(eng), self.progress.zenith_sword_held(eng))

    def _progress_step(self, eng):
        pr = getattr(self, 'tracker', None)
        if pr is None: return
        gr = self.game_rules
        if gr.uid != self._progress_uid:                                         # (another adventure entered: what it did itself)
            self._progress_uid = gr.uid
            if gr.uid is None or pr.off and self.speedrun.run() is None: pr.mine = None
            else: pr.adventure(gr.achievements_record(), new=gr.uid == gr.new_uid and gr.achievements_record() is None)
        if pr.off and pr.mine is None: return                                    # (the normal game, not timed)
        pr.step(eng)
        rec = pr.adventure_record()
        if rec is not None and gr.uid is not None: gr.keep_achievements(rec)
        if pr.off: return
        self._recruits_step(eng, gr, pr)
        if pr.steps % 300 == 1 and eng.in_game(): self._achievement_texts(pr, eng)
        if time.monotonic() - self._progress_saved >= SAVE_EVERY: self._progress_save()

    def _recruits_step(self, eng, gr, pr):
        """DQ V's "Three recruits of a kind" challenge: the monsters that joined, kept with the adventure's rules."""
        ch = eng.challenges
        if 'recruit_limit' not in ch.on or pr.steps % PR.CHECK_EVERY or not eng.in_game(): return
        if self._recruits_uid != gr.uid: self._recruits_uid = gr.uid; ch.recruits = gr.recruits(); ch.owned = None
        if ch.follow_recruits(): gr.keep_recruits(ch.recruits)

    def _achievement_texts(self, pr, eng):
        """The descriptions in the language played, with the game's names, kept for the hub (once per language and session: the texts may have changed)."""
        from ports.dq456 import language as LG
        lang = LG.current_language()
        if lang in self._texts_kept or not pr.list: return
        self._texts_kept.add(lang)
        try: pr.set_texts(lang, {n: description(n, eng.core) for n, _p, _k in pr.list})
        except Exception as ex: print('Achievements: descriptions not kept (%r)' % (ex,), flush=True)

    def _progress_close(self):
        """The window closes: the run stops running (taken again later, it is interrupted), the running time and the progression written."""
        sr = getattr(self, 'speedrun', None)
        if sr is not None: sr.stop(); self.play_time.save(force=True)
        self._progress_save()

    def _progress_save(self):
        pr = getattr(self, 'progress', None)
        if pr is None: return
        self._progress_saved = time.monotonic()
        pr.save()

    # --- the speedrun, the running time ---
    def _speedrun_setup(self, folder):
        self.speedrun = SP.Speedrun(self.game_rules)
        self._moment = None                                                      # the last key moment reached: (its name, its times, until when it is shown)
        def moment(name, seconds, since): self._moment = (name, '%s (+%s)' % (SP.clock(seconds), SP.clock(since)), time.monotonic() + MOMENT_SECONDS)
        self.speedrun.on_moment = moment
        self.speedrun.on_end = lambda run: self.toast(tr('speedrun.done') % SP.clock(run['end']), duration=6.0)
        self.play_time = PR.PlayTime(folder)
        self._speedrun_uid = None; self._speedrun_entered = set(); self._speedrun_t = None; self._speedrun_steps = 0

    def _speedrun_tick(self):
        """Each loop of the window: real time (the menus, the title screen, the waits: all of it)."""
        t = time.monotonic(); dt = 0.0 if self._speedrun_t is None else t - self._speedrun_t; self._speedrun_t = t
        self.speedrun.tick(dt)
        self.play_time.add(dt); self.play_time.save()

    def _speedrun_step(self, eng, accelerating=False):
        """After each engine step (the rules followed): the adventure entered, the settings against the leaderboards' rules, its key moments."""
        sr, gr = self.speedrun, self.game_rules
        if gr.uid != self._speedrun_uid:
            self._speedrun_uid = gr.uid
            if gr.uid is not None:
                sr.play(gr.uid, gr.uid == gr.new_uid and gr.uid not in self._speedrun_entered); self._speedrun_entered.add(gr.uid)
        if not sr.running(): return
        sr.follow(self.reg, gr.cheated(), gr.challenges(), gr.seed() is not None, accelerating)
        self._speedrun_steps += 1
        if self._speedrun_steps % PR.CHECK_EVERY: return
        self._reach_moments()
        if PR.Progress.chapter(eng) is not None: sr.keep(self._hero_name(eng))

    def _reach_moments(self):
        self.speedrun.reach(self.tracker.mine, GM.profile().key, lambda name: description(name, getattr(self.engine, 'core', None)))

    def _hero_name(self, eng):
        run = self.speedrun.run()
        if run and run.get('hero'): return run['hero']
        try: return (engine_text(eng.core, PLAYER_NAME, achievements().HEROES[0]) or '').replace('$', '').strip()
        except Exception: return ''

    def draw_speedrun_timer(self):
        """The run's time, at the top left of the screen (the Dragon Warrior port's place), as wide as the longest time of its length (it does not move as
        it grows); gold once over; under it, for a while, the key moment just reached: its name, its time (and since the one before)."""
        sr = getattr(self, 'speedrun', None); run = sr.run() if sr is not None else None
        if not run or self.pause.opened: return
        done = run.get('end') is not None
        text = SP.clock(run['end'] if done else run['time'])
        k = max(0.75, self.height / 900.0); gl.glDisable(gl.GL_DEPTH_TEST); gl.glEnable(gl.GL_BLEND); gl.glBlendFunc(gl.GL_SRC_ALPHA, gl.GL_ONE_MINUS_SRC_ALPHA)
        colour = (255, 214, 90, 255) if done else (255, 255, 255, 255)
        widest = self._lbl(''.join('0' if c.isdigit() else c for c in text), 16 * k, colour).content_width
        label = self._lbl(text, 16 * k, colour); w = widest + 28 * k; h = 36 * k
        r = pyglet.shapes.Rectangle(16 * k, self.height - 16 * k - h, w, h, color=(0, 0, 0)); r.opacity = 170; r.draw()
        label.x = 16 * k + 14 * k + widest - label.content_width; label.y = self.height - 16 * k - h + 11 * k; label.draw()
        if self._moment is None or time.monotonic() > self._moment[2]: return
        lines = [self._lbl(self._moment[0], 13 * k, (255, 255, 255, 255)), self._lbl(self._moment[1], 13 * k, (255, 214, 90, 255))]; top = self.height - 16 * k - h - 6 * k
        r = pyglet.shapes.Rectangle(16 * k, top - 56 * k, max(l.content_width for l in lines) + 28 * k, 56 * k, color=(0, 0, 0)); r.opacity = 170; r.draw()
        for n, l in enumerate(lines): l.x = 30 * k; l.y = top - (22 + 22 * n) * k; l.draw()
