"""Game language changed in the game: one engine on the original files for every language. The "Language" setting changes the language played while the game runs
(Game.switch_language: the files of the language read in the background, given to the engine when no message, menu or battle is on screen); an engine whose code does not let its
language change (Engine.language_places) starts again in the same process, on the title screen. A savestate loads whatever language it was saved in.

Without APK (fakes): the fingerprint check (`savestates.check`, `accepted`: the engine's own library and the patched ones it knows), `load_state` reading the patched languages'
files before refusing a state, the language asked for by the setting (`language_target`, `language_pending`, forced `--apk`), the live change (`switch_language`, `_language_moment`),
the reload only on the title screen with the Esc menu closed (`_reload_step`), what `reload_game` keeps, the arguments of the new game (`main.args_for_restart`, `choose_game_files`).
The engine itself: tests/test_live_language.py.

    python3 tests/test_language_reload.py"""
import os, shutil, sys, tempfile, types, unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT); sys.path.insert(0, HERE)


import pyglet
pyglet.options['shadow_window'] = False
import _paths
from dq456_pc import language as LG, main as M
from dq456_pc.persistence import savestates as SS
from dq456_pc.window import game as GM, snapshots as SN


def fake_engine(img=b'library image'):
    writes = []
    uc = types.SimpleNamespace(mem_write=lambda *a: writes.append(a))
    return types.SimpleNamespace(core=types.SimpleNamespace(elf=types.SimpleNamespace(img=img, size=len(img)), uc=uc, LIB_BASE=0)), writes


class Fingerprint(unittest.TestCase):
    def test_check(self):
        m, _ = fake_engine(); sha = SS.lib_fingerprint(m.core)
        SS.check(m, {}); SS.check(m, {'lib_sha': None}); SS.check(m, {'lib_sha': sha})              # (states: no fingerprint, accepted)
        with self.assertRaises(SS.OtherEngine) as c: SS.check(m, {'lib_sha': '0123456789abcdef'})
        self.assertEqual(c.exception.lib_sha, '0123456789abcdef'); self.assertTrue(issubclass(SS.OtherEngine, ValueError))          # (the callers that caught ValueError still catch it)
        m.lib_prints = lambda: {sha, 'bbbb'}; SS.check(m, {'lib_sha': 'bbbb'})                       # (a patched library of a language read in this session: Engine.lib_prints)
        self.assertEqual(SS.accepted(m), {sha, 'bbbb'})

    def test_apply_refuses_before_writing(self):
        m, writes = fake_engine()
        with self.assertRaises(SS.OtherEngine): SS.apply(m, {'version': SS.VERSION, 'lib_sha': 'ffff'})
        self.assertEqual(writes, [])

    def test_apk_fingerprint_without_files(self):
        self.assertIsNone(SS.apk_fingerprint(tempfile.mkdtemp(prefix='lr_vide_')))


class FakeSnapshots:
    game_language = 'en-us'; engine = object()
    def __init__(self, forced=False): self.applied = []; self.undo_state = 'avant'; self.args = types.SimpleNamespace(apk_forced=forced); self.read = 0
    def state_path(self, n): return 'etat_%d' % n
    def _complete_savestate(self): return 'courant'
    def _apply_savestate(self, d): self.applied.append(d)
    def _known_engines(self): self.read += 1


class LoadState(unittest.TestCase):
    def load(self, j, refusals):
        d = {'lib_sha': 'aaaa'}; checks = []
        def check(m, d):
            checks.append(1)
            if len(checks) <= refusals: raise SS.OtherEngine('aaaa')
        with mock.patch.object(SN.SS, 'read', return_value=d), mock.patch.object(SN.SS, 'check', side_effect=check):
            SN.SnapshotsMixin.load_state(j, 2)
        return d

    def test_same_engine_loads(self):
        j = FakeSnapshots(); d = self.load(j, 0)
        self.assertEqual((j.applied, j.undo_state, j.read), ([d], 'courant', 0))

    def test_state_of_a_patched_language_loads_once_its_files_are_read(self):         # (a state of the earlier versions, which ran on the patched files)
        j = FakeSnapshots(); d = self.load(j, 1)
        self.assertEqual((j.applied, j.read), ([d], 1))

    def test_state_of_another_update(self):
        j = FakeSnapshots()
        with self.assertRaises(SS.OtherEngine): self.load(j, 2)
        self.assertEqual((j.applied, j.undo_state, j.read), ([], 'avant', 1))                              # (nothing touched)
        j = FakeSnapshots(forced=True)
        with self.assertRaises(SS.OtherEngine): self.load(j, 1)
        self.assertEqual((j.applied, j.read), ([], 0))                                                     # (--apk forced: no other files read)


