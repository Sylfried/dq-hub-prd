"""The hub: a local web page (hub/web/) and its Python side, in a window.

    python -m hub              asks in its console: the hub's window or the browser (no console, pythonw: the window)
    python -m hub --app        the window (pywebview if installed, else Edge in app mode, else the default browser)
    python -m hub --browser    the default browser
    python -m hub --port N     a fixed port (default: any free one)

The shortcuts start it without a console (pythonw): it closes with its window, or a few seconds after
its page in a browser is closed (the page says goodbye: bye); the tasks running are stopped first (asked when its window
closes), and every process it started ends with it (hub/__main__.py: a job of Windows), the games it launched excepted.
Without a console, an error that stops it is shown in a message, its details in data/logs/hub.log.
Ctrl+C in the console closes the hub (the window, and the port), as closing its window does. Ctrl+R there, or in its
page, reloads it (Ctrl+R rather than R alone): python -m hub (hub/__main__.py) runs this one in a process of its own and starts it again
with its code as it is now (on the same port, in the same console), and the page opens again where it was: its page,
the hub's choices kept in the browser, what its view keeps (the page tells the hub where it is: ping, here; the hub
started again gives it back once: resume). Its window is hub/__main__.py's: kept, its page loaded again
(DQ_HUB_SHELL: this process opens no window, it says where it serves in DQ_HUB_READY); without it, this process's own
window opens again; a page in the browser or Edge reloads itself when it finds the hub again. The page's button moves the
hub between its window and the browser (hub_switch: started again there, the page left behind closed).

The page calls POST /api/<method> with a JSON object of arguments; the answer is {"ok": true, "result": ...} or
{"ok": false, "error": "..."}. The server listens on 127.0.0.1 only, and every call carries the token of the page.
"""
import argparse, gzip, importlib.util, json, os, re, secrets, shutil, subprocess, sys, threading, time, urllib.parse, webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from translation import sources
from translation.pack import pack_path
from translation import workshop as workshop_module
from translation.pack import fields
from translation.workshop import Workshop

from . import bonus, edition, gallery, gallery4, games, install, jobs, jukebox, library, maps4, medals, media, migrate, phone, ports, prepare, progress, studio, titles
from . import SLIMES, console_area as _console_area, on_console_screen as _on_console_screen, pick_slime, system_language

TASKS = {                                   # long tasks (hub/jobs.py): name -> function(job, **args)
    "patch": games.patch, "rom_patch": games.rom_patch, "play": games.play, "programs": phone.install_programs,
    "title_modules": games.install_title_modules,
    "get_apks": phone.get_apks, "backup_saves": phone.backup_saves, "install": phone.install, "restore_saves": phone.restore_saves,
    "phone_to_pc": phone.phone_to_pc, "pc_to_phone": phone.pc_to_phone,
    "add_files": library.add_files, "media_download": media.download, "media_convert": media.convert, "ffmpeg": media.install_ffmpeg,
}

WEB = Path(__file__).resolve().with_name("web")
TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8",
         ".json": "application/json", ".png": "image/png", ".ico": "image/x-icon", ".svg": "image/svg+xml", ".woff2": "font/woff2"}
QUIET = ("ping", "pad_state", "progress_stamp", "here", "bye", "job_status")      # (the page's calls again and again: not a reason for the warm-up to wait)
FONTS = {}                                              # the games' fonts already made: (game, kind) -> file


def _tk_dialog(kind, title, types):
    """A file dialog of tkinter, in a process of its own (when the hub is not in a pywebview window)."""
    code = ("import json, sys, tkinter as tk, tkinter.filedialog as fd\n"
            "r = tk.Tk(); r.withdraw(); r.attributes('-topmost', True)\n"
            "a = json.loads(sys.argv[1])\n"
            "if a['kind'] == 'save': out = fd.asksaveasfilename(title=a['title'], initialfile=a['name'])\n"
            "elif a['kind'] == 'folder': out = fd.askdirectory(title=a['title'])\n"
            "else: out = list(fd.askopenfilenames(title=a['title'], filetypes=[(t, ' '.join(p)) for t, p in a['types']] + [('*', '*')]))\n"
            "print(json.dumps(out))")
    arg = json.dumps({"kind": kind, "title": title, "types": types[1], "name": types[0]} if kind == "save" else {"kind": kind, "title": title, "types": types or []})
    r = subprocess.run([sys.executable, "-c", code, arg], capture_output=True, text=True)
    return json.loads(r.stdout.strip() or "null")


def _need_openpyxl():
    """The module of the Excel workbooks, installed when it is missing."""
    if importlib.util.find_spec("openpyxl") is None and not install.install_modules(again=True):
        raise RuntimeError("openpyxl could not be installed (internet needed)")


CODE = Path(__file__).resolve().parents[1]


def _code_stamp():
    """When the hub's code (its Python side, its page) or its catalogue last changed (an update while it runs: restart it)."""
    return max((p.stat().st_mtime for p in [*CODE.glob("hub/*.py"), *CODE.glob("hub/web/*"), *CODE.glob("translation/*.py"), CODE / "games" / "catalog.json"] if p.is_file()), default=0)


def _hub_text_changed(game, language, key, before, after):
    """A text of the hub changed in the workshop or where it shows: noted (hub/library.py note_ui_change)."""
    if game == "hub/ui":
        library.note_ui_change(language, key, fields(before).get("text", ""), fields(after).get("text", ""))


workshop_module.ON_CHANGE.append(_hub_text_changed)


