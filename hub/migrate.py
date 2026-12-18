"""The player's files kept by the ports and the patch tool when they were programs of their own (projects/), brought once into the
hub's data folder, before it starts (hub/__main__.py, hub/install.py). The saves and settings are copied, each copy compared with its original,
and the originals stay where they are; what can be made or downloaded again (caches, programs) is moved. Nothing already in the data folder is replaced."""
import filecmp, json, os, shutil

from translation import sources

OLD = sources.ROOT / "projects"
SKIPPED = ("README.txt",)


def _moves():
    """[(source, destination, moved instead of copied)]: files and folders."""
    port, dw, tool, data = OLD / "dq456-portage" / "data", OLD / "dw-nes-portage" / "data", OLD / "dq456-translate", sources.DATA
    out = [(port / "settings" / "settings.json", data / "settings" / "dq456" / "settings.json", False), (dw / "settings.json", data / "settings" / "dw.json", False)]
    for n in (4, 5, 6):
        saves = data / "saves" / "mobile" / f"dq{n}"
        out += [(port / "saves" / f"dq{n}", saves, False), (port / "cache" / f"dq{n}" / "fr-fr", data / "cache" / "ports" / f"dq{n}", True),
                (tool / "games" / f"DQ{n}" / "saves", saves / "phone", False),
                (port / "settings" / "history", data / "settings" / "dq456" / f"dq{n}" / "history", False)]          # (shared before: each game keeps its adventures')
    rom = sources.famicom_rom()
    for key, suffix in (("nes/dq1", ""), ("famicom/dq1", "-ja")):
        mine = lambda stem: (rom is not None and stem == rom.stem) == (key == "famicom/dq1")          # noqa: E731
        saves = data / "saves" / key
        out += [(f, saves / f.relative_to(dw / "saves"), False) for f in sorted((dw / "saves").rglob("*.sav*")) if mine(f.name.split(".sav")[0])]
        out += [(d, saves / "savestates" / d.name, False) for d in sorted((dw / "savestates").glob("*")) if d.is_dir() and mine(d.name)]
        out += [(dw / f"{name}{suffix}.json", saves / f"{name}.json", False) for name in ("progress", "play_time")]
    return out + [(tool / "dependencies" / name, data / "programs" / name, True) for name in ("platform-tools", "java", "uber-apk-signer.jar")]


def _copy(src, dest):
    if dest.exists():
        return 0
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_name(dest.name + ".part")
    shutil.copy2(src, part)
    if not filecmp.cmp(src, part, shallow=False):
        part.unlink()
        raise OSError(f"{src}: its copy is not the same")
    os.replace(part, dest)
    return 1


def run():
    """-> how many files were copied (0: nothing to bring, or done before). An error stops it: it is done again at the next start."""
    done = sources.DATA / "settings" / "migrated.json"
    if done.is_file() or not OLD.is_dir():
        return 0
    n = 0
    for src, dest, moved in _moves():
        if moved:
            if src.exists() and not dest.exists():
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(src, dest)
            continue
        for f in (sorted(src.rglob("*")) if src.is_dir() else [src]):
            if f.is_file() and f.name not in SKIPPED:
                n += _copy(f, dest / f.relative_to(src) if src.is_dir() else dest)
    done.parent.mkdir(parents=True, exist_ok=True)
    done.write_text(json.dumps({"files": n}), "utf-8")
    return n
