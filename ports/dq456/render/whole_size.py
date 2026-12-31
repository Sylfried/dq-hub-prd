"""The sizes of "Pixel perfect": a pixel of the game a whole number of the screen's, whatever the camera does; the battle's monsters brought to such a size, their pieces then drawn at the screen's
own definition: turned or moved by less than a pixel, each of their pixels stays a clean square of one size."""
import numpy as np

UNIT = 20.0                                          # pixels of the monsters' pictures a unit of the battle (the three games)
GROUND = (0.0, 3.5625, -29.859375, 1.0)              # where the monsters stand (the three games): the point that stays in place, whatever the scale
REST = (0.0, 4.75, -39.8125)                         # where a battle's camera comes to rest after its opening zoom (the three games)


class WholeSize:
    """How many pixels of the screen a pixel of the game's pictures takes: a whole number, the nearest one, while the camera keeps its distance; its zooms followed as they go, never by steps."""
    real = None; still = 0

    def at(self, real, rest=None):
        """`real`: its size for the camera, now; `rest`: the one its zoom ends at, when it is known."""
        if real < 1: self.real = None; return real          # (smaller than a pixel of the screen: as it is)
        if self.real is None or abs(real / self.real - 1) > 0.25: self.k = max(1, round(rest or real)); self.f = self.k / (rest or real)          # (the first picture, or another one)
        self.still = self.still + 1 if self.real is not None and abs(real / self.real - 1) < 1e-4 else 0
        if self.still > 6:          # (come to rest: gently brought to the nearest whole number)
            if abs(real - self.k) > 0.6: self.k = max(1, round(real))
            self.f += (self.k / real - self.f) * 0.2
        self.real = real; k = self.f * real
        return float(round(k)) if abs(k - round(k)) < 0.01 else k


def whole_scale(M, size, whole):
    """The battle's matrix M brought to the scale at which a pixel of the monsters is `whole`'s (WholeSize) of the scene of `size` (W, H), around the point where they stand."""
    W, H = size; c = M @ np.array(GROUND)
    x, y = (c[0] / c[3] * 0.5 + 0.5) * W, (c[1] / c[3] * 0.5 + 0.5) * H
    real = float(np.linalg.norm(M[0, :3])) * W / 2 / c[3] / UNIT; f = whole.at(real, real * c[3] / float(M[3, :3] @ (np.array(GROUND[:3]) - REST))) / real
    S = np.diag([f, f, 1.0, 1.0]); S[0, 3] = 2 * (round(x) + (W / 2 - x) * f) / W - 1; S[1, 3] = 2 * (round(y) + (H / 2 - y) * f) / H - 1
    return S @ M
