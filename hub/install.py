"""Installation of the hub on this PC, step by step (run by install_hub.bat once its Python environment exists).

    python -m hub.install              modules, window component, data folder, the player's game files, everything prepared (hub/prepare.py), shortcuts, launch
    python -m hub.install --yes        the same without questions (default answers)
    python -m hub.install --uninstall  removes the shortcuts (the hub's folder and the data stay)

Nothing outside the hub's folder is written, except the two shortcuts (Desktop and Start menu).
"""
import argparse, os, shutil, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SHORTCUT = "DQ HUB.lnk"
OLD_SHORTCUTS = ("DQ Project.lnk",)                  # (the hub's former name: removed when the shortcuts are made)

TEXTS = {
    "en": {
        "title": "DQ HUB: installation of the hub", "step": "Step {i}/{n}: {what}",
        "python": "Python", "python.ok": "Python {v}, its own environment in .venv",
        "modules": "Modules of the hub", "modules.ok": "installed (pywebview: the hub's window)", "modules.bad": "not installed (no internet?): the hub will open in Edge instead",
        "window": "Window component", "wv2.ok": "Microsoft Edge WebView2 {v}", "wv2.missing": "Microsoft Edge WebView2 is missing: without it the hub opens in Edge.",
        "wv2.ask": "Install it now with winget?", "wv2.done": "installed", "wv2.fail": "could not be installed: the hub will open in Edge",
        "data": "Data folder", "data.ok": "{path} (your games, pictures, saves, settings; never sent anywhere)",
        "files": "Your game files", "files.old": "Files of the earlier tools of the project found ({n}):", "files.ask": "Move them into the data folder (one copy of each game)?",
        "files.moved": "moved: {src} -> {dest}", "files.refused": "left where it is: {src} ({why})", "files.none": "nothing to gather",
        "files.state": "{title}: {state}", "st.ok": "ready", "st.missing": "missing {names}", "files.import": "Missing files can be added later in the hub: My files > Import.",
        "shortcuts": "Shortcuts", "shortcuts.ask": "Create the shortcuts DQ HUB on the Desktop and in the Start menu?", "shortcuts.ok": "created: {paths}",
        "shortcuts.fail": "could not be created ({why})", "shortcuts.skip": "not created",
        "done": "The hub is installed. Start it with the shortcut DQ HUB (or launch_hub.bat).", "launch.ask": "Start the hub now?",
        "removed": "Shortcuts removed: {paths}", "nothing": "No shortcut to remove.", "yes": "Y", "no": "N",
        "prepare": "Everything prepared once (a few minutes to half an hour: the hub is quick from its first start)",
        "prep.ports": "Python environments of the ports and the menus of each game", "prep.port": "Port of {game}",
        "prep.patches": "Game files in the patch's languages", "prep.patch": "{game} in {language}",
        "prep.sources": "Texts read for the translator", "prep.pages": "Pages of the hub: fonts, sounds, Bonus",
        "prep.monsters": "Monsters of DQ IV and their actions", "prep.slimes": "Slimes of the loading screens", "prep.checks": "Checks of the translations",
        "prep.battles": "Battles of DQ IV's bestiary", "prep.no_log": "no adventure log of DQ IV yet: each battle is kept the first time its sheet opens",
        "prep.ok": "ready", "prep.skip": "skipped ({why})", "prep.done": "Everything is prepared ({time}).",
    },
    "fr": {
        "title": "DQ HUB : installation du hub", "step": "Étape {i}/{n} : {what}",
        "python": "Python", "python.ok": "Python {v}, avec son propre environnement dans .venv",
        "modules": "Modules du hub", "modules.ok": "installés (pywebview : la fenêtre du hub)", "modules.bad": "non installés (pas d'internet ?) : le hub s'ouvrira dans Edge",
        "window": "Composant de la fenêtre", "wv2.ok": "Microsoft Edge WebView2 {v}", "wv2.missing": "Microsoft Edge WebView2 manque : sans lui, le hub s'ouvre dans Edge.",
        "wv2.ask": "L'installer maintenant avec winget ?", "wv2.done": "installé", "wv2.fail": "n'a pas pu être installé : le hub s'ouvrira dans Edge",
        "data": "Dossier de données", "data.ok": "{path} (vos jeux, visuels, sauvegardes, réglages ; jamais envoyés nulle part)",
        "files": "Vos fichiers de jeu", "files.old": "Fichiers des anciens outils du projet trouvés ({n}) :", "files.ask": "Les déplacer dans le dossier de données (un seul exemplaire de chaque jeu) ?",
        "files.moved": "déplacé : {src} -> {dest}", "files.refused": "laissé à sa place : {src} ({why})", "files.none": "rien à rassembler",
        "files.state": "{title} : {state}", "st.ok": "prêt", "st.missing": "manque {names}", "files.import": "Les fichiers manquants s'ajoutent plus tard dans le hub : Mes fichiers > Importer.",
        "shortcuts": "Raccourcis", "shortcuts.ask": "Créer les raccourcis DQ HUB sur le Bureau et dans le menu Démarrer ?", "shortcuts.ok": "créés : {paths}",
        "shortcuts.fail": "n'ont pas pu être créés ({why})", "shortcuts.skip": "non créés",
        "done": "Le hub est installé. Lancez-le avec le raccourci DQ HUB (ou launch_hub.bat).", "launch.ask": "Lancer le hub maintenant ?",
        "removed": "Raccourcis retirés : {paths}", "nothing": "Aucun raccourci à retirer.", "yes": "O", "no": "N",
        "prepare": "Tout préparer une fois (de quelques minutes à une demi-heure : le hub est rapide dès son premier lancement)",
        "prep.ports": "Environnements Python des portages et menus de chaque jeu", "prep.port": "Portage de {game}",
        "prep.patches": "Fichiers des jeux dans les langues du patch", "prep.patch": "{game} en {language}",
        "prep.sources": "Textes lus pour le traducteur", "prep.pages": "Pages du hub : polices, sons, Bonus",
        "prep.monsters": "Monstres de DQ IV et leurs actions", "prep.slimes": "Gluants des écrans de chargement", "prep.checks": "Vérifications des traductions",
        "prep.battles": "Combats du bestiaire de DQ IV", "prep.no_log": "pas encore de journal d'aventure de DQ IV : chaque combat est gardé la première fois que sa fiche s'ouvre",
        "prep.ok": "prêt", "prep.skip": "passé ({why})", "prep.done": "Tout est prêt ({time}).",
    },
}