class Api:
    """The methods the page may call."""
    WORKSHOP = ("projects", "set_words", "summary", "check_counts", "values", "rows", "facets", "find", "detail", "charset", "change", "read_files", "add_language", "measure", "marks", "set_mark")
    LIBRARY = ("library", "saves", "packs", "settings", "set_settings", "set_screen_look", "system", "open_folder", "delete_artwork", "windows_assist")
    MEDIA = {"media": media.media, "media_delete": media.delete, "media_account": media.set_account, "media_forget": media.forget_account,
             "media_test": media.test_account, "media_site": media.open_site}

    def __init__(self):
        self.workshop, self.lock, self.last_ping, self.window = Workshop(), threading.Lock(), None, None
        self.work = threading.Lock()                             # (the workshop's own: its reading of the packs, seconds, holds back no page)
        self.stamp = _code_stamp()
        self.here, self.resume = None, None                    # where the page is; where it was before a reload
        self.bye = None                                          # when the page last said goodbye (closed, or reloading)
        self.goto = None                                         # where a port asks the page to go (an achievement's card)
        self.reload = None                                       # (python -m hub: the hub started again, its code as it is now)
        self.mode, self.switch_to = None, None                   # "app" or "browser"; the one asked for the next start (hub_switch)
        self.quit, self.front, self.ui = threading.Event(), False, {}     # (its page in hub/__main__.py's window: shell)
        self.devtools = False                                    # (F1's debugger: WebView2's developer tools asked for, shell)
        self.booted = threading.Event()                          # (the page's first view: the warm-up after it)
        self.warming = threading.Lock()
        self.calls, self.last_call, self.calls_lock = 0, 0.0, threading.Lock()     # (the page's calls under way: the warm-up waits for none, idle)

    def asked(self, n):
        """A call of the page begins (1) or ends (-1)."""
        with self.calls_lock:
            self.calls += n
            self.last_call = time.time()

    def idle(self):
        """Back once the page has asked nothing for a second: the warm-up after its calls, not beside them
        (a game's page long to come while the hub had just started)."""
        while self.calls or time.time() - self.last_call < 1:
            time.sleep(0.2)

    def warm(self):
        with self.warming:                                       # (asked again by a game added: after the one under way)
            self._warm()

    def _warm(self):
        """What the pages show read before they are opened (everything loaded from the start, every
        count there at once): the font of the library's game windows, each game's sounds and Bonus, then the checks of every translation (a few seconds each the
        first time; a few texts at a time, between the pages' own calls)."""
        def quietly(f, *args):
            try:
                return f(*args)
            except Exception:                                   # (a game's files missing or unreadable: its page says so)
                return None
        self.booted.wait(5)                                     # (the page's first calls first: it shows sooner)
        quietly(media.loading_covers)                            # (the next start's loading screen)
        for game, kind in (("nes/dq1", "nes"), ("famicom/dq1", "famicom")):     # (the games' fonts of the library's windows first: it shows them)
            self.idle()
            with self.work:
                font = quietly(self.workshop.game_font, game, kind)
            if font:
                FONTS[(game, kind)] = font
        for g in quietly(jukebox.games) or []:
            if g["ready"]:
                self.idle()
                quietly(jukebox.tracks, g["platform"], g["game"])
        for g in quietly(gallery.games) or []:
            if g["ready"]:
                self.idle()
                quietly(gallery._read, g["platform"], g["game"])
        for key in gallery4.DQ456_GALLERY:                       # (their maps, if the game never made them; their models, ready before they are asked)
            if quietly(gallery4._dq456_ready, key):
                platform, game = key.split("/")
                if not sources.ready(key):                       # (its names in the hub's language)
                    with self.work:
                        quietly(sources.build, key)
                quietly(prepare.maps, key)
                self.idle()
                quietly(gallery.models, platform, game, library.settings().get("language") or "en-us")
        for key in bonus.MODULES:                               # (the achievements' pictures)
            self.idle()
            quietly(medals.sheet, key)
        for game, family in SLIMES.items():                     # (the loading screens' slimes, the next time)
            for n in family:
                self.idle()
                quietly(gallery.slime, game, n)
        for n in (4, 5, 6):
            quietly(prepare.rooms, n)
        with self.work:
            todo = [(p["game"], l["code"]) for p in quietly(self.workshop.projects) or [] if p["ready"] for l in p["languages"]]
        mine = library.settings().get("language") or ""
        todo.sort(key=lambda x: x[1] != mine)                   # (the hub's language first)
        for game, language in todo:
            with self.work:
                keys = list(getattr(quietly(self.workshop.project, game, language), "keys", []))
            for i in range(0, len(keys), 50):
                self.idle()
                with self.work:
                    project = quietly(self.workshop.project, game, language)
                    for k in keys[i:i + 50] if project else ():
                        quietly(project.levels, k)

    def _add_files(self, job, **args):
        out = library.add_files(job, **args)
        threading.Thread(target=self.warm, daemon=True).start()     # (what the pages of the games added show)
        return out

    def pick(self, title, types, multiple=True):
        """Paths chosen by the player in a file dialog ([] when cancelled)."""
        if self.window is not None:
            import webview
            out = self.window.create_file_dialog(webview.FileDialog.OPEN, allow_multiple=multiple,
                                                 file_types=tuple(f"{t} ({';'.join('*' + e for e in exts)})" for t, exts in types) + ("All files (*.*)",))
            return list(out or [])
        return _tk_dialog("open", title, [(t, ["*" + e for e in exts]) for t, exts in types]) or []

    def folder(self, title):
        """A folder chosen by the player ("" when cancelled)."""
        if self.window is not None:
            import webview
            out = self.window.create_file_dialog(webview.FileDialog.FOLDER)
            return (out[0] if isinstance(out, (list, tuple)) else out) or ""
        return _tk_dialog("folder", title, None) or ""

    def save_as(self, title, name):
        if self.window is not None:
            import webview
            out = self.window.create_file_dialog(webview.FileDialog.SAVE, save_filename=name)
            return (out[0] if isinstance(out, (list, tuple)) else out) or ""
        return _tk_dialog("save", title, (name, [])) or ""

    def _excel_export(self, job, game, language, dest, ui="en-us"):
        """The workbook of a translation at dest (a long task: one sheet per file of texts)."""
        job.progress(0, "@excel")
        _need_openpyxl()
        out = self.workshop.excel_export(game, language, dest, library.ui_texts(ui), lambda f: job.progress(f, "@excel"))
        job.progress(1, "@excel")
        return out

    def call(self, name, args):
        if name == "pad_state":                                  # (many times a second: outside the lock)
            return library.pad_state()
        if name == "ping":                                       # (stale: the hub's code changed since it started)
            self.last_ping = time.time()
            self.here = args or self.here
            out, self.goto = {"stale": _code_stamp() != self.stamp, "goto": self.goto, "pad": library.pad_state() is not None, "playing": games.playing()}, None
            return out
        if name == "goto":                                       # (a port: the page to a place of the hub, its window in front)
            self.goto, self.front = str(args.get("hash", "")), True
            if self.window is not None:
                try:
                    self.window.restore()
                    self.window.evaluate_js("go(%s)" % json.dumps(self.goto))
                    self.goto = None
                except Exception:
                    pass
            return None
        if name == "front":                                      # (the hub opened again while it runs: its window in front)
            self.front = True
            return True
        if name == "here":
            self.here = args
            return None
        if name == "bye":                                        # (the page closed, or reloading: it pings again if so)
            self.bye = time.time()
            return None
        if name in ("hub_reload", "hub_switch"):                 # (Ctrl+R in the page: as in the console; False: the page alone)
            to = args.pop("to", None) if name == "hub_switch" else None    # (the hub in its window or in the browser: started again so)
            self.here = args or self.here
            if not self.reload or to not in (None, "app", "browser"):
                return False
            self.switch_to = to
            threading.Thread(target=self.reload, daemon=True).start()
            return True
        if name == "resume":                                     # (once: the first page after a reload)
            out, self.resume = self.resume, None
            self.booted.set()
            return out
        if name == "shell":                                      # (hub/__main__.py, its window showing the page: what to do)
            out, self.front, self.devtools = {"front": self.front, "devtools": self.devtools, "playing": games.playing()}, False, False
            return out
        if name == "devtools":                                   # (F1's debugger: the window's developer tools; the browser has its own, F12)
            self.devtools = self.mode == "app" and bool(os.environ.get("DQ_HUB_SHELL"))
            return self.devtools
        if name == "close_question":                             # (its window closing: the question to ask first, or "")
            busy = jobs.busy()
            return self.ui.get("close.busy", "{tasks}").replace("{tasks}", ", ".join(busy)) if busy else ""
        if name == "quit":                                       # (its window closed)
            self.quit.set()
            return True
        if name == "import_files":                               # dialogs: outside the lock
            platform, game = args["platform"], args["game"]
            exts = [".apk"] if platform == "mobile" else list(sources.GAME_EXTS.get(platform, ())) + ([".bin"] if platform == "ps1" else [])
            paths = args.get("paths") or self.pick(args.get("title", "Files"), [("Game files", exts)])
            with self.lock:
                return library.import_files(platform, game, paths, args.get("version")) if paths else {"imported": [], "refused": []}
        if name == "choose_folder":
            return args.get("dest") or self.folder(args.get("title", "Folder"))
        if name == "export_saves":
            dest = args.get("dest") or self.save_as(args.get("title", "Saves"), args.get("name", "saves.zip"))
            if not dest:
                return None
            with self.lock:
                return library.export_saves(args["platform"], args["game"], dest, args.get("mode"))
        if name == "import_artwork":
            paths = args.get("paths") or self.pick(args.get("title", "Picture"), [("Pictures", media.PICTURE_IN)], multiple=False)
            with self.lock:
                return library.import_artwork(args["platform"], args["game"], args["kind"], paths[0]) if paths else None
        if name == "import_videos":
            paths = args.get("paths") or self.pick(args.get("title", "Videos"), [("Videos", media.VIDEO_IN)])
            with self.lock:
                return library.import_videos(args["platform"], args["game"], paths) if paths else None
        if name == "import_screens":
            paths = args.get("paths") or self.pick(args.get("title", "Pictures"), [("Pictures", media.PICTURE_IN)])
            with self.lock:
                return library.import_screens(args["platform"], args["game"], paths) if paths else None
        if name == "choose_save":                                # where to write a file the player takes away
            return args.get("dest") or self.save_as(args.get("title", "Save"), args.get("name", "file"))
        if name == "excel_read":
            _need_openpyxl()
            paths = args.get("paths") or self.pick(args.get("title", "Excel"), [("Excel", (".xlsx",))], multiple=False)
            if not paths:
                return None
            with self.work:
                return self.workshop.excel_read(args["game"], args["language"], paths[0])
        if name == "excel_apply":
            with self.work:
                return self.workshop.excel_apply(args["game"], args["language"], args["changes"])
        if name == "import_pack":
            paths = args.get("paths") or self.pick(args.get("title", "Language pack"), [("Language pack", (".json",))], multiple=False)
            with self.lock, self.work:
                return library.import_pack(paths[0]) if paths else None
        if name == "export_pack":
            src = (Path(args["path"]) if args.get("path") else pack_path(args["game"], args["language"])).resolve()
            if src.suffix != ".json" or not any(f in src.parents for f in (library.PACKS, library.data() / "language-packs")):
                raise ValueError("not a language pack of the hub")
            dest = args.get("dest") or self.save_as(args.get("title", "Language pack"), src.parent.name + "-" + src.name)
            if dest:
                shutil.copyfile(src, dest)
            return dest
        if name == "job":                                        # a long task: its id, then job_status until it ends
            task = args.pop("task")
            if task == "excel_export":                           # (the workshop's projects stay open)
                return jobs.start(args.pop("title", task), self._excel_export, **args)
            if task not in TASKS:
                raise LookupError("unknown task " + task)
            if task == "play":
                library.set_settings(last_game=args["game"])
            return jobs.start(args.pop("title", task), self._add_files if task == "add_files" else TASKS[task], lasting=task == "play", **args)
        if name == "job_status":
            return jobs.status(args["id"], args.get("since", 0))
        if name == "job_cancel":
            return jobs.cancel(args["id"])
        if name == "phone_status":                               # (adb: a few seconds, outside the lock)
            return phone.status(**args)
        if name == "languages":                                  # the language list of the project
            return sources.languages()
        if name == "ui_texts":                                   # the hub's texts in a language (English where it has none)
            return library.ui_texts(args.get("code") or "en-us")
        if name == "ui_languages":
            return library.ui_languages()
        if name == "edit_texts":                                 # (the edit mode: a game's texts and its port's a page shows)
            key = f"{args['platform']}/{args['game']}"
            return {"game": gallery.edit_texts(args["platform"], args["game"], args["lang"]), "port": ports.edit_labels(key, args["lang"])}
        if name == "edit_text":                                  # (the edit mode: a text changed where it shows, in its file)
            with self.work:
                source, language, key, text = args.get("source", "hub"), args["language"], args["key"], args["text"]
                if source == "port":                             # (a port's own text: its game's pack, then the port's file, translation/legacy.py)
                    if language != "en-us" and args["game"] in sources.PORT_GAMES and pack_path(args["game"], language).exists():
                        return self.workshop.change(args["game"], language, sources.PORT + key, {"text": text})["entry"]
                    return ports.set_label(args["game"], language, key, text)
                game = "hub/ui" if source == "hub" else args["game"]
                if game == "hub/ui" and language == "en-us":
                    return library.set_ui_source_text(key, text)
                return self.workshop.change(game, language, key, {"text": text})["entry"]
        if name == "phone_backups":
            return phone.backups(**args)
        if name == "programs":
            return {"phone": phone.programs(), "title": games.title_ready(), "ffmpeg": str(media.find_ffmpeg() or "")}
        if name == "port_settings":
            return ports.settings(**args)
        if name == "set_port_setting":
            return ports.set_setting(**args)
        if name == "port_controls":
            return ports.controls(**args)
        if name == "set_port_key":
            return ports.set_key(**args)
        if name == "reset_port_keys":
            return ports.reset_keys(**args)
        if name == "jukebox":                                   # (the player's files only read: outside the lock)
            return jukebox.games()
        if name == "jukebox_tracks":
            return jukebox.tracks(**args)
        if name == "gallery":                                   # (the player's files only read: outside the lock)
            return gallery.games()
        if name == "gallery_models":
            return gallery.models(**args)
        if name == "map_state":                                 # (DQ IV's maps: hub/maps4.py)
            return maps4.state(**args)
        if name == "progress_seen":                             # (the port's files only read: outside the lock)
            return progress.seen(**args)
        if name == "progress_saves":
            return progress.saves(**args)

        if name == "progress_stamp":
            return progress.stamp(**args)
        if name == "play_options":
            return progress.play_options(**args)
        if name == "save_image":
            return gallery.save_image(**args)
        if name in ("designs", "design_save", "design_delete"):
            with self.lock:
                return getattr(gallery, name)(**args)
        if name in ("studio_designs", "studio_load", "studio_import", "studio_check"):     # (the Studio: hub/studio.py; its files only read)
            return getattr(studio, {"studio_designs": "designs", "studio_load": "design_load", "studio_import": "import_picture", "studio_check": "check"}[name])(**args)
        if name == "studio_title":                              # (DQ IV, V and VI: hub/titles.py)
            return titles.state(**args)
        if name == "studio_title_save":
            with self.lock:
                return titles.save(**args)
        if name in ("studio_save", "studio_remove", "studio_export"):
            with self.lock:
                return getattr(studio, {"studio_save": "design_save", "studio_remove": "design_remove", "studio_export": "export_animation"}[name])(**args)
        if name in ("bonus_state", "bonus_journal", "bonus_sp"):    # (the port's files only read: outside the lock)
            return getattr(bonus, name[6:])(**args)
        if name == "progress_viewed":
            return progress.viewed(**args)
        if name == "progress_view":
            with self.lock:
                return progress.view(**args)
        if name in ("bonus_unlock", "bonus_reset", "quiz_end"):
            lang = args.pop("lang", "en-us")
            with self.lock:
                got = getattr(bonus, name.removeprefix("bonus_"))(**args)
                return {**got, **bonus.state(args["platform"], args["game"], lang)}      # (its names in the hub's language)
        if name == "game":
            with self.lock:
                return library.game_info(**args)
        if name in self.LIBRARY:
            with self.lock:
                return getattr(library, name)(**args)
        if name in self.MEDIA:
            return self.MEDIA[name](**args)
        if name not in self.WORKSHOP:
            raise LookupError("unknown method " + name)
        with self.work:
            return getattr(self.workshop, name)(**args)


