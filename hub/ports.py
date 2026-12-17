"""The settings of the PC ports, shown and changed from the hub's game sheet: display, sound and controls (Sylfried,
2026-11-30: the keys too), as their Esc menu has them, with the ports' own labels (their language files). The rest (the
game's rules: difficulty, randomizer, cheats) can change from one adventure to another: it stays in the games (Dragon
Warrior puts it back to its defaults at each new adventure log). The hub only writes the keys it shows; the port checks
every value when it starts.
"""
import ast, json, os, sys
from functools import lru_cache
from pathlib import Path

from translation import sources

ROOT = sources.ROOT
DQ456 = ROOT / "projects" / "dq456-portage"
DW = ROOT / "projects" / "dw-nes-portage"
RATES = [0.5, 0.75, 1.0, 1.25, 1.5]

# (section label key, [(setting key, label key, kind, values, value labels)]); kind: choice | slider (min, max) | toggle
COLOURS = ["none", "sepia", "gray", "vivid", "soft", "warm", "cool", "game_boy", "amber", "phosphor"]      # "Colors": the same list in both ports
# The two ports' lists in the order of their Esc menu, the same things in the same order (fullscreen, the port's own framing, brightness,
# colors, then its own rendering; the sound: on / off, the general volume, then the others).
DQ456_SETTINGS = [
    ("menu.display", [
        ("window_mode", "display.fullscreen", "toggle", [0, 1], ["common.no", "common.yes"]),
        ("brightness", "display.brightness", "slider", [0.5, 1.5], None),
        ("color_filter", "display.filter", "choice", COLOURS,
         ["display.original", "display.sepia", "display.black_white", "display.vivid_colors", "display.soft_colors", "display.warm", "display.cool",
          "display.game_boy", "display.amber_monitor", "display.green_monitor"]),
        ("sprite_mode", "display.shader", "choice", [0, 1, 4], ["common.none", "=EPX x8", "=Pixel perfect"]),
        ("msaa", "display.antialiasing", "choice", [0, 2, 4, 8], ["common.none", "=x2", "=x4", "=x8"]),
    ]),
    ("menu.sound", [
        ("master_volume", "sound.general", "slider", [0.0, 1.0], None),
        ("music_volume", "sound.music", "slider", [0.0, 1.0], None),
        ("sfx_volume", "sound.sound_effects", "slider", [0.0, 1.0], None),
    ])
]
DW_SETTINGS = [
    ("menu.display", [
        ("display.fullscreen", "display.fullscreen", "toggle", [False, True], ["common.no", "common.yes"]),
        ("display.picture", "display.picture", "choice", ["extended", "original"], ["display.picture_extended", "display.picture_original"]),
        ("display.aspect", "display.aspect", "choice", ["square", "tv"], ["display.aspect_square", "display.aspect_tv"]),
        ("display.palette", "display.palette", "choice", ["standard", "ntsc"], ["display.palette_standard", "display.palette_ntsc"]),
        ("display.brightness", "display.brightness", "slider", [0.5, 1.5], None),
        ("display.contrast", "display.contrast", "slider", [0.0, 1.0], None),
        ("display.colours", "display.colours", "choice", COLOURS, ["display.colours_" + x for x in COLOURS]),
        ("display.filter", "display.filter", "choice", ["nearest", "sharp", "smooth", "scanlines", "crt", "crt_curved", "composite", "lcd", "scale2x"],
         ["display.filter_" + x for x in ("nearest", "sharp", "smooth", "scanlines", "crt", "crt_curved", "composite", "lcd", "scale2x")]),
        ("display.text_speed", "display.text_speed", "choice", ["normal", "fast", "very_fast", "instant"],
         ["common.normal", "common.fast", "common.very_fast", "display.instant"]),
    ]),
    ("menu.sound", [
        ("sound.volume", "sound.general", "slider", [0, 100], None),
        *[(f"sound.{c}", f"sound.{c}", "slider", [0, 100], None) for c in ("pulse1", "pulse2", "triangle", "noise", "dmc")],      # (the console's five channels)
    ])
]
# Each volume's sound on or off, as the ports' Sound pages have it (Sylfried, 2026-11-30: a mute button beside each volume
# rather than a "Sound: Yes / No" line)
MUTES = {"master_volume": "sound", "music_volume": "music_enabled", "sfx_volume": "sfx_enabled", "sound.volume": "sound.enabled",
         **{f"sound.{c}": f"sound.{c}_enabled" for c in ("pulse1", "pulse2", "triangle", "noise", "dmc")}}
