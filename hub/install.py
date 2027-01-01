"""The modules of the hub (requirements.txt) in its Python environment (.venv), and whether this version of the hub has something to install or to prepare
before it opens: hub/__main__.py does it on its loading screen (the environment itself: dq_hub.bat, hub/first_start.ps1)."""
import importlib, re, subprocess, sys, threading
from pathlib import Path

from translation.sources import DATA

from . import __version__

ROOT = Path(__file__).resolve().parent.parent
REQUIREMENTS = ROOT / "requirements.txt"
PREPARED = DATA / "cache" / "prepared.txt"           # (what it was prepared for, last: wanted())
NAMED, GOT = re.compile("^Collecting ", re.M), re.compile(r"^ *(?:Downloading|Using cached) \S+(?:whl|gz|zip) \(", re.M)      # (pip's lines; hub/first_start.ps1 reads the same)

_installing = threading.Lock()


def wanted():
    """What the hub is prepared for (hub/prepare.py): its version, the player's games (their files, as large as they are)."""
    games = DATA / "games"
    return "\n".join([__version__, *sorted(f"{f.relative_to(games).as_posix()} {f.stat().st_size}" for f in games.rglob("*") if f.suffix not in ("", ".txt", ".json", ".tmp") and f.is_file())])


def todo():
    """Something to install or to prepare before the hub opens: its first start, a new version, a game added, its cache deleted."""
    return not ready() or not PREPARED.is_file() or PREPARED.read_text("utf-8") != wanted()


def install_modules(again=False, count=lambda done, of: None):
    """The modules of requirements.txt, installed when the list is not the one last installed (kept in the .venv). -> they are there; one installation at a
    time, whoever asks; again: even the list last installed; count(done, of): how many are there, as it goes."""
    with _installing:
        if ready() and not again:
            return True
        with subprocess.Popen([python(), "-u", "-m", "pip", "install", "--disable-pip-version-check", "-r", str(REQUIREMENTS)], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                              encoding="utf-8", errors="replace", creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)) as r:
            said = ""
            for line in r.stdout:                             # (pip names them all first, then says each file it gets)
                said += line
                count(min(len(GOT.findall(said)), len(NAMED.findall(said))), len(NAMED.findall(said)))
        if r.returncode == 0:
            (Path(sys.prefix) / "hub_modules_ok.txt").write_bytes(REQUIREMENTS.read_bytes())
            importlib.invalidate_caches()
        return r.returncode == 0


def ready():
    """The modules of requirements.txt are those last installed (install_modules)."""
    kept = Path(sys.prefix) / "hub_modules_ok.txt"
    return sys.prefix == sys.base_prefix or (kept.is_file() and kept.read_bytes() == REQUIREMENTS.read_bytes())      # (not in a .venv of the hub: whoever runs it sees to it)


def python():
    """The Python of the hub with its console (python.exe beside pythonw.exe): what it runs and reads."""
    p = Path(sys.executable).with_name("python.exe")
    return str(p if p.is_file() else sys.executable)