class FakeEngine:
    def __init__(self, live=True): self.live = live; self.state = types.SimpleNamespace(part=GM.ENGINE.PART_TOWN, effect=None, load_wait=None); self.msg_visible = False; self.menu = None; self.back_to_title_state = None
    def language_places(self): return {'lang': 1} if self.live else None
    def active_menu(self): return self.menu


class FakeGame:
    _language_job = None; _language_failed = None; _language_again = False
    def __init__(self, game_language='fr-fr', forced=False, live=False):
        self.game_language = game_language; self.args = types.SimpleNamespace(apk_forced=forced, reload_state=None); self.reg = {'language': game_language}
        self.pause = types.SimpleNamespace(opened=False); self.reload_request = None; self.title = True; self.calls = []; self.toasts = []
        self.is_fullscreen = False; self.width, self.height = 1600, 900; self.window_size = (2560, 1440); self.engine = FakeEngine(live)
    def language_target(self): return GM.Game.language_target(self)
    def game_version_of(self, lg): return GM.Game.game_version_of(self, lg)
    def needs_reload(self, lg): return GM.Game.needs_reload(self, lg)
    def live_languages(self): return GM.Game.live_languages(self)
    def language_pending(self): return GM.Game.language_pending(self)
    def _language_moment(self): return GM.Game._language_moment(self)
    def switch_language(self): return GM.Game.switch_language(self)
    def _apply_language(self, code, files): self.calls.append(('apply', code, files)); self.game_language = code
    def on_title(self): return self.title
    def reload_game(self, *a): self.calls.append(('reload',) + a)
    def quit_game(self): self.calls.append('quit')
    def get_location(self): return (40, 60)
    def load_state(self, n): self.calls.append(('load', n))
    def toast(self, t): self.toasts.append(t)
    def _note_state_failure(self, *a): self.calls.append(('failure', a[0]))


