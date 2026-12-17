"""NES picture processor at a high level: the registers the game uses, its memory, and the picture drawn once per frame with numpy.

The real PPU draws dot by dot; here the frame is drawn in one go from the state the game left (name tables, attributes, tiles, sprites,
palette, scroll). A change of the scroll, PPUCTRL, PPUMASK, the CHR banks or the mirroring during the visible part of a frame is noted
with its line and dot (`events`): the background of such a frame is drawn line by line, each line with the scroll register (v) as the
PPU leaves it there (its vertical part stepped at dot 256, its horizontal part copied from t at dot 257, a second $2006 write setting
it) and the state of its time (a change counts from the next line). Counted too in `mid_frame_writes`.
"""

import numpy as np

# NES 2C02 colours (a common measured palette), index = 6-bit colour number.
NES_COLOURS = np.array([
    (84, 84, 84), (0, 30, 116), (8, 16, 144), (48, 0, 136), (68, 0, 100), (92, 0, 48), (84, 4, 0), (60, 24, 0),
    (32, 42, 0), (8, 58, 0), (0, 64, 0), (0, 60, 0), (0, 50, 60), (0, 0, 0), (0, 0, 0), (0, 0, 0),
    (152, 150, 152), (8, 76, 196), (48, 50, 236), (92, 30, 228), (136, 20, 176), (160, 20, 100), (152, 34, 32), (120, 60, 0),
    (84, 90, 0), (40, 114, 0), (8, 124, 0), (0, 118, 40), (0, 102, 120), (0, 0, 0), (0, 0, 0), (0, 0, 0),
    (236, 238, 236), (76, 154, 236), (120, 124, 236), (176, 98, 236), (228, 84, 236), (236, 88, 180), (236, 106, 100), (212, 136, 32),
    (160, 170, 0), (116, 196, 0), (76, 208, 32), (56, 204, 108), (56, 180, 204), (60, 60, 60), (0, 0, 0), (0, 0, 0),
    (236, 238, 236), (168, 204, 236), (188, 188, 236), (212, 178, 236), (236, 174, 236), (236, 174, 212), (236, 180, 176), (228, 196, 144),
    (204, 210, 120), (180, 222, 120), (168, 226, 144), (152, 226, 180), (160, 214, 228), (160, 162, 160), (0, 0, 0), (0, 0, 0),
], dtype=np.uint8)


_TILE_COLUMNS, _TILE_ROWS = np.arange(33), np.arange(31)


def decode_tiles(chr_rom):
    """All 8x8 tiles of the CHR ROM as an array (count, 8, 8) of 2-bit pixels."""
    planes = np.frombuffer(bytes(chr_rom), dtype=np.uint8).reshape(-1, 2, 8)
    bits = np.unpackbits(planes, axis=2).reshape(-1, 2, 8, 8)
    return (bits[:, 0] | (bits[:, 1] << 1)).astype(np.uint8)


