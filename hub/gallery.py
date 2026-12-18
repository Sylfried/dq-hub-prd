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
  table has it, tile $FF, the tip of the tail under $FE (Sylfried, 2026-11-27): the game's loop (EBSpriteLoadLoop)
  takes a byte $FF for its end and puts the next one instead, tile $03, mostly hidden by the wing.
A model's animation at rest (idle: what the gallery plays under the pointer, and first in close-up): Dragon Warrior's
characters step in place even when they stand still (DoSprites alternates their frames every 16 frames whatever they
do), their monsters have none; the other animations play once, when asked.
Names: the game's names of the monsters in the hub's language (the language pack, else the ROM's English); the
characters', hub texts (gl.char.*); the others' too (gl.title.*, gl.block.*, gl.map.*, gl.sheet, gl.pal.*).
Title screens, tiles, maps, sheets and palettes: see their functions below (_dw_titles, _dw_tiles, _dw_maps...). A whole
screen or sheet (fit) keeps its own scale in close-up. The maps come apart from the models (models()["maps"]).

Dragon Quest (Famicom), a game of its own (Sylfried, 2026-11-29: everything Dragon Warrior has), from the player's ROM: the
same data in another program (CNROM: 32 KB of program at $8000, 32 KB of CHR ROM whose last 8 KB hold code and tables the game
copies into its RAM), read by the same functions through an image of it laid out as Dragon Warrior's (_dq_image: its tables
where `at` says, its CHR ROM as Dragon Warrior's four banks); what differs, below (DQ_*): its characters face one way, its water
has no shores, its Dragonlord's true form and its title screen are its own. Its names: Dragon Warrior's in the hub's language
(the same game: the pack of nes/dq1, else the English of the player's Dragon Warrior ROM when it is there).
"""
import base64, json, re, struct

from translation import sources
from translation.pack import Pack, fields, pack_path

GAMES = ("famicom/dq1", "nes/dq1")
FPS = 60.0988                                            # the NES's frames a second (the durations are in frames)
KINDS = ("monsters", "tiles", "maps")   # (the Studio's pieces, "resources": the title screens and logo, the sheets, the palettes; Sylfried, 2026-11-28;
                                                    # the characters, on the maps, no tab of their own: 2026-11-29)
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
               "en_stats": (0x596A, 0x9E49, 1), "spell_costs": (0xDB8C, 0x9D53, 0),
               # the hero's stats (LoadStats: SBC LevelUpTbl,X; LDA WeaponsBonusTbl,X, ArmorBonusTbl,X, ShieldBonusTbl,X, bank 0;
               # SetBaseStats, bank 1: the pointer to BaseStatsTbl before it)
               "level_exp": (0xF05A, 0xF35B), "level_stats": (0x60CB, 0xA0CD, 1), "weapon_bonus": (0xF0D6, 0x99CF, 0),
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
             "spell_costs": 0x884D, "level_exp": 0x809C, "weapon_bonus": 0x8088, "armor_bonus": 0x8090, "shield_bonus": 0x8098}
DQ_LEVEL_STATS = 0x3F00                                  # (tbl_levelstats: in its CHR ROM, bank 1, that stats_load reads through the PPU)
DQ_ENEMY_BASE = 0x6AE2                                   # (its enemies' sprites: the pointers' 15 bits from there, in the CHR ROM)
DQ_COVERS = {0x08: 0xA22A, 0x09: 0xA3EC, 0x0A: 0xA4B4, 0x0B: 0xA676}   # (the covered parts: map_cover_data, as Dragon Warrior's)
DQ_COUNTS = {"links_count": 0x99, "treasures_count": 0x7B, "blocks_count": 24}
DQ_CHARACTERS = tuple((ident, row, fixed or (("down", row),), walks) for ident, row, fixed, walks in DW_CHARACTERS)
DQ_END_TILES = (4, 5)                                     # CHR banks (4 KB) of its true form: background, sprites (cnrom_bank_sec_02)
DQ_SHEETS = (0, 1, 4, 5)                                  # its graphics (the others: code and data)
DQ_START = {"map": 0x05, "x": 3, "y": 4, "dir": "down"}
JAPANESE = "famicom/dq1"     # its texts: its own, in Japanese, whatever the hub's language (Sylfried, 2026-12-06; dw_pc/japanese.py texts)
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
    for k in DQ456_GALLERY:
        out.append({"key": k, "platform": k.split("/")[0], "game": k.split("/")[1], "ready": _dq456_ready(k)})
    return out


def _colours():
    sources.dw_port()
    from dw_pc.core.ppu import NES_COLOURS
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
    """The texts of Dragon Warrior's language pack in a language (none for English: the ROM's), read again when it changes."""
    path = pack_path("nes/dq1", code)
    if code == "en-us" or not path.exists():
        return {}
    stamp = path.stat().st_mtime_ns
    if _PACKS.get(code, (None,))[0] != stamp:
        _PACKS[code] = (stamp, Pack.load(path).texts)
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
    where, stats = _dw_met(prg, at), at["stats"]
    for m in out:
        if m["kind"] == "monsters":
            m["scenes"] = where.get(m["n"], ["dungeon"])
            m["battle"] = m["scenes"][0]
            m["stats"] = dict(zip(DW_STATS, (prg[stats + 16 * m["n"] + i] for i in DW_STATS_AT)))
            r, d = prg[stats + 16 * m["n"] + 4], prg[stats + 16 * m["n"] + 5]
            m["resist"] = {"sleep": r >> 4, "stopspell": r & 0x0F, "hurt": d >> 4, "dodge": d & 0x0F}
            m["ai"] = prg[stats + 16 * m["n"] + 3]           # (its spells: EnSpell, the game's enemy turn reads it)
    out += _dq_titles(prg, rom.chr, at, colours) if japanese else _dw_titles(prg, chr_rom, at, colours)
    blocks = _dw_blocks(prg, chr_rom, at, colours)
    out += _dw_tiles(prg, at, blocks)
    out += _dw_sheets(rom.chr, colours, DQ_SHEETS if japanese else None)
    out += _dw_palettes(prg, at, colours)
    maps = _dw_maps(prg, at, blocks)
    maps["battle"] = _dw_battle(prg, chr_rom, at, colours)
    if japanese:
        maps["message"] = dict(DQ_MESSAGE, font=_dq_font(rom.chr))
    return out, maps


# --- the backgrounds of the battles (Sylfried, 2026-11-28: behind every enemy, as an option): on the overworld
# LoadCombatBckgrnd's 14 x 14 tiles (CombatBckgndGFX, the maps' background tiles, CHR bank 1), the palette of each 2 x 2
# from its first tile (AddBlocksToScreen: below $C1 the sky, 0; below $CA the green mountains, 1; below $DE the
# foreground, 2; the horizon, 3), the overworld's palette; elsewhere its blank tile ($5F) everywhere: black. Placed at
# the screen's (80, 64) (x: its tile + 10, y: + 8), the enemy's sprites a line under their y (the NES's), as the game
# shows them; behind the Dragonlord's true form the game draws none: the black of his first form's. ---
DW_BATTLE_AT, DW_BATTLE_SIZE, DW_BLANK_TILE = (80, 64), 14, 0x5F
DW_BATTLE_PALETTES = ((0xC1, 0), (0xCA, 1), (0xDE, 2), (0x100, 3))
# (Sylfried, 2026-11-28: every enemy shown on the background of where it is met) the overworld's: those of EnemyGroupsTbl's rows of OvrWrldEnGrid (8 x 8 zones, a nibble each; 0: its row 0), and the
# golem met there (EN_GOLEM); the others (dungeons' rows: CaveEnIndexTbl, the Dragonlord's castle $10 and $12,
# Hauksness $0D; the green dragon, the axe knight, both Dragonlords): black. The background drawn as LoadCombatBckgrnd
# does, a 2 x 2 block a frame from the middle outward (CmbtBGPlcmntTbl: x in the high nibble, y in the low one, in
# tiles).
DW_BATTLE_BLOCKS, DW_OUTSIDE_FIXED = 49, (0x18,)
DW_FIGHT_MUSIC, DW_BOSS_MUSIC = "BGM%02d" % 0x0E, "BGM%02d" % 0x0F   # (InitFight: MSC_ENTR_FGHT; the true form's MSC_END_BOSS)
# an enemy's stats (EnStatTbl, 16 bytes each: attack, defense, hit points, spells, its resistances to SLEEP (high 4
# bits) and STOPSPELL, to HURT (high 4 bits) and its dodge, experience, gold), those its window shows (Sylfried,
# 2026-11-28: as the hero's window, its 5 rows: HP, attack, defense, G, E); the battle tries its resistances as the
# game: a spell fails when a random 0-15 is below it (ChkSpellFail), it dodges an attack when a random 0-63 is below
# its dodge (PlyrFight)
DW_STATS, DW_STATS_AT = ("hp", "atk", "def", "gold", "exp"), (2, 0, 1, 7, 6)
# A battle as the game's (Sylfried, 2026-11-28; the whole battle since 2026-11-29: the hero of the adventure played last,
# the enemy's turn, victory or death): its texts (the keys of the game's texts: the windows' and the messages), its
# sounds (SFX_*: SE<n - $7F>), its musics
DW_BATTLE_TEXTS = {
    "command": "window.command_battle.01", "fight": "window.command_battle.02", "spell": "window.command_battle.03",
    "run": "window.command_battle.04", "item": "window.command_battle.05", "spells": "window.spell.01",
    "lv": "window.popup.01", "hp": "window.popup.02", "mp": "window.popup.03", "gold": "window.popup.04", "exp": "window.popup.05",
    "near": "dialog.15.02", "what": "dialog.15.08", "attacks": "dialog.15.05", "excellent": "dialog.17.04",
    "chant": "dialog.04.00", "not_here": "dialog.15.09", "asleep": "dialog.15.12", "stopped": "dialog.15.13",
    "flee": "dialog.16.05", "dodge": "dialog.17.10", "fails": "dialog.15.11", "asleep_still": "dialog.16.08",
    "woke": "dialog.01.00", "spell_names": ["spell.%02d" % i for i in range(10)],
    # the rest of the battle: who acts first, the damage, the end, the enemy's turn
    "first": "dialog.15.04", "runs_away": "dialog.15.03", "damage": "dialog.15.06", "failed": "dialog.15.07",
    "blocked": "dialog.15.10", "won": "dialog.15.14", "yes": "window.yes_no.01", "no": "window.yes_no.02",
    "no_spell": "dialog.04.01", "low_mp": "dialog.04.02", "nothing": "dialog.04.13", "run_blocked": "dialog.16.06",
    "en_attacks": "dialog.16.09", "hp_lost": "dialog.16.10", "en_missed": "dialog.16.11", "en_chants": "dialog.16.12",
    "en_spell": "dialog.16.13", "hero_blocked": "dialog.16.14", "fire": "dialog.16.15", "sleep": "dialog.17.06",
    "still_asleep": "dialog.17.07", "wakes": "dialog.17.08", "recovered": "dialog.17.09", "dead": "dialog.01.01",
    "reveal": "dialog.18.09",
    # the items that do something in a battle (ChkCmbtItemUsed), in the inventory's order: their names (two lines, as
    # the inventory's window) and messages
    "items": [["item.17.1", "item.17.2"], ["item.19.1", "item.19.2"], ["item.25.1", "item.25.2"], ["item_b.02.1", "item_b.02.2"],
              ["item_b.00.1", "item_b.00.2"], ["item.26.1", "item.26.2"], ["item_b.01.1", "item_b.01.2"]],
    "herb": "dialog.16.07", "scale": "dialog.04.10", "scale_again": "dialog.04.11", "flute": "dialog.04.12",
    "golem": "dialog.16.03", "no_effect": "dialog.04.03", "harp": "dialog.05.01", "happy": "dialog.16.04",
    "ring": "dialog.04.14", "ring_again": "dialog.04.15", "cursed": "dialog.05.02", "cursed_again": "dialog.05.03"}
DW_BATTLE_ITEMS = ("herb", "scale", "flute", "ring", "belt", "harp", "necklace")
# the hero's inventory (InventorySlot12-78: the items' numbers; the herbs counted apart), what he wears (ModsnSpells:
# F_DRGSCALE, F_FTR_RING, F_CRSD_BELT, F_DTH_NECKLACE) and the armors that lessen the enemies' spells and fire
# (EqippedItems & AR_ARMOR: AR_ERDK_ARMR, AR_MAGIC_ARMR)
DW_BATTLE_BAG = {"scale": 4, "flute": 5, "ring": 6, "belt": 9, "harp": 10, "necklace": 11}
DW_BATTLE_WORN = {"scale": 0x10, "ring": 0x20, "belt": 0x40, "necklace": 0x80}
DW_ARMOR, DW_ERDRICK_ARMOR, DW_MAGIC_ARMOR = 0x1C, 0x1C, 0x18
DW_BATTLE_MUSIC = {k: "BGM%02d" % v for k, v in (("fight", 0x18), ("harp", 0x11), ("flute", 0x12), ("cursed", 0x17), ("victory", 0x19),
                                                  ("death", 0x14))}   # (MSC_REG_FGHT, MSC_SILV_HARP... MSC_VICTORY, MSC_DEATH)
DW_GOLEM = 0x18
# the bosses (the hub's rushes, Sylfried, 2026-11-29): the game's fixed fights, the golem, the green dragon by Gwaelin, the
# axe knight by Erdrick's armor, the Dragonlord's two forms (EN_GOLEM, EN_GDRAGON, EN_AXEKNIGHT, EN_DRAGONLORD1 and 2)
DW_BOSSES = (0x18, 0x1E, 0x21, 0x26, 0x27)
DW_BATTLE_HUB = {"points": "gl.fight.points", "cheated": "gl.fight.cheated", "rush_step": "gl.fight.rush.step",
                 "rush_stop": "gl.fight.rush.stop", "rush_heal": "gl.fight.rush.heal", "rush_result": "gl.fight.rush.result"}   # (the hub's: a rush's points, or none: a hero who cheated)
DW_BATTLE_SOUNDS = {k: "SE%02d" % (v - 0x7F) for k, v in (("run", 0x83), ("menu", 0x85), ("hit", 0x87), ("excellent", 0x88),
                                                            ("attack", 0x89), ("hurt", 0x8A), ("prepare", 0x8C), ("missed", 0x8D),
                                                            ("missed2", 0x8E), ("spell", 0x91), ("fire", 0x95))}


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
    return {**out, "order": [[v >> 4, v & 0x0F] for v in order], "music": DW_FIGHT_MUSIC, "boss": DW_BOSS_MUSIC,
            "musics": DW_BATTLE_MUSIC, "texts": DW_BATTLE_TEXTS, "sounds": DW_BATTLE_SOUNDS, "items": DW_BATTLE_ITEMS, "golem": DW_GOLEM,
            "bosses": DW_BOSSES, "hero": _dw_hero(prg, at),
            "costs": list(prg[at["spell_costs"]: at["spell_costs"] + 10]), "bag": DW_BATTLE_BAG, "worn": DW_BATTLE_WORN,
            "armor": {"mask": DW_ARMOR, "erdrick": DW_ERDRICK_ARMOR, "magic": DW_MAGIC_ARMOR}}


DW_LEVELS = 30


def _dw_hero(prg, at):
    """The tables of the hero's stats (LoadStats; hub/progress.py hero_of_log): {levels: the experience of each level,
    stats: each level's [strength, agility, max HP, max MP, ModsnSpells' bits, SpellFlags], weapons, armors, shields: their
    bonuses}."""
    word = lambda o: prg[o] | prg[o + 1] << 8
    return {"levels": [word(at["level_exp"] + 2 * i) for i in range(DW_LEVELS)],
            "stats": [list(prg[at["level_stats"] + 6 * i: at["level_stats"] + 6 * i + 6]) for i in range(DW_LEVELS)],
            "weapons": list(prg[at["weapon_bonus"]: at["weapon_bonus"] + 8]), "armors": list(prg[at["armor_bonus"]: at["armor_bonus"] + 8]),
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
# Dragon Quest's places its own texts name (its dialogs; Sylfried, 2026-12-06: the game's things in its language): the maps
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
    # the places of each map that lead elsewhere (Sylfried, 2026-11-27), where the game changes maps: the entrances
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
        # (the edges one can walk off: one zone all around the map, wherever the game lets one leave it; Sylfried, 2026-11-28)
        if out and m["id"] != "world" and m["border"] < DW_WALL and any(
                cells[y * w + x] < DW_WALL for y in range(h) for x in range(w) if x in (0, w - 1) or y in (0, h - 1)):
            zones[m["id"]].append({"x": -1, "y": -1, "w": w + 2, "h": h + 2, "to": list(out), "d": DW_DOWN, "sound": DW_CHANGE_SOUND, "ring": True})
    # where one enters each map by default (Sylfried, 2026-11-29: a character walked starts there): its first connection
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


# --- the map editor of the tiles' tab (Sylfried, 2026-11-28): the blocks of each kind of map (without the water's
# shores), the water and its shores as DoWtrConv draws them on the world (GenBlkConvTbl's first 16, by the sides where
# the block beside it is neither water nor bridge: top 1, left 2, right 4, bottom 8; beyond the map: water), the
# block an empty place has (the world: water; a town: grass; a dungeon: the dark) ---
def _dw_editor(prg, at):
    sets = {k: list(dict.fromkeys(b for b in v if b < at["blocks_count"])) for k, v in _dw_sets(prg, at).items()}
    water = [prg[at["gen_conv"] + i] for i in range(16)] if at["shores"] else [prg[at["world_conv"] + 0x4]] * 16
    return {"sets": sets, "water": water, "wet": [prg[at["world_conv"] + 0x4], prg[at["world_conv"] + 0xB]],
            "base": {"world": water[0], "town": prg[at["gen_conv"] + 16], "dungeon": prg[at["gen_conv"] + 32 + 7]}}


# --- a change of maps (Sylfried, 2026-11-28), as the game fades (PalFadeOut, PalFadeIn): every 4 frames the palettes
# again, each colour minus $10, $20... (LoadPalData: below 0, black $0F): out from $00 to $40, in from $30 to $00. Under
# a roof (ChkCoveredArea): from outside, the covered blocks are drawn as small tiles, BLK_SML_TILES, and the characters
# under them not at all; from inside, the others as a black block, BLK_BLANK, beyond the map too (HasCoverData: out of
# it, not covered). ---
DW_BLACK, DW_FADE_FRAMES, DW_FADE_OUT, DW_FADE_IN = 0x0F, 4, [0x00, 0x10, 0x20, 0x30, 0x40], [0x30, 0x20, 0x10, 0x00]
DW_ROOF = {"outside": 0x15, "inside": 0x16}
DW_OPENED = 0x04                                         # (BLK_BRICK) a chest taken, a door opened: a brick floor until one leaves the map
                                                         # (GetBlockID: TrsrXPos, DoorXPos; Sylfried, 2026-11-28)
DW_TALK_SOUND = "SE%02d" % (0x90 - 0x7F)                 # SFX_TEXT: the beep of a message being written (Sylfried,
                                                         # 2026-11-28: a click on a character without a service)


# --- the triggers (Sylfried, 2026-11-28): the game's events that change a map, at the place where the player makes them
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


# --- what lives on the maps (Sylfried, 2026-11-27), as at the start of the game: their music; their characters (NPCMobPtrTbl:
# the maps $04 to $0E, a table of moving ones then one of static ones, 3 bytes each: NNNXXXXX _DDYYYYY and the byte of
# what they say; NNN their kind (GetNPCSpriteIndex: the wizard is the Dragonlord on the Dragonlord's last floor, the
# woman Gwaelin in the throne room, where she is only once brought back: LoadMapNPCs takes her out, NPC $27), DD the
# way they face); the covered parts of four towns (a nibble a block as their maps, bit 3: under a roof; one does not
# walk from inside to outside: NPC movement); the services of those who offer one (the byte of what they say, the
# talk routine's: weapons and armour shops $00-$06, tool shops $07-$0B, keys $0C-$0E, fairy water $0F-$10, inns
# $11-$15; the curse remover $67, the wizard who restores the MP $6A, the guardians of the staff of rain and of the
# rainbow drop $6C, $6D, the king $6E); the chests (TreasureTbl: map, x, y, treasure; a chest block of no entry:
# nothing to take, DoTake); the doors and the sound of one opening (Sylfried, 2026-11-27). The names of the items: the game's in the hub's language, by ItemCostTbl's order (the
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
               0x6E: {"kind": "save"}}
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


# --- the glossary's items (Sylfried, 2026-12-07: every item of the game by kind, debug ones left out; each shown once owned,
# or bought 5 points): weapon, shield, armor, helmet, accessory, tool (consumables), key (important items). Dragon Warrior's:
# ItemCostTbl's order (DW_ITEM_NAMES; the ball of light and the tablet are no items of the bag), their price where a shop
# sells them (the keys': each key shop's, ChkBuyKey), what a shop gives for them (half of ItemCostTbl's, the weapons' and
# armour's when another is bought; Sylfried, 2026-12-08), what those used do (the hub's texts gl.iuse.<use>), the bonus each piece of equipment gives (LoadStats' tables; the
# dragon's scale: 2 of defence) ---
ITEM_KINDS = ("weapon", "shield", "armor", "helmet", "accessory", "tool", "key")
DW_ITEM_KINDS = ["weapon"] * 7 + ["armor"] * 7 + ["shield"] * 3 + ["tool"] * 5 + \
                ["accessory", "key", "accessory", "key", "key", "accessory", "key", "accessory", "key", "key", "key"]
DW_KEY, DW_SCALE, DW_SCALE_DEFENCE = 0x12, 0x16, 2
DW_ITEM_USES = {0x11: "herb", DW_KEY: "key", 0x13: "torch", 0x14: "fairy_water", 0x15: "wings"}
# (what the others do: the magic armor, Erdrick's, the cursed belt and the death necklace; the hub's texts gl.ifx.<effect>, 2026-12-09)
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


# what an NPC says (Sylfried, 2026-11-28: its lines in the gallery), as the talk routine finds it from its third byte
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
    return {"id": "monster.%02d" % DW_MONSTERS, "n": DW_MONSTERS, "phase": 2, "kind": "monsters", "palettes": [normal, red],
            # (in the middle of the battle's window, Sylfried, 2026-12-02; no other background: the game draws none)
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
    prg = bytearray(0x12000 + 2 * len(DQ_COVERS) + 6 * DW_LEVELS)
    for b in range(3):
        prg[b * 0x4000:(b + 1) * 0x4000] = rom.prg[:0x4000]
    prg[0xC000:0x10000] = rom.prg[0x4000:0x8000]
    prg[0x10000:0x12000] = rom.chr[DQ_CHR3:DQ_CHR3 + 0x2000]
    at = {k: 0x10000 + v[1] - DQ_CHR3 if isinstance(v, tuple) else _dw_offset(v) for k, v in DQ_TABLES.items()}
    for i, (n, v) in enumerate(DQ_COVERS.items()):
        struct.pack_into("<H", prg, 0x12000 + 2 * i, v)
        at["cover_%02x" % n] = 0x12000 + 2 * i
    at["level_stats"] = 0x12000 + 2 * len(DQ_COVERS)
    prg[at["level_stats"]:] = rom.chr[DQ_LEVEL_STATS:DQ_LEVEL_STATS + 6 * DW_LEVELS]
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
    if f"{platform}/{game}" in DQ456_GALLERY:
        return _dq4_models(f"{platform}/{game}", lang)
    items, maps, english = _read(platform, game)
    raw = maps.get("_raw")
    words = _game_language(platform, game, lang)
    out = [dict(m, name=_name(words, m["name"], english) if m["name"] else None, **({"article": _text(words, m["article"], english)} if "article" in m else {}))
           for m in items]
    maps = json.loads(json.dumps({k: v for k, v in maps.items() if k != "_raw"}))
    battle = maps.pop("battle", None)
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
        text = lambda v: [text(x) for x in v] if isinstance(v, list) else _text(words, v, english)
        battle["texts"] = {k: text(v) for k, v in battle["texts"].items()}
        # (the hub's own texts, in the language of the game's texts: the hub's, else English as they are; Dragon Quest's: the hub's)
        mine = lang if _pack(lang) or f"{platform}/{game}" == JAPANESE and pack_path("hub/ui", lang).exists() else "en-us"
        hub, en = Pack.load(pack_path("hub/ui", mine)).texts, Pack.load(pack_path("hub/ui", "en-us")).texts
        battle["texts"].update({k: fields(hub.get(v)).get("text") or fields(en.get(v)).get("text") for k, v in DW_BATTLE_HUB.items()})
    things = _named(json.loads(json.dumps(_dw_items(raw, battle["hero"]))), words, english) if raw and battle else []
    return {"fps": FPS, "kinds": list(KINDS), "models": json.loads(json.dumps(out)), "battle": battle, "maps": maps, "items": things}


def _read(platform, game):
    """(models, maps, the ROM's English) of a game, read once from its files (each game's kept: Bonus goes from one to
    another; read again when its files change)."""
    key = f"{platform}/{game}"
    if key in DQ456_GALLERY:
        return _dq4_read(key)
    if key not in GAMES:
        raise LookupError("no gallery for " + key)
    path, us = (sources.famicom_rom(), sources.nes_rom()) if key == "famicom/dq1" else (sources.nes_rom(), None)
    stamp = (key,) + tuple((str(f), f.stat().st_size, f.stat().st_mtime) for f in (path, us) if f)
    if stamp not in _CACHE:
        sources.dw_port()
        from dw_pc import rom as ROM, texts as TEXTS
        rom = ROM.load(path)
        english = {t.key: t.english for t in TEXTS.extract(ROM.load(us or path).prg)} if us or key == "nes/dq1" else {}
        if key == JAPANESE:                                  # (its own texts; Dragon Warrior's English: their placeholders)
            from dw_pc import japanese as JP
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
    without the half, place.*, char.*), as its own texts write them (Sylfried, 2026-12-06: the game's things in its language)."""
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
    if f"{platform}/{game}" not in GAMES or f"{platform}/{game}" == JAPANESE or not _pack(lang):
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


