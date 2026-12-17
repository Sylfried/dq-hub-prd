"""Reading the player's ROM (.nes, or a .zip holding one) and telling which version of the game it is."""

import zipfile
import zlib
from dataclasses import dataclass
from pathlib import Path

# CRC32 of the ROM with the plain iNES header 4E 45 53 1A 04 02 12 00 00..., the way the usual ROM lists give them.
KNOWN = {0xCAAF5C6B: "Dragon Warrior (USA)", 0xD4D5F5D7: "Dragon Warrior (USA) (Rev A)", 0x0141CBE6: "Dragon Quest (Japan)"}
CANONICAL_HEADER = bytes([0x4E, 0x45, 0x53, 0x1A, 0x04, 0x02, 0x12]) + bytes(9)


@dataclass
class Rom:
    prg: bytes
    chr: bytes
    mapper: int
    battery: bool
    version: str          # one of KNOWN, or "unknown"
    crc: int              # CRC32 with the plain iNES header (the version's identity, kept in the savestates)
    vertical: bool = False   # the cartridge's mirroring when the mapper does not set it (CNROM)


def load(path):
    path = Path(path)
    data = path.read_bytes()
    if data[:2] == b"PK":
        with zipfile.ZipFile(path) as archive:
            names = [n for n in archive.namelist() if n.lower().endswith(".nes")]
            if not names:
                raise ValueError(f"{path.name}: no .nes file in the archive")
            data = archive.read(names[0])
    if data[:4] != b"NES\x1a":
        raise ValueError(f"{path.name}: not an iNES file")
    header = data[:16]
    prg_size, chr_size = header[4] * 0x4000, header[5] * 0x2000
    trainer = 512 if header[6] & 0x04 else 0
    body = data[16 + trainer:16 + trainer + prg_size + chr_size]
    mapper = (header[6] >> 4) | (header[7] & 0xF0)
    crc = zlib.crc32(CANONICAL_HEADER + body)
    return Rom(prg=body[:prg_size], chr=body[prg_size:], mapper=mapper, battery=bool(header[6] & 0x02), version=KNOWN.get(crc, "unknown"), crc=crc,
               vertical=bool(header[6] & 0x01))
