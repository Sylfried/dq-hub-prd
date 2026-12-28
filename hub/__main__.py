"""python -m hub: the hub (hub/server.py) in a process of its own, started again when it asks: Ctrl+R in its console or
its page reloads it with its code as it is now, its page where it was. Its arguments: hub/server.py's.

The hub's window is this process's (the hub sooner, its reload too): shown at once with a screen of
its own (the hub loading), while hub/server.py starts beside it; the page loaded as soon as it serves. A reload keeps the
window (its screen: the hub reloading) and loads the page again where it was. In the browser (the page's button,
hub_switch): the window hidden, shown again when the hub comes back in it (made then if there was none). Without
pywebview, hub/server.py opens the page its own way (Edge in app mode, else the browser).

The shortcuts start it with pythonw, without a console. However it ends (its window closed, its page
closed, an error, the process ended by Windows or the Task Manager), every process it started ends with it: on Windows they
are all in a job that closes with this process (the games it launches, and the browser it opens, leave it: hub/games.py,
hub/server.py). Where the hub is (its address, port, mode...) is written in data/logs/hub-start.log, which launch_hub.bat
shows in its console before it closes."""
import importlib.util, json, os, subprocess, sys, tempfile, threading, time

import hub                                          # (hub/__init__.py: its window's place, its version; nothing else of the hub here)

RELOAD = 75                                         # (hub/server.py: RELOAD)
SHOWN = 3                                           # (hub/server.py: SHOWN, an error it showed itself)
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def maximize():
    """The hub's console maximized, as its window, however it was started: the classic console only
    (conhost). In Windows Terminal, the console's window is a hidden stand-in (PseudoConsoleWindow): shown maximized, it
    covered the screen and took every click; there the terminal's own window is left as
    launch_hub.bat opened it (start /max)."""
    if os.name != "nt":
        return
    try:
        import ctypes
        user32 = ctypes.windll.user32
        console = ctypes.windll.kernel32.GetConsoleWindow()
        name = ctypes.create_unicode_buffer(64)
        if console and user32.GetClassNameW(console, name, 64) and name.value == "ConsoleWindowClass" and user32.IsWindowVisible(console):
            user32.ShowWindow(console, 3)                          # (SW_MAXIMIZE)
    except (AttributeError, OSError):
        pass


def own_job():
    """Windows: this process and all it starts in one job, every process of which Windows ends when this one ends, however
    (JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE); a process may leave it (BREAKAWAY_OK: the games). -> its handle, kept open, or None."""
    if os.name != "nt":
        return None
    try:
        import ctypes
        from ctypes import wintypes

        class Basic(ctypes.Structure):
            _fields_ = [("user_time", ctypes.c_int64), ("job_time", ctypes.c_int64), ("flags", wintypes.DWORD), ("min_set", ctypes.c_size_t),
                        ("max_set", ctypes.c_size_t), ("processes", wintypes.DWORD), ("affinity", ctypes.c_size_t), ("priority", wintypes.DWORD),
                        ("scheduling", wintypes.DWORD)]

        class Extended(ctypes.Structure):
            _fields_ = [("basic", Basic), ("io", ctypes.c_uint64 * 6), ("process_memory", ctypes.c_size_t), ("job_memory", ctypes.c_size_t),
                        ("peak_process", ctypes.c_size_t), ("peak_job", ctypes.c_size_t)]
        k = ctypes.windll.kernel32
        k.CreateJobObjectW.restype = wintypes.HANDLE
        k.CreateJobObjectW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR]
        k.SetInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
        k.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
        k.GetCurrentProcess.restype = wintypes.HANDLE
        job = k.CreateJobObjectW(None, None)
        info = Extended()
        info.basic.flags = 0x2000 | 0x800                          # (KILL_ON_JOB_CLOSE | BREAKAWAY_OK)
        if job and k.SetInformationJobObject(job, 9, ctypes.byref(info), ctypes.sizeof(info)) and k.AssignProcessToJobObject(job, k.GetCurrentProcess()):
            return job
    except (AttributeError, OSError):
        pass
    return None


LOG = os.path.join(ROOT, "data", "logs", "hub-start.log")
RUNNING = os.path.join(ROOT, "data", "logs", "hub-running.json")   # (the hub running: a second start shows its window instead of starting another)


