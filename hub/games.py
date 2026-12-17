"""Playing and patching the player's games from their one copy (data/games/) and the language packs.

DQ IV, V, VI (mobile): one folder of original APK files (data/games/mobile/dqN/) for every language:
  - the languages of the published game (English, Japanese, Korean, Chinese) are played from those files as they are;
  - the other languages: the patch (projects/dq456-translate/src/patches/DQn/build_patch.py) applied to the original files
    with the pack of the language, at each launch of the game in that language (made again only when the pack, the patch,
    its pictures or the original files changed: else the files of the last launch, the same), in
    data/cache/games/mobile/dqN/<code>/; the PC port (projects/dq456-portage) asks for them itself when it starts in
    that language (`python -m hub.games build`), so that a language chosen in the game's own menu is made the same way;
  - play() launches the port on the original files in the language chosen (--language);
  - patch(): the same files written to data/exports/mobile/dqN/<code>/, to use elsewhere (they are not signed: a phone
    needs them signed).
Dragon Warrior (NES): the port (projects/dw-nes-portage) reads its language files itself; it is launched on the ROM. rom_patch():
the player's ROM with the texts of a language pack, for emulators and consoles (projects/dw-nes-portage/dw_pc/patched_rom.py), in
its own format (.zip or .nes). Dragon Quest (Famicom), a game of its own: the same port on its ROM (Dragon Warrior's, when there,
gives the letters of its menu).

    python -m hub.games languages mobile/dq4         {"official": [...], "patch": {code: folder}} as JSON
    python -m hub.games build mobile/dq4 fr-fr       the patched files of that language; the last line is their folder
"""
import hashlib, importlib.util, json, os, re, runpy, shutil, subprocess, sys, time, types, zipfile
from pathlib import Path

from translation import sources
from translation.pack import Pack, own_text, pack_path

ROOT = Path(__file__).resolve().parent.parent
PATCHES = ROOT / "projects" / "dq456-translate" / "src" / "patches"
PORTS = {"mobile": ROOT / "projects" / "dq456-portage", "nes": ROOT / "projects" / "dw-nes-portage", "famicom": ROOT / "projects" / "dw-nes-portage"}
APK_FILES = ("base.apk", "split_config.arm64_v8a.apk", "split_UnityDataAssetPack.apk")
PATCHED_LANGUAGES = ("fr-fr",)                  # the languages the patch can build today (its French typography)
TITLE_BUNDLE = "assets/bin/Data/datapack.unity3d"       # the logo and "Tap to Start" of the title screen
TITLE_MODULES = ("UnityPy", "PIL", "numpy")
# The pictures of the French title screen (title_art) brought to the boxes of each game, as DQ456_Tool does:
TITLE_STRETCH = {"subtitle_fr-fr.png": {(297, 31): (297, 31)}}           # DQ6: small box, the subtitle fills it
TITLE_DISPLAY = {"tap_to_start_fr-fr.png": {(512, 64): (328, 61)}}      # DQ4: texture 512x64 shown squeezed like the 328x61 box of DQ5 / DQ6
TITLE_MAX = {"subtitle_fr-fr.png": {(311, 59): (311, 42), None: (297, 31)}}


def _n(game):
    return int(game.rsplit("dq", 1)[1])


def status(game):
    """What the player has for a game and what the hub can do with it."""
    platform = game.split("/")[0]
    if platform == "mobile":
        n = _n(game)
        folder = sources.mobile_dir(n)
        missing = [f for f in APK_FILES if not (folder / f).is_file()]
        rom = sources.ds_rom(n)
        return {"game": game, "files": not missing, "missing": missing, "rom": bool(rom), "play": not missing,
                "patch_languages": [c for c in PATCHED_LANGUAGES if pack_path(game, c).exists()] if rom and not missing else []}
    if game in ("nes/dq1", "famicom/dq1"):
        rom = sources.nes_rom() if platform == "nes" else sources.famicom_rom()
        name = "Dragon Warrior (USA)" if platform == "nes" else "Dragon Quest (Japan)"
        return {"game": game, "files": bool(rom), "missing": [] if rom else [name], "rom": bool(rom), "play": bool(rom), "patch_languages": []}
    return {"game": game, "files": False, "missing": [], "rom": False, "play": False, "patch_languages": []}


def title_ready():
    """The modules of the French title screen (UnityPy, Pillow, numpy) are there."""
    _sound_stand_in()
    return all(importlib.util.find_spec(m) is not None for m in TITLE_MODULES)


