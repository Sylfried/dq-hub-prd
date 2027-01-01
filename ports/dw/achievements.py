"""The achievements of Dragon Warrior (global, whatever the adventure; once unlocked, for good; the
RetroAchievements set's moments, the level, every enemy defeated and every item owned, Gwaelin, the Dragonlord, the difficulty,
the challenges and the randomizer modes; and some of the port's own). Their names and descriptions are in the language files
(`achievements.<id>`, `achievements.<id>.desc`); here, what unlocks each one and its points (the hub's DW1N,
hub/bonus.py).

Kept with what the player has seen (progress.py, data/progress.json): `facts` only ever grow, `achievements` {id: time}. Read
by the hub too (hub/progress.py): this module imports nothing of the port.

Kinds:
- ("flag", byte, mask): a flag of the game seen set (byte: "story" StoryFlags, "player" PlayerFlags, "mods" ModsnSpells);
- ("owned", key): an item owned once (progress.ITEM keys: weapon.N, armor.N, shield.N, item.N, herb, key);
- ("level", n): the hero's level reached; ("spells", n): spells known; ("gold", n): gold held at once;
- ("event", name): something done once (progress.py: defeated.<enemy>, excellent, cursed...);
- ("count", what, total): every enemy defeated ("defeated", 40) or every item owned ("owned", 33): incremental; ("events", prefix, total): so many events of that
  prefix, incremental too (progress.py: a town visited "town.<map>", a chest opened "chest.<map>.<x>.<y>");
- ("end", condition): the Dragonlord defeated in an adventure that kept `condition` from its start (game_rules.py).
"""

import base64

ENEMIES = 40
ITEMS = ([f"weapon.{n}" for n in range(1, 8)] + [f"armor.{n}" for n in range(1, 8)] + [f"shield.{n}" for n in range(1, 4)]
         + ["herb", "key"] + [f"item.{n}" for n in range(1, 15)])          # 33: what the hero can hold
TOWNS, CHESTS = (0x03, 0x07, 0x08, 0x09, 0x0A, 0x0B), 31      # Hauksness, Kol, Brecconary, Garinham, Cantlin, Rimuldar; the chests of TreasureTbl