def _language():
    try:
        from .library import settings
        code = settings().get("language", "")
        if code:
            return code[:2] if code[:2] in TEXTS else "en"
    except Exception:
        pass
    if os.name == "nt":
        import ctypes
        return "fr" if ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3FF == 0x0C else "en"
    return "fr" if os.environ.get("LANG", "").startswith("fr") else "en"


L = TEXTS[_language()]


def t(key, **kw):
    return L[key].format(**kw)


def ask(question, yes_default, auto):
    if auto:
        return yes_default
    hint = f"[{L['yes']}/{L['no'].lower()}]" if yes_default else f"[{L['yes'].lower()}/{L['no']}]"
    try:
        answer = input(f"   {question} {hint} ").strip().lower()
    except EOFError:
        return yes_default
    return yes_default if not answer else answer[0] in (L["yes"].lower(), "y", "o")


def _powershell(script, env):
    return subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", script], capture_output=True, text=True,
                          env={**os.environ, **env}, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


def _windowless():
    """The Python of the hub without a console (pythonw.exe beside python.exe), else this one."""
    for name in ("pythonw.exe", "python.exe"):
        p = Path(sys.executable).with_name(name)
        if p.is_file():
            return p
    return Path(sys.executable)


_FOLDERS = "@([Environment]::GetFolderPath('Desktop'), [Environment]::GetFolderPath('Programs'))"


def shortcuts():
    """Creates the shortcuts (Desktop, Start menu) that start the hub without a console, in its window (Sylfried,
    2026-12-06; it closes with its window). -> their paths"""
    remove_shortcuts(OLD_SHORTCUTS)
    script = ("$s = New-Object -ComObject WScript.Shell\n"
              f"foreach ($dir in {_FOLDERS}) {{\n"
              f"  $p = Join-Path $dir '{SHORTCUT}'; $l = $s.CreateShortcut($p)\n"
              "  $l.TargetPath = $env:DQ_TARGET; $l.Arguments = '-m hub'; $l.WorkingDirectory = $env:DQ_ROOT\n"
              "  $l.IconLocation = $env:DQ_ICON; $l.Description = 'DQ HUB'; $l.WindowStyle = 1; $l.Save(); Write-Output $p }")
    r = _powershell(script, {"DQ_TARGET": str(_windowless()), "DQ_ROOT": str(ROOT), "DQ_ICON": str(ROOT / "hub" / "web" / "icon.ico")})
    if r.returncode:
        raise OSError((r.stderr or r.stdout).strip().splitlines()[-1] if (r.stderr or r.stdout).strip() else "PowerShell")
    return [x for x in r.stdout.splitlines() if x.strip()]


def refresh_shortcuts():
    """The shortcuts made before 2026-12-06 (python.exe: the hub in a console) made to start it without one (pythonw.exe);
    those the player removed stay removed. -> the paths changed"""
    target = _windowless()
    if target.name.lower() != "pythonw.exe":
        return []
    script = ("$s = New-Object -ComObject WScript.Shell\n"
              f"foreach ($dir in {_FOLDERS}) {{\n"
              f"  $p = Join-Path $dir '{SHORTCUT}'\n"
              "  if (Test-Path $p) { $l = $s.CreateShortcut($p)\n"
              "    if ($l.TargetPath -like '*\\python.exe') { $l.TargetPath = $env:DQ_TARGET; $l.WindowStyle = 1; $l.Save(); Write-Output $p } } }")
    try:
        r = _powershell(script, {"DQ_TARGET": str(target)})
    except OSError:
        return []
    return [x for x in r.stdout.splitlines() if x.strip()]


