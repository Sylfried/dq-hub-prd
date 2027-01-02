"""The folders and files of DQ IV, V and VI on PC, all in the hub's data folder (data/, git ignores it; DQ_DATA: another one, for the tests):

    games/mobile/<game>/            the 3 original APK files of the game (base.apk, split_config.arm64_v8a.apk, split_UnityDataAssetPack.apk), as published
    saves/mobile/<game>/            the exact content of a phone's saves:
      data1.dat ... data5.dat, data9.dat   the adventure logs (data4: the suspend save, data5: the auto-save, data9: which one is the newest)
      savestates/<adventure>/state_01.dqs  the savestates of each adventure
      rules/<adventure>.json        the rules of each adventure
      before_import_<date>/         the copies made before each import of saves
      <mode>/                       the same for each other game mode (MODE_FOLDERS)
    cache/ports/<game>/             what the port computes from the APK files (maps, sprites, sounds, menus): safe to delete
    cache/games/mobile/<game>/<code>/    the game's files patched in a language the published game does not have (hub/games.py)
    settings/dq456/                 settings.json, shared by the three games
      <game>/history/               the dialogues and battles of each adventure of the game (a mode's: <game>/<mode>/history/)
    logs/window_errors.log

The languages of the published game (English, Japanese, Korean, Chinese: the folders assets/msg/en, ja, ko, tl, sl of its data pack) are played from the original files,
the engine started in that language (language.engine_language). Every other language is made from them by the hub's patch at each start of the game in it (made again only
when the language pack, the patch or the original files changed). A language that is neither falls back on English (Folders.choose_apk).

The running game: DQ_GAME (games.py; default dq4). For the tests: DQ_APK_EN_US (the folder of the original APK files), DQ_APK_<CODE> (DQ_APK_FR_FR...: the APK files of
another language, already patched), wherever they are."""
import os
import zipfile

from hub import games as HUB
from ports.dq456 import games as GM
from ports.dq456 import language as LG
from translation import pack as PK, sources

ROOT = str(sources.ROOT)
LOGFILE_NAMES = tuple('data%d.dat' % n for n in (1, 2, 3, 4, 5, 9))     # the game's files: data1 to data3 = adventure logs, data4 = suspend save, data5 = auto-save, data9 = most recent adventure log
APK_FILES = HUB.APK_FILES
MESSAGE_FOLDERS = ('ja', 'en', 'ko', 'tl', 'sl')                    # the texts of each engine language (language.engine_language: 0 to 4) in the data pack, assets/msg/<folder>
PUBLISHED = ('en', 'ja', 'ko', 'zh')                                # (the languages of the published game, by the language part of their code)
MODE_FOLDERS = ('normal', 'enhanced_speedrun', 'normal_speedrun')          # the game modes whose saves have a folder of their own (mode_key; the enhanced game: the game's folder itself)


def _norm(p):
    return os.path.normpath(os.path.abspath(p))


def mode_key(play_mode, speedrun):
    """The game mode whose saves are played (4 folders): settings `play_mode`, "_speedrun" after it with the speedrun option."""
    return play_mode + ('_speedrun' if speedrun else '')


