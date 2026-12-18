"""The game's code compiled to Python, block by block, so that the CPU runs it several times faster than one handler per instruction.

A block is a run of instructions of the program ROM ($8000-$FFFF), from an address to the first jump, branch, call or return (or
the first address with a hook, the end of its 16 KB bank, a BRK or an unknown opcode). It becomes one Python function: the operands are
constants, the registers local variables, the memory accesses inlined where the address says what they reach (internal RAM, program
ROM, cartridge RAM), the others (PPU, sound, controller, mapper) go through the console's bus as before.

Nothing changes for the game: the CPU runs exactly the same instructions, in the same order, with the same cycle counts, and stops at
the same instruction boundaries (`CPU.run` only starts a block when all of it fits before the cycle it must stop at; otherwise, and for
code outside the program ROM, the instructions run one by one). After a write outside the internal RAM (which may ask for an NMI, start
a sprite DMA or switch the bank the block runs in), the block stops when what is left of it might no longer fit or its bank changed.

A block is compiled once its address has run a few times (HOT), within a time budget per frame; it belongs to the 16 KB bank it was read from (the bank object, kept alive with
its blocks), so a bank switched, or replaced (the translation's copy of a bank), never runs another bank's blocks.
"""

import re
import time

from .cpu import OPCODES

INFO = {}
for _entry in OPCODES.replace("\n", "|").split("|"):
    if _entry.strip():
        _op, _name, _mode, _cycles = _entry.split()
        INFO[int(_op, 16)] = (_name, _mode, int(_cycles))

SIZE = {"imp": 1, "acc": 1, "imm": 2, "zp": 2, "zpx": 2, "zpy": 2, "rel": 2, "indx": 2, "indy": 2, "indyw": 2,
        "abs": 3, "absx": 3, "absy": 3, "absxw": 3, "absyw": 3, "ind": 3}
BRANCH = {"BPL": "not nv & 0x80", "BMI": "nv & 0x80", "BVC": "not o", "BVS": "o",
          "BCC": "not c", "BCS": "c", "BNE": "zv", "BEQ": "not zv"}