# --- pictures made in Bonus (Sylfried, 2026-11-29: a message in the game's window, a map of the Designer) saved as an
# image, in the format chosen: data/images/<name>-<date>.<ext>. The page sends a PNG (base64); Pillow writes the others. ---
IMAGE_FORMATS = {"png": "PNG", "jpg": "JPEG", "webp": "WEBP", "bmp": "BMP", "gif": "GIF", "tiff": "TIFF"}


def save_image(name, data, fmt="png", folder=None):
    """-> {file, folder}: the picture `data` (a PNG, base64 or a data URL) saved as `fmt` (IMAGE_FORMATS); in a folder of its
    own under data/images when `folder` is given (the resources saved together, Sylfried 2026-12-07)."""
    import io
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


# --- the Designer's scenes (Sylfried, 2026-11-29): a map made there saved under a name, used again there or behind a message
# (hub/web/gallery.js): data/designs/<platform>.<game>.json {name: {set, w, h, cells: base64 of a block a cell, npcs:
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
    holds}, shops: {"<shop>": its items}} as the port makes them (dw_pc/randomizer.py tables), named in `lang`; {} without
    one (Sylfried, 2026-11-30: the maps show the adventure played's)."""
    if not isinstance(settings, dict) or not (settings.get("items") or settings.get("shops")):
        return {}
    sources.dw_port()
    from dw_pc import randomizer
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


# --- Dragon Quest IV (mobile; Sylfried, 2026-12-02: all the game's resources in its Bonus, its monsters first; his review
# of the evening: its Bestiary as Dragon Warrior's, each monster on its battle's scenery), from the player's files (read in
# libdq4core.so and the game files; the port draws them through the engine, its battle_scene.py):
# - a monster's graphic, by its own number: libdq4core.so's table DQ4_GRAPHICS, 4 bytes a row: its texture m<n> (none: 0 for
#   another number than 0), its animation file assets/monster/m<n>.dssa (GameMonsterData::getAnimationFileIndex);
# - the texture: datapack.unity3d's picture m<n> (256 x 256, the monster's pieces);
# - the animation file: "MonsterAnimation", 14 animations (from 0x20: offset from 0x90 and size; size 0: none; the first, at
#   rest), each a DSSA block: its cells and frames counted at 0x10, its cells from 0x20 (16 bytes: kind (0 a piece of the
#   texture, 1 the monster's own place, 2 points), 0, then y0, x0, y1, x1, the piece's middle y, x), 8 bytes, its frames'
#   table (8 bytes a frame: offset from the block, size), its frames ('FRAM', its number, its parts counted, 0; 16 bytes a
#   part: cell, flags (the low 4 bits: the kind of cell it shows; 0x10 mirrored left to right, 0x20 upside down, 0x40 a
#   piece of another texture: its effects), 0, its frame, x, y, scale x and y (4096: 1), rotation (radians x 4096, counterclockwise,
#   around the piece's middle),
#   opacity (31: opaque), order (the highest over)). The part of kind 1 moves the whole monster (its jumps: checked against
#   the engine's own vertices, a battle of the port). One frame an engine step (1/30 s);
# - its stats: param_monster_monster.dat (60 bytes a row after 4: its number, gold, experience, MP, HP, attack, defence,
#   agility, 16 bits each);
# - where it is met: libdq4core.so's tables DQ4_TABLES (the encounters' rows: 12 monsters from + 2, 1000 none, the special
#   party at + 26; the maps' rows of a row: param::MonsterMap, its row at + 0, its map at + 3; each map's battle scenery and
#   event one: param::FloorParam, at + 2, + 10, + 21; the world's rows: those of no map, the sea's those of
#   EncountSeaTile) and, for a boss, the map whose script starts its fight (DQ4_FIGHT_OPS, its row at + 8; the special
#   party's monsters: 6 bytes from + 2);
# - its battle's scenery: the port's own map (its cache, made from the APK), drawn at the battle camera's rest (the port's
#   camera.py: position, angle, field of view, the scenery's scale) on the DS's screen (DQ4_SCENE), the monster's feet at
#   DQ4_FEET (the monsters stand 9.95 units from the camera, a pixel of theirs a pixel of the screen); one for each time of
#   day (DQ4_TIMES: day, evening, night; the dawn has the night's). Without the port's cache: no scenery.
# Its name: the game's (b1002000, its number; hub/sound_contexts.py game_names); a boss: no indefinite article in its English
# name (a name of its own). The graphics without a name (parts of the last boss's forms) and those without an animation:
# not yet. shortcut: the effects of another texture (flag 0x40) are not drawn; their texture's choice still to read.
DQ456_GALLERY = ("mobile/dq4",)
DQ4_GRAPHICS = (0xC94F8, 326)
DQ4_TABLES = {"encount": (0xEA198, 256, 40, 168480), "monster_map": (0xED834, 201, 12, 636), "floor": (0xE297C, 544, 42, 256728),
              "special": (0xECB30, 128, 32, 73332), "sea": (0xFD019, 1, 256, 396)}
DQ4_FIGHT_OPS = (120, 136, 270, 356)
DQ4_ANIM_FIRST = 0xC9CDC                                    # MonsterAnim::getDataIndex: a monster's first row (u16)
DQ4_FPS = 30
DQ4_NAMES = "b1002000"
DQ4_SCENE, DQ4_FEET, DQ4_SCENE_K = (256, 192), (128, 114), 4      # (the DS's screen; a monster's feet; the sceneries' pictures: so many times larger)
# the ground of a world's tile (FieldPlayerManager::getLandType: 1 grass, 2 flowers, 3 sand, 4 forest, 5 hills, 7 the coast, 8 and 9 the sea, 10 a
# swamp) -> its battle scenery
DQ4_LANDS = {1: "pl", 2: "pl", 3: "sd", 4: "wd", 5: "mt", 7: "pl", 8: "se", 9: "se", 10: "po"}
DQ4_PHASE_AFTER = {205: 174}                                 # (Psaro the Manslayer's second form: after his first, far in the list)
DQ4_CHANGES = {174, 304}                                     # the bosses whose later forms come by the game's own change of form (the port's engine.TRANSFORMS: Psaro's, Aamon's); the others' are stances of the same monster (Foo Yung's, Chow Mein's: an action of their own swaps them, the same stats and look, other moves)
# their order (Sylfried, 2026-12-09): the game's book's (param::BookData: a page 8 bytes, its monster the first u16; the monsters, then
# the bosses), those it lacks after another (Attila the Two to Knight Samson after Master Kung...); the mimic's copies of the party:
# its looks (one card); "Monsters" (the arena's group) not shown
DQ4_BOOK = (0xE22E8, 210)
DQ4_AFTER = {175: 35, 176: 175, 177: 176, 178: 177, 171: 170, 194: 181, 174: 188, 304: 302, 212: 28, 213: 137, 214: 113, 173: 167}
DQ4_LOOKS, DQ4_HIDDEN = {n: 122 for n in range(215, 225)}, {310}
# met as another one is: Aamon's forms, the king slime (slimes together), the doubles of the party (mimics')
DQ4_AS = {306: 304, 307: 304, 308: 304, 309: 304, 107: 0, 214: 113, **dict.fromkeys(range(215, 225), 122)}
# the fights whose scenery the engine chooses (BattleScriptManager::setEncountMap): Foo Yung and Chow Mein's, another each time they are beaten; the wells'
DQ4_FIGHT_SCENES = {243: tuple("btldpou%d" % n for n in range(1, 10))}
DQ4_TIMES = {1: "n", 2: "d", 3: "e", 4: "n"}                # a battle's scenery by the time of day (StageStatus::getBtlMapName): dawn, day, evening, night
DQ4_STATS = ("gold", "exp", "mp", "hp", "atk", "def", "agi")
DQ4_DROP, DQ4_DROP_RATE, DQ4_RATES = 0x10, 0x1F, (1, 8, 16, 32, 64, 128, 256, 4096)       # (its row: the item it may drop, its chance, one in these, none above; MonsterStatus::getDropItem)
# its Resources (Sylfried, 2026-12-02: all the game's pictures): its 2D textures by group (gl.<group>: the title screens and
# logos, the characters' sheets, the maps, the other sheets: windows, menus, spells' effects), its 3D ones (.tim) left out
DQ4_RESOURCES = (("titles", r"retro4_splash_1536x2048|taptostart|Retro4_copyright|sqex|arte_logo720_240|warning"),
                 ("pal.sprites", r"h\d{3}"), ("maps", r"\w\w_map\d|dsdq4wmap01|gw|yw"),
                 ("sheets", r"MenuTexture|Button|PotalButton|waku3?|common|shop|encyclopedia|field|bgkm|tama|m[589]\d{3}"))
# its Maps (hub/maps4.py; the port's own 3D maps, its cache): each named by its place as the game's saves name it
# (profile::SaveLoad::getPlaceNameNo of libdq4core.so: a map's first two letters -> b1007000#<n>; the castles of Burland,
# Endor and Canalot, entered from their towns: by them)
DQ4_PLACE_OF = {"ca": 31, "cb": 26, "cc": 16, "cd": 17, "ce": 23, "cf": 15, "cg": 22, "ch": 30, "ci": 33, "cj": 36, "ck": 39, "dp": 41, "fk": 39, "ha": 31, "hc": 16, "hh": 30,
                "ma": 32, "mb": 49, "mc": 27, "md": 4, "me": 28, "mf": 7, "mh": 25, "mi": 11, "mj": 24, "mk": 37, "mm": 18, "mn": 19,
                "mo": 21, "mq": 34, "mr": 35, "ms": 38, "sh": 20, "sm": 40, "ss": 50}
_DQ4 = {}
_DQ4_LOCK = __import__("threading").RLock()                 # (the models and the prices read at once: read once)
_DQ4_TEXTURES = __import__("threading").RLock()             # (its textures: UnityPy reads one thing at a time)
_DQ4_DRAWING = __import__("threading").Lock()
_DQ4_KEPT = {}                                              # (what is kept on the disk: a lock each)
_DQ4_KEPT_MEM = {}                                          # (and in memory once read: {name: (stamp, value)})


def _dq456_files(key):
    folder = sources.DATA / "games" / key
    return folder / "split_UnityDataAssetPack.apk", folder / "split_config.arm64_v8a.apk"


def _dq456_ready(key):
    from . import games as GAMES_
    return all(f.is_file() for f in _dq456_files(key)) and GAMES_.title_ready()


def _dq4_width(data, fallback):
    """A DQ IV monster's width in a battle's row (BattleMonsterDraw2::setup: the monsters side by side, each as wide as DSSACharacter::getWidth, the row centred): its
    null points 7 and 8 (cells of kind 2, their number + 2, their origin + 14) in the first of its animations that has them; else `fallback`."""
    for k in range(14):
        off, size = struct.unpack_from("<II", data, 0x20 + 8 * k)
        if not size:
            continue
        at = 0x90 + off
        nulls = {}
        for i in range(struct.unpack_from("<I", data, at + 0x10)[0]):
            kind, n, *_, x = struct.unpack_from("<8h", data, at + 0x20 + 16 * i)
            if kind == 2:
                nulls[n] = x
        if 7 in nulls and 8 in nulls and nulls[8] > nulls[7]:
            return nulls[8] - nulls[7]
    return fallback


def _dssa(data, at):
    """A DSSA block -> (cells: {index: [x, y, w, h, middle x, middle y]} of the texture's pieces, frames: [[part]]: [cell,
    flags, x, y, scale x, scale y, rotation (radians x 4096, counterclockwise), opacity (0 to 31)] in their order; nulls: {a place
    for an effect: (x, y)})."""
    ncell, nframe = struct.unpack_from("<II", data, at + 0x10)
    cells, nulls, p = {}, {}, at + 0x20
    for i in range(ncell):
        kind, row, y0, x0, y1, x1, my, mx = struct.unpack_from("<8H", data, p + 16 * i)
        if kind == 0 and x1 > x0 and y1 > y0:
            cells[i] = [x0, y0, x1 - x0, y1 - y0, (x1 - x0) / 2, (y1 - y0) / 2]          # (turned and scaled around its middle)
        elif kind == 2:
            nulls[row] = (mx - 65536 * (mx >> 15), my - 65536 * (my >> 15))
    frames, table = [], p + 16 * ncell + 8           # (8 bytes, then the frames' table: offset from the block, size)
    for i in range(nframe):
        q = at + struct.unpack_from("<I", data, table + 8 * i)[0]
        if data[q:q + 4] != b"FRAM":
            raise ValueError("DSSA: no frame at %#x" % q)
        n = struct.unpack_from("<I", data, q + 8)[0]
        parts = [struct.unpack_from("<BBBBhhhhhBB", data, q + 16 + 16 * k) for k in range(n)]
        frames.append([[c, fl, x, y, sx, sy, rot, alpha] for c, fl, _, _, x, y, sx, sy, rot, alpha, _ in sorted(parts, key=lambda p: p[10])])
    return cells, frames, nulls


def _dq4_pieces(cells, frame):
    """A frame's pieces of its own texture, the whole monster moved by its part of kind 1 (its pieces flagged 0x40, glows such
    as the flamethrower's flames, of the same texture: drawn added, hub/web/gallery.js glParts)."""
    dx, dy = next(((x, y) for c, fl, x, y, *_ in frame if fl & 0xF == 1), (0, 0))
    return [[c, fl, x + dx, y + dy, *rest] for c, fl, x, y, *rest in frame if not fl & 0x0F and c in cells]


def _dq4_box(cells, frames):
    """(x0, y0, x1, y1) around all the frames' pieces, from their place (rotated and scaled)."""
    import math
    xs, ys = [], []
    for parts in frames:
        for c, fl, x, y, sx, sy, rot, _a in parts:
            _, _, w, h, mx, my = cells[c]
            if fl & 0x10:
                mx = w - mx
            if fl & 0x20:
                my = h - my
            r = -rot / 4096
            co, si = math.cos(r), math.sin(r)
            for px, py in ((-mx, -my), (w - mx, -my), (-mx, h - my), (w - mx, h - my)):
                px, py = px * sx / 4096, py * sy / 4096
                xs.append(x + px * co - py * si); ys.append(y + px * si + py * co)
    if not xs:
        return 0, 0, 1, 1
    return math.floor(min(xs)), math.floor(min(ys)), math.ceil(max(xs)), math.ceil(max(ys))


def _dq4_parts(frame, index, x0=0, y0=0):
    """A frame's pieces for the page: [cell, flags, x, y, scale x, scale y, rotation (radians, clockwise), opacity (0 to 1)]."""
    return [[index[c], fl, x - x0, y - y0, round(sx / 4096, 4), round(sy / 4096, 4), round(-rot / 4096, 4), round(a / 31, 3)] for c, fl, x, y, sx, sy, rot, a in frame]


def _dq4_actions(n):
    """What the game's book of monsters plays at its Action button (BookMonsterDraw::startAnimation), for the page: [{the monster's animation:
    its cells, its frames ([pieces], from where it stands), its sound effect, its effect (its texture, cells and frames, where it
    is, after how many frames)}], those of its six actions, each once (the monster's row: the actions at + 0x12, u16, their kind at
    + 0x28; libdq4core.so's MonsterAnim: 24 bytes a row: + 4 the monster, 1000 any, + 6 the action, + 8 the sound, + 0xc twice the
    effect's delay, + 0x10 the kind, + 0x11 the effect, + 0x12 the animation, + 0x15 the place of the effect)."""
    import zipfile
    from . import sound_contexts
    apk, libs = _dq456_files("mobile/dq4")
    with zipfile.ZipFile(libs) as z:
        lib = z.read("lib/arm64-v8a/libdq4core.so")
    rows, first = sound_contexts._dq4_table(lib, "anim"), struct.unpack_from("<H", lib, DQ4_ANIM_FIRST + 2 * n)[0]
    anim = struct.unpack_from("<Hh", lib, DQ4_GRAPHICS[0] + 4 * n)[1]

    def row_of(action, kind):
        for i in range(first, len(rows)):
            mon, act, _ = struct.unpack_from("<3H", rows[i], 4)
            if i > first and mon not in (n, 1000):
                return None
            if act == action and rows[i][0x10] == kind:
                return rows[i]
        return None

    def play(cells, frames):
        used = sorted({c for f in frames for c, *_ in f})
        index = {c: i for i, c in enumerate(used)}
        return {"cells": [cells[c] for c in used], "frames": [_dq4_parts(f, index) for f in frames]}
    out, seen = [], set()
    with zipfile.ZipFile(apk) as z:
        data = z.read(f"assets/monster/m{anim:03d}.dssa")
        block = lambda k: struct.unpack_from("<II", data, 0x20 + 8 * k)      # noqa: E731
        monster = z.read("assets/param/param_monster_monster.dat")[4 + 60 * n:64 + 60 * n]
        for k in range(6):
            r = row_of(struct.unpack_from("<H", monster, 0x12 + 2 * k)[0], monster[0x28 + k])
            if r is None or r[0x12] > 13 or not block(r[0x12])[1] or (r[0x12], r[0x11]) in seen:
                continue
            seen.add((r[0x12], r[0x11]))
            cells, frames, nulls = _dssa(data, 0x90 + block(r[0x12])[0])
            a = {**play(cells, [_dq4_pieces(cells, f) for f in frames]), "sound": struct.unpack_from("<H", r, 8)[0] or None}
            effect = 42 if r[0x11] == 241 else r[0x11]
            file = f"assets/effect/e{effect:03d}.dssa"
            if effect not in (0, 217) and file in z.namelist():
                ecells, eframes, _ = _dssa(z.read(file), 0)
                place = r[0x15] >> 2 & 15
                x, y = nulls.get(place) or (_dssa(data, 0x90 + block(1)[0])[2].get(place & 3) if block(1)[1] else None) or (0, 0)
                a["fx"] = {**play(ecells, [_dq4_pieces(ecells, f) for f in eframes]), "atlas": f"/gallery/mobile/dq4/res.m5{effect:03d}.png", "at": [x, y],
                           "wait": struct.unpack_from("<H", r, 0xC)[0] // 2, "scale": struct.unpack_from("<i", r)[0] / 4096}
            out.append(a)
    return out


def _dq4_table(lib, name):
    start, n, size, ident = DQ4_TABLES[name]
    if struct.unpack_from("<I", lib, start - 4)[0] != ident:
        raise ValueError(f"libdq4core.so: no {name} table where it should be (another version of the game?)")
    return [lib[start + size * i: start + size * (i + 1)] for i in range(n)]


def _dq4_field():
    """{an encounters' row: {battle scenery: the world's blocks it has it on}} of the worlds (param_map_tile1.dat to 3: chapters 1, 2 and 4, 3,
    5; seatile at sea: a row a block of 16 tiles; gottile and yamitile: the other two worlds' one row, never at sea; the scenery by the ground:
    FieldPlayerManager::getLandType, StageStatus::setBtlMapNameOnField)."""
    import numpy as np
    from . import maps4
    out, rows = {}, lambda name: maps4._asset(f"param/param_map_{name}.dat")[4:]
    for n in range(3):
        c = maps4._field(n)
        w, h, bw, bh = c["WSYN"][:4]
        kinds = np.frombuffer(c["WTEX"][:len(c["WTEX"]) // 6 * 6], np.uint8).reshape(-1, 6)[:, 0]
        cells = np.minimum((np.frombuffer(c["WMAP"], "<u2")[:w * bw * h * bh].astype(int) - 1) & 0x3FF, len(kinds) - 1)
        ground = kinds[cells].reshape(h * bh, w * bw)
        for y in range(0, ground.shape[0], 16):
            for x in range(0, ground.shape[1], 16):
                lands = {DQ4_LANDS[a] for a in set(ground[y:y + 16, x:x + 16].flat) if a in DQ4_LANDS} - ({"se"} if n else set())  # (no ship in the other two worlds: no battle at sea there, 2026-12-09)
                block = y + x // 16
                for land in lands:
                    if n:
                        of = [rows("yamitile" if n == 2 else "gottile")[0]]
                    else:
                        of = [rows("seatile")[block]] if land == "se" else [r for r in {rows(f"tile{k}")[block] for k in (1, 2, 3)} if r != 0xFF]
                    for r in of:
                        name = f"btl_{land}" + ("_dk" if n == 2 else "")
                        out.setdefault(r, {})[name] = out.get(r, {}).get(name, 0) + 1
    return out


def _dq4_places(lib, z, names, english):
    """{monster: {battle scenery: {where: how many}}}: its rows' maps' sceneries, the worlds' (where: ""), and those of the fights the maps'
    scripts start (cmd_encount: the scenery of the events, or the map's own; the two that BattleScriptManager::setEncountMap
    changes). Another form of a boss (the same name, the next number): the first one's. Its row too (_DQ4 "rows"): that of its
    own fight, with its music."""
    from .sound_contexts import _script_commands
    text = lambda b: b.split(b"\0")[0].decode("ascii", "replace")          # noqa: E731
    base = lambda n: re.sub(r"_[den]$", "", n) if n.startswith("btl") else None    # noqa: E731
    rows, special = _dq4_table(lib, "encount"), _dq4_table(lib, "special")
    maps, field = {}, _dq4_field()
    for r in _dq4_table(lib, "monster_map"):
        maps.setdefault(struct.unpack_from("<H", r, 0)[0], set()).add(text(r[3:11]))
    floor = {text(r[2:10]): (base(text(r[10:21])), base(text(r[21:32]))) for r in _dq4_table(lib, "floor")}
    out, rows_of = {}, {}

    def met(row, scene, where, count=1):
        party = struct.unpack_from("<H", rows[row], 26)[0]
        mons = {m for m in struct.unpack_from("<12H", rows[row], 2) if m != 1000}
        if 0 < party < len(special):
            mons |= {m for m in (struct.unpack_from("<H", special[party], 2 + 6 * k)[0] for k in range(4)) if m and m != 1000}
        for m in mons if scene else ():
            places = out.setdefault(m, {}).setdefault(scene, {})
            places[where] = places.get(where, 0) + count
        return mons
    for n, r in enumerate(rows):
        for m in struct.unpack_from("<12H", r, 2):
            if m != 1000:
                rows_of.setdefault(m, n)
        for name in maps.get(n, ()):
            met(n, floor.get(name, (None, None))[0], name)
        for scene, count in field.get(n, {}).items():
            met(n, scene, "", count)
    for name in names:                                          # (the fights of the story)
        if not name.startswith("assets/script/"):
            continue
        for op, raw in _script_commands(z.read(name), 12):
            kind, row = struct.unpack_from("<2i", raw, 4)
            if op not in DQ4_FIGHT_OPS or not 0 <= row < len(rows):
                continue
            own, event = floor.get(name[14:-4], (None, None))
            for scene in DQ4_FIGHT_SCENES.get(row) or ((event or own) if kind else (own or event),):
                for m in met(row, scene, name[14:-4]):
                    rows_of.setdefault(m, row)
    for m in sorted(english):
        first = DQ4_AS[m] if m in DQ4_AS else next((k for k in sorted(out) if english.get(k) == english[m]), None)
        if m not in out and first in out:
            out[m], rows_of[m] = out[first], rows_of.get(first, 0)
    _DQ4["rows"] = rows_of
    return out


def _dq4_cache_folders():
    import glob, os
    from . import progress
    return [os.environ["DQ_MAP_CACHE"]] if os.environ.get("DQ_MAP_CACHE") else glob.glob(str(progress.ROOT / "projects" / "dq456-portage" / "data" / "cache" / "dq4" / "*"))


def _dq4_map_cache(name, day_first=True):
    """The port's own map `name` (its cache: the maps the port made from the APK; a battle scenery its day's first), None without it."""
    import os, pickle
    folders = _dq4_cache_folders()
    for base in (f"{name}_d", name, f"{name}_e", f"{name}_n") if day_first else (name, f"{name}_d", f"{name}_e", f"{name}_n"):
        for d in folders:
            f = os.path.join(d, f"map15_{base}.pkl")
            if os.path.isfile(f):
                with open(f, "rb") as fh:
                    return pickle.load(fh)
    return None


def _dq4_camera(aspect):
    """The battle camera at rest (the port's camera.py _battle_camera, its constants): (its matrix, the scenery's)."""
    import math
    import numpy as np
    ex, ey = 0.703125, -360.0                               # (the engine's angle (-0.703125, 180, 0): euler (-x, -(y + 180), z))
    cx, sx, cy, sy = math.cos(math.radians(ex)), math.sin(math.radians(ex)), math.cos(math.radians(ey)), math.sin(math.radians(ey))
    R = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]]) @ np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]])
    pos, fw, top = np.array([0.0, 4.75, -39.8125]), R @ np.array([0.0, 0.0, 1.0]), R @ np.array([0.0, 1.0, 0.0])
    right = np.cross(top, fw); right /= np.linalg.norm(right); top = np.cross(fw, right)
    th = math.tan(math.atan(math.tan(math.radians(48.0 * 4 / 3) / 2) / (4 / 3)))      # (its field of view: 48 x 4/3 across a 4/3 screen)
    n, f = 0.25, 500.0
    M = np.zeros((4, 4))
    M[0, :3], M[0, 3] = right / (th * aspect), -pos @ right / (th * aspect)
    M[1, :3], M[1, 3] = top / th + 0.04 * fw, -pos @ top / th - 0.04 * (pos @ fw)     # (SceneCamera.s_yOffset: the image 0.04 higher)
    M[2, :3], M[2, 3] = fw * (f + n) / (f - n), -pos @ fw * (f + n) / (f - n) - 2 * f * n / (f - n)
    M[3, :3], M[3, 3] = fw, -pos @ fw
    return M, M @ np.diag([6.0, 6.0, 6.0, 1.0])


