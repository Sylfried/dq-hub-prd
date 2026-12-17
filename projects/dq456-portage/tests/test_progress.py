"""What the player has seen of Dragon Quest IV and its achievements (core/progress.py, persistence/achievements.py, window/achievements_window.py): the original engine
runs under Unicorn for the second part.

    DQ_APK=<folder of the patched APKs> DQ_SAVES=<folder of the saves> python3 tests/test_progress.py

Without these two variables, only the first part runs (the list, its kinds, the file, the adventure's own record, a cheat). The saves are only opened read-only.
What is measured with the engine (the first save whose party has the hero and two other members, DQ IV's chapter 5 or later):
  - the game's state read: the chapter, the members (and in which chapter), the hero's level, the items, the gold, the medals given to their king, the bestiary's pages
    met, defeated and their loot, the containers taken, the destinations of Zoom; the achievements they reach unlocked (a card each);
  - a real battle won: the monster met and beaten, the first victory, an excellent move (the cheat "Always excellent", in a test adventure);
  - its description names the game's monster or item (TextAPI);
  - a monster arena bet won on the highest odds (the game's own menu after the fight)."""
import json, os, struct, sys, tempfile, unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dq456_pc.core import progress as PR
from dq456_pc.persistence import achievements as A

APK, SAVES = os.environ.get('DQ_APK'), os.environ.get('DQ_SAVES')


class List(unittest.TestCase):
    def test_list(self):
        names = [n for n, _p, _k in A.LIST]
        from dq456_pc.window import achievements_window as AW
        self.assertEqual(len(names), len(set(names))); self.assertEqual(A.TOTAL, sum(p for _n, p, _k in A.LIST)); self.assertTrue(all(p > 0 for _n, p, _k in A.LIST))
        for game in ('dq4', 'dq5', 'dq6'):                       # (the sections of the list: its first achievement begins one, each named)
            m = A.of(game); self.assertEqual([n for n, _p, _k in m.LIST if n in m.SECTIONS], list(m.SECTIONS)); self.assertIn(m.LIST[0][0], m.SECTIONS)
            self.assertTrue(all(s.partition('_')[0] in AW.SECTIONS for s in m.SECTIONS.values()), game)
        self.assertEqual(len(A.ITEMS), 167); self.assertIn(33, A.ITEMS); self.assertNotIn(34, A.ITEMS)
        self.assertEqual(set(AW.TITLES), set(names) | set(A.of('dq5').POINTS) | set(A.of('dq6').POINTS))
        self.assertTrue(all(n in AW.DESCRIPTIONS or k[0] in AW.KIND_DESCRIPTIONS for n, _p, k in A.LIST))

    def test_kinds(self):
        f = PR.Progress._no_facts()
        f['joined'] |= {3, '8@5', '9@5'}; f['beaten'] |= {179, 300}; f['owned'] |= {42, 72, 82}; f['chapter'] = 3; f['level'] = 25; f['events'] |= {'msg.17085', 'msg.804096'}
        f['counts']['treasures'] = 150
        ok = lambda n: A.reached(next(k for m, _p, k in A.LIST if m == n), f)
        self.assertTrue(ok('prologue')); self.assertTrue(ok('sisters_join')); self.assertFalse(ok('torneko_joins')); self.assertTrue(ok('psaros_pawn'))
        self.assertTrue(ok('foo_chow')); self.assertFalse(ok('pandemonium')); self.assertTrue(ok('chapter_2')); self.assertFalse(ok('chapter_3'))
        self.assertTrue(ok('level_20')); self.assertFalse(ok('level_40')); self.assertTrue(ok('tourney')); self.assertFalse(ok('rowand')); self.assertTrue(ok('treasure_c'))
        f['levels'] = {'1': 25, '5': 99, '6': 98}; self.assertTrue(ok('max_kiryl')); self.assertFalse(ok('max_borya'))
        f['events'] |= {'knows.7.%d' % n for n in (209, 212, 215)}; self.assertFalse(ok('spells_torneko')); f['events'].add('knows.7.216'); self.assertTrue(ok('spells_torneko'))
        self.assertEqual([A.progress_of(k, f) for n, _p, k in A.LIST if n in ('level_40', 'max_borya', 'spells_kiryl', 'spells_torneko')], [(25, 40), (98, 99), (0, 13), (4, 4)])
        self.assertFalse(ok('castle_escape'), 'chapter 3 reached, its message not seen'); self.assertFalse(ok('tunnel')); self.assertFalse(ok('armlet'))
        self.assertEqual(A.progress_of(('messages', (804096, 804103)), f), (1, 2)); self.assertEqual(A.progress_of(('count', 'treasures', 200), f), (150, 200))

    def test_ends(self):
        met = A.ends({'difficulty': 4, 'exp_rate': 0.5}, {'permadeath': 'on', 'no_bank': 'abandoned'}, {'items': 1, 'loot': 0}, 0, 3600.0, 25, False)
        self.assertEqual(met, {'dragon_god', 'hard_exp', 'permadeath', 'rd_items', 'no_death', 'low_level', 'swift', 'no_zenith_sword'})
        self.assertEqual(A.ends(None, {}, {}, 2, None, 60, True), set())
        self.assertFalse(A.in_reach('ch_no_bank', ('end', 'no_bank'), {'no_bank': 'abandoned'}, {}, False)); self.assertTrue(A.in_reach('no_death', ('end', 'no_death'), {}, {}, False))
        self.assertFalse(A.in_reach('dragon_god', ('end', 'dragon_god'), {}, {}, False)); self.assertTrue(A.in_reach('rd_loot', ('end', 'rd_loot'), {}, {'loot': 1}, False))


