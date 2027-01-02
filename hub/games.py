"""Playing and patching the player's games from their one copy (data/games/) and the language packs.

DQ IV, V, VI (mobile), played by ports/dq456: one folder of original APK files (data/games/mobile/dqN/) for every language:
  - the languages of the published game (English, Japanese, Korean, Chinese) are played from those files as they are;
  - the other languages: the patch (patches/dqN/build_patch.py) applied to the original files with the pack of the language, at each
    start of the game in that language (made again only when the pack, the patch, its pictures or the original files changed: else the
    files of the last start, the same), in data/cache/games/mobile/dqN/<code>/ (build(), called by the game itself, so that a language
    chosen in its own menu is made the same way);
  - patch(): the same files written to data/exports/mobile/dqN/<code>/, to use elsewhere (they are not signed: a phone
    needs them signed).
Dragon Warrior (NES), played by ports/dw on the player's ROM, its language files read by it. rom_patch(): the ROM with the texts of a
language pack, for emulators and consoles (ports/dw/patched_rom.py), in its own format (.zip or .nes). Dragon Quest (Famicom), a game
of its own: the same port on its ROM (Dragon Warrior's, when there, gives the letters of its menu).

Each game runs in a process of its own (python -m ports.dq456, python -m ports.dw): the hub goes on if it stops on an error.
"""
import hashlib, importlib.util, json, os, re, runpy, shutil, subprocess, sys, time, types, zipfile
from pathlib import Path

from translation import sources
from translation.pack import Pack, corrected, own_text, pack_path
from . import install
from .library import said

ROOT = Path(__file__).resolve().parent.parent
PATCHES = sources.PATCHES
APK_FILES = ("base.apk", "split_config.arm64_v8a.apk", "split_UnityDataAssetPack.apk")
PATCHED_LANGUAGES = ("fr-fr",)                  # the languages the patch can build today (its French typography)
TITLE_BUNDLE = "assets/bin/Data/datapack.unity3d"       # the logo, "Tap to Start" and the rights of the title screen
TITLE_MODULES = ("UnityPy", "PIL", "numpy")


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
    """The modules that read and write the title screens (UnityPy, Pillow, numpy) are there."""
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
    """The modules of the title screens (UnityPy, Pillow, numpy), the whole list of the hub's installed again."""
    if not install.install_modules(again=True) or not title_ready():
        raise RuntimeError(said("said.modules"))
    return True


def title_bundle(n, pack, pictures, log=print):
    """The title screen's bundle of the asset pack `pack` with `pictures` ({texture: PIL image, of any size}) in place of its own; kept in data/cache (only the first
    time is long)."""
    import UnityPy
    from PIL import ImageChops
    from UnityPy.enums import TextureFormat
    with zipfile.ZipFile(pack) as z:
        info = z.getinfo(TITLE_BUNDLE)
        h = hashlib.sha1(repr([(k, im.size, im.tobytes()) for k, im in sorted(pictures.items())]).encode())
        cache = sources.DATA / "cache" / "games" / "mobile" / f"dq{n}" / "title" / f"{info.CRC:08x}-{info.file_size}-{h.hexdigest()[:16]}.bin"
        if cache.is_file():
            return cache.read_bytes()
        bundle = z.read(info)
    log("title screen: made once (a minute or two)")

    def textures(env):
        found = {}
        for o in env.objects:
            if o.type.name == "Texture2D" and o.peek_name() in pictures:
                found.setdefault(o.peek_name(), []).append(o.read())
        if any(len(found.get(k, ())) != 1 for k in pictures):
            raise RuntimeError(said("said.title"))
        return {k: v[0] for k, v in found.items()}
    env = UnityPy.load(bundle)
    count = len(env.objects)
    for name, t in textures(env).items():
        t.set_image(pictures[name], TextureFormat.RGBA32)
        t.save()
    made = env.file.save(packer="original")
    again = UnityPy.load(made)                                # (read again before it is taken)
    if len(again.objects) != count or any(t.image.size != pictures[k].size or ImageChops.difference(t.image.convert("RGBA"), pictures[k]).getbbox() for k, t in textures(again).items()):
        raise RuntimeError(said("said.title"))
    cache.parent.mkdir(parents=True, exist_ok=True)
    for old in cache.parent.glob("*.bin"):                  # (the ones of former pictures or files: 60 MB each)
        old.unlink()
    cache.write_bytes(made)
    return made


