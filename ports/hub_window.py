"""A game in the hub's place: its window opens where the hub's is, as big (the hub hides while the game runs: hub/__main__.py), and the hub comes
back when it closes. Not started by the hub, the hub in the browser, or not on Windows: the game's own place and size.
Started by the hub, a game shows its window once its first picture is ready: until then the hub's loading screen goes on (hub/web/library.js playGame)."""
import os
import sys


def waits():
    """Is the game started by the hub, which shows a loading screen until its window does?"""
    return bool(os.environ.get("DQ_HUB_URL"))


def place():
    """(x, y, width, height, maximized) of the inside of the hub's window, in this process's pixels, or None."""
    if sys.platform != "win32" or not os.environ.get("DQ_HUB_URL"):
        return None
    import ctypes
    from ctypes import wintypes
    user32 = ctypes.WinDLL("user32")
    user32.FindWindowW.restype = wintypes.HWND
    hub = user32.FindWindowW(None, "DQ HUB")
    if not hub or not user32.IsWindowVisible(wintypes.HWND(hub)) or user32.IsIconic(wintypes.HWND(hub)):
        return None
    inside, corner = wintypes.RECT(), wintypes.POINT(0, 0)
    if not (user32.GetClientRect(wintypes.HWND(hub), ctypes.byref(inside)) and user32.ClientToScreen(wintypes.HWND(hub), ctypes.byref(corner))):
        return None
    return corner.x, corner.y, inside.right, inside.bottom, bool(user32.IsZoomed(wintypes.HWND(hub)))


def screen(screens, at):
    """The monitor (pyglet's `screens`) that holds the middle of the hub's window (`at`: place()), or None."""
    if at is None:
        return None
    x, y = at[0] + at[2] / 2, at[1] + at[3] / 2
    return next((s for s in screens if s.x <= x < s.x + s.width and s.y <= y < s.y + s.height), None)


def take(window, at, keep=False):
    """The game's window (pyglet) put where the hub's is (`at`: place()). A maximized one: on its monitor, at its own size (what it goes back to), to maximize
    once it shows. `keep`: at its own size, over the middle of the hub's. -> it is to be maximized"""
    if at is None:
        return False
    x, y, width, height, maximized = at
    if keep:
        window.set_location(x + (width - window.width) // 2, max(y if maximized else 0, y + (height - window.height) // 2))
        return False
    if not maximized:
        window.set_size(width, height)
        window.set_location(x, y)
        return False
    window.set_location(x + max(0, (width - window.width) // 2), y + max(0, (height - window.height) // 2))
    return True