def _dq4_raster(c, W, H, project, img):
    """A 3D map's triangles drawn into `img` (H x W x 3 floats): textured, their vertices' colours, their alpha cut at a half;
    project(positions) -> (x, y on the picture, w: perspective, depth: nearer smaller). -> the depth of each pixel (inf: none)."""
    import math
    import numpy as np
    depth = np.full((H, W), np.inf, np.float32)
    for key, (pos, uv, col) in c["groups"].items():
        tex = c["textures"].get(key)
        if tex is None or uv is None or col is None:
            continue
        th, tw = tex.shape[:2]; tex = tex.astype(np.float32) / 255.0
        X, Y, Wp, D = project(pos)
        for t in range(0, len(pos) - 2, 3):
            w = Wp[t:t + 3]
            if (w <= 1e-4).any():
                continue
            xs, ys = X[t:t + 3], Y[t:t + 3]
            x0, x1 = max(int(xs.min()), 0), min(int(math.ceil(xs.max())), W - 1)
            y0, y1 = max(int(ys.min()), 0), min(int(math.ceil(ys.max())), H - 1)
            area = (xs[1] - xs[0]) * (ys[2] - ys[0]) - (xs[2] - xs[0]) * (ys[1] - ys[0])
            if x0 > x1 or y0 > y1 or abs(area) < 1e-9:
                continue
            gx, gy = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
            l0 = ((xs[1] - gx) * (ys[2] - gy) - (xs[2] - gx) * (ys[1] - gy)) / area
            l1 = ((xs[2] - gx) * (ys[0] - gy) - (xs[0] - gx) * (ys[2] - gy)) / area
            l2 = 1 - l0 - l1
            inside = (l0 >= -1e-6) & (l1 >= -1e-6) & (l2 >= -1e-6)
            if not inside.any():
                continue
            b = np.stack([l0, l1, l2], -1) / w                 # (perspective: each vertex's share over its depth)
            z = 1 / b.sum(-1)
            near = (b @ D[t:t + 3]) * z
            u, v = (b @ uv[t:t + 3, 0]) * z, (b @ uv[t:t + 3, 1]) * z
            sub = depth[y0:y1 + 1, x0:x1 + 1]
            ok = inside & (near < sub)
            if not ok.any():
                continue
            tx, ty = u[ok] * tw - 0.5, (1 - v[ok]) * th - 0.5   # (its texture smoothed between its points, as the game's)
            ix, iy = np.floor(tx).astype(int), np.floor(ty).astype(int)
            fx, fy = (tx - ix)[:, None].astype(np.float32), (ty - iy)[:, None].astype(np.float32)
            whole = uv[t:t + 3].min() >= -1e-3 and uv[t:t + 3].max() <= 1 + 1e-3          # (not repeated: nothing of its other edge)
            X0, X1, Y0, Y1 = ((np.clip(a, 0, n - 1) if whole else a % n) for a, n in ((ix, tw), (ix + 1, tw), (iy, th), (iy + 1, th)))
            px = (tex[Y0, X0] * (1 - fx) + tex[Y0, X1] * fx) * (1 - fy) + (tex[Y1, X0] * (1 - fx) + tex[Y1, X1] * fx) * fy
            rgba = np.zeros((*ok.shape, 4), np.float32)
            rgba[ok] = px * ((b @ col[t:t + 3]) * z[..., None])[ok]
            ok &= rgba[..., 3] > 0.5
            sub[ok] = near[ok]
            img[y0:y1 + 1, x0:x1 + 1][ok] = rgba[..., :3][ok]
    return depth


