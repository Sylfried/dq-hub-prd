"""What a map of Dragon Quest IV holds at a moment of the game, for the hub's Maps tab (core/map_state.py): the original runs under Unicorn for the second part.

    DQ_APK=<folder of the APKs> DQ_SAVES=<folder of the saves> python3 tests/test_map_state.py

Without these two variables, only the first part runs (the state read from a stand-in of the engine). The saves are only read (copied)."""
import glob, os, struct, sys, tempfile, unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from dq456_pc.core import map_state as MS

APK, SAVES = os.environ.get('DQ_APK'), os.environ.get('DQ_SAVES')


class State: pass


class Read(unittest.TestCase):
    def test_state(self):
        w = MS.Worker.__new__(MS.Worker); s = State(); w.engine = State(); w.engine.state = s
        person = lambda **k: dict({'id': 3, 'pos': (1.0, 0.0, 2.0), 'col': (1, 1, 1, 1), 'dir': 1, 'visible': True, 'scale': 1.0}, **k)
        s.sprites = {0: person(dir=2), 8: person(), 9: person(visible=False), 10: person(col=(1, 1, 1, 0.0)), 11: person(sleeping=True, sleeping_rot=(90.0, 1), shadow=False)}
        s.object_cmds = [('onoff', 1, 1), ('map', 'caf1'), ('onoff', 4, 1), ('onoff', 4, 0), ('anim', 4, 2), ('pos', 5, (1, 2, 3)), ('event', 2), ('event', 0x1001)]
        s.part, s.game_map, s.music, s.tint, s.top_background, s.bottom_background, s.sleeping_height = 12, 'caf1', 5, (1, 1, 1), None, None, 0.3
        link = struct.pack('<2I', 7, 9).ljust(0x18, b'\0') + struct.pack('<I', 1) + b'caf1'.ljust(10, b'\0') + b'haout'.ljust(10, b'\0')
        memory = {'_ZN3cmn14g_extraMapLinkE': struct.pack('<2I', 1, 0) + link, '_ZN6status7g_StoryE': struct.pack('<2I', 0, 3)}
        w.memory = lambda name, size, at=0: memory[name][at:at + size]
        got = w.state()
        self.assertEqual(got['people'], [[3, 1.0, 0.0, 2.0, 0.25, 1.0, 1.0, None, True], [3, 1.0, 0.0, 2.0, 0.25, 1.0, 1.0, [90.0, 1, 0.3], False]])
        self.assertEqual((got['objects'], got['event'], got['me'], got['chapter']), ({4: {'on': True, 'anim': 2}, 5: {'pos': [1.0, 2.0, 3.0]}}, 2, [1.0, 0.0, 2.0, 0.0], 3))
        self.assertEqual(got['links'], [[7, 1, 9, 'caf1', 'haout']])


@unittest.skipUnless(APK and SAVES and os.environ.get('DQ_GAME', 'dq4') == 'dq4', 'DQ_APK, DQ_SAVES')
class Engine(unittest.TestCase):
    def test_answers(self):
        logs = sorted(glob.glob(os.path.join(SAVES, 'data[123].dat')))
        if not logs: self.skipTest('no adventure log')
        with tempfile.TemporaryDirectory() as t:
            w = MS.Worker(APK, t)
            a = w.answer({'log': logs[-1], 'map': 'hcout', 'step': 300, 'time': 3}); b = w.answer({'log': logs[-1], 'map': 'hcout', 'step': 24, 'time': 4})
            self.assertEqual((a['map'], a['chapter'], b['chapter']), ('hcout', 5, 2)); self.assertNotEqual(a['tint'], b['tint']); self.assertGreater(len(a['people']), len(b['people']))
            world = w.answer({'log': logs[-1], 'map': 'world0', 'at': 0x7027, 'step': 300, 'time': 2})
            self.assertEqual(world['part'], MS.WORLD); self.assertIn(39, world['places'])


if __name__ == '__main__': unittest.main()
