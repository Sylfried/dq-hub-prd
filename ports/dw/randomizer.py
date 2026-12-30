"""The randomizer: chosen before a new adventure (the menu's Randomizer page), kept by it (game_rules.py:
its settings and its seed). Its modes:
- enemies: each random encounter draws any enemy (but the Dragonlord's two forms); the story's fights (the axe knight, the green
  dragon, the golem) another one with "bosses", their story going on as if they had been defeated (rules.py);
- items: the chests' contents shuffled among them, or drawn: the important items (QUEST: what the quest needs, and UNIQUE:
  those of one chest only, Erdrick's Sword, the Fighter's Ring, the Death Necklace, Erdrick's Tablet) each in one chest,
  the others drawn among the common ones (COMMON: herbs, keys, torches, wings, the cursed belt, gold); with Safety, the
  quest's stay where they are (the throne room's Magic Key, the Stones of Sunlight, the Silver Harp, the Staff of Rain);
- shops: the weapon and tool shops' lists reversed (the first towns sell what the last ones did; none keeps what it sold, the order nearest the reversed one where each sells another list), or each place drawn among its
  kind, what it did not sell first (one that sold all of its kind: one less), never Erdrick's sword and armor;
- spells: the levels they are learned at drawn (between 2 and 20), their order kept or shuffled;
- musics: each theme of the places and the fights plays in the place of another, the same one until the end (the jingles, the title and
  the ending stay).
The tables are the game's own, changed in the port's copy of the ROM (never the player's file): TreasureTbl, ShopItemsTbl,
BaseStatsTbl and the levels of ChkNewSpell; the same seed gives the same game again (tables(): the chests' and shops', as the
hub's maps show them). In the Japanese version, the chests' and the levels' tables are in the CHR ROM (the PPU's copy is changed:
the game reads them through the PPU).
"""

import random

from . import script, versions
from .progress import INIT_MUSIC, INIT_MUSIC_BANK

# the chests: TreasureTbl ($9DCD, bank 1), 31 entries of 4 bytes (map, x, y, content)
TREASURES, CHESTS = (1, 0x1DCD), 31
HERB, KEY, TORCH, WINGS, RING, BELT, HARP, NECKLACE, SUN, RAIN, ERDRICK_SWORD = 0x02, 0x03, 0x04, 0x06, 0x09, 0x0C, 0x0D, 0x0E, 0x0F, 0x10, 0x11
GOLD, TABLET = (0x12, 0x13, 0x14, 0x15, 0x16), 0x17
NEEDED = QUEST = (SUN, RAIN, HARP)
UNIQUE = (ERDRICK_SWORD, RING, NECKLACE, TABLET)
COMMON = (HERB, KEY, TORCH, WINGS, BELT, *GOLD)
THRONE_KEY = 6                         # (the 7th chest: the throne room's Magic Key, its door's)
# the shops: ShopItemsTbl ($9991, bank 0): 7 weapon and armour shops, then 5 tool shops, each list ended by $FD
SHOPS, SHOP_END, WEAPON_SHOPS = (0, 0x1991), 0xFD, 7
# (the equipment a shop may sell: all but Erdrick's sword and armor, important, never sold: their price 2 in ItemCostTbl;
# the tools: herbs, torches, wings, dragon's scales)
ERDRICK_EQUIPMENT = (0x06, 0x0D)
EQUIPMENT, TOOLS = tuple(x for x in range(17) if x not in ERDRICK_EQUIPMENT), (0x11, 0x13, 0x15, 0x16)
# the spells: BaseStatsTbl ($A0CD, bank 1), 6 bytes a level (its 5th and 6th: the spells known, UB then LB); ChkNewSpell's
# levels ($EAE8...: CMP #level, 10 of them, 4 bytes apart; fixed bank)
STATS, NEW_SPELL_LEVELS = (1, 0x20CD), (3, 0x2AE9)
SPELL_LEVELS = (3, 4, 7, 9, 10, 12, 13, 15, 17, 19)
ENEMIES = tuple(range(0x26))
MODES = ("items", "shops", "spells", "enemies", "bosses", "musics")
# the musics (InitMusicSFX's), by theme: the dungeons' eight levels are one, the fight's beginning and its return too
THEMES = ((0x02,), (0x03,), (0x04,), (0x05,), tuple(range(0x06, 0x0E)), (0x0E, 0x18), (0x0F,))


