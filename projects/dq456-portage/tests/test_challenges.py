"""Dragon Quest IV's challenges (core/challenges.py; chosen in a new game's panel: persistence/game_rules.py, menus/pause.py): the original engine runs under Unicorn.

    DQ_APK=<folder of the patched APKs> DQ_SAVES=<folder of the saves> python3 tests/test_challenges.py

Without these two variables, the engine tests are skipped. The saves are only opened read-only: the engine writes to a temporary folder. The engine tests take the
first save whose party has a member who levels up and a guest (DQ IV's chapter 1: Ragnar and Healie), as tests/test_cheats.py.
What is measured:
  - "No weapons", "No armour": what the hero wears of them is taken off after a step (the game's own, every slot), and nothing of them can be worn;
  - "No purchases", "No weapons" in a weapon shop (MaterielMenu_SHOP_MANAGER::openShopMenu(2)): an item bought gets the shopkeeper's "not enough money", nothing bought;
  - "Permadeath": the party wiped out (Global::endBattle(1)) is noted; the adventure's end goes to the title screen, its logs erased (profile::SaveLoad::killbank);
  - "The party falls with its main character": the hero fallen in a battle, every member falls (then the game's own wipe-out, as when the last member falls);
  - "No items": a medicinal herb used in the field and in a battle: "But nothing happens.", the herb kept, no HP back; an important item stays usable;
  - "No magic": a spell chosen in the field or in a battle: the game's "cannot cast this spell at the moment", no MP spent; the members the game controls cast
    nothing (their HP low: a healer casts without the challenge); the menu's "Heal all" heals no one.
These last ones take the first save whose party has the hero and two other members (DQ IV's chapter 5), as "The party falls with its main character"."""
import os, struct, sys, tempfile, unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dq456_pc.core import engine as ENGINE
from dq456_pc.core import challenges as CL
from dq456_pc.persistence import game_rules as GR

APK, SAVES = os.environ.get('DQ_APK'), os.environ.get('DQ_SAVES')
WEAPON_SHOP = 2                                                              # (DQ IV: the first weapon shop)
HERB, MAGIC_KEY = 111, 124                                                   # (DQ IV's items: a medicinal herb; the magic key, an important item)
BTN_MENU = 0x800
NOTHING_HAPPENS = (802155, 801385)                                           # "But nothing happens.": in the field, in a battle
COMMANDS, ITEMS, CHOICES, TARGETS = 3, 9, 8, 5                              # the field menu's window types: its commands, a member's items, the lines of what was chosen
                                                                             # (an item's commands, the spells, the "Misc." lines), the members to aim at
MAGIC, ITEM, MISC = 1, 2, 5                                                  # their cells in the commands; "Use", the first spell, "Heal all": cell 0 of theirs
METAL_KING = 140                                                             # (a monster the party hurts by 1 point a hit: the battle lasts, the cheat
                                                                             # "Enemies frozen" keeps it from fleeing)
FIGHT, B_MAGIC, B_ITEMS = -1, 1, 2                                           # a battle's "Fight" (its first line), then the member's "Magic", "Items"


class Lists(unittest.TestCase):
    def test_challenges(self):
        self.assertEqual(GR.CHALLENGES, ('no_purchases', 'no_weapons', 'no_armor', 'no_items', 'no_magic', 'permadeath', 'leader_down', 'no_church', 'no_bank'))
        self.assertEqual(CL.LEADERS, ((1, 2), (3, 4, 7, 8, 9)))


