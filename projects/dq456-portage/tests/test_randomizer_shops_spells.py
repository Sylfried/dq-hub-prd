"""Randomizer, shops and spells (dq456_pc/randomizer/shops.py, spells.py; Engine._shop_hooks, _spell_hooks; the Dragon Warrior port's settings):

  1. the plans, a fixed function of the seed: "Shops" shuffled gives each shop of a kind (weapons, armour, items) another one's list (reversed order, none keeping a list
     like its own), random draws each list among its kind (what the shop did not sell first), as long as its own, each item at the price the game sells it; "Spell levels"
     random draws each character's spells' levels between 2 and its last spell's, "Spell order" shuffled which spell comes where; the first level never moves;
  2. the seed code: version 8 carries the three settings, an older code reads them unchanged;
  3. the real game files (DQ_APK): the shops found (weapons, armour, items);
  4. the real engine (DQ_APK, DQ_SAVES): the loaded shop entries and level-up tables hold the plan once the game reads them (ShopList::getDataIndex,
     HaveStatus::getLevelupInfo), the game's own again for a game without it.

    python3 tests/test_randomizer_shops_spells.py
"""
import os, struct, sys, types, unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from dq456_pc.randomizer import seed as SD
from dq456_pc.randomizer import shops as SH
from dq456_pc.randomizer import spells as SP

APK, SAVES = os.environ.get('DQ_APK'), os.environ.get('DQ_SAVES')


def fake_shops():
    w = [[(1, 10), (2, 20)], [(2, 20), (3, 30), (4, 40)], [(4, 40), (5, 50)], [(1, 10), (2, 20)]]
    return [(0, i * SH.BLOCK + SH.KINDS['weapons'], 'weapons', got) for i, got in enumerate(w)] + [(0, SH.KINDS['items'], 'items', [(9, 5)]), (1, SH.KINDS['items'], 'items', [(8, 4)])]


class Plans(unittest.TestCase):
    def lists(self, plan, shops):
        return [[plan[(f, e + i)] for i in range(SH.SLOTS) if plan[(f, e + i)][0]] for f, e, _k, _g in shops]

    def test_shops(self):
        shops = fake_shops()
        self.assertEqual(SH.plan(shops, 1, SH.UNCHANGED), {})
        got = self.lists(SH.plan(shops, 1, SH.SHUFFLED), shops)
        self.assertTrue(all(not SH._same(g, own) for g, (_f, _e, _k, own) in zip(got, shops)))
        self.assertEqual(sorted(map(sorted, got)), sorted(sorted(s[3]) for s in shops))          # (the same lists, dealt out again)
        self.assertEqual(SH.plan(shops, 1, SH.SHUFFLED), SH.plan(shops, 2, SH.SHUFFLED))       # (no draw)
        r = SH.plan(shops, 5, SH.RANDOM); got = self.lists(r, shops); price = {1: 10, 2: 20, 3: 30, 4: 40, 5: 50, 9: 5, 8: 4}
        self.assertEqual([len(g) for g in got], [len(s[3]) for s in shops]); self.assertEqual(r, SH.plan(shops, 5, SH.RANDOM))
        self.assertTrue(all(price[x] == p for g in got for x, p in g))
        self.assertTrue(all(x in (1, 2, 3, 4, 5) for g in got[:4] for x, _p in g)); self.assertEqual([got[4], got[5]], [[(8, 4)], [(9, 5)]])
        self.assertTrue(all([p for _x, p in g] == sorted(p for _x, p in g) for g in got))       # (cheapest first)

    def test_spells(self):
        t = bytearray(SP.ROW * SP.ROWS)
        for level, spell, kind in ((1, 0x1a, 1), (3, 0x32, 1), (7, 0x35, 2), (12, 0x04, 1)):
            t[SP.ROW * level + SP.SPELL:SP.ROW * level + SP.SPELL + 2] = struct.pack('<H', spell); t[SP.ROW * level + SP.TYPE] = kind; t[SP.ROW * level + 0x14] = level
        tables = [bytes(t), bytes(SP.ROW * SP.ROWS)]
        self.assertEqual(SP.plan(tables, 3, 0, 0), {})
        p = SP.plan(tables, 3, 1, 0); self.assertEqual(list(p), [0]); got = SP.spells_of(p[0])
        self.assertEqual([s[:2] for _lv, s, _k in got], [b'\x32\x00', b'\x35\x00', b'\x04\x00']); self.assertEqual([k for _lv, _s, k in got], [1, 2, 1])
        self.assertTrue(all(2 <= lv <= 12 for lv, _s, _k in got)); self.assertEqual(len({lv for lv, _s, _k in got}), 3)
        self.assertEqual(p[0][SP.ROW + SP.SPELL], 0x1a)                                         # (the first level's)
        o = SP.plan(tables, 3, 0, 1)[0]; self.assertEqual(sorted(lv for lv, _s, _k in SP.spells_of(o)), [3, 7, 12])
        self.assertEqual(sorted(s for _lv, s, _k in SP.spells_of(o)), sorted(s for _lv, s, _k in SP.spells_of(tables[0])))

    def test_seed(self):
        c = SD.new_code({'shops': 2, 'spell_levels': 1, 'spell_order': 1}, 1234); o = SD.parse(c)['options']
        self.assertEqual((o['shops'], o['spell_levels'], o['spell_order'], SD.parse(c)['number']), (2, 1, 1, 1234))
        version = SD.VERSION
        try:
            SD.VERSION = 7; c7 = SD.new_code({'items': 1, 'bosses': 2}, 99)
        finally: SD.VERSION = version
        o = SD.parse(c7)['options']; self.assertEqual((o['items'], o['bosses'], o['shops'], o['spell_levels']), (1, 2, 0, 0))


