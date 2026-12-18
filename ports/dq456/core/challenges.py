"""Challenges of Dragon Quest IV (the Dragon Warrior port's and some of its own), taken for a new game (persistence/game_rules.py: CHALLENGES; one can be given
up, never taken again). The window gives the game's challenges on (`set`).

- "No purchases": when an item is bought (MaterielMenu_SHOP_WHOSE::haveMaxCheck, once the one who carries it is chosen), the party's gold is seen as 0: the game's own
  "not enough money" (the shopkeeper's message, back to the shop's first menu, as the game does): nothing is bought; selling stays.
- "No weapons", "No armour": UseItem::isEquipEnable answers no for a weapon (the item's equipment kind, + 0x1a: 1) or an armour, shield or helmet (2), for everyone; what a
  member wears of them is taken off after each step outside battle (HaveStatusInfo::resetEquipment, the game's own, its stats with it); the shops refuse to sell them as
  "No purchases" does.
- "No items": an item used (UseItem::execUse in the field, execBattleUse in a battle) takes the action of the items that do nothing there (a weapon's: the game's own
  "But nothing happens.", the item kept); the important items (+ 0x1d bit 4: those the game refuses to discard) stay usable, as the Dragon Warrior port keeps its keys.
- "No magic": the spells (the actions a Stopspell blocks: UseAction::isMahoton) are refused when chosen, with the game's own "The party cannot cast this spell at the
  moment." (in a battle, what the game says for a spell it cannot cast there: BattleMenu_MAGIC::useMagic; in the field, in place of its "Not enough MP!":
  TownMenu_MAGIC_ROOT::judgeMagic); the members the game controls do not choose them (AutoAction::validAction, as under a Stopspell), and one cast anyway (confused)
  fails as under a Stopspell (BaseAction::checkMahoton); the menu's "Heal all", which casts the healing spells (PartyStatus::recoveryForMantan,
  destroyPoisonForMantan), heals no one: the game's "But nothing happens.", as when no one can cast them. The abilities that are not spells stay.
- "Permadeath": when the party is wiped out (Global::endBattle with its argument 1), `wiped` is set: the window ends the adventure (its logs and savestates erased, the
  title screen); savestates are not loaded.
- "No church services": in a church's menu (MaterielMenu_CHURCH_ROOT::commandUpdate), resurrection, cure of poison and lifting of curses do what "Leave" does (the
  priest's farewell); the confession (saving) and the next level stay.
- "No bank": in a bank's menu (MaterielMenu_BANK_ROOT::menuUpdate), depositing or withdrawing does what Cancel does (the banker's "changed your mind?").
- "The party falls with its leader": in a battle, when the main character falls (the hero; before chapter 5 Ragnar, Alena, Torneko, Meena or Maya), every member
  falls (HaveStatusInfo::setDeath): the game's own wipe-out follows.
Instructions checked, otherwise that challenge has no effect (Engine._record_missing)."""
import struct

import unicorn

from ports.dq456.core.cheats import (ITEM_DATA, ITEM_ROW, HAVE_STATUS, HAVE_STATUS_INFO, HP, ACTIONS)

EQUIP_KIND = 0x1a                                      # itemData_ + item * 0x20 + 0x1a: 0 not worn, 1 weapon, 2 armour / shield / helmet, 3-6 accessories
WEAPON, ARMOUR = 1, 2
IS_EQUIP_ENABLE = '_ZN6status7UseItem13isEquipEnableE7JobTypeii'          # (w1: the item)
INVENTORY, SLOTS, SLOT = 0x78, 0x10, 4                 # HaveStatusInfo + 0x78: its items (BaseHaveItem: + 8 the slots, 4 bytes each: item, worn; + 0x10 their number)
RESET_EQUIPMENT, SET_DEATH = '_ZN6status14HaveStatusInfo14resetEquipmentEi', '_ZN6status14HaveStatusInfo8setDeathEv'
BUY = ('_ZN23MaterielMenu_SHOP_WHOSE12haveMaxCheckEv', 0x50, 0x6b0002df, 0x20)          # cmp w22, w0 (the party's gold, the price of the row bought; SHOP_WHOSE + 0x20: that row)
SHOP = ('_ZN25MaterielMenu_SHOP_MANAGER12getSingletonEv', 0xc)          # MaterielMenu_SHOP_MANAGER + 0xc + row * 4: the item of a row
END_BATTLE = '_ZN6Global9endBattleEb'                  # (w1: 1 the party wiped out)
CHURCH = ('_ZN24MaterielMenu_CHURCH_ROOT13commandUpdateEv', 0x8c, 0x7100091f, (2, 3, 4), 5)          # cmp w8, #2 (w8: the line chosen: 0 confession, 1 next level, 2-4 the services, 5 leave)
BANK = ('_ZN22MaterielMenu_BANK_ROOT10menuUpdateEv', 0xa8, 0xb9403288, 0x158, 0xaa1303e0)          # the menu's "chosen" (ldr w8, [x20, #0x30]) and its "cancel" (mov x0, x19)
ITEM_FIELD = ('_ZN6status7UseItem7execUseERNS_14UseActionParamE', 0x80, 0xb9000128, 0x9f)          # str w8, [x9] (w8: the item's field action, x21: &UseItem::itemIndex_);
                                                                                                    # 0x9f: the field action of the items that do nothing (the weapons')
