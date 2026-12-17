"""The phone (Android, by cable, with adb) for DQ IV, V and VI: the programs it needs, the game installed on it, and the
steps that DQ456_Tool does, in the hub: copy the original APK files, back up the adventure logs, sign and install the
patched version, restore the adventure logs.

Programs, downloaded once into data/programs/ (those DQ456_Tool already downloaded, in
projects/dq456-translate/dependencies/, are used as they are): SDK Platform-Tools (adb), Java 17 (portable Temurin),
uber-apk-signer.
Backups of the phone's adventure logs: data/saves/mobile/dqN/phone/<date>/ (data1.dat... and manifest.json).
"""
import datetime, hashlib, itertools, json, os, re, shutil, subprocess, tempfile, threading, time, urllib.request, zipfile
from pathlib import Path

from translation import sources

IS_WIN = os.name == "nt"
PACKAGES = {4: "com.square_enix.android_googleplay.dq4", 5: "com.square_enix.android_googleplay.dq5", 6: "com.square_enix.android_googleplay.dq6"}
REMOTE_SAVES = "/sdcard/Android/data/{pkg}/files"
SAVE_RE = re.compile(r"^data\d+\.dat$")
URLS = {
    "adb": os.environ.get("DQ_URL_ADB", "https://dl.google.com/android/repository/platform-tools-latest-windows.zip"),
    "java": os.environ.get("DQ_URL_JAVA", "https://api.adoptium.net/v3/binary/latest/17/ga/windows/x64/jre/hotspot/normal/eclipse"),
    "signer": os.environ.get("DQ_URL_SIGNER", "https://github.com/patrickfav/uber-apk-signer/releases/download/v1.3.0/uber-apk-signer-1.3.0.jar"),
}
NAMES = {"adb": "SDK Platform-Tools (adb)", "java": "Java 17 (Temurin)", "signer": "uber-apk-signer"}
OLD_DEPS = sources.ROOT / "projects" / "dq456-translate" / "dependencies"
ADB_ERRORS = [
    (r"no devices/emulators found|device '.*' not found|no devices found|device not found", "no phone: plug it in by cable, with USB debugging on"),
    (r"unauthorized", "the phone has not allowed this computer: unlock it and accept the USB debugging question"),
    (r"offline", "the phone is offline: unplug it and plug it in again"),
    (r"more than one device|multiple devices", "several phones are plugged in: keep one"),
    (r"closed|protocol fault|error: device", "the connection with the phone was lost"),
]
INSTALL_ERRORS = {
    "INSUFFICIENT_STORAGE": "not enough room on the phone", "USER_RESTRICTED": "the phone refused the installation (allow installing over USB)",
    "UPDATE_INCOMPATIBLE": "another version of the game is installed", "VERSION_DOWNGRADE": "the phone refuses an older version",
    "NO_CERTIFICATES": "the APK files are not signed", "MISSING_SPLIT": "a part of the APK files is missing",
    "VERIFICATION_FAILURE": "the phone blocked the installation (Play Protect?)", "INVALID_APK": "an APK file is invalid or incomplete",
}


def programs_dir():
    return sources.DATA / "programs"


def _exe(name):
    return name + ".exe" if IS_WIN else name


# --- programs ---
def find_adb():
    for d in (programs_dir() / "platform-tools", OLD_DEPS / "platform-tools"):
        if (d / _exe("adb")).is_file():
            return d / _exe("adb")
    w = shutil.which("adb")
    return Path(w) if w else None


def find_java():
    for root in (programs_dir() / "java", OLD_DEPS / "java"):
        if root.is_dir():
            for d in sorted(root.iterdir()):
                if (d / "bin" / _exe("java")).is_file():
                    return d / "bin" / _exe("java")
    w = shutil.which("java")
    return Path(w) if w else None


