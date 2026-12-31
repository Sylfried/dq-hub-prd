"""The rules of each adventure (as in the dq456 port: each game keeps its rules): data/savestates/<ROM name>/rules/<ID>.json, the
ID of adventures.py. A new quest takes the settings of the moment (the "game" section: its difficulty) and what the menu set for
the next adventure (the "next" section: the difficulty locked or not, the challenges, the randomizer); continuing an adventure
puts its difficulty back in the settings, and what is changed while it is played is written back to its file, unless it is
locked (then nothing changes until its end).

Contents: {"format": 1, "created", "difficulty": {...}, "locked", "challenges": {name: "on" / "abandoned"}, "randomizer": {mode:
value} or null, "cheats": turned on (its achievements without points; never off again), "cheated": a cheat was used, "deaths", "played" (seconds), "level_at_end", "achievements": what the adventure
did itself for the achievements (progress.py: {"facts", "done"}), "speedrun": its timer (speedrun.py) or null, "mode": "enhanced" or
"normal" (the game it was begun in)}. The normal game (nothing at all, as on a NES; `normal`) keeps an
adventure's time, deaths and timer, never its rules: none applied, none changed.
"""

import json
import re
import time
from pathlib import Path


from . import paths, randomizer as randomizer_module
from . import speedrun

FORMAT = 1
DIFFICULTY_KEYS = ("difficulty", "exp_rate", "gold_rate", "party_damage_rate", "enemy_damage_rate", "encounter_rate",
                   "level_up_heal", "battle_end_heal", "show_effect", "show_state", "show_hp")
CHALLENGES = ("no_purchases", "no_weapons", "no_armor", "no_items", "no_magic", "permadeath")     # (in the menu's order)
ID = re.compile(r"[0-9a-f]{8}")


def cheating(settings):
    """A cheat on in the settings: one of those that last, or the random encounters off (the cheats' page)."""
    return any(settings["cheats"].values()) or not settings["game"].get("encounters", True)