def new_seed():
    return random.SystemRandom().randrange(1, 1 << 31)


class Randomizer:
    def __init__(self, machine):
        self.machine = machine
        self.settings = {}               # the adventure's ({}: none)
        self.patches = {}                # bank (or "chr") -> {offset: byte}
        self.random = random.Random()
        self.musics = {}                 # music of the game -> the one played instead
        script.chain(machine, INIT_MUSIC, self._music, first=True, bank=INIT_MUSIC_BANK)

    def _music(self, cpu):
        cpu.a = self.musics.get(cpu.a, cpu.a)
        return False

    def set(self, settings):
        """The adventure's randomizer ({} or None: none). -> its patches of the ROM's copy."""
        self.settings = dict(settings or {})
        self.random = random.Random(self.settings.get("seed", 0))
        self.patches = self._patches() if self.settings else {}
        self.musics = musics(self.settings)
        return self.patches

    def apply(self):
        """Writes the patches in the banks as they are (the translation's copy included: apply after it)."""
        mapper, ppu = self.machine.mapper, self.machine.ppu
        for bank, changes in self.patches.items():
            data = bytearray(mapper.chr_rom if bank == "chr" else mapper.prg_banks[bank])
            for offset, value in changes.items():
                data[offset] = value
            if bank == "chr":
                ppu.chr_rom = bytes(data)
            else:
                mapper.prg_banks[bank] = data
        if "chr" not in self.patches and hasattr(mapper, "chr_rom"):
            ppu.chr_rom = mapper.chr_rom                       # (the CNROM's tables as the ROM has them)
        if self.patches:
            mapper.update()

    # --- the enemies: drawn at each fight (rules.py) ---
    def enemy(self, enemy, boss):
        if (boss and self.settings.get("bosses")) or (not boss and self.settings.get("enemies")):
            return random.choice(ENEMIES)
        return enemy

    # --- the tables ---
    def _patches(self):
        machine = self.machine
        r = random.Random(self.settings.get("seed", 0))
        patches = {}

        def put(table, offset, value):
            bank, at = versions.where(machine, table)
            patches.setdefault(bank, {})[at + offset] = value

        if self.settings.get("items") or self.settings.get("shops"):
            table = versions.read(machine, TREASURES, 4 * CHESTS, rom=True)
            contents = [table[4 * i + 3] for i in range(CHESTS)]
            lists = shop_lists(versions.read(machine, SHOPS, 0x80))
            contents, lists = tables(self.settings, contents, lists, r)
            if self.settings.get("items"):
                for i, c in enumerate(contents):
                    put(TREASURES, 4 * i + 3, c)
            if self.settings.get("shops"):
                for k, b in enumerate(b for x in lists for b in x + [SHOP_END]):
                    put(SHOPS, k, b)
        levels = list(SPELL_LEVELS)
        if self.settings.get("spell_levels"):
            levels = sorted(r.sample(range(2, 21), len(SPELL_LEVELS)))
        order = list(range(len(SPELL_LEVELS)))                  # spell n (heal, hurt... hurtmore) learned at levels[order[n]]
        if self.settings.get("spell_order"):
            r.shuffle(order)
        if levels != list(SPELL_LEVELS) or order != list(range(len(SPELL_LEVELS))):
            for level in range(1, 31):
                known = sum(1 << n for n in range(len(SPELL_LEVELS)) if levels[order[n]] <= level)
                put(STATS, 6 * (level - 1) + 4, known >> 8)
                put(STATS, 6 * (level - 1) + 5, known & 0xFF)
            for k, level in enumerate(levels):
                put(NEW_SPELL_LEVELS, 4 * k, level)
        return patches