def find_signer():
    for p in (programs_dir() / "uber-apk-signer.jar", OLD_DEPS / "uber-apk-signer.jar"):
        if p.is_file() and p.stat().st_size > 100_000:
            return p
    return None


def programs():
    """[{key, name, ok, where}] of the programs the phone steps need."""
    out = []
    for key, path in (("adb", find_adb()), ("java", find_java()), ("signer", find_signer())):
        out.append({"key": key, "name": NAMES[key], "ok": bool(path), "where": str(path) if path else ""})
    return out


def _download(job, url, dest, label, shown=None):
    """shown: the link as the log shows it (one with a password in it: hub/media.py)"""
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_name(dest.name + ".part")
    job.log(f"{label}: {shown or url}")
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (DQ HUB)"})
    with urllib.request.urlopen(req, timeout=60) as r, open(part, "wb") as f:
        total, got = int(r.headers.get("Content-Length") or 0), 0
        while True:
            chunk = r.read(1 << 16)
            if not chunk:
                break
            f.write(chunk)
            got += len(chunk)
            job.progress(got / total if total else None, f"{label}: {got >> 20} MB" + (f" / {total >> 20} MB" if total else ""))
    os.replace(part, dest)
    return dest


def install_program(job, key):
    """Downloads one program into data/programs/. -> its path"""
    work = Path(tempfile.mkdtemp(prefix="dq_hub_dl_"))
    try:
        if key == "signer":
            path = _download(job, URLS["signer"], programs_dir() / "uber-apk-signer.jar", NAMES[key])
        else:
            z = _download(job, URLS[key], work / f"{key}.zip", NAMES[key])
            job.progress(None, "unpacking")
            with zipfile.ZipFile(z) as zf:
                zf.extractall(work / "x")
            if key == "adb":
                src = work / "x" / "platform-tools"
                dest = programs_dir() / "platform-tools"
                if find_adb() and str(find_adb()).startswith(str(dest)):
                    run([find_adb(), "kill-server"], timeout=20)
                shutil.rmtree(dest, ignore_errors=True)
                shutil.move(str(src if src.is_dir() else work / "x"), str(dest))
                path = dest / _exe("adb")
            else:
                dest = programs_dir() / "java"
                shutil.rmtree(dest, ignore_errors=True)
                shutil.move(str(work / "x"), str(dest))
                path = find_java()
        job.log(f"{NAMES[key]}: {path}", "ok")
        return str(path)
    finally:
        shutil.rmtree(work, ignore_errors=True)


def install_programs(job, keys=None):
    done = []
    for p in programs():
        if not p["ok"] and (keys is None or p["key"] in keys):
            done.append(install_program(job, p["key"]))
    if not done:
        job.log("nothing to download", "ok")
    return done


# --- commands ---
def _hidden():
    if not IS_WIN:
        return {}
    si = subprocess.STARTUPINFO()
    si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    return {"startupinfo": si, "creationflags": 0x08000000}             # no console window


def run(args, timeout=120, on_line=None, cwd=None):
    """(return code, output) of a program. Its output goes through a file: some programs write nothing to a pipe when
    the hub has no console."""
    fd, tmp = tempfile.mkstemp(prefix="dq_hub_out_", suffix=".txt")
    os.close(fd)
    try:
        with open(tmp, "wb") as fh:
            p = subprocess.Popen([str(a) for a in args], stdin=subprocess.DEVNULL, stdout=fh, stderr=subprocess.STDOUT, cwd=cwd, **_hidden())
        start, rest = time.time(), b""
        with open(tmp, "rb") as fr:
            while True:
                done = p.poll() is not None
                chunk = fr.read()
                if chunk and on_line:
                    rest += chunk
                    *lines, rest = re.split(rb"\r\n|\r|\n", rest)
                    for line in lines:
                        if line.strip():
                            on_line(line.decode("utf-8", "replace"))
                if done:
                    break
                if timeout and time.time() - start > timeout:
                    p.kill()
                    break
                time.sleep(0.05)
        out = Path(tmp).read_bytes().decode("utf-8", "replace")
        return p.returncode if p.returncode is not None else 1, out
    except FileNotFoundError as e:
        return 127, f"program not found: {e}"
    finally:
        try:
            os.unlink(tmp)
        except OSError:
            pass


