"""Frame pacing: how many NES frames each refresh of the screen runs, so that the picture moves as evenly as on a NES.

The window draws once per refresh of the screen (vsync) and runs the frames owed before each drawing. A NES makes 60.0988 frames per
second; screens refresh 60 times per second (or 59.94, 120, 144...). Counting the time between two refreshes, its small irregularity
makes some refreshes run 0 frames and the next one 2: the picture jerks while it scrolls. So when the screen refreshes a whole number
of times per NES frame (within 2%: 60 Hz, one frame per refresh; 120 Hz, one every two), the frames follow the refreshes exactly: the
game runs at the screen's pace (at 60 Hz, 0.16% slower than a NES: unseen, and the sound is stretched by as much, see sound.py).
Otherwise (75 Hz, 144 Hz...), the refresh period, measured over the last two seconds, gives the frames owed (some refreshes then show
a frame twice: those screens cannot do better without a variable refresh rate).
"""

from collections import deque

NES_FPS = 39375000 / 655171           # NTSC: 60.0988 frames per second
LOCK, UNLOCK = 0.02, 0.05             # a screen within 2% of a whole number of refreshes per NES frame follows them (until 5%)
MEASURED = 120                        # refreshes over which the period is measured
LATE = 0.1                            # a refresh later than this (the window moved, the computer busy) is not measured


class Pacer:
    def __init__(self):
        self.periods = deque(maxlen=MEASURED)
        self.owed = 0.0
        self.locked = None               # refreshes per NES frame the frames follow

    def period(self):
        """The screen's refresh period (seconds): the mean of the measured ones, without the shortest and longest fifths; None
        while it is not measured yet."""
        if len(self.periods) < 10:
            return None
        ordered = sorted(self.periods)
        cut = len(ordered) // 5
        middle = ordered[cut:len(ordered) - cut]
        return sum(middle) / len(middle)

    def refreshes_per_frame(self):
        """Refreshes per NES frame when the screen follows the NES (1 at 60 Hz, 2 at 120 Hz), else None."""
        period = self.period()
        if not period:
            return None
        count = round(1 / (period * NES_FPS))
        error = abs(period * NES_FPS * count - 1) if count >= 1 else 1.0
        if error < LOCK or (count == self.locked and error < UNLOCK):
            self.locked = count
        else:
            self.locked = None
        return self.locked

    def frames(self, dt, speed=1):
        """The NES frames to run before this refresh (`dt`: seconds since the last one; `speed`: the accelerator)."""
        if 0 < dt < LATE:
            self.periods.append(dt)
        count = self.refreshes_per_frame()
        if count:
            step = 1 / count
        else:
            period = self.period()
            step = (period if period else min(dt, LATE)) * NES_FPS
        self.owed += step * speed
        frames = int(self.owed + 1e-9)
        self.owed -= frames
        return frames

    def reset(self):
        self.owed = 0.0
