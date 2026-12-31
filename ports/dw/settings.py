"""The port's settings (data/settings.json): display, window size, sound, game rules, controls, language. Missing or invalid values
take their default. They are the port's own, kept from one session to the next: savestates and adventure logs never hold them."""

import copy
import json

from . import paths

KEY_ACTIONS = ("up", "down", "left", "right", "a", "b", "start", "select", "fast", "special")      # special: with a digit, loads a savestate (dq456's "Special key")
RATES = (0.5, 0.75, 1.0, 1.25, 1.5)            # game rules: much less, less, normal (the game's), more, much more
DIFFICULTIES = (0, 1, 2, 3, 4, 5)              # as the dq456 port: Dragon Egg (the easiest) ... 2 Dragon (the game) ... 4 Dragon God, 5 Custom
DIFFICULTY_CUSTOM = 5
RATE_KEYS = ("exp_rate", "gold_rate", "party_damage_rate", "enemy_damage_rate", "encounter_rate")
EASIER_WHEN_HIGHER = ("exp_rate", "gold_rate", "enemy_damage_rate")
RESERVED_KEYS = ("ESCAPE", "F11", *(f"_{n}" for n in range(1, 10)), *(f"NUM_{n}" for n in range(1, 10)))   # the port's own keys (digits: savestates)

DEFAULTS = {
    "language": "auto",                         # "auto" (the computer's language) or a language code (en-us, fr-fr)
    "display": {"picture": "extended", "zoom": 1.0, "aspect": "square", "filter": "nearest", "palette": "standard", "brightness": 1.0, "contrast": 0.0,
                "colours": "none", "fullscreen": False, "text_speed": "normal", "speedrun_timer": True},
    "window": {"width": 1280, "height": 720, "place": []},   # size and place ([x, y]) of the window (not in full screen), kept when it closes
    "sound": {"enabled": True, "volume": 80,                 # General: on / off and its volume (%); then each channel of the console (%), and on / off
              "pulse1": 100, "pulse2": 100, "triangle": 100, "noise": 100, "dmc": 100,
              "pulse1_enabled": True, "pulse2_enabled": True, "triangle_enabled": True, "noise_enabled": True, "dmc_enabled": True},
    "speed": {"accelerator": 4, "battle": 1},     # battle: the battles faster (1: as the game; game.py)
    "game": {"encounters": True, "encounter_rate": 1.0, "exp_rate": 1.0, "gold_rate": 1.0, "level_up_heal": False,      # rules.py
             "battle_end_heal": False, "show_effect": False, "show_state": False, "show_hp": False, "difficulty": 2,      # (show_*: marks.py)
             "party_damage_rate": 1.0, "enemy_damage_rate": 1.0},
    # cheats that last (rules.py; those done once are actions of the menu, cheats.py); any on: the adventure is marked cheated
    "cheats": {"infinite_hp": False, "infinite_mp": False, "always_excellent": False, "one_shot": False, "enemies_frozen": False,
               "immune": False, "keep_gold": False},
    # the next adventure (a new quest): the difficulty locked until its end, its challenges, its randomizer, its cheats turned on,
    # timed (speedrun.py; a challenge: the Challenges page's Speedrun line;
    # the speedrun option of the Play tab times every new adventure)
    "next": {"lock": False, "challenges": [], "randomizer": {}, "cheats": False, "speedrun": False},
    # how the game is played (the hub's Play tab): enhanced, with everything the port adds, or normal, the
    # game as the NES plays it (NORMAL); speedrun (an option of either, no longer a mode of its own):
    # every new adventure timed
    "play": {"mode": "enhanced", "speedrun": False},
    "keys": {
        "up": ["UP", "W", "Z"], "down": ["DOWN", "S"], "left": ["LEFT", "A", "Q"], "right": ["RIGHT", "D"],
        "a": ["SPACE"], "b": ["BACKSPACE"], "start": ["RETURN", "ENTER"], "select": ["TAB"], "fast": ["LSHIFT", "RSHIFT"], "special": ["LCTRL", "RCTRL"],
    },
}
CHANNELS = ("pulse1", "pulse2", "triangle", "noise", "dmc")      # the console's five sound channels (apu.py), in its order, all offered (requested), used or not
RANGES = {                                                    # settings set on a slider (as in dq456): (lowest, highest)
    ("display", "zoom"): (0.5, 2.0),                          # wide.py
    ("display", "brightness"): (0.5, 1.5),                    # colours.py
    ("display", "contrast"): (0.0, 1.0),
}
CHOICES = {
    ("display", "picture"): ("extended", "original"),   # extended: the map all around, the whole window; original: the NES picture
    ("display", "aspect"): ("square", "tv"),
    ("display", "filter"): ("nearest", "sharp", "smooth", "scanlines", "crt", "crt_curved", "composite", "lcd", "scale2x"),   # screen.py
    ("display", "palette"): ("standard", "ntsc"),
    ("display", "colours"): ("none", "sepia", "gray", "vivid", "soft", "warm", "cool", "game_boy", "amber", "phosphor"),
    ("speed", "accelerator"): (2, 3, 4, 6, 8),
    ("speed", "battle"): (1, 2, 3),                     # Normal, Fast, Very fast (the dq456 port's names; its Manual: none here)
    ("display", "text_speed"): ("normal", "fast", "very_fast", "instant"),     # normal: the game's message speed (game.py)
    ("game", "encounter_rate"): RATES,
    ("game", "exp_rate"): RATES,
    ("game", "gold_rate"): RATES,
    ("game", "party_damage_rate"): RATES,
    ("game", "enemy_damage_rate"): RATES,
    ("game", "difficulty"): DIFFICULTIES,
    ("play", "mode"): ("enhanced", "normal"),
}
# each game mode, timed or not, its own saves (4 folders; saves_mode): the enhanced game's where they
# always were, the others' in folders of their own (paths.battery_file, savestates.logs_file)
MODES = ("enhanced", "normal", "enhanced_speedrun", "normal_speedrun")
# The normal game (nothing at all, as on a NES; only its texts in the language chosen): its
# picture as the console makes it (4:3, pixels 8:7), the game's own rules and speeds; what the enhanced game set kept aside
# (`_kept`), written back as it was (save).
NORMAL_DISPLAY = {"picture": "original", "zoom": 1.0, "aspect": "tv", "filter": "nearest", "palette": "standard", "brightness": 1.0, "contrast": 0.0,
                  "colours": "none", "text_speed": "normal"}
