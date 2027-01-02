"""The original menu windows of the game, read once from the player's APK files into the game's cache (paths.py): ui_layout.json. The structure of the game's code is read first
(dump_il2cpp.py: Il2CppDumper downloaded the first time, internet needed once), then the windows built from it (ui_il2cpp/generate_ui.py, a few minutes). Without internet the game
starts with plain menus and it is tried again at the next start. text_places.json: where the menus show each text, and the room it has there, for the hub's translator and the patch
(tools/dq456/text_rooms.py)."""
import json
import os
import subprocess
import sys

from ports.dq456 import paths as CH

HERE = os.path.dirname(os.path.abspath(__file__))
GEN = {'dq6': 5}                       # (a layout made by an older version is made again: header.py GENERATION; the last number for every game: 4)


def _run(*script):
    """One of the scripts of this folder, in a process of its own; its lines go to the game's. -> it succeeded"""
    return subprocess.run([sys.executable, os.path.join(HERE, *script)], cwd=CH.ROOT, env=dict(os.environ, DQ_GAME=CH.FOLDERS.game), stdin=subprocess.DEVNULL).returncode == 0


def _current(path):
    try:
        with open(path, encoding='utf-8') as f: d = json.load(f)
        return 'message' in d and d['header'].get('gen', 0) >= GEN.get(CH.FOLDERS.game, 4)
    except (OSError, ValueError, KeyError, AttributeError): return False


def prepare():
    cache = CH.FOLDERS.cache; layout = os.path.join(cache, 'ui_layout.json')
    if not _current(layout):
        if os.path.exists(layout): os.remove(layout)
        if not os.path.exists(os.path.join(cache, 'il2cpp', 'dump.cs')):
            print('Reading the structure of the game code (once, 1 to 3 minutes)...', flush=True)
            _run('dump_il2cpp.py')
        if os.path.exists(os.path.join(cache, 'il2cpp', 'dump.cs')):
            print('Reading the original window layout (once, a few minutes)...', flush=True)
            if not _run('ui_il2cpp', 'generate_ui.py'): print('Not read (details in %s): plain menus this time.' % os.path.join(cache, 'ui_generation.log'), flush=True)
        else: print('The structure of the game code could not be read (no internet?): plain menus this time.', flush=True)