# id, points, kind (in the order of the list shown)
LIST = (
    # --- the quest in its order (the RetroAchievements set's moments) ---
    ("leave_throne", 5, ("flag", "player", 0x08)),
    ("tablet", 5, ("event", "said.103")),                 # (what Erdrick's tablet says: progress.SAID)
    ("fairy_flute", 10, ("owned", "item.5")),
    ("magic_key", 10, ("owned", "key")),
    ("stones", 20, ("owned", "item.12")),
    ("silver_harp", 15, ("owned", "item.10")),
    ("staff", 20, ("owned", "item.13")),
    ("green_dragon", 20, ("flag", "story", 0x40)),
    ("gwaelin_rescued", 20, ("flag", "player", 0x01)),
    ("gwaelin_home", 20, ("flag", "player", 0x02)),
    ("golem", 20, ("flag", "story", 0x02)),
    ("axe_knight", 20, ("event", "axe_knight")),
    ("erdrick_armor", 25, ("owned", "armor.7")),
    ("erdrick_token", 20, ("owned", "item.7")),
    ("rainbow_drop", 25, ("owned", "item.14")),
    ("bridge", 25, ("flag", "mods", 0x08)),
    ("passage", 15, ("flag", "mods", 0x04)),
    ("erdrick_sword", 25, ("owned", "weapon.7")),
    ("dragonlord", 60, ("flag", "story", 0x04)),
    # --- the battles ---
    ("first_victory", 5, ("event", "victory")),
    ("excellent", 10, ("event", "excellent")),
    ("by_a_thread", 30, ("event", "by_a_thread")),    # (a battle won with 1 HP left)
    ("golem_asleep", 10, ("event", "said.f3")),       # (by the fairies' flute)
    ("metal_slime", 15, ("event", "defeated.16")),
    ("cursed", 5, ("event", "cursed")),
    ("uncursed", 10, ("event", "uncursed")),          # (a curse lifted once)
    # --- the levels, the spells ---
    ("level_10", 15, ("level", 10)),
    ("level_20", 25, ("level", 20)),
    ("level_30", 50, ("level", 30)),
    ("all_spells", 30, ("spells", 10)),
    # --- collections ---
    ("treasure_c", 5, ("events", "chest.", 8)),
    ("treasure_b", 10, ("events", "chest.", 16)),
    ("treasure_a", 15, ("events", "chest.", 24)),
    ("treasure_s", 30, ("events", "chest.", CHESTS)),
    ("collector", 60, ("count", "owned", len(ITEMS))),
    ("rich", 20, ("gold", 10000)),
    ("bestiary", 80, ("count", "defeated", ENEMIES)),
    ("towns", 15, ("events", "town.", len(TOWNS))),
    # --- feats: the end reached another way ---
    ("but_thou_must", 5, ("event", "said.b6")),        # (a no to the princess, or to the king)
    ("gwaelin_inn", 10, ("event", "said.8")),         # (a night at the inn with her)
    ("dark_offer", 5, ("event", "said.ca")),          # (the Dragonlord's half of the world taken)
    ("dragonlord_gwaelin", 30, ("event", "dragonlord_gwaelin")),
    ("no_erdrick_sword", 30, ("end", "no_erdrick_sword")),     # (the Dragonlord defeated without Erdrick's Sword in hand)
    ("no_death", 30, ("end", "no_death")),
    ("low_level", 40, ("end", "low_level")),
    ("swift", 30, ("end", "swift")),
    # --- the difficulty: locked from the start of the adventure, at its hardest at the end ---
    ("hard_exp", 20, ("end", "hard_exp")),
    ("hard_gold", 15, ("end", "hard_gold")),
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
    ("ch_permadeath", 40, ("end", "permadeath")),
    ("ch_speedrun", 10, ("end", "speedrun")),
    # --- the randomizer: each mode to the end ---
    ("rd_items", 20, ("end", "rd_items")),
    ("rd_shops", 15, ("end", "rd_shops")),
    ("rd_spells", 15, ("end", "rd_spells")),
    ("rd_enemies", 20, ("end", "rd_enemies")),
    ("rd_bosses", 15, ("end", "rd_bosses")),
    ("rd_musics", 5, ("end", "rd_musics")),
)
# the sections of the list shown: the achievement each one begins with
SECTIONS = {"leave_throne": "story", "first_victory": "battles", "level_10": "levels", "treasure_c": "collection", "but_thou_must": "feats",
            "hard_exp": "difficulty", "ch_no_purchases": "challenges", "rd_items": "randomizer"}
POINTS = {a: p for a, p, _ in LIST}
TOTAL = sum(POINTS.values())
LOW_LEVEL = 20                       # "low_level": the Dragonlord defeated at this level or below
SWIFT = 3 * 3600                     # "swift": within this much play (seconds) since the adventure began


def progress_of(kind, facts):
    """(done, total) of an incremental achievement, else None."""
    if kind[0] in ("level", "spells"):
        return min(facts.get(kind[0], 0), kind[1]), kind[1]
    if kind[0] == "events":
        return min(sum(str(e).startswith(kind[1]) for e in facts.get("events", ())), kind[2]), kind[2]
    if kind[0] != "count":
        return None
    have = facts.get(kind[1], ())
    return min(len(have), kind[2]), kind[2]


def reached(kind, facts):
    """Whether `facts` (the dict kept in progress.json) unlock an achievement of this kind ("end": never from facts)."""
    what = kind[0]
    if what == "flag":
        return bool(facts.get("flags", {}).get(kind[1], 0) & kind[2])
    if what == "owned":
        return kind[1] in facts.get("owned", ())
    if what == "level":
        return facts.get("level", 0) >= kind[1]
    if what == "spells":
        return facts.get("spells", 0) >= kind[1]
    if what == "gold":
        return facts.get("gold", 0) >= kind[1]
    if what == "event":
        return kind[1] in facts.get("events", ())
    if what in ("count", "events"):
        done, total = progress_of(kind, facts)
        return done >= total
    return False


