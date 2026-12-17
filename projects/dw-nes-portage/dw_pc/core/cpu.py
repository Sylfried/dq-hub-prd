"""MOS 6502 (NES 2A03) core: the official opcodes, cycle counts included.

The opcode handlers are generated once from small templates (addressing mode + operation) so that each handler is one flat function with no
call per addressing mode. N and Z are kept lazily: `nv` holds the value whose bit 7 is N, `zv` the value that is zero when Z is set.
Decimal mode does not exist on the NES (the D flag is kept but ignored).
"""

# (opcode, mnemonic, addressing mode, base cycles); a "*" after the cycles is written as a page-cross penalty in the templates.
OPCODES = """
69 ADC imm 2|65 ADC zp 3|75 ADC zpx 4|6D ADC abs 4|7D ADC absx 4|79 ADC absy 4|61 ADC indx 6|71 ADC indy 5
29 AND imm 2|25 AND zp 3|35 AND zpx 4|2D AND abs 4|3D AND absx 4|39 AND absy 4|21 AND indx 6|31 AND indy 5
0A ASL acc 2|06 ASL zp 5|16 ASL zpx 6|0E ASL abs 6|1E ASL absxw 7
90 BCC rel 2|B0 BCS rel 2|F0 BEQ rel 2|30 BMI rel 2|D0 BNE rel 2|10 BPL rel 2|50 BVC rel 2|70 BVS rel 2
24 BIT zp 3|2C BIT abs 4|00 BRK imp 7
18 CLC imp 2|D8 CLD imp 2|58 CLI imp 2|B8 CLV imp 2
C9 CMP imm 2|C5 CMP zp 3|D5 CMP zpx 4|CD CMP abs 4|DD CMP absx 4|D9 CMP absy 4|C1 CMP indx 6|D1 CMP indy 5
E0 CPX imm 2|E4 CPX zp 3|EC CPX abs 4|C0 CPY imm 2|C4 CPY zp 3|CC CPY abs 4
C6 DEC zp 5|D6 DEC zpx 6|CE DEC abs 6|DE DEC absxw 7|CA DEX imp 2|88 DEY imp 2
49 EOR imm 2|45 EOR zp 3|55 EOR zpx 4|4D EOR abs 4|5D EOR absx 4|59 EOR absy 4|41 EOR indx 6|51 EOR indy 5
E6 INC zp 5|F6 INC zpx 6|EE INC abs 6|FE INC absxw 7|E8 INX imp 2|C8 INY imp 2
4C JMP abs 3|6C JMP ind 5|20 JSR abs 6
A9 LDA imm 2|A5 LDA zp 3|B5 LDA zpx 4|AD LDA abs 4|BD LDA absx 4|B9 LDA absy 4|A1 LDA indx 6|B1 LDA indy 5
A2 LDX imm 2|A6 LDX zp 3|B6 LDX zpy 4|AE LDX abs 4|BE LDX absy 4
A0 LDY imm 2|A4 LDY zp 3|B4 LDY zpx 4|AC LDY abs 4|BC LDY absx 4
4A LSR acc 2|46 LSR zp 5|56 LSR zpx 6|4E LSR abs 6|5E LSR absxw 7|EA NOP imp 2
09 ORA imm 2|05 ORA zp 3|15 ORA zpx 4|0D ORA abs 4|1D ORA absx 4|19 ORA absy 4|01 ORA indx 6|11 ORA indy 5
48 PHA imp 3|08 PHP imp 3|68 PLA imp 4|28 PLP imp 4
2A ROL acc 2|26 ROL zp 5|36 ROL zpx 6|2E ROL abs 6|3E ROL absxw 7
6A ROR acc 2|66 ROR zp 5|76 ROR zpx 6|6E ROR abs 6|7E ROR absxw 7
40 RTI imp 6|60 RTS imp 6
E9 SBC imm 2|E5 SBC zp 3|F5 SBC zpx 4|ED SBC abs 4|FD SBC absx 4|F9 SBC absy 4|E1 SBC indx 6|F1 SBC indy 5
38 SEC imp 2|F8 SED imp 2|78 SEI imp 2
85 STA zp 3|95 STA zpx 4|8D STA abs 4|9D STA absxw 5|99 STA absyw 5|81 STA indx 6|91 STA indyw 6
86 STX zp 3|96 STX zpy 4|8E STX abs 4|84 STY zp 3|94 STY zpx 4|8C STY abs 4
AA TAX imp 2|A8 TAY imp 2|BA TSX imp 2|8A TXA imp 2|9A TXS imp 2|98 TYA imp 2
"""

