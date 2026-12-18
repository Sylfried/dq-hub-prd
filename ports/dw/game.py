"""What the port knows of Dragon Warrior's own code (addresses of the first version, PRG0; see the hooks listed in CLAUDE.md)."""

from . import script

WAIT_LOOP = 0xFF78       # WaitForNMI: LDA NMIStatus / BNE, the game waiting for the next frame
NMI_STATUS = 0x02        # not zero while the game waits for the NMI


def install_idle_skip(machine, stats=None):
    """When the game waits for the next frame, the cycle counter jumps to the end of the current run (vblank or end of frame).
    The program counter stays in the loop: the game's NMI handler only updates the screen when it interrupts WaitForNMI."""
    def hook(cpu):
        if cpu.ram[NMI_STATUS] and cpu.cycles < cpu.until:
            if stats is not None:
                stats["skipped"] = stats.get("skipped", 0) + cpu.until - cpu.cycles
            cpu.cycles = cpu.until
    script.chain(machine, WAIT_LOOP, hook)


# The text speed (Display > Text speed, as the dq456 port's): the game waits after each letter of a
# dialog, MessageSpeed ($E5: 0 fast, 1 normal, 2 slow) + 1 frames (TextToPPU, bank 1: LDX MessageSpeed / JSR WaitForNMI / DEX /
# BPL; the Japanese putc: LDX msg_speed / BEQ / JSR / DEX / BNE, msg_speed frames). Normal: as the game; fast: a frame at most;
# very fast: a frame every two letters; instant: no wait (the lines still scroll as the game scrolls them).
TEXT_WAIT_US, TEXT_WAIT_FRAMES_US, TEXT_AFTER_WAIT_US = 0xBA31, 0xBA33, 0xBA39      # (bank 1)
TEXT_WAIT_JP, TEXT_WAIT_FRAMES_JP, TEXT_AFTER_WAIT_JP = 0xC4C8, 0xC4CC, 0xC4D2     # (its fixed program, found in the ROM: tools)
MESSAGE_SPEED = 0xE5


def install_text_speed(machine, speed):
    """`speed()`: the setting (settings.CHOICES ("display", "text_speed"))."""
    from . import versions
    jp = versions.japanese(machine)
    frames_at, after = (TEXT_WAIT_FRAMES_JP, TEXT_AFTER_WAIT_JP) if jp else (TEXT_WAIT_FRAMES_US, TEXT_AFTER_WAIT_US)
    letters = [0]

    def hook(cpu):
        mode = speed()
        if mode == "normal":
            return False
        letters[0] += 1
        waits = cpu.ram[MESSAGE_SPEED] + (0 if jp else 1)          # (the frames the game would wait)
        if mode == "instant" or not waits or (mode == "very_fast" and letters[0] & 1):
            cpu.pc = after
            return True
        cpu.x = 1 if jp else 0                                       # (one frame: the loop runs once)
        cpu.pc = frames_at
        return True
    if jp:
        script.chain(machine, TEXT_WAIT_JP, hook, native=True)
    else:
        script.chain(machine, TEXT_WAIT_US, hook, bank=1)


# A new quest asks no message speed (the text speed is the menu's, Display > Text speed): after the name
# entry, its window skipped (NewQuest: LDA #MSG_NORMAL / STA MessageSpeed / JSR Dowindow WND_MSG_SPEED, at $F8D4), InitNewGame
# ($F8E3) given the game's normal speed, as that window chosen. The Japanese version asks it on its title screen: those rows
# hidden (japanese.install_no_speed_choice). The enhanced game only: the normal game asks it (as the NES does).
NAME_ENTERED, INIT_NEW_GAME, MSG_NORMAL = 0xF8D4, 0xF8E3, 1


def install_no_speed_window(machine):
    from . import japanese, versions
    if versions.japanese(machine):
        return japanese.install_no_speed_choice(machine)

    def hook(cpu):
        cpu.a, cpu.pc = MSG_NORMAL, INIT_NEW_GAME
        return True
    return script.chain(machine, NAME_ENTERED, hook)


# The game's font and window frame: tiles of the CHR bank FONT_BANK (4 KB), read from the player's ROM at runtime.
FONT_BANK = 1
FONT = {**{str(d): d for d in range(10)},
        **{chr(ord("a") + i): 0x0A + i for i in range(26)},
        **{chr(ord("A") + i): 0x24 + i for i in range(26)},
        " ": 0x5F, "'": 0x40, "’": 0x40, "‘": 0x50, "“": 0x3E, "”": 0x3F, "\"": 0x3F, "«": 0x3E, "»": 0x3F, "*": 0x41,
        ":": 0x44, ".": 0x47, ",": 0x48, "-": 0x49, "?": 0x4B, "!": 0x4C, ";": 0x4D, ")": 0x4E, "(": 0x4F, "▶": 0x42, "▼": 0x43}
FRAME = {"top_left": 0x64, "top": 0x62, "top_right": 0x67, "left": 0x61, "right": 0x66,
         "bottom_left": 0x65, "bottom": 0x68, "bottom_right": 0x69}
