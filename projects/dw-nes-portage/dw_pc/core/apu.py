"""NES audio processing unit (2A03): two pulse channels, triangle, noise, frame counter, mixer and the console's output filters.

Register writes are applied at their CPU cycle; between two events (a write, a clock of the frame counter) every channel keeps its
settings, so its samples are computed in one go with numpy. Each sample is the mean level of the channel over its 1/48000 s (not its
level at one instant: the steps of a square wave faster than the samples would fold back as false tones, which the console's analog
output never makes). `end_frame` returns the frame's samples (float, about -1 to 1).
The DMC channel is not emulated (Dragon Warrior never starts it: its $4015 writes leave bit 4 off); its volume setting is kept for
the ports to come.
"""

import math

import numpy as np

CPU_HZ = 1789773.0
SAMPLE_RATE = 48000

LENGTHS = (10, 254, 20, 2, 40, 4, 80, 6, 160, 8, 60, 10, 14, 12, 26, 14, 12, 16, 24, 18, 48, 20, 96, 22, 192, 24, 72, 26, 16, 28, 32, 30)
DUTIES = np.array([[0, 1, 0, 0, 0, 0, 0, 0], [0, 1, 1, 0, 0, 0, 0, 0], [0, 1, 1, 1, 1, 0, 0, 0], [1, 0, 0, 1, 1, 1, 1, 1]], dtype=np.int32)
TRIANGLE = np.array(list(range(15, -1, -1)) + list(range(16)), dtype=np.int32)
NOISE_PERIODS = (4, 8, 16, 32, 64, 96, 128, 160, 202, 254, 380, 508, 762, 1016, 2034, 4068)

# Mixer (the usual approximation of the console's resistor network) of pulse1 + pulse2, and of 3 * triangle + 2 * noise.


def _pulse_mix(n):
    return np.where(n > 0, 95.52 / (8128.0 / np.maximum(n, 1e-9) + 100.0), 0.0)


def _tnd_mix(n):
    return np.where(n > 0, 163.67 / (24329.0 / np.maximum(n, 1e-9) + 100.0), 0.0)


