"""The speedrun of an adventure (a timer, when chosen, from the game's start to the Dragonlord defeated, or
the rules of the game's leaderboard): the rules of speedrun.com's Dragon Warrior leaderboard; a challenge of the enhanced game (the
Challenges page's Speedrun line, given up as the others) and the speedrun option (of the enhanced game as of the normal
one, every new adventure timed, its saves apart: settings.saves_mode).
Real time, from the confirmation of the message speed of a new quest (InitNewGame: the port's new adventure; the enhanced game
asks no message speed: the name entry confirmed; the Japanese version: its new game begun) to the last
input: the text box "If ever I am to rule a country, it must be a land that I myself find." passed, the king's end (the first
button of a dialog's wait after it). Its key moments (MOMENTS: achievements of the quest, told by what the adventure itself did,
progress.py `mine`), in whatever order they come: the time of each, the time since the one before. Real time: the port's menu, the title screen after a reset,
the time the game waits all count; the timer only stops while the port is closed or another adventure is played.

The leaderboard forbids the emulators' own functions (savestates, fast forward, turbo): the run goes on, out of the rules, with
what broke them (BROKEN): a savestate loaded (or the last load undone), a battle replayed, the accelerator, a battle speed or a
text speed other than the game's, a cheat, a difficulty other than the game's (Normal), the run interrupted (the port closed, or
another adventure played, before its end). A randomizer is another category.

Kept in the adventure's rules (game_rules.py "speedrun"): {"started", "time": seconds, "moments": {achievement: {"time": seconds,
"name": as shown}} (none in a run begun before they were noted), "end": seconds or None, "broken": [reasons], "hero", "live": the port running it, "saved_at": seconds since 1970 when written,
"abandoned": given up (no timer any more, out of the hub's times)}.

Hooks (fixed bank and bank 1; names of the community disassembly; hooks listed in CLAUDE.md): $CC2A, after the king's dialog of the end
(DoDialogHiBlock $1B, "The legends have proven true..." to "...a land that I myself find."); $BA6D (bank 1), TxtBtnPressed: a
button pressed in a dialog's wait.
"""

import time

from . import achievements, script
from .language import tr
from .settings import DEFAULTS

KING_END = 0xCC2A
PRESSED, PRESSED_BANK = 0xBA6D, 1
BROKEN = ("savestate", "replay", "accelerator", "battle_speed", "text_speed", "cheats", "difficulty", "interrupted")
MOMENTS = ("leave_throne", "magic_key", "silver_harp", "stones", "staff", "green_dragon", "gwaelin_rescued", "gwaelin_home", "golem",
           "axe_knight", "erdrick_armor", "erdrick_token", "rainbow_drop", "bridge", "passage", "erdrick_sword", "dragonlord")
KINDS = {name: kind for name, _, kind in achievements.LIST}
WRITE_EVERY = 30.0                  # seconds between two writes of a running timer (the hub shows it running meanwhile)


def new():
    """A new run, at its start."""
    return {"started": time.strftime("%Y-%m-%d %H:%M:%S"), "time": 0.0, "moments": {}, "end": None, "broken": [], "hero": "",
            "live": True, "saved_at": time.time()}


def clock(seconds, tenths=True):
    """1:02:03.4 (or 2:03.4 under an hour)."""
    seconds = max(0.0, seconds)
    whole = int(seconds)
    h, m, s = whole // 3600, whole // 60 % 60, whole % 60
    text = f"{h}:{m:02}:{s:02}" if h else f"{m}:{s:02}"
    return f"{text}.{int(seconds * 10) % 10}" if tenths else text


