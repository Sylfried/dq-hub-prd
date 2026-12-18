"""Every folder and file the port reads or writes, all in the hub's data folder (data/; DQ_DATA: another one, for the tests):

    games/nes/dq1/, games/famicom/dq1/    the ROM of Dragon Warrior, of Dragon Quest
    saves/nes/dq1/, saves/famicom/dq1/    each game's battery save (<ROM name>.sav, the other game modes' in <mode>/), its savestates
                                          and adventures (savestates/<ROM name>/), what the player has seen of it (progress.json),
                                          the port's running time (play_time.json)
    settings/dw.json                      the port's settings, shared by the two games
"""

import os
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = Path(os.environ.get("DQ_DATA") or ROOT / "data")
US, JAPANESE = "nes/dq1", "famicom/dq1"
GAME = US                              # the game played (__main__.py)
ROM_SUFFIXES = (".nes", ".zip")


def saves():
    """The folder of what the game played keeps."""
    return DATA / "saves" / GAME


def find_rom(argument=None):
    """The ROM to play: the path given on the command line, else DW_ROM, else the first one of the hub's Dragon Warrior, then of
    its Dragon Quest. None when there is none."""
    for given in (argument, os.environ.get("DW_ROM")):
        if given:
            return Path(given)
    return next((p for game in (US, JAPANESE) for p in _roms(DATA / "games" / game)), None)


def _roms(folder):
    return sorted(p for p in folder.iterdir() if p.is_file() and p.suffix.lower() in ROM_SUFFIXES) if folder.is_dir() else []


def companion(rom_path, versions):
    """Another version of the game: DW_US_ROM (the hub gives it), else the first ROM of the folder of `rom_path`, then of
    the hub's Dragon Warrior, whose version is one of `versions` (names of rom.KNOWN); None when there is none."""
    from . import rom
    given = os.environ.get("DW_US_ROM")
    if given and Path(given).is_file():
        return Path(given)
    for folder in (Path(rom_path).parent, DATA / "games" / US):
        for path in _roms(folder):
            try:
                if rom.load(path).version in versions:
                    return path
            except (OSError, ValueError):
                continue
    return None


def battery_file(rom_path, mode="enhanced"):
    """The battery save of a ROM: <saves>/<ROM name>.sav, the format of the usual emulators (the 8 KB of the cartridge's RAM);
    each game mode its own: the enhanced game's there, the others' in <mode>/."""
    return (saves() if mode == "enhanced" else saves() / mode) / (Path(rom_path).stem + ".sav")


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