def _dq4_near(pos, uv, col, plane, near=0.25):
    """Triangles cut where they pass behind the camera (plane: a point's distance before it), as the graphics card does."""
    import numpy as np
    d = np.c_[pos, np.ones(len(pos))] @ plane - near
    n = len(pos) // 3 * 3
    front = (d[:n] >= 0).reshape(-1, 3)
    keep = np.repeat(front.all(1), 3)
    out = [[a[:n][keep]] for a in (pos, uv, col)]
    for t in np.nonzero(front.any(1) & ~front.all(1))[0]:
        poly = []
        for k in range(3):
            a, b = 3 * t + k, 3 * t + (k + 1) % 3
            if d[a] >= 0:
                poly.append([x[a] for x in (pos, uv, col)])
            if (d[a] >= 0) != (d[b] >= 0):
                f = d[a] / (d[a] - d[b])
                poly.append([x[a] + (x[b] - x[a]) * f for x in (pos, uv, col)])
        for k in range(1, len(poly) - 1):
            for m in range(3):
                out[m].append(np.array([poly[0][m], poly[k][m], poly[k + 1][m]]))
    return [np.concatenate(x) if x else a[:0] for x, a in zip(out, (pos, uv, col))]


def _dq4_scene(c, k=1):
    """A battle scenery drawn (_dq4_raster, at the battle camera; the sky its FETC colour) -> RGB picture of DQ4_SCENE, DQ4_SCENE_K times
    larger (drawn k times larger still)."""
    import numpy as np
    from PIL import Image
    size = [v * DQ4_SCENE_K for v in DQ4_SCENE]
    W, H = size[0] * k, size[1] * k
    _, MS = _dq4_camera(W / H)
    img = np.zeros((H, W, 3), np.float32); img[:] = c.get("background") or (0, 0, 0)

    def project(pos):
        P = np.c_[pos, np.ones(len(pos))] @ MS.T
        w = P[:, 3]
        return (P[:, 0] / w * 0.5 + 0.5) * W, (0.5 - P[:, 1] / w * 0.5) * H, w, w
    groups = {g: _dq4_near(*a, MS[3]) for g, a in c["groups"].items() if a[1] is not None and a[2] is not None}
    _dq4_raster({**c, "groups": {g: a for g, a in groups.items() if len(a[0])}}, W, H, project, img)
    return Image.fromarray((np.clip(img, 0, 1) * 255).astype(np.uint8)).resize(size, Image.BOX)


