"""What casting a spell or using an ability says and sounds out of a battle, as the game's own menu does it in Dragon Quest IV, V and VI (the hub's Skills tab): asked by core/map_state.py once the party is in a place."""
import struct

import unicorn

MANAGER, ROOT, MOVE = ({'dq4': name4, 'dq5': name5} for name4, name5 in (
    ('gTownMenuItemUseManager', '_ZN4menu23gTownMenuItemUseManagerE'),
    (('gTownMenu_MAGIC_ROOT', '_ZN19TownMenu_MAGIC_ROOT16useMagicNoTargetEv'), ('_ZN4menu20gTownMenu_MAGIC_ROOTE', '_ZN4menu19TownMenu_MAGIC_ROOT16useMagicNoTargetEv')),
    (('gTownMenu_MAGIC_MOVE', '_ZN19TownMenu_MAGIC_MOVE8moveTownEv'), ('_ZN4menu20gTownMenu_MAGIC_MOVEE', '_ZN4menu19TownMenu_MAGIC_MOVE8moveTownEv'))))
# the menu of magic's own choices, in MANAGER: who casts, which line of the list, the list's first action, whether everyone is aimed at; the same of the list of places (Zoom's)
CHOICE = {'dq4': ((0x76, 'B', 0), (0x9e, 'B', 0), (0x7c, 'H', None), (0xa5, 'B', 0)), 'dq5': ((0x56, 'B', 0), (0x5a, 'B', 0), (0x70, 'H', None), (0x63, 'B', 0))}
# where the menu takes the one it is for (DQ VI gives it to useMagic): a function, how far in it, the instruction there (none: its entry), the register that says who
TARGET = {'dq4': ('_ZN19TownMenu_MAGIC_ROOT16useMagicNoTargetEv', 0x134, 0xf9421400, 1), 'dq5': ('_ZN4menu14MenuStatusInfo14usePlayerMagicERN6status14UseActionParamEiii', 0, None, 2)}
PLACE = {'dq4': ((0x3e, 'B', 0), (0x42, 'H', None)), 'dq5': ((0x2a, 'B', 0), (0x36, 'B', 0))}
ZOOM = {'dq4': 203, 'dq5': 129, 'dq6': 179}
QUIET = '_ZN4menu14MenuStatusInfo23setResultMessageEnable_E'
USED, PARAM = '_ZN4menu25gTownMenuMagicSelectMagicE', 0x20       # DQ VI: where its menu keeps what is being used
MODE, PARTY = '_ZN4menu14MenuStatusInfo7setModeENS0_11ACCESS_MODEE', ('_ZN6status11PartyStatus13setBattleModeEv', '_ZN6status7g_PartyE')
SAYS = '16TownMenu_MESSAGE', ('10addMessageEi', '16addMessageNOWAITEi', '16addMessageSerialEi')
SOUND, WORDS = '_ZN12SoundManager6playSeEi', 300                 # (300: the phone's own for a window of words)
STEPS, STILL, EVERY = 400, 40, 8                                 # DQ VI: its messages come one after another: steps at most, without anything new, between two presses


class Caster:
    """One for an engine: its functions are watched once."""

    def __init__(self, engine, key, text, macro):
        self.e, self.key, self.said, self.sounds, self.macros, self.target = engine, key, [], [], [], 0
        c = engine.core; number = lambda i: struct.unpack('<i', struct.pack('<I', c.uc.reg_read(c.XREG[i]) & 0xffffffff))[0]      # noqa: E731
        says = lambda: self.said.append([0, number(1), [list(m) for m in self.macros]])      # noqa: E731
        for at, fn in ((c.export(text + '9setMACRO0Eiiiii') + macro, lambda: self.macros.append([number(i) for i in range(6)])), (c.export(text + '10resetMacroEv'), self.macros.clear),
                       (c.export(SOUND), lambda: number(0) != WORDS and self.sounds.append([0, number(0)])), *((c.export(('_ZN' if key == 'dq4' else '_ZN4menu') + SAYS[0] + name), says) for name in SAYS[1])):
            c.uc.hook_add(unicorn.UC_HOOK_CODE, lambda uc, a, size, user, fn=fn: fn(), None, at, at)
        if key in TARGET:
            name, at, code, who = TARGET[key]; at += c.export(name)
            if code is None or struct.unpack('<I', c.mem(at, 4))[0] == code:
                def aimed(uc, a, size, user):
                    if self.target and c.uc.reg_read(c.XREG[who]) & 0xffffffff != 0xffffffff: c.uc.reg_write(c.XREG[who], self.target)
                c.uc.hook_add(unicorn.UC_HOOK_CODE, aimed, None, at, at)
        engine._flush_tb('what a menu says')

    def call(self, name, *args):
        return self.e.core.call(self.e.core.export(name), *args, label=name)

    def cast(self, action, target=0, everyone=False):
        """By the party's first member, for the one `target` of the party (0: itself) or for everyone: {said: [[0, a message's number, what it is made of]], sounds: [[0, a sound]]}."""
        self.said, self.sounds, self.target, c = [], [], target, self.e.core; self.macros.clear()
        self.call(PARTY[0], c.export(PARTY[1]))
        if self.key != 'dq4': self.call(MODE, 2)
        if self.key == 'dq6':
            if action == ZOOM[self.key]: c.mem_w(c.export(QUIET), b'\0')      # (TownMenuMagicMove::moveTown: under a roof the party bumps its head, without a word)
            param = c.export(USED) + PARAM; self.call('_ZN4menu14MenuStatusInfo8useMagicERN6status14UseActionParamEiiii', param, 0, 0xffffffff if everyone else target, 0, action)
            flow, last, n = self.call('_ZN6action23NormalActionFlowManager12getSingletonEv'), 0, 0
            while self.call('_ZN4args21SequentialTaskManager7executeEv', flow) & 1 and n < STEPS and n - last < STILL:
                was = len(self.said); k = self.e_key if n % EVERY == EVERY - 1 else 0; self.e.step(k, k); n += 1
                if len(self.said) > was: last = n
        else:
            zoom = action == ZOOM[self.key]
            for at, kind, value in (PLACE if zoom else CHOICE)[self.key]: c.mem_w(c.export(MANAGER[self.key]) + at, struct.pack('<' + kind, action if value is None else value))
            if everyone: c.mem_w(c.export(MANAGER[self.key]) + CHOICE[self.key][-1][0], b'\1')
            menu, fn = (MOVE if zoom else ROOT)[self.key]; self.call(fn, c.export(menu))
        return {'said': self.said, 'sounds': self.sounds}

    @property
    def e_key(self):
        from ports.dq456.core import engine
        return engine.A
