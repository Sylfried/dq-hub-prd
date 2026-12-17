"""python -m dw_pc [ROM]: play Dragon Warrior, or the Japanese Dragon Quest (its adventures: those of Dragon Warrior's logs). Without a
ROM given, the first .nes / .zip of data/rom (then of the project folder) is used."""

import argparse
import os
import sys

from . import paths, rom


def main():
    parser = argparse.ArgumentParser(prog="python -m dw_pc", description="Dragon Warrior (NES) on PC: plays your own ROM.")
    parser.add_argument("rom", nargs="?", help="the game's ROM (.nes, or a .zip holding it)")
    parser.add_argument("--language", default=None, help="the language of the game and of its menus (a language code: en-us, "
                        "fr-fr...), kept as if chosen in the menu; the hub gives its game sheet's. The Japanese version: Japanese, always")
    parser.add_argument("--studio", default=None, help="a folder of title screens made in the hub's Studio (<language>.json): the "
                        "language's shown instead of the game's (the hub gives it when its option is on for the game mode)")
    parser.add_argument("--debug", action="store_true", help="debug mode: overlay, pause, one frame at a time, slower / faster game, "
                        "web panel (keys F2 to F9; dw_pc/debug.py); no achievement")
    args = parser.parse_args()
    if args.studio:
        from . import studio_title
        studio_title.FOLDER = args.studio

    rom_path = paths.find_rom(args.rom)
    if rom_path is None:
        print(f"No ROM found. Put your Dragon Warrior ROM (.nes or .zip) in:\n  {paths.ROM_DIR}")
        return 2
    try:
        game_rom = rom.load(rom_path)
    except (OSError, ValueError) as error:
        print(f"Cannot read the ROM {rom_path}: {error}")
        return 2
    if game_rom.mapper not in (1, 3):
        print(f"{rom_path.name} is not Dragon Warrior nor Dragon Quest (mapper {game_rom.mapper}).")
        return 2
    if game_rom.version == "unknown":
        print(f"Warning: {rom_path.name} is not a known version of Dragon Warrior (USA) or Dragon Quest (Japan); the port may not work with it.")
    else:
        print(f"{game_rom.version}: {rom_path}")

    from . import window          # (pyglet only once the ROM is known: the messages above work without a display)
    window.run(rom_path, game_rom, args.language, args.debug)
    return 0


def leave(code):
    """The game closed: its process ends, nothing of it left running. The threads still at work (a
    background pool's task, the sound's) get a few seconds to finish, then the process ends whatever they do."""
    import threading
    import time
    end = time.monotonic() + 3
    for t in threading.enumerate():
        if t is not threading.main_thread() and not t.daemon:
            t.join(max(0.0, end - time.monotonic()))
    for f in (sys.stdout, sys.stderr):
        try:
            f.flush()
        except Exception:
            pass
    os._exit(code if isinstance(code, int) else 0 if code is None else 1)


if __name__ == "__main__":
    leave(main())
