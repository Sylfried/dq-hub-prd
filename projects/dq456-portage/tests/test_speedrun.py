"""The speedrun and the normal game (core/speedrun.py, persistence/game_rules.py, persistence/settings.py NORMAL; the Dragon Warrior port's way): no engine.

    python3 tests/test_speedrun.py

  - a new adventure timed when its Speedrun challenge is taken (the new game's panel) or in the speedrun mode, its game mode kept; its time, its key moments, its end,
    written in its rules' file; the challenge given up: no timer any more;
  - the rules broken (text or battle speed, difficulty, cheat, challenge, randomizer, accelerator, savestate) and the run interrupted (another session);
  - the title screen's time counted when the same adventure is taken again; the time counted in memory written when the adventure is left;
  - the normal game: the settings of NORMAL in force, the enhanced game's written back; no rule applied (cheats, challenges, seed, difficulty);
  - Progress.on_final (Psaro defeated) and the running time (play_time.json).
"""
import json, os, sys, tempfile, types, unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from dq456_pc.core import progress as PR
from dq456_pc.core import speedrun as SP
from dq456_pc.persistence import achievements as A
from dq456_pc.persistence import game_rules as GR
from dq456_pc.persistence import settings as RG


class FakeEngine:
    """What GameRules.update asks of the engine: a new game's ID, in a game or not, the game's ID."""
    def __init__(self): self.new_game_uid = None; self.uid = None
    def in_game(self): return self.uid is not None
    def game_uid(self): return self.uid


def settings(**values):
    s = RG.Settings(None)
    for k, v in values.items(): s[k] = v
    return s


