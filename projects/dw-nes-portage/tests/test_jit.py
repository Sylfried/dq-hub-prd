"""The compiled blocks (dw_pc/core/jit.py) run exactly as the instructions one by one: registers, cycles, memory and every access
outside the internal RAM, in the same order. Random code (no game needed), nestest (NESTEST) and the game itself (DW_ROM)."""

import os
import random
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dw_pc.core import jit  # noqa: E402
from dw_pc.core.cpu import CPU  # noqa: E402

OFFICIAL = sorted(op for op, (name, _, _) in jit.INFO.items() if name != "BRK")


def console(banks, compiled, log):
    """A CPU on a small console: 2 KB of RAM (mirrored), 8 KB of cartridge RAM, two 16 KB banks (a write to $8000-$FFFF selects the
    bank at $8000), the other addresses logged (with the cycle)."""
    ram, prg_ram = bytearray(0x800), bytearray(0x2000)
    slots = [banks[0], banks[-1]]
    cpu = None

    def read(addr):
        if addr >= 0x8000:
            return slots[(addr >> 14) & 1][addr & 0x3FFF]
        if addr < 0x2000:
            return ram[addr & 0x7FF]
        if addr >= 0x6000:
            return prg_ram[addr - 0x6000]
        log.append(("read", addr, cpu.cycles))
        return (addr * 7) & 0xFF

    def write(addr, value):
        if addr < 0x2000:
            ram[addr & 0x7FF] = value
        elif addr >= 0x8000:
            log.append(("bank", addr, value, cpu.cycles))
            slots[0] = banks[value % len(banks)]
        elif addr >= 0x6000:
            prg_ram[addr - 0x6000] = value
        else:
            log.append(("write", addr, value, cpu.cycles))
            if addr == 0x4014:
                cpu.cycles += 513 + (cpu.cycles & 1)     # (a sprite DMA)
            if addr == 0x2000 and value & 0x80:
                cpu.stop()                               # (an NMI asked for)
    cpu = CPU(read, write, ram)
    if compiled:
        cpu.jit = jit.Compiler(cpu, read, write, ram, prg_ram, slots)
    return cpu, ram, prg_ram