class Rules:
    def __init__(self, folder):
        self.folder = Path(folder) / "rules"
        self.id = None                    # the adventure played (or last played)
        self.data = None
        self.changed = False
        self.normal = False               # the normal game: no rule

    # --- the adventure played ---
    def play(self, game, new, settings):
        """The adventure `game` is played: a new quest takes the settings of the moment and the next adventure's choices;
        otherwise its file (none: the settings of the moment, no challenge, no randomizer)."""
        self.save()
        self.id = game if game and ID.fullmatch(game) else None
        self.data = None if new else self._read()
        if self.data is None:
            nxt = settings["next"] if new and not self.normal else {"lock": False, "challenges": [], "randomizer": {}}
            timed = new and bool(nxt.get("speedrun") or settings["play"].get("speedrun"))   # (the challenge, or the speedrun option)
            self.data = {"format": FORMAT, "created": time.strftime("%Y-%m-%d %H:%M:%S"),
                         "difficulty": {k: settings["game"][k] for k in DIFFICULTY_KEYS}, "locked": bool(nxt["lock"]),
                         "challenges": {c: "on" for c in nxt["challenges"] if c in CHALLENGES},
                         "randomizer": self._randomizer(nxt["randomizer"]), "cheats": bool(nxt.get("cheats")),
                         "cheated": bool(nxt.get("cheats")), "deaths": 0, "played": 0.0,
                         "speedrun": speedrun.new() if timed else None, "mode": "normal" if self.normal else "enhanced"}
            if new:                                       # (the next adventure's choices are used: the menu shows them off again)
                settings["next"] = {"lock": False, "challenges": [], "randomizer": {}, "cheats": False, "speedrun": False}
            self.changed = True
        for k, v in self.data["difficulty"].items() if not self.normal else ():
            if k in settings["game"]:
                settings["game"][k] = v
        self.save()

    @staticmethod
    def _randomizer(chosen):
        """The next adventure's randomizer as it keeps it: its settings and a seed of its own (None: no randomizer)."""
        if not chosen or not chosen.get("on"):
            return None
        return {**{k: v for k, v in chosen.items() if k != "on"}, "seed": chosen.get("seed") or randomizer_module.new_seed()}

    def _path(self):
        return self.folder / f"{self.id}.json"

    def _read(self):
        if not self.id:
            return None
        try:
            data = json.loads(self._path().read_text("utf-8"))
        except (OSError, ValueError):
            return None
        if not isinstance(data, dict) or not isinstance(data.get("difficulty"), dict):
            return None
        data.setdefault("locked", False)
        data.setdefault("challenges", {})
        data.setdefault("randomizer", None)
        data.setdefault("cheated", False)
        data.setdefault("cheats", data["cheated"])          # (an older file: a cheat used, its page open)
        data.setdefault("deaths", 0)
        data.setdefault("played", 0.0)
        data.setdefault("speedrun", None)
        data.setdefault("mode", "enhanced")
        return data

    def save(self):
        if not (self.changed and self.id and self.data):
            return
        self.folder.mkdir(parents=True, exist_ok=True)
        temporary = self._path().with_suffix(".tmp")
        temporary.write_text(json.dumps(self.data, indent=1), "utf-8")
        paths.replace(temporary, self._path())
        self.changed = False

    # --- during the adventure ---
    def sync(self, settings, in_adventure):
        """After the settings changed: a locked difficulty comes back; otherwise the adventure keeps the new one. A cheat on
        (or the random encounters off: the cheats' page) marks the adventure for good (its achievements of the end are lost,
        the others give no points: progress.py)."""
        if not self.data or not in_adventure or self.normal:
            return
        game = settings["game"]
        if self.data["locked"]:
            for k, v in self.data["difficulty"].items():
                game[k] = v
        else:
            new = {k: game[k] for k in DIFFICULTY_KEYS}
            if new != self.data["difficulty"]:
                self.data["difficulty"] = new
                self.changed = True
        if cheating(settings):
            self.cheat()

    def cheat(self):
        """A cheat used in the adventure (one that lasts, or one done once: cheats.py): marked for good."""
        if self.data and not self.data["cheated"]:
            self.data["cheated"] = True
            self.changed = True

    def cheated(self):
        return bool(self.data and self.data["cheated"])

    def cheats_on(self):
        """The cheats turned on for the adventure (their page in the menu; never off again)."""
        return bool(self.data and self.data.get("cheats")) and not self.normal

    def enable_cheats(self):
        if self.data and not self.data.get("cheats") and not self.data["locked"]:
            self.data["cheats"] = True
            self.cheat()
            self.changed = True

    def tick(self, seconds):
        if self.data:
            self.data["played"] = self.data.get("played", 0.0) + seconds

    def died(self):
        if self.data:
            self.data["deaths"] = self.data.get("deaths", 0) + 1
            self.changed = True

    def abandon(self, challenge):
        """A challenge given up (it cannot be taken again in this adventure)."""
        if self.data and self.data["challenges"].get(challenge) == "on":
            self.data["challenges"][challenge] = "abandoned"
            self.changed = True
            self.save()

    def finished(self, level):
        if self.data:
            self.data["level_at_end"] = level
            self.changed = True
            self.save()

    # --- what it holds ---
    def locked(self):
        return bool(self.data and self.data["locked"]) and not self.normal

    def locked_difficulty(self):
        """The difficulty kept from the start (locked, never cheated), else None."""
        if not self.data or not self.data["locked"] or self.data["cheated"]:
            return None
        return self.data["difficulty"]

    def challenge_on(self, name):
        return bool(self.data and self.data["challenges"].get(name) == "on") and not self.normal

    def challenges(self):
        if not self.data or self.data["cheated"] or self.normal:
            return {}
        return dict(self.data["challenges"])

    def randomizer(self):
        return {} if self.normal else (self.data or {}).get("randomizer") or {}

    def randomizer_modes(self):
        """The randomizer modes this adventure played with (not cheated)."""
        if not self.data or self.data["cheated"] or self.normal:
            return set()
        return randomizer_module.modes(self.randomizer())

    def deaths(self):
        return (self.data or {}).get("deaths", 0) or (1 if (self.data or {}).get("cheated") else 0)

    def played(self):
        return (self.data or {}).get("played", 0.0) if not (self.data or {}).get("cheated") else float("inf")

    def level_at_end(self):
        return 0 if (self.data or {}).get("cheated") else (self.data or {}).get("level_at_end", 0)