class Server(ThreadingHTTPServer):
    """The hub's server: a page that goes away meanwhile (moved on, its window closed, the hub closing) is no error
    (errors on closing the hub; Windows: ConnectionAbortedError)."""
    request_queue_size = 128                                     # (a page asking for many pictures at once: none refused, its ping neither)
    def handle_error(self, request, client_address):
        if not isinstance(sys.exc_info()[1], (ConnectionError, TimeoutError)):
            super().handle_error(request, client_address)


_SLIME = []


def _slime():
    """The loading screens' slime of this start of the hub (the same from the window's screen to the page's last loading):
    the one its window drew (hub/__main__.py, DQ_HUB_SLIME), else one drawn once (hub/__init__.py pick_slime); its path, or None."""
    if not _SLIME:
        f = os.environ.get("DQ_HUB_SLIME")
        _SLIME.append(f if f and os.path.isfile(f) else pick_slime(str(library.data() / "cache" / "gallery")))
    return _SLIME[0]


def _boot():
    """The page's screen until its first page is all there (app.js): the loading screens' slime and its words, as its window's
    (hub/__main__.py screen)."""
    import base64, html
    f = _slime()
    pic = f'<img class="ok" alt="" src="data:image/png;base64,{base64.b64encode(open(f, "rb").read()).decode()}">' if f else '<span class="bar"><i></i></span>'
    s = library.settings()
    try:
        words = library.ui_texts(s.get("language") or "en-us").get("launch.loading") or ""
    except (OSError, ValueError, KeyError):                     # (no pack of the hub's texts: the slime alone)
        words = ""
    look = s.get("screen") if isinstance(s.get("screen"), dict) else {}      # (the colours the page showed last, its window's screen's: library.set_screen_look)
    style = "".join(f"{k}:{v};" for k, v in (("background", look.get("bg")), ("color", look.get("text")), ("font-family", look.get("font"))) if v)     # (a plain colour)
    return (f'<div class="hubscreen" id="hub-boot" style="{html.escape(style)}">{_bands()}<div class="loading" role="status">{pic}<span>{html.escape(words.rstrip(".… "))}'
            '<span class="dots" aria-hidden="true"></span></span></div></div>')


