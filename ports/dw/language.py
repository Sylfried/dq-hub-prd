"""The port's own texts (menus, messages), in the language of the settings; the game's texts come from the ROM.

One file per language in `languages/<code>.json` (with the game's texts, `ports/dw/translation.py`): its name, then in "menus" one
entry per text of the port, `{"key": ..., "en": English reference, "text": text in this language}` (the format of dq456). An empty text, or one whose %d / %s codes differ from the
English ones, shows the English text. `tr(key)` returns the text of a key; anything that is not a known key is returned unchanged.
A game's thing named in a text is marked with its reference, {item.06|Erdrick's Sword}: the port shows its words, the hub the
name the game played gives it (Dragon Quest's own, hub/bonus.py).
"""

import json
import os
import re
import sys
from pathlib import Path

FOLDER = Path(__file__).resolve().parent / "languages"
REFERENCE = "en-us"
JAPANESE = "ja-jp"     # the Japanese version's language, its only one; never Dragon Warrior's
CODES = re.compile(r"%[-+ #0]*\d*(?:\.\d+)?[sdif%]")
NAMED = re.compile(r"\{[a-z_]+(?:\.\w+)+\|([^{}]*)\}")

_texts = {}            # key -> text of the current language
_english = {}
_current = REFERENCE
_only = None           # the language of a version that has one only (only())


def only(code):
    """The version played has one language, `code` (the Japanese version: JAPANESE), whatever the settings; None: the
    settings' language."""
    global _only
    _only = code


def available():
    """{code: the language's own name}, English first: the languages of the version played (the Japanese: its own alone)."""
    names = {}
    for path in sorted(FOLDER.glob("*.json"), key=lambda p: (p.stem != REFERENCE, p.stem)):
        if (path.stem != _only) if _only else (path.stem == JAPANESE):
            continue
        try:
            names[path.stem] = json.loads(path.read_text(encoding="utf-8"))["name"]
        except (OSError, ValueError, KeyError):
            pass
    return names


def _read(code):
    data = json.loads((FOLDER / f"{code}.json").read_text(encoding="utf-8"))
    return data["menus"]


def system_language():
    """The computer's language as a code of the port, or English."""
    primary = None
    if sys.platform == "win32":
        try:
            import ctypes
            primary = {0x0C: "fr", 0x09: "en"}.get(ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3FF)
        except Exception:
            primary = None
    if primary is None:
        value = (os.environ.get("LC_ALL") or os.environ.get("LC_MESSAGES") or os.environ.get("LANG") or "").lower()
        primary = value[:2] if value[:2].isalpha() else None
    for code in available():
        if primary and code.startswith(primary):
            return code
    return REFERENCE


def choose(setting):
    """Load the language of the setting ("auto" or a code; the version's own when it has one only); returns the code in use."""
    global _texts, _english, _current
    code = _only or (system_language() if setting == "auto" else setting)
    if code not in available():
        code = REFERENCE
    english = {entry["key"]: entry["en"] for entry in _read(REFERENCE)}
    texts = dict(english)
    if code != REFERENCE:
        for entry in _read(code):
            text = entry.get("text") or ""
            reference = english.get(entry["key"])
            if text and reference is not None and CODES.findall(text) == CODES.findall(reference):
                texts[entry["key"]] = text
    _english, _texts, _current = english, texts, code
    return code


def current():
    return _current


def tr(key):
    if not _texts:
        choose("auto")
    text = _texts.get(key, key)
    return NAMED.sub(r"\1", text) if "|" in text else text


def text(value):
    """A text given as its key, or as a function that makes it (a title with a number in it)."""
    return value() if callable(value) else tr(value)


def words(text):
    """The words of a text, to break its lines (French: a sign after its space stays with its word)."""
    return re.split(r" (?<!« )(?![:;!?»]+(?: |$))", text)
