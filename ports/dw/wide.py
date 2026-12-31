"""The extended picture: the map and its people drawn all around the NES picture, so that the whole window shows the game.

The game only keeps up to date the part of its name tables that the NES shows, and redraws the map's rows in the top and bottom
8 lines (hidden by a television). So the port keeps of the NES picture its clean part (256 x 224, lines 8 to 231) and draws
everything else itself, block by block, with the game's own answer for each block: its routines GetBlockID (the map's block at a
position: towns, dungeons, the overworld's compressed rows and shores, opened doors, taken chests, the rainbow bridge...) and
HasCoverData (roofs: under a roof, what is outside is black; outside, the roofs hide what is under them) run in a sandbox
(`NES.call`), the console left as it was. A block's four tiles and its palette come from the game's block table; the tiles, the
palette and the scroll are the PPU's of the frame, so fades and scrolling apply to the whole picture.

The people (NPCs) around are the game's own sprites: its routine that places the NPC sprites (the second half of DoSprites) runs in
the sandbox with the player's position moved by one screen (left, right, up, down and the corners), so that it draws the NPCs of
that area as if they were on the screen; their sprites are then put back where they are. It runs on the console's memory of the
moment the game made the sprites the NES shows (kept when the game runs that routine, chosen when the sprites go to the PPU), so
that the NPCs around move with those of the NES picture.

The picture around is drawn from the game's memory only when the blocks computed match the name tables at the edges of the NES
picture. Otherwise (a window over an edge) the last map drawn stays, moved with the scroll; after a second of mismatch (title,
intro...) around turns black. When the map in memory changes, the game shows it only some 40 frames later (the player still walks
out of the town on the screen): the last map drawn stays, moved with the scroll, until the new map matches the NES picture better than
it (a town's edge of grass also matches the grass of the overworld: the new map's grass replaced the town around it).

At another zoom than the NES's ("Zoom level"), the map is drawn nearer or farther, the whole window filled with it, and the game's
windows and battles are drawn apart, over it, at their own size: the game notes in its window buffer (WinBufRAM) the tiles of the
screen they cover. It notes them before it draws them, and clears them before the map is drawn again: a tile is theirs as long as
the screen shows it (`_covered`).

When no map is loaded (the title, the adventure logs...), each row of the NES picture goes on to the window's edges with its 16
edge pixels (the title's banner, made of a 2-tile pattern, then spans the whole width; black rows stay black).

The original (4:3) picture is drawn the same way: the part a television showed, 256 x 224 (lines 8 to 231; the game redraws its map
rows in the 8 lines above and below while scrolling); the game's choice of hiding the leftmost 8 columns stays. In the extended
picture, those lines are the map's, drawn by the port.
It is black in dungeons too (only the torch's light is seen there).
"""

import math

import numpy as np

from . import script, versions