def _bands():
    """The loading screens' two bands of the games' covers, as its window's (hub/__main__.py bands; hub/media.py loading_covers), served at /covers/1.webp and
    2; "" before the hub made them."""
    out = []
    for i, name in enumerate(media.LOADING_COVERS):
        f = library.data() / "cache" / "gallery" / name
        try:
            with open(f, "rb") as fh:
                raw = fh.read(30)
        except OSError:
            return ""
        if raw[12:16] != b"VP8X":
            return ""
        w, h = int.from_bytes(raw[24:27], "little") + 1, int.from_bytes(raw[27:30], "little") + 1
        out.append(f'<div class="band {"tb"[i]}"><i style="--r:{w / h:.4f};background-image:url(/covers/{i + 1}.webp?{f.stat().st_mtime_ns})"></i></div>')
    return '<div class="bands">' + "".join(out) + "</div>"


_STAMP = [0.0, ""]


def _games_stamp():
    """The games' files as they are (data/games/<platform>/<game>/*): what the pictures and sounds the hub draws from them follow.
    Read again at most every few seconds: a gallery asks for it with each of its pictures, and reading every game's folder took
    about a tenth of a second each time."""
    now = time.monotonic()
    if now - _STAMP[0] > 3:
        root = library.data() / "games"
        marks = [(str(f), st.st_size, st.st_mtime_ns) for d in root.glob("*/*") if d.is_dir() for f in d.iterdir()
                 if f.is_file() for st in (f.stat(),)] if root.is_dir() else []
        _STAMP[:] = [now, format(hash(tuple(sorted(marks))) & 0xFFFFFFFF, "x")]
    return _STAMP[1]