ITEM_BATTLE = ('_ZN6status7UseItem13execBattleUseERNS_14UseActionParamE', 0x54, 0xb90002c0, 0x147)   # str w0, [x22] (w0: the item, w8: its battle action); 0x147: the same in a battle
IMPORTANT = (0x1d, 0x10)                                # itemData_ row + 0x1d bit 4: an important item (the game refuses to discard it)
IS_MAHOTON = '_ZN6status9UseAction9isMahotonEi'        # (an action: is it a spell, which a Stopspell blocks?)
SPELL_BATTLE = ('_ZN16BattleMenu_MAGIC8useMagicEv', 0x64, 0x36000600, 0x1d0, 0xf00006f3)          # tbz w0 (UseAction::isUse; w20: the spell); + 0x1d0: the game's "cannot cast this
                                                                                                    # spell at the moment" (its refusal of Minadein)
SPELL_FIELD = ('_ZN19TownMenu_MAGIC_ROOT10judgeMagicEv', 0x74, 0x6b2022df, 0x7c, 0x98, 0xa9444ff4)          # cmp w22, w0 (the spell's MP, the caster's; w19: the spell);
                                                                                                    # + 0x7c its "Not enough MP!", + 0x98 that message's number in w1
HEAL_ALL = ('_ZN6status11PartyStatus17recoveryForMantanERNS_14UseActionParamE', '_ZN6status11PartyStatus22destroyPoisonForMantanERNS_14UseActionParamE')          # (-> 0: no one healed)
CANNOT_CAST = 801101                                    # "The party cannot cast this spell at the moment."
SPELL_AI = ('_ZN10AutoAction11validActionEi', 0x70, 0x370000a0)          # tbnz w0 (the member under a Stopspell: not valid); x19: that member
SKILLS = frozenset({209, 212, 215, 216})                # (the abilities the game blocks as spells: Eye for Distance, Nose for Treasure, Padfoot, Whistle)
SPELL_CAST = ('_ZN6status10BaseAction12checkMahotonEv', 0x40, 0x36000300)          # tbz w0 (the caster under a Stopspell); x22: the caster
LEADERS = ((1, 2), (3, 4, 7, 8, 9))                     # the hero (either form); else, before chapter 5, the chapter's: Ragnar, Alena, Torneko, Meena, Maya
GLOBAL_STADIUM = 0x1c                                   # Global + 0x1c: 1 during a monster arena fight (not the party's)


