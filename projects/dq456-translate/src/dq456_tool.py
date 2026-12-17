# -*- coding: utf-8 -*-
"""
DQ456_Tool - graphical tool of the UNOFFICIAL French patch of Dragon Quest IV, V and VI (Android).

All in one: check / download of the dependencies (adb, Java, signing tool), choice of the European DS ROMs,
then the steps of the patch (copy the APKs, prepare the texts, patch, back up the saves, sign + install, restore the saves)
for the three games, one tab per game.

Usage:
    DQ456_Tool.exe                  opens the window
    DQ456_Tool.exe --selftest       checks the tool (embedded resources, modules) and writes selftest.txt in "dependencies"
    py dq456_tool.py --build        (on the PC, with Python) builds DQ456_Tool.exe; the scripts, translations and images of
                                    the 3 patches are already embedded in this file (at the bottom), no other file is needed

No game text and no ROM is embedded: the tool reads YOUR ROM and YOUR APKs, on YOUR computer.

In the repository, this file has placeholders (I18N, PAYLOAD and ASSET markers) that tools/make_build.py fills
from languages (texts of the interface), src/patches and src/assets to make build_exe.bat.
"""
import argparse, base64, difflib, hashlib, io, json, os, re, runpy, shutil, struct, subprocess, sys, tempfile, threading, time, traceback
import queue, ssl, urllib.error, urllib.request, zipfile, datetime
# (argparse, difflib, struct...: also used by the scripts of the steps)
from pathlib import Path

VERSION = "1.30"
FROZEN = bool(getattr(sys, "frozen", False))
def _app_dir():
    """folder of the exe that the user starts. Normal exe: DQ456_Tool.exe is a small launcher that installs the tool once
    in dependencies\\<version>\\ then starts it, giving its own folder (DQTOOL_HOME)."""
    if not FROZEN: return Path(__file__).resolve().parent
    h = os.environ.get("DQTOOL_HOME")
    if h and Path(h).is_dir(): return Path(h).resolve()
    exe = Path(sys.executable).resolve()
    if exe.parent.parent.name.lower() == "dependencies": return exe.parent.parent.parent     # started directly from dependencies\<version>
    return exe.parent
APP_DIR = _app_dir()                              # folder of the exe: everything the tool does is stored next to it, in 3 folders
DEPS_DIR = APP_DIR / "dependencies"              # the installed tool, settings, log and downloaded programs (adb, Java, signer)
GAMES_DIR = APP_DIR / "games"                    # one folder per game (DQ4, DQ5, DQ6)
CONFIG_PATH = DEPS_DIR / "settings.json"
IS_WIN = os.name == "nt"
I18N_B64 = """
@@I18N@@
"""

# ====================================================================== interface language
# The code only uses short keys ("menu.file"); _T() and _F() return their text in the chosen language. The texts are in
# the "languages" folder next to the exe: one file per language, <code>.json (code in the xx-xx form, for
# example fr-fr), same layout as the game texts: {"readme", "language": name shown in the Language menu,
# "texts": {area: {key: {"english": reference text, "text": text shown}}}}. An empty "text" shows the English.
# Only the English is built into the tool (I18N_B64: languages\en-us.json of the repository, put there by
# tools/make_build.py): texts missing from a file, model of a new language, and en-us.json written in the
# folder when it is missing. The other languages are only read from the folder.
# The language is read once at startup: changing it (or reloading the texts) restarts the tool.
LANG_DIR = APP_DIR / "languages"
LANG_EN = "en-us"
LANG_CODE_RE = re.compile(r"^[a-z]{2}-[a-z]{2}$")
LANG_OTHER = "other"                              # "Other": English interface, with the French patch (unsupported language)
OLD_LANG_CODES = {"fr": "fr-fr", "en": "en-us", "de": "de-de", "es": "es-es", "it": "it-it", "ja": "ja-jp", "ko": "ko-kr",
                  "zh-Hans": "zh-cn", "zh-Hant": "zh-tw"}           # codes of versions 1.28 and older (settings)
_PH = re.compile(r"\{\d+[^{}]*\}")
def _ph(s): return sorted(_PH.findall(s))
def _i18n_builtin():
    """content of the built-in English file"""
    import gzip
    try: return gzip.decompress(base64.b64decode("".join(I18N_B64.split()))).decode("utf-8")
    except Exception: return ""
_EN_RAW = _i18n_builtin()
def lang_path(code): return LANG_DIR / f"{code}.json"
def _read_lang(raw):
    """(name, {area.key: text}, {area.key: english}) of the content of a language file"""
    try: d = json.loads(raw)
    except Exception: return None, {}, {}
    texts, eng = {}, {}
    for a, ent in ((d.get("texts") or {}) if isinstance(d, dict) else {}).items():
        for k, e in (ent.items() if isinstance(ent, dict) else ()):
            if isinstance(e, dict):
                if isinstance(e.get("text"), str): texts[f"{a}.{k}"] = e["text"]
                if isinstance(e.get("english"), str): eng[f"{a}.{k}"] = e["english"]
    name = d.get("language") if isinstance(d, dict) and isinstance(d.get("language"), str) else None
    return name, texts, eng
_EN = dict(_read_lang(_EN_RAW)[2])                 # English texts of the keys (reference and last resort)
def _sync_en_file():
    """writes en-us.json when it is missing, or when the tool wrote it in an older version (not edited since)"""
    try:
        if not _EN_RAW: return
        LANG_DIR.mkdir(exist_ok=True)
        for p in LANG_DIR.glob("tool_texts_*.json"):          # names of version 1.29: tool_texts_<code>.json -> <code>.json
            if not lang_path(p.stem[11:]).exists(): p.rename(lang_path(p.stem[11:]))
        try: cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        except Exception: cfg = {}
        p, h = lang_path(LANG_EN), hashlib.md5(_EN_RAW.encode("utf-8")).hexdigest()
        cur = hashlib.md5(p.read_bytes()).hexdigest() if p.is_file() else None
        if cur is None or (cur != h and cur == cfg.get("en_file")):
            p.write_text(_EN_RAW, encoding="utf-8", newline="\n")
            cfg["en_file"] = h; CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
            CONFIG_PATH.write_text(json.dumps(cfg, indent=2, ensure_ascii=False), encoding="utf-8")
    except Exception: pass
if not {"--selftest", "--build"} & set(sys.argv): _sync_en_file()
def _disk_langs():
    """{code: path} of the language files of the languages folder"""
    out = {}
    try:
        for p in sorted(LANG_DIR.glob("*.json")):
            c = p.stem
            if LANG_CODE_RE.match(c): out[c] = p
    except Exception: pass
    return out
_DISK = _disk_langs()
_FILE_CACHE = {}
def _file_lang(code):
    if code not in _FILE_CACHE:
        p = _DISK.get(code)
        try: _FILE_CACHE[code] = _read_lang(p.read_text(encoding="utf-8-sig")) if p else (None, {}, {})
        except Exception: _FILE_CACHE[code] = (None, {}, {})
    return _FILE_CACHE[code]
def ui_lang_names():
    """[(code, name)] of the files of the languages folder (English always), sorted by name"""
    out = []
    for c in set(_DISK) | {LANG_EN}:
        n = _file_lang(c)[0] or ("English" if c == LANG_EN else "")
        out.append((c, n.strip() or c))
    return sorted(out, key=lambda x: x[1].casefold())
def _catalog(code):
    """dictionary key -> text of the language: its file, otherwise the English"""
    cat = dict(_EN)
    if code == LANG_OTHER: code = LANG_EN
    for k, t in _file_lang(code)[1].items():
        if k in cat and t.strip() and _ph(t) == _ph(_EN[k]): cat[k] = t
    return cat
def _sys_lang():
    """language of Windows (or of the system) if the tool has it (same code, otherwise same language), otherwise English"""
    tag = ""
    try:
        if IS_WIN:
            import ctypes, locale
            tag = locale.windows_locale.get(ctypes.windll.kernel32.GetUserDefaultUILanguage(), "")
        else:
            import locale
            tag = os.environ.get("LC_ALL") or os.environ.get("LC_MESSAGES") or os.environ.get("LANG") or (locale.getlocale()[0] or "")
    except Exception: pass
    low = (tag or "").replace("_", "-").lower()
    codes = [c for c, _n in ui_lang_names()]
    if low[:5] in codes: return low[:5]
    if low.startswith("zh"): return "zh-tw" if any(x in low for x in ("-tw", "-hk", "-mo", "hant")) else "zh-cn"
    for c in codes:
        if c[:2] == low[:2]: return c
    return LANG_EN
def _saved_lang():
    for p in (CONFIG_PATH, APP_DIR / "dépendances" / "dq_patch_outil.json"):     # 2nd: settings of version 1.26, renamed later
        try:
            v = json.loads(p.read_text(encoding="utf-8")).get("lang")
            if isinstance(v, str) and v: return OLD_LANG_CODES.get(v, v)
        except Exception: pass
    return None
LANG_SYSTEM = "system"                            # "System language" (default choice): language of Windows, otherwise English
UI_LANG_SETTING = _saved_lang() or LANG_SYSTEM
UI_LANG = _sys_lang() if UI_LANG_SETTING == LANG_SYSTEM else UI_LANG_SETTING
if UI_LANG != LANG_OTHER and UI_LANG not in [c for c, _n in ui_lang_names()]: UI_LANG = LANG_EN
_CUR = _catalog(UI_LANG)
# Languages the mobile game already contains (Japanese, English, Korean, simplified and traditional Chinese: folders ja, en,
# ko, sl and tl of assets/msg in the original APKs). With one of them as interface language (any variant: en-gb...), there
# is nothing to translate: each tab only copies the APKs and the saves of the phone (for example for the PC port).
# The other languages: French patch.
GAME_LANGS = ("en", "ja", "ko", "zh")
APK_ONLY = UI_LANG != LANG_OTHER and UI_LANG[:2] in GAME_LANGS
def _T(s): return _CUR.get(s, s)
def _F(tmpl, *a):
    t = _CUR.get(tmpl, tmpl)
    try: return t.format(*a)
    except Exception: return _EN.get(tmpl, tmpl).format(*a)
_EN_UI = _catalog(LANG_EN)
def _E(s):
    """English only (whatever the interface language): what is used to translate the tool (Language menu: add a language...)"""
    return _EN_UI.get(s, s)
def _EF(tmpl, *a): return _E(tmpl).format(*a)
def _T_in(code, s):
    """text in another language than the interface's (message shown when the language changes)"""
    return _catalog(code).get(s, s)
def new_lang_file(code, name):
    """creates languages\\<code>.json from the English: same keys and "english" lines, empty "text" lines"""
    d = json.loads(_EN_RAW); d["language"] = name; d["texts"].pop("translating", None)     # English only: not in the other files
    for ent in d["texts"].values():
        for e in ent.values(): e["text"] = ""
    p = lang_path(code); LANG_DIR.mkdir(exist_ok=True)
    p.write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    return p