class File(unittest.TestCase):
    def setUp(self): self.t = tempfile.mkdtemp(prefix='progress_')

    def test_noted_unlocked_and_kept(self):
        p = PR.Progress(self.t); got = []; p.on_unlock = got.append
        p.battle({'outcome': 'victory', 'monsters': [(179, True), (5, False)]})
        p.message(17085); p.message(12345)                                          # (an achievement's message kept; another not)
        self.assertEqual(p.enemies, {179, 5}); self.assertIn(179, p.facts['beaten']); self.assertIn(5, p.facts['beaten'])          # (a battle won: every monster in it beaten)
        self.assertIn('msg.17085', p.facts['events']); self.assertNotIn('msg.12345', p.facts['events'])
        self.assertEqual(set(got), {'first_victory', 'psaros_pawn', 'tourney'})
        self.assertTrue(p.save()); q = PR.Progress(self.t)
        self.assertEqual((q.enemies, set(q.unlocked), q.facts['beaten']), (p.enemies, set(p.unlocked), p.facts['beaten']))
        self.assertFalse(q.save())                                                   # (nothing new)
        q.set_texts('fr-fr', {'healie': 'Faire rejoindre Healie'}); self.assertTrue(q.save()); self.assertEqual(PR.Progress(self.t).texts, {'fr-fr': {'healie': 'Faire rejoindre Healie'}})          # (for the hub)

    def test_adventure_cheat_and_again(self):
        p = PR.Progress(self.t); unlocked, again = [], []; p.on_unlock = unlocked.append; p.on_again = again.append
        p.adventure(None, new=True); p.battle({'outcome': 'victory', 'monsters': [(68, True)]})
        self.assertEqual(set(unlocked), {'first_victory', 'metal_slime'}); rec = p.adventure_record(); self.assertEqual(set(rec['done']), {'first_victory', 'metal_slime'})
        p.adventure(None, new=True); p.battle({'outcome': 'victory', 'monsters': [(68, True)]})          # (another adventure: done again, no points)
        self.assertEqual(set(again), {'first_victory', 'metal_slime'}); self.assertEqual(len(unlocked), 2)
        p.cheated = lambda: True; p.adventure(None, new=True); p.battle({'outcome': 'victory', 'monsters': [(140, True)]})
        self.assertNotIn('metal_king', p.unlocked); self.assertIn('metal_king', p.unearned); self.assertNotIn(140, p.facts['beaten'])          # (a cheat: unearned)
        p.cheated = lambda: False; p.adventure(rec, new=False); p.battle({'outcome': 'victory', 'monsters': [(140, True)]})
        self.assertIn('metal_king', p.unlocked); self.assertNotIn('metal_king', p.unearned)

    def test_nothing_retroactive(self):
        """What a save or a savestate held when it was loaded unlocks nothing; what is reached then does, and a battle won again too."""
        p = PR.Progress(self.t); got, again = [], []; p.on_unlock = got.append; p.on_again = again.append
        held = {'facts': {'beaten': [68], 'events': ['victory'], 'joined': [3]}, 'done': []}
        def check(): p._check(); p.priming = None
        p.adventure(held, new=False); p._fact('gold', 100000); check(); self.assertEqual((got, again), ([], []))
        p._fact('chapter', 2); check(); self.assertEqual(got, ['chapter_1'])          # (reached as it is played)
        p.battle({'outcome': 'victory', 'monsters': [(68, True)]}); self.assertEqual(set(got), {'chapter_1', 'first_victory', 'metal_slime'})
        p.loaded(); p._fact('chapter', 3); check(); self.assertEqual((len(got), again), (3, []))          # (a savestate further on)
        p._fact('chapter', 4); check(); self.assertEqual(got[-1], 'chapter_3')
        p.adventure(None, new=True); p._fact('counts', ('owned', 167)); p._fact('joined', 3); check(); self.assertEqual(got[-1], 'prologue'); self.assertEqual(len(got), 5)          # (the items of other adventures)

    def test_journal_times(self):
        """When the facts of the hub's journal first came, kept with the adventure; none for what an adventure kept before held."""
        p = PR.Progress(self.t); p.adventure(None, new=True); p._fact('switches', 54); p._fact('chapter', 2); p._fact('gold', 9)
        rec = json.loads(json.dumps(p.adventure_record())); self.assertEqual(set(rec['times']), {'switches.54', 'chapter.2'}); self.assertEqual(rec['facts']['switches'], [54])
        rec['times']['switches.54'] = 7; p.adventure(rec, new=False); p._fact('switches', 54); p._fact('joined', 4)
        self.assertEqual((p.times['switches.54'], set(p.times)), (7, {'switches.54', 'chapter.2', 'joined.4'}))
        del rec['times']; p.adventure(rec, new=False); p._fact('switches', 60); self.assertEqual((p.times, 60 in p.mine['switches']), ({}, True))

    def test_explored(self):
        """The maps an adventure entered and the tiles of the world maps around its party, kept with it; an adventure kept before: every map seen."""
        from types import SimpleNamespace as NS
        from dq456_pc.core.engine import PART_FIELD, PART_TOWN
        p = PR.Progress(self.t); p.maps |= {'caf1', 'haout'}; p.adventure(None, new=True)
        engine = NS(core=NS(mem=lambda a, n: struct.pack('<I', 2)), _global=lambda: 0)
        p._explore(engine, NS(part=PART_TOWN, field=None), 'haout'); p._explore(engine, NS(part=PART_FIELD, field={'cam': (1600.0, 40.0)}), 'haout')
        rec = json.loads(json.dumps(p.adventure_record())); self.assertEqual(rec['maps'], ['haout']); self.assertEqual(set(rec['worlds']), {'2'})
        q = PR.Progress(self.t); q.adventure(rec, new=False); bits = q.worlds[2]; seen = lambda x, y: bool(bits[(y * 192 + x) >> 3] & 0x80 >> (x & 7))
        self.assertEqual((seen(100, 2), seen(106, 2), seen(107, 2), seen(100, 190), q.explored), (True, True, False, True, {'haout'}))          # (its edges meet)
        del rec['maps']; rec['worlds']['2'] = 'no'; p.adventure(rec, new=False); self.assertEqual((p.explored, p.worlds), ({'caf1', 'haout'}, {}))

    def test_wipe_replay_and_reset(self):
        p = PR.Progress(self.t); wiped = []; p.on_wipe = lambda: wiped.append(1)
        p.battle({'outcome': 'defeat', 'monsters': [(3, False)]}); self.assertEqual(wiped, [1]); self.assertNotIn(3, p.facts['beaten'])
        p.paused = lambda: True; p.battle({'outcome': 'victory', 'monsters': [(4, True)]}); self.assertNotIn(4, p.enemies)          # (a battle replayed: nothing)
        p.paused = lambda: False; p.save()
        import json
        with open(os.path.join(self.t, PR.FILE), encoding='utf-8') as f: d = json.load(f)
        with open(os.path.join(self.t, PR.FILE), 'w', encoding='utf-8') as f: json.dump({'format': 1, 'reset': 'x'}, f)          # (the hub emptied it)
        p.battle({'outcome': 'victory', 'monsters': [(9, True)]}); p.save()
        q = PR.Progress(self.t); self.assertEqual(q.reset_mark, 'x'); self.assertNotIn(3, q.enemies); self.assertTrue(d['enemies'])


