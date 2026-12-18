"""Cheats of Dragon Quest IV (the Dragon Warrior port's and some of its own; DQ V and VI: core/cheats_v2.py, the same cheats in
their engine), from the Esc menu's Cheats page once they are on for the adventure (game_rules: never off again).

Those that last (settings 'lasting_cheats': {'party': [names], '<character number>': [names]}), for the whole party or for one character:
- "HP never go down", "MP never go down", "Nothing goes down" (both): a hit on a protected member does no damage (Engine._damage_hooks asks `party_damage`), and after
  each engine step a protected member's HP and MP that went down come back (a fallen member stays fallen), as the Dragon Warrior port does;
- "Always an excellent move": BaseAction::checkActorKaishin, after its HaveStatusInfo::isAllKaishin (the game's own "every hit is a critical one"), answers yes for
  a protected member;
- "Immune to status ailments (even instant death)": in BaseAction::execMain, after the target's resistances (execActionDefence, its exceptions), an action that puts
  a protected member to sleep, paralyses, confuses, poisons, dazzles, silences, saps its defence or kills it outright has no effect (the action's effectiveness,
  BaseAction + 0x10, at 0: the game's own "no effect"); and the additional effects of a hit (execAddDamage, execAddDamageItemForceE: sleep, poison, paralysis)
  are skipped for it. The harmful actions: those of these kinds (UseAction::getDamageType), read from the game's action table when the engine starts;
the whole party only:
- "Every enemy in one blow": a hit on a monster takes it all its HP (the action's value for monsters, Engine._damage_hooks);
- "Enemies cannot act": in ExecActionTask::initialize, a monster's action is not done (its UseAction::execUse skipped) and checkCommonExec (can the actor act) answers
  no: its turn passes without a message, as in the Dragon Warrior port;
- "No equipment restriction": UseItem::isEquipEnable (who may wear what, the item's job bits at + 0x1c and + 0x1d) answers yes for any item someone may wear;
- "No gold lost at the end of battles": Global::endBattle, when the party is wiped out, sets the gold to half (setGold): its own value is given back instead;
- "Stop the day / night cycle": FieldStage::ChangeTime(0), the step of the world map's clock while walking, does nothing (the inn and the scripts still set the time).

Those done once (the page's "Right now" part): HP, MP or both restored (members standing), experience or levels added (the game's own level up, one level at a
time: HaveStatusInfo::levelup(0), its stats and spells), gold, casino tokens and mini medals added (the party's own setters: the chapter being played), copies of
an item put in the bag (HaveItemSack::add), the next random encounter against a chosen monster (Engine.force_next).
Instructions checked, otherwise the cheat has no effect (Engine._record_missing)."""
import struct

import unicorn

from ports.dq456 import games as GM

PARTY = 'party'
HEALTH = ('infinite_hp', 'infinite_mp', 'infinite_all', 'always_excellent', 'immune')          # for the party or for one character
PARTY_ONLY = ('one_shot', 'enemies_frozen', 'no_equip_limit', 'keep_gold_wipe', 'stop_day_night')
LASTING = HEALTH + PARTY_ONLY
AMOUNTS = (10, 100, 1000, 10000, 100000)              # gold, tokens
EXP_AMOUNTS = (10, 100, 1000, 10000, 100000, 1000000)
LEVELS = (1, 5, 10, 98)
MEDALS = (1, 5, 10, 50)
COPIES = (1, 5, 10, 99)
LEVEL_MAX, EXP_MAX, GOLD_MAX, TOKENS_MAX = 99, 9999999, 999999, 999999

