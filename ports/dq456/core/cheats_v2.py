"""The cheats of Dragon Quest V and VI (core/cheats.py: the same lines, the same rules), in their newer engine. What differs:

- a party member is a PlayerStatus of status::PartyStatusData (in g_Party): its character number is its HaveStatus' first halfword (DQ V: 1 to 15 the people, then three
  numbers for each monster that joins); HaveStatus + 0x15: its kind (1, 2, 5: it levels up; 3, 4: a guest);
- "Always an excellent move": ActionCheckActor::checkActorKaishin, a party member's draw (one hit in 32) goes where it succeeds;
- "Immune to status ailments": ActionExecRefrection::execActionEffect, an action of these kinds (the action's kind, UseAction::getDamageType's byte) on a protected member:
  UseActionParam + 0xd8 at 0, the game's own "no effect"; the additional effects of a hit (execAddDamage, execAddDamageItemForceE) are skipped for it;
- "Enemies cannot act": ActionCheckActor::isActionEnable answers no for a monster, as for one that cannot move, without its message;
- "No equipment restriction": UseItem::isEquipEnable, where it answers no, says yes for any item someone may wear;
- "No gold lost at the end of battles", "Stop the day / night cycle": as DQ IV's;
- DQ V's "Monsters always want to join": MonsterStatus::isAddPartyFirst / Second / Therd (the draw for a monster's first, second, third recruit) answer yes; with several monsters, the
  first of the battle that can still join (MonsterParty::checkDropItem keeps the last one). The game's other conditions (its level, the place, three of a kind) stay.
Instructions checked, otherwise the cheat has no effect (Engine._record_missing)."""
import struct

import unicorn

from ports.dq456 import games as GM
from ports.dq456.core import cheats as CH
from ports.dq456.core.cheats import KIND, LEVEL_MAX, G_PARTY, SET_GOLD, bl_target
from ports.dq456.persistence import settings as RG

HP, MP, EXP, LEVEL, NEXT_EXP = 0x2c, 0x30, 8, 0x13, 0x24          # HaveStatus (the maximum 2 bytes after HP and MP; after the level: the character's last one, its kind)
GROWING = (1, 2, 5)
# PartyStatusData in g_Party, a PlayerStatus' size, the members' order (13 int32, -1: none: the line, the wagon, the guests); HaveStatusInfo in a PlayerStatus, HaveStatus in it
PARTY = {'dq5': dict(data=0x4e0, size=0x540, order=0x34a8, slots=13, info=0x10, status=0xb8), 'dq6': dict(data=0x4c8, size=0x5e8, order=0x4124, slots=13, info=0x70, status=0x94)}
HAVE_JOB, JOBS, RANKS, JOB_NAME = 0x1c0, range(1, 19), 8, 0xb000000          # DQ VI: HaveStatusInfo + 0x1c0: HaveJob (+ 4 the vocation); the vocations, their names (TextAPI)
SET_JOB_LEVEL, LEARN_JOB = '_ZN6status7HaveJob11setJobLevelEN3dq614DQ6_PLAYER_JOBEi', '_ZN6status14HaveStatusInfo12addJobActionEb'
MP_AT, KIND_AT = {'dq6': 0x32}, {'dq6': 0x30}          # (DQ VI: its MP, after the HP it has without its equipment; a CharacterStatus' kind)
KAISHIN = {'dq5': ('_ZN6status16ActionCheckActor17checkActorKaishinEPNS_14UseActionParamE', 0xe0, 0x91070280, 0x1d8, 0x91004280),
           'dq6': ('_ZN6status16ActionCheckActor17checkActorKaishinEPNS_14UseActionParamE', 0x100, 0x91082280, 0x184, 0x9101c280)}          # a member's draw (x20: the actor); setKaishin(true)
