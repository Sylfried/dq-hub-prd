"""Texts changed where they show (as the hub's edit mode): F4 switches the edit mode, without a notice; on, a click on a
line of the port's menu, or on the game's dialog window in a game (the message being written), opens its text in the language
shown (menu.TextEdit); its change is written at once in `languages/<code>.json` (its "menus", or its "game": the game's texts)
and shows at once. The game's texts in English are the ROM's own: not changed here. Inside the hub's repository, the hub's
language pack of the game follows (`python -m translation.legacy import`, the way back from the port's files).
"""

import json
import subprocess
import sys
from pathlib import Path

from . import language

FOLDER = language.FOLDER
HUB = Path(__file__).resolve().parents[3]          # (the hub's repository, when the port is one of its projects)


def dumps(document):
    """A language file as the port writes it: its name and help, then its lists one entry a line."""
    lines, items = ["{"], list(document.items())
    for i, (key, value) in enumerate(items):
        end = "," if i < len(items) - 1 else ""
        if isinstance(value, list):
            rows = [f"  {json.dumps(e, ensure_ascii=False)}," for e in value]
            if rows:
                rows[-1] = rows[-1].rstrip(",")
            lines += [f' "{key}": ['] + rows + [f" ]{end}"]
        else:
            lines.append(f' "{key}": {json.dumps(value, ensure_ascii=False)}{end}')
    return "\n".join(lines + ["}", ""])


def text(code, section, key):
    """The text of `key` in a language's file ("menus" or "game"), or None."""
    try:
        document = json.loads((FOLDER / f"{code}.json").read_text("utf-8"))
    except (OSError, ValueError):
        return None
    entry = next((e for e in document.get(section, ()) if e.get("key") == key), None)
    return entry.get("text") if entry else None


def editable(code, section):
    """The language's file has that part (English has no "game": the ROM's own texts)."""
    try:
        return section in json.loads((FOLDER / f"{code}.json").read_text("utf-8"))
    except (OSError, ValueError):
        return False


def write(code, section, key, value):
    """`key` of the language's "menus" or "game" becomes `value` (a game's text not there yet: added)."""
    path = FOLDER / f"{code}.json"
    document = json.loads(path.read_text("utf-8"))
    entries = document.setdefault(section, [])
    entry = next((e for e in entries if e.get("key") == key), None)
    if entry is None:
        if section != "game":
            raise KeyError(key)
        entries.append({"key": key, "text": value})
    else:
        entry["text"] = value
    temporary = path.with_suffix(".tmp")
    temporary.write_text(dumps(document), "utf-8")
    temporary.replace(path)


def follow_pack():
    """The hub's pack of the game made again from the port's files (the hub's repository only; in the background)."""
    if (HUB / "translation" / "legacy.py").is_file():
        try:
            subprocess.Popen([sys.executable, "-m", "translation.legacy", "import"], cwd=str(HUB), stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except OSError:
            pass
