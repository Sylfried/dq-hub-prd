"""The speedrun of an adventure (the Dragon Warrior port's, ports/dw/speedrun.py, the same way: a challenge of the
enhanced game, the new game's Speedrun line, given up as the others, and the speedrun option of either game mode, timing every new adventure), a timer from the new game's start (the game's own ID given to it: its rules written) to Psaro the Manslayer defeated
(the last fight of the story won: core/progress.py), the rules of speedrun.com's Dragon Quest IV leaderboards (real time; from a new file to the final
boss). Its key moments (MOMENTS: the story's achievements, told by what the adventure itself did, core/progress.py `mine`), in whatever order they come: the time
of each, the time since the one before. Real time: the menus, the title screen, the time the game waits all count; the timer only stops while the port is
closed or another adventure is played.

The leaderboards forbid what an emulator adds (savestates, fast forward): the run goes on, out of the rules, with what broke them (BROKEN): a savestate
loaded, a battle replayed, the accelerator, a battle speed other than the game's (Manual and Normal are the game's own), a text speed other than the
game's, a cheat, a difficulty other than the game's, a challenge or the randomizer (another category), the run interrupted (the port closed, or another
adventure played, before its end).

Kept in the adventure's rules (persistence/game_rules.py "speedrun"): {"started", "time": seconds, "moments": {achievement: {"time": seconds, "name": as
shown}} (none in a run begun before they were noted), "end": seconds or None,
"broken": [reasons], "hero": its name, "live": the port running it, "saved_at": seconds since 1970 when written, "abandoned": given up (no timer any more,
out of the hub's times)}.
"""
import time

from ports.dq456.persistence import achievements as A

# the key moments, the story's end the last
MOMENTS = {'dq4': ('prologue', 'psaros_pawn', 'chapter_1', 'master_kung', 'tourney', 'chapter_2', 'own_shop', 'chapter_3', 'balzack', 'chapter_4', 'sisters_join', 'torneko_joins',
                   'three_lights', 'marquis', 'ragnar_joins', 'baalzack', 'zenith_helm', 'zenith_shield', 'zenith_armour', 'estark', 'zenith_sword', 'nadiria_guardians', 'psaro'),
           'dq5': ('sabrecub', 'gold_orb', 'winter_queen', 'generation_2', 'ras_mirror', 'faux_dowager', 'pankraz_letter', 'zenith_sword', 'circle_fire', 'circle_water',
                   'zenith_shield', 'sancho', 'royal_insignia', 'kon', 'generation_3', 'twins', 'dr_agon', 'dragon_eyes', 'bjorn', 'slon', 'dragon_orb', 'tintinnabulum', 'zenith_helm',
                   'ladja_1', 'queen_ferz', 'korol', 'zenith_armour', 'circle_life', 'ladja_2', 'nimzo'),
           'dq6': ('spirit_crown', 'carver', 'tower_sentry', 'bloodcreeper', 'dream_dew', 'milly', 'grrrgoyle', 'ras_mirror', 'murdaw_dream', 'nevan', 'murdaw', 'vocation', 'ashlynn', 'amos',
                   'brutus', 'jamirus', 'tests', 'spiegel', 'flying_carpet', 'loreleis_harp', 'gracos', 'ramias', 'orgo', 'valora', 'sebath', 'demons_at_arms', 'stormsgate', 'dhuran',
                   'celestial_reins', 'averill', 'blackmar', 'mortamor')}
GAMES = tuple(MOMENTS)              # the games whose end it knows
BROKEN = ("savestate", "replay", "accelerator", "battle_speed", "text_speed", "cheats", "difficulty", "challenges", "randomizer", "interrupted")
WRITE_EVERY = 30.0                  # seconds between two writes of a running timer (the hub shows it running meanwhile)
GAME_SPEEDS = (0.0, 1.0)            # the battle speeds that are the game's own (Manual, Normal: settings.BATTLE_SPEEDS)


def new():
    """A new run, at its start."""
    return {"started": time.strftime("%Y-%m-%d %H:%M:%S"), "time": 0.0, "moments": {}, "end": None, "broken": [], "hero": "", "live": True,
            "saved_at": time.time()}


def clock(seconds, tenths=True):
    """1:02:03.4 (or 2:03.4 under an hour)."""
    seconds = max(0.0, seconds); whole = int(seconds)
    h, m, s = whole // 3600, whole // 60 % 60, whole % 60
    text = '%d:%02d:%02d' % (h, m, s) if h else '%d:%02d' % (m, s)
    return '%s.%d' % (text, int(seconds * 10) % 10) if tenths else text