# Addressing modes: code that leaves the operand address in `addr` (and `pc` past the operand). `cross` adds the page-cross cycle
# (read instructions only; the "w" variants are the store / read-modify-write forms, which always take the long path).
MODES = {
    "imm": "addr = pc; cpu.pc = pc + 1",
    "zp": "addr = read(pc); cpu.pc = pc + 1",
    "zpx": "addr = (read(pc) + cpu.x) & 0xFF; cpu.pc = pc + 1",
    "zpy": "addr = (read(pc) + cpu.y) & 0xFF; cpu.pc = pc + 1",
    "abs": "addr = read(pc) | (read(pc + 1) << 8); cpu.pc = pc + 2",
    "absx": "base = read(pc) | (read(pc + 1) << 8); addr = (base + cpu.x) & 0xFFFF; cpu.pc = pc + 2; cross = (base ^ addr) > 0xFF",
    "absy": "base = read(pc) | (read(pc + 1) << 8); addr = (base + cpu.y) & 0xFFFF; cpu.pc = pc + 2; cross = (base ^ addr) > 0xFF",
    "absxw": "addr = ((read(pc) | (read(pc + 1) << 8)) + cpu.x) & 0xFFFF; cpu.pc = pc + 2",
    "absyw": "addr = ((read(pc) | (read(pc + 1) << 8)) + cpu.y) & 0xFFFF; cpu.pc = pc + 2",
    "indx": "zp = (read(pc) + cpu.x) & 0xFF; addr = ram[zp] | (ram[(zp + 1) & 0xFF] << 8); cpu.pc = pc + 1",
    "indy": "zp = read(pc); base = ram[zp] | (ram[(zp + 1) & 0xFF] << 8); addr = (base + cpu.y) & 0xFFFF; cpu.pc = pc + 1; cross = (base ^ addr) > 0xFF",
    "indyw": "zp = read(pc); addr = ((ram[zp] | (ram[(zp + 1) & 0xFF] << 8)) + cpu.y) & 0xFFFF; cpu.pc = pc + 1",
}
ZERO_PAGE = ("zp", "zpx", "zpy")      # always internal RAM: read and written directly