def _sound_stand_in():
    """UnityPy imports fmod_toolkit (sounds, never read here): a stand-in when it is not installed."""
    try:
        if importlib.util.find_spec("fmod_toolkit") is not None:
            return
    except (ImportError, ValueError):
        pass
    m = types.ModuleType("fmod_toolkit")
    m.raw_to_wav = m.sound_to_wav = m.subsound_to_wav = m.get_pyfmodex_system_instance = lambda *a, **k: None
    sys.modules["fmod_toolkit"] = m


def install_title_modules(job):
    """Installs the modules of the French title screen (UnityPy, Pillow, numpy) with pip."""
    want = [line for line in (ROOT / "hub" / "requirements.txt").read_text("utf-8").splitlines() if line.split("==")[0] in ("UnityPy", "Pillow", "numpy")]
    job.log("pip install " + " ".join(want))
    r = subprocess.run([sys.executable, "-m", "pip", "install", "--disable-pip-version-check", *want], capture_output=True, text=True,
                       creationflags=0x08000000 if os.name == "nt" else 0)
    for line in (r.stdout + r.stderr).splitlines()[-8:]:
        job.log(line, "debug")
    importlib.invalidate_caches()
    if r.returncode or not title_ready():
        raise RuntimeError("the modules could not be installed (internet needed)")
    return True