def make_handler(api, token):
    class Handler(BaseHTTPRequestHandler):
        def parse_request(self):
            """Only what is asked at the hub's own address: never under another site's name made to lead here (DNS rebinding)."""
            if not super().parse_request():
                return False
            if self.headers.get("Host") != "127.0.0.1:%d" % self.server.server_address[1]:
                self.send_error(403)
                return False
            return True

        def _kept(self, tag):
            """A picture, sound or font the page already has (its tag the same: the hub's code and the games' files unchanged): 304, nothing
            sent again, the browser's own copy shown at once (the hub's loadings as short as can be)."""
            self.tag = '"%s"' % tag
            if self.headers.get("If-None-Match") != self.tag:
                return False
            try:
                self.send_response(304)
                self.send_header("ETag", self.tag)
                self.send_header("Cache-Control", "no-cache")
                self.end_headers()
            except ConnectionError:
                pass
            return True

        def _send(self, code, data, ctype):
            gz = ctype == "application/json" and len(data) > 65536 and "gzip" in (self.headers.get("Accept-Encoding") or "")
            if gz:                                           # (a game's models: megabytes of JSON, a tenth of it gzipped)
                data = gzip.compress(data, 3)
            try:
                self.send_response(code)
                self.send_header("Content-Type", ctype)
                if gz:
                    self.send_header("Content-Encoding", "gzip")
                self.send_header("Content-Length", str(len(data)))
                tag, self.tag = getattr(self, "tag", None) if code == 200 else None, None
                if tag:                                      # (kept by the browser, asked again each time: _kept)
                    self.send_header("ETag", tag)
                    self.send_header("Cache-Control", "no-cache")
                else:
                    self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(data)
            except ConnectionError:                          # the page moved on (or its window closed)
                pass

        def _video(self, f):
            """A video, in parts when the page asks for a range (to start anywhere without reading it whole)."""
            size = f.stat().st_size
            m = re.match(r"bytes=(\d*)-(\d*)", self.headers.get("Range") or "")
            start, end = 0, size - 1
            if m and (m.group(1) or m.group(2)):
                start = int(m.group(1)) if m.group(1) else max(0, size - int(m.group(2)))
                end = min(size - 1, int(m.group(2))) if m.group(1) and m.group(2) else size - 1
            try:
                self.send_response(206 if m else 200)
                self.send_header("Content-Type", "video/webm" if f.suffix.lower() == ".webm" else "video/mp4")
                self.send_header("Accept-Ranges", "bytes")
                self.send_header("Content-Length", str(end - start + 1))
                if m:
                    self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
                self.end_headers()
                with open(f, "rb") as src:
                    src.seek(start)
                    left = end - start + 1
                    while left > 0:
                        chunk = src.read(min(left, 1 << 20))
                        if not chunk:
                            break
                        self.wfile.write(chunk)
                        left -= len(chunk)
            except ConnectionError:                          # the page moved on
                pass

        def do_GET(self):
            api.asked(1)                                     # (its pictures and sounds too: the warm-up waits, idle)
            try:
                self._get()
            finally:
                api.asked(-1)

        def _get(self):
            path = urllib.parse.unquote(self.path.split("?")[0])
            if path.startswith("/art/"):                        # the player's pictures and videos (data/artwork)
                art = (library.data() / "artwork").resolve()
                f = (art / path[5:]).resolve()
                if art not in f.parents or not f.is_file() or f.suffix.lower() not in library.IMAGES + library.VIDEOS:
                    return self._send(404, b"not found", "text/plain")
                if f.suffix.lower() in library.VIDEOS:
                    return self._video(f)
                st = f.stat()
                if self._kept(f"{st.st_size}-{st.st_mtime_ns}"):
                    return None
                return self._send(200, f.read_bytes(), {".svg": "image/svg+xml", ".webp": "image/webp", ".png": "image/png", ".gif": "image/gif",
                                                        ".bmp": "image/bmp", ".avif": "image/avif"}.get(f.suffix.lower(), "image/jpeg"))
            if path.startswith("/sound/"):                      # a sound of a game, for the jukebox (hub/jukebox.py)
                try:
                    platform, game, name = path[7:].split("/")
                    if self._kept(f"{api.stamp}-{_games_stamp()}"):
                        return None
                    data, ctype = jukebox.sound(platform, game, name)
                except Exception as e:
                    return self._send(404, str(e).encode("utf-8"), "text/plain; charset=utf-8")
                return self._send(200, data, ctype)
            if re.fullmatch(r"/covers/[12]\.webp", path):        # the loading screens' bands (_bands)
                f = library.data() / "cache" / "gallery" / media.LOADING_COVERS[int(path[8]) - 1]
                if not f.is_file():
                    return self._send(404, b"no covers", "text/plain")
                if self._kept(f"{f.stat().st_size}-{f.stat().st_mtime_ns}"):
                    return None
                return self._send(200, f.read_bytes(), "image/webp")
            if path == "/slime/now.png":                         # the loading screens' slime: the one of this start (_slime)
                f = _slime()
                return self._send(200, open(f, "rb").read(), "image/png") if f else self._send(404, b"no slime", "text/plain")
            if path.startswith("/gallery/"):                    # a picture of a game the gallery draws from (hub/gallery.py)
                try:
                    platform, game, name = path[9:].split("/")
                    if self._kept(f"{api.stamp}-{_games_stamp()}"):
                        return None
                    data, ctype = gallery.picture(platform, game, name)
                except Exception as e:
                    return self._send(404, str(e).encode("utf-8"), "text/plain; charset=utf-8")
                return self._send(200, data, ctype)
            if path.startswith("/gamefont/") and path.endswith(".ttf"):     # the font of a game (translation/gamefont.py)
                game, _, kind = path[10:-4].rpartition("/")
                font = FONTS.get((game, kind))                  # (made once: then never behind a long question, such as the checks)
                if not (font and font.is_file()):
                    try:
                        with api.work:
                            font = api.workshop.game_font(game, kind)
                    except Exception:
                        font = None
                    if font:
                        FONTS[(game, kind)] = font
                if font and self._kept(f"{font.stat().st_size}-{font.stat().st_mtime_ns}"):
                    return None
                return self._send(200, font.read_bytes(), "font/ttf") if font else self._send(404, b"no font", "text/plain")
            f = (WEB / (path.lstrip("/") or "index.html")).resolve()
            if WEB not in f.parents or not f.is_file():
                return self._send(404, b"not found", "text/plain")
            data = f.read_bytes()
            if f.name == "index.html":
                look = " ".join(f'data-{k}="{v}"' for k, v in library.first_look().items())    # (its first look: the theme it showed last)
                data = data.replace(b"%TOKEN%", token.encode()).replace(b"%EDITION%", edition.EDITION.encode()).replace(b"%MODE%", (api.mode or "app").encode()).replace(b"%LOOK%", look.encode())
                data = data.replace(b"%BOOT%", _boot().encode())
            self._send(200, data, TYPES.get(f.suffix, "application/octet-stream"))

        def do_POST(self):
            path, _, query = self.path.partition("?")
            given = self.headers.get("X-Token")
            if path == "/api/bye" and not given:                 # (the page's goodbye, sent as it closes: no headers, its token in the address)
                given = (urllib.parse.parse_qs(query).get("t") or [None])[0]
            if given != token or not path.startswith("/api/"):
                return self._send(403, b"forbidden", "text/plain")
            if path == "/api/drop":
                return self._dropped((urllib.parse.parse_qs(query).get("name") or [""])[0])
            body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
            mine = path[5:] not in QUIET
            if mine:
                api.asked(1)
            try:
                result = {"ok": True, "result": api.call(path[5:], json.loads(body or b"{}") if path != "/api/bye" else {})}
            except Exception as e:                       # shown by the page ("said"), but for one the hub did not foresee
                foreseen = isinstance(e, (ValueError, RuntimeError, OSError)) or type(e) is LookupError
                result = {"ok": False, "error": f"{type(e).__name__}: {e}", "said": str(e) if foreseen else ""}
            finally:
                if mine:
                    api.asked(-1)
            self._send(200, json.dumps(result, ensure_ascii=False).encode("utf-8"), "application/json")

        def _dropped(self, name):
            """A file dropped on the page, written as it comes beside the others (library.add_files then puts them with their games)."""
            name, left = re.split(r"[\\/]", name)[-1], int(self.headers.get("Content-Length") or 0)
            if not name.lower().endswith(library.GIVEN) or not left:
                return self._send(400, b"not a game file", "text/plain")
            folder = library.dropped()
            folder.mkdir(parents=True, exist_ok=True)
            part = folder / (secrets.token_hex(6) + ".part")
            with open(part, "wb") as f:
                while left:
                    block = self.rfile.read(min(left, 1 << 20))
                    if not block:
                        break
                    f.write(block)
                    left -= len(block)
            if left:                                         # (the page closed, or the copy was stopped)
                part.unlink()
                return self._send(400, b"incomplete", "text/plain")
            place = folder / part.stem / name                # (two files of the same name: each its own folder)
            place.parent.mkdir()
            part.replace(place)
            self._send(200, b'{"ok": true}', "application/json")

        def log_message(self, *args):
            pass
    return Handler


