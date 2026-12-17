"""The hub's battles (core/rush.py, window/rush_window.py, the Esc menu's Rush page; the Dragon Warrior hub's rules):

  1. the points (5 x k, healing, shuffled), what is kept (the end, a stop at a step, out: half of the last step), a cheated adventure;
  2. the scenery of a boss fight (the map's event battle map, param_map_floor.dat);
  3. a rush's course: the steps ask, a stop, a loss;
  4. the Esc menu: no Rush page without the hub's battles; under way: Go on / Stop at a step, Give up between two;
  5. the real engine (DQ_APK, DQ_SAVES): Engine.start_rush_battle starts the game's own fight of a boss in its scenery.

    python3 tests/test_rush.py
"""
import os, struct, sys, types, unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dq456_pc.core import rush as RU

APK, SAVES = os.environ.get('DQ_APK'), os.environ.get('DQ_SAVES')


class Rules(unittest.TestCase):
    def test_points(self):
        self.assertEqual([RU.points(n, 'none') for n in (1, 5, 10)], [5, 75, 275])
        self.assertEqual((RU.points(10, 'five'), RU.points(10, 'each'), RU.points(10, 'none', True)), (206, 137, 412))
        self.assertEqual((RU.kept(7, 'out', 'none'), RU.kept(7, 'stop', 'none'), RU.kept(12, 'end', 'none')), (37, 140, 390))

    def test_course(self):
        r = RU.Rush([(z, None) for z in range(7)])
        self.assertEqual(r.next(), (0, None))
        for _ in range(5): r.won()
        self.assertTrue(r.asking); self.assertIsNone(r.next()); self.assertEqual(r.secured(), (75, 37))
        r.go_on(); r.won(); r.lost(); self.assertEqual((r.outcome, r.gained()), ('out', 37))
        r = RU.Rush([(z, None) for z in range(6)], 'five')
        for _ in range(5): r.won()
        r.stop(); self.assertEqual((r.outcome, r.gained()), ('stop', RU.points(5, 'five')))
        r = RU.Rush([(z, None) for z in range(3)], 'each', cheated=True); self.assertTrue(r.heals_now())
        for _ in range(3): r.won()
        self.assertEqual((r.outcome, r.gained()), ('end', 0))                    # (a cheated adventure: no points)
        r = RU.Rush([(z, None) for z in range(12)], 'five')
        for _ in range(5): r.won()
        r.go_on(); self.assertTrue(r.heals_now())                                 # (healed at each step)
        self.assertEqual([RU.heal_price(n) for n in (1, 4, 5, 10)], [5, 5, 10, 15])
        r = RU.Rush([(z, None) for z in range(12)], 'choice', left=12)
        r.won(); self.assertTrue(r.healing); self.assertIsNone(r.next())          # (asked between two battles)
        self.assertEqual((r.heal_answer(True), r.left, r.heals_now(), r.next()), (5, 7, True, (1, None)))
        r.won(); self.assertEqual((r.heal_answer(False), r.left, r.heals_now()), (0, 7, False))
        for _ in range(3): r.won(); r.heal_answer(False)
        self.assertFalse(r.healing); r.go_on(); self.assertEqual(r.secured()[0], 75)   # (10 points asked then, more than those left: not offered; all the points)

    def test_the_hubs_battles(self):
        r = RU.from_hub({"fights": [{"monster": 35, "row": 4}, {"monster": 0, "row": 4, "scenery": "btl_pl"}, {"monster": "x"}], "heal": "each", "random": True})
        self.assertEqual(r.fights, [(158, 'mcout2'), (4, None, 0, 'btl_pl')])               # (a boss: its own fight; a monster: alone on its row)
        self.assertTrue(r.shuffled and not r.duel)
        g = lambda groups: RU.from_hub({"fights": [{"monster": 35, "row": 4}, {"monster": 0, "row": 4}], "groups": groups}).fights
        self.assertEqual(g(True), [(158, 'mcout2'), (4, None, 0, None, True)])                  # (a rush's "Normal": a group of the row; a boss's own fight)
        self.assertEqual(g(False), [(158, 'mcout2', 35, None), (4, None, 0, None)])             # ("1 enemy": alone, a boss too)
        r.won(); r.won(); self.assertEqual((r.outcome, r.gained()), ('end', RU.kept(2, 'end', 'each', True)))
        duel = lambda: RU.from_hub({"fights": [{"monster": 0, "row": 4}], "duel": True})
        d = duel(); d.won(); self.assertEqual((d.outcome, d.gained()), ('end', 0))
        slime = lambda **fate: [dict({'total': 1, 'defeated': 0, 'fled': 0, 'vanished': 0}, **fate)]
        for report, expected in (({'outcome': 'defeat', 'enemies': slime()}, ('out', True)), ({'outcome': 'escape', 'enemies': slime()}, ('out', False)),
                                 ({'outcome': 'escape', 'enemies': slime(fled=1)}, ('end', False)), ({'outcome': 'victory', 'enemies': slime(defeated=1)}, ('end', False))):
            d = duel(); d.ended(report); self.assertEqual((d.outcome, d.dead), expected)          # (points lost for the party dead alone; a monster that ran away: passed)
        e = RU.from_hub({"fights": [{"monster": 0, "row": 4}], "endless": True})
        for _ in range(7): e.won()
        self.assertEqual((e.outcome, e.done, len(e.fights) >= 8), (None, 7, True))
        self.assertIsNone(RU.from_hub({"fights": []}))

    @unittest.skipUnless(APK, 'real game files: DQ_APK=<folder of the APKs>')
    def test_scenery(self):
        import zipfile
        z = zipfile.ZipFile(os.path.join(APK, 'split_UnityDataAssetPack.apk'))
        fs = types.SimpleNamespace(open=lambda n: z.read('assets/' + n))
        self.assertEqual([RU.scenery(fs, m) for m in ('tab1b', 'cbf2', 'zaout', 'nowhere')], ['btlta2', 'btlcb2', None, None])


