"""Screen edge of the game windows in the 16/9 window, kept while they stay open (no game, no window: pure logic, tested by tests/test_dq56_screens.py).

The game windows are laid out in the portrait column (450 x 800 interface units), as high as the window: every one at the same scale, in every menu. Close windows (less than GROUP_GAP units
apart) make a group, stuck to the bottom, the top or the middle of the screen: the edge a window that the player made larger or smaller grows from (menu_display._ui_custom).

Computed afresh at every frame, that edge depended on what the windows showed at that moment: a button hidden by the game, a window that closed, the message lowered or not. `Memory` keeps
the edge a window got when it appeared, and whether the windows are the game's menu (`root`: they are then at the side of the screen, menu_display._menu_side). Everything is computed afresh
once the screen has been without game windows for HOLD_FRAMES engine frames.
"""

GROUP_GAP = 60.0          # interface units: closer windows form one group (same screen edge)
HOLD_FRAMES = 12          # engine frames (0.4 s) without any game window before the layout is computed afresh


def mode_of_group(lo, hi):
    """Screen edge of a group of windows spanning lo..hi (interface units, 0 = middle of the column)."""
    c = (lo + hi) / 2.0
    return 'bottom' if c < -100 else 'top' if c > 100 else 'center'


def groups(intervals):
    """[(lo, hi)] -> merged groups [[lo, hi]] (windows closer than GROUP_GAP), sorted, and their screen edges."""
    gr = []
    for lo, hi in sorted(intervals):
        if gr and lo - gr[-1][1] < GROUP_GAP: gr[-1][1] = max(gr[-1][1], hi)
        else: gr.append([lo, hi])
    return gr, [mode_of_group(lo, hi) for lo, hi in gr]


def mode_in(groups_, modes, lo, hi):
    """Screen edge of the group that holds lo..hi ('bottom' when none does)."""
    i = next((j for j, g in enumerate(groups_) if g[0] - 1e-6 <= lo and hi <= g[1] + 1e-6), None)
    return modes[i] if i is not None else 'bottom'


class Memory:
    """The layout of the windows on the screen, kept while they stay open. `update` once per drawn frame."""

    def __init__(self):
        self.context = None; self._clear()

    def _clear(self):
        self.modes = {}; self.root = False; self.idle_since = None; self.message_raised = False

    def update(self, context, windows, frame, root=False):
        """windows: {key: (lo, hi)} of the windows shown (interface units); frame: engine frame number; root: the game's menu is among them (kept with what opens from it). -> {key: screen edge}."""
        if context != self.context: self.context = context; self._clear()
        if not windows:
            if self.idle_since is None: self.idle_since = frame
            elif frame - self.idle_since >= HOLD_FRAMES or frame < self.idle_since: self._clear(); self.idle_since = frame
            return {}
        self.idle_since = None; self.root = self.root or root
        gr, modes = groups(list(windows.values()))
        for key, (lo, hi) in windows.items():
            if key not in self.modes: self.modes[key] = mode_in(gr, modes, lo, hi)
        return {key: self.modes[key] for key in windows}

    def message_offset(self, shown, wanted):
        """Vertical offset of the field message window: `wanted` (lowered to the bottom of the screen, or 0 when a window takes the bottom). Once it had to stay up, it stays up
        until it closes (it came down again, then went up, at every window of a shop or a menu that came and went)."""
        if not shown: self.message_raised = False; return 0.0
        if wanted == 0.0: self.message_raised = True
        return 0.0 if self.message_raised else wanted
