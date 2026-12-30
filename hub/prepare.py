"""Everything the hub and its games make from the player's files, made at once with its progress, so that the hub is quick from its first start
(install_hub.bat runs it; `python -m hub.prepare` runs it again at any time): the games' original menus, each game's patched files, the texts the
translator reads, what the pages show (the games' fonts, sounds and Bonus, DQ IV, V and VI's maps and monsters), the translations' checks. What is already made is skipped quickly.

    python -m hub.prepare              everything
"""
import os, subprocess, sys, time
from pathlib import Path

from . import SLIMES
from .install import t


def _line(label, done=None, total=None, end=False):
    """A step's line, written again as it goes: "label: 12/245 (5 %)"."""
    count = "" if total is None else f"  {done}/{total} ({100 * done // max(total, 1)} %)"
    sys.stdout.write("\r   " + (label + count).ljust(78)[:118] + ("\n" if end else ""))
    sys.stdout.flush()


def _quietly(f, *args):
    try:
        return f(*args)
    except Exception as e:                                   # (a game's files missing or unreadable: its page says so)
        return e


def _list(x):
    return x if isinstance(x, list) else []


def menus():
    """The original menu windows of each DQ IV-VI game the player has (ports/dq456/layout), read without starting it."""
    from . import games, install
    if os.name != "nt":
        _line(t("prep.skip", why="Windows"), end=True)
        return
    todo = [n for n in (4, 5, 6) if games.status(f"mobile/dq{n}")["play"]]
    for i, n in enumerate(todo, 1):
        print(f"   {t('prep.game', game=f'mobile/dq{n}')} ({i}/{len(todo)})", flush=True)
        r = subprocess.run([install.python(), "-m", "ports.dq456", "--game", f"dq{n}", "--prepare"], cwd=str(install.ROOT), env=dict(os.environ, PYTHONUTF8="1"),
                           stdin=subprocess.DEVNULL)
        print("   " + (t("prep.ok") if r.returncode == 0 else t("prep.skip", why=f"code {r.returncode}")), flush=True)


def rooms(n):
    """The room of DQ n's menu texts in the windows of the game (the translator's sizes), read again when an older version of the hub read it: the game's own start does it too."""
    from ports.dq456.layout import text_rooms
    from . import games, install, library
    cache = library.data() / "cache" / "ports" / f"dq{n}"
    if (cache / "ui_layout.json").is_file() and not text_rooms.current(cache) and games.status(f"mobile/dq{n}")["play"]:
        subprocess.run([install.python(), "-m", "ports.dq456", "--game", f"dq{n}", "--prepare"], cwd=str(install.ROOT), env=dict(os.environ, PYTHONUTF8="1"),
                       stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


def patches():
    """Each DQ IV-VI game's files patched in the languages the patch makes (made again only when the pack, the patch or the files change)."""
    from . import games
    for n in (4, 5, 6):
        game = f"mobile/dq{n}"
        for code in games.status(game)["patch_languages"]:
            label = t("prep.patch", game=game, language=code)
            _line(label)
            r = _quietly(games.build, game, code, games.patched_dir(game, code))
            _line(label + " : " + (t("prep.ok") if not isinstance(r, Exception) else t("prep.skip", why=r)), end=True)


def texts():
    """The texts the translator reads from the player's files (data/cache/translation)."""
    from translation import sources
    games = sorted(sources.translatable())
    for i, game in enumerate(games):
        _line(t("prep.sources"), i, len(games))
        _quietly(sources.build, game)
    _line(t("prep.sources"), len(games), len(games), end=True)


def maps(key, tell=lambda n: None):
    """The maps of DQ IV, V or VI, its characters' sheets and its monsters' pictures read into its cache, as its own first start does (ports/dq456/world/data.py): without them
    the hub has neither its maps, its shops nor its groups of monsters. Nothing done once they are all there. tell(how many files are there)."""
    from . import gallery4, install
    cache = Path(gallery4._dq4_cache_folders(key)[0])
    if not gallery4._dq456_ready(key) or (cache / "preparation.json").is_file():
        return
    cache.mkdir(parents=True, exist_ok=True)
    quiet = getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0)
    with subprocess.Popen([install.python(), "-m", "ports.dq456.world.data", str(gallery4._dq456_files(key)[0]), str(cache)], cwd=str(install.ROOT), creationflags=quiet,
                          env=dict(os.environ, DQ_GAME=key.split("/")[1], PYTHONUTF8="1"), stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) as p:
        while p.poll() is None:                            # (it stops once its input is closed)
            tell(len(os.listdir(cache)))
            time.sleep(1)