# the version of what each reading of DQ IV keeps (_dq4_kept): raised when the code that makes it changes (this file, hub/maps4.py,
# hub/sound_contexts.py, the port's core/rush.py), so that an update of the hub does not read DQ IV again, many seconds, when it
# changes something else (Sylfried, 2026-12-09: the game's page long to come after each update)
DQ4_KEPT = {"monsters": 3, "resources": 1, "sold": 1, "found": 1, "anim": 1}


def _dq4_kept(name, files, make):
    """What `make` reads of DQ IV's files (many seconds), kept on the disk until they, or its version (DQ4_KEPT), change; and in
    memory once read (a monster's actions and the gallery's models were read from the disk again each time they were asked).
    Its value is shared: never changed by those who ask for it."""
    import pickle
    f = sources.DATA / "cache" / "gallery" / "mobile-dq4" / f"{name}.pickle"
    stamp = [(str(x), x.stat().st_size, x.stat().st_mtime) for x in files] + [("version", DQ4_KEPT[name.split("-")[0]])]
    with _DQ4_KEPT.setdefault(name, __import__("threading").RLock()):              # (asked twice at once: read once)
        if name in _DQ4_KEPT_MEM and _DQ4_KEPT_MEM[name][0] == stamp:
            return _DQ4_KEPT_MEM[name][1]
        try:
            with f.open("rb") as h:
                was, value = pickle.load(h)
            if was == stamp:
                _DQ4_KEPT_MEM[name] = (stamp, value)
                return value
        except (OSError, EOFError, ValueError, TypeError, pickle.UnpicklingError):
            pass
        value = make()
        _DQ4_KEPT_MEM[name] = (stamp, value)
        try:
            f.parent.mkdir(parents=True, exist_ok=True)
            tmp = f.with_suffix(".tmp")
            tmp.write_bytes(pickle.dumps((stamp, value)))
            tmp.replace(f)
        except OSError:                                      # (the disk's: made again the next time)
            pass
        return value


def _dq4_read(key):
    """(models without their names, {texture: PNG bytes}) of DQ IV, read once (again when its files change)."""
    with _DQ4_LOCK:
        return _dq4_read_now(key)


def _dq4_read_now(key):
    apk, libs = _dq456_files(key)
    stamp = tuple((str(f), f.stat().st_size, f.stat().st_mtime) for f in (apk, libs))
    if _DQ4.get("stamp") == stamp:
        return _DQ4["read"]
    out, pictures, shops = _dq4_kept("monsters", (apk, libs), lambda: _dq4_monsters(key, apk, libs))
    _DQ4.update(stamp=stamp, read=(out, pictures), scenes={}, shops=shops)
    return _DQ4["read"]