def shop_lists(table):
    """ShopItemsTbl's lists (its 12 shops, each ended by $FD)."""
    lists, i = [], 0
    while len(lists) < WEAPON_SHOPS + 5:
        end = table[i:].index(SHOP_END)
        lists.append(list(table[i:i + end]))
        i += end + 1
    return lists


def tables(settings, contents, lists, r=None):
    """The chests' contents (TreasureTbl's, in its order) and the shops' lists as a randomizer's settings make them (r: its
    random numbers, from its seed; the items first, then the shops: the port's order). -> (contents, lists)."""
    r = r or random.Random(settings.get("seed", 0))
    contents, lists = list(contents), [list(x) for x in lists]
    if settings.get("items"):
        safe = settings.get("safety", True)
        fixed = {i for i, c in enumerate(contents) if safe and (c in QUEST or i == THRONE_KEY)}
        moving = [i for i in range(len(contents)) if i not in fixed]
        if settings["items"] == 1:                         # shuffled
            drawn = [contents[i] for i in moving]
            r.shuffle(drawn)
        else:                                              # drawn: the important ones once each, the common ones drawn
            kept = {contents[i] for i in fixed}
            drawn = [c for c in (*QUEST, *UNIQUE) if c not in kept][:len(moving)]
            drawn += [r.choice(COMMON) for _ in range(len(moving) - len(drawn))]
            r.shuffle(drawn)
        for i, c in zip(moving, drawn):
            contents[i] = c
    if settings.get("shops"):
        weapons, tools = lists[:WEAPON_SHOPS], lists[WEAPON_SHOPS:]
        if settings["shops"] == 1:                         # reversed, none keeping its own list
            weapons, tools = _reversed(weapons), _reversed(tools)
        else:                                              # each place drawn among its kind, what it did not sell first
            weapons = [_drawn(x, EQUIPMENT, r) for x in weapons]
            tools = [_drawn(x, TOOLS, r) for x in tools]
        lists = weapons + tools
    return contents, lists


def _reversed(lists):
    """The lists in the order nearest the reversed one where no place keeps a list like its own (its items)."""
    import itertools
    n, same = len(lists), lambda a, b: sorted(a) == sorted(b)
    best = None
    for order in itertools.permutations(range(n)):
        if any(same(lists[j], lists[i]) for i, j in enumerate(order)):
            continue
        cost = sum(abs(j - (n - 1 - i)) for i, j in enumerate(order))
        if best is None or cost < best[0]:
            best = (cost, order)
    return [lists[j] for j in best[1]] if best else lists[::-1]


def _drawn(own, kind, r):
    """A shop's list drawn among its kind (as long as its own): what it did not sell first; one that sold all of it: one less."""
    fresh = [x for x in kind if x not in own]
    if not fresh:
        return sorted(r.sample(own, len(own) - 1))
    take = r.sample(fresh, min(len(own), len(fresh)))
    return sorted(take + r.sample(own, len(own) - len(take)))


def musics(settings):
    """{music of the game: the one played instead} ({}: "Musics" unchanged)."""
    if not settings.get("musics"):
        return {}
    themes = list(THEMES)
    random.Random(f"musics {settings.get('seed', 0)}").shuffle(themes)
    return {n: other[0] for theme, other in zip(themes, themes[1:] + themes[:1]) for n in theme}


def modes(settings):
    """The modes a randomizer's settings play (achievements)."""
    s = settings or {}
    return {m for m, on in (("enemies", s.get("enemies")), ("bosses", s.get("bosses")), ("items", s.get("items")),
                            ("shops", s.get("shops")), ("spells", s.get("spell_levels") or s.get("spell_order")), ("musics", s.get("musics"))) if on}
