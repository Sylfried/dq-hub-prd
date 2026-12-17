"""Frame pacing and the sound's stretching (no display, no sound card): the picture moves one frame per refresh at 60 Hz whatever
the irregularity of the refreshes, one every two at 120 Hz; the sound follows the screen's pace."""

import random
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dw_pc import pacing, sound  # noqa: E402


def run(rate, ticks, jitter=0.003, speed=1, seed=1):
    random.seed(seed)
    pacer = pacing.Pacer()
    return [pacer.frames(1 / rate + random.uniform(-jitter, jitter), speed) for _ in range(ticks)]


class PacingTest(unittest.TestCase):
    def test_60_hz_one_frame_per_refresh(self):
        for rate in (60, 59.94, 60.5):
            frames = run(rate, 600)
            self.assertEqual(set(frames[20:]), {1}, rate)               # (irregular refreshes: still never 0 or 2)

    def test_120_hz_one_frame_every_two_refreshes(self):
        frames = run(120, 600, jitter=0.0015)[20:]
        self.assertEqual(set(frames), {0, 1})
        self.assertTrue(all(a != b for a, b in zip(frames, frames[1:])))  # alternately

    def test_other_rates_keep_the_nes_pace(self):
        frames = run(144, 1440, jitter=0.0005)
        self.assertLessEqual(max(frames), 1)
        self.assertAlmostEqual(sum(frames[100:]) / (1340 / 144), pacing.NES_FPS, delta=0.5)

    def test_accelerator(self):
        self.assertEqual(set(run(60, 100, speed=4)[20:]), {4})

    def test_late_refresh_is_not_measured(self):
        pacer = pacing.Pacer()
        for _ in range(50):
            pacer.frames(1 / 60)
        self.assertEqual(pacer.frames(0.5), 1)                          # (a hitch: the game waits, no burst of frames)


class StretchTest(unittest.TestCase):
    def test_stretch_bounds(self):
        self.assertAlmostEqual(sound.stretch(sound.TARGET), 1.0)
        self.assertAlmostEqual(sound.stretch(0), 1 + sound.STRETCH)
        self.assertAlmostEqual(sound.stretch(100 * sound.TARGET), 1 - sound.STRETCH)

    def test_lengths_carry_the_fractions(self):
        stretcher = sound.Stretcher()
        total = sum(len(stretcher(np.zeros(800), 1.0016)) for _ in range(1000))
        self.assertAlmostEqual(total, 800 * 1000 * 1.0016, delta=1)
        ramp = stretcher(np.arange(800, dtype=float), 1.005)
        self.assertEqual((ramp[0], ramp[-1]), (0.0, 799.0))                # (the same sound, a little longer)


if __name__ == "__main__":
    unittest.main()