# Game code and data (Dragon Warrior (USA), PRG0; names of the community disassembly).
GET_BLOCK_ID, HAS_COVER_DATA, NPC_SPRITES, CODE_BANK = 0xAC17, 0xAAE1, 0xB8F4, 0
GFX_TILES = (3, 0x35B5)                # GFXTilesTbl ($F5B5, fixed bank): per block, 4 tiles (top left, top right, bottom left, bottom right) and a palette
BLOCKS = 0x40
X_TARGET, TARGET_RESULT, COVERED_NEXT, Y_TARGET = 0x3C, 0x3C, 0x3D, 0x3E
CHAR_X, CHAR_Y, NT_BLOCK_X, NT_BLOCK_Y = 0x3A, 0x3B, 0x4A, 0x4B
MAP_WIDTH, MAP_HEIGHT, MAP_TYPE, COVER_DATA, COVER_STATUS = 0x13, 0x14, 0x16, 0x17, 0x19
MAP_NUMBER, MOD_SPELLS, PLAYER_FLAGS, ENEMY = 0x45, 0xCF, 0xDF, 0xE0
CHAR_X_PIXELS, CHAR_Y_PIXELS, NPC_COUNTER, SPRITE_RAM, PLAYER_SPRITES = 0x90, 0x92, 0x8D, 0x200, 4
WINDOWS, NO_WINDOW = slice(0x400, 0x7C0), 0xFF      # WinBufRAM: the tiles of the game's windows and battles, 30 rows of 32 tiles of the screen
PLAYER_BLOCK = (128, 112)             # where the screen shows the player's block when it does not move
LATE = 12                             # frames the game takes at most to draw a window it has noted, or the map again after one
MAP_BANK, MAP_BANK_JP = 1, 0          # the CHR bank of the map's tiles (the title, the last battle: others)
NPC_DATA, NPCS = 0x51, 20              # per NPC: X block (and type), Y block (and facing), offset while moving (X, Y nibbles)
NPC_SCREEN = (128, 0x6F)              # the game's screen position of a map pixel: its offset from the player's, plus these
DOORS_AND_CHESTS = (0x0C, 0x2C)       # in the cartridge RAM ($600C-$602B): opened doors, taken chests (the Japanese: in the zero page)
BLK_SMALL_TILES, BLK_BLANK = 0x15, 0x16
MAP_DUNGEON = 0x20
MATCH = 0.6                           # share of the edge blocks that must agree with the name tables
PATIENCE = 60                         # frames of mismatch before the picture around turns black
SIGNATURES = 8                        # the blocks of this many signatures of the memory are kept
TOP, BOTTOM = 8, 232                  # the clean lines of the NES picture
EDGE = 16                             # the NES picture's top edge is also seen this many lines higher (NPCs cut at the top)
JUMP = 32                             # a scroll change larger than this since the last map drawn: the screen was redrawn elsewhere
HEIGHT = BOTTOM - TOP


WIDTH = 256
TV_ASPECT = 8 / 7                     # shape of a NES pixel on a television
WHOLE = 0.06                          # how far from it a pixel of 6 by 5, 7 by 6... may be
MAX_COLUMNS, MAX_ROWS = 1792, 1680    # extended picture: at most three NES screens on each side


def layout(width, height, display, zoom=1.0):
    """(pixel size, pixel shape, columns, rows) of the picture in a window of `width` x `height`, for the display settings, at a
    `zoom` of the map (its pixels then always whole, of the shape nearest to the one chosen).

    The base of both pictures is the NES picture as a television showed it: 256 x 224 NES pixels (the top and bottom 8 lines were
    hidden), at the largest pixel size at which it fits, a whole number of the window's pixels each way (a television's shape: the
    nearest one, WHOLE at most from it, else as large as the window allows). The extended picture keeps it where the 4:3 mode has it
    (in the middle) and fills the rest of the window with the map."""
    aspect = TV_ASPECT if display["aspect"] == "tv" else 1.0
    lines = HEIGHT
    pixel = min(width / (WIDTH * aspect), height / lines)
    tall = math.floor(pixel + 1e-6)
    across = round(tall * aspect)
    if tall and abs(across / tall / aspect - 1) < WHOLE and across * WIDTH <= width:
        pixel, aspect = tall, across / tall
    if zoom != 1.0:
        tall = max(1, round(pixel * zoom))
        pixel, aspect = tall, max(1, round(tall * aspect)) / tall
    columns, rows = WIDTH, lines
    if display["picture"] == "extended":            # (even margins: the NES picture in the middle)
        columns = max(WIDTH if zoom <= 1.0 else 2, min(MAX_COLUMNS, math.ceil(width / (pixel * aspect) - 1e-6)))
        rows = max(lines if zoom <= 1.0 else 2, min(MAX_ROWS, math.ceil(height / pixel - 1e-6)))
        columns, rows = columns + columns % 2, rows + rows % 2
    return pixel, aspect, columns, rows


def origin(columns, rows):
    """Where the NES's (0, 0) is in a picture of `columns` x `rows`: its clean part in the middle."""
    return (columns - 256) // 2, (rows - HEIGHT) // 2 - TOP


