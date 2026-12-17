"""Dragon Quest VI's achievements, challenges and cheats (core/cheats_v2.py, challenges_v2.py, progress_v2.py, minigames_v2.py, persistence/achievements_dq6.py):

1. each achievement has a title, a description and points;
2. the challenge of the vocations: what each character may take up leads to what it needs;
3. (real engine, DQ_APK_DQ6 and DQ_SAVES_DQ6) every hook finds its instruction; the state of the adventure is read; a vocation mastered, refused; a boss rush's fight.

    python3 tests/test_dq6_rules.py
"""
import os, struct, sys, tempfile, unittest

os.environ['DQ_GAME'] = 'dq6'
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, '..'))
from dq456_pc.core import challenges_v2 as CV
from dq456_pc.persistence import achievements as A, achievements_dq6 as B, game_rules as GR

APK, SAVES = os.environ.get('DQ_APK_DQ6'), os.environ.get('DQ_SAVES_DQ6')


class Achievements(unittest.TestCase):
    def test_texts(self):
        from dq456_pc.window import achievements_window as AW
        names = [n for n, _p, _k in B.LIST]
        self.assertEqual(len(names), len(set(names))); self.assertTrue(all(p > 0 for _n, p, _k in B.LIST)); self.assertIs(A.of('dq6'), B)
        for n in names: self.assertNotIn(AW.title(n), ('', n), n); self.assertTrue(AW.description(n), n)
        self.assertEqual(AW.points_name(), 'DQ6M')

    def test_every_end_condition_exists(self):
        for n, _p, k in B.LIST:
            if n.startswith('ch_'): self.assertIn(k[1], GR.CHALLENGES)

    def test_rush(self):
        from dq456_pc.core import rush as RU
        self.assertTrue({boss for _r, boss, _m in RU.fights()} <= set(B.BOSSES_OUTSIDE))


class Vocations(unittest.TestCase):
    def test_what_they_need(self):
        needs = {10: {1, 2}, 11: {1, 3}, 12: {2, 4}, 13: {3, 4}, 14: {6, 7, 8}, 15: {5, 9}}
        from dq456_pc.persistence import achievements_dq6 as A6
        self.assertEqual(set(CV.VOCATIONS), {2, 3, 4, 5, 6, 7, 8, *A6.SLIMES})          # (everyone who joins but the hero)
        for own in CV.VOCATIONS.values():
            for job in own: self.assertTrue(needs.get(job, set()) <= own, job)


@unittest.skipUnless(APK and SAVES, 'real engine: DQ_APK_DQ6=<folder of the APKs> DQ_SAVES_DQ6=<folder of the saves>')
class RealEngine(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from dq456_pc.core import engine as ENGINE
        import _saves
        cls.E = ENGINE.Engine(APK, SAVES, tempfile.mkdtemp(prefix='sv_dq6_rules_')); cls.part_battle = ENGINE.PART_BATTLE
        cls.E.load_save(1); _saves.settle(cls.E)

    def test_hooks(self):
        self.assertEqual([m for m in self.E.missing_hooks if m.startswith(('cheats', 'challenges', 'casino', 'end of a battle', 'randomizer', 'tactics'))], [])

    def test_state(self):
        from dq456_pc.core import progress_v2 as P2
        pr = P2.of(tempfile.mkdtemp(), 'dq6'); pr.adventure(None, True); pr._state(self.E); cat = pr._catalog_of(self.E)
        self.assertEqual((len(cat['flags']), len(cat['pages'])), (B.TREASURES, B.PAGES))
        self.assertIn(1, pr.facts['joined']); self.assertIn(pr.facts['chapter'], range(1, 6)); self.assertGreaterEqual(pr.hero_level(self.E), 1)

    def test_vocations(self):
        from dq456_pc.core import progress_v2 as P2
        from dq456_pc.persistence import savestates as SS
        E, ch = self.E, self.E.cheats; snap = SS.snapshot(E); n = ch.members()[0][0]
        self.assertTrue(ch.master(n, (3,)))
        pr = P2.of(tempfile.mkdtemp(), 'dq6'); pr.adventure(None, True); pr._state(E)
        self.assertIn('job.3', pr.facts['events']); SS.apply(E, snap)

    def test_a_monsters_vocations(self):
        E, ch = self.E, self.E.cheats; c = E.core; _n, hs = ch.members()[0]
        can = lambda job: c.call(c.export(CV.SELECT_JOB), 0, job, label='isEnableSelectJob') & 1
        c.mem_w(hs, struct.pack('<H', 26)); E.challenges.on = frozenset({'vocations'})          # (the hero read as Healie)
        try: self.assertEqual((can(1), can(4)), (0, 1))
        finally: c.mem_w(hs, struct.pack('<H', 1)); E.challenges.on = frozenset()
        self.assertEqual(can(1), 1)

    def test_heal(self):
        ch, c = self.E.cheats, self.E.core; hs = ch.members()[0][1]; at = lambda f: struct.unpack('<2H', c.mem(hs + f, 4))
        for f in (ch.HP, ch.MP): c.mem_w(hs + f, struct.pack('<H', 1))
        ch.heal()
        for f in (ch.HP, ch.MP): self.assertEqual(*at(f))

    def test_rush_battle(self):
        from dq456_pc.core import rush as RU
        from dq456_pc.persistence import savestates as SS
        snap = SS.snapshot(self.E)
        self.E.start_rush_battle(121, RU.scenery(self.E.core.fs, 't01uf3'))
        for _ in range(60): self.E.step(0, 0)
        self.assertEqual(self.E.state.part, self.part_battle); SS.apply(self.E, snap)


if __name__ == '__main__':
    unittest.main(verbosity=2)