def _dq4_monsters(key, apk, libs):
    """DQ IV's monsters: (models without their names, {texture: PNG bytes}, {an item sold: its price})."""
    import io, zipfile
    from . import games as GAMES_, sound_contexts
    GAMES_._sound_stand_in()
    import UnityPy
    with zipfile.ZipFile(libs) as z:
        lib = z.read("lib/arm64-v8a/libdq4core.so")
    at, rows = DQ4_GRAPHICS
    graphics = [struct.unpack_from("<Hh", lib, at + 4 * n) for n in range(rows)]
    english = sound_contexts._apk_texts(key, "en", [DQ4_NAMES])
    pictures, out = {}, []
    with zipfile.ZipFile(apk) as z:
        names = z.namelist()
        places = _dq4_places(lib, z, names, {n: english.get(f"{DQ4_NAMES}#{n}", "") for n, g in enumerate(graphics) if g != (0, 0)})
        params = z.read("assets/param/param_monster_monster.dat")
        env = UnityPy.load(z.read("assets/bin/Data/datapack.unity3d"))
        textures = {o.peek_name(): o for o in env.objects if o.type.name == "Texture2D"}
        fights, parties = dq4_bosses(), _dq4_parties(lib)
        for n, (tex, anim) in enumerate(graphics):
            raw = english.get(f"{DQ4_NAMES}#{n}", "")
            file = f"assets/monster/m{anim:03d}.dssa"
            if (tex, anim) == (0, 0) and n or "@4" not in raw or "DUMMY" in raw or file not in names or f"m{tex:03d}" not in textures or n in DQ4_HIDDEN:
                continue
            data = z.read(file)
            off, size = struct.unpack_from("<II", data, 0x20)
            if not size:
                continue
            cells, frames, _ = _dssa(data, 0x90 + off)
            frames = [_dq4_pieces(cells, f) for f in frames]
            x0, y0, x1, y1 = _dq4_box(cells, frames)
            reach = max(-x0, x1, 1)                             # (its middle in the middle)
            x0, x1, y1 = -reach, reach, max(y1, 1)
            used = sorted({c for f in frames for c, *_ in f})
            index = {c: i for i, c in enumerate(used)}
            if f"m{tex:03d}" not in pictures:
                buf = io.BytesIO()
                textures[f"m{tex:03d}"].read().image.convert("RGBA").save(buf, "PNG", compress_level=1)
                pictures[f"m{tex:03d}"] = buf.getvalue()
            stats = dict(zip(DQ4_STATS, struct.unpack_from("<7H", params, 4 + 60 * n + 2))) if 4 + 60 * (n + 1) <= len(params) else {}
            rate = params[4 + 60 * n + DQ4_DROP_RATE] if stats else len(DQ4_RATES)
            drop = struct.unpack_from("<H", params, 4 + 60 * n + DQ4_DROP)[0] if rate < len(DQ4_RATES) else 0
            where = sorted(places.get(n, {}).items(), key=lambda kv: -sum(kv[1].values())) or [("btl_pl", {"": 1})]      # (the most met first)
            out.append({"id": f"m{n:03d}", "kind": "monsters", "n": n, "key": f"{DQ4_NAMES}#{n}", "boss": "@3" not in raw or n in fights, "stats": stats, "drop": drop or None, "rate": DQ4_RATES[rate] if drop else None,
                        "scenes": [{"id": scene, "at": sorted(at, key=lambda k: -at[k])} for scene, at in where],
                        "at": [DQ4_FEET[0] + x0, DQ4_FEET[1] + y0], "feet": list(DQ4_FEET), "atlas": f"/gallery/{key}/m{tex:03d}.png", "cells": [cells[c] for c in used],
                        "frames": [{"w": x1 - x0, "h": y1 - y0, "parts": _dq4_parts(f, index, x0, y0)} for f in frames],
                        "shape": anim, "width": _dq4_width(data, x1 - x0), "row": _DQ4["rows"].get(n, 0), "orients": ["down"], "front": "down", "poses": {"down": 0}, "idle": "idle",
                        "anims": [{"id": "idle", "steps": [{"orient": "down", "frames": list(range(len(frames))), "times": [1] * len(frames)}]}]})
    by = {m["n"]: m for m in out}
    for m in out:                                               # (a boss: its fight's monsters, as the game's; an ally that is a boss too, on its sheet alone)
        m["party"] = [{"n": n, "count": c} for n, c in parties.get(m["n"], [])] or None
        for n, _ in parties.get(m["n"], []):
            if n != m["n"] and n in by and by[n]["boss"] and n not in fights: by[n]["ally_of"] = m["n"]
    return _dq4_order(out, lib), pictures, _dq4_shops(lib)


def _dq4_order(models, lib):
    """`models` in the order of the game's book (DQ4_BOOK, DQ4_AFTER); the others (later forms, looks) at the end."""
    at, pages = DQ4_BOOK
    after, order = {}, []
    for n, a in sorted(DQ4_AFTER.items()):
        after.setdefault(a, []).append(n)

    def put(n):
        order.append(n)
        for x in after.get(n, ()):
            put(x)
    for p in range(pages):
        put(struct.unpack_from("<H", lib, at + 8 * p)[0])
    rank = {n: i for i, n in enumerate(order)}
    return sorted(models, key=lambda m: rank.get(m["n"], len(rank) + m["n"]))


def _dq4_shops(lib):
    """{item number: price} of what DQ IV's shops sell (param::ShopDataFirst, chapters 1 to 4, and ShopDataSecond: a row a town, 52
    pairs of u16, an item and its price: hub/maps4.py; the casinos' prizes, the pairs 20 to 25 and 46 to 51, left out)."""
    from . import sound_contexts
    out = {}
    for table in ("shop", "shop5"):
        for r in sound_contexts._dq4_table(lib, table):
            pairs = struct.unpack("<104H", r)
            for i in (*range(2, 20), *range(28, 46)):
                if pairs[2 * i] and pairs[2 * i + 1]:
                    out.setdefault(pairs[2 * i], pairs[2 * i + 1])
    return out


def _dq4_scenes(names):
    """{a battle scenery of `names` the port's cache has: its pictures by the time of day ({2: its address}: the same at any time, also when the game has
    a file for each time that holds the same scenery, indoors: no choice of the time shown)}."""
    import os
    have = {f: os.path.join(d, f) for d in _dq4_cache_folders() if os.path.isdir(d) for f in os.listdir(d) if f.startswith("map15_btl")}
    has = lambda n: f"map15_{n}.pkl" in have                  # noqa: E731
    out = {}
    for name in names:
        times = {t: f"{name}_{x}" for t, x in DQ4_TIMES.items() if has(f"{name}_{x}")}
        if len(set(times.values())) > 1 and len({_same_file(have[f"map15_{x}.pkl"]) for x in times.values()}) == 1:
            out[name] = {2: times.get(2) or next(iter(times.values()))}       # (the day's, as the sheets' battles kept by the preparation)
        elif times or has(name):
            out[name] = times if len(set(times.values())) > 1 else {2: name}
    return out


_SAME = {}                                                  # (a file, its size, its date): its digest (read once a run)


def _same_file(path):
    import hashlib, os
    st = os.stat(path)
    key = (path, st.st_size, st.st_mtime_ns)
    if key not in _SAME:
        with open(path, "rb") as f:
            _SAME[key] = hashlib.md5(f.read()).digest()
    return _SAME[key]


def _dq4_picture_scene(name):
    """A battle scenery as JPEG bytes (drawn once, kept in data/cache/gallery), None without the port's map."""
    import io
    if not re.fullmatch(r"btl\w{1,12}", name):
        return None
    folder = sources.DATA / "cache" / "gallery" / "mobile-dq4"
    f = folder / f"scene4-{name}.jpg"                         # (scene4: as large as the game's own, 2026-12-09)
    if f.is_file():
        return f.read_bytes()
    c = _dq4_map_cache(name, day_first=False)
    if c is None:
        return None
    buf = io.BytesIO()
    with _DQ4_DRAWING:                                        # (one at a time: the page asks for many)
        _dq4_scene(c).save(buf, "JPEG", quality=90)
    folder.mkdir(parents=True, exist_ok=True)
    f.write_bytes(buf.getvalue())
    return buf.getvalue()


def dq4_map_names():
    """The names of DQ IV's maps the port's cache has (not its battle sceneries; a map of several times of day once)."""
    import os, re
    out = set()
    for d in _dq4_cache_folders():
        for f in os.listdir(d) if os.path.isdir(d) else ():
            m = re.fullmatch(r"map15_(\w+?)(?:_[den])?\.pkl", f)
            if m and not m.group(1).startswith("btl"):
                out.add(m.group(1))
    return sorted(out)


DQ4_MAP_CODE = re.compile(r"(?P<place>[a-z]{2})(?P<stage>\d)?(?:(?P<out>out)(?P<on>\d*)|(?P<well>ido)(?P<wn>\d*)|(?P<top>top)|"
                          r"(?P<bld>[ac-eg-mo-z](?=\d?[fbn]\d))?(?P<bn>\d)?(?P<lv>[fbn])(?P<ln>\d+)(?P<var>[a-z])?)")
DQ4_BUILDINGS = {"y": "inn", "k": "church", "m": "house", "p": "prison", "g": "theater"}      # (the others: a building)
DQ4_PLACE_KINDS = {"c": "castle", "h": "castle", "m": "town", "d": "cave", "t": "tower", "z": "tower", "s": "place"}


def dq4_map_label(name, names):
    """What a map of DQ IV is, read from its name (gl.map4.* names it: the place, the part of it, its level, its area):
    {place: True (named by the game) or its kind (gl.map4.<kind>) and x (its letter), part, n, level, ln, var}; `names`: all
    the maps' (a number or a level shown only when the place has more than one)."""
    m = re.fullmatch(r"ev(\d+)", name)
    if m:
        return {"kind": "scene", "x": str(int(m.group(1))), "part": None}
    m = DQ4_MAP_CODE.match(name)
    if not m:
        return {"kind": "place", "x": name, "part": None}
    g = m.groupdict()
    out = {"x": g["place"][1].upper(), "kind": None if g["place"] in DQ4_PLACE_OF else DQ4_PLACE_KINDS.get(g["place"][0], "place"),
           "stage": int(g["stage"]) if g["stage"] else None, "part": None, "n": 0, "level": None, "ln": 0, "var": ""}
    same = [x for x in names if x.startswith(g["place"] + (g["stage"] or ""))]
    if g["out"]:
        out["part"], out["n"] = "out", int(g["on"] or 0) if len([x for x in same if "out" in x]) > 1 else 0
    elif g["well"]:
        out["part"], out["n"] = "well", int(g["wn"] or 0) if len([x for x in same if "ido" in x]) > 1 else 0
    elif g["top"]:
        out["level"] = "top"
    else:
        bld, codes = g["bld"], [c for c in map(DQ4_MAP_CODE.match, same) if c]
        if bld:
            out["part"] = DQ4_BUILDINGS.get(bld, "building")
            if out["part"] == "building":                       # (the buildings of no known kind: numbered in the place)
                kin = sorted({(c.group("bld"), c.group("bn") or "") for c in codes if c.group("bld") and c.group("bld") not in DQ4_BUILDINGS})
                out["n"] = kin.index((bld, g["bn"] or "")) + 1 if len(kin) > 1 else 0
            else:
                kin = {c.group("bn") for c in codes if c.group("bld") == bld}
                out["n"] = int(g["bn"] or 0) if len(kin) > 1 else 0
        prefix = name[:m.start("lv")]
        levels = {(c.group("lv"), c.group("ln")) for c in codes if c.string.startswith(prefix) and c.group("lv")}
        if len(levels) > 1 or not bld:
            out["level"], out["ln"] = "basement" if g["lv"] in "bn" else "floor", int(g["ln"])
        out["var"] = (g["var"] or "").upper()
    return out




