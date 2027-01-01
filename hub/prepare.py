"""What the hub and its games make from the player's files, made before the hub opens (its first start, then once a version and as games are added: hub/__main__.py, on its loading
screen), so that every page is quick from the start: the games' original menus, each game's patched files, the texts the translator reads, what the pages show
(the games' fonts and pictures, DQ IV, V and VI's maps and monsters). What is already made is skipped quickly; what is
missing all the same, the hub makes as it runs (hub/server.py warm).

    python -m hub.prepare       a line each time one of its files is done: [the step, how many steps, what it makes, how many of its files are done, out of how many]
"""
import contextlib, json, os, re, subprocess, sys
from pathlib import Path

from . import SLIMES, install

NUMBERS = {"mobile/dq4": 4, "mobile/dq5": 5, "mobile/dq6": 6}
DONE = re.compile(r"(\d+)/(\d+) files")                       # (what the ports' tools say of how far they are)
NONE = lambda done, of: None                                 # noqa: E731


def _quietly(f, *args):
    try:
        return f(*args)
    except Exception as e:                                   # (a game's files missing or unreadable: its page says so)
        return e


def _tool(args, count, **env):
    """One of the ports' tools in a process of its own (it stops once its input is closed): how far it is to count, the rest of what it says to the log."""
    quiet = getattr(subprocess, "CREATE_NO_WINDOW", 0) | (getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0) if count is NONE else 0)      # (nobody waits for it: after the page)
    with subprocess.Popen([install.python(), "-u", "-m", *args], cwd=str(install.ROOT), env=dict(os.environ, PYTHONUTF8="1", **env), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT, encoding="utf-8", errors="replace", creationflags=quiet) as p:
        for line in p.stdout:
            m = DONE.fullmatch(line.strip())
            if m:
                count(int(m[1]), int(m[2]))
            elif count is not NONE:
                print(line, end="")


def menus(key, count=NONE):
    """The original menu windows of DQ IV, V or VI (ports/dq456/layout), read without starting it."""
    _tool(["ports.dq456", "--game", key[7:], "--prepare"], count)


def rooms(key):
    """The room of its menu texts in the windows of the game (the translator's sizes), read again when an older version of the hub read it: the game's own start does it too."""
    from ports.dq456.layout import text_rooms
    from . import games, library
    cache = library.data() / "cache" / "ports" / key[7:]
    if (cache / "ui_layout.json").is_file() and not text_rooms.current(cache) and games.status(key)["play"]:
        menus(key)


def maps(key, count=NONE):
    """The maps of DQ IV, V or VI, its characters' sheets and its monsters' pictures read into its cache, as its own first start does (ports/dq456/world/data.py): without them
    the hub has neither its maps, its services nor its groups of monsters. Nothing done once they are all there."""
    from . import gallery4
    cache = Path(gallery4._dq4_cache_folders(key)[0])
    if gallery4._dq456_ready(key) and not (cache / "preparation.json").is_file():
        cache.mkdir(parents=True, exist_ok=True)
        _tool(["ports.dq456.world.data", str(gallery4._dq456_files(key)[0]), str(cache), *([] if count is NONE else ["--count"])], count, DQ_GAME=key[7:])


def each(todo):
    """A step made of `todo`, one after another, each of them a file."""
    def make(count):
        for n, f in enumerate(todo):
            count(n, len(todo))
            r = _quietly(f)
            if isinstance(r, Exception):
                print(repr(r))
        count(len(todo), len(todo))
    return make


def sounds(key):
    """What makes the musics and sounds of Dragon Warrior or Dragon Quest, each played once by the console's own chip."""
    from . import jukebox
    platform, game = key.split("/")
    return [lambda x=x["id"]: jukebox.sound(platform, game, x) for x in jukebox.tracks(platform, game)["tracks"]]


def checks(work, games, language, count):
    """The checks of the games' translations (the translator's filters), one file of a game's texts after another."""
    from translation import sources
    from translation.pack import pack_path
    todo = []
    for g in games:
        if sources.ready(g) and pack_path(g, language).is_file() and not work.checked(g, language):
            project, files = work.project(g, language), {}
            for k in project.keys:
                files.setdefault(project._file(k), []).append(k)
            todo += [lambda p=project, keys=keys: [p.levels(k) for k in keys] and None for keys in files.values()] + [lambda p=project: p.check_counts() and None]
    each(todo)(count)


