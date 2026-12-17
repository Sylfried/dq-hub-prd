"""Sound output: the APU's samples go to a ring buffer that the sound card's callback (sounddevice, PortAudio) reads.

The game runs at the screen's pace (pacing.py), which drifts from the sound card's clock: each frame's samples are stretched or
squeezed a little (at most 0.5%, unheard) to keep the buffer near TARGET frames of sound, so the sound never runs dry and lags little
behind the picture, without the picture jerking. Only beyond EMPTY or FULL (the computer too slow for a moment) does the window run
one frame more or less.
"""

import threading

import numpy as np

from .core.apu import SAMPLE_RATE

SAMPLES_PER_FRAME = SAMPLE_RATE / 60.0988
TARGET = 2.5 * SAMPLES_PER_FRAME         # the buffer kept near this
STRETCH = 0.005                          # at most 0.5% longer or shorter
EMPTY = int(0.5 * SAMPLES_PER_FRAME)     # below: the window runs one more frame
FULL = int(6 * SAMPLES_PER_FRAME)        # above: one frame less (with the accelerator: the oldest samples are dropped)
HIGH = int(4 * SAMPLES_PER_FRAME)        # with the accelerator: the newest samples kept
GAIN = 2.0                               # the mixer's output peaks near 0.25 in this game's music


class Ring:
    """Samples (int16) written by the game's thread, read by the sound card's thread."""

    def __init__(self, capacity=SAMPLE_RATE):
        self.data = np.zeros(capacity, dtype=np.int16)
        self.start = 0          # index of the oldest sample
        self.count = 0
        self.lock = threading.Lock()

    def push(self, samples):
        with self.lock:
            capacity = len(self.data)
            samples = samples[-capacity:]
            overflow = self.count + len(samples) - capacity
            if overflow > 0:                                   # full: the oldest samples go
                self.start = (self.start + overflow) % capacity
                self.count -= overflow
            end = (self.start + self.count) % capacity
            first = min(len(samples), capacity - end)
            self.data[end:end + first] = samples[:first]
            self.data[:len(samples) - first] = samples[first:]
            self.count += len(samples)

    def pull(self, out):
        """Fill `out` (int16 array); what the buffer lacks is silence."""
        with self.lock:
            n = min(len(out), self.count)
            capacity = len(self.data)
            first = min(n, capacity - self.start)
            out[:first] = self.data[self.start:self.start + first]
            out[first:n] = self.data[:n - first]
            out[n:] = 0
            self.start = (self.start + n) % capacity
            self.count -= n
        return n

    def keep_newest(self, n):
        with self.lock:
            if self.count > n:
                capacity = len(self.data)
                self.start = (self.start + self.count - n) % capacity
                self.count = n

    def __len__(self):
        return self.count


def to_pcm(samples, gain=GAIN):
    return (np.clip(samples * gain, -1.0, 1.0) * 32767).astype(np.int16)


def stretch(level):
    """How much longer to make the next frame's sound with `level` samples in the buffer: 1 + at most 0.5%."""
    return 1 + STRETCH * max(-1.0, min(1.0, (TARGET - level) / TARGET))


class Stretcher:
    """Resamples each frame's samples to the length asked (linear interpolation), the fractions of samples carried over."""

    def __init__(self):
        self.carry = 0.0

    def __call__(self, samples, factor):
        exact = len(samples) * factor + self.carry
        count = int(exact)
        self.carry = exact - count
        if count == len(samples) or len(samples) < 2:
            return samples
        return np.interp(np.linspace(0, len(samples) - 1, count), np.arange(len(samples)), samples)


def chime(full):
    """The port's own chime when an achievement's card shows: with points, four notes rising, a
    pulse wave; without (done again, or a cheat), two softer notes, a triangle wave. Samples at the APU's rate, mixed into
    the game's sound."""
    notes = ((1046.5, 0.06), (1318.5, 0.06), (1568.0, 0.06), (2093.0, 0.24)) if full else ((784.0, 0.08), (1046.5, 0.22))
    out = []
    for f, d in notes:
        t = np.arange(int(SAMPLE_RATE * d)) / SAMPLE_RATE
        phase = (t * f) % 1.0
        wave = np.where(phase < 0.25, 1.0, -1.0) if full else 2 * np.abs(2 * phase - 1) - 1
        out.append(wave * np.exp(-t * (7 if d > 0.1 else 16)) * (0.06 if full else 0.08))
    return np.concatenate(out)


class Output:
    def __init__(self):
        import sounddevice
        self.ring = Ring()
        self.extra = None                       # a chime of the port, mixed into the next frames' sound
        self.volume = 1.0
        self.stretcher = Stretcher()
        self.stream = sounddevice.OutputStream(samplerate=SAMPLE_RATE, channels=1, dtype="int16", latency="low", callback=self._callback)
        self.stream.start()

    def _callback(self, outdata, frames, time, status):
        self.ring.pull(outdata[:, 0])

    def chime(self, samples):
        self.extra = samples

    def push(self, samples, factor=1.0):
        extra = self.extra
        if extra is not None:
            n = min(len(samples), len(extra))
            samples = samples.copy()
            samples[:n] += extra[:n]
            self.extra = extra[n:] if n < len(extra) else None
        self.ring.push(to_pcm(self.stretcher(samples, factor), GAIN * self.volume))

    def buffered(self):
        return len(self.ring)

    def keep_newest(self, n):
        self.ring.keep_newest(n)

    def close(self):
        try:
            self.stream.stop()
            self.stream.close()
        except Exception:
            pass


def open_output():
    """The sound card's output, or None (no sound card, or the module is missing): the game then runs without sound."""
    try:
        return Output()
    except Exception as error:
        print(f"No sound: {error}")
        return None
