"""Nintendo MMC1 (mapper 1): PRG banks of 16 KB, CHR banks of 4 KB, mirroring, PRG RAM enable."""

# Mirroring of the four logical name tables onto the two physical ones, by MMC1 mode (control bits 0-1).
MIRRORING = {0: (0, 0, 0, 0), 1: (1, 1, 1, 1), 2: (0, 1, 0, 1), 3: (0, 0, 1, 1)}   # one screen low / high, vertical, horizontal


class MMC1:
    def __init__(self, prg, chr_rom):
        self.prg_banks = [prg[i:i + 0x4000] for i in range(0, len(prg), 0x4000)]
        self.chr_rom = chr_rom
        self.chr_count = max(1, len(chr_rom) // 0x1000)
        self.prg_slots = [self.prg_banks[0], self.prg_banks[-1]]   # what $8000-$BFFF and $C000-$FFFF show (updated in place)
        self.chr_slots = [0, 1]                                    # 4 KB CHR bank shown at PPU $0000 and $1000
        self.shift = 0x10
        self.control = 0x0C
        self.chr0 = self.chr1 = self.prg_bank = 0
        self.prg_ram_enabled = True
        self.on_change = None       # called after a change of what the PPU sees: CHR banks or mirroring (it counts the mid-frame ones)
        self.update()

    @property
    def mirroring(self):
        return MIRRORING[self.control & 3]

    def write(self, addr, value):
        if value & 0x80:
            self.shift = 0x10
            self.control |= 0x0C
            self.update()
            return
        done = self.shift & 1
        self.shift = (self.shift >> 1) | ((value & 1) << 4)
        if done:
            reg, data = (addr >> 13) & 3, self.shift
            self.shift = 0x10
            if reg == 0:
                self.control = data
            elif reg == 1:
                self.chr0 = data
            elif reg == 2:
                self.chr1 = data
            else:
                self.prg_bank = data
            self.update()

    def update(self):
        shown = (tuple(self.chr_slots), self.mirroring)
        count = len(self.prg_banks)
        bank = self.prg_bank & 0x0F
        mode = (self.control >> 2) & 3
        if mode < 2:
            lo, hi = bank & ~1, (bank & ~1) | 1
        elif mode == 2:
            lo, hi = 0, bank
        else:
            lo, hi = bank, count - 1
        self.prg_slots[0] = self.prg_banks[lo % count]
        self.prg_slots[1] = self.prg_banks[hi % count]
        if self.control & 0x10:
            self.chr_slots[:] = [self.chr0 % self.chr_count, self.chr1 % self.chr_count]
        else:
            first = (self.chr0 & ~1) % self.chr_count
            self.chr_slots[:] = [first, (first + 1) % self.chr_count]
        self.prg_ram_enabled = not (self.prg_bank & 0x10)
        if self.on_change and shown != (tuple(self.chr_slots), self.mirroring):
            self.on_change()

    def state(self):
        return {"shift": self.shift, "control": self.control, "chr0": self.chr0, "chr1": self.chr1, "prg_bank": self.prg_bank}

    def set_state(self, state):
        for name in ("shift", "control", "chr0", "chr1", "prg_bank"):
            setattr(self, name, state[name])
        self.update()
