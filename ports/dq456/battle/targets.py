"""Whom the party's commands of a turn aim at, what the enemies are in and how well an action works on them: read in the engine while the player gives the commands (the enhanced game: `on`), for
what the port shows over them (window/battle_marks.py).

- The engine keeps, for an action on one enemy, the group chosen alone, and draws the enemy itself as the turn starts (BattleSelectTarget, one of the group's at random). Here he is chosen while the
  command is given, so that he can be shown: the player's choice (`picks`), else one of the group at random, by the engine's own random number at the start of the turn's commands (which it leaves as it
  is: a battle played again from the history aims at the same ones). The engine's draw then takes him, as long as he is still there; if not, its own.
- A blow (the attack, the abilities like it) is given by the engine at the moment it falls, whatever was drawn: to none out of action if it can, then, of those it fells, to the one with the most HP, else
  to the one it leaves with the fewest (`_best`). So he is shown as the blows given before his will leave them, and only among those as good (DQ IV: the first its draws make the best; DQ V, VI: the first
  of them) the engine takes the one shown; the player's own choice always.
- With "Automatic target" off (`manual`), an action on one enemy opens the list of the groups even when there is one group alone, as soon as it has two enemies: the engine compares the number of groups
  (HOOKS), seen as two. The choice of the enemy in it is the window's.
Instructions checked, otherwise no effect (Engine._record_missing)."""
import collections
import struct
import zlib

import unicorn

from hub import odds
from ports.dq456 import games as GM
from ports.dq456.battle import battle_history as BH
from ports.dq456.core.engine_layout import data_refs

AIM = -2                                               # (the port of Engine.send_menu for a target chosen: kept in a battle's recording, never sent to the engine)
ATTACK, SPELL, ITEM = 0, 2, 3                          # a command's kind
ONE, GROUP = 1, 2                                      # whom an action aims at (UseAction::getUseArea; more: all)
STATUS = 12                                            # the size of an entry of StatusChange (its first bit: on), one a kind of action
Enemy = collections.namedtuple('Enemy', 'at slot number group hp hp_max statuses letter', defaults=(0,))          # its record, its place among the drawn monsters, its number, its group, its HP, the kinds of actions it is under, its letter in the messages (0: A)