class PPU:
    def __init__(self, mapper, chr_rom):
        self.mapper = mapper
        self.chr_rom = chr_rom
        self.tiles = decode_tiles(chr_rom)
        self.ciram = bytearray(0x800)
        self.palette = bytearray(32)
        self.oam = bytearray(256)
        self.ctrl = self.mask = self.status = 0
        self.oam_addr = 0
        self.v = self.t = self.x = self.w = 0
        self.buffer = 0
        self.frame_t, self.frame_x = 0, 0      # scroll latched at the start of the frame (pre-render line)
        self.in_frame = False                  # visible part of the frame
        self.mid_frame_writes = 0
        self.events = []                       # changes during the visible part of this frame: (line, dot, state after it)
        self.frame_state = None                # (ctrl, mask, CHR banks, mirroring) at the start of the frame
        self.frame_cycle = 0.0                 # CPU cycle at the start of the frame (dot 0 of line 0)
        self.now = None                        # set by the console: the CPU cycle now
        self.request_nmi = None                # set by the console: NMI enabled while the vblank flag is set
        self.rgb = NES_COLOURS                 # the RGB colours of the 64 NES colours (the display settings may change them)
        mapper.on_change = self._mapper_changed

    # --- savestates ---

    MEMORY = ("ciram", "palette", "oam")
    REGISTERS = ("ctrl", "mask", "status", "oam_addr", "v", "t", "x", "w", "buffer", "frame_t", "frame_x", "in_frame")

    def state(self):
        state = {name: bytes(getattr(self, name)) for name in self.MEMORY}
        state.update({name: getattr(self, name) for name in self.REGISTERS})
        return state

    def set_state(self, state):
        for name in self.MEMORY:
            getattr(self, name)[:] = state[name]
        for name in self.REGISTERS:
            setattr(self, name, state[name])

    # --- the game's side: registers $2000-$2007 ---

    def read_reg(self, reg):
        if reg == 2:
            value = (self.status & 0xE0) | (self.buffer & 0x1F)
            self.status &= 0x7F
            self.w = 0
            return value
        if reg == 4:
            return self.oam[self.oam_addr]
        if reg == 7:
            addr = self.v & 0x3FFF
            if addr >= 0x3F00:
                value = self.palette[self._palette_index(addr)]
                self.buffer = self.vram_read(addr - 0x1000)
            else:
                value, self.buffer = self.buffer, self.vram_read(addr)
            self.v = (self.v + (32 if self.ctrl & 0x04 else 1)) & 0x7FFF
            return value
        return self.buffer

    def write_reg(self, reg, value):
        if reg == 0:
            if value & 0x80 and not self.ctrl & 0x80 and self.status & 0x80 and self.request_nmi:
                self.request_nmi()
            self.ctrl = value
            self.t = (self.t & 0xF3FF) | ((value & 3) << 10)
            self._count_mid_frame()
        elif reg == 1:
            self.mask = value
            self._note()
        elif reg == 3:
            self.oam_addr = value
        elif reg == 4:
            self.oam[self.oam_addr] = value
            self.oam_addr = (self.oam_addr + 1) & 0xFF
        elif reg == 5:
            if self.w == 0:
                self.t = (self.t & 0xFFE0) | (value >> 3)
                self.x = value & 7
            else:
                self.t = (self.t & 0x8C1F) | ((value & 7) << 12) | ((value & 0xF8) << 2)
            self.w ^= 1
            self._count_mid_frame()
        elif reg == 6:
            if self.w == 0:
                self.t = (self.t & 0x00FF) | ((value & 0x3F) << 8)
            else:
                self.t = (self.t & 0xFF00) | value
                self.v = self.t
            self.w ^= 1
            self._count_mid_frame(set_v=self.w == 0)
        elif reg == 7:
            self.vram_write(self.v & 0x3FFF, value)
            self.v = (self.v + (32 if self.ctrl & 0x04 else 1)) & 0x7FFF

    def _count_mid_frame(self, set_v=False):
        if self.in_frame and self.mask & 0x18:
            self.mid_frame_writes += 1
        self._note(set_v)

    def _note(self, set_v=False):
        """A change during the visible part of the frame: its line and dot, and the state after it (`set_v`: v set from t)."""
        if self.in_frame and self.now is not None:
            dot = (self.now() - self.frame_cycle) * 3
            if dot < 240 * 341:
                self.events.append((int(dot // 341), dot % 341, self.t, self.x, self.ctrl, self.mask, tuple(self.mapper.chr_slots),
                                    self.mapper.mirroring, set_v))

    def _mapper_changed(self):
        self._count_mid_frame()

    # --- PPU memory ---

    @staticmethod
    def _palette_index(addr):
        index = addr & 0x1F
        return index & 0x0F if index & 0x13 == 0x10 else index     # $3F10/$14/$18/$1C mirror $3F00/$04/$08/$0C

    def _nametable_offset(self, addr):
        table = (addr >> 10) & 3
        return self.mapper.mirroring[table] * 0x400 + (addr & 0x3FF)

    def vram_read(self, addr):
        if addr < 0x2000:
            return self.chr_rom[self.mapper.chr_slots[addr >> 12] * 0x1000 + (addr & 0xFFF)]
        if addr < 0x3F00:
            return self.ciram[self._nametable_offset(addr)]
        return self.palette[self._palette_index(addr)]

    def vram_write(self, addr, value):
        if addr < 0x2000:
            return                                  # CHR ROM
        if addr < 0x3F00:
            self.ciram[self._nametable_offset(addr)] = value
        else:
            self.palette[self._palette_index(addr)] = value & 0x3F

    # --- frame timing (called by the console) ---

    def start_frame(self, cycle=0.0):
        """Pre-render line: the flags are cleared and the scroll of the coming frame is taken from t. `cycle`: the CPU cycle of the
        frame's first dot."""
        self.status &= 0x1F
        self.frame_t, self.frame_x = self.t, self.x
        self.frame_state = (self.ctrl, self.mask, tuple(self.mapper.chr_slots), self.mapper.mirroring)
        self.frame_cycle = cycle
        self.events = []
        self.in_frame = True

    def start_vblank(self):
        self.in_frame = False
        self.status |= 0x80

    # --- the picture ---

    def scroll(self):
        t = self.frame_t
        sx = (((t & 0x1F) << 3) | self.frame_x) + ((t >> 10) & 1) * 256
        sy = ((t >> 5) & 0x1F) * 8 + ((t >> 12) & 7) + ((t >> 11) & 1) * 240
        return sx, sy

    def background_indices(self):
        """Colour indices (0-15) of the 512x480 plane made of the four logical name tables."""
        bank = self.mapper.chr_slots[(self.ctrl >> 4) & 1] * 256
        ciram = np.frombuffer(bytes(self.ciram), dtype=np.uint8).reshape(2, 0x400)
        mirror = self.mapper.mirroring
        plane_ids = np.empty((60, 64), dtype=np.int32)
        plane_pal = np.empty((60, 64), dtype=np.uint8)
        rows, cols = np.mgrid[0:30, 0:32]
        shift = ((rows & 2) << 1) | (cols & 2)
        for table in range(4):
            data = ciram[mirror[table]]
            ids = data[:960].reshape(30, 32).astype(np.int32) + bank
            attr = data[960:][(rows >> 2) * 8 + (cols >> 2)]
            r, c = (table >> 1) * 30, (table & 1) * 32
            plane_ids[r:r + 30, c:c + 32] = ids
            plane_pal[r:r + 30, c:c + 32] = (attr >> shift) & 3
        pixels = self.tiles[plane_ids].transpose(0, 2, 1, 3).reshape(480, 512)
        pal = np.repeat(np.repeat(plane_pal, 8, axis=0), 8, axis=1)
        return np.where(pixels == 0, 0, pal * 4 + pixels).astype(np.uint8)

    def background_view(self, clip=True):
        """Colour indices (240, 256) of the background as the NES shows it (0: the backdrop colour). `clip`: the game's choice of
        hiding the leftmost 8 pixels (PPUMASK); False shows them. Only the 33 x 31 tiles the screen shows are drawn; a frame with
        changes during its visible part, line by line."""
        if self.events:
            return self.lines_view(clip)
        if not self.mask & 0x08:
            return np.zeros((240, 256), dtype=np.uint8)
        sx, sy = self.scroll()
        tx = ((sx >> 3) + _TILE_COLUMNS) & 63                # (tiles of the 64 x 60 plane of the four logical name tables)
        ty = ((sy >> 3) + _TILE_ROWS) % 60
        table = (ty // 30)[:, None] * 2 + (tx >> 5)[None, :]
        row, col = (ty % 30)[:, None], (tx & 31)[None, :]
        base = np.asarray(self.mapper.mirroring, dtype=np.int32)[table] * 0x400
        ciram = np.frombuffer(self.ciram, dtype=np.uint8)
        ids = ciram[base + row * 32 + col].astype(np.int32) + self.mapper.chr_slots[(self.ctrl >> 4) & 1] * 256
        attr = ciram[base + 960 + (row >> 2) * 8 + (col >> 2)]
        pal = (attr >> (((row & 2) << 1) | (col & 2))) & 3
        pixels = self.tiles[ids].transpose(0, 2, 1, 3).reshape(31 * 8, 33 * 8)
        fx, fy = sx & 7, sy & 7
        pixels = pixels[fy:fy + 240, fx:fx + 256]
        pal = np.repeat(np.repeat(pal, 8, axis=0), 8, axis=1)[fy:fy + 240, fx:fx + 256]
        out = np.where(pixels == 0, 0, (pal << 2) | pixels).astype(np.uint8)
        if clip and not self.mask & 0x02:
            out[:, :8] = 0
        return out

    def line_states(self):
        """Per line of the picture: (v, fine x, CHR banks, mirroring, PPUMASK, PPUCTRL) as the PPU has them when it draws that line
        (the frame's changes, `events`, each counting from the next line)."""
        ctrl, mask, chr_slots, mirroring = self.frame_state if self.frame_state else (self.ctrl, self.mask, tuple(self.mapper.chr_slots),
                                                                                       self.mapper.mirroring)
        t = v = self.frame_t
        x = self.frame_x
        events, k, lines = self.events, 0, []

        def apply(event):
            nonlocal t, x, ctrl, mask, chr_slots, mirroring, v
            _, _, t, x, ctrl, mask, chr_slots, mirroring, set_v = event
            if set_v:
                v = t
        for line in range(240):
            lines.append((v, x, chr_slots, mirroring, mask, ctrl))
            while k < len(events) and (events[k][0] < line or (events[k][0] == line and events[k][1] < 256)):
                apply(events[k])
                k += 1
            if mask & 0x18:                                     # (dot 256: the next line, dot 257: the horizontal scroll from t)
                if v & 0x7000 != 0x7000:
                    v += 0x1000
                else:
                    y = (v >> 5) & 31
                    v = (v & ~0x73E0) | ((0 if y in (29, 31) else y + 1) << 5)
                    if y == 29:
                        v ^= 0x0800
                v = (v & ~0x041F) | (t & 0x041F)
            while k < len(events) and events[k][0] <= line:
                apply(events[k])
                k += 1
        return lines

    def lines_view(self, clip=True):
        """The background line by line, each line with the scroll register (v) and the state (PPUCTRL, PPUMASK, CHR banks,
        mirroring) the PPU has when it draws it (`line_states`)."""
        lines = self.line_states()
        v = np.array([line[0] for line in lines])
        fine_x = np.array([line[1] for line in lines])
        bank = np.array([line[2][(line[5] >> 4) & 1] for line in lines]) * 256
        tables = np.array([line[3] for line in lines], dtype=np.int64)
        masks = np.array([line[4] for line in lines])
        columns = (v & 31)[:, None] + _TILE_COLUMNS[None, :]                   # (240, 33): the tiles each line fetches
        col = columns & 31
        logical = (((v >> 11) & 1)[:, None] << 1) | ((((v >> 10) & 1)[:, None] + (columns >> 5)) & 1)
        base = np.take_along_axis(tables, logical, axis=1) * 0x400
        row = ((v >> 5) & 31)[:, None]
        ciram = np.frombuffer(self.ciram, dtype=np.uint8)
        ids = ciram[base + row * 32 + col].astype(np.int64) + bank[:, None]
        attr = ciram[base + 960 + (row >> 2) * 8 + (col >> 2)]
        pal = np.repeat((attr >> (((row & 2) << 1) | (col & 2))) & 3, 8, axis=1)
        pixels = self.tiles[ids, ((v >> 12) & 7)[:, None], :].reshape(240, 33 * 8)
        shown = fine_x[:, None] + np.arange(256)[None, :]
        pixels, pal = np.take_along_axis(pixels, shown, axis=1), np.take_along_axis(pal, shown, axis=1)
        out = np.where(pixels == 0, 0, (pal << 2) | pixels).astype(np.uint8)
        out[(masks & 0x08) == 0] = 0
        if clip:
            out[(masks & 0x02) == 0, :8] = 0
        return out

    def oam_sprites(self):
        """The sprites of the OAM that show, (y, tile, attribute, x, rows not shown), in drawing order (the last one is in front). A
        sprite at y 239 or more is below the picture (the games hide sprites that way). As the NES does, a line shows at most 8
        sprites, the first ones of the OAM: the rows of the others on that line are not shown (a bit per row of the sprite)."""
        oam, height = self.oam, 16 if self.ctrl & 0x20 else 8
        on_line = [0] * 240
        sprites = []
        for i in range(64):
            y = oam[i * 4]
            if y >= 239:
                continue
            hidden = 0
            for row in range(min(height, 239 - y)):
                if on_line[y + 1 + row] == 8:
                    hidden |= 1 << row
                else:
                    on_line[y + 1 + row] += 1
            sprites.append((y, oam[i * 4 + 1], oam[i * 4 + 2], oam[i * 4 + 3], hidden))
        return sprites[::-1]

    def _sprite_by_line(self, pix, y, tile, attr, lines):
        """A sprite's rows (before its flips), each from the CHR bank its line shows."""
        height = pix.shape[0]
        rows = []
        for r in range(height):
            line = y + 1 + (height - 1 - r if attr & 0x80 else r)     # (the screen line the pattern's row r ends on)
            slots, ctrl = (lines[line][2], lines[line][5]) if line < 240 else (tuple(self.mapper.chr_slots), self.ctrl)
            if height == 16:
                index = slots[tile & 1] * 256 + (tile & 0xFE) + (r >> 3)
            else:
                index = slots[(ctrl >> 3) & 1] * 256 + tile
            rows.append(self.tiles[index][r & 7])
        return np.array(rows, dtype=pix.dtype)

    def draw_sprites(self, out, sprites, x_offset=0, y_offset=0, clip=True, oam=True):
        """Draw `sprites` [(y, tile, attribute, x[, rows not shown])] in the index picture `out`, whose column `x_offset` and row
        `y_offset` are the NES's (0, 0) (the sprites may be anywhere around it). `oam`: the NES's own sprites, drawn with each
        line's banks and PPUMASK when the frame changed during its picture (False: the port's NPCs around it). A sprite behind
        the background only shows where the background is the backdrop."""
        lines = self.line_states() if self.events and oam else None    # (a frame changed during its picture: each line's banks)
        if not self.mask & 0x10 and not lines:
            return
        background_clear = out == 0
        tall = self.ctrl & 0x20
        height, width = out.shape
        for sprite in sprites:
            y, tile, attr, x = sprite[:4]
            if tall:
                base = self.mapper.chr_slots[tile & 1] * 256 + (tile & 0xFE)
                pix = np.vstack((self.tiles[base], self.tiles[base + 1]))
            else:
                pix = self.tiles[self.mapper.chr_slots[(self.ctrl >> 3) & 1] * 256 + tile]
            if lines:
                pix = self._sprite_by_line(pix, y, tile, attr, lines)
            if attr & 0x40:
                pix = pix[:, ::-1]
            if attr & 0x80:
                pix = pix[::-1]
            visible = pix != 0
            if lines:                                               # (rows on lines whose PPUMASK hides the sprites)
                off = np.array([y + 1 + r >= 240 or not lines[y + 1 + r][4] & 0x10 for r in range(pix.shape[0])])
                if off.any():
                    visible = visible & ~off[:, None]
            if len(sprite) > 4 and sprite[4]:                       # (rows beyond the 8 sprites of their line)
                visible = visible & ~((sprite[4] >> np.arange(pix.shape[0])) & 1).astype(bool)[:, None]
            if clip and not self.mask & 0x04 and 0 <= x < 8:
                visible = visible.copy()
                visible[:, :8 - x] = False
            left, top = x + x_offset, y + 1 + y_offset
            x0, x1 = max(0, left), min(width, left + 8)
            y0, y1 = max(0, top), min(height, top + pix.shape[0])
            if x0 >= x1 or y0 >= y1:
                continue
            pix, visible = pix[y0 - top:y1 - top, x0 - left:x1 - left], visible[y0 - top:y1 - top, x0 - left:x1 - left]
            if attr & 0x20:
                visible = visible & background_clear[y0:y1, x0:x1]
            region = out[y0:y1, x0:x1]
            region[visible] = (16 + (attr & 3) * 4 + pix)[visible]

    def colours(self, out):
        """RGB picture of an index picture, with the current palette."""
        lookup = np.array([self.palette[0 if i & 3 == 0 else i] for i in range(32)], dtype=np.uint8) & 0x3F
        return np.take(self.rgb[lookup], out, axis=0)

    def render(self):
        """The frame as the NES shows it: an RGB array (240, 256, 3)."""
        out = self.background_view()
        self.draw_sprites(out, self.oam_sprites())
        return self.colours(out)
