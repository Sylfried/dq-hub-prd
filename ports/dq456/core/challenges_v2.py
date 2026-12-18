"""The challenges of Dragon Quest V and VI (core/challenges.py: the same, with the game's own answers), in their newer engine. What differs:

- an item's kind: UseItem::getItemType (0 a weapon; 1, 2, 3 an armour, a shield, a helmet), an important one: UseItem::getThrowType 1 (the game refuses to discard it);
- "No items": in the field, UseItem::execUse gives the action of the items that do nothing there (a weapon's); in a battle, UseItem::getBattleUseAction too, and the item is
  not used up (UseItem::isLost);
- "No magic": in a battle the menu's refusal of Minadein (BattleMenu_MAGIC::useMagic), in the field that message in place of "Not enough MP" (TownMenu_MAGIC_ROOT::useMagic; DQ VI: in place of a fallen caster's), the members the game controls
  (AutoAction::validAction), a spell cast anyway (ActionCheckActor::isMahoton); "Heal all" heals no one;
- "Permadeath": a defeat the story wants (Global + 0x4a: the game goes on after it) is not one;
- "The party falls with its leader": the hero.
DQ V's own:
- "No monster recruits": BattleActorManager::isAddMonster (does a monster want to join?) answers no; those the story gives still join;
- "Fallen monsters are lost": after a battle, a monster of the party with no HP left leaves for good, as one sent away by the monster monitor (its items into the bag:
  MaterielMenu_JISAN_DEL_MONSTER::selectYes, cmdCharacterSetPartyQuit);
- "Three recruits of a kind, no more": a kind recruited three times in the adventure (those lost or sent away included: `recruits`, kept in its rules) no longer joins.
DQ VI's own:
- "Vocations limited by character": Alltrades lists a character's own ones (VOCATIONS; MenuStatusInfo::isEnableSelectJob).
Instructions checked, otherwise that challenge has no effect (Engine._record_missing)."""
import struct

import unicorn

from ports.dq456 import games as GM
from ports.dq456.core import cheats_v2 as C2
from ports.dq456.core.challenges import Challenges, END_BATTLE, IS_MAHOTON, RESET_EQUIPMENT, SET_DEATH, SLOT
from ports.dq456.core.cheats import G_PARTY, SACK_ADD, bl_target

IS_EQUIP_ENABLE = {'dq5': '_ZN6status7UseItem13isEquipEnableEiii', 'dq6': '_ZN6status7UseItem13isEquipEnableEii'}          # (w1: the item)
ITEM_TYPE, THROW_TYPE = '_ZN6status7UseItem11getItemTypeEi', '_ZN6status7UseItem12getThrowTypeEi'
WEAPON, ARMOUR = (0,), (1, 2, 3)
FIRST_ITEM = 1                                         # a weapon: its actions are those of the items that do nothing
ACTIONS_AT = {'dq5': (0x18, 0x1a), 'dq6': (0x10, 0x12)}                     # an item's row: its field action, its battle action (u16)
INVENTORY = {'dq5': 0xf0, 'dq6': 0xd8}                              # HaveStatusInfo: its items (BaseHaveItem: + 8 the slots, 4 bytes each: item u16, worn the last byte's bit 0; + 0x10 their number)
BUY = {'dq5': ('_ZN4menu23MaterielMenu_SHOP_WHOSE12haveMaxCheckEv', 0x5c, 0x6b0802ff, 23),          # cmp w23, w8 (the party's gold, the price of the row bought: SHOP_WHOSE + 0x20)
       'dq6': ('_ZN4menu24MaterielMenuShopBuyChara12haveMaxCheckEv', 0x38, 0x6b08001f, 0)}          # cmp w0, w8