def adb_error(out):
    for pat, msg in ADB_ERRORS:
        if re.search(pat, out or "", re.I):
            return msg
    return None


_SERVER = set()


class Phone:
    """The phone plugged in (one at a time)."""
    def __init__(self, adb, serial, model):
        self.adb, self.serial, self.model = adb, serial, model

    def cmd(self, *args, timeout=120, on_line=None):
        return run([self.adb, "-s", self.serial, *args], timeout=timeout, on_line=on_line)

    def shell(self, *args, timeout=60):
        return self.cmd("shell", *args, timeout=timeout)

    def check(self, rc, out, what):
        e = adb_error(out)
        if rc != 0 or (e and "error:" in out.lower()):
            raise RuntimeError(f"{what}: {e or out.strip()[-300:]}")
        return out

    def size(self, path):
        rc, out = self.shell("stat", "-c", "%s", path, timeout=30)
        return int(out.strip()) if rc == 0 and out.strip().isdigit() else None

    def pull(self, job, remote, folder, label, size=None):
        folder = Path(folder)
        folder.mkdir(parents=True, exist_ok=True)
        target = folder / remote.rsplit("/", 1)[-1]
        stop = threading.Event()

        def watch():
            while not stop.wait(0.5):
                try:
                    cur = target.stat().st_size
                except OSError:
                    continue
                job.fraction, job.text = (min(cur / size, 1.0) if size else None), f"{label}: {cur >> 20} MB" + (f" / {size >> 20} MB" if size else "")
        threading.Thread(target=watch, daemon=True).start()
        try:
            rc, out = self.cmd("pull", remote, str(folder), timeout=7200)
        finally:
            stop.set()
        if rc != 0 or not target.is_file():
            raise RuntimeError(f"copy of {remote}: {adb_error(out) or out.strip()[-300:]}")
        if size and target.stat().st_size != size:
            raise RuntimeError(f"incomplete copy of {label}")
        return target


