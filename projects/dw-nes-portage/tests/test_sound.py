"""Ring buffer between the game and the sound card (no sound card needed)."""

import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dw_pc import sound  # noqa: E402


class RingTest(unittest.TestCase):
    def test_order_wrap_and_silence(self):
        ring = sound.Ring(capacity=8)
        ring.push(np.arange(1, 6, dtype=np.int16))
        out = np.empty(3, dtype=np.int16)
        self.assertEqual(ring.pull(out), 3)
        self.assertEqual(out.tolist(), [1, 2, 3])
        ring.push(np.arange(6, 11, dtype=np.int16))            # wraps around the end of the buffer
        out = np.empty(10, dtype=np.int16)
        self.assertEqual(ring.pull(out), 7)
        self.assertEqual(out.tolist(), [4, 5, 6, 7, 8, 9, 10, 0, 0, 0])   # what is missing is silence

    def test_overflow_keeps_the_newest(self):
        ring = sound.Ring(capacity=4)
        ring.push(np.arange(1, 7, dtype=np.int16))
        ring.keep_newest(3)
        out = np.empty(4, dtype=np.int16)
        ring.pull(out)
        self.assertEqual(out.tolist(), [4, 5, 6, 0])

    def test_pcm_clips(self):
        self.assertEqual(sound.to_pcm(np.array([0.0, 1.0, -1.0]), gain=2.0).tolist(), [0, 32767, -32767])


if __name__ == "__main__":
    unittest.main()
