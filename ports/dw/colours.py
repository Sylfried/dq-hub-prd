"""Display settings on the NES's 64 colours (as in the dq456 port and the NES emulators): the palette, brightness, contrast and a
colour filter. They change the colour table the PPU's picture is made with, so they cost nothing per frame.

Palettes: "standard", a common measured palette of the NES's 2C02 (core/ppu.py); "ntsc", the colours computed from the NES's
composite video signal as a television decodes it (Bisqwit's NES palette generator: the PPU's square wave between two voltage levels
per colour, sampled 12 times per pixel, demodulated into YIQ, then RGB with the FCC matrix)."""

import math

import numpy as np

# Colour filters: a matrix applied to (red, green, blue), 0 to 1.
GRAY = np.array([[0.299, 0.587, 0.114]] * 3)
FILTERS = {
    "none": np.eye(3),
    "sepia": np.array([[0.393, 0.769, 0.189], [0.349, 0.686, 0.168], [0.272, 0.534, 0.131]]),
    "gray": GRAY,
    "vivid": 1.4 * np.eye(3) - 0.4 * GRAY,          # saturation x1.4
    "soft": 0.7 * np.eye(3) + 0.3 * GRAY,           # saturation x0.7
    "warm": np.diag([1.08, 1.0, 0.88]),
    "cool": np.diag([0.9, 1.0, 1.1]),
}


# Monochrome screens: the luminance in 4 shades of the Game Boy's green, or in a monitor's amber or green phosphor.
GAME_BOY = np.array([(15, 56, 15), (48, 98, 48), (139, 172, 15), (155, 188, 15)]) / 255
PHOSPHORS = {"amber": np.array([1.0, 0.69, 0.0]), "phosphor": np.array([0.2, 1.0, 0.3])}
MONOCHROME = ("game_boy", *PHOSPHORS)


def ntsc_palette(saturation=1.2, hue=0.0, gamma=1.8):
    """The 64 NES colours computed from the composite signal (Bisqwit's generator), (64, 3) uint8."""
    black, white = 0.518, 1.962
    levels = (0.350, 0.518, 0.962, 1.550, 1.094, 1.506, 1.962, 1.962)      # signal low (4), signal high (4), in volts
    table = []
    for pixel in range(64):
        colour, level = pixel & 0x0F, (pixel >> 4) & 3
        if colour > 13:
            level = 1
        low, high = levels[level + 4 * (colour == 0)], levels[level + 4 * (colour < 0x0D)]
        y = i = q = 0.0
        for p in range(12):                                # 12 samples per pixel
            spot = high if (colour + p + 8) % 12 < 6 else low
            v = (spot - black) / (white - black) / 12
            y += v
            i += v * math.cos(math.pi / 6 * (p + hue))
            q += v * math.sin(math.pi / 6 * (p + hue))
        i, q = i * saturation, q * saturation
        rgb = (y + 0.946882 * i + 0.623557 * q, y - 0.274788 * i - 0.635691 * q, y - 1.108545 * i + 1.709007 * q)
        table.append([0 if c <= 0 else min(255, round(255 * c ** (2.2 / gamma))) for c in rgb])
    return np.array(table, dtype=np.uint8)


def adjust(table, brightness=1.0, contrast=0.0, colours="none"):
    """The colour table (N, 3) uint8 with the settings: `brightness` a gamma (1 = the game's; more = brighter), `contrast` 0 (the
    game's) to 1 (twice the contrast around mid-gray), `colours` one of FILTERS or MONOCHROME."""
    rgb = table.astype(np.float64) / 255
    if colours in MONOCHROME:
        luma = rgb @ GRAY[0]
        rgb = GAME_BOY[np.minimum(3, (luma * 4).astype(int))] if colours == "game_boy" else luma[:, None] * PHOSPHORS[colours]
    rgb = rgb @ FILTERS.get(colours, FILTERS["none"]).T
    rgb = np.clip(rgb, 0, 1) ** (1 / brightness)
    rgb = 0.5 + (rgb - 0.5) * (1 + contrast)
    return (np.clip(rgb, 0, 1) * 255 + 0.5).astype(np.uint8)