def _average(sequence, cumulative, start, width):
    """The mean level of a channel's repeating `sequence` of levels (one per step, `cumulative` its running sum from 0) between the
    steps `start` and `start + width` (float arrays): each sample is the mean of what the channel output during it, as the console's
    analog output smooths it, rather than its level at one instant (whose changes faster than the samples fold back as false tones)."""
    length = len(sequence)

    def integral(p):
        whole = np.floor(p)
        i = whole.astype(np.int64)
        return (i // length) * cumulative[-1] + cumulative[i % length] + (p - whole) * sequence[i % length]
    return (integral(start + width) - integral(start)) / width

# Frame counter: CPU cycles of its steps (quarter frames: envelopes, triangle's linear counter; half frames: also lengths, sweeps).
FRAME_STEPS = {0: (7457, 14913, 22371, 29829), 1: (7457, 14913, 22371, 29829, 37281)}
FRAME_LENGTH = {0: 29830, 1: 37282}
HALF_STEPS = {0: (1, 3), 1: (1, 4)}
SKIPPED_STEP = {0: None, 1: 3}           # the 5-step mode does nothing at its fourth step


def _noise_sequence(short):
    """Output bit (1 = sound) of the noise generator's successive states, from the power-on state, until it repeats."""
    tap = 6 if short else 1
    reg, out = 1, []
    while True:
        out.append((reg & 1) ^ 1)
        feedback = (reg ^ (reg >> tap)) & 1
        reg = (reg >> 1) | (feedback << 14)
        if reg == 1:
            return np.array(out, dtype=np.int32)


NOISE_SEQUENCES = (_noise_sequence(False), _noise_sequence(True))
DUTY_SUMS = [np.concatenate(([0], np.cumsum(d))) for d in DUTIES]
TRIANGLE_SUM = np.concatenate(([0], np.cumsum(TRIANGLE)))
NOISE_SUMS = [np.concatenate(([0], np.cumsum(n))) for n in NOISE_SEQUENCES]


def _plain(obj):
    """The plain values (numbers, flags) of an object, and those of its envelope: what a savestate keeps of a channel."""
    state = {name: value for name, value in vars(obj).items() if isinstance(value, (bool, int, float))}
    if hasattr(obj, "envelope"):
        state["envelope"] = _plain(obj.envelope)
    return state


def _restore(obj, state):
    for name, value in state.items():
        if name == "envelope":
            _restore(obj.envelope, value)
        else:
            setattr(obj, name, value)


class Envelope:
    def __init__(self):
        self.start = False
        self.divider = self.decay = 0
        self.period = 0          # also the constant volume
        self.loop = self.constant = False

    def write(self, value):
        self.loop = bool(value & 0x20)
        self.constant = bool(value & 0x10)
        self.period = value & 0x0F

    def clock(self):
        if self.start:
            self.start = False
            self.decay, self.divider = 15, self.period
        elif self.divider == 0:
            self.divider = self.period
            if self.decay:
                self.decay -= 1
            elif self.loop:
                self.decay = 15
        else:
            self.divider -= 1

    @property
    def volume(self):
        return self.period if self.constant else self.decay


class Pulse:
    def __init__(self, ones_complement):
        self.ones_complement = ones_complement     # pulse 1 negates its sweep with one's complement
        self.envelope = Envelope()
        self.enabled = False
        self.duty = self.timer = self.length = 0
        self.phase = 0.0
        self.sweep_enabled = self.sweep_negate = self.sweep_reload = False
        self.sweep_period = self.sweep_shift = self.sweep_divider = 0

    def write(self, reg, value):
        if reg == 0:
            self.duty = value >> 6
            self.envelope.write(value)
        elif reg == 1:
            self.sweep_enabled = bool(value & 0x80)
            self.sweep_period = (value >> 4) & 7
            self.sweep_negate = bool(value & 0x08)
            self.sweep_shift = value & 7
            self.sweep_reload = True
        elif reg == 2:
            self.timer = (self.timer & 0x700) | value
        else:
            self.timer = (self.timer & 0xFF) | ((value & 7) << 8)
            if self.enabled:
                self.length = LENGTHS[value >> 3]
            self.envelope.start = True
            self.phase = 0.0

    def _target(self):
        delta = self.timer >> self.sweep_shift
        if self.sweep_negate:
            return self.timer - delta - (1 if self.ones_complement else 0)
        return self.timer + delta

    def muted(self):
        return self.timer < 8 or self._target() > 0x7FF

    def clock_half(self):
        if self.length and not self.envelope.loop:
            self.length -= 1
        if self.sweep_divider == 0 and self.sweep_enabled and self.sweep_shift and not self.muted():
            self.timer = max(0, self._target())
        if self.sweep_divider == 0 or self.sweep_reload:
            self.sweep_divider = self.sweep_period
            self.sweep_reload = False
        else:
            self.sweep_divider -= 1

    def samples(self, offsets, width):
        volume = self.envelope.volume
        if not self.length or not volume or self.muted():
            return 0
        rate = 1.0 / (2.0 * (self.timer + 1))
        return _average(DUTIES[self.duty], DUTY_SUMS[self.duty], self.phase + offsets * rate, width * rate) * volume

    def advance(self, cycles):
        self.phase = (self.phase + cycles / (2.0 * (self.timer + 1))) % 8.0


class Triangle:
    def __init__(self):
        self.enabled = False
        self.timer = self.length = 0
        self.control = False
        self.linear = self.linear_reload_value = 0
        self.linear_reload = False
        self.phase = 0.0

    def write(self, reg, value):
        if reg == 0:
            self.control = bool(value & 0x80)
            self.linear_reload_value = value & 0x7F
        elif reg == 2:
            self.timer = (self.timer & 0x700) | value
        elif reg == 3:
            self.timer = (self.timer & 0xFF) | ((value & 7) << 8)
            if self.enabled:
                self.length = LENGTHS[value >> 3]
            self.linear_reload = True

    def clock_quarter(self):
        if self.linear_reload:
            self.linear = self.linear_reload_value
        elif self.linear:
            self.linear -= 1
        if not self.control:
            self.linear_reload = False

    def clock_half(self):
        if self.length and not self.control:
            self.length -= 1

    def running(self):
        return self.length and self.linear and self.timer >= 2      # (below 2 the real output is ultrasonic: held instead)

    def samples(self, offsets, width):
        if not self.running():
            return TRIANGLE[int(self.phase) & 31]                       # the sequencer stops: its level is held
        rate = 1.0 / (self.timer + 1.0)
        return _average(TRIANGLE, TRIANGLE_SUM, self.phase + offsets * rate, width * rate)

    def advance(self, cycles):
        if self.running():
            self.phase = (self.phase + cycles / (self.timer + 1.0)) % 32.0


class Noise:
    def __init__(self):
        self.envelope = Envelope()
        self.enabled = False
        self.length = 0
        self.short = 0
        self.period = NOISE_PERIODS[0]
        self.position = 0.0

    def write(self, reg, value):
        if reg == 0:
            self.envelope.write(value)
        elif reg == 2:
            self.short = (value >> 7) & 1
            self.period = NOISE_PERIODS[value & 0x0F]
        elif reg == 3:
            if self.enabled:
                self.length = LENGTHS[value >> 3]
            self.envelope.start = True

    def clock_half(self):
        if self.length and not self.envelope.loop:
            self.length -= 1

    def samples(self, offsets, width):
        volume = self.envelope.volume
        if not self.length or not volume:
            return 0
        rate = 1.0 / self.period
        return _average(NOISE_SEQUENCES[self.short], NOISE_SUMS[self.short], self.position + offsets * rate, width * rate) * volume

    def advance(self, cycles):
        self.position = (self.position + cycles / self.period) % len(NOISE_SEQUENCES[self.short])


class OutputFilters:
    """The console's output stage: two high-pass filters (90 Hz, 440 Hz) and a low-pass filter (14 kHz), first order."""

    def __init__(self, rate=SAMPLE_RATE):
        def rc(cutoff):
            return 1.0 / (2 * math.pi * cutoff)
        dt = 1.0 / rate
        self.hp90 = rc(90) / (rc(90) + dt)
        self.hp440 = rc(440) / (rc(440) + dt)
        self.lp14k = dt / (rc(14000) + dt)
        self.state = [0.0] * 5        # previous input and output of each high-pass, previous low-pass output

    def run(self, samples):
        a90, a440, b14 = self.hp90, self.hp440, self.lp14k
        x90, y90, y440, x440, y14 = self.state
        out = np.empty(len(samples))
        for i, x in enumerate(samples.tolist()):
            y90 = a90 * (y90 + x - x90)
            x90 = x
            y440_new = a440 * (y440 + y90 - x440)
            x440, y440 = y90, y440_new
            y14 += b14 * (y440 - y14)
            out[i] = y14
        self.state = [x90, y90, y440, x440, y14]
        return out


class APU:
    def __init__(self, rate=SAMPLE_RATE):
        self.rate = rate
        self.cycles_per_sample = CPU_HZ / rate
        self.pulse1, self.pulse2 = Pulse(True), Pulse(False)
        self.triangle, self.noise = Triangle(), Noise()
        self.channels = (self.pulse1, self.pulse2, self.triangle, self.noise)
        self.time = 0.0                  # CPU cycle up to which the samples are computed
        self.next_sample = 0.0           # CPU cycle of the next sample
        self.chunks = []
        self.frame_mode = 0
        self.frame_start = 0.0
        self.frame_step = 0
        self.irq_inhibit = False         # $4017 bit 6: no frame interrupt
        self.irq_flag = False            # the frame interrupt's flag (4-step mode, at its last step): read in $4015 bit 6, which clears it
        self.filters = OutputFilters(rate)
        self.quiet = False               # no samples wanted for now (sound off, or a frame the accelerator does not play): not computed
        self.levels = (1.0, 1.0, 1.0, 1.0, 1.0)  # the player's volume of each channel (pulse 1, pulse 2, triangle, noise, DMC), 0 to 1: settings, not the console's state

    # --- savestates ---

    def state(self):
        state = {name: _plain(channel) for name, channel in zip(("pulse1", "pulse2", "triangle", "noise"), self.channels)}
        state.update(time=self.time, next_sample=self.next_sample, frame_mode=self.frame_mode, frame_start=self.frame_start,
                     frame_step=self.frame_step, filters=list(self.filters.state), irq_inhibit=self.irq_inhibit, irq_flag=self.irq_flag)
        return state

    def set_state(self, state):
        for name, channel in zip(("pulse1", "pulse2", "triangle", "noise"), self.channels):
            _restore(channel, state[name])
        for name in ("time", "next_sample", "frame_mode", "frame_start", "frame_step"):
            setattr(self, name, state[name])
        self.irq_inhibit, self.irq_flag = state.get("irq_inhibit", False), state.get("irq_flag", False)
        self.filters.state = list(state["filters"])
        self.chunks = []

    # --- the game's side ---

    def write(self, addr, value, cycle):
        self._advance_to(cycle)
        if addr < 0x4008:
            (self.pulse1 if addr < 0x4004 else self.pulse2).write(addr & 3, value)
        elif addr < 0x400C:
            self.triangle.write(addr & 3, value)
        elif addr < 0x4010:
            self.noise.write(addr & 3, value)
        elif addr == 0x4015:
            for bit, channel in enumerate(self.channels):
                channel.enabled = bool(value & (1 << bit))
                if not channel.enabled:
                    channel.length = 0
        elif addr == 0x4017:
            self.frame_mode = value >> 7
            self.irq_inhibit = bool(value & 0x40)
            if self.irq_inhibit:
                self.irq_flag = False
            self.frame_start = float(cycle)
            self.frame_step = 0
            if self.frame_mode:
                self._clock(quarter=True, half=True)

    def read_status(self, cycle):
        self._advance_to(cycle)
        status = sum(1 << bit for bit, channel in enumerate(self.channels) if channel.length) | (0x40 if self.irq_flag else 0)
        self.irq_flag = False
        return status

    def irq_due(self, cycle):
        """The frame interrupt: True when its flag is set at `cycle`, else the cycle it will be set at; None when there is none
        (5-step mode, or inhibited)."""
        if self.frame_mode or self.irq_inhibit:
            return None
        self._advance_to(cycle)
        if self.irq_flag:
            return True
        return math.ceil(self.frame_start + FRAME_STEPS[0][-1])

    def end_frame(self, cycle):
        """The samples computed since the previous call, up to `cycle`, filtered: float array."""
        self._advance_to(cycle)
        raw = np.concatenate(self.chunks) if self.chunks else np.zeros(0)
        self.chunks = []
        return self.filters.run(raw)

    def skip_frame(self, cycle):
        """Like end_frame, without keeping the samples (sound off)."""
        self._advance_to(cycle)
        self.chunks = []

    # --- time ---

    def _advance_to(self, cycle):
        steps = FRAME_STEPS[self.frame_mode]
        while True:
            event = self.frame_start + steps[self.frame_step]
            if event > cycle:
                break
            self._render(event)
            step = self.frame_step
            if step != SKIPPED_STEP[self.frame_mode]:
                self._clock(quarter=True, half=step in HALF_STEPS[self.frame_mode])
            if step == 3 and not self.frame_mode and not self.irq_inhibit:
                self.irq_flag = True
            self.frame_step += 1
            if self.frame_step == len(steps):
                self.frame_step = 0
                self.frame_start += FRAME_LENGTH[self.frame_mode]
        self._render(cycle)

    def _clock(self, quarter, half):
        if quarter:
            self.pulse1.envelope.clock()
            self.pulse2.envelope.clock()
            self.noise.envelope.clock()
            self.triangle.clock_quarter()
        if half:
            for channel in self.channels:
                channel.clock_half()

    def _render(self, cycle):
        if cycle <= self.time:
            return
        count = math.ceil((cycle - self.next_sample) / self.cycles_per_sample) if cycle > self.next_sample else 0
        if count > 0 and self.quiet:
            self.next_sample += count * self.cycles_per_sample     # (no samples wanted: the channels only go on)
        elif count > 0:
            offsets = self.next_sample - self.time + np.arange(count) * self.cycles_per_sample
            width = self.cycles_per_sample
            l1, l2, lt, ln = self.levels[:4]                        # (each channel's level scaled before the mixer, as a quieter channel of the console)
            pulses = np.broadcast_to(l1 * self.pulse1.samples(offsets, width) + l2 * self.pulse2.samples(offsets, width), (count,))
            tnd = np.broadcast_to(3 * lt * self.triangle.samples(offsets, width) + 2 * ln * self.noise.samples(offsets, width), (count,))
            self.chunks.append(_pulse_mix(pulses) + _tnd_mix(tnd))
            self.next_sample += count * self.cycles_per_sample
        elapsed = cycle - self.time
        for channel in self.channels:
            channel.advance(elapsed)
        self.time = float(cycle)