def serve(port=0, warm=True):
    """(server, url, api): the server runs in a thread; what the pages count is read meanwhile (warm)."""
    api, token = Api(), secrets.token_urlsafe(16)
    server = Server(("127.0.0.1", port), make_handler(api, token))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    server_url = f"http://127.0.0.1:{server.server_address[1]}/"
    if warm:
        threading.Thread(target=api.warm, daemon=True).start()
    os.environ["DQ_HUB_URL"], os.environ["DQ_HUB_TOKEN"] = server_url, token   # (the ports it launches: where to send the player back)
    return server, f"http://127.0.0.1:{server.server_address[1]}/", api


def _browser(url):
    """The default browser at url; Windows: outside the hub's job (hub/__main__.py), so that a browser it started is not
    closed with the hub."""
    if os.name == "nt":
        try:
            subprocess.Popen(["cmd", "/c", "start", "", url], creationflags=0x01000000 | 0x08000000)    # (BREAKAWAY_FROM_JOB, NO_WINDOW)
            return
        except OSError:
            pass
    webbrowser.open(url)


def _edge():
    for p in (shutil.which("msedge"), *(Path(os.environ.get(v, "")) / "Microsoft" / "Edge" / "Application" / "msedge.exe"
                                        for v in ("ProgramFiles(x86)", "ProgramFiles"))):
        if p and Path(p).is_file():
            return str(p)
    return None