@unittest.skipUnless(APK, 'real game files: DQ_APK=<folder of the APKs>')
class RealFiles(unittest.TestCase):
    def test_found(self):
        import zipfile
        z = zipfile.ZipFile(os.path.join(APK, 'split_UnityDataAssetPack.apk'))
        fs = type('FS', (), {'open': lambda self, n: z.read('assets/' + n)})()
        shops, own = SH.read(fs)
        kinds = {k: sum(1 for s in shops if s[2] == k) for k in SH.KINDS}
        self.assertEqual(kinds, {'weapons': 25, 'armour': 26, 'items': 31}); self.assertEqual(shops[0][3][:2], [(2, 30), (3, 100)])
        p = SH.plan(shops, 7, SH.SHUFFLED); self.assertEqual(set(p), {(f, e + i) for f, e, _k, _g in shops for i in range(SH.SLOTS)})


@unittest.skipUnless(APK and SAVES, 'real engine: DQ_APK=<folder of the patched APKs> DQ_SAVES=<folder of the saves>')
class RealEngine(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import test_cheats as TC
        TC.RealEngine.setUpClass(); cls.t = TC.RealEngine('test_heal'); cls.eng, cls.c = cls.t.eng, cls.t.c

    def setUp(self): self.t.setUp()

    def test_shops_written_when_read(self):
        eng, c = self.eng, self.c; X = c.export
        code = SD.new_code({'shops': 1}, 42); eng.shops_plan = lambda uid: SH.plan_for_code(code, c.fs); eng.forget_items_plan()
        base = struct.unpack('<Q', c.mem(X('_ZN6status8ShopList14shopDataFirst_E'), 8))[0]
        c.call(X('_ZNK6status8ShopList12getDataIndexEi'), X('_ZN6status6g_ShopE'), 2, label='getDataIndex')
        plan = SH.plan_for_code(code, c.fs); e = SH.KINDS['weapons']
        self.assertEqual(struct.unpack('<HH', c.mem(base + 4 * e, 4)), plan[(0, e)]); self.assertNotEqual(plan[(0, e)], (2, 30))
        eng.shops_plan = lambda uid: SH.plan_for_code(None, c.fs); eng.forget_items_plan()          # (a game without it: the game's own)
        c.call(X('_ZNK6status8ShopList12getDataIndexEi'), X('_ZN6status6g_ShopE'), 2, label='getDataIndex')
        self.assertEqual(struct.unpack('<HH', c.mem(base + 4 * e, 4)), (2, 30))

    def test_spells_written_when_read(self):
        eng, c = self.eng, self.c; X = c.export
        self.assertEqual(len(eng.spell_tables), len(SP.TABLES)); self.assertTrue(SP.spells_of(eng.spell_tables[0]))
        code = SD.new_code({'spell_levels': 1}, 42); eng.spells_plan = lambda uid: SP.plan_for_code(code, eng.spell_tables); eng.forget_items_plan()
        c.call(X('_ZN6status10HaveStatus14getLevelupInfoEi'), 1, label='getLevelupInfo')
        plan = SP.plan_for_code(code, eng.spell_tables)
        self.assertEqual(bytes(c.mem(eng._spell_rows[0], SP.ROW * SP.ROWS)), plan[0]); self.assertNotEqual(plan[0], eng.spell_tables[0])
        eng.spells_plan = lambda uid: {}; eng.forget_items_plan(); c.call(X('_ZN6status10HaveStatus14getLevelupInfoEi'), 1, label='getLevelupInfo')
        self.assertEqual(bytes(c.mem(eng._spell_rows[0], SP.ROW * SP.ROWS)), eng.spell_tables[0])


class DragonQuest5(unittest.TestCase):
    """DQ V's files: their shops (u32 price, u16 item), their level-up tables (four pairs of spells a level)."""
    def test_shops(self):
        files = {}
        for n in (1, 2, 3):
            raw = bytearray(0x14 + 8 * 64)
            for e, (price, item) in {2: (10, n), 3: (20, 10 + n), 26: (300, 99)}.items(): struct.pack_into('<IHH', raw, 0x14 + 8 * e, price, item, 0xffff)
            files['leveldata/dq5ds_shop_data_%d.dat' % n] = bytes(raw)
        fs = types.SimpleNamespace(open=files.get)
        shops, own = SH.read(fs, 'dq5')
        self.assertEqual([(f, e, k, got) for f, e, k, got in shops], [(f, 2, 'weapons', [(f + 1, 10), (f + 11, 20)]) for f in range(3)])
        out = SH.written(files['leveldata/dq5ds_shop_data_1.dat'], 0, SH.plan(shops, 7, SH.SHUFFLED), 'dq5')
        self.assertEqual(struct.unpack_from('<IHH', out, 0x14 + 16), (10, 3, 0xffff)); self.assertEqual(struct.unpack_from('<IHH', out, 0x14 + 8 * 26), (300, 99, 0xffff), 'the casino')
        self.assertEqual(SH.written(out, 0, own, 'dq5')[:0x14 + 8 * 64], files['leveldata/dq5ds_shop_data_1.dat'])

    def test_spells(self):
        raw = bytearray(0x14 + 36 * 12)
        def teach(lv, *pairs):
            for j, (a, b) in enumerate(pairs): struct.pack_into('<H', raw, 0x14 + 36 * lv + 0x10 + 2 * j, a); struct.pack_into('<H', raw, 0x14 + 36 * lv + 0x18 + 2 * j, b)
        teach(1, (9, 0)); teach(4, (1, 0)); teach(10, (2, 0), (0, 3))
        tables = SP.read(types.SimpleNamespace(open=lambda n: bytes(raw) if n.endswith('level1.dat') else None), 'dq5')
        self.assertEqual(tables[1][10], [(2, 0), (0, 3)])
        self.assertEqual(SP.plan_v2(tables, 3, 0, 0), {})
        plan = SP.plan_v2(tables, 3, 1, 1)
        self.assertEqual(sorted(s for got in plan[1].values() for s in got), [(0, 3), (1, 0), (2, 0)]); self.assertTrue(all(len(got) <= 1 for got in plan[1].values()))
        out = SP.written(bytes(raw), plan[1], 'dq5'); again = SP.read(types.SimpleNamespace(open=lambda n: out if n.endswith('level1.dat') else None), 'dq5')
        self.assertEqual(again[1][1], [(9, 0)], "the first level's stay"); self.assertEqual({lv: again[1][lv] for lv in range(2, 12)}, plan[1]); self.assertEqual(SP.written(bytes(raw), None, 'dq5'), bytes(raw))


class DragonQuest6(unittest.TestCase):
    def test_vocations(self):
        """What a vocation's ranks teach: shuffled among them, the first rank's kept."""
        raw = bytearray(0x14 + 56 * 2); row = 0x14 + 56
        for i, x in enumerate(SP.RANKS): raw[row + x] = 10 + i
        fs = types.SimpleNamespace(open=lambda n: bytes(raw) if n == SP.JOBS['dq6'] else None)
        tables = SP.read(fs, 'dq6'); plan = SP.plan_v2(tables, 5, 0, 1)
        self.assertEqual(list(tables), [SP.JOB + 1]); out = SP.written_jobs(bytes(raw), plan)
        got = [out[row + x] for x in SP.RANKS]
        self.assertEqual(got[0], 10); self.assertEqual(sorted(got), list(range(10, 18))); self.assertNotEqual(got, list(range(10, 18)))


if __name__ == '__main__':
    unittest.main()
