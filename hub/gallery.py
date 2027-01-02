"""The gallery (#/gallery): the games' characters, monsters, title screens, tiles, maps, graphics and palettes, read
from the player's own files; nothing is written.

A model: its pictures (frames: indices into its palettes, one byte a pixel, 0 transparent), its orientations (the
directions it can face: the gallery turns it with the pointer, as the box of a game), its animations (the frames
of each orientation, how long each one shows, in the game's frames) and the animation the pointer plays on it.

Dragon Warrior (NES), from the player's ROM (tables, formats and addresses: the disassembly nmikstas/dragon-warrior-
disassembly, read as documentation):
- the characters of the maps: CharSpriteTbl (bank 0, $9334), four pages of 256 bytes, one a direction (up, right, down,
  left: SprtFacingBaseAddr); in a page 16 characters x 2 frames x 4 sprites (top left, top right, bottom left, bottom
  right) x 2 bytes (tile, attribute: palette, horizontal and vertical mirroring); their tiles in CHR bank 2 (the
  sprites' pattern table on the maps), their palettes RegSPPal ($9A8B: 4 palettes of 3 colours, the first one of each
  transparent). The frames alternate every 16 frames (DoSprites: CharLeftRight + 8);
- the monsters: EnSpritesPtrTbl (bank 1, $99E4: one pointer an enemy; its high bit set: the enemy mirrored left to
  right), their sprites (3 bytes each, TTTTTTTT VHYYYYYY XXXXXXPP, up to a 0: LoadEnemyGFX: y + $44, x - $1C, mirrored:
  x negated and the horizontal mirroring inverted, then + $84), their tiles in CHR bank 3, their palettes EnSPPals
  (bank 0, $9AAF: 12 bytes an enemy). Hit, the enemy flashes red five times (PaletteFlash: 3 frames as it is, then 2
  in RedFlashPal's red, $16); at rest a monster does not move (no animation while it waits);
- the Dragonlord's true form (LoadEndBossGFX, bank 0): 19 tiles of the background and 4 bytes of its attribute table
  (EndBossBGTiles, $BBF8: tile, address; the game takes 2 from the address of the tiles), 64 sprites put as they are
  in the sprite RAM (EndBossSPTiles, $BC3D), all in CHR bank 0, with their palettes
  EndBossPal1 (background, $BD41) and EndBossPal2 (sprites, $BD4F). Hit, its sprites flash red as the other
  monsters', and the palettes 1 to 3 of the background with them (FinalRedBGPal, $EF9F). The last sprite as its
  table has it, tile $FF, the tip of the tail under $FE: the game's loop (EBSpriteLoadLoop)
  takes a byte $FF for its end and puts the next one instead, tile $03, mostly hidden by the wing.
A model's animation at rest (idle: what the gallery plays under the pointer, and first in close-up): Dragon Warrior's
characters step in place even when they stand still (DoSprites alternates their frames every 16 frames whatever they
do), their monsters have none; the other animations play once, when asked.
Names: the game's names of the monsters in the hub's language (the language pack, else the ROM's English); the
characters', hub texts (gl.char.*); the others' too (gl.title.*, gl.block.*, gl.map.*, gl.sheet, gl.pal.*).
Title screens, tiles, maps, sheets and palettes: see their functions below (_dw_titles, _dw_tiles, _dw_maps...). A whole
screen or sheet (fit) keeps its own scale in close-up. The maps come apart from the models (models()["maps"]).

Dragon Quest (Famicom), a game of its own (everything Dragon Warrior has), from the player's ROM: the
same data in another program (CNROM: 32 KB of program at $8000, 32 KB of CHR ROM whose last 8 KB hold code and tables the game
copies into its RAM), read by the same functions through an image of it laid out as Dragon Warrior's (_dq_image: its tables
where `at` says, its CHR ROM as Dragon Warrior's four banks); what differs, below (DQ_*): its characters face one way, its water
has no shores, its Dragonlord's true form and its title screen are its own. Its names: Dragon Warrior's in the hub's language
(the same game: the pack of nes/dq1, else the English of the player's Dragon Warrior ROM when it is there).
"""
import base64, collections, functools, gzip, io, json, queue, re, struct, threading, time, zlib

from translation import sources
from translation.pack import Pack, fields, own_text, pack_path

from . import allies, encounters, gallery4, jukebox, library, maps4, tips

GAMES = ("famicom/dq1", "nes/dq1")
FPS = 60.0988                                            # the NES's frames a second (the durations are in frames)
KINDS = ("monsters", "tiles", "maps")   # (the Studio's pieces, "resources": the title screens and logo, the sheets, the palettes;
                                                    # the characters, on the maps, no tab of their own)
# Dragon Warrior: offsets in the PRG ROM (bank 0 at 0, bank 1 at $4000) and the CHR ROM; the tables of bank 0 are
# found through the game's own pointers to them (CharSpriteTblPtr $9332, RegSPPalPtr $9A24, EnSPPalsPtr $9A2A)
DW_POINTERS = {"chars": (0x1332, 0x9334), "sp_pal": (0x1A24, 0x9A8B), "en_pals": (0x1A2A, 0x9AAF),
               # the true form: LoadEndBossGFX's reads (LDA EndBossBGTiles,Y; LDA EndBossSPTiles,X), its palettes'
               # pointers (EndBossPal1Ptr, EndBossPal2Ptr) and the red one's (FnlRedBGPalPtr, bank 3: $C000 and up)
               "end_bg": (0x3B1D, 0xBBF8), "end_sp": (0x3B47, 0xBC3D), "end_bg_pal": (0x3D3F, 0xBD41),
               "end_sp_pal": (0x3D4D, 0xBD4F), "end_red": (0xEF9B, 0xEF9F),
               # the maps' blocks (GFXTilesPtr, bank 3), their palettes (OverworldPalPtr, TownPalPtr, DungeonPalPtr),
               # the maps (LDA MapDatTbl,Y; GetBlockID's LDA WrldMapPtrTbl,Y), the conversions of their blocks (DoWtrConv's
               # LDA GenBlkConvTbl,X; GetBlockID's LDA WrldBlkConvTbl,Y)
               "blocks": (0xF5B3, 0xF5B5), "pal_world": (0x1A1A, 0x9A46), "pal_town": (0x1A1C, 0x9A56), "pal_dungeon": (0x1A1E, 0x9A66),
               "maps": (0x2F82, 0x801A), "world": (0x2C5F, 0xA653), "gen_conv": (0x2B6E, 0x99F0), "world_conv": (0x2C91, 0x99E3),
               # the title screen (IntroGFXTblPtr), its palette (IntroPalPtr2, bank 2), its dragon (LDA DrgSprites,X, bank
               # 2), its starbursts (LDA StarburstPtrTbl,Y, bank 2)
               "intro": (0x3DCA, 0xBDCC), "intro_pal": (0xBDFD, 0xBDFF, 2), "intro_dragon": (0xBD0D, 0xBE0B, 2),
               "intro_bursts": (0xBD41, 0xBE2F, 2),
               # the maps' connections (CalcNextMap: CMP MapEntryTbl,X; LDA MapTargetTbl,X; CPX #$99: their bytes)
               "map_entry": (0xD94C, 0xF3C8), "map_target": (0xD95F, 0xF461),
               # the way the hero faces where one arrives (LDA MapEntryDirTbl,Y; the stairs down: right, the stairs up:
               # left, an edge: down, in the code; the Japanese original: always down, its hero facing no other way)
               "map_dir": (0xD97A, 0x9914),
               # the maps' music (LDA ResumeMusicTbl,X), characters (LDA NPCMobPtrTbl,Y: each map's moving ones, then
               # its static ones), the covered parts of four towns (LDA BrecCvrdDatPtr, GarinCvrdDatPtr, CantCvrdDatPtr,
               # RimCvrdDatPtr: pointers to them), the shops (LDA ShopItemsTbl,X), the prices (ItemCostTbl: the
               # pointers' table of bank 0; LDA KeyCostTbl,X; LDA InnCostTbl,X), the chests (CopyTrsrTbl: LDA
               # TreasureTbl,X, bank 1; LDX #$7B: its bytes - 1)
               "music": (0x3111, 0xB1AE), "npcs": (0x2FC2, 0x9734), "cover_08": (0x3056, 0x8012), "cover_09": (0x3065, 0x8014),
               "cover_0a": (0x3074, 0x8016), "cover_0b": (0x3083, 0x8018), "shops": (0xD67B, 0x9991), "costs": (0x0006, 0x9947),
               "key_costs": (0xD7F2, 0x9989), "inn_costs": (0xD89A, 0x998C), "treasures": (0x5955, 0x9DCD, 1),
               # the battles' background (LoadCombatBckgrnd: LDA CombatBckgndGFX,X; LDA CmbtBGPlcmntTbl,X), where the
               # enemies are met (LDA EnemyGroupsTbl,X; LDA OvrWrldEnGrid,X; LDA CaveEnIndexTbl,X)
               "battle_bg": (0xE3EF, 0x9C8F), "battle_order": (0xE413, 0xF397), "en_groups": (0xCF1C, 0xF54F),
               "en_grid": (0xCEAA, 0xF522), "en_caves": (0xCF02, 0xF542),
               # the enemies' stats (LoadEnemyStats: ADC EnStatTblPtr, bank 1, the pointer to EnStatTbl), the spells' costs
               # in MP (CheckMP: CMP SpellCostTbl,X, bank 0)
               "en_stats": (0x596A, 0x9E49, 1),
               # what the equipment gives (LoadStats: LDA WeaponsBonusTbl,X, ArmorBonusTbl,X, ShieldBonusTbl,X, bank 0)
               "weapon_bonus": (0xF0D6, 0x99CF, 0),
               "armor_bonus": (0xF0EA, 0x99D7, 0), "shield_bonus": (0xF0F7, 0x99DF, 0)}
DW_LINKS_SIZE = 0xD9A1                                   # (CPX #$99: the operand, 3 bytes an entry)
DW_TREASURES_SIZE = 0x5953                               # (LDX #$7B: the operand, 4 bytes an entry)
DW_ENEMIES = 0x4000 + 0x19E4                             # EnSpritesPtrTbl (bank 1)
DW_RED = 0x16                                            # RedFlashPal: every colour
DW_MAP_TILES, DW_BATTLE_TILES = 2, 3                     # CHR banks (4 KB) of the sprites on the maps, in battle
DW_MONSTERS = 39                                         # Slime ... Dragonlord's first form (the 40th, his true form: below)
DW_END_TILES = 0                                         # CHR bank of the true form (background and sprites)
DW_STEP = 16                                             # frames a step of the walk shows
DW_HIT = [3, 2] * 5                                      # as it is / red, five times
DIRECTIONS = ("up", "right", "down", "left")             # the pages of CharSpriteTbl
# The characters: (id, row of CharSpriteTbl (16 bytes: two frames), its directions: all four pages, or one page for
# those that always face one way: (direction, row) pairs), animated (the two frames alternate)
DW_CHARACTERS = (
    ("hero", 0x80, None, True), ("hero_weapon", 0x90, None, True), ("hero_shield", 0xA0, None, True),
    ("hero_both", 0xB0, None, True), ("hero_gwaelin", 0xC0, None, True), ("gwaelin", 0xD0, None, True),
    ("king", 0x40, (("down", 0x40),), True), ("dragonlord", 0xE0, None, True), ("wizard", 0x50, None, True),
    ("villager", 0x00, None, True), ("villager_woman", 0x60, None, True), ("fighter", 0x10, None, True),
    ("guard", 0x20, None, True), ("merchant", 0x30, None, True),
    ("sentry", None, (("right", 0x70), ("left", 0xF0)), False), ("trumpeter", None, (("right", 0x78), ("left", 0xF8)), False),
)
# Dragon Quest (Famicom): its tables (CPU addresses of its program, or ("chr", offset) in the part of its CHR ROM the game copies
# into its RAM: DQ_CHR3), as Dragon Warrior's (DW_POINTERS); names of the community disassembly segaloco/dq1disasm where they
# differ. Its program: tbl_sprites (one page: its characters face down), the palettes, the maps and their blocks (no water's
# shores: 24 blocks; GenBlkConvTbl's towns' and dungeons' parts after its own 16 bytes of the overworld's), the characters of
# the maps (their way of facing: none); copied into its RAM: the enemies' palettes, sprites and stats, the chests, the maps'
# connections, the battle's placement, dragonlord_load's tables and palettes, the title screen's (title_load_map's mappings,
# title's palette_title_menu: the menu shown)
DQ_VERSION = "Dragon Quest (Japan)"
DQ_CHR3 = 0x6000
DQ_TABLES = {"chars": 0xA838, "sp_pal": 0x8765, "en_pals": ("chr", 0x6E7D), "end_bg": ("chr", 0x7595), "end_sp": ("chr", 0x75DA),
             "end_bg_pal": ("chr", 0x76DB), "end_sp_pal": ("chr", 0x76E7), "end_red": 0xED90, "blocks": 0x81DF,
             "pal_world": 0x8720, "pal_town": 0x8730, "pal_dungeon": 0x8740, "maps": 0x9520, "world": 0x9430, "world_conv": 0x8257,
             "gen_conv": 0x8267 - 16, "intro": ("chr", 0x79AA), "intro_pal": ("chr", 0x7D16), "map_entry": ("chr", 0x710A),
             "map_target": ("chr", 0x71A3), "music": 0xB3B1, "npcs": 0xA938, "shops": 0x804A, "costs": 0x8000, "key_costs": 0x8042,
             "inn_costs": 0x8045, "treasures": ("chr", 0x708E), "battle_bg": 0x8789, "battle_order": ("chr", 0x705D),
             "en_groups": 0x817B, "en_grid": 0x814E, "en_caves": 0x816E, "stats": ("chr", 0x723C), "enemies": 0x80D8,
             "weapon_bonus": 0x8088, "armor_bonus": 0x8090, "shield_bonus": 0x8098}