def note(text):
    """What the hub's start did, in data/logs/hub-start.log (written again at each start): without a console, the only
    trace of a start that fails before the hub's own log."""
    try:
        os.makedirs(os.path.dirname(LOG), exist_ok=True)
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(text.rstrip() + "\n")
    except OSError:
        pass


def _say(text):
    """No console: a message of Windows."""
    try:
        import ctypes
        ctypes.windll.user32.MessageBoxW(None, text, "DQ HUB", 0x10 | 0x40000 | 0x10000)
    except (AttributeError, OSError):
        pass


def _ask(text):
    """No console: a question of Windows (Yes / No) -> True for Yes."""
    try:
        import ctypes
        return ctypes.windll.user32.MessageBoxW(None, text, "DQ HUB", 0x04 | 0x30 | 0x40000 | 0x10000) == 6
    except (AttributeError, OSError):
        return True


# --- the screen of its window while the hub starts or reloads: the loading screens' slime (kept by hub/gallery.py slime,
# drawn at random; without it, the hub's logo, a bar going by), in the theme the page showed last (the hub's settings, "screen": hub/library.py set_screen_look) ---
LOGO = ('<svg viewBox="0 0 64 64" aria-hidden="true"><rect class="lf" x="2" y="2" width="60" height="60" rx="13"/>'
        '<rect fill="#0E1118" x="6" y="6" width="52" height="52" rx="9.5"/><path fill="#F3F4F6" fill-rule="evenodd" d="M11.5 19h5a11 11 0 0 1 0 '
        '22h-5zM16.5 24v12a6 6 0 0 0 0-12zM41 19a11 11 0 1 1 0 22a11 11 0 1 1 0-22zM41 24a6 6 0 1 0 0 12a6 6 0 1 0 0-12z"/>'
        '<path stroke="#F3F4F6" stroke-width="5" fill="none" d="M44.5 35.5l7.5 7.5"/><rect class="lf" x="17" y="47.5" width="30" height="3" rx="1"/></svg>')
BAR = '<div class="bar"><i></i></div>'
LOOK = {"bg": "#EAEFF8", "text": "#121722", "accent": "#8A6200", "font": '"Segoe UI",system-ui,sans-serif'}   # (the default look's: light)


def settings():
    """The hub's settings (data/settings/hub.json), as they are."""
    try:
        with open(os.path.join(ROOT, "data", "settings", "hub.json"), encoding="utf-8") as f:
            saved = json.load(f)
        return saved if isinstance(saved, dict) else {}
    except (OSError, ValueError):
        return {}


def look_of(saved):
    """The colours and font of its screens: those the page showed last (CSS values only), else the default theme's."""
    import re
    screen = saved.get("screen") if isinstance(saved.get("screen"), dict) else {}
    ok = lambda v: isinstance(v, str) and re.fullmatch(r"[#\w\s.,%()'\"/+-]{1,1500}", v)     # noqa: E731  (nothing that leaves its CSS)
    return {k: screen[k] if ok(screen.get(k)) else default for k, default in LOOK.items()}


def hex_colour(css, default="#EAEFF8"):
    """rgb(r, g, b) or #rrggbb -> #RRGGBB (pywebview's background, before its page)."""
    import re
    m = re.fullmatch(r"rgba?\((\d+),\s*(\d+),\s*(\d+).*\)", css or "")
    return "#%02X%02X%02X" % tuple(min(255, int(x)) for x in m.groups()) if m else css if re.fullmatch(r"#[0-9A-Fa-f]{6}", css or "") else default


def fonts(stack):
    """The first font of `stack` (hub/web/fonts), inside the screen itself: it shows before the hub serves anything."""
    import base64
    import re
    folder, family = os.path.join(ROOT, "hub", "web", "fonts"), stack.split(",")[0].strip(" '\"")

    def inside(m):
        with open(os.path.join(folder, m[1]), "rb") as f:
            return f"url(data:font/woff2;base64,{base64.b64encode(f.read()).decode()})"
    try:
        with open(os.path.join(folder, "fonts.css"), encoding="utf-8") as f:
            faces = "".join(line for line in f if f'font-family:"{family}"' in line)
        return f"<style>{re.sub(r'url\(([\w-]+\.woff2)\)', inside, faces)}</style>" if faces else ""
    except OSError:
        return ""


