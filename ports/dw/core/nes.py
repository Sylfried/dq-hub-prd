"""The console: memory map, controller, frame timing. One call to `run_frame` runs one NES frame (262 lines of 341 PPU dots)."""

from .apu import APU
from .cpu import CPU
from .jit import Compiler
from .cnrom import CNROM
from .mmc1 import MMC1
from .ppu import PPU

FRAME_DOTS = 341 * 262
VBLANK_DOT = 341 * 241 + 1

# Controller bits, in the order the game reads them.
A, B, SELECT, START, UP, DOWN, LEFT, RIGHT = (1 << i for i in range(8))


class NES:
    def __init__(self, rom):
        if rom.mapper not in (1, 3):
            raise ValueError(f"mapper {rom.mapper} not supported (this port plays MMC1 and CNROM)")
        self.ram = bytearray(0x800)
        self.prg_ram = bytearray(0x2000)
        self.given = bytearray(0x1000)   # $5000-$5FFF, where these cartridges have nothing: what the port gives the game to read there
        self.apu = APU()
        self.audio = None                # samples of the last frame (float), when `sound` is on
        self.sound = True
        self.heard = True                # this frame's sound is wanted (the accelerator plays only some frames: the others make none)
        self.mapper = MMC1(rom.prg, rom.chr) if rom.mapper == 1 else CNROM(rom.prg, rom.chr, getattr(rom, "vertical", True))
        self.irq_wired = rom.mapper == 3     # the APU's frame interrupt taken (Dragon Quest's music runs on it; Dragon Warrior's never asks)
        self.ppu = PPU(self.mapper, rom.chr)
        self.buttons = 0                 # what the player holds (A, B, ... RIGHT)
        self._pad_shift = 0
        self._strobe = 0
        self.frame = 0
        self._dots = 0                   # PPU dots since power-on, at the start of the current frame
        self.sandboxed = False           # inside `call`: the writes outside internal RAM are dropped
        self.on_oam_dma = None           # called after each sprite DMA (the OAM the next frame shows)
        self.extras = {}                 # name -> (get, set): state the port's hooks keep outside the console (savestates)
        read, write = self._make_bus()
        self.cpu = CPU(read, write, self.ram)
        self.cpu.jit = Compiler(self.cpu, read, write, self.ram, self.prg_ram, self.mapper.prg_slots)
        self.ppu.now = lambda: self.cpu.cycles
        self.ppu.request_nmi = self._request_nmi
        self.cpu.reset()

    def _request_nmi(self):
        self.cpu.nmi_pending = True
        self.cpu.stop()

    def _make_bus(self):
        ram, prg_ram, given, slots, mapper, ppu = self.ram, self.prg_ram, self.given, self.mapper.prg_slots, self.mapper, self.ppu
        ppu_read, ppu_write, apu = ppu.read_reg, ppu.write_reg, self.apu

        def read(addr):
            if addr >= 0x8000:
                return slots[(addr >> 14) & 1][addr & 0x3FFF]
            if addr < 0x2000:
                return ram[addr & 0x7FF]
            if addr < 0x4000:
                return ppu_read(addr & 7)
            if addr >= 0x6000:
                return prg_ram[addr - 0x6000]
            if addr == 0x4016:
                return self._read_pad()
            if addr == 0x4015:
                return apu.read_status(self.cpu.cycles)
            return given[addr - 0x5000] if addr >= 0x5000 else 0

        def write(addr, value):
            if addr < 0x2000:
                ram[addr & 0x7FF] = value
            elif self.sandboxed:
                return
            elif addr < 0x4000:
                ppu_write(addr & 7, value)
            elif addr >= 0x8000:
                mapper.write(addr, value)
            elif addr >= 0x6000:
                if mapper.prg_ram_enabled:
                    prg_ram[addr - 0x6000] = value
            elif addr == 0x4014:
                page = value << 8
                start = ppu.oam_addr
                for i in range(256):
                    ppu.oam[(start + i) & 0xFF] = read(page + i)
                self.cpu.cycles += 513 + (self.cpu.cycles & 1)
                if self.on_oam_dma:
                    self.on_oam_dma()
            elif addr == 0x4016:
                self._strobe = value & 1
                if self._strobe:
                    self._pad_shift = self.buttons
            elif addr < 0x4018:
                apu.write(addr, value, self.cpu.cycles)
        return read, write

    def _read_pad(self):
        if self._strobe:
            return 0x40 | (self.buttons & 1)
        bit = self._pad_shift & 1
        self._pad_shift = (self._pad_shift >> 1) | 0x80
        return 0x40 | bit

    def state(self):
        """Everything the game's run depends on (savestates). The controller held and the sound already produced are not part of it."""
        return {"cpu": self.cpu.state(), "ram": bytes(self.ram), "prg_ram": bytes(self.prg_ram), "mapper": self.mapper.state(),
                "ppu": self.ppu.state(), "apu": self.apu.state(), "pad_shift": self._pad_shift, "strobe": self._strobe,
                "frame": self.frame, "dots": self._dots, "extras": {name: get() for name, (get, _) in self.extras.items()}}

    def set_state(self, state):
        self.cpu.set_state(state["cpu"])
        self.ram[:] = state["ram"]
        self.prg_ram[:] = state["prg_ram"]
        self.mapper.set_state(state["mapper"])
        self.ppu.set_state(state["ppu"])
        self.apu.set_state(state["apu"])
        self._pad_shift, self._strobe = state["pad_shift"], state["strobe"]
        self.frame, self._dots = state["frame"], state["dots"]
        extras = state.get("extras", {})
        for name, (_, put) in self.extras.items():
            put(extras.get(name))

    def reset(self):
        """The console's Reset button: the CPU starts again from its reset vector, the PPU's PPUCTRL and PPUMASK are cleared, the
        sound channels silenced; the memories and the mapper stay as they are (the game starts again from its title screen)."""
        self.cpu.reset()
        self.cpu.nmi_pending = False
        ppu = self.ppu
        ppu.ctrl = ppu.mask = ppu.w = 0
        self.apu.write(0x4015, 0, self.cpu.cycles)

    SENTINEL = 0x0000                    # return address of `call`: never executed by the game (internal RAM)

    def call(self, routines, bank, limit=20000):
        """Run some of the game's subroutines, one after the other, with the 16 KB program `bank` at $8000, then put the console
        back as it was (CPU, internal RAM, banks): nothing the game sees changes. `routines`: list of (address, setup) where
        `setup(ram)` prepares the routine's inputs. Writes outside the internal RAM (PPU, sound, mapper, cartridge RAM) are dropped.
        Returns a copy of the internal RAM after the last routine (to read its results)."""
        cpu = self.cpu
        saved_cpu, saved_ram, saved_slot, saved_hooks = cpu.state(), bytes(self.ram), self.mapper.prg_slots[0], cpu.hooks
        self.mapper.prg_slots[0] = self.mapper.prg_banks[bank]
        end = [0]

        def stop(cpu_):
            cpu_.cycles = end[0]
            return True
        cpu.hooks = {self.SENTINEL: stop}
        self.sandboxed = True
        try:
            for address, setup in routines:
                if setup:
                    setup(self.ram)
                s = cpu.s
                self.ram[0x100 | s] = 0xFF                       # return address SENTINEL - 1 = $FFFF
                self.ram[0x100 | ((s - 1) & 0xFF)] = 0xFF
                cpu.s = (s - 2) & 0xFF
                cpu.pc = address
                end[0] = cpu.cycles + limit
                cpu.run(end[0])
                if cpu.pc != self.SENTINEL:
                    raise RuntimeError(f"routine ${address:04X} did not return")
            return bytes(self.ram)
        finally:
            self.sandboxed = False
            cpu.hooks = saved_hooks
            cpu.set_state(saved_cpu)
            self.ram[:] = saved_ram
            self.mapper.prg_slots[0] = saved_slot

    def run_frame(self):
        """Run one frame. Its picture is the PPU state at the start of vblank: draw it from `on_vblank` (`self.ppu.render()`)."""
        cpu, ppu = self.cpu, self.ppu
        if cpu.jit is not None:
            cpu.jit.spent = 0.0
        sound = self.sound and self.heard
        self.apu.quiet = not sound
        ppu.start_frame(self._dots / 3)
        self._run((self._dots + VBLANK_DOT) // 3)
        ppu.start_vblank()
        self.on_vblank()
        if ppu.ctrl & 0x80:
            cpu.nmi()
        self._dots += FRAME_DOTS
        self._run(self._dots // 3)
        if sound:
            self.audio = self.apu.end_frame(cpu.cycles)
        else:
            self.apu.skip_frame(cpu.cycles)
            self.audio = None
        self.frame += 1

    def _run(self, until):
        """The CPU up to `until`; with the APU's frame interrupt when the cartridge's game uses it (irq_wired): taken once its flag
        is set and the game allows interrupts (while it does not, the CPU goes one instruction at a time)."""
        cpu = self.cpu
        if not self.irq_wired:
            cpu.run(until)
            return
        apu = self.apu
        while cpu.cycles < until:
            due = apu.irq_due(cpu.cycles)
            if due is True:
                if cpu.i:
                    cpu.run(cpu.cycles + 1)
                else:
                    cpu.interrupt(0xFFFE, 0)
                    cpu.cycles += 7
                continue
            cpu.run(until if due is None else min(until, max(due, cpu.cycles + 1)))

    def on_vblank(self):
        """Called when the picture of the frame is complete, before the game's NMI changes the PPU state for the next one."""
