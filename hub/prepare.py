"""Everything the hub and its games make from the player's files, made at once with its progress, so that the hub is quick from its first start
(install_hub.bat runs it; `python -m hub.prepare` runs it again at any time): the ports' Python environments, each game's patched files, the texts the
translator reads, what the pages show (the games' fonts, sounds and Bonus, DQ IV's monsters and their actions), the translations' checks, then the battles of
DQ IV's bestiary, kept by its port (window/rush_window.py: the next time a monster's sheet loads its battle at once). What is already made is skipped quickly.

    python -m hub.prepare              everything
    python -m hub.prepare battles      DQ IV's battles only
"""
import json, os, subprocess, sys, time, urllib.request

from . import SLIMES, edition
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


def ports():
    """The ports' Python environments, their modules and the menus' layout of each DQ game the player has (their launchers, without starting a game)."""
    from . import games
    if os.name != "nt":
        _line(t("prep.skip", why="Windows"), end=True)
        return
    todo = [("nes/dq1", games.PORTS["nes"] / "launch_dw.bat", dict(os.environ, DW_PREPARE="1"))]
    for n in (4, 5, 6):
        st = games.status(f"mobile/dq{n}")
        if st["play"]:
            launcher, _, env = games._mobile_launch(f"mobile/dq{n}", st, "en-us", 0, None)
            todo.append((f"mobile/dq{n}", launcher, dict(env, DQ_PREPARE="1")))
    for i, (game, launcher, env) in enumerate(todo, 1):
        print(f"   {t('prep.port', game=game)} ({i}/{len(todo)})", flush=True)
        r = subprocess.run(games.launch_command(launcher), cwd=str(launcher.parent), env=env, stdin=subprocess.DEVNULL)
        print("   " + (t("prep.ok") if r.returncode == 0 else t("prep.skip", why=f"code {r.returncode}")), flush=True)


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


def pages():
    """What the hub's pages show: the games' fonts, sounds and Bonus, DQ IV's monsters and every one's actions, the loading screen's slimes and covers."""
    from translation.workshop import Workshop
    from . import gallery, gallery4, jukebox, library, media
    work = Workshop()
    steps = [lambda g=g, k=k: work.game_font(g, k) for g, k in (("nes/dq1", "nes"), ("famicom/dq1", "famicom"))]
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
        _line(t("prep.monsters"))
        _quietly(gallery.models, platform, game, lang)
        read = _quietly(gallery._read, platform, game)
        monsters = read[0] if isinstance(read, tuple) and not edition.PRD else []     # (the published edition: no actions shown)
        for i, m in enumerate(monsters):
            _line(t("prep.monsters"), i, len(monsters))
            _quietly(gallery.picture, platform, game, f"anim.{m['n']}.json")
        _line(t("prep.monsters"), len(monsters), len(monsters), end=True)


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


def _language(game, codes):
    """The language a game's sheet plays it in (hub/web/app.js gameLanguage)."""
    from . import library
    s = library.settings()
    saved, mine = (s.get("game_languages") or {}).get(game), s.get("language") or "en-us"
    return saved if saved in codes else mine if mine in codes else next((c for c in codes if c[:2] == mine[:2]), None) or next((c for c in ("en-us", "ja-jp") if c in codes), codes[0])


def _scenery(model, scenes):
    """(scenery, chosen) of a monster's sheet (hub/web/bestiary4.js b4LivePlan): its battle's, at the time of day of the sheets (the day's)."""
    scene = scenes.get(model.get("battle")) if model.get("battle") else None
    if not scene:
        return model.get("battle"), None
    times = {int(k): v for k, v in scene["times"].items()}
    src = times.get(2) or times[min(times)]
    return model["battle"], src.rsplit("scene.", 1)[-1].removesuffix(".jpg")


def battles():
    """The battles of DQ IV's bestiary, each kept by its port once its monster shows (from the most recent adventure log; none: kept as the sheets open)."""
    from . import gallery, gallery4, games, jobs, progress
    key = "mobile/dq4"
    label = t("prep.battles")
    if os.name != "nt" or _quietly(gallery4._dq456_ready, key) is not True:
        _line(label + " : " + t("prep.skip", why="DQ IV"), end=True)
        return
    saves = _quietly(progress.saves, "mobile", "dq4")
    logs = [a for a in (saves or {}).get("adventures", []) if a.get("log") and a.get("saves")] if isinstance(saves, dict) else []
    if not logs:
        _line(label + " : " + t("prep.no_log"), end=True)
        return
    pick = next((a for a in logs if saves.get("latest") and a["id"] == saves["latest"][0]), logs[0])
    st = games.status(key)
    code = _language(key, games.official_languages(key) + st["patch_languages"])
    data = gallery.models("mobile", "dq4", code)
    scenes = data["battle"]["scenes"]
    plans = []
    for m in data["models"]:
        if m.get("kind") in ("monsters", "forms") and isinstance(m.get("n"), int):
            scenery, chosen = _scenery(m, scenes)
            plans.append({"view": True, "duel": True, "fights": [{"monster": m["n"], "row": m.get("row"), "scenery": scenery, "chosen": chosen}]})
    _line(label, 0, len(plans))
    try:
        address = games.battles(jobs.Job(label), key, plans[0], code, pick["log"], pick["mode"])["address"]
    except Exception as e:
        _line(label + " : " + t("prep.skip", why=e), end=True)
        return
    state = {"after": 0, "states": -1}

    def poll():
        r = urllib.request.urlopen(f"{address}frame?after={state['after']}&state={state['states']}", timeout=30)
        st = json.loads(r.headers.get("X-State"))
        state["after"], state["states"] = int(r.headers.get("X-Frame")), int(r.headers.get("X-States"))
        r.read()
        return st
    try:
        for i, plan in enumerate(plans):
            _line(label, i, len(plans))
            n, start = plan["fights"][0]["monster"], time.time()
            if i:
                urllib.request.urlopen(urllib.request.Request(address + "do", json.dumps({"do": "plan", "plan": plan}).encode()), timeout=10).close()
            while time.time() - start < 90:                      # (a form the game never starts a battle with: given up, its sheet's own picture)
                st = poll()
                if st.get("state") == "view" and st.get("monster") == n or st.get("state") == "over" and time.time() - start > 2:
                    break
        _line(label, len(plans), len(plans), end=True)
    except OSError as e:
        _line(label + " : " + t("prep.skip", why=e), end=True)
    finally:
        games.stop_battles()


STEPS = (("prep.ports", ports), ("prep.patches", patches), ("prep.sources", texts), ("prep.pages", pages), ("prep.checks", checks),
         *(() if edition.PRD else (("prep.battles", battles),)))     # (the published edition: no battle in its bestiary)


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