class RandomCodeTest(unittest.TestCase):
    def test_random_code(self):
        """Banks of random instructions (official opcodes only, some loops and stores to the console's registers): both ways give
        the same registers, cycles, memory and accesses, after every run of a few hundred cycles."""
        rng = random.Random(6502)
        compiled_blocks = []
        for program in range(30):
            # One layout of instruction sizes for the four banks (an address starts an instruction in every bank); branches and jumps
            # to instruction starts; no return (RTS, RTI) nor indirect jump: they would leave for random addresses.
            ops = [op for op in OFFICIAL if jit.INFO[op][0] not in ("RTS", "RTI") and jit.INFO[op][1] != "ind"]
            by_size = {size: [op for op in ops if jit.SIZE[jit.INFO[op][1]] == size] for size in (1, 2, 3)}
            sizes, starts, pc = [], [], 0
            while pc < 0x3FF0:
                size = rng.choice((1, 2, 2, 3, 3))
                sizes.append(size)
                starts.append(pc)
                pc += size
            banks = []
            for _ in range(4):
                bank = bytearray(0x4000)
                for i, (start, size) in enumerate(zip(starts, sizes)):
                    op = rng.choice(by_size[size])
                    name, mode, _ = jit.INFO[op]
                    bank[start] = op
                    for k in range(1, size):
                        bank[start + k] = rng.randrange(256)
                    if mode in ("abs", "absx", "absy", "absxw", "absyw") and name not in ("JMP", "JSR"):
                        bank[start + 2] = rng.choice((0x00, 0x01, 0x07, 0x20, 0x40, 0x60, 0x80, 0xC0, 0xFF))
                    if name in jit.BRANCH:
                        near = [t for t in starts[max(0, i - 40):i + 40] if -128 <= t - (start + 2) <= 127]
                        bank[start + 1] = (rng.choice(near) - (start + 2)) & 0xFF
                    if name in ("JMP", "JSR"):
                        target = rng.choice((0x8000, 0xC000)) + rng.choice(starts)
                        bank[start + 1], bank[start + 2] = target & 0xFF, target >> 8
                banks.append(bytes(bank))
            states = []
            for compiled in (False, True):
                hot = mock.patch.object(jit, "HOT", 1)               # (every address compiled at once: the most blocks to check)
                hot.start()
                log = []
                cpu, ram, prg_ram = console(banks, compiled, log)
                rng_state = random.Random(program)
                ram[:] = bytes(rng_state.randrange(256) for _ in range(0x800))
                cpu.pc = 0x8000 + rng_state.choice(starts)
                cpu.s, cpu.a, cpu.x, cpu.y = rng_state.randrange(256), rng_state.randrange(256), rng_state.randrange(256), 3
                cpu.set_p(rng_state.randrange(256))
                trail = []
                error = None
                for _ in range(400):
                    if compiled:
                        cpu.jit.spent = 0.0                          # (a new frame's compile time)
                    try:
                        cpu.run(cpu.cycles + rng_state.randrange(1, 3000))
                    except RuntimeError as e:
                        error = str(e)
                        break
                    trail.append((cpu.state(), bytes(ram)))
                states.append((trail, error, log, bytes(prg_ram)))
                if compiled:
                    compiled_blocks.append(cpu.jit.compiled)
                hot.stop()
            self.assertEqual(states[0][1], states[1][1], f"program {program}")
            self.assertEqual(len(states[0][0]), len(states[1][0]), f"program {program}")
            for i, (a, b) in enumerate(zip(states[0][0], states[1][0])):
                self.assertEqual(a, b, f"program {program}, run {i}")
            self.assertEqual(states[0][2], states[1][2], f"program {program}: accesses")
            self.assertEqual(states[0][3], states[1][3], f"program {program}: cartridge RAM")
        self.assertGreater(sum(compiled_blocks), 300)


@unittest.skipUnless(os.environ.get("NESTEST"), "NESTEST not set")
class NestestCompiledTest(unittest.TestCase):
    def test_official_part(self):
        """nestest's official part, compiled: the same end as instruction by instruction, and no error code."""
        rom = (Path(os.environ["NESTEST"]) / "nestest.nes").read_bytes()
        prg = bytes(rom[16:16 + 0x4000])
        ends = []
        for compiled in (False, True):
            log = []
            cpu, ram, _ = console([prg], compiled, log)
            cpu.pc, cpu.s, cpu.cycles = 0xC000, 0xFD, 7
            cpu.set_p(0x24)
            cpu.run(14579)                        # (the cycle of the log's first unofficial opcode)
            ends.append((cpu.state(), bytes(ram)))
        self.assertEqual(ends[0], ends[1])
        self.assertEqual(ends[1][1][2] | ends[1][1][3], 0, "nestest error codes in $02/$03")


@unittest.skipUnless(os.environ.get("DW_ROM"), "DW_ROM not set")
class GameCompiledTest(unittest.TestCase):
    def test_same_console_every_frame(self):
        """The game from power-on (title, a new adventure log, the king, the castle), compiled and not: the whole console is the
        same after every frame."""
        from dw_pc import game, rom
        from dw_pc.core import nes
        cartridge = rom.load(os.environ["DW_ROM"])
        machines = []
        for compiled in (False, True):
            machine = nes.NES(cartridge)
            if not compiled:
                machine.cpu.jit = None
            game.install_idle_skip(machine)
            machines.append(machine)
        rng = random.Random(1)
        buttons = 0
        for frame in range(1500):
            if frame % 12 == 0:
                buttons = rng.choice((0, 0, nes.START, nes.A, nes.A, nes.B, nes.UP, nes.DOWN, nes.LEFT, nes.RIGHT))
            for machine in machines:
                machine.buttons = buttons
                machine.run_frame()
            self.assertEqual(machines[0].state(), machines[1].state(), f"frame {frame}")
        self.assertGreater(machines[1].cpu.jit.compiled, 100)


if __name__ == "__main__":
    unittest.main()
