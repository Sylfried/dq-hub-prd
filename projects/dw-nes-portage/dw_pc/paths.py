"""Every folder and file the port reads or writes. Everything that belongs to the player stays in `data` (or the folder named by DW_DATA)."""

import os
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = Path(os.environ.get("DW_DATA") or ROOT / "data")
ROM_DIR = DATA / "rom"
SAVES = DATA / "saves"
PROGRESS = DATA / "progress.json"      # what the player has seen of the game (progress.py)
PROGRESS_JA = DATA / "progress-ja.json"   # the same of the Japanese version (a game of its own)
PLAY_TIME = DATA / "play_time.json"    # the port's running time, all sessions (progress.PlayTime; the hub's Play tab)
PLAY_TIME_JA = DATA / "play_time-ja.json"
ROM_SUFFIXES = (".nes", ".zip")


def find_rom(argument=None):
    """The ROM to play: the path given on the command line, else DW_ROM, else the first .nes / .zip of data/rom, else of the project folder.
    None when there is none."""
    for given in (argument, os.environ.get("DW_ROM")):
        if given:
            return Path(given)
    for folder in (ROM_DIR, ROOT):
        if folder.is_dir():
            found = sorted(p for p in folder.iterdir() if p.is_file() and p.suffix.lower() in ROM_SUFFIXES)
            if found:
                return found[0]
    return None


def companion(rom_path, versions):
    """Another version of the game: DW_US_ROM (the hub gives it), else the first ROM of the folder of `rom_path`, then of
    data/rom, whose version is one of `versions` (names of rom.KNOWN); None when there is none."""
    from . import rom
    given = os.environ.get("DW_US_ROM")
    if given and Path(given).is_file():
        return Path(given)
    for folder in (Path(rom_path).parent, ROM_DIR):
        if not folder.is_dir():
            continue
        for path in sorted(p for p in folder.iterdir() if p.is_file() and p.suffix.lower() in ROM_SUFFIXES):
            try:
                if rom.load(path).version in versions:
                    return path
            except (OSError, ValueError):
                continue
    return None


def battery_file(rom_path, mode="enhanced"):
    """The battery save of a ROM: data/saves/<ROM name>.sav, the format of the usual emulators (the 8 KB of the cartridge's RAM);
    each game mode its own: the enhanced game's there, the others' in data/saves/<mode>/."""
    return (SAVES if mode == "enhanced" else SAVES / mode) / (Path(rom_path).stem + ".sav")


def replace(temporary, target, tries=20, wait=0.05):
    """os.replace(temporary, target), tried again for a moment when Windows refuses it (PermissionError: the target open
    elsewhere at that instant, the hub reading it, an antivirus...; the game stopped on it after a
    while). The last refusal is raised."""
    for n in range(tries):
        try:
            os.replace(temporary, target)
            return
        except PermissionError:
            if n == tries - 1:
                raise
            time.sleep(wait)
