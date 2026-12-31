"""Rules of each game, one small file per game: <saves>/rules/<ID in 8 hexadecimal digits>.json, next to the adventure logs (exported and imported with them).

The ID is the game's unique ID (status::g_Game + 8, kept in the adventure log). The original draws it among 256 values; the port gives each new game a 32-bit one, never below 256
(engine.UNIQUE_ID_STORE): a game whose ID is below 256 was started before the port's rules (its file is made the first time it is played, with the settings the port started with, no seed).
Contents: {"format": 1, "id", "created", "difficulty": {level, rates, heals, revival}, "locked": the difficulty kept from the start until the end (chosen for a new game, the Dragon
Warrior port's way: its lines grayed, the cheats cannot be turned on), "cheats": {...}, "randomizer": {"seed": code or null}, "cheats_on": the cheats turned on
for the adventure (the Difficulty page; their page in the menu; never off again, as in the Dragon Warrior port), "cheated": a cheat was used, "challenges": {name: "on" or
"abandoned"} (chosen for a new game; one can be given up, never taken again)} (older files also have "settings":
the display, sound and controls of that game, no longer read; an older file whose random encounters are off has its cheats on: that line is one of them now); "speedrun": its timer
(core/speedrun.py; "abandoned": the Speedrun challenge given up) or null, "mode": "enhanced" or "normal" (the game it was begun in), "deaths": its wipe-outs, "achievements": what it did itself for them (core/progress.py).
The normal game (the hub's Play tab, `normal`: the game without the port's rules, as the Dragon Warrior port's): none applied, none changed; an adventure keeps its timer.
Each game keeps its rules (GAME_KEYS: difficulty, cheats; and its seed): a new game starts with their defaults (the "new game" panel), playing a game puts its own values in the
settings, and what is changed during it is written back to its file. Every other setting (APP_KEYS: display, sound, controls, interface, language, window) is the application's, the
same for every game and every save: the "new game" panel shows them too. A game whose file lacks some rules (older file, game started before the port's rules)
gets those the port started with."""
import json
import os
import re
import time

from ports.dq456 import games as GM
from ports.dq456.persistence import settings as RG
from ports.dq456.persistence.write_dir import atomic_write

FOLDER = 'rules'
FORMAT = 1
FIRST_PORT_UID = 0x100
DIFFICULTY_KEYS = ('difficulty',) + RG.RATE_KEYS + ('level_up_heal', 'battle_end_heal', 'battle_end_revive', 'auto_target', 'show_effect', 'show_state', 'show_hp')
CHEAT_KEYS = ('random_encounters', 'lasting_cheats')
DEATHS = ('leader_down',) + (('monster_death',) if GM.profile().key == 'dq5' else ()) + ('permadeath',)          # (what a death costs)
CHALLENGES = ('no_purchases', 'no_weapons', 'no_armor', 'no_items', 'no_magic', 'no_church', 'no_bank') + {'dq5': ('no_recruit', 'recruit_limit'), 'dq6': ('vocations',)}.get(GM.profile().key, ()) + DEATHS          # (what is done without, then what a death costs)
GAME_KEYS = DIFFICULTY_KEYS + CHEAT_KEYS                                    # the rules of each game
APP_KEYS = tuple(k for k in RG.DEFAULT if k not in GAME_KEYS)                  # the application's: the same for every game (display, sound, controls, interface, language, window...)
SYNC_EVERY = 30                                                            # steps between two checks of the settings changed during a game (1 s; a slider being dragged is not written at every step)
RE_FILE = re.compile(r'^[0-9a-f]{8}\.json$')
RE_IN_ARCHIVE = re.compile(r'(?:^|[\\/])' + FOLDER + r'[\\/]([0-9a-fA-F]{8}\.json)$')


def folder(write_dir): return os.path.join(write_dir, FOLDER)


def path(write_dir, uid): return os.path.join(folder(write_dir), '%08x.json' % uid)


def _copy(x): return json.loads(json.dumps(x))