def together(one, other):
    """What two progress.json (progress.py) hold, as one: Dragon Warrior and Dragon Quest are one game, what is done in one is done in the other. Each thing either has, the earliest of its times, the
    highest of its numbers; the rest as in the first."""
    lists = lambda a, b: a + [x for x in b if x not in a] if isinstance(a, list) and isinstance(b, list) else a if isinstance(a, list) else b if isinstance(b, list) else []      # noqa: E731
    both = lambda k, d=dict: [x.get(k) if isinstance(x.get(k), d) else d() for x in (one, other)]      # noqa: E731
    out = {**other, **one}
    for k in ("enemies", "maps", "musics", "sounds", "chests", "doors"):
        out[k] = lists(one.get(k), other.get(k))
    for k in ("achievements", "unearned"):
        a, b = both(k)
        out[k] = {n: min(t for t in (a.get(n), b.get(n)) if isinstance(t, (int, float))) for n in {**a, **b} if any(isinstance(x.get(n), (int, float)) for x in (a, b))}
    out["unearned"] = {n: t for n, t in out["unearned"].items() if n not in out["achievements"]}
    bits = lambda a, b: {k: (a.get(k) if isinstance(a.get(k), int) else 0) | (b.get(k) if isinstance(b.get(k), int) else 0) for k in {**a, **b}}      # noqa: E731
    out["flags"] = bits(*both("flags"))
    a, b = both("facts")
    flags = [x.get("flags") if isinstance(x.get("flags"), dict) else {} for x in (a, b)]
    out["facts"] = {**{k: lists(a.get(k), b.get(k)) for k in ("defeated", "owned", "events")}, **{k: max(x.get(k) if isinstance(x.get(k), int) else 0 for x in (a, b)) for k in ("level", "spells", "gold")}, "flags": bits(*flags)}
    worlds = []
    for x in (one, other):
        try:
            worlds.append(base64.b64decode(x.get("world") or ""))
        except (ValueError, TypeError):
            worlds.append(b"")
    a, b = sorted(worlds, key=len)
    out["world"] = base64.b64encode(bytes(x | y for x, y in zip(a, b)) + b[len(a):]).decode("ascii")
    return out


ERDRICK_SWORD = 7


def ends(rules, weapon=None, speedrun=None):
    """The "end" conditions an adventure meets when its Dragonlord is defeated (`rules`: game_rules.Rules of the adventure;
    `weapon`: the hero's, EqippedItems' top 3 bits; `speedrun`: its Speedrun challenge, Speedrun.state)."""
    met = set()
    if weapon is not None and weapon != ERDRICK_SWORD:
        met.add("no_erdrick_sword")
    d = rules.locked_difficulty()
    if d:
        if d.get("difficulty") == 4:
            met.add("dragon_god")
        if d.get("exp_rate") == 0.5:
            met.add("hard_exp")
        if d.get("gold_rate") == 0.5:
            met.add("hard_gold")
        if d.get("party_damage_rate") == 1.5:
            met.add("hard_party")
        if d.get("enemy_damage_rate") == 0.5:
            met.add("hard_enemies")
        if d.get("encounter_rate") == 1.5:
            met.add("hard_encounters")
    met |= {name for name, state in rules.challenges().items() if state == "on"}
    if speedrun == "on" and not rules.cheated():
        met.add("speedrun")
    met |= {f"rd_{mode}" for mode in rules.randomizer_modes()}
    if not rules.deaths():
        met.add("no_death")
    if rules.level_at_end() and rules.level_at_end() <= LOW_LEVEL:
        met.add("low_level")
    if rules.played() <= SWIFT:
        met.add("swift")
    return met