def remove_shortcuts(names=(SHORTCUT,) + OLD_SHORTCUTS):
    script = (f"foreach ($dir in {_FOLDERS}) {{ foreach ($n in @({', '.join(repr(n) for n in names)})) {{ $p = Join-Path $dir $n; "
              "if (Test-Path $p) { Remove-Item $p; Write-Output $p } } }")
    r = _powershell(script, {})
    return [x for x in r.stdout.splitlines() if x.strip()]


def install(auto=False):
    from . import library
    from translation import sources
    n = 7
    print("\n " + t("title") + "\n " + "-" * len(t("title")))

    print("\n " + t("step", i=1, n=n, what=t("python")))
    print("   " + t("python.ok", v=sys.version.split()[0]))

    print("\n " + t("step", i=2, n=n, what=t("modules")))
    r = subprocess.run([sys.executable, "-m", "pip", "install", "--disable-pip-version-check", "-q", "-r", str(ROOT / "hub" / "requirements.txt")])
    print("   " + t("modules.ok" if r.returncode == 0 else "modules.bad"))
    if r.returncode == 0 and sys.prefix != sys.base_prefix:      # (launch_hub.bat then knows the modules are there)
        (Path(sys.prefix) / "hub_modules_ok.txt").write_bytes((ROOT / "hub" / "requirements.txt").read_bytes())   # (launch_hub.bat: installed again when the list changes)

    print("\n " + t("step", i=3, n=n, what=t("window")))
    v = library._webview2()
    if v:
        print("   " + t("wv2.ok", v=v))
    else:
        print("   " + t("wv2.missing"))
        if shutil.which("winget") and ask(t("wv2.ask"), True, auto):
            r = subprocess.run(["winget", "install", "-e", "--id", "Microsoft.EdgeWebView2Runtime", "--accept-package-agreements", "--accept-source-agreements"])
            print("   " + t("wv2.done" if r.returncode == 0 else "wv2.fail"))

    print("\n " + t("step", i=4, n=n, what=t("data")))
    (sources.DATA / "settings").mkdir(parents=True, exist_ok=True)
    print("   " + t("data.ok", path=sources.DATA))

    print("\n " + t("step", i=5, n=n, what=t("files")))
    library.split_famicom()                                       # (the Famicom's games: their own folders, 2026-11-29)
    old = library.old_files()
    if old:
        print("   " + t("files.old", n=len(old)))
        for src, platform, game in old:
            print(f"     {src.relative_to(ROOT)} -> data/games/{platform}/{game}")
        if ask(t("files.ask"), True, auto):
            for src, dest in library.gather(move=True):
                if dest.startswith("refused: "):
                    print("   " + t("files.refused", src=Path(src).relative_to(ROOT), why=dest[9:]))
                else:
                    print("   " + t("files.moved", src=Path(src).relative_to(ROOT), dest=Path(dest).relative_to(ROOT)))
    else:
        print("   " + t("files.none"))
    for p in library.catalog()["platforms"]:
        for g in p["games"]:
            if g.get("port") or g.get("reference_for"):
                main = library.sources.main_version(p["id"], g["id"])
                missing = [m for f in library.files(p["id"], g["id"]) if f["version"] in ("", main) for m in (f["missing"] or ([] if f["found"] else [f["kind"].upper()]))]
                state = t("st.ok") if not missing else t("st.missing", names=", ".join(missing))
                print("   " + t("files.state", title=f"{g['title']} ({p['name']})", state=state))
    print("   " + t("files.import"))

    print("\n " + t("step", i=6, n=n, what=t("prepare")))
    from . import prepare, system_language
    if not library.settings().get("language"):                  # (the hub's language settled now, as it would choose it: what is made in it is ready, 2026-12-18)
        library.set_settings(language=system_language())
    prepare.prepare()

    print("\n " + t("step", i=7, n=n, what=t("shortcuts")))
    if os.name == "nt" and ask(t("shortcuts.ask"), True, auto):
        try:
            print("   " + t("shortcuts.ok", paths=", ".join(shortcuts())))
        except OSError as e:
            print("   " + t("shortcuts.fail", why=e))
    else:
        print("   " + t("shortcuts.skip"))

    print("\n " + t("done"))
    if ask(t("launch.ask"), True, auto):
        subprocess.Popen([str(_windowless()), "-m", "hub"], cwd=str(ROOT))       # (without a console: its window)
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(prog="python -m hub.install")
    ap.add_argument("--yes", action="store_true", help="no questions: the default answers")
    ap.add_argument("--uninstall", action="store_true", help="remove the shortcuts")
    a = ap.parse_args(argv)
    if a.uninstall:
        removed = remove_shortcuts() if os.name == "nt" else []
        print(t("removed", paths=", ".join(removed)) if removed else t("nothing"))
        return 0
    return install(a.yes)


if __name__ == "__main__":
    sys.exit(main())