def sections(settings):
    """The rules of a game as the file keeps them (`settings`: read like a dict): {"difficulty", "cheats"}."""
    return {'difficulty': {k: _copy(settings[k]) for k in DIFFICULTY_KEYS}, 'cheats': {k: _copy(settings[k]) for k in CHEAT_KEYS}}


def _setting(settings, k):
    try: return settings[k]
    except KeyError: return RG.DEFAULT[k]


def snapshot(settings, seed_code, cheats_on=False, challenges=(), locked=False, timed=False):
    """The rules of a new game: the settings of the moment (`settings`: read like a dict), the randomizer's seed (None: a game without the randomizer), the cheats turned on, the challenges taken,
    the difficulty locked; timed (core/speedrun.py) when its Speedrun challenge is taken or with the speedrun option (`play_speedrun`), the game mode it
    is begun in (`play_mode`)."""
    from ports.dq456.core import speedrun as SP
    mode = _setting(settings, 'play_mode')
    return dict({'format': FORMAT, 'created': time.strftime('%Y-%m-%d %H:%M:%S')}, **sections(settings), randomizer={'seed': seed_code}, cheats_on=bool(cheats_on), cheated=bool(cheats_on),
                challenges={c: 'on' for c in CHALLENGES if c in challenges}, locked=bool(locked), speedrun=SP.new() if timed or (_setting(settings, 'play_speedrun') and GM.profile().key in SP.GAMES) else None,
                mode='normal' if mode == 'normal' else 'enhanced')


def values(rules):
    """The rules of a game found in its file, checked like the settings file (settings.Settings: a wrong value gives the default): {key: value} for the keys it has."""
    data = {}
    for section in ('difficulty', 'cheats'):
        d = (rules or {}).get(section)
        if isinstance(d, dict): data.update(d)
    present = [k for k in GAME_KEYS if k in data]
    if not present: return {}
    data.setdefault('keys_version', RG.DEFAULT['keys_version']); data.setdefault('interface_version', RG.DEFAULT['interface_version'])
    v = RG.Settings(None, data=data).v
    return {k: v[k] for k in present}


def reset(settings):
    """The rules of a new game: the defaults (the application's settings stay)."""
    for k in GAME_KEYS: settings[k] = _copy(RG.DEFAULT[k])


def load(write_dir, uid):
    """The rules of the game `uid`, or None (no ID; file missing or unreadable)."""
    if not isinstance(uid, int) or uid < 0: return None
    try:
        with open(path(write_dir, uid), encoding='utf-8') as f: r = json.load(f)
        return r if isinstance(r, dict) else None
    except (OSError, ValueError): return None


def save(write_dir, uid, rules):
    """Writes the rules of the game `uid`. -> None, or the exception if the file could not be written (the game goes on, its rules stay in memory)."""
    return atomic_write(path(write_dir, uid), json.dumps(dict(rules, id=uid), ensure_ascii=False, indent=1).encode('utf-8'))


def files(write_dir):
    """The rules files of the saves folder: {name: path}."""
    try: names = sorted(n for n in os.listdir(folder(write_dir)) if RE_FILE.match(n))
    except OSError: return {}
    return {n: os.path.join(folder(write_dir), n) for n in names}


