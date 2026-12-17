"""Keyboard and gamepad mapping to the NES controller, and key binding (no window, no game)."""

import copy
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dw_pc import inputs, settings  # noqa: E402
from dw_pc.core.nes import A, B, START, UP, DOWN, LEFT, RIGHT  # noqa: E402


class InputsTest(unittest.TestCase):
    def setUp(self):
        self.settings = copy.deepcopy(settings.DEFAULTS)
        self.mapping = inputs.key_map(self.settings["keys"])

    def test_keyboard_layouts(self):
        self.assertEqual(inputs.keyboard_buttons(["Z", "Q"], self.mapping), UP | LEFT)          # AZERTY
        self.assertEqual(inputs.keyboard_buttons(["W", "A"], self.mapping), UP | LEFT)          # QWERTY
        self.assertEqual(inputs.keyboard_buttons(["SPACE", "BACKSPACE", "RETURN"], self.mapping), A | B | START)
        self.assertEqual(inputs.keyboard_buttons(["F1"], self.mapping), 0)
        self.assertTrue(inputs.fast_held(["LSHIFT"], self.settings["keys"]))

    def test_binding_moves_the_key(self):
        self.assertTrue(settings.bind_key(self.settings, "a", "RETURN"))
        mapping = inputs.key_map(self.settings["keys"])
        self.assertEqual(inputs.keyboard_buttons(["RETURN"], mapping), A)          # Enter left Start for A
        self.assertEqual(self.settings["keys"]["start"], ["ENTER"])
        self.assertFalse(settings.bind_key(self.settings, "b", "ESCAPE"))         # the port's own key
        settings.reset_keys(self.settings)
        self.assertEqual(self.settings["keys"], settings.DEFAULTS["keys"])

    def test_opposite_directions_dropped(self):
        self.assertEqual(inputs.without_opposites(UP | DOWN | RIGHT | A), RIGHT | A)

    def test_pad(self):
        pad = SimpleNamespace(a=True, dpadx=0, dpady=1, leftx=0.9, lefty=0.0, back=True)
        self.assertEqual(inputs.pad_buttons(pad), A | UP | RIGHT)
        self.assertTrue(inputs.pad_menu(pad))
        stick_down = SimpleNamespace(leftx=0.0, lefty=0.8)                        # SDL: y positive downwards
        self.assertEqual(inputs.pad_buttons(stick_down), DOWN)
        xinput_down = SimpleNamespace(leftx=0.0, lefty=-0.8, y_up=True)           # XInput: y positive upwards
        self.assertEqual(inputs.pad_buttons(xinput_down), DOWN)


if __name__ == "__main__":
    unittest.main()