class Run(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.mkdtemp(prefix='speedrun_'); self.reg = settings(); self.timed = True
        self.gr = GR.GameRules(self.folder, self.reg); self.eng = FakeEngine(); self.sr = SP.Speedrun(self.gr); self.ended = []; self.sr.on_end = self.ended.append

    def enter(self, uid, new=False):
        if new: self.gr.prepare(GR.snapshot(self.reg, None, timed=self.timed)); self.eng.new_game_uid = uid; self.gr.update(self.eng, self.reg)
        self.eng.uid = uid; self.gr.update(self.eng, self.reg); self.sr.play(uid, new)

    def leave(self):
        self.eng.uid = None; self.gr.update(self.eng, self.reg)

    def test_timed_moments_and_over(self):
        self.enter(0x1234, new=True)
        run = self.sr.run(); self.assertTrue(self.sr.running()); self.assertEqual((run['time'], run['broken'], self.gr.rules['mode']), (0.0, [], 'enhanced'))
        self.sr.tick(0.5); self.sr.tick(5.0); self.assertAlmostEqual(run['time'], 1.5)          # (a long stall: one second)
        told = []; self.sr.on_moment = lambda *a: told.append(a); facts = PR.Progress._no_facts(); reach = lambda f: self.sr.reach(f, 'dq4', str.upper)
        self.sr.keep('Solo'); reach(None); reach(facts); self.assertEqual(told, [])
        facts['joined'].add(3); reach(facts); self.sr.tick(1.0); facts['chapter'] = 2; reach(facts); reach(facts); self.sr.follow(self.reg, False, {}, False, False)
        self.assertEqual(told, [('PROLOGUE', 1.5, 1.5), ('CHAPTER_1', 2.5, 1.0)]); self.assertEqual(run['hero'], 'Solo'); self.assertEqual(run['broken'], [])
        self.assertEqual(GR.load(self.folder, 0x1234)['speedrun']['moments'], {'prologue': {'time': 1.5, 'name': 'PROLOGUE'}, 'chapter_1': {'time': 2.5, 'name': 'CHAPTER_1'}})
        self.sr.tick(1.0); self.sr.end(); self.assertEqual(run['end'], 3.5); self.assertEqual(self.ended, [run]); self.assertFalse(self.sr.running())
        self.sr.tick(1.0); self.assertEqual(run['time'], 3.5)
        self.assertEqual(GR.load(self.folder, 0x1234)['speedrun']['end'], 3.5)

    def test_moments_of_each_game(self):
        for game, moments in SP.MOMENTS.items():
            kinds = {n: k for n, _p, k in A.of(game).LIST}; self.assertEqual(len(set(moments)), len(moments))
            self.assertTrue(all(n in kinds and kinds[n][0] != 'end' for n in moments), game); self.assertEqual(kinds[moments[-1]], ('beaten_any', A.of(game).FINAL))

    def test_run_begun_before_the_moments(self):
        self.enter(0x1234, new=True); run = self.sr.run(); del run['moments']
        self.sr.reach(dict(PR.Progress._no_facts(), chapter=3), 'dq4', str); self.assertNotIn('moments', run)

    def test_not_timed(self):
        self.timed = False; self.enter(0x99, new=True); self.assertIsNone(self.sr.run()); self.sr.tick(1.0); self.sr.end(); self.assertIsNone(self.sr.state())

    def test_given_up(self):
        self.enter(0x1234, new=True); self.assertEqual(self.sr.state(), 'on'); self.sr.tick(1.0)
        self.sr.abandon(); self.assertEqual(self.sr.state(), 'abandoned'); self.assertIsNone(self.sr.run()); self.assertFalse(self.sr.running())
        self.sr.tick(1.0); self.sr.end(); self.assertEqual(self.ended, [])
        run = GR.load(self.folder, 0x1234)['speedrun']; self.assertEqual((run['abandoned'], run['time'], run['end']), (True, 1.0, None))

    def test_rules_broken(self):
        self.enter(0x1234, new=True); run = self.sr.run()
        self.sr.follow(self.reg, False, {}, False, False); self.assertEqual(run['broken'], [])
        self.reg['battle_speed'] = 1.0; self.sr.follow(self.reg, False, {}, False, False); self.assertEqual(run['broken'], [])          # (Normal: the game's own)
        self.reg['battle_speed'] = 2.0; self.reg['text_speed'] = 8.0; self.reg['exp_rate'] = 1.5
        self.sr.follow(self.reg, True, {'no_items': 'on'}, True, True); self.sr.broke('savestate'); self.sr.broke('savestate')
        self.assertEqual(run['broken'], ['text_speed', 'battle_speed', 'difficulty', 'cheats', 'challenges', 'randomizer', 'accelerator', 'savestate'])
        self.assertEqual(set(run['broken']) <= set(SP.BROKEN), True)

    def test_title_time_and_interrupted(self):
        self.enter(0x1234, new=True); self.sr.tick(1.0)
        self.leave(); self.assertEqual(GR.load(self.folder, 0x1234)['speedrun']['time'], 1.0)          # (left: its time written)
        self.sr.tick(0.5); self.sr.tick(0.25)                                                             # (the title screen)
        self.enter(0x1234); run = self.sr.run(); self.assertEqual(run['time'], 1.75); self.assertEqual(run['broken'], [])
        self.sr.stop(); self.assertFalse(GR.load(self.folder, 0x1234)['speedrun']['live'])
        gr = GR.GameRules(self.folder, self.reg); sr = SP.Speedrun(gr); self.eng.uid = 0x1234; gr.update(self.eng, self.reg); sr.play(0x1234, False)          # (another session)
        self.assertEqual(sr.run()['broken'], ['interrupted']); self.assertTrue(sr.running())
        self.leave(); self.enter(0x5678, new=True); self.leave(); self.enter(0x1234)                      # (another adventure played in between)
        self.assertEqual(self.sr.run()['broken'], ['interrupted'])

    def test_clock(self):
        self.assertEqual(SP.clock(3723.45), '1:02:03.4'); self.assertEqual(SP.clock(123.4), '2:03.4'); self.assertEqual(SP.clock(-1), '0:00.0'); self.assertEqual(SP.clock(61, False), '1:01')


class NormalGame(unittest.TestCase):
    def test_settings(self):
        path = os.path.join(tempfile.mkdtemp(prefix='normal_'), 'settings.json')
        with open(path, 'w', encoding='utf-8') as f: json.dump({'play_mode': 'normal', 'brightness': 1.3, 'battle_speed': 3.0, 'exp_rate': 1.5, 'msaa': 8}, f)
        s = RG.Settings(path); self.assertTrue(s.normal())
        self.assertEqual((s['brightness'], s['battle_speed'], s['exp_rate'], s['msaa']), (1.0, 0.0, 1.0, 8))
        s['msaa'] = 2; s['brightness'] = 1.1; s.store()
        with open(path, encoding='utf-8') as f: d = json.load(f)
        self.assertEqual((d['brightness'], d['battle_speed'], d['exp_rate'], d['msaa']), (1.3, 3.0, 1.5, 2))          # (the enhanced game's as they were)
        with open(path, 'w', encoding='utf-8') as f: json.dump(dict(d, play_mode='enhanced'), f)
        s = RG.Settings(path); self.assertFalse(s.normal()); self.assertEqual(s['brightness'], 1.3)
        self.assertFalse(RG.Settings(None, data={'play_mode': 'normal'}).normal())          # (a game's rules read as settings: never)

    def test_speedrun_option(self):                                                  # (an option of either mode; the speedrun mode before)
        path = os.path.join(tempfile.mkdtemp(prefix='normal_'), 'settings.json')
        with open(path, 'w', encoding='utf-8') as f: json.dump({'play_mode': 'speedrun'}, f)
        s = RG.Settings(path); self.assertEqual((s['play_mode'], s['play_speedrun'], s.normal()), ('normal', True, True))
        r = GR.snapshot(settings(play_speedrun=True), None)
        self.assertEqual(r['mode'], 'enhanced'); self.assertIsNotNone(r['speedrun'])          # (the enhanced game timed)
        self.assertIsNone(GR.snapshot(settings(), None)['speedrun'])

    def test_no_rule_applied(self):
        folder = tempfile.mkdtemp(prefix='normal_')
        GR.save(folder, 0x42, dict(GR.snapshot(settings(difficulty=5, exp_rate=1.5), 'S-ABC', True, ('no_items',), True), id=0x42))
        reg = settings(play_mode='normal', play_speedrun=True); gr = GR.GameRules(folder, reg); gr.normal = True; eng = FakeEngine()
        gr.prepare(GR.snapshot(settings(exp_rate=0.5), 'S-XYZ', True, ('permadeath',), True))          # (the panel's, ignored)
        eng.new_game_uid = 0x43; gr.update(eng, reg); r = GR.load(folder, 0x43)
        self.assertEqual((r['mode'], r['cheats_on'], r['challenges'], r['randomizer'], r['locked']), ('normal', False, {}, {'seed': None}, False)); self.assertIsNotNone(r['speedrun'])
        eng.uid = 0x42; gr.update(eng, reg)
        self.assertEqual(reg['exp_rate'], 1.0); self.assertFalse(gr.cheats_on()); self.assertEqual(gr.challenges(), {}); self.assertIsNone(gr.seed()); self.assertIsNone(gr.seed_of(0x42))
        self.assertFalse(gr.locked())
        for _ in range(GR.SYNC_EVERY * 2): gr.update(eng, reg)
        gr.died(); eng.uid = None; gr.update(eng, reg)
        r = GR.load(folder, 0x42); self.assertEqual((r['difficulty']['exp_rate'], r['deaths'], r['cheats_on'], r['randomizer']['seed']), (1.5, 1, True, 'S-ABC'))          # (its rules never changed)


class ProgressParts(unittest.TestCase):
    def test_final_and_play_time(self):
        folder = tempfile.mkdtemp(prefix='speedrun_')
        p = PR.Progress(folder); finals = []; p.on_final = lambda: finals.append(1)
        engine = types.SimpleNamespace(cheats=types.SimpleNamespace(members=lambda: []))
        p.battle({'outcome': 'victory', 'monsters': [(5, True)]}, engine); self.assertEqual(finals, [])
        p.battle({'outcome': 'victory', 'monsters': [(A.FINAL[-1], True)]}, engine); self.assertEqual(finals, [1])
        t = PR.PlayTime(folder); t.add(0.5); t.add(10.0); self.assertEqual(t.seconds, 1.5); self.assertFalse(t.save()); self.assertTrue(t.save(force=True))
        self.assertEqual(PR.PlayTime(folder).seconds, 1.5)
        self.assertIsNone(PR.Progress.chapter(types.SimpleNamespace(cheats=None)))


if __name__ == '__main__':
    unittest.main()