def _dq4_phases(models):
    """A boss's forms after the first (the same name in the game, numbers that follow: Psaro's, Aamon's...): their phase
    (gl.phase.<n>), as Dragon Warrior's. One card a monster (Sylfried, 2026-12-09): its later forms and the mimic's looks (DQ4_LOOKS)
    in its own, "forms" its numbers (the first its own), they of the kind "forms" ("of": its number)."""
    by = {m["n"]: m for m in models}
    for b in sorted(models, key=lambda m: m["n"]):
        a = by.get(DQ4_PHASE_AFTER.get(b["n"], b["n"] - 1))
        if a and a["name"] and b["name"] == a["name"] and b["boss"]:
            b["phase"], b["of"] = a.get("phase", 1) + 1, a.get("of", a["n"])
        b["of"] = DQ4_LOOKS.get(b["n"], b.get("of"))
        if b["of"] is None or b["of"] not in by:
            b.pop("of")
            continue
        b["kind"] = "forms"
        by[b["of"]].setdefault("forms", [b["of"]]).append(b["n"])
        if b["n"] in DQ4_LOOKS:
            by[b["of"]]["looks"] = True
    for m in models:                                        # (a monster of two stances: one sheet, no phase, the sceneries and the actions of both)
        if m.get("forms") and not m.get("looks") and m["n"] not in DQ4_CHANGES:
            m["battles"], seen = True, {}
            for n in m["forms"][1:]:
                by[n].pop("phase", None)                    # (its name alone: not a phase)
            for n in m["forms"]:
                for x in by[n].get("scenes", []):
                    seen.setdefault(x["id"], x)
            m["scenes"] = list(seen.values())
    return models


def dq4_boss_fights():
    """DQ IV's boss fights, [(row, boss, place)] (the dq456 port's core/rush.py BOSS_FIGHTS: its Boss Rush), [] without it."""
    import importlib.util
    from . import progress
    try:
        spec = importlib.util.spec_from_file_location("dq456_rush", progress.ROOT / "projects" / "dq456-portage" / "dq456_pc" / "core" / "rush.py")
        mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
        return list(mod.BOSS_FIGHTS)
    except (OSError, ImportError, AttributeError):
        return []


def dq4_bosses():
    """The monsters of DQ IV's boss fights (dq4_boss_fights), [] without them; with those whose English name is their own (no indefinite article:
    "@3"), its bosses (Sylfried, 2026-12-07, one rule: their price, a rush's entry, the Boss Rush)."""
    return sorted({boss for _, boss, _ in dq4_boss_fights()})


def _dq4_parties(lib):
    """{boss: [(monster, how many)]} of DQ IV's boss fights: their special party (DQ4_TABLES: the encounters' row + 26, the special party's groups from + 2, 6
    bytes each: the monster, the least and the most of it), its groups in the game's order (their places in the row, left to right); a boss alone: none."""
    rows, special = _dq4_table(lib, "encount"), _dq4_table(lib, "special")
    out = {}
    for row, boss, _ in dq4_boss_fights():
        party = struct.unpack_from("<H", rows[row], 26)[0] if row < len(rows) else 0
        groups = []
        for k in range(4) if 0 < party < len(special) else ():
            n, _least, most = struct.unpack_from("<3H", special[party], 2 + 6 * k)
            if n != 1000 and most: groups.append((n, most))
        if len(groups) > 1 or sum(c for _, c in groups) > 1: out[boss] = groups
    return out


def _dq4_models(key, lang):
    """models() of DQ IV: its monsters, each on its battle's scenery (battle: {scenes: {name: its picture's address}, w, h})."""
    from . import sound_contexts
    items, _ = _dq4_read(key)
    names = sound_contexts.game_names(key, lang, [m["key"] for m in items])
    up = lambda s: s[:1].upper() + s[1:] if s else None      # noqa: E731
    scenes = _dq4_scenes({x["id"] for m in items for x in m["scenes"]})
    shops = _DQ4.get("shops", {})
    things = dq4_items()
    items_ = sound_contexts.game_names(key, lang, [f"b1000000#{n - 1}" for n in set(shops) | {i["n"] for i in things}])
    texts = sound_contexts.game_texts(key, lang, [k for i in things for k in (i["about"], *i["said"])] + [f"b1000000#{i['n'] - 1}" for i in things])
    spells = sound_contexts.game_names(key, lang, [f[1] for i in things for f in i["fx"] if f[0] == "ondeath"])
    worn = sound_contexts.game_names(key, lang, [f"b1001000#{n - 1}" for _, n in DQ4_WEARERS])
    stats = sound_contexts.game_names(key, lang, [f"b1006000#{n}" for n in DQ4_STAT_NAMES.values()])
    from . import maps4
    maps = maps4.listing(lang)
    sold = _dq4_kept("sold", _dq456_files(key), maps4.sold) if maps else {}
    found = _dq4_kept("found", _dq456_files(key), maps4.found) if maps else {}

    def item(i):                                             # (an important item: the hub's words too, by its name's gender)
        name = f"b1000000#{i['n'] - 1}"
        out = {k: v for k, v in i.items() if k not in ("about", "said")}
        out.update(name=up(items_.get(name)), price=[shops[i["n"]]] * 2 if i["n"] in shops else None, desc=_dq4_words(texts.get(i["about"])),
                   said=[w for w in (_dq4_words(texts.get(k)) for k in i["said"]) if w], sold=sold.get(i["n"], []), found=found.get(i["n"], []),
                   fx=[[f[0], spells.get(f[1])] if f[0] == "ondeath" else f for f in i["fx"]])
        if i["kind"] == "key":
            out["use"] = "moment.f" if re.match("@0F", texts.get(name) or "") else "moment"
        return out
    return {"fps": DQ4_FPS, "kinds": ["monsters", "tiles"] + (["maps"] if maps else []), "maps": None, "maps4": maps, "messages4": True,
            "shops": [{"name": up(items_[f"b1000000#{n - 1}"]), "price": v, "sold": sold.get(n, [])} for n, v in shops.items() if items_.get(f"b1000000#{n - 1}")],
            "items": [item(i) for i in things], "icons": f"/gallery/{key}/res.MenuTexture.png",
            "stats": {k: stats[f"b1006000#{n}"] for k, n in DQ4_STAT_NAMES.items() if stats.get(f"b1006000#{n}")},
            "wearers": [{"icon": c, "name": None if n < 3 else worn.get(f"b1001000#{n - 1}")} for c, n in DQ4_WEARERS],
            "battle": {"w": DQ4_SCENE[0], "h": DQ4_SCENE[1], "exact": True, "texts": {}, "bosses": [m["n"] for m in items if m["boss"]],
                       "scenes": {n: {"w": DQ4_SCENE[0], "h": DQ4_SCENE[1], "times": {t: f"/gallery/{key}/scene.{x}.jpg" for t, x in times.items()}} for n, times in scenes.items()}},
            "models": _dq4_phases([{**m, "name": up(names.get(m["key"])), "scenes": [x for x in m["scenes"] if x["id"] in scenes],
                                    "battle": next((x["id"] for x in m["scenes"] if x["id"] in scenes), None)} for m in items])
            + _dq4_kept("resources", (sources.DATA / "games" / key / "base.apk", _dq456_files(key)[0]), lambda: _dq4_resources(key))}


def _dq4_textures(key):
    """{name: Texture2D object} of DQ IV's 2D textures (its two Unity files), read once (again when its files change); read
    under _DQ4_TEXTURES."""
    import re, zipfile
    files = (sources.DATA / "games" / key / "base.apk", _dq456_files(key)[0])
    stamp = tuple((str(f), f.stat().st_size, f.stat().st_mtime) for f in files)
    if _DQ4.get("tex_stamp") != stamp:
        from . import games as GAMES_
        GAMES_._sound_stand_in()
        import UnityPy
        out = {}
        for f, inner in zip(files, ("assets/bin/Data/data.unity3d", "assets/bin/Data/datapack.unity3d")):
            with zipfile.ZipFile(f) as z:
                env = UnityPy.load(z.read(inner))
            for o in env.objects:
                if o.type.name == "Texture2D" and not re.search(r"\.(tim|tm2|\d+)$", o.peek_name()):
                    out.setdefault(o.peek_name(), o)
        _DQ4.update(tex_stamp=stamp, textures=out, res={})
    return _DQ4["textures"]


def _dq4_resources(key):
    """DQ IV's Resources tab: a model per texture of DQ4_RESOURCES (one piece: the whole picture, its address)."""
    import re
    with _DQ4_TEXTURES:
        textures, out = _dq4_textures(key), []
    for group, pattern in DQ4_RESOURCES:
        order = pattern.split("|")
        for name in sorted((n for n in textures if re.fullmatch(pattern, n)), key=lambda n: (next(i for i, p in enumerate(order) if re.fullmatch(p, n)), n)):
            with _DQ4_TEXTURES:
                d = textures[name].read()
            w, h = d.m_Width, d.m_Height
            if not w or not h:
                continue
            ident = "title.title_screen" if name.startswith("retro4_splash") else "res." + name
            out.append({"id": ident, "kind": "resources", "group": group, "name": None if ident == "title.title_screen" else name, "fit": True,
                        "atlas": f"/gallery/{key}/res.{name}.png", "cells": [[0, 0, w, h, 0, 0]],
                        "frames": [{"w": w, "h": h, "parts": [[0, 0, 0, 0, 1, 1, 0, 1]]}],
                        "orients": ["down"], "front": "down", "poses": {"down": 0}, "anims": [], "idle": None})
    return out


def _dq4_picture_res(key, name):
    """A texture of DQ IV as PNG bytes (drawn once, kept in data/cache/gallery), None if the game has none of that name."""
    import io
    file = lambda n: sources.DATA / "cache" / "gallery" / "mobile-dq4" / f"res-{n}.png"        # noqa: E731
    if file(name).is_file():
        return file(name).read_bytes()
    sheet = re.fullmatch(r"h\d+", name)
    with _DQ4_TEXTURES:
        textures = _dq4_textures(key)
        if name not in textures:
            return None
        for n in [n for n in textures if re.fullmatch(r"h\d+", n)] if sheet else [name]:      # (a character's sheet: all of them at once, a map asks for many)
            if not file(n).is_file():
                buf = io.BytesIO(); textures[n].read().image.convert("RGBA").save(buf, "PNG", compress_level=1)
                file(n).parent.mkdir(parents=True, exist_ok=True); file(n).write_bytes(buf.getvalue())
    return file(name).read_bytes()


# the slime of the loading screens (Sylfried, 2026-12-09: the hub's as DQ IV, V and VI's own; that of any of them the player has, its
# slime, she-slime or metal slime): its animation at rest, the first of its file, each game's slime's pieces in the colors of the kind
# drawn, as the port's (dq456_pc/window/loading_screen.py, its numbers: menus/pre_game.py SLIME)
SLIME_FPS = 30


def slime(game, n):
    """A slime of the loading screens at rest (hub/__init__.py SLIMES: monster `n` of `game`, moving as the monster of its animation) as the game
    draws it, an animated PNG's bytes, made once, kept in data/cache/gallery; None without the game."""
    import io, zipfile
    from . import SLIMES, SLIME_SCALE, slime_file
    if n not in SLIMES.get(game, {}) or not ((sources.nes_rom() if game == "nes/dq1" else sources.famicom_rom()) if game in GAMES else _dq456_ready(game)):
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
    with zipfile.ZipFile(_dq456_files(game)[0]) as z:
        data = z.read(f"assets/monster/m{SLIMES[game][n][0]:03d}.dssa")
    sheet = _slime_sheet(game, n).convert("RGBA")
    block = sum(struct.unpack_from("<4xI8xI", data, 0x10))
    cells, frames, _ = _dssa(data, block)
    placed = [[(int(x - cells[c][4]), int(y - cells[c][5]), [int(v) for v in cells[c]]) for c, _fl, x, y, *_ in fr if c in cells] for fr in frames]      # (its pieces, only placed: a slime's)
    every = [p for fr in placed for p in fr]
    left, top = min(x for x, _y, _c in every), min(y for _x, y, _c in every)
    w, h = max(x + c[2] for x, _y, c in every) - left, max(y + c[3] for _x, y, c in every) - top
    pictures = []
    for fr in placed:
        im = Image.new("RGBA", (w, h))
        for x, y, (u, v, cw, ch, *_) in fr:
            piece = sheet.crop((u, v, u + cw, v + ch)); im.alpha_composite(piece, (x - left, y - top))
        pictures.append(big(im))
    buf = io.BytesIO()                                         # (each picture whole: no part of the one before kept, none left out)
    pictures[0].save(buf, "PNG", save_all=True, append_images=pictures[1:], duration=1000 / SLIME_FPS, loop=0, disposal=1, blend=0)
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_bytes(buf.getvalue())
    return buf.getvalue()


