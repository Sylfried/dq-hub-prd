"""CNROM (mapper 3): 32 KB of PRG ROM always at $8000-$FFFF, 8 KB CHR banks chosen by a write anywhere in $8000-$FFFF, the
mirroring of the cartridge's wiring. Dragon Quest (Japan) uses it; no PRG RAM (its saves are passwords)."""

from .mmc1 import MIRRORING


class CNROM:
    def __init__(self, prg, chr_rom, vertical=True):
        self.prg_banks = [prg[i:i + 0x4000] for i in range(0, len(prg), 0x4000)]
        if len(self.prg_banks) == 1:                         # (16 KB: shown twice)
            self.prg_banks.append(self.prg_banks[0])
        self.chr_rom = chr_rom
        self.chr_count = max(1, len(chr_rom) // 0x1000)       # (in 4 KB units, as the PPU counts them)
        self.prg_slots = [self.prg_banks[0], self.prg_banks[1]]
        self.chr_slots = [0, 1]
        self.chr_bank = 0
        self.wiring = 2 if vertical else 3
        self.prg_ram_enabled = False
        self.on_change = None
        self.update()

    @property
    def mirroring(self):
        return MIRRORING[self.wiring]

    def write(self, addr, value):
        self.chr_bank = value
        self.update()

    def update(self):
        shown = tuple(self.chr_slots)
        self.prg_slots[0], self.prg_slots[1] = self.prg_banks[0], self.prg_banks[1]
        first = (self.chr_bank * 2) % self.chr_count
        self.chr_slots[:] = [first, (first + 1) % self.chr_count]
        if self.on_change and shown != tuple(self.chr_slots):
            self.on_change()

    def state(self):
        return {"chr_bank": self.chr_bank}

    def set_state(self, state):
        self.chr_bank = state.get("chr_bank", 0)
        self.update()