SHOP = {'dq5': ('_ZN4menu25MaterielMenu_SHOP_MANAGER12getSingletonEv', 0xc, 4), 'dq6': ('_ZN4menu23MaterielMenuShopManager11m_singletonE', 8, 8)}          # its manager (DQ VI's: the object itself), its items, a row's size
ROW = 0x20
CHURCH = {'dq5': ('_ZN4menu24MaterielMenu_CHURCH_ROOT13commandUpdateEv', 0x6c, 0x7100091f, (2, 3, 4), 5),          # cmp w8, #2 (the line chosen; the services, leave)
          'dq6': ('_ZN4menu22MaterielMenuChurchRoot13commandUpdateEv', 0x64, 0x7100051f, (2, 3), 4)}
BANK = {'dq5': ('_ZN4menu22MaterielMenu_BANK_ROOT10menuUpdateEv', 0xec, 0xb9403288, 0x190, 0xaa1303e0),          # the menu's "chosen", its "cancel"
        'dq6': ('_ZN4menu20MaterielMenuBankRoot10menuUpdateEv', 0xf0, 0xb9403288, 0x164, 0xaa1303e0)}
ITEM_FIELD = {'dq5': ('_ZN6status7UseItem7execUseERNS_14UseActionParamE', 0xbc, 21, 1)}          # bl UseActionParam::setActionIndex (x21: &UseItem::itemIndex_, w1: the action)
ITEM_ACTION = {'dq6': '_ZN6status7UseItem12getUseActionEi'}          # the action of an item used in the field (w0: the item)
SET_ACTION, ITEM_BATTLE, ITEM_LOST = '_ZN6status14UseActionParam14setActionIndexEi', '_ZN6status7UseItem18getBattleUseActionEi', '_ZN6status7UseItem6isLostEi'
SPELL_BATTLE = {'dq5': ('_ZN4menu16BattleMenu_MAGIC8useMagicERN6status14HaveStatusInfoE', 0x40, 0x360006a0, 20, 0x1e8),
                'dq6': ('_ZN4menu15BattleMenuMAGIC8useMagicERN6status14HaveStatusInfoE', 0x40, 0x360006e0, 20, 0x1f4)}          # tbz w0 (UseAction::isUse; w20: the spell); its refusal of Minadein
SPELL_FIELD = {'dq5': ('_ZN4menu19TownMenu_MAGIC_ROOT8useMagicEv', 0x54, 0x6b2022bf, 19, 0x9c, 0xd0, 0xa9424ff4)}          # cmp (the spell's MP, the caster's; w19: the spell); its "Not enough MP"; its message in w1
# DQ VI: tbz w0 (the caster is fallen; x19: the menu, + 0x6f6 the row, + 0x6fc the spells, u16), that message, its branch with the message in w1
SPELL_MENU = {'dq6': ('_ZN4menu24TownMenuMagicSelectMagic10menuUpdateEv', 0x298, 0x36000140, 0x29c, 0x2bc, 0x17ffffc1, 0x6f6, 0x6fc)}
SKILLS = {'dq5': frozenset({88, 89, 137, 138, 139}), 'dq6': frozenset({188, 190, 191})}          # the abilities the game blocks as spells (Starkers's, Padfoot, Nose for Treasure, Whistle)
CANNOT_CAST = {'dq5': 0xc3948, 'dq6': 0xc39b6}          # "The party cannot cast this spell at the moment."
SPELL_AI = {'dq5': ('_ZN3btl10AutoAction11validActionEi', 0x68, 0x37000300, 21), 'dq6': ('_ZN3btl10AutoAction11validActionEi', 0xe4, 0x3707fa00, 20)}          # tbnz w0 (under Antimagic: not valid; x21: the member)
SPELL_CAST = {'dq5': ('_ZN6status16ActionCheckActor9isMahotonEPNS_14UseActionParamE', 0x34, 0x36000400, 20),
              'dq6': ('_ZN6status16ActionCheckActor9isMahotonEPNS_14UseActionParamE', 0x34, 0x360003a0, 21)}          # tbz w0 (the caster under Antimagic; x20)
HEAL_ALL = {'dq5': ('_ZN6status18PartyStatusUtility17recoveryForMantanERNS_14UseActionParamE', '_ZN6status18PartyStatusUtility22destroyPoisonForMantanERNS_14UseActionParamE'),
            'dq6': ('_ZN6status25PartyStatusMantanRecovery17recoveryForMantanEv', '_ZN6status24PartyStatusMantanDestroy22destroyPoisonForMantanEv')}