READ_OPS = {
    "LDA": "cpu.a = cpu.zv = cpu.nv = v",
    "LDX": "cpu.x = cpu.zv = cpu.nv = v",
    "LDY": "cpu.y = cpu.zv = cpu.nv = v",
    "AND": "cpu.a = cpu.zv = cpu.nv = cpu.a & v",
    "ORA": "cpu.a = cpu.zv = cpu.nv = cpu.a | v",
    "EOR": "cpu.a = cpu.zv = cpu.nv = cpu.a ^ v",
    "ADC": "a = cpu.a; s = a + v + cpu.c; r = s & 0xFF; cpu.c = s >> 8; cpu.v = ((a ^ r) & (v ^ r) & 0x80) >> 7; cpu.a = cpu.zv = cpu.nv = r",
    "SBC": "v ^= 0xFF; a = cpu.a; s = a + v + cpu.c; r = s & 0xFF; cpu.c = s >> 8; cpu.v = ((a ^ r) & (v ^ r) & 0x80) >> 7; cpu.a = cpu.zv = cpu.nv = r",
    "CMP": "r = cpu.a - v; cpu.c = int(r >= 0); cpu.zv = cpu.nv = r & 0xFF",
    "CPX": "r = cpu.x - v; cpu.c = int(r >= 0); cpu.zv = cpu.nv = r & 0xFF",
    "CPY": "r = cpu.y - v; cpu.c = int(r >= 0); cpu.zv = cpu.nv = r & 0xFF",
    "BIT": "cpu.zv = cpu.a & v; cpu.nv = v; cpu.v = (v >> 6) & 1",
}
STORE_OPS = {"STA": "cpu.a", "STX": "cpu.x", "STY": "cpu.y"}
RMW_OPS = {          # v -> r (carry set where needed)
    "ASL": "cpu.c = v >> 7; r = (v << 1) & 0xFF",
    "LSR": "cpu.c = v & 1; r = v >> 1",
    "ROL": "r = ((v << 1) | cpu.c) & 0xFF; cpu.c = v >> 7",
    "ROR": "r = (v >> 1) | (cpu.c << 7); cpu.c = v & 1",
    "INC": "r = (v + 1) & 0xFF",
    "DEC": "r = (v - 1) & 0xFF",
}
BRANCHES = {"BPL": "not cpu.nv & 0x80", "BMI": "cpu.nv & 0x80", "BVC": "not cpu.v", "BVS": "cpu.v",
            "BCC": "not cpu.c", "BCS": "cpu.c", "BNE": "cpu.zv", "BEQ": "not cpu.zv"}
IMPLIED = {
    "TAX": "cpu.x = cpu.zv = cpu.nv = cpu.a", "TAY": "cpu.y = cpu.zv = cpu.nv = cpu.a",
    "TXA": "cpu.a = cpu.zv = cpu.nv = cpu.x", "TYA": "cpu.a = cpu.zv = cpu.nv = cpu.y",
    "TSX": "cpu.x = cpu.zv = cpu.nv = cpu.s", "TXS": "cpu.s = cpu.x",
    "INX": "cpu.x = cpu.zv = cpu.nv = (cpu.x + 1) & 0xFF", "INY": "cpu.y = cpu.zv = cpu.nv = (cpu.y + 1) & 0xFF",
    "DEX": "cpu.x = cpu.zv = cpu.nv = (cpu.x - 1) & 0xFF", "DEY": "cpu.y = cpu.zv = cpu.nv = (cpu.y - 1) & 0xFF",
    "CLC": "cpu.c = 0", "SEC": "cpu.c = 1", "CLI": "cpu.i = 0", "SEI": "cpu.i = 1",
    "CLD": "cpu.d = 0", "SED": "cpu.d = 1", "CLV": "cpu.v = 0", "NOP": "pass",
    "PHA": "s = cpu.s; ram[0x100 | s] = cpu.a; cpu.s = (s - 1) & 0xFF",
    "PHP": "s = cpu.s; ram[0x100 | s] = cpu.get_p() | 0x10; cpu.s = (s - 1) & 0xFF",
    "PLA": "s = (cpu.s + 1) & 0xFF; cpu.s = s; cpu.a = cpu.zv = cpu.nv = ram[0x100 | s]",
    "PLP": "s = (cpu.s + 1) & 0xFF; cpu.s = s; cpu.set_p(ram[0x100 | s])",
    "RTS": "s = cpu.s; lo = ram[0x100 | ((s + 1) & 0xFF)]; hi = ram[0x100 | ((s + 2) & 0xFF)]; cpu.s = (s + 2) & 0xFF; cpu.pc = (((hi << 8) | lo) + 1) & 0xFFFF",
    "RTI": ("s = cpu.s; cpu.set_p(ram[0x100 | ((s + 1) & 0xFF)]); lo = ram[0x100 | ((s + 2) & 0xFF)]; hi = ram[0x100 | ((s + 3) & 0xFF)]; "
            "cpu.s = (s + 3) & 0xFF; cpu.pc = (hi << 8) | lo"),
    "BRK": "cpu.pc = pc + 1; cpu.interrupt(0xFFFE, 0x10)",
}