def _title_art(art, P, dst):
    """The pictures of title_art (any size) brought to the boxes of the game: cropped to their content, reduced without
    distortion, centred on a transparent background."""
    from PIL import Image
    sb = P["SUBTITLE_BOX"]
    boxes = {"subtitle_fr-fr.png": (sb[2] - sb[0], sb[3] - sb[1]), "tap_to_start_fr-fr.png": tuple(P.get("TAP_SIZE", (328, 61)))}
    dst.mkdir(parents=True, exist_ok=True)
    for name, tex in boxes.items():
        W, H = TITLE_DISPLAY.get(name, {}).get(tex, tex)
        im = Image.open(art / name).convert("RGBA")
        im = im.crop(im.getchannel("A").getbbox() or (0, 0) + im.size)
        sz = TITLE_STRETCH.get(name, {}).get((W, H))
        if sz:
            im = im.resize(sz, Image.LANCZOS)
        mx = TITLE_MAX.get(name, {})
        mw, mh = mx.get((W, H), mx.get(None, (W, H)))
        k = min(W / im.size[0], H / im.size[1], mw / im.size[0], mh / im.size[1], 1.0)
        if k < 1.0:
            im = im.resize((max(1, round(im.size[0] * k)), max(1, round(im.size[1] * k))), Image.LANCZOS)
        out = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        out.alpha_composite(im, ((W - im.size[0]) // 2, (H - im.size[1]) // 2))
        if tex != (W, H):
            out = out.resize(tex, Image.LANCZOS)
        out.save(dst / name)
    return dst


def title_bundle(n, pack, log=print):
    """The title screen bundle in French (logo subtitle, "Tap to Start") made from the original one of the asset pack and
    the pictures of the patch; kept in data/cache (only the first time is long). None when it cannot be made."""
    if not title_ready():
        log("French title screen: UnityPy, Pillow or numpy missing (Settings > Dependencies): the title screen stays in English", "warn")
        return None
    script, art = PATCHES / f"DQ{n}" / "build_patch.py", PATCHES / f"DQ{n}" / "title_art"
    with zipfile.ZipFile(pack) as z:
        info = z.getinfo(TITLE_BUNDLE)
        h = hashlib.sha1(script.read_bytes())
        for f in sorted(art.glob("*.png")):
            h.update(f.read_bytes())
        h.update(repr((TITLE_STRETCH, TITLE_DISPLAY, TITLE_MAX)).encode())
        cache = sources.DATA / "cache" / "games" / "mobile" / f"dq{n}" / "title" / f"{info.CRC:08x}-{info.file_size}-{h.hexdigest()[:16]}.bin"
        if cache.is_file():
            return cache.read_bytes()
        bundle = z.read(info)
    log("French title screen: made once (a minute or two)")
    P = runpy.run_path(str(script), run_name="dq_title_screen")
    tb, msg = P["patch_title_bundle"](bundle, _title_art(art, P, cache.parent / "images"))
    log("French title screen: " + str(msg))
    if tb is None:
        return None
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_bytes(tb)
    return tb


def _stamp(game, code):
    """What the patched files are made from: the pack, the patch, its pictures, the original files (size and date)."""
    n = _n(game)
    h = hashlib.sha256()
    for f in (pack_path(game, code), PATCHES / f"DQ{n}" / "build_patch.py", *sorted((PATCHES / f"DQ{n}" / "title_art").glob("*.png"))):
        h.update(f.read_bytes())
    h.update(f"title:{title_ready()}".encode())
    for f in APK_FILES:
        st = (sources.mobile_dir(n) / f).stat()
        h.update(f"{f}:{st.st_size}:{st.st_mtime_ns}".encode())
    rom = sources.ds_rom(n)
    h.update(f"{rom.name}:{rom.stat().st_size}:{rom.stat().st_mtime_ns}".encode())
    return h.hexdigest()


def patched_dir(game, code):
    """The folder of the patched files of a game in a language, made at each launch in that language."""
    return sources.DATA / "cache" / "games" / game / code


def official_languages(game):
    """The languages of the published game (the catalogue's versions): played from the original files as they are."""
    platform, name = game.split("/")
    return [c for v in sources.versions(platform, name) for c in v["languages"]]


def build(game, code, out, log=None):
    """The patched APK files of game in language code, in the folder out (made again only when needed), with the French
    title screen when its modules are there. -> out"""
    log = log or (lambda *a: None)
    st = status(game)
    if code not in st["patch_languages"]:
        raise ValueError(f"{game}: no patch in {code} (" + ("files missing: " + ", ".join(st["missing"]) if st["missing"]
                                                          else "no DS ROM" if not st["rom"] else "not this language yet") + ")")
    out = Path(out)
    stamp_file = out / "made_from.json"
    stamp = _stamp(game, code)
    if stamp_file.is_file() and json.loads(stamp_file.read_text("utf-8")).get("stamp") == stamp and all((out / f).is_file() for f in APK_FILES):
        return out
    n = _n(game)
    tmp = out.with_name(out.name + ".tmp")
    shutil.rmtree(tmp, ignore_errors=True)
    r = subprocess.run([sys.executable, str(PATCHES / f"DQ{n}" / "build_patch.py"), "--rom", str(sources.ds_rom(n)),
                        "--apk-dir", str(sources.mobile_dir(n)), "--out", str(tmp), "--pack", str(pack_path(game, code))],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", env=dict(os.environ, PYTHONUTF8="1"),
                       creationflags=0x08000000 if os.name == "nt" else 0)
    for line in (r.stdout or "").splitlines():
        if line.strip():
            log(line, "debug")
    if r.returncode:
        shutil.rmtree(tmp, ignore_errors=True)
        raise RuntimeError("the patch failed: " + (r.stderr or r.stdout).strip().splitlines()[-1])
    tb = title_bundle(n, sources.mobile_dir(n) / "split_UnityDataAssetPack.apk", log)
    if tb is not None:                                      # the French title screen in the asset pack
        P = runpy.run_path(str(PATCHES / f"DQ{n}" / "build_patch.py"), run_name="dq_title_screen")
        pack = tmp / "split_UnityDataAssetPack.apk"
        P["rewrite_zip"](pack, pack.with_suffix(".tmp"), {TITLE_BUNDLE: tb})
        pack.with_suffix(".tmp").replace(pack)
        log("French title screen: in place", "ok")
    for f in tmp.iterdir():                                 # only the APK files; the reports stay out
        if f.suffix != ".apk":
            f.unlink()
    (tmp / "made_from.json").write_text(json.dumps({"stamp": stamp, "pack": str(pack_path(game, code).relative_to(ROOT))}), "utf-8")
    shutil.rmtree(out, ignore_errors=True)
    tmp.replace(out)
    return out


def patch(job, game, code, dest=None):
    """The patched files, for another device: data/exports/<platform>/<game>/<code>/, then copied into dest (a folder
    the player chose) when given."""
    out = build(game, code, sources.DATA / "exports" / game / code, log=job.log if job else None)
    names = sorted(f.name for f in out.glob("*.apk"))
    if dest:
        dest = Path(dest)
        dest.mkdir(parents=True, exist_ok=True)
        for name in names:
            shutil.copyfile(out / name, dest / name)
        out = dest
    return {"folder": str(out), "files": names}


def rom_patch(job, game, code, dest):
    """Dragon Warrior: the player's ROM with the texts of the language pack `code` (its translation, the rest as the port shows
    it), and its Studio title screen when the option of the game mode takes it (hub/studio.py), written at dest (the player
    chose it), in the format of the ROM: a .zip holding the .nes under its own name, or the .nes."""
    if game != "nes/dq1":
        raise ValueError(f"{game}: no ROM patch")
    rom = sources.nes_rom()
    if rom is None:
        raise FileNotFoundError("no ROM of Dragon Warrior yet")
    dest = Path(dest)
    if dest.suffix.lower() not in (".zip", ".nes"):                     # (a name typed without its extension)
        dest = dest.with_name(dest.name + rom.suffix)
    pack = Pack.load(pack_path(game, code))
    found = {k: own_text(e) for k, e in pack.texts.items() if own_text(e)}
    from . import progress, studio
    title = studio.in_game("nes", "dq1", code, (progress.play_options("nes", "dq1") or {}).get("key", "enhanced"))   # (the game mode's option)
    sources.dw_port()
    from dw_pc import patched_rom
    if job:
        job.log(f"{rom.name} + {pack_path(game, code).name}{' + ' + title.name if title else ''} -> {dest}", "debug")
    return {"file": str(patched_rom.write(rom, dest, found, title))}


# The lines the ports' launchers write, and the step each one starts (the page says it in its language: job.@<step>).
STEPS = [("Creating the Python environment", "env"), ("comes from another PC", "env"), ("Installing the modules", "modules"),
         ("structure of the game code", "code"), ("original window layout", "layout"), ("Game: patching the original files", "patch"),
         ("Game: APK files in", "start")]
SHARE = {"python": 0.15, "env": 0.25, "modules": 0.4, "code": 0.6, "layout": 0.75, "patch": 0.8, "start": 0.85, "window": 1}


def play(job, game, code="en-us", slot=0, no_logos=False, saves=None):
    """Launches the port of the game, without a console: its launcher runs hidden, its lines go to the task's log and
    its steps to the progress (Python environment, modules, first reading of the game, the patch of the language...),
    and the task ends when the game's window shows (or when the port stops on an error: its last lines are the error).
    For a mobile game, on the original files in the language code: one of the published game, or one the patch makes
    (the port asks for the patched files itself, at each launch). slot: an adventure log to load at once (1 to 5);
    no_logos: without the logos of the start; saves: the game mode whose logs `slot` is (a mobile game; none: the port's own mode)."""
    stop_battles()
    st = status(game)
    platform, name = game.split("/")
    version = next((v for v in sources.versions(platform, name) if code in v["languages"]), None) if platform in sources.GAME_EXTS else None
    if version and version.get("port") is False:
        raise ValueError(f"{game}: the port cannot play the version {version['title']} ({version['region']}) yet")
    if not st["play"]:
        raise ValueError(f"{game}: files missing: " + ", ".join(st["missing"]))
    if platform == "mobile":
        launcher, args, env = _mobile_launch(game, st, code, slot, saves)
        args += ["--no-logos"] if no_logos else []
    else:
        env = dict(os.environ, PYTHONUTF8="1")
        rom = sources.famicom_rom() if platform == "famicom" else sources.nes_rom()
        if platform == "famicom" and sources.nes_rom():
            env["DW_US_ROM"] = str(sources.nes_rom())                       # (the letters and names of the port's menu)
        launcher, args = PORTS[platform] / "launch_dw.bat", [str(rom), f"--language={code}"]   # (the game sheet's, 2026-12-06)
        from . import progress, studio
        if studio.in_game_on(game, (progress.play_options(platform, name) or {}).get("key", "enhanced")):
            args.append(f"--studio={studio._folder(platform, name)}")          # (the Studio's title screens: the port takes its language's)
    if os.name != "nt":
        raise OSError("the ports run on Windows")
    title = (version or {}).get("title") or next(g["title"] for p in sources.catalog()["platforms"] if p["id"] == platform
                                                 for g in p["games"] if g["id"] == name)
    before = set(game_windows(title))
    log = sources.DATA / "logs" / (game.replace("/", "-") + ".log")
    log.parent.mkdir(parents=True, exist_ok=True)
    job.progress(SHARE["python"], "@python")
    with open(log, "w", encoding="utf-8", errors="replace") as out:
        allow_front()
        hidden = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        try:                                                # (out of the hub's job: the game goes on when the hub closes; hub/__main__.py)
            proc = subprocess.Popen(launch_command(launcher, args), cwd=str(launcher.parent), env=env, stdin=subprocess.DEVNULL, stdout=out,
                                    stderr=subprocess.STDOUT, creationflags=hidden | (0x01000000 if os.name == "nt" else 0))   # (CREATE_BREAKAWAY_FROM_JOB)
        except PermissionError:                             # (a job it may not leave: the hub's own rule then)
            proc = subprocess.Popen(launch_command(launcher, args), cwd=str(launcher.parent), env=env, stdin=subprocess.DEVNULL, stdout=out,
                                    stderr=subprocess.STDOUT, creationflags=hidden)
    return watch_launch(job, proc, log, lambda: set(game_windows(title)) - before, {"launched": game, "language": code, "log": str(log)})


def _mobile_launch(game, st, code, slot, saves):
    """(launcher, arguments, environment) of the port of DQ IV, V or VI in the language code, on the adventure log slot of the game mode saves."""
    if code not in official_languages(game) and code not in st["patch_languages"]:
        raise ValueError(f"{game}: neither a language of the game nor one the patch makes: {code}")
    n = _n(game)
    env = dict(os.environ, PYTHONUTF8="1",           # (its output in UTF-8, as its log is written, whatever the Windows code page: 2026-12-02)
               DQ_GAME=f"dq{n}", DQ_APK_EN_US=str(sources.mobile_dir(n)))      # (the original files, the port's name for them)
    args = [f"--language={code}"] + ([f"--slot={int(slot)}"] if slot else [])
    from . import progress
    if saves in progress.MODES and saves != "enhanced":                # (a log of another game mode: its own folder, hub/progress.py)
        args.append(f"--saves-write={progress._dq456_saves(f'dq{n}', saves)}")
    return PORTS["mobile"] / f"launch_dq{n}.bat", args, env


# The Bestiary's battles of DQ IV in the hub's page (Sylfried, 2026-12-09): its port fights them without a window (its
# window/hub_stream.py): what it draws is shown by the page, whose keys it is given. It stays a few minutes for other battles
# from the same log, in the same language.
BATTLES = {"key": None, "proc": None, "address": None}


def stop_battles():
    proc, BATTLES["proc"] = BATTLES["proc"], None
    if proc and proc.poll() is None:
        if os.name == "nt":
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)], capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW)
        else:
            proc.kill()