def _texts():
    """The hub's texts in its language: the one chosen in the hub, else the system's when the hub has it."""
    return library.ui_texts(library.settings().get("language", "") or system_language())


def _ask(ui):
    """'app' or 'browser', asked in the console (Enter: the window); None when Ctrl+C or no answer."""
    print("\n DQ HUB\n " + ui["launch.ask"] + "\n   1. " + ui["launch.app"] + "\n   2. " + ui["launch.browser"])
    while True:
        try:
            answer = input(" " + ui["launch.choice"] + " ").strip()
        except (EOFError, KeyboardInterrupt):
            return None
        if answer in ("", "1", "2"):
            return "browser" if answer == "2" else "app"


RELOAD = 75                                                 # the exit code that asks hub/__main__.py to start it again


class _Both:
    """The console's error output, also in a file."""
    def __init__(self, *outs):
        self.outs = outs

    def write(self, text):
        for out in self.outs:
            try:
                out.write(text)
                out.flush()
            except (OSError, ValueError):
                pass
        return len(text)

    def flush(self):
        pass


def _log():
    """The errors the console shows, also in data/logs/hub.log: the hub's last start (errors on
    closing the hub, gone too quickly to copy)."""
    try:
        folder = library.data() / "logs"
        folder.mkdir(parents=True, exist_ok=True)
        out = open(folder / "hub.log", "w", encoding="utf-8", errors="replace", buffering=1)      # (each line written at once: the window may end the process)
    except OSError:
        return
    out.write(time.strftime("%Y-%m-%d %H:%M:%S") + "\n")
    sys.stderr = _Both(sys.__stderr__, out) if sys.__stderr__ else out


def _keys(on_reload):
    """Ctrl+R in the console: on_reload() (a thread; Windows: the keys alone, elsewhere Ctrl+R then Enter)."""
    def watch():
        if os.name == "nt":
            import msvcrt
            while True:
                if msvcrt.kbhit() and msvcrt.getwch() == "\x12":       # (Ctrl+R)
                    return on_reload()
                time.sleep(0.05)
        for line in sys.stdin:
            if line.strip() == "\x12":
                return on_reload()
    threading.Thread(target=watch, daemon=True).start()


def _message(text, ask=False):
    """A message of Windows over everything (no console to say it): True when its answer is Yes."""
    if os.name != "nt":
        return not ask
    import ctypes
    flags = (0x04 | 0x30 if ask else 0x10) | 0x40000 | 0x10000        # (Yes/No and a warning, or an error; topmost, foreground)
    return ctypes.windll.user32.MessageBoxW(None, text, "DQ HUB", flags) == 6


def _bye_given(api, start, console, edge):
    """In a browser or Edge's window: whether the hub should close. Its page said goodbye and no page pinged for a few
    seconds since (a reload pings again at once); no page pinging for a minute (Edge's window, or no console); no page at
    all two minutes after the start (no console: nobody could see the hub)."""
    now, last = time.time(), api.last_ping
    if api.bye and (not last or last < api.bye) and now - api.bye > 6:
        return True
    if (edge or not console) and last and now - last > 60:
        return True
    return not console and not last and now - start > 120