def _handler_source(op, name, mode, cycles):
    lines = [f"def op_{op:02X}():", "    pc = cpu.pc"]
    ret = str(cycles)
    if name in IMPLIED:
        lines.append("    " + IMPLIED[name])
    elif name in BRANCHES:
        lines += ["    off = read(pc); pc += 1",
                  f"    if {BRANCHES[name]}:",
                  "        new = (pc + (off - 256 if off & 0x80 else off)) & 0xFFFF",
                  "        cpu.pc = new",
                  "        return 3 + ((pc ^ new) > 0xFF)",
                  "    cpu.pc = pc"]
    elif name == "JMP" and mode == "abs":
        lines.append("    cpu.pc = read(pc) | (read(pc + 1) << 8)")
    elif name == "JMP":
        lines += ["    ptr = read(pc) | (read(pc + 1) << 8)",
                  "    cpu.pc = read(ptr) | (read((ptr & 0xFF00) | ((ptr + 1) & 0xFF)) << 8)"]   # the 6502 page bug
    elif name == "JSR":
        lines += ["    target = read(pc) | (read(pc + 1) << 8); ret = pc + 1; s = cpu.s",
                  "    ram[0x100 | s] = ret >> 8; ram[0x100 | ((s - 1) & 0xFF)] = ret & 0xFF; cpu.s = (s - 2) & 0xFF",
                  "    cpu.pc = target"]
    elif mode == "acc":
        lines += ["    v = cpu.a", "    " + RMW_OPS[name], "    cpu.a = cpu.zv = cpu.nv = r"]
    else:
        lines.append("    " + MODES[mode])
        zp = mode in ZERO_PAGE
        if name in READ_OPS:
            lines.append("    v = ram[addr]" if zp else "    v = read(addr)")
            lines.append("    " + READ_OPS[name])
            if "cross" in MODES[mode]:
                ret = f"{cycles} + cross"
        elif name in STORE_OPS:
            lines.append(f"    ram[addr] = {STORE_OPS[name]}" if zp else f"    write(addr, {STORE_OPS[name]})")
        else:   # read-modify-write on memory
            lines.append("    v = ram[addr]" if zp else "    v = read(addr)")
            lines.append("    " + RMW_OPS[name])
            if zp:
                lines.append("    ram[addr] = r")
            else:
                # The 6502 writes the old value, then the new one on the next cycle; the MMC1 ignores the second of two consecutive writes.
                lines.append("    if addr >= 0x8000: write(addr, v)")
                lines.append("    else: write(addr, r)")
            lines.append("    cpu.zv = cpu.nv = r")
    lines.append(f"    return {ret}")
    return "\n".join(lines)


def build_handlers(cpu, read, write, ram):
    """Return the table of 256 handlers bound to this CPU and memory; unknown opcodes raise."""
    namespace = {"cpu": cpu, "read": read, "write": write, "ram": ram}
    table = [None] * 256
    for entry in OPCODES.replace("\n", "|").split("|"):
        if not entry.strip():
            continue
        op, name, mode, cycles = entry.split()
        op = int(op, 16)
        exec(_handler_source(op, name, mode, int(cycles)), namespace)
        table[op] = namespace[f"op_{op:02X}"]

    def make_illegal(op):
        def illegal():
            raise RuntimeError(f"Unsupported opcode ${op:02X} at ${(cpu.pc - 1) & 0xFFFF:04X}")
        return illegal
    return [h or make_illegal(i) for i, h in enumerate(table)]


STATE = ("a", "x", "y", "s", "pc", "c", "zv", "i", "d", "v", "nv", "cycles", "nmi_pending")
TAIL = 400                # cycles before the stop where no block is compiled (an address run one by one there is no block's start)