ENDS = {"JMP", "JSR", "RTS", "RTI"} | set(BRANCH)
READ = {
    "LDA": "a = zv = nv = v", "LDX": "x = zv = nv = v", "LDY": "y = zv = nv = v",
    "AND": "a = zv = nv = a & v", "ORA": "a = zv = nv = a | v", "EOR": "a = zv = nv = a ^ v",
    "ADC": "s_ = a + v + c; r = s_ & 0xFF; c = s_ >> 8; o = ((a ^ r) & (v ^ r) & 0x80) >> 7; a = zv = nv = r",
    "SBC": "v ^= 0xFF; s_ = a + v + c; r = s_ & 0xFF; c = s_ >> 8; o = ((a ^ r) & (v ^ r) & 0x80) >> 7; a = zv = nv = r",
    "CMP": "r = a - v; c = int(r >= 0); zv = nv = r & 0xFF",
    "CPX": "r = x - v; c = int(r >= 0); zv = nv = r & 0xFF",
    "CPY": "r = y - v; c = int(r >= 0); zv = nv = r & 0xFF",
    "BIT": "zv = a & v; nv = v; o = (v >> 6) & 1",
}
STORE = {"STA": "a", "STX": "x", "STY": "y"}
RMW = {
    "ASL": "c = v >> 7; r = (v << 1) & 0xFF", "LSR": "c = v & 1; r = v >> 1",
    "ROL": "r = ((v << 1) | c) & 0xFF; c = v >> 7", "ROR": "r = (v >> 1) | (c << 7); c = v & 1",
    "INC": "r = (v + 1) & 0xFF", "DEC": "r = (v - 1) & 0xFF",
}
GET_P = "(nv & 0x80) | (o << 6) | 0x20 | (cpu.d << 3) | (cpu.i << 2) | ((zv == 0) << 1) | c"
SET_P = "nv = p & 0x80; o = (p >> 6) & 1; cpu.d = (p >> 3) & 1; cpu.i = (p >> 2) & 1; zv = 0 if p & 0x02 else 1; c = p & 1"
IMPLIED = {
    "TAX": "x = zv = nv = a", "TAY": "y = zv = nv = a", "TXA": "a = zv = nv = x", "TYA": "a = zv = nv = y",
    "TSX": "x = zv = nv = sp", "TXS": "sp = x",
    "INX": "x = zv = nv = (x + 1) & 0xFF", "INY": "y = zv = nv = (y + 1) & 0xFF",
    "DEX": "x = zv = nv = (x - 1) & 0xFF", "DEY": "y = zv = nv = (y - 1) & 0xFF",
    "CLC": "c = 0", "SEC": "c = 1", "CLI": "cpu.i = 0", "SEI": "cpu.i = 1", "CLD": "cpu.d = 0", "SED": "cpu.d = 1",
    "CLV": "o = 0", "NOP": "pass",
    "PHA": "ram[0x100 | sp] = a; sp = (sp - 1) & 0xFF",
    "PHP": f"ram[0x100 | sp] = {GET_P} | 0x10; sp = (sp - 1) & 0xFF",
    "PLA": "sp = (sp + 1) & 0xFF; a = zv = nv = ram[0x100 | sp]",
    "PLP": f"sp = (sp + 1) & 0xFF; p = ram[0x100 | sp]; {SET_P}",
}
REGISTERS = (("a", "a"), ("x", "x"), ("y", "y"), ("sp", "s"), ("c", "c"), ("zv", "zv"), ("nv", "nv"), ("o", "v"))
MAX_INSTRUCTIONS = 48
MAX_BLOCKS = 6                          # blocks of a region (the block at its address and those it goes on to)
HOT = 8                                  # a block is compiled the time its address runs for the HOT-th time (code run once in a while stays
                                         # interpreted: compiling costs far more than running it a few times)
BUDGET = 0.002                           # seconds of compiling per NES frame at most (the rest waits for the next frames: no stutter)


def _max_cycles(name, mode, cycles):
    if name in BRANCH:
        return 4                         # (taken, to another page)
    if name in READ and mode in ("absx", "absy", "indy"):
        return cycles + 1                # (a page crossed)
    return cycles


