"""Dragon Quest V's achievements, challenges and cheats (core/cheats_v2.py, challenges_v2.py, progress_v2.py, minigames_v2.py, persistence/achievements_dq5.py):

1. each achievement has a title, a description and points; what DQ V's own kinds unlock;
2. DQ V's challenges and cheat are in its lists;
3. "Three recruits of a kind": the monsters that joined, through an earlier save loaded;
4. (real engine, DQ_APK_DQ5 and DQ_SAVES_DQ5) every hook finds its instruction; the state of the adventure is read; a battle won with the cheats, the last one of the story.

    python3 tests/test_dq5_rules.py
"""
import os, struct, sys, tempfile, types, unittest

os.environ['DQ_GAME'] = 'dq5'
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, '..'))
from dq456_pc.core import challenges_v2 as CV
from dq456_pc.persistence import achievements as A, achievements_dq5 as B, game_rules as GR, settings as RG

APK, SAVES = os.environ.get('DQ_APK_DQ5'), os.environ.get('DQ_SAVES_DQ5')


class Achievements(unittest.TestCase):
    def test_texts(self):
        from dq456_pc.window import achievements_window as AW
        names = [n for n, _p, _k in B.LIST]
        self.assertEqual(len(names), len(set(names))); self.assertTrue(all(p > 0 for _n, p, _k in B.LIST)); self.assertIs(A.of('dq5'), B)
        for n in names: self.assertNotIn(AW.title(n), ('', n), n); self.assertTrue(AW.description(n), n)
        self.assertEqual(AW.points_name(), 'DQ5M')

    def test_kinds(self):
        got = lambda n, **f: A.reached(next(k for m, _p, k in B.LIST if m == n), f)
        self.assertTrue(got('sabrecub', joined={17})); self.assertFalse(got('sabrecub', joined={1}))
        self.assertTrue(got('bianca', joined={'4@3'})); self.assertFalse(got('bianca', joined={4, '4@2'}))
        boards = {'tnt.%s' % b for b in ('md', 'sp', 'st', 'su', 'sv', 'sw')}
        self.assertTrue(got('boards', events=boards)); self.assertFalse(got('boards', events=boards - {'tnt.md'}))
        self.assertEqual(A.progress_of(('events', 'kind.', 20), {'events': {'kind.1', 'kind.2', 'victory'}}), (2, 20))

    def test_every_end_condition_exists(self):
        for n, _p, k in B.LIST:
            if n.startswith('ch_'): self.assertIn(k[1], GR.CHALLENGES)


class Lists(unittest.TestCase):
    def test_dq5(self):
        self.assertEqual(GR.CHALLENGES[-3:], ('no_recruit', 'monster_death', 'recruit_limit')); self.assertIn('always_join', RG.GAME_CHEATS['dq5'])
        with open(os.path.join(HERE, '..', 'dq456_pc', 'menus', 'pause.py'), encoding='utf-8') as f: menu = f.read()          # (read, not imported: no screen here)
        for key in ['challenges.' + c for c in GR.CHALLENGES] + ['cheats.always_join']: self.assertIn("N_('%s')" % key, menu)


class Rush(unittest.TestCase):
    def test_fights(self):
        from dq456_pc.core import rush as RU
        self.assertTrue({boss for _r, boss, _m in RU.fights()} <= set(B.BOSSES_OUTSIDE))


class Recruits(unittest.TestCase):
    def test_follow(self):
        now, owned = [100], set()
        mem = lambda a, n: struct.pack('<I', now[0]) if n == 4 else bytes(1 if i in owned else 0 for i in range(n))
        ch = CV.ChallengesV2.__new__(CV.ChallengesV2); ch.c = types.SimpleNamespace(mem=mem, export=lambda n: 0); ch.recruits, ch.owned, ch.time = [], None, None
        slime = ch.kind(0x16)
        self.assertFalse(ch.follow_recruits())
        owned |= {0x10, 0x16}; now[0] = 200
        self.assertTrue(ch.follow_recruits()); self.assertEqual(ch.recruits, [[200, slime]], 'the one the story gives is not counted')
        owned.discard(0x16); now[0] = 300; ch.follow_recruits()
        owned.add(0x16); now[0] = 400; ch.follow_recruits()
        self.assertEqual(ch.recruited(slime), 2, 'lost, then another one')
        now[0] = 250; ch.follow_recruits(); self.assertEqual(ch.recruited(slime), 1, 'an earlier save loaded')
        owned |= {0x17, 0x18}; now[0] = 90000; ch.follow_recruits(); self.assertEqual(ch.recruited(slime), 3, 'a later save: at least those there are')


@unittest.skipUnless(APK and SAVES, 'real engine: DQ_APK_DQ5=<folder of the APKs> DQ_SAVES_DQ5=<folder of the saves>')
class RealEngine(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from dq456_pc.core import engine as ENGINE
        import _saves
        cls.E = ENGINE.Engine(APK, SAVES, tempfile.mkdtemp(prefix='sv_dq5_rules_')); cls.part_battle = ENGINE.PART_BATTLE
        cls.E.load_save(1); _saves.settle(cls.E)

    def test_hooks(self):
        self.assertEqual([m for m in self.E.missing_hooks if m.startswith(('cheats', 'challenges', 'casino', 'end of a battle'))], [])

    def test_state(self):
        from dq456_pc.core import progress_v2 as P2
        pr = P2.of(tempfile.mkdtemp(), 'dq5'); pr.adventure(None, True); pr._state(self.E); cat = pr._catalog_of(self.E)
        self.assertEqual((len(cat['flags']), len(cat['pages'])), (B.TREASURES, B.PAGES))
        self.assertIn(1, pr.facts['joined']); self.assertIn(pr.facts['chapter'], (1, 2, 3)); self.assertGreaterEqual(pr.hero_level(self.E), 1)

    def test_rush_battle(self):
        from dq456_pc.core import rush as RU
        from dq456_pc.persistence import savestates as SS
        snap = SS.snapshot(self.E)
        self.E.start_rush_battle(143, RU.scenery(self.E.core.fs, 'caout1'))
        for _ in range(60): self.E.step(0, 0)
        self.assertEqual(self.E.state.part, self.part_battle); SS.apply(self.E, snap)

    def test_members_and_cheats(self):
        ch = self.E.cheats
        self.assertTrue(any(n == 1 for n, _hs in ch.members())); self.assertTrue(ch.harmful); self.assertTrue(ch.monsters())


if __name__ == '__main__':
    unittest.main(verbosity=2)