def _stamp(game, code):
    """What the patched files are made from: the pack, the patch, the original files (size and date)."""
    n = _n(game)
    h = hashlib.sha256()
    for f in (pack_path(game, code), PATCHES / f"dq{n}" / "build_patch.py", sources.PLACES):
        h.update(f.read_bytes())
    for f in APK_FILES:
        st = (sources.mobile_dir(n) / f).stat()
        h.update(f"{f}:{st.st_size}:{st.st_mtime_ns}".encode())
    rom = sources.ds_rom(n)
    if rom:
        h.update(f"{rom.name}:{rom.stat().st_size}:{rom.stat().st_mtime_ns}".encode())
    return h.hexdigest()


def patched_dir(game, code):
    """The folder of the patched files of a game in a language, made at each launch in that language."""
    return sources.DATA / "cache" / "games" / game / code


def official_languages(game):
    """The languages of the published game: played from the original files as they are."""
    return sources.original_languages(game)


def corrected_files(game, code):
    """{a member of a mobile game's data pack: its bytes} of one of its own languages, with what the player corrected (translation/pack.py corrected) in place of its texts; {} without any."""
    n, files = _n(game), {}
    for key, text in corrected(game, code).items():
        file, i = key.split("#")
        files.setdefault(f"assets/msg/{sources.MSG_FOLDERS[code]}/{file}.mpt", {})[int(i)] = text.replace("\ufffd", "").encode("utf-8")
    if not files:
        return {}
    P, out = sources.patch(n), {}
    with sources.Zip(sources.mobile_files(n)["apk"]) as z:
        for name, new in files.items():
            m = P["mpt_parse"](z.read(name)) if name in z.NameToInfo else {"msgs": []}
            if new.keys() & {i for i, _, _ in m["msgs"]}:                     # (the byte 0xFE that begins some labels: kept)
                out[name] = P["mpt_build"](m, [(i, was[:was[:1] == b"\xfe"] + new[i], b"") if i in new else (i, was, tail) for i, was, tail in m["msgs"]])
    return out


def _correct(game, code, out, count):
    """The APK files of a game in one of its own languages, its texts as the player corrected them, in the folder out."""
    n, done = _n(game), 0
    P, new = sources.patch(n), corrected_files(game, code)
    out.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(sources.mobile_dir(n) / APK_FILES[2]) as z:
        most = len(z.namelist())

    def one():
        nonlocal done
        done += 1
        if count and (done % 25 == 0 or done == most):
            count(done, most)
    for name in APK_FILES[:2]:
        shutil.copyfile(sources.mobile_dir(n) / name, out / name)
    P["rewrite_zip"](sources.mobile_dir(n) / APK_FILES[2], out / APK_FILES[2], new, one)
    with zipfile.ZipFile(out / APK_FILES[2], "a") as z:                      # (what tells the phone's game from the one of the store: hub/phone.py)
        z.writestr(P["PATCH_MARKER"], f"Texts corrected ({code})\n")


def _patch(game, code, tmp, log, count):
    """The patch of a mobile game in a language, by its build_patch.py (a process of its own), in the folder tmp."""
    n = _n(game)
    with subprocess.Popen([sys.executable, str(PATCHES / f"dq{n}" / "build_patch.py"), "--rom", str(sources.ds_rom(n)),
                           "--apk-dir", str(sources.mobile_dir(n)), "--out", str(tmp), "--pack", str(pack_path(game, code))],
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8", errors="replace", env=dict(os.environ, PYTHONUTF8="1"),
                          creationflags=0x08000000 if os.name == "nt" else 0) as r:
        last = ""
        for line in filter(None, map(str.rstrip, r.stdout)):
            done = re.fullmatch(r"(\d+)/(\d+) files", line)
            if done and count:
                count(int(done[1]), int(done[2]))
            elif not done:
                log(line, "debug")
                last = line
    if r.returncode:
        shutil.rmtree(tmp, ignore_errors=True)
        raise RuntimeError(said("said.patch", why=last.strip()))