class Speedrun:
    def __init__(self, rules):
        self.rules = rules                # persistence/game_rules.GameRules: the adventure played, its file
        self.live = None                  # the adventure whose timer runs in this session
        self.title_time = 0.0             # the time spent on the title screen since it was left (counted when it is taken again)
        self.written = 0.0
        self.on_end = lambda run: None
        self.on_moment = lambda name, seconds, since: None          # (a key moment reached: its time, the time since the one before)

    def run(self):
        """The run of the adventure played (not given up), or None."""
        run = self._own()
        return run if run is not None and not run.get('abandoned') else None

    def _own(self):
        run = (self.rules.rules or {}).get('speedrun') if self.rules.uid is not None else None
        return run if isinstance(run, dict) else None

    def state(self):
        """The Challenges page's Speedrun line during a game: 'on', 'abandoned' or None (not timed)."""
        run = self._own()
        return None if run is None else 'abandoned' if run.get('abandoned') else 'on'

    def abandon(self):
        """The speedrun given up, as a challenge: its timer gone for good."""
        run = self.run()
        if run is None or run.get('end') is not None: return
        run.update(abandoned=True, live=False, saved_at=time.time()); self.written = time.monotonic()
        self.rules._write(speedrun=run)

    def running(self):
        run = self.run()
        return bool(run) and run.get('end') is None and self.live is not None and self.live == self.rules.uid

    def play(self, uid, new_game):
        """The adventure entered (its rules read): the run taken again after the title screen counts the time spent there; taken again in another session,
        or after another adventure, it is interrupted."""
        before, self.live = self.live, uid
        run = self.run()
        if run and run.get('end') is None:
            if before == uid: run['time'] += self.title_time
            elif not new_game: self.broke('interrupted')
            run['live'] = True; self._write()
        self.title_time = 0.0

    def tick(self, seconds):
        seconds = max(0.0, min(seconds, 1.0))
        if self.running(): self.run()['time'] += seconds
        elif self.rules.uid is None and self.live is not None: self.title_time += seconds

    def broke(self, reason):
        run = self.run()
        if run and run.get('end') is None and self.live is not None and reason not in run['broken']:
            run['broken'].append(reason); self._write()

    def follow(self, settings, cheated, challenges, randomizer, accelerating):
        """The settings against the rules (each step): the game's own speeds and difficulty, no cheat, no challenge, no randomizer, no accelerator."""
        if not self.running(): return
        from ports.dq456.persistence import settings as RG
        from ports.dq456.persistence import game_rules as GR
        if settings['text_speed'] != RG.DEFAULT['text_speed']: self.broke('text_speed')
        if settings['battle_speed'] not in GAME_SPEEDS: self.broke('battle_speed')
        if any(settings[k] != RG.DEFAULT[k] for k in GR.DIFFICULTY_KEYS): self.broke('difficulty')
        if cheated: self.broke('cheats')
        if challenges: self.broke('challenges')
        if randomizer: self.broke('randomizer')
        if accelerating: self.broke('accelerator')

    def reach(self, facts, game, name_of):
        """The key moments `facts` (what the adventure itself did: core/progress.py `mine`, or None) reach, each noted once with its name (`name_of`)."""
        run = self.run()
        if not facts or not self.running() or 'moments' not in run: return
        kinds = {n: k for n, _p, k in A.of(game).LIST}
        for n in MOMENTS[game]:
            if n in run['moments'] or not A.reached(kinds[n], facts): continue
            before = max((m['time'] for m in run['moments'].values()), default=0.0)
            run['moments'][n] = {'time': run['time'], 'name': name_of(n)}; self._write(); self.on_moment(run['moments'][n]['name'], run['time'], run['time'] - before)

    def keep(self, hero=''):
        """The hero's name, once known; the running time written now and then."""
        run = self.run()
        if not self.running(): return
        if hero and run.get('hero') != hero: run['hero'] = hero; self._write()
        if time.monotonic() - self.written >= WRITE_EVERY: self._write()

    def end(self):
        """Psaro the Manslayer defeated: the run is over."""
        run = self.run()
        if not self.running(): return
        run['end'] = run['time']; run['live'] = False; self._write(); self.on_end(run)

    def stop(self):
        """The port closes: the run stops running (taken again later: interrupted)."""
        run = self.run()
        if run and run.get('live'): run['live'] = False; self._write()

    def _write(self):
        self.written = time.monotonic()
        run = self.run()
        if run is None: return
        run['saved_at'] = time.time()
        if self.rules.uid is not None: self.rules._write(speedrun=run)