DQ_ENEMY_BASE = 0x6AE2                                   # (its enemies' sprites: the pointers' 15 bits from there, in the CHR ROM)
DQ_COVERS = {0x08: 0xA22A, 0x09: 0xA3EC, 0x0A: 0xA4B4, 0x0B: 0xA676}   # (the covered parts: map_cover_data, as Dragon Warrior's)
DQ_COUNTS = {"links_count": 0x99, "treasures_count": 0x7B, "blocks_count": 24}
DQ_CHARACTERS = tuple((ident, row, fixed or (("down", row),), walks) for ident, row, fixed, walks in DW_CHARACTERS)
DQ_END_TILES = (4, 5)                                     # CHR banks (4 KB) of its true form: background, sprites (cnrom_bank_sec_02)
DQ_SHEETS = (0, 1, 4, 5)                                  # its graphics (the others: code and data)
DQ_START = {"map": 0x05, "x": 3, "y": 4, "dir": "down"}
JAPANESE = "famicom/dq1"     # its texts: its own, in Japanese, whatever the hub's language (ports/dw/japanese.py texts)
# Dragon Quest's letters (its font, the CHR ROM's bank 0; names of the disassembly's charmap): the digits, the hiragana, the
# small ones, the katakana it has (リ: the hiragana's), the marks; ゛ and ゜ are written on the row above their letter
# (window_putc_cont: tile_dakuten_lo, tile_handakuten_lo). Its dialog window (as the game draws it: 20 x 10 tiles at (6, 18)):
# 4 lines of 18 letters, each under its row of marks.
DQ_KANA = "あいうえおかきくけこさしすせそたちつてとなにぬねのはひふへほまみむめもやゆよらりるれろわをん"
DQ_FONT = {**{str(d): d for d in range(10)}, **{c: 0x0A + i for i, c in enumerate(DQ_KANA)}, "っ": 0x38, "ゃ": 0x39, "ゅ": 0x3A,
           "ょ": 0x3B, **{c: 0x3F + i for i, c in enumerate("メラロドルレコンタシホイマカム")}, "リ": 0x31, "ー": 0x4E, "。": 0x4F,
           ",": 0x50, "*": 0x55, ":": 0x58, " ": 0x5F, "?": 0x60, "!": 0x61, "「": 0x62,
           **{c: 0x63 + i for i, c in enumerate("HMPGE")}, **{c: 0x68 + i for i, c in enumerate("ミスキト")}, "…": 0x6C}
DQ_MARKS = {"\u3099": 0x51, "\u309A": 0x52}            # (゛ ゜ combining, above their letter)
DQ_MESSAGE = {"cols": 18, "rows": 4, "win": [6, 18, 20, 10], "line": 2, "screen": [32, 30]}                    # (a game whose names and texts are another's: its pack, the edit mode's)
_CACHE = {}


def games():
    """The games the gallery shows, with whether the player's files are there: [{key, ready}]."""
    out = []
    for k in GAMES:
        try:
            ready = bool(sources.nes_rom() if k == "nes/dq1" else sources.famicom_rom())
        except (OSError, ValueError):
            ready = False
        out.append({"key": k, "platform": k.split("/")[0], "game": k.split("/")[1], "ready": ready})
    for k in gallery4.DQ456_GALLERY:
        out.append({"key": k, "platform": k.split("/")[0], "game": k.split("/")[1], "ready": gallery4._dq456_ready(k)})
    return out


def _colours():
    from ports.dw.core.ppu import NES_COLOURS
    return ["#%02x%02x%02x" % tuple(int(c) for c in NES_COLOURS[i & 0x3F]) for i in range(64)]


def _tiles(chr_rom, bank):
    """The 256 tiles of a CHR bank of 4 KB: [8 rows of 8 colour numbers 0-3]."""
    out = []
    for t in range(256):
        o = bank * 0x1000 + t * 16
        lo, hi = chr_rom[o:o + 8], chr_rom[o + 8:o + 16]
        out.append([[((lo[y] >> (7 - x)) & 1) | (((hi[y] >> (7 - x)) & 1) << 1) for x in range(8)] for y in range(8)])
    return out


def _picture(sprites, tiles):
    """sprites [(x, y, tile, attribute)] -> (x, y, width, height, pixels: palette index (palette * 4 + colour), 0 where
    no sprite colours it): the first sprite in front, as on the NES."""
    x0, y0 = min(s[0] for s in sprites), min(s[1] for s in sprites)
    w, h = max(s[0] for s in sprites) + 8 - x0, max(s[1] for s in sprites) + 8 - y0
    px = bytearray(w * h)
    for x, y, tile, attr in reversed(sprites):
        pal, hflip, vflip = attr & 3, attr & 0x40, attr & 0x80
        rows = tiles[tile]
        for ty in range(8):
            row = rows[7 - ty if vflip else ty]
            for tx in range(8):
                c = row[7 - tx if hflip else tx]
                if c:
                    px[(y - y0 + ty) * w + x - x0 + tx] = pal * 4 + c
    return x0, y0, w, h, px


def _palettes(data, colours, red=False):
    """12 bytes (4 palettes of 3 colours) -> 16 colours (index palette * 4 + colour; 0 of each: transparent)."""
    out = []
    for p in range(4):
        out.append(None)
        out += [colours[DW_RED if red else data[3 * p + c]] for c in range(3)]
    return out


_PACKS = {}


def _pack(code):
    """The texts of Dragon Warrior's language pack in a language (English: what was corrected in the ROM's; Japanese: in Dragon Quest's, as the gallery has them: its pauses a
    new line), read again when it changes."""
    path = pack_path(JAPANESE if code == "ja-jp" else "nes/dq1", code)
    if not path.exists():
        return {}
    stamp = path.stat().st_mtime_ns
    if _PACKS.get(code, (None,))[0] != stamp:
        texts = Pack.load(path).texts
        if code == "ja-jp":
            texts = {k: own_text(e).replace("{wait}", "{wait}\n").replace("{pause}", "\n").strip("\n") for k, e in texts.items() if own_text(e)}
        _PACKS[code] = (stamp, texts)
    return _PACKS[code][1]


def _name(code, keys, english):
    """A name of the game in a language: the language pack's halves (an empty one: {empty}; a half ending with a
    hyphen joins the next one), else the ROM's English."""
    pack = _pack(code)
    parts = []
    for k in keys:
        mine = fields(pack.get(k)).get("text") if isinstance(pack.get(k), dict) else pack.get(k)
        parts.append("" if mine == "{empty}" else mine if mine else english.get(k, ""))
    out = ""
    for p in (x.strip() for x in parts if x and x.strip()):
        out = out[:-1] + p if out.endswith("-") else (out + " " + p if out else p)
    return out


def _dw_at(prg):
    """Dragon Warrior's tables (offsets in its PRG ROM) and what the readers need of its version."""
    at = {}
    for k, (o, expected, *bank) in DW_POINTERS.items():
        v, = struct.unpack_from("<H", prg, o)
        if v != expected:                                # (another version of the game: its tables elsewhere)
            raise ValueError("Dragon Warrior: its tables are not where the gallery reads them")
        at[k] = _dw_offset(v, *bank)
    at.update(stats=_dw_offset(struct.unpack_from("<H", prg, at["en_stats"])[0], 1), enemies=DW_ENEMIES, enemy_base=0x4000,
              links_count=prg[DW_LINKS_SIZE], treasures_count=prg[DW_TREASURES_SIZE], blocks_count=DW_BLOCKS, shores=1, japanese=0)
    return at


def _dw_models(rom):
    colours = _colours()
    japanese = rom.version == DQ_VERSION
    prg, chr_rom, at = _dq_image(rom) if japanese else (rom.prg, rom.chr, _dw_at(rom.prg))
    DW_CHARS, DW_SP_PAL, DW_EN_PALS = at["chars"], at["sp_pal"], at["en_pals"]
    map_tiles, battle_tiles = _tiles(chr_rom, DW_MAP_TILES), _tiles(chr_rom, DW_BATTLE_TILES)
    out = []
    sp_pal = _palettes(prg[DW_SP_PAL:DW_SP_PAL + 12], colours)
    for ident, row, fixed, walks in (DQ_CHARACTERS if japanese else DW_CHARACTERS):
        frames, anims, orients, poses = [], [], [], {}
        for direction, r in (fixed or [(d, row) for d in DIRECTIONS]):
            page = DIRECTIONS.index(direction) if not fixed else 0
            ids = []
            for f in range(2 if walks else 1):
                o = DW_CHARS + page * 256 + r + f * 8
                sprites = [((i & 1) * 8, (i >> 1) * 8, prg[o + 2 * i], prg[o + 2 * i + 1]) for i in range(4)]
                _, _, w, h, px = _picture(sprites, map_tiles)
                frames.append({"w": w, "h": h, "px": base64.b64encode(bytes(px)).decode(), "pal": 0})
                ids.append(len(frames) - 1)
            orients.append(direction)
            poses[direction] = ids[0]
            anims.append({"orient": direction, "frames": ids, "times": [DW_STEP] * len(ids)})
        out.append({"id": ident, "kind": "characters", "palettes": [sp_pal], "frames": frames, "orients": orients, "poses": poses,
                    "front": "down" if "down" in orients else orients[0],
                    "anims": [{"id": "walk", "steps": anims}] if walks else [], "idle": "walk" if walks else None, "name": None})
    for n in range(DW_MONSTERS):
        ptr, = struct.unpack_from("<H", prg, at["enemies"] + 2 * n)
        mirrored, o = bool(ptr & 0x8000), (ptr & 0x7FFF) + at["enemy_base"]
        sprites = []
        while prg[o]:
            tile, b1, b2 = prg[o], prg[o + 1], prg[o + 2]
            y, attr = (b1 & 0x3F) + 0x44, (b1 & 0xC0) | (b2 & 3)
            x = ((b2 >> 2) - 0x1C) & 0xFF
            if mirrored:
                x, attr = (-x) & 0xFF, attr ^ 0x40
            sprites.append(((x + 0x84) & 0xFF, y, tile, attr))
            o += 3
        x0, y0, w, h, px = _picture(sprites, battle_tiles)
        pal = prg[DW_EN_PALS + 12 * n: DW_EN_PALS + 12 * n + 12]
        frame = base64.b64encode(bytes(px)).decode()
        out.append({"id": "monster.%02d" % n, "n": n, "kind": "monsters", "palettes": [_palettes(pal, colours), _palettes(pal, colours, True)],
                    "frames": [{"w": w, "h": h, "px": frame, "pal": 0}, {"w": w, "h": h, "px": frame, "pal": 1}],
                    "orients": ["down"], "poses": {"down": 0}, "front": "down",
                    "anims": [{"id": "hit", "steps": [{"orient": "down", "frames": [0, 1] * 5, "times": DW_HIT}]}], "idle": None,
                    "at": [x0 - DW_BATTLE_AT[0], y0 + 1 - DW_BATTLE_AT[1]],
                    "name": ["enemy.%02d.1" % n, "enemy.%02d.2" % n], "article": "enemy.%02d.article" % n})
    if japanese:
        out.append(_dw_true_form(prg, _tiles(rom.chr, DQ_END_TILES[0]), at, colours, _tiles(rom.chr, DQ_END_TILES[1])))
    else:
        out.append(_dw_true_form(prg, _tiles(chr_rom, DW_END_TILES), at, colours))
    out[-2]["forms"] = [out[-2]["n"], out[-1]["n"]]          # (one sheet for both)
    where, stats = _dw_met(prg, at), at["stats"]
    for m in out:
        if m["kind"] in ("monsters", "forms"):
            m["scenes"] = where.get(m["n"], ["dungeon"])
            m["battle"] = m["scenes"][0]
            m["stats"] = dict(zip(DW_STATS, (prg[stats + 16 * m["n"] + i] for i in DW_STATS_AT)))
            r, d = prg[stats + 16 * m["n"] + 4], prg[stats + 16 * m["n"] + 5]
            m["resist"], m["dodge"] = [r >> 4, r & 0x0F, d >> 4], d & 0x0F      # (to SLEEP, STOPSPELL, HURT and HURTMORE: hub/allies.py nes)
            m["ai"] = prg[stats + 16 * m["n"] + 3]           # (its spells: EnSpell, the game's enemy turn reads it)
    out += _dq_titles(prg, rom.chr, at, colours) if japanese else _dw_titles(prg, chr_rom, at, colours)
    blocks = _dw_blocks(prg, chr_rom, at, colours)
    out += _dw_tiles(prg, at, blocks)
    out += _dw_sheets(rom.chr, colours, DQ_SHEETS if japanese else None)
    out += _dw_palettes(prg, at, colours)
    maps = _dw_maps(prg, at, blocks)
    maps["battle"] = _dw_battle(prg, chr_rom, at, colours)
    maps["encounters"], maps["party"] = encounters.dw(prg, at, maps), allies.nes(rom, japanese, colours)
    if japanese:
        maps["message"] = dict(DQ_MESSAGE, font=_dq_font(rom.chr))
    return out, maps


# --- the backgrounds of the battles (behind every enemy, as an option): on the overworld
# LoadCombatBckgrnd's 14 x 14 tiles (CombatBckgndGFX, the maps' background tiles, CHR bank 1), the palette of each 2 x 2
# from its first tile (AddBlocksToScreen: below $C1 the sky, 0; below $CA the green mountains, 1; below $DE the
# foreground, 2; the horizon, 3), the overworld's palette; elsewhere its blank tile ($5F) everywhere: black. Placed at
# the screen's (80, 64) (x: its tile + 10, y: + 8), the enemy's sprites a line under their y (the NES's), as the game
# shows them; behind the Dragonlord's true form the game draws none: the black of his first form's. ---
DW_BATTLE_AT, DW_BATTLE_SIZE, DW_BLANK_TILE = (80, 64), 14, 0x5F
DW_BATTLE_PALETTES = ((0xC1, 0), (0xCA, 1), (0xDE, 2), (0x100, 3))
# (every enemy shown on the background of where it is met) the overworld's: those of EnemyGroupsTbl's rows of OvrWrldEnGrid (8 x 8 zones, a nibble each; 0: its row 0), and the
# golem met there (EN_GOLEM); the others (dungeons' rows: CaveEnIndexTbl, the Dragonlord's castle $10 and $12,
# Hauksness $0D; the green dragon, the axe knight, both Dragonlords): black. The background drawn as LoadCombatBckgrnd
# does, a 2 x 2 block a frame from the middle outward (CmbtBGPlcmntTbl: x in the high nibble, y in the low one, in
# tiles).
DW_BATTLE_BLOCKS, DW_OUTSIDE_FIXED = 49, (0x18,)
# an enemy's stats (EnStatTbl, 16 bytes each: attack, defense, hit points, spells, its resistances to SLEEP (high 4
# bits) and STOPSPELL, to HURT (high 4 bits) and its dodge, experience, gold), those its window shows
# (as the hero's window, its 5 rows: HP, attack, defense, G, E))
DW_STATS, DW_STATS_AT = ("hp", "atk", "def", "gold", "exp"), (2, 0, 1, 7, 6)
# what the sheets and the quizzes say of a battle: the keys of the game's texts (the stats' names, the spells, the items that do something in a battle,
# ChkCmbtItemUsed, in the inventory's order: their names, two lines as the inventory's window)
DW_BATTLE_TEXTS = {
    "str": "window.status.02", "agi": "window.status.03", "lv": "window.popup.01", "hp": "window.popup.02", "mp": "window.popup.03", "gold": "window.popup.04", "exp": "window.popup.05",
    "spell_names": ["spell.%02d" % i for i in range(10)],
    "said": {"cast": "dialog.04.00", "none": "dialog.04.03", "never": "dialog.15.09", "hurt": "dialog.15.06", "asleep": "dialog.15.12", "stopped": "dialog.15.13"},      # (the spells': hub/web/casts.js)
    "items": [["item.17.1", "item.17.2"], ["item.19.1", "item.19.2"], ["item.25.1", "item.25.2"], ["item_b.02.1", "item_b.02.2"],
              ["item_b.00.1", "item_b.00.2"], ["item.26.1", "item.26.2"], ["item_b.01.1", "item_b.01.2"]]}