class CPU:
    __slots__ = ("a", "x", "y", "s", "pc", "c", "zv", "i", "d", "v", "nv", "cycles", "until", "nmi_pending",
                 "read", "write", "ram", "ops", "hooks", "jit")

    def __init__(self, read, write, ram):
        self.read, self.write, self.ram = read, write, ram
        self.ops = build_handlers(self, read, write, ram)
        self.hooks = {}           # pc -> function(cpu), called before the instruction at pc (True: the instruction is not run)
        self.jit = None           # jit.Compiler: the program ROM's code run as compiled blocks (the console sets it)
        self.a = self.x = self.y = 0
        self.s = 0xFD
        self.c = self.i = self.d = self.v = 0
        self.zv, self.nv = 1, 0
        self.i = 1
        self.pc = 0
        self.cycles = 0
        self.until = 0
        self.nmi_pending = False

    def state(self):
        return {name: getattr(self, name) for name in STATE}

    def set_state(self, state):
        for name in STATE:
            setattr(self, name, state[name])

    def reset(self):
        self.pc = self.read(0xFFFC) | (self.read(0xFFFD) << 8)
        self.s = (self.s - 3) & 0xFF
        self.i = 1
        self.cycles += 7

    def get_p(self):
        return ((self.nv & 0x80) | (self.v << 6) | 0x20 | (self.d << 3) | (self.i << 2) | ((self.zv == 0) << 1) | self.c)

    def set_p(self, p):
        self.nv = p & 0x80
        self.v = (p >> 6) & 1
        self.d = (p >> 3) & 1
        self.i = (p >> 2) & 1
        self.zv = 0 if p & 0x02 else 1
        self.c = p & 1

    def interrupt(self, vector, b_flag):
        """Push PC and P, set I, jump through the vector (BRK passes the B flag, NMI and IRQ do not)."""
        ram, s, pc = self.ram, self.s, self.pc
        ram[0x100 | s] = pc >> 8
        ram[0x100 | ((s - 1) & 0xFF)] = pc & 0xFF
        ram[0x100 | ((s - 2) & 0xFF)] = self.get_p() | b_flag
        self.s = (s - 3) & 0xFF
        self.i = 1
        self.pc = self.read(vector) | (self.read(vector + 1) << 8)

    def nmi(self):
        self.interrupt(0xFFFA, 0)
        self.cycles += 7

    def stop(self):
        """Make `run` return after the current instruction (an NMI request, for example)."""
        self.until = self.cycles

    def run(self, until):
        """Run instructions until the cycle counter reaches `until`; a pending NMI is taken between two instructions. With the
        compiler (jit.py), the program ROM runs in blocks, each only when all of it fits before `until`: the same instructions stop
        at the same place."""
        ops, read, hooks, jit = self.ops, self.read, self.hooks, self.jit
        if jit is not None:
            jit.sync(hooks)
            slots, blocks_of, seen = jit.slots, jit.blocks, jit.seen
            fixed, low = slots[1], slots[0]
            fixed_blocks, low_blocks = blocks_of(fixed), blocks_of(low)
        while True:
            self.until = until
            while self.cycles < self.until:
                pc = self.pc
                if pc in hooks and hooks[pc](self):
                    continue                     # (a hook that returns True stops before the instruction)
                if jit is not None and pc >= 0x8000:
                    if pc >= 0xC000:
                        if slots[1] is not fixed:
                            fixed = slots[1]
                            fixed_blocks = blocks_of(fixed)
                        blocks, bank = fixed_blocks, fixed
                    else:
                        if slots[0] is not low:
                            low = slots[0]
                            low_blocks = blocks_of(low)
                        blocks, bank = low_blocks, low
                    block = blocks.get(pc)
                    if block is None and self.cycles + TAIL <= self.until:
                        block = seen(pc, bank, blocks)   # (near the stop, the instructions run one by one: none compiled there)
                    if block and block(self):
                        continue
                self.pc = pc + 1
                spent = ops[read(pc)]()          # (not `self.cycles += ...`: a sprite DMA adds its own cycles during the instruction)
                self.cycles += spent
            if self.nmi_pending:
                self.nmi_pending = False
                self.nmi()
                continue
            if self.cycles >= until:
                return
