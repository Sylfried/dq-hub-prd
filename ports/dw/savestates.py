"""Savestates: the whole console at one moment, in slots 1 to 9 per adventure (as in dq456: they follow the adventure logs, see
adventures.py): data/savestates/<ROM name>/<adventure ID>/slot<N>.dwstate. None outside an adventure (requested).

A file is JSON compressed with zlib: the console's state (memory as base64), the ROM's identity (a state only loads on the same
version of the game), the adventure, the date and a small picture of the moment.
"""

import base64
import io
import json
import os
import shutil
import time
import zlib
from pathlib import Path

from . import adventures, paths, settings

FORMAT = 1
SLOTS = range(1, 10)
THUMBNAIL = 2                 # the thumbnail is the picture halved
MAP_NUMBER = 0x45             # (RAM) the map loaded: 0 on the title screen


def folder(rom_path):
    """The savestates of a ROM (and logs.json, the adventures of its logs)."""
    return paths.saves() / "savestates" / Path(rom_path).stem


def logs_file(rom_path, mode="enhanced"):
    """The adventures of a game mode's logs (each mode its own battery save, paths.battery_file): logs.json, logs-<mode>.json."""
    return folder(rom_path) / ("logs.json" if mode == "enhanced" else f"logs-{mode}.json")


def held_elsewhere(rom_path, mode):
    """The adventures the other game modes' logs hold: theirs stay (prune). None when one of their files cannot be read: what
    it holds is unknown (nothing is to be deleted then)."""
    held = set()
    for other in settings.MODES:
        if other == mode:
            continue
        try:
            logs = json.loads(logs_file(rom_path, other).read_text("utf-8")).get("logs", {})
        except FileNotFoundError:
            continue
        except (OSError, ValueError, AttributeError):
            return None
        if not isinstance(logs, dict):
            return None
        held |= {e.get("game") for e in logs.values() if isinstance(e, dict) and isinstance(e.get("game"), str)}
    return held


def slot_path(rom_path, slot, game):
    """Slot `slot` of the adventure `game` (its ID)."""
    return folder(rom_path) / game / f"slot{slot}.dwstate"


def _encode(value):
    if isinstance(value, (bytes, bytearray)):
        return {"bytes": base64.b64encode(bytes(value)).decode("ascii")}
    if isinstance(value, dict):
        return {key: _encode(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_encode(item) for item in value]
    return value


def _decode(value):
    if isinstance(value, dict):
        if set(value) == {"bytes"}:
            return base64.b64decode(value["bytes"])
        return {key: _decode(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_decode(item) for item in value]
    return value


def _thumbnail(picture):
    from PIL import Image
    buffer = io.BytesIO()
    h, w = picture.shape[:2]
    Image.fromarray(picture).resize((w // THUMBNAIL, h // THUMBNAIL), Image.BILINEAR).save(buffer, format="PNG")
    return buffer.getvalue()


def save(path, machine, rom_crc, picture=None, game=None):
    """Write the console's state; `picture` (RGB array of the screen) becomes the slot's thumbnail; `game`: the adventure's ID."""
    document = {"format": FORMAT, "rom_crc": rom_crc, "game": game, "time": time.time(), "frame": machine.frame,
                "thumbnail": _thumbnail(picture) if picture is not None else None, "state": machine.state()}
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_bytes(zlib.compress(json.dumps(_encode(document)).encode("utf-8")))
    paths.replace(temporary, path)


def read(path):
    """The document of a slot (dict), or None when the slot is empty; ValueError when the file cannot be read."""
    path = Path(path)
    if not path.is_file():
        return None
    try:
        document = _decode(json.loads(zlib.decompress(path.read_bytes())))
    except (OSError, ValueError, zlib.error) as error:
        raise ValueError(f"{path.name}: {error}") from error
    if document.get("format") != FORMAT or "state" not in document:
        raise ValueError(f"{path.name}: unknown format")
    return document


def load(path, machine, rom_crc):
    """Put the console back in the slot's state, the current adventure logs kept (adventures.keep_logs). False when the slot is
    empty; ValueError when it is unreadable or made with another version of the game."""
    document = read(path)
    if document is None:
        return False
    if document["rom_crc"] != rom_crc:
        raise ValueError(f"{Path(path).name}: made with another version of the game")
    prg_ram = getattr(machine, "prg_ram", None)
    machine.set_state(adventures.keep_logs(document["state"], prg_ram) if prg_ram is not None else document["state"])
    return True


def kept(rom_path, mode, logs):
    """The adventures whose savestates stay: those this game mode's logs hold (Adventures.kept()) and the other modes' (None:
    unknown)."""
    others = held_elsewhere(rom_path, mode)
    return None if others is None else logs.kept() | others


def prune(rom_path, kept, log=print):
    """Delete the savestates of the adventures that are not in `kept` (Adventures.kept(): no adventure log holds them any more),
    and those outside any adventure (in the ROM's folder itself: made before they followed the adventure logs, and not sorted by
    sort_by_game). `kept` None: nothing deleted. -> the IDs and the files deleted."""
    base, gone = folder(rom_path), []
    if kept is None:
        return gone
    try:
        names = sorted(os.listdir(base))
    except OSError:
        return gone
    for name in names:
        try:
            if adventures.ID.fullmatch(name) and name not in kept and (base / name).is_dir():
                shutil.rmtree(base / name)
                gone.append(name)
            elif name.startswith("slot") and name.endswith(".dwstate") and (base / name).is_file():
                (base / name).unlink()
                gone.append(name)
        except OSError as error:
            log(f"savestates {name} not deleted: {error}")
    if gone:
        log(f"savestates of no adventure, or of adventures no log holds any more, deleted: {', '.join(gone)}")
    return gone


def sort_by_game(rom_path, logs):
    """The savestates made before they followed the adventure logs (in the ROM's folder) go to their adventure's folder: a state in
    play (a map loaded) whose adventure (CurrentGameDat) has the hero's name of the log it plays (SaveNumber). The others are outside
    any adventure: prune deletes them. -> how many moved."""
    base, moved = folder(rom_path), 0
    for slot in SLOTS:
        path = base / f"slot{slot}.dwstate"
        try:
            document = read(path)
        except ValueError:
            continue
        if document is None:
            continue
        state = document["state"]
        ram, prg_ram = state.get("ram", b""), state.get("prg_ram", b"")
        if len(ram) <= MAP_NUMBER or len(prg_ram) < 0x2000 or not ram[MAP_NUMBER]:
            continue
        n = prg_ram[adventures.SAVE_NUMBER] & 7
        start = adventures.CURRENT_GAME
        if n >= adventures.LOGS or not logs.valid(n) or adventures.hero(prg_ram[start:start + 32]) != logs.name(n):
            continue
        target = slot_path(rom_path, slot, logs.game(n))
        if target.exists():
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        os.replace(path, target)
        moved += 1
    return moved


def delete(path):
    path = Path(path)
    if path.is_file():
        path.unlink()
        return True
    return False


def thumbnail_rgb(document):
    """The slot's picture as an RGB array (rows from the top), or None."""
    if not document or not document.get("thumbnail"):
        return None
    import numpy as np
    from PIL import Image
    return np.asarray(Image.open(io.BytesIO(document["thumbnail"])).convert("RGB"))