class Speedrun:
    def __init__(self, machine, rules):
        self.rules = rules                # game_rules.Rules: the adventure played, its file
        self.live = None                  # the adventure whose timer runs in this session
        self.ending = False               # the king's dialog of the end done: the next button pressed ends the run
        self.written = 0.0
        self.on_end = lambda run: None
        self.on_moment = lambda name, seconds, since: None    # (a key moment reached: its time, the time since the one before)
        script.chain(machine, KING_END, self._king_end)
        script.chain(machine, PRESSED, self._pressed, bank=PRESSED_BANK)

    def run(self):
        """The run of the adventure played (not given up), or None."""
        run = (self.rules.data or {}).get("speedrun")
        return run if isinstance(run, dict) and not run.get("abandoned") else None

    def state(self):
        """The Challenges page's Speedrun line during an adventure: "on", "abandoned" or None (not timed)."""
        run = (self.rules.data or {}).get("speedrun")
        return None if not isinstance(run, dict) else "abandoned" if run.get("abandoned") else "on"

    def abandon(self):
        """The speedrun given up, as a challenge: its timer gone for good."""
        run = self.run()
        if run and run.get("end") is None:
            run.update(abandoned=True, live=False, saved_at=time.time())
            self.rules.changed = True
            self.rules.save()

    def running(self):
        run = self.run()
        return bool(run) and run.get("end") is None and self.live is not None and self.live == self.rules.id

    def play(self, new_quest):
        """The adventure played (game_rules.play done): one timed taken again after another one, or in another session than
        the one it was running in, is interrupted."""
        run, before = self.run(), self.live
        self.live, self.ending = self.rules.id, False
        if run and run.get("end") is None:
            if not new_quest and before != self.rules.id:
                self.broke("interrupted")
            run["live"] = True
            self.rules.changed = True

    def tick(self, seconds):
        if self.running():
            self.run()["time"] += seconds

    def broke(self, reason):
        run = self.run()
        if run and run.get("end") is None and self.live == self.rules.id and reason not in run["broken"]:
            run["broken"].append(reason)
            self.rules.changed = True

    def follow(self, settings, cheated):
        """The settings against the rules (each refresh): the game's own text speed and difficulty, no cheat."""
        if not self.running():
            return
        if settings["display"]["text_speed"] != DEFAULTS["display"]["text_speed"]:
            self.broke("text_speed")
        if cheated:
            self.broke("cheats")
        if any(settings["game"][k] != v for k, v in DEFAULTS["game"].items() if k != "encounters"):    # (the encounters: a cheat)
            self.broke("difficulty")

    def reach(self, facts):
        """The key moments `facts` (what the adventure itself did: progress.py `mine`, or None) reach, each noted once."""
        run = self.run()
        if not facts or not self.running() or "moments" not in run:
            return
        for n in MOMENTS:
            if n not in run["moments"] and achievements.reached(KINDS[n], facts):
                before = max((m["time"] for m in run["moments"].values()), default=0.0)
                run["moments"][n] = {"time": run["time"], "name": tr(f"achievements.{n}.desc")}
                self.rules.changed = True
                self.on_moment(run["moments"][n]["name"], run["time"], run["time"] - before)

    def keep(self, hero):
        """At each check of the battery RAM: the hero's name, once known; the running time written now and then."""
        run = self.run()
        if not self.running():
            return
        if hero and run.get("hero") != hero:
            run["hero"] = hero
            self.rules.changed = True
        if time.monotonic() - self.written >= WRITE_EVERY or self.rules.changed:
            self.written = time.monotonic()
            run["saved_at"] = time.time()
            self.rules.changed = True

    def stop(self):
        """The port closes: the run stops running (taken again later: interrupted)."""
        run = self.run()
        if run and run.get("live"):
            run["live"] = False
            run["saved_at"] = time.time()
            self.rules.changed = True

    def _king_end(self, cpu):
        if self.running():
            self.ending = True
        return False

    def _pressed(self, cpu):
        run = self.run()
        if self.ending and self.running():
            self.ending = False
            run["end"] = run["time"]
            run["live"] = False
            run["saved_at"] = time.time()
            self.rules.changed = True
            self.rules.save()
            self.on_end(run)
        return False