_SLIME = []


def chosen_slime():
    """The slime of this start of the hub (hub/__init__.py pick_slime), drawn once: its window's screens and hub/server.py's show the same one."""
    if not _SLIME:
        _SLIME.append(hub.pick_slime(os.path.join(ROOT, "data", "cache", "gallery")))
    return _SLIME[0]


def slime():
    """The slime's picture (an <img>), or nothing."""
    import base64
    try:
        with open(chosen_slime(), "rb") as f:
            return f'<img alt="" src="data:image/png;base64,{base64.b64encode(f.read()).decode()}">'
    except (OSError, TypeError):                          # (none made yet)
        return ""


def bands():
    """The loading screen's two bands of the games' covers (hub/media.py loading_covers, made by the hub when it runs), scrolling each its own way; nothing
    before the hub made them."""
    import base64
    out = []
    for i, name in enumerate(("loading-covers-1.webp", "loading-covers-2.webp")):
        try:
            with open(os.path.join(ROOT, "data", "cache", "gallery", name), "rb") as f:
                raw = f.read()
        except OSError:
            return ""
        if raw[12:16] != b"VP8X":                         # (as PIL writes it with its transparent gaps)
            return ""
        w, h = int.from_bytes(raw[24:27], "little") + 1, int.from_bytes(raw[27:30], "little") + 1         # (WEBP VP8X: its size)
        out.append(f'<div class="band {"tb"[i]}"><i style="--r:{w / h:.4f};background-image:url(data:image/webp;base64,{base64.b64encode(raw).decode()})"></i></div>')
    return '<div class="bands">' + "".join(out) + "</div>"


def screen(words, look=LOOK):
    """Its window's screen while the hub starts or reloads (`words`: what it does), in `look`'s colours and font."""
    from html import escape
    picture, words = slime() if words else "", words.rstrip(".… ")
    dots = '<span class="dots"></span>' if words else ""
    return ('<!doctype html><html><head><meta charset="utf-8"><title>DQ HUB</title><script>document.documentElement.style.setProperty("--dpr",devicePixelRatio)</script>' + fonts(look["font"]) + '<style>'
            f'html,body{{margin:0;height:100%;background:{look["bg"]};color:{look["text"]};font:600 20px {look["font"]};cursor:progress}}'     # (a plain colour, the theme's)
            'body{display:flex;flex-direction:column;align-items:center;justify-content:center;gap:16px;text-align:center;overflow:hidden}svg{width:112px;height:112px}'
            f'.lf{{fill:{look["accent"]}}}.bar{{width:240px;height:4px;border-radius:2px;background:color-mix(in srgb,{look["text"]} 15%,transparent);overflow:hidden}}'
            f'.bar i{{display:block;width:35%;height:100%;background:{look["accent"]};animation:go 1.2s ease-in-out infinite}}'
            '@keyframes go{from{transform:translateX(-100%)}to{transform:translateX(290%)}}'
            'img{image-rendering:pixelated;zoom:calc(round(2*var(--dpr,1),1)/(2*var(--dpr,1)))}.dots{display:inline-block;width:1.2em;text-align:left}.dots::after{content:"";animation:dots 1.6s step-end infinite}'
            '@keyframes dots{25%{content:"."}50%{content:".."}75%{content:"..."}}'
            '.bands{position:fixed;left:-30vw;right:-30vw;top:50%;display:flex;flex-direction:column;gap:2.4vh;transform:translateY(-50%) rotate(-12deg);pointer-events:none}'
            '.band{height:19vh;overflow:hidden}.ld{position:fixed;right:4vw;bottom:5vh;display:flex;flex-direction:column;align-items:center;gap:16px}'
            '.band i{display:block;height:100%;background:repeat-x 0 0/auto 100%;animation:run calc(9s * var(--r)) linear infinite}'
            '.band.b i{animation-direction:reverse}@keyframes run{to{background-position-x:calc(-19vh * var(--r))}}'
            '@media (prefers-reduced-motion:reduce){.band i{animation:none}}'
            f'</style></head><body>{bands() if words else ""}' + (f'<div class="ld">{picture}<div>{escape(words)}{dots}</div></div>' if picture else
                                                                  f'{LOGO}<div>{escape(words)}{dots}</div>{BAR}') + '</body></html>')