@unittest.skipUnless(APK and SAVES, 'real engine: DQ_APK=<folder of the patched APKs> DQ_SAVES=<folder of the saves>')
class RealEngine(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import test_cheats as TC
        TC.RealEngine.setUpClass(); cls.t = TC.RealEngine('test_heal')
        cls.eng, cls.c, cls.ch = cls.t.eng, cls.t.c, cls.t.eng.challenges

    def setUp(self): self.t.setUp(); self.ch.set(()); self.ch.wiped = False; self.eng.step_calls = None

    def hsi(self, n): return self.t.ch.status(n) - CL.HAVE_STATUS + CL.HAVE_STATUS_INFO

    def worn(self, n): return bytes(self.c.mem(self.hsi(n) + 0x150 + 0xc, 5))          # (HaveEquipment + 0xc: weapon, armour, shield, helmet, accessory)

    def test_hooks_installed(self):
        self.assertFalse([t for t in self.eng.missing_hooks if 'challenges' in t])

    def test_equipment(self):
        c = self.c; n = self.t.hero; ok = c.export('_ZNK6status14HaveStatusInfo13isEquipEnableEi'); worn = self.worn(n)
        self.assertTrue(worn[0] and worn[1], 'the hero wears a weapon and an armour')
        self.assertTrue(c.call(ok, self.hsi(n), worn[0], label='isEquipEnable') & 1)
        self.ch.set(('no_weapons',)); self.eng.step(0, 0)
        self.assertEqual(self.worn(n)[0], 0); self.assertEqual(self.worn(n)[1:], worn[1:]); self.assertFalse(c.call(ok, self.hsi(n), worn[0], label='isEquipEnable') & 1)
        self.ch.set(('no_weapons', 'no_armor')); self.eng.step(0, 0)
        self.assertEqual(self.worn(n)[:4], bytes(4)); self.assertFalse(c.call(ok, self.hsi(n), worn[1], label='isEquipEnable') & 1)
        self.ch.set(()); self.assertTrue(c.call(ok, self.hsi(n), worn[0], label='isEquipEnable') & 1)

    def shop(self, steps=900):
        """The weapon shop opened, its first line chosen at each menu, its messages turned. -> [message numbers], the gold before and after."""
        eng, c = self.eng, self.c; X = c.export; party = X('_ZN6status7g_PartyE'); gold = lambda: struct.unpack('<I', c.mem(party + 0x2e0, 4))[0]; g0 = gold()
        mgr = c.call(X(CL.SHOP[0]), label='getSingleton'); pending = [lambda: c.call(X('_ZN25MaterielMenu_SHOP_MANAGER12openShopMenuEi'), mgr, WEAPON_SHOP, label='openShopMenu')]
        eng.step_calls = lambda: [pending.pop()] if pending else None; eng.sensor.drain()
        st = {'rel': None, 'n': 0}; mids = []
        for _ in range(steps):
            p = d = 0
            if st['rel'] is not None: eng.send_menu(st['rel'], 1, -1, 0); st['rel'] = None
            port = eng.active_menu(); st['n'] += 1
            if port is not None and not eng.msg_visible:
                if st['n'] % 6 == 0: eng.send_menu(port, 1, -1, 0x10); st['rel'] = port
            elif eng.msg_visible and st['n'] % 6 == 0: p = d = ENGINE.A
            eng.step(p, d); mids += [m['mid'] for m in eng.sensor.drain()]
        eng.step_calls = None
        return mids, g0, gold()

    def test_no_purchases(self):
        """Buying with the challenge: what the game does without enough gold (the shopkeeper's "not enough money", measured with the party's gold at 0), the gold kept."""
        party = self.c.export('_ZN6status7g_PartyE'); self.c.mem_w(party + 0x2e0, b'\0\0\0\0'); poor, _g0, _g1 = self.shop()
        self.setUp(); free, _g0, _g1 = self.shop()
        self.assertNotEqual(free[:3], poor[:3])
        for refused in (('no_purchases',), ('no_weapons',)):
            self.setUp(); self.ch.set(refused); mids, g0, g1 = self.shop()
            self.assertEqual(g0, g1); self.assertEqual(mids[:6], poor[:6], refused)
        self.setUp(); self.ch.set(('no_armor',)); self.assertEqual(self.shop()[0][:3], free[:3])          # (a weapon: "No armour" lets it be bought)

    def service(self, kind, row, steps=600):
        """A church (MaterielMenu_WINDOW_MANAGER::openMaterielWindow(1)) or a bank (16) opened, the line `row` chosen, then the first line of each menu, the messages turned.
        -> [message numbers]"""
        eng, c = self.eng, self.c; X = c.export; wm = c.call(X('_ZN27MaterielMenu_WINDOW_MANAGER12getSingletonEv'), label='getSingleton')
        pending = [lambda: c.call(X('_ZN27MaterielMenu_WINDOW_MANAGER18openMaterielWindowEi'), wm, kind, label='openMaterielWindow')]
        eng.step_calls = lambda: [pending.pop()] if pending else None; eng.sensor.drain()
        st = {'rel': None, 'n': 0, 'first': True}; mids = []
        for _ in range(steps):
            p = d = 0
            if st['rel'] is not None: eng.send_menu(st['rel'], 1, -1, 0); st['rel'] = None
            port = eng.active_menu(); st['n'] += 1
            if port is not None and not eng.msg_visible:
                if st['n'] % 6 == 0: eng.send_menu(port, 1, row if st['first'] else -1, 0x10); st['rel'] = port; st['first'] = False
            elif eng.msg_visible and st['n'] % 6 == 0: p = d = ENGINE.A
            eng.step(p, d); mids += [m['mid'] for m in eng.sensor.drain()]
        eng.step_calls = None
        return mids

    def test_church_and_bank(self):
        """A church: resurrection (line 2) and the cure of poison (3) refused with the challenge (the priest's farewell at once), the next level (1) still told; a bank: depositing
        refused (the banker's "changed your mind?")."""
        for row in (1, 2, 3):
            self.setUp(); free = self.service(1, row); self.setUp(); self.ch.set(('no_church',)); refused = self.service(1, row)
            self.assertEqual(refused[0], free[0])
            if row == 1: self.assertEqual(refused[:3], free[:3])
            else: self.assertNotEqual(refused[1], free[1]); self.assertNotIn(free[1], refused)
        self.setUp(); free = self.service(16, 0); self.setUp(); self.ch.set(('no_bank',)); refused = self.service(16, 0)
        self.assertEqual(refused[:4], free[:4]); self.assertNotEqual(refused[4], free[4])          # (the welcome, then deposit chosen: refused)

    def test_permadeath(self):
        c = self.c
        c.call(c.export(CL.END_BATTLE), self.eng._global(), 1, label='endBattle'); self.assertFalse(self.ch.wiped)          # (the challenge off: nothing)
        self.setUp(); self.ch.set(('permadeath',)); c.call(c.export(CL.END_BATTLE), self.eng._global(), 0, label='endBattle'); self.assertFalse(self.ch.wiped)          # (a battle won)
        self.setUp(); self.ch.set(('permadeath',)); c.call(c.export(CL.END_BATTLE), self.eng._global(), 1, label='endBattle'); self.assertTrue(self.ch.wiped)
        self.setUp(); self.eng.end_adventure()
        for _ in range(400): self.eng.step(0, 0)
        self.assertEqual(self.eng.state.game_map, ENGINE.TITLE_MAP); self.assertFalse(self.eng.in_game())

    def party_save(self):
        """The first save whose party has the hero and two other members (DQ IV's chapter 5), taken. -> [its members], the hero; or the test skipped."""
        eng = self.eng; from dq456_pc.persistence import savestates as SS
        if getattr(RealEngine, 'party_snap', None) is None:
            import _saves as SV
            for n in (1, 2, 3, 4, 5):
                eng.load_save(n); SV.settle(eng)                                  # (its welcome closed: the field menu opens)
                members = [m for m, _hs in self.t.ch.members()]
                if any(m in CL.LEADERS[0] for m in members) and len(members) > 2: RealEngine.party_snap = SS.snapshot(eng); break
            else: RealEngine.party_snap = False
        if not RealEngine.party_snap: self.skipTest('no save with the hero and two other members')
        SS.apply(eng, RealEngine.party_snap); self.ch.set(()); self.t.monster[0] = 40; eng.sensor.drain()
        members = [m for m, _hs in self.t.ch.members()]
        return members, next(m for m in members if m in CL.LEADERS[0])

    def hp(self, m): return struct.unpack('<H', self.c.mem(self.t.ch.status(m) + CL.HP, 2))[0]

    def mp(self, m): return struct.unpack('<H', self.c.mem(self.t.ch.status(m) + CL.HP + 4, 2))[0]

    def give(self, m, item):
        """`item` in the first slot of the member's items (in place of what was there)."""
        slots = struct.unpack('<Q', self.c.mem(self.hsi(m) + CL.INVENTORY + 8, 8))[0]; self.c.mem_w(slots, bytes([item, 0, 1, 0]))

    def first_item(self, m): return self.c.mem(struct.unpack('<Q', self.c.mem(self.hsi(m) + CL.INVENTORY + 8, 8))[0], 1)[0]

    def alone(self, members, hero):
        """Every member but the hero fallen (HaveStatusInfo::setDeath): the hero acts first in a battle."""
        death = self.c.export(CL.SET_DEATH)
        for m in members:
            if m != hero: self.c.call(death, self.hsi(m), label='setDeath')

    def field_menu(self, path, steps=300):
        """The field menu opened, each (window type, cell) of `path` touched, then the first member if a target is asked; the messages turned. -> [message numbers]"""
        eng = self.eng
        def touch(kind, cell):
            port = next((p for p in eng.input_menus() if eng.ui.f[p].get('type') == kind), None); self.assertIsNotNone(port, 'window type %d' % kind)
            eng.send_menu(port, 1, cell, 0x10)
            for _ in range(3): eng.step(0, 0)
            eng.send_menu(port, 1, -1, 0)
            for _ in range(40): eng.step(0, 0)
        for _ in range(30): eng.step(0, 0)
        eng.sensor.drain(); eng.step(0, BTN_MENU)
        for _ in range(60): eng.step(0, 0)
        for kind, cell in path: touch(kind, cell)
        mids = [m['mid'] for m in eng.sensor.drain()]
        if not eng.msg_visible and any(eng.ui.f[p].get('type') == TARGETS for p in eng.input_menus()): touch(TARGETS, 0)
        for i in range(steps):
            eng.step(*((ENGINE.A, ENGINE.A) if eng.msg_visible and eng.active_menu() is None and i % 6 == 0 else (0, 0)))
            mids += [m['mid'] for m in eng.sensor.drain()]
        return mids

    def test_no_items(self):
        """A medicinal herb used in the field, then in a battle (the hero alone standing): without the challenge it heals and is gone; with it, "But nothing happens.",
        kept, no HP back. The magic key (an important item) stays usable."""
        _members, hero = self.party_save()
        self.assertFalse(self.ch._no_item(HERB)); self.ch.set(('no_items',)); self.assertTrue(self.ch._no_item(HERB)); self.assertFalse(self.ch._no_item(MAGIC_KEY))
        for on in (False, True):
            self.party_save(); self.ch.set(('no_items',) if on else ()); self.give(hero, HERB); self.c.mem_w(self.t.ch.status(hero) + CL.HP, b'\x0a\0')
            mids = self.field_menu([(COMMANDS, ITEM), (ITEMS, 0), (CHOICES, 0)])
            self.assertEqual((self.first_item(hero) == HERB, self.hp(hero) == 10), (on, on), mids)
            if on: self.assertIn(NOTHING_HAPPENS[0], mids)
            members, hero = self.party_save(); self.ch.set(('no_items',) if on else ()); self.give(hero, HERB); self.c.mem_w(self.t.ch.status(hero) + CL.HP, b'\x0a\0')
            self.alone(members, hero); self.t.battle(1500, plan=[FIGHT, B_ITEMS, 0, 0, 0])
            self.assertEqual((self.first_item(hero) == HERB, self.hp(hero) == 10), (on, on))
            if on: self.assertIn(NOTHING_HAPPENS[1], [m['mid'] for m in self.eng.sensor.drain()])
        self.t.setUp()

    def test_no_magic(self):
        """The hero's first spell chosen in the field, then in a battle: without the challenge, MP spent; with it, the game's "cannot cast this spell at the moment", no MP
        spent. The members the game controls, their HP low, against a metal king slime that does not act: a healer casts without the challenge, no one with it. "Heal all":
        nobody healed with it."""
        members, hero = self.party_save()
        if not self.mp(hero): self.skipTest('the hero has no MP')
        total = lambda: sum(self.mp(m) for m in members)
        for on in (False, True):
            self.party_save(); self.ch.set(('no_magic',) if on else ()); self.c.mem_w(self.t.ch.status(hero) + CL.HP, b'\x0a\0'); mp = self.mp(hero)
            mids = self.field_menu([(COMMANDS, MAGIC), (CHOICES, 0)])
            self.assertEqual(self.mp(hero) == mp, on, mids); self.assertEqual(CL.CANNOT_CAST in mids, on, mids)
            self.party_save(); self.ch.set(('no_magic',) if on else ()); mp = self.mp(hero); self.alone(members, hero)
            self.t.battle(600, plan=[FIGHT, B_MAGIC, 0, 0, 0])
            mids = [m['mid'] for m in self.eng.sensor.drain()]; self.assertEqual(self.mp(hero) == mp, on, mids); self.assertEqual(CL.CANNOT_CAST in mids, on, mids)
            self.party_save(); self.ch.set(('no_magic',) if on else ()); self.t.monster[0] = METAL_KING; self.t.ch.set_lasting({'party': ['enemies_frozen']})
            for m in members: self.c.mem_w(self.t.ch.status(m) + CL.HP, b'\x1e\0')
            before = total(); low = [before]; self.t.battle(1500, lambda: low.append(total())); self.t.ch.set_lasting({})
            self.assertEqual(min(low) == before, on, 'the members the game controls cast')          # (during the battle: a level up at its end gives MP)
            self.party_save(); self.ch.set(('no_magic',) if on else ()); self.c.mem_w(self.t.ch.status(hero) + CL.HP, b'\x0a\0')
            mids = self.field_menu([(COMMANDS, MISC), (CHOICES, 0)]); self.assertEqual(self.hp(hero) == 10, on, mids)
        self.t.setUp()

    def test_leader_down(self):
        """The first save whose party has the hero and other members (DQ IV's chapter 5): the hero fallen, every member falls with the challenge (the game's wipe-out
        follows, as when the last member falls), none without it; another member fallen changes nothing."""
        eng, c = self.eng, self.c
        members, hero = self.party_save(); other = next(m for m in members if m not in CL.LEADERS[0])
        hp = self.hp
        from dq456_pc.persistence import savestates as SS
        snap = SS.snapshot(eng)
        for on, who, falls in ((False, hero, False), (True, other, False), (True, hero, True)):
            SS.apply(eng, snap); self.ch.set(('leader_down',) if on else ())
            c.mem_w(self.t.ch.status(who) + CL.HP, b'\0\0'); self.ch.after_update(True)
            self.assertEqual([hp(m) == 0 for m in members if m != who], [falls] * (len(members) - 1), (on, who))
        self.t.setUp()

if __name__ == '__main__':
    unittest.main()
