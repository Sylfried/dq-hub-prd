"""Audio unit: pitch, length counter and mixer, from register writes alone (no game)."""

import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dw_pc.core.apu import APU, CPU_HZ, SAMPLE_RATE  # noqa: E402


def peak_frequency(samples):
    spectrum = np.abs(np.fft.rfft(samples * np.hanning(len(samples))))
    return np.argmax(spectrum) * SAMPLE_RATE / len(samples)


def play(writes, seconds=1.0):
    apu = APU()
    for addr, value in writes:
        apu.write(addr, value, 0)
    return apu.end_frame(int(CPU_HZ * seconds))


class ApuTest(unittest.TestCase):
    def test_pulse_pitch(self):
        # 440 Hz: timer = CPU / (16 * 440) - 1 = 253; duty 50 %, constant volume 15, length halted
        out = play([(0x4015, 0x01), (0x4000, 0xBF), (0x4002, 253), (0x4003, 0x08)])
        self.assertAlmostEqual(len(out), SAMPLE_RATE, delta=1)
        self.assertAlmostEqual(peak_frequency(out), 440, delta=2)

    def test_second_pulse_and_triangle_pitch(self):
        out = play([(0x4015, 0x02), (0x4004, 0xBF), (0x4006, 253), (0x4007, 0x08)])
        self.assertAlmostEqual(peak_frequency(out), 440, delta=2)
        # triangle: one octave lower for the same timer (32 steps instead of 16)
        out = play([(0x4015, 0x04), (0x4008, 0xFF), (0x400A, 253), (0x400B, 0x08)])
        self.assertAlmostEqual(peak_frequency(out), 220, delta=2)

    def test_length_counter_stops_the_note(self):
        # length index 0 = 10 half frames (about 83 ms at 120 half frames per second), not halted
        out = play([(0x4015, 0x01), (0x4000, 0x9F), (0x4002, 253), (0x4003, 0x00)], seconds=0.3)
        loud = np.abs(np.diff(out)) > 0.01
        last_edge = np.nonzero(loud)[0].max() / SAMPLE_RATE
        self.assertTrue(0.07 < last_edge < 0.1, last_edge)

    def test_disabled_channel_is_silent_and_status(self):
        apu = APU()
        apu.write(0x4015, 0x01, 0)
        apu.write(0x4003, 0x08, 0)
        self.assertEqual(apu.read_status(10), 0x01)
        apu.write(0x4015, 0x00, 20)
        self.assertEqual(apu.read_status(30), 0x00)
        out = apu.end_frame(60000)
        self.assertLess(np.abs(out[len(out) // 2:]).max(), 1e-3)          # (the start holds the filters' answer to the triangle's resting level)

    def test_channel_levels(self):
        """The player's volume of a channel (Sound > NES channels): half as loud at 50 %, silent at 0, the others unchanged."""
        def pulses(levels):
            apu = APU()
            apu.levels = levels
            for addr, value in [(0x4015, 0x03), (0x4000, 0xBF), (0x4002, 253), (0x4003, 0x08), (0x4004, 0xBF), (0x4006, 120), (0x4007, 0x08)]:
                apu.write(addr, value, 0)
            out = apu.end_frame(int(CPU_HZ * 0.5))
            spectrum = np.abs(np.fft.rfft(out * np.hanning(len(out))))
            at = lambda hz: spectrum[int(round(hz * len(out) / SAMPLE_RATE))]          # noqa: E731
            return at(CPU_HZ / (16 * 254)), at(CPU_HZ / (16 * 121))
        full = pulses((1.0, 1.0, 1.0, 1.0, 1.0))
        half = pulses((0.5, 1.0, 1.0, 1.0, 1.0))
        off = pulses((0.0, 1.0, 1.0, 1.0, 1.0))
        self.assertAlmostEqual(half[0] / full[0], 0.5, delta=0.1)
        self.assertLess(off[0], full[0] * 0.02)
        self.assertGreater(off[1], full[1] * 0.9)                         # (the other channel still heard)

    def test_noise_is_heard(self):
        out = play([(0x4015, 0x08), (0x400C, 0x3F), (0x400E, 0x04), (0x400F, 0x08)], seconds=0.2)
        self.assertGreater(np.std(out), 0.01)


if __name__ == "__main__":
    unittest.main()