class Challenges:
    def __init__(self, engine):
        self.e = engine; self.c = engine.core
        self.on = frozenset()                         # the challenges on in the game played
        self.wiped = False                            # the party was wiped out with "Permadeath": the window ends the adventure
        self.shop = None
        self.spells = frozenset()                     # the spells (an ability the game blocks as one is not)
        self._cannot_cast = False                     # (a field spell refused: its message is the game's "cannot cast")
        self._hooks()

    def set(self, names): self.on = frozenset(names or ())

    def _forbidden(self, item):
        """Is `item` refused by "No weapons" / "No armour"?"""
        if not self.on & {'no_weapons', 'no_armor'} or not 0 < item < 0x400: return False
        table = struct.unpack('<Q', self.c.mem(self.c.export(ITEM_DATA), 8))[0]
        kind = self.c.mem(table + ITEM_ROW * item + EQUIP_KIND, 1)[0] if table else 0
        return (kind == WEAPON and 'no_weapons' in self.on) or (kind == ARMOUR and 'no_armor' in self.on)

    def _no_item(self, item):
        """Is using `item` refused by "No items"? (not an important item)"""
        if 'no_items' not in self.on or not 0 < item < 0x400: return False
        table = struct.unpack('<Q', self.c.mem(self.c.export(ITEM_DATA), 8))[0]
        return bool(table) and not self.c.mem(table + ITEM_ROW * item + IMPORTANT[0], 1)[0] & IMPORTANT[1]

    def _party(self, character):
        """Is `character` (a CharacterStatus) a party member?"""
        return bool(character) and struct.unpack('<i', self.c.mem(character + self.e.cheats.KIND, 4))[0] == 0

    def _hooks(self):
        c, e = self.c, self.e; X = c.export
        u32 = lambda a: struct.unpack('<I', c.mem(a, 4))[0]
        PC, LR = unicorn.arm64_const.UC_ARM64_REG_PC, c.XREG[30]
        def hook(fn, at): c.uc.hook_add(unicorn.UC_HOOK_CODE, fn, None, at, at)
        try:
            a = X(IS_EQUIP_ENABLE)
            if not a: e._record_missing('challenges: UseItem::isEquipEnable not found, "No weapons" and "No armour" have no effect')
            else:
                def _equip(uc, ad, sz, u):
                    if self._forbidden(uc.reg_read(c.XREG[1]) & 0xffffffff): uc.reg_write(c.XREG[0], 0); uc.reg_write(PC, uc.reg_read(LR))
                hook(_equip, a)
            a, shop = X(BUY[0]), X(SHOP[0])
            if not a or not shop or u32(a + BUY[1]) != BUY[2]:
                e._record_missing('challenges: unexpected MaterielMenu_SHOP_WHOSE::haveMaxCheck, "No purchases" has no effect')
            else:
                self.shop = c.call(shop, label='SHOP_MANAGER::getSingleton')
                def _buy(uc, ad, sz, u):
                    if not self.on: return
                    if 'no_purchases' not in self.on:
                        row = struct.unpack('<i', c.mem(uc.reg_read(c.XREG[19]) + BUY[3], 4))[0]
                        if not 0 <= row < 64 or not self._forbidden(struct.unpack('<i', c.mem(self.shop + SHOP[1] + 4 * row, 4))[0]): return
                    uc.reg_write(c.XREG[22], 0)
                hook(_buy, a + BUY[1])
            a = X(CHURCH[0])
            if not a or u32(a + CHURCH[1]) != CHURCH[2]: e._record_missing('challenges: unexpected MaterielMenu_CHURCH_ROOT::commandUpdate, "No church services" has no effect')
            else:
                def _church(uc, ad, sz, u):
                    if 'no_church' in self.on and uc.reg_read(c.XREG[8]) & 0xffffffff in CHURCH[3]: uc.reg_write(c.XREG[8], CHURCH[4])
                hook(_church, a + CHURCH[1])
            a = X(BANK[0])
            if not a or (u32(a + BANK[1]), u32(a + BANK[3])) != (BANK[2], BANK[4]): e._record_missing('challenges: unexpected MaterielMenu_BANK_ROOT::menuUpdate, "No bank" has no effect')
            else:
                def _bank(uc, ad, sz, u, cancel=a + BANK[3]):
                    if 'no_bank' in self.on: uc.reg_write(PC, cancel)
                hook(_bank, a + BANK[1])
            self._items(hook, u32)
            self._magic(hook, u32, PC)
            a = X(END_BATTLE)
            if not a: e._record_missing('challenges: Global::endBattle not found, "Permadeath" has no effect')
            else:
                def _end(uc, ad, sz, u):
                    if 'permadeath' in self.on and uc.reg_read(c.XREG[1]) & 1: self.wiped = True
                hook(_end, a)
            e._flush_tb('challenges')
        except Exception as ex: e._record_missing('challenges: hooks not installed: %s' % (ex,))

    def _items(self, hook, u32):
        c, e = self.c, self.e; a, b = c.export(ITEM_FIELD[0]), c.export(ITEM_BATTLE[0])
        if not a or not b or (u32(a + ITEM_FIELD[1]), u32(b + ITEM_BATTLE[1])) != (ITEM_FIELD[2], ITEM_BATTLE[2]):
            e._record_missing('challenges: unexpected UseItem::execUse / execBattleUse, "No items" has no effect'); return
        def _field(uc, ad, sz, u):
            if 'no_items' in self.on and self._no_item(u32(uc.reg_read(c.XREG[21]))): uc.reg_write(c.XREG[8], ITEM_FIELD[3])
        def _battle(uc, ad, sz, u):
            if 'no_items' in self.on and self._no_item(uc.reg_read(c.XREG[0]) & 0xffffffff): uc.reg_write(c.XREG[8], ITEM_BATTLE[3])
        hook(_field, a + ITEM_FIELD[1]); hook(_battle, b + ITEM_BATTLE[1])

    def _magic(self, hook, u32, PC):
        c, e = self.c, self.e; X = c.export
        at = [X(SPELL_BATTLE[0]), X(SPELL_FIELD[0]), X(SPELL_AI[0]), X(SPELL_CAST[0])] + [X(f) for f in HEAL_ALL]
        if not all(at) or not X(IS_MAHOTON) or (u32(at[0] + SPELL_BATTLE[1]), u32(at[0] + SPELL_BATTLE[3]), u32(at[1] + SPELL_FIELD[1]), u32(at[1] + SPELL_FIELD[4]),
                                                u32(at[2] + SPELL_AI[1]), u32(at[3] + SPELL_CAST[1])) != (SPELL_BATTLE[2], SPELL_BATTLE[4], SPELL_FIELD[2], SPELL_FIELD[5], SPELL_AI[2], SPELL_CAST[2]):
            e._record_missing('challenges: unexpected spell checks, "No magic" has no effect'); return
        count = struct.unpack('<i', c.mem(X(ACTIONS), 4))[0]
        self.spells = frozenset(n for n in range(max(0, min(count, 0x1000))) if c.call(X(IS_MAHOTON), n, label='UseAction::isMahoton') & 1) - SKILLS
        spell = lambda uc, r: 'no_magic' in self.on and uc.reg_read(c.XREG[r]) & 0xffffffff in self.spells
        def _battle(uc, ad, sz, u, refuse=at[0] + SPELL_BATTLE[3]):
            if spell(uc, 20): uc.reg_write(PC, refuse)
        def _field(uc, ad, sz, u, refuse=at[1] + SPELL_FIELD[3]):
            if spell(uc, 19): self._cannot_cast = True; uc.reg_write(PC, refuse)
        def _message(uc, ad, sz, u):
            if self._cannot_cast: self._cannot_cast = False; uc.reg_write(c.XREG[1], CANNOT_CAST)
        def _ai(uc, ad, sz, u):
            if 'no_magic' in self.on and self._party(uc.reg_read(c.XREG[19])): uc.reg_write(c.XREG[0], 1)
        def _cast(uc, ad, sz, u):
            if 'no_magic' in self.on and self._party(uc.reg_read(c.XREG[22])): uc.reg_write(c.XREG[0], 1)
        hook(_battle, at[0] + SPELL_BATTLE[1]); hook(_field, at[1] + SPELL_FIELD[1]); hook(_message, at[1] + SPELL_FIELD[4])
        hook(_ai, at[2] + SPELL_AI[1]); hook(_cast, at[3] + SPELL_CAST[1])
        def _heal_all(uc, ad, sz, u):
            if 'no_magic' in self.on: uc.reg_write(c.XREG[0], 0); uc.reg_write(PC, uc.reg_read(c.XREG[30]))
        for a in at[4:]: hook(_heal_all, a)

    # --- after each engine step ---
    def after_update(self, in_battle):
        if not self.on: return
        try:
            if in_battle and 'leader_down' in self.on: self._leader()
            if not in_battle and self.on & {'no_weapons', 'no_armor'}: self._take_off()
        except Exception as ex: self.e._record_missing('challenges: not applied: %s' % (ex,))

    def _members(self):
        return self.e.cheats.members()

    def _leader(self):
        """A main character fallen: every member falls."""
        c = self.c
        if struct.unpack('<I', c.mem(self.e._global() + GLOBAL_STADIUM, 4))[0] == 1: return          # (a monster arena fight: not the party's)
        members = self._members(); numbers = [n for n, _hs in members]
        leaders = [n for n in LEADERS[0] if n in numbers] or [n for n in LEADERS[1] if n in numbers]
        hp = {n: struct.unpack('<H', c.mem(hs + HP, 2))[0] for n, hs in members}
        if not any(hp[n] == 0 for n in leaders) or not any(hp.values()): return
        death = c.export(SET_DEATH)
        for n, hs in members:
            if hp[n]: c.call(death, hs - HAVE_STATUS + HAVE_STATUS_INFO, label='HaveStatusInfo::setDeath')

    def _take_off(self):
        """What the members wear that the challenges refuse: taken off, as the game does."""
        c = self.c; reset = c.export(RESET_EQUIPMENT)
        for n, hs in self._members():
            hsi = hs - HAVE_STATUS + HAVE_STATUS_INFO
            for _ in range(8):                                                       # (the game sorts the items again after each: read again)
                slots = struct.unpack('<Q', c.mem(hsi + INVENTORY + 8, 8))[0]; count = struct.unpack('<i', c.mem(hsi + INVENTORY + SLOTS, 4))[0]
                if not slots or not 0 < count <= 16: break
                raw = c.mem(slots, SLOT * count)
                worn = next((i for i in range(count) if raw[SLOT * i + 1] and self._forbidden(raw[SLOT * i])), None)
                if worn is None: break
                c.call(reset, hsi, worn, label='HaveStatusInfo::resetEquipment')