# set from elsewhere than the sheet's sections: the game mode (the Play tab's choice, Sylfried, 2026-12-01: hub/progress.py
# play_options; 2026-12-07: the speedrun an option of either mode, timing every new adventure), the mute buttons
DW_OTHERS = [("play.mode", "play.mode", "choice", ["enhanced", "normal"], None), ("play.speedrun", "play.speedrun", "toggle", [False, True], None)]
DQ456_OTHERS = {"play.mode": "play_mode", "play.speedrun": "play_speedrun"}      # (the dq456 port's names of the Play tab's choices: its settings.py)
MUTE_ITEMS = [(m, m, "toggle", [False, True], None) for m in MUTES.values()]
DQ456_DEFAULTS = {"window_mode": 0, "sprite_mode": 0, "msaa": 4, "brightness": 1.0, "color_filter": "none", "sound": True, "master_volume": 1.0, "music_volume": 1.0,
                  "sfx_volume": 1.0, "battle_speed": 0.0, "music_enabled": True, "sfx_enabled": True}
DW_DEFAULTS = {"display": {"picture": "extended", "filter": "nearest", "palette": "standard", "brightness": 1.0, "colours": "none", "fullscreen": False,
                           "aspect": "square", "contrast": 0.0, "text_speed": "normal"},
               "sound": {"enabled": True, "volume": 80, "pulse1": 100, "pulse2": 100, "triangle": 100, "noise": 100, "dmc": 100,
                         **{f"{c}_enabled": True for c in ("pulse1", "pulse2", "triangle", "noise", "dmc")}}, "speed": {"accelerator": 4, "battle": 1},
               "game": {"encounters": True, "encounter_rate": 1.0, "exp_rate": 1.0, "gold_rate": 1.0, "level_up_heal": False}}
# Their Controls pages (the keys' lines in their sections, a key moving from the action that had it, as in the ports); Dragon
# Warrior's speeds with them (its settings: speed.accelerator, speed.battle)
DW_CONTROLS = [("controls.movement", ["up", "down", "left", "right"]), ("controls.speeds", ["fast"]),
               ("controls.game_actions", ["a", "b", "start", "select"]), ("controls.other", ["special"])]
DW_SPEEDS = [("speed.accelerator", "controls.accelerator", "choice", [2, 3, 4, 6, 8], [f"=x{v}" for v in (2, 3, 4, 6, 8)]),
             ("speed.battle", "controls.battle_speed", "choice", [1, 2, 3], ["common.normal", "common.fast", "common.very_fast"])]
DW_SLOTS = 3                       # (a key action: up to three keys in the hub; the port takes any number)
DQ456_KEYS = DQ456 / "dq456_pc" / "persistence" / "settings.py"         # (its keys' defaults, actions, names: read from it)
DQ456_CONTROLS = [("controls.movement", ["up", "down", "left", "right"]), ("controls.camera", ["cam_left", "cam_right"]),
                  ("controls.speeds", ["accel", "battle_speed"]), ("controls.game_actions", ["A", "menu", "B", "map", "chat", "extra"]),
                  ("controls.other", ["modifier", "info"])]


def _port(game):
    if game.startswith("mobile/"):
        return "dq456", DQ456_SETTINGS, DQ456 / "data" / "settings" / "settings.json", DQ456 / "dq456_pc" / "languages" / game.split("/")[1]   # (each game its own texts)
    if game in ("nes/dq1", "famicom/dq1"):                    # (the same port, its settings for both)
        return "dw", DW_SETTINGS, DW / "data" / "settings.json", DW / "languages"
    raise ValueError(f"{game}: no port")


def _labels(folder, code):
    """{key: text} of a port's language file (DQ IV-VI: "entries"; Dragon Warrior: "menus")."""
    out = {}
    for c in ("en-us", code):
        try:
            d = json.loads((folder / f"{c}.json").read_text("utf-8"))
        except (OSError, ValueError):
            continue
        for e in d.get("entries", []) + d.get("menus", []):
            if e.get("text") or e.get("en"):
                out[e["key"]] = e.get("text") or e.get("en")
    return out


def _dumps(doc):
    """A port's language file as its port writes it: its fields, then its list (entries, menus, game) one text a line."""
    lines, items = ["{"], list(doc.items())
    for i, (k, v) in enumerate(items):
        end = "," if i < len(items) - 1 else ""
        if isinstance(v, list):
            rows = [f"  {json.dumps(e, ensure_ascii=False)}," for e in v]
            if rows:
                rows[-1] = rows[-1].rstrip(",")
            lines += [f' "{k}": ['] + rows + [f" ]{end}"]
        else:
            lines.append(f' "{k}": {json.dumps(v, ensure_ascii=False)}{end}')
    return "\n".join(lines + ["}", ""])