# The places in each engine. member: a CharacterStatus' command (its kind, its action or its item's place, the group; DQ VI: its action too); info, inventory: its HaveStatusInfo, its items in it;
# enemy: its place among the drawn monsters, the byte "gone" (None: no such one), its HP and the most, its statuses, its letter; actions: a row's use (byte, first bit: 3, an enemy) and area (byte, first bit);
# list: the lists of the spells and of the items: the page (function, offset of its `adrp`), the spells shown (function; None: in the menu itself, its page and spells);
# groups: where the engine compares the number of groups: (function, offset, instruction, its register, the register of the action or the area, or None: an attack);
# draw: where the enemy is drawn: (function, offset, instruction, the list of those possible from the stack, the register of the one drawn; None: he is in x0 himself);
# blow: an action's row says it is one (byte, bit), what an enemy is put out of action by, where the one it goes to was found: (function, offset, instruction), and is kept
LAYOUTS = {
    'dq4': dict(control=('_ZN23BattleMenuPlayerControl12getSingletonEv', True), judge=('_ZN15BattleMenuJudge12getSingletonEv', True), commanding='_ZN15BattleMenuJudge18isCommandingPlayerEi',
                command=(0x49c, 0x4a0, 0x4a4, None), info=0x10, inventory=0x78, weapon=(0x160, 0x27, 0x28), attack=0x47,
                enemy=dict(slot=0x51c, gone=0x4b4, hp=0x7a, hp_max=0x7c, statuses=0x1a8, kinds=54, letter=0x520), use=(0x43, 5), area=(0x44, 0),
                open='_ZN11MenuManager10isOpenMenuEP8MenuBase', spells=('gBattleMenu_MAGIC', 0x1e, 0x28), items=('gBattleMenu_ITEM', '_ZN15BattleMenu_ITEM10menuUpdateEv', 0x2cc),
                groups=(('_ZN21BattleMenu_ACTIONMENU12selectAttackEv', 0x40, 0x71000adf, 22, None), ('_ZN16BattleMenu_MAGIC8useMagicEv', 0xd0, 0x7100091f, 8, ('action', 20)),
                        ('_ZN15BattleMenu_ITEM13selectUseItemEv', 0x12c, 0x7100051f, 8, ('area', 22))),
                draw=('_ZN18BattleSelectTarget12setTargetOneEP23BattleSelectTargetParam', 0x338, 0xaa0003e2, None, None),
                blow=dict(row=(0x40, 2), out=(9, 20), at=('_ZN18BattleSelectTarget25setTargetSpecialToMonsterEPN6status14UseActionParamE', 0x14c, 0xf94002e8), kept='_ZN18BattleSelectTarget14specialTarget_E')),
    'dq5': dict(control=('_ZN4menu23BattleMenuPlayerControl11m_singletonE', False), judge=('_ZN4menu15BattleMenuJudge11m_singletonE', False), commanding='_ZN4menu15BattleMenuJudge18isCommandingPlayerEi',
                command=(0x4ac, 0x4b0, 0x4b4, None), info=0x10, inventory=0xf0, weapon='_ZN3btl18BattleSelectTarget13setWeaponAreaEPN6status15CharacterStatusEi', attack=0x47,
                enemy=dict(slot=0x52c, gone=0x4c8, hp=0xf4, hp_max=0xf6, statuses=0x1e8, kinds=50, letter=0x530), use=(0x3d, 0), area=(0x3d, 3),
                open='_ZN4ardq11MenuManager10isOpenMenuEPNS_8MenuBaseE', spells=('_ZN4menu17gBattleMenu_MAGICE', '_ZN4menu16BattleMenu_MAGIC17setActiveMagicPosEi', '_ZN4menu16BattleMenu_MAGIC8useMagicERN6status14HaveStatusInfoE', 4),
                items=('_ZN4menu16gBattleMenu_ITEME', '_ZN4menu15BattleMenu_ITEM10menuUpdateEv', 0x194),
                groups=(('_ZN4menu21BattleMenu_ACTIONMENU12selectAttackEv', 0x54, 0x71000b1f, 24, None),
                        ('_ZN4menu16BattleMenu_MAGIC8useMagicERN6status14HaveStatusInfoE', 0xac, 0x7100091f, 8, ('action', 20)), ('_ZN4menu15BattleMenu_ITEM13selectUseItemEv', 0xe4, 0x7100051f, 8, ('area', 21))),
                draw=('_ZN3btl18BattleSelectTarget17setPersonalTargetEPNS_23BattleSelectTargetParamE', 0x250, 0x910083e8, 0x20, 20),
                blow=dict(row=(0x39, 6), out=(18, 20, 19, 31), at=('_ZN3btl18BattleSelectTarget25setTargetSpecialToMonsterEPN6status14UseActionParamE', 0x1d4, 0xaa1303e0), kept='_ZN3btl18BattleSelectTarget14specialTarget_E')),
    'dq6': dict(control=('_ZN4menu23BattleMenuPlayerControl12getSingletonEv', True), judge=('_ZN4menu15BattleMenuJudge11m_singletonE', False), commanding='_ZN4menu15BattleMenuJudge18isCommandingPlayerEi',
                command=(0x8, 0xc, 0x10, 0x20), info=0x70, inventory=0xd8, weapon='_ZN3btl18BattleSelectTarget13setWeaponAreaEPN6status15CharacterStatusEi', attack=0x46,
                enemy=dict(slot=0x5d4, gone=None, hp=0x130, hp_max=0x132, statuses=0x274, kinds=60, letter=0x5d8), use=(0x4e, 3), area=(0x4f, 0),
                open='_ZN4ardq11MenuManager10isOpenMenuEPNS_8MenuBaseE', spells=('_ZN4menu16gBattleMenuMAGICE', '_ZN4menu15BattleMenuMAGIC17setActiveMagicPosEi', '_ZN4menu15BattleMenuMAGIC8useMagicERN6status14HaveStatusInfoE', 2),
                items=('_ZN4menu15gBattleMenuITEME', '_ZN4menu14BattleMenuITEM10menuUpdateEv', 0x194),
                groups=(('_ZN4menu20BattleMenuACTIONMENU12selectAttackEv', 0x44, 0x7100091f, 8, None),
                        ('_ZN4menu15BattleMenuMAGIC8useMagicERN6status14HaveStatusInfoE', 0xa4, 0x7100091f, 8, ('action', 20)), ('_ZN4menu14BattleMenuITEM13selectUseItemEv', 0xf0, 0x7100051f, 8, ('area', 21))),
                draw=('_ZN3btl18BattleSelectTarget17setPersonalTargetEPNS_23BattleSelectTargetParamE', 0x234, 0x910043e8, 0x10, 20),
                blow=dict(row=(0x49, 6), out=(20, 22, 21, 36), at=('_ZN3btl25BattleSelectSpecialTarget25setTargetSpecialToMonsterEPN6status14UseActionParamE', 0x224, 0xaa1303e0), kept='_ZN3btl25BattleSelectSpecialTarget14specialTarget_E')),
}
G_PARTY, MEMBER, G_MONSTER = '_ZN6status7g_PartyE', '_ZN6status11PartyStatus15getPlayerStatusEi', '_ZN6status9g_MonsterE'
MEMBERS = '_ZNK6status11PartyStatus8getCountEv', '_ZN6status11PartyStatus8getCountEv'          # (DQ IV's; DQ V and VI's)
GET_ITEM, ITEM_ACTION = '_ZNK6status12BaseHaveItem7getItemEi', '_ZN6status7UseItem18getBattleUseActionEi'
IS_EQUIPMENT, ROWS_V1, ROW_V1 = '_ZNK6status13HaveEquipment11isEquipmentEi', ('_ZN6status10excelParamE', 0x70), 0x48          # DQ IV: the table of the actions, its rows' size
STRENGTH, GUARD, TWICE = '_ZN6status14HaveStatusInfo9getAttackEi', '_ZN6status14HaveStatusInfo10getDefenceEi', '_ZN6status14HaveStatusInfo13isMultiAttackEv'
RAND, RNG_STATE = '_ZN2ar4randEi', 0x24b838            # (DQ IV: engine.RNG_STATE)
PARAM = dict(actor=0x120, group=0x134)                 # BattleSelectTargetParam: who acts, the group aimed at
# What an enemy is in, by the kinds of actions it is under (Enemy.statuses), in the order it is shown; a function: the sign of what it gives tells which one (raised, lowered).
CHANGED = '_ZN%s6status14HaveStatusInfo16get%sChangeEv'
STATES = {
    'dq4': {10: 'asleep', 9: 'stopped', 20: 'confused', 18: 'fizzled', 11: 'dazzled', 22: 'poisoned', 12: 'attack+', 24: ('defence', CHANGED % ('K', 'Defence')), 25: ('agility', CHANGED % ('K', 'Agility')),
            13: 'barrier', 14: 'mirror'},
    'dq5': {20: 'asleep', 19: 'stopped', 32: 'stopped', 31: 'confused', 29: 'fizzled', 21: 'dazzled', 33: 'poisoned', 34: 'envenomed', 22: 'attack+', 28: 'attack+', 23: ('defence', CHANGED % ('', 'Defence')),
            13: ('agility', CHANGED % ('', 'Agility')), 18: 'barrier', 25: 'barrier', 26: 'mirror', 39: 'mirror'},
    'dq6': {22: 'asleep', 50: 'asleep', 21: 'stopped', 31: 'stopped', 37: 'stopped', 36: 'confused', 34: 'fizzled', 23: 'dazzled', 24: 'dazzled', 38: 'poisoned', 39: 'envenomed', 25: 'attack+', 33: 'attack+',
            55: 'defence+', 56: 'defence-', 13: ('agility', CHANGED % ('', 'Agility')), 19: 'barrier', 20: 'barrier', 28: 'barrier', 29: 'mirror', 30: 'mirror', 41: 'mirror'}}