def main(argv=None):
    ap = argparse.ArgumentParser(prog="python -m hub")
    ap.add_argument("--app", action="store_true", help="the hub's window, without asking")
    ap.add_argument("--browser", action="store_true", help="the default browser, without asking")
    ap.add_argument("--port", type=int, default=0)
    ap.add_argument("--resume", default="", help="(a reload: where the page was, JSON)")
    ap.add_argument("--keep-page", action="store_true", help="(a reload: the page open in a browser reloads itself)")
    a = ap.parse_args(argv)
    # (whether it has a console: as hub/__main__.py says, else its input; Windows' NUL, given without a console, says it is one)
    console = os.environ["DQ_HUB_CONSOLE"] == "1" if os.environ.get("DQ_HUB_CONSOLE") in ("0", "1") else bool(sys.stdin and sys.stdin.isatty())
    if not console:                                              # (pythonw: nobody reads it, and it may not be writable)
        sys.stdout = open(os.devnull, "w", encoding="utf-8")
    ui = _texts()
    if os.name == "nt" and console:
        import ctypes
        ctypes.windll.kernel32.SetConsoleTitleW("DQ HUB")
    mode = "browser" if a.browser else "app" if a.app or not console else _ask(ui)
    if not mode:
        return 0
    _log()
    try:
        migrate.run()                                            # (the files of the earlier tools of the project, once)
    except OSError as e:
        print("migrate:", e)
    if not a.resume:
        threading.Thread(target=install.install_modules, daemon=True).start()       # (the list of modules changed by an update)
    if os.name == "nt" and not a.resume:                         # (shortcuts made before 2026-12-06: without a console now; not at a reload)
        threading.Thread(target=install.refresh_shortcuts, daemon=True).start()
    server, url, api = serve(a.port)
    api.mode, api.ui = mode, ui
    shell = mode == "app" and os.environ.get("DQ_HUB_SHELL") == "1"     # (its page in hub/__main__.py's window)
    try:
        api.resume = json.loads(a.resume) if a.resume else None
    except ValueError:
        api.resume = None
    at = url + ((api.resume or {}).get("hash") or "")          # (a reload: the page where it was)
    print("\nDQ HUB:", url, flush=True)
    if os.environ.get("DQ_HUB_READY"):                           # (hub/__main__.py: where the hub is, its page shown at once)
        ready = Path(os.environ["DQ_HUB_READY"])
        ready.with_suffix(".tmp").write_text(json.dumps({"url": url, "at": at, "mode": mode, "token": os.environ["DQ_HUB_TOKEN"],
                                                         "pid": os.getpid()}), "utf-8")
        os.replace(ready.with_suffix(".tmp"), ready)
    reload, window, again = threading.Event(), {"own": False}, os.environ.get("DQ_HUB_RELOAD")
    if console:
        print(ui["launch.stop"], flush=True)
    def on_reload():
        reload.set()
        if window["own"] and api.window is not None:
            api.window.destroy()                                # (webview.start() returns)
    if again:
        api.reload = on_reload
    if console and again:
        print(ui["launch.reload"], flush=True)
        _keys(on_reload)

    def closing():
        """Its window closed: the tasks running are stopped, once the player agrees (not for a reload)."""
        busy = jobs.busy()
        return reload.is_set() or not busy or _message(ui["close.busy"].replace("{tasks}", ", ".join(busy)), ask=True)
    edge = None
    try:
        if shell:                                               # (its window is hub/__main__.py's: until it closes, or a reload)
            while not reload.is_set() and not api.quit.wait(0.2):
                pass
            mode = None
        if mode == "app":
            try:
                import webview                                  # pywebview: a real window (it closes on Ctrl+C)
                if os.name == "nt":                             # (a taskbar button of its own, with the hub's icon, not Python's)
                    import ctypes
                    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("DQ.HUB")
                api.window = webview.create_window("DQ HUB", at, width=1440, height=900, min_size=(1000, 680), maximized=True)
                api.window.events.before_show += _on_console_screen
                api.window.events.closing += closing
                window["own"] = True
                webview.start(icon=str(WEB / "icon.ico"))       # (the window's icon: the hub's logo)
                mode = None
            except Exception as e:
                print("No pywebview window (%s): another way is used." % e)
                edge = _edge()
        if mode:
            if a.keep_page:
                pass                                            # (a reload: the page there reloads itself)
            elif edge:
                area = _console_area()                          # (its screen: the console's)
                place = [f"--window-position={area[0] + 8},{area[1] + 8}"] if area else []
                subprocess.Popen([edge, f"--app={at}", "--new-window", "--start-maximized", *place])
            else:
                _browser(at)
            # The browser: until Ctrl+C (or the console closed), Ctrl+R, or its page closed (_bye_given)
            start = time.time()
            while not reload.is_set() and not api.quit.is_set() and not _bye_given(api, start, console, edge):
                time.sleep(0.2)
    except KeyboardInterrupt:
        reload.clear()
    jobs.stop_all()                                             # (their files tidied before the processes end)
    server.shutdown()
    server.server_close()
    if not reload.is_set():
        phone.stop_server()                                     # (adb's server, if the hub started it)
    if reload.is_set():                                         # Ctrl+R: the hub again (hub/__main__.py), on its port, in this console
        print("\n" + ui["launch.reloading"], flush=True)
        now = "app" if shell or window["own"] or edge else "browser"
        to = api.switch_to or now                               # (hub_switch: in its window or the browser; their page closes)
        args = ["--" + to, "--port", str(server.server_address[1]),
                "--resume", json.dumps(api.here or {}, ensure_ascii=False)] + (["--keep-page"] if to == now == "browser" else [])
        Path(again).write_text(json.dumps(args, ensure_ascii=False), "utf-8")
        return RELOAD
    if console:
        print("\n" + ui["launch.closed"], flush=True)
    return 0


SHOWN = 3                                                   # the exit code of an error already shown in a message (hub/__main__.py)

if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:                                           # (an error that stops the hub: in data/logs/hub.log; without a console, said)
        import traceback
        traceback.print_exc()
        if os.environ.get("DQ_HUB_CONSOLE") == "1" or (os.environ.get("DQ_HUB_CONSOLE") != "0" and sys.stdin and sys.stdin.isatty()):
            raise SystemExit(1)
        try:
            text = _texts()["launch.error"].replace("{log}", str(library.data() / "logs" / "hub.log"))
        except Exception:
            text = "DQ HUB: " + str(library.data() / "logs" / "hub.log")
        _message(text)
        sys.stdout = open(os.devnull, "w", encoding="utf-8")    # (its code kept: an output that cannot be flushed would change it)
        raise SystemExit(SHOWN)