def edit_labels(game, code):
    """{key: text} of a port's own texts in a language that has its file (the hub's edit mode: what its pages show of the
    port, its settings' labels, its achievements); {} otherwise."""
    try:
        kind, _, _, folder = _port(game)
    except ValueError:
        return {}
    d = _read(folder / f"{code}.json")
    return {e["key"]: e.get("text") or e.get("en") for e in d.get("entries", []) + d.get("menus", []) if e.get("text") or e.get("en")}


def set_label(game, code, key, text):
    """A port's text `key` in language `code` becomes `text` (its file written as the port writes it). -> text"""
    kind, _, _, folder = _port(game)
    path = folder / f"{code}.json"
    d = json.loads(path.read_text("utf-8"))
    for e in d.get("entries", []) + d.get("menus", []):
        if e.get("key") == key:
            e["text"] = text
            break
    else:
        raise KeyError(key)
    path.write_text(_dumps(d), "utf-8")
    return text


def _get(d, key):
    for part in key.split("."):
        if not isinstance(d, dict) or part not in d:
            return None
        d = d[part]
    return d


def _read(path):
    try:
        return json.loads(Path(path).read_text("utf-8"))
    except (OSError, ValueError):
        return {}


def settings(game, language="fr-fr", schema=None):
    """[{label, items: [{key, label, kind, values, names, value, mute: {key, on} of a volume}]}] of the port of a game (`schema`:
    other lines than its Display and Sound pages, as they are listed)."""
    kind, own, path, langs = _port(game)
    labels = _labels(langs, language)
    current = _read(path)
    defaults = DQ456_DEFAULTS if kind == "dq456" else DW_DEFAULTS
    name = lambda k: k[1:] if k.startswith("=") else labels.get(k, k)            # noqa: E731
    out = []
    for section, items in schema or own:
        rows = []
        for key, label, kd, values, names in items:
            def value(k):
                v = current.get(k) if kind == "dq456" else _get(current, k)
                return (defaults.get(k) if kind == "dq456" else _get(defaults, k)) if v is None else v
            row = {"key": key, "label": name(label), "kind": kd, "values": values, "names": [name(n) for n in names] if names else None, "value": value(key)}
            if key in MUTES:
                row["mute"] = {"key": MUTES[key], "on": value(MUTES[key]) is not False}
            rows.append(row)
        out.append({"label": name(section), "items": rows})
    return {"sections": out, "file": str(path)}


def set_setting(game, key, value):
    """Writes one setting into the port's file (the others kept as they are)."""
    kind, schema, path, _ = _port(game)
    item = (next((i for _, items in schema for i in items if i[0] == key), None)
            or next((i for i in DW_OTHERS + DW_SPEEDS if i[0] == key and kind == "dw"), None)
            or next((i for i in DW_OTHERS if i[0] == key and kind == "dq456"), None)          # (the Play tab's: DQ456_OTHERS)
            or next((i for i in MUTE_ITEMS if i[0] == key and (i[0].startswith("sound.") == (kind == "dw"))), None))
    if item is None:
        raise ValueError(f"{key}: not a setting the hub changes")
    _, _, kd, values, _ = item
    if kd == "slider":
        value = min(max(float(value), values[0]), values[1])
        if isinstance(values[0], int):
            value = int(round(value))
    elif value not in values:
        raise ValueError(f"{key}: {value!r} is not one of {values}")
    else:
        value = values[values.index(value)]                 # the type of the schema (0 from the page -> 0.0)
    d = _read(path)
    if kind == "dq456":
        d[DQ456_OTHERS.get(key, key)] = value
    else:
        section, name = key.split(".")
        d.setdefault(section, {})[name] = value
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    tmp = Path(str(path) + ".tmp")
    tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1), "utf-8")
    os.replace(tmp, path)
    return value


# --- the keys (the game sheet's Controls tab) ---
@lru_cache(maxsize=1)
def _dq456_keys():
    """The DQ IV-VI port's keys as its settings module has them: its defaults for the keyboard's layout (AZERTY: Z Q S D),
    its actions, its reserved keys, its keys' names. Read from its source (it imports pyglet, which the hub has not)."""
    tree = ast.parse(DQ456_KEYS.read_text("utf-8"))
    wanted = {"DEFAULT_KEYS", "PHYSICAL_KEYS", "ACTIONS", "RESERVED", "NAMES", "windows_letter", "layout_keys"}
    body = [n for n in tree.body if (isinstance(n, ast.Assign) and any(getattr(t, "id", None) in wanted for t in n.targets))
            or (isinstance(n, ast.FunctionDef) and n.name in wanted) or (isinstance(n, ast.Expr) and "DEFAULT_KEYS.update" in ast.unparse(n))]
    names = {"N_": lambda x: x, "sys": sys}
    exec(compile(ast.Module(body=body, type_ignores=[]), "dq456_pc/persistence/settings.py", "exec"), names)
    return names