class GamesAndModes(unittest.TestCase):
    """The rules the same for the three games; the normal game, timed or not, gives nothing to the hub's bonus."""
    def test_dq5_notes_without_dq4s_achievements(self):
        import types
        t = tempfile.mkdtemp(prefix='progress_'); p = PR.Progress(t, 'dq5'); got = []; p.on_unlock = got.append
        p.adventure(None, new=True); p.message(17085); p.battle({'outcome': 'victory', 'monsters': [(179, True)]}, types.SimpleNamespace())
        p.step(types.SimpleNamespace(state=types.SimpleNamespace(sounds=[(35, 300), (37, 0x30e)], game_map='f01'), cheats=None))
        self.assertEqual((got, p.enemies, p.sounds, p.musics, p.maps), (['first_victory'], {179}, {300}, {14}, {'f01'})); self.assertNotIn('msg.17085', p.facts['events'])
        self.assertTrue(p.save()); q = PR.Progress(t, 'dq5'); self.assertEqual((q.enemies, q.musics, list(q.unlocked)), ({179}, {14}, ['first_victory']))

    def test_the_normal_game_notes_nothing(self):
        import types
        p = PR.Progress(tempfile.mkdtemp(prefix='progress_')); p.off = True; got, finals = [], []; p.on_unlock = got.append; p.on_final = lambda: finals.append(1)
        engine = types.SimpleNamespace(cheats=types.SimpleNamespace(members=lambda: []))
        p.message(17085); p.battle({'outcome': 'victory', 'monsters': [(A.FINAL[-1], True)]}, engine)
        self.assertEqual((got, p.enemies, p.facts, p.save()), ([], set(), PR.Progress._no_facts(), False)); self.assertEqual(finals, [1])          # (its speedrun's end alone)
        p.adventure(None, new=True); p.battle({'outcome': 'victory', 'monsters': [(179, True)]}, engine)          # (timed: what it did itself, for its key moments)
        self.assertEqual((p.mine['beaten'], got, p.facts, p.done, p.save()), ({179}, [], PR.Progress._no_facts(), set(), False))

    def test_the_window(self):
        import types
        from dq456_pc.persistence import settings as RG
        from dq456_pc.window import achievements_window as AW
        def window(**play):
            w = types.SimpleNamespace(history=types.SimpleNamespace(observers=[], replaying=False), game_rules=types.SimpleNamespace(died=None),
                                      speedrun=types.SimpleNamespace(end=lambda: None), _speedrun_setup=lambda folder: None, _end_conditions=None, _achievement_card=None)
            folder = tempfile.mkdtemp(prefix='window_'); path = os.path.join(folder, 'settings.json')
            with open(path, 'w', encoding='utf-8') as f: json.dump(play, f)
            w.reg = RG.Settings(path); AW.AchievementsMixin._progress_setup(w, folder); return w
        for play, notes in (({}, True), ({'play_speedrun': True}, True), ({'play_mode': 'normal'}, False), ({'play_mode': 'normal', 'play_speedrun': True}, False)):
            w = window(**play); self.assertEqual((w.progress is not None, w.history.observers[-1].off), (notes, not notes), play)
        path = os.path.join(tempfile.mkdtemp(prefix='window_'), 'settings.json')
        with open(path, 'w', encoding='utf-8') as f: json.dump({'play_mode': 'normal'}, f)
        s = RG.Settings(path, enhanced=True); self.assertFalse(s.normal()); s.store()          # (the hub's battles: the enhanced game; the mode chosen kept)
        self.assertTrue(RG.Settings(path).normal())