EFFECT = ('_ZN6status20ActionExecRefrection16execActionEffectEPNS_14UseActionParamE', {'dq5': (0x18, 0x295aa408), 'dq6': (0x1c, 0x39460808)})          # ldp w8, w9, [x0, #0xd4] (x0: the UseActionParam)
ADDED = ('_ZN6status20ActionExecRefrection13execAddDamageEPNS_14UseActionParamE', '_ZN6status20ActionExecRefrection23execAddDamageItemForceEEPNS_14UseActionParamE')
TARGETS, PARAM = 8, {'dq5': dict(target=(0xd4, '<i'), effective=0xd8, action=0xb8), 'dq6': dict(target=(0x182, '<b'), effective=0x194, action=0x168)}          # UseActionParam: its targets (pointers), the current one's number, can the action have an effect, the action
ENABLE = '_ZN6status16ActionCheckActor14isActionEnableEPNS_14UseActionParamE'          # (x0: the UseActionParam, + 0: the actor)
EQUIP = {'dq5': ('_ZN6status7UseItem13isEquipEnableEiii', 0x100, (0x2a1f03e0, 0xf9400bf3), '_ZN6status7UseItem10itemData2_E', 0x24, 0x1ffffff),
         'dq6': ('_ZN6status7UseItem13isEquipEnableEii', 0x140, (0x2a1f03e0, 0xf9400bf3), '_ZN6status7UseItem10itemData2_E', 0x27, 0x203007e1)}          # mov w0, wzr (its "no"); the item's row, who may wear it
WIPE_GOLD = {'dq5': ('_ZN6Global9endBattleEb', 0xe0, 19), 'dq6': ('_ZN6Global9endBattleEb', 0x78, 19)}          # bl setGold, the wiped party's half gold in w1; x19: g_Party
CHANGE_TIME = '_ZN3fld10FieldStage10ChangeTimeEi'
ACTION_KIND = {'dq5': 0x36, 'dq6': 0x44}          # an action's row: its kind
AILMENTS = {'dq5': {3, 0x13, 0x14, 0x15, 0x1d, 0x1f, 0x20, 0x21, 0x22, 0x24, 0x25, 0x26, 0x2d, 0x2e},
            'dq6': {3, 0x15, 0x16, 0x17, 0x18, 0x22, 0x24, 0x25, 0x26, 0x27, 0x2d, 0x2f}}          # instant death, paralysis, sleep, dazzle, Antimagic, confusion, a turn lost, poison, venom, the curses
JOIN = ('_ZN6status13MonsterStatus15isAddPartyFirstEi', '_ZN6status13MonsterStatus16isAddPartySecondEi', '_ZN6status13MonsterStatus15isAddPartyTherdEi')
JOINING = ('_ZN6status12MonsterParty13checkDropItemEi', 0x154, 0xb93fda68)          # str w8, [x19, #0x3fd8] (x19: g_Monster, w8: the monster)
JOINS_AT = 0x3fd8
MONSTER_TYPE = 0x1e                                    # MonsterData row: its character (three recruits of it: PlayerDataAll::getFriendMonsterCountInMonster)


def table_rows(core, name):
    """The rows of one of the game's tables (assets/leveldata/<game>ds_<name>.dat)."""
    from ports.dq456.randomizer.encounters import level_table
    path = 'assets/leveldata/%sds_%s.dat' % (GM.profile().key, name)
    return level_table(core.fs.names[path].read(path))


