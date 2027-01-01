"""What the hub and its games make from the player's files, made before the hub opens (its first start, then once a version and as games are added: hub/__main__.py, on its loading
screen), so that every page is quick from the start: the games' original menus, each game's patched files, the texts the translator reads, what the pages show
(the games' fonts and pictures, DQ IV, V and VI's maps and monsters). What is already made is skipped quickly; what is
missing all the same, the hub makes as it runs (hub/server.py warm).

    python -m hub.prepare       a line a step: how far it is, what it makes
"""
import contextlib, os, subprocess, sys, time, types
from pathlib import Path

from . import SLIMES, install

NAMES = {4: "DQ IV", 5: "DQ V", 6: "DQ VI"}


def _quietly(f, *args):
    try:
        return f(*args)
    except Exception as e:                                   # (a game's files missing or unreadable: its page says so)
        return e


def menus(n, out=subprocess.DEVNULL):
    """The original menu windows of DQ n (ports/dq456/layout), read without starting it."""
    subprocess.run([install.python(), "-m", "ports.dq456", "--game", f"dq{n}", "--prepare"], cwd=str(install.ROOT), env=dict(os.environ, PYTHONUTF8="1"),
                   stdin=subprocess.DEVNULL, stdout=out, stderr=out, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


def rooms(n):
    """The room of DQ n's menu texts in the windows of the game (the translator's sizes), read again when an older version of the hub read it: the game's own start does it too."""
    from ports.dq456.layout import text_rooms
    from . import games, library
    cache = library.data() / "cache" / "ports" / f"dq{n}"
    if (cache / "ui_layout.json").is_file() and not text_rooms.current(cache) and games.status(f"mobile/dq{n}")["play"]:
        menus(n)


def maps(key):
    """The maps of DQ IV, V or VI, its characters' sheets and its monsters' pictures read into its cache, as its own first start does (ports/dq456/world/data.py): without them
    the hub has neither its maps, its shops nor its groups of monsters. Nothing done once they are all there."""
    from . import gallery4
    cache = Path(gallery4._dq4_cache_folders(key)[0])
    if not gallery4._dq456_ready(key) or (cache / "preparation.json").is_file():
        return
    cache.mkdir(parents=True, exist_ok=True)
    quiet = getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0)
    with subprocess.Popen([install.python(), "-m", "ports.dq456.world.data", str(gallery4._dq456_files(key)[0]), str(cache)], cwd=str(install.ROOT), creationflags=quiet,
                          env=dict(os.environ, DQ_GAME=key.split("/")[1], PYTHONUTF8="1"), stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) as p:
        while p.poll() is None:                            # (it stops once its input is closed)
            time.sleep(1)


def sounds(platform, game):
    """The musics and sounds of Dragon Warrior or Dragon Quest, played once by the console's own chip. -> how far it is"""
    from . import jukebox
    tracks = jukebox.tracks(platform, game)["tracks"]
    for n, x in enumerate(tracks, 1):
        jukebox.sound(platform, game, x["id"])
        yield n / len(tracks)


def checks(work, game, language):
    """The checks of a game's translation, the translator's filters."""
    from translation import sources
    from translation.pack import pack_path
    if sources.ready(game) and pack_path(game, language).is_file() and not work.checked(game, language):
        work.check_counts(game, language)


def steps(language):
    """[(about how many seconds the first time, what it makes, as the loading screen says it, its function: what it gives one after another, if anything: how far it is, from 0 to 1)]"""
    from translation import sources
    from translation.workshop import Workshop, language_name
    from . import bonus, gallery, gallery4, games, jukebox, library, media, medals, titles
    text, work = library.ui_texts(language), Workshop()
    say = lambda key, **names: text["launch." + key].format(**names)                             # noqa: E731
    mine = {n: games.status(f"mobile/dq{n}") for n in NAMES}
    out = [(120, say("menus", game=NAMES[n]), lambda n=n: menus(n, sys.stderr)) for n, st in mine.items() if st["play"] and os.name == "nt"]
    out += [(25, say("patch", game=NAMES[n], language=language_name(code)), lambda g=st["game"], c=code: (games.build(g, c, games.patched_dir(g, c)), titles.shown(g, c)))
            for n, st in mine.items() for code in st["patch_languages"]]
    texts = [g for g in sorted(sources.translatable()) if g != "hub/ui"]
    out += [(2, say("texts"), lambda g=g: sources.build_new(g)) for g in texts]
    pages = [lambda g=g, k=k: work.game_font(g, k) for g, k in (("nes/dq1", "nes"), ("famicom/dq1", "famicom"), *((f"mobile/dq{n}", "message") for n in NAMES))]
    pages += [media.loading_covers]                        # (the loading screen's bands of covers, then its slimes)
    pages += [lambda g=g, n=n: gallery.slime(g, n) for g, family in SLIMES.items() for n in family]
    out += [(1, say("pages"), f) for f in pages]
    for n, st in mine.items():
        if gallery4._dq456_ready(st["game"]):
            out.append((70, say("maps", game=NAMES[n]), lambda k=st["game"]: maps(k)))
    out += [(5, say("pages"), lambda g=g, a=a: gallery.answer(a, g["platform"], g["game"], language)) for g in gallery.games() if g["ready"] for a in gallery.ANSWERS]
    out += [(5, say("pages"), lambda k=k: medals.sheet(k)) for k in bonus.MODULES]         # (the achievements' pictures)
    out += [(60, say("pages"), lambda g=g: sounds(g["platform"], g["game"])) for g in jukebox.games() if g["ready"] and g["key"] in jukebox.NES_GAMES]
    out += [(15, say("texts"), lambda g=g: checks(work, g, language)) for g in texts]
    many = max(1, min(8, (os.cpu_count() or 1) - 2))         # (all that their battles show, recorded by several engines at once, so that nothing is waited for on the pages)
    return out + [(2400 // many if len(list(gallery4.view_file(st["game"], "*").parent.glob(gallery4.view_file(st["game"], "*").name))) < 500 else 5, say("battles", game=NAMES[n]),
                   lambda k=st["game"]: gallery.record(k, language, many)) for n, st in mine.items() if gallery4._dq456_ready(st["game"])]


def main():
    from . import gallery4, library, system_language
    for old in ("install_hub.bat", "launch_hub.bat"):          # (left by an older version: dq_hub.bat does it all)
        (install.ROOT / old).unlink(missing_ok=True)
    _quietly(gallery4.tidy)
    if not library.settings().get("language"):                  # (the hub's language settled now, as it would choose it: what is made in it is ready)
        library.set_settings(language=system_language())
    wanted, todo, done = install.wanted(), steps(library.settings()["language"]), 0
    for seconds, what, make in todo:
        print(f"{100 * done // sum(s[0] for s in todo):3} % {what}", flush=True)
        with contextlib.redirect_stdout(sys.stderr):         # (its output is its progress, read by the loading screen)
            r = _quietly(make)
        if isinstance(r, types.GeneratorType):
            r = _quietly(lambda: [print(f"{int(100 * (done + part * seconds) / sum(s[0] for s in todo)):3} % {what}", flush=True) for part in r] and None)
        if isinstance(r, Exception):
            print(f"{what}: {r!r}", file=sys.stderr, flush=True)
        done += seconds
    install.PREPARED.parent.mkdir(parents=True, exist_ok=True)
    install.PREPARED.write_text(wanted, "utf-8")


if __name__ == "__main__":
    main()