def language(saved):
    """The hub's language (its settings, else Windows' when the hub has it), as hub/server.py chooses it."""
    code = saved.get("language", "") if isinstance(saved.get("language"), str) else ""
    return code or hub.system_language()


def text(key, code):
    """A text of the hub in a language (its pack), else English (translation/pack.py's format, read as it is)."""
    for c in (code, "en-us"):
        try:
            with open(os.path.join(ROOT, "translation", "packs", "hub", "ui", c + ".json"), encoding="utf-8") as f:
                v = json.load(f)["texts"].get(key)
        except (OSError, ValueError, KeyError):
            continue
        v = v.get("text") if isinstance(v, dict) else v
        if v:
            return v
    return ""


def commit():
    """The hub's code: its commit (the repository's files, without git)."""
    try:
        with open(os.path.join(ROOT, ".git", "HEAD"), encoding="utf-8") as f:
            head = f.read().strip()
        if not head.startswith("ref: "):
            return head[:7]
        ref = os.path.join(ROOT, ".git", *head[5:].split("/"))
        if os.path.isfile(ref):
            with open(ref, encoding="utf-8") as f:
                return f.read().strip()[:7]
        with open(os.path.join(ROOT, ".git", "packed-refs"), encoding="utf-8") as f:
            return next((line[:7] for line in f if line.rstrip().endswith(" " + head[5:])), "")
    except OSError:
        return ""


