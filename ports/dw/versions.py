"""The two versions of the game the port plays. Its modules are written with the addresses of Dragon Warrior (USA, PRG0); the
Japanese original, Dragon Quest (1986), runs the same program, moved around: 32 KB always in place (CNROM: `prg_banks` 0 and 1
at $8000 and $C000), part of its code and tables in the CHR ROM (copied to the RAM or read through the PPU when used), the same
zero page (the hero, the map, the battle), no cartridge RAM (passwords instead of adventure logs: japanese.py). The port plays it
as a game of its own (its own adventures, progress, history).

`code` gives where a routine of the US program is in the version played, `where` a table. The Japanese addresses were found by
lining up the two programs instruction by instruction (tools/versions_align.py) and checked in the game (tests/test_versions.py).
What has no Japanese address yet (the US text engine: the translation and the dialogs' history; the selection windows' cursor:
the pointer) is US only.
"""

from .core.cnrom import CNROM

US_VERSIONS = ("Dragon Warrior (USA)", "Dragon Warrior (USA) (Rev A)")      # (rom.KNOWN: the port's menu font and the names in it)

# US address (fixed bank $C000-$FFFF) or (bank, address) (the switched bank at $8000) -> the Japanese address.
CODE = {
    # rules.py: encounters, rewards, level up, end of battle, damage, the excellent move, turns, fights, shops, spells, items, death
    0xCDFD: 0xCC19, 0xCE01: 0xCC1D, 0xCE7C: 0xCC99,
    0xEA13: 0xE83C, 0xEA17: 0xE840, 0xEA2A: 0xE853, 0xEA4C: 0xE875, 0xEA50: 0xE879, 0xEA63: 0xE88C, 0xEA90: 0xE8B9, 0xEE54: 0xEC54,
    0xED20: 0xEB47, 0xE664: 0xE4AB, 0xE694: 0xE4DB, 0xE69A: 0xE4E1, 0xE651: 0xE498, 0xE615: 0xE45C, 0xE628: 0xE46F,
    0xEB1B: 0xE944, 0xE5CE: 0xE415, 0xE5D2: 0xE419, 0xE713: 0xE558,
    0xCF46: 0xCD63, 0xCD65: 0xCB7D, 0xCD82: 0xCB9A, 0xCD9F: 0xCBB7, 0xE96B: 0xE79B,
    0xD589: 0xD367, 0xD660: 0xD43E, 0xD6DB: 0xD4B9, 0xD6EC: 0xD4CA, 0xD818: 0xD5F6, 0xD827: 0xD605, 0xD85C: 0xD63A, 0xD86B: 0xD649,
    0xDA11: 0xD810, 0xE6ED: 0xE532, 0xDC3B: 0xDA29, 0xE7D6: 0xE61B, 0xEDCB: 0xEBD8,
    # script.py: Dowindow, DoDialogLoBlock / HiBlock, ResumeGamePlay, PlayCursedMusic; cheats.py: CheckInputs, LoadStats
    0xC6F0: 0xBFCC, 0xC7CB: 0xC416, 0xC7C5: 0xC410, 0xCFD9: 0xCDF6, 0xDFFA: 0xDDE5, 0xCA9F: 0xC905, 0xF050: 0xEE41,
    # debug.py: the map changed (the end of its routine)
    0xD986: 0xD74B,
    # progress.py, history.py: InitFight; game.py: WaitForNMI and its loop; speedrun.py: after the king's dialog of the end
    0xE4DF: 0xE328, 0xFF74: 0xAB9B, 0xFF78: 0xAB9F, 0xCC2A: 0xCA65,
    # banked: DoEndFight's second Dragonlord (bank 0), InitMusicSFX (bank 1; Japanese: its apu_play, A the same numbers),
    # TxtBtnPressed (bank 1; Japanese: its dialog's wait left, the menu's sound)
    (0, 0xBB8D): 0xF1D6, (1, 0x81A0): 0xF431, (1, 0xBA6D): 0xBEE3,
    # wide.py (bank 0): GetBlockID, HasCoverData, DoSprites' NPC part
    (0, 0xAC17): 0xAD95, (0, 0xAAE1): 0xAD52, (0, 0xB8F4): 0xBB00,
}
# Tables: (bank, offset in that 16 KB bank) of the US ROM -> of the Japanese ("chr": an offset in the CHR ROM).
TABLES = {
    (3, 0x35B5): (0, 0x01DF),        # GFXTilesTbl
    (3, 0x335B): (0, 0x009C),        # LevelUpTbl
    (0, 0x31AE): (0, 0x33B1),        # ResumeMusicTbl
    (0, 0x1991): (0, 0x004A),        # ShopItemsTbl
    (3, 0x2AE9): (1, 0x2912),        # ChkNewSpell's levels (CMP #level, 4 bytes apart)
    (1, 0x1DCD): ("chr", 0x708E),    # TreasureTbl (CHR bank 3: read through the PPU when a chest is opened)
    (1, 0x20CD): ("chr", 0x3F00),    # BaseStatsTbl (CHR bank 1: read through the PPU by LoadStats)
}
# The calls the port writes in its routines (script.Routine) that are not a JSR in the Japanese program.
SOUND_US = bytes((0x00, 0x04, 0x17))                  # BRK $04 $17: InitMusicSFX (bank 1)
SOUND_JP = bytes((0x20, 0x31, 0xF4))                  # JSR apu_play
RTS_JP = 0xABA3                                       # an RTS of the fixed program (WaitForNMI's)
# The free RAM the port's routines are written in (script.py): the US never uses $07C0-$07FF; the Japanese keeps its windows'
# background there, but uses its stack page only from $01FF down (never below $01C0 in play) and $0100-$0110 as a buffer.
ROUTINES_JP = {0x07C0: 0x0140, 0x07F0: 0x0170}
# The opened doors and taken chests: the US keeps them in the cartridge RAM ($600C-$602B), the Japanese in the zero page.
DOORS_AND_CHESTS_JP = 0x1A


def japanese(machine):
    return isinstance(getattr(machine, "mapper", None), CNROM)


def code(machine, address, bank=None):
    """Where the US routine `address` (of `bank` when it is in the switched bank) is in the version played; None when it has none."""
    if not japanese(machine):
        return address
    return CODE.get(address if bank is None else (bank, address))


def moved(machine, pc):
    """The address a hook sent the CPU to (written as the US address), in the version played."""
    if pc >= 0x8000 and japanese(machine):
        return CODE.get(pc, pc)
    return pc


def where(machine, table):
    """(bank, offset) of a US table (`table`: (bank, offset)) in the version played; bank "chr": the CHR ROM."""
    return TABLES[table] if japanese(machine) else table


def read(machine, table, count, rom=False):
    """`count` bytes of a table of the version played, as the console has them now (`rom`: as the player's ROM has them)."""
    bank, offset = where(machine, table)
    if bank == "chr":
        data = machine.mapper.chr_rom if rom else machine.ppu.chr_rom
    else:
        data = machine.mapper.prg_banks[bank]
    return bytes(data[offset:offset + count])
