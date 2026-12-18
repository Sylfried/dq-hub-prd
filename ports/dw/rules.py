"""Rules of the game the player may change (as in the dq456 port): the difficulty (its level, the experience and gold a won battle
gives, the damage the hero and the enemies take, random encounters and their rate, HP and MP restored on level up or after a
battle), the cheats that last, the challenges of the adventure. Each is a hook on the game's own code (fixed bank; Dragon Warrior
(USA), PRG0; names of the community disassembly; see the hooks listed in CLAUDE.md). With every setting at Normal, no cheat and no challenge,
the game runs exactly as the original.
"""

import random

from . import script, versions

# Random encounters: at each step the game checks ChkFight2: AND RandNumUB / BEQ DoRandomFight / RTS, A holding the chance's mask (a
# fight when RandNumUB & mask is 0: 1 in 16, 1 in 8 on sand, 1 in 32 on some squares; on the overworld, DoRandomFight then lets one
# fight in 2 or 4 go). The rate is applied there: a fight cancelled (to the RTS) or one more started (to DoRandomFight).
CHK_FIGHT, NO_FIGHT, DO_RANDOM_FIGHT = 0xCDFD, 0xCE01, 0xCE7C
RAND_NUM = 0x95
# A won battle: the experience then the gold are put in $00-$01, shown ("Thy experience increases by...") and added (only their
# lower byte: the game's amounts are under 256). The amount is multiplied before it is shown; when it is not the game's, the port
# adds it whole (at most 65535) and goes on after the game's addition.
AMOUNT = 0x00
EXP_SHOWN, EXP_ADDED, AFTER_EXP = 0xEA13, 0xEA17, 0xEA2A
GOLD_SHOWN, GOLD_ADDED, AFTER_GOLD = 0xEA4C, 0xEA50, 0xEA63
EXP, GOLD = 0xBA, 0xBC
# Level up (DoLevelUp, after LoadStats has given the new maximums); the end of a battle (ExitFight: won, fled, the enemy fled).
DO_LEVEL_UP, EXIT_FIGHT = 0xEA90, 0xEE54
HIT_POINTS, MAGIC_POINTS, MAX_HP, MAX_MP = 0xC5, 0xC6, 0xCA, 0xCB
EQUIPMENT, PLAYER_FLAGS, EN_NUMBER, MAP_NUMBER = 0xBE, 0xDF, 0xE0, 0x45
WEAPONS, ARMOUR = 0xE0, 0x1F                      # EqippedItems: %WWWAAASS
PLR_ASLEEP, PLR_STOPSPELL = 0x80, 0x10
# Damage: the hero's (PlayerHit, $00 = the damage), the enemy's (SetEnDmg1 / SetSpellDmg, A = the damage; then the enemy may dodge
# a blow, PlyrHitEn: it cannot), the hero's blow missed or not (ChkPlyrMiss), the excellent move's draw (after the Dragonlord's
# check, to the move itself), the enemy's turn (StartEnemyTurn, the player's: StartPlayerTurn), the hero asleep or stopspelled.
PLAYER_HIT, SET_EN_DMG, SET_SPELL_DMG, PLYR_HIT_EN = 0xED20, 0xE664, 0xE694, 0xE69A
CHK_PLYR_MISS, EXCELLENT_CHECK, EXCELLENT_MOVE = 0xE651, 0xE615, 0xE628
START_ENEMY_TURN, START_PLAYER_TURN, ASLEEP_CHECK, STOPSPELL_CHECK = 0xEB1B, 0xE5CE, 0xE5D2, 0xE713
# Fights: a random one (ReadyFight, A = the enemy), the fixed ones of the story (the axe knight, the green dragon, the golem: A),
# an enemy defeated (EnemyDefeated: EnNumber read for the story's flags).
RANDOM_FIGHT, BOSS_FIGHTS, ENEMY_DEFEATED = 0xCF46, (0xCD65, 0xCD82, 0xCD9F), 0xE96B
DRAGONLORD2 = 0x27
# Challenges: where the game takes a purchase (the item chosen, before its price is checked), a spell (on the map: DoSpell; in a
# battle: the spell chosen), an item (A = its INV_ number); what it answers when the gold is short. Refused: the cursed music
# (PlayCursedMusic), the map's or the battle's music again, the game's own answer.
WEAPON_SHOP, WEAPON_NO_MONEY = 0xD589, 0xD660     # (X = the item * 2: weapons 0-6, armour 7-13, shields 14-16)
TOOL_SHOP, TOOL_NO_MONEY = 0xD6DB, 0xD6EC
KEY_SHOP, KEY_NO_MONEY = 0xD818, 0xD827
FAIRY_SHOP, FAIRY_NO_MONEY = 0xD85C, 0xD86B
FIELD_SPELL, BATTLE_SPELL, FIELD_ITEM, BATTLE_ITEM = 0xDA11, 0xE6ED, 0xDC3B, 0xE7D6
INV_KEY, INV_DROP = 0x03, 0x11                    # (the doors' keys and the rainbow drop: the quest needs them)
CANNOT_USE_SPELL, NOTHING_HAPPENED = 0x31, 0x33   # TextBlock4: "<hero> cannot yet use the spell.", "But nothing happened."
RESUME_MUSIC_TABLE = (0, 0x31AE)                  # ResumeMusicTbl ($B1AE, bank 0), by map
REG_FIGHT_MUSIC, END_BOSS_MUSIC = 0x18, 0x0F
# The hero dead: DeathText, after "Thou art dead" and a button.
DEATH = 0xEDCB