MONSTERS_V1 = 'assets/param/param_monster_monster.dat', 60          # DQ IV: the table of the monsters, its rows' size (after its first 4 bytes)
VERY, WELL = 90, 50                                    # percent: what works very well, well (hub/odds.py: how often, or the share of the damage that goes through)


class Targets:
    def __init__(self, engine):
        self.e, self.c = engine, engine.core; self.key = GM.profile().key; self.L = LAYOUTS[self.key]
        self.on = 0                                    # the enhanced game: the enemy aimed at is chosen with the command (the window: Game); 1: a recording of before the blows were too (2: now)
        self.manual = False                            # "Automatic target" off
        self.picks = {}                                # {(a member's place, a group): the place of the enemy the player chose among the engine's records}
        self.foes = []                                 # the enemies still there (Enemy)
        self.aims = None                               # what the turn's commands aim at: [(a member's place, its action, its area, [Enemy], still being chosen)]; None: no command being given
        self.member = -1                               # who is given his command
        self.seed = self.actor = 0; self.members = {}; self.weapons = {}; self.hurts = {}; self.commanded = set(); self.single = self.several = False
        self.ready = self._hooks()

    # --- the engine
    def _hooks(self):
        c, e, L = self.c, self.e, self.L; X = c.export
        u32 = lambda a: struct.unpack('<I', c.mem(a, 4))[0]
        hook = lambda fn, at: c.uc.hook_add(unicorn.UC_HOOK_CODE, fn, None, at, at)
        try:
            names = [L[k][0] for k in ('control', 'judge', 'spells', 'items', 'draw')] + [L['commanding'], L['open'], L['items'][1], G_PARTY, MEMBER, G_MONSTER, GET_ITEM, ITEM_ACTION] + [g[0] for g in L['groups']] + [L['blow']['at'][0], L['blow']['kept'], STRENGTH, GUARD, TWICE]
            wrong = [n for n in names if not X(n)] + [f for f, at, word, *_ in L['groups'] + (L['draw'], L['blow']['at']) if X(f) and u32(X(f) + at) != word]
            if wrong: e._record_missing('targets: unexpected %s, no target shown nor chosen' % ', '.join(wrong)); return False
            f, at, _w, stack, reg = L['draw']
            def _draw(uc, ad, sz, u):
                if not self.on: return
                param = uc.reg_read(c.XREG[19]); actor, = struct.unpack('<Q', c.mem(param + PARAM['actor'], 8)); m = self.members.get(actor)
                if m not in self.commanded: return
                group, = struct.unpack('<i', c.mem(param + PARAM['group'], 4)); kind, _p, own, _a = self._command(actor)
                if kind not in (ATTACK, SPELL, ITEM) or own != group: return          # (confused, or another action than the player's)
                foe = self.pick(m, group)
                if foe is None: return
                if stack is None:                      # (DQ IV: one of the enemies; the drawn one itself in x0)
                    if any(x.at == uc.reg_read(c.XREG[0]) for x in self.enemies()): uc.reg_write(c.XREG[0], foe.at)
                else:
                    possible = struct.unpack('<18Q', c.mem(uc.reg_read(unicorn.arm64_const.UC_ARM64_REG_SP) + stack, 144))
                    if foe.at in possible: uc.reg_write(c.XREG[reg], possible.index(foe.at))
            hook(_draw, X(f) + at); (f, at, _w), kept = L['blow']['at'], X(L['blow']['kept'])
            def _blow(uc, ad, sz, u):
                if self.on < 2: return
                actor, = struct.unpack('<Q', c.mem(uc.reg_read(c.XREG[19]), 8)); m = self.members.get(actor); given, = struct.unpack('<Q', c.mem(kept, 8)); there = self.enemies()
                best = next((x for x in there if x.at == given), None)
                if m not in self.commanded or best is None: return
                foe = self._own(there, m, best.group) or self._first([x for x in there if (x.group, x.hp, self._out(x)) == (best.group, best.hp, self._out(best))], best.group)
                if foe.at != given: c.mem_w(kept, struct.pack('<Q', foe.at))
            hook(_blow, X(f) + at)
            for f, at, _w, count, what in L['groups']:
                def _groups(uc, ad, sz, u, count=count, what=what):
                    if not self.manual or not self.on or not self.several: return
                    if what is None: one = self.single
                    else: v = uc.reg_read(c.XREG[what[1]]) & 0xffffffff; one = (v if what[0] == 'area' else self.area(v)) == ONE
                    if one: uc.reg_write(c.XREG[count], max(2, uc.reg_read(c.XREG[count]) & 0xffffffff))
                hook(_groups, X(f) + at)
            e._flush_tb('targets')
            return True
        except Exception as ex: e._record_missing('targets: hooks not installed: %s' % (ex,)); return False

    def _place(self, entry):
        """The address of a menu's object: (a symbol, True: a function that gives it)."""
        name, called = entry; a = self.c.export(name)
        return self.c.call(a, label=name) if called else a

    def setup(self):
        """What does not change, read at the first battle."""
        if getattr(self, 'control', None) is not None: return
        c, L = self.c, self.L; X = c.export
        self.judge = self._place(L['judge']); self.monsters = X(G_MONSTER)
        if self.key == 'dq4':
            at, = struct.unpack('<Q', c.mem(X(ROWS_V1[0]) + ROWS_V1[1], 8)); raw = c.mem(at, ROW_V1 * self.count()); self.rows = [raw[i:i + ROW_V1] for i in range(0, len(raw), ROW_V1)]
            self.spell_page = X(L['spells'][0]) + L['spells'][1]; self.spells, self.spell_size = X(L['spells'][0]) + L['spells'][2], 4; self.rng = c.LIB_BASE + RNG_STATE
        else:
            from ports.dq456.core.cheats_v2 import table_rows
            self.rows = table_rows(c, 'action'); _m, page, use, self.spell_size = L['spells']
            self.spell_page = c.LIB_BASE + data_refs(c, X(page))[0]; self.spells = c.LIB_BASE + data_refs(c, X(use))[0]; self.rng = c.LIB_BASE + data_refs(c, X(RAND))[0]
        self.item_page = c.LIB_BASE + data_refs(c, X(L['items'][1]) + L['items'][2])[0]
        self.control = self._place(L['control'])

    def count(self):
        from ports.dq456.core.cheats import ACTIONS
        return max(0, min(0x1000, struct.unpack('<i', self.c.mem(self.c.export(ACTIONS), 4))[0]))

    # --- the enemies, the actions
    def enemies(self):
        n, start, step, number, group = BH.LAYOUTS[self.key]['monsters']; E = self.L['enemy']; out = []
        raw = self.c.mem(self.monsters + start, n * step)
        for i in range(n):
            r = raw[i * step:(i + 1) * step]; i32 = lambda o: struct.unpack_from('<i', r, o)[0]; hp, most = struct.unpack_from('<H', r, E['hp'])[0], struct.unpack_from('<H', r, E['hp_max'])[0]
            if i32(number) == -1 or not hp or (E['gone'] is not None and r[E['gone']] & 1): continue
            out.append(Enemy(self.monsters + start + i * step, i32(E['slot']), i32(number), i32(group), hp, most, tuple(k for k in range(E['kinds']) if r[E['statuses'] + STATUS * k] & 1), i32(E['letter'])))
        return out

    def aimed(self, action):
        """Is an action one against the enemies?"""
        at, bit = self.L['use']; return 0 < action < len(self.rows) and self.rows[action][at] >> bit & 7 == 3

    def area(self, action):
        at, bit = self.L['area']; return self.rows[action][at] >> bit & 7 if 0 < action < len(self.rows) else 0

    def states(self, foe):
        """What an enemy is in: STATES' names, a raise or a fall "+" or "-", each once."""
        out = []
        for kind, name in STATES[self.key].items():
            if kind not in foe.statuses: continue
            if isinstance(name, tuple):
                change = self.c.call(self.c.export(name[1]), foe.at + self.L['info'], label=name[0]) & 0xffff; name = name[0] + ('-' if change & 0x8000 else '+')
            if name not in out: out.append(name)
        return out

    def _row(self, foe):
        """An enemy's row in the table of the monsters."""
        if getattr(self, 'beasts', None) is None:
            if self.key == 'dq4': raw = self.c.fs.names[MONSTERS_V1[0]].read(MONSTERS_V1[0])[4:]; self.beasts = [raw[i:i + MONSTERS_V1[1]] for i in range(0, len(raw), MONSTERS_V1[1])]
            else:
                from ports.dq456.core.cheats_v2 import table_rows
                self.beasts = table_rows(self.c, 'monster')
        return self.beasts[foe.number] if 0 <= foe.number < len(self.beasts) else None

    def works(self, action, foe):
        """How well an action works on an enemy: 'very', 'well', 'little', 'not', by its real numbers (hub/odds.py). None: nothing resists it, an attack's blow among them."""
        row = self._row(foe)
        if row is None or action == self.L['attack'] or not 0 < action < len(self.rows): return None
        key = 'mobile/' + self.key; family, how = odds.works(key, self.rows[action])
        if not how: return None
        n = next(iter(how.values()))[odds.levels(key, row)[family] if family is not None else 0]
        return 'very' if n >= VERY else 'well' if n >= WELL else 'little' if n else 'not'

    def _weapon(self, actor):
        """Whom a member's attack aims at: one, a group or all, by its weapon."""
        c, L = self.c, self.L
        if self.key != 'dq4': return c.call(c.export(L['weapon']), actor, L['attack'], label='setWeaponArea') & 0xffffffff
        at, *known = L['weapon']; has = c.export(IS_EQUIPMENT)
        return next((area for area, item in zip((GROUP, GROUP + 1), known) if c.call(has, actor + at, item, label='isEquipment') & 1), ONE)

    def _command(self, actor):
        """A member's command: (its kind, its action or its item's place, the group it aims at (-1: not chosen), its action where the engine keeps it)."""
        at = self.L['command']; u = lambda o: struct.unpack('<i', self.c.mem(actor + o, 4))[0]
        return u(at[0]), u(at[1]), u(at[2]), u(at[3]) if at[3] is not None else None

    def action(self, actor):
        """The action a member was given (0: none)."""
        kind, param, _g, own = self._command(actor)
        if kind == ATTACK: return self.L['attack']
        if kind == SPELL: return own if own is not None else param
        if kind == ITEM: return own if own is not None else self._item_action(actor, param)
        return 0

    def _item_action(self, actor, place):
        c = self.c; item = c.call(c.export(GET_ITEM), actor + self.L['info'] + self.L['inventory'], place, label='getItem') & 0xffff
        return c.call(c.export(ITEM_ACTION), item, label='getBattleUseAction') & 0xffff if item else 0

    def shown(self, button):
        """The action of a line of the list of spells or of items on the screen (0: none)."""
        c, X = self.c, self.c.export; s16 = lambda a: struct.unpack('<h', c.mem(a, 2))[0]
        is_open = lambda menu: c.call(X(self.L['open']), X(menu), label='isOpenMenu') & 1
        if button is None or not 0 <= button < 4: return 0
        if is_open(self.L['items'][0]): return self._item_action(self.actor, 4 * max(0, s16(self.item_page)) + button)
        i = 4 * max(0, s16(self.spell_page)) + button
        return struct.unpack('<i', c.mem(self.spells + 4 * i, 4))[0] if self.spell_size == 4 else s16(self.spells + 2 * i)

    # --- the turn's commands
    def pick(self, member, group):
        """The enemy a member's action on one enemy of a group aims at (None: none left there)."""
        there = [x for x in self.enemies() if x.group == group]; own = self._own(there, member, group)
        if own or not there: return own
        return self._one(there, member, group) if self.on > 1 else there[zlib.crc32(struct.pack('<3I', self.seed, member, group)) % len(there)]

    def _own(self, there, member, group):
        """The one the player chose, if he is still there."""
        own = self.picks.get((member, group)); return next((x for x in there if x.at == own), None)

    def _one(self, of, *what):
        """One of them at random, the same as long as he is among them."""
        return max(of, key=lambda x: zlib.crc32(struct.pack('<%dI' % (len(what) + 2), self.seed, *what, x.slot & 0xffffffff)))

    def _first(self, of, group):
        """The one a blow goes to of those as good as each other."""
        return self._one(of, group) if self.key == 'dq4' else of[0]

    def _out(self, foe): return [k in foe.statuses for k in self.L['blow']['out']]

    def _best(self, there, hurts, left):
        """Of a group's, those a blow goes to, as the engine gives it (hurts: what it takes off each; left: the HP the blows before it leave them)."""
        hp = lambda x: left.get(x.at, x.hp); there = [x for x in there if hp(x) > 0] or there
        for kind in self.L['blow']['out']: there = [x for x in there if kind not in x.statuses] or there
        falls = [x for x in there if hp(x) <= hurts(x)]; best = max(map(hp, falls)) if falls else min(hp(x) - hurts(x) for x in there)
        return [x for x in falls if hp(x) == best] if falls else [x for x in there if hp(x) - hurts(x) == best]

    def _blow_on(self, member, actor, group, left):
        """The enemy a member's blow on a group goes to, its HP then told in `left` (None: none left there)."""
        there = [x for x in self.enemies() if x.group == group]; info = self.L['info']
        if not there: return None

        def hurts(foe):                                # (half of what its attack has over half of his defence, once a turn)
            if (actor, foe.at) not in self.hurts:
                of = lambda what, who: self.c.call(self.c.export(what), who + info, 0, label=what) & 0xffff
                self.hurts[actor, foe.at] = max(0, of(STRENGTH, actor) - of(GUARD, foe.at) // 2) // 2
            return self.hurts[actor, foe.at]
        foe = self._own(there, member, group) or self._first(self._best(there, hurts, left), group)
        left[foe.at] = left.get(foe.at, foe.hp) - hurts(foe); return foe

    def choose(self, member, group, enemy):
        """The player's choice; through Engine.send_menu, which keeps it in the battle's recording."""
        n, start, step, *_ = BH.LAYOUTS[self.key]['monsters']
        self.e.send_menu(AIM, member, group, (enemy.at - self.monsters - start) // step)

    def received(self, member, group=0, place=0):
        if member < 0: self.on = -member; return       # (a battle played again: its targets were chosen here)
        _n, start, step, *_ = BH.LAYOUTS[self.key]['monsters']; self.picks[(member, group)] = self.monsters + start + step * place

    def groups(self): return sorted({x.group for x in self.foes})          # (the lists' buttons, in their order)

    def step(self, choosing=None, commands=True):
        """After an engine step of a battle; `choosing`: the button lit in the list of the groups, when it is open; `commands`: a window of the commands is shown (the engine says so before the
        first turn too)."""
        self.setup(); c = self.c; self.foes = self.enemies(); was, self.member = self.member, struct.unpack('<i', c.mem(self.control, 4))[0]; m = self.member
        self.several = len(self.foes) > 1
        if not 0 <= m < 4 or (was < 0 and not commands): self.member, self.aims = -1, None; return
        if was < 0:                                    # (a turn begins)
            if self.on: self.e.send_menu(AIM, -self.on)
            self.picks.clear(); self.hurts.clear(); self.seed, = struct.unpack('<I', c.mem(self.rng, 4)); party = c.export(G_PARTY)
            there = min(4, c.call(c.export(MEMBERS[0]) or c.export(MEMBERS[1]), party, label='getCount') & 0xffffffff)
            self.members = {c.call(c.export(MEMBER), party, i, label='getPlayerStatus'): i for i in range(there)}; self.weapons = {a: self._weapon(a) for a in self.members}
            self.commanded = {i for i in range(there) if c.call(c.export(self.L['commanding']), self.judge, i, label='isCommandingPlayer') & 1}
        actors = {i: a for a, i in self.members.items()}; self.actor = actors.get(m, 0); self.single = self.weapons.get(self.actor) == ONE; self.aims = []; left = {}; at, bit = self.L['blow']['row']
        for i in range(m + 1):
            a = actors.get(i)
            if i not in self.commanded or (i == m and choosing is None): continue
            _k, _p, group, _a = self._command(a); action = self.action(a)
            if not self.aimed(action): continue
            if i == m:
                groups = self.groups()
                if not 0 <= choosing < len(groups): continue
                group = groups[choosing]
            area = self.weapons[a] if action == self.L['attack'] else self.area(action)
            blow = self.on > 1 and self.rows[action][at] >> bit & 1 and not c.call(c.export(TWICE), a + self.L['info'], label='isMultiAttack') & 1          # (one that falls twice: as it was drawn)
            one = None if area > ONE else [self._blow_on(i, a, group, left) if blow else self.pick(i, group)]
            self.aims.append((i, action, area, [x for x in one or [x for x in self.foes if area > GROUP or x.group == group] if x is not None], i == m))