class Reload(unittest.TestCase):
    def setUp(self): LG.select_language('fr-fr'); self.addCleanup(LG.select_language, 'fr-fr')

    def folders(self, only=None, files=None):
        """Fake folders: choose_apk falls back on the other language when only `only` has its files; language_files gives `files` (an exception: raised)."""
        def read(lg, log=print):
            if isinstance(files, Exception): raise files
            return (files or {}).get(lg)
        return types.SimpleNamespace(choose_apk=lambda lg: ('apk_' + (only or lg), only or lg), language_files=read)

    def test_language_target_and_pending(self):
        j = FakeGame('fr-fr')                                                                              # (an engine that cannot change its language while it runs)
        with mock.patch.object(GM.CH, 'FOLDERS', self.folders()):
            self.assertEqual(GM.Game.language_target(j), 'fr-fr'); self.assertFalse(GM.Game.language_pending(j))
            LG.select_language('ja-jp'); self.assertEqual(GM.Game.language_target(j), 'ja-jp'); self.assertTrue(GM.Game.language_pending(j))
            LG.select_language('en-us'); self.assertFalse(GM.Game.language_pending(j))            # (French and English: the same engine language, the files change while it runs)
            LG.select_language('ja-jp'); j.engine.live = True; self.assertFalse(GM.Game.language_pending(j))          # (an engine that changes its language: never a restart)
        j.engine.live = False
        with mock.patch.object(GM.CH, 'FOLDERS', self.folders(only='fr-fr')): self.assertFalse(GM.Game.language_pending(j))          # (no Japanese files: the game stays French)
        with mock.patch.object(GM.CH, 'FOLDERS', self.folders(only='fr-fr')):
            LG.select_language('de-de'); self.assertEqual(GM.Game.game_version_of(j, 'de-de'), 'fr-fr'); self.assertFalse(GM.Game.language_pending(j))          # (German texts, French game)
        j = FakeGame('fr-fr', forced=True)
        with mock.patch.object(GM.CH, 'FOLDERS', self.folders()): LG.select_language('ja-jp'); self.assertFalse(GM.Game.language_pending(j))    # (--apk forced: tests, special installations)

    def test_reload_only_on_the_title_with_the_menu_closed(self):
        with mock.patch.object(GM.CH, 'FOLDERS', self.folders()):
            j = FakeGame('fr-fr'); self.assertFalse(GM.Game._reload_step(j)); self.assertEqual(j.calls, [])               # same language: nothing
            LG.select_language('ja-jp')
            j = FakeGame('fr-fr'); j.title = False; self.assertFalse(GM.Game._reload_step(j)); self.assertEqual(j.calls, [])  # away from the title screen: waits
            j = FakeGame('fr-fr'); j.pause.opened = True; self.assertFalse(GM.Game._reload_step(j)); self.assertEqual(j.calls, [])     # menu open: waits for it to close
            j = FakeGame('fr-fr'); self.assertTrue(GM.Game._reload_step(j)); self.assertEqual(j.calls, [('reload',)])
            j = FakeGame('fr-fr'); j.reload_request = {}; self.assertTrue(GM.Game._reload_step(j)); self.assertEqual(j.calls, [])        # already closing

    def switch(self, j, loops=1):
        for _ in range(loops):
            r = GM.Game._reload_step(j); job = j._language_job
            if job is not None: job['thread'].join(5)
        return r

    def test_live_change(self):
        """the setting asks for another language: its files are read in the background, then given to the engine at the first moment with nothing on screen (no restart)."""
        files = {'fr-fr': 'fichiers fr', 'ko-kr': None}
        with mock.patch.object(GM.CH, 'FOLDERS', self.folders(files=files)):
            j = FakeGame('fr-fr', live=True); LG.select_language('ko-kr'); j.title = False
            self.assertFalse(self.switch(j)); self.assertEqual(j._language_job['code'], 'ko-kr'); self.assertEqual(j.calls, [])          # (read in the background)
            j.engine.msg_visible = True; self.switch(j, 3); self.assertEqual(j.calls, [])                                                  # (a message on screen: waits)
            j.engine.msg_visible = False; j.engine.menu = 3; self.switch(j); self.assertEqual(j.calls, [])                                # (a menu)
            j.engine.menu = None; j.engine.state.part = GM.ENGINE.PART_BATTLE; self.switch(j); self.assertEqual(j.calls, [])            # (a battle)
            j.engine.state.part = GM.ENGINE.PART_FIELD; self.switch(j); self.assertEqual(j.calls, [('apply', 'ko-kr', None)])
            self.assertIsNone(j._language_job); self.assertEqual(j.game_language, 'ko-kr')
            j.calls.clear(); self.switch(j, 2); self.assertEqual(j.calls, [])                                                            # (done)
            LG.select_language('fr-fr'); self.switch(j, 2); self.assertEqual(j.calls, [('apply', 'fr-fr', 'fichiers fr')])

    def test_setting_changed_while_reading(self):
        with mock.patch.object(GM.CH, 'FOLDERS', self.folders(files={})):
            j = FakeGame('fr-fr', live=True); LG.select_language('ko-kr'); self.switch(j); LG.select_language('ja-jp')
            self.switch(j); self.assertEqual(j.calls, []); self.assertIsNone(j._language_job)                                           # (the Korean files dropped)
            self.switch(j, 2); self.assertEqual(j.calls, [('apply', 'ja-jp', None)])

    def test_files_not_usable(self):
        with mock.patch.object(GM.CH, 'FOLDERS', self.folders(files=RuntimeError('no DS ROM'))):
            j = FakeGame('fr-fr', live=True); LG.select_language('it-it')
            with mock.patch.object(GM.Game, 'game_version_of', lambda self, lg: lg):
                self.switch(j, 3); self.assertEqual((j.calls, j._language_failed, j.game_language), ([], 'it-it', 'fr-fr'))           # (not asked again until the setting changes)
                self.switch(j, 2); self.assertEqual(j.calls, [])

    def test_reload_game_keeps_size_position_and_state(self):
        j = FakeGame('fr-fr'); GM.Game.reload_game(j)
        self.assertEqual(j.reload_request, {'state': None, 'size': (1600, 900), 'location': (40, 60)}); self.assertEqual(j.calls, ['quit']); self.assertEqual(j.reg['language'], 'fr-fr')
        j = FakeGame('en-us'); j.is_fullscreen = True; GM.Game.reload_game(j, 'fr-fr', 3)
        self.assertEqual(j.reload_request, {'state': 3, 'size': (2560, 1440), 'location': None}); self.assertEqual(j.reg['language'], 'fr-fr'); self.assertEqual(LG.current_language(), 'fr-fr')
        j = FakeGame('fr-fr'); j.get_location = lambda: None; GM.Game.reload_game(j, 'en-us')                          # (no position known: the system places the window)
        self.assertIsNone(j.reload_request['location']); self.assertEqual(LG.current_language(), 'en-us')

    def test_state_loaded_at_the_first_loop(self):
        j = FakeGame('fr-fr'); j.args.reload_state = 4; GM.Game._load_after_reload(j)
        self.assertEqual(j.calls, [('load', 4)]); self.assertEqual(j.toasts, ['Sauvegarde instantanée 4 chargée']); self.assertIsNone(j.args.reload_state)
        j = FakeGame('fr-fr'); j.args.reload_state = 2; j.load_state = lambda n: (_ for _ in ()).throw(OSError('disque'))
        GM.Game._load_after_reload(j); self.assertEqual(j.calls, [('failure', 'Chargement de la sauvegarde instantanée 2')]); self.assertIsNone(j.args.reload_state)

    def args(self, **kw):
        a = types.SimpleNamespace(apk_forced=False, cache_forced=False, apk='apk_fr', cache='cache_fr', game_language='fr-fr', hd=0, msaa=0, full_screen=0, music_volume=0, sfx_volume=0,
                                  width_px=1280, height_px=720, no_logos=False, logos=True, slot=2, reload_state=None, reload_location=None)
        for k, v in kw.items(): setattr(a, k, v)
        return a

    def test_args_for_restart(self):
        t = tempfile.mkdtemp(prefix='lr_dossiers_'); self.addCleanup(shutil.rmtree, t, True)
        d = types.SimpleNamespace(choose_apk=lambda lg: (os.path.join(t, 'apk', lg), lg), apk_for=lambda lg: os.path.join(t, 'apk', lg), cache=os.path.join(t, 'cache'),
                                  cache_for=lambda lg: os.path.join(t, 'cache_en' if lg == 'en-us' else 'cache'))
        reg = {'sprite_mode': 1, 'msaa': 4, 'window_mode': 0, 'music_volume': 70, 'sfx_volume': 60, 'resolution': [1920, 1080]}
        LG.select_language('en-us')
        a = M.args_for_restart(self.args(), reg, d, {'state': 3, 'size': (1600, 900), 'location': (10, 20)})
        self.assertEqual((a.apk, a.game_language, a.cache), (os.path.join(t, 'apk', 'en-us'), 'en-us', os.path.join(t, 'cache')))          # (one cache: the original files in every language)
        self.assertEqual((a.width_px, a.height_px, a.reload_location, a.reload_state), (1600, 900, (10, 20), 3))
        self.assertEqual((a.no_logos, a.logos, a.slot), (True, False, 0))                        # (no entry logos, no direct start on a save)
        self.assertEqual((a.hd, a.msaa, a.full_screen, a.music_volume, a.sfx_volume), (1, 4, 0, 70, 60))   # (the settings as they are now)
        a = M.args_for_restart(self.args(), dict(reg, resolution='damaged'), d, {'state': None})
        self.assertEqual((a.width_px, a.height_px, a.reload_location, a.reload_state), (1920, 1080, None, None))
        a = M.args_for_restart(self.args(), reg, d, {})
        self.assertEqual((a.width_px, a.height_px), (1920, 1080))
        a = M.args_for_restart(self.args(apk_forced=True, cache_forced=True, apk='mes_apk', cache='mon_cache'), reg, d, {})
        self.assertEqual((a.apk, a.cache, a.game_language), ('mes_apk', 'mon_cache', 'en-us'))   # (--apk / --cache kept)

    def test_language_files_read_at_start(self):
        t = tempfile.mkdtemp(prefix='lr_patch_'); self.addCleanup(shutil.rmtree, t, True); read = []
        def language_files(lg):
            read.append(lg)
            if lg == 'it-it': raise RuntimeError('no DS ROM')
            return 'fichiers ' + lg if lg == 'fr-fr' else None
        originals = os.path.join(t, 'originals')
        d = types.SimpleNamespace(choose_apk=lambda lg: (originals, lg), apk_for=lambda lg: originals, language_files=language_files, cache=os.path.join(t, 'cache'))
        LG.select_language('fr-fr'); a = self.args(); M.choose_game_files(a, d)
        self.assertEqual((a.apk, a.game_language, a.files, a.cache, read), (originals, 'fr-fr', 'fichiers fr-fr', os.path.join(t, 'cache'), ['fr-fr']))
        LG.select_language('ja-jp'); a = self.args(); M.choose_game_files(a, d); self.assertEqual((a.game_language, a.files), ('ja-jp', None))
        LG.select_language('it-it'); a = self.args(); M.choose_game_files(a, d)                    # (the patch failed: the original files, in English)
        self.assertEqual((a.apk, a.game_language, a.files), (originals, 'en-us', None))

    def test_language_argument(self):
        self.assertEqual(M.language_argument(['--language=ja-jp', '--slot=1']), 'ja-jp'); self.assertEqual(M.language_argument(['--language', 'ko-kr']), 'ko-kr')
        self.assertIsNone(M.language_argument(['--slot=1']))
        self.assertEqual(M.build_parser(M.CH.Folders(tempfile.gettempdir(), env={})).parse_args(['--language=zh-tw']).language, 'zh-tw')

    def test_redrawing_scheduled_once_per_game(self):
        """pyglet.app.run(interval=0) schedules the redrawing of the windows at each call and never removes it; `main.run_loop` removes it when the loop stops, so a game started again
        (language change, savestate of the other language) draws each frame once, not twice, three times..."""
        import pyglet
        loop = pyglet.app.event_loop
        count = lambda: sum(1 for it in pyglet.clock.get_default()._schedule_items if it.func == loop._redraw_windows)
        seen = []
        for _ in range(3):
            pyglet.clock.schedule_once(lambda dt: (seen.append(count()), pyglet.app.exit()), 0)
            M.run_loop()
        self.assertEqual(seen, [1, 1, 1]); self.assertEqual(count(), 0)

    def test_background_tasks_of_the_closed_game_stop(self):
        from concurrent.futures import ThreadPoolExecutor
        import threading
        gate = threading.Event(); ran = []
        pool = ThreadPoolExecutor(max_workers=1); first = pool.submit(gate.wait, 5); queued = pool.submit(ran.append, 1)
        M.release_workers(types.SimpleNamespace(pool=pool)); gate.set(); first.result(5); pool.shutdown(wait=True)
        self.assertTrue(queued.cancelled()); self.assertEqual(ran, [])
        M.release_workers(types.SimpleNamespace())                                  # (a game without a pool: nothing to do)


if __name__ == '__main__':
    unittest.main()
