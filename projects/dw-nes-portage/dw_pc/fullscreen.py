"""Full screen on Windows: the window one pixel row taller than its monitor, so that the system's overlays (screenshot tool, volume,
notifications) can still open over the game.

pyglet's full screen is a borderless window at the desktop resolution (the monitor's display mode does not change). A window that
covers its monitor exactly is shown by Windows without the window manager (direct flip): what comes on top of it flashes black or
does not open. One more row, above the monitor (off screen), and it stays an ordinary window. The game's view (pyglet's child window
that carries OpenGL) gets the row too; pyglet keeps the monitor's size as the drawing size, and the drawing starts from the bottom, so
it fills exactly the visible part. (The approach of the dq456 port, used on Windows there.) Nothing is done on other systems.

The full screen is on the monitor where the window is (not always the main one; the dq456 port's rule):
the one holding its middle, else the one it overlaps most (`screen_of`).
"""

import sys

SWP_QUIET = 0x0004 | 0x0010 | 0x0200          # SWP_NOZORDER | SWP_NOACTIVATE | SWP_NOOWNERZORDER


def row_above_screen(window):
    """After going full screen: the window gets one more row above its monitor. -> True if done."""
    window._row_above = False
    if sys.platform != "win32" or not window.fullscreen:
        return False
    try:
        import ctypes
        hwnd, view = getattr(window, "_hwnd", None), getattr(window, "_view_hwnd", None)
        if not (hwnd and view):
            return False
        screen = window.screen
        window._row_above = True                  # (before resizing: the resize puts the view back at the monitor's size, see keep_row_above)
        if not ctypes.windll.user32.SetWindowPos(ctypes.c_void_p(hwnd), None, int(screen.x), int(screen.y) - 1,
                                                 int(screen.width), int(screen.height) + 1, SWP_QUIET):
            window._row_above = False
            return False
        return keep_row_above(window)
    except Exception as error:
        window._row_above = False
        print(f"Full screen window left at the size of the monitor ({error!r})", flush=True)
        return False


def keep_row_above(window):
    """After every resize in full screen: pyglet puts its view back at the monitor's size; it gets its row again. -> True if so."""
    if not getattr(window, "_row_above", False) or not window.fullscreen or sys.platform != "win32":
        return False
    try:
        import ctypes
        view, screen = getattr(window, "_view_hwnd", None), window.screen
        return bool(view) and bool(ctypes.windll.user32.SetWindowPos(ctypes.c_void_p(view), None, 0, 0, int(screen.width),
                                                                     int(screen.height) + 1, SWP_QUIET))
    except Exception as error:
        print(f"Full screen view not resized ({error!r})", flush=True)
        return False


def screen_of(window):
    """The monitor (pyglet Screen) the window is on: the one holding its middle, else the one it overlaps most, else pyglet's."""
    try:
        (x, y), (w, h) = window.get_location(), window.get_size()
        screens = list(window.display.get_screens())
    except Exception:
        return window.screen
    cx, cy = x + w / 2, y + h / 2
    for screen in screens:
        if screen.x <= cx < screen.x + screen.width and screen.y <= cy < screen.y + screen.height:
            return screen

    def overlap(screen):
        return max(0, min(x + w, screen.x + screen.width) - max(x, screen.x)) * max(0, min(y + h, screen.y + screen.height) - max(y, screen.y))
    best = max(screens, key=overlap, default=None)
    return best if best is not None and overlap(best) > 0 else window.screen


def place_on_screen(window, place):
    """The window put back where it was (`place`: [x, y] of its last session), when that is still on a monitor."""
    if not (isinstance(place, list) and len(place) == 2):
        return False
    try:
        x, y = place
        w, h = window.get_size()
        if not any(s.x <= x + w / 2 < s.x + s.width and s.y <= y + h / 2 < s.y + s.height for s in window.display.get_screens()):
            return False
        window.set_location(int(x), int(y))
        return True
    except Exception:
        return False