class GameRules:
    """The rules of the game being played, followed step by step (Game._step). A new game (Engine.new_game_uid) gets the rules prepared just before (the "new game" panel: `prepare`),
    otherwise those of the moment. Entering a game (adventure log, savestate, the new game itself) reads its file and puts its settings in `settings`; the settings it lacks (a game
    started before the port's rules, an older file) are those the port started with (`startup`). During the game, the settings changed are written to its file (checked every SYNC_EVERY steps)."""

    def __init__(self, write_dir, settings=None):
        self.write_dir = write_dir; self.uid = None; self.rules = None; self.pending = None; self.error = None; self.seen = None; self.steps = 0
        self.new_uid = None                                                     # the game started from the "new game" panel in this session (core/progress.py: nothing done yet)
        self.normal = False                                                     # the normal game (settings `play_mode`): no rule applied nor changed
        self.startup = {k: _copy(settings[k]) for k in GAME_KEYS} if settings is not None else None

    def prepare(self, rules): self.pending = rules

    def update(self, engine, settings, apply=None):
        """`apply`: called after the settings of the game entered are put in `settings`."""
        new = getattr(engine, 'new_game_uid', None)
        if new is not None:
            engine.new_game_uid = None
            r = dict(self.pending if self.pending and not self.normal else snapshot(settings, None), id=new); self.pending = None; self.new_uid = new          # (without the panel, the normal game: no randomizer)
            self.error = save(self.write_dir, new, r); self.uid, self.rules = None, r          # (read again when the game is entered)
            if hasattr(engine, 'forget_items_plan'): engine.forget_items_plan()             # (the randomizer reads this game's seed again)
            return
        if not getattr(engine, 'in_game', lambda: True)(): self._leave(); self.uid = None; return              # (title, start menu: the next game entered reads its rules)
        uid = engine.game_uid() if hasattr(engine, 'game_uid') else None
        if uid is None: return
        if uid != self.uid:
            self._leave()
            r = load(self.write_dir, uid) or {'format': FORMAT, 'created': time.strftime('%Y-%m-%d %H:%M:%S'), 'randomizer': {'seed': None}}
            r.pop('settings', None)                                                 # (an older file's display, sound and controls: the application's now, dropped at its next writing)
            vals = values(r); base = self.startup or {k: _copy(settings[k]) for k in GAME_KEYS}
            for k in GAME_KEYS: settings[k] = _copy(vals[k] if k in vals else base[k])
            old = 'cheats_on' not in r
            if old: r['cheats_on'] = r['cheated'] = not settings['random_encounters']          # (before the cheats' switch: the random encounters off were already a cheat)
            if not r['cheats_on']: settings['random_encounters'] = True; settings['lasting_cheats'] = {}          # (cheats off: none applies)
            self.uid = uid; self.rules = dict(r, id=uid, **sections(settings)); self.seen = json.dumps(sections(settings), sort_keys=True); self.steps = 0
            if old or len(vals) < len(GAME_KEYS): self.error = save(self.write_dir, uid, self.rules)          # (completed: written)
            if self.normal:                                                         # (the normal game: the game's own rules; the adventure's kept as they are)
                for k in GAME_KEYS: settings[k] = _copy(RG.DEFAULT[k])
            if apply is not None: apply()
            return
        self.steps += 1
        if self.steps % SYNC_EVERY or self.normal: return                       # (the normal game: its rules never changed)
        mine = sections(settings)
        if self.locked() and mine['difficulty'] != self.rules.get('difficulty'):          # (locked: the difficulty of its start comes back)
            for k, v in self.rules['difficulty'].items():
                if k in DIFFICULTY_KEYS: settings[k] = _copy(v)
            mine = sections(settings)
            if apply is not None: apply()
        seen = json.dumps(mine, sort_keys=True)
        if seen != self.seen:                                                       # (changed during the game: kept with it)
            self.seen = seen; self.rules = dict(self.rules, **mine); self.error = save(self.write_dir, uid, self.rules)

    def _leave(self):
        """The game left (the title, another game): its file written as it is now (its speedrun's time, counted in memory: core/speedrun.py)."""
        if self.uid is not None and self.rules is not None and isinstance(self.rules.get('speedrun'), dict): self.error = save(self.write_dir, self.uid, self.rules)

    def cheats_on(self):
        """The cheats turned on for the game being played (their page in the menu)."""
        return bool(self.uid is not None and not self.normal and (self.rules or {}).get('cheats_on'))

    def enable_cheats(self):
        """The cheats turned on for the game being played, for good (not with its difficulty locked)."""
        if self.uid is None or self.rules is None or self.rules.get('cheats_on') or self.locked(): return
        self.rules = dict(self.rules, cheats_on=True, cheated=True); self.error = save(self.write_dir, self.uid, self.rules)

    def cheat(self):
        """A cheat used in the game being played (one that lasts, or one done once): marked for good."""
        if self.uid is None or self.rules is None or self.rules.get('cheated'): return
        self.rules = dict(self.rules, cheated=True); self.error = save(self.write_dir, self.uid, self.rules)

    def cheated(self):
        return bool(self.uid is not None and (self.rules or {}).get('cheated'))

    def _write(self, **changes):
        if self.uid is None or self.rules is None: return
        self.rules = dict(self.rules, **changes); self.error = save(self.write_dir, self.uid, self.rules)

    def died(self):
        """The party wiped out in the game being played (the achievements of an adventure without one)."""
        if self.uid is not None and self.rules is not None: self._write(deaths=self.deaths() + 1)

    def deaths(self):
        d = (self.rules or {}).get('deaths') if self.uid is not None else None
        return d if isinstance(d, int) and not isinstance(d, bool) and d > 0 else 0

    def achievements_record(self):
        """What the game being played did itself for the achievements (core/progress.py: {"facts", "done"}), or None (a game played before they were kept)."""
        r = (self.rules or {}).get('achievements') if self.uid is not None else None
        return r if isinstance(r, dict) else None

    def keep_achievements(self, record):
        self._write(achievements=record)

    def randomizer_options(self):
        """The randomizer's settings of the game being played ({}: a game without the randomizer)."""
        from ports.dq456.randomizer import seed as SD
        got = SD.parse(self.seed()) if self.seed() else None
        return dict(got['options']) if got else {}

    def locked(self):
        """The difficulty of the game being played locked from its start."""
        return bool(self.uid is not None and not self.normal and (self.rules or {}).get('locked'))

    def locked_difficulty(self):
        """The difficulty kept from the start (locked, never cheated), else None (the achievements of a difficulty ask it)."""
        d = (self.rules or {}).get('difficulty')
        return dict(d) if self.locked() and not self.cheated() and isinstance(d, dict) else None

    def challenges(self):
        """{name: "on" / "abandoned"} of the game being played."""
        c = (self.rules or {}).get('challenges') if self.uid is not None and not self.normal else None
        return {k: v for k, v in c.items() if k in CHALLENGES and v in ('on', 'abandoned')} if isinstance(c, dict) else {}

    def recruits(self):
        """The monsters that joined in the game being played (DQ V's "Three recruits of a kind" challenge: core/challenges_v2.py)."""
        r = (self.rules or {}).get('recruits') if self.uid is not None else None
        ok = lambda e: isinstance(e, list) and len(e) == 2 and all(isinstance(x, int) for x in e)
        return [list(e) for e in r if ok(e)] if isinstance(r, list) else []

    def keep_recruits(self, recruits):
        self._write(recruits=recruits)

    def challenge_on(self, name): return self.challenges().get(name) == 'on'

    def abandon(self, name):
        """A challenge given up, for good."""
        if not self.challenge_on(name): return
        self.rules = dict(self.rules, challenges=dict(self.challenges(), **{name: 'abandoned'})); self.error = save(self.write_dir, self.uid, self.rules)

    def seed(self):
        """Seed code of the game being played, or None (game started without the randomizer; the normal game)."""
        if self.normal: return None
        r = (self.rules or {}).get('randomizer')
        return r.get('seed') if isinstance(r, dict) else None

    def seed_of(self, uid):
        """Seed code of the game `uid` (the randomizer asks it as soon as the engine sets up a map, possibly before `update` has seen the game): the rules in memory if they are that
        game's (a new game's included), otherwise its file; None without the randomizer."""
        if self.normal: return None
        r = self.rules if self.rules is not None and self.rules.get('id') == uid else load(self.write_dir, uid)
        r = (r or {}).get('randomizer')
        return r.get('seed') if isinstance(r, dict) else None