def _slime_sheet(game, n):
    """The texture m<n> of `game` (its Unity data pack), a PIL image; DQ IV's read with its others."""
    import zipfile, UnityPy
    if game == "mobile/dq4":
        with _DQ4_TEXTURES:
            return _dq4_textures(game)[f"m{n:03d}"].read().image
    from . import games as GAMES_
    GAMES_._sound_stand_in()
    with zipfile.ZipFile(_dq456_files(game)[0]) as z:
        env = UnityPy.load(z.read("assets/bin/Data/datapack.unity3d"))
    return next(o for o in env.objects if o.type.name == "Texture2D" and o.peek_name() == f"m{n:03d}").read().image


def picture(platform, game, name):
    """(PNG bytes, type) of a picture of a game the gallery draws from (DQ IV: a monster's texture m<n>, a battle scenery
    scene.<name>, a texture of its Resources res.<name>)."""
    key = f"{platform}/{game}"
    if key not in DQ456_GALLERY:
        raise LookupError(key)
    if name.startswith("m4."):                                # (its Maps tab's: hub/maps4.py)
        from . import maps4
        return maps4.file(name[3:])
    if name.startswith("anim."):                              # (a monster's actions, its book's)
        n = int(name[5:].removesuffix(".json"))
        if n not in {m["n"] for m in _dq4_read(key)[0]}:
            raise LookupError(name)
        return json.dumps(_dq4_kept(f"anim-{n}", _dq456_files(key), lambda: _dq4_actions(n)), separators=(",", ":")).encode(), "application/json"
    scene = name.startswith("scene.")
    name = name.removesuffix(".jpg" if scene else ".png")
    data = _dq4_picture_scene(name[6:]) if scene else _dq4_picture_res(key, name[4:]) if name.startswith("res.") else _dq4_read(key)[1][name]
    if data is None:
        raise LookupError(name)
    return data, "image/jpeg" if scene else "image/png"


# DQ IV's items: its item table (libdq4core.so, sound_contexts.DQ4_TABLES "item", 32 bytes a row: + 0 what a casino asks for it, + 4 its
# description's message (831002 the first one's, b0831000#0), + 0xa what a shop gives for it, + 0xc the mini medals it costs, + 0xe by
# how much it raises what + 0x1a says when worn, + 0x12 what it does used in battle (a row of the actions, below), + 0x18 its icon
# (MenuTexture, cells of 32 x 32, 32 a row), + 0x19 its kind, + 0x1c who may wear it, a bit each, + 0x1d its bit 3: cursed, 5: used out of battle): kinds 0
# weapons, 1 armour, 2 shields, 3 helmets, 4 accessories, 5, 6, 8 and 9 tools (Ra's mirror, the packed lunch and the mini medal apart:
# important), 7 and 10 important items, 11 unused (left out); the second steel strongbox (158: a copy of 137 for a step of the story)
# left out too. What Torneko says of it (param::AppriseItem, "opinion": messages from 806002, b0806000#0), but what he says of others too.
DQ4_ITEM_KINDS = {0: "weapon", 1: "armor", 2: "shield", 3: "helmet", 4: "accessory", 5: "tool", 6: "tool", 7: "key", 8: "tool", 9: "tool", 10: "key"}
DQ4_KEY_ITEMS, DQ4_NOT_ITEMS = (127, 128, 132), (0, 158)
DQ4_RAISES = {1: "atk", 2: "def", 3: "str", 4: "agi", 5: "wis", 6: "luck"}     # (status::HaveEquipment::calcEffect)
DQ4_STAT_NAMES = {"str": 6, "agi": 7, "res": 8, "wis": 9, "luck": 10, "atk": 11, "def": 12, "hp": 13, "mp": 14}      # (b1006000#<n>)
DQ4_WEARERS = ((192, 1), (193, 2), (194, 3), (195, 4), (196, 5), (197, 6), (198, 7), (199, 8), (200, 9), (209, 25))      # (their icons, their numbers: maps4.MEMBERS)
# what they do (the hub's texts gl.ifx.<effect>, its numbers after it), as the game's code does it: status::BaseAction (checkActorDouble,
# checkActorKaishin, checkItem*, checkTarget*, execAddDamageItemForceE, execActionDefenceException), HaveStatusInfo (getBaseAgility,
# getBaseDefence, addHp), PlayerStatus::setWalkEffect*, Encount::exec; a battle's use. in its actions: the damage, the HP and the MP
# read from the actions' table (dq4_items)
DQ4_FX = {9: [["use.cards"]], 13: [["use.banish"]], 15: [["metal"]], 16: [["one"], ["kill", 8]], 17: [["cost", 3]], 19: [["wild"]], 20: [["recoil"]],
          21: [["dragons"]], 22: [["twice"]], 24: [["sleep", 3], ["use.sleep"]], 25: [["numb", 8]], 28: [["leech"]], 29: [["drain", 8], ["use.fizzle"]],
          31: [["bare"], ["use.sap"]], 34: [["use.dispel"]], 35: [["use.laugh", 8]], 37: [["twice"], ["part", 75]], 38: [["kill", 8]], 39: [["group"]],
          40: [["all"]], 41: [["poison", 6]], 42: [["leech"]], 53: [["magic"]], 57: [["breath", 20]], 58: [["dodge", 8]], 59: [["magic"]], 60: [["fires"]],
          61: [["absorb", 8]], 62: [["magic"], ["ward.dc", 2]], 63: [["spikes"]], 65: [["fires"]], 66: [["magic"]], 67: [["calm"]], 68: [["walkhurt", 4]],
          69: [["reflect", 3]], 70: [["fire"], ["slow"]], 72: [["magic"]], 75: [["breath", 5]], 76: [["breath", 15]], 77: [["magic"], ["mirror"]],
          78: [["use.banish"]], 79: [["breath", 25]], 80: [["breath", 30], ["use.bounce"]], 81: [["breath", 40], ["use.nospell"]], 82: [["breath", 30]],
          89: [["ward.scp", 3]], 90: [["mad"]], 91: [["ward.c", 3]], 92: [["walkmp", 2]], 93: [["ward.scp", 3]], 94: [["ward.sdp", 3]], 95: [["agi2"]],
          96: [["use.clear"]], 97: [["ondeath", "b1003000#26"]], 98: [["ondeath", "b1003000#62"]], 102: [["breaks"]], 103: [["walkmp", 4], ["ward.scp", 3]],
          104: [["alone"]], 105: [["walkexp"]], 106: [["walkhp", 2]], 142: [["use.fizzle"]], 163: [["breath", 40]], 164: [["fires"]], 165: [["fire"]],
          166: [["fire"]], 168: [["breath", 15]], 171: [["ward.scp", 3]]}
DQ4_SEEDS = {117: "str", 118: "agi", 119: "wis", 120: "res", 121: "hp", 122: "mp"}


def _dq4_words(text):
    """A message of the game in one line, without its codes and who says it (none: one whose words the game fills in)."""
    from translation.analysis import DS_GLYPHS
    text = re.sub(r"@a.*?@b|@c.*|@[a-z0-9]?", "", text or "", flags=re.S)
    for glyph, char in DS_GLYPHS.items():                    # (the European DS games' marks: the French one's after a space)
        text = text.replace(glyph, "\xa0" + char if glyph in "ⓠⓡⓢⓣ" else char)
    return "" if "%" in text else re.sub(r"^[^\s「：]{1,9}[「：]", "", re.sub(r"[^\S\xa0]+", " ", text).strip())


def _dq4_used(row, anywhere):
    """What an action of DQ IV's does that is told in numbers: [an effect of gl.ifx, its least, its most] (`anywhere`: not in battle only; param::ActionParam: + 0x2c to
    the monsters, + 0x30 to the party, the least and the most, + 0x38 what it does, + 0x43's bits 5-7 for whom, + 0x44's 0-2 for how many)."""
    least, most, mine, ours = struct.unpack_from("<4H", row, 0x2C)
    what, alone, many = row[0x38], row[0x43] >> 5 == 1, row[0x44] & 7
    if what == 1 and most:
        return [f"use.hit{many}", least, most]
    if what == 2 and ours < 1000:
        return [f"heal{many}" if anywhere else f"use.heal{0 if alone else many}", mine, ours]
    return ["mp0" if alone else "mp1", mine, ours] if what == 5 else None


def dq4_items():
    """DQ IV's items the glossary lists: [{n, kind, icon, wear: who may (DQ4_WEARERS), atk, def...: its bonus, sell, tokens, medals, fx: [[an
    effect, its numbers]], about: its description's key, said: the keys of what Torneko says of it}] ([] without the game's files), read once."""
    import zipfile
    from . import sound_contexts
    key = "mobile/dq4"
    try:
        if not _dq456_ready(key):
            return []
        libs = _dq456_files(key)[1]
        stamp = (str(libs), libs.stat().st_size, libs.stat().st_mtime)
        if _DQ4.get("items", (None,))[0] != stamp:
            with zipfile.ZipFile(libs) as z:
                lib = z.read("lib/arm64-v8a/libdq4core.so")
            rows, actions, opinions = (sound_contexts._dq4_table(lib, x) for x in ("item", "action", "opinion"))
            opinions = [struct.unpack("<7I", r) for r in opinions]
            often = [m for r in opinions for m in r]
            out = []
            for n, r in enumerate(rows):
                kind = "key" if n in DQ4_KEY_ITEMS else DQ4_ITEM_KINDS.get(r[0x19])
                if kind and n not in DQ4_NOT_ITEMS:
                    tokens, about, sell, medals, value, battle, who = struct.unpack_from("<IIxxHHHxxHxxxxxxxxH", r)
                    raises = DQ4_RAISES.get(r[0x1A])
                    use = ["raise", DQ4_SEEDS[n], *struct.unpack_from("<2H", actions[battle], 0x30)] if n in DQ4_SEEDS else _dq4_used(actions[battle], r[0x1D] & 0x20)
                    out.append({"n": n, "kind": kind, "icon": r[0x18], "wear": [k for k in range(len(DQ4_WEARERS)) if who >> k & 1], "sell": sell or None,
                                "tokens": tokens or None, "medals": medals or None, "about": f"b0831000#{about - 831002}",
                                "said": [f"b0806000#{m - 806002}" for m in opinions[n] if m and often.count(m) == 1],
                                "fx": DQ4_FX.get(n, []) + ([use] if use else []) + ([["cursed"]] if r[0x1D] & 8 else []),
                                **({raises: value} if raises and value else {})})
            _DQ4["items"] = (stamp, out)
        return _DQ4["items"][1]
    except Exception:
        return []


def dq4_monsters():
    """DQ IV's monsters the gallery shows: [(number, boss)] ([] without the game's files); read from its tables and names
    alone (its pictures not drawn: the prices at once, Sylfried, 2026-12-02)."""
    import zipfile
    from . import sound_contexts
    key = "mobile/dq4"
    try:
        if not _dq456_ready(key):
            return []
        if _DQ4.get("read"):
            return [(m["n"], m["boss"]) for m in _DQ4["read"][0]]
        apk, libs = _dq456_files(key)
        with zipfile.ZipFile(libs) as z:
            lib = z.read("lib/arm64-v8a/libdq4core.so")
        english = sound_contexts._apk_texts(key, "en", [DQ4_NAMES])
        with zipfile.ZipFile(apk) as z:
            names = set(z.namelist())
        at, rows = DQ4_GRAPHICS
        out, fights = [], dq4_bosses()
        for n in range(rows):
            tex, anim = struct.unpack_from("<Hh", lib, at + 4 * n)
            raw = english.get(f"{DQ4_NAMES}#{n}", "")
            if not ((tex, anim) == (0, 0) and n or "@4" not in raw or "DUMMY" in raw or f"assets/monster/m{anim:03d}.dssa" not in names or n in DQ4_HIDDEN):
                out.append((n, "@3" not in raw or n in fights))
        return out
    except Exception:
        return []