class Page(unittest.TestCase):
    def setUp(self):
        import pyglet
        pyglet.options['shadow_window'] = False
        import test_pause_pages as TP
        self.TP = TP
        from dq456_pc.menus import pause as PA
        self.J, self.p = TP.menu('rush')
        J = self.J; J.rush = None; J._rush_fighting = False; J.progress = types.SimpleNamespace(list=(1,)); self.calls = []
        J.rush_go_on = lambda: self.calls.append('go_on'); J.rush_stop = lambda: self.calls.append('stop'); J.rush_give_up = lambda: self.calls.append('give_up')

    def test_under_way(self):
        J, p = self.J, self.p; lines = lambda: [x['l'] for x in p._entries_root()]
        self.assertNotIn('menu.rush', lines()); self.assertEqual(p._entries(), [])
        J.rush = RU.Rush([(z, None) for z in range(8)])
        self.assertIn('menu.rush', lines())
        for _ in range(5): J.rush.won()
        e = p._entries(); self.assertEqual([x['l'] for x in e[1:]], ['rush.go_on', 'rush.stop'])
        e[2]['ok'](); self.assertEqual(self.calls, ['stop'])
        J.rush.go_on(); e = p._entries(); self.assertEqual([x['l'] for x in e[1:]], ['rush.give_up']); e[1]['ok'](); self.assertEqual(self.calls[-1], 'give_up')