class CasinoAndTown(unittest.TestCase):
    def test_casino_and_migrant_town(self):
        """The casino's events (Engine._casino_watch_hooks): the jackpot, poker's double or nothing to its end (its twelfth round won; or over 10000 tokens), not a
        twelfth round lost; Pioneer Town's stages (its maps ss1out to ss5out), those since the one seen last too."""
        import types
        p = PR.Progress(tempfile.mkdtemp(prefix='progress_')); got = []; p.on_unlock = got.append
        eng = types.SimpleNamespace(state=types.SimpleNamespace(sounds=[], game_map='ss0out'), casino_events=[824039, 824053, 824049], cheats=None)
        p.step(eng); self.assertEqual(got, []); self.assertEqual(eng.casino_events, [])
        eng.casino_events += ['jackpot', 824039, 824049]; p.step(eng); self.assertEqual(set(got), {'jackpot', 'double_or_nothing'})
        q = PR.Progress(tempfile.mkdtemp(prefix='progress_')); q.on_unlock = got.append; eng.casino_events += [824035, 'long_shot']; q.step(eng)
        self.assertIn('long_shot', got); self.assertEqual(got.count('double_or_nothing'), 2)
        got.clear(); p.adventure(None, new=True); eng.state.part = None; eng.state.game_map = 'ss3out'; p.step(eng); p.step(eng); self.assertEqual(got, ['town_3'])
        eng.state.game_map = 'ss5out'; p.step(eng); self.assertEqual(got[1:], ['town_4', 'migrant_town'])