def build(game, code, out, log=None, title=None, count=None):
    """The patched APK files of game in language code (one of its own: its texts as corrected), in the folder out (made again only when needed). title: the title screen of a phone's files (hub/titles.py
    shown), put in them; the port draws it itself, so its files go without. count(done, of): how many of their files are made, as it goes. -> out"""
    log = log or (lambda *a: None)
    st, own = status(game), code in official_languages(game)
    if own and not corrected(game, code):
        raise ValueError(f"{game}: nothing corrected in {code}")
    if not own and code not in st["patch_languages"]:
        raise ValueError(f"{game}: no patch in {code} (" + ("files missing: " + ", ".join(st["missing"]) if st["missing"]
                                                          else "no DS ROM" if not st["rom"] else "not this language yet") + ")")
    out = Path(out)
    stamp_file = out / "made_from.json"
    stamp = _stamp(game, code) + (hashlib.sha256(repr(title).encode()).hexdigest() if title else "")
    if stamp_file.is_file() and json.loads(stamp_file.read_text("utf-8")).get("stamp") == stamp and all((out / f).is_file() for f in APK_FILES):
        return out
    n = _n(game)
    tmp = out.with_name(out.name + ".tmp")
    shutil.rmtree(tmp, ignore_errors=True)
    if own:
        _correct(game, code, tmp, count)
    else:
        _patch(game, code, tmp, log, count)
    if title and title_ready():
        from . import titles
        P, config, pack = runpy.run_path(str(PATCHES / f"dq{n}" / "build_patch.py"), run_name="dq_title_screen"), tmp / APK_FILES[1], tmp / APK_FILES[2]
        try:
            with zipfile.ZipFile(config) as z:
                pictures, files, library = titles.for_phone(n, title, z.read(titles.CODE))
            for apk, new in ((pack, {TITLE_BUNDLE: title_bundle(n, pack, pictures, log), **files}), (config, {titles.CODE: library} if library else {})):
                if new:
                    P["rewrite_zip"](apk, apk.with_suffix(".tmp"), new)
                    apk.with_suffix(".tmp").replace(apk)
            log("title screen: in place", "ok")
        except (KeyError, RuntimeError, StopIteration, ValueError) as error:      # (files that are not the ones expected: the game's own title screen)
            log(f"title screen: not changed ({error})", "warn")
    elif title:
        log("title screen: UnityPy, Pillow or numpy missing (Settings > Dependencies): it stays in English", "warn")
    for f in tmp.iterdir():                                 # only the APK files; the reports stay out
        if f.suffix != ".apk":
            f.unlink()
    (tmp / "made_from.json").write_text(json.dumps({"stamp": stamp, "pack": str(pack_path(game, code).relative_to(ROOT))}), "utf-8")
    out.mkdir(parents=True, exist_ok=True)                  # file by file: Windows refuses to remove or rename a folder that a synchronisation keeps
    stamp_file.unlink(missing_ok=True)                      # (its stamp last: files half moved never pass for the patch)
    from ports.dw.paths import replace
    for name in (*APK_FILES, stamp_file.name):
        replace(tmp / name, out / name)
    shutil.rmtree(tmp, ignore_errors=True)
    return out


def patch(job, game, code, dest=None):
    """The patched files, for another device: data/exports/<platform>/<game>/<code>/, then copied into dest (a folder
    the player chose) when given."""
    from . import titles
    out = build(game, code, sources.DATA / "exports" / game / code, log=job.log if job else None, title=titles.in_game(game, code), count=job and (lambda n, of: job.progress(n / of, "@patch", [n, of])))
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
    from ports.dw import patched_rom
    if job:
        job.log(f"{rom.name} + {pack_path(game, code).name}{' + ' + title.name if title else ''} -> {dest}", "debug")
    try:
        return {"file": str(patched_rom.write(rom, dest, found, title))}
    except patched_rom.RoomError as error:
        raise ValueError(said("said.rom_full", what=said("file." + error.file))) from error


# The lines the games write as they start, and the step each one begins (a text of the page), in their order; those a start always has (an adventure log's: its map).
STEPS = [("structure of the game code", "job.code"), ("original window layout", "job.layout"), ("Game: patching the original files", "job.patch"), ("Loading the engine", "launch.engine"),
         ("Loading the save", "launch.save"), ("Loading the map", "launch.map"), ("Menus: original layout", "launch.screens")]
ALWAYS = ("launch.engine", "launch.save", "launch.screens")


_playing = None                                         # (the process of the game started last, once its window shows)