class Window(unittest.TestCase):
    def test_start_and_question(self):
        """Started once the log is loaded (the player free for a while, no fade), the slime (monster 0) alone; a question closed without an answer comes back."""
        from dq456_pc.core import engine as ENGINE
        from dq456_pc.window import rush_window as RW
        N = types.SimpleNamespace
        eng = N(state=N(part=ENGINE.PART_TOWN), force_next=None, fade=ENGINE.FADE_FLAG, started=[], cheats=N(heal=lambda: None))
        eng.flags = lambda: eng.fade
        eng.start_rush_battle = lambda row, scenery, final, among=None: eng.started.append((row, scenery))
        w = type('W', (RW.RushMixin,), {})()
        w.args = N(hub_battles=None); w.history = N(observers=[]); w.opened = []
        w.pause = N(opened=False, open_menu=lambda side: w.opened.append(side))
        w.player_control = lambda: True; w.game_rules = N(cheated=lambda: False); w._complete_savestate = lambda: None
        w._rush_setup(); w._hub_plan = {"fights": [{"monster": 0, "row": 4, "scenery": "btl_pl"}] * 3, "heal": "choice", "points": 10}
        def steps(n):
            for _ in range(n): w._rush_step(eng)
        steps(100); self.assertIsNone(w.rush)                                       # (the log's fade)
        eng.fade = 0; steps(RW.WAIT - 1); self.assertIsNone(w.rush)
        steps(2); self.assertEqual((eng.started, eng.force_next), ([(4, "btl_pl")], 0))
        w._rush_fighting = False; w.rush.won(); steps(1); self.assertEqual(w.opened, ['rush'])
        steps(RW.WAIT); self.assertEqual(len(w.opened), 1)
        steps(1); self.assertEqual(w.opened, ['rush'] * 2)
        w.rush_heal(False); steps(RW.WAIT + 1); self.assertEqual(len(eng.started), 2)


    def test_in_the_hub_page(self):
        """Shown in the hub's page: the page is told where the battles are and asks; other battles from the log as it was loaded; nothing is asked by the port, which stays."""
        from dq456_pc.core import engine as ENGINE
        from dq456_pc.window import rush_window as RW
        N = types.SimpleNamespace
        eng = N(state=N(part=ENGINE.PART_TOWN, game_map='ev01'), force_next=None, started=[], cheats=N(heal=lambda: None), flags=lambda: 0)
        eng.start_rush_battle = lambda row, scenery, final, among=None: eng.started.append((row, scenery, final))
        w = type('W', (RW.RushMixin,), {})()
        noted = []; pr = N(read_again=lambda: noted.append('read'), add_rush=lambda n: noted.append(n), add_duel_lost=lambda: noted.append('lost'), add_rush_heal=lambda n: noted.append(('heal', n)), save=lambda: noted.append('saved'))
        w.args = N(hub_battles=None); w.history = N(observers=[]); w.pause = N(opened=False); w.engine = eng; w.hub_stream = object(); w.progress = pr; w.put_back = []
        w.reg = {'music_enabled': True, 'jingles_enabled': True, 'sfx_enabled': True}; w.sound = N(mix=N(active={'music': True})); w.sound.set_mix = lambda active_flags: w.sound.mix.active.update(active_flags)
        w.player_control = lambda: True; w.game_rules = N(cheated=lambda: False); w._complete_savestate = lambda: 'state'; w._apply_savestate = w.put_back.append
        w._rush_setup(); self.assertEqual(w.hub_state(), {'state': 'over'})
        def steps(n):
            for _ in range(n): w._rush_step(eng)
        w.hub_do({'do': 'plan', 'plan': {"duel": True, "fights": [{"monster": 210, "row": 185, "scenery": "btl_pl", "chosen": "btlsr1_d"}]}})
        self.assertEqual((w.hub_state()['state'], w.put_back), ('loading', []))
        steps(RW.WAIT + 1); self.assertEqual((eng.started, w.hub_state()['state']), ([(185, 'btlsr1_d', True)], 'fight'))
        w._rush_fighting = False; w.rush.lost(True); steps(1)
        self.assertEqual((w.hub_state()['state'], w.hub_state()['dead'], noted, w._hub_quit), ('over', True, ['read', 'lost', 'saved'], None))
        w._hub_to_arena = lambda e: setattr(e.state, 'game_map', RW.ARENA)
        w.hub_do({'do': 'plan', 'plan': {"heal": "choice", "points": 100, "fights": [{"monster": 0, "row": 4, "scenery": "btl_pl"}] * 7}}); self.assertEqual(w.put_back, ['state'])
        steps(2 * RW.WAIT + 2); self.assertEqual((eng.started[-1], w.hub_state()['state']), ((4, RW.ARENA_BATTLE, False), 'fight'))
        for k in range(5): w._rush_fighting = False; w.rush.won(); steps(RW.WAIT); w.hub_do({'do': 'heal', 'yes': k == 0}) if k < 4 else None; steps(RW.WAIT + 1 if k < 4 else 0)
        self.assertEqual((w.hub_state()['state'], w.hub_state()['won']), ('ask', 75)); self.assertIn(('heal', 5), noted)
        w.hub_do({'do': 'stop'}); steps(1); self.assertEqual((w.hub_state()['state'], w.hub_state()['gained'], noted[-2:]), ('over', 75, [75, 'saved']))
        w.hub_do({'do': 'plan', 'plan': {"view": True, "fights": [{"monster": 0, "row": 4, "scenery": "btl_pl"}]}}); steps(1)
        self.assertEqual((w.sound.mix.active, w.hub_hidden()), ({'music': False, 'jingles': False, 'effects': False}, True))     # (the viewer: no music; on its way: silent)
        w.hub_do({'do': 'quit'}); steps(1); self.assertEqual((w.sound.mix.active, w.hub_hidden()), ({'music': True, 'jingles': True, 'effects': True}, False))


    def test_the_viewers_battle_is_kept(self):
        """The viewer's battle kept once its monster shows (a file per monster, scenery and row); asked again, that state is loaded instead of a battle started;
        a kept state that no longer loads is removed and the battle starts as usual."""
        import tempfile
        from dq456_pc import paths as CH
        from dq456_pc.core import engine as ENGINE
        from dq456_pc.window import rush_window as RW
        from unittest import mock
        N = types.SimpleNamespace
        eng = N(state=N(part=ENGINE.PART_TOWN, game_map='ev01'), force_next=None, started=[], cheats=N(heal=lambda: None), flags=lambda: 0, msg_visible=False,
                active_menu=lambda: 1, monster_actions=lambda forms=None: [], action_sounds=lambda acts: [], view_busy=lambda wanted=None: False, view_monster=lambda wanted=None: (0, 0), in_step=[])
        eng.start_rush_battle = lambda row, scenery, final, among=None: eng.started.append((row, scenery))
        w = type('W', (RW.RushMixin,), {})()
        w.args = N(hub_battles=None); w.history = N(observers=[]); w.pause = N(opened=False); w.engine = eng; w.hub_stream = object(); w.put_back = []; w.game_language = 'en-us'
        w.reg = {'music_enabled': True, 'jingles_enabled': True, 'sfx_enabled': True}; w.sound = N(mix=N(active={}), set_mix=lambda active_flags: None, preload=lambda ids: None)
        w.player_control = lambda: True; w.game_rules = N(cheated=lambda: False); w._complete_savestate = lambda: {'state': eng.state.part}; w._apply_savestate = w.put_back.append
        plan = {"view": True, "duel": True, "fights": [{"monster": 0, "row": 4, "scenery": "btl_pl", "chosen": "btl_pl_d"}]}
        with tempfile.TemporaryDirectory() as t, mock.patch.object(CH, 'FOLDERS', N(cache_for=lambda language: os.path.join(t, language))):
            def steps(n):
                for _ in range(n): w._rush_step(eng)
            w._rush_setup(); w.hub_do({'do': 'plan', 'plan': plan}); steps(RW.WAIT + 1)
            self.assertEqual(eng.started, [(4, 'btl_pl_d')])
            eng.state.part = ENGINE.PART_BATTLE; steps(1)
            kept = os.path.join(t, 'en-us', 'viewer', '0-btl_pl_d-4.state')
            self.assertEqual((w.hub_state()['state'], os.path.isfile(kept)), ('view', True))
            w.hub_do({'do': 'quit'}); eng.state.part = ENGINE.PART_TOWN; w.put_back.clear()
            w.hub_do({'do': 'plan', 'plan': plan}); steps(RW.WAIT + 1)
            self.assertEqual((eng.started, w.put_back, w._rush_state), ([(4, 'btl_pl_d')], [{'state': ENGINE.PART_TOWN}, {'state': ENGINE.PART_BATTLE}], {'state': ENGINE.PART_TOWN}))     # (the log as loaded, then the kept battle)
            eng.state.part = ENGINE.PART_BATTLE; self.assertEqual(w.hub_state()['state'], 'view')
            w.hub_do({'do': 'quit'}); eng.state.part = ENGINE.PART_TOWN
            with open(kept, 'wb') as f: f.write(b'?')
            w.hub_do({'do': 'plan', 'plan': plan}); steps(RW.WAIT + 1)
            self.assertEqual((eng.started, os.path.isfile(kept)), ([(4, 'btl_pl_d')] * 2, False))

