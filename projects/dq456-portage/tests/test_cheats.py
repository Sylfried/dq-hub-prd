"""Dragon Quest IV's cheats (core/cheats.py, the Cheats page: menus/pause.py): the original engine runs under Unicorn.

    DQ_APK=<folder of the patched APKs> DQ_SAVES=<folder of the saves> python3 tests/test_cheats.py

Without these two variables, the engine tests are skipped (only the settings and the lists are checked). The saves are only opened read-only: the engine writes to a
temporary folder. The engine tests take the first save whose party has a member who levels up and a guest (DQ IV's chapter 1: Ragnar and Healie).
What is measured:
  - done once: experience and levels added (the game's level up, stats and spells; not for a guest), gold, casino tokens and mini medals added (their caps),
    copies of an item in the bag, HP and MP restored (not a fallen member's), the next random encounter against a chosen monster (once);
  - those that last: no damage on a protected member, a monster in one blow, a critical hit, HP and MP that come back after a step, any item worn,
    the gold kept when the party is wiped out, the world map's clock stopped; a cheat off: the game's behaviour."""
import os, struct, sys, tempfile, types, unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from dq456_pc.core import engine as ENGINE
from dq456_pc.core import cheats as CH
from dq456_pc.persistence import settings as RG

APK, SAVES = os.environ.get('DQ_APK'), os.environ.get('DQ_SAVES')
MONSTERS_START = 8                                                           # g_Monster + 8: the first MonsterStatus (battle_history)
UNAFFECTED = 801383                                                          # the battle message "<name> isn't affected!" (its number, in every language)


class Settings(unittest.TestCase):
    def test_lasting_names(self):
        self.assertEqual(CH.LASTING, RG.LASTING_CHEATS); self.assertEqual(RG.DEFAULT['lasting_cheats'], {})
        self.assertEqual(CH.HEALTH, ('infinite_hp', 'infinite_mp', 'infinite_all', 'always_excellent', 'immune'))          # (per character and for the party; the others: the party's)
        self.assertEqual(RG.valid_cheats({'party': ['one_shot', 'x', 'infinite_hp'], '3': ['infinite_mp'], 'a': ['one_shot'], '4': [], 5: ['one_shot']}),
                         {'party': ['infinite_hp', 'one_shot'], '3': ['infinite_mp']})
        self.assertEqual(RG.valid_cheats('x'), {}); self.assertEqual(RG.Settings(None, data={'lasting_cheats': {'party': ['stop_day_night']}})['lasting_cheats'], {'party': ['stop_day_night']})

    def test_amounts(self):
        self.assertEqual(CH.LEVELS[-1] + 1, CH.LEVEL_MAX); self.assertEqual((CH.GOLD_MAX, CH.TOKENS_MAX), (999999, 999999))
        self.assertTrue(all(0 < a for a in CH.AMOUNTS + CH.EXP_AMOUNTS + CH.MEDALS + CH.COPIES))