class Hub:
    """hub/server.py's process, and the window that shows its page (pywebview's, in this process) when the hub is in one."""

    def __init__(self, console, args):
        self.console, self.args = console, list(args)
        self.window, self.ready, self.proc, self.code, self.err, self.noted = None, None, None, None, None, None
        self.closed = False                              # (its window closed: by the player, or the hub ended)
        self.shell = importlib.util.find_spec("webview") is not None    # (its window shows the page, else hub/server.py)
        saved = settings()
        self.language, self.look = language(saved), look_of(saved)
        fd, self.reload_path = tempfile.mkstemp(prefix="dq-hub-", suffix=".json")     # (the arguments of the next start)
        os.close(fd)
        self.ready_path = self.reload_path[:-5] + "-ready.json"                       # (where hub/server.py serves)

    def mode(self):
        """The mode its arguments ask: "app", "browser", or None (asked in its console)."""
        return "browser" if "--browser" in self.args else "app" if "--app" in self.args or not self.console else None

    def start(self):
        if os.path.exists(self.ready_path):
            os.remove(self.ready_path)
        self.ready = None
        # (no console: what the hub writes before its log is open, read if it stops at once)
        self.err = None if self.console else tempfile.TemporaryFile()
        quiet = {} if self.console else {"stdin": subprocess.DEVNULL, "stdout": subprocess.DEVNULL}     # (pythonw: no valid handles to hand down)
        note(f"start: {sys.executable} -m hub.server {' '.join(self.args)}")
        env = dict(os.environ, DQ_HUB_RELOAD=self.reload_path, DQ_HUB_READY=self.ready_path, DQ_HUB_CONSOLE=str(int(self.console)), DQ_HUB_SLIME=chosen_slime() or "",
                   DQ_HUB_SHELL=str(int(self.shell)))
        self.proc = subprocess.Popen([sys.executable, "-m", "hub.server", *self.args], env=env, stderr=self.err, **quiet)

    def running(self, seconds):
        """hub/server.py still running after `seconds` (Ctrl+C in the console: the hub closes itself)."""
        try:
            self.proc.wait(seconds)
        except subprocess.TimeoutExpired:
            return True
        except KeyboardInterrupt:
            return True
        return False

    def wait_ready(self):
        """hub/server.py serving: {url, at, mode, token, pid}; None when it ended first."""
        while self.running(0.05):
            try:
                with open(self.ready_path, encoding="utf-8") as f:
                    self.ready = json.load(f)
            except (OSError, ValueError):
                continue
            port = self.ready["url"].rstrip("/").rsplit(":", 1)[-1]
            mode = "its window" if self.ready["mode"] == "app" else "the browser"
            for line in (f"DQ HUB {hub.__version__} ({commit()})", f"Address: {self.ready['url']}", f"Port: {port}", f"In: {mode}",
                         f"Python: {sys.version.split()[0]} ({sys.executable})", f"Processes: {os.getpid()} (hub), {self.ready['pid']} (server)",
                         f"Data: {os.path.join(ROOT, 'data')}", f"Logs: {os.path.join(ROOT, 'data', 'logs', 'hub.log')}",
                         "Close it: close its window (or its page in the browser). Ctrl+R in its page reloads it."):
                note("info: " + line)
            return self.ready
        return None

    def ended(self):
        """hub/server.py ended: its code (an error, without a console: in the start's log, and said; once)."""
        while self.running(1):
            pass
        code = self.proc.returncode
        if self.noted is self.proc:
            return code
        self.noted = self.proc
        note(f"ended: {code}")
        if self.err is not None:
            self.err.seek(0)
            out = self.err.read().decode("utf-8", "replace").strip()
            self.err.close()
            if out:
                note(out)
            if code not in (0, RELOAD, SHOWN) and "Traceback" in out:
                _say("DQ HUB:\n\n" + out.splitlines()[-1] + "\n\n" + "data/logs/hub.log")
        return code

    def call(self, name, args=None):
        """A call to hub/server.py (its page's way, with its token) -> its result, None when it does not answer."""
        import urllib.request
        if not self.ready:
            return None
        r = urllib.request.Request(self.ready["url"] + "api/" + name, data=json.dumps(args or {}).encode(), method="POST",
                                   headers={"X-Token": self.ready["token"], "Content-Type": "application/json"})
        try:                                            # (never through a proxy of Windows' settings: the hub is on this computer)
            with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(r, timeout=3) as f:
                d = json.loads(f.read())
        except (OSError, ValueError):
            return None
        return d.get("result") if d.get("ok") else None

    # --- its window ---
    def open_window(self, key):
        import webview
        if os.name == "nt":                             # (a taskbar button of its own, with the hub's icon, not Python's)
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("DQ.HUB")
        self.window = webview.create_window("DQ HUB", html=screen(text(key, self.language), self.look), width=1440, height=900,
                                            min_size=(1000, 680), maximized=True, background_color=hex_colour(self.look["bg"]))
        self.window.events.before_show += hub.on_console_screen
        self.window.events.closing += self.closing

    def closing(self):
        """Its window closed by the player: the tasks running are stopped, once the player agrees (hub/server.py asks)."""
        question = self.call("close_question") if self.ready and self.ready["mode"] == "app" else ""
        self.closed = not question or _ask(question)
        return self.closed

    def show(self, at):
        url, _, part = at.partition("#")                # (an address of its own each time: WebView2 does not load again the one it shows, a reload stayed on its screen)
        self.window.load_url(f"{url}?n={time.monotonic_ns()}" + (f"#{part}" if part else ""))
        self.window.show()                              # (hidden while the hub was in the browser)
        hub.to_front(self.window)                       # (back from the browser: the focus)
        self.window.events.loaded.wait(20)              # (its page there: launch_hub.bat's console closes)

    def hide(self):
        self.window.load_html(screen("", self.look))    # (its page stopped: the browser shows it now)
        self.window.hide()

    def life(self):
        """Until the hub ends: its page shown (in the window, else by hub/server.py), hub/server.py started again at each
        reload. -> "window" when the page should be in a window this process has not made yet (made on the main thread)."""
        while True:
            ready = self.ready or self.wait_ready()
            here = bool(ready and ready["mode"] == "app" and self.shell)
            if here and self.window is None:
                return "window"
            if self.window is not None and not self.closed and ready:
                self.show(ready["at"]) if here else self.hide()
            if ready:
                note("ready: " + ready["url"])          # (launch_hub.bat: the hub there, its lines above)
                try:
                    with open(RUNNING, "w", encoding="utf-8") as f:
                        json.dump({"url": ready["url"], "token": ready["token"]}, f)
                except OSError:
                    pass
            away = False                                # (a game in the hub's place: the hub's window hidden until it closes)
            while self.running(0.3):                    # (a game asked for the hub: its window in front; F1: its developer tools)
                asked = (self.call("shell") or {}) if here and not self.closed else {}
                if asked and asked.get("playing", False) != away:
                    away = not away
                    if away:
                        self.window.hide()
                    else:
                        self.window.show()
                        hub.to_front(self.window)
                if asked.get("front"):
                    hub.to_front(self.window)
                if asked.get("devtools"):
                    hub.devtools(self.window)
            code = self.ended()
            if code != RELOAD or self.closed:
                self.code = 0 if code == RELOAD else code
                if self.window is not None and not self.closed:
                    self.closed = True
                    self.window.destroy()               # (webview.start() returns)
                return None
            with open(self.reload_path, encoding="utf-8") as f:
                self.args = json.load(f)
            if self.window is not None and self.mode() == "app":
                saved = settings()                      # (the language and theme it showed last)
                self.language, self.look = language(saved), look_of(saved)
                self.window.load_html(screen(text("launch.reloading", self.language), self.look))
            elif self.window is not None and not self.closed:
                hub.let_front()                         # (to the browser: it takes the focus as it opens)
            self.start()

    def windowed(self):
        """The hub in this process's window, until it closes (or the hub ends) -> the hub's code."""
        thread = threading.Thread(target=self.life, daemon=True)

        def shown():                                    # (the page loaded there once the window is there)
            if thread.ident is None:
                thread.start()
        try:
            import webview
            self.open_window("launch.loading")
            self.window.events.shown += shown
            webview.start(icon=os.path.join(ROOT, "hub", "web", "icon.ico"))   # (the window's icon: the hub's logo)
        except Exception as e:                          # (no window: hub/server.py opens the page its own way)
            note(f"no window: {e!r}")
            self.closed, self.shell = True, False
            self.stop(thread)
            self.code, self.closed, self.window = None, False, None
            self.start()
            self.life()
            return self.code
        self.closed = True
        self.stop(thread)
        return self.code if self.code is not None else 0

    def stop(self, thread):
        """hub/server.py told to close (its tasks stopped first), until it has (else ended: 15 s at most)."""
        if self.proc.poll() is None and self.call("quit") is None:
            self.proc.terminate()
        deadline = time.time() + 15
        while self.proc.poll() is None and time.time() < deadline:
            time.sleep(0.1)
        if self.proc.poll() is None:
            self.proc.terminate()
        thread.join(10) if thread.is_alive() else None  # (its thread notes the end)
        self.ended()

    def run(self):
        """The hub, until it ends -> its code."""
        self.start()
        if self.mode() is None:                         # (its console asks: hub/server.py)
            self.wait_ready()
        mode = (self.ready or {}).get("mode") or self.mode()
        if not (mode == "app" and self.shell) and self.life() != "window":
            return self.code
        return self.windowed()


