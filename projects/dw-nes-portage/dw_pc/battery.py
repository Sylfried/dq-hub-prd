"""The cartridge's battery-backed RAM (the game's adventure logs), kept in a .sav file of 8 KB, as the usual emulators do."""

from pathlib import Path

from . import paths

SIZE = 0x2000


def load(path, prg_ram):
    """Copy the save into the cartridge RAM; False when there is no usable file (missing, or not 8 KB)."""
    path = Path(path)
    if not path.is_file() or path.stat().st_size != SIZE:
        return False
    prg_ram[:] = path.read_bytes()
    return True


class Writer:
    """Writes the cartridge RAM to its file when it changed since the last write (atomic: a temporary file, then a rename)."""

    def __init__(self, path, prg_ram):
        self.path, self.prg_ram = Path(path), prg_ram
        self.written = bytes(prg_ram)

    def flush(self):
        current = bytes(self.prg_ram)
        if current == self.written:
            return False
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_suffix(".tmp")
        temporary.write_bytes(current)
        paths.replace(temporary, self.path)
        self.written = current
        return True