@unittest.skipUnless(APK and SAVES, 'real engine: DQ_APK=<folder of the patched APKs> DQ_SAVES=<folder of the saves>')
class RealEngine(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import unicorn
        from dq456_pc.persistence import savestates as SS
        cls.SS = SS
        cls.eng = ENGINE.Engine(APK, SAVES, tempfile.mkdtemp(prefix='sv_cheats_')); c = cls.c = cls.eng.core; cls.ch = cls.eng.cheats
        for n in (1, 2, 3, 4, 5):
            cls.eng.load_save(n)
            for _ in range(200): cls.eng.step(0, 0)
            members = [m for m, _hs in cls.ch.members()]
            grows = [m for m in members if not cls.ch.guest(m)]; guests = [m for m in members if cls.ch.guest(m)]
            if grows and guests and cls.c.mem(cls.ch.status(grows[0]) + CH.LEVEL, 1)[0] < 50: break
        else: raise unittest.SkipTest('no save with a member who levels up and a guest')
        cls.hero, cls.guest = grows[0], guests[0]
        enc = c.call(c.export('_ZN7Encount12getSingletonEv'), label='enc'); cls.monster = [3]
        def force(u, addr, sz, ud):                                                         # the test's battles: a single monster (Encount + 0x34 numbers, + 0x44 counts)
            for j in range(4): c.mem_w(enc + 0x34 + 4 * j, struct.pack('<I', cls.monster[0] if j == 0 else 0)); c.mem_w(enc + 0x44 + 4 * j, struct.pack('<I', 1 if j == 0 else 0))
        a = c.export('_ZN10BattleRoot12setupMonsterEv'); c.uc.hook_add(unicorn.UC_HOOK_CODE, force, None, a, a); c.uc.ctl_flush_tb()
        cls.criticals = []; kf = c.export('_ZN6status10BaseAction12kaishinFlag_E')
        c.uc.hook_add(unicorn.UC_HOOK_MEM_WRITE, lambda uc, acc, ad, sz, v, u: cls.criticals.append(v) if v else None, None, kf, kf)
        cls.snap = SS.snapshot(cls.eng)

    def setUp(self): self.SS.apply(self.eng, self.snap); self.ch.set_lasting({}); self.criticals.clear()

    def hp_mp(self, n): return struct.unpack('<4H', self.c.mem(self.ch.status(n) + CH.HP, 8))          # (HP, max HP, MP, max MP)

    def level(self, n): return self.c.mem(self.ch.status(n) + CH.LEVEL, 1)[0]

    def party(self, off): return struct.unpack('<I', self.c.mem(self.c.export(CH.G_PARTY) + off, 4))[0]

    def battle(self, steps=8000, watch=None, plan=None):
        """A real battle against the test's monster, played to its end (the first command of each menu, or the cells of `plan` in turn); `watch` called after each step
        of the battle.
        -> steps, or None if it did not end."""
        eng, c = self.eng, self.c
        c.call(c.export('_ZN6Global11startBattleEv'), eng._global(), label='startBattle')
        n = 0
        while eng.state.part != ENGINE.PART_BATTLE and n < 1500: eng.step(0, 0); n += 1
        self.assertEqual(eng.state.part, ENGINE.PART_BATTLE, 'the battle starts')
        st = {'rel': None, 'pending': 0}
        for n in range(steps):
            p = d = 0
            if st['rel'] is not None: eng.send_menu(st['rel'], 1, -1, 0); st['rel'] = None
            port = eng.active_menu()
            if port is not None and not eng.msg_visible:
                st['pending'] += 1
                if st['pending'] % 4 == 0: eng.send_menu(port, 1, plan.pop(0) if plan else -1, 0x10); st['rel'] = port
            elif eng.msg_visible and (eng.ui.msg.get('feed') or eng.message_state()[1] in (3, 5)):
                st['pending'] += 1
                if st['pending'] % 4 == 0: p = d = ENGINE.A
            else: st['pending'] = 0
            prev = eng.state.part; eng.step(p, d); eng.ui.damage = []
            if watch is not None and eng.state.part == ENGINE.PART_BATTLE: watch()
            if prev == ENGINE.PART_BATTLE and eng.state.part != ENGINE.PART_BATTLE: return n
        return None

    def test_hooks_installed(self):
        self.assertFalse([t for t in self.eng.missing_hooks if 'cheats' in t])

    def test_experience_and_levels(self):
        n = self.hero; before = self.level(n); hpm = self.hp_mp(n)[1]
        need = struct.unpack('<I', self.c.mem(self.ch.status(n) + CH.NEXT_EXP, 4))[0] - struct.unpack('<I', self.c.mem(self.ch.status(n) + CH.EXP, 4))[0]
        self.assertTrue(self.ch.add_exp(n, need)); self.assertEqual(self.level(n), before + 1); self.assertGreaterEqual(self.hp_mp(n)[1], hpm)          # (the game's level up: its stats)
        self.assertTrue(self.ch.add_levels(n, 5)); self.assertEqual(self.level(n), before + 6)
        exp = struct.unpack('<I', self.c.mem(self.ch.status(n) + CH.EXP, 4))[0]; nxt = struct.unpack('<I', self.c.mem(self.ch.status(n) + CH.NEXT_EXP, 4))[0]
        self.assertLess(exp, nxt)                                                          # (the experience of that level, not yet the next one's)
        self.ch.add_levels(n, CH.LEVELS[-1]); self.assertEqual(self.level(n), CH.LEVEL_MAX)
        self.assertFalse(self.ch.add_exp(self.guest, 10)); self.assertFalse(self.ch.add_levels(self.guest, 1))          # (a guest: neither)

    def test_money_and_items(self):
        gold, tokens, medals = self.party(CH.GOLD), self.party(CH.TOKENS), self.party(0x2ec)
        self.ch.add_gold(1000); self.ch.add_tokens(100); self.ch.add_medals(5)
        self.assertEqual((self.party(CH.GOLD), self.party(CH.TOKENS), self.party(0x2ec)), (gold + 1000, tokens + 100, min(99, medals + 5)))
        self.ch.add_gold(CH.GOLD_MAX); self.ch.add_tokens(CH.TOKENS_MAX); self.ch.add_medals(500)
        self.assertEqual((self.party(CH.GOLD), self.party(CH.TOKENS), self.party(0x2ec)), (CH.GOLD_MAX, CH.TOKENS_MAX, 99))          # (the game's caps)
        c = self.c; have = lambda i: c.call(c.export('_ZN6status11PartyStatus10isHaveItemEi'), c.export(CH.G_PARTY), i, label='isHaveItem') & 1
        items = dict(self.ch.items()); self.assertGreater(len(items), 100); item = next(i for i in items if not have(i))
        self.assertTrue(self.ch.add_item(item, 5)); self.assertTrue(have(item))
        monsters = self.ch.monsters(); self.assertGreater(len(monsters), 100); self.assertTrue(all(isinstance(t, str) and t for _m, t in monsters))

    def test_heal(self):
        n, g = self.hero, self.guest; hs = self.ch.status(n)
        self.c.mem_w(hs + CH.HP, struct.pack('<H', 1)); self.c.mem_w(self.ch.status(g) + CH.HP, struct.pack('<H', 0)); self.c.mem_w(self.ch.status(g) + CH.MP, struct.pack('<H', 0))
        self.ch.heal({n}, mp=False); hp, hpm, mp, mpm = self.hp_mp(n); self.assertEqual(hp, hpm)
        self.ch.heal(None); self.assertEqual(self.hp_mp(g)[0], 0); self.assertEqual(self.hp_mp(g)[2], 0)          # (a fallen member: neither)

    def test_floors(self):
        g = self.guest; hs = self.ch.status(g); hp, hpm, mp, mpm = self.hp_mp(g)
        self.ch.set_lasting({str(g): ['infinite_mp']}); self.eng.step(0, 0)
        self.c.mem_w(hs + CH.MP, struct.pack('<H', 1)); self.c.mem_w(hs + CH.HP, struct.pack('<H', 1)); self.eng.step(0, 0)
        self.assertEqual(self.hp_mp(g)[2], mp); self.assertEqual(self.hp_mp(g)[0], 1)          # (MP only)
        self.ch.set_lasting({'party': ['infinite_all']}); self.eng.step(0, 0)
        self.c.mem_w(hs + CH.MP, struct.pack('<H', 0)); self.eng.step(0, 0); self.assertEqual(self.hp_mp(g)[2], mp)
        self.ch.set_lasting({}); self.c.mem_w(hs + CH.MP, struct.pack('<H', 0)); self.eng.step(0, 0); self.assertEqual(self.hp_mp(g)[2], 0)          # (off: the game's)

    def test_battles(self):
        n = self.hero; self.monster[0] = 40
        steps = self.battle(); self.assertIsNotNone(steps); self.assertLess(self.hp_mp(n)[0], self.hp_mp(n)[1], 'the game: the monster hits')
        self.SS.apply(self.eng, self.snap); self.ch.set_lasting({str(n): ['infinite_hp']}); hp = self.hp_mp(n)[0]
        self.assertIsNotNone(self.battle()); self.assertEqual(self.hp_mp(n)[0], hp, 'no damage')
        self.SS.apply(self.eng, self.snap); self.ch.set_lasting({'party': ['one_shot']})
        quick = self.battle(); self.assertIsNotNone(quick); self.assertLess(quick, steps)
        self.SS.apply(self.eng, self.snap); self.criticals.clear(); self.ch.set_lasting({'party': ['always_excellent']})
        self.assertIsNotNone(self.battle()); self.assertTrue(self.criticals, 'a critical hit')

    def test_immune(self):
        """A bedbug's Snooze and a mimic's Whack (monsters 74 and 72 of DQ IV): a member falls asleep, the guest dies, in the game; immune (the party, then the guest alone),
        never (the game's own "isn't affected"). The monster is kept alive until it has acted (the party's level comes from the save), the party's HP do not go down."""
        c = self.c; g = self.guest; asleep = c.export('_ZNK6status12StatusChange8isEnableENS0_6StatusE')
        members = [m for m, _hs in self.ch.members()]; is_asleep = lambda m: c.call(asleep, self.ch.status(m) - CH.HAVE_STATUS + 0x1a8, 0xa, label='isEnable') & 1
        monster_hp = c.export('_ZN6status9g_MonsterE') + MONSTERS_START + CH.HAVE_STATUS + CH.HP          # (the first monster's)
        self.assertGreater(len(self.ch.harmful), 20)
        for monster, who, check in ((74, 'party', lambda: any(is_asleep(m) for m in members)), (72, str(g), lambda: int(not self.hp_mp(g)[0]))):
            for immune in (False, True):
                self.SS.apply(self.eng, self.snap); self.monster[0] = monster; seen, mids, st = [], [], {'alive': True}; self.eng.sensor.drain()
                lasting = {'party': ['infinite_hp']}
                if immune: lasting.setdefault(who, []).append('immune')
                self.ch.set_lasting(lasting)
                def watch():
                    seen.append(check()); mids.extend(m['mid'] for m in self.eng.sensor.drain())
                    if not st['alive']: return
                    done = mids.count(UNAFFECTED) >= 2 if immune else any(seen)
                    c.mem_w(monster_hp, struct.pack('<H', 1 if done or len(seen) > 3000 else 999))
                    st['alive'] = not (done or len(seen) > 3000)
                self.assertIsNotNone(self.battle(6000, watch))
                self.assertEqual(any(seen), not immune, (monster, immune))
                if immune: self.assertIn(UNAFFECTED, mids)

    def test_enemies_frozen(self):
        n = self.hero; self.monster[0] = 40; self.ch.set_lasting({'party': ['enemies_frozen']}); hp = self.hp_mp(n)[0]
        self.assertIsNotNone(self.battle()); self.assertEqual(self.hp_mp(n)[0], hp, 'the monster never acted')

    def test_equipment(self):
        c = self.c; hsi = self.ch.status(self.hero) - CH.HAVE_STATUS + CH.HAVE_STATUS_INFO; ok = c.export('_ZNK6status14HaveStatusInfo13isEquipEnableEi')
        table = struct.unpack('<Q', c.mem(c.export(CH.ITEM_DATA), 8))[0]
        wearable = lambda i: c.mem(table + CH.ITEM_ROW * i + CH.ITEM_JOBS, 1)[0] or c.mem(table + CH.ITEM_ROW * i + CH.ITEM_JOBS + 1, 1)[0] & 3
        no = [i for i, _t in self.ch.items() if not c.call(ok, hsi, i, label='isEquipEnable') & 1]
        others, never = [i for i in no if wearable(i)], [i for i in no if not wearable(i)]
        self.assertTrue(others and never)
        self.ch.set_lasting({'party': ['no_equip_limit']})
        self.assertTrue(all(c.call(ok, hsi, i, label='isEquipEnable') & 1 for i in others)); self.assertFalse(any(c.call(ok, hsi, i, label='isEquipEnable') & 1 for i in never))          # (a herb is still not worn)

    def test_wiped_out(self):
        c = self.c; gold = self.party(CH.GOLD); self.assertGreater(gold, 1)
        c.call(c.export('_ZN6Global9endBattleEb'), self.eng._global(), 1, label='endBattle'); self.assertEqual(self.party(CH.GOLD), (gold + 1) // 2)          # (the game: half)
        self.SS.apply(self.eng, self.snap); self.ch.set_lasting({'party': ['keep_gold_wipe']})
        c.call(c.export('_ZN6Global9endBattleEb'), self.eng._global(), 1, label='endBattle'); self.assertEqual(self.party(CH.GOLD), gold)

    def test_day_and_night(self):
        c = self.c; stage = c.export('_ZN6status7g_StageE'); time = lambda: c.call(c.export('_ZNK6status11StageStatus12getWorldTimeEv'), stage, label='getWorldTime')
        self.ch.set_lasting({'party': ['stop_day_night']}); t = time()
        c.call(c.export(CH.CHANGE_TIME[0]), 0, 0, label='ChangeTime'); self.assertEqual(time(), t)          # (the walking step: nothing; its object is not even read)

    def test_next_battle_once(self):
        c = self.c; enc = c.call(c.export('_ZN7Encount12getSingletonEv'), label='enc'); m = self.ch.monsters()[5][0]
        self.ch.force_battle(m); self.assertEqual(self.eng.force_next, m)
        c.call(c.export('_ZN7Encount4brewEv'), enc, label='brew')
        self.assertEqual(struct.unpack('<2I', c.mem(enc + ENGINE.ENCOUNT_MONSTERS, 8)), (m, 0)); self.assertIsNone(self.eng.force_next)          # (once)

    def test_menu_page(self):
        """The Cheats page with the real engine: the party's lines, then each member's under its name (a guest: no experience nor level); a line done marks the adventure."""
        from dq456_pc.menus import pause as PA
        used = []
        J = types.SimpleNamespace(reg=RG.Settings(os.path.join(tempfile.mkdtemp(prefix='cheats_menu_'), 'settings.json')), engine=self.eng, calls=[],
                                  game_rules=types.SimpleNamespace(cheats_on=lambda: True, cheat=lambda: used.append(1), seed=lambda: None, locked=lambda: False))
        J.apply_game = lambda: self.ch.set_lasting(J.reg['lasting_cheats'])
        p = PA.Pause.__new__(PA.Pause); p.J = J; p.new_game = False; p.popup = None; p.message = None; p.names = dict(PA.Pause.names)
        e = p._entries_cheats(); labels = [x['l'] for x in e]
        self.assertEqual(labels[:3], ['difficulty.random_encounters', 'cheats.party', 'cheats.infinite_hp'])
        name = self.ch.name(self.hero); guest = self.ch.name(self.guest); self.assertIn(name, labels); self.assertIn(guest, labels)
        part = lambda who: labels[labels.index(who) + 1:next((i for i in range(labels.index(who) + 1, len(labels)) if e[i]['t'] == 'sep'), len(labels))]
        self.assertIn('cheats.add_levels', part(name)); self.assertNotIn('cheats.add_exp', part(guest)); self.assertNotIn('cheats.one_shot', part(name))
        line = next(x for x in e if x['l'] == 'cheats.add_gold'); gold = self.party(CH.GOLD); line['set'](100)
        self.assertEqual(self.party(CH.GOLD), gold + 100); self.assertTrue(used); self.assertEqual(p.message[3], 'cheats.done')
        line['minus'](); line['plus'](); self.assertEqual(self.party(CH.GOLD), gold + 100)          # (left / right: nothing)
        toggle = e[labels.index(name) + 1]; toggle['set'](True); self.assertEqual(J.reg['lasting_cheats'], {str(self.hero): ['infinite_hp']}); self.assertTrue(self.ch.on('infinite_hp', self.hero))
        item = next(x for x in e if x['l'] == 'cheats.add_item'); item['set'](self.ch.items()[0][0]); self.assertEqual(len(p.popup['buttons']), len(CH.COPIES))


if __name__ == '__main__':
    unittest.main()
