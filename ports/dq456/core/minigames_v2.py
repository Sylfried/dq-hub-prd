"""Dragon Quest V and VI's casino and minigames, for the achievements (read-only hooks; Engine.casino_events, as DQ IV's Engine._casino_watch_hooks; core/progress.py takes them):

- 'jackpot': CasinoSlot::setBigBingoAnim, the slot machines' top line alone (a line paid 10000 or more: Casino_SlotMachine::getResultCoin);
- 'double_limit': double or nothing left with DOUBLE_TOKENS tokens or more (MaterielMenu_POKER_HIGHANDLOW::selectNo, where its winnings, + 0x28, are given; DQ V sets no end to it);
- 'long_shot': a monster arena bet won on the highest odds (StadiumResultTask::execute, its winning branch; FightStadiumManager: the monsters, a short each, -1 for none, their odds at + 0x10; the one
  backed: g_StadiumData + 0xe);
- 'race_first': the player's own slime first (MaterielMenu_RaceResult::checkResult; g_RaceData + 0x40: 1 for such a race, + 0x55 its place); 'race_win': a slime race's bet that pays RACE_TOKENS tokens
  or more (+ 0x54: won; + 0x3c its coins, + 0x4c its odds, in tenths);
- 'tnt.<board>': a T'n'T board's goal reached (SugorokuPanelFinish::setup), the board by its maps' first two letters.
DQ VI: the slot machines' top line too (CasinoSlotFrame::getResultAllCoin); double or nothing left with DOUBLE_TOKENS or more (MaterielMenuPokerSelectcard::messageUpdate, where its winnings, + 0x28, begin to
be paid)."""
import struct

import unicorn

DOUBLE_TOKENS, RACE_TOKENS = 10000, 1000
JACKPOT, SELECT_NO, STADIUM, MANAGER, STADIUM_DATA, RACE, RACE_DATA, GOAL = (
    '_ZN6casino10CasinoSlot15setBigBingoAnimEv', '_ZN4menu29MaterielMenu_POKER_HIGHANDLOW8selectNoEv', '_ZN3btl17StadiumResultTask7executeEv', '_ZN4menu19FightStadiumManager11m_singletonE', 'g_StadiumData',
    '_ZN4menu23MaterielMenu_RaceResult11checkResultEv', 'g_RaceData', '_ZN3twn19SugorokuPanelFinish5setupEv')
TAKEN, TAKEN_WORD = 0x54, 0xb9402a62                          # selectNo: ldr w2, [x19, #0x28] (the winnings)
PAID = ('_ZN4menu27MaterielMenuPokerSelectcard13messageUpdateEv', 0x140, 0x528000e8)          # DQ VI: mov w8, #7 (the winnings are paid next)
WON, WON_WORD = 0x14c, 0x52800028                             # StadiumResultTask::execute: mov w8, #1 (the bet won)


def watch(engine, key):
    c = engine.core; X = c.export; events = engine.casino_events = []
    word = lambda a: struct.unpack('<I', c.mem(a, 4))[0]
    def hook(name, fn, at=0, expected=None):
        a = X(name)
        if not a or (expected is not None and word(a + at) != expected): engine._record_missing('casino: unexpected %s, its achievement will not unlock' % name); return
        c.uc.hook_add(unicorn.UC_HOOK_CODE, fn, None, a + at, a + at)
    def jackpot(uc, ad, sz, u): events.append('jackpot')
    def double(uc, ad, sz, u):
        if word(uc.reg_read(c.XREG[19]) + 0x28) >= DOUBLE_TOKENS: events.append('double_limit')
    def stadium(uc, ad, sz, u):
        m = X(MANAGER); chosen = struct.unpack('<b', c.mem(X(STADIUM_DATA) + 0xe, 1))[0]
        ids, odds = struct.unpack('<4h', c.mem(m, 8)), struct.unpack('<4h', c.mem(m + 0x10, 8))
        there = [o for i, o in zip(ids, odds) if i != -1]
        if 0 <= chosen < 4 and ids[chosen] != -1 and odds[chosen] >= max(there): events.append('long_shot')
    def race(uc, ad, sz, u):
        d = X(RACE_DATA)
        if c.mem(d + 0x40, 1)[0] == 1:
            if c.mem(d + 0x55, 1)[0] == 1: events.append('race_first')
        elif c.mem(d + 0x54, 1)[0] == 1 and word(d + 0x3c) * struct.unpack('<H', c.mem(d + 0x4c, 2))[0] // 10 >= RACE_TOKENS: events.append('race_win')
    def goal(uc, ad, sz, u):
        if engine.state.game_map: events.append('tnt.' + engine.state.game_map[:2])
    hook(JACKPOT, jackpot)
    if key == 'dq6': hook(PAID[0], double, *PAID[1:])
    else: hook(SELECT_NO, double, TAKEN, TAKEN_WORD); hook(STADIUM, stadium, WON, WON_WORD); hook(RACE, race); hook(GOAL, goal)
    engine._flush_tb('casino')