G_PARTY, ORIGINAL_PLAYER = '_ZN6status7g_PartyE', '_ZN6status9PartyData15originalPlayer_E'
PARTY_MEMBERS, PARTY_SLOTS = 0x304, 13                # g_Party + 0x304: the members' character numbers (13 u32, 0 = empty; the wagon included)
PLAYER_STRIDE, HAVE_STATUS_INFO, HAVE_STATUS = 0x530, 0x10, 0x58          # originalPlayer_: one PlayerStatus per character number; its HaveStatusInfo, its HaveStatus
HP, MP, EXP, LEVEL, NEXT_EXP = 0x22, 0x26, 8, 0xe, 0x18          # in HaveStatus (u16 and its maximum, u16 and its maximum, u32, u8, u32)
GOLD, TOKENS = 0x2e0, 0x2e8                            # in g_Party
SACK, SACK_VTABLE = 0x10, '_ZTVN6status12HaveItemSackE'
PLAYER_NAME = 0x5000000                                # TextAPI kind 5: a character's name
KIND = 8                                               # CharacterStatus + 8: 0 a party member, 1 a monster

KAISHIN = ('_ZN6status10BaseAction17checkActorKaishinEPNS_15CharacterStatusE', 0xe8, '_ZN6status14HaveStatusInfo12isAllKaishinEv', 0x360000a0)          # bl isAllKaishin; tbz w0, #0 (x20: the actor)
EQUIP = ('_ZN6status7UseItem13isEquipEnableE7JobTypeii', 0x14c, (0x2a1f03e0, 0xd65f03c0))          # mov w0, wzr; ret (its "no"; w1: the item)
ITEM_DATA, ITEM_ROW, ITEM_JOBS = '_ZN6status7UseItem9itemData_E', 0x20, 0x1c          # who may wear it: + 0x1c (8 bits), + 0x1d bits 0 and 1
WIPE_GOLD = ('_ZN6Global9endBattleEb', 0xd8, '_ZN6status15BasePartyStatus7setGoldEj')          # bl setGold, the wiped party's half gold in w1, its gold in w21
CHANGE_TIME = ('_ZN10FieldStage10ChangeTimeEi', 8, 0x3949c908)          # ldrb w8, [x8, #0x272] (the scripts' own pause of the clock)
EXEC_MAIN = '_ZN6status10BaseAction8execMainEPNS_15CharacterStatusES2_'          # (BaseAction x19, actor x20, target x21)
RESISTED = (0x218, '_ZN6status10BaseAction26execActionDefenceExceptionEPNS_15CharacterStatusE', 0xb9401268)          # bl execActionDefenceException; ldr w8, [x19, #0x10]
ADDED = (0x270, 0xaa1303e0, 0x27c, '_ZN6status10BaseAction13execAddDamageEPNS_15CharacterStatusES2_', 0x28c, '_ZN6status10BaseAction23execAddDamageItemForceEEPNS_15CharacterStatusES2_', 0x290)
FROZEN = ('_ZN14ExecActionTask10initializeEv', 0x170, '_ZN6status9UseAction7execUseERNS_14UseActionParamE', 0x24c, '_ZN14ExecActionTask15checkCommonExecERN6status14UseActionParamE', 0x36000720)
# (bl execUse; bl checkCommonExec, tbz w0; x19 the task, + 8 its UseActionParam, + 0 the actor)
EFFECTIVE, ACTION = 0x10, 8                            # BaseAction + 0x10: the action's effectiveness against its target (per mille, 0: no effect), + 8: the action
DAMAGE_TYPE, DEFENCE_KIND, ACTIONS = '_ZN6status9UseAction13getDamageTypeEi', '_ZN6status9UseAction20getActionDefenceKindEi', '_ZN5param11ActionParam5size_E'
AILMENTS = {3, 9, 0xa, 0xb, 0x12, 0x14, 0x16}          # execActionEffect's kinds: instant death, paralysis, sleep, dazzle, silence (Mahoton), confusion, poison
SAP = (0x18, 14)                                       # a defence change the target resists (Sap; Kabuff, kind 0, stays)
LEVELUP, SET_EXP = '_ZN6status14HaveStatusInfo7levelupEi', '_ZN6status14HaveStatusInfo6setExpEi'
SET_GOLD, SET_TOKENS, ADD_MEDALS = '_ZN6status15BasePartyStatus7setGoldEj', '_ZN6status15BasePartyStatus13setCasinoCoinEj', '_ZN6status15BasePartyStatus18addPlayerMedalCoinEi'
SACK_ADD = '_ZN6status12HaveItemSack3addEii'