DW_BATTLE_ITEMS = ("herb", "scale", "flute", "ring", "belt", "harp", "necklace")
DW_FIGHT_MUSIC = {0: 0x0E, 0x26: 0x0F, 0x27: 0x0F}        # (InitFight: MSC_ENTR_FIGHT; MSC_END_BOSS, the Dragonlord's own: in the battle from his true form on, here with both)
DW_BATTLE_MUSIC = {k: "BGM%02d" % v for k, v in (("harp", 0x11), ("flute", 0x12), ("cursed", 0x17))}   # (the items': MSC_SILV_HARP...)
# the bosses: the game's fixed fights, the golem, the green dragon by Gwaelin, the
# axe knight by Erdrick's armor, the Dragonlord's two forms (EN_GOLEM, EN_GDRAGON, EN_AXEKNIGHT, EN_DRAGONLORD1 and 2)
DW_BOSSES = (0x18, 0x1E, 0x21, 0x26, 0x27)


def _dw_met(prg, at):
    """{enemy: where it is met: "outside" (the overworld), "dungeon"} (the overworld's grid of groups; the dungeons': CaveEnIndexTbl,
    and those of the Dragonlord's castle, Hauksness and his last floor, ChkFight2's)."""
    of = lambda rows: {prg[at["en_groups"] + 5 * r + k] for r in rows for k in range(5)}         # noqa: E731
    out = {}
    for n in of({v >> s & 0x0F for v in prg[at["en_grid"]: at["en_grid"] + 32] for s in (4, 0)}) | set(DW_OUTSIDE_FIXED):
        out.setdefault(n, []).append("outside")
    for n in of({*prg[at["en_caves"]: at["en_caves"] + 13], 0x10, 0x0D, 0x12}):
        out.setdefault(n, []).append("dungeon")
    return out


def _dw_battle(prg, chr_rom, at, colours):
    """{outside, dungeon: {w, h, px: base64 of palette indices, palette: 16 colours}}"""
    tiles, n = _tiles(chr_rom, DW_MAP_BG), DW_BATTLE_SIZE
    palette = _opaque(prg[at["pal_world"]: at["pal_world"] + 12], colours)
    out = {}
    for kind, ids in (("outside", prg[at["battle_bg"]: at["battle_bg"] + n * n]), ("dungeon", bytes([DW_BLANK_TILE]) * (n * n))):
        px = bytearray(64 * n * n)
        for ty in range(n):
            for tx in range(n):
                first = ids[(ty & ~1) * n + (tx & ~1)]
                pal = next(p for top, p in DW_BATTLE_PALETTES if first < top)
                for y, row in enumerate(tiles[ids[ty * n + tx]]):
                    for x, c in enumerate(row):
                        px[(ty * 8 + y) * 8 * n + tx * 8 + x] = pal * 4 + c
        out[kind] = {"w": 8 * n, "h": 8 * n, "px": base64.b64encode(bytes(px)).decode(), "palette": palette}
    order = prg[at["battle_order"]: at["battle_order"] + DW_BATTLE_BLOCKS]
    return {**out, "order": [[v >> 4, v & 0x0F] for v in order], "musics": DW_BATTLE_MUSIC, "music": DW_FIGHT_MUSIC, "texts": DW_BATTLE_TEXTS, "items": DW_BATTLE_ITEMS, "bosses": DW_BOSSES, "hero": _dw_hero(prg, at)}


def _dw_hero(prg, at):
    """What the equipment gives (LoadStats' tables): {weapons, armors, shields: their bonuses}."""
    return {"weapons": list(prg[at["weapon_bonus"]: at["weapon_bonus"] + 8]), "armors": list(prg[at["armor_bonus"]: at["armor_bonus"] + 8]),
            "shields": list(prg[at["shield_bonus"]: at["shield_bonus"] + 4])}


def _dw_offset(v, bank=0):
    """A CPU address of the game -> its offset in the PRG ROM: $C000 and up, bank 3; below, the bank swapped in."""
    return v if v >= 0xC000 else v - 0x8000 + bank * 0x4000


def _model(ident, kind, w, h, px, palette, name=None, **more):
    """A model of one picture at rest (no direction, no animation)."""
    m = {"id": ident, "kind": kind, "palettes": [palette], "frames": [{"w": w, "h": h, "px": base64.b64encode(bytes(px)).decode(), "pal": 0}],
         "orients": ["down"], "poses": {"down": 0}, "front": "down", "anims": [], "idle": None, "name": name}
    m.update(more)
    return m


def _opaque(data, colours, sprites=False):
    """12 bytes (4 palettes of 3 colours) -> 16 colours, the first of each the background's black (PAL_BLACK, $0F: the
    game writes it first in every palette), or transparent for sprites."""
    out = []
    for p in range(4):
        out.append(None if sprites else colours[0x0F])
        out += [colours[data[3 * p + c]] for c in range(3)]
    return out


# --- the title screen: DoIntroGFX writes the nametable and its attributes from IntroGFXTbl (a byte, or $F7 count byte:
# repeated, $FC: the end of a part); its tiles in CHR bank 0, the sprites' in bank 3 (Bank0ToNT0, Bank3ToNT1); the
# palette of the background IntroPalTbl2 (the text shown), the sprites' black ($0E) but $3F17, the starbursts' $37.
# DoIntroRoutine puts the dragon (DrgSprites, 9 sprites as they are) and, from its frames counter, the starbursts
# (StarburstPtrTbl: 12 frames of sprites of 3 bytes: y, tile, flips and x - $B4): at 32 (each frame twice), 160 and
# 192 (each once), every 256 frames: the screen's animation at rest. The logo: its rows 5 to 16. ---
DW_TITLE_BURSTS = (32, 160, 192)
DW_LOGO_ROWS = (5, 17)