STORY_DEFEAT = {'dq5': 0x4a}                           # Global: the defeat the story wants (Global::endBattle); DQ VI's is not one for the game
LEADER = 1
# DQ V's monsters
JOINS, JOIN_COUNT = '_ZN3btl18BattleActorManager12isAddMonsterEv', (0xb4, '_ZN6status13PlayerDataAll30getFriendMonsterCountInMonsterEi')          # (w0 after it: how many of that monster the player has)
FIRST_MONSTER, KIND_MAX = 0x10, 3                      # the characters from 0x10 on: the monsters, three of each kind
EVENT_MONSTERS = frozenset(range(0x10, 0x16)) | frozenset(range(0x8e, 0x94)) | {0xd6, 0xd7, 0xd8}          # (those the game does not count: PlayerDataAll::getFriendMonsterCountWithoutEventMonster)
G_GAME, PLAY_TIME, SAME_PLAY = '_ZN6status6g_GameE', 4, 1800          # the play time (1/60 s); more than that between two looks: another moment
FLAGS = '_ZN6status13PlayerDataAll11playerFlag_E'      # a byte a character: bit 0, the monster is the player's
# DQ VI's vocations: those each character may take up, by its personality, and what they need (the hero: any). 1 Warrior, 2 Martial Artist, 3 Mage, 4 Priest, 5 Dancer, 6 Thief,
# 7 Monster Master, 8 Merchant, 9 Gadabout, 10 Gladiator, 11 Armamentalist, 12 Paladin, 13 Sage, 14 Ranger, 15 Luminary, 17 Dragon, 18 Liquid Metal Slime
SELECT_JOB = '_ZN4menu14MenuStatusInfo17isEnableSelectJobEiN3dq614DQ6_PLAYER_JOBE'
VOCATIONS = {2: {1, 2, 6, 7, 8, 10, 14},               # Carver, the brawler
             3: {3, 4, 5, 9, 13, 15},                  # Milly, the seer
             4: {2, 3, 4, 12, 13},                     # Nevan, the priest who hits
             5: {1, 3, 5, 9, 11, 15},                  # Ashlynn, the fiery mage
             6: {1, 2, 3, 10, 11},                     # Terry, the lone swordsman
             7: {1, 2, 4, 7, 10, 12},                  # Amos, the soldier with a beast in him
             8: {1, 2, 7, 10, 17},                     # Lizzie, the dragon who fights with an axe
             9: {1, 3, 6, 9, 11},                      # Goober, the slime who casts fire
             23: {5, 6, 8, 9, 15},                     # Spot, the slime who whistles and digs
             24: {1, 2, 4, 10, 12},                    # Goowain, the slime knight
             25: {3, 6, 7, 8, 14, 18},                 # Mercury, the liquid metal slime
             26: {4, 5, 9, 15},                        # Healie, the healslime
             27: {3, 4, 8, 13},                        # Curie, the cureslime
             28: {1, 3, 7, 8, 11},                     # Shelley, the shell slime
             29: {1, 2, 4, 8, 10, 12}}                 # Kingsley, the king slime
P_ = '_ZN6status11PartyStatus'
ACCESS, SET_ACCESS, ALL_MODE, SORT_INDEX, DEL, OUT_COUNT, COUNT, REORDER = (P_ + x for x in (
    '13getAccessModeEv', '13setAccessModeEj', '16setAllPlayerModeEv', '12getSortIndexEi', '3delEi', '19getCarriageOutCountEv', '8getCountEv', '7reorderEiiii'))
DEL_MONSTER, GAME_MANAGER, RESET_PARTY = '_ZN6status13PlayerDataAll16delFriendMonsterEi', '_ZN3cmn11GameManager12getSingletonEv', '_ZN3cmn11GameManager10resetPartyEv'
CLEAR_ITEMS = '_ZN6status14HaveStatusInfo12clearAllItemEv'