def battles(job, game, plan, code="en-us", slot=0, saves=None, size=(1280, 720)):
    """Battles of the Bestiary (plan: the port's core/rush.py from_hub) from the adventure log slot of the game mode saves. -> {"address"}: the port's, for the page."""
    st = status(game)
    if not st["play"]:
        raise ValueError(f"{game}: files missing: " + ", ".join(st["missing"]))
    if not slot or not isinstance(plan, dict):
        raise ValueError(f"{game}: the battles start from an adventure log")
    launcher, args, env = _mobile_launch(game, st, code, slot, saves)
    from . import progress
    saved = progress._dq456_saves(f"dq{_n(game)}", saves if saves in progress.MODES else "enhanced") / f"data{int(slot)}.dat"
    key = (game, *args, *size, saved.stat().st_mtime if saved.is_file() else 0)      # (the log saved again since: read again)
    if BATTLES["key"] == key and BATTLES["proc"] and BATTLES["proc"].poll() is None:
        try:
            import urllib.request
            urllib.request.urlopen(urllib.request.Request(BATTLES["address"] + "do", json.dumps({"do": "plan", "plan": plan}).encode()), timeout=5).close()
            return {"address": BATTLES["address"]}
        except OSError:
            pass
    stop_battles()
    file = sources.DATA / "cache" / "hub-battles.json"
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(json.dumps(plan), "utf-8")
    log = sources.DATA / "logs" / (game.replace("/", "-") + "-battles.log")
    log.parent.mkdir(parents=True, exist_ok=True)
    args += [f"--hub-battles={file}", "--hub-stream", "--no-logos", f"--width={int(size[0])}", f"--height={int(size[1])}"]
    with open(log, "w", encoding="utf-8", errors="replace") as out:
        proc = subprocess.Popen(launch_command(launcher, args), cwd=str(launcher.parent), env=env, stdin=subprocess.DEVNULL, stdout=out,
                                stderr=subprocess.STDOUT, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))     # (in the hub's job: closed with it)
    result = {}

    def ready():
        m = re.search(r"HUB STREAM (http://127\.0\.0\.1:\S+/)", log.read_text("utf-8", errors="replace"))
        result.update({"address": m.group(1)} if m else {})
        return bool(m)
    BATTLES.update(key=key, proc=proc, address=None)
    watch_launch(job, proc, log, ready, result)
    if not result:
        raise RuntimeError(f"the battles did not start: {log}")
    BATTLES["address"] = result["address"]
    return result