class Compiler:
    def __init__(self, cpu, read, write, ram, prg_ram, slots):
        self.cpu = cpu
        self.slots = slots
        self.namespace = {"ram": ram, "read": read, "write": write, "prg_ram": prg_ram, "slots": slots}
        self.banks = {}                  # id(bank) -> (bank, {pc: block function, or False: none}), the bank kept alive with its blocks
        self.counts = {}                 # (id(bank), pc) -> times run without a block
        self.spent = 0.0                 # seconds spent compiling during this frame (the console sets it back to 0 at each frame)
        self.breaks = set()              # the addresses of the hooks: a block never runs over one
        self.compiled = 0

    def flush(self):
        self.banks.clear()
        self.counts.clear()

    def sync(self, hooks):
        """The hooks of this run: a new hook address (outside the internal RAM) empties the blocks, which may run over it."""
        if not self.breaks.issuperset(hooks):
            new = {pc for pc in hooks if pc >= 0x8000}
            self.breaks |= set(hooks)
            if new:
                self.flush()

    def blocks(self, bank):
        """{pc: block} of a 16 KB bank."""
        entry = self.banks.get(id(bank))
        if entry is None:
            entry = self.banks[id(bank)] = (bank, {})
        return entry[1]

    def seen(self, pc, bank, blocks):
        """An address of the program ROM runs without a block: counted, compiled once hot. -> the block, False or None."""
        key = (id(bank), pc)
        n = self.counts.get(key, 0) + 1
        if n < HOT or self.spent >= BUDGET:
            self.counts[key] = min(n, HOT)
            return None
        self.counts.pop(key, None)
        begin = time.perf_counter()
        block = blocks[pc] = self.compile(pc, bank)
        self.spent += time.perf_counter() - begin
        return block

    # --- compiling ---

    def _decode(self, start, bank, base):
        """The instructions of the block at `start`: [(code, most cycles, may write outside the RAM, next address, name, cycles)], and
        the addresses it may go on to inside its bank ([] when it ends in a return, an indirect jump or where the block was cut)."""
        steps, pc = [], start
        while len(steps) < MAX_INSTRUCTIONS:
            if (pc != start and pc in self.breaks) or pc >= base + 0x4000:
                break                    # (a hook; the end of the bank: the Japanese program goes on from $BFFF to $C000)
            info = INFO.get(bank[pc - base])
            if info is None or info[0] == "BRK":
                break
            name, mode, cycles = info
            size = SIZE[mode]
            if pc + size > base + 0x4000:
                break
            operand = [bank[pc - base + i] for i in range(1, size)]
            steps.append((self._instruction(pc + size, name, mode, cycles, operand), _max_cycles(name, mode, cycles), pc + size, name,
                          cycles, operand))
            pc += size
            if name in ENDS:
                break
        if not steps:
            return [], []
        code, most, after, name, cycles, operand = steps[-1]
        if name in BRANCH:
            nexts = [(after + (operand[0] - 256 if operand[0] & 0x80 else operand[0])) & 0xFFFF, after]
        elif name == "JMP" and len(operand) == 2 and code[0][0] != "@flush":
            nexts = [operand[0] | (operand[1] << 8)]
        elif name in ENDS:
            nexts = []
        else:
            nexts = [after]
        return steps, [n for n in nexts if base <= n < base + 0x4000 and n not in self.breaks]

    def _block_lines(self, steps, switchable):
        """The code of one block inside a region: it leaves the next address in `pc` and its cycles in `cyc`; a write outside the RAM
        may stop the region there (`break`)."""
        total = rest = sum(step[1] for step in steps)
        lines, pending = [], 0
        for (code, writes), most, after, name, cycles, _ in steps:
            rest -= most
            if code[0] == "@flush":
                code = code[1:]
                if pending:
                    lines.append(f"cyc += {pending}")
                    pending = 0
            lines += [line.replace("@P", str(pending)) for line in code]
            if name in ENDS:
                return lines, total      # (its code sets pc and the cycles)
            pending += cycles
            if writes:
                lines.append(f"cyc += {pending}")
                pending = 0
                changed = " or slots[0] is not bank_" if switchable else ""
                lines.append("until = cpu.until")
                lines.append(f"if cyc + {rest} > until{changed}: pc = {after}; break")
        lines.append(f"cyc += {pending}; pc = {steps[-1][2]}")
        return lines, total

    def compile(self, start, bank):
        """The function running the code from `start` in `bank` (16 KB, at $8000 or $C000): the block there, and the blocks it goes on to
        by its branches and jumps inside the bank (a loop, the two sides of a test...), in one function whose registers stay in local
        variables. It returns True once it stops (the CPU's state and pc then where it stopped: a return, a call, an address outside
        the region or with a hook, or a block that might not end before the cycle the CPU must stop at), False when even the first
        block might not (nothing done). False instead of a function: no instruction to compile there."""
        base = 0xC000 if start >= 0xC000 else 0x8000
        switchable = base == 0x8000
        labels, queue, decoded = [], [start], {}
        while queue and len(labels) < MAX_BLOCKS:
            pc = queue.pop(0)
            if pc in decoded:
                continue
            steps, nexts = self._decode(pc, bank, base)
            decoded[pc] = steps
            if not steps:
                continue
            labels.append(pc)
            queue += [n for n in nexts if n not in decoded]
        if not labels or labels[0] != start:
            return False
        parts, first = [], None
        for i, pc in enumerate(labels):
            lines, most = self._block_lines(decoded[pc], switchable)
            if first is None:
                first = most
            parts.append(("if" if i == 0 else "elif") + f" pc == {pc}:")
            parts.append(f"    if cyc + {most} > until: break")
            parts += ["    " + line for line in lines]
        parts.append("else: break")
        body = "\n".join(parts)
        used = [(local, attr) for local, attr in REGISTERS if re.search(rf"\b{local}\b", body)]
        load = "; ".join(f"{local} = cpu.{attr}" for local, attr in used) or "pass"
        store = "; ".join(f"cpu.{attr} = {local}" for local, attr in used) or "pass"
        source = (f"def block(cpu):\n    cyc = cpu.cycles; until = cpu.until\n    if cyc + {first} > until: return False\n    {load}\n"
                  f"    pc = {start}\n    while True:\n" + "".join(f"        {line}\n" for line in body.split("\n"))
                  + f"    {store}\n    cpu.cycles = cyc; cpu.pc = pc\n    return True\n")
        namespace = dict(self.namespace, bank_=bank)
        exec(compile(source, f"<block ${start:04X}>", "exec"), namespace)
        self.compiled += 1
        return namespace["block"]

    # --- one instruction ---

    def _read(self, address, out="v"):
        """Code reading the byte at a known address into `out`; generic: needs the cycles flushed first."""
        if address < 0x2000:
            return [f"{out} = ram[{address & 0x7FF}]"], False
        if address >= 0x8000:
            return [f"{out} = slots[{(address >> 14) & 1}][{address & 0x3FFF}]"], False
        if address >= 0x6000:
            return [f"{out} = prg_ram[{address - 0x6000}]"], False
        return [f"cpu.cycles = cyc; {out} = read({address})"], True

    @staticmethod
    def _read_dynamic(out="v"):
        return ["if addr < 0x2000: " + f"{out} = ram[addr & 0x7FF]",
                "elif addr >= 0x8000: " + f"{out} = slots[(addr >> 14) & 1][addr & 0x3FFF]",
                "else: " + f"cpu.cycles = cyc; {out} = read(addr)"]

    @staticmethod
    def _write_dynamic(value):
        return ["if addr < 0x2000: " + f"ram[addr & 0x7FF] = {value}",
                "else: " + f"cpu.cycles = cyc; write(addr, {value}); cyc = cpu.cycles"]

    def _address(self, mode, operand, write):
        """(code leaving the address in `addr`, or the known address; code adding the page-cross cycle after the access)."""
        if mode == "abs":
            return [], operand[0] | (operand[1] << 8), []
        base = operand[0] | (operand[1] << 8) if len(operand) == 2 else operand[0]
        if mode in ("absx", "absy", "absxw", "absyw"):
            index = "x" if mode[3] == "x" else "y"
            cross = [f"cyc += ({base & 0xFF} + {index}) >> 8"] if not write and mode in ("absx", "absy") else []
            return [f"addr = ({base} + {index}) & 0xFFFF"], None, cross
        if mode == "indx":
            return [f"zp_ = ({base} + x) & 0xFF", "addr = ram[zp_] | (ram[(zp_ + 1) & 0xFF] << 8)"], None, []
        if mode in ("indy", "indyw"):
            cross = ["cyc += ((base_ & 0xFF) + y) >> 8"] if mode == "indy" else []
            return [f"base_ = ram[{base}] | (ram[{(base + 1) & 0xFF}] << 8)", "addr = (base_ + y) & 0xFFFF"], None, cross
        raise ValueError(mode)

    def _instruction(self, after, name, mode, cycles, operand):
        """(code lines, whether it may write outside the internal RAM). "@flush" first: the cycles flushed before it (it may read or
        write through the bus, which reads the cycle counter)."""
        if name in IMPLIED:
            return [IMPLIED[name]], False
        if name in BRANCH:
            target = (after + (operand[0] - 256 if operand[0] & 0x80 else operand[0])) & 0xFFFF
            taken = 3 + ((after ^ target) > 0xFF)
            return [f"if {BRANCH[name]}: cyc += @P + {taken}; pc = {target}",
                    f"else: cyc += @P + 2; pc = {after}"], False
        if name == "JMP" and mode == "abs":
            return [f"pc = {operand[0] | (operand[1] << 8)}; cyc += @P + {cycles}"], False
        if name == "JMP":
            ptr = operand[0] | (operand[1] << 8)
            lo, _ = self._read(ptr, "lo")
            hi, _ = self._read((ptr & 0xFF00) | ((ptr + 1) & 0xFF), "hi")
            return ["@flush"] + lo + hi + [f"pc = lo | (hi << 8); cyc += {cycles}"], False
        if name == "JSR":
            ret = after - 1
            return [f"ram[0x100 | sp] = {ret >> 8}; ram[0x100 | ((sp - 1) & 0xFF)] = {ret & 0xFF}; sp = (sp - 2) & 0xFF",
                    f"pc = {operand[0] | (operand[1] << 8)}; cyc += @P + {cycles}"], False
        if name == "RTS":
            return ["lo = ram[0x100 | ((sp + 1) & 0xFF)]; hi = ram[0x100 | ((sp + 2) & 0xFF)]; sp = (sp + 2) & 0xFF",
                    f"pc = (((hi << 8) | lo) + 1) & 0xFFFF; cyc += @P + {cycles}"], False
        if name == "RTI":
            return [f"p = ram[0x100 | ((sp + 1) & 0xFF)]; {SET_P}",
                    "lo = ram[0x100 | ((sp + 2) & 0xFF)]; hi = ram[0x100 | ((sp + 3) & 0xFF)]; sp = (sp + 3) & 0xFF",
                    f"pc = (hi << 8) | lo; cyc += @P + {cycles}"], False
        if mode == "acc":
            return ["v = a", RMW[name], "a = zv = nv = r"], False
        if mode == "imm":
            return [f"v = {operand[0]}", READ[name]], False
        if mode in ("zp", "zpx", "zpy"):
            where = str(operand[0]) if mode == "zp" else f"({operand[0]} + {'x' if mode == 'zpx' else 'y'}) & 0xFF"
            if name in READ:
                return [f"v = ram[{where}]", READ[name]], False
            if name in STORE:
                return [f"ram[{where}] = {STORE[name]}"], False
            return [f"addr = {where}", "v = ram[addr]", RMW[name], "ram[addr] = r", "zv = nv = r"], False
        write = name in STORE or name in RMW
        code, known, cross = self._address(mode, operand, write)
        if name in READ:
            if known is not None:
                read, generic = self._read(known)
                return (["@flush"] if generic else []) + read + [READ[name]], False
            return ["@flush"] + code + self._read_dynamic() + cross + [READ[name]], False
        if name in STORE:
            value = STORE[name]
            if known is not None:
                if known < 0x2000:
                    return [f"ram[{known & 0x7FF}] = {value}"], False
                return ["@flush", f"cpu.cycles = cyc; write({known}, {value}); cyc = cpu.cycles"], True
            return ["@flush"] + code + self._write_dynamic(value), True
        # read-modify-write on memory (the 6502 writes the old value, then the new one: the MMC1 sees only the first of the two)
        if known is not None:
            read, _ = self._read(known)
            if known < 0x2000:
                return read + [RMW[name], f"ram[{known & 0x7FF}] = r", "zv = nv = r"], False
            again = "v" if known >= 0x8000 else "r"
            return ["@flush"] + [f"cpu.cycles = cyc; v = read({known})", RMW[name],
                                 f"cpu.cycles = cyc; write({known}, {again}); cyc = cpu.cycles", "zv = nv = r"], True
        return ["@flush"] + code + self._read_dynamic() + [RMW[name],
                "if addr < 0x2000: ram[addr & 0x7FF] = r",
                "else: cpu.cycles = cyc; write(addr, v if addr >= 0x8000 else r); cyc = cpu.cycles", "zv = nv = r"], True
