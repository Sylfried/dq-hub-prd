"""Lines up Dragon Warrior's (USA, PRG0) program with Dragon Quest's (Japan): how the Japanese addresses of dw_pc/versions.py
were found, and checks them again.

    python tools/versions_align.py US_ROM JP_ROM                 every CODE entry: how many instructions line up from there
    python tools/versions_align.py US_ROM JP_ROM BANK US JP N    the two programs side by side from US (in BANK) and JP

Instructions line up when their opcodes are the same, or the same instruction with another addressing (a zero page address
the other version reads as absolute), whatever their operands; a US call into another bank (BRK and 2 bytes) and a Japanese
JSR line up; the byte after a JSR to Dowindow / DoDialog (US $C6F0, $C7C5, $C7CB; JP $BFCC, $C410, $C416) is data.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dw_pc import rom, versions  # noqa: E402
from dw_pc.core.jit import INFO, SIZE  # noqa: E402

INLINE = {0xC6F0, 0xC7C5, 0xC7CB, 0xBFCC, 0xC410, 0xC416}


def decode(memory, base, at, count):
    """[(address, name or "CALL" / "DATA", operand bytes)] of `count` instructions from `at`."""
    out, i = [], at - base
    while len(out) < count and 0 <= i < len(memory):
        op = memory[i]
        if op == 0x00:                                           # (US: BRK + 2 bytes, a call into another bank)
            out.append((base + i, "CALL", bytes(memory[i + 1:i + 3])))
            i += 3
            continue
        if op not in INFO:
            break
        name, mode, _ = INFO[op]
        size = SIZE[mode]
        operand = bytes(memory[i + 1:i + size])
        out.append((base + i, "CALL" if name == "JSR" else name, operand))
        i += size
        if name == "JSR" and (operand[0] | operand[1] << 8) in INLINE:
            out.append((base + i, "DATA", bytes(memory[i:i + 1])))
            i += 1
    return out


def us_memory(us, bank, address):
    return (us.prg[0xC000:], 0xC000) if address >= 0xC000 else (us.prg[bank * 0x4000:(bank + 1) * 0x4000], 0x8000)


def align(us, jp, bank, us_address, jp_address, count=60):
    """[(US instruction, JP instruction)] as long as they line up."""
    memory, base = us_memory(us, bank, us_address)
    pairs = []
    for a, b in zip(decode(memory, base, us_address, count), decode(jp.prg, 0x8000, jp_address, count)):
        if a[1] != b[1]:
            break
        pairs.append((a, b))
    return pairs


def main(argv):
    us, jp = rom.load(argv[0]), rom.load(argv[1])
    if len(argv) >= 5:
        bank, us_address, jp_address = int(argv[2]), int(argv[3], 16), int(argv[4], 16)
        for a, b in align(us, jp, bank, us_address, jp_address, int(argv[5]) if len(argv) > 5 else 30):
            print(f"${a[0]:04X} {a[1]:4} {a[2].hex():6} | ${b[0]:04X} {b[1]:4} {b[2].hex():6}" + ("" if a[2] == b[2] else "  <>"))
        return 0
    for key, jp_address in versions.CODE.items():
        bank, us_address = key if isinstance(key, tuple) else (3, key)
        print(f"{bank} ${us_address:04X} -> ${jp_address:04X}: {len(align(us, jp, bank, us_address, jp_address))} instructions")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