NORMAL_SECTIONS = ("display", "game", "cheats", "speed", "next")


def normal(settings):
    return settings.get("play", {}).get("mode") == "normal"


def saves_mode(settings):
    """The game mode whose saves are played: the mode, "_speedrun" after it when timed (MODES)."""
    play = settings.get("play", {})
    return play.get("mode", "enhanced") + ("_speedrun" if play.get("speedrun") else "")


def _as_normal(settings):
    settings["_kept"] = {k: copy.deepcopy(settings[k]) for k in NORMAL_SECTIONS}
    settings["display"].update(NORMAL_DISPLAY)
    for k in ("game", "cheats", "speed"):
        settings[k] = copy.deepcopy(DEFAULTS[k])
    settings["next"] = copy.deepcopy(DEFAULTS["next"])
    return settings


def difficulty_rates(level):
    """The notched settings a difficulty level sets (the dq456 port's): the easier, the more experience, gold and damage on the
    enemies, the less damage on the hero and the fewer random encounters."""
    return {k: RATES[4 - level] if k in EASIER_WHEN_HIGHER else RATES[level] for k in RATE_KEYS}


def file():
    return paths.DATA / "settings" / "dw.json"


def _valid(section, name, value, default):
    if (section, name) in CHOICES:
        return value in CHOICES[(section, name)]
    if section == "keys":
        return isinstance(value, list) and all(isinstance(k, str) and k not in RESERVED_KEYS for k in value)
    if isinstance(default, bool):
        return isinstance(value, bool)
    if (section, name) in RANGES:
        low, high = RANGES[(section, name)]
        return isinstance(value, (int, float)) and not isinstance(value, bool) and low <= value <= high
    if section == "sound":                                    # (volumes, %)
        return isinstance(value, int) and not isinstance(value, bool) and 0 <= value <= 100
    if (section, name) == ("window", "place"):                # (none, or [x, y] on the desktop: a monitor left of the main one is negative)
        return isinstance(value, list) and (not value or (len(value) == 2 and all(type(v) is int and abs(v) <= 65536 for v in value)))
    if section == "window":
        return isinstance(value, int) and 200 <= value <= 16384
    return isinstance(value, type(default))


def load():
    settings = copy.deepcopy(DEFAULTS)
    try:
        stored = json.loads(file().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return settings
    if isinstance(stored.get("language"), str):
        settings["language"] = stored["language"]
    play = stored.get("play")
    if isinstance(play, dict) and play.get("mode") == "speedrun":        # (an older setting, the speedrun mode: the normal game, timed)
        stored = {**stored, "play": {**play, "mode": "normal", "speedrun": True}}
    for section, values in DEFAULTS.items():
        if isinstance(values, dict) and isinstance(stored.get(section), dict):
            for name, default in values.items():
                value = stored[section].get(name, default)
                if _valid(section, name, value, default):
                    settings[section][name] = value
    return _as_normal(settings) if normal(settings) else settings


def save(settings):
    kept = settings.get("_kept")
    if kept:                       # (the normal game: the enhanced one's settings written as they were, but the full screen
        out = {k: v for k, v in settings.items() if not k.startswith("_")}         # that the normal game changes too)
        out.update(kept)
        out["display"] = dict(kept["display"], fullscreen=settings["display"]["fullscreen"])
        settings = out
    path = file()
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(settings, indent=1, ensure_ascii=False), encoding="utf-8")
    paths.replace(temporary, path)


def bind_key(settings, action, key_name):
    """Give `key_name` to `action` alone (it leaves the other actions). False for the port's own keys."""
    if key_name in RESERVED_KEYS:
        return False
    for other in KEY_ACTIONS:
        settings["keys"][other] = [k for k in settings["keys"][other] if k != key_name]
    settings["keys"][action] = [key_name]
    return True


def reset_keys(settings):
    settings["keys"] = copy.deepcopy(DEFAULTS["keys"])


def new_adventure(settings):
    """A new adventure log: every setting the hub does not keep back to its default: the game's rules
    (difficulty, random encounters), the cheats, the next adventure's choices (its timer too: a challenge).
    The display, the sound, the controls and speeds, the language stay (the hub's game sheet)."""
    for section in ("game", "cheats", "next"):
        settings[section] = copy.deepcopy(DEFAULTS[section])