class WideView:
    def __init__(self, machine):
        self.machine = machine
        self.gfx = np.frombuffer(versions.read(machine, GFX_TILES, 5 * BLOCKS), dtype=np.uint8).reshape(BLOCKS, 5).astype(np.int64)
        self.get_block_id = versions.code(machine, GET_BLOCK_ID, CODE_BANK)
        self.has_cover_data = versions.code(machine, HAS_COVER_DATA, CODE_BANK)
        self.npc_sprites = versions.code(machine, NPC_SPRITES, CODE_BANK)
        if versions.japanese(machine):
            self.doors_and_chests = (machine.ram, versions.DOORS_AND_CHESTS_JP, versions.DOORS_AND_CHESTS_JP + 0x20)
        else:
            self.doors_and_chests = (machine.prg_ram, *DOORS_AND_CHESTS)
        self.cache = {}                  # (x, y, cover status) -> block, for the memory's signature (see _signature)
        self.caches = {}                 # signature -> its cache: a value of the signature seen again finds its blocks (in towns the game
                                         # uses some of those bytes for other things too: they come and go)
        self.grid = None                 # blocks of a rectangle of the map: (cover status, left, top, array)
        self.sheet = None                # such a rectangle drawn: (its blocks, the CHR bank, its colour indices)
        self.signature = None
        self.active = False
        self.matching = False            # this frame's blocks match the NES picture
        self.misses = 0
        self.last = None                 # the last map drawn from memory: (columns, rows, place, blocks, NPC sprites, scroll, map)
        self.pending = self.shown = None # console memory when the game made its NPC sprites; that of the sprites shown
        self.windows = None              # the game's windows and battle, when the picture leaves them out: RGBA (HEIGHT, WIDTH, 4)
        self.tiles_covered = None        # the tiles of the screen they cover: (noted, since that frame, shown, the tile last shown)
        self.clear = None                # the last NES picture without a window: (scroll, map, colour indices)
        self.map_bank = MAP_BANK_JP if versions.japanese(machine) else MAP_BANK
        script.chain(machine, NPC_SPRITES, self._game_makes_npc_sprites, bank=CODE_BANK)
        machine.on_oam_dma = self._sprites_shown

    def reset(self):
        """Forget the console's past (a savestate was loaded)."""
        self.pending = self.shown = self.last = self.windows = self.tiles_covered = self.clear = None
        self.active, self.misses = False, 0

    def _game_makes_npc_sprites(self, cpu):
        self.pending = bytes(self.machine.ram)
        return False                                    # (the game goes on)

    def _sprites_shown(self):
        self.shown = self.pending

    # --- the game's blocks ---

    def _signature(self):
        ram = self.machine.ram
        memory, lo, hi = self.doors_and_chests
        return (ram[MAP_NUMBER], ram[MAP_TYPE], ram[MAP_WIDTH], ram[MAP_HEIGHT], ram[COVER_DATA],
                ram[COVER_DATA + 1], ram[MOD_SPELLS], ram[PLAYER_FLAGS], ram[ENEMY], bytes(memory[lo:hi]))

    def block(self, x, y):
        """The block the game shows at map position (x, y) (any integers: outside the map, the map's border block)."""
        key = (x & 0xFF, y & 0xFF, self.machine.ram[COVER_STATUS])     # (under a roof or not: both kept, the player goes in and out)
        if key not in self.cache:
            def setup(ram):
                ram[X_TARGET], ram[Y_TARGET] = key[:2]
            ram = self.machine.call([(self.get_block_id, setup), (self.has_cover_data, None)], CODE_BANK)
            block = ram[TARGET_RESULT]
            if (ram[COVER_STATUS] ^ ram[COVERED_NEXT]) & 0x08:
                block = BLK_BLANK if ram[COVER_STATUS] else BLK_SMALL_TILES
            self.cache[key] = block if block < BLOCKS else BLK_BLANK
        return self.cache[key]

    # --- where the blocks are ---

    def _player_on_screen(self):
        """Screen position (NES pixels) of the top left corner of the player's block: the game keeps it at NTBlockX / NTBlockY in its
        64 x 30 tile plane, and the scroll moves the screen over that plane."""
        ram, (sx, sy) = self.machine.ram, self.machine.ppu.scroll()
        x = (ram[NT_BLOCK_X] * 16 - sx) % 512
        y = (ram[NT_BLOCK_Y] * 16 - sy % 240) % 240
        return (x - 512 if x >= 384 else x), y

    def _place(self):
        """Where the map is on the screen: (screen position of the player's block, that block on the map)."""
        x0, y0 = self._player_on_screen()
        return x0, y0, self.machine.ram[CHAR_X], self.machine.ram[CHAR_Y]

    def _blocks(self, bx, by, grid=None):
        """Blocks at the map positions `bx` (columns) x `by` (rows), from a rectangle of blocks kept while it covers them. `grid`:
        such a rectangle of a map no longer in memory (beyond it, its edge blocks)."""
        if grid is not None:
            rows, columns = np.clip(by - grid[2], 0, grid[3].shape[0] - 1), np.clip(bx - grid[1], 0, grid[3].shape[1] - 1)
            return grid[3][rows[:, None], columns[None, :]]
        cover = self.machine.ram[COVER_STATUS]
        left, right, top, bottom = int(bx.min()), int(bx.max()), int(by.min()), int(by.max())
        grid = self.grid
        if not (grid and grid[0] == cover and grid[1] <= left and grid[2] <= top
                and right < grid[1] + grid[3].shape[1] and bottom < grid[2] + grid[3].shape[0]):
            left, top = left - 4, top - 4
            array = np.array([[self.block(x, y) for x in range(left, right + 5)] for y in range(top, bottom + 5)], dtype=np.int64)
            grid = self.grid = (cover, left, top, array)
        return grid[3][(by - grid[2])[:, None], (bx - grid[1])[None, :]]

    def _tiles(self, xs, ys, place=None, grid=None):
        """Tiles, palettes and pixel positions inside the tiles of the screen columns `xs` and rows `ys` (NES pixels, any values), for
        the map in memory where it is now, or that of `place` and `grid` (a map no longer in memory)."""
        x0, y0, cx, cy = place or self._place()
        dx, dy = xs - x0, ys - y0
        blocks = self._blocks(cx + (dx >> 4), cy + (dy >> 4), grid)
        quarter = ((dy >> 3) & 1)[:, None] * 2 + ((dx >> 3) & 1)[None, :]
        return self.gfx[blocks, quarter], self.gfx[blocks, 4] & 3, dx & 7, dy & 7

    def _drawn(self, grid):
        """A rectangle of blocks drawn, in colour indices: kept until the blocks or the CHR bank change."""
        ppu = self.machine.ppu
        bank = self.machine.mapper.chr_slots[(ppu.ctrl >> 4) & 1] * 256
        if self.sheet is None or self.sheet[0] is not grid[3] or self.sheet[1] != bank:
            blocks = grid[3]
            rows, columns = blocks.shape
            pixels = ppu.tiles[bank + self.gfx[blocks][..., :4]].reshape(rows, columns, 2, 2, 8, 8).transpose(0, 2, 4, 1, 3, 5)
            palettes = (self.gfx[blocks][..., 4] & 3)[:, None, None, :, None, None] * 4
            drawn = np.where(pixels == 0, 0, palettes + pixels).astype(np.uint8).reshape(rows * 16, columns * 16)
            self.sheet = blocks, bank, drawn
        return self.sheet[2]

    def _map_indices(self, xs, ys, place=None, grid=None):
        """Colour indices of the map at the screen columns `xs` and rows `ys` (NES pixels, one after another)."""
        x0, y0, cx, cy = place or self._place()
        if grid is None:
            self._blocks(cx + ((xs[[0, -1]] - x0) >> 4), cy + ((ys[[0, -1]] - y0) >> 4))
            grid = self.grid
        drawn = self._drawn(grid)
        left, top = (cx - grid[1]) * 16 + int(xs[0]) - x0, (cy - grid[2]) * 16 + int(ys[0]) - y0
        if left >= 0 and top >= 0 and top + len(ys) <= drawn.shape[0] and left + len(xs) <= drawn.shape[1]:
            return drawn[top:top + len(ys), left:left + len(xs)]

        def inside(at, size):                           # (beyond a map no longer in memory: its edge blocks)
            return np.where(at < 0, at % 16, np.where(at >= size, size - 16 + at % 16, at))
        return drawn[inside(np.arange(top, top + len(ys)), drawn.shape[0])[:, None], inside(np.arange(left, left + len(xs)), drawn.shape[1])[None, :]]

    def _screen_tiles(self, xs, ys):
        """The name table tiles the NES shows at the screen columns `xs` and rows `ys` (NES pixels)."""
        ppu = self.machine.ppu
        sx, sy = ppu.scroll()
        actual = np.empty((len(ys), len(xs)), dtype=np.int64)
        for j, x in enumerate(xs):
            for i, y in enumerate(ys):
                plane_x, plane_y = (sx + x) % 512, (sy + y) % 480
                address = 0x2000 + (plane_y // 240) * 0x800 + (plane_x // 256) * 0x400 + ((plane_y % 240) // 8) * 32 + (plane_x % 256) // 8
                actual[i, j] = ppu.vram_read(address)
        return actual

    def _is_map(self):
        """The NES picture is the map: the blocks computed for the edge columns of the NES picture are those of the name tables."""
        xs, ys = np.array([12, 244]), np.arange(12, 228, 8)
        expected, _, _, _ = self._tiles(xs, ys)
        return np.mean(expected == self._screen_tiles(xs, ys)) >= MATCH

    def _shows_new_map(self, kept, grid):
        """The map in memory changed: does the NES picture show it, better than the last map drawn (where `kept` puts it now; None:
        out of place)? Compared over the whole picture."""
        xs, ys = np.arange(4, 252, 8), np.arange(12, 228, 8)
        actual = self._screen_tiles(xs, ys)
        new = np.mean(self._tiles(xs, ys)[0] == actual)
        old = np.mean(self._tiles(xs, ys, kept, grid)[0] == actual) if kept else 0.0
        return new >= MATCH and new > old

    def _identity(self):
        ram = self.machine.ram
        return ram[MAP_NUMBER], ram[MAP_TYPE], ram[MAP_WIDTH], ram[MAP_HEIGHT]

    def _update_active(self):
        ram, ppu = self.machine.ram, self.machine.ppu
        self.matching = False
        if not ram[MAP_NUMBER]:
            self.active, self.misses = False, 0
            return
        signature = self._signature()
        if signature != self.signature:
            self.cache = self.caches.pop(signature, None) or {}
            self.caches[signature] = self.cache          # (the most recent last)
            while len(self.caches) > SIGNATURES:
                del self.caches[next(iter(self.caches))]
            self.grid, self.signature = None, signature
        if not ppu.mask & 0x08:
            return                                      # no background (a transition): nothing to compare, the state stays
        if self._is_map():
            self.active, self.matching, self.misses = True, True, 0
        else:
            self.misses += 1
            if self.misses > PATIENCE:
                self.active = False

    def shows_map(self):
        """The screen is the map's, with the game's windows and battles on it (else a picture of its own: the title, the last battle)."""
        return bool(self.machine.ram[MAP_NUMBER]) and self.machine.mapper.chr_slots[(self.machine.ppu.ctrl >> 4) & 1] == self.map_bank

    def _covered(self):
        """The tiles of the screen the game's windows and battle cover, as the screen shows them now (30 rows of 32)."""
        ram, ppu = self.machine.ram, self.machine.ppu
        rows, columns = (ram[NT_BLOCK_Y] * 2 - 14 + np.arange(30)) % 30, (ram[NT_BLOCK_X] * 2 - 16 + np.arange(32)) % 64
        tables = np.asarray(self.machine.mapper.mirroring, dtype=np.int32)[columns >> 5] * 0x400
        table = np.frombuffer(ppu.ciram, dtype=np.uint8)[tables[None, :] + rows[:, None] * 32 + (columns & 31)[None, :]]
        buffer = np.frombuffer(bytes(ram[WINDOWS]), dtype=np.uint8).reshape(30, 32)
        noted, frame = buffer != NO_WINDOW, self.machine.frame
        was, since, shown, tile = self.tiles_covered or (noted, np.full((30, 32), frame - LATE), noted, table)
        since = np.where(noted != was, frame, since)
        late = frame - since >= LATE
        shown = np.where(noted, shown | (table == buffer) | late, shown & (table == tile) & ~late)
        self.tiles_covered = noted, since, shown, np.where(shown & noted, table, tile)
        return shown

    # --- the people ---

    def _npc_views(self, area, ram, middle=False):
        """The views the NPC sprites around are made from, with NPCs inside `area` (NES pixels: left, top, right, bottom), found
        from the NPCs' positions in `ram` with a margin (the game's routine then decides exactly): (camera shift x, shift y, the
        sprites kept above this y). The screens around the NES picture (`middle`: its own too); and the NES picture's top edge seen 16 lines higher: no NES
        sprite starts above its line 1, so the top row of an NPC at the edge is drawn from there."""
        char_x, char_y = ram[CHAR_X_PIXELS] | (ram[CHAR_X_PIXELS + 1] << 8), ram[CHAR_Y_PIXELS] | (ram[CHAR_Y_PIXELS + 1] << 8)
        views = {}
        across, down = max(1, math.ceil(-area[0] / 256)), max(1, math.ceil(-area[1] / 240))
        for sx in range(-across, across + 1):
            for sy in range(-down, down + 1):
                if sx or sy or middle:
                    views[(256 * sx, 240 * sy, 239)] = (256 * sx, 240 * sy, 256 * sx + 256, 240 * sy + 240)
            views[(256 * sx, -EDGE, EDGE)] = (256 * sx, -EDGE, 256 * sx + 256, TOP)
        regions = {}
        for view, (left, top, right, bottom) in views.items():
            left, top, right, bottom = max(area[0], left), max(area[1], top), min(area[2], right), min(area[3], bottom)
            if left < right and top < bottom:
                regions[view] = (left - 16, top - 16, right + 16, bottom + 16)
        found = set()
        for i in range(NPCS):
            x, y, offset = ram[NPC_DATA + 3 * i:NPC_DATA + 3 * i + 3]
            if not (x & 0x1F or y & 0x1F):
                continue                                # no NPC in this entry
            nx = (x & 0x1F) * 16 + (offset >> 4) - char_x + NPC_SCREEN[0]
            ny = (y & 0x1F) * 16 + (offset & 0x0F) - char_y + NPC_SCREEN[1]
            found |= {view for view, (left, top, right, bottom) in regions.items()
                      if left < nx + 16 and nx < right and top < ny + 17 and ny < bottom}
        return found

    def _npc_sprites(self, area, middle=False):
        """The NPC sprites the NES picture lacks in `area` (NES pixels: left, top, right, bottom): around it, and the top rows at its
        top edge (`middle`: inside it too, those under the game's windows with them); (y, tile, attribute, x) in NES pixels
        (negative left of and above the NES picture)."""
        base = self.shown                               # the memory of the moment the NES's own sprites were made, if made on this map
        if not base or base[MAP_NUMBER] != self.machine.ram[MAP_NUMBER]:
            base = bytes(self.machine.ram)              # (the overworld has no NPC: the game no longer makes their sprites there)
        if base[NPC_COUNTER] == 0xFF:                   # no NPC on this map
            return []
        sprites = []
        for dx, dy, keep in sorted(self._npc_views(area, base, middle)):

            def setup(ram, dx=dx, dy=dy):               # that memory, the player moved that way
                ram[:] = base
                if middle:
                    ram[WINDOWS] = bytes([NO_WINDOW]) * 960
                for address, delta in ((CHAR_X_PIXELS, dx), (CHAR_Y_PIXELS, dy)):
                    value = (ram[address] | (ram[address + 1] << 8)) + delta
                    ram[address], ram[address + 1] = value & 0xFF, (value >> 8) & 0xFF
            result = self.machine.call([(self.npc_sprites, setup)], CODE_BANK)
            for i in range(PLAYER_SPRITES, 64):
                y, tile, attr, x = result[SPRITE_RAM + 4 * i:SPRITE_RAM + 4 * i + 4]
                if y < keep:
                    sprites.append((y + dy, tile, attr, x + dx))
        return sprites

    # --- the picture ---

    def _draw_map(self, out, ox, oy, place=None, grid=None):
        """The map in `out` around the NES picture's clean part (the NES's (0, 0) at column `ox`, row `oy`)."""
        rows, columns = out.shape
        top, bottom, right = oy + TOP, oy + BOTTOM, ox + 256
        xs, ys = np.arange(-ox, columns - ox), np.arange(-oy, rows - oy)
        if top > 0:
            out[:top] = self._map_indices(xs, ys[:top], place, grid)
        if bottom < rows:
            out[bottom:] = self._map_indices(xs, ys[bottom:], place, grid)
        if ox > 0:
            out[top:bottom, :ox] = self._map_indices(xs[:ox], ys[top:bottom], place, grid)
        if right < columns:
            out[top:bottom, right:] = self._map_indices(xs[right:], ys[top:bottom], place, grid)

    def nes_picture(self, clip=True):
        """The NES's own picture, its clean part (256 x 224), nothing computed around it. `clip`: the game's choice of hiding its
        leftmost 8 columns stays."""
        ppu = self.machine.ppu
        out = ppu.background_view(clip)[TOP:BOTTOM]
        ppu.draw_sprites(out, ppu.oam_sprites(), y_offset=-TOP, clip=clip)
        return ppu.colours(out)

    def _lift_windows(self, center, sprites, place):
        """The game's windows and battle out of the NES picture (its colour indices `center`, its `sprites`): kept in `windows`,
        their sprites with them (the game draws none of the map's over a window). Under them, the map: the one of `place` (see
        `_map_indices`: place and grid), or None, where the port draws no map (a dungeon: only the torch's light is seen there),
        the last picture without a window, if nothing moved since. -> (center, the map's sprites)."""
        covered = self._covered()
        if not covered.any():
            self.windows, self.clear = None, (self._here(), center)
            return center, sprites
        ppu, (x0, y0) = self.machine.ppu, self._player_on_screen()
        moved = y0 - PLAYER_BLOCK[1], x0 - PLAYER_BLOCK[0]                 # (a blow shakes the screen)
        hidden = np.roll(np.repeat(np.repeat(covered, 8, axis=0), 8, axis=1), moved, (0, 1))
        over = [s for s in sprites if hidden[min(s[0] + 5, 239), min(s[3] + 4, 255)]]
        own = center.copy()
        ppu.draw_sprites(own, over)
        alpha = np.where(hidden | (own != center), 255, 0).astype(np.uint8)
        self.windows = np.dstack((ppu.colours(own), alpha))[TOP:BOTTOM]
        if place is not None:
            under = self._map_indices(np.arange(256), np.arange(240), *place)
        elif self.clear and self.clear[0] == self._here():
            under = np.roll(self.clear[1], moved, (0, 1))
        else:
            under = 0
        return np.where(hidden, under, center).astype(np.uint8), [s for s in sprites if s not in over]

    def _here(self):
        ram = self.machine.ram
        return ram[MAP_NUMBER], ram[NT_BLOCK_X], ram[NT_BLOCK_Y]

    def picture(self, columns, rows, original=False, apart=False):
        """RGB (rows, columns, 3): the clean part of the NES picture in the middle, the map around (smaller than 256 x 224: the
        middle of it). `original`: the 4:3 picture (256 columns): the game's choice of hiding its leftmost 8 columns stays.
        `apart`: the game's windows and battle left out of it, kept in `windows`."""
        if columns < WIDTH or rows < HEIGHT:
            wide, high = max(columns, WIDTH), max(rows, HEIGHT)
            left, top = (wide - columns) // 2, (high - rows) // 2
            return self.picture(wide, high, original, apart)[top:top + rows, left:left + columns]
        ppu, ram = self.machine.ppu, self.machine.ram
        ox, oy = origin(columns, rows)
        self.windows = None
        if original and (columns, rows) == (WIDTH, HEIGHT):
            self.last, self.active, self.misses, self.signature = None, False, 0, None       # (the extended picture starts again from the game's memory when it is chosen)
            return self.nes_picture()
        try:
            self._update_active()
        except RuntimeError:
            self.active = False
        out = np.zeros((rows, columns), dtype=np.uint8)
        npcs, sprites = [], ppu.oam_sprites()
        around = bool(self.active and ppu.mask & 0x08 and ram[MAP_TYPE] != MAP_DUNGEON)
        top, bottom, right = oy + TOP, oy + BOTTOM, ox + 256
        last = self.last if self.last and self.last[:2] == (columns, rows) else None
        kept = use_last = None
        if around and last:
            _, _, (x0, y0, cx, cy), grid, last_npcs, (lsx, lsy), last_map = last
            sx, sy = ppu.scroll()
            dx, dy = (sx - lsx + 256) % 512 - 256, (sy % 240 - lsy % 240 + 120) % 240 - 120
            if abs(dx) <= JUMP and abs(dy) <= JUMP:     # (beyond: the screen was redrawn elsewhere)
                kept = (x0 - dx, y0 - dy, cx, cy)
            try:
                use_last = not self._shows_new_map(kept, grid) if last_map != self._identity() else not self.matching
            except RuntimeError:
                use_last = True
        if use_last:                                    # (the map in memory is not the one shown: the last one, moved with the scroll)
            if kept:
                self._draw_map(out, ox, oy, kept, grid)
                npcs = [(y - dy, tile, attr, x - dx) for y, tile, attr, x in last_npcs]
        elif around:
            try:
                xs, ys = np.arange(-ox, columns - ox), np.arange(-oy, rows - oy)
                self._tiles(xs[[0, -1]], ys[[0, -1]])  # (the blocks of the whole picture at once)
                self._draw_map(out, ox, oy)
                npcs = self._npc_sprites((-ox, -oy, columns - ox, rows - oy))
                self.last = (columns, rows, self._place(), self.grid, npcs, ppu.scroll(), self._identity())
            except RuntimeError:
                out[:] = 0
                npcs, around = [], False
        repeat = not ram[MAP_NUMBER] and not original and bool(ppu.mask & 0x08)
        center = ppu.background_view(clip=original or not (around or repeat))
        if apart:
            place = None if not around or (use_last and not kept) else (kept, grid) if use_last else (None, None)
            center, sprites = self._lift_windows(center, sprites, place)
            if self.windows is not None and around and not use_last:
                npcs = self._npc_sprites((-ox, -oy, columns - ox, rows - oy), middle=True)
        out[top:bottom, ox:right] = center[TOP:BOTTOM]
        if repeat:                                      # (no map: title, adventure logs... each row goes on with its 16 edge pixels)
            if ox > 0:
                out[top:bottom, :ox] = center[TOP:BOTTOM][:, np.arange(-ox, 0) % 16]
            if right < columns:
                out[top:bottom, right:] = center[TOP:BOTTOM][:, 240 + np.arange(columns - right) % 16]
        if original and not ppu.mask & 0x02:
            out[:, ox:ox + 8] = 0                       # (the game hides its leftmost 8 columns)
        if around:
            ppu.draw_sprites(out, npcs, x_offset=ox, y_offset=oy, clip=original, oam=False)
            ppu.draw_sprites(out, sprites, x_offset=ox, y_offset=oy, clip=original)
        else:                                           # nothing around: the sprites stay in the NES picture's clean part
            ppu.draw_sprites(out[top:bottom, ox:right], sprites, y_offset=-TOP)
        return ppu.colours(out)
