"""The picture's size in the window (no display): the 4:3 picture has the NES's tiles, and the extended picture keeps it as it is, where
it is, with the map around."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from types import SimpleNamespace  # noqa: E402

from dw_pc import fullscreen, wide  # noqa: E402


def display(picture, aspect="square"):
    return {"picture": picture, "aspect": aspect}


def nes_rectangle(width, height, settings):
    """Window rectangle (left, top, right, bottom) of the NES picture's 256 columns and its lines 8 to 232."""
    pixel, aspect, columns, rows = wide.layout(width, height, settings)
    left, top = (width - columns * aspect * pixel) / 2, (height - rows * pixel) / 2
    ox, oy = wide.origin(columns, rows)
    return (round(left + ox * aspect * pixel, 6), round(top + (oy + 8) * pixel, 6),
            round(left + (ox + 256) * aspect * pixel, 6), round(top + (oy + 232) * pixel, 6))


class LayoutTest(unittest.TestCase):
    def test_original_tiles(self):
        pixel, aspect, columns, rows = wide.layout(1280, 720, display("original"))
        self.assertEqual((columns, rows), (256, 224))                        # the NES picture as a television showed it
        self.assertAlmostEqual(rows * pixel, 720)                             # (as large as the window's height)

    def test_extended_keeps_the_original_picture(self):
        for size in ((1280, 720), (1920, 1080), (900, 900), (2560, 1080), (1000, 700)):
            for aspect in ("square", "tv"):
                original, extended = display("original", aspect), display("extended", aspect)
                self.assertEqual(wide.layout(*size, original)[:2], wide.layout(*size, extended)[:2])
                self.assertEqual(nes_rectangle(*size, original), nes_rectangle(*size, extended), (size, aspect))

    def test_extended_fills_the_window(self):
        pixel, aspect, columns, rows = wide.layout(1920, 1080, display("extended"))
        self.assertGreaterEqual(columns * pixel, 1920)
        self.assertGreaterEqual(rows * pixel, 1080)
        self.assertEqual((columns % 2, rows % 2), (0, 0))



class FullScreenMonitorTest(unittest.TestCase):
    """The full screen on the window's monitor, not always the main one."""
    def test_the_windows_monitor(self):
        main, left = SimpleNamespace(x=0, y=0, width=1920, height=1080), SimpleNamespace(x=-2560, y=-200, width=2560, height=1440)
        moved = []
        window = SimpleNamespace(display=SimpleNamespace(get_screens=lambda: [main, left]), screen=main, size=(1280, 720), where=(100, 100),
                                 get_size=lambda: window.size, get_location=lambda: window.where, set_location=lambda x, y: moved.append((x, y)))
        self.assertIs(fullscreen.screen_of(window), main)
        window.where = (-1800, 300)
        self.assertIs(fullscreen.screen_of(window), left)
        window.where = (-500, 300)                                                # (across both: the middle decides)
        self.assertIs(fullscreen.screen_of(window), main)
        window.where = (9000, 9000)
        self.assertIs(fullscreen.screen_of(window), main)                       # (on none: pyglet's)
        self.assertTrue(fullscreen.place_on_screen(window, [-2000, 0]))
        self.assertFalse(fullscreen.place_on_screen(window, [9000, 9000]))      # (that monitor gone: where the system puts it)
        self.assertEqual(moved, [(-2000, 0)])

if __name__ == "__main__":
    unittest.main()