@unittest.skipUnless(APK and SAVES, 'real engine: DQ_APK=<folder of the patched APKs> DQ_SAVES=<folder of the saves>')
class RealEngine(unittest.TestCase):
    def test_a_monster_alone(self):
        import test_cheats as TC
        from dq456_pc.core import engine as ENGINE
        TC.RealEngine.setUpClass(); t = TC.RealEngine('test_heal'); t.setUp(); eng, c = t.eng, t.c
        eng.force_next = 35; eng.start_rush_battle(4, 'btl_pl')                         # (Master Kung alone, on a row of slimes: the hub's battles)
        n = 0
        while eng.state.part != ENGINE.PART_BATTLE and n < 600: eng.step(0, 0); n += 1
        enc = c.call(c.export('_ZN7Encount12getSingletonEv'), label='Encount')
        self.assertEqual(struct.unpack('<2I', c.mem(enc + 0x34, 8)), (35, 0)); self.assertEqual(struct.unpack('<I', c.mem(enc + 0x44, 4))[0], 1)

    def test_a_monster_in_a_group_and_a_boss_alone(self):
        import test_cheats as TC
        from dq456_pc.core import engine as ENGINE
        TC.RealEngine.setUpClass(); t = TC.RealEngine('test_heal'); t.setUp(); eng, c = t.eng, t.c
        enc = c.call(c.export('_ZN7Encount12getSingletonEv'), label='Encount')
        groups = lambda: [(m, k) for m, k in zip(struct.unpack('<4i', c.mem(enc + 0x34, 16)), struct.unpack('<4i', c.mem(enc + 0x44, 16))) if k]
        eng.start_rush_battle(4, 'btl_pl', among=9)                                     # (a rush's "Normal": a draw of the slimes' row with a Dracky in it)
        n = 0
        while eng.state.part != ENGINE.PART_BATTLE and n < 600: eng.step(0, 0); n += 1
        self.assertIn(9, [m for m, _k in groups()])
        t.setUp(); eng, c = t.eng, t.c
        eng.force_next = 179; eng.start_rush_battle(157, 'btlta2'); n = 0                # ("1 enemy": Psaro's Pawn alone, in his own fight)
        while eng.state.part != ENGINE.PART_BATTLE and n < 600: eng.step(0, 0); n += 1
        enc = c.call(c.export('_ZN7Encount12getSingletonEv'), label='Encount')
        self.assertEqual(groups(), [(179, 1)])

    def test_a_battle_starts_with_the_first_form(self):
        """(2026-12-10) The viewer's battle of a later form starts with the first one, as the game's (its changes then played out of sight)."""
        from dq456_pc.core import engine as E
        self.assertEqual([E.first_form(n) for n in (304, 307, 309, 210, 174, 3)], [304, 304, 304, 174, 174, 3])

    def test_the_viewer_plays_an_action_and_a_change_of_form(self):
        import test_cheats as TC
        from dq456_pc.core import engine as ENGINE
        TC.RealEngine.setUpClass(); t = TC.RealEngine('test_heal'); t.setUp(); eng, c = t.eng, t.c
        number = lambda: eng.view_monster()[1]
        t.monster[0] = 304; self.addCleanup(t.monster.__setitem__, 0, 3)              # (that class's battles: its monster alone)
        eng.start_rush_battle(241, 'btl_pl_d'); n = 0                                     # (Aamon alone, at the time the party chooses)
        while not (eng.state.part == ENGINE.PART_BATTLE and not eng.msg_visible and eng.active_menu() is not None) and n < 900:
            eng.step(ENGINE.A if eng.msg_visible and n % 8 == 0 else 0, 0); n += 1
        self.assertEqual(number(), 304)
        acts = eng.monster_actions(); self.assertTrue(acts)
        eng.in_step = [lambda: eng.play_monster_action(*acts[0][1:])]; eng.step(0, 0)
        ev = c.scratch('viewer event', 0x40); c.mem_w(ev, bytes(0x40)); done = []
        for _ in range(1500):
            if done: break
            eng.in_step = [*eng.in_step, lambda: done.append(1) if eng.transform_step(ev, 305) else None]; eng.step(0, 0)
        self.assertTrue(done); self.assertEqual(number(), 305)          # (the game's own change, the next form drawn)

    def test_an_endless_call_is_stopped(self):
        import test_cheats as TC
        TC.RealEngine.setUpClass(); t = TC.RealEngine('test_heal'); t.setUp(); c = t.c
        a = c.malloc(16); c.uc.mem_write(a, b'\x00\x00\x00\x14')                     # (b .)
        self.assertIsNone(c.call(a, label='endless', timeout_s=1)); self.assertTrue(c.call(c.export('_ZN7Encount12getSingletonEv'), label='Encount'))

    def test_a_boss_in_its_scenery(self):
        import test_cheats as TC
        from dq456_pc.core import engine as ENGINE
        TC.RealEngine.setUpClass(); t = TC.RealEngine('test_heal'); t.setUp(); eng, c = t.eng, t.c
        before = eng.start_rush_battle(157, 'btlta2'); eng.step(0, 0)
        enc = c.call(c.export('_ZN7Encount12getSingletonEv'), label='Encount')
        self.assertEqual(struct.unpack('<i', c.mem(enc + 8, 4))[0], 157); self.assertEqual(struct.unpack('<I', c.mem(enc + 0x34, 4))[0], 179)   # (Psaro's Pawn)
        n = 0
        while eng.state.part != ENGINE.PART_BATTLE and n < 600: eng.step(0, 0); n += 1
        for _ in range(60): eng.step(0, 0)
        self.assertEqual(eng.state.part, ENGINE.PART_BATTLE); self.assertTrue(eng.state.game_map.startswith('btlta2'))
        self.assertIsInstance(before[0], str)


if __name__ == '__main__':
    unittest.main()