def watch_launch(job, proc, log, new_windows, result, timeout=1200):
    """Follows a launcher started hidden: its lines to the log, its steps to the progress; returns result once a new
    window of the game shows; an error with the launcher's last lines if it stops first."""
    state = {"seen": 0, "step": "python"}
    lines, start = [], time.time()

    def read(final=False):
        try:
            text = Path(log).read_text("utf-8", errors="replace")
        except OSError:
            return
        chunk = text[state["seen"]:]
        if not final:
            chunk = chunk[:chunk.rfind("\n") + 1]            # whole lines only
        state["seen"] += len(chunk)
        for line in chunk.splitlines():
            if line.strip():
                lines.append(line.strip())
                job.log(line.strip(), "info")
                found = next((st for marker, st in STEPS if marker in line), None)
                if found:
                    state["step"] = found
                    job.progress(SHARE[found], "@" + found)
    try:
        while True:
            read()
            if state["step"] == "python" and time.time() - start > 2:      # no step of the launcher's: the game itself starts
                state["step"] = "start"
                job.progress(SHARE["start"], "@start")
            shown = new_windows()
            if shown:
                job.progress(1, "@window")
                if isinstance(shown, (set, dict)):              # (the game's windows: the first one in front)
                    to_front(next(iter(shown)))
                return result
            rc = proc.poll()
            if rc is not None:
                read(final=True)
                if rc in (0, 3):
                    return result
                raise RuntimeError(" ".join(lines[-3:]) or f"the game stopped (code {rc})")
            if time.time() - start > timeout:
                return result
            time.sleep(0.3)
    except BaseException:
        if proc.poll() is None and job.cancelled.is_set():
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)], capture_output=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        raise