class Folders:
    """The folders and files of a game (`game`: a key of games.py; default: DQ_GAME, then dq4) in the data folder `data` (default: DQ_DATA, then the hub's)."""

    def __init__(self, data=None, env=None, game=None):
        env = os.environ if env is None else env
        self._args = (data, env)
        self.profile = GM.profile(game, env)
        self.game = self.profile.key
        self.data = _norm(data or env.get('DQ_DATA') or sources.DATA)
        self.apk_env = {k[len('DQ_APK_'):].lower().replace('_', '-'): _norm(v) for k, v in env.items() if k.startswith('DQ_APK_') and v}       # (language code: folder)
        self.originals = self.apk_env.pop('en-us', None) or os.path.join(self.data, 'games', 'mobile', self.game)          # the original APK files
        self._published = None
        self.saves = os.path.join(self.data, 'saves', 'mobile', self.game)                     # where the game reads AND writes its adventure logs (data1.dat...)
        self.savestates = os.path.join(self.saves, 'savestates')
        self.cache = os.path.join(self.data, 'cache', 'ports', self.game)
        self.settings_dir = os.path.join(self.data, 'settings', 'dq456')                # (shared by the three games)
        self.settings = os.path.join(self.settings_dir, 'settings.json')
        self.favorites = os.path.join(self.settings_dir, self.game, 'history_favorites.json')          # (each game its own: its history follows its adventure logs)
        self.logfiles = os.path.join(self.data, 'logs')
        self.window_logfile = os.path.join(self.logfiles, 'window_errors.log')

    # ---- game language ----------------------------------------------------------------------------------------------------
    def published(self):
        """The engine languages the original files have texts for (MESSAGE_FOLDERS present in their data pack); all five when they cannot be read."""
        if self._published is None:
            try:
                with zipfile.ZipFile(os.path.join(self.originals, 'split_UnityDataAssetPack.apk')) as z:
                    found = {n.split('/')[2] for n in z.namelist() if n.startswith('assets/msg/') and n.count('/') >= 3}
                self._published = frozenset(i for i, f in enumerate(MESSAGE_FOLDERS) if f in found)
            except (OSError, zipfile.BadZipFile, IndexError):
                return frozenset(range(len(MESSAGE_FOLDERS)))
        return self._published

    def is_published(self, language):
        """`language` is a language of the published game: played from the original files as they are."""
        return (language or '').split('-')[0] in PUBLISHED and LG.engine_language(language) in self.published()

    def patched(self, language):
        """`language` is made by the hub's patch from the original files (at each start of the game in it)."""
        return not self.is_published(language) and language not in self.apk_env and language in HUB.status('mobile/' + self.game)['patch_languages']

    def apk_for(self, language):
        """APK folder of the language (a code of language.LANGUAGES): the original files for a language of the published game, the hub's patched files (or DQ_APK_<CODE>)
        for another one."""
        if self.is_published(language): return self.originals
        return self.apk_env.get(language) or str(HUB.patched_dir('mobile/' + self.game, language))

    def has_apk(self, language):
        """The game can be played in this language: the original files for a language of the published game or one the hub's patch makes, otherwise its folder holds `base.apk`."""
        return os.path.isfile(os.path.join(self.originals if self.patched(language) else self.apk_for(language), 'base.apk'))

    def has_originals(self):
        """The three original APK files are there: the engine runs on them for every language (language_files)."""
        return all(os.path.isfile(os.path.join(self.originals, f)) for f in APK_FILES)

    def choose_apk(self, language):
        """(APK folder of the engine, game language) for the chosen language: the original files (one engine for every language: a patched language is given by `language_files`)
        when the game can be played in it, otherwise in English, then French, then any other language (better a game in another language than no game); without the original files,
        the folder of the language's own files; with none: the folder of the chosen language."""
        for lg in dict.fromkeys((language,) + LG.FALLBACK + tuple(LG.LANGUAGES)):
            if self.has_apk(lg): return (self.originals if self.has_originals() else self.apk_for(lg)), lg
        return self.apk_for(language), language

    plain = False                              # the normal game: the published texts as they are (main.py)

    def corrections(self, language):
        """What the player corrected in the texts of a language of the published game (the hub's translator), as `language_files`; None without any, or in the normal game."""
        from ports.dq456.core import language_files as LF
        game = 'mobile/' + self.game; stamp = sources.stamp(PK.pack_path(game, language))
        if self.plain or not stamp: return None
        def read():
            assets = {LF.engine_asset(name): data for name, data in HUB.corrected_files(game, language).items()}
            return LF.LanguageFiles(language, self.originals, self.originals, assets, [], {}, None) if assets else None
        return sources.latest(('corrections', game, language), stamp, read)

    def language_files(self, language, log=print):
        """What `language` changes in the original files (language_files.LanguageFiles: its messages, its font, its code), read from its patched files (the hub's patch made first,
        `prepare`), or None: no original files (the engine then runs on the language's own files), a language of the published game where nothing was corrected (`corrections`). Read once per
        set of patched files. Raises RuntimeError (the patch failed), OSError, ValueError, KeyError (unreadable files)."""
        if not self.has_originals(): return None
        if self.is_published(language): return self.corrections(language)
        folder = self.prepare(language, log)
        if os.path.normcase(_norm(folder)) == os.path.normcase(_norm(self.originals)): return None
        pack = os.path.join(folder, APK_FILES[2]); key = (language, _norm(folder), os.path.getmtime(pack), os.path.getsize(pack))
        box = self.__dict__.setdefault('_files', {})
        if key not in box:
            from ports.dq456.core import language_files as LF
            box[key] = LF.LanguageFiles.read(language, self.originals, folder, self.profile.library)
        return box[key]

    def prepare(self, language, log=print):
        """The APK folder of `language`, the hub's patch applied first to the original files when it makes that language (each start of the game in it; the hub makes it again
        only when the language pack, the patch or the original files changed). Raises RuntimeError when the patch fails."""
        if not self.patched(language): return self.apk_for(language)
        log('Game: patching the original files into %s...' % language)
        game = 'mobile/' + self.game
        try: return str(HUB.build(game, language, HUB.patched_dir(game, language), log=lambda line, *_: log('  ' + line), count=lambda n, of: log('%d/%d files' % (n, of))))
        except (OSError, ValueError) as ex: raise RuntimeError(str(ex))

    # ---- saves -------------------------------------------------------------------------------------------------------------------
    def mode_saves(self, mode):
        """The saves folder of a game mode (each its own adventure logs, savestates, rules): the enhanced game's is the game's, the others' `<mode>` in it."""
        return self.saves if mode not in MODE_FOLDERS else os.path.join(self.saves, mode)

    def shared(self, write_dir):
        """Where what every game mode shares goes (what was seen, the achievements, the running time): the game's saves folder for a mode's folder, else `write_dir`."""
        return self.saves if any(_norm(write_dir) == _norm(self.mode_saves(m)) for m in MODE_FOLDERS) else write_dir

    def errors_logfile(self):
        return os.environ.get('DQ_WINDOW_LOG') or self.window_logfile


FOLDERS = Folders()