if FROZEN:
    # The programs started by the tool (and the Explorer windows it opens) inherit its environment.
    # These PyInstaller variables would make an exe started from one of them (the tool itself, for example) believe
    # that it is a subprocess of this tool: it would then look for its Python in the temporary folder of the tool,
    # deleted when it closes -> "Failed to start embedded python interpreter: Failed to import encodings module".
    os.environ["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
    for _k in [k for k in os.environ if k.startswith("_PYI_") or k in ("_MEIPASS2", "_PYI_ONEDIR_MODE")]: os.environ.pop(_k, None)
    os.environ.pop("DQTOOL_HOME", None)                # already read (APP_DIR); useless to the programs started
GAMES = {
    4: dict(name="Dragon Quest IV", sub=_T("game.chapters_chosen"), pkg="com.square_enix.android_googleplay.dq4", rom_code="YIVP",
            marker="assets/dq4_patch_fr-fr.txt", rom_label="NTR-YIVP-EUR"),
    5: dict(name="Dragon Quest V", sub=_T("game.hand_heavenly_bride"), pkg="com.square_enix.android_googleplay.dq5", rom_code="YV5P",
            marker="assets/dq5_patch_fr-fr.txt", rom_label="NTR-YV5P-EUR"),
    6: dict(name="Dragon Quest VI", sub=_T("game.realms_reverie"), pkg="com.square_enix.android_googleplay.dq6", rom_code="YVIP",
            marker="assets/dq6_patch_fr-fr.txt", rom_label="NTR-YVIP-EUR"),
}
ROM_CODES = {v["rom_code"]: g for g, v in GAMES.items()}
URL_PLATFORM_TOOLS = os.environ.get("DQTOOL_URL_ADB", "https://dl.google.com/android/repository/platform-tools-latest-windows.zip")
URL_JAVA = os.environ.get("DQTOOL_URL_JAVA", "https://api.adoptium.net/v3/binary/latest/17/ga/windows/x64/jre/hotspot/normal/eclipse")
URL_SIGNER = os.environ.get("DQTOOL_URL_SIGNER", "https://github.com/patrickfav/uber-apk-signer/releases/download/v1.3.0/uber-apk-signer-1.3.0.jar")
MIN_FREE_GB = 3
LOG_PATH = DEPS_DIR / "log.txt"                  # log shared by the 3 games
LOG_MAX, LOG_SHOW = 4_000_000, 1500       # maximum size of the file (bytes); history lines shown at startup
DEP_INFO = {   # key: (name, size and origin, location in DEPS_DIR, what it is for)
    "adb": ("SDK Platform-Tools (adb)", _F("deps.about_mb", 10) + ", dl.google.com", "platform-tools", _T("deps.talks_phone_copies")),
    "java": ("Java 17 portable (Temurin)", _F("deps.about_mb", 45) + ", adoptium.net", "java", _T("deps.runs_apk_signing")),
    "signer": ("uber-apk-signer", _F("deps.about_mb", 1) + ", github.com", "uber-apk-signer.jar", _T("deps.free_tool_signs")),
    "libs": (_T("deps.logo_title_screen"), "", "", _T("deps.only_used_translated")),
}
REMOTE_FILES = "/sdcard/Android/data/{pkg}/files"
SAVE_RE = re.compile(r"^data\d+\.dat$")

# ====================================================================== utilitaires
class Abort(Exception):
    """clean stop of a step: message for the log + (optional) alert window"""
    def __init__(self, msg, title=_T("common.step_interrupted"), level="err", alert=True):
        super().__init__(msg); self.msg, self.title, self.level, self.alert = msg, title, level, alert

# number, size and date formats of the interface language: (decimal mark, thousands separator, date, size units)
_FMT = {"fr": (",", " ", "%d/%m/%Y", ("o", "Ko", "Mo", "Go")), "de": (",", ".", "%d.%m.%Y", None), "es": (",", ".", "%d/%m/%Y", None),
        "it": (",", ".", "%d/%m/%Y", None), "ja": (".", ",", "%Y/%m/%d", None), "ko": (".", ",", "%Y.%m.%d", None),
        "zh": (".", ",", "%Y/%m/%d", None)}
_FMT_EN = (".", ",", "%Y-%m-%d", ("B", "KB", "MB", "GB"))
def _fmt(): return _FMT.get(UI_LANG[:2], _FMT_EN)          # by language (fr-fr, fr-be...: "fr")

def fmt_size(n):
    n = float(n or 0); dec, _sep, _d, units = _fmt(); units = units or _FMT_EN[3]
    for i, u in enumerate(units):
        if n < 1024 or i == len(units) - 1:
            return f"{n:.0f} {u}" if i == 0 else f"{n:.1f} {u}".replace(".", dec)
        n /= 1024

def fmt_dt(ts):
    return datetime.datetime.fromtimestamp(ts).strftime(_fmt()[2] + " %H:%M:%S")

def fmt_dt_short(ts):
    return datetime.datetime.fromtimestamp(ts).strftime(_fmt()[2] + " %H:%M")

def stamp_to_ts(name, fallback=0):
    try: return datetime.datetime.strptime(name, "%Y%m%d_%H%M%S").timestamp()
    except Exception: return fallback

def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for ch in iter(lambda: f.read(1 << 20), b""): h.update(ch)
    return h.hexdigest()

def _popen_kwargs(quiet=False):
    kw = dict(stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL if quiet else subprocess.PIPE, stderr=subprocess.DEVNULL if quiet else subprocess.STDOUT)
    if IS_WIN:
        si = subprocess.STARTUPINFO(); si.dwFlags |= subprocess.STARTF_USESHOWWINDOW; si.wShowWindow = 0
        kw["startupinfo"] = si; kw["creationflags"] = 0x08000000        # no black window
    return kw

CANCEL = threading.Event()          # "Cancel" button: stops the running command and the downloads
CLOSING = threading.Event()         # the tool is closing: no program is started any more
PROCS = set()

def cancel_all():
    CANCEL.set()
    for pr in list(PROCS): _kill_tree(pr)

# Reading the output of the programs started (adb, java). Three methods, the first one that works on this PC is kept:
#   "pipe": pipe (normal); "file": output in a temporary file; "cmd": redirection made by cmd.exe itself.
# (On some Windows PCs, an exe without console receives nothing through the pipe: java -version answers "code 0" without text.)
_CAPTURE = {}

def _kill_tree(p):
    try:
        if IS_WIN: subprocess.call(["taskkill", "/F", "/T", "/PID", str(p.pid)], **_popen_kwargs(quiet=True))
    except Exception: pass
    try: p.kill()
    except Exception: pass

def _split_lines(buf, out, on_line, final=False):
    """splits buf into lines ('\r' = progress); returns the unfinished rest"""
    while True:
        m = re.search(rb"\r\n|\r|\n", buf)                     # Windows: end of line "\r\n"; "\r" alone = progress line
        if not m: break
        if m.group() == b"\r" and m.end() == len(buf) and not final: break      # "\r" at the end of a chunk: wait for the rest (maybe "\n")
        line, sep, buf = buf[:m.start()], m.group(), buf[m.end():]
        txt = line.decode("utf-8", "replace")
        if not txt.strip(): continue
        prog = (sep == b"\r")
        if not prog: out.append(txt)
        if on_line: on_line(txt, prog)
    if final and buf.strip():
        txt = buf.decode("utf-8", "replace"); out.append(txt)
        if on_line: on_line(txt, False)
        buf = b""
    return buf

def _run_raw(mode, args, on_line=None, cwd=None, timeout=None):
    if CLOSING.is_set(): return 1, _T("common.tool_closing")
    args = [str(a) for a in args]
    tmp = None
    try:
        if mode == "pipe":
            p = subprocess.Popen(args, cwd=cwd, **_popen_kwargs())
        else:
            fd, tmp = tempfile.mkstemp(prefix="dq_sortie_", suffix=".txt"); os.close(fd)
            if mode == "file":
                with open(tmp, "wb") as fh:
                    kw = _popen_kwargs(); kw["stdout"], kw["stderr"] = fh, fh
                    p = subprocess.Popen(args, cwd=cwd, **kw)
            else:                                              # "cmd": cmd.exe opens the output file itself
                line = 'cmd.exe /d /s /c "' + subprocess.list2cmdline(args) + ' > "' + tmp + '" 2>&1"'
                kw = _popen_kwargs(); kw.pop("stdout"); kw.pop("stderr")
                p = subprocess.Popen(line, cwd=cwd, **kw)
    except FileNotFoundError as e:
        return 127, _F("common.program_not_found", e)
    except OSError as e:
        return 126, _F("common.unable_run_command", e)
    timer = None
    PROCS.add(p)
    if timeout:
        timer = threading.Timer(timeout, lambda: _kill_tree(p)); timer.daemon = True; timer.start()
    out, buf = [], b""
    try:
        if mode == "pipe":
            while True:
                ch = p.stdout.read1(4096) if hasattr(p.stdout, "read1") else p.stdout.read(1)
                if not ch: break
                buf = _split_lines(buf + ch, out, on_line)
            p.wait()
        else:
            with open(tmp, "rb") as fr:
                while True:
                    done = p.poll() is not None
                    ch = fr.read()
                    if ch: buf = _split_lines(buf + ch, out, on_line)
                    if done:
                        ch = fr.read()
                        if ch: buf = _split_lines(buf + ch, out, on_line)
                        break
                    time.sleep(0.05)
        _split_lines(buf, out, on_line, final=True)
    finally:
        PROCS.discard(p)
        if timer: timer.cancel()
        if tmp:
            try: os.unlink(tmp)
            except Exception: pass
    if CANCEL.is_set(): raise Abort(_T("common.step_cancelled"), _T("common.cancelled"), "warn", alert=False)
    return p.returncode, "\n".join(out)

def capture_mode():
    """chooses (once) the method that really receives the text of the programs on this PC"""
    if "mode" not in _CAPTURE and os.environ.get("DQTOOL_CAPTURE") in ("pipe", "file", "cmd"):
        _CAPTURE.update(mode=os.environ["DQTOOL_CAPTURE"], tries=["forced (tests)"])
    if "mode" not in _CAPTURE:
        mode, tries = "pipe", []
        if IS_WIN:
            for m in ("pipe", "file", "cmd"):
                try: rc, out = _run_raw(m, ["cmd.exe", "/d", "/c", "echo DQ_SONDE_OK"], timeout=30)
                except Abort: raise
                except Exception as e: rc, out = -1, f"{type(e).__name__}: {e}"
                tries.append(f"{m}: code {rc}, {(_T("common.text_received") if 'DQ_SONDE_OK' in out else _T("common.nothing_received"))}")
                if "DQ_SONDE_OK" in out: mode = m; break
        _CAPTURE.update(mode=mode, tries=tries)
    return _CAPTURE["mode"]

def run_cmd(args, on_line=None, cwd=None, timeout=None):
    """Runs a command. Returns (code, output). on_line(text, is_progress) is called for each line ('\\r' = progress)."""
    return _run_raw(capture_mode(), args, on_line, cwd, timeout)

class LogWriter(io.TextIOBase):
    """replaces sys.stdout during step 2: the print() of the script go to the log"""
    def __init__(self, cb): self.cb, self.buf = cb, ""
    def writable(self): return True
    def write(self, s):
        if CANCEL.is_set(): raise Abort(_T("common.step_cancelled"), _T("common.cancelled"), "warn", alert=False)
        self.buf += s
        while "\n" in self.buf:
            line, self.buf = self.buf.split("\n", 1)
            if line.strip(): self.cb(line.rstrip())
        return len(s)
    def flush(self):
        if self.buf.strip(): self.cb(self.buf.rstrip())
        self.buf = ""

# ====================================================================== folders of version 1.26 and older (French names)
OLD_DEPS_DIR, OLD_GAMES_DIR = APP_DIR / "d\u00e9pendances", APP_DIR / "jeux"
OLD_DEPS_NAMES = {"dq_patch_outil.json": "settings.json", "journal.txt": "log.txt", "erreurs.txt": "errors.txt"}
OLD_GAME_NAMES = (("textes", "texts"), ("fabrication", "build"), ("ecran_titre", "title_screen"), ("signes", "signed"), ("etat.json", "state.json"),
                  ("texts/anciens", "texts/old"), ("texts/rapport_etape3.txt", "texts/step3_report.txt"),
                  ("build/rapport_build.txt", "build/build_report.txt"), ("build/reprises_approchees.txt", "build/approximate_reuse.txt"),
                  ("title_screen/ecran_titre_fr.bin", "title_screen/title_screen_fr.bin"), ("title_screen/cle.txt", "title_screen/key.txt"),
                  ("title_screen/images/taptostart_fr.png", "title_screen/images/tap_to_start_fr.png"),
                  # names of version 1.29 and older: language code fr -> fr-fr
                  ("title_screen/title_screen_fr.bin", "title_screen/title_screen_fr-fr.bin"),
                  ("title_screen/images/tap_to_start_fr.png", "title_screen/images/tap_to_start_fr-fr.png"),
                  ("title_screen/images/subtitle_fr.png", "title_screen/images/subtitle_fr-fr.png"))
VERSION_DIR_RE = re.compile(r"^v\d+(_\d+)*_[0-9a-f]{10}(\.tmp\d+)?$")    # folders of an installed version of the tool

def _move(src, dst, moved, left, label):
    if not src.exists() or dst.exists(): return
    try:
        dst.parent.mkdir(parents=True, exist_ok=True)
        try: src.rename(dst)
        except OSError:
            if src.name != "platform-tools": raise
            adb = src / ("adb.exe" if IS_WIN else "adb")                 # adb server still running from this folder: stopped
            try: subprocess.run([str(adb), "kill-server"], timeout=10, **_popen_kwargs(quiet=True))
            except Exception: pass
            time.sleep(1); src.rename(dst)
        moved.append(label)
    except Exception as e: left.append(f"{label} ({type(e).__name__} : {e})")

def migrate_layout():
    """renames once the French folders and files of version 1.26 and older ("dépendances", "jeux"...) to their English
    names. Returns (moved, not moved)."""
    moved, left = [], []
    if OLD_DEPS_DIR.is_dir():
        for c in list(OLD_DEPS_DIR.iterdir()):
            if VERSION_DIR_RE.match(c.name):                         # old installed version of the tool: not needed any more
                shutil.rmtree(c, ignore_errors=True); continue
            new = OLD_DEPS_NAMES.get(c.name, c.name)
            _move(c, DEPS_DIR / new, moved, left, f"{OLD_DEPS_DIR.name}\\{c.name}")
        try: OLD_DEPS_DIR.rmdir()
        except Exception: pass
    if OLD_GAMES_DIR.is_dir():
        if not GAMES_DIR.exists(): _move(OLD_GAMES_DIR, GAMES_DIR, moved, left, OLD_GAMES_DIR.name)
        else:
            for c in list(OLD_GAMES_DIR.iterdir()): _move(c, GAMES_DIR / c.name, moved, left, f"{OLD_GAMES_DIR.name}\\{c.name}")
            try: OLD_GAMES_DIR.rmdir()
            except Exception: pass
    for g in GAMES:
        root = GAMES_DIR / f"DQ{g}"
        try: (root / "journal.txt").unlink()                           # per-game log of old versions, no longer written
        except Exception: pass
        for old, new in OLD_GAME_NAMES: _move(root / old, root / new, moved, left, f"DQ{g}\\{old}".replace("/", "\\"))
        for f in (root / "texts").glob(f"DQ{g}_textes_du_jeu*.json"):
            _move(f, f.with_name(f.name.replace("_textes_du_jeu", "_game_texts")), moved, left, f"DQ{g}\\{f.name}")
    if FROZEN and (APP_DIR / "DQ456_Tool.exe").is_file():          # exe of version 1.29 and older (old name of the tool): removed
        for f in [APP_DIR / "DQ_Patch_FR.exe", APP_DIR / "DQ_Patch_FR_new.exe"] + list(APP_DIR.glob("DQ_Patch_FR.exe.old*")):
            try:
                if f.is_file(): f.unlink(); moved.append(f"{f.name} -> DQ456_Tool.exe")
            except Exception: pass
    return moved, left

# ====================================================================== configuration (remembered ROMs)
ROM_DIR_DEFAULT = "..\\roms"         # ROM folder at the first opening: relative to the settings folder, i.e. "roms" next to the exe
class Config:
    def __init__(self):
        self.d = {"roms": {}, "title": {}}
        try: self.d.update(json.loads(CONFIG_PATH.read_text(encoding="utf-8")))
        except Exception: pass
    def save(self):
        try:
            CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
            CONFIG_PATH.write_text(json.dumps(self.d, ensure_ascii=False, indent=1), encoding="utf-8")
        except Exception: pass
    def rom(self, g): return self.d.setdefault("roms", {}).get(str(g), "")
    def rom_dir(self):
        """ROM folder (absolute path); a relative value is relative to the settings folder (dependencies)"""
        v = self.d.get("rom_dir", "")
        if not v: return ""
        p = Path(v.replace("\\", os.sep).replace("/", os.sep))
        return str(p if p.is_absolute() else (CONFIG_PATH.parent / p).resolve())
    def set_rom_dir(self, p):
        """the "roms" folder next to the exe is stored as ..\\roms (relative): it follows the tool if its folder is moved"""
        try: next_to_exe = Path(p).resolve() == (APP_DIR / "roms").resolve()
        except Exception: next_to_exe = False
        self.d["rom_dir"] = ROM_DIR_DEFAULT if next_to_exe else str(p); self.save()
    def set_rom(self, g, p): self.d.setdefault("roms", {})[str(g)] = str(p); self.save()
    def title(self, g): return bool(self.d.setdefault("title", {}).get(str(g), True))
    def set_title(self, g, v): self.d.setdefault("title", {})[str(g)] = bool(v); self.save()

# ====================================================================== texts of the game (complete JSON)
# Step 2: the script of the game builds the "base" French version (build folder), then the tool writes ALL its texts
# to texts\DQx_game_texts.json. Step 3: the texts of this file (edited or not) are put as they are in the APKs.
def game_texts_json(F): return F.texts / f"DQ{F.g}_game_texts.json"
MSG_RE = re.compile(r"assets/msg/en/(b\d+\.mpt)")
PACK = "split_UnityDataAssetPack.apk"
TITLE_BUNDLE = "assets/bin/Data/datapack.unity3d"          # bundle of the logo and of "Tap to Start" (title screen option)

def mpt_parse(b):
    assert b[:4] == b"MPT0", "not an MPT0 file"
    size, h2, h3, cnt, tbl, h6, h7 = struct.unpack("<7I", b[4:32])
    base = (tbl + cnt * 6 + 3) & ~3
    msgs = []
    for i in range(cnt):
        mid, ln, off = struct.unpack("<HHH", b[tbl + i * 6: tbl + i * 6 + 6])
        s = base + off * 4
        end = s + ln
        tail_end = (end - base + 3) // 4 * 4 + base          # original padding bytes
        msgs.append((mid, b[s:end], b[end:tail_end]))
    return dict(h2=h2, h3=h3, h6=h6, tbl=tbl, msgs=msgs)

def mpt_build(p, msgs):
    cnt, tbl = len(msgs), p["tbl"]
    base = (tbl + cnt * 6 + 3) & ~3
    body, ents = bytearray(), []
    for mid, m, tail in msgs:
        ents.append((mid, len(m), len(body) // 4))
        body += m
        need = (-len(body)) % 4
        t = (tail or b"")[:need]
        body += t + b"\xfe" * (need - len(t))
    head = bytearray(b"\xfe" * base)
    tb = b"".join(struct.pack("<HHH", *e) for e in ents)
    head[tbl:tbl + len(tb)] = tb
    total = base + len(body)
    head[0:32] = b"MPT0" + struct.pack("<7I", total, p["h2"], p["h3"], cnt, tbl, p["h6"], total - base)
    return bytes(head) + bytes(body)

# ------------------------------------------------------------------ text conversions DS -> mobile

def dec(b):
    """bytes of a message -> (text, invalid bytes replaced by �, in order)"""
    out, bad, i = [], [], 0
    while True:
        try: out.append(b[i:].decode("utf-8")); break
        except UnicodeDecodeError as e:
            out.append(b[i:i + e.start].decode("utf-8")); bad.append(b[i + e.start:i + e.end]); out.append("\ufffd"); i += e.end
    return "".join(out), bad

def enc(t, bad):
    """text -> bytes; the � get back the original bytes (special prefixes of some labels)"""
    parts = t.split("\ufffd")
    if bad and len(parts) == len(bad) + 1:
        return b"".join(p.encode("utf-8") + (bad[k] if k < len(bad) else b"") for k, p in enumerate(parts))
    return t.encode("utf-8")

def pack_texts(apk):
    """{file: {number: bytes}} of the messages of an asset pack"""
    res = {}
    with zipfile.ZipFile(apk) as z:
        for n in z.namelist():
            m = MSG_RE.fullmatch(n)
            if m: res[m.group(1)] = {mid: t for mid, t, _ in mpt_parse(z.read(n))["msgs"]}
    return res

def write_texts_json(g, dest, fr_apk, en_apk, origins=None):
    """writes all the texts of the game (French version of step 2) to dest, sorted by file then by number"""
    fr, en = pack_texts(fr_apk), pack_texts(en_apk)
    data = {"readme": [
        _F("texts.all_texts_step", GAMES[g]['name']),
        _T("texts.sorted_file_number"),
        _T("texts.fix_text_only"),
        _T("texts.variable_name_number"),
        _T("texts.double_quote_text"),
        _T("texts.running_step_2"),
        _T("texts.all_rules_codes"),
        _T("texts.origin_rom_official")],
        "game": GAMES[g]["name"], "tool": VERSION, "texts": {}}
    for name in sorted(fr):
        d = data["texts"][name] = {}
        for mid in sorted(fr[name]):
            fb, eb = fr[name][mid], en.get(name, {}).get(mid, b"")
            o = (origins or {}).get(name, {}).get(str(mid)) or ("english" if fb == eb else "french")
            e = re.sub(r"[ \t]*\r?\n(?!@c)[ \t]*", " ", dec(eb)[0])
            d[str(mid)] = {"english": e, "text": dec(fb)[0], "origin": o}
    tmp = Path(str(dest) + ".tmp")
    tmp.parent.mkdir(parents=True, exist_ok=True)
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, dest)

def font_tab(z):
    try:
        n = next(x for x in z.namelist() if x.endswith("English.font"))
        return struct.unpack_from("<65536I", z.read(n), 28)
    except Exception: return None

def font_adv(z, tab=None):
    """width of the characters of the game font (None if unreadable)"""
    tab = tab or font_tab(z)
    if tab is None: return None
    def adv(ch):
        o = 0x20 if ord(ch) == 0xA0 else ord(ch)
        if o < 0x20 or o >= 65536: return 0
        v = tab[o] >> 24
        return (v & 0x7F) if v else 12
    return adv

def text_w(t, adv):
    w = 0
    for part in re.split(r"(%a\d{6})", t):
        w += 80 if re.fullmatch(r"%a\d{6}", part) else sum(adv(c) for c in re.sub(r"%[A-Za-z]\d*|@[a-z]@?|@\d|@|㈡|㈢", "", part))
    return w

def _body(t): return re.sub(r"(\r?\n)?@c\d+@$", "", re.sub(r"^@a[^@]*@b", "", t))
def too_wide(cur, new, adv):
    """line wider than the text of step 2 (the game does not re-wrap these texts)"""
    if new.startswith("@a") and "\n" not in _body(cur): return False          # dialogue that the game wraps itself
    lines = lambda t: re.split(r"\r?\n|;", _body(t))
    return max(text_w(l, adv) for l in lines(new)) > max(text_w(l, adv) for l in lines(cur)) + 4

def verb_check(cur, new):
    """reason why a text edited by hand is refused (None: accepted)"""
    if not isinstance(new, str) or not new.strip():
        return _T("texts.empty_text")
    if cur.startswith("@a") and not re.match(r"^@a[^@]*@b", new):
        return _T("texts.b_dialogue_header")
    fc, fn = re.search(r"@c\d+@$", cur), re.search(r"@c\d+@$", new)
    if fc and not fn:
        return _F("texts.end_message_missing", fc.group())
    if re.match(r"^@[0-9]", cur) and not re.match(r"^@[0-9]", new):
        return _T("texts.name_must_keep")
    return None

def fmt_int(n): return f"{n:,}".replace(",", _fmt()[1])

def step3_report(g, rep):
    """report of step 3 (texts\\step3_report.txt): first what was done, then what needs a look"""
    L = [_F("patch.step_3_patch", GAMES[g]['name'], fmt_dt(time.time())), "=" * 70, ""]
    tot = rep["chg"] + rep["same"] + len(rep["refused"]) + rep["missing"]
    L += [_T("patch.summary"),
          _F("patch.game_texts", fmt_int(tot)),
          _F("patch.changes_applied_texts", fmt_int(rep['chg'])),
          _F("patch.texts_identical_step", fmt_int(rep['same']))]
    if rep["missing"]: L.append(_F("patch.texts_missing_file", fmt_int(rep['missing'])))
    if rep["refused"]: L.append(_F("patch.changes_not_applied", len(rep['refused'])))
    L.append("")
    if not rep["refused"] and not rep["wide"] and not rep["chars"]:
        L += [_T("patch.everything_fine_translated"), _T("patch.next_extract_saves"), ""]
    else:
        L += [_T("patch.translated_version_ready"), ""]
    def item_line(x):                               # "file#number[\treason]"
        f, _, rest = x.partition("#"); n, _, why = rest.partition("\t")
        s = _F("patch.no", f, n)
        return _F("common.label_value", s, why) if why else s
    def sec(title, expl, items):
        if not items: return
        L.extend([f"{title} ({len(items)})", "-" * 70] + ["  " + e for e in expl] + [""] + ["  " + item_line(x) for x in items] + [""])
    sec(_T("patch.changes_applied"), [_T("patch.texts_file_differ")], rep["chg_keys"])
    sec(_T("patch.check_game_line"), [_T("patch.line_these_texts"),
        _T("patch.if_so_add")], rep["wide"])
    sec(_T("patch.fix_characters_missing"), [_T("patch.these_characters_not"),
        _T("patch.text_applied_anyway")], rep["chars"])
    sec(_T("patch.fix_changes_not"), [_T("patch.these_texts_missing"),
        _T("patch.text_prepared_step")], rep["refused"])
    return "\n".join(L) + "\n"

def apply_texts(src_dir, texts, out_dir, log=None, extra=None):
    """APKs of src_dir -> out_dir, with the texts of `texts` ({file: {number: {text}}}) put as they are
    and the files of `extra` ({name in the asset pack: bytes}, e.g. the title screen) replaced"""
    rep = dict(chg=0, same=0, refused=[], wide=[], missing=0, chars=[], chg_keys=[])
    out_dir.mkdir(parents=True, exist_ok=True)
    newf = {}
    with zipfile.ZipFile(src_dir / PACK) as zin:
        tab = font_tab(zin); adv = font_adv(zin, tab)
        for info in zin.infolist():
            m = MSG_RE.fullmatch(info.filename)
            if not m: continue
            name = m.group(1); d = texts.get(name) if isinstance(texts.get(name), dict) else {}
            p = mpt_parse(zin.read(info)); msgs = list(p["msgs"]); changed = False
            for j, (mid, dat, tail) in enumerate(msgs):
                e = d.get(str(mid))
                t = e.get("text", e.get("texte")) if isinstance(e, dict) else (e if isinstance(e, str) else None)       # "texte": file of version 1.26
                if not isinstance(t, str): rep["missing"] += 1; continue
                cur, bad = dec(dat)
                if t == cur: rep["same"] += 1; continue
                why = verb_check(cur, t)
                if why: rep["refused"].append(f"{name}#{mid}\t{why}"); continue
                msgs[j] = (mid, enc(t, bad), b""); changed = True; rep["chg"] += 1; rep["chg_keys"].append(f"{name}#{mid}")
                if adv and too_wide(cur, t, adv): rep["wide"].append(f"{name}#{mid}")
                if tab:
                    miss = sorted({c for c in t if c not in cur and c not in "\r\n\t\u3221\u3222\xa0" and (ord(c) >= 65536 or not tab[ord(c)])})
                    if miss: rep["chars"].append(f"{name}#{mid}\t{' '.join(miss)}")
            if changed:
                data = mpt_build(p, msgs)
                assert [i for i, _, _ in mpt_parse(data)["msgs"]] == [i for i, _, _ in p["msgs"]], name
                newf[info.filename] = data
        for name, data in (extra or {}).items():
            if name in zin.namelist(): newf[name] = data
        if newf:
            with zipfile.ZipFile(out_dir / PACK, "w") as zout:
                for info in zin.infolist():
                    zi = zipfile.ZipInfo(info.filename, info.date_time); zi.compress_type = info.compress_type; zi.external_attr = info.external_attr
                    if info.filename in newf: zout.writestr(zi, newf[info.filename]); continue
                    with zin.open(info) as fi, zout.open(zi, "w", force_zip64=info.file_size > 0x7FFFFFFF) as fo: shutil.copyfileobj(fi, fo, 1 << 20)
    for f in sorted(src_dir.glob("*.apk")):
        if f.name == PACK and newf: continue
        shutil.copy2(f, out_dir / f.name)
    return rep

# ====================================================================== ROM DS
def read_rom_header(path):
    """(game code, title) read in the header of the ROM (.nds, or first .nds of a .zip)"""
    p = Path(path)
    if not p.is_file(): raise ValueError(_T("rom.file_not_found"))
    if p.suffix.lower() == ".zip":
        with zipfile.ZipFile(p) as z:
            nds = [i for i in z.infolist() if i.filename.lower().endswith(".nds")]
            if not nds: raise ValueError(_T("rom.zip_not_contain"))
            with z.open(nds[0]) as f: head = f.read(0x20)
    else:
        with open(p, "rb") as f: head = f.read(0x20)
    if len(head) < 0x20: raise ValueError(_T("rom.file_too_small"))
    code = head[12:16].decode("ascii", "replace")
    title = head[:12].rstrip(b"\0").decode("ascii", "replace")
    if not re.fullmatch(r"[A-Z0-9]{4}", code): raise ValueError(_T("rom.unreadable_header_not"))
    return code, title

_STAT_CACHE = {}
def stat_cached(kind, path, fn):
    """result of fn(path), computed again only if the file changed (size, date)"""
    try: st = os.stat(path); key = (kind, str(path), st.st_size, st.st_mtime_ns)
    except OSError: return fn(path)
    if key not in _STAT_CACHE:
        if len(_STAT_CACHE) > 200: _STAT_CACHE.clear()
        _STAT_CACHE[key] = fn(path)
    return _STAT_CACHE[key]

def check_rom_for(g, path):
    """(ok, game recognised, message)"""
    return stat_cached(("rom", g), path, lambda p: _check_rom_for(g, p))

def _check_rom_for(g, path):
    try: code, title = read_rom_header(path)
    except Exception as e: return False, None, str(e)
    other = ROM_CODES.get(code)
    if other == g: return True, g, _F("rom.valid_european_rom", GAMES[g]['rom_label'])
    if other is not None: return False, other, _F("rom.rom_not", GAMES[other]['name'], code, GAMES[g]['name'])
    base = GAMES[g]["rom_code"][:3]
    if code[:3] == base: return False, None, _F("rom.rom_but_not", GAMES[g]['name'], code, GAMES[g]['rom_code'])
    return False, None, _F("rom.not_rom_code", GAMES[g]['name'], code, GAMES[g]['rom_code'])

def scan_rom_dir(d):
    """European ROMs of DQ4/5/6 in folder d (then its direct subfolders): ({game: path}, {game: message if only another region is present})"""
    found, other = {}, {}
    d = Path(d)
    def look(folder):
        try: files = sorted((f for f in folder.iterdir() if f.is_file() and f.suffix.lower() in (".nds", ".zip")), key=lambda p: (p.suffix.lower() != ".nds", p.name.lower()))
        except Exception: return
        for f in files:
            try: code, _ = read_rom_header(f)
            except Exception: continue
            g = ROM_CODES.get(code)
            if g: found.setdefault(g, str(f)); continue
            for g2, G2 in GAMES.items():
                if code[:3] == G2["rom_code"][:3] and g2 not in other:
                    other[g2] = _F("rom.rom_another_region", f.name, G2['name'], code, G2['rom_label'])
    if not d.is_dir(): return found, other
    look(d)
    if len(found) < len(GAMES):
        try: subs = sorted(p for p in d.iterdir() if p.is_dir())[:60]
        except Exception: subs = []
        for sd in subs:
            look(sd)
            if len(found) == len(GAMES): break
    return found, other

# ====================================================================== dependances
def find_adb():
    ov = os.environ.get("DQTOOL_ADB")
    if ov and Path(ov).exists(): return Path(ov)
    loc = DEPS_DIR / "platform-tools" / ("adb.exe" if IS_WIN else "adb")
    if loc.exists(): return loc
    w = shutil.which("adb")
    return Path(w) if w else None

def find_java():
    ov = os.environ.get("DQTOOL_JAVA")
    if ov and Path(ov).exists(): return Path(ov)
    jd = DEPS_DIR / "java"
    if jd.is_dir():
        for d in sorted(jd.iterdir()):
            j = d / "bin" / ("java.exe" if IS_WIN else "java")
            if j.exists(): return j
    w = shutil.which("java")
    return Path(w) if w else None

def signer_path(): return DEPS_DIR / "uber-apk-signer.jar"

JAVA_TIMEOUT = 90          # 1st launch of a freshly downloaded Java: the antivirus scans it, this can take time

def java_probe(java):
    """(major version or None, return code, output, timeout reached) of `java -version`"""
    t0 = time.time()
    rc, out = run_cmd([java, "-version"], timeout=JAVA_TIMEOUT)
    slow = time.time() - t0 >= JAVA_TIMEOUT - 1
    m = re.search(r'version "?(\d+)(?:\.(\d+))?', out)
    if not m and rc == 0:                              # nothing read: version written in java/<folder>/release (JAVA_VERSION="17.0.16")
        try: m = re.search(r'JAVA_VERSION="(\d+)(?:\.(\d+))?', (Path(java).resolve().parent.parent / "release").read_text(encoding="utf-8", errors="replace"))
        except Exception: m = None
    if not m: return None, rc, out, slow
    a, b = int(m.group(1)), m.group(2)
    return (int(b) if a == 1 and b else a), rc, out, slow

_LIBS = {}
TITLE_MODS = ("UnityPy", "PIL", "numpy")
def _sound_stand_in():
    """UnityPy imports fmod_toolkit (sound conversion with the FMOD library, which is not free): the tool never converts
    sounds and leaves it out of the exe. A stand-in module lets UnityPy load without it."""
    import importlib.util, types
    try:
        if importlib.util.find_spec("fmod_toolkit") is not None: return
    except Exception: pass
    m = types.ModuleType("fmod_toolkit")
    def no_sound(*a, **k): raise RuntimeError("sound conversion is not part of this tool")
    m.raw_to_wav = m.sound_to_wav = m.subsound_to_wav = m.get_pyfmodex_system_instance = no_sound
    sys.modules["fmod_toolkit"] = m
_sound_stand_in()

def title_libs():
    """(available, detail): modules of the logo / title screen option (part of the exe, or of the Python running the sources).
    Does not load them (fast: called by the interface)."""
    if "r" not in _LIBS:
        import importlib.util
        miss = []
        for mod in TITLE_MODS:
            try: ok = importlib.util.find_spec(mod) is not None
            except Exception: ok = False
            if not ok: miss.append({"PIL": "pillow"}.get(mod, mod))
        _LIBS["r"] = (not miss, _T("deps.unitypy_pillow_numpy") if not miss else _T("deps.missing") + ", ".join(miss))
    return _LIBS["r"]

def ensure_title_modules():
    """loads UnityPy / Pillow / numpy; returns (ok, detail)"""
    bad = []
    for mod in TITLE_MODS:
        try: __import__(mod)
        except Exception as e: bad.append(f"{mod} ({type(e).__name__} : {e})")
    return (not bad), (_T("deps.unitypy_pillow_numpy_loaded") if not bad else _T("deps.not_load") + " ; ".join(bad))

def check_deps():
    """list of dict(key, name, ok (True/False/None=warning), detail, fix, required)"""
    res = []
    try: free = shutil.disk_usage(APP_DIR).free
    except Exception: free = None
    okD = free is None or free >= MIN_FREE_GB * 1024 ** 3
    res.append(dict(key="disk", name=_F("deps.disk_space_gb", MIN_FREE_GB), ok=okD, fix=False, required=True,
                    detail=(_T("deps.free") + fmt_size(free)) if free is not None else _T("deps.not_measured")))
    adb = find_adb()
    if adb:
        rc, out = run_cmd([adb, "version"], timeout=15)
        ver = re.search(r"Version (\S+)", out) or re.search(r"version (\S+)", out)
        local = str(adb).startswith(str(DEPS_DIR))
        res.append(dict(key="adb", name="SDK Platform-Tools (adb)", ok=(rc == 0), fix=False, required=True,
                        detail=(f"v{ver.group(1)} · " if ver else "") + (_T("deps.tool") if local else _F("deps.found_path", adb))))
        if rc != 0: res[-1]["detail"] = _T("deps.adb_not_start") + out[:120]; res[-1]["fix"] = True
    else:
        res.append(dict(key="adb", name="SDK Platform-Tools (adb)", ok=False, fix=True, required=True, detail=_T("deps.not_found")))
    j = find_java()
    if j:
        mj, rcj, outj, slow = java_probe(j)
        okj = bool(mj and mj >= 11)
        where = _T("deps.tool_2") if str(j).startswith(str(DEPS_DIR)) else _T("deps.installed_pc")
        if mj: dj = _F("deps.java", mj) + where + ("" if okj else _T("deps.11_newer_required"))
        elif slow: dj = _F("deps.not_answer_within", JAVA_TIMEOUT) + where
        else: dj = _T("deps.not_start") + ((outj.strip().splitlines() or [_F("deps.code", rcj)])[0][:90]) + ")" + where
        res.append(dict(key="java", name=_T("deps.java_apk_signing"), ok=okj, fix=not okj and not slow, required=not APK_ONLY,
                        detail=dj))
    else:
        res.append(dict(key="java", name=_T("deps.java_apk_signing"), ok=False, fix=True, required=not APK_ONLY, detail=_T("deps.not_found")))
    sp = signer_path()
    okS = sp.exists() and sp.stat().st_size > 100_000
    res.append(dict(key="signer", name=_T("deps.uber_apk_signer"), ok=okS, fix=not okS, required=not APK_ONLY,
                    detail=fmt_size(sp.stat().st_size) if okS else _T("deps.not_found")))
    okL, dl = title_libs()
    res.append(dict(key="libs", name=_T("deps.logo_title_screen_option"), ok=True if okL else None, fix=False, required=False,
                    detail=dl))
    return res

def download(url, dest, progress=None, log=None):
    """downloads url -> dest (.part file then renamed); progress(bytes, total)"""
    dest = Path(dest); part = dest.with_name(dest.name + ".part")
    dest.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (DQ456_Tool)"})
    try:
        ctx = ssl.create_default_context()
        with urllib.request.urlopen(req, timeout=60, context=ctx) as r, open(part, "wb") as f:
            total = int(r.headers.get("Content-Length") or 0); got = 0
            while True:
                if CANCEL.is_set(): raise Abort(_T("deps.download_cancelled"), _T("common.cancelled"), "warn", alert=False)
                ch = r.read(1 << 16)
                if not ch: break
                f.write(ch); got += len(ch)
                if progress: progress(got, total)
    except Exception as e:
        try: part.unlink()
        except Exception: pass
        if isinstance(e, Abort): raise
        raise Abort(_F("deps.download_failed_check", type(e).__name__, e), _T("deps.download_failed"))
    os.replace(part, dest)
    return dest

def unzip_to(zpath, dest):
    dest = Path(dest); dest.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zpath) as z:
        bad = z.testzip()
        if bad: raise Abort(_F("deps.downloaded_archive_corrupted", bad), _T("deps.corrupted_archive"))
        z.extractall(dest)
        if not IS_WIN:                                              # keeps the execution rights (adb, java) outside Windows
            for i in z.infolist():
                mode = (i.external_attr >> 16) & 0o777
                if mode & 0o111 and not i.is_dir():
                    try: os.chmod(Path(dest) / i.filename, mode)
                    except Exception: pass

# ====================================================================== embedded data (build scripts, translations, images)
def payload_bytes():
    try: return base64.b64decode("".join(PAYLOAD_B64.split())) if PAYLOAD_B64.strip() else b""
    except Exception: return b""

_ASSETS = None
def assets_dir():
    """folder containing DQx_patch_fr-fr\\ (script, translations, images): variable DQTOOL_ASSETS (tests), otherwise the
    data embedded in the program, extracted once to the temporary folder"""
    global _ASSETS
    if _ASSETS: return _ASSETS
    c = os.environ.get("DQTOOL_ASSETS")
    if c and (Path(c) / "DQ4_patch_fr-fr").is_dir(): _ASSETS = Path(c); return _ASSETS
    raw = payload_bytes()
    if not raw: raise Abort(_T("patch.program_incomplete_download"), _T("patch.missing_data"))
    h = hashlib.sha256(raw).hexdigest()[:10]
    last = None
    for base in (Path(tempfile.gettempdir()), DEPS_DIR):
        d = base / f"DQ456_Tool_data_{h}"
        try:
            if not (d / ".ok").exists():
                shutil.rmtree(d, ignore_errors=True); d.mkdir(parents=True)
                with zipfile.ZipFile(io.BytesIO(raw)) as z: z.extractall(d)
                (d / ".ok").write_text("ok")
            _ASSETS = d; return d
        except Exception as e: last = e
    raise Abort(_F("patch.unable_extract_patch", last), _T("patch.missing_data"))

# ====================================================================== telephone (adb)
ADB_ERRORS = [
    (r"no devices/emulators found|device '.*' not found|no devices found|device not found", _T("phone.phone_unplugged_not")),
    (r"device unauthorized|unauthorized", _T("phone.phone_not_authorised")),
    (r"device offline|offline", _T("phone.phone_offline_adb")),
    (r"more than one device|multiple devices", _T("phone.several_devices_plugged")),
    (r"closed|protocol fault|error: device", _T("phone.connection_phone_lost")),
]
def adb_error(out):
    for pat, msg in ADB_ERRORS:
        if re.search(pat, out or "", re.I): return msg
    return None

_SERVER = set()
_SERVER_OURS = set()                 # adb servers started by the tool: stopped when it closes (not those already started before it)
def _adb_port_open():
    import socket
    try: port = int(os.environ.get("ANDROID_ADB_SERVER_PORT") or 5037)
    except ValueError: port = 5037
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=0.5): return True
    except OSError: return False

