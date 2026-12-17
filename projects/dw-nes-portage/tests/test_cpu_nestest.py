"""CPU check against nestest (the usual NES CPU test ROM, not part of this repository): registers and cycle count after every official
instruction of its automatic mode. Set NESTEST to the folder holding nestest.nes and nestest.log; skipped without it."""

import os
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dw_pc.core.cpu import CPU  # noqa: E402

OFFICIAL_LINES = 5003     # the log's first unofficial opcode comes after this line
LINE = re.compile(r"^([0-9A-F]{4}) .*A:([0-9A-F]{2}) X:([0-9A-F]{2}) Y:([0-9A-F]{2}) P:([0-9A-F]{2}) SP:([0-9A-F]{2}).*CYC:(\d+)")


@unittest.skipUnless(os.environ.get("NESTEST"), "NESTEST not set")
class NestestTest(unittest.TestCase):
    def test_official_opcodes(self):
        folder = Path(os.environ["NESTEST"])
        rom = (folder / "nestest.nes").read_bytes()
        prg = rom[16:16 + 0x4000]
        memory = bytearray(0x10000)
        memory[0x8000:0xC000] = prg
        memory[0xC000:0x10000] = prg
        ram = memory      # zero page and stack are read directly: the flat memory serves as RAM

        def read(addr):
            return memory[addr]

        def write(addr, value):
            if addr < 0x8000:
                memory[addr] = value

        cpu = CPU(read, write, ram)
        cpu.pc, cpu.s, cpu.cycles = 0xC000, 0xFD, 7
        cpu.set_p(0x24)
        lines = (folder / "nestest.log").read_text().splitlines()[:OFFICIAL_LINES]
        for number, line in enumerate(lines, 1):
            pc, a, x, y, p, sp, cyc = LINE.match(line).groups()
            state = (cpu.pc, cpu.a, cpu.x, cpu.y, cpu.get_p(), cpu.s, cpu.cycles)
            expected = (int(pc, 16), int(a, 16), int(x, 16), int(y, 16), int(p, 16), int(sp, 16), int(cyc))
            self.assertEqual(state, expected, f"line {number}: {line}")
            cpu.run(cpu.cycles + 1)       # exactly one instruction
        self.assertEqual(memory[2] | memory[3], 0, "nestest error codes in $02/$03")


if __name__ == "__main__":
    unittest.main()