def play(job, game, code="en-us", slot=0, no_logos=False, saves=None):
    """Starts the game, without a console: its lines go to the task's log and its steps to the progress (modules, first reading of the
    game, the patch of the language...), and the task ends when the game's window shows (or when it stops on an error: its last lines
    are the error).
    For a mobile game, on the original files in the language code: one of the published game, or one the patch makes
    (the port asks for the patched files itself, at each launch). slot: an adventure log to load at once (1 to 5);
    no_logos: without the logos of the start; saves: the game mode whose logs `slot` is (a mobile game; none: the port's own mode)."""
    st = status(game)
    platform, name = game.split("/")
    version = next((v for v in sources.versions(platform, name) if code in v["languages"]), None) if platform in sources.GAME_EXTS else None
    if version and version.get("port") is False:
        raise ValueError(f"{game}: the port cannot play the version {version['title']} ({version['region']}) yet")
    if not st["play"]:
        raise ValueError(said("said.missing", files=", ".join(st["missing"])))
    command, env = [install.python(), "-u", "-m"], dict(os.environ, PYTHONUTF8="1")      # (its output in UTF-8, as its log is written, whatever the Windows code page)
    if platform == "mobile":
        command += ["ports.dq456", *_mobile_args(game, st, code, slot, saves)] + (["--no-logos"] if no_logos else [])
    else:
        rom = sources.famicom_rom() if platform == "famicom" else sources.nes_rom()
        if platform == "famicom" and sources.nes_rom():
            env["DW_US_ROM"] = str(sources.nes_rom())                       # (the letters and names of the port's menu)
        command += ["ports.dw", str(rom), f"--language={code}"]              # (the game sheet's)
    from . import progress, studio
    if studio.in_game_on(game, saves or (progress.play_options(platform, name) or {}).get("key", "enhanced")):
        command.append(f"--studio={studio.folder(game)}")                      # (the Studio's title screens: the port takes its language's)
    if os.name != "nt":
        raise OSError("the games run on Windows")
    if not install.install_modules(count=lambda done, of: job.progress(done / (of or 1), "@modules", [done, of])):
        raise RuntimeError(said("said.modules"))
    title = (version or {}).get("title") or next(g["title"] for p in sources.catalog()["platforms"] if p["id"] == platform
                                                 for g in p["games"] if g["id"] == name)
    before = set(game_windows(title))
    log = sources.DATA / "logs" / (game.replace("/", "-") + ".log")
    log.parent.mkdir(parents=True, exist_ok=True)
    with open(log, "w", encoding="utf-8", errors="replace") as out:
        allow_front()
        hidden = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        try:                                                # (out of the hub's job: the game goes on when the hub closes; hub/__main__.py)
            proc = subprocess.Popen(command, cwd=str(ROOT), env=env, stdin=subprocess.DEVNULL, stdout=out,
                                    stderr=subprocess.STDOUT, creationflags=hidden | (0x01000000 if os.name == "nt" else 0))   # (CREATE_BREAKAWAY_FROM_JOB)
        except PermissionError:                             # (a job it may not leave: the hub's own rule then)
            proc = subprocess.Popen(command, cwd=str(ROOT), env=env, stdin=subprocess.DEVNULL, stdout=out,
                                    stderr=subprocess.STDOUT, creationflags=hidden)
    global _playing
    _playing = None
    launched = watch_launch(job, proc, log, lambda: set(game_windows(title)) - before, {"launched": game, "language": code, "log": str(log)},
                            [s for _, s in STEPS if s in ALWAYS or s == "launch.map" and slot] if platform == "mobile" else [])
    _playing = proc
    return launched


def playing():
    """A game runs, its window shown: the hub's hides meanwhile (hub/__main__.py)."""
    return _playing is not None and _playing.poll() is None


def _mobile_args(game, st, code, slot, saves):
    """The arguments of ports.dq456 for DQ IV, V or VI in the language code, on the adventure log slot of the game mode saves."""
    if code not in official_languages(game) and code not in st["patch_languages"]:
        raise ValueError(f"{game}: neither a language of the game nor one the patch makes: {code}")
    n = _n(game)
    args = ["--game", f"dq{n}", f"--language={code}"] + ([f"--slot={int(slot)}"] if slot else [])
    from . import progress
    if saves in progress.MODES and saves != "enhanced":                # (a log of another game mode: its own folder, hub/progress.py)
        args.append(f"--saves-write={progress._dq456_saves(f'dq{n}', saves)}")
    return args


def watch_launch(job, proc, log, new_windows, result, steps=(), timeout=1200):
    """Follows a game started hidden: its lines to the log, its steps to the progress (steps: those it has, the others added as they come); returns result once a new
    window of the game shows; an error with its last lines if it stops first."""
    state, steps, order = {"seen": 0, "at": None}, list(steps), [s for _, s in STEPS]

    def go(at, files=None):
        state["at"] = at
        if at not in steps:
            steps.append(at)
            steps.sort(key=order.index)
        n = steps.index(at)
        job.progress((n + (files[0] / files[1] if files else 0)) / len(steps), "@" + at, files, [n + 1, len(steps)])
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
                done = re.fullmatch(r"\s*(\d+)/(\d+) files", line)
                if done and state["at"]:
                    go(state["at"], [int(done[1]), int(done[2])])
                    continue
                lines.append(line.strip())
                job.log(line.strip(), "info")
                found = next((st for marker, st in STEPS if marker in line), None)
                if found:
                    go(found)
    try:
        while True:
            read()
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
                raise RuntimeError(" ".join(lines[-3:]) or said("said.stopped", n=rc))
            if time.time() - start > timeout:
                return result
            time.sleep(0.1)
    except BaseException:
        if proc.poll() is None and job.cancelled.is_set():
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)], capture_output=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        raise


# A game's window in front with the keyboard (Dragon Warrior in a window took no key). Windows gives the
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

