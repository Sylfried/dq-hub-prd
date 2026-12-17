"""Extended picture, with the game (DW_ROM set): the blocks the port computes with the game's routines are those the game draws, the
NPC sprites made in the sandbox are the game's own, the map is drawn all around, and a short mismatch keeps it."""

import os
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


@unittest.skipUnless(os.environ.get("DW_ROM"), "DW_ROM not set")
class WideTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from dw_pc import game, rom, wide
        from dw_pc.core import nes
        machine = nes.NES(rom.load(os.environ["DW_ROM"]))
        game.install_idle_skip(machine)

        def press(button, after=10):
            machine.buttons = button
            for _ in range(4):
                machine.run_frame()
            machine.buttons = 0
            for _ in range(after):
                machine.run_frame()
        # New quest: title, adventure log 1, name "AAAx", then the king's speech, until the player walks in the throne room.
        for _ in range(900):
            machine.run_frame()
        for button, after in [(nes.START, 70), (nes.A, 70), (nes.A, 70)] + [(nes.A, 10)] * 3 + [(nes.DOWN, 10)] * 5 \
                + [(nes.RIGHT, 10), (nes.A, 10)] + [(nes.RIGHT, 10)] * 6 + [(nes.A, 70)] + [(nes.A, 40)] * 50:
            press(button, after)
        for _ in range(200):
            machine.run_frame()
        press(nes.B, 60)
        press(nes.B, 60)
        cls.machine, cls.view, cls.wide, cls.nes = machine, wide.WideView(machine), wide, nes

    def test_blocks_match_the_name_tables(self):
        view, ppu = self.view, self.machine.ppu
        xs, ys = np.arange(164, 256, 8), np.arange(12, 228, 8)           # (the right half: the status window opens on the left when idle)
        tiles, _, _, _ = view._tiles(xs, ys)
        sx, sy = ppu.scroll()
        actual = np.array([[ppu.vram_read(0x2000 + (((sy + y) % 480) // 240) * 0x800 + (((sx + x) % 512) // 256) * 0x400
                                          + ((((sy + y) % 480) % 240) // 8) * 32 + ((sx + x) % 256) // 8) for x in xs] for y in ys])
        self.assertEqual(np.mean(tiles == actual), 1.0)
        self.assertTrue(view._is_map())

    def test_npc_sprites_are_the_games(self):
        """The game's routine run in the sandbox, on the memory of the moment the game ran it, makes the sprites the NES shows (on
        the memory of a later moment an NPC may have moved on)."""
        machine, wide = self.machine, self.wide
        saved, saved_vblank = machine.state(), machine.on_vblank
        view, shown = wide.WideView(machine), []
        machine.on_vblank = lambda: shown.append((view.shown, bytes(machine.ppu.oam[16:256])))
        try:
            for _ in range(40):
                machine.run_frame()
        finally:
            machine.on_vblank = saved_vblank
            machine.set_state(saved)
        memory, oam = [moment for moment in shown if moment[0]][-1]
        result = machine.call([(wide.NPC_SPRITES, lambda ram: ram.__setitem__(slice(None), memory))], wide.CODE_BANK)
        self.assertEqual(result[0x210:0x300], oam)

    def test_npc_sprites_of_the_moment_shown(self):
        """The sandbox runs on the memory of the moment the game made the sprites the NES shows: same NPC sprites, while walking."""
        machine, wide = self.machine, self.wide
        saved, saved_vblank = machine.state(), machine.on_vblank
        view = wide.WideView(machine)
        checked = []

        def check():
            if view.shown:
                def setup(ram):
                    ram[:] = view.shown
                result = machine.call([(wide.NPC_SPRITES, setup)], wide.CODE_BANK)
                checked.append(result[0x210:0x300] == bytes(machine.ppu.oam[16:256]))
        machine.on_vblank = check
        try:
            for button in (self.nes.LEFT, self.nes.RIGHT, self.nes.UP, self.nes.DOWN):
                machine.buttons = button
                for _ in range(20):
                    machine.run_frame()
        finally:
            machine.buttons = 0
            machine.on_vblank = saved_vblank
            machine.set_state(saved)
        self.assertGreater(len(checked), 60)
        self.assertTrue(all(checked))

    def test_npc_memory_of_another_map_is_ignored(self):
        """The game stops making NPC sprites on the overworld: the memory kept from a town must not draw its NPCs there."""
        wide = self.wide
        view, area = wide.WideView(self.machine), (-96, -32, 352, 256)
        expected = view._npc_sprites(area)
        moved = bytearray(self.machine.ram)                               # an NPC 5 blocks further right: around
        npc = next(wide.NPC_DATA + 3 * i for i in range(wide.NPCS) if moved[wide.NPC_DATA + 3 * i] & 0x1F)
        moved[npc] = (moved[npc] & 0xE0) | ((moved[npc] & 0x1F) + 5)
        view.shown = bytes(moved)
        self.assertNotEqual(view._npc_sprites(area), expected)            # (same map: that memory is used)
        moved[wide.MAP_NUMBER] ^= 0xFF
        view.shown = bytes(moved)
        self.assertEqual(view._npc_sprites(area), expected)

    def test_npcs_at_the_top_edge(self):
        """No NES sprite starts above line 1: an NPC at the top edge is drawn from a view 16 lines higher."""
        wide = self.wide
        view, ram = wide.WideView(self.machine), bytearray(self.machine.ram)
        ram[wide.CHAR_Y_PIXELS], ram[wide.CHAR_Y_PIXELS + 1] = wide.NPC_SCREEN[1], 0       # (the NPCs of row 0 at the top edge)
        npc = next(wide.NPC_DATA + 3 * i for i in range(wide.NPCS) if ram[wide.NPC_DATA + 3 * i] & 0x1F)
        ram[npc + 1] &= 0xE0
        views = view._npc_views((0, 0, 256, 240), bytes(ram))
        self.assertIn((0, -wide.EDGE, wide.EDGE), views)
        self.assertNotIn((0, -240, 239), views)                           # (nothing above the picture: no screen above)

    def test_picture_all_around(self):
        view = self.wide.WideView(self.machine)
        picture = view.picture(400, 336)
        self.assertEqual(picture.shape, (336, 400, 3))
        ox, oy = self.wide.origin(400, 336)
        self.assertEqual((ox, oy), (72, 48))
        for band in (picture[:oy + 8], picture[oy + 232:], picture[:, :ox], picture[:, ox + 256:]):
            self.assertTrue(band.any())                                   # the map above, below, left and right
        nes = self.machine.ppu.render()
        self.assertTrue(np.array_equal(picture[oy + 8:oy + 232, ox + 128:ox + 248], nes[8:232, 128:248]))

    def test_original_picture_is_the_middle_of_the_extended_one(self):
        view = self.wide.WideView(self.machine)
        extended = view.picture(400, 240)
        original = view.picture(256, 224, original=True)
        ox, oy = self.wide.origin(400, 240)
        self.assertEqual(original.shape, (224, 256, 3))                    # (the lines a television showed)
        self.assertTrue(np.array_equal(original[:, 8:], extended[oy + 8:oy + 232, ox + 8:ox + 256]))
        self.assertFalse(original[:, :8].any())                           # the game hides its leftmost 8 columns

    def test_title_banner_spans_the_width(self):
        from dw_pc import rom
        machine = self.nes.NES(rom.load(os.environ["DW_ROM"]))
        for _ in range(900):
            machine.run_frame()
        picture = self.wide.WideView(machine).picture(428, 240)
        ox, oy = self.wide.origin(428, 240)
        banner = oy + 8 * 8                                                 # (a row of the banner's stone)
        self.assertTrue(np.array_equal(picture[banner, ox - 16:ox], picture[banner, ox:ox + 16]))
        self.assertTrue(np.array_equal(picture[banner, ox + 256:ox + 272], picture[banner, ox + 240:ox + 256]))
        self.assertTrue(picture[banner, :ox].any() and picture[banner, ox + 256:].any())
        self.assertFalse(picture[oy + 20 * 8, :ox].any())                  # (the black rows stay black)

    def test_a_map_change_not_shown_yet_keeps_the_last_map(self):
        """(Leaving a town: the overworld in memory, the town on the screen; where both are grass, the new map matches as well.)"""
        view = self.wide.WideView(self.machine)
        before = view.picture(320, 240)
        identity = view._identity()
        view._identity = lambda: (identity[0] ^ 0xFF,) + identity[1:]  # the map in memory changed: it must show better to be drawn
        self.assertFalse(view._shows_new_map(view.last[2], view.last[3]))
        self.assertTrue(np.array_equal(view.picture(320, 240), before))

    def test_a_short_mismatch_keeps_the_picture_around(self):
        view = self.wide.WideView(self.machine)
        before = view.picture(320, 240)
        self.assertTrue(view.active)
        view._is_map = lambda: False                                      # (a map change not shown yet: the last map stays)
        for _ in range(self.wide.PATIENCE - 1):
            self.assertTrue(np.array_equal(view.picture(320, 240)[:, :32], before[:, :32]))
        self.assertTrue(view.active)
        ppu, saved = self.machine.ppu, self.machine.ppu.frame_x
        try:                                                              # the screen scrolls 2 pixels: the map kept follows
            ppu.frame_x = (saved + 2) & 7 if saved < 6 else saved - 2
            shift = ppu.frame_x - saved
            moved = view.picture(320, 240)
            if shift > 0:
                self.assertTrue(np.array_equal(moved[:, :30], before[:, shift:30 + shift]))
            else:
                self.assertTrue(np.array_equal(moved[:, -shift:30], before[:, :30 + shift]))
        finally:
            ppu.frame_x = saved
        picture = view.picture(320, 240)
        self.assertFalse(view.active)
        self.assertFalse(picture[:, :32].any())                           # black around

if __name__ == "__main__":
    unittest.main()
