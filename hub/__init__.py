"""The hub of the Dragon Quest Project: a local page in a window (python -m hub). (Its window's place: here, for both
hub/__main__.py's window and hub/server.py's.)"""
import os

__version__ = "0.2.0"

# The loading screens' slime (Sylfried, 2026-12-17): a game drawn among those whose slimes are made, then one of its slime family as often as
# the game puts it in its random encounters (the slots of its encounter tables; one never met there: once); each one can show, one per start of
# the hub; a game without animations (Dragon Warrior, Dragon Quest) its slimes still. {game: {monster: (the monster whose animation it moves
# with, its weight)}}: the games' own numbers (hub/gallery.py slime draws them).
SLIMES = {"mobile/dq4": {0: (0, 16), 9: (9, 10), 12: (12, 8), 68: (0, 11), 70: (12, 7), 82: (9, 5), 107: (107, 1), 124: (107, 2), 140: (107, 6),
                         182: (0, 8), 187: (12, 2)},
          "mobile/dq5": {222: (222, 14), 9: (9, 6), 30: (30, 3), 38: (38, 10), 45: (222, 13), 71: (38, 5), 75: (9, 9), 103: (30, 6), 107: (107, 2),
                         148: (107, 2), 162: (107, 2)},
          "mobile/dq6": {15: (15, 18), 1: (1, 8), 14: (14, 10), 21: (15, 4), 23: (23, 6), 47: (47, 1), 69: (15, 17), 84: (23, 8), 92: (92, 4),
                         95: (1, 5), 106: (106, 8), 112: (47, 6), 122: (1, 2), 133: (106, 1), 137: (14, 6), 151: (106, 2), 181: (92, 4)},
          "nes/dq1": {0: (0, 15), 1: (1, 35), 16: (16, 3)}, "famicom/dq1": {0: (0, 15), 1: (1, 35), 16: (16, 3)}}


def slime_file(game, n):
    """The name of a slime's picture in data/cache/gallery (DQ IV-VI's without their platform, as they were first kept)."""
    return f"slime-{game.removeprefix('mobile/').replace('/', '-')}-{n}.png"


def pick_slime(folder):
    """One of the slimes made (`folder`: data/cache/gallery, slime_file) drawn as SLIMES says: its path, or None."""
    import random
    names = set(os.listdir(folder)) if os.path.isdir(folder) else set()
    made = {g: [n for n in family if slime_file(g, n) in names] for g, family in SLIMES.items()}
    made = {g: ns for g, ns in made.items() if ns}
    if not made:
        return None
    game = random.choice(sorted(made))
    n = random.choices(made[game], [SLIMES[game][k][1] for k in made[game]])[0]
    return os.path.join(folder, slime_file(game, n))


# The hub's window maximized on the screen of its console (Sylfried, 2026-11-30), not the one of the mouse: the classic
# console's window, or Windows Terminal's (the console's window there is a hidden stand-in owned by it).
def console_area():
    """The work area (left, top, right, bottom) of the screen the hub's console is on, in this process's coordinates; None
    elsewhere than on Windows, or without a console."""
    if os.name != "nt":
        return None
    try:
        import ctypes
        from ctypes import wintypes

        class MonitorInfo(ctypes.Structure):
            _fields_ = [("size", wintypes.DWORD), ("monitor", wintypes.RECT), ("work", wintypes.RECT), ("flags", wintypes.DWORD)]
        user32, kernel32 = ctypes.windll.user32, ctypes.windll.kernel32
        kernel32.GetConsoleWindow.restype = wintypes.HWND
        user32.GetAncestor.argtypes, user32.GetAncestor.restype = [wintypes.HWND, wintypes.UINT], wintypes.HWND
        user32.MonitorFromWindow.argtypes, user32.MonitorFromWindow.restype = [wintypes.HWND, wintypes.DWORD], wintypes.HMONITOR
        user32.GetMonitorInfoW.argtypes = [wintypes.HMONITOR, ctypes.POINTER(MonitorInfo)]
        console = kernel32.GetConsoleWindow()
        if not console:
            return None
        window = user32.GetAncestor(console, 3) or console             # (GA_ROOTOWNER: Windows Terminal's window)
        info = MonitorInfo()
        info.size = ctypes.sizeof(info)
        if not user32.GetMonitorInfoW(user32.MonitorFromWindow(window, 2), ctypes.byref(info)):     # (MONITOR_DEFAULTTONEAREST)
            return None
        return info.work.left, info.work.top, info.work.right, info.work.bottom
    except (AttributeError, OSError, ValueError):
        return None