# A game's window in front with the keyboard (Sylfried, 2026-12-05: Dragon Warrior in a window took no key). Windows gives the
# foreground only to the process that has it: the hub (its window, where Play was clicked) lets the game take it, then gives it.
def allow_front():
    if os.name == "nt":
        import ctypes
        ctypes.windll.user32.AllowSetForegroundWindow(-1)            # (ASFW_ANY)


def to_front(handle):
    if os.name != "nt":
        return
    import ctypes
    user32 = ctypes.windll.user32
    user32.ShowWindow(handle, 9 if user32.IsIconic(handle) else 5)    # (SW_RESTORE, SW_SHOW)
    user32.SetForegroundWindow(handle)


def game_windows(title):
    """{handle: title} of the visible windows whose title holds the game's title (a word: "Dragon Quest V" is not in
    "Dragon Quest VI"); Windows only."""
    if os.name != "nt":
        return {}
    import ctypes
    from ctypes import wintypes
    user32 = ctypes.windll.user32
    pattern = re.compile(re.escape(title) + r"(?![\w])", re.I)
    out = {}

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def each(handle, _):
        if user32.IsWindowVisible(handle):
            n = user32.GetWindowTextLengthW(handle)
            if n:
                buf = ctypes.create_unicode_buffer(n + 1)
                user32.GetWindowTextW(handle, buf, n + 1)
                if pattern.search(buf.value) and "DQ HUB" not in buf.value:
                    out[handle] = buf.value
        return True
    user32.EnumWindows(each, 0)
    return out


def launch_command(bat, args=()):
    """The command line that runs a .bat in its own console. cmd /c removes the first and the last quote of a line that
    starts with one: the whole line is quoted once more, so that a path with spaces ("Projet DQ") stays one word."""
    return 'cmd /c "' + subprocess.list2cmdline([str(bat), *[str(a) for a in args]]) + '"'


def main(argv=None):
    """The port's questions (see the module's help): the languages of a game, the patched files of one."""
    argv = sys.argv[1:] if argv is None else argv
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    if len(argv) == 2 and argv[0] == "languages":
        game = argv[1]
        st = status(game)
        print(json.dumps({"official": official_languages(game), "patch": {c: str(patched_dir(game, c)) for c in st["patch_languages"]}}))
        return 0
    if len(argv) == 3 and argv[0] == "build":
        game, code = argv[1:]
        try:
            out = build(game, code, patched_dir(game, code), log=lambda line, *_: print(line, flush=True))
        except (ValueError, RuntimeError, OSError) as ex:
            print(f"the patch failed: {ex}", file=sys.stderr)
            return 1
        print(out, flush=True)
        return 0
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
