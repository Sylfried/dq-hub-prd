"""How often what a battle's action does works against an enemy, or how much of its damage goes through, as the engines of DQ IV, V and VI count it (status::ActionDefence: calc or exec,
getEffect, setupMonster; read by running them, every draw tried): an action has a family (the spells': FAMILIES) and a type (how a resistance counts), a monster a level of resistance to
each family, from 0, none, to 3, the most."""

V = {"mobile/dq4": 4, "mobile/dq5": 5, "mobile/dq6": 6}
# the families of the spells, the same in the three games: their first spell (its action). Frizz, Sizz, Bang, Crack, Woosh, Zap, Whack, Kamikaze, Poof, Dazzle, Fuddle, Snooze, Fizzle,
# Drain Magic, Sap; then what is no spell's: 16 fire breaths, 17 ice breaths...
FAMILIES = {4: (1, 4, 7, 13, 10, 17, 20, 27, 26, 31, 32, 28, 30, 34, 37), 5: (1, 4, 7, 10, 13, 16, 19, 24, 23, 31, 33, 25, 29, 35, 38), 6: (1, 4, 7, 13, 10, 16, 19, 23, 22, 27, 28, 24, 26, 30, 33)}
# a monster's level of resistance to a family: two bits of its row (its table: gallery56.rows, gallery4._stats), its byte, its first bit
BITS = {4: {f: (0x2F + (k - 1) // 4, (k - 1) % 4 * 2) for f, k in enumerate((3, 2, 1, 6, 5, 4, 9, 15, 10, 7, 13, 8, 12, 11, 14, 24, 25, 21, 27, 26, 28, 23, 22))},
        5: {0: (0x2A, 4), 1: (0x2A, 6), 2: (0x2B, 0), 3: (0x2B, 2), 4: (0x2B, 4), 5: (0x2B, 6), 6: (0x2C, 4), 7: (0x2E, 2), 8: (0x2C, 6), 9: (0x2C, 0), 10: (0x2D, 4), 11: (0x31, 0), 12: (0x2D, 2),
            13: (0x2D, 0), 14: (0x2D, 6), 16: (0x30, 4), 17: (0x30, 2), 18: (0x2E, 6), 19: (0x2F, 0), 20: (0x2F, 2), 21: (0x2F, 4), 31: (0x2C, 2), 32: (0x2E, 0)},
        6: {0: (0x2A, 6), 1: (0x2B, 0), 2: (0x2B, 2), 3: (0x2B, 4), 4: (0x2B, 6), 5: (0x2C, 0), 6: (0x2C, 6), 7: (0x2E, 4), 8: (0x2D, 0), 9: (0x2C, 2), 10: (0x2D, 6), 11: (0x31, 2), 12: (0x2D, 4),
            13: (0x2D, 2), 14: (0x2E, 0), 16: (0x30, 6), 17: (0x30, 4), 18: (0x2F, 0), 19: (0x2F, 2), 20: (0x2F, 4), 21: (0x2F, 6), 31: (0x2C, 4), 32: (0x2E, 2), 33: (0x31, 4), 34: (0x31, 6), 35: (0x32, 0)}}
# by its type: how often it works, in percent, by the level of resistance; how much of its damage goes through
OFTEN = {4: {0: (100, 85, 40, 0), 1: (100, 100, 75, 0), 2: (50, 20, 10, 0), 6: (90, 60, 30, 0)},
         5: {0: (100, 80, 33, 0), 1: (100, 100, 66, 0), 2: (100, 75, 25, 10), 6: (100, 75, 66, 50)},
         6: {0: (100, 85, 50, 0), 1: (100, 100, 75, 0), 2: (50, 20, 10, 0)}}
SHARE = {4: {3: (100, 70, 40, 0), 4: (100, 80, 50, 0), 5: (130, 115, 75, 30)}, 5: {3: (100, 80, 33, 0), 4: (100, 100, 66, 0), 5: (100, 75, 25, 10)},
         6: {3: (100, 75, 40, 0), 4: (100, 80, 50, 0), 5: (130, 115, 75, 30), 6: (75, 50, 25, 0)}}
ALWAYS, FIXED = 22, {23: 50, 24: 25, 25: 16.6, 26: 12.5, 27: 75, 28: 37.5, 29: 62.5}      # (the families of DQ V, VI that no resistance changes)


def works(key, row):
    """What an action's row (the table "action") says of it: (its family, {"often" or "share": in percent, by the level of resistance}); (None, {}) nothing resists it."""
    v = V[key]
    family, kind = {4: lambda: (row[0x37], row[0x43] >> 2 & 7), 5: lambda: (row[0x31], row[0x3C] >> 3 & 7), 6: lambda: (row[0x3F], row[0x4E] & 7)}[v]()
    if v == 4:
        kind = kind if 1 <= kind <= 6 else 0
    elif family in FIXED:
        return None, {"often": (FIXED[family],) * 4}
    if family not in BITS[v]:
        return None, {}
    return family, {"share": SHARE[v][kind]} if kind in SHARE[v] else {"often": OFTEN[v].get(kind, (100,) * 4)}


def told(key, row):
    """[What an item's use in a battle depends on, for its sheet: an effect of the hub's texts gl.ifx, its percents] ([]: nothing resists it)."""
    (how, of), = works(key, row)[1].items() or (("", ()),)
    return [[how, list(of)]] if len(set(of)) > 1 else []


def levels(key, row):
    """{a family: a monster's level of resistance to it}, by its row (the table "monster")."""
    return {f: row[at] >> bit & 3 for f, (at, bit) in BITS[V[key]].items()}


# --- what the party's actions do, in numbers (read in the engines and measured there: docs/research.md) ---
WHOLE = 0                                                    # (until the end of the battle)
# an action: how many turns what it does lasts, the least and the most
LASTS = {4: {28: (2, 5), 29: (2, 5), 30: (7, 10), 31: (5, 8), 32: (6, 9), 35: (6, 9), 37: (7, 10), 38: (7, 10), 39: (7, 10), 42: (7, 10), 43: (6, 9), 44: (6, 9), 47: (7, 10), 48: (4, 4), 67: (7, 10), 68: (7, 10)},
         5: {25: (2, 5), 27: (2, 5), 29: (7, 10), 31: (5, 8), 33: (6, 9), 37: (6, 9), 90: (2, 5), 93: (5, 8), 99: (1, 1), 100: (5, 8), 102: (1, 1), 103: (1, 1), **dict.fromkeys((38, 39, 41, 44, 45, 46, 48, 101), WHOLE)},
         6: {24: (2, 5), 25: (2, 5), 26: (7, 10), 27: (5, 8), 28: (6, 9), 31: (7, 10), 76: (1, 1), 77: (1, 1), 78: (1, 1), 82: (1, 1), 83: (1, 1), 85: (1, 1), 89: (6, 9), 92: (2, 5), 95: (5, 8), 97: (5, 8), 98: (1, 2),
             100: (1, 1), 101: (1, 1), 102: (1, 1), 104: (1, 1), **dict.fromkeys((33, 34, 35, 38, 39, 40, 42, 63, 91, 99), WHOLE)}}
# an action: what it does, as an item's effects (gl.ifx.<effect>, its numbers): dazzle: so many blows missed out of so many; def: its defence's change, in percent of what it is without any; atk, next: what its
# damage is multiplied by (next: the next blow's, from, to); level: the damage, so much and so much a level, at most, give or take so many percent; mp: so much damage an MP left; spread: what each enemy
# takes, in percent, when there is one, when there are five...
DOES = {4: {31: [["dazzle", 3, 8]], 37: [["def", -100]], 38: [["def", -50]], 39: [["def", 150]], 42: [["def", 100]], 43: [["breath2"]], 44: [["atk", 2]], 61: [["half"]], 68: [["agi2"]], 109: [["level", 30, 2, 95, 10]],
            127: [["mp", 3]], 134: [["wild", 3, 8]], 137: [["spread", 150, 50]], 140: [["dragons"]], 142: [["metal1"]]},
        5: {31: [["dazzle", 5, 8]], 38: [["def", -100]], 39: [["def", -50]], 41: [["def", 40]], 44: [["def", 20]], 45: [["breath2"]], 46: [["atk", 1.8]], 61: [["half"]], 82: [["crash", 1023]], 94: [["next", 2, 2.5]],
            95: [["next", 2, 2.5]], 100: [["dazzle", 3, 8]]},
        6: {27: [["dazzle", 5, 8]], 33: [["def", -50]], 34: [["def", -25]], 35: [["def", 50]], 38: [["def", 25]], 39: [["breath2"]], 40: [["atk", 2]], 56: [["half"]], 73: [["next", 2, 2.5]], 74: [["next", 2, 2.5]],
            76: [["tenth"]], 97: [["dazzle", 5, 8]], 98: [["dazzle", 5, 8]], 107: [["level", 10, 3, 180, 15]], 108: [["level", 50, 2, 150, 10]], 125: [["undead3"]], 126: [["mp", 2]], 129: [["body", 80]], 130: [["part", 200]],
            131: [["part", 50]], 132: [["hits", 4], ["part", 50]], 133: [["wild", 3, 8]], 134: [["hits", 2], ["part", 75]], 135: [["falls"]], 136: [["spread", 200, 40]], 137: [["part", 80]], 138: [["part", 150], ["recoil1"]],
            139: [["dragons"]], 140: [["undead"]], 141: [["metal1"]], 146: [["flying"]], 147: [["falls"]], 148: [["part", 200]], 155: [["level1", 1, 8]]}}