class Rules:
    def __init__(self, machine, settings, game_rules=None):
        """`settings`: the port's settings (their "game" and "cheats" sections are read at each use); `game_rules`: the
        adventure's (game_rules.Rules: its challenges)."""
        self.machine, self.settings, self.game_rules = machine, settings, game_rules
        self.random = random.Random()
        self.forced = None                # an enemy the next random encounter brings (a cheat)
        self.enemy_choice = None          # the randomizer: function(enemy, boss) -> enemy
        self.boss = None                  # the story's enemy a randomized fight replaced (its flags when defeated)
        self.dead = False                 # the hero died with the permadeath challenge: the window ends the adventure
        self.floors = {}                  # what a lasting cheat keeps from decreasing: HP, MP, gold
        self.snapshot = None              # a battle replayed (history.py): its challenges as they were; no death noted
        hook = lambda address, f: script.chain(machine, address, f)          # noqa: E731
        hook(CHK_FIGHT, self._chance_of_fight)
        hook(EXP_SHOWN, lambda cpu: self._multiply("exp_rate"))
        hook(EXP_ADDED, lambda cpu: self._add("exp_rate", EXP, AFTER_EXP, cpu))
        hook(GOLD_SHOWN, lambda cpu: self._multiply("gold_rate"))
        hook(GOLD_ADDED, lambda cpu: self._add("gold_rate", GOLD, AFTER_GOLD, cpu))
        hook(DO_LEVEL_UP, self._level_up)
        hook(EXIT_FIGHT, self._battle_end)
        hook(PLAYER_HIT, self._player_hit)
        hook(SET_EN_DMG, lambda cpu: self._enemy_hit(cpu, True))
        hook(SET_SPELL_DMG, lambda cpu: self._enemy_hit(cpu, False))
        hook(CHK_PLYR_MISS, self._no_miss)
        hook(EXCELLENT_CHECK, self._excellent)
        hook(START_ENEMY_TURN, self._enemy_turn)
        hook(ASLEEP_CHECK, lambda cpu: self._immune(PLR_ASLEEP))
        hook(STOPSPELL_CHECK, lambda cpu: self._immune(PLR_STOPSPELL))
        script.chain(machine, RANDOM_FIGHT, self._random_fight, first=True)   # (before what notes the enemy met)
        for address in BOSS_FIGHTS:
            script.chain(machine, address, self._boss_fight, first=True)
        hook(ENEMY_DEFEATED, self._defeated)
        hook(WEAPON_SHOP, self._weapon_shop)
        hook(TOOL_SHOP, lambda cpu: self._shop(TOOL_NO_MONEY))
        hook(KEY_SHOP, lambda cpu: self._shop(KEY_NO_MONEY))
        hook(FAIRY_SHOP, lambda cpu: self._shop(FAIRY_NO_MONEY))
        hook(FIELD_SPELL, self._field_spell)
        hook(BATTLE_SPELL, self._battle_spell)
        hook(FIELD_ITEM, lambda cpu: self._item(cpu, False))
        hook(BATTLE_ITEM, lambda cpu: self._item(cpu, True))
        hook(DEATH, self._death)

    def _game(self, name):
        return self.settings["game"][name]

    def _cheat(self, name):
        return self.settings["cheats"][name]

    def _challenge(self, name):
        if self.snapshot is not None:
            return name in self.snapshot.get("challenges", ())
        return bool(self.game_rules and self.game_rules.challenge_on(name))

    # --- random encounters ---
    def _chance_of_fight(self, cpu):
        if not self._game("encounters"):
            cpu.pc = NO_FIGHT
            return True
        rate = self._game("encounter_rate")
        if rate == 1:
            return False
        chance = 1 / (cpu.a + 1)
        fight = not self.machine.ram[RAND_NUM] & cpu.a
        if fight and rate < 1 and self.random.random() >= rate:
            cpu.pc = NO_FIGHT
            return True
        if not fight and rate > 1 and self.random.random() < chance * (rate - 1) / (1 - chance):
            cpu.pc = DO_RANDOM_FIGHT
            return True
        return False

    def _random_fight(self, cpu):
        self.boss = None
        if self.forced is not None:
            cpu.a, self.forced = self.forced, None
        elif self.enemy_choice:
            cpu.a = self.enemy_choice(cpu.a, False)
        return False

    def _boss_fight(self, cpu):
        self.boss = None
        if self.enemy_choice:
            enemy = self.enemy_choice(cpu.a, True)
            if enemy != cpu.a:
                self.boss, cpu.a = cpu.a, enemy
        return False

    def _defeated(self, cpu):
        if self.boss is not None:                         # (the story goes on as if the boss itself was defeated)
            self.machine.ram[EN_NUMBER], self.boss = self.boss, None
        return False

    # --- rewards ---
    def _amount(self):
        ram = self.machine.ram
        return ram[AMOUNT] | (ram[AMOUNT + 1] << 8)

    def _multiply(self, name):
        rate = self._game(name)
        if rate != 1:
            amount = min(0xFFFF, int(self._amount() * rate + 0.5))
            self.machine.ram[AMOUNT], self.machine.ram[AMOUNT + 1] = amount & 0xFF, amount >> 8
        return False

    def _add(self, name, total_address, after, cpu):
        if self._game(name) == 1:
            return False                                # (the game's own addition)
        ram = self.machine.ram
        total = min(0xFFFF, ram[total_address] + (ram[total_address + 1] << 8) + self._amount())
        ram[total_address], ram[total_address + 1] = total & 0xFF, total >> 8
        cpu.pc = after
        return True

    # --- HP and MP restored ---
    def _heal(self):
        ram = self.machine.ram
        ram[HIT_POINTS], ram[MAGIC_POINTS] = ram[MAX_HP], ram[MAX_MP]

    def _level_up(self, cpu):
        if self._game("level_up_heal"):
            self._heal()
        return False

    def _battle_end(self, cpu):
        if self._game("battle_end_heal") and self.machine.ram[HIT_POINTS]:
            self._heal()
        return False

    # --- damage ---
    @staticmethod
    def _scaled(damage, rate):
        return damage if rate == 1 or not damage else min(0xFF, max(1, int(damage * rate + 0.5)))

    def _player_hit(self, cpu):
        ram = self.machine.ram
        ram[AMOUNT] = 0 if self._cheat("infinite_hp") else self._scaled(ram[AMOUNT], self._game("party_damage_rate"))
        return False

    def _enemy_hit(self, cpu, blow):
        if self._cheat("one_shot"):
            ram = self.machine.ram
            ram[AMOUNT], ram[AMOUNT + 1] = 0xFF, 0
            cpu.pc = PLYR_HIT_EN                          # (no dodge)
            return True
        cpu.a = self._scaled(cpu.a, self._game("enemy_damage_rate"))
        return False

    def _no_miss(self, cpu):
        if self._cheat("one_shot"):
            cpu.a = 0xFF
            cpu.pc = SET_EN_DMG
            return True
        return False

    def _excellent(self, cpu):
        if self._cheat("always_excellent"):
            cpu.pc = EXCELLENT_MOVE
            return True
        return False

    def _enemy_turn(self, cpu):
        if self._cheat("enemies_frozen"):
            cpu.pc = START_PLAYER_TURN
            return True
        return False

    def _immune(self, flag):
        if self._cheat("immune"):
            self.machine.ram[PLAYER_FLAGS] &= ~flag & 0xFF
        return False

    # --- the cheats that last, the challenges' equipment: after each frame ---
    def frame(self):
        ram = self.machine.ram
        for name, addresses in (("infinite_hp", (HIT_POINTS,)), ("infinite_mp", (MAGIC_POINTS,)), ("keep_gold", (GOLD, GOLD + 1))):
            value = sum(ram[a] << (8 * i) for i, a in enumerate(addresses))
            if not self._cheat(name):
                self.floors.pop(name, None)
                continue
            floor = self.floors.get(name)
            if floor is not None and value < floor and (name != "infinite_hp" or value):
                for i, a in enumerate(addresses):
                    ram[a] = (floor >> (8 * i)) & 0xFF
                value = floor
            self.floors[name] = value
        if self._challenge("no_weapons"):
            ram[EQUIPMENT] &= ~WEAPONS & 0xFF
        if self._challenge("no_armor"):
            ram[EQUIPMENT] &= ~ARMOUR & 0xFF

    # --- the challenges' refusals ---
    def _map_music(self):
        return versions.read(self.machine, RESUME_MUSIC_TABLE, 0x100)[self.machine.ram[MAP_NUMBER]]

    def _refuse(self, then, music=None, before=()):
        routine = script.Routine().jingle_cursed().sound(self._map_music() if music is None else music)
        for step in before:
            step(routine)
        return routine.jump(then).run(self.machine)

    def _weapon_shop(self, cpu):
        item = cpu.x // 2
        if self._challenge("no_purchases") or (item < 7 and self._challenge("no_weapons")) or (item >= 7 and self._challenge("no_armor")):
            return self._refuse(WEAPON_NO_MONEY)
        return False

    def _shop(self, no_money):
        return self._refuse(no_money) if self._challenge("no_purchases") else False

    def _battle_music(self):
        return END_BOSS_MUSIC if self.machine.ram[EN_NUMBER] == DRAGONLORD2 else REG_FIGHT_MUSIC

    def _field_spell(self, cpu):
        if not self._challenge("no_magic"):
            return False
        return self._refuse(script.RESUME_GAME_PLAY, before=(lambda r: r.window(), lambda r: r.dialog(CANNOT_USE_SPELL)))

    def _battle_spell(self, cpu):
        if not self._challenge("no_magic"):
            return False
        return self._refuse(START_PLAYER_TURN, self._battle_music(), before=(lambda r: r.dialog(CANNOT_USE_SPELL),))

    def _item(self, cpu, battle):
        if not self._challenge("no_items") or cpu.a in (INV_KEY, INV_DROP):
            return False
        if battle:
            return self._refuse(START_PLAYER_TURN, self._battle_music(), before=(lambda r: r.dialog(NOTHING_HAPPENED),))
        return self._refuse(script.RESUME_GAME_PLAY, before=(lambda r: r.window(), lambda r: r.dialog(NOTHING_HAPPENED)))

    def _death(self, cpu):
        if self.snapshot is not None:
            return False
        if self.game_rules:
            self.game_rules.died()
        if self._challenge("permadeath"):
            self.dead = True
        return False
