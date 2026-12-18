"""The cheats done once, from the menu's Cheats page: HP, MP or both restored; experience, levels or gold
added; an item put in the bag; the next random encounter against a chosen enemy (rules.py brings it). The ones that last are
rules.py's. A level or experience added is taken by the game's own LoadStats (its level, stats and spells), run the next time
the hero waits for the player on the map (GameEngineLoop's CheckInputs), as the game does after a battle.
"""

from . import script, versions

HIT_POINTS, MAGIC_POINTS, MAX_HP, MAX_MP, LEVEL = 0xC5, 0xC6, 0xCA, 0xCB, 0xC7
EXP, GOLD, KEYS, HERBS, BAG = 0xBA, 0xBC, 0xBF, 0xC0, 0xC1         # (BAG: InventorySlot12-78, an item a nibble)
LEVEL_UP_TABLE, MAX_LEVEL = (3, 0x335B), 30                        # LevelUpTbl ($F35B, fixed bank): the experience of each level, 2 bytes
CHECK_INPUTS, LOAD_STATS = 0xCA9F, 0xF050
MAX_KEYS = MAX_HERBS = 6
AMOUNTS = (10, 100, 1000, 10000)
LEVELS = (1, 5, 10, 29)
ITEMS = tuple(range(1, 15))           # ITM_TORCH ... ITM_RNBW_DROP (the bag's items; herbs and keys: "herb", "key")
ENEMIES = tuple(range(0x26))          # every enemy but the Dragonlord's two forms (his fight ends the game)


class Cheats:
    def __init__(self, machine, rules):
        self.machine, self.rules = machine, rules
        self.load_stats = False           # the game's LoadStats to run when the hero next waits on the map
        script.chain(machine, CHECK_INPUTS, self._waiting)

    def _word(self, address):
        ram = self.machine.ram
        return ram[address] | (ram[address + 1] << 8)

    def _set_word(self, address, value):
        value = max(0, min(0xFFFF, value))
        self.machine.ram[address], self.machine.ram[address + 1] = value & 0xFF, value >> 8

    def heal(self, hp=True, mp=True):
        ram = self.machine.ram
        if hp and ram[HIT_POINTS]:
            ram[HIT_POINTS] = ram[MAX_HP]
        if mp:
            ram[MAGIC_POINTS] = ram[MAX_MP]

    def add_gold(self, amount):
        self._set_word(GOLD, self._word(GOLD) + amount)

    def add_exp(self, amount):
        self._set_word(EXP, self._word(EXP) + amount)
        self.load_stats = True

    def level_exp(self, level):
        """The experience the game asks for `level` (LevelUpTbl)."""
        level = max(1, min(MAX_LEVEL, level))
        table = versions.read(self.machine, LEVEL_UP_TABLE, 2 * MAX_LEVEL)
        return table[2 * (level - 1)] | (table[2 * level - 1] << 8)

    def add_levels(self, count):
        level = min(MAX_LEVEL, self.machine.ram[LEVEL] + count)
        self._set_word(EXP, max(self._word(EXP), self.level_exp(level)))
        self.load_stats = True

    def add_item(self, item):
        """`item`: 1-14 (the bag's), "herb" or "key". False when there is no room."""
        ram = self.machine.ram
        if item in ("herb", "key"):
            address, most = (HERBS, MAX_HERBS) if item == "herb" else (KEYS, MAX_KEYS)
            if ram[address] >= most:
                return False
            ram[address] += 1
            return True
        for i in range(4):
            if not ram[BAG + i] & 0x0F:
                ram[BAG + i] |= item
                return True
            if not ram[BAG + i] & 0xF0:
                ram[BAG + i] |= item << 4
                return True
        return False

    def force_battle(self, enemy):
        self.rules.forced = enemy

    def _waiting(self, cpu):
        if not self.load_stats:
            return False
        self.load_stats = False
        return script.Routine().call(LOAD_STATS).jump(CHECK_INPUTS).run(self.machine, script.SHORT)
