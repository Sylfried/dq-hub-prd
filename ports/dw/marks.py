"""What the port shows over the enemy of a battle: the Difficulty page's options, as the dq456 port's. How well the spell, the item or
the blow looked at works on it ("Effectiveness of actions"; "Enemies' status": what puts it to sleep or takes its spells), an icon for
each state it is in ("Enemies' status"), a gauge of what is left of its hit points, from orange to red under half of them
("Enemies' HP"). In NES pixels, over the game's picture; nothing in a battle replayed.

The numbers are the game's own: the enemy's stats are copied at the bottom of the stack page as a battle begins (EnBaseAtt...), and a
spell fails when a number drawn from 0 to 15 is under the enemy's resistance (ChkSpellFail).
shortcut: a savestate loaded in the middle of a battle: the gauge's whole is the hit points left then, noted by none; when a savestate
keeps them.
"""

import numpy as np

from . import script
from .core.ppu import NES_COLOURS
from .language import tr
from .menu_view import Canvas
from .wide import HEIGHT, TOP, WIDTH

INIT_FIGHT, EXIT_FIGHT, ENEMY_DEFEATED, DEATH, TURNS = 0xE4DF, 0xEE54, 0xE96B, 0xEDCB, (0xE5CE, 0xEB1B)     # (TURNS: StartPlayerTurn, StartEnemyTurn)
PLAYER_FLAGS, ENEMY, ENEMY_HP, ATTACK, SPELLS, MORE_SPELLS = 0xDF, 0xE0, 0xE2, 0xCC, 0xCE, 0xCF
HERBS, KEYS, BAG = 0xC0, 0xBF, slice(0xC1, 0xC5)       # (the bag: an item in each half of a byte, the low one first)
STATS = 0x100                                          # the enemy's: attack, defence, hit points, spells, its resistances to SLEEP and STOPSPELL, to HURT (and its dodge)
STATES = {"asleep": 0x40, "fizzled": 0x20}             # (PlayerFlags)
RESISTS = {1: (5, 4), 2: (4, 4), 4: (4, 0), 9: (5, 4)}      # HURT, SLEEP, STOPSPELL, HURTMORE: the byte of the stats that holds the enemy's resistance, its lowest bit
GIVES_STATE = (2, 4)
COMMANDS, SPELL_LIST, ITEM_LIST = 4, 6, 7              # the windows of a battle
FLUTE, GOLEM = 5, 0x18                                 # (the fairy flute puts the golem to sleep, and it alone)
VERY, WELL = 90, 50                                    # % of the draws that succeed: "very effective", "effective" from there
WORDS = {"very": ("difficulty.works_very_well", 0x38), "well": ("difficulty.works_well", 0x30), "little": ("difficulty.works_little", 0x31),
         "not": ("difficulty.works_not", 0x26)}
SCENE, FLOOR, LEFT, LEFT_JP = 136, 144, 84, 100        # the middle of the enemy's picture, the line under it, where the hero's window leaves its top free
GAUGE = 40
ORANGE, RED, HALF = NES_COLOURS[0x27], NES_COLOURS[0x16], 0.5
DROP = (".......b.", "......bb.", "......bbb", ".....bbbb", "....bbbbbb", "...bbbbbbb", "...bwbbbbbb", "..bwwbbbbbb", "..bwbbbbbbbb", "..bbbbbbbbbb", "..bbbbbbbbbb",
        "...bbbbbbbb", "....bbbbbb", ".....bbbb")


def _outlined(picture):
    """A shape in a black line."""
    on = picture[..., 3] > 0
    near = np.zeros_like(on)
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            near |= np.roll(np.roll(on, dy, 0), dx, 1)
    picture[near & ~on] = (0, 0, 0, 255)
    return picture


def _icon(state):
    """The icon of a state, 16 x 16: three Z; a drop of magic crossed out."""
    picture = np.zeros((16, 16, 4), dtype=np.uint8)
    if state == "asleep":
        for x, y, n in ((1, 8, 7), (8, 4, 5), (12, 1, 3)):
            for i in range(n):
                picture[(y, y + n - 1 - i, y + n - 1), (x + i, x + i, x + i)] = 255
        return _outlined(picture)
    for y, row in enumerate(DROP, 1):
        for x, c in enumerate(row, 1):
            if c != ".":
                picture[y, x] = (*NES_COLOURS[0x30 if c == "w" else 0x21], 255)
    for i in range(9):
        for x in (3 + i, 4 + i, 12 - i, 11 - i):
            picture[5 + i, x] = (*RED, 255)
    return _outlined(picture)