def bl_target(core, at):
    from ports.dq456.core.engine import _bl_target
    return _bl_target(core, at)


def engine_text(core, kind, number):
    from ports.dq456.debug.catalog import engine_text as text          # (the debug mode's reading of the game's names)
    return text(core, GM.profile().key, kind, number)


class Cheats:
    # the places of this engine (DQ V / VI: core/cheats_v2.py): in HaveStatus (the maximum 2 bytes after HP and MP), HaveStatus in HaveStatusInfo, in g_Party
    KIND, ONE_BLOW = KIND, 0xffff
    HP, MP, EXP, LEVEL, NEXT_EXP, STATUS_IN_INFO, GOLD, TOKENS, SACK = HP, MP, EXP, LEVEL, NEXT_EXP, HAVE_STATUS - HAVE_STATUS_INFO, GOLD, TOKENS, SACK
    TOKENS_MAX, ADD_MEDALS = TOKENS_MAX, ADD_MEDALS
    LASTING = LASTING                                  # the lines of the page that last, for the whole party

    def __init__(self, engine):
        self.e = engine; self.c = engine.core
        self.lasting = {}                                  # the settings' 'lasting_cheats' when the cheats are on for the adventure, otherwise {}
        self.floors = {}                                   # {(character, field): the value it cannot go under}
        self._hooks()

    # --- the cheats that last --------------------------------------------------------------------------------------------------------------------------------------
    def set_lasting(self, lasting):
        self.lasting = {k: set(v) for k, v in (lasting or {}).items()}

    def on(self, name, character=None):
        """Is the cheat `name` on for the party, or for `character` (a number) through the party's or its own?"""
        if name in self.lasting.get(PARTY, ()): return True
        return character is not None and name in self.lasting.get(str(character), ())

    def _keeps(self, field, character):
        return self.on('infinite_all', character) or self.on('infinite_hp' if field == self.HP else 'infinite_mp', character)

    def character(self, address, base=0):
        """The character number of a PlayerStatus (`address` - `base`), or None (a monster, anything else)."""
        orig = self.c.export(ORIGINAL_PLAYER)
        if not orig: return None
        d = address - base - orig
        return d // PLAYER_STRIDE if d >= 0 and d % PLAYER_STRIDE == 0 and d // PLAYER_STRIDE < 64 else None

    def party_damage(self, target):
        """Engine._damage_hooks: the value of the action against `target` (a CharacterStatus), or None (the game's)."""
        kind = struct.unpack('<i', self.c.mem(target + self.KIND, 4))[0]
        if kind == 0 and self._keeps(self.HP, self.character(target)): return 0
        if kind == 1 and self.on('one_shot'): return self.ONE_BLOW
        return None

    def _hooks(self):
        c, e = self.c, self.e; X = c.export
        u32 = lambda a: struct.unpack('<I', c.mem(a, 4))[0]
        def hook(fn, at): c.uc.hook_add(unicorn.UC_HOOK_CODE, fn, None, at, at)
        try:
            a = X(KAISHIN[0])
            if not a or bl_target(c, a + KAISHIN[1]) != X(KAISHIN[2]) or u32(a + KAISHIN[1] + 4) != KAISHIN[3]:
                e._record_missing('cheats: unexpected BaseAction::checkActorKaishin, "Always an excellent move" has no effect')
            else:
                def _kaishin(uc, ad, sz, u):
                    if not self.lasting: return
                    actor = uc.reg_read(c.XREG[20])
                    if struct.unpack('<i', c.mem(actor + KIND, 4))[0] == 0 and self.on('always_excellent', self.character(actor)): uc.reg_write(c.XREG[0], 1)
                hook(_kaishin, a + KAISHIN[1] + 4)
            a = X(EQUIP[0])
            if not a or (u32(a + EQUIP[1]), u32(a + EQUIP[1] + 4)) != EQUIP[2] or not X(ITEM_DATA):
                e._record_missing('cheats: unexpected UseItem::isEquipEnable, "No equipment restriction" has no effect')
            else:
                def _equip(uc, ad, sz, u):
                    if not self.on('no_equip_limit'): return
                    item = uc.reg_read(c.XREG[1]) & 0xffffffff
                    table = struct.unpack('<Q', c.mem(X(ITEM_DATA), 8))[0]
                    if table and 0 < item < 0x400:
                        jobs = c.mem(table + ITEM_ROW * item + ITEM_JOBS, 2)
                        if jobs[0] or jobs[1] & 3: uc.reg_write(c.XREG[0], 1)
                hook(_equip, a + EQUIP[1] + 4)
            a = X(WIPE_GOLD[0])
            if not a or bl_target(c, a + WIPE_GOLD[1]) != X(WIPE_GOLD[2]):
                e._record_missing('cheats: unexpected Global::endBattle, "No gold lost at the end of battles" has no effect')
            else:
                def _wipe(uc, ad, sz, u):
                    if self.on('keep_gold_wipe'): uc.reg_write(c.XREG[1], uc.reg_read(c.XREG[21]) & 0xffffffff)
                hook(_wipe, a + WIPE_GOLD[1])
            a = X(EXEC_MAIN)
            if not a or bl_target(c, a + RESISTED[0]) != X(RESISTED[1]) or u32(a + RESISTED[0] + 4) != RESISTED[2] or u32(a + ADDED[0]) != ADDED[1] \
                    or bl_target(c, a + ADDED[2]) != X(ADDED[3]) or bl_target(c, a + ADDED[4]) != X(ADDED[5]) or not self._harmful():
                e._record_missing('cheats: unexpected BaseAction::execMain, "Immune to status ailments" has no effect')
            else:
                def _resisted(uc, ad, sz, u):
                    if not self.lasting: return
                    action = uc.reg_read(c.XREG[19])
                    if struct.unpack('<i', c.mem(action + ACTION, 4))[0] in self.harmful and self._immune(uc.reg_read(c.XREG[21])): c.mem_w(action + EFFECTIVE, b'\0\0\0\0')
                def _added(uc, ad, sz, u, after=a + ADDED[6]):
                    if self.lasting and self._immune(uc.reg_read(c.XREG[21])): uc.reg_write(unicorn.arm64_const.UC_ARM64_REG_PC, after)
                hook(_resisted, a + RESISTED[0] + 4); hook(_added, a + ADDED[0])
            a = X(FROZEN[0])
            if not a or bl_target(c, a + FROZEN[1]) != X(FROZEN[2]) or bl_target(c, a + FROZEN[3]) != X(FROZEN[4]) or u32(a + FROZEN[3] + 4) != FROZEN[5]:
                e._record_missing('cheats: unexpected ExecActionTask::initialize, "Enemies cannot act" has no effect')
            else:
                def monster(uc):
                    param = struct.unpack('<Q', c.mem(uc.reg_read(c.XREG[19]) + 8, 8))[0]; actor = struct.unpack('<Q', c.mem(param, 8))[0] if param else 0
                    return bool(actor) and struct.unpack('<i', c.mem(actor + KIND, 4))[0] == 1
                def _no_action(uc, ad, sz, u, after=a + FROZEN[1] + 4):
                    if self.on('enemies_frozen') and monster(uc): uc.reg_write(unicorn.arm64_const.UC_ARM64_REG_PC, after)
                def _cannot(uc, ad, sz, u):
                    if self.on('enemies_frozen') and monster(uc): uc.reg_write(c.XREG[0], 0)
                hook(_no_action, a + FROZEN[1]); hook(_cannot, a + FROZEN[3] + 4)
            a = X(CHANGE_TIME[0])
            if not a or u32(a + CHANGE_TIME[1]) != CHANGE_TIME[2]:
                e._record_missing('cheats: unexpected FieldStage::ChangeTime, "Stop the day / night cycle" has no effect')
            else:
                def _time(uc, ad, sz, u):
                    if self.on('stop_day_night') and not uc.reg_read(c.XREG[1]) & 0xffffffff: uc.reg_write(unicorn.arm64_const.UC_ARM64_REG_PC, uc.reg_read(c.XREG[30]))
                hook(_time, a)
            e._flush_tb('cheats')
        except Exception as ex: e._record_missing('cheats: hooks not installed: %s' % (ex,))

    def _immune(self, target):
        """Is `target` (a CharacterStatus, or 0) a party member immune to status ailments?"""
        return bool(target) and struct.unpack('<i', self.c.mem(target + self.KIND, 4))[0] == 0 and self.on('immune', self.character(target))

    def _harmful(self):
        """The actions that harm their target's status (AILMENTS, SAP), from the game's table. -> False if unreadable."""
        c = self.c; X = c.export
        try:
            count = struct.unpack('<i', c.mem(X(ACTIONS), 4))[0]
            types = [(c.call(X(DAMAGE_TYPE), a, label='getDamageType') & 0xffffffff, c.call(X(DEFENCE_KIND), a, label='getActionDefenceKind') & 0xffffffff) for a in range(count)]
        except Exception: return False
        self.harmful = frozenset(a for a, (t, k) in enumerate(types) if t in AILMENTS or (t, k) == SAP)
        return bool(self.harmful)

    def after_update(self):
        """After each engine step: a protected member's HP and MP that went down come back (not those of a fallen member)."""
        if not self.lasting: self.floors.clear(); return
        try: members = self.members()
        except Exception: return
        seen = set()
        for n, hs in members:
            for field in (self.HP, self.MP):
                if not self._keeps(field, n): continue
                value, most = struct.unpack('<HH', self.c.mem(hs + field, 4))
                floor = self.floors.get((n, field)); seen.add((n, field))
                if floor is not None and value < floor and (field != self.HP or value):
                    value = min(floor, most); self.c.mem_w(hs + field, struct.pack('<H', value))
                self.floors[(n, field)] = value
        for k in set(self.floors) - seen: del self.floors[k]

    # --- the party -------------------------------------------------------------------------------------------------------------------------------------------------
    def members(self):
        """[(character number, its HaveStatus)] of the party, in its order, the wagon included."""
        c = self.c; party, orig = c.export(G_PARTY), c.export(ORIGINAL_PLAYER)
        if not party or not orig: return []
        return [(n, orig + PLAYER_STRIDE * n + HAVE_STATUS) for n in struct.unpack('<%dI' % PARTY_SLOTS, c.mem(party + PARTY_MEMBERS, 4 * PARTY_SLOTS)) if 0 < n < 64]

    def status(self, n):
        return self.c.export(ORIGINAL_PLAYER) + PLAYER_STRIDE * n + HAVE_STATUS

    def guest(self, n):
        """A guest (the game does not level it up: HaveStatus + 0xf at 0, its level 255 or 0): no experience nor level for it."""
        level, grows = self.c.mem(self.status(n) + self.LEVEL, 2)
        return not grows or not 0 < level <= LEVEL_MAX

    def name(self, n):
        """A character's name, as the game shows it (kept: the menu asks it at each frame)."""
        names = self.__dict__.setdefault('_names_of', {})
        if n not in names: names[n] = engine_text(self.c, PLAYER_NAME, n) or '#%d' % n
        return names[n]

    # --- the cheats done once ------------------------------------------------------------------------------------------------------------------------------------
    def heal(self, characters=None, hp=True, mp=True):
        """HP and / or MP back to their maximum, for the members standing (`characters`: their numbers; None: the whole party)."""
        c = self.c
        for n, hs in self.members():
            if characters is not None and n not in characters: continue
            if c.mem(hs + self.HP, 2) == b'\0\0': continue
            for field, wanted in ((self.HP, hp), (self.MP, mp)):
                if wanted: c.mem_w(hs + field, bytes(c.mem(hs + field + 2, 2)))          # (its maximum)
                self.floors.pop((n, field), None)

    def _grows(self, hs):
        """(level, can it still go up, its experience, the experience of its next level)"""
        c = self.c; level, ready = c.mem(hs + self.LEVEL, 2)
        return level, bool(ready) and level < LEVEL_MAX, struct.unpack('<I', c.mem(hs + self.EXP, 4))[0], struct.unpack('<I', c.mem(hs + self.NEXT_EXP, 4))[0]

    def _level_ups(self, n):
        """The level ups the experience of `n` allows, one at a time, as after a battle (stats and spells)."""
        c = self.c; hs = self.status(n); levelup = c.export(LEVELUP)
        for _ in range(LEVEL_MAX):
            _level, ready, exp, need = self._grows(hs)
            if not ready or exp < need: return
            c.call(levelup, hs - self.STATUS_IN_INFO, 0, label='HaveStatusInfo::levelup')

    def add_exp(self, n, amount):
        c = self.c
        if self.guest(n): return False
        hs = self.status(n); exp = self._grows(hs)[2]
        c.call(c.export(SET_EXP), hs - self.STATUS_IN_INFO, min(EXP_MAX, exp + amount), label='HaveStatusInfo::setExp')
        self._level_ups(n); return True

    def add_levels(self, n, count):
        """`count` levels more (at most the character's last): the experience of each level, then the game's level up."""
        c = self.c
        if self.guest(n): return False
        hs = self.status(n)
        for _ in range(count):
            level, ready, exp, need = self._grows(hs)
            if not ready: break
            if need > exp: c.call(c.export(SET_EXP), hs - self.STATUS_IN_INFO, min(EXP_MAX, need), label='HaveStatusInfo::setExp')
            self._level_ups(n)
            if self._grows(hs)[0] == level: break
        return True

    def jobs(self):
        """[(vocation, name)] (DQ VI)."""
        return []

    def add_gold(self, amount):
        c = self.c; party = c.export(G_PARTY); gold = struct.unpack('<I', c.mem(party + self.GOLD, 4))[0]
        c.call(c.export(SET_GOLD), party, min(GOLD_MAX, gold + amount), label='setGold'); self.floors.clear()

    def add_tokens(self, amount):
        c = self.c; party = c.export(G_PARTY); tokens = struct.unpack('<I', c.mem(party + self.TOKENS, 4))[0]
        c.call(c.export(SET_TOKENS), party, min(self.TOKENS_MAX, tokens + amount), label='setCasinoCoin')

    def add_medals(self, amount):
        c = self.c; c.call(c.export(self.ADD_MEDALS), c.export(G_PARTY), amount, label='addPlayerMedalCoin')

    def add_item(self, item, count):
        """`count` copies of `item` in the bag (the party's: the chapter being played). False when there is no bag."""
        c = self.c; sack = c.export(G_PARTY) + self.SACK; vt = c.export(SACK_VTABLE); add = c.export(SACK_ADD)
        if not add or not vt or struct.unpack('<Q', c.mem(sack, 8))[0] != vt + 16: return False
        c.call(add, sack, item, count, label='HaveItemSack::add'); return True

    def force_battle(self, monster):
        self.e.force_next = monster

    # --- the lists of the page -------------------------------------------------------------------------------------------------------------------------------
    def items(self):
        """[(item number, name)]: every item the game names."""
        if getattr(self, '_items', None) is None:
            from ports.dq456.debug.catalog import ITEM_NAMES, ITEM_TEXT
            self._items = sorted((n, t) for n, t in self._names(ITEM_TEXT, ITEM_NAMES).items() if n)
        return self._items

    def monsters(self):
        """[(monster number, name)]: the monsters of the random encounters."""
        if getattr(self, '_monsters', None) is None:
            from ports.dq456.debug.catalog import MONSTER_TEXT
            from ports.dq456.randomizer import encounters as RN
            try: numbers = RN.Catalog.from_core(self.c).all
            except Exception: numbers = []
            self._monsters = [(m, (engine_text(self.c, MONSTER_TEXT, m) or '#%d' % m).replace('$', '')) for m in numbers]
        return self._monsters

    def _names(self, kind, file):
        from ports.dq456.debug.catalog import mpt_entries
        try: last = max(mpt_entries(self.c.fs.names[file].read(file)), default=-1)
        except Exception: return {}
        out = {}
        for n in range(last + 2):
            t = engine_text(self.c, kind, n)
            if t: out[n] = t
        return out