def on_console_screen(window):
    """pywebview's window, before it is shown (its form made: Windows Forms): placed in the middle of the console's screen,
    then maximized there."""
    area = console_area()
    if not area:
        return
    try:
        from System.Drawing import Point
        from System.Windows.Forms import FormStartPosition, FormWindowState
        form, (left, top, right, bottom) = window.native, area
        form.WindowState = FormWindowState.Normal
        form.StartPosition = FormStartPosition.Manual
        form.Location = Point(left + max(0, (right - left - form.Width) // 2), top + max(0, (bottom - top - form.Height) // 2))
        form.WindowState = FormWindowState.Maximized
    except Exception as e:                                       # (another backend: as it opens it)
        print("The window on the console's screen:", e)


def let_front():
    """Windows gives the focus only to the program in front, or to one it allows: the hub's window, when the player moves the
    hub to the browser, lets the browser about to open take it (Sylfried, 2026-12-07)."""
    if os.name == "nt":
        import ctypes
        ctypes.windll.user32.AllowSetForegroundWindow(-1)        # (ASFW_ANY: until the player's next input)


def to_front(window):
    """pywebview's window in front with the focus, whoever has it now (the browser the hub leaves, a port): the program in
    front's input joined for a moment, as Windows asks of a program that was not."""
    if os.name != "nt":
        return
    try:
        import ctypes
        user32, form = ctypes.windll.user32, window.native
        hwnd = form.Handle.ToInt64()
        fg = user32.GetWindowThreadProcessId(user32.GetForegroundWindow(), None)
        me = ctypes.windll.kernel32.GetCurrentThreadId()
        user32.AttachThreadInput(me, fg, True)
        user32.ShowWindow(hwnd, 9 if user32.IsIconic(hwnd) else 5)    # (SW_RESTORE when minimized, else SW_SHOW)
        user32.BringWindowToTop(hwnd)
        user32.SetForegroundWindow(hwnd)
        user32.AttachThreadInput(me, fg, False)
    except Exception as e:                                       # (another backend: as it shows it)
        print("The window in front:", e)


def devtools(window):
    """WebView2's developer tools for pywebview's window (the hub's debugger, F1: Sylfried, 2026-12-07)."""
    try:
        from System import Action
        form = window.native

        def open_tools():
            view = getattr(form.browser, "webview", None) or getattr(form.browser, "web_view", None)
            view.CoreWebView2.Settings.AreDevToolsEnabled = True
            view.CoreWebView2.OpenDevToolsWindow()
        form.Invoke(Action(open_tools))
    except Exception as e:                                       # (another backend: none)
        print("The developer tools:", e)


def started(seconds=120):
    """launch_hub.bat: waits for the hub it started (data/logs/hub-start.log, hub/__main__.py), says where it is, then the
    console closes at once (Sylfried, 2026-12-06) -> 0 once its page is shown, 1 when it stopped first."""
    import time
    log = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "logs", "hub-start.log")
    end = time.time() + seconds
    while time.time() < end:
        try:
            with open(log, encoding="utf-8") as f:
                lines = f.read().splitlines()
        except OSError:
            lines = []
        if any(line.startswith("ready: ") for line in lines):
            print("\n".join(" " + line[6:] for line in lines if line.startswith("info: ")), flush=True)
            return 0
        if any(line.startswith("ended: ") for line in lines):
            break
        time.sleep(0.05)
    print("The hub did not start: see data\\logs\\hub-start.log and data\\logs\\hub.log.")
    return 1