class Marks:
    def __init__(self, window):
        self.window, self.machine = window, window.machine
        self.icons = {state: _icon(state) for state in STATES}
        self.reset()
        chain = lambda address, hook: script.chain(self.machine, address, hook)          # noqa: E731
        chain(INIT_FIGHT, lambda cpu: self.reset())
        for address in TURNS:
            chain(address, self._turn)
        chain(ENEMY_DEFEATED, self._defeated)
        for address in (EXIT_FIGHT, DEATH):
            chain(address, lambda cpu: self.reset())

    def reset(self):
        """No battle."""
        self.full, self.left, self.beaten = 0, 0.0, False          # the gauge's whole, what it shows, the enemy just beaten
        self.drawn = None                                          # (what the last picture shows, the picture)

    def _turn(self, cpu):
        hp = self.machine.ram[ENEMY_HP]
        if not self.full:
            self.left = hp
        self.full = max(self.full, hp)
        return False

    def _defeated(self, cpu):
        self.beaten = True
        return False

    def works(self, action):
        """How well a spell (its number), a blow ("blow") or the fairy flute ("flute") works on the enemy: "very", "well", "little", "not"; None: not aimed at it."""
        ram = self.machine.ram
        if action == "flute":
            return "very" if ram[ENEMY] == GOLEM else "not"
        if action == "blow":                                       # (the game's formula: under an eighth of the attack, a scratch)
            return "little" if ram[ATTACK] - ram[STATS + 1] // 2 <= ram[ATTACK] // 8 else "well"
        if action not in RESISTS:
            return None
        at, bit = RESISTS[action]
        often = (16 - (ram[STATS + at] >> bit & 0x0F)) * 100 / 16
        return "very" if often >= VERY else "well" if often >= WELL else "little" if often else "not"

    def looked_at(self):
        """(the action the player looks at (`works`), the left edge of the list open or None)."""
        ram, chosen = self.machine.ram, self.window.pointer.chosen()
        if not chosen:
            return None, None
        window, column, row, left = chosen
        if window == COMMANDS:
            return "blow" if (column, row) == (0, 0) else None, None
        if window == SPELL_LIST:
            known = [n for n in range(8) if ram[SPELLS] >> n & 1] + [8 + n for n in range(2) if ram[MORE_SPELLS] >> n & 1]
            return known[row] if row < len(known) else None, left
        if window == ITEM_LIST:
            items = [None] * (bool(ram[HERBS]) + bool(ram[KEYS])) + [n for b in ram[BAG] for n in (b & 0x0F, b >> 4) if n]
            return "flute" if row < len(items) and items[row] == FLUTE else None, left
        return None, None

    def picture(self):
        """What is shown now, over the NES picture's clean part: RGBA (224, 256, 4), the same one while nothing changes; None: nothing."""
        rules, ram = self.window.settings["game"], self.machine.ram
        if not self.full or self.window.replay is not None:
            return None
        hp = 0 if self.beaten or ram[ENEMY_HP] > ram[STATS + 2] else min(ram[ENEMY_HP], self.full)      # (a last blow takes more than it has: the byte goes round)
        step = self.full / GAUGE
        self.left = max(hp, self.left - step) if self.left > hp else min(hp, self.left + step)
        if self.beaten and self.left <= 0:
            return None
        action, edge = self.looked_at()
        shown = action is not None and (rules["show_effect"] or (rules["show_state"] and (action in GIVES_STATE or action == "flute")))
        works = self.works(action) if shown else None
        if action == "blow" and works == "well":                    # (only looked at: what is out of the ordinary)
            works = None
        gauge = max(self.left > 0, round(self.left * GAUGE / self.full)) if rules["show_hp"] else None
        states = tuple(s for s, bit in STATES.items() if ram[PLAYER_FLAGS] & bit) if rules["show_state"] and not self.beaten else ()
        what = gauge, states, works, edge, tr(WORDS[works][0]) if works else ""
        if self.drawn is None or self.drawn[0] != what:
            self.drawn = what, self._draw(*what) if gauge is not None or states or works else None
        return self.drawn[1]

    def _draw(self, gauge, states, works, edge, word):
        out = np.zeros((HEIGHT, WIDTH, 4), dtype=np.uint8)
        left = LEFT_JP if self.window.japanese else LEFT
        for i, state in enumerate(states):
            x, y = left + 17 * i, 68 - TOP
            out[y:y + 16, x:x + 16] = self.icons[state]
        if gauge is not None:                                      # (under the enemy; a list open over its right half: in what is left of the picture)
            x, y = ((left + edge) // 2 if edge else SCENE) - GAUGE // 2 - 2, (FLOOR - 24 if works else FLOOR) - 8 - TOP
            out[y:y + 7, x:x + GAUGE + 4] = (0, 0, 0, 255)
            out[y + 1:y + 6, x + 1:x + GAUGE + 3] = (*NES_COLOURS[0x30], 255)
            out[y + 2:y + 5, x + 2:x + GAUGE + 2] = (0, 0, 0, 255)
            share = gauge / GAUGE
            colour = NES_COLOURS[0x2C] if share > HALF else tuple(round(r + (o - r) * share / HALF) for r, o in zip(RED, ORANGE))
            out[y + 2:y + 5, x + 2:x + 2 + gauge] = (*colour, 255)
        if works:                                                  # (a window of the game's, against the list and the text)
            font = self.window.overlay.font
            word = font.prepare(word)
            canvas = Canvas(font, len(word) + 2, 3)
            canvas.window(0, 0, len(word) + 2, 3)
            canvas.text(1, 1, word, (*NES_COLOURS[WORDS[works][1]], 255))
            wide = canvas.pixels.shape[1]
            x, y = max(0, edge - wide if edge else SCENE - wide // 2), FLOOR - 24 - TOP
            out[y:y + 24, x:x + wide] = canvas.pixels
        return out