def _dw_titles(prg, chr_rom, at, colours):
    bg_tiles, sp_tiles = _tiles(chr_rom, 0), _tiles(chr_rom, 3)
    nt, o = bytearray(), at["intro"]
    while len(nt) < 1024:                                # (the nametable 0 and its attribute table, $2000-$23FF)
        v = prg[o]
        o += 1
        if v == 0xF7:
            nt += bytes([prg[o + 1]]) * prg[o]
            o += 2
        elif v != 0xFC:
            nt.append(v)
    screen = bytearray(256 * 240)
    for r in range(30):
        for c in range(32):
            pal = (nt[960 + r // 4 * 8 + c // 4] >> ((r % 4) // 2 * 4 + (c % 4) // 2 * 2)) & 3
            rows = bg_tiles[nt[r * 32 + c]]
            for y in range(8):
                for x in range(8):
                    v = rows[y][x]
                    screen[(r * 8 + y) * 256 + c * 8 + x] = pal * 4 + v if v else 0
    sp_pal = bytes([0x0E] * 12)
    sp_pal = sp_pal[:5] + bytes([0x37]) + sp_pal[6:]           # ($3F17: palette 1, colour 3)
    palette = _opaque(prg[at["intro_pal"]: at["intro_pal"] + 12], colours) + _opaque(sp_pal, colours, True)

    def draw(base, sprites):
        out = bytearray(base)
        for y, tile, attr, x in reversed(sprites):
            rows = sp_tiles[tile]
            for ty in range(8):
                for tx in range(8):
                    v = rows[7 - ty if attr & 0x80 else ty][7 - tx if attr & 0x40 else tx]
                    if v and y + 1 + ty < 240 and x + tx < 256:
                        out[(y + 1 + ty) * 256 + x + tx] = 16 + (attr & 3) * 4 + v
        return out
    dragon = [tuple(prg[at["intro_dragon"] + 4 * i: at["intro_dragon"] + 4 * i + 4]) for i in range(9)]
    bursts = [_dw_offset(struct.unpack_from("<H", prg, at["intro_bursts"] + 2 * i)[0], 2) for i in range(12)]
    kinds = list(dict.fromkeys(bursts))
    frames = [draw(screen, dragon)]
    for b in kinds:
        sprites, q = [], b
        while prg[q] != 0xFF and len(sprites) < 64:
            y, tile, v = prg[q: q + 3]
            sprites.append((y, tile, (v & 0xC0) | 1, ((v & 0x3F) + 0xB4) & 0xFF))
            q += 3
        frames.append(draw(screen, dragon + sprites))
    shown, counter, ptr = [], 0, None                    # (DoIntroRoutine's counter and pointer, frame by frame)
    for _ in range(512):
        shown.append(0 if ptr is None else 1 + kinds.index(bursts[ptr]))
        if ptr is not None and (counter >= 0x80 or counter & 1):
            ptr = ptr + 1 if ptr < 11 else None
        counter = (counter + 1) & 0xFF
        if counter in DW_TITLE_BURSTS:
            ptr = 0
    steps, times = [], []
    for v in shown[256:]:                                # (the second round: as it goes on)
        if steps and steps[-1] == v:
            times[-1] += 1
        else:
            steps.append(v)
            times.append(1)
    out = []
    for ident, (r0, r1) in (("title_screen", (0, 30)), ("logo", DW_LOGO_ROWS)):
        w, h = 256, (r1 - r0) * 8
        m = _model("title." + ident, "resources", w, h, b"", palette, group="titles", fit=True)
        m["frames"] = [{"w": w, "h": h, "px": base64.b64encode(bytes(f[r0 * 8 * 256: r1 * 8 * 256])).decode(), "pal": 0} for f in frames]
        m["anims"], m["idle"] = [{"id": "shine", "steps": [{"orient": "down", "frames": steps, "times": times}]}], "shine"
        out.append(m)
    return out


# --- the maps' blocks (GFXTilesTbl: 4 tiles, top left to bottom right, and a palette, in CHR bank 1: the background's
# on the maps, Bank1ToNT0) and their palettes by kind of map (the first colour of each: the background's black) ---
DW_MAP_BG = 1
DW_BLOCKS = 39
DW_BLOCK_NAMES = ("grass", "sand", "hill", "stairs_up", "brick", "stairs_down", "swamp", "town", "cave", "castle", "bridge",
                  "trees", "chest", "barrier", "large_tile", "water", "stone", "door", "mountain", "weapon_shop", "inn",
                  "small_tile", "blank", "gwaelin") + ("water",) * 15
DW_SETS = ("world", "town", "dungeon")


def _dw_blocks(prg, chr_rom, at, colours):
    """{"px": [bytes of 16 x 16 palette indices], "palettes": {set: 16 colours}}"""
    tiles, px = _tiles(chr_rom, DW_MAP_BG), []
    for b in range(at["blocks_count"]):
        o = at["blocks"] + 5 * b
        pal, out = prg[o + 4] & 3, bytearray(256)
        for q in range(4):
            rows = tiles[prg[o + q]]
            for y in range(8):
                for x in range(8):
                    out[((q >> 1) * 8 + y) * 16 + (q & 1) * 8 + x] = pal * 4 + rows[y][x]
        px.append(bytes(out))
    return {"px": px, "palettes": {k: _opaque(prg[at["pal_" + k]: at["pal_" + k] + 12], colours) for k in DW_SETS}}


def _dw_sets(prg, at):
    """The blocks of each kind of map: outdoors (WrldBlkConvTbl), towns and castles (GenBlkConvTbl's second 16, and the
    throne room's border), dungeons (its last 8)."""
    return {"world": [prg[at["world_conv"] + i] for i in range(13)],
            "town": [prg[at["gen_conv"] + 16 + i] for i in range(16)] + [0x15],
            "dungeon": [prg[at["gen_conv"] + 32 + i] for i in range(8)]}


def _dw_tiles(prg, at, blocks):
    """The blocks by kind of map, as each shows them (its palette): outdoors (its water with its shores: GenBlkConvTbl's
    first 16), towns and castles, dungeons."""
    groups = _dw_sets(prg, at)
    if at["shores"]:
        groups["world"] += [prg[at["gen_conv"] + i] for i in range(1, 16)]
    out = []
    for group, ids in groups.items():
        for b in dict.fromkeys(ids):
            if b >= at["blocks_count"]:
                continue
            shores = [s for i, s in enumerate(("top", "left", "right", "bottom")) if b >= 0x18 and (b - 0x17) & (1 << i)]
            out.append(_model(f"tile.{group}.{b:02x}", "tiles", 16, 16, blocks["px"][b], blocks["palettes"][group],
                              group=group, block=DW_BLOCK_NAMES[b], shores=shores))
    return out


# --- the maps (MapDatTbl: the data, its columns - 1, rows - 1, its border's block): the overworld's rows (WrldMapPtrTbl:
# a byte a run: its block in the high 4 bits, its length - 1 in the low ones), WrldBlkConvTbl, its water with its
# shores as DoWtrConv finds them (the blocks beside it that are not water or bridge); the others 2 blocks a byte, the
# high 4 bits first, their rows a whole number of bytes, through GenBlkConvTbl from the town's part (maps below $0F) or
# the dungeons' (from $0F), the towns' 16 blocks (maps below $0C) or 8 (GetBlockID): as at the start of the game
# (chests closed, doors shut, Gwaelin in her cave, the passage behind the Dragonlord's throne not found, no bridge of
# the rainbow). Their names: hub texts (gl.map.*), their groups: as the menu shows them. ---
DW_MAPS = {                                             # map number: (id, its name's hub text and number)
    0x01: ("world", None), 0x04: ("tantegel", None), 0x05: ("tantegel_throne", None), 0x0C: ("tantegel_cellar", None),
    0x08: ("brecconary", None), 0x09: ("garinham", None), 0x07: ("kol", None), 0x0B: ("rimuldar", None),
    0x0A: ("cantlin", None), 0x03: ("hauksness", None), 0x02: ("charlock", None),
    **{0x0F + i: ("charlock_b", i + 1) for i in range(6)}, 0x06: ("charlock_bottom", None), 0x15: ("swamp_cave", None),
    0x16: ("mountain_cave", 1), 0x17: ("mountain_cave", 2), **{0x18 + i: ("garin_grave", i + 1) for i in range(4)},
    0x1C: ("erdrick_cave", 1), 0x1D: ("erdrick_cave", 2), 0x0D: ("rain_shrine", None), 0x0E: ("rainbow_shrine", None)}
# Dragon Quest's places its own texts name (its dialogs: the game's things in its language): the maps
# of a named place show its name (map "place"), their part in the hub's words (gl.mappart.*); the others, the hub's names.
DQ_PLACES = {"tantegel": "ラダトームのおしろ", "tantegel_throne": "ラダトームのおしろ", "tantegel_cellar": "ラダトームのおしろ",
             "brecconary": "ラダトーム", "garinham": "ガライ", "kol": "マイラ", "rimuldar": "リムルダール", "cantlin": "メルキド",
             "hauksness": "ドムドーラ", "garin_grave": "ガライのはか"}
# The proper names a walkthrough marks ({place.<id>|its words}, {char.<id>|...}: hub/web/app.js t), as Dragon Quest's texts
# write them; its items' and monsters' are its own (japanese_names).
DQ_CHARACTERS_NAMED = {"gwaelin": "ローラひめ", "king": "ラルス16せい", "dragonlord": "りゅうおう"}   # (its characters it names)
DQ_GROUPS = {"tantegel": "ラダトーム"}                         # (the maps' groups named by a place)
DQ_NAMES = {"place.tantegel": "ラダトーム", "place.brecconary": "ラダトーム", "place.garinham": "ガライ", "place.garin": "ガライ",
            "place.kol": "マイラ", "place.rimuldar": "リムルダール", "place.cantlin": "メルキド", "place.hauksness": "ドムドーラ",
            "char.gwaelin": "ローラ", "char.princess_gwaelin": "ローラひめ"}
DW_MAP_GROUPS = (("alefgard", (0x01,)), ("tantegel", (0x04, 0x05, 0x0C, 0x08)), ("towns", (0x09, 0x07, 0x0B, 0x0A, 0x03)),
                 ("charlock", (0x02, 0x0F, 0x10, 0x11, 0x12, 0x13, 0x14, 0x06)),
                 ("caves", (0x15, 0x16, 0x17, 0x18, 0x19, 0x1A, 0x1B, 0x1C, 0x1D, 0x0D, 0x0E)))
DW_HIDDEN_STAIRS = (0x02, 10, 1)                        # (the Dragonlord's castle: the stairs behind his throne, a barrier until found)


def _dw_maps(prg, at, blocks):
    """{blocks: [base64 of 16 x 16 palette indices], palettes: {set: 16 colours}, groups: [{id, maps: [{id, name, n, set,
    w, h, cells: base64 of w x h blocks, border: the block beyond it, ring: the world's blocks around it (top, bottom,
    left, right)}]}], zones: {map: [{x, y, w, h, to: [map, x, y], sound: the jukebox's id of its sound}]}: the places that lead
    elsewhere (MapEntryTbl, MapTargetTbl: stairs down and entrances one way, stairs up the other; the edges one can walk
    off)}, gold: the G of the game's prices; each map also: music (the jukebox's id), npcs: [{model, slot, x, y, dir,
    mobile, service}], chests: [{x, y, sound, and what is in it: name, gold: [least, most], chance}], cover (_dw_life)"""
    def word(o):
        return struct.unpack_from("<H", prg, o)[0]
    maps = {}
    for n in DW_MAPS:
        e = at["maps"] + 5 * n
        cols, rows = prg[e + 2] + 1, prg[e + 3] + 1
        n0, hx, hy = DW_HIDDEN_STAIRS
        hidden = False
        if n == 0x01:
            runs = []
            for y in range(rows):
                o, row = _dw_offset(word(at["world"] + 2 * y)), []
                while len(row) < cols:
                    row += [prg[o] >> 4] * ((prg[o] & 0x0F) + 1)
                    o += 1
                runs.append(row[:cols])
            wet = lambda t: t in (0x4, 0xB)               # (water, bridge)
            cells = []
            for y in range(rows):
                for x in range(cols):
                    t = runs[y][x]
                    if t != 0x4 or not at["shores"]:
                        cells.append(prg[at["world_conv"] + t])
                        continue
                    i = (4 if x < cols - 1 and not wet(runs[y][x + 1]) else 0) + (2 if x > 0 and not wet(runs[y][x - 1]) else 0) \
                        + (1 if y > 0 and not wet(runs[y - 1][x]) else 0) + (8 if y < rows - 1 and not wet(runs[y + 1][x]) else 0)
                    cells.append(prg[at["gen_conv"] + i])
            kind = "world"
            # around it (TrgtOutOfBounds): water, its shore toward the land beside it
            land = lambda x, y: not wet(runs[y][x])
            water = lambda i, near: prg[at["gen_conv"] + (i if near else 0)] if at["shores"] else prg[at["world_conv"] + 0x4]
            ring = {"top": [water(8, land(x, 0)) for x in range(cols)], "bottom": [water(1, land(x, rows - 1)) for x in range(cols)],
                    "left": [water(4, land(0, y)) for y in range(rows)], "right": [water(2, land(cols - 1, y)) for y in range(rows)]}
        else:
            data, per = _dw_offset(word(e)), (cols + 1) // 2
            base, mask = (0x10 if n < 0x0F else 0x20), (0x0F if n < 0x0C else 0x07)
            cells = []
            for y in range(rows):
                for x in range(cols):
                    v = prg[data + y * per + x // 2]
                    cells.append(prg[at["gen_conv"] + base + ((v >> 4 if x % 2 == 0 else v) & mask)])
            hidden = n == n0 and hx < cols and hy < rows and cells[hy * cols + hx] == 0x05
            if hidden:
                cells[hy * cols + hx] = 0x0D
            kind, ring = ("town" if n < 0x0F else "dungeon"), None
        ident, num = DW_MAPS[n]
        maps[n] = {"id": f"{ident}{num or ''}", "name": ident, "n": num, "number": n, "set": kind, "w": cols, "h": rows,
                   "cells": base64.b64encode(bytes(c if c < at["blocks_count"] else 0x16 for c in cells)).decode(),
                   "border": prg[e + 4], "ring": ring, "_cells": cells,
                   "changes": [{"x": hx, "y": hy, "block": 0x05, "when": "passage"}] if hidden else []}
    links = []                                          # MapEntryTbl -> MapTargetTbl (stairs up: the other way)
    for i in range(0, at["links_count"], 3):
        a, b = prg[at["map_entry"] + i: at["map_entry"] + i + 3], prg[at["map_target"] + i: at["map_target"] + i + 3]
        if a[0] in maps and b[0] in maps:
            stairs = maps[a[0]]["_cells"][a[2] * maps[a[0]]["w"] + a[1]] == DW_STAIRS_DOWN or tuple(a) == DW_HIDDEN_STAIRS
            d = DW_DOWN if "map_dir" not in at else DW_RIGHT if stairs else prg[at["map_dir"] + i // 3] & 3
            links.append({"a": [maps[a[0]]["id"], a[1], a[2]], "b": [maps[b[0]]["id"], b[1], b[2]], "d": d})
    # the places of each map that lead elsewhere, where the game changes maps: the entrances
    # and stairs down of MapEntryTbl (CalcNextMap), the stairs up of MapTargetTbl (CheckStairs; its other places are
    # only where one arrives), and beyond its edges the blocks one walks onto from the edge to leave it (ChkSpecialLoc,
    # CheckMapExit: to the place of its first connection in MapTargetTbl; CheckCollision: a block below BLK_LRG_TILE,
    # $0E, can be walked on, the border's too: the edge's block and the one beyond); those side by side that lead to the
    # same place: one zone
    zones = {}
    for m in maps.values():
        to, faces = {}, {}
        w, h, cells = m["w"], m["h"], m["_cells"]
        for l in links:
            if l["a"][0] == m["id"]:
                to.setdefault(tuple(l["b"]), set()).add((l["a"][1], l["a"][2]))
                faces[tuple(l["b"])] = l["d"]
            if l["b"][0] == m["id"] and cells[l["b"][2] * w + l["b"][1]] == DW_STAIRS_UP:
                to.setdefault(tuple(l["a"]), set()).add((l["b"][1], l["b"][2]))
                faces[tuple(l["a"])] = DW_DOWN if "map_dir" not in at else DW_LEFT
        out = next((l["a"] for l in links if l["b"][0] == m["id"]), None)
        zones[m["id"]] = [dict(z, to=list(dest), d=faces[dest], sound=DW_CHANGE_SOUND) for dest, spots in to.items() for z in _runs(spots)]
        # (the edges one can walk off: one zone all around the map, wherever the game lets one leave it)
        if out and m["id"] != "world" and m["border"] < DW_WALL and any(
                cells[y * w + x] < DW_WALL for y in range(h) for x in range(w) if x in (0, w - 1) or y in (0, h - 1)):
            zones[m["id"]].append({"x": -1, "y": -1, "w": w + 2, "h": h + 2, "to": list(out), "d": DW_DOWN, "sound": DW_CHANGE_SOUND, "ring": True})
    # where one enters each map by default (a character walked starts there): its first connection
    # in MapTargetTbl (where the game also leads when one leaves the map by its edge), else the top of its stairs down
    # (a map upstairs); the world: where one comes out of the castle of the game's start
    by_id = {m["id"]: m for m in maps.values()}

    def entry(mid):                                     # -> (the place one comes from, the place one arrives at)
        for l in links:
            if l["b"][0] == mid:
                return l["a"], l["b"]
        for l in links:
            o = by_id[l["b"][0]]
            if l["a"][0] == mid and o["_cells"][l["b"][2] * o["w"] + l["b"][1]] == DW_STAIRS_UP:
                return l["b"], l["a"]
        return None, None
    for m in maps.values():
        m["entry"] = entry(m["id"])[1][1:] if entry(m["id"])[1] else None
    start = DQ_START if at["japanese"] else DW_START
    mid = maps[start["map"]]["id"]
    for _ in range(len(maps)):
        came = entry(mid)[0]
        if not came or came[0] == "world":
            if came and "world" in by_id:
                by_id["world"]["entry"] = came[1:]
            break
        mid = came[0]
    raw = _dw_life(prg, at, maps)
    triggers = _dw_triggers(maps, zones)
    for m in maps.values():
        del m["_cells"]
    codes = lambda o, first: [c for p in range(4) for c in [first] + list(prg[o + 3 * p: o + 3 * p + 3])]
    return {"blocks": [base64.b64encode(b).decode() for b in blocks["px"]], "palettes": blocks["palettes"],
            "groups": [{"id": g, "maps": [maps[n] for n in ns]} for g, ns in DW_MAP_GROUPS], "zones": zones,
            "gold": DW_GOLD_NAME, "triggers": triggers,
            "fade": {"nes": _colours(), "codes": {k: codes(at["pal_" + k], DW_BLACK) for k in DW_SETS}, "sprites": codes(at["sp_pal"], None),
                     "frames": DW_FADE_FRAMES, "out": DW_FADE_OUT, "in": DW_FADE_IN},
            "roof": DW_ROOF, "talk": DW_TALK_SOUND, "opened": DW_OPENED, "editor": _dw_editor(prg, at),
            "start": dict(start, map=maps[start["map"]]["id"]), "_raw": raw}


# --- the map editor of the tiles' tab: the blocks of each kind of map (without the water's
# shores), the water and its shores as DoWtrConv draws them on the world (GenBlkConvTbl's first 16, by the sides where
# the block beside it is neither water nor bridge: top 1, left 2, right 4, bottom 8; beyond the map: water), the
# block an empty place has (the world: water; a town: grass; a dungeon: the dark) ---
def _dw_editor(prg, at):
    sets = {k: list(dict.fromkeys(b for b in v if b < at["blocks_count"])) for k, v in _dw_sets(prg, at).items()}
    water = [prg[at["gen_conv"] + i] for i in range(16)] if at["shores"] else [prg[at["world_conv"] + 0x4]] * 16
    return {"sets": sets, "water": water, "wet": [prg[at["world_conv"] + 0x4], prg[at["world_conv"] + 0xB]],
            "base": {"world": water[0], "town": prg[at["gen_conv"] + 16], "dungeon": prg[at["gen_conv"] + 32 + 7]}}


# --- a change of maps, as the game fades (PalFadeOut, PalFadeIn): every 4 frames the palettes
# again, each colour minus $10, $20... (LoadPalData: below 0, black $0F): out from $00 to $40, in from $30 to $00. Under
# a roof (ChkCoveredArea): from outside, the covered blocks are drawn as small tiles, BLK_SML_TILES, and the characters
# under them not at all; from inside, the others as a black block, BLK_BLANK, beyond the map too (HasCoverData: out of
# it, not covered). ---
DW_BLACK, DW_FADE_FRAMES, DW_FADE_OUT, DW_FADE_IN = 0x0F, 4, [0x00, 0x10, 0x20, 0x30, 0x40], [0x30, 0x20, 0x10, 0x00]
DW_ROOF = {"outside": 0x15, "inside": 0x16}
DW_OPENED = 0x04                                         # (BLK_BRICK) a chest taken, a door opened: a brick floor until one leaves the map
                                                         # (GetBlockID: TrsrXPos, DoorXPos)
DW_TALK_SOUND = "SE%02d" % (0x90 - 0x7F)                 # SFX_TEXT: the beep of a message being written
                                                         # (a click on a character without a service)


# --- the triggers: the game's events that change a map, at the place where the player makes them
# happen. The rainbow drop used at (65, 49) of the world (ChkDrop): MSC_RNBW_BRDG, the water's colour (palette 0, colour
# 3: $3F03) through $21-$2C four times then $11, 5 frames each (BuildBridgeLoop), then the bridge at (64, 49)
# (ChkRnbwBrdg); the search behind the Dragonlord's throne (SrchPassage, (10, 1)): the stairs down there, the barrier
# until then (GetBlockID); Gwaelin rescued in the swamp cave (MSC_PRNCS_LOVE; her block: brick, GetBlockID), then
# brought back to the king (in the throne room beside him); the Dragonlord defeated (MSC_VICTORY): gone from his floor,
# Tantegel's ground floor as after him. Each: {id, map, x, y, sound, after: the one before it, flash}; what they change:
# the maps' changes {x, y, block, when}, characters (when, unless) and zones (when). ---
DW_BRIDGE_AT, DW_BRIDGE, DW_BRIDGE_BLOCK = (65, 49), (64, 49), 0x0A
DW_BRIDGE_FLASH = ([0x21 + i for i in range(12)] * 4 + [0x11], 3, 5)
DW_GWAELIN_BLOCK, DW_BRICK = 0x17, 0x04
DW_JINGLES = {"bridge": 0x13, "gwaelin": 0x16, "dragonlord": 0x19}


def _dw_triggers(maps, zones):
    out, by = [], {m["id"]: m for m in maps.values()}
    jingle = lambda k: "BGM%02d" % DW_JINGLES[k]
    world, (bx, by_) = by.get("world"), DW_BRIDGE
    if world and bx < world["w"] and by_ < world["h"]:
        colours, index, frames = DW_BRIDGE_FLASH
        world["changes"].append({"x": bx, "y": by_, "block": DW_BRIDGE_BLOCK, "when": "bridge"})
        out.append({"id": "bridge", "map": "world", "x": DW_BRIDGE_AT[0], "y": DW_BRIDGE_AT[1], "sound": jingle("bridge"),
                    "flash": {"index": index, "colours": [_colours()[c] for c in colours], "frames": frames}})
    n0, hx, hy = DW_HIDDEN_STAIRS
    castle = maps.get(n0)
    if castle and any(c["when"] == "passage" for c in castle["changes"]):
        for z in zones.get(castle["id"], []):
            if z["x"] <= hx < z["x"] + z["w"] and z["y"] <= hy < z["y"] + z["h"]:
                z["when"] = "passage"
        out.append({"id": "passage", "map": castle["id"], "x": hx, "y": hy})
    cave = by.get("swamp_cave")
    if cave and DW_GWAELIN_BLOCK in cave["_cells"]:
        i = cave["_cells"].index(DW_GWAELIN_BLOCK)
        cave["changes"].append({"x": i % cave["w"], "y": i // cave["w"], "block": DW_BRICK, "when": "gwaelin"})
        out.append({"id": "gwaelin", "map": "swamp_cave", "x": i % cave["w"], "y": i // cave["w"], "sound": jingle("gwaelin")})
        back = next((n for m in maps.values() for n in m["npcs"] if n.get("when") == "gwaelin_back"), None)
        if back:
            out.append({"id": "gwaelin_back", "map": _map_of(maps, back), "x": back["x"], "y": back["y"], "after": "gwaelin"})
    for m in maps.values():
        lord = next((n for n in m["npcs"] if n["model"] == "dragonlord" and n.get("unless") == DW_DEAD), None)
        if lord:
            out.append({"id": DW_DEAD, "map": m["id"], "x": lord["x"], "y": lord["y"], "sound": jingle("dragonlord")})
    return out


def _map_of(maps, npc):
    return next(m["id"] for m in maps.values() if npc in m["npcs"])


# --- what lives on the maps, as at the start of the game: their music; their characters (NPCMobPtrTbl:
# the maps $04 to $0E, a table of moving ones then one of static ones, 3 bytes each: NNNXXXXX _DDYYYYY and the byte of
# what they say; NNN their kind (GetNPCSpriteIndex: the wizard is the Dragonlord on the Dragonlord's last floor, the
# woman Gwaelin in the throne room, where she is only once brought back: LoadMapNPCs takes her out, NPC $27), DD the
# way they face); the covered parts of four towns (a nibble a block as their maps, bit 3: under a roof; one does not
# walk from inside to outside: NPC movement); the services of those who offer one (the byte of what they say, the
# talk routine's: weapons and armour shops $00-$06, tool shops $07-$0B, keys $0C-$0E, fairy water $0F-$10, inns
# $11-$15; the curse remover $67, the wizard who restores the MP $6A, the guardians of the staff of rain and of the
# rainbow drop $6C, $6D, the king $6E); the chests (TreasureTbl: map, x, y, treasure; a chest block of no entry:
# nothing to take, DoTake); the doors and the sound of one opening. The names of the items: the game's in the hub's language, by ItemCostTbl's order (the
# inventory's names in their own order: PlyrInvConvTbl, WpnShopConvTbl). ---
DW_NPC_KINDS = ("villager", "fighter", "guard", "merchant", "king", "wizard", "villager_woman", "sentry")
DW_NPC_AS = {(0x06, 5): "dragonlord", (0x05, 6): "gwaelin"}   # (map, kind): another model
# what changes them (the gallery's triggers, below): Gwaelin in the throne room once brought back (LoadMapNPCs takes her
# out, NPC $27, until then); the Dragonlord dead, none on his last floor (LoadMapNPCs) and Tantegel's ground floor its
# other table (NPCMobPtrTbl's 12th, TaDLMobTbl), its wizards and guards on duty as GetNPCSpriteIndex draws them then
# (row $F0: the guard facing left; $70: facing right; their trumpets only in the ending)
DW_NPC_WHEN = {(0x05, 0x27 // 3): "gwaelin_back"}
DW_DEAD, DW_NPC_AFTER = "dragonlord", 11
DW_NPC_DEAD = {5: ("sentry", "left"), 7: ("sentry", "right")}
DW_ITEM_NAMES = ["item.%02d" % i for i in range(18)] + ["item.21", "item.18", "item.22", "item.20", "item.19", "item.25",
                 "item_b.02", "item_b.03", "item.29", "item_b.00", "item.26", "item_b.01", "item.28", "item.27", "item.30"]
DW_FAIRY_WATER, DW_KEYS_MAX = 0x14, 6                    # (FairyDialog: 38 gold, as ItemCostTbl; ChkBuyKey: CMP #$06)
DW_SERVICES = {0x67: {"kind": "curse", "items": [0x1B, 0x1D]}, 0x6A: {"kind": "mp"},
               0x6C: {"kind": "trade", "give": [0x1F], "take": [0x1C]}, 0x6D: {"kind": "trade", "give": [0x20], "take": [0x1E, 0x1F], "need": [0x19]},
               0x6E: {"kind": "save"}, 0x6F: {"kind": "love", "give": [0x1A]}}
# the treasures: an item (its ItemCostTbl index: the treasure's + $0F; Erdrick's sword and tablet apart), gold (its
# base and the random part added: ChkTrsrGold1-5), the death necklace (1 in 32: AND #$1F; else GetDthNeckGold's gold)
DW_TREASURE_ITEMS = {0x11: "item.06", 0x17: "item.24"}
DW_TREASURE_GOLD = {0x12: (5, 15), 0x13: (6, 7), 0x14: (10, 7), 0x15: (500, 255), 0x16: (120, 0)}
DW_NECKLACE, DW_NECKLACE_CHANCE, DW_NECKLACE_GOLD = 0x0E, 32, (100, 31)
DW_CHEST = 0x0C
DW_CHEST_SOUND = "SE%02d" % (0x93 - 0x7F)                # SFX_TRSR_CHEST (GetTreasure)
DW_DOOR, DW_DOOR_SOUND = 0x11, "SE%02d" % (0x94 - 0x7F)  # BLK_DOOR; SFX_DOOR (the DOOR command, as it opens one)
DW_GOLD_NAME = ["window.popup.04"]                       # (G)


def _item(i):
    return {"name": [DW_ITEM_NAMES[i] + ".1", DW_ITEM_NAMES[i] + ".2"]}


# --- the glossary's items (every item of the game by kind, debug ones left out; each shown once owned,
# or by hand): weapon, shield, armor, helmet, accessory, tool (consumables), key (important items). Dragon Warrior's:
# ItemCostTbl's order (DW_ITEM_NAMES; the ball of light and the tablet are no items of the bag), their price where a shop
# sells them (the keys': each key shop's, ChkBuyKey), what a shop gives for them (half of ItemCostTbl's, the weapons' and
# armour's when another is bought), what those used do (the hub's texts gl.iuse.<use>), the bonus each piece of equipment gives (LoadStats' tables; the
# dragon's scale: 2 of defence) ---
ITEM_KINDS = ("weapon", "shield", "armor", "helmet", "accessory", "tool", "key")
DW_ITEM_KINDS = ["weapon"] * 7 + ["armor"] * 7 + ["shield"] * 3 + ["tool"] * 5 + \
                ["accessory", "key", "accessory", "key", "key", "accessory", "key", "accessory", "key", "key", "key"]
DW_KEY, DW_SCALE, DW_SCALE_DEFENCE = 0x12, 0x16, 2
DW_ITEM_USES = {0x11: "herb", DW_KEY: "key", 0x13: "torch", 0x14: "fairy_water", 0x15: "wings"}
# (what the others do: the magic armor, Erdrick's, the cursed belt and the death necklace; the hub's texts gl.ifx.<effect>)
DW_ITEM_FX = {0x0C: [["spells"], ["walkhp", 4]], 0x0D: [["spells.fire"], ["walkhp1"], ["nostop"], ["floors"]], 0x1B: [["cursed"]], 0x1D: [["cursed"]]}


def _dw_items(raw, hero):
    sold = {c: [raw["costs"][c]] for codes in raw["shops"] for c in codes if c < len(raw["costs"])}
    sold.update({DW_KEY: raw["keys"], DW_FAIRY_WATER: [raw["costs"][DW_FAIRY_WATER]]})
    out = []
    for i, kind in enumerate(DW_ITEM_KINDS):
        one = dict(_item(i), n=i, kind=kind, price=[min(sold[i]), max(sold[i])] if i in sold else None, sell=raw["costs"].get(i, 0) // 2 or None, fx=DW_ITEM_FX.get(i, []))
        if i in DW_ITEM_USES or kind == "key":
            one["use"] = DW_ITEM_USES.get(i) or f"dq1.{i}"
        if kind == "weapon":
            one["atk"] = hero["weapons"][i + 1]
        elif kind in ("armor", "shield"):
            one["def"] = hero["armors"][i - 6] if kind == "armor" else hero["shields"][i - 13]
        elif i == DW_SCALE:
            one["def"] = DW_SCALE_DEFENCE
        out.append(one)
    return out


# what an NPC says (its lines in the gallery), as the talk routine finds it from its third byte
# (RegularDialog): $16-$5D a text (the byte + $2F: TextBlock (n >> 4) + 1, entry n & $0F; the two guards of the throne
# room first say another one, before the hero has left it; $1A adds the legend of the rainbow bridge, TextBlock12),
# $5E-$61 a question and its answers yes and no (+ 5, + 10); the others (the shops, the princess, the wizards...) their
# own routines: their services' cards
DW_TALK_FIRST = {0x23: "dialog.17.01", 0x24: "dialog.17.00"}
DW_TALK_MORE = {0x1A: "dialog.12.00"}
# where the hero starts (StartAtThroneRoom: the throne room, 3, 4)
DW_START = {"map": 0x05, "x": 3, "y": 4, "dir": "up"}


def _dw_talk(c):
    key = lambda v: "dialog.%02d.%02d" % ((v >> 4) + 1, v & 0x0F)
    if 0x16 <= c < 0x5E:
        return [k for k in (DW_TALK_FIRST.get(c), key(c + 0x2F), DW_TALK_MORE.get(c)) if k]
    if 0x5E <= c < 0x62:
        return [key(c + 0x2F), key(c + 0x2F + 5), key(c + 0x2F + 10)]
    return None


def _dw_chest(t):
    """What a chest holds (TreasureTbl's byte)."""
    if t in DW_TREASURE_GOLD:
        base, extra = DW_TREASURE_GOLD[t]
        return {"gold": [base, base + extra]}
    if t == DW_NECKLACE:
        return dict(_item(t + 0x0F), chance=DW_NECKLACE_CHANCE, gold=[DW_NECKLACE_GOLD[0], sum(DW_NECKLACE_GOLD)])
    if t in DW_TREASURE_ITEMS:
        return {"name": [DW_TREASURE_ITEMS[t] + ".1", DW_TREASURE_ITEMS[t] + ".2"]}
    return _item(t + 0x0F)


def _dw_life(prg, at, maps):
    word = lambda o: struct.unpack_from("<H", prg, o)[0]
    cost = lambda i: word(at["costs"] + 2 * i)

    def codes(n):
        o = at["shops"]
        for _ in range(n):
            while prg[o] != 0xFD and o < at["shops"] + 0x80:
                o += 1
            o += 1
        out = []
        while prg[o] != 0xFD and len(out) < 16:
            out.append(prg[o])
            o += 1
        return out

    def shop(n):
        return [dict(_item(c), price=cost(c)) for c in codes(n)]

    def service(b):
        if b <= 0x06:
            return {"kind": "weapons", "items": shop(b), "shop": b}
        if b <= 0x0B:
            return {"kind": "tools", "items": shop(b), "shop": b}
        if b <= 0x0E:
            return {"kind": "keys", "items": [dict(_item(0x12), price=prg[at["key_costs"] + b - 0x0C])], "max": DW_KEYS_MAX}
        if b <= 0x10:
            return {"kind": "fairy", "items": [dict(_item(DW_FAIRY_WATER), price=cost(DW_FAIRY_WATER))]}
        if b <= 0x15:
            return {"kind": "inn", "price": prg[at["inn_costs"] + b - 0x11]}
        s = DW_SERVICES.get(b)
        return s and {k: ([_item(i) for i in v] if isinstance(v, list) else v) for k, v in s.items()}

    def npcs(index, n, dead=False):
        o, slots, out = _dw_offset(word(at["npcs"] + 2 * index)), [], []
        for mobile in (True, False):
            count = 0
            while prg[o] != 0xFF and count < 10:
                a, b, c = prg[o: o + 3]
                slots.append((count if mobile else 10 + count, mobile, a, b, c))
                o, count = o + 3, count + 1
            o += 1
        for slot, mobile, a, b, c in slots:
            kind, d = a >> 5, "down" if at["japanese"] else DIRECTIONS[(b >> 5) & 3]
            model = DW_NPC_AS.get((n, kind), DW_NPC_KINDS[kind])
            if dead and kind in DW_NPC_DEAD:
                model, d = DW_NPC_DEAD[kind]
            npc = {"model": model, "slot": slot, "x": a & 0x1F, "y": b & 0x1F, "dir": d, "mobile": mobile, "service": service(c)}
            if not npc["service"] and _dw_talk(c):
                npc["talk"] = _dw_talk(c)
            if (n, slot) in DW_NPC_WHEN:
                npc["when"] = DW_NPC_WHEN[(n, slot)]
            out.append(npc)
        return out

    treasures = [tuple(prg[at["treasures"] + i: at["treasures"] + i + 4]) for i in range(0, at["treasures_count"] + 1, 4)]
    chests = {(n, x, y): _dw_chest(t) for n, x, y, t in treasures}
    # (the tables as the game has them: what a randomizer changes, for the adventure played; randomized())
    raw = {"treasures": [list(t) for t in treasures], "shops": [codes(n) for n in range(12)], "costs": {c: cost(c) for c in range(0x20)},
           "keys": list(prg[at["key_costs"]: at["key_costs"] + 3])}
    for n, m in maps.items():
        w, h, cells = m["w"], m["h"], m["_cells"]
        m["music"] = "BGM%02d" % prg[at["music"] + n] if prg[at["music"] + n] else None
        m["chests"] = [dict(chests.get((n, i % w, i // w), {}), x=i % w, y=i // w, sound=DW_CHEST_SOUND if (n, i % w, i // w) in chests else None)
                       for i, c in enumerate(cells) if c == DW_CHEST]
        m["doors"] = [{"x": i % w, "y": i // w, "sound": DW_DOOR_SOUND} for i, c in enumerate(cells) if c == DW_DOOR]
        m["npcs"], m["cover"] = [], None
        if 0x04 <= n <= 0x0E:
            m["npcs"] = [dict(x, unless=DW_DEAD) if n in (0x04, 0x06) else x for x in npcs(n - 0x04, n)]
        if n == 0x04:                                   # (the Dragonlord dead: Tantegel's other table)
            m["npcs"] += [dict(x, when=DW_DEAD) for x in npcs(DW_NPC_AFTER, n, True)]
        if "cover_%02x" % n in at:
            d, per = _dw_offset(word(at["cover_%02x" % n])), (w + 1) // 2
            m["cover"] = base64.b64encode(bytes((prg[d + y * per + x // 2] >> (0 if x % 2 else 4)) >> 3 & 1
                                                for y in range(h) for x in range(w))).decode()
    return raw


DW_WALL = 0x0E                                          # BLK_LRG_TILE: this block and the next ones can't be walked on
DW_STAIRS_UP, DW_STAIRS_DOWN = 0x03, 0x05
DW_UP, DW_RIGHT, DW_DOWN, DW_LEFT = range(4)              # (CharDirection)
# the sound of a change of maps by these places (MapChngWithSound: SFX_STAIRS, $82, for all of them), as the jukebox
# names it (hub/jukebox.py: SE + its number from $80 = 1)
DW_CHANGE_SOUND = "SE%02d" % (0x82 - 0x7F)


def _runs(spots):
    """Cells -> rectangles {x, y, w, h}: the rows' runs of 2 or more, then the columns' runs of what is left."""
    left, out = set(spots), []
    for y in sorted({y for _, y in left}):
        xs = sorted(x for x, yy in left if yy == y)
        run = [xs[0]]
        for x in xs[1:] + [None]:
            if x is not None and x == run[-1] + 1:
                run.append(x)
                continue
            if len(run) > 1:
                out.append({"x": run[0], "y": y, "w": len(run), "h": 1})
                left -= {(rx, y) for rx in run}
            run = [x]
    for x in sorted({x for x, _ in left}):
        ys = sorted(y for xx, y in left if xx == x)
        run = [ys[0]]
        for y in ys[1:] + [None]:
            if y is not None and y == run[-1] + 1:
                run.append(y)
                continue
            out.append({"x": x, "y": run[0], "w": 1, "h": len(run)})
            run = [y]
    return out


# --- the graphics as they are in the CHR ROM: its 4 banks of 256 tiles, in greys; the palettes of the game ---
def _dw_sheets(chr_rom, colours, banks=None):
    """`banks`: those of 4 KB shown (Dragon Quest: those of its graphics), else all of them."""
    grey = [colours[0x0F], colours[0x00], colours[0x10], colours[0x30]] + [None] * 12
    out = []
    for n, bank in enumerate(banks or range(len(chr_rom) // 0x1000)):
        tiles, px = _tiles(chr_rom, bank), bytearray(128 * 128)
        for t in range(256):
            for y in range(8):
                for x in range(8):
                    px[((t >> 4) * 8 + y) * 128 + (t & 15) * 8 + x] = tiles[t][y][x]
        out.append(_model(f"sheet.{n}", "resources", 128, 128, px, grey, group="sheets", n=n, fit=True))
    return out


DW_PALETTES = (("world", "pal_world", False), ("town", "pal_town", False), ("dungeon", "pal_dungeon", False),
               ("sprites", "sp_pal", True), ("title", "intro_pal", False), ("end_bg", "end_bg_pal", False),
               ("end_sprites", "end_sp_pal", True))


def _dw_palettes(prg, at, colours):
    """Each palette of 4 x 4 colours as squares of 8 pixels, a row a palette (the first colour: the background's, or
    transparent for sprites, shown black)."""
    out = []
    for ident, k, sprites in DW_PALETTES:
        pal, px = _opaque(prg[at[k]: at[k] + 12], colours), bytearray(32 * 32)
        for i in range(1024):
            px[i] = (i // 256) * 4 + (i % 32) // 8
        out.append(_model("palette." + ident, "resources", 32, 32, px, pal, group="palettes", sprites=sprites))
    return out


def _dw_true_form(prg, tiles, at, colours, sp_tiles=None):
    """The Dragonlord's true form, as LoadEndBossGFX puts it on the screen: its tiles of the background, then its
    sprites in front (8 x 8, the first in front, one line lower than their y). Its pixels: palette index (background:
    palette * 4 + colour; sprites: 16 + palette * 4 + colour). Dragon Quest (dragonlord_load: sp_tiles, the sprites' bank):
    the addresses as they are, its sprites up to a $FF."""
    screen, attrs, tiles_at = bytearray(256 * 240), bytearray(64), []
    for i in range(23):                                  # 3 bytes an entry, up to Y = $45
        tile, address = prg[at["end_bg"] + 3 * i], struct.unpack_from("<H", prg, at["end_bg"] + 3 * i + 1)[0]
        if 3 * (i + 1) < 0x3C and not at["japanese"]:    # (CPY #$3C: the entries before the attribute table's)
            address -= 2
        if 0x23C0 <= address < 0x2400:
            attrs[address - 0x23C0] = tile
        elif 0x2000 <= address < 0x23C0:
            tiles_at.append((address - 0x2000, tile))
    for a, tile in tiles_at:
        row, col = divmod(a, 32)
        pal = (attrs[row // 4 * 8 + col // 4] >> ((row % 4) // 2 * 4 + (col % 4) // 2 * 2)) & 3
        for y in range(8):
            for x in range(8):
                c = tiles[tile][y][x]
                if c:
                    screen[(row * 8 + y) * 256 + col * 8 + x] = pal * 4 + c
    ram = prg[at["end_sp"]: at["end_sp"] + 256]          # (as the table has them: its tile $FF, not the loop's $03)
    count = (ram.find(b"\xff") % (len(ram) + 1)) // 4 if sp_tiles else 64      # (none in its 64: all of them)
    for i in reversed(range(count)):
        y, tile, attr, x = ram[4 * i: 4 * i + 4]
        if y >= 0xEF:                                    # (hidden)
            continue
        rows = (sp_tiles or tiles)[tile]
        for ty in range(8):
            for tx in range(8):
                c = rows[7 - ty if attr & 0x80 else ty][7 - tx if attr & 0x40 else tx]
                if c and y + 1 + ty < 240 and x + tx < 256:
                    screen[(y + 1 + ty) * 256 + x + tx] = 16 + (attr & 3) * 4 + c
    used = [i for i, v in enumerate(screen) if v]
    x0, x1 = min(i % 256 for i in used), max(i % 256 for i in used) + 1
    y0, y1 = used[0] // 256, used[-1] // 256 + 1
    px = b"".join(bytes(screen[y * 256 + x0: y * 256 + x1]) for y in range(y0, y1))
    pal = lambda k, n=12: prg[at[k]: at[k] + n]
    normal = _palettes(pal("end_bg_pal"), colours) + _palettes(pal("end_sp_pal"), colours)
    red = _palettes(pal("end_red"), colours) + _palettes(pal("end_sp_pal"), colours, True)
    frame = base64.b64encode(px).decode()
    w, h = x1 - x0, y1 - y0
    return {"id": "monster.%02d" % DW_MONSTERS, "n": DW_MONSTERS, "phase": 2, "kind": "forms", "of": DW_MONSTERS - 1, "palettes": [normal, red],
            # (in the middle of the battle's window; no other background: the game draws none)
            "at": [(8 * DW_BATTLE_SIZE - w) // 2, (8 * DW_BATTLE_SIZE - h) // 2], "only": "dungeon",
            "frames": [{"w": w, "h": h, "px": frame, "pal": 0}, {"w": w, "h": h, "px": frame, "pal": 1}],
            "orients": ["down"], "poses": {"down": 0}, "front": "down",
            "anims": [{"id": "hit", "steps": [{"orient": "down", "frames": [0, 1] * 5, "times": DW_HIT}]}], "idle": None,
            "name": ["enemy.%02d.1" % DW_MONSTERS, "enemy.%02d.2" % DW_MONSTERS], "article": "enemy.%02d.article" % DW_MONSTERS}


def _dq_image(rom):
    """Dragon Quest's program laid out as Dragon Warrior's (its 16 KB at $8000 in the place of each of the banks 0 to 2, its
    16 KB at $C000 in the place of the fixed one: any of its addresses where _dw_offset finds it), with the 8 KB of its CHR ROM
    it copies into its RAM after (and the covered parts' pointers); its CHR ROM as Dragon Warrior's four banks (the font and the
    title, the maps' background, the maps' sprites, the battles' sprites: its banks 4, 0, 1, 1); `at`: its tables there."""
    if rom.version != DQ_VERSION:
        raise ValueError(f"Dragon Quest: {rom.version}, its tables are not where the gallery reads them")
    prg = bytearray(0x12000 + 2 * len(DQ_COVERS))
    for b in range(3):
        prg[b * 0x4000:(b + 1) * 0x4000] = rom.prg[:0x4000]
    prg[0xC000:0x10000] = rom.prg[0x4000:0x8000]
    prg[0x10000:0x12000] = rom.chr[DQ_CHR3:DQ_CHR3 + 0x2000]
    at = {k: 0x10000 + v[1] - DQ_CHR3 if isinstance(v, tuple) else _dw_offset(v) for k, v in DQ_TABLES.items()}
    for i, (n, v) in enumerate(DQ_COVERS.items()):
        struct.pack_into("<H", prg, 0x12000 + 2 * i, v)
        at["cover_%02x" % n] = 0x12000 + 2 * i
    at.update(DQ_COUNTS, enemy_base=0x10000 + DQ_ENEMY_BASE - DQ_CHR3, shores=0, japanese=1)
    unit = lambda u: rom.chr[u * 0x1000:(u + 1) * 0x1000]
    return bytes(prg), unit(4) + unit(0) + unit(1) + unit(1), at


def _dq_font(chr_rom):
    """{letters: {character: base64 of its 8 x 8 colours}, marks: {the combining mark: the same}}: Dragon Quest's letters."""
    tiles = _tiles(chr_rom, 0)
    pixels = lambda t: base64.b64encode(bytes(v for row in tiles[t] for v in row)).decode()
    return {"letters": {c: pixels(t) for c, t in DQ_FONT.items()}, "marks": {c: pixels(t) for c, t in DQ_MARKS.items()}}


# --- Dragon Quest's title screen (title_load_map: the nametable and its attributes, its compression as Dragon Warrior's; the
# CHR ROM's bank 2: its tiles in the 4 KB of banks 4; title's palette_title_menu, the menu shown); its logo: rows 6 to 13 ---
DQ_TITLE_TILES, DQ_LOGO_ROWS = 4, (6, 14)


def _dq_titles(prg, chr_rom, at, colours):
    tiles, nt, o = _tiles(chr_rom, DQ_TITLE_TILES), bytearray(), at["intro"]
    while len(nt) < 1024:
        v = prg[o]
        o += 1
        if v == 0xF7:
            nt += bytes([prg[o + 1]]) * prg[o]
            o += 2
        elif v != 0xFC:
            nt.append(v)
    screen = bytearray(256 * 240)
    for r in range(30):
        for c in range(32):
            pal = (nt[960 + r // 4 * 8 + c // 4] >> ((r % 4) // 2 * 4 + (c % 4) // 2 * 2)) & 3
            for y, row in enumerate(tiles[nt[r * 32 + c]]):
                for x, v in enumerate(row):
                    screen[(r * 8 + y) * 256 + c * 8 + x] = pal * 4 + v if v else 0
    palette = _opaque(prg[at["intro_pal"]: at["intro_pal"] + 12], colours)
    out = []
    for ident, (r0, r1) in (("title_screen", (0, 30)), ("logo", DQ_LOGO_ROWS)):
        out.append(_model("title." + ident, "resources", 256, (r1 - r0) * 8, screen[r0 * 8 * 256: r1 * 8 * 256], palette,
                          group="titles", fit=True))
    return out


def models(platform, game, lang="en-us"):
    """The models of a game: {fps, kinds, models: [{id, kind, name, palettes: [[16 colours, None: transparent]],
    frames: [{w, h, px: base64 of w x h palette indices, pal}], orients, poses: {orient: its frame at rest}, front,
    anims: [{id, steps: [{orient, frames, times}]}], idle: the id of its animation at rest, or none, phase: a boss's
    form after the first (its name the same in the game: the hub adds it, gl.phase.<n>)}]}; name: the game's name in the hub's language, else none (a hub text names it: gl.char.<id>)."""
    if f"{platform}/{game}" in gallery4.DQ456_GALLERY:
        return gallery4._dq4_models(f"{platform}/{game}", lang)
    items, maps, english = _read(platform, game)
    raw = maps.get("_raw")
    words = _game_language(platform, game, lang)
    out = [dict(m, name=_name(words, m["name"], english) if m["name"] else None, **({"article": _text(words, m["article"], english)} if "article" in m else {}))
           for m in items]
    maps = json.loads(json.dumps({k: v for k, v in maps.items() if k != "_raw"}))
    battle, zones, party = maps.pop("battle", None), maps.pop("encounters", None), _named(maps.pop("party", {}), words, english)
    maps = _named(maps, words, english)
    if f"{platform}/{game}" == JAPANESE:
        for m in out:
            if m["id"] in DQ_CHARACTERS_NAMED and not m.get("name"):
                m["name"] = DQ_CHARACTERS_NAMED[m["id"]]
        for group in maps.get("groups", ()):
            if group["id"] in DQ_GROUPS:
                group["place"] = DQ_GROUPS[group["id"]]
            for m in group["maps"]:
                if m.get("name") in DQ_PLACES:
                    m["place"] = DQ_PLACES[m["name"]]
    if battle:
        text = lambda v: [text(x) for x in v] if isinstance(v, list) else {k: text(x) for k, x in v.items()} if isinstance(v, dict) else _text(words, v, english)
        battle["texts"] = {k: text(v) for k, v in battle["texts"].items()}
        battle["dummy"] = library.ui_texts(words if words == "ja-jp" or _pack(words) else "en-us")["gl.sk.dummy"]      # (what the skills are tried on, in the language the game shows)
    things = _named(json.loads(json.dumps(_dw_items(raw, battle["hero"]))), words, english) if raw and battle else []
    said = tips.listing(f"{platform}/{game}", lambda keys: {k: _name(words, [k + ".1", k + ".2"] if k.startswith("item") else [k], english) for k in keys})
    return {"fps": FPS, "kinds": list(KINDS), "models": json.loads(json.dumps(out)), "battle": battle, "maps": maps, "items": things, "tips": said, "groups": zones, **party}


ANSWERS = {"gallery_models": models, "jukebox_tracks": jukebox.tracks}


def answer(name, platform, game, lang="en-us"):
    """What the page asks of a game as it opens (ANSWERS), as the server sends it: JSON, gzipped. Up to ten megabytes, read in many places in a second or two: kept on the disk until
    the games' files, their maps, the texts or the hub change."""
    key = f"{platform}/{game}"
    texts = [sources.cache_path(key), *(pack_path(g, c) for g in (key, sources.HUB) for c in dict.fromkeys(("en-us", lang, _game_language(platform, game, lang))))]
    maps = (len(gallery4.dq4_map_names(key)), gallery4.sheets(key)) if key in gallery4.DQ456_GALLERY else None
    make = lambda: gzip.compress(json.dumps({"ok": True, "result": ANSWERS[name](platform, game, lang)}, ensure_ascii=False).encode("utf-8"), 6)      # noqa: E731
    code = sources.code_mark("hub/*.py", "translation/*.py", "ports/dw/*.py", "ports/dq456/core/progress.py", "ports/dq456/world/place_icons.py", "games/catalog.json")
    return sources.kept(f"answers/{name}-{platform}-{game}-{lang}", [code, sources.games_stamp(), maps, *(sources.stamp(f) for f in texts)], make)


def view(key, name):
    """What the page plays on a battle's picture (hub/web/fights.js ftView), recorded the first time: a monster's actions ("12"), its change into its next form ("12.13"), those of a monster of a fight of
    the story ("b5.1"), what the party does ("s7-1", a weapon's "w7-0", "c7-0", an item's "u7-2": gallery4.dq4_cast), out of a battle ("f203-1": dq4_out)."""
    if name[0] == "f":
        return gallery4.dq4_out(key, name)
    if name[0] in "swcu":
        return gallery4.dq4_cast(key, name)
    fight, n = re.fullmatch(r"(?:b(\d+)\.)?([\d.]+)", name).groups()
    return gallery4.dq4_view(key, *map(int, n.split(".")), fight=int(fight) if fight else None)


def views(key, lang, again=False):
    """Those of them a game's pages may ask that are not recorded yet, by name (again: those recorded by an earlier version too: gallery4.BEFORE)."""
    data = json.loads(gzip.decompress(answer("gallery_models", *key.split("/"), lang)))["result"]
    beasts = [m for m in data["models"] if m["kind"] in ("monsters", "forms")]
    chains = [m["forms"] for m in beasts if m.get("forms") and not m.get("looks") and not m.get("stances")]
    names = [*(m["n"] for m in beasts), *(f"{a}.{b}" for c in chains for a, b in zip(c, c[1:])),
             *[n for n in (f"f{s['n']}-0" for s in data["skills"] if s["field"]) if not _recorded(key, n, again)][:1],      # (all of them at once)
             *(f"b{z['row']}.{i}" for z in data["groups"]["zones"] if len(z.get("line") or ()) > 1 for i in range(len(z["line"]))),
             *(f"{what}-{aim}" for what in (*(f"s{s['n']}" for s in data["skills"] if s["fight"]), *(how + str(n) for n, hard, use in data["arms"] for how, has in (("w", True), ("c", hard), ("u", use)) if has),
                                            *(f"u{n}" for n in data["things"])) for aim in {1: range(4), 2: (0, 2)}.get(allies.reach(key, what), (0,)))]
    return [n for n in dict.fromkeys(map(str, names)) if not _recorded(key, n, again)]


def _recorded(key, name, again):
    return any(gallery4.view_file(key, gallery4.cast_name(name.replace(".", "-")), v).is_file() for v in (gallery4.VIEWS, *(() if again else (gallery4.BEFORE,))))


def record(key, lang, many=1, wait=None, again=False):
    """Those of views() recorded, with what the draws may add to each (gallery4.dq4_cast), by `many` engines at once; wait(): called between two of them. -> (how many are done, out of how many), as it goes"""
    todo, left, out, busy = collections.deque(views(key, lang, again)), threading.Lock(), queue.Queue(), set()
    names = set(todo)

    def work(n):
        maps4.OWN.engine = maps4._Engine(key, n)
        try:
            while True:
                with left:
                    name = todo.popleft() if todo else None
                    if name is None and not busy:
                        return
                    if name:
                        busy.add(name)
                if name is None:
                    time.sleep(.05)                          # (one of the others may still add some)
                    continue
                try:
                    if wait:
                        wait()
                    if _recorded(key, name, False):
                        gallery4.counted(key, name.replace(".", "-"))
                    data = view(key, name)
                    if data and name[0] in "swcu" and name.count("-") == 1:
                        got = json.loads(zlib.decompress(data))
                        more = [f"{name}-p{i}" for i in range(got["picks"] or 0)] or [f"{name}-a{i}" for i in range(1, 1 << len(got["adds"]))]
                        with left:
                            todo.extend(x for x in more if not _recorded(key, x, again))
                            names.update(todo)
                except Exception:                            # (this one: asked again by the page)
                    pass
                finally:
                    with left:
                        busy.discard(name)
                    out.put(name)
        finally:
            maps4.OWN.engine.stop()
            out.put(None)
    if todo:
        threads, done = [threading.Thread(target=work, args=(n + 1,), daemon=True) for n in range(many)], 0
        for t in threads:
            t.start()
        while threads:
            if out.get() is None:
                threads.pop()
            else:
                done += 1
                yield done, len(names)
    yield from gallery4.saying(key, lang)


def _read(platform, game):
    """(models, maps, the ROM's English) of a game, read once from its files (each game's kept: Bonus goes from one to
    another; read again when its files change)."""
    key = f"{platform}/{game}"
    if key in gallery4.DQ456_GALLERY:
        return gallery4._dq4_read(key)
    if key not in GAMES:
        raise LookupError("no gallery for " + key)
    path, us = (sources.famicom_rom(), sources.nes_rom()) if key == "famicom/dq1" else (sources.nes_rom(), None)
    stamp = (key,) + tuple((str(f), f.stat().st_size, f.stat().st_mtime) for f in (path, us) if f)
    if stamp not in _CACHE:
        from ports.dw import rom as ROM, texts as TEXTS
        rom = ROM.load(path)
        english = {t.key: t.english for t in TEXTS.extract(ROM.load(us or path).prg)} if us or key == "nes/dq1" else {}
        if key == JAPANESE:                                  # (its own texts; Dragon Warrior's English: their placeholders)
            from ports.dw import japanese as JP
            english = JP.texts(bytes(rom.prg), bytes(rom.chr), english)
        for old in [s for s in _CACHE if s[0] == key]:
            del _CACHE[old]
        items, maps = _dw_models(rom)
        if maps is not None:
            maps["chars"] = _font_chars(key)                 # (the Messages tab's special letters)
        _CACHE[stamp] = (items, maps, english)
    return _CACHE[stamp]


def japanese_names():
    """{reference: Dragon Quest's name} of the game's things a walkthrough marks ({item.21|Magic Key}: the key of its name
    without the half, place.*, char.*), as its own texts write them (the game's things in its language)."""
    try:
        texts = _read("famicom", "dq1")[2] if sources.famicom_rom() else {}
    except (OSError, ValueError, LookupError):                 # (its ROM not there or not read: the walkthrough's own words)
        texts = {}
    out = {k[:-2] if k.endswith(".1") else k: v for k, v in texts.items()
           if k.startswith(("item", "enemy", "spell")) and not k.endswith((".2", ".article")) and v}
    return {**out, **DQ_NAMES} if texts else {}


def _game_language(platform, game, lang):
    """The language of a game's texts in Bonus: the hub's (Dragon Warrior: its pack, else the ROM's English); Dragon Quest's
    own (Japanese: ja-jp, which no pack of Dragon Warrior's has)."""
    return "ja-jp" if f"{platform}/{game}" == JAPANESE else lang


def edit_texts(platform, game, lang):
    """{key: the text shown} of the game's texts in a language that has its pack (the hub's edit mode: its names in Bonus);
    {} for English (the ROM's own), Dragon Quest (its own official texts) or a game without them."""
    if f"{platform}/{game}" not in GAMES or lang in ("en-us", "ja-jp") or not _pack(lang):
        return {}
    english = _read(platform, game)[2]                          # (the ROM's English, read once)
    return {k: _text(lang, k, english) for k in english}


def _text(code, key, english):
    """A text of the game as it is (its codes kept: {enemy}, {hero}...) in a language: the language pack's, else the ROM's
    English."""
    pack = _pack(code)
    mine = fields(pack.get(key)).get("text") if isinstance(pack.get(key), dict) else pack.get(key)
    return "" if mine == "{empty}" else mine or english.get(key, "")


def _named(o, lang, english):
    """The game's names in the maps (the items of the services and chests, the gold's G: their texts' keys) -> in the
    hub's language."""
    if isinstance(o, dict):
        for k, v in o.items():
            words = isinstance(v, list) and v and isinstance(v[0], str)
            o[k] = _name(lang, v, english) if k in ("name", "gold") and words else [_text(lang, x, english) for x in v] if k == "talk" and words \
                else _named(v, lang, english)
    elif isinstance(o, list):
        for i, v in enumerate(o):
            o[i] = _named(v, lang, english)
    return o


# --- pictures made in Bonus (a message in the game's window, a map of the Designer) saved as an
# image, in the format chosen: data/images/<name>-<date>.<ext>. The page sends a PNG (base64); Pillow writes the others. ---
IMAGE_FORMATS = {"png": "PNG", "jpg": "JPEG", "webp": "WEBP", "bmp": "BMP", "gif": "GIF", "tiff": "TIFF"}


def save_image(name, data, fmt="png", folder=None):
    """-> {file, folder}: the picture `data` (a PNG, base64 or a data URL) saved as `fmt` (IMAGE_FORMATS); in a folder of its
    own under data/images when `folder` is given (the resources saved together)."""
    from PIL import Image
    if fmt not in IMAGE_FORMATS:
        raise ValueError("unknown image format: " + str(fmt))
    raw = base64.b64decode(data.split(",", 1)[1] if data.startswith("data:") else data)
    img = Image.open(io.BytesIO(raw))
    img.load()
    if IMAGE_FORMATS[fmt] in ("JPEG", "BMP") and img.mode != "RGB":
        back = Image.new("RGB", img.size, (0, 0, 0))
        back.paste(img, mask=img.split()[-1] if img.mode in ("RGBA", "LA") else None)
        img = back
    path = image_path(name, fmt, folder)
    img.save(path, IMAGE_FORMATS[fmt], **({"quality": 95} if fmt in ("jpg", "webp") else {}))
    return {"file": str(path), "folder": str(path.parent)}


def image_path(name, ext, folder=None):
    """A new file of data/images (or of its folder `folder`): <name>-<date>.<ext>, its folder made."""
    import re, time
    clean = lambda v, other: re.sub(r"[^\w.-]+", "-", str(v)).strip("-.") or other     # noqa: E731
    where = sources.DATA / "images" / (clean(folder, "images") if folder else "")
    where.mkdir(parents=True, exist_ok=True)
    stem, stamp = clean(name, "image"), time.strftime("%Y%m%d-%H%M%S")
    path, n = where / f"{stem}-{stamp}.{ext}", 1
    while path.exists():
        n += 1
        path = where / f"{stem}-{stamp}-{n}.{ext}"
    return path


# --- the Designer's scenes: a map made there saved under a name, used again there or behind a message
# (hub/web/designer.js): data/designs/<platform>.<game>.json {name: {set, w, h, cells: base64 of a block a cell, npcs:
# [{model, x, y, dir}], saved}}, the player's own (never in git) ---
DESIGN_SETS, DESIGN_MAX, DESIGN_NAME = ("world", "town", "dungeon"), 256, 60


def _designs_file(platform, game):
    if f"{platform}/{game}" not in GAMES:
        raise LookupError(game)
    return sources.DATA / "designs" / f"{platform}.{game}.json"


def designs(platform, game):
    """-> {name: scene} of a game, the names in order."""
    try:
        data = json.loads(_designs_file(platform, game).read_text("utf-8"))
    except (OSError, ValueError):
        return {}
    return dict(sorted(((k, v) for k, v in data.items() if isinstance(v, dict)), key=lambda kv: kv[0].lower())) if isinstance(data, dict) else {}


def design_save(platform, game, name, scene):
    """Saves a scene under `name` (another with that name replaced). -> designs()."""
    import time
    name = " ".join(str(name).split())[:DESIGN_NAME]
    if not name:
        raise ValueError("a scene needs a name")
    w, h, cells = scene.get("w"), scene.get("h"), scene.get("cells")
    if scene.get("set") not in DESIGN_SETS or not all(isinstance(v, int) and 1 <= v <= DESIGN_MAX for v in (w, h)) or \
            not isinstance(cells, str) or len(base64.b64decode(cells)) != w * h:
        raise ValueError("not a scene of the Designer")
    npcs = [{"model": str(n["model"]), "x": int(n["x"]), "y": int(n["y"]), "dir": str(n.get("dir", "down"))}
            for n in scene.get("npcs") or [] if isinstance(n, dict) and "model" in n and "x" in n and "y" in n]
    data = designs(platform, game)
    data[name] = {"set": scene["set"], "w": w, "h": h, "cells": cells, "npcs": npcs, "saved": round(time.time(), 3)}
    path = _designs_file(platform, game)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False), "utf-8")
    return designs(platform, game)


def design_delete(platform, game, name):
    """-> designs() without `name`."""
    data = designs(platform, game)
    if data.pop(str(name), None) is not None:
        _designs_file(platform, game).write_text(json.dumps(data, ensure_ascii=False), "utf-8")
    return data


def randomized(platform, game, settings, lang="en-us"):
    """An adventure's randomizer (its settings and seed: the port's rules of it) -> {chests: {"<map>,<x>,<y>": what it
    holds}, shops: {"<shop>": its items}} as the port makes them (ports/dw/randomizer.py tables), named in `lang`; {} without
    one (the maps show the adventure played's)."""
    if not isinstance(settings, dict) or not (settings.get("items") or settings.get("shops")):
        return {}
    from ports.dw import randomizer
    _, maps, english = _read(platform, game)
    lang = _game_language(platform, game, lang)
    raw = maps["_raw"]
    contents, lists = randomizer.tables(settings, [t[3] for t in raw["treasures"]], raw["shops"])
    out = {}
    if settings.get("items"):
        out["chests"] = {f"{n},{x},{y}": _dw_chest(c) for (n, x, y, _), c in zip(raw["treasures"], contents)}
    if settings.get("shops"):
        out["shops"] = {str(i): [dict(_item(c), price=raw["costs"][c]) for c in codes] for i, codes in enumerate(lists)}
    return _named(json.loads(json.dumps(out)), lang, english)


def _font_chars(key):
    """The letters of a game's messages other than A-Z, a-z, 0-9 and the space (the Messages tab offers them in a window):
    Dragon Warrior's font (the ROM's and the accented ones the port draws: translation/charset.py), Dragon Quest's kana and
    marks (DQ_FONT)."""
    plain = lambda c: c == " " or c.isascii() and c.isalnum()
    if key == "famicom/dq1":
        return [c for c in DQ_FONT if not plain(c)] + ["゛", "゜"]
    try:
        import unicodedata
        from translation import charset
        return sorted((c for c in charset._dw(None) if not plain(c)), key=lambda c: (not unicodedata.category(c).startswith("L"), c))
    except Exception:                                      # (no font to read them from)
        return []


# the slime of the loading screens (the hub's as DQ IV, V and VI's own; that of any of them the player has, its
# slime, she-slime or metal slime): its animation at rest, the first of its file, each game's slime's pieces in the colors of the kind
# drawn, as the port's (ports/dq456/window/loading_screen.py, its numbers: menus/pre_game.py SLIME)
SLIME_FPS = 30


def slime(game, n):
    """A slime of the loading screens at rest (hub/__init__.py SLIMES: monster `n` of `game`, moving as the monster of its animation) as the game
    draws it, an animated PNG's bytes, made once, kept in data/cache/gallery; None without the game."""
    from . import SLIMES, SLIME_SCALE, slime_file
    if n not in SLIMES.get(game, {}) or not ((sources.nes_rom() if game == "nes/dq1" else sources.famicom_rom()) if game in GAMES else gallery4._dq456_ready(game)):
        return None
    f = sources.DATA / "cache" / "gallery" / slime_file(game, n)
    if f.is_file():
        return f.read_bytes()
    from PIL import Image
    big = lambda im: im.resize((im.width * SLIME_SCALE[game], im.height * SLIME_SCALE[game]), Image.NEAREST)     # noqa: E731  (its pixels sharp)
    if game in GAMES:                                           # (Dragon Warrior, Dragon Quest: still)
        m = next(x for x in _read(*game.split("/"))[0] if x["id"] == "monster.%02d" % n)
        fr = m["frames"][0]
        im = Image.new("RGBA", (fr["w"], fr["h"]))
        im.putdata([(*bytes.fromhex(c[1:]), 255) if c else (0, 0, 0, 0) for c in (m["palettes"][fr["pal"]][i] for i in base64.b64decode(fr["px"]))])
        buf = io.BytesIO()
        big(im.crop(im.getbbox())).save(buf, "PNG")
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(buf.getvalue())
        return buf.getvalue()
    with sources.Zip(gallery4._dq456_files(game)[0]) as z:
        data = z.read(f"assets/monster/m{SLIMES[game][n][0]:03d}.dssa")
    sheet = _slime_sheet(game, n).convert("RGBA")
    block = sum(struct.unpack_from("<4xI8xI", data, 0x10))
    cells, frames, _ = gallery4._dssa(data, block)
    frames = [gallery4._dq4_pieces(cells, fr) for fr in frames]
    x0, y0, x1, y1 = gallery4._dq4_box(cells, frames)
    pictures, stays, was, k = [], [], None, SLIME_SCALE[game]
    for fr in frames:
        parts = gallery4._dq4_parts(fr, {c: c for c in cells}, x0, y0)
        if parts == was:                                       # (nothing moves: the same one, longer)
            stays[-1] += 1
            continue
        was, im = parts, Image.new("RGBA", ((x1 - x0) * k, (y1 - y0) * k))
        gallery4.draw_parts(im, sheet, cells, parts, k)
        pictures.append(im)
        stays.append(1)
    seen = Image.new("RGBA", pictures[0].size)                 # (what shows of all of them: their empty edges aside)
    for im in pictures:
        seen.alpha_composite(im)
    pictures = [im.crop(seen.getbbox()) for im in pictures]
    buf = io.BytesIO()                                         # (each picture whole: no part of the one before kept, none left out)
    pictures[0].save(buf, "PNG", save_all=True, append_images=pictures[1:], duration=[n * 1000 / SLIME_FPS for n in stays], loop=0, disposal=1, blend=0)
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_bytes(buf.getvalue())
    return buf.getvalue()


def _slime_sheet(game, n):
    """The texture m<n> of `game` (its Unity data pack), a PIL image; DQ IV's read with its others."""
    import UnityPy
    if game == "mobile/dq4":
        with gallery4._DQ4_TEXTURES:
            return gallery4._dq4_textures(game)[f"m{n:03d}"].read().image
    from . import games as GAMES_
    GAMES_._sound_stand_in()
    with sources.Zip(gallery4._dq456_files(game)[0]) as z:
        env = UnityPy.load(z.read("assets/bin/Data/datapack.unity3d"))
    return next(o for o in env.objects if o.type.name == "Texture2D" and o.peek_name() == f"m{n:03d}").read().image


# (the tiles of a window's frame, of its CHR bank, line by line: Dragon Warrior's, Dragon Quest's; none in the middle)
WINDOW_TILES = {"nes/dq1": (1, (0x64, 0x62, 0x67, 0x61, None, 0x66, 0x65, 0x68, 0x69)), "famicom/dq1": (0, (0x59, 0x3D, 0x5A, 0x3C, None, 0x5B, 0x5C, 0x5D, 0x5E))}


def window(key):
    """The frame of the game's own windows, 3 x 3 tiles of 8 pixels (DQ IV, V, VI: that of the enemies' names in a battle, Make_MonsterName), a PIL image; None without the game."""
    from PIL import Image
    if key in gallery4.DQ456_GALLERY:
        data = gallery4._dq4_picture_res(key, "MenuTexture")
        return data and Image.open(io.BytesIO(data)).convert("RGBA").crop((0, 480, 24, 504))
    n, tiles = WINDOW_TILES[key]
    sheet = next((m for m in _read(*key.split("/"))[0] if m["id"] == f"sheet.{n}"), None)
    if sheet is None:
        return None
    px, out = base64.b64decode(sheet["frames"][0]["px"]), Image.new("RGBA", (24, 24), "#000")
    for i, t in enumerate(tiles):
        for y in range(8 if t is not None else 0):
            for x in range(8):
                if px[((t >> 4) * 8 + y) * 128 + (t & 15) * 8 + x]:
                    out.putpixel((i % 3 * 8 + x, i // 3 * 8 + y), (255, 255, 255, 255))
    return out


def head(key, x, y, side, n, how):
    """A companion's face (hub/allies.py face), PNG bytes: `how` "fine" as the game draws it (DQ V, VI: its texture f<n>), or "pixels" (one that is only drawn, DQ IV's and DQ VI's Amos: in pixels twice as
    large, in few colours)."""
    import numpy as np
    from PIL import Image
    at, drawn = lambda name: Image.open(io.BytesIO(gallery4._dq4_picture_res(key, name))).convert("RGBA"), key == gallery4.DQ4 or not (x or y)      # noqa: E731
    sheet = at("MenuTexture").crop((x, y, x + side, y + side)) if key == gallery4.DQ4 or how == "pixels" and not drawn else at(f"f{n:02d}")
    a = np.asarray(sheet.resize((2 * side, 2 * side), Image.LANCZOS) if n and drawn and how == "pixels" else sheet)
    if drawn and how == "pixels":
        side = len(a)
        few = a.reshape(side // 2, 2, side // 2, 2, 4).astype(float).transpose(0, 2, 1, 3, 4).reshape(side // 2, side // 2, 4, 4)
        ink = few[..., 3:]
        flat = Image.fromarray(((few[..., :3] * ink).sum(2) / np.maximum(ink.sum(2), 1)).astype(np.uint8)).quantize(48, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE).convert("RGB")
        a = np.dstack([np.asarray(flat), np.where(ink.mean(2)[..., 0] >= 128, 255, 0).astype(np.uint8)])
    out = io.BytesIO()
    Image.fromarray(np.ascontiguousarray(a), "RGBA").save(out, "PNG")
    return out.getvalue()


@functools.cache
def _served_code():
    return sources.code_mark("hub/gallery*.py", "hub/maps*.py", "hub/titles.py", "hub/minigames.py", "ports/dq456/world/*.py")


def served(platform, game, name):
    """(bytes, type, whether they are gzipped) of what the page asks (picture()): what is made of DQ IV, V and VI's files each time (a map, a world: up to two seconds; a face, a plate, a title) kept on
    the disk as it is sent, until the games' files or the code that makes it change."""
    key = f"{platform}/{game}"
    if key not in gallery4.DQ456_GALLERY or not name.startswith(("m4.", "face.", "plate.", "title.", "window.", "who.")):
        return *picture(platform, game, name), False
    f, now = gallery4._kept_folder(key) / "served" / f"{name}.pickle", [_served_code(), sources.games_stamp()]
    value = sources.unpickled(f, now)
    if value is None:
        data, ctype = picture(platform, game, name)
        gz = name.startswith("m4.") and ctype != "image/png"
        value = (gzip.compress(data, 1) if gz else data, ctype, gz)
        if not name.startswith("m4.stage.") or name.split(".")[2] in gallery4.dq4_map_names(key):      # (a map the port has not made yet: without its things)
            sources.pickled(f, now, value)
    return value


def picture(platform, game, name):
    """(PNG bytes, type) of a picture of a game the gallery draws from (DQ IV: a monster's texture m<n>, a battle scenery
    scene.<name>[.small], one of its textures res.<name>, its Studio's title.<name>; DQ IV, V, VI: a slot machine's plate, plate.<name>; its windows' frame, window)."""
    key = f"{platform}/{game}"
    if name == "window.png":
        frame, buf = window(key), io.BytesIO()
        if frame is None:
            raise LookupError(name)
        frame.save(buf, "PNG")
        return buf.getvalue(), "image/png"
    if name == "medals.png":                                  # (its achievements': hub/medals.py)
        from . import medals
        data = medals.sheet(key)
        if data is None:
            raise LookupError(name)
        return data, "image/png"
    if name.startswith("who."):                               # (who says a text, in the translator: hub/medals.py)
        from . import medals
        return medals.standing(key, name[4:].removesuffix(".png")), "image/png"
    if name.startswith("plate."):
        from . import minigames
        data = minigames.plate(key, name[6:].removesuffix(".png"))
        if data is None:
            raise LookupError(name)
        return data, "image/png"
    if key not in gallery4.DQ456_GALLERY:
        raise LookupError(key)
    if name.startswith("title."):                             # (its Studio's: hub/titles.py)
        from . import titles
        is_font = name == "title.font.otf"
        data = titles.font(key) if is_font else titles.picture(key, name[6:].removesuffix(".png"))
        if data is None:
            raise LookupError(name)
        return data, "font/otf" if is_font else "image/png"
    if name.startswith("face."):                              # (face.<x>.<y>.<its side>[.<the number of the one drawn>].<pixels or fine>.png)
        *at, how = name.removesuffix(".png").split(".")[1:]
        return head(key, *([int(v) for v in at] + [0])[:4], how), "image/png"
    if name.startswith("m4."):                                # (its Maps tab's: hub/maps4.py)
        from . import maps4
        return maps4.file(key, name[3:])
    if name.startswith("said."):
        return json.dumps(gallery4.said(key, name[5:].removesuffix(".json")), ensure_ascii=False, separators=(",", ":")).encode(), "application/json"
    if name.startswith("view."):
        data = view(key, name[5:].removesuffix(".json"))
        if data is None:
            raise LookupError(name)
        return zlib.decompress(data), "application/json"
    scene = name.startswith("scene.")
    name, small = name.removesuffix(".jpg" if scene else ".png"), name.endswith(".small.jpg")
    data = gallery4._dq4_picture_scene(key, name[6:].removesuffix(".small"), small) if scene else gallery4._dq4_picture_res(key, name[4:]) if name.startswith("res.") else gallery4._dq4_read(key)[1][name]
    if data is None:
        raise LookupError(name)
    return data, "image/jpeg" if scene else "image/png"