def steps(language):
    """[(what it makes, as the loading screen says it, its function, given another one to call as it goes: how many of its files are done, out of how many)]"""
    from translation import sources
    from translation.workshop import Workshop, language_name
    from . import bonus, gallery, gallery4, games, jukebox, library, media, medals, titles
    text, work = library.ui_texts(language), Workshop()
    say = lambda key, **names: text["launch." + key].format(**names)                             # noqa: E731
    name = {f"{p['id']}/{g['id']}": g["title"] for p in sources.catalog()["platforms"] for g in p["games"]}
    mine = {key: games.status(key) for key in NUMBERS}
    out = [(say("menus", game=name[key]), lambda count, k=key: menus(k, count)) for key, st in mine.items() if st["play"] and os.name == "nt"]

    def patch(key, code, count):
        games.build(key, code, games.patched_dir(key, code), count=count)
        titles.shown(key, code)
    out += [(say("patch", game=name[key], language=language_name(code)), lambda count, k=key, c=code: patch(k, c, count)) for key, st in mine.items() for code in st["patch_languages"]]
    texts = [g for g in sorted(sources.translatable()) if g != "hub/ui"]
    out.append((say("texts"), each([lambda g=g: sources.build_new(g) for g in texts])))
    fonts = [lambda g=g, k=k: work.game_font(g, k) for g, k in (("nes/dq1", "nes"), ("famicom/dq1", "famicom"), *((key, "message") for key in NUMBERS))]
    out.append((say("images"), each([*fonts, media.loading_covers, *(lambda g=g, n=n: gallery.slime(g, n) for g, family in SLIMES.items() for n in family)])))
    there = [key for key in mine if gallery4._dq456_ready(key)]
    out += [(say("maps", game=name[key]), lambda count, k=key: maps(k, count)) for key in there]
    out.append((say("pages"), each([lambda g=g, a=a: gallery.answer(a, g["platform"], g["game"], language) for g in gallery.games() if g["ready"] for a in gallery.ANSWERS])))
    out.append((say("medals"), each([lambda k=k: medals.sheet(k) for k in bonus.MODULES])))         # (the achievements' pictures)
    out.append((say("sounds"), lambda count: each([f for g in jukebox.games() if g["ready"] and g["key"] in jukebox.NES_GAMES for f in sounds(g["key"])])(count)))
    out.append((say("checks"), lambda count: checks(work, texts, language, count)))
    many = max(1, min(8, (os.cpu_count() or 1) - 2))         # (all that their battles show, recorded by several engines at once, so that nothing is waited for on the pages)
    return out + [(say("battles", game=name[key]), lambda count, k=key: [count(*done) for done in gallery.record(k, language, many)] and None) for key in there]


def main():
    from . import gallery4, library, system_language
    out = sys.stdout                                         # (its progress, read by the loading screen; all the rest: the log)
    with contextlib.redirect_stdout(sys.stderr):
        for old in ("install_hub.bat", "launch_hub.bat"):      # (left by an older version: dq_hub.bat does it all)
            (install.ROOT / old).unlink(missing_ok=True)
        _quietly(gallery4.tidy)
        if not library.settings().get("language"):              # (the hub's language settled now, as it would choose it: what is made in it is ready)
            library.set_settings(language=system_language())
        wanted, todo = install.wanted(), steps(library.settings()["language"])
        for n, (what, make) in enumerate(todo, 1):
            count = lambda done, of: print(json.dumps([n, len(todo), what, done, of], ensure_ascii=False), file=out, flush=True)      # noqa: E731
            count(0, 0)
            r = _quietly(make, count)
            if isinstance(r, Exception):
                print(f"{what}: {r!r}", flush=True)
    install.PREPARED.parent.mkdir(parents=True, exist_ok=True)
    install.PREPARED.write_text(wanted, "utf-8")


if __name__ == "__main__":
    main()
