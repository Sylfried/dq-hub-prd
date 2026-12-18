"""Small routines the port has the game run in its own code: a hook sends the CPU to a few instructions written in the internal
RAM the game never uses ($07C0-$07FF, after its window buffer), which call the game's subroutines (a jingle, a window, a dialog)
and jump back into its code. The game's own routines do all the work: the screen, the sound and the windows stay the game's.

Also `chain`: several of the port's hooks on one address (each module adds its own), at the address of the version played
(versions.py).
"""

from . import versions

CODE = 0x07C0                         # $07C0-$07FF: unused by the game (WinBufRAM ends at $07BF): the refusals there,
SIZE = 0x30
SHORT = 0x07F0                        # a short routine of the main loop here (cheats.py), so that neither writes over the other
                                      # (the Japanese version: elsewhere, versions.ROUTINES_JP)

# the game's routines (fixed bank; names of the community disassembly)
DO_WINDOW = 0xC6F0                    # Dowindow, its window in the byte after the JSR
DIALOG_LO, DIALOG_HI = 0xC7CB, 0xC7C5  # DoDialogLoBlock / DoDialogHiBlock, the entry in the byte after the JSR
RESUME_GAME_PLAY = 0xCFD9             # ResumeGamePlay: the player has the hand again
WAIT_FOR_NMI = 0xFF74                 # WaitForNMI: the next frame
CURSED_JINGLE = 0xDFFA                # PlayCursedMusic: MSC_CURSED, waits for its end, RTS
WND_DIALOG = 0x02


def chain(machine, address, hook, first=False, bank=None, native=False):
    """Adds `hook` (function(cpu) -> True when it moved the CPU) at `address` (the US one; of `bank`, a switched bank, for a
    routine there: the hook runs only while that bank is in), after (or before) the one already there. A hook writes the US
    addresses it sends the CPU to: they become the version's. False when the version played has no such routine. `native`: the
    address (and those the hook sends the CPU to) are the version's own (japanese.py)."""
    at = address if native else versions.code(machine, address, bank)
    if at is None:
        return False
    if native:
        pass
    elif versions.japanese(machine):
        hook = _moving(machine, hook)
    elif bank is not None:
        hook = _in_bank(machine, bank, hook)
    hooks = machine.cpu.hooks
    other = hooks.get(at)
    if other is None:
        hooks[at] = hook
        return True
    a, b = (hook, other) if first else (other, hook)

    def both(cpu):
        return a(cpu) or b(cpu)
    hooks[at] = both
    return True


def _moving(machine, hook):
    def moving(cpu):
        if hook(cpu):
            cpu.pc = versions.moved(machine, cpu.pc)
            return True
        return False
    return moving


def _in_bank(machine, bank, hook):
    mapper = machine.mapper

    def in_bank(cpu):
        return mapper.prg_slots[0] is mapper.prg_banks[bank] and hook(cpu)
    return in_bank


class Routine:
    """6502 code written piece by piece (with the US addresses); `run(cpu)` writes it into the free RAM for the version played and
    sends the CPU there (from a hook: return True). The stack is the game's as at the hook: the routine ends with a jump back into
    the game's code."""

    def __init__(self):
        self.steps = []

    def call(self, address, argument=None):
        self.steps.append((0x20, address, argument))                       # JSR address (and the byte Dowindow / DoDialog... read after it)
        return self

    def load_a(self, value):
        self.steps.append((0xA9, value, None))                             # LDA #value
        return self

    def sound(self, number):
        """InitMusicSFX (bank 1) as the game calls it: LDA #number, BRK $04 $17 (the Japanese: JSR apu_play)."""
        self.steps.append(("sound", number, None))
        return self

    def jingle_cursed(self):
        return self.call(CURSED_JINGLE)

    def window(self, number=WND_DIALOG):
        return self.call(DO_WINDOW, number)

    def dialog(self, entry, high=False):
        return self.call(DIALOG_HI if high else DIALOG_LO, entry)

    def jump(self, address, native=False):
        self.steps.append((0x4C, address, "native" if native else None))   # JMP address (`native`: the version's own address)
        return self

    def code(self, machine):
        out = bytearray()
        for op, value, argument in self.steps:
            if op == "sound":
                out += bytes((0xA9, value)) + (versions.SOUND_JP if versions.japanese(machine) else versions.SOUND_US)
                continue
            if op == 0xA9:
                out += bytes((op, value))
                continue
            address = value if argument == "native" else versions.code(machine, value)
            if address is None:
                raise ValueError(f"${value:04X}: not in this version of the game")
            out += bytes((op, address & 0xFF, address >> 8))
            if argument is not None and argument != "native":
                out.append(argument)
        return bytes(out)

    def run(self, machine, at=CODE):
        code = self.code(machine)
        if len(code) > (SIZE if at == CODE else 0x10 if at == SHORT else 0x0800 - at):
            raise ValueError("routine too long")
        if versions.japanese(machine):
            at = versions.ROUTINES_JP.get(at, at)
        machine.ram[at:at + len(code)] = code
        machine.cpu.pc = at
        return True


def wait_here(machine, address, native=False):
    """From a hook at `address`: the game waits there a frame (WaitForNMI), then comes back to it (its hook again). -> True."""
    return Routine().call(WAIT_FOR_NMI).jump(address, native).run(machine)
