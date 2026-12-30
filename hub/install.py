"""The modules of the hub (requirements.txt) in its Python environment (.venv), and whether this version of the hub has something to install or to prepare
before it opens: hub/__main__.py does it on its loading screen (the environment itself: launch_hub.bat, hub/first_start.ps1)."""
import importlib, subprocess, sys, threading
from pathlib import Path

from translation.sources import DATA

from . import __version__

ROOT = Path(__file__).resolve().parent.parent
REQUIREMENTS = ROOT / "requirements.txt"
PREPARED = DATA / "cache" / "prepared.txt"           # (the last version of the hub that prepared what its pages and its games need: hub/prepare.py)

_installing = threading.Lock()


def todo():
    """Something to install or to prepare before the hub opens: its first start, a new version, its cache deleted."""
    return not ready() or not PREPARED.is_file() or PREPARED.read_text("utf-8") != __version__


def install_modules(again=False):
    """The modules of requirements.txt, installed when the list is not the one last installed (kept in the .venv). -> they are there; one installation at a
    time, whoever asks; again: even the list last installed."""
    with _installing:
        if ready() and not again:
            return True
        r = subprocess.run([python(), "-m", "pip", "install", "--disable-pip-version-check", "-q", "-r", str(REQUIREMENTS)], stdin=subprocess.DEVNULL,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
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