class ChallengesV2(Challenges):
    def __init__(self, engine):
        self.key = GM.profile().key
        self.recruits = []                             # [[play time, kind], ...]: the monsters that joined in the adventure (the window keeps it with its rules)
        self.owned = None                              # the monsters the player had at `time` (None: not read yet)
        self.time = None
        self.lost = []                                 # the monsters lost since the window asked (their characters)
        self._was_battle = False
        super().__init__(engine)

    def _kinds(self):
        """{item: (its type, its throw type)}, read once."""
        if getattr(self, '_kind_of', None) is None:
            c = self.c; n = len(C2.table_rows(c, 'item_list')); kind, throw = c.export(ITEM_TYPE), c.export(THROW_TYPE)
            self._kind_of = {i: (c.call(kind, i, label='getItemType') & 0xffffffff, c.call(throw, i, label='getThrowType') & 0xffffffff) for i in range(1, n)}
        return self._kind_of

    def _forbidden(self, item):
        if not self.on & {'no_weapons', 'no_armor'}: return False
        kind = self._kind_of.get(item, (None, None))[0]
        return ('no_weapons' in self.on and kind in WEAPON) or ('no_armor' in self.on and kind in ARMOUR)

    def _no_item(self, item):
        return 'no_items' in self.on and item in self._kind_of and self._kind_of[item][1] != 1

    def _hooks(self):
        c, e, key = self.c, self.e, self.key; X = c.export
        u32 = lambda a: struct.unpack('<I', c.mem(a, 4))[0]
        PC, LR = unicorn.arm64_const.UC_ARM64_REG_PC, c.XREG[30]
        w = lambda uc, r: uc.reg_read(c.XREG[r]) & 0xffffffff
        def hook(fn, at): c.uc.hook_add(unicorn.UC_HOOK_CODE, fn, None, at, at)
        def back(uc, value): uc.reg_write(c.XREG[0], value); uc.reg_write(PC, uc.reg_read(LR))
        try:
            if not X(ITEM_TYPE) or not X(THROW_TYPE): e._record_missing('challenges: UseItem::getItemType not found, no challenge has an effect'); self._kind_of = {}; return
            self._kinds()
            a = X(IS_EQUIP_ENABLE[key])
            if not a: e._record_missing('challenges: UseItem::isEquipEnable not found, "No weapons" and "No armour" have no effect')
            else:
                def _equip(uc, ad, sz, u):
                    if self.on and self._forbidden(w(uc, 1)): back(uc, 0)
                hook(_equip, a)
            name, at, word, gold = BUY[key]; a, shop = X(name), X(SHOP[key][0])
            if not a or not shop or u32(a + at) != word: e._record_missing('challenges: unexpected MaterielMenu_SHOP_WHOSE::haveMaxCheck, "No purchases" has no effect')
            else:
                self.shop = c.call(shop, label='SHOP_MANAGER::getSingleton') if key == 'dq5' else shop
                def _buy(uc, ad, sz, u):
                    if not self.on: return
                    if 'no_purchases' not in self.on:
                        row = struct.unpack('<i', c.mem(uc.reg_read(c.XREG[19]) + ROW, 4))[0]
                        if not 0 <= row < 64 or not self._forbidden(u32(self.shop + SHOP[key][1] + SHOP[key][2] * row) & 0xffff): return
                    uc.reg_write(c.XREG[gold], 0); uc.reg_write(c.XREG[8], max(1, w(uc, 8)))
                hook(_buy, a + at)
            name, at, word, services, leave = CHURCH[key]; a = X(name)
            if not a or u32(a + at) != word: e._record_missing('challenges: unexpected MaterielMenu_CHURCH_ROOT::commandUpdate, "No church services" has no effect')
            else:
                def _church(uc, ad, sz, u):
                    if 'no_church' in self.on and w(uc, 8) in services: uc.reg_write(c.XREG[8], leave)
                hook(_church, a + at)
            name, at, word, to, word_to = BANK[key]; a = X(name)
            if not a or (u32(a + at), u32(a + to)) != (word, word_to): e._record_missing('challenges: unexpected MaterielMenu_BANK_ROOT::menuUpdate, "No bank" has no effect')
            else:
                def _bank(uc, ad, sz, u, cancel=a + to):
                    if 'no_bank' in self.on: uc.reg_write(PC, cancel)
                hook(_bank, a + at)
            self._items_v2(hook, u32, w, back)
            self._magic_v2(hook, u32, w, PC)
            a = X(END_BATTLE)
            if not a: e._record_missing('challenges: Global::endBattle not found, "Permadeath" has no effect')
            else:
                def _end(uc, ad, sz, u):
                    if 'permadeath' in self.on and w(uc, 1) & 1 and not (key in STORY_DEFEAT and c.mem(uc.reg_read(c.XREG[0]) + STORY_DEFEAT[key], 1)[0]): self.wiped = True
                hook(_end, a)
            if key == 'dq5': self._recruits(hook, u32, back)
            else: self._vocations(hook, w, back)
            e._flush_tb('challenges')
        except Exception as ex: e._record_missing('challenges: hooks not installed: %s' % (ex,))

    def _items_v2(self, hook, u32, w, back):
        c, e, key = self.c, self.e, self.key; X = c.export; b, lost = X(ITEM_BATTLE), X(ITEM_LOST)
        name, at, item, action = ITEM_FIELD.get(key) or (ITEM_ACTION[key], None, None, None); a = X(name)
        if not a or not b or not lost or (at is not None and bl_target(c, a + at) != X(SET_ACTION)): e._record_missing('challenges: unexpected UseItem::execUse, "No items" has no effect'); return
        row = C2.table_rows(c, 'item_list')[FIRST_ITEM]; field, battle = (struct.unpack_from('<H', row, x)[0] for x in ACTIONS_AT[key])
        def _field(uc, ad, sz, u):
            if self._no_item(u32(uc.reg_read(c.XREG[item]))): uc.reg_write(c.XREG[action], field)
        def _field_action(uc, ad, sz, u):
            if self._no_item(w(uc, 0)): back(uc, field)
        def _battle(uc, ad, sz, u):
            if self._no_item(w(uc, 0)): back(uc, battle)
        def _lost(uc, ad, sz, u):
            if self._no_item(w(uc, 0)): back(uc, 0)
        hook(_field, a + at) if at is not None else hook(_field_action, a)
        hook(_battle, b); hook(_lost, lost)

    def _magic_v2(self, hook, u32, w, PC):
        c, e, key = self.c, self.e, self.key; X = c.export; B, F, M, A, K = SPELL_BATTLE[key], SPELL_FIELD.get(key), SPELL_MENU.get(key), SPELL_AI[key], SPELL_CAST[key]
        at = [X(x[0]) for x in (B, F or M, A, K)]; heal = [X(n) for n in HEAL_ALL[key]]
        expected = ((0, B[1], B[2]), (2, A[1], A[2]), (3, K[1], K[2])) + (((1, F[1], F[2]), (1, F[5], F[6])) if F else ((1, M[1], M[2]), (1, M[4], M[5])))
        if not all(at + heal) or not X(IS_MAHOTON) or any(u32(at[i] + o) != word for i, o, word in expected):
            e._record_missing('challenges: unexpected spell checks, "No magic" has no effect'); return
        self.spells = frozenset(n for n in range(len(C2.table_rows(c, 'action'))) if c.call(X(IS_MAHOTON), n, label='UseAction::isMahoton') & 1) - SKILLS[key]
        spell = lambda uc, r: 'no_magic' in self.on and w(uc, r) in self.spells
        def _battle(uc, ad, sz, u, refuse=at[0] + B[4]):
            if spell(uc, B[3]): uc.reg_write(PC, refuse)
        def _field(uc, ad, sz, u):
            if spell(uc, F[3]): self._cannot_cast = True; uc.reg_write(PC, at[1] + F[4])
        def _message(uc, ad, sz, u):
            if self._cannot_cast: self._cannot_cast = False; uc.reg_write(c.XREG[1], CANNOT_CAST[key])
        def _ai(uc, ad, sz, u):
            if 'no_magic' in self.on and self._party(uc.reg_read(c.XREG[A[3]])): uc.reg_write(c.XREG[0], 1)
        def _cast(uc, ad, sz, u):
            if 'no_magic' in self.on and self._party(uc.reg_read(c.XREG[K[3]])): uc.reg_write(c.XREG[0], 1)
        def _menu(uc, ad, sz, u):
            if 'no_magic' not in self.on: return
            menu = uc.reg_read(c.XREG[19]); row = struct.unpack('<h', c.mem(menu + M[6], 2))[0]
            if struct.unpack('<H', c.mem(menu + M[7] + 2 * row, 2))[0] in self.spells: self._cannot_cast = True; uc.reg_write(PC, at[1] + M[3])
        if F: hook(_field, at[1] + F[1]); hook(_message, at[1] + F[5])
        else: hook(_menu, at[1] + M[1]); hook(_message, at[1] + M[4])
        hook(_battle, at[0] + B[1]); hook(_ai, at[2] + A[1]); hook(_cast, at[3] + K[1])
        def _heal_all(uc, ad, sz, u):
            if 'no_magic' in self.on: uc.reg_write(c.XREG[0], 0); uc.reg_write(PC, uc.reg_read(c.XREG[30]))
        for a in heal: hook(_heal_all, a)

    def _vocations(self, hook, w, back):
        a = self.c.export(SELECT_JOB)
        if not a: self.e._record_missing('challenges: MenuStatusInfo::isEnableSelectJob not found, "Vocations limited by character" has no effect'); return
        def _selectable(uc, ad, sz, u):
            if 'vocations' not in self.on: return
            members = self._members(); i = w(uc, 0); own = VOCATIONS.get(members[i][0]) if i < len(members) else None
            if own and w(uc, 1) not in own: back(uc, 0)
        hook(_selectable, a)

    # --- DQ V's monsters ---
    def _recruits(self, hook, u32, back):
        c, e = self.c, self.e; X = c.export; a = X(JOINS); monster = X('_ZN6status9g_MonsterE')
        if not a or bl_target(c, a + JOIN_COUNT[0]) != X(JOIN_COUNT[1]): e._record_missing('challenges: unexpected BattleActorManager::isAddMonster, the recruits\' challenges have no effect'); return
        self.types = [r[C2.MONSTER_TYPE] for r in C2.table_rows(c, 'monster')]
        def _joins(uc, ad, sz, u):
            if 'no_recruit' in self.on: back(uc, 0)
        def _count(uc, ad, sz, u):
            if 'recruit_limit' not in self.on: return
            m = u32(monster + C2.JOINS_AT); kind = self.types[m] if 0 < m < len(self.types) else 0
            uc.reg_write(c.XREG[0], max(uc.reg_read(c.XREG[0]) & 0xffffffff, min(KIND_MAX, self.recruited(kind))))
        hook(_joins, a); hook(_count, a + JOIN_COUNT[0] + 4)

    @staticmethod
    def kind(character):
        """The kind of a monster of the party (three characters each), or None (a person)."""
        return (character - FIRST_MONSTER) // 3 + FIRST_MONSTER if character >= FIRST_MONSTER else None

    def recruited(self, kind): return sum(1 for _t, k in self.recruits if k == kind)

    def follow_recruits(self):
        """The monsters that joined since the last call, added to `recruits`; those that joined after the moment played (an earlier save loaded) are dropped. -> True when it changed."""
        c = self.c; now = struct.unpack('<I', c.mem(c.export(G_GAME) + PLAY_TIME, 4))[0]
        raw = c.mem(c.export(FLAGS), 0xe8); owned = {n for n in range(FIRST_MONSTER, 0xe8) if raw[n] & 1 and n not in EVENT_MONSTERS}
        followed = self.owned is not None and 0 <= now - self.time <= SAME_PLAY          # (else another moment of the adventure: a save loaded)
        new = [self.kind(n) for n in owned - self.owned] if followed else []
        before = list(self.recruits)
        self.recruits = [r for r in self.recruits if r[0] <= now] + [[now, k] for k in new]
        for k in {self.kind(n) for n in owned}:          # (those there are at least)
            self.recruits += [[now, k]] * (sum(1 for n in owned if self.kind(n) == k) - self.recruited(k))
        self.owned, self.time = owned, now
        return self.recruits != before

    def _lose(self):
        """After a battle: the monsters of the party with no HP left leave for good."""
        c = self.c; X = c.export
        fallen = [n for n, hs in self._members() if n >= FIRST_MONSTER and n not in EVENT_MONSTERS and not struct.unpack('<H', c.mem(hs + C2.HP, 2))[0]]
        if not fallen: return
        g = X(G_PARTY); mode = c.call(X(ACCESS), g, label='getAccessMode') & 0xffffffff
        c.call(X(ALL_MODE), g, label='setAllPlayerMode')
        for n in fallen:
            at = c.call(X(SORT_INDEX), g, n, label='getSortIndex') & 0xffffffff
            hs = next((h for m, h in self._members() if m == n), None)
            if at == 0xffffffff or hs is None: continue
            info = hs - self.e.cheats.STATUS_IN_INFO; slots, count = struct.unpack('<Qi', c.mem(info + INVENTORY[self.key] + 8, 12))
            for i in range(max(0, min(count, 16))):
                item = struct.unpack('<H', c.mem(slots + SLOT * i, 2))[0]
                if item: c.call(X(SACK_ADD), g + self.e.cheats.SACK, item, 1, label='HaveItemSack::add')
            c.call(X(CLEAR_ITEMS), info, label='clearAllItem')
            c.call(X(DEL), g, at, label='PartyStatus::del'); c.call(X(DEL_MONSTER), n, label='delFriendMonster')
            self.lost.append(n)
        if c.call(X(OUT_COUNT), g, label='getCarriageOutCount') & 0xffffffff <= 3 and c.call(X(COUNT), g, label='getCount') & 0xffffffff >= 5: c.call(X(REORDER), g, 0, 1, 2, 3, label='reorder')
        c.call(X(SET_ACCESS), g, mode, label='setAccessMode')
        c.call(X(RESET_PARTY), c.call(X(GAME_MANAGER), label='GameManager'), label='resetParty')

    # --- after each engine step ---
    def after_update(self, in_battle):
        was, self._was_battle = self._was_battle, in_battle
        if not self.on: return
        try:
            if in_battle and 'leader_down' in self.on: self._leader()
            if in_battle: return
            if self.on & {'no_weapons', 'no_armor'}: self._take_off()
            if was and 'monster_death' in self.on: self._lose()
        except Exception as ex: self.e._record_missing('challenges: not applied: %s' % (ex,))

    def _leader(self):
        c = self.c; members = self._members(); hp = {n: struct.unpack('<H', c.mem(hs + C2.HP, 2))[0] for n, hs in members}
        if hp.get(LEADER) != 0 or not any(hp.values()): return
        for n, hs in members:
            if hp[n]: c.call(c.export(SET_DEATH), hs - self.e.cheats.STATUS_IN_INFO, label='HaveStatusInfo::setDeath')

    def _take_off(self):
        c = self.c; reset = c.export(RESET_EQUIPMENT)
        for n, hs in self._members():
            info = hs - self.e.cheats.STATUS_IN_INFO
            for _ in range(8):                                                       # (the game sorts the items again after each: read again)
                slots, count = struct.unpack('<Qi', c.mem(info + INVENTORY[self.key] + 8, 12))
                if not slots or not 0 < count <= 16: break
                raw = c.mem(slots, SLOT * count)
                worn = next((i for i in range(count) if raw[SLOT * i + 3] & 1 and self._forbidden(struct.unpack_from('<H', raw, SLOT * i)[0])), None)
                if worn is None: break
                c.call(reset, info, worn, label='HaveStatusInfo::resetEquipment')