def pages():
    """What the hub's pages show: the games' fonts, sounds and Bonus, DQ IV, V and VI's maps and monsters, the loading screen's slimes and covers."""
    from translation.workshop import Workshop
    from . import bonus, gallery, gallery4, jukebox, library, medals, media
    work = Workshop()
    steps = [lambda g=g, k=k: work.game_font(g, k) for g, k in (("nes/dq1", "nes"), ("famicom/dq1", "famicom"), *((f"mobile/dq{n}", "message") for n in (4, 5, 6)))]
    steps += [lambda g=g: jukebox.tracks(g["platform"], g["game"]) for g in _list(_quietly(jukebox.games)) if g["ready"]]
    steps += [lambda g=g: gallery._read(g["platform"], g["game"]) for g in _list(_quietly(gallery.games)) if g["ready"]]
    steps.append(media.loading_covers)                     # (the loading screen's bands of covers)
    for i, step in enumerate(steps):
        _line(t("prep.pages"), i, len(steps))
        _quietly(step)
    _line(t("prep.pages"), len(steps), len(steps), end=True)
    slimes = [(g, n) for g, family in SLIMES.items() for n in family]     # (the loading screens' slimes: made by the installer)
    for i, (g, n) in enumerate(slimes):
        _line(t("prep.slimes"), i, len(slimes))
        _quietly(gallery.slime, g, n)
    _line(t("prep.slimes"), len(slimes), len(slimes), end=True)
    lang = library.settings().get("language") or "en-us"
    for key in gallery4.DQ456_GALLERY:
        if _quietly(gallery4._dq456_ready, key) is not True:
            continue
        platform, game = key.split("/")
        label = t("prep.maps", game={"dq4": "DQ IV", "dq5": "DQ V", "dq6": "DQ VI"}[game])
        _line(label)
        _quietly(maps, key, lambda n: _line(f"{label}  {n}"))
        _quietly(gallery.models, platform, game, lang)
        _line(label, end=True)
    for key in bonus.MODULES:                                    # (the achievements' pictures)
        _quietly(medals.sheet, key)


def checks():
    """The checks of every translation the player can open (the translator's counts there at once)."""
    from translation.workshop import Workshop
    work = Workshop()
    todo = [(p["game"], lang["code"]) for p in _list(_quietly(work.projects)) if p["ready"] for lang in p["languages"]]
    for i, (game, code) in enumerate(todo):
        _line(t("prep.checks"), i, len(todo))
        project = _quietly(work.project, game, code)
        for k in list(getattr(project, "keys", [])):
            _quietly(project.levels, k)
    _line(t("prep.checks"), len(todo), len(todo), end=True)


STEPS = (("prep.games", menus), ("prep.patches", patches), ("prep.sources", texts), ("prep.pages", pages), ("prep.checks", checks))


def prepare(only=None):
    started = time.time()
    steps = [s for s in STEPS if only is None or s[1].__name__ == only]
    for i, (name, step) in enumerate(steps, 1):
        print(f"\n   [{i}/{len(steps)}] {t(name)}", flush=True)
        r = _quietly(step)
        if isinstance(r, Exception):
            print("   " + t("prep.skip", why=r), flush=True)
    print("\n   " + t("prep.done", time=f"{int(time.time() - started) // 60} min {int(time.time() - started) % 60:02d} s"), flush=True)
    return 0


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    sys.exit(prepare(sys.argv[1] if len(sys.argv) > 1 else None))