@unittest.skipUnless(APK and SAVES, 'real engine: DQ_APK=<folder of the patched APKs> DQ_SAVES=<folder of the saves>')
class RealEngine(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import test_cheats as TC
        TC.RealEngine.setUpClass(); cls.t = TC.RealEngine('test_heal'); cls.eng, cls.c = cls.t.eng, cls.t.c
        import _saves as SV
        from dq456_pc.persistence import savestates as SS
        for n in (1, 2, 3, 4, 5):
            cls.eng.load_save(n); SV.settle(cls.eng)
            members = [m for m, _hs in cls.eng.cheats.members()]
            if any(m in A.HEROES for m in members) and len(members) > 2: cls.snap = SS.snapshot(cls.eng); break
        else: raise unittest.SkipTest('no save with the hero and two other members')

    def setUp(self):
        from dq456_pc.persistence import savestates as SS
        SS.apply(self.eng, self.snap); self.folder = tempfile.mkdtemp(prefix='progress_'); self.p = PR.Progress(self.folder); self.got = []; self.p.on_unlock = self.got.append
        self.eng.cheats.set_lasting({})

    def test_state(self):
        eng, c, p = self.eng, self.c, self.p; p.adventure(None, new=True)
        p._state(eng); X = c.export
        chapter = struct.unpack('<I', c.mem(X(PR.G_STORY) + PR.CHAPTER, 4))[0]; members = [m for m, _hs in eng.cheats.members()]
        self.assertEqual(p.facts['chapter'], chapter); self.assertGreaterEqual(chapter, 5)
        self.assertLessEqual({54, 103, 156, 200, 303}, p.facts['switches'])                    # (the story's: a moment of each chapter played)
        self.assertEqual(PR.Progress.chapter(eng), chapter)                                    # (the speedrun's splits)
        self.assertTrue(all(m in p.facts['joined'] and '%d@%d' % (m, chapter) in p.facts['joined'] for m in members))
        self.assertEqual(p.facts['level'], p.hero_level(eng)); self.assertTrue(p.facts['owned'])
        gold = struct.unpack('<I', c.mem(X(PR.G_PARTY) + PR.GOLD, 4))[0]; self.assertEqual(p.facts['gold'], gold)
        counts = p.facts['counts']
        self.assertEqual(counts['medals'], min(99, struct.unpack('<I', c.mem(X(PR.G_PARTY) + PR.MEDALS_GIVEN, 4))[0]))
        self.assertEqual(counts['bestiary'], c.call(X('_ZN6status12BattleResult15getEncountCountEv'), X(PR.RESULT)) & 0xffff)
        cat = p._catalog_of(eng); self.assertEqual(len(cat['flags']), A.TREASURES); self.assertEqual(len(cat['loot']), A.LOOT_PAGES); self.assertTrue(cat['zoom'])
        self.assertEqual(len(p.facts['dropped']), counts['loot']); self.assertLessEqual(p.facts['dropped'], {cat['pages'][q] for q in cat['loot']})   # (the monsters whose item was got: the hub's)
        p._check()
        self.assertIn('chapter_4', self.got); self.assertIn('prologue', self.got)

    def test_battle_won(self):
        """A real battle against the test's monster (tests/test_cheats.py's save and monster): met, beaten, the first victory; with "Always excellent", an excellent move."""
        eng = self.eng; self.t.setUp()                                                 # (test_cheats' save: a short battle)
        from dq456_pc.core import history as HI
        h = HI.History(None); h.observers.append(self.p)
        self.t.monster[0] = 40; eng.cheats.set_lasting({'party': ['always_excellent']})
        steps = self.t.battle(3000, watch=lambda: (self.p.step(eng), h.do_update(eng)))
        for _ in range(60): eng.step(0, 0); h.do_update(eng); self.p.step(eng)
        self.assertIsNone(h.error); self.assertIn(40, self.p.enemies, steps); self.assertIn(40, self.p.facts['beaten'])
        self.assertIn('first_victory', self.got); self.assertIn('excellent', self.got)

    def test_arena_long_shot(self):
        """MaterielMenu_FIGHT_STADIUM::menuSetup after a bet won (g_Global + 0xbd = 1): the monster backed had the highest odds of the fight, or not."""
        eng, c = self.eng, self.c; X = c.export
        single = X('_ZN19FightStadiumManager12getSingletonEv'); word = struct.unpack('<I', c.mem(single + 4, 4))[0]; imm = (word >> 29 & 3) | (word >> 5 & 0x7ffff) << 2
        manager = single + 4 + (imm - (1 << 21) if imm & 1 << 20 else imm); g = eng._global()
        for chosen, expected in ((2, ['long_shot']), (0, [])):
            c.mem_w(manager, struct.pack('<4h', 10, 20, 30, -1)); c.mem_w(manager + 0x10, struct.pack('<4h', 15, 30, 85, 99))          # (a fourth odds with no monster: left out)
            c.mem_w(g + 0xbd, bytes([1])); c.mem_w(g + 0x20, struct.pack('<i', chosen)); c.mem_w(g + 0x24, struct.pack('<i', 10)); eng.casino_events.clear()
            c.call(X('_ZN26MaterielMenu_FIGHT_STADIUM9menuSetupEv'), X('gMaterielMenu_FIGHT_STADIUM'), label='menuSetup')
            self.assertEqual(eng.casino_events, expected)

    def test_descriptions(self):
        from dq456_pc.window import achievements_window as AW
        self.assertNotIn('#', AW.description('estark', self.c)); self.assertNotIn('#', AW.description('zenith_helm', self.c)); self.assertIn('100', AW.description('treasure_c'))
        self.assertTrue(AW.description('chapter_1')); self.assertTrue(AW.title('psaro'))


if __name__ == '__main__':
    unittest.main()