class CheatsV2(CH.Cheats):
    HP, MP, EXP, LEVEL, NEXT_EXP, GOLD, TOKENS, SACK = HP, MP, EXP, LEVEL, NEXT_EXP, 0x14, 0x1c, 0x28
    TOKENS_MAX, ADD_MEDALS = 9999999, '_ZN6status15BasePartyStatus12addMedalCoinEi'

    def __init__(self, engine):
        self.key = GM.profile().key; self.P = PARTY[self.key]; self.STATUS_IN_INFO = self.P['status']
        self.LASTING = tuple(c for c in CH.LASTING if self.key != 'dq6' or c != 'stop_day_night') + RG.GAME_CHEATS.get(self.key, ())          # (DQ VI: no day and night)
        self.MP, self.KIND = MP_AT.get(self.key, MP), KIND_AT.get(self.key, KIND)
        if self.key == 'dq6': self.ONE_BLOW = 9999          # (its damage is a signed half-word)
        super().__init__(engine)

    # --- the party -----------------------------------------------------------------------------------------------------------------------------------------------
    def members(self):
        c, P = self.c, self.P; g = c.export(G_PARTY)
        if not g: return []
        data = g + P['data']; out = []
        for i in struct.unpack('<%di' % P['slots'], c.mem(data + P['order'], 4 * P['slots'])):
            if not 0 <= i < P['slots']: continue
            hs = data + P['size'] * i + P['info'] + P['status']; n = struct.unpack('<H', c.mem(hs, 2))[0]
            if n: out.append((n, hs))
        return out

    def status(self, n):
        return next((hs for m, hs in self.members() if m == n), None)

    def character(self, address, base=0):
        """The character number of a PlayerStatus (`address` - `base`), or None (a monster, anything else)."""
        P = self.P; d = address - base - self.c.export(G_PARTY) - P['data']
        if not 0 <= d < P['size'] * P['slots'] or d % P['size']: return None
        return struct.unpack('<H', self.c.mem(address - base + P['info'] + P['status'], 2))[0]

    def _grows(self, hs):
        c = self.c; level, top, kind = c.mem(hs + LEVEL, 3)
        return level, kind in GROWING and 0 < level < top, struct.unpack('<I', c.mem(hs + EXP, 4))[0], struct.unpack('<I', c.mem(hs + NEXT_EXP, 4))[0]

    def guest(self, n):
        hs = self.status(n)
        if hs is None: return True
        level, _top, kind = self.c.mem(hs + LEVEL, 3)
        return kind not in GROWING or not 0 < level <= LEVEL_MAX

    def after_update(self):
        if self.lasting: super().after_update()
        elif self.floors: self.floors.clear()

    # --- the engine ----------------------------------------------------------------------------------------------------------------------------------------------
    def _hooks(self):
        c, e = self.c, self.e; X = c.export; key = self.key
        u32 = lambda a: struct.unpack('<I', c.mem(a, 4))[0]
        u64 = lambda a: struct.unpack('<Q', c.mem(a, 8))[0]
        PC, LR = unicorn.arm64_const.UC_ARM64_REG_PC, c.XREG[30]
        def hook(fn, at): c.uc.hook_add(unicorn.UC_HOOK_CODE, fn, None, at, at)
        def member(who): return bool(who) and struct.unpack('<i', c.mem(who + self.KIND, 4))[0] == 0
        param_at = PARAM[key]
        def target(param):
            at, form = param_at['target']; i = struct.unpack(form, c.mem(param + at, struct.calcsize(form)))[0]
            return u64(param + TARGETS + 8 * i) if 0 <= i < 16 else 0
        try:
            name, at, word, to, word_to = KAISHIN[key]; a = X(name)
            if not a or (u32(a + at), u32(a + to)) != (word, word_to): e._record_missing('cheats: unexpected checkActorKaishin, "Always an excellent move" has no effect')
            else:
                def _kaishin(uc, ad, sz, u, to=a + to):
                    if self.lasting and self.on('always_excellent', self.character(uc.reg_read(c.XREG[20]))): uc.reg_write(PC, to)
                hook(_kaishin, a + at)
            name, at, words, row, jobs, mask = EQUIP[key]; a = X(name)
            if not a or (u32(a + at), u32(a + at + 4)) != words or not X(row): e._record_missing('cheats: unexpected UseItem::isEquipEnable, "No equipment restriction" has no effect')
            else:
                def _equip(uc, ad, sz, u, row=X(row)):
                    if self.on('no_equip_limit') and u32(u64(row) + jobs) & mask: uc.reg_write(c.XREG[0], 1)
                hook(_equip, a + at + 4)
            name, at, reg = WIPE_GOLD[key]; a = X(name)
            if not a or bl_target(c, a + at) != X(SET_GOLD): e._record_missing('cheats: unexpected Global::endBattle, "No gold lost at the end of battles" has no effect')
            else:
                def _wipe(uc, ad, sz, u):
                    if self.on('keep_gold_wipe'): uc.reg_write(c.XREG[1], u32(X(G_PARTY) + self.GOLD))
                hook(_wipe, a + at)
            a = X(EFFECT[0]); at, word = EFFECT[1][key]; added = [X(n) for n in ADDED] if key == 'dq5' else []          # (DQ VI: a hit's additional effect is an action too)
            if not a or u32(a + at) != word or not all(added) or not self._harmful(): e._record_missing('cheats: unexpected execActionEffect, "Immune to status ailments" has no effect')
            else:
                def _effect(uc, ad, sz, u):
                    if not self.lasting: return
                    param = uc.reg_read(c.XREG[0])
                    if u32(param + param_at['action']) in self.harmful and self._immune(target(param)): c.mem_w(param + param_at['effective'], b'\0\0\0\0')
                def _added(uc, ad, sz, u):
                    if self.lasting and self._immune(target(uc.reg_read(c.XREG[0]))): uc.reg_write(c.XREG[0], 0); uc.reg_write(PC, uc.reg_read(LR))
                hook(_effect, a + at)
                for x in added: hook(_added, x)
            a = X(ENABLE)
            if not a: e._record_missing('cheats: ActionCheckActor::isActionEnable not found, "Enemies cannot act" has no effect')
            else:
                def _cannot(uc, ad, sz, u):
                    if not self.on('enemies_frozen'): return
                    actor = u64(uc.reg_read(c.XREG[0]))
                    if actor and not member(actor): uc.reg_write(c.XREG[0], 0); uc.reg_write(PC, uc.reg_read(LR))
                hook(_cannot, a)
            a = X(CHANGE_TIME)
            if key == 'dq6': pass
            elif not a: e._record_missing('cheats: FieldStage::ChangeTime not found, "Stop the day / night cycle" has no effect')
            else:
                def _time(uc, ad, sz, u):
                    if self.on('stop_day_night') and not uc.reg_read(c.XREG[1]) & 0xffffffff: uc.reg_write(PC, uc.reg_read(LR))
                hook(_time, a)
            if key == 'dq5': self._joining(hook, u32, PC, LR)
            e._flush_tb('cheats')
        except Exception as ex: e._record_missing('cheats: hooks not installed: %s' % (ex,))

    def _joining(self, hook, u32, PC, LR):
        c, e = self.c, self.e; X = c.export; at = X(JOINING[0]); draws = [X(n) for n in JOIN]
        if not at or u32(at + JOINING[1]) != JOINING[2] or not all(draws): e._record_missing('cheats: unexpected MonsterParty::checkDropItem, "Monsters always want to join" has no effect'); return
        self.types = [r[MONSTER_TYPE] for r in table_rows(c, 'monster')]
        def _draw(uc, ad, sz, u):
            if self.on('always_join') and uc.reg_read(c.XREG[0]) & 0xffffffff: uc.reg_write(c.XREG[0], 1); uc.reg_write(PC, uc.reg_read(LR))
        for a in draws: hook(_draw, a)
        flags = X('_ZN6status13PlayerDataAll11playerFlag_E')
        def _first(uc, ad, sz, u):
            if not self.on('always_join'): return
            first = u32(uc.reg_read(c.XREG[19]) + JOINS_AT)
            if not 0 < first < len(self.types): return
            n = 3 * self.types[first] - 0x20          # (getFriendMonsterCountInMonster: its three characters)
            if sum(b & 1 for b in c.mem(flags + n, 3)) < 3: uc.reg_write(c.XREG[8], first)
        hook(_first, at + JOINING[1])

    def _harmful(self):
        rows = table_rows(self.c, 'action')
        self.harmful = frozenset(i for i, r in enumerate(rows) if r[ACTION_KIND[self.key]] in AILMENTS[self.key])
        return bool(self.harmful)

    def _names(self, kind, file):
        from ports.dq456.debug.catalog import mpt_entries
        try: last = max(mpt_entries(self.c.fs.names[file].read(file)), default=-1)
        except Exception: return {}
        return {n: t for n in range(last + 2) for t in (CH.engine_text(self.c, kind, n),) if t}

    def jobs(self):
        return [(j, CH.engine_text(self.c, JOB_NAME, j) or '#%d' % j) for j in JOBS] if self.key == 'dq6' else []

    def master(self, n, jobs):
        """DQ VI: the member `n` at the last rank of these vocations, what each rank teaches learned (HaveStatusInfo::addJobAction: the rank of the vocation it has; its own comes back)."""
        hs = self.status(n)
        if hs is None: return False
        c, info = self.c, hs - self.STATUS_IN_INFO; have = info + HAVE_JOB; own = bytes(c.mem(have + 4, 4))
        for j in jobs:
            c.mem_w(have + 4, struct.pack('<I', j))
            for rank in range(1, RANKS + 1):
                c.call(c.export(SET_JOB_LEVEL), have, j, rank, label='HaveJob::setJobLevel'); c.call(c.export(LEARN_JOB), info, 0, label='HaveStatusInfo::addJobAction')
        c.mem_w(have + 4, own)
        return True

    def monsters(self):
        """[(monster number, name)]: the monsters of the random encounters."""
        if getattr(self, '_monsters', None) is None:
            from ports.dq456.debug.catalog import MONSTER_TEXT
            from ports.dq456.randomizer import encounters as RN
            try: numbers = RN.Catalog.from_files(lambda n: self.c.fs.names[n].read(n), (), self.key).all          # (no script: they only give the bosses)
            except Exception: numbers = []
            self._monsters = [(m, (CH.engine_text(self.c, MONSTER_TEXT, m) or '#%d' % m).replace('$', '')) for m in numbers]
        return self._monsters