def run(console):
    h = Hub(console, sys.argv[1:])
    try:
        return h.run()
    finally:
        try:
            with open(RUNNING, encoding="utf-8") as f:
                mine = [RUNNING] if h.ready and json.load(f).get("url") == h.ready["url"] else []
        except (OSError, ValueError):
            mine = []
        for p in [h.reload_path, h.ready_path] + mine:
            if os.path.exists(p):
                os.remove(p)


def _running():
    """The address of the hub already running here, when it answers (its window brought to the front) -> its url, else None."""
    try:
        with open(RUNNING, encoding="utf-8") as f:
            ready = json.load(f)
    except (OSError, ValueError):
        return None
    other = Hub.__new__(Hub)
    other.ready = ready
    return ready.get("url") if other.call("front") else None


console = bool(sys.stdin and sys.stdin.isatty())
if _running():                                       # (opened again while it runs: its window in front, its log kept)
    sys.exit(0)
try:
    with open(LOG, "w", encoding="utf-8") as f:
        f.write(time.strftime("%Y-%m-%d %H:%M:%S") + f" {sys.executable} console={console}\n")
except OSError:
    pass
try:
    JOB = own_job()                                  # (kept open while the hub runs)
    note(f"job: {bool(JOB)}")
    maximize()
    code = run(console)
except Exception:                                    # (without a console: said, and kept in the start's log)
    import traceback
    note(traceback.format_exc())
    if not console:
        _say("DQ HUB:\n\n" + traceback.format_exc().strip().splitlines()[-1] + "\n\n" + LOG)
    raise
if code and code != SHOWN and console:               # (an error: its console kept open to read why)
    try:
        input("\nPress Enter to close.")
    except (EOFError, KeyboardInterrupt):
        pass
sys.exit(code)