def stop_own_processes():
    """the tool is closing: stops the programs it started (running commands, adb server if it started it)"""
    CLOSING.set(); CANCEL.set()
    for pr in list(PROCS): _kill_tree(pr)
    for key in list(_SERVER_OURS):
        try: subprocess.run([key, "kill-server"], timeout=8, **_popen_kwargs(quiet=True))
        except Exception: pass
        _SERVER_OURS.discard(key)

def ensure_adb_server(adbp):
    """starts the adb server once, WITHOUT output pipe (otherwise, on Windows, the server inherits the pipe and reading never ends)"""
    key = str(adbp)
    if key in _SERVER or CLOSING.is_set(): return
    before = _adb_port_open()
    kw = dict(stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if IS_WIN:
        si = subprocess.STARTUPINFO(); si.dwFlags |= subprocess.STARTF_USESHOWWINDOW; si.wShowWindow = 0
        kw["startupinfo"] = si; kw["creationflags"] = 0x08000000
    try:                                       # working folder: the one of adb (otherwise the server would lock the folder of the tool)
        subprocess.Popen([key, "start-server"], cwd=str(Path(key).parent) if Path(key).parent.is_dir() else None, **kw).wait(25)
    except Exception: pass
    _SERVER.add(key)
    if not before and _adb_port_open(): _SERVER_OURS.add(key)

def parse_devices(text):
    devs = []
    for ln in (text or "").splitlines():
        ln = ln.strip()
        if not ln or ln.startswith(("List of", "*", "adb server")): continue
        parts = ln.split(None, 2)
        if len(parts) < 2: continue
        m = re.search(r"model:(\S+)", parts[2] if len(parts) > 2 else "")
        devs.append(dict(serial=parts[0], state=" ".join(parts[1:2]), model=m.group(1).replace("_", " ") if m else ""))
    return devs

class Adb:
    def __init__(self, path, serial=None): self.path, self.serial = path, serial
    def cmd(self, *a, on_line=None, timeout=120):
        base = [self.path] + (["-s", self.serial] if self.serial else [])
        return run_cmd(base + list(a), on_line=on_line, timeout=timeout)
    def shell(self, *a, timeout=60): return self.cmd("shell", *a, timeout=timeout)

def parse_ls_l(out):
    """{name: size} from the output of 'ls -l' (None if unreadable)"""
    res = {}
    for ln in (out or "").splitlines():
        m = re.match(r"^[-l]\S*\s+\d+\s+\S+\s+\S+\s+(\d+)\s+\S+\s+\S+\s+(.+?)\s*$", ln.strip())
        if m: res[m.group(2)] = int(m.group(1))
    return res

def package_info(adb, pkg):
    """information on the installed game (best effort): dict(version, sig, installed)"""
    rc, out = adb.shell("pm", "path", pkg)
    paths = [l.strip()[8:].strip() for l in out.splitlines() if l.strip().startswith("package:")]
    info = dict(installed=bool(paths), paths=paths, version="", sig="")
    if paths:
        rc, d = adb.shell("dumpsys", "package", pkg, timeout=60)
        m = re.search(r"versionName=(\S+)", d); info["version"] = m.group(1) if m else ""
        m = re.search(r"signatures=PackageSignatures\{[^\[]*\[([0-9a-fA-F, ]+)\]", d) or re.search(r"(?:signing|Signing)[^\n]*\n?[^\n]*?([0-9a-f]{8,64})", d)
        info["sig"] = (m.group(1).strip() if m else "")
    return info

# ====================================================================== folder of a game (games\DQ4, DQ5, DQ6)
class GameFolder:
    def __init__(self, g):
        self.g = g
        self.root = GAMES_DIR / f"DQ{g}"
        self.apks, self.patched, self.signed = self.root / "apks", self.root / "patched_apks", self.root / "signed"
        self.saves, self.build, self.texts = self.root / "saves", self.root / "build", self.root / "texts"
        self.state_path = self.root / "state.json"
    def exists(self): return self.root.is_dir()
    def state(self):
        def rd(p):
            try: return json.loads(Path(p).read_text(encoding="utf-8"))
            except Exception: return {}
        if not self.state_path.is_file(): return {}
        return json.loads(json.dumps(stat_cached("state", self.state_path, rd)))       # copy: the caller may change it
    def set_state(self, key, **kw):
        st = self.state(); st[key] = dict(kw, date=time.time())
        self.root.mkdir(parents=True, exist_ok=True)
        try: self.state_path.write_text(json.dumps(st, ensure_ascii=False, indent=1), encoding="utf-8")
        except Exception: pass

def title_wanted(F, cfg):
    """is the logo / title screen option on (and usable) for this game?"""
    return bool(cfg.title(F.g) and title_libs()[0])

def json_edited(F):
    """was the texts file edited since step 2?"""
    J, st2 = game_texts_json(F), F.state().get("step2") or {}
    return J.is_file() and abs(J.stat().st_mtime - (st2.get("json") or 0)) > 1

def patch_stale(F, cfg=None):
    """reason why step 3 must be done again (None if up to date)"""
    st = F.state(); p, s2 = st.get("patch"), st.get("step2")
    if not p or not s2: return None
    J = game_texts_json(F)
    if s2.get("date", 0) > p.get("date", 0): return _T("texts.step_2_redone")
    if J.is_file() and abs(J.stat().st_mtime - (p.get("json") or 0)) > 1: return _T("texts.texts_changed_since")
    if cfg is not None and bool(p["title"] if "title" in p else s2.get("title")) != title_wanted(F, cfg): return _T("texts.fr_title_screen")
    return None

def pack_patched(g, path): return stat_cached(("pack", g), path, lambda p: _pack_patched(g, p))
def _pack_patched(g, path):
    """True/False depending on whether the asset pack contains the patch marker; None if the archive is unreadable"""
    try:
        with zipfile.ZipFile(path) as z: names = set(z.namelist())
        m = GAMES[g]["marker"]; return m in names or m.replace("_fr-fr.txt", "_fr.txt") in names     # marker (_fr.txt: 1.29 and older)
    except Exception: return None

def apk_status(g, d):
    """state of a folder of APKs: dict(ok, names, total, patched, why)"""
    d = Path(d)
    names = sorted(p.name for p in d.glob("*.apk")) if d.is_dir() else []
    st = dict(ok=False, names=names, total=sum((d / n).stat().st_size for n in names), patched=None, why="", newest=0)
    if not names: st["why"] = _T("apks.no_apk"); return st
    if "base.apk" not in names: st["why"] = _T("apks.base_apk_missing"); return st
    if "split_UnityDataAssetPack.apk" not in names: st["why"] = _T("apks.split_unitydataassetpack_apk"); return st
    st["patched"] = pack_patched(g, d / "split_UnityDataAssetPack.apk")
    if st["patched"] is None: st["why"] = _T("apks.split_unitydataassetpack_apk_unreadable"); return st
    st["ok"] = True; st["newest"] = max((d / n).stat().st_mtime for n in names)
    return st

def list_backups(F):
    """backups (folders containing data*.dat), from the most recent to the oldest"""
    res = []
    if not F.saves.is_dir(): return res
    for d in F.saves.iterdir():
        if not d.is_dir(): continue
        files = sorted(f for f in d.iterdir() if f.is_file() and SAVE_RE.match(f.name))
        if not files: continue
        man = {}
        try: man = json.loads((d / "manifest.json").read_text(encoding="utf-8"))
        except Exception: pass
        res.append(dict(path=d, name=d.name, ts=stamp_to_ts(d.name, d.stat().st_mtime), files={f.name: f.stat().st_size for f in files},
                        total=sum(f.stat().st_size for f in files), device=man.get("device", ""), reason=man.get("reason", "")))
    res.sort(key=lambda b: b["ts"], reverse=True)
    return res

INSTALL_ERRORS = {
    "INSUFFICIENT_STORAGE": _T("install.not_enough_space"),
    "USER_RESTRICTED": _T("install.phone_refuses_installation"),
    "UPDATE_INCOMPATIBLE": _T("install.another_version_game"),
    "ALREADY_EXISTS": _T("install.game_still_installed"),
    "VERSION_DOWNGRADE": _T("install.phone_refuses_version"),
    "NO_CERTIFICATES": _T("install.apks_not_signed"),
    "MISSING_SPLIT": _T("install.part_apks_missing"),
    "VERIFICATION_FAILURE": _T("install.phone_blocked_installation"),
    "INVALID_APK": _T("install.apk_invalid_incomplete"),
}
def install_hint(out):
    for k, v in INSTALL_ERRORS.items():
        if k in (out or ""): return v
    return None

# ====================================================================== engine: installation of the dependencies and steps of the patch
class Engine:
    """All the logic. `ui` provides: log(msg, level), prog(msg), progress(frac|None, text), ask(...), pick(...), alert(...), serial()"""
    def __init__(self, ui, cfg):
        self.ui, self.cfg = ui, cfg
    def log(self, m, level="info"): self.ui.log(m, level)

    # ---------------------------------------------------------------- dependances
    def install_deps(self, keys, ask=True):
        """downloads the dependencies `keys` (adb, java, signer) to the dependencies folder; ask=True: confirmation
        for EACH (ask=False: the agreement was already given, for all, by the startup window or the Dependencies menu)"""
        todo = [k for k in keys if k in DEP_INFO and k != "libs"]
        if not todo: self.log(_T("deps.nothing_download_all"), "ok"); return
        DEPS_DIR.mkdir(parents=True, exist_ok=True)
        self.log(_T("deps.destination_folder") + str(DEPS_DIR))
        done = 0
        for k in todo:
            nm, size, where, why = DEP_INFO[k]
            if ask and self.ui.ask(_F("deps.download", nm), _F("deps.download_place_portable", nm, why, size, DEPS_DIR / where),
                           [_T("deps.download_2"), _T("deps.skip")], default=0, cancel=1, icon="question") != 0:
                self.log(_F("deps.download_declined_can", nm), "warn"); continue
            {"adb": self._inst_adb, "java": self._inst_java, "signer": self._inst_signer}[k](); done += 1
        self.ui.progress(0, "")
        if done: self.log(_F("deps.dependency_ies_downloaded", done), "ok")

    def _dl(self, url, dest, label):
        def cb(got, tot): self.ui.progress((got / tot) if tot else None, f"{label} : {fmt_size(got)}" + (f" / {fmt_size(tot)}" if tot else ""))
        self.log(_F("deps.downloading", label)); self.log("  " + url)
        download(url, dest, cb)
        self.log(_F("deps.received", fmt_size(Path(dest).stat().st_size)), "ok")

    def _inst_adb(self):
        dest = DEPS_DIR / "platform-tools"
        old = find_adb()
        if old:
            run_cmd([old, "kill-server"], timeout=20)          # releases the files before replacing them
        work = Path(tempfile.mkdtemp(prefix="DQ456_Tool_dl_"))      # temporary files outside the folder of the exe
        z, tmp = work / "platform-tools.zip", work / "x"
        try: self._dl(URL_PLATFORM_TOOLS, z, "SDK Platform-Tools (adb)")
        except BaseException: shutil.rmtree(work, ignore_errors=True); raise
        self.ui.progress(None, _T("deps.unpacking_platform_tools"))
        try:
            unzip_to(z, tmp)
            src = tmp / "platform-tools"
            if not src.is_dir(): src = tmp
            if dest.exists(): shutil.rmtree(dest, ignore_errors=False)
            shutil.move(str(src), str(dest))
        except Abort: raise
        except Exception as e:
            raise Abort(_F("deps.unable_set_up", e), "platform-tools")
        finally:
            shutil.rmtree(work, ignore_errors=True)
        _SERVER.clear()
        self.log(_T("deps.platform_tools_placed") + str(dest), "ok")

    def _inst_java(self):
        dest = DEPS_DIR / "java"
        work = Path(tempfile.mkdtemp(prefix="DQ456_Tool_dl_"))      # temporary files outside the folder of the exe
        z, tmp = work / "java.zip", work / "x"
        try: self._dl(URL_JAVA, z, "Java 17 portable (Temurin)")
        except BaseException: shutil.rmtree(work, ignore_errors=True); raise
        self.ui.progress(None, _T("deps.unpacking_java"))
        old = DEPS_DIR / "java.old"
        try:
            unzip_to(z, tmp)
            exe = next(tmp.glob("*/bin/" + ("java.exe" if IS_WIN else "java")), None)
            if exe is None: raise Abort(_T("deps.downloaded_archive_not"), _T("deps.java_2"))
            shutil.rmtree(old, ignore_errors=True)
            if dest.exists(): dest.rename(old)                       # the old Java is kept as long as the new one is not in place
            shutil.move(str(tmp), str(dest))
        except Abort: raise
        except Exception as e:
            if old.exists() and not dest.exists(): old.rename(dest)
            raise Abort(_F("deps.unable_set_up_java", e), _T("deps.java_2"))
        finally:
            shutil.rmtree(work, ignore_errors=True)
        shutil.rmtree(old, ignore_errors=True)
        self.log(_T("deps.portable_java_placed") + str(dest) + _T("deps.nothing_installed_windows"), "ok")
        j = find_java()
        if j and str(j).startswith(str(dest)):
            self.ui.progress(None, _T("deps.first_start_java"))
            mj, rc, out, slow = java_probe(j)
            if mj: self.log(_F("deps.java_answers_correctly", mj), "ok")
            else: self.log(_T("deps.java_not_answer") + _T("deps.timeout_antivirus_probably") if slow
                          else _F("common.label_value", _T("deps.java_not_answer"), out.strip()[:300] or _F("deps.code", rc)), "warn")

    def _inst_signer(self):
        self._dl(URL_SIGNER, signer_path(), "uber-apk-signer")
        self.log(_T("deps.uber_apk_signer_downloaded") + str(signer_path()), "ok")

    # ---------------------------------------------------------------- telephone
    def phone(self):
        adbp = find_adb()
        if not adbp:
            raise Abort(_T("phone.adb_not_found"), _T("phone.adb_not_found_2"))
        ensure_adb_server(adbp)
        rc, out = run_cmd([adbp, "devices", "-l"], timeout=40)
        devs = parse_devices(out)
        if not devs:
            raise Abort(ADB_ERRORS[0][1], _T("phone.phone_unplugged"))
        good = [d for d in devs if d["state"] == "device"]
        if not good:
            st = devs[0]["state"]
            raise Abort(ADB_ERRORS[1][1] if st == "unauthorized" else ADB_ERRORS[2][1] if st == "offline" else _F("phone.phone_state_unplug", st), _T("phone.phone_not_ready"))
        want = self.ui.serial()
        pick = next((d for d in good if d["serial"] == want), None) if want else None
        if pick is None:
            if len(good) > 1: raise Abort(ADB_ERRORS[3][1], _T("phone.several_phones"))
            pick = good[0]
        if getattr(self, "_phone_logged", None) != pick["serial"]:
            self._phone_logged = pick["serial"]; self.log(_F("phone.phone_title", pick['model'] or pick['serial'], pick['serial']))
        adb = Adb(adbp, pick["serial"]); adb.model = pick["model"] or pick["serial"]
        return adb

    def adb_run(self, adb, *args, what="", timeout=120, on_line=None, ok=(0,)):
        rc, out = adb.cmd(*args, timeout=timeout, on_line=on_line)
        e = adb_error(out)
        if e and (rc not in ok or "error:" in out.lower()): raise Abort(e, _T("phone.phone"))
        return rc, out

    def need_installed(self, adb, g):
        info = package_info(adb, GAMES[g]["pkg"])
        if not info["installed"]:
            raise Abort(_F("phone.not_installed_phone", GAMES[g]['name'], GAMES[g]['pkg']), _T("phone.game_not_installed"))
        return info

    def remote_size(self, adb, path):
        rc, out = adb.shell("stat", "-c", "%s", path, timeout=30)
        if rc == 0 and out.strip().isdigit(): return int(out.strip())
        rc, out = adb.shell("ls", "-l", path, timeout=30)
        m = re.search(r"\s(\d{4,})\s+\d{4}-\d\d-\d\d", out) or re.search(r"\s(\d+)\s+\S+\s+\S+\s+\S+$", out.strip())
        return int(m.group(1)) if m else None

    def pull(self, adb, remote, local_dir, label, size=None):
        local_dir = Path(local_dir); local_dir.mkdir(parents=True, exist_ok=True)
        target = local_dir / remote.rsplit("/", 1)[-1]
        stop = threading.Event()
        def watch():
            while not stop.wait(0.5):
                try: cur = target.stat().st_size
                except OSError: continue
                self.ui.progress((min(cur / size, 1.0) if size else None), f"{label} : {fmt_size(cur)}" + (f" / {fmt_size(size)}" if size else ""))
        th = threading.Thread(target=watch, daemon=True); th.start()
        try: rc, out = adb.cmd("pull", remote, str(local_dir), timeout=7200)
        finally: stop.set()
        e = adb_error(out)
        if rc != 0 or not target.exists():
            raise Abort(e or _F("phone.adb_could_not", remote, out[-400:]), _T("phone.phone") if e else _T("phone.copy_failed"))
        got = target.stat().st_size
        if size and got != size:
            raise Abort(_F("phone.incomplete_copy_instead", label, fmt_size(got), fmt_size(size)), _T("phone.incomplete_copy"))
        return target

    def remote_saves(self, adb, g):
        """{name: size} of the data*.dat of the phone; None if the folder does not exist; raises Abort if adb fails"""
        remote = REMOTE_FILES.format(pkg=GAMES[g]["pkg"])
        rc, out = adb.shell("ls", "-l", remote, timeout=40)
        e = adb_error(out)
        if e and "No such file" not in out: raise Abort(e, _T("phone.phone"))
        if "No such file" in out or "does not exist" in out: return None
        files = {n: s for n, s in parse_ls_l(out).items() if SAVE_RE.match(n)}
        if not files:                                               # ls -l unreadable: fall back on the names only
            rc, out2 = adb.shell("ls", remote, timeout=40)
            files = {l.strip(): None for l in out2.splitlines() if SAVE_RE.match(l.strip())}
        return files

    def phone_patched(self, adb, info):
        """True/False if it can be known without copying everything (unzip on the phone), otherwise None"""
        for p in info["paths"]:
            if p.endswith("split_UnityDataAssetPack.apk"):
                rc, out = adb.shell("unzip", "-l", p, "assets/dq*_patch_fr*.txt", timeout=90)     # marker (dqN_patch_fr.txt: 1.29 and older)
                if "_patch_fr" in out: return True
                if rc == 0 and ("No matching" in out or "filename not matched" in out or "Archive:" in out): return False
        return None

    _PATCHED = {}
    def game_info(self, g, adb):
        """information on the installed game (for the status bar of the tab); the search for the patch marker (unzip on the phone,
        slow on a big file) is only done again if the installed game changed (paths, version, signature)"""
        info = package_info(adb, GAMES[g]["pkg"])
        if not info["installed"]: info["patched"] = None; return info
        key = (getattr(adb, "serial", None), tuple(info["paths"]), info["version"], info["sig"])
        if key not in Engine._PATCHED or Engine._PATCHED[key] is None: Engine._PATCHED[key] = self.phone_patched(adb, info)
        info["patched"] = Engine._PATCHED[key]
        return info

    # ---------------------------------------------------------------- step 1: copy the APKs
    def step1(self, g):
        G, F = GAMES[g], GameFolder(g)
        adb = self.phone()
        info = self.need_installed(adb, g)
        if F.exists(): self.log(_F("apks.folder_already_exists", F.root.name))
        else:
            F.root.mkdir(parents=True); self.log(_F("apks.folder_created", F.root.name, F.root), "ok")
        phone_patched = self.phone_patched(adb, info)
        if phone_patched is True: self.log(_F("apks.game_installed_phone", info['version'] or '?'), "warn")
        elif phone_patched is False: self.log(_F("apks.game_installed_phone_original", info['version'] or '?'))
        have = apk_status(g, F.apks)
        if have["ok"] and have["patched"] is False:
            when = fmt_dt(have["newest"])
            extra = _T("apks.game_installed_phone_already") if phone_patched else ""
            i = self.ui.ask(_T("apks.original_apks_already"),
                            _F("apks.apks_folder_already", len(have['names']), fmt_size(have['total']), when, extra),
                            [_T("apks.keep_them"), _T("apks.retrieve_them_again"), _T("common.cancel")], default=0, cancel=2)
            if i == 0:
                self.log(_T("apks.original_apks_kept"), "ok")
                F.set_state("step1", version=info["version"], kept=True); return
            if i == 2: raise Abort(_T("common.step_cancelled"), _T("common.cancelled"), "warn", alert=False)
            if phone_patched:
                raise Abort(_T("apks.game_phone_already"), _T("apks.retrieval_refused"))
        elif have["ok"] and have["patched"]:
            self.log(_T("apks.apks_folder_contains"), "warn")
        # espace disque
        sizes = {}
        for p in info["paths"]:
            sizes[p] = self.remote_size(adb, p)
        need = sum(s or 0 for s in sizes.values()) or int(1.5 * 1024 ** 3)
        try: free = shutil.disk_usage(F.root).free
        except Exception: free = None
        if free is not None and free < need * 1.2:
            raise Abort(_F("apks.not_enough_disk", fmt_size(need), fmt_size(free)), _T("common.disk_full"))
        tmp = F.root / "apks.tmp"
        shutil.rmtree(tmp, ignore_errors=True)
        self.log(_F("apks.copying_apks_phone", len(info['paths']), fmt_size(need)))
        try:
            for n, p in enumerate(info["paths"], 1):
                name = p.rsplit("/", 1)[-1]
                self.log(f"  {n}/{len(info['paths'])} {name}")
                self.pull(adb, p, tmp, name, sizes.get(p))
            got = apk_status(g, tmp)
            if not got["ok"]:
                raise Abort(_F("apks.incomplete_retrieval", got['why']), _T("phone.incomplete_copy"))
            if got["patched"]:
                if have["ok"] and have["patched"] is False:
                    self.log(_T("apks.phone_provides_already"), "warn")
                    F.set_state("step1", version=info["version"], kept=True); return
                raise Abort(_T("apks.game_installed_phone_already_patched"),
                            _T("apks.game_already_patched"))
            old = F.root / "apks.old"
            shutil.rmtree(old, ignore_errors=True)
            if F.apks.exists(): F.apks.rename(old)
            tmp.rename(F.apks)
            shutil.rmtree(old, ignore_errors=True)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        if len(got["names"]) != 3: self.log(_F("apks.warning_3_apks", len(got['names']), ', '.join(got['names'])), "warn")
        for n in got["names"]: self.log(f"  {n}  ({fmt_size((F.apks / n).stat().st_size)})")
        F.set_state("step1", version=info["version"], files=got["names"])
        self.log(_F("apks.copy_done_original", len(got['names']), F.apks) if APK_ONLY else _F("apks.step_1_done", len(got['names']), F.apks), "ok")

    # ---------------------------------------------------------------- step 2: prepare the texts
    def step2(self, g):
        """prepare the texts: base French version (build folder) + file of ALL the texts of the game"""
        G, F = GAMES[g], GameFolder(g)
        have = apk_status(g, F.apks)
        if not have["ok"]:
            raise Abort(_F("texts.original_apks_not", have['why']), _T("texts.step_1_first"))
        if have["patched"]:
            raise Abort(_T("texts.apks_apks_folder"), _T("texts.apks_already_patched"))
        rom = self.cfg.rom(g)
        ok, _, msg = check_rom_for(g, rom) if rom else (False, None, _T("texts.no_rom_chosen"))
        if not ok: raise Abort(_T("texts.unusable_ds_rom") + msg + _T("texts.choose_folder_contains"), _T("texts.invalid_rom"))
        A = assets_dir()
        tr = A / f"DQ{g}_patch_fr-fr" / "fr-fr.json"
        script = A / f"DQ{g}_patch_fr-fr" / "build_patch.py"
        if not script.is_file() or not tr.is_file():
            raise Abort(_F("texts.program_incomplete_dq", g), _T("texts.incomplete_program"))
        st2 = F.state().get("step2"); J = game_texts_json(F)
        if (F.build / PACK).is_file() and st2 and J.is_file():
            i = self.ui.ask(_T("texts.texts_already_prepared"),
                            _F("texts.texts_already_prepared_rom", fmt_dt(st2['date']), st2.get('rom', '?'))
                            + _T("texts.preparing_them_again"), [_T("texts.keep"), _T("texts.prepare_again"), _T("common.cancel")], default=0, cancel=2)
            if i == 0: self.log(_T("texts.texts_already_prepared_kept"), "ok"); return
            if i == 2: raise Abort(_T("common.step_cancelled"), _T("common.cancelled"), "warn", alert=False)
        keep_json = False
        if J.is_file() and json_edited(F):
            i = self.ui.ask(_T("texts.edited_texts"),
                            _F("texts.file_edited_since", J.name),
                            [_T("texts.keep_my_texts"), _T("texts.recreate_file"), _T("common.cancel")], default=0, cancel=2, icon="warning")
            if i == 2: raise Abort(_T("common.step_cancelled"), _T("common.cancelled"), "warn", alert=False)
            keep_json = (i == 0)
        try: free = shutil.disk_usage(F.root).free
        except Exception: free = None
        if free is not None and free < have["total"] * 1.3:
            raise Abort(_F("common.not_enough_disk", fmt_size(have['total'] * 1.3), fmt_size(free)), _T("common.disk_full"))
        self.log("ROM: " + rom)
        out = F.root / "build.tmp"
        shutil.rmtree(out, ignore_errors=True)
        exp = out / "script_origins.json"
        argv = ["--rom", rom, "--apk-dir", str(F.apks), "--out", str(out), "--pack", str(tr), "--export-origins", str(exp)]
        self.ui.progress(None, _T("texts.preparing_texts_several"))
        try: self.run_builder(script, argv)
        except BaseException:
            shutil.rmtree(out, ignore_errors=True); raise            # leaves no half-finished build
        if not (out / PACK).is_file():
            raise Abort(_F("texts.script_ended_without", PACK), _T("texts.incomplete_build"))
        origins = None
        if exp.is_file():
            try: origins = json.loads(exp.read_text(encoding="utf-8")).get("origins")
            except Exception: origins = None
            exp.unlink()
        shutil.rmtree(F.build, ignore_errors=True)
        out.rename(F.build)
        if keep_json:
            self.log(_F("texts.text_file_kept", J), "ok")
        else:
            if J.is_file():
                old = F.texts / "old"; old.mkdir(parents=True, exist_ok=True)
                bk = old / f"{J.stem}_{time.strftime('%Y%m%d_%H%M%S', time.localtime(J.stat().st_mtime))}.json"
                shutil.copy2(J, bk); self.log(_F("texts.old_text_file", bk))
            write_texts_json(g, J, F.build / PACK, F.apks / PACK, origins)
            n = sum(len(v) for v in json.loads(J.read_text(encoding="utf-8"))["texts"].values())
            self.log(_F("texts.texts_written", n, J))
        F.set_state("step2", rom=Path(rom).name, title=False, json=(st2 or {}).get("json") if keep_json else J.stat().st_mtime)
        self.log(_F("texts.step_2_done", J), "ok")

    def step_patch(self, g):
        """patch the APKs: the texts of the JSON file (mandatory) are put as they are in the base French version"""
        F = GameFolder(g); J = game_texts_json(F)
        if not (F.build / PACK).is_file() or not F.state().get("step2"):
            raise Abort(_T("patch.texts_not_prepared"), _T("patch.step_2_first"))
        if not J.is_file():
            raise Abort(_F("patch.text_file_cannot", J), _T("patch.texts_not_found"))
        try: data = json.loads(J.read_text(encoding="utf-8-sig"))
        except json.JSONDecodeError as e:
            raise Abort(_F("patch.text_file_contains", e.lineno, e.colno, e.msg), _T("patch.invalid_text_file"))
        except Exception as e:
            raise Abort(_F("patch.unable_read", J, e), _T("patch.unreadable_text_file"))
        texts = data.get("texts", data.get("textes")) if isinstance(data, dict) else None       # "textes": file of version 1.26
        if not isinstance(texts, dict):
            raise Abort(_F("patch.not_expected_form", J.name), _T("patch.invalid_text_file"))
        game = data.get("game", data.get("jeu"))
        if game and game != GAMES[g]["name"]:
            raise Abort(_F("patch.contains_texts_not", J.name, game, GAMES[g]['name']), _T("patch.wrong_game"))
        tot = sum(f.stat().st_size for f in F.build.glob("*.apk"))
        try: free = shutil.disk_usage(F.root).free
        except Exception: free = None
        if free is not None and free < tot * 1.1:
            raise Abort(_F("common.not_enough_disk", fmt_size(tot * 1.1), fmt_size(free)), _T("common.disk_full"))
        want = title_wanted(F, self.cfg)
        extra, use_title, st2 = {}, want, F.state().get("step2") or {}
        if use_title:
            tb = self.title_bundle(g, F)
            if tb is not None: extra[TITLE_BUNDLE] = tb
            else: use_title = False
        if not use_title and st2.get("title"):         # base version made by an older version of the tool, with the title screen: the original is put back
            try:
                with zipfile.ZipFile(F.apks / PACK) as z: extra[TITLE_BUNDLE] = z.read(TITLE_BUNDLE)
            except Exception: pass
        self.log(_T("patch.logo_title_screen") + (_T("patch.translated") if use_title else _T("patch.original_english") + (
            _T("patch.build_failed_see") if want else _T("patch.logo_title_screen_modules") if self.cfg.title(g)
            else _T("patch.fr_title_screen")) + ")."))
        out = F.root / "patched_apks.tmp"
        shutil.rmtree(out, ignore_errors=True)
        self.ui.progress(None, _T("patch.writing_texts_apks"))
        try: rep = apply_texts(F.build, texts, out, extra=extra)
        except BaseException:
            shutil.rmtree(out, ignore_errors=True); raise
        shutil.rmtree(F.patched, ignore_errors=True)
        out.rename(F.patched)
        rp = F.texts / "step3_report.txt"
        rp.write_text(step3_report(g, rep), encoding="utf-8")
        tot_ = rep["chg"] + rep["same"] + len(rep["refused"]) + rep["missing"]
        self.log(_F("patch.texts_change_s", fmt_int(rep['chg']), fmt_int(rep['same']), fmt_int(tot_)), "ok")
        if rep["refused"]: self.log(_F("patch.change_s_not", len(rep['refused']), rp), "warn")
        if rep["wide"] or rep["chars"]:
            parts_ = ([_F("patch.text_s_line", len(rep['wide']))] if rep["wide"] else []) + ([_F("patch.text_s_character", len(rep['chars']))] if rep["chars"] else [])
            self.log(_T("patch.look") + ", ".join(parts_) + _F("patch.details", rp), "info")
        F.set_state("patch", json=J.stat().st_mtime, chg=rep["chg"], refused=len(rep["refused"]), title=want, title_ok=use_title)
        self.log(_F("patch.step_3_done", F.patched), "ok")

    def title_bundle(self, g, F):
        """bundle of the logo / "Tap to Start" in French, made from the original and the embedded images (title_art);
        kept in DQx\\title_screen (only the first time is long). None if impossible: the title screen stays original."""
        A = assets_dir() / f"DQ{g}_patch_fr-fr"; script = A / "build_patch.py"
        src = F.apks / PACK
        if not src.is_file(): self.log(_T("patch.title_screen_original"), "warn"); return None
        try:
            with zipfile.ZipFile(src) as z:
                inf = z.getinfo(TITLE_BUNDLE)
                h = hashlib.sha1(script.read_bytes())
                for f_ in sorted((A / "title_art").glob("*.png")): h.update(f_.read_bytes())
                h.update(repr((TITLE_STRETCH, TITLE_DISPLAY, TITLE_MAX)).encode())     # adjustment settings of the images: done again if they change
                key = f"art|{inf.CRC}|{inf.file_size}|{h.hexdigest()}"
                cd = F.root / "title_screen"; cb, ck = cd / "title_screen_fr-fr.bin", cd / "key.txt"
                if cb.is_file() and ck.is_file() and ck.read_text(encoding="utf-8") == key:
                    self.log(_T("patch.translated_title_screen"), "ok"); return cb.read_bytes()
                bundle = z.read(inf)
        except KeyError:
            self.log(_T("patch.title_screen_logo"), "warn"); return None
        except Exception as e:
            self.log(_F("patch.title_screen_unable", e), "warn"); return None
        self.log(_T("patch.translated_title_screen_building"))
        self.ui.progress(None, _T("patch.translated_title_screen_several"))
        keep = (sys.stdout, sys.stderr); lw = LogWriter(lambda t: self.ui.log(t, "script"))
        sys.stdout, sys.stderr = lw, lw
        try:
            okm, detm = ensure_title_modules()
            if not okm:
                self.log(_F("patch.title_screen_logo_modules", detm), "warn"); return None
            m = runpy.run_path(str(script), run_name="dq_title_screen")
            m["check_title_deps"]()
            art = title_art_fitted(A / "title_art", m, F.root / "title_screen" / "images")
            tb, msg = m["patch_title_bundle"](bundle, art)
            print(_T("patch.title_screen") + msg)
        except Abort: raise
        except MemoryError:
            self.log(_T("patch.title_screen_not"), "warn"); return None
        except SystemExit as e:
            self.log(_F("patch.title_screen_failed", e.code), "warn"); return None
        except Exception as e:
            self.log(_F("patch.title_screen_failed_stays", type(e).__name__, e), "warn"); return None
        finally:
            try: lw.flush()
            except Exception: pass
            sys.stdout, sys.stderr = keep
        if tb is None:
            self.log(_T("patch.title_screen_stays"), "warn"); return None
        try:
            cd.mkdir(parents=True, exist_ok=True); cb.write_bytes(tb); ck.write_text(key, encoding="utf-8")
        except Exception: pass
        self.log(_T("patch.translated_title_screen_built"), "ok")
        return tb

    def run_builder(self, script, argv):
        keep = (sys.argv, sys.stdout, sys.stderr)
        def line(s):
            self.ui.log(s.replace("build.tmp", "build"), "script")       # build.tmp is renamed build at the end of step 2
        lw = LogWriter(line)
        sys.argv, sys.stdout, sys.stderr = [str(script)] + argv, lw, lw
        try:
            runpy.run_path(str(script), run_name="__main__")
        except SystemExit as e:
            if e.code not in (None, 0):
                raise Abort(e.code if isinstance(e.code, str) else _F("patch.script_stopped_code", e.code), _T("patch.build_failed"))
        except MemoryError:
            raise Abort(_T("patch.not_enough_memory"), _T("patch.not_enough_memory_2"))
        finally:
            try: lw.flush()
            except Exception: pass
            sys.argv, sys.stdout, sys.stderr = keep

    # ---------------------------------------------------------------- step 3: back up the saves
    def step3(self, g, reason=""):
        G, F = GAMES[g], GameFolder(g)
        adb = self.phone()
        self.need_installed(adb, g)
        remote = REMOTE_FILES.format(pkg=G["pkg"])
        files = self.remote_saves(adb, g)
        if not files:
            self.log(_F("saves.no_save_file", remote), "warn")
            self.ui.alert(_T("saves.no_save_found"), _T("saves.no_save_file_data"), "warn")
            F.set_state("step3", empty=True)
            return None
        stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        dest = F.saves / stamp
        dest.mkdir(parents=True, exist_ok=True)
        self.log(_F("saves.save_file_s", len(files), ', '.join(sorted(files))))
        man = dict(date=time.time(), package=G["pkg"], device=getattr(adb, "model", ""), reason=reason, files={})
        try:
            for n, name in enumerate(sorted(files), 1):
                self.pull(adb, f"{remote}/{name}", dest, f"{name}", files[name])
                p = dest / name
                man["files"][name] = dict(size=p.stat().st_size, sha256=sha256_file(p))
                self.log(f"  {n}/{len(files)} {name} ({fmt_size(p.stat().st_size)})")
        except BaseException:
            shutil.rmtree(dest, ignore_errors=True); raise
        (dest / "manifest.json").write_text(json.dumps(man, ensure_ascii=False, indent=1), encoding="utf-8")
        older = [b for b in list_backups(F) if b["name"] != stamp]
        if older and all(older[0]["files"].get(n) == s["size"] for n, s in man["files"].items()) and len(older[0]["files"]) == len(man["files"]):
            self.log(_F("saves.these_saves_same", older[0]['name']))
        F.set_state("step3", folder=stamp, files=sorted(files))
        self.log(_F("saves.saves_extracted_file", len(files), dest), "ok")
        return stamp

    # ---------------------------------------------------------------- step 4: sign and install
    def step4(self, g):
        G, F = GAMES[g], GameFolder(g)
        st_ = F.state()
        if "step5" in st_:                                   # new installation: the restore must be done again
            st_.pop("step5", None)
            try: F.state_path.write_text(json.dumps(st_, ensure_ascii=False, indent=1), encoding="utf-8")
            except Exception: pass
        if not (F.patched / "split_UnityDataAssetPack.apk").is_file():
            raise Abort(_T("install.translated_version_not"), _T("install.step_3_first"))
        why_ = patch_stale(F, self.cfg)
        if why_ and self.ui.ask(_T("install.translated_version_not_up"), _F("install.translated_version_patched", why_), [_T("install.install_anyway"), _T("common.cancel")], default=1, cancel=1, icon="warning") != 0:
            raise Abort(_T("install.step_cancelled_run"), _T("common.cancelled"), "warn", alert=False)
        java = find_java()
        if not java: raise Abort(_T("install.java_not_found"), _T("install.java_missing"))
        if not signer_path().is_file(): raise Abort(_T("install.uber_apk_signer"), _T("install.signing_tool_missing"))
        adb = self.phone()
        info = self.need_installed(adb, g)
        # ---- saves: no extraction forced; without backup, the extraction is only offered
        backups = list_backups(F)
        if backups:
            nb = backups[0]
            save_line = (_F("install.saves_last_backup", fmt_dt(nb['ts']), len(nb['files'])))
            self.log(_F("install.last_backup_saves", fmt_dt(nb['ts']), len(nb['files'])))
        else:
            self.log(_T("install.no_backup_saves"))
            remote = self.remote_saves(adb, g)
            if remote:
                i = self.ui.ask(_T("install.extract_saves"),
                                _F("install.not_extracted_saves", len(remote)),
                                [_T("install.extract_saves_now"), _T("install.continue_without_extracting"), _T("common.cancel")], default=0, cancel=2, icon="question")
                if i == 2: raise Abort(_T("install.step_cancelled_nothing"), _T("common.cancelled"), "warn", alert=False)
                if i == 0:
                    if not self.step3(g, _T("install.before_installation")): raise Abort(_T("install.saves_could_not"), _T("install.backup_failed"))
                    nb = list_backups(F)[0]
                    save_line = _F("install.saves_just_extracted", len(nb['files']))
                else:
                    self.log(_T("install.continuing_without_backup"), "warn")
                    save_line = _T("install.no_backup_local")
            else:
                self.log(_T("install.phone_contains_no"))
                save_line = _T("install.phone_contains_no_local")
        # ---- signature
        self.log(_T("install.signing_apks_uber"))
        shutil.rmtree(F.signed, ignore_errors=True)
        self.ui.progress(None, _T("install.signing"))
        rc, out = run_cmd([java, "-jar", signer_path(), "-a", F.patched, "--allowResign", "--out", F.signed], cwd=F.root,
                          on_line=lambda t, p: self.ui.log(t, "script"), timeout=1800)
        if rc != 0: raise Abort(_T("install.signing_failed_see") + "\n".join(out.splitlines()[-4:]), _T("install.signing_failed"))
        apks = sorted(F.signed.glob("*.apk"))
        if len(apks) < 2: raise Abort(_F("install.too_few_apks", len(apks)), _T("install.incomplete_signing"))
        self.log(_F("install.apks_signed", len(apks), F.signed), "ok")
        # ---- confirmation then installation
        i = self.ui.ask(_T("install.uninstall_install"),
                        _F("install.game_currently_installed", G['name'], save_line, len(apks)), [_T("install.uninstall_install_2"), _T("common.cancel")], default=1, cancel=1, icon="notice")
        if i != 0: raise Abort(_F("install.step_cancelled_game", F.signed), _T("common.cancelled"), "warn", alert=False)
        self.ui.progress(None, _T("install.uninstalling"))
        self.log(_T("install.uninstalling_current_game"))
        rc, out = self.adb_run(adb, "uninstall", G["pkg"], timeout=300, ok=(0, 1))
        self.log("  " + (out.strip().splitlines()[-1] if out.strip() else _T("install.no_answer")))
        self.ui.progress(None, _T("install.installing_several_minutes"))
        self.log(_T("install.installing_translated_version"))
        self.log(_T("install.phone_if_google"), "head")
        self.ui.notify(_T("install.phone_don_t"), _T("install.installation_starting_watch"))
        rc, out = self.adb_run(adb, "install-multiple", *[str(a) for a in apks], timeout=3600, ok=(0,),
                               on_line=lambda t, p: self.ui.log(t, "script") if not p else None)
        if rc != 0 or "Success" not in out:
            hint = install_hint(out)
            raise Abort(_T("install.installation_failed") + (hint + "\n\n" if hint else "") + _T("install.adb_answer") + (out.strip().splitlines()[-1] if out.strip() else _T("install.empty")) +
                        _T("install.original_game_uninstalled"), _T("install.installation_failed_2"))
        F.set_state("step4", device=getattr(adb, "model", ""))
        self.log(_T("install.step_4_done"), "ok")
        self.ui.alert(_T("install.translated_version_installed"), _T("install.installation_complete_now"), "info")

    # ---------------------------------------------------------------- step 5: restore the saves
    def step5(self, g):
        G, F = GAMES[g], GameFolder(g)
        backups = list_backups(F)
        if not backups:
            raise Abort(_F("saves.no_backup_found", F.saves), _T("saves.no_save"))
        adb = self.phone()
        info = self.need_installed(adb, g)
        if info.get("paths") and self.phone_patched(adb, info) is False:
            if self.ui.ask(_T("saves.installed_game_not"), _T("saves.game_installed_phone"), [_T("saves.continue"), _T("common.cancel")], default=1, cancel=1, icon="warning") != 0:
                raise Abort(_T("common.step_cancelled"), _T("common.cancelled"), "warn", alert=False)
        labels = []
        for k, b in enumerate(backups):
            lab = _F("saves.file_s", fmt_dt(b['ts']), len(b['files']), fmt_size(b['total']))
            if b["device"]: lab += f"   ·   {b['device']}"
            if b["reason"]: lab += f"   ·   {b['reason']}"
            if k == 0: lab += _T("saves.most_recent")
            labels.append(lab)
        i = self.ui.pick(_T("saves.which_backup_saves"), _F("saves.backups_found_most", F.saves), labels)
        if i is None: raise Abort(_T("common.step_cancelled"), _T("common.cancelled"), "warn", alert=False)
        b = backups[i]
        remote_dir = REMOTE_FILES.format(pkg=G["pkg"])
        remote = self.remote_saves(adb, g)
        if remote is None:
            j = self.ui.ask(_T("saves.game_not_created"),
                            _T("saves.game_s_data"),
                            [_T("saves.i_started_game"), _T("saves.create_folder_anyway"), _T("common.cancel")], default=0, cancel=2, icon="warning")
            if j == 2: raise Abort(_T("common.step_cancelled"), _T("common.cancelled"), "warn", alert=False)
            if j == 0:
                remote = self.remote_saves(adb, g)
                if remote is None: raise Abort(_T("saves.data_folder_still"), _T("saves.folder_missing"))
        if remote:
            self.log(_F("saves.phone_already_contains", len(remote)), "warn")
        self.adb_run(adb, "shell", "am", "force-stop", G["pkg"], timeout=30, ok=(0, 1))
        self.adb_run(adb, "shell", "mkdir", "-p", remote_dir, timeout=30, ok=(0, 1))
        self.log(_F("saves.restoring_file_s", len(b['files']), b['name']))
        okn = 0
        for n, name in enumerate(sorted(b["files"]), 1):
            self.ui.progress(n / len(b["files"]), _F("saves.sending", name))
            rc, out = self.adb_run(adb, "push", str(b["path"] / name), f"{remote_dir}/{name}", timeout=600)
            sz = self.remote_size(adb, f"{remote_dir}/{name}")
            if rc == 0 and (sz is None or sz == b["files"][name]):
                okn += 1; self.log(_F("saves.restored", name, fmt_size(b['files'][name])))
            else:
                self.log(_F("saves.failed", name, out.strip()[-200:] if rc else _T("saves.different_size_phone")), "err")
        if okn != len(b["files"]):
            raise Abort(_F("saves.file_s_restored", okn, len(b['files'])), _T("saves.incomplete_restore"))
        F.set_state("step5", backup=b["name"], files=len(b["files"]))
        self.log(_F("saves.saves_restored_file", okn), "ok")
        self.ui.alert(_T("saves.saves_restored"), _F("saves.file_s_restored_backup", okn, fmt_dt(b['ts'])), "info")

# ====================================================================== interface graphique
try:
    import tkinter as tk
    from tkinter import ttk, filedialog, messagebox
    import tkinter.font as tkfont
except Exception:                                   # no tkinter (--build / --selftest on a minimal install)
    tk = None

ICON_FONT = "Segoe UI Symbol" if IS_WIN else "DejaVu Sans"
C_OK, C_ERR, C_WARN, C_GREY, C_BLUE = "#1a7f37", "#c62828", "#b26a00", "#6b6b6b", "#0b5cad"
# logo of the tool (pixel-art slime): PNG 16, 24 and 32 px for the windows, multi-size ICO for the exe
LOGO_PNG = {16: "@@ASSET:logo_16.png@@", 24: "@@ASSET:logo_24.png@@", 32: "@@ASSET:logo_32.png@@"}
LOGO_ICO = "@@ASSET:logo.ico@@"
# images of the games, left of the title of each tab (48 px)
GAME_PNG = {4: "@@ASSET:dq4.png@@", 5: "@@ASSET:dq5.png@@", 6: "@@ASSET:dq6.png@@"}
def ico_png256(ico):
    """256 px image (PNG) of an .ico file, or None"""
    n = struct.unpack_from("<H", ico, 4)[0]
    for i in range(n):
        w, h, _, _, _, _, size, off = struct.unpack_from("<BBBBHHII", ico, 6 + 16 * i)
        if w == 0 and ico[off:off + 4] == b"\x89PNG": return ico[off:off + size]
    return None
def logo_images():
    """{size: PhotoImage} of the logo; the big sizes are enlarged without blur (pixel art)"""
    im = {k: tk.PhotoImage(data=v) for k, v in LOGO_PNG.items()}
    im[48] = im[24].zoom(2); im[64] = im[32].zoom(2); im[128] = im[32].zoom(4)
    return im

STEPS = [
    (1, _T("steps.extract_original_apks"),
     _T("steps.copies_3_apk")),
    (2, _T("steps.prepare_texts"),
     _T("steps.reads_european_ds")),
    (3, _T("steps.patch_apks"),
     _T("steps.puts_texts_texts")),
    (4, _T("steps.extract_saves"),
     _T("steps.copies_local_saves")),
    (5, _T("steps.sign_install"),
     _T("steps.signs_translated_apks")),
    (6, _T("steps.restore_saves"),
     _T("steps.puts_back_phone")),
]
STEP_FN = {1: "step1", 2: "step2", 3: "step_patch", 4: "step3", 5: "step4", 6: "step5"}     # step shown -> method of the engine
NSTEPS = len(STEPS)
STEP_NUM = {1: 1, 2: 2, 3: 3, 4: None, 5: 4, 6: None}       # number shown: 4 steps; the saves (4 and 6 internally) are apart, without number
MAIN_STEPS, SAVE_STEPS = ((1,), (4,)) if APK_ONLY else ((1, 2, 3, 5), (4, 6))     # copy only: the APKs, and the saves
TAB_STEPS = MAIN_STEPS + SAVE_STEPS
def step_title(n):
    lab = STEPS[n - 1][1]
    if APK_ONLY: return lab
    return _F("steps.step", STEP_NUM[n], lab) if STEP_NUM[n] else lab + {4: _T("steps.before_step_4"), 6: _T("steps.after_step_4")}.get(n, "")

HELP_PRESENTATION = _T("help.what_tool_translates")
HELP_EDITING = _T("help.editing")
CONTACT_MAIL = "@@CONTACT@@"                     # replaced at build time by build_exe.bat: 1st line of contact.txt (next to the .bat, outside the repository)
if CONTACT_MAIL.startswith("@@"): CONTACT_MAIL = ""
HELP_TODO = _T("help.todo").replace("[CONTACT]", CONTACT_MAIL or _T("help.address_not_provided"))
HELP_TECH = _T("help.folders_troubleshooting")

TITLE_STRETCH = {                       # box of the game -> size forced on the image (cropped to its content), for an even look across the 3 games
    "subtitle_fr-fr.png": {(297, 31): (297, 31)},       # DQ6: small box; the subtitle fills it completely
}
# Textures that the game does NOT show in their proportions: "Tap to Start" of DQ4 is a 512x64 texture that the game
# squeezes on screen roughly like the 328x61 box of DQ5 / DQ6 (the English original is drawn stretched in width,
# by the way). The image is therefore composed in the box seen on screen, then stretched to the size of the texture.
TITLE_DISPLAY = {"tap_to_start_fr-fr.png": {(512, 64): (328, 61)}}
# Maximum size of the subtitle, for letters of the same size on screen: 297x31 like DQ6; DQ4 (box 311x59) has an
# accented capital and descenders ("É", "p"): at equal height its letters would be smaller -> 42 px high,
# its capitals then have the size of those of DQ5.
TITLE_MAX = {"subtitle_fr-fr.png": {(311, 59): (311, 42), None: (297, 31)}}

def title_art_fitted(src, m, dst):
    """images of title_art (free size) brought to the size of the boxes of the game: cropped to their content, reduced
    without distortion to fit in the box, centred on a transparent background. Returns the folder of the ready images."""
    from PIL import Image
    sb = m["SUBTITLE_BOX"]; boxes = {"subtitle_fr-fr.png": (sb[2] - sb[0], sb[3] - sb[1]), "tap_to_start_fr-fr.png": tuple(m.get("TAP_SIZE", (328, 61)))}
    Path(dst).mkdir(parents=True, exist_ok=True)
    for name, tex in boxes.items():
        W, H = TITLE_DISPLAY.get(name, {}).get(tex, tex)        # box seen on screen (= texture, except the exception above)
        im = Image.open(Path(src) / name).convert("RGBA")
        bb = im.getchannel("A").getbbox() or (0, 0) + im.size
        im = im.crop(bb)
        sz = TITLE_STRETCH.get(name, {}).get((W, H))
        if sz: im = im.resize(sz, Image.LANCZOS)
        mx = TITLE_MAX.get(name, {}); mw, mh = mx.get((W, H), mx.get(None, (W, H)))
        k = min(W / im.size[0], H / im.size[1], mw / im.size[0], mh / im.size[1], 1.0)
        if k < 1.0: im = im.resize((max(1, round(im.size[0] * k)), max(1, round(im.size[1] * k))), Image.LANCZOS)
        out = Image.new("RGBA", (W, H), (0, 0, 0, 0)); out.alpha_composite(im, ((W - im.size[0]) // 2, (H - im.size[1]) // 2))
        if tex != (W, H): out = out.resize(tex, Image.LANCZOS)          # stretched like the original (shown squeezed by the game)
        out.save(Path(dst) / name)
        print(f"  {name}: {im.size[0]}x{im.size[1]} in a box of {W}x{H}" + (f" (texture {tex[0]}x{tex[1]})" if tex != (W, H) else ""))
    return Path(dst)

class HelpWindow:
    """help window (plain text: lines "#" = titles, "•" or digit = lists)"""
    def __init__(self, app, title, text, extra=None):
        self.win = w = tk.Toplevel(app.root); w.title(title); w.geometry("780x620"); w.transient(app.root)
        frm = ttk.Frame(w, padding=(8, 8, 8, 0)); frm.pack(fill="both", expand=True)
        t = tk.Text(frm, wrap="word", borderwidth=0, padx=16, pady=10, font=("Segoe UI", 10), spacing3=3, cursor="arrow")
        sb = ttk.Scrollbar(frm, command=t.yview); t.configure(yscrollcommand=sb.set)
        t.pack(side="left", fill="both", expand=True); sb.pack(side="right", fill="y")
        t.tag_configure("h", font=("Segoe UI", 12, "bold"), foreground=C_BLUE, spacing1=12, spacing3=4)
        t.tag_configure("li", lmargin1=14, lmargin2=30)
        t.tag_configure("sub", lmargin1=34, lmargin2=50, foreground="#333")
        t.tag_configure("b", font=("Segoe UI", 10, "bold"))
        for ln in text.strip("\n").splitlines():
            if not ln.strip(): continue
            if ln.startswith("# "): t.insert("end", plain(ln[2:]) + "\n", "h")
            elif ln.startswith("   "): rich_insert(t, ln.strip() + "\n", "sub")
            elif ln[:1] in "•0123456789": rich_insert(t, ln + "\n", "li")
            else: rich_insert(t, ln + "\n")
        t.configure(state="disabled")
        bf = ttk.Frame(w); bf.pack(fill="x", padx=10, pady=8)
        ttk.Button(bf, text=_T("common.close"), command=w.destroy).pack(side="right")
        if extra: ttk.Button(bf, text=extra[0], command=extra[1]).pack(side="right", padx=6)
        w.bind("<Escape>", lambda e: w.destroy())

DEP_MORE = {   # key: (menu label, what it is for, needed for, publisher)
    "adb": ("SDK Platform-Tools (adb)", _T("deps.adb_talks_phone"),
            _T("deps.essential_phone_detection"), "Google (Android SDK Platform-Tools)"),
    "java": (_T("deps.java_apk_signing"), _T("deps.java_runs_uber"),
             _T("deps.essential_step_4"), _T("deps.eclipse_adoptium_temurin")),
    "signer": (_T("deps.uber_apk_signer_apk"), _T("deps.phone_only_installs"),
               _T("deps.essential_step_4"), _T("deps.patrick_favre_free")),
    "libs": (_T("deps.logo_title_screen_modules"), _T("deps.unitypy_pillow_numpy_read"),
             _T("deps.optional_only_translated"), _T("deps.free_projects_unitypy")),
}
DEP_ORDER = ("adb", "java", "signer", "libs")

DEP_INSTALL = {"local": _T("deps.portable_version_downloaded"),
               "pc": _T("deps.program_already_present"),
               "exe": _T("deps.built_tool_when")}

def dep_location(key):
    """(text of the location, folder to open or None, origin: local / pc / exe)"""
    if key == "adb":
        p = find_adb()
        if p and not str(p).startswith(str(DEPS_DIR)): return str(p), Path(p).parent, "pc"
        d = DEPS_DIR / "platform-tools"
    elif key == "java":
        p = find_java()
        if p and not str(p).startswith(str(DEPS_DIR)): return str(p), Path(p).parent, "pc"
        d = DEPS_DIR / "java"
    elif key == "signer":
        f = signer_path(); return str(f), (DEPS_DIR if f.is_file() else None), "local"
    else:
        return (_T("deps.exe") if title_libs()[0] else _T("deps.missing_exe")), None, "exe"
    return str(d), (d if d.is_dir() else None), "local"

class DepWindow:
    """Dependencies menu > a program: what it is for, origin, location, state; Download button if it is missing"""
    def __init__(self, app, key):
        self.app, self.key, self.sig, self.kind = app, key, None, None
        nm, size, where, why = DEP_INFO[key]
        label, what, need, editor = DEP_MORE[key]
        self.win = w = tk.Toplevel(app.root); w.title(label); w.transient(app.root); w.minsize(560, 10)
        frm = ttk.Frame(w, padding=14); frm.pack(fill="both", expand=True)
        ttk.Label(frm, text=label, font=("Segoe UI", 11, "bold")).pack(anchor="w")
        st = ttk.Frame(frm); st.pack(anchor="w", fill="x", pady=(4, 10))
        self.dot = ttk.Label(st, text="●"); self.dot.pack(side="left", anchor="n")
        self.state_lbl = ttk.Label(st, text="", wraplength=520, justify="left"); self.state_lbl.pack(side="left", padx=(4, 0))
        g = ttk.Frame(frm); g.pack(fill="x"); g.columnconfigure(1, weight=1)
        self.loc_lbl = None
        origin = editor if not size else _F("deps.downloaded", editor, size.split(', ', 1)[-1], size.split(', ', 1)[0])
        rows = [(_T("deps.what"), what), (_T("deps.needed"), need), (_T("deps.origin"), origin),
                (_T("deps.location"), ""), (_T("deps.installation"), "")]
        for r, (k, v) in enumerate(rows):
            ttk.Label(g, text=k + " :", font=("Segoe UI", 9, "bold")).grid(row=r, column=0, sticky="nw", padx=(0, 10), pady=3)
            lb = ttk.Label(g, text=v, wraplength=420, justify="left"); lb.grid(row=r, column=1, sticky="w", pady=3)
            if k == _T("deps.location"): self.loc_lbl = lb
            if k == _T("deps.installation"): self.inst_lbl = lb
        bf = ttk.Frame(frm); bf.pack(fill="x", pady=(12, 0))
        self.b_dl = ttk.Button(bf, text=_T("deps.download_2"), width=24, command=lambda: app.install_deps([key], ask=False)); self.b_dl.pack(side="left")
        self.b_dir = ttk.Button(bf, text=_T("common.open_folder"), command=self.open_dir); self.b_dir.pack(side="left", padx=6)
        self.b_chk = ttk.Button(bf, text=_T("deps.check_again"), command=app.check_deps_async); self.b_chk.pack(side="left")
        ttk.Button(bf, text=_T("common.close"), command=self.close).pack(side="right")
        Tooltip(app, self.b_dl, lambda: _T("deps.built_tool_nothing") if self.kind == "exe" else
                ((_T("deps.downloads_again") if self.cur() and not self.cur().get("fix") and self.kind == "local" else _T("deps.downloads"))
                 + _F("deps.places_progress_shown", nm, size, DEPS_DIR / where)))
        Tooltip(app, self.b_chk, _T("deps.runs_check_again"))
        w.protocol("WM_DELETE_WINDOW", self.close); w.bind("<Escape>", lambda e: self.close())
        self.refresh()
        w.update_idletasks()
        x = app.root.winfo_rootx() + max(0, (app.root.winfo_width() - w.winfo_reqwidth()) // 2); y = app.root.winfo_rooty() + 90
        w.geometry(f"+{x}+{y}")
    def cur(self): return next((d for d in (self.app.deps or []) if d["key"] == self.key), None)
    def refresh(self):
        a = self.app; busy = a.busy is not None; d = self.cur()
        sig = repr(d) + str(busy)
        if sig == self.sig: return
        self.sig = sig
        if d is None: self.dot.configure(foreground=C_GREY); self.state_lbl.configure(text=_T("deps.checking"), foreground=C_GREY)
        else:
            col = C_OK if d["ok"] is True else C_ERR if d["ok"] is False else C_WARN
            det = d["detail"]
            if d["ok"] is True: txt = _F("deps.present", det)
            elif d.get("fix"):
                txt = (_T("deps.missing_2") if det == _T("deps.not_found") else _T("deps.missing_label") + det[len(_T("deps.missing")):] if det.startswith(_T("deps.missing"))
                       else _T("deps.missing_unusable") + det)
            else: txt = _T("deps.check") + det
            self.dot.configure(foreground=col); self.state_lbl.configure(text=txt, foreground=col)
        loc, folder, kind = dep_location(self.key)
        self.loc_lbl.configure(text=loc); self.inst_lbl.configure(text=DEP_INSTALL[kind]); self.folder = folder; self.kind = kind
        fix = bool(d and d.get("fix"))
        self.b_dl.configure(text=_T("deps.download_2") if fix else _T("deps.reinstall") if kind == "local" else _T("deps.download_tool") if kind == "pc" else _T("deps.built_tool"),
                            state="normal" if (d is not None and not busy and (fix or kind in ("local", "pc"))) else "disabled")
        self.b_dir.configure(state="normal" if folder else "disabled")
        self.b_chk.configure(state="disabled" if busy else "normal")
    def open_dir(self):
        if self.folder: self.app.cur_tab().open_dir(self.folder)
    def close(self):
        try: self.win.destroy()
        except Exception: pass
        self.app.dep_wins.pop(self.key, None)

BOLD_RE = re.compile(r"\*\*(.+?)\*\*", re.S)
def plain(t):
    """text without the bold marks (**…**): for plain labels"""
    return BOLD_RE.sub(r"\1", t or "")

def rich_insert(w, text, tags=()):
    """inserts `text` in a Text widget; **word** in bold (tag "b")"""
    tags = tuple(tags) if isinstance(tags, (tuple, list)) else ((tags,) if tags else ())
    pos = 0
    for m in BOLD_RE.finditer(text):
        if m.start() > pos: w.insert("end", text[pos:m.start()], tags)
        w.insert("end", m.group(1), tags + ("b",))
        pos = m.end()
    if pos < len(text): w.insert("end", text[pos:], tags)

def rich_box(parent, text, width_chars=60, bg=None, font=("Segoe UI", 9), **kw):
    """read-only text area, the size of its content, with bold"""
    t = tk.Text(parent, wrap="word", width=width_chars, height=1, borderwidth=0, highlightthickness=0, font=font, cursor="arrow", **kw)
    if bg: t.configure(background=bg)
    t.tag_configure("b", font=(font[0], font[1], "bold"))
    rich_insert(t, text)
    t.configure(state="disabled")
    t.configure(height=max(1, sum(1 + len(l) // width_chars for l in plain(text).split("\n"))))   # estimate, corrected once shown
    def fit(_e=None):
        try:
            n = t.tk.call(t._w, "count", "-update", "-displaylines", "1.0", "end")
            if n and int(n) != int(t.cget("height")): t.configure(height=max(1, int(n)))
        except Exception: pass
    t.bind("<Configure>", fit, add="+")
    return t

class Tooltip:
    """tooltip after 0.5 s; `text` may be a function (dynamic text)"""
    def __init__(self, app, widget, text):
        self.app, self.w, self.text, self.tip, self.job = app, widget, text, None, None
        widget.bind("<Enter>", self.enter, add="+"); widget.bind("<Leave>", self.leave, add="+")
        widget.bind("<ButtonPress>", self.leave, add="+"); widget.bind("<Destroy>", self.leave, add="+")
    def get(self):
        try: return self.text() if callable(self.text) else self.text
        except Exception: return ""
    def enter(self, e=None):
        self.leave()
        t = self.get()
        if not t: return
        self.job = self.w.after(500, self.show)
    def show(self):
        self.job = None
        t = self.get()
        if not t: return
        try:
            x, y = self.w.winfo_pointerxy()
            self.tip = tk.Toplevel(self.w); self.tip.wm_overrideredirect(True)
            fr = tk.Frame(self.tip, background="#fffbe6", relief="solid", borderwidth=1); fr.pack()
            longest = max((len(l) for l in plain(t).split("\n")), default=10)
            rich_box(fr, t, width_chars=min(66, max(12, longest)), bg="#fffbe6", foreground="#222", padx=8, pady=5).pack()
            self.tip.update_idletasks()
            sw, sh = self.w.winfo_screenwidth(), self.w.winfo_screenheight()
            w, h = self.tip.winfo_reqwidth(), self.tip.winfo_reqheight()
            self.tip.wm_geometry(f"+{max(0, min(x + 14, sw - w - 6))}+{max(0, min(y + 20, sh - h - 6))}")
        except Exception: self.tip = None
    def leave(self, e=None):
        if self.job:
            try: self.w.after_cancel(self.job)
            except Exception: pass
            self.job = None
        if self.tip:
            try: self.tip.destroy()
            except Exception: pass
            self.tip = None

class _Modal(tk.Toplevel if tk else object):
    def _place(self, parent):
        self.update_idletasks()
        w, h = self.winfo_reqwidth(), self.winfo_reqheight()
        x = parent.winfo_rootx() + max(0, (parent.winfo_width() - w) // 2); y = parent.winfo_rooty() + max(0, (parent.winfo_height() - h) // 3)
        self.geometry(f"+{x}+{y}")

class ChoiceDialog(_Modal):
    ICONS = {"question": ("?", C_BLUE), "warning": ("!", C_WARN), "info": ("i", C_BLUE), "error": ("×", C_ERR), "notice": ("!", C_BLUE)}
    def __init__(self, parent, title, text, buttons, default=0, cancel=None, icon="question"):
        super().__init__(parent); self.title(title); self.transient(parent); self.resizable(False, False)
        self.result = cancel if cancel is not None else len(buttons) - 1
        self.cancel = self.result
        frm = ttk.Frame(self, padding=16); frm.pack(fill="both", expand=True)
        logo = getattr(parent, "_dq_logo", None) if icon == "logo" else None
        if logo is not None:
            ttk.Label(frm, image=logo).grid(row=0, column=0, sticky="n", padx=(0, 12))
        else:
            ch, col = self.ICONS.get(icon, self.ICONS["question"])
            cv = tk.Canvas(frm, width=40, height=40, highlightthickness=0); cv.grid(row=0, column=0, sticky="n", padx=(0, 12))
            cv.create_oval(3, 3, 37, 37, fill=col, outline=col); cv.create_text(20, 20, text=ch, fill="white", font=("Segoe UI", 16, "bold"))
        bg = ttk.Style(self).lookup("TFrame", "background") or None
        longest = max((len(l) for l in plain(text).split("\n")), default=10)
        rich_box(frm, text, width_chars=min(78, max(30, longest)), bg=bg).grid(row=0, column=1, sticky="w")
        bf = ttk.Frame(frm); bf.grid(row=1, column=0, columnspan=2, sticky="e", pady=(16, 0))
        self.btns = []
        for i, b in enumerate(buttons):
            btn = ttk.Button(bf, text=b, command=lambda i=i: self.done(i)); btn.pack(side="left", padx=4); self.btns.append(btn)
        self.btns[default].focus_set()
        self.bind("<Return>", lambda e: self.done(default)); self.bind("<Escape>", lambda e: self.done(self.cancel))
        self.protocol("WM_DELETE_WINDOW", lambda: self.done(self.cancel))
        self._place(parent)
    def done(self, i): self.result = i; self.destroy()
    def show(self):
        self.grab_set(); self.wait_window(self); return self.result

class LangDialog(_Modal):
    """Language menu › Add a language: code (xx-xx) and name shown in the menu; result (code, name) or None"""
    def __init__(self, parent):
        super().__init__(parent); self.title(_E("translating.new_language")); self.transient(parent); self.resizable(False, False)
        self.result = None
        frm = ttk.Frame(self, padding=16); frm.pack(fill="both", expand=True)
        ttk.Label(frm, text=_E("translating.creates_new_language"), wraplength=520, justify="left").grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 12))
        self.code, self.name = tk.StringVar(), tk.StringVar()
        for r, (lab, var) in enumerate(((_E("translating.language_code"), self.code), (_E("translating.name_language_menu"), self.name)), start=1):
            ttk.Label(frm, text=lab).grid(row=r, column=0, sticky="w", padx=(0, 10), pady=3)
            e = ttk.Entry(frm, textvariable=var, width=28); e.grid(row=r, column=1, sticky="w", pady=3)
            if r == 1: e.focus_set()
        self.err = ttk.Label(frm, text="", foreground=C_ERR, wraplength=520, justify="left"); self.err.grid(row=3, column=0, columnspan=2, sticky="w", pady=(8, 0))
        bf = ttk.Frame(frm); bf.grid(row=4, column=0, columnspan=2, sticky="e", pady=(12, 0))
        ttk.Button(bf, text=_E("translating.create"), command=self.ok).pack(side="left", padx=4)
        ttk.Button(bf, text=_E("common.cancel"), command=self.destroy).pack(side="left", padx=4)
        self.bind("<Return>", lambda e: self.ok()); self.bind("<Escape>", lambda e: self.destroy())
        self._place(parent)
    def ok(self):
        code, name = self.code.get().strip().lower(), self.name.get().strip()
        if not LANG_CODE_RE.match(code): self.err.configure(text=_E("translating.code_must_have")); return
        if code in dict(ui_lang_names()) or lang_path(code).exists(): self.err.configure(text=_EF("translating.language_already_exists", code)); return
        if not name: self.err.configure(text=_E("translating.enter_name_shown")); return
        self.result = (code, name); self.destroy()
    def show(self):
        self.grab_set(); self.wait_window(self); return self.result


class PickDialog(_Modal):
    def __init__(self, parent, title, text, items, ok_label=_T("common.restore_backup")):
        super().__init__(parent); self.title(title); self.transient(parent)
        self.result = None
        frm = ttk.Frame(self, padding=14); frm.pack(fill="both", expand=True)
        ttk.Label(frm, text=plain(text), wraplength=640, justify="left").pack(anchor="w", pady=(0, 8))
        box = ttk.Frame(frm); box.pack(fill="both", expand=True)
        self.lb = tk.Listbox(box, height=min(max(len(items), 3), 10), width=max(60, min(110, max(len(s) for s in items) + 2)), activestyle="dotbox", exportselection=False)
        sb = ttk.Scrollbar(box, command=self.lb.yview); self.lb.configure(yscrollcommand=sb.set)
        self.lb.pack(side="left", fill="both", expand=True); sb.pack(side="right", fill="y")
        for s in items: self.lb.insert("end", s)
        self.lb.selection_set(0); self.lb.activate(0); self.lb.focus_set()
        bf = ttk.Frame(frm); bf.pack(anchor="e", pady=(12, 0))
        ttk.Button(bf, text=ok_label, command=self.ok).pack(side="left", padx=4)
        ttk.Button(bf, text=_T("common.cancel"), command=self.destroy).pack(side="left", padx=4)
        self.lb.bind("<Double-Button-1>", lambda e: self.ok()); self.bind("<Return>", lambda e: self.ok()); self.bind("<Escape>", lambda e: self.destroy())
        self._place(parent)
    def ok(self):
        s = self.lb.curselection(); self.result = s[0] if s else 0; self.destroy()
    def show(self):
        self.grab_set(); self.wait_window(self); return self.result

class TabUI:
    """what the engine sees: log, progress, dialogs and chosen phone, linked to the tab that started the step"""
    def __init__(self, tab, general=False): self.tab, self.app, self.g = tab, tab.app, (None if general else tab.g)
    def log(self, m, level="info"): self.app.ui(lambda: self.app.add_log(m, level, self.g))
    def progress(self, frac, text=""): self.app.ui(lambda: self.tab.set_progress(frac, text))
    def ask(self, *a, **k): return self.app.ask(*a, **k)
    def pick(self, *a, **k): return self.app.pick(*a, **k)
    def alert(self, *a, **k): return self.app.alert(*a, **k)
    def notify(self, *a, **k): return self.app.notify(*a, **k)
    def serial(self): return self.app.sel_serial

class GameTab:
    def __init__(self, app, g, nb):
        self.app, self.g, self.G, self.F = app, g, GAMES[g], GameFolder(g)
        self.frame = ttk.Frame(nb, padding=8)
        nb.add(self.frame, text=f"  {self.G['name']}  ")
        self.step_btn, self.step_lbl = {}, {}
        self.dirty, self.watch_next = True, None
        self.title_var = tk.BooleanVar(value=app.cfg.title(g))
        self.game_info = None
        self.build()

    # ------------------------------------------------------------ construction
    def tip(self, w, text): Tooltip(self.app, w, text)

    def build(self):
        f = self.frame
        head = ttk.Frame(f); head.pack(fill="x")
        try:
            self.game_img = tk.PhotoImage(data=GAME_PNG[self.g]); ttk.Label(head, image=self.game_img).pack(side="left", padx=(0, 8))
        except Exception: pass
        l = ttk.Label(head, text=self.G["name"], font=("Segoe UI", 15, "bold")); l.pack(side="left")
        l2 = ttk.Label(head, text="  —  " + self.G["sub"], foreground=C_GREY); l2.pack(side="left", pady=(5, 0))
        if APK_ONLY:
            self.tip(l, _F("tab.android_copies_original", self.G['name']))
            info = ttk.Label(f, text=_F("tab.android_already_contains", self.G['name'].replace(" ", "\u00a0")),
                             foreground=C_GREY, justify="left", wraplength=700)
            info.pack(fill="x", pady=(6, 0)); self.autowrap(info)
        else: self.tip(l, _F("tab.french_patch_android", self.G['name'], self.G['rom_label']))
        cols = ttk.Frame(f); cols.pack(fill="x", pady=(6, 4))
        cols.columnconfigure(0, weight=1, uniform="cols"); cols.columnconfigure(1, weight=1, uniform="cols")
        # ---- verifications (colonne de gauche)
        lf = ttk.LabelFrame(cols, text=_T("tab.checks"), padding=(8, 6)); lf.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        self.tip(lf, _T("tab.everything_tool_checks"))
        lf.columnconfigure(2, weight=1)
        self.chk, r = {}, 0
        CAPS = [("rom", _T("tab.ds_rom")), ("deps", _T("tab.programs")), ("phone", _T("phone.phone")), ("game", _T("tab.installed_game")), ("texts", _T("tab.texts")), ("next", _T("tab.next"))]
        if APK_ONLY: CAPS = [c for c in CAPS if c[0] not in ("rom", "texts")]          # copy only: no ROM, no texts
        TIPS = {"rom": lambda: _F("tab.european_ds_rom", self.G['name'], self.G['rom_label'], self.app.cfg.rom_dir() or _T("tab.not_chosen_yet")),
                "deps": lambda: (_T("tab.programs_needed_steps") if APK_ONLY else _T("tab.programs_needed_steps_adb")) + "\n".join(f"• {d['name']} : {d['detail']}" for d in (self.app.deps or [])) + _T("tab.details_download_dependencies"),
                "phone": _T("tab.state_usb_link"),
                "game": _T("tab.version_game_installed"),
                "texts": _T("tab.file_all_game"),
                "next": _T("tab.what_run_now")}
        for key, cap in CAPS:
            dot = ttk.Label(lf, text="●", foreground=C_GREY); dot.grid(row=r, column=0, sticky="nw", pady=(3, 0))
            c = ttk.Label(lf, text=cap, font=("Segoe UI", 9, "bold")); c.grid(row=r, column=1, sticky="nw", padx=(4, 10), pady=(3, 0))
            lbl = ttk.Label(lf, text="", wraplength=330, justify="left"); lbl.grid(row=r, column=2, sticky="we", pady=(3, 0)); self.autowrap(lbl)
            for w_ in (dot, c, lbl): self.tip(w_, TIPS[key])
            self.chk[key] = (dot, lbl); r += 1
            if key == "rom":
                self.b_rom = ttk.Button(lf, text=_T("tab.choose_rom_folder"), command=self.app.choose_rom_dir); self.b_rom.grid(row=r, column=2, sticky="w", pady=(4, 4)); r += 1
                self.tip(self.b_rom, _T("tab.chooses_folder_contains"))
            elif key == "deps":
                self.b_deps = ttk.Button(lf, text=_T("tab.download_what_s"), command=lambda: self.app.download_missing())
                self.b_deps.grid(row=r, column=2, sticky="w", pady=(4, 4)); self.b_deps.grid_remove(); r += 1
                self.tip(self.b_deps, _T("tab.downloads_all_missing"))
            elif key == "phone":
                self.dev_var = tk.StringVar()
                self.dev_cb = ttk.Combobox(lf, textvariable=self.dev_var, state="readonly", width=34)
                self.dev_cb.grid(row=r, column=2, sticky="we", pady=(4, 2)); self.dev_cb.grid_remove(); r += 1
                self.dev_cb.bind("<<ComboboxSelected>>", lambda e: self.app.select_device(self.dev_cb.current()))
                self.tip(self.dev_cb, _T("tab.several_devices_plugged"))
        # ---- steps and option (right column)
        right = ttk.Frame(cols); right.grid(row=0, column=1, sticky="nsew", padx=(6, 0))
        lf = ttk.LabelFrame(right, text=_T("tab.steps") if APK_ONLY else _T("tab.patch_steps"), padding=(8, 6)); lf.pack(fill="x")
        if APK_ONLY: self.tip(lf, _T("tab.button_stays_greyed"))
        else: self.tip(lf, _T("tab.4_steps_run"))
        svf = ttk.LabelFrame(right, text=_T("tab.saves"), padding=(8, 6)); svf.pack(fill="x", pady=(8, 0))
        if APK_ONLY: self.tip(svf, _T("tab.local_saves_game"))
        else: self.tip(svf, _T("tab.local_saves_game_extract"))
        row = 0
        def step_row(n, row, lf=lf):
            label = STEPS[n - 1][1]
            par = lf
            if n == 3:                       # shared line: the box of the option (right-aligned), the button takes the rest
                par = ttk.Frame(lf); par.grid(row=row, column=1, sticky="we", pady=3)
                par.columnconfigure(0, weight=1); par.columnconfigure(1, weight=0)
            b = ttk.Button(par, text=(f"{STEP_NUM[n]}  ·  {label}" if STEP_NUM[n] and not APK_ONLY else label), width=(10 if n == 3 else 32), style="Step.TButton", command=lambda n=n: self.run_step(n))
            if n == 3:
                b.grid(row=0, column=0, sticky="we")
                self.cb_title = ttk.Checkbutton(par, text=_T("tab.fr_title_screen"), variable=self.title_var, style="Opt.TCheckbutton", command=self.on_title)
                self.cb_title.grid(row=0, column=1, sticky="e", padx=(12, 0))
            else: b.grid(row=row, column=1, sticky="we", pady=3)
            s_ = ttk.Label(lf, text="", width=2, anchor="center", font=(ICON_FONT, 15, "bold")); s_.grid(row=row, column=2, padx=(10, 4))
            self.step_btn[n], self.step_lbl[n] = b, s_
            self.tip(b, lambda n=n: self.tip_step(n)); self.tip(s_, lambda n=n: self.tip_status(n))
        for n in MAIN_STEPS: step_row(n, row); row += 1
        for i, n in enumerate(SAVE_STEPS): step_row(n, i, svf)
        lf.columnconfigure(1, weight=1); svf.columnconfigure(1, weight=1)
        self.title_var.trace_add("write", lambda *a: self.show_title())
        self.show_title()
        tip_t = _T("tab.ticked_unticked_off")
        def tip_title():
            if not title_libs()[0]: return _T("tab.option_unavailable_logo") + tip_t
            w = self.why_step(3)
            return (_T("tab.option_available_same") + w[2:] + "\n\n" if w else "") + tip_t
        if not APK_ONLY: self.tip(self.cb_title, tip_title)

    # ------------------------------------------------------------ availability of the steps
    NEED = {1: ("disk", "adb"), 2: ("disk",), 3: ("disk",), 4: ("disk", "adb"), 5: ("disk", "adb", "java", "signer"), 6: ("adb",)}
    def why_step(self, n):
        """None if step n can be started, otherwise the reason ("⏳" waiting, "⛔" to fix)"""
        a, F = self.app, self.F
        if a.busy is not None: return _T("steps.operation_progress") + a.busy_title + _T("steps.wait_finish_click")
        if a.deps is None: return _T("steps.checking_required_programs")
        bad = [d for d in a.deps if d["key"] in self.NEED[n] and d["ok"] is not True]
        if bad: return "⛔ " + a.deps_problem(bad) + "."
        if n == 2:
            if not self.rom_ok(): return "⛔ " + self.app.rom_state(self.g)[1]
            if not self.status(1)[0]: return _T("steps.step_1_first")
            return None
        if n == 3:
            if not ((F.build / PACK).is_file() and game_texts_json(F).is_file() and F.state().get("step2")): return _T("steps.step_2_first")
            return None
        if a.phone["state"] != "ok": return _T("steps.phone_not_available") + plain(a.phone["text"])
        gi = a.game_info.get(self.g)
        if gi is None: return _T("steps.checking_game_phone")
        if n == 5:
            if not self.status(3)[0] and not (F.patched / PACK).is_file(): return _T("steps.step_3_first")
            return None                     # game missing: step 5 can install the French version (resume after an interrupted installation)
        if not gi.get("installed"): return _F("steps.not_installed_phone", self.G['name'])
        if n == 6 and not list_backups(F): return _T("steps.no_backup_saves")
        return None
    def tip_step(self, n):
        w = self.why_step(n)
        gi = self.app.game_info.get(self.g)
        if not w and n == 5 and gi is not None and not gi.get("installed"): w = _T("steps.game_no_longer")
        return (w + "\n\n" if w else "") + self.step_help(n)
    def step_help(self, n):
        if APK_ONLY and n == 4: return _T("steps.copies_local_saves_phone")
        return STEPS[n - 1][2]
    def tip_status(self, n):
        extra = ""
        if n == 1:
            a = apk_status(self.g, self.F.apks)
            if a["names"]: extra = "\n".join(f"• {x} ({fmt_size((self.F.apks / x).stat().st_size)})" for x in a["names"]) + "\n\n"
        elif n == 4:
            b = list_backups(self.F)
            if b: extra = "\n".join(_F("tab.file_s", fmt_dt(x['ts']), len(x['files'])) + (f" · {x['reason']}" if x["reason"] else "") for x in b[:8]) + "\n\n"
        return self.status(n)[1] + "\n" + extra + self.step_help(n)
    def autowrap(self, lbl, pad=4):
        """the text of the label wraps according to the width really available (never cut)"""
        def cfg(e):
            w = e.width - pad
            if w > 40 and abs(w - int(str(lbl.cget("wraplength")) or 0)) > 3: lbl.configure(wraplength=w)
        lbl.bind("<Configure>", cfg)

    # ------------------------------------------------------------ state
    def rom_ok(self): return self.app.rom_state(self.g)[0] == "ok"

    def status(self, n):
        """(done, text) of step n from the folders and state.json"""
        F = self.F; st = F.state()
        if n == 1:
            a = apk_status(self.g, F.apks)
            if a["ok"] and a["patched"] is False: return True, _F("tab.original_apks", len(a['names']), fmt_dt_short(a['newest']))
            if a["ok"] and a["patched"]: return False, _T("tab.apks_folder_contains")
            return False, _T("tab.not_done_yet") + ("" if not F.apks.is_dir() else f" ({a['why']})")
        def redone(cur, *prev):                       # a previous step run again after this one
            d = (st.get(cur) or {}).get("date", 0)
            for k, lab in prev:
                if (st.get(k) or {}).get("date", 0) > d: return _F("tab.run_again_run", lab)
            return None
        if n == 2:
            s = st.get("step2")
            if s and (F.build / PACK).is_file() and game_texts_json(F).is_file():
                r_ = redone("step2", ("step1", _T("tab.step_1")))
                if r_: return False, r_
                return True, _F("tab.done", fmt_dt_short(s['date']))
            if s and (F.build / PACK).is_file(): return False, _T("tab.text_file_missing")
            return False, _T("tab.not_done_yet")
        if n == 3:
            s = st.get("patch")
            if s and (F.patched / PACK).is_file():
                why_ = patch_stale(F, self.app.cfg)
                if why_: return False, _F("tab.run_again", why_)
                r_ = redone("patch", ("step1", _T("tab.step_1")), ("step2", _T("tab.step_2")))
                if r_: return False, r_
                return True, _F("tab.done_change_s", fmt_dt_short(s['date']), s.get('chg', 0)) + (_F("tab.not_applied", s['refused']) if s.get("refused") else "")
            return False, _T("tab.not_done_yet")
        if n == 4:
            b = list_backups(F)
            if b: return True, _F("tab.backup_s_last", len(b), fmt_dt_short(b[0]['ts']))
            if st.get("step3", {}).get("empty"): return False, _T("tab.no_save_found")
            return False, _T("tab.not_done_yet")
        if n == 5:
            s = st.get("step4")
            r_ = redone("step4", ("step1", _T("tab.step_1")), ("step2", _T("tab.step_2")), ("patch", _T("tab.step_3"))) if s else None
            if r_: return False, r_
            if s: return True, _F("tab.done", fmt_dt_short(s['date']))
            return False, _T("tab.not_done_yet")
        if n == 6:
            s = st.get("step5"); s4 = st.get("step4")
            if s and (not s4 or s["date"] >= s4["date"]): return True, _F("tab.done", fmt_dt_short(s['date']))
            return False, _T("tab.not_done_yet")

    def set_chk(self, key, level, text, bold=False):
        dot, lbl = self.chk[key]
        col = {"ok": C_OK, "err": C_ERR, "warn": C_WARN, "wait": C_GREY, "off": C_GREY}[level]
        dot.configure(foreground=col)
        lbl.configure(text=plain(text), foreground=(C_ERR if level == "err" else C_WARN if level == "warn" else C_GREY if level in ("wait", "off") else "") or "",
                      font=("Segoe UI", 9, "bold") if bold else ("Segoe UI", 9))

    def refresh(self):
        a = self.app
        if a.cur_game() != self.g:                                   # hidden tab: refreshed when it is shown
            self.dirty = True
            if self.watch_next: self.report_next(*self.next_info())
            return
        self.dirty = False
        busy = a.busy is not None
        # ROM
        if not APK_ONLY:
            lv, txt = a.rom_state(self.g)
            self.set_chk("rom", lv, txt, bold=(lv == "err"))
            self.b_rom.configure(state="disabled" if busy else "normal")
        # programs
        if a.deps is None: self.set_chk("deps", "wait", _T("deps.checking")); self.b_deps.grid_remove()
        else:
            bad = a.deps_bad()
            if not bad:
                lib = next((d for d in a.deps if d["key"] == "libs"), None)
                self.set_chk("deps", "ok", _T("tab.all_present") + ("" if APK_ONLY or not lib or lib["ok"] is True else _T("tab.except_optional_logo")) + ".")
                self.b_deps.grid_remove()
            else:
                self.set_chk("deps", "err", a.deps_problem() + ".", bold=True)
                if a.fixable_deps(): self.b_deps.grid(); self.b_deps.configure(state="disabled" if busy else "normal")
                else: self.b_deps.grid_remove()
        # texts
        J = game_texts_json(self.F)
        st_txt = self.texts_status(J)
        if not APK_ONLY: self.set_chk("texts", "warn" if _T("tab.run_steps_3") in st_txt else ("ok" if J.is_file() else "off"), st_txt.replace(_T("tab.texts_label"), "", 1))
        # steps
        nxt = None
        for n in sorted(TAB_STEPS):                 # work order: APKs, texts, patch, extract the saves, install, import
            done, txt = self.status(n)
            icon, col = ("✔", C_OK) if done else (("⚠", C_WARN) if (txt.startswith("⚠") or _T("tab.no_save") in txt) else ("✖", C_ERR))
            self.step_lbl[n].configure(text=icon, foreground=col)            # the detail is in the tooltip (hover the icon)
            skip = (n == 4 and _T("tab.no_save") in txt) or (n == 6 and not list_backups(self.F))      # nothing to extract / nothing to import
            if not done and not skip and nxt is None: nxt = n
        why = {}
        for n in sorted(TAB_STEPS):
            why[n] = self.why_step(n)
            self.step_btn[n].configure(state="normal" if why[n] is None else "disabled")
        if nxt is None: self.set_chk("next", "ok", _T("tab.all_done_original") if APK_ONLY else _T("tab.all_steps_done"))
        elif why[nxt] is None: self.set_chk("next", "ok", _F("tab.ready", step_title(nxt)), bold=True)
        else: self.set_chk("next", "wait" if why[nxt].startswith("⏳") else "err", _F("common.label_value", step_title(nxt), why[nxt][2:]))
        self.report_next(nxt, why.get(nxt))
        libs_ok = title_libs()[0]
        if not APK_ONLY: self.cb_title.configure(state="disabled" if (busy or not libs_ok or why.get(3) is not None) else "normal")   # greyed like step 3
        want = bool(self.app.cfg.title(self.g)) and libs_ok
        if not APK_ONLY and self.title_var.get() != want: self.title_var.set(want)       # without the modules, the option is shown unchecked (the remembered choice is kept)
        self.refresh_phone()

    def next_info(self):
        """(next step to do or None, reason if it is not available), in work order"""
        for n in sorted(TAB_STEPS):
            done, txt = self.status(n)
            if done or (n == 4 and _T("tab.no_save") in txt) or (n == 6 and not list_backups(self.F)): continue
            return n, self.why_step(n)
        return None, None

    def report_next(self, nxt, why):
        """after a successful step: the log says which one is next, and when it becomes available"""
        w = self.watch_next
        if not w: return
        if nxt is None:
            self.add_log(_T("tab.all_done_original") if APK_ONLY else _T("steps.all_steps_done"), "ok")
            self.watch_next = None; return
        if why is None:
            self.add_log(_F("steps.next_available", step_title(nxt)), "ok"); self.watch_next = None
        elif why.startswith("⏳"):
            if w != "attente": self.add_log(_F("steps.next_few_more", step_title(nxt), why[2:]), "info"); self.watch_next = "attente"
        else:
            self.add_log(_F("steps.next", step_title(nxt), why[2:]), "warn"); self.watch_next = None

    def refresh_phone(self):
        if self.app.cur_game() != self.g: self.dirty = True; return
        ph = self.app.phone
        lv = "ok" if ph["state"] == "ok" else ("wait" if ph["state"] == "init" else "err")
        self.set_chk("phone", lv, ph["text"].replace(_T("phone.phone_label"), "", 1), bold=(lv == "err"))
        devs = ph.get("devices", [])
        if len(devs) > 1:
            self.dev_cb.configure(values=[f"{d['model'] or d['serial']}  ({d['serial']}, {d['state']})" for d in devs])
            sel = self.app.sel_index()
            if sel is not None: self.dev_cb.current(sel)
            self.dev_cb.grid()
        else: self.dev_cb.grid_remove()
        gi = self.app.game_info.get(self.g)
        if ph["state"] != "ok": self.set_chk("game", "off", _T("phone.phone_not_available"))
        elif gi is None: self.set_chk("game", "wait", _T("phone.checking_phone"))
        elif not gi["installed"]: self.set_chk("game", "err", _F("phone.not_installed_phone_2", self.G['name']), bold=True)
        else:
            pt = {True: _T("phone.already_patched"), False: _T("phone.original_version_not"), None: _T("phone.patch_state_cannot")}[gi.get("patched")]
            self.set_chk("game", "ok", _F("phone.version", gi['version'] or '?', pt))

    # ------------------------------------------------------------ log / progress
    # the log is shared by the 3 tabs (App): each line carries the name of the game
    def add_log(self, msg, level="info"): self.app.add_log(msg, level, self.g)
    def set_progress(self, frac, text=""): self.app.set_progress(frac, text)
    @property
    def log_txt(self): return self.app.log_txt
    @property
    def pb(self): return self.app.pb

    # ------------------------------------------------------------ actions
    def texts_status(self, J):
        if not J.is_file(): return _T("texts.texts_not_prepared")
        st = self.F.state()
        txt = _F("texts.texts_prepared", J.name, fmt_dt_short((st.get('step2') or {}).get('date') or J.stat().st_mtime))
        if json_edited(self.F): txt += _F("texts.edited", fmt_dt_short(J.stat().st_mtime))
        if patch_stale(self.F, self.app.cfg) == _T("texts.texts_changed_since"): txt += _T("tab.run_steps_3")
        return txt + "."

    def open_texts(self):
        d = self.F.texts
        if not game_texts_json(self.F).is_file(): return
        self.open_dir(d)

    def show_title(self): pass                    # check box: it follows title_var by itself

    def on_title(self):
        self.app.cfg.set_title(self.g, self.title_var.get())
        self.add_log(_T("patch.logo_title_screen") + (_T("patch.translated_2") if self.title_var.get() else _T("patch.original_english_2")) + _T("patch.next_step_3"), "ok")
        self.app.refresh_all()

    def open_folder(self):
        d = self.F.root if self.F.exists() else APP_DIR
        try:
            if IS_WIN: os.startfile(str(d))
            else: subprocess.Popen(["xdg-open", str(d)])
        except Exception as e: self.add_log(_F("common.unable_open_folder", e), "warn")

    def open_dir(self, d):
        try:
            if IS_WIN: os.startfile(str(d))
            else: subprocess.Popen(["xdg-open", str(d)])
        except Exception: pass

    def run_step(self, n):
        fn = lambda e, m=STEP_FN[n]: getattr(e, m)(self.g)
        self.run(_F("steps.step", STEP_NUM[n], STEPS[n - 1][1]) if STEP_NUM[n] and not APK_ONLY else STEPS[n - 1][1], fn, step=n)

    def run(self, title, fn, after=None, general=False, step=None):
        """general=True: operation that does not concern this game (dependencies) -> log "General" """
        a = self.app
        if a.busy is not None: return
        a.set_busy(self, title)
        CANCEL.clear()
        a.add_log(f"━━━  {title}  ━━━", "head", None if general else self.g)
        def work():
            err = None
            try: fn(Engine(TabUI(self, general), a.cfg))
            except Abort as e:
                err = e
                self.app.ui(lambda m=e.msg, lv=e.level: a.add_log(m, lv, None if general else self.g))
            except BaseException as e:
                tb = traceback.format_exc(); txt = _F("tab.unexpected_error", type(e).__name__, e)
                self.app.ui(lambda: a.add_log(txt + "\n" + tb, "err", None if general else self.g))
                err = Abort(txt + _T("tab.details_log_copy"), _T("tab.unexpected_error_2"))
            def fin():
                if step in (1, 5, 6) or err: a.invalidate_game_info()    # only these steps touch the phone (the state of the game is read again right away)
                if step and not err: self.watch_next = True
                a.set_busy(None); self.set_progress(0, ""); self.pb.stop()
                a.refresh_all()
                if after and not err: after()
            a.ui(fin)
            if err and err.alert: a.alert(err.title, err.msg, err.level)
        threading.Thread(target=work, daemon=True).start()

class App:
    def __init__(self, root=None):
        self.root = root or tk.Tk()
        try:
            self.logo = logo_images()
            self.root.iconphoto(True, *(self.logo[k] for k in (128, 64, 48, 32, 24, 16)))
            self.root._dq_logo = self.logo[64]
        except Exception: self.logo = {}
        self.ui_thread = threading.current_thread()
        try: self.layout = migrate_layout()                   # version 1.26 and older: French folder and file names renamed
        except Exception as e: self.layout = ([], [f"({type(e).__name__} : {e})"])
        self.cfg = Config()
        self.q = queue.Queue()
        self.busy, self.busy_title = None, ""
        self.deps, self.deps_sig, self.deps_alerted, self.deps_time = None, None, False, 0.0
        self.phone = dict(state="init", text=_T("app.looking_phone"), devices=[])
        self.sel_serial = None
        self.game_info, self.gi_time = {}, {}
        self.rom_info, self.rom_scan_time = {}, 0.0
        self.poll_wake = threading.Event()
        self.alerts, self.asked = [], []
        try: self.answers = json.loads(os.environ["DQTOOL_ANSWERS"]) if os.environ.get("DQTOOL_ANSWERS") else None
        except Exception: self.answers = None
        self.stop_poll = False
        self.setup_style()
        self.root.title(WINDOW_TITLE)
        self.root.geometry("1100x780"); self.root.minsize(980, 660)
        self.dep_wins, self.help_wins, self.deps_menu_sig = {}, {}, None
        self.build_menu()
        self.nb = ttk.Notebook(self.root); self.nb.pack(fill="x", padx=6, pady=(6, 0))
        self.build_log()
        mv, left = self.layout
        if mv: self.add_log(_T("app.folders_tidied_up") + ", ".join(mv) + _F("app.folders_next_tool", GAMES_DIR.name, DEPS_DIR.name), "ok")
        if left: self.add_log(_T("app.not_moved_file") + " ; ".join(left) + _T("app.new_attempt_next"), "warn")
        self.tabs = {g: GameTab(self, g, self.nb) for g in GAMES}
        self.cur_g = 4
        try: self.nb.select(self.tabs.get(int(self.cfg.d.get("tab", 4)), self.tabs[4]).frame)
        except Exception: pass
        self.nb.bind("<<NotebookTabChanged>>", self.on_tab)
        self.on_tab()
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)
        self.root.bind("<FocusIn>", self.on_focus)
        if not APK_ONLY: self.auto_roms()
        self.refresh_all()
        self.root.after(40, self.pump)
        self.check_deps_async()
        threading.Thread(target=self.poller, daemon=True).start()

    # ------------------------------------------------------------ style
    def setup_style(self):
        st = ttk.Style(self.root)
        try: st.theme_use("vista" if IS_WIN else "clam")
        except Exception: pass
        for nm in ("TkDefaultFont", "TkTextFont", "TkMenuFont"):
            try: tkfont.nametofont(nm).configure(family="Segoe UI" if IS_WIN else "DejaVu Sans", size=9)
            except Exception: pass
        st.configure("TButton", padding=(8, 4))
        st.configure("Step.TButton", anchor="w", padding=(12, 6))       # buttons of the steps: text aligned left
        st.configure("Opt.TCheckbutton", padding=(2, 4))                   # box of the logo / title screen option, right of the button of step 3
        st.configure("TNotebook.Tab", padding=(10, 6))

    # ------------------------------------------------------------ plomberie UI / threads
    def ui(self, fn): self.q.put(fn)
    def pump(self):
        try:
            for _ in range(400):
                fn = self.q.get_nowait()
                try: fn()
                except Exception: traceback.print_exc()
        except queue.Empty: pass
        if not self.stop_poll: self.root.after(40, self.pump)

    def call_ui(self, fn):
        """runs fn in the interface thread and waits for the result (called from a worker thread)"""
        if threading.current_thread() is self.ui_thread: return fn()
        ev, box = threading.Event(), []
        def go():
            try: box.append(fn())
            except BaseException as e: box.append(e)
            ev.set()
        self.ui(go)
        while not ev.wait(0.2):
            if CANCEL.is_set(): raise Abort(_T("common.step_cancelled"), _T("common.cancelled"), "warn", alert=False)
        if isinstance(box[0], BaseException): raise box[0]
        return box[0]

    def scripted(self, buttons=None, n=None):
        """programmed answer (tests) or None"""
        if self.answers is None: return None
        a = self.answers.pop(0) if self.answers else 0
        if isinstance(a, str) and buttons:
            for i, b in enumerate(buttons):
                if a.lower() in b.lower(): return i
            return 0
        return a if isinstance(a, int) else 0

    def ask(self, title, text, buttons, default=0, cancel=None, icon="question"):
        self.asked.append((title, text, list(buttons)))
        r = self.scripted(buttons)
        if r is not None: return r
        return self.call_ui(lambda: ChoiceDialog(self.root, title, text, buttons, default, cancel, icon).show())

    def pick(self, title, text, items):
        self.asked.append((title, text, list(items)))
        r = self.scripted()
        if r is not None: return None if r < 0 else r
        return self.call_ui(lambda: PickDialog(self.root, title, text, items).show())

    def notify(self, title, text):
        """non-blocking information (blue "!"): the running operation goes on"""
        self.alerts.append((title, text, "notice"))
        if self.answers is not None: return
        self.ui(lambda: ChoiceDialog(self.root, title, text, ["OK"], default=0, cancel=0, icon="notice"))

    def alert(self, title, text, level="err", wait=True):
        self.alerts.append((title, text, level))
        if self.answers is not None: return
        icon = {"err": "error", "warn": "warning", "logo": "logo"}.get(level, "info")
        fn = lambda: ChoiceDialog(self.root, title, text, ["OK"], default=0, cancel=0, icon=icon).show()
        if wait: self.call_ui(fn)
        else: fn()

    def set_busy(self, tab, title=""):
        self.busy, self.busy_title = tab, title
        if tab is None: CANCEL.clear()
        self.refresh_all()

    def cancel(self):
        if self.busy is not None:
            self.busy.add_log(_T("app.cancellation_requested"), "warn"); cancel_all()

    def cur_game(self):
        """tab shown (remembered value: readable from the other threads without touching Tk)"""
        return self.cur_g

    def on_tab(self, e=None):
        for g, t in self.tabs.items():
            if str(t.frame) == self.nb.select(): self.cur_g = g
        self.cfg.d["tab"] = self.cur_g; self.cfg.save()
        self.gi_time.pop(self.cur_g, None); self.poll_wake.set()
        t = self.tabs.get(self.cur_g) if hasattr(self, "tabs") else None
        if t is not None and t.dirty: t.refresh()

    def refresh_all(self):
        for t in self.tabs.values(): t.refresh()          # only the tab shown is really refreshed (the others will be when shown)
        self.b_cancel.configure(state="normal" if self.busy is not None else "disabled")
        for k, w in list(self.dep_wins.items()):
            try: w.refresh()
            except Exception: self.dep_wins.pop(k, None)
        self.update_deps_menu()

    # ------------------------------------------------------------ shared log (file dependencies\log.txt)
    def build_log(self):
        lf = ttk.LabelFrame(self.root, text=_T("log.log"), padding=4); lf.pack(fill="both", expand=True, padx=6, pady=(4, 6))
        pf = ttk.Frame(lf); pf.pack(side="bottom", fill="x", pady=(4, 0))          # packed first: the progress bar stays visible even if the window is low
        tf = ttk.Frame(lf); tf.pack(fill="both", expand=True)
        self.log_txt = tk.Text(tf, height=12, wrap="word", state="disabled", borderwidth=0, font=("Segoe UI", 9))
        sb = ttk.Scrollbar(tf, command=self.log_txt.yview); self.log_txt.configure(yscrollcommand=sb.set)
        self.log_txt.pack(side="left", fill="both", expand=True); sb.pack(side="right", fill="y")
        for tg, kw in dict(info={}, ok=dict(foreground=C_OK), warn=dict(foreground=C_WARN), err=dict(foreground=C_ERR, font=("Segoe UI", 9, "bold")),
                           head=dict(foreground=C_BLUE, font=("Segoe UI", 10, "bold"), spacing1=6), script=dict(foreground=C_GREY, font=("Consolas", 9)),
                           game=dict(foreground=C_BLUE), hist=dict(foreground="#8a8a8a"),
                           sep=dict(foreground=C_BLUE, font=("Segoe UI", 9, "bold"), justify="center", spacing1=8, spacing3=8),
                           b=dict(font=("Segoe UI", 9, "bold"))).items():
            self.log_txt.tag_configure(tg, **kw)
        Tooltip(self, self.log_txt, _F("log.log_shared_3", LOG_PATH))
        self.pb = ttk.Progressbar(pf, mode="determinate", length=260); self.pb.pack(side="left")
        self.pb_lbl = ttk.Label(pf, text="", foreground=C_GREY); self.pb_lbl.pack(side="left", padx=8)
        self.b_cancel = ttk.Button(pf, text=_T("log.cancel_step"), command=self.cancel, state="disabled"); self.b_cancel.pack(side="right")
        self.b_copy = ttk.Button(pf, text=_T("log.copy_log"), command=self.copy_log); self.b_copy.pack(side="right", padx=6)
        Tooltip(self, self.pb, _T("log.progress_current_operation"))
        Tooltip(self, self.b_cancel, _T("log.interrupts_current_operation"))
        Tooltip(self, self.b_copy, _T("log.copies_whole_displayed"))
        self.load_log()

    def load_log(self):
        """reloads the history of log.txt (end of the file), then a separator for the new session"""
        lines = []
        try:
            if LOG_PATH.is_file():
                if LOG_PATH.stat().st_size > LOG_MAX:                   # file too big: the end is kept
                    data = LOG_PATH.read_bytes()[-LOG_MAX // 2:]
                    data = data[data.find(b"\n") + 1:]
                    LOG_PATH.write_bytes(data)
                lines = LOG_PATH.read_text(encoding="utf-8", errors="replace").splitlines()[-LOG_SHOW:]
        except Exception: lines = []
        t = self.log_txt; t.configure(state="normal")
        if lines:
            t.insert("end", _F("log.history", LOG_PATH.name), "sep")
            for ln in lines:
                m = re.match(r"^(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d) \| (\w+) *\| (\w*) *\| (.*)$", ln)
                if not m: t.insert("end", ln + "\n", "hist"); continue
                d, lv, g, msg = m.groups(); lv = lv.lower()
                if lv == "script": t.insert("end", "    " + msg + "\n", ("script", "hist")); continue
                if msg.startswith("━━━━") and lv == "sep": t.insert("end", msg + "\n", "sep"); continue
                t.insert("end", f"[{d[8:10]}/{d[5:7]} {d[11:]}] ", "hist")
                t.insert("end", (g or _T("log.general")) + " · ", "hist")
                t.insert("end", msg + "\n", ("hist", "err") if lv == "err" else "hist")
        stamp = fmt_dt_short(time.time())
        sep = _F("log.new_session", stamp)
        t.insert("end", sep + "\n", "sep"); t.see("end"); t.configure(state="disabled")
        self._sep_pending = sep                     # written to the file at the first real entry of the session

    def write_log(self, level, game, line):
        sep, self._sep_pending = getattr(self, "_sep_pending", None), None
        if sep and level != "SEP": self.write_log("SEP", "", sep)
        try:
            LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
            with open(LOG_PATH, "a", encoding="utf-8") as f:
                f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} | {level.upper():6s} | {game:3s} | {line}\n")
        except Exception: pass

    def add_log(self, msg, level="info", g=None):
        ts = time.strftime("%H:%M:%S"); tag = f"DQ{g}" if g else _T("log.general")       # "General": message that does not concern a game (phone, dependencies...)
        t = self.log_txt; t.configure(state="normal")
        for k, ln in enumerate(str(msg).splitlines() or [""]):
            if level == "script": t.insert("end", "    " + ln + "\n", "script")
            elif k == 0:
                t.insert("end", f"[{ts}] ", level)
                t.insert("end", tag + " · ", "game")
                rich_insert(t, ln + "\n", level)
            else: rich_insert(t, "           " + ln + "\n", level)
            self.write_log(level, tag, plain(ln))
        t.see("end"); t.configure(state="disabled")

    def set_progress(self, frac, text=""):
        if frac is None:
            if str(self.pb["mode"]) != "indeterminate": self.pb.configure(mode="indeterminate"); self.pb.start(14)
        else:
            if str(self.pb["mode"]) != "determinate": self.pb.stop(); self.pb.configure(mode="determinate")
            self.pb["value"] = max(0.0, min(100.0, frac * 100.0))
        self.pb_lbl.configure(text=text)

    def copy_log(self):
        self.root.clipboard_clear(); self.root.clipboard_append(self.log_txt.get("1.0", "end"))
        self.b_copy.configure(text=_T("log.log_copied")); self.root.after(1800, lambda: self.b_copy.configure(text=_T("log.copy_log")))

    # ------------------------------------------------------------ menu
    def cur_tab(self): return self.tabs[self.cur_game()]

    def build_menu(self):
        m = tk.Menu(self.root)
        self.m_file = f = tk.Menu(m, tearoff=0, postcommand=self.update_file_menu)
        f.add_command(label=_T("menu.open_game_folder"), command=lambda: self.cur_tab().open_folder())
        if not APK_ONLY: f.add_command(label=_T("menu.open_texts_folder"), command=lambda: self.cur_tab().open_texts())
        f.add_separator(); f.add_command(label=_T("menu.quit"), command=self.on_close)
        m.add_cascade(label=_T("menu.file"), menu=f)
        self.m_deps = tk.Menu(m, tearoff=0, postcommand=lambda: self.update_deps_menu(force=True))
        m.add_cascade(label=_T("menu.dependencies"), menu=self.m_deps)
        self.update_deps_menu(force=True)
        self.build_lang_menu(m)
        h = tk.Menu(m, tearoff=0)
        h.add_command(label=_T("menu.about_project"), command=lambda: self.show_help("pres"))
        h.add_command(label=_T("menu.folders_troubleshooting"), command=lambda: self.show_help("tech"))
        if not APK_ONLY: h.add_command(label=_T("menu.how_edit_texts"), command=lambda: self.show_help("editing"))
        h.add_command(label=_T("menu.to_do"), command=lambda: self.show_help("todo"))
        h.add_separator(); h.add_command(label=_T("menu.about"), command=self.about)
        m.add_cascade(label=_T("menu.help"), menu=h)
        self.root.configure(menu=m); self.menu = m

    # ------------------------------------------------------------ interface language
    def build_lang_menu(self, m):
        lm = tk.Menu(m, tearoff=0)
        self.lang_var = tk.StringVar(value=UI_LANG_SETTING)
        sysname = dict(ui_lang_names()).get(_sys_lang(), "English")
        lm.add_radiobutton(label=_F("lang.system_language", sysname), value=LANG_SYSTEM, variable=self.lang_var, command=lambda: self.set_lang(LANG_SYSTEM))
        lm.add_separator()
        for code, name in ui_lang_names():
            lm.add_radiobutton(label=name, value=code, variable=self.lang_var, command=lambda c=code: self.set_lang(c))
        lm.add_radiobutton(label=_T("lang.other_english_interface"), value=LANG_OTHER, variable=self.lang_var, command=lambda: self.set_lang(LANG_OTHER))
        lm.add_separator()
        # translating the tool: in English only, whatever the interface language
        lm.add_command(label=_E("translating.add_language"), command=self.add_language)
        lm.add_command(label=_E("translating.open_languages_folder"), command=lambda: self.open_lang_dir())
        lm.add_command(label=_E("translating.reload_texts"), command=lambda: self.ask_restart(_E, title="translating.reload_texts", text="translating.reload_texts_restart", busy="translating.reload_busy"))
        word = _T("lang.language")
        m.add_cascade(label=word if word == _EN["lang.language"] else f"{word} ({_EN['lang.language']})", menu=lm)

    def set_lang(self, code):
        self.lang_var.set(code)
        if code == UI_LANG_SETTING: return
        self.cfg.d["lang"] = code; self.cfg.save()
        new = _sys_lang() if code == LANG_SYSTEM else code
        T = lambda s: _T_in(new, s)
        name = dict(ui_lang_names()).get(new) or T("lang.other_english_interface")
        self.add_log(_F("lang.interface_language_next", name), "ok")
        if new == UI_LANG: return                      # same language shown (e.g. "System language" = current language)
        self.ask_restart(T)

    def ask_restart(self, T=_T, title="lang.change_language", text="lang.interface_language_changes", busy="lang.operation_progress_new"):
        if self.busy is not None:
            self.alert(T(title), T(busy), level="info")
            return
        if self.ask(T(title), T(text), [T("lang.restart_now"), T("common.later")], default=0, cancel=1) == 0:
            self.restart()

    def restart(self):
        """restarts the tool (same folder, same arguments), then closes this one"""
        env = dict(os.environ); env["DQTOOL_HOME"] = str(APP_DIR)
        cmd = [sys.executable] + sys.argv[1:] if FROZEN else [sys.executable, str(Path(__file__).resolve())] + sys.argv[1:]
        try:
            kw = dict(env=env, cwd=str(APP_DIR), close_fds=True)
            if IS_WIN: kw["creationflags"] = 0x00000008 | 0x00000200       # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
            subprocess.Popen(cmd, **kw)
        except Exception as e:
            self.alert(_T("lang.change_language"), _F("lang.unable_restart_tool", e), level="warn")
            return
        self.on_close()

    def open_lang_dir(self, select=None):
        try:
            LANG_DIR.mkdir(exist_ok=True)
            if IS_WIN and select: subprocess.Popen(["explorer", "/select,", str(select)])
            elif IS_WIN: os.startfile(str(LANG_DIR))
            else: subprocess.Popen(["xdg-open", str(LANG_DIR)])
        except Exception as e: self.add_log(_F("common.unable_open_folder", e), "warn")

    def add_language(self):
        """creates the file of a new language (copy of the English, "text" lines empty), then explains how to translate it"""
        res = LangDialog(self.root).show()
        if not res: return
        code, name = res
        try: p = new_lang_file(code, name)
        except Exception as e:
            self.alert(_E("translating.new_language"), _EF("translating.unable_create_file", e), level="err"); return
        self.add_log(_EF("translating.language_file_created", name, p), "ok")
        r = self.ask(_E("translating.new_language"), _EF("translating.file_created_translate", p, lang_path(LANG_EN).name),
                     [_E("translating.use_language_now"), _E("common.open_folder"), _E("common.close")], default=1, cancel=2, icon="info")
        if r == 0:
            global _DISK
            _DISK = _disk_langs(); self.set_lang(code)
        elif r == 1: self.open_lang_dir(select=p)

    def update_file_menu(self):
        g = self.cur_game()
        self.m_file.entryconfigure(0, label=_F("menu.open_dq_folder", g))
        if not APK_ONLY: self.m_file.entryconfigure(1, label=_F("menu.open_dq_texts", g), state="normal" if game_texts_json(self.cur_tab().F).is_file() else "disabled")

    def update_deps_menu(self, force=False):
        """Dependencies menu: one item per program (state ✔ / ✖), then download what is missing, reinstall all, check"""
        busy = getattr(self, "busy", None) is not None
        by = {d["key"]: d for d in (getattr(self, "deps", None) or [])}
        marks = tuple("…" if k not in by else "✔" if by[k]["ok"] is True else "✖" for k in DEP_ORDER)
        sig = (marks, busy, tuple(self.fixable_deps()), tuple(self.reinstallable_deps()))
        if sig == self.deps_menu_sig and not force: return
        self.deps_menu_sig = sig
        o = self.m_deps; o.delete(0, "end")
        for k, mk in zip(DEP_ORDER, marks):
            o.add_command(label=f"{mk}   {DEP_MORE[k][0]}…", command=lambda k=k: self.open_dep(k))
        o.add_separator()
        o.add_command(label=_T("tab.download_what_s"), command=self.download_missing, state="normal" if (self.fixable_deps() and not busy) else "disabled")
        o.add_command(label=_T("deps.reinstall_all"), command=self.reinstall_all, state="normal" if (self.reinstallable_deps() and not busy) else "disabled")
        o.add_command(label=_T("deps.check_again"), command=self.check_deps_async, state="disabled" if busy else "normal")

    def show_help(self, kind):
        w = self.help_wins.get(kind)
        try:
            if w is not None and w.win.winfo_exists(): w.win.deiconify(); w.win.lift(); return
        except Exception: pass
        extra = None
        if kind == "todo" and CONTACT_MAIL:
            def copy_mail():
                self.root.clipboard_clear(); self.root.clipboard_append(CONTACT_MAIL)
                self.add_log(_F("help.address_copied", CONTACT_MAIL), "ok")
            extra = (_T("help.copy_e_mail"), copy_mail)
        self.help_wins[kind] = HelpWindow(self, {"pres": _T("menu.about_project"), "tech": _T("menu.folders_troubleshooting"), "editing": _T("menu.how_edit_texts"), "todo": _T("menu.to_do")}[kind],
                                          {"pres": HELP_PRESENTATION, "tech": HELP_TECH, "editing": HELP_EDITING, "todo": HELP_TODO}[kind], extra)

    def about(self):
        self.alert(_T("menu.about"), _T("help.dragon_quest_iv") + _T("help.included_exe_python"), "logo", wait=False)

    def open_dep(self, key):
        w = self.dep_wins.get(key)
        try:
            if w is not None and w.win.winfo_exists(): w.win.deiconify(); w.win.lift(); return
        except Exception: pass
        self.dep_wins[key] = DepWindow(self, key)

    def fixable_deps(self): return [d["key"] for d in (getattr(self, "deps", None) or []) if d.get("fix") and d["key"] in DEP_INFO]

    def reinstallable_deps(self):
        """programs that the tool can (re)download: those it already downloaded, and those that are missing"""
        if getattr(self, "deps", None) is None: return []
        fx = self.fixable_deps()
        out = []
        for k in DEP_ORDER:
            _, folder, kind = dep_location(k)
            if k in fx or (kind == "local" and folder is not None): out.append(k)
        return out

    def dep_list(self, keys): return "\n".join(_F("deps.text", DEP_INFO[k][0], DEP_INFO[k][1]) for k in keys)

    def download_missing(self):
        fx = [k for k in DEP_ORDER if k in self.fixable_deps()]
        if APK_ONLY: fx = [k for k in fx if any(d["key"] == k and d.get("required") for d in self.deps)]     # only what copying needs
        if not fx or self.busy is not None: return
        if self.ask(_T("deps.download_what_s"), _T("deps.download_label") + self.dep_list(fx) + _F("deps.they_stored_folder", DEPS_DIR.name), [_T("deps.download_2"), _T("common.cancel")], default=0, cancel=1) == 0:
            self.install_deps(fx, ask=False)

    def reinstall_all(self):
        ks = self.reinstallable_deps()
        if not ks or self.busy is not None: return
        if self.ask(_T("deps.reinstall_all_2"), _T("deps.download_again_replace") + self.dep_list(ks) + _T("deps.useful_if_program"),
                    [_T("deps.reinstall"), _T("common.cancel")], default=0, cancel=1) == 0:
            self.install_deps(ks, ask=False)

    def install_deps(self, keys, ask=True):
        if self.busy is not None or not keys: return
        self.cur_tab().run(_T("deps.downloading_dependencies"), lambda eng: eng.install_deps(keys, ask), after=self.check_deps_async, general=True)

    def on_focus(self, e):
        if e.widget is not self.root or self.busy: return
        if not APK_ONLY and self.cfg.rom_dir() and time.time() - self.rom_scan_time > 10 and any(not (self.cfg.rom(g) and Path(self.cfg.rom(g)).is_file()) for g in GAMES):
            self.scan_roms()                                  # a ROM may have been added to the folder in the meantime
        self.refresh_all()
        if self.deps is not None and not self.deps_ok() and time.time() - self.deps_time > 4: self.check_deps_async(silent=True)   # a program may have been installed by hand in the meantime

    def on_close(self):
        if self.busy is not None:
            if ChoiceDialog(self.root, _T("app.operation_progress"), _F("app.progress_quitting_interrupts", self.busy_title), [_T("menu.quit"), _T("common.cancel")], default=1, cancel=1, icon="warning").show() != 0: return
            cancel_all()
        self.stop_poll = True
        try: self.poll_wake.set()
        except Exception: pass
        try: self.root.withdraw(); self.root.update_idletasks()
        except Exception: pass
        stop_own_processes()                 # programs started by the tool (adb, java…): stopped with it
        self.root.destroy()

    # ------------------------------------------------------------ dependances
    def deps_ok(self): return bool(self.deps) and all(d["ok"] is True for d in self.deps if d.get("required"))

    def deps_bad(self): return [d for d in (self.deps or []) if d.get("required") and d["ok"] is not True]

    def deps_problem(self, bad=None):
        """sentence that says what is missing and how to fix it (Dependencies menu, with confirmation)"""
        bad = self.deps_bad() if bad is None else bad
        fix = [d["name"] for d in bad if d.get("fix")]
        oth = [d for d in bad if not d.get("fix")]
        parts = []
        if fix: parts.append(_T("deps.missing_programs") + ", ".join(fix) + (_T("deps.download_them") if len(fix) > 1 else _T("deps.download_3")) + _T("deps.dependencies_download_what"))
        for d in oth: parts.append(f"{d['name']} : {d['detail']}")
        return ", ".join(parts) or _T("deps.required_programs_not")

    def check_deps_async(self, silent=False):
        """check of the required programs (adb, Java, signer, disk); the download goes through the Dependencies menu"""
        self.deps_time = time.time()
        if not silent: self.deps = None; self.refresh_all()
        def work():
            try: res = check_deps()
            except Exception as e: res = [dict(key="err", name=_T("deps.check_2"), ok=False, fix=False, required=True, detail=str(e))]
            self.ui(lambda: self.on_deps(res))
        threading.Thread(target=work, daemon=True).start()

    def on_deps(self, res):
        self.deps = res; self.refresh_all()
        cm = _CAPTURE.get("mode")
        if cm and cm != "pipe" and not getattr(self, "_cap_logged", False):
            self._cap_logged = True
            self.add_log(_F("deps.technical_info_pc", cm, ', '.join(_CAPTURE.get('tries', []))))
        elif IS_WIN and _CAPTURE.get("tries") and all(_T("common.nothing_received") in t for t in _CAPTURE["tries"]) and not getattr(self, "_cap_logged", False):
            self._cap_logged = True
            self.add_log(_T("deps.answers_programs_adb") + ", ".join(_CAPTURE["tries"]) + _T("deps.copy_log_ask"), "err")
        bad = self.deps_bad()
        sig = tuple(d["key"] for d in bad)
        if sig == self.deps_sig: return                       # nothing new: no new message
        self.deps_sig = sig
        if bad: self.add_log(self.deps_problem() + ".", "err")
        elif self.deps_alerted: self.add_log(_T("deps.all_required_programs"), "ok")
        if bad and not self.deps_alerted:
            self.deps_alerted = True
            self.root.after(300, self.prompt_deps)            # outside the display loop: the rest keeps updating

    def prompt_deps(self):
        """at startup, if programs are missing: ONE window asks the agreement for all, then everything downloads by itself"""
        if not self.deps_bad() or self.dep_wins: return
        fx = [k for k in DEP_ORDER if k in self.fixable_deps()]
        if APK_ONLY: fx = [k for k in fx if any(d["key"] == k and d.get("required") for d in self.deps)]     # only what copying needs
        if not fx:
            msg = self.deps_problem() + _T("deps.steps_stay_greyed")
            if self.answers is not None: self.alerts.append((_T("deps.missing_programs_2"), msg, "warn")); return
            self.alert(_T("deps.missing_programs_2"), msg, "warn", wait=False); return
        lst = "\n".join(_F("deps.text", DEP_INFO[k][0], DEP_INFO[k][1]) + ("" if any(d['key'] == k and d.get('required') for d in self.deps) else _T("deps.optional")) for k in fx)
        msg = (_T("deps.work_tool_needs") + lst +
               _F("deps.allow_tool_download", DEPS_DIR.name))
        if self.answers is not None: self.alerts.append((_T("deps.programs_download"), msg, "question")); return     # tests: no download
        if self.ask(_T("deps.programs_download"), msg, [_T("deps.download_2"), _T("common.later")], default=0, cancel=1, icon="question") == 0:
            self.install_deps(fx, ask=False)

    # ------------------------------------------------------------ ROM
    def auto_roms(self):
        """at startup: the remembered ROM folder; at the first opening, the "roms" folder next to the exe (..\\roms, created
        if needed); then search"""
        d = self.cfg.rom_dir()
        if not d:
            try: (APP_DIR / "roms").mkdir(exist_ok=True)
            except Exception: pass
            self.cfg.set_rom_dir(APP_DIR / "roms")
        elif self.cfg.d.get("rom_dir") != ROM_DIR_DEFAULT and Path(d).resolve() == (APP_DIR / "roms").resolve():
            self.cfg.set_rom_dir(d)                         # "roms" next to the exe remembered by its full path: stored as ..\\roms
        self.scan_roms()

    def choose_rom_dir(self):
        if self.busy is not None: return
        cur = self.cfg.rom_dir()
        d = filedialog.askdirectory(parent=self.root, title=_T("rom.folder_contains_european"),
                                    initialdir=cur if cur and Path(cur).is_dir() else str(APP_DIR), mustexist=True)
        if not d: return
        self.cfg.set_rom_dir(str(Path(d)))
        self.add_log(_F("rom.rom_folder", Path(d)), "ok")
        self.scan_roms(log=True)

    def scan_roms(self, log=False):
        """looks in the ROM folder for the ROM of each game and remembers it"""
        d = self.cfg.rom_dir(); self.rom_scan_time = time.time()
        found, other = scan_rom_dir(d) if d else ({}, {})
        self.rom_info = other
        for g in GAMES:
            old = self.cfg.rom(g); new = found.get(g, "")
            if new != old: self.cfg.set_rom(g, new)
            if log or (new != old and new):
                if new: self.add_log(_F("rom.rom_found", Path(new).name, GAMES[g]['rom_label']), "ok", g)
                elif log: self.add_log(_F("rom.rom_not_found", GAMES[g]['rom_label']) + (" " + other[g] if g in other else ""), "warn", g)
        self.refresh_all()

    def rom_state(self, g):
        """(level, text) of the ROM of game g for the Checks area"""
        d = self.cfg.rom_dir()
        if not d: return "err", _T("rom.rom_folder_not")
        if not Path(d).is_dir(): return "err", _F("rom.rom_folder_no", d)
        p = self.cfg.rom(g)
        if p and Path(p).is_file():
            ok, other, msg = check_rom_for(g, p)
            if ok: return "ok", f"{Path(p).name} · {msg}"
            return "err", f"{Path(p).name} : {msg}"
        return "err", _F("rom.rom_not_found_chosen", GAMES[g]['name'], GAMES[g]['rom_label']) + (" " + self.rom_info[g] if g in self.rom_info else "")

    # ------------------------------------------------------------ telephone (interrogation periodique)
    def select_device(self, idx):
        devs = self.phone.get("devices", [])
        if 0 <= idx < len(devs): self.sel_serial = devs[idx]["serial"]; self.invalidate_game_info(); self.refresh_all()

    def sel_index(self):
        for i, d in enumerate(self.phone.get("devices", [])):
            if d["serial"] == self.sel_serial: return i
        return 0 if self.phone.get("devices") else None

    def invalidate_game_info(self):
        self.game_info.clear(); self.gi_time.clear(); self.poll_wake.set()       # read again right away (not at the next round)

    def on_phone(self, ph):
        old = self.phone["state"]
        gsig = repr(sorted(self.game_info.items()))
        changed = (ph != self.phone) or gsig != getattr(self, "_gi_sig", None)
        self._gi_sig = gsig
        self.phone = ph
        good = [d for d in ph["devices"] if d["state"] == "device"]
        if good and (self.sel_serial not in [d["serial"] for d in good]): self.sel_serial = good[0]["serial"]
        if old == "ok" and ph["state"] != "ok":
            self.add_log("⚠ " + ph["text"], "err")                      # the phone does not concern a game in particular
            if self.busy is not None: self.busy.add_log(_T("phone.phone_unplugged_during"), "err")
        elif old != "ok" and ph["state"] == "ok": self.add_log(_T("phone.phone_detected") + ph["text"].replace(_T("phone.phone_label"), ""), "ok")
        if changed: self.refresh_all()
        else:
            for t_ in self.tabs.values(): t_.refresh_phone()

    def poller(self):
        n = 0
        while not self.stop_poll:
            try:
                adbp = find_adb()
                if not adbp:
                    ph = dict(state="noadb", text=_T("phone.adb_not_installed"), devices=[])
                else:
                    ensure_adb_server(adbp)
                    rc, out = run_cmd([adbp, "devices", "-l"], timeout=30)
                    devs = parse_devices(out)
                    good = [d for d in devs if d["state"] == "device"]
                    if not devs: ph = dict(state="none", text=_T("phone.no_phone_detected"), devices=[])
                    elif not good:
                        s = devs[0]["state"]
                        ph = dict(state=s, devices=devs, text=ADB_ERRORS[1][1] if s == "unauthorized" else ADB_ERRORS[2][1] if s == "offline" else _F("phone.phone_state_unplug_plug", s))
                    else:
                        d = next((x for x in good if x["serial"] == self.sel_serial), good[0])
                        ph = dict(state="ok", devices=devs, text=_F("phone.phone_title", d['model'] or d['serial'], d['serial']) + (_F("phone.devices_plugged_choose", len(good)) if len(good) > 1 else ""))
                    if ph["state"] == "ok" and self.busy is None:
                        g = self.cur_game()
                        if time.time() - self.gi_time.get(g, 0) > 25 or g not in self.game_info:
                            serial = self.sel_serial
                            try: info = Engine(_NullUI(), self.cfg).game_info(g, Adb(adbp, serial))
                            except Exception: info = None
                            if info is not None:
                                self.gi_time[g] = time.time(); self.game_info[g] = info
                self.ui(lambda ph=ph: self.on_phone(ph))
            except Abort: pass
            except Exception: traceback.print_exc()
            self.poll_wake.wait(3.0); self.poll_wake.clear()
            if self.stop_poll: return
            n += 1

class _NullUI:
    def notify(self, *a, **k): pass
    def log(self, *a, **k): pass
    def progress(self, *a, **k): pass
    def serial(self): return None

# ====================================================================== --selftest: check of the exe (resources, modules)
def selftest():
    out, bad = [], []
    def chk(name, ok, detail=""):
        out.append(("OK    " if ok else "FAIL  ") + name + (": " + str(detail) if detail != "" else ""))
        if not ok: bad.append(name)
    chk("DQ456 Tool", True, f"v{VERSION} · Python {sys.version.split()[0]} · {'exe' if FROZEN else 'sources'} · folder {APP_DIR}")
    chk("tkinter (window)", tk is not None)
    try:
        ico = base64.b64decode(LOGO_ICO); chk("tool logo", ico[:4] == b"\0\0\1\0" and all(base64.b64decode(v)[:4] == b"\x89PNG" for v in list(LOGO_PNG.values()) + list(GAME_PNG.values())) and ico_png256(ico),
                                              f"icon {ico[4] + 256 * ico[5]} sizes")
    except Exception as e: chk("tool logo", False, e)
    try:
        capture_mode(); chk(_T("app.reading_answers_programs"), any(_T("common.text_received") in t for t in _CAPTURE.get("tries", [])) or not IS_WIN,
                            f"method \"{_CAPTURE.get('mode')}\" ({' ; '.join(_CAPTURE.get('tries', [])) or 'not tested outside Windows'})")
    except Exception as e: chk("reading the output of the programs", False, e)
    chk("English texts of the interface (built in)", len(_EN) > 0, f"{len(_EN)} texts")
    raw = payload_bytes()
    chk("patch data embedded in the program", bool(raw) or bool(os.environ.get("DQTOOL_ASSETS")),
        (f"{fmt_size(len(raw))} compressed" if raw else "variable DQTOOL_ASSETS"))
    try: A = assets_dir(); chk("data folder", A.is_dir(), A)
    except Abort as e: chk("data folder", False, e.msg); return 1
    for g, G in GAMES.items():
        d = A / f"DQ{g}_patch_fr-fr"
        sc, tr = d / "build_patch.py", d / "fr-fr.json"
        try: compile(sc.read_text(encoding="utf-8"), str(sc), "exec"); chk(f"DQ{g} build script", True, f"{sc.stat().st_size} bytes")
        except Exception as e: chk(f"DQ{g} build script", False, e)
        try:
            j = json.loads(tr.read_text(encoding="utf-8")); chk(f"DQ{g} language pack", j.get("format") == "dq-language-pack/2", f"{len(j.get('texts', {}))} texts")
        except Exception as e: chk(f"DQ{g} language pack", False, e)
        arts = [d / "title_art" / n for n in ("subtitle_fr-fr.png", "tap_to_start_fr-fr.png")]
        chk(f"DQ{g} logo images", all(a.is_file() for a in arts))
    okL, dl = title_libs()
    chk("logo / title screen option (UnityPy, Pillow, numpy)", okL, dl)
    if okL:
        okL, dl = ensure_title_modules()
        chk("logo modules: loading", okL, dl)
    if okL:
        try:
            import numpy as np
            from PIL import Image, ImageFilter, ImageChops
            import UnityPy
            im = Image.open(A / "DQ4_patch_fr-fr" / "title_art" / "subtitle_fr-fr.png").convert("RGBA")
            a = np.asarray(im.filter(ImageFilter.GaussianBlur(1))); ImageChops.invert(im.convert("RGB"))
            chk("Pillow + numpy work", a.shape[2] == 4, f"image {im.size[0]}x{im.size[1]}")
            chk("UnityPy loads", True, getattr(UnityPy, "__version__", "?"))
            try:
                import UnityPy.enums, UnityPy.classes; chk("UnityPy: internal modules", True)
            except Exception as e: chk("UnityPy: internal modules", False, e)
        except Exception as e: chk("Pillow / numpy / UnityPy", False, f"{type(e).__name__}: {e}")
        import contextlib
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()): tst = title_selftest(A)
        for lab, ok_, det in tst: chk(lab, ok_, det)
    # the build scripts import these modules of the standard library
    for m in ("argparse", "difflib", "json", "os", "re", "shutil", "struct", "sys", "zipfile", "pathlib", "runpy"):
        try: __import__(m)
        except Exception as e: chk("module " + m, False, e)
    txt = "\n".join(out) + "\n\n" + ("ALL OK" if not bad else "PROBLEMS: " + ", ".join(bad)) + "\n"
    try: DEPS_DIR.mkdir(parents=True, exist_ok=True); (DEPS_DIR / "selftest.txt").write_text(txt, encoding="utf-8")
    except Exception: pass
    try: print(txt)
    except Exception: pass
    return 0 if not bad else 1

def title_selftest(A):
    """check of the title screen option (exe): all the modules of UnityPy load (nothing is missing from the exe), and a
    dry run: images adjusted, logo composed, textures encoded then read back in the formats of Unity."""
    res = []
    import importlib, pkgutil, UnityPy
    std, miss, n = set(sys.stdlib_module_names), set(), 0
    for mi in pkgutil.walk_packages(UnityPy.__path__, "UnityPy."):
        n += 1
        try: importlib.import_module(mi.name)
        except ModuleNotFoundError as e:
            if (e.name or "").split(".")[0] in std: miss.add(e.name)
        except Exception: pass                                 # optional dependency missing: unrelated to the exe
    for mod in ("PIL.Image", "PIL.PngImagePlugin", "PIL.ImageFilter", "PIL.ImageChops", "numpy.linalg", "numpy.fft", "numpy.random"):
        try: importlib.import_module(mod)
        except ModuleNotFoundError as e:
            if (e.name or "").split(".")[0] in std: miss.add(e.name)
        except Exception: pass
    res.append(("logo modules: nothing is missing from the exe", not miss, f"{n} modules UnityPy" if not miss else "missing: " + ", ".join(sorted(miss))))
    try:
        from PIL import Image
        from UnityPy.enums import TextureFormat
        from UnityPy.export.Texture2DConverter import image_to_texture2d, parse_image_data
        d = A / "DQ4_patch_fr-fr"
        m = runpy.run_path(str(d / "build_patch.py"), run_name="dq_title_screen")
        m["check_title_deps"]()
        with tempfile.TemporaryDirectory() as td:
            art = title_art_fitted(d / "title_art", m, Path(td))
            sub = Image.open(art / "subtitle_fr-fr.png").convert("RGBA"); tap = Image.open(art / "tap_to_start_fr-fr.png").convert("RGBA")
            atlas = Image.new("RGBA", m["ATLAS_SIZE"], (0, 0, 0, 0))
            sb = m["SUBTITLE_BOX"]; atlas.paste((200, 200, 200, 255), (sb[0], sb[1], sb[2], sb[3]))
            a2, t2 = m["title_compose"](atlas, Image.new("RGBA", m["TAP_SIZE"], (0, 0, 0, 0)), sub, tap)
        fm = []
        for nm in ("RGBA32", "ETC2_RGBA8", "ASTC_RGBA_4x4", "ASTC_4x4"):
            tf = getattr(TextureFormat, nm, None)
            if tf is None or (nm == "ASTC_4x4" and "ASTC_RGBA_4x4" in fm): continue
            data, tf2 = image_to_texture2d(t2, tf)
            back = parse_image_data(data, t2.width, t2.height, tf2, (2019, 4, 0, 0), 0)
            if back.size != t2.size: raise ValueError(f"{nm}: size read back {back.size}")
            fm.append(nm)
        res.append(("logo: dry run", True, "images adjusted, logo composed, textures " + ", ".join(fm)))
    except Exception as e:
        res.append(("logo: dry run", False, f"{type(e).__name__} : {e}"))
    return res

# ====================================================================== launcher (normal exe)
# DQ456_Tool.exe = small C# launcher (compiled by the C# compiler that comes with Windows) that contains the zipped tool
# (PyInstaller in folder mode). It installs it once in "dependencies" next to itself then starts it: nothing is left to
# extract to the temporary folder at each launch (a "single file" PyInstaller exe does it EVERY time: slow, antivirus
# scan every time, and the error "Failed to import encodings module" when it goes wrong).
LAUNCHER_CS = r"""// Launcher of DQ456_Tool.exe (built by build_exe.bat with the C# compiler that comes with Windows).
// The tool (Python + interface) is stored in this file as a zip. At the first launch of each version,
// it is installed once in the "dependencies" folder next to this file; then it starts directly,
// without extracting anything to the Windows temporary folder (fast startup, no antivirus scan every time).
using System;
using System.Diagnostics;
using System.Globalization;
using System.Drawing;
using System.IO;
using System.IO.Compression;
using System.Reflection;
using System.Text;
using System.Text.RegularExpressions;
using System.Threading;
using System.Windows.Forms;

// version information (file properties): an exe without any information looks more suspicious to antivirus software
[assembly: AssemblyTitle("Dragon Quest IV-V-VI - DQ456 Tool")]
[assembly: AssemblyDescription("Unofficial French patch for Dragon Quest IV, V and VI (Android)")]
[assembly: AssemblyProduct("DQ456 Tool")]
[assembly: AssemblyCompany("DQ456 Tool (unofficial)")]
[assembly: AssemblyCopyright("Unofficial project, not affiliated with Square Enix")]
[assembly: AssemblyVersion("@@VER@@")]
[assembly: AssemblyFileVersion("@@VER@@")]

static class Launcher
{
    const string KEY = "@@KEY@@";          // fingerprint of this version of the tool
    const string APP = "@@APP@@";          // program of the tool in the zip
    const string TITLE = "Dragon Quest IV-V-VI - DQ456 Tool";
    // version folders (the only folders the launcher deletes; "dependencies" also holds the settings and downloaded programs)
    static readonly Regex VERSION_DIR = new Regex(@"^v\d+(_\d+)*_[0-9a-f]{10}(\.tmp\d+)?$");
    // messages in French when Windows is in French, otherwise in English (the tool itself has its own languages)
    static readonly bool FR = CultureInfo.CurrentUICulture.TwoLetterISOLanguageName == "fr";
    static string L(string en, string fr) { return FR ? fr : en; }

    [STAThread]
    static int Main(string[] args)
    {
        string self = Path.GetFullPath(Assembly.GetExecutingAssembly().Location);
        string home = Path.GetDirectoryName(self);
        string dir = null, err = "";
        string[] roots = new string[] {
            Path.Combine(home, "dependencies"),
            Path.Combine(Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "DQ456_Tool"), "dependencies")
        };
        foreach (string root in roots)
        {
            try { dir = Prepare(root, self); break; }
            catch (Exception e) { err += "\n" + root + " : " + e.Message; }
        }
        if (dir == null)
        {
            Alert(L("The tool could not be installed (disk full, protected folder or antivirus?).",
                    "Impossible d'installer l'outil (disque plein, dossier protégé ou antivirus ?).") + err);
            return 1;
        }
        // file required to start Python: if it is still locked (antivirus scanning it), wait until
        // it can be read (up to 10 s) instead of letting the tool fail ("Failed to import encodings module")
        string blz = Path.Combine(Path.Combine(dir, "_internal"), "base_library.zip");
        if (File.Exists(blz)) ReadAll(blz, new byte[1 << 16], 40);
        Process p;
        try
        {
            ProcessStartInfo psi = new ProcessStartInfo(Path.Combine(dir, APP), Join(args));
            psi.UseShellExecute = false;
            psi.WorkingDirectory = home;
            psi.EnvironmentVariables["DQTOOL_HOME"] = home;
            p = Process.Start(psi);
        }
        catch (Exception e)
        {
            Alert(L("The tool could not be started: ", "Impossible de démarrer l'outil : ") + e.Message
                  + L("\n\nIf the antivirus blocked it, add an exclusion for the folder:\n",
                      "\n\nSi l'antivirus l'a bloqué, ajoutez une exclusion pour le dossier :\n") + home);
            return 1;
        }
        if (args.Length == 0) return 0;     // normal launch: the launcher stops right away
        p.WaitForExit();                    // --selftest and other options: return the tool's exit code
        return p.ExitCode;
    }

    static void Alert(string msg)
    {
        try { MessageBox.Show(msg, TITLE, MessageBoxButtons.OK, MessageBoxIcon.Error); }
        catch { Console.Error.WriteLine(msg); }
    }

    // installs (once) this version in root\KEY; returns the folder
    static string Prepare(string root, string self)
    {
        string dir = Path.Combine(root, KEY);
        if (Ready(dir)) { Cleanup(root); return dir; }
        Directory.CreateDirectory(root);
        string tmp = dir + ".tmp" + Process.GetCurrentProcess().Id;
        Form f = null;
        try { f = Splash(self); f.Show(); Application.DoEvents(); }
        catch { f = null; }
        try
        {
            if (Directory.Exists(tmp)) Directory.Delete(tmp, true);
            Directory.CreateDirectory(tmp);
            string top = Path.GetFullPath(tmp) + Path.DirectorySeparatorChar;
            using (Stream s = Assembly.GetExecutingAssembly().GetManifestResourceStream("app.zip"))
            {
                if (s == null) throw new IOException("tool data missing from the exe");
                using (ZipArchive z = new ZipArchive(s, ZipArchiveMode.Read))
                {
                    int i = 0;
                    foreach (ZipArchiveEntry e in z.Entries)
                    {
                        string dest = Path.GetFullPath(Path.Combine(tmp, e.FullName));
                        if (!dest.StartsWith(top, StringComparison.OrdinalIgnoreCase)) throw new IOException("invalid path in the zip");
                        if (e.FullName.EndsWith("/")) { Directory.CreateDirectory(dest); continue; }
                        Directory.CreateDirectory(Path.GetDirectoryName(dest));
                        e.ExtractToFile(dest, true);
                        if (f != null && ++i % 25 == 0) Application.DoEvents();
                    }
                }
            }
            if (Environment.OSVersion.Platform == PlatformID.Unix)          // tests outside Windows: execute permission
            {
                try { Process.Start("chmod", "+x \"" + Path.Combine(tmp, APP) + "\"").WaitForExit(); } catch { }
            }
            WarmUp(tmp, f);
            File.WriteAllText(Path.Combine(tmp, ".ok"), KEY);
            if (Ready(dir)) { TryDelete(tmp); }               // another launch finished before us
            else
            {
                if (Directory.Exists(dir)) Directory.Delete(dir, true);     // left over from an interrupted installation
                Directory.Move(tmp, dir);
            }
        }
        catch
        {
            TryDelete(tmp);
            if (Ready(dir)) return dir;
            throw;
        }
        finally
        {
            if (f != null) { try { f.Close(); f.Dispose(); } catch { } }
        }
        Cleanup(root);
        return dir;
    }

    static bool Ready(string dir)
    {
        return File.Exists(Path.Combine(dir, ".ok")) && File.Exists(Path.Combine(dir, APP));
    }

    // deletes the old versions (those still open stay: they will go the next time)
    static void Cleanup(string root)
    {
        try
        {
            foreach (string d in Directory.GetDirectories(root))
            {
                string n = Path.GetFileName(d);
                if (n == KEY || !VERSION_DIR.IsMatch(n)) continue;
                bool tmp = n.Contains(".tmp");
                if (tmp && (DateTime.Now - Directory.GetLastWriteTime(d)).TotalHours < 1) continue;   // installation in progress
                TryDelete(d);
            }
        }
        catch { }
    }

    // reads each installed file once: the antivirus scans them now, while the small installation window is shown,
    // and not while the tool starts (a file still locked would prevent Python from starting)
    static void WarmUp(string dir, Form f)
    {
        byte[] buf = new byte[1 << 20];
        int i = 0;
        foreach (string file in Directory.GetFiles(dir, "*", SearchOption.AllDirectories))
        {
            ReadAll(file, buf, 40);
            if (f != null && ++i % 25 == 0) Application.DoEvents();
        }
    }

    // reads a whole file; if it is locked, tries again every 250 ms (at most `tries` times)
    static bool ReadAll(string file, byte[] buf, int tries)
    {
        for (int t = 0; ; t++)
        {
            try
            {
                using (FileStream fs = new FileStream(file, FileMode.Open, FileAccess.Read, FileShare.ReadWrite | FileShare.Delete))
                {
                    while (fs.Read(buf, 0, buf.Length) > 0) { }
                }
                return true;
            }
            catch (IOException) { }
            catch (UnauthorizedAccessException) { }
            if (t >= tries) return false;
            Thread.Sleep(250);
        }
    }

    static void TryDelete(string d)
    {
        try { if (Directory.Exists(d)) Directory.Delete(d, true); } catch { }
    }

    static Form Splash(string self)
    {
        Form f = new Form();
        f.Text = TITLE;
        f.FormBorderStyle = FormBorderStyle.FixedDialog;
        f.ControlBox = false;
        f.StartPosition = FormStartPosition.CenterScreen;
        f.ClientSize = new Size(440, 90);
        try { f.Icon = Icon.ExtractAssociatedIcon(self); } catch { }
        Label l = new Label();
        l.Text = L("First launch of this version:\ninstalling the tool (a few seconds)…",
                   "Première ouverture de cette version :\ninstallation de l'outil (quelques secondes)…");
        l.Dock = DockStyle.Fill;
        l.TextAlign = ContentAlignment.MiddleCenter;
        try { l.Font = new Font("Segoe UI", 10f); } catch { }
        f.Controls.Add(l);
        return f;
    }

    // arguments passed on as they are (Windows rules for quotes and backslashes)
    static string Join(string[] a)
    {
        StringBuilder sb = new StringBuilder();
        foreach (string s in a)
        {
            if (sb.Length > 0) sb.Append(' ');
            if (s.Length > 0 && s.IndexOfAny(new char[] { ' ', '\t', '"' }) < 0) { sb.Append(s); continue; }
            sb.Append('"');
            int bs = 0;
            foreach (char c in s)
            {
                if (c == '\\') { bs++; continue; }
                if (c == '"') { sb.Append('\\', bs * 2 + 1); sb.Append('"'); bs = 0; continue; }
                sb.Append('\\', bs); bs = 0; sb.Append(c);
            }
            sb.Append('\\', bs * 2);
            sb.Append('"');
        }
        return sb.ToString();
    }
}
"""

LAUNCHER_MANIFEST = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<assembly xmlns="urn:schemas-microsoft-com:asm.v1" manifestVersion="1.0">
  <assemblyIdentity version="1.0.0.0" name="DQ456_Tool.Launcher"/>
  <trustInfo xmlns="urn:schemas-microsoft-com:asm.v2"><security><requestedPrivileges>
    <requestedExecutionLevel level="asInvoker" uiAccess="false"/>
  </requestedPrivileges></security></trustInfo>
  <compatibility xmlns="urn:schemas-microsoft-com:compatibility.v1"><application>
    <supportedOS Id="{8e0f7a12-bfb3-4fe8-b9a5-48fd50a15a9a}"/>
  </application></compatibility>
  <application xmlns="urn:schemas-microsoft-com:asm.v3"><windowsSettings>
    <dpiAware xmlns="http://schemas.microsoft.com/SMI/2005/WindowsSettings">true</dpiAware>
  </windowsSettings></application>
</assembly>
"""

def find_csc():
    """C# compiler that comes with Windows (.NET Framework 4, present on Windows 10 and 11); DQTOOL_CSC: tests (mono)"""
    c = os.environ.get("DQTOOL_CSC")
    if c: return c
    if not IS_WIN: return None
    w = Path(os.environ.get("WINDIR") or os.environ.get("SystemRoot") or r"C:\Windows")
    for fw in ("Framework64", "Framework"):
        p = w / "Microsoft.NET" / fw / "v4.0.30319" / "csc.exe"
        if p.is_file(): return str(p)
    return None

def make_launcher(csc, appdir, app_name, stage, out_exe, ico):
    """zips the tool (PyInstaller folder) and compiles the launcher that contains it; returns (ok, message)"""
    z = Path(stage) / "app.zip"
    n = 0
    with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for f in sorted(Path(appdir).rglob("*")):
            if f.is_file(): zf.write(f, f.relative_to(appdir).as_posix()); n += 1
    h = hashlib.sha256()
    with open(z, "rb") as fh:
        for blk in iter(lambda: fh.read(1 << 20), b""): h.update(blk)
    key = "v" + VERSION.replace(".", "_") + "_" + h.hexdigest()[:10]
    src = Path(stage) / "launcher.cs"
    ver4 = ".".join((VERSION.split(".") + ["0", "0", "0"])[:4])
    src.write_text(LAUNCHER_CS.replace("@@KEY@@", key).replace("@@APP@@", app_name).replace("@@VER@@", ver4), encoding="utf-8-sig")
    man = Path(stage) / "launcher.manifest"; man.write_text(LAUNCHER_MANIFEST, encoding="utf-8")
    mono = "mcs" in Path(csc).name.lower()
    cmd = [csc, "-nologo", "-target:winexe", "-optimize+", "-platform:x64", "-out:" + str(out_exe),
           "-resource:" + str(z) + ",app.zip", "-r:System.IO.Compression.dll", "-r:System.IO.Compression.FileSystem.dll",
           "-r:System.Windows.Forms.dll", "-r:System.Drawing.dll"]
    if not mono: cmd += ["-win32manifest:" + str(man)]
    if ico and Path(ico).is_file(): cmd += ["-win32icon:" + str(ico)]
    cmd.append(str(src))
    r = subprocess.run(cmd, capture_output=True, text=True, errors="replace")
    if r.returncode != 0 or not Path(out_exe).is_file():
        return False, f"the launcher could not be compiled (code {r.returncode}): {(r.stdout + r.stderr).strip()[-1500:]}"
    return True, f"launcher built ({n} files of the tool, version {key})"

# ====================================================================== --build: builds the exe (to run on the PC with Python; see build_exe.bat)
def build(args):
    import importlib.util
    if FROZEN: print("--build runs from the sources (py dq456_tool.py --build)."); return 2
    here = APP_DIR
    stage = here / "build_exe_tmp"
    shutil.rmtree(stage, ignore_errors=True); stage.mkdir(parents=True)
    print("== Data embedded in the exe ==")
    raw = payload_bytes()
    if not raw: print("ERROR: this dq456_tool.py does not contain the patch data: run build_exe.bat again."); return 1
    print(f"  data embedded in dq456_tool.py: {fmt_size(len(raw))} compressed (scripts, translations and images of the 3 games): no other file needed.")
    if importlib.util.find_spec("PyInstaller") is None:
        print("ERROR: PyInstaller is not installed:  py -m pip install pyinstaller"); return 1
    csc = find_csc()
    if not csc: print("ERROR: the C# compiler of Windows (.NET Framework 4) was not found."); return 1
    cmd = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--onedir", "--windowed", "--noupx",
           "--name", args.name, "--distpath", str(here / "dist"), "--workpath", str(stage / "work"), "--specpath", str(stage)]
    if all(importlib.util.find_spec(m) for m in TITLE_MODS) and not args.no_title:
        # the modules of the title screen option are part of the installed tool (only loaded at step 3)
        for m in ("UnityPy", "tpk_ar", "archspec"):
            if importlib.util.find_spec(m): cmd += ["--collect-all", m]
        # sound of UnityPy (FMOD library, not free): never used by the tool, left out (stand-in module: _sound_stand_in)
        cmd += ["--exclude-module", "fmod_toolkit", "--exclude-module", "pyfmodex"]
        for m in ("PIL.Image", "PIL.ImageFilter", "PIL.ImageChops", "PIL.PngImagePlugin", "numpy", "astc_encoder", "etcpak",
                  "texture2ddecoder", "brotli", "lz4", "lz4.block", "lz4.frame", "attrs", "fsspec"):
            if importlib.util.find_spec(m.split(".")[0]): cmd += ["--hidden-import", m]
        print("Logo / title screen option: included (UnityPy, Pillow, numpy).")
    else:
        print("WARNING: UnityPy / Pillow / numpy missing (or --no-title): the logo / title screen option will be unavailable in the exe.")
    vf = stage / "version.txt"                         # file properties (version, product) of the tool's exe
    try:
        vt = tuple(int(x) for x in (VERSION.split(".") + ["0", "0", "0"])[:4]); vs = ".".join(map(str, vt))
        strs = [("CompanyName", "DQ456 Tool (unofficial)"), ("FileDescription", "Dragon Quest IV-V-VI - DQ456 Tool"),
                ("FileVersion", vs), ("InternalName", args.name), ("LegalCopyright", "Unofficial project, not affiliated with Square Enix"),
                ("OriginalFilename", args.name + ".exe"), ("ProductName", "DQ456 Tool"), ("ProductVersion", vs)]
        vf.write_text("VSVersionInfo(ffi=FixedFileInfo(filevers=%r, prodvers=%r, mask=0x3f, flags=0x0, OS=0x40004, fileType=0x1, subtype=0x0, date=(0, 0)),\n"
                      " kids=[StringFileInfo([StringTable('040904B0', [%s])]), VarFileInfo([VarStruct('Translation', [0x0409, 1200])])])\n"
                      % (vt, vt, ", ".join(f"StringStruct({k!r}, {v!r})" for k, v in strs)), encoding="utf-8")
        if IS_WIN: cmd += ["--version-file", str(vf)]
    except Exception as e: print(f"WARNING: version information not written ({e}).")
    ico = stage / "icon.ico"
    try:
        ico.write_bytes(base64.b64decode(LOGO_ICO)); cmd += ["--icon", str(ico)]
    except Exception as e: print(f"WARNING: exe icon not written ({e}).")
    cmd.append(str(Path(__file__).resolve()))
    print("\n== PyInstaller (a few minutes) ==")
    rc = subprocess.call(cmd, cwd=str(here))
    appdir = here / "dist" / args.name
    inner = appdir / (args.name + (".exe" if IS_WIN else ""))
    if rc != 0 or not inner.exists(): print("ERROR: PyInstaller failed (see the messages above)."); return 1
    print("\n== Launcher ==")
    exe = stage / (args.name + ".exe")
    ok, msg = make_launcher(csc, appdir, inner.name, stage, exe, ico)
    print(("  " if ok else "ERROR: ") + msg)
    if not ok: return 1
    outdir = Path(args.out).resolve() if args.out else here
    outdir.mkdir(parents=True, exist_ok=True)
    final = outdir / exe.name
    try:
        if final.exists(): final.unlink()
        shutil.copy2(exe, final)
    except Exception as e:
        print(f"WARNING: the exe could not be copied ({e}). It stays in {exe}"); final = exe
    shutil.rmtree(stage, ignore_errors=True)
    if final.parent != here / "dist": shutil.rmtree(here / "dist", ignore_errors=True)
    print(f"\nExe built: {final}  ({fmt_size(final.stat().st_size)})")
    try:
        png = ico_png256(base64.b64decode(LOGO_ICO))
        print("Exe icon (tool logo): " + ("included." if png and png in final.read_bytes() else "MISSING from the exe (the default icon will be shown)."))
    except Exception as e: print(f"Exe icon: check failed ({e}).")
    if args.no_selftest:
        print("(exe check skipped: --no-selftest)"); return 0
    print("Exe check (--selftest; also installs the tool in \"dependencies\": the first launch will be immediate) ...")
    st = final.parent / DEPS_DIR.name / "selftest.txt"
    try: st.unlink()
    except Exception: pass
    try: subprocess.run([str(final), "--selftest"], cwd=str(final.parent), timeout=900)     # waits for the end (exe without console too)
    except Exception as e: print(f"  the exe could not be started: {type(e).__name__}: {e}")
    good = st.exists() and "ALL OK" in st.read_text(encoding="utf-8")
    if st.exists(): print(st.read_text(encoding="utf-8"))
    if good:
        try: st.unlink()                                       # not needed when everything is fine
        except Exception: pass
    return 0 if good else 3

# ====================================================================== point d'entree
def autotest(app, spec):
    """automatic test of the complete exe (window included): runs steps, writes the log to autotest.txt, quits"""
    g, steps = spec.split(":"); g = int(g); steps = [int(x) for x in steps.split(",") if x]
    tab, t0 = app.tabs[g], time.time()
    def finish(code):
        try: txt = tab.log_txt.get("1.0", "end") + "\nALERTS: " + json.dumps(app.alerts, ensure_ascii=False) + "\nQUESTIONS: " + json.dumps([q[0] for q in app.asked], ensure_ascii=False) + f"\nCODE {code}\n"
        except Exception as e: txt = f"error {e}"
        (APP_DIR / "autotest.txt").write_text(txt, encoding="utf-8"); app.stop_poll = True; app.root.destroy()
    def tick():
        if time.time() - t0 > 900: return finish(2)
        if app.deps is None or app.busy is not None or app.phone["state"] == "init" or not app.q.empty(): app.root.after(300, tick); return
        if steps: tab.run_step(steps.pop(0)); app.root.after(600, tick); return
        finish(0)
    app.root.after(1500, tick)

class _LazyErrFile:
    """sys.stderr of an exe without console: the file errors.txt is only created if there is something to write"""
    def write(self, s):
        try:
            DEPS_DIR.mkdir(parents=True, exist_ok=True)
            with open(DEPS_DIR / "errors.txt", "a", encoding="utf-8") as f: f.write(s)
        except Exception: pass
        return len(s)
    def flush(self): pass

WINDOW_TITLE = _T("app.dragon_quest_iv")
_MUTEX = []
def single_instance():
    """Windows: only one window of the tool. If it is already open, brings it to the front and returns False."""
    if not IS_WIN: return True
    try:
        import ctypes
        from ctypes import wintypes
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        k32.CreateMutexW.restype = wintypes.HANDLE
        k32.CreateMutexW.argtypes = (ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR)
        h = k32.CreateMutexW(None, False, "Local\\DQ456.Tool")
        if h and ctypes.get_last_error() == 183:            # ERROR_ALREADY_EXISTS
            u32 = ctypes.windll.user32
            hwnd = u32.FindWindowW(None, WINDOW_TITLE)
            if hwnd:
                u32.ShowWindow(hwnd, 9); u32.SetForegroundWindow(hwnd)       # 9 = SW_RESTORE
            return False
        if h: _MUTEX.append(h)                                # keeps the lock until closing
    except Exception: pass
    return True

def main():
    ap = argparse.ArgumentParser(description="Graphical tool of the French patch of Dragon Quest IV, V and VI (Android).")
    ap.add_argument("--selftest", action="store_true", help="checks the exe and writes selftest.txt")
    ap.add_argument("--build", action="store_true", help="builds the exe (from the sources, with PyInstaller)")
    ap.add_argument("--name", default="DQ456_Tool"); ap.add_argument("--no-title", action="store_true"); ap.add_argument("--no-selftest", action="store_true")
    ap.add_argument("--out", help="folder where the exe is written (default: next to this file)")
    ap.add_argument("--autotest", help="internal (tests): '4:1,2,3' runs these steps of game 4 then quits and writes autotest.txt")
    a, _ = ap.parse_known_args()
    if FROZEN and sys.stderr is None: sys.stderr = _LazyErrFile()
    if FROZEN and sys.stdout is None: sys.stdout = _LazyErrFile()
    if a.selftest: sys.exit(selftest())
    if a.build: sys.exit(build(a))
    if tk is None:
        print(_T("app.tkinter_not_found")); sys.exit(1)
    if not a.autotest and not single_instance(): sys.exit(0)        # already open (repeated double-click): existing window brought to the front
    if IS_WIN:
        try:
            import ctypes; ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception: pass
        try: ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("DQ456.Tool")     # taskbar: icon of the tool, not the one of Python
        except Exception: pass
    root = tk.Tk()
    try:
        t = APP_DIR / ".dq_write_test"; t.write_text("x"); t.unlink()
    except Exception:
        messagebox.showerror(_T("app.folder_not_writable"), _F("app.tool_must_able", APP_DIR))
        sys.exit(1)
    app = App(root)
    def report(exc, val, tb):
        txt = "".join(traceback.format_exception(exc, val, tb))
        try: sys.stderr.write(txt)
        except Exception: pass
        try: app.tabs[app.cur_game()].add_log(_T("app.interface_error") + txt, "err")
        except Exception: pass
    root.report_callback_exception = report
    if a.autotest: autotest(app, a.autotest)
    root.mainloop()

# ====================================================================== EMBEDDED DATA: compressed zip in base64 (build scripts, translations, images of the 3 patches)
PAYLOAD_B64 = """
@@PAYLOAD@@
"""
# ====================================================================== END OF THE EMBEDDED DATA

if __name__ == "__main__":
    main()