def stop_server():
    """The hub closing: the adb server it started ends with it (it would stay in the background otherwise)."""
    for adb in list(_SERVER):
        try:
            subprocess.run([adb, "kill-server"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=10, **_hidden())
        except Exception:
            pass
        _SERVER.discard(adb)


def connect():
    """The phone plugged in, ready. RuntimeError with the reason otherwise."""
    adb = find_adb()
    if not adb:
        raise RuntimeError("adb is missing: Settings > Dependencies")
    if str(adb) not in _SERVER:                         # the server is started without output (it would keep the output open)
        try:
            subprocess.Popen([str(adb), "start-server"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                             cwd=str(adb.parent), **_hidden()).wait(25)
        except Exception:
            pass
        _SERVER.add(str(adb))
    rc, out = run([adb, "devices", "-l"], timeout=40)
    devs = []
    for line in out.splitlines():
        parts = line.split(None, 2)
        if len(parts) >= 2 and not line.startswith(("List of", "*", "adb server")):
            m = re.search(r"model:(\S+)", parts[2] if len(parts) > 2 else "")
            devs.append((parts[0], parts[1], m.group(1).replace("_", " ") if m else parts[0]))
    ready = [d for d in devs if d[1] == "device"]
    if not devs:
        raise RuntimeError(ADB_ERRORS[0][1])
    if not ready:
        raise RuntimeError(adb_error(devs[0][1]) or f"the phone is not ready ({devs[0][1]})")
    if len(ready) > 1:
        raise RuntimeError(ADB_ERRORS[3][1])
    return Phone(adb, ready[0][0], ready[0][2])


def game_on_phone(phone, n):
    """{installed, paths, version, patched (True / False / None: unknown)} of DQ n on the phone."""
    pkg = PACKAGES[n]
    rc, out = phone.shell("pm", "path", pkg)
    paths = [line.strip()[8:] for line in out.splitlines() if line.strip().startswith("package:")]
    info = {"installed": bool(paths), "paths": paths, "version": "", "patched": None}
    if paths:
        rc, d = phone.shell("dumpsys", "package", pkg, timeout=60)
        m = re.search(r"versionName=(\S+)", d)
        info["version"] = m.group(1) if m else ""
        for p in paths:
            if p.endswith("split_UnityDataAssetPack.apk"):
                rc, z = phone.shell("unzip", "-l", p, "assets/dq*_patch_fr*.txt", timeout=90)
                info["patched"] = True if "_patch_fr" in z else (False if rc == 0 or "Archive:" in z else None)
    return info


def status(n):
    """What the hub knows of the phone for DQ n: programs, phone plugged in, game installed (patched or not), backups."""
    out = {"programs": programs(), "phone": None, "error": None, "game": None, "backups": backups(n)}
    if not find_adb():
        out["error"] = "adb"
        return out
    try:
        phone = connect()
        out["phone"] = phone.model
        out["game"] = game_on_phone(phone, n)
    except RuntimeError as e:
        out["error"] = str(e)
        out["code"] = next((i for i, (_, msg) in enumerate(ADB_ERRORS) if msg == str(e)), None)
    return out


# --- steps ---
def get_apks(job, n):
    """Copies the APK files of DQ n from the phone into data/games/mobile/dqN/ (the original game only)."""
    from . import library
    phone = connect()
    job.log(f"phone: {phone.model}")
    info = game_on_phone(phone, n)
    if not info["installed"]:
        raise RuntimeError(f"Dragon Quest {'IV V VI'.split()[n - 4]} is not installed on the phone ({PACKAGES[n]})")
    if info["patched"]:
        raise RuntimeError("the game on the phone is the patched version: reinstall the original one from the Play Store first")
    dest = sources.mobile_dir(n)
    tmp = dest.with_name(dest.name + ".download")
    shutil.rmtree(tmp, ignore_errors=True)
    try:
        for i, p in enumerate(info["paths"], 1):
            name = p.rsplit("/", 1)[-1]
            job.log(f"{i}/{len(info['paths'])} {name}")
            phone.pull(job, p, tmp, name, phone.size(p))
        names = []
        dest.mkdir(parents=True, exist_ok=True)
        for f in sorted(tmp.glob("*.apk")):
            slot, name = library.check_file("mobile", f"dq{n}", f)
            names.append(name)
            f.replace(dest / name)
        job.log("copied: " + ", ".join(names), "ok")
        return {"files": names, "version": info["version"]}
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def backups_dir(n):
    return sources.DATA / "saves" / "mobile" / f"dq{n}" / "phone"


def backups(n):
    """[{name, date, files, device, reason}] of the backups of the phone's adventure logs, the most recent first."""
    out = []
    root = backups_dir(n)
    for d in sorted(root.iterdir(), reverse=True) if root.is_dir() else []:
        files = sorted(f.name for f in d.glob("data*.dat") if SAVE_RE.match(f.name))
        if not files:
            continue
        try:
            man = json.loads((d / "manifest.json").read_text("utf-8"))
        except (OSError, ValueError):
            man = {}
        out.append({"name": d.name, "folder": str(d), "files": files, "date": time.strftime("%Y-%m-%d %H:%M", time.localtime(man.get("date", d.stat().st_mtime))),
                    "device": man.get("device", ""), "reason": man.get("reason", "")})
    return out


def remote_saves(phone, n):
    """{name: size} of the phone's adventure logs; None when the game's folder does not exist."""
    remote = REMOTE_SAVES.format(pkg=PACKAGES[n])
    rc, out = phone.shell("ls", "-l", remote, timeout=40)
    if "No such file" in out or "does not exist" in out:
        return None
    if adb_error(out):
        raise RuntimeError(adb_error(out))
    files = {}
    for line in out.splitlines():
        m = re.match(r"^[-l]\S*\s+\d+\s+\S+\s+\S+\s+(\d+)\s+\S+\s+\S+\s+(.+?)\s*$", line.strip())
        if m and SAVE_RE.match(m.group(2)):
            files[m.group(2)] = int(m.group(1))
    return files


def backup_saves(job, n, reason="", phone=None):
    """Copies the phone's adventure logs into data/saves/mobile/dqN/phone/<date>/. -> its name, or None (no log)"""
    phone = phone or connect()
    files = remote_saves(phone, n)
    if not files:
        job.log("no adventure log on the phone", "warn")
        return None
    stamp = base = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    for i in itertools.count(2):                          # two backups in the same second
        if not (backups_dir(n) / stamp).exists():
            break
        stamp = f"{base}_{i}"
    dest = backups_dir(n) / stamp
    remote = REMOTE_SAVES.format(pkg=PACKAGES[n])
    man = {"date": time.time(), "package": PACKAGES[n], "device": phone.model, "reason": reason, "files": {}}
    try:
        for name in sorted(files):
            phone.pull(job, f"{remote}/{name}", dest, name, files[name])
            man["files"][name] = {"size": (dest / name).stat().st_size, "sha256": hashlib.sha256((dest / name).read_bytes()).hexdigest()}
            job.log(f"  {name}")
    except BaseException:
        shutil.rmtree(dest, ignore_errors=True)
        raise
    (dest / "manifest.json").write_text(json.dumps(man, ensure_ascii=False, indent=1), "utf-8")
    job.log(f"{len(files)} adventure log(s) backed up: {dest}", "ok")
    return stamp


def sign(job, folder, out):
    java, signer = find_java(), find_signer()
    if not java or not signer:
        raise RuntimeError("Java or uber-apk-signer is missing: Settings > Dependencies")
    shutil.rmtree(out, ignore_errors=True)
    job.progress(None, "signing")
    rc, txt = run([java, "-jar", signer, "-a", folder, "--allowResign", "--out", out], timeout=1800, on_line=lambda line: job.log(line, "debug"))
    apks = sorted(Path(out).glob("*.apk"))
    if rc != 0 or len(apks) < 2:
        raise RuntimeError("signing failed: " + " ".join(txt.strip().splitlines()[-2:]))
    return apks


def install(job, n, code):
    """Makes the patched files of DQ n in the language code, signs them, backs up the phone's adventure logs, then
    uninstalls the game from the phone and installs the patched version (the logs are restored afterwards)."""
    from . import games
    phone = connect()
    job.log(f"phone: {phone.model}")
    info = game_on_phone(phone, n)
    game = f"mobile/dq{n}"
    job.log("patched files…")
    job.progress(None, "patch")
    folder = games.build(game, code, games.patched_dir(game, code), log=job.log)
    signed = sources.DATA / "cache" / "games" / game / f"{code}-signed"
    apks = sign(job, folder, signed)
    job.log(f"{len(apks)} APK files signed", "ok")
    stamp = None
    if info["installed"]:
        stamp = backup_saves(job, n, "before installation", phone)
        job.progress(None, "uninstalling")
        rc, out = phone.cmd("uninstall", PACKAGES[n], timeout=300)
        job.log("uninstall: " + (out.strip().splitlines()[-1] if out.strip() else "?"))
    job.progress(None, "installing (several minutes; watch the phone)")
    rc, out = phone.cmd("install-multiple", *[str(a) for a in apks], timeout=3600, on_line=lambda line: job.log(line, "debug"))
    if rc != 0 or "Success" not in out:
        hint = next((v for k, v in INSTALL_ERRORS.items() if k in out), "")
        raise RuntimeError("installation failed" + (f": {hint}" if hint else "") + f" ({out.strip().splitlines()[-1] if out.strip() else 'no answer'})"
                           + (". The original game was uninstalled: install it again from the Play Store if needed." if info["installed"] else ""))
    job.log("installed", "ok")
    return {"backup": stamp}


def restore_saves(job, n, name, force=False):
    """Sends a backup of adventure logs to the phone (the game started once after its installation, or force)."""
    src = backups_dir(n) / name
    files = sorted(f for f in src.glob("data*.dat") if SAVE_RE.match(f.name))
    if not files:
        raise RuntimeError(f"no adventure log in {src}")
    phone = connect()
    remote = REMOTE_SAVES.format(pkg=PACKAGES[n])
    if remote_saves(phone, n) is None and not force:
        raise RuntimeError("the game has not created its folder on the phone yet: start it once, then send the logs again")
    phone.cmd("shell", "am", "force-stop", PACKAGES[n], timeout=30)
    phone.cmd("shell", "mkdir", "-p", remote, timeout=30)
    for f in files:
        rc, out = phone.cmd("push", str(f), f"{remote}/{f.name}", timeout=600)
        if rc != 0 or phone.size(f"{remote}/{f.name}") not in (None, f.stat().st_size):
            raise RuntimeError(f"{f.name}: {adb_error(out) or out.strip()[-200:]}")
        job.log(f"  {f.name}", "ok")
    job.log(f"{len(files)} adventure log(s) sent to the phone", "ok")
    return len(files)


# --- adventure logs between the phone and the PC port ---
def port_saves_dir(n):
    """The PC port's adventure logs the phone exchanges with: the normal game's (Sylfried, 2026-12-02: the phone's game)."""
    return sources.ROOT / "projects" / "dq456-portage" / "data" / "saves" / f"dq{n}" / "normal"


def phone_to_pc(job, n, name):
    """Copies a backup of the phone's adventure logs into the PC port's saves; the port's logs that were there go to
    before_import_<date>/ first (as the port itself does)."""
    src = backups_dir(n) / name
    files = sorted(f for f in src.glob("data*.dat") if SAVE_RE.match(f.name))
    if not files:
        raise RuntimeError(f"no adventure log in {src}")
    dest = port_saves_dir(n)
    dest.mkdir(parents=True, exist_ok=True)
    old = sorted(f for f in dest.glob("data*.dat") if SAVE_RE.match(f.name))
    if old:
        keep = dest / ("before_import_" + datetime.datetime.now().strftime("%Y%m%d_%H%M%S"))
        keep.mkdir()
        for f in old:
            shutil.copy2(f, keep / f.name)
        job.log(f"the port's logs kept in {keep}")
    for f in files:
        shutil.copy2(f, dest / f.name)
        job.log(f"  {f.name}", "ok")
    return len(files)


def pc_to_phone(job, n):
    """Sends the PC port's adventure logs to the phone (the phone's ones are backed up first)."""
    files = sorted(f for f in port_saves_dir(n).glob("data*.dat") if SAVE_RE.match(f.name))
    if not files:
        raise RuntimeError("the PC port has no adventure log for this game")
    phone = connect()
    if remote_saves(phone, n) is None:
        raise RuntimeError("the game has not created its folder on the phone yet: start it once, then send the logs again")
    backup_saves(job, n, "before sending the PC logs", phone)
    stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S") + "_pc"
    dest = backups_dir(n) / stamp
    dest.mkdir(parents=True)
    for f in files:
        shutil.copy2(f, dest / f.name)
    (dest / "manifest.json").write_text(json.dumps({"date": time.time(), "device": "PC", "reason": "logs of the PC port"}, ensure_ascii=False), "utf-8")
    return restore_saves(job, n, stamp)