def _dw_keys():
    sources.dw_port()
    from dw_pc import menu, settings
    return menu, settings


def _keys_of(kind, path):
    """{action: [keys]} of a port's file, its defaults where it has none."""
    current = _read(path).get("keys")
    current = current if isinstance(current, dict) else {}
    defaults = _dq456_keys()["DEFAULT_KEYS"] if kind == "dq456" else _dw_keys()[1].DEFAULTS["keys"]
    return {a: list(current[a]) if isinstance(current.get(a), list) else list(d) for a, d in defaults.items()}


def controls(game, language="fr-fr"):
    """The keys of a game's port, as its Controls page: {sections: [{label, actions: [{id, label, keys: [name or None a slot]}],
    speeds: [rows as settings() gives them]}], names: {key: as shown}, labels: {press, reset, remove}}."""
    kind, _, path, folder = _port(game)
    labels, keys = _labels(folder, language), _keys_of(kind, path)
    text = lambda k: labels.get(k, k)                                              # noqa: E731
    if kind == "dq456":
        d = _dq456_keys()
        action_label = dict(d["ACTIONS"])
        layout = [(s, [a for a in acts if a != "extra" or game == "mobile/dq6"]) for s, acts in DQ456_CONTROLS]   # (DQ VI's vehicle)
        name = lambda k: text(d["NAMES"].get(k, text("keys.numpad_prefix") + k[4:] if k.startswith("NUM_") else k[1:] if k[:1] == "_" else k))  # noqa: E731
        slots = 2
    else:
        menu, _ = _dw_keys()
        action_label = {a: f"controls.{a}" for a in keys}
        layout, slots = DW_CONTROLS, DW_SLOTS
        name = lambda k: menu.key_name(k, text)                                    # noqa: E731
    speeds = settings(game, language, [("controls.speeds", DW_SPEEDS)])["sections"][0]["items"] if kind == "dw" else []
    out = []
    for section, actions in layout:
        rows = [{"id": a, "label": text(action_label[a]), "keys": (keys[a] + [None] * slots)[:slots]} for a in actions]
        out.append({"label": text(section), "actions": rows, "speeds": speeds if section == "controls.speeds" else []})
    shown = {k for ks in keys.values() for k in ks if k}
    return {"sections": out, "names": {k: name(k) for k in shown}, "slots": slots,
            "labels": {"press": text("controls.press" if kind == "dw" else "controls.press_key"),          # (DQ IV-VI: "%s", the action)
                       "reset": text("controls.reset" if kind == "dw" else "controls.restore_default_keys")}}


def _write_keys(path, keys):
    d = _read(path)
    d["keys"] = keys
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    tmp = Path(str(path) + ".tmp")
    tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1), "utf-8")
    os.replace(tmp, path)


def set_key(game, action, slot, key=None, language="fr-fr"):
    """Key `key` (a pyglet name; None: none) in slot `slot` of `action`; it leaves the action that had it (as the ports do).
    -> controls()."""
    kind, _, path, _ = _port(game)
    keys, slots = _keys_of(kind, path), 2 if kind == "dq456" else DW_SLOTS
    reserved = _dq456_keys()["RESERVED"] if kind == "dq456" else _dw_keys()[1].RESERVED_KEYS
    if action not in keys or not 0 <= int(slot) < slots:
        raise ValueError(f"{action} {slot}: not a key of this port")
    if key is not None and (not isinstance(key, str) or key in reserved):
        raise ValueError(f"{key}: a key the game keeps for itself")
    for other, ks in keys.items():
        keys[other] = [None if k == key and key is not None and (other, i) != (action, int(slot)) else k for i, k in enumerate(ks)]
    row = (keys[action] + [None] * slots)[:slots]
    row[int(slot)] = key
    keys[action] = row
    if kind == "dw":                                       # (Dragon Warrior: a list of keys, none empty)
        keys = {a: [k for k in ks if k] for a, ks in keys.items()}
    _write_keys(path, keys)
    return controls(game, language)


def reset_keys(game, language="fr-fr"):
    """The port's keys back to its defaults. -> controls()."""
    kind, _, path, _ = _port(game)
    _write_keys(path, {a: list(k) for a, k in (_dq456_keys()["DEFAULT_KEYS"] if kind == "dq456" else _dw_keys()[1].DEFAULTS["keys"]).items()})
    return controls(game, language)
