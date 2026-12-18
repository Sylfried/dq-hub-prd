"""The hub's library: the games of the catalogue (games/catalog.json), the player's files for each one (found, checked,
imported under the right name), their pictures, saves and language packs, and the hub's settings.

Everything the player owns is in data/ (README.txt in each folder); the hub only reads it, and writes there when the
player imports a file, changes a setting or makes a patch.
"""
import copy, json, os, re, shutil, subprocess, sys, time, zipfile
from pathlib import Path

from translation import sources
from translation.pack import PACKS, Pack, fields, translates

ROOT = sources.ROOT
PORTS = {"dq456-portage": ROOT / "projects" / "dq456-portage", "dw-nes-portage": ROOT / "projects" / "dw-nes-portage"}
PATCHES = ROOT / "projects" / "dq456-translate" / "src" / "patches"
IMAGES = (".png", ".jpg", ".jpeg", ".jfif", ".webp", ".gif", ".bmp", ".avif", ".svg")     # the page shows them as they are (other pictures: hub/media.py)
ART = ("net", "cover", "logo", "icon")             # net: the whole box laid flat, as the README.txt of each game's artwork folder says
VIDEOS = (".mp4", ".m4v", ".webm")                  # the page plays them as they are (other videos: made MP4, hub/media.py)
APKS = ("base.apk", "split_config.arm64_v8a.apk", "split_UnityDataAssetPack.apk")
# what a game's files are called by platform (the section of its sheet): a ROM, a disc image, the APK files of a phone game
FILE_KIND = {"famicom": "rom", "nes": "rom", "msx": "rom", "msx2": "rom", "snes": "rom", "gb": "rom", "gba": "rom", "ds": "rom",
             "3ds": "rom", "ps1": "disc", "ps2": "disc", "psp": "disc", "wii": "disc", "ps3": "disc", "ps4": "package",
             "vita": "package", "switch": "game", "mobile": "apk"}    # the other platforms (PC, PS5, Xbox, Switch 2): nothing to import
ROMANS = re.compile(r"\b(XI|X|IX|VIII|VII|VI|V|IV|III|II|I)\b")


def data():
    return sources.DATA


def catalog():
    return sources.catalog()


def _mark(title):
    """What the cover shows without a picture: the game's number (I, V, I·II), or its initials."""
    if "&" in title:
        parts = [m.group(1) for m in ROMANS.finditer(title)]
        if len(parts) >= 2:
            return "·".join(parts[:2])
    for word in reversed(re.findall(r"[\w:]+", title)):
        if ROMANS.fullmatch(word):
            return word
    if title.strip() in ("Dragon Warrior", "Dragon Quest"):
        return "I"
    if "Monsters" in title:
        m = re.search(r"(\d)$", title)
        return "M" + (m.group(1) if m else "")
    if "Slime" in title:
        return "S"
    m = re.search(r"Builders (\d)", title)
    if m:
        return "B" + m.group(1)
    words = [w for w in re.findall(r"[A-Za-z]+", title) if w not in ("Dragon", "Quest", "Warrior")]
    return (words[-1][0] if words else "?").upper()


def _patch_version(n):
    m = re.search(r'^PATCH_VERSION = "([^"]+)"', (PATCHES / f"DQ{n}" / "build_patch.py").read_text("utf-8"), re.M)
    return m.group(1) if m else ""


# --- the player's files ---
def game_dir(platform, game):
    return data() / "games" / platform / game


def files(platform, game):
    """The files of a game, version by version: [{version, title, region, original, kind, extensions, found: [names],
    missing: [names]}]. A phone game's APK files have their usual names; the others keep the names they were given."""
    kind = FILE_KIND.get(platform)
    if not kind:
        return []
    if platform == "mobile":
        folder = game_dir(platform, game)
        return [{"version": "", "title": "", "region": "", "original": False, "kind": kind, "extensions": [".apk"],
                 "found": [f for f in APKS if (folder / f).is_file()], "missing": [f for f in APKS if not (folder / f).is_file()]}]
    have = sources.game_files(platform, game)
    return [{"version": v["id"], "title": v["title"], "region": v["region"], "original": v["original"], "kind": kind,
             "extensions": list(sources.GAME_EXTS.get(platform, ())), "found": have.get(v["id"], []), "missing": []}
            for v in sources.versions(platform, game)]


def has_files(platform, game, version=None):
    """The files of a version (the main one by default) are all there."""
    if platform == "mobile":
        return all((game_dir(platform, game) / f).is_file() for f in APKS)
    if platform not in sources.GAME_EXTS:
        return False
    return sources.game_file(platform, game, version) is not None


def _zip_names(path):
    try:
        with zipfile.ZipFile(path) as z:
            return z.namelist()
    except (zipfile.BadZipFile, OSError):
        return None


def check_file(platform, game, path):
    """(kind, name to give it) for a file the player gives for this game, or ValueError with the reason. Only the APK
    files of a phone game take their usual names; the others keep theirs."""
    path = Path(path)
    ext = path.suffix.lower()
    if not path.is_file():
        raise ValueError(f"{path}: not a file")
    if platform == "mobile":
        if ext != ".apk":
            raise ValueError("an APK file (.apk) is expected")
        names = _zip_names(path)
        if names is None:
            raise ValueError(f"{path.name}: not an APK file")
        if any(re.fullmatch(r"assets/dq\d_patch_fr(-fr)?\.txt", n) for n in names):
            raise ValueError(f"{path.name}: this APK is already patched; give the original one (the game as published)")
        n = game.replace("dq", "")
        if any(x.startswith("assets/msg/") or x.startswith("assets/bin/Data/") for x in names) and "AndroidManifest.xml" in names and "classes.dex" not in names:
            slot = "split_UnityDataAssetPack"
        elif any(x.startswith("lib/arm64-v8a/") for x in names) and "classes.dex" not in names:
            if game in ("dq4", "dq5", "dq6") and not any(x.startswith(f"lib/arm64-v8a/libdq{n}core") for x in names):
                raise ValueError(f"{path.name}: the libraries of another game")
            slot = "split_config.arm64_v8a"
        elif "classes.dex" in names:
            slot = "base"
        else:
            raise ValueError(f"{path.name}: an APK file of the game is expected (base, split_config.arm64_v8a or split_UnityDataAssetPack)")
        return slot, slot + ".apk"
    exts = sources.GAME_EXTS.get(platform, ())
    if platform == "ps1" and ext == ".bin":                      # the tracks of a .cue keep their names
        return "bin", path.name
    if ext not in exts:
        raise ValueError(f"{path.name}: expected " + (", ".join(exts) if exts else "nothing to copy for this platform"))
    if ext == ".zip":
        inner = _zip_names(path)
        want = tuple(e for e in exts if e != ".zip")
        if inner is None or not any(x.lower().endswith(want) for x in inner):
            raise ValueError(f"{path.name}: the zip holds no {' / '.join(want)} file")
    if platform in ("famicom", "nes") and ext == ".nes":
        with open(path, "rb") as f:
            if f.read(4) != b"NES\x1a":
                raise ValueError(f"{path.name}: not an iNES ROM")
    if f"{platform}/{game}" in ("famicom/dq1", "nes/dq1"):         # (the two games the port plays: each its own ROM)
        version = _dw_version(path)
        if version and version.startswith("Dragon Quest") != (platform == "famicom"):
            raise ValueError(f"{path.name}: {version}, the " + ("NES" if platform == "famicom" else "Famicom") + "'s game")
    if platform == "ds":
        code = sources._ds_code(path)
        if game in ("dq4", "dq5", "dq6") and sources.DS_CODES.get(code) != int(game[2:]):
            raise ValueError(f"{path.name}: not the European DS ROM of this game (game code {code or '?'})")
    return FILE_KIND[platform], path.name


def _dw_version(path):
    """The version of a ROM of Dragon Warrior / Dragon Quest the port knows (its rom.KNOWN), or None."""
    sources.dw_port()
    from dw_pc import rom
    try:
        version = rom.load(path).version
    except (OSError, ValueError):
        return None
    return None if version == "unknown" else version


def _set_version(platform, game, name, version):
    """Notes in versions.json which version a file is (games with several versions only)."""
    if len(sources.versions(platform, game)) < 2:
        return
    known = {k: v for k, v in sources.version_of_files(platform, game).items() if (game_dir(platform, game) / k).is_file() or k == name}
    known[name] = version
    path = game_dir(platform, game) / sources.VERSIONS_FILE
    path.write_text(json.dumps(known, ensure_ascii=False, indent=1) + "\n", "utf-8")


def import_files(platform, game, paths, version=None):
    """Copies the player's files into data/games/<platform>/<game>/ after checking them: a ROM or disc keeps its name and
    replaces the file of the same version (the main one by default); the files given stay where they are.
    -> {"imported": [names], "refused": [reasons]}"""
    out = {"imported": [], "refused": []}
    version = sources.main_version(platform, game) if version is None else version
    folder = game_dir(platform, game)
    for p in paths:
        try:
            kind, name = check_file(platform, game, p)
        except ValueError as e:
            out["refused"].append(str(e))
            continue
        folder.mkdir(parents=True, exist_ok=True)
        if platform != "mobile" and kind != "bin":                # one file per version: the one it replaces goes
            for old in sources.game_files(platform, game).get(version, []):
                if old != name:
                    (folder / old).unlink()
        tmp = folder / (name + ".tmp")
        shutil.copyfile(p, tmp)
        tmp.replace(folder / name)
        if platform != "mobile":
            _set_version(platform, game, name, version)
        out["imported"].append(name)
    return out


# --- files given without saying which game they are: recognised by what is in them ---
GIVEN = (".apk", ".nes", ".nds", ".zip")


def recognise(path):
    """(platform, game) of a file of a game the hub plays, or of a DS ROM the translations read; None for another one."""
    from .phone import PACKAGES
    ext = Path(path).suffix.lower()
    if ext == ".apk":                                            # (its package, named in its manifest)
        try:
            with zipfile.ZipFile(path) as z:
                manifest = z.read("AndroidManifest.xml")
        except (zipfile.BadZipFile, KeyError, OSError):
            return None
        return next((("mobile", f"dq{n}") for n, name in PACKAGES.items() if name.encode() in manifest or name.encode("utf-16-le") in manifest), None)
    inner = [n.lower() for n in _zip_names(path) or []] if ext == ".zip" else [str(path).lower()]
    if any(n.endswith(".nes") for n in inner):
        version = _dw_version(path)
        return version and ("famicom" if version.startswith("Dragon Quest") else "nes", "dq1")
    if any(n.endswith(".nds") for n in inner):
        n = sources.DS_CODES.get(sources._ds_code(Path(path)))
        return n and ("ds", f"dq{n}")
    return None


def add_files(job, paths=None):
    """Files, or folders looked into, each put with the game it belongs to; without paths, those the page was given (dropped(), then
    removed). -> {added: [{name, game}], refused: [reasons], unknown: how many files of these kinds belong to none of these games}"""
    drop = dropped()
    found = [f for p in map(Path, paths if paths is not None else [drop]) for f in (sorted(x for x in p.rglob("*") if x.is_file()) if p.is_dir() else [p]) if f.suffix.lower() in GIVEN]
    out = {"added": [], "refused": [], "unknown": 0}
    try:
        for i, f in enumerate(found):
            job.progress(i / len(found), f.name)
            if data().resolve() in f.resolve().parents and drop not in f.resolve().parents:      # (the hub's own folder: those it has already)
                continue
            game = recognise(f)
            if not game:
                out["unknown"] += 1
                continue
            r = import_files(*game, [f])
            out["added"] += [{"name": n, "game": "/".join(game)} for n in r["imported"]]
            out["refused"] += r["refused"]
    finally:
        if paths is None:
            shutil.rmtree(drop, ignore_errors=True)
    return out


def dropped():
    """The folder of the files the page is given, until they are with their game (hub/server.py /api/drop)."""
    return (data() / "cache" / "dropped").resolve()


def videos(platform, game):
    """The gameplay videos the player gave for a game (data/artwork/<platform>/<game>/videos)."""
    folder = data() / "artwork" / platform / game / "videos"
    return sorted(f.name for f in folder.iterdir() if f.suffix.lower() in VIDEOS) if folder.is_dir() else []


def screens(platform, game):
    """The game's screenshots (data/artwork/<platform>/<game>/screens): the sheet's carousel shows them after its videos."""
    folder = data() / "artwork" / platform / game / "screens"
    return sorted(f.name for f in folder.iterdir() if f.suffix.lower() in IMAGES) if folder.is_dir() else []


def import_videos(platform, game, paths):
    from . import media
    folder = data() / "artwork" / platform / game / "videos"
    folder.mkdir(parents=True, exist_ok=True)
    for path in map(Path, paths):
        if path.suffix.lower() not in media.VIDEO_IN:
            raise ValueError(f"{path.name}: a video is expected (MP4, WebM, AVI, MKV, MOV, WMV...)")
        media.settle(path, folder, path.stem, video=True)
    return videos(platform, game)


def import_screens(platform, game, paths):
    from . import media
    folder = data() / "artwork" / platform / game / "screens"
    for path in map(Path, paths):
        media.settle(path, folder, path.stem, video=False)
    return screens(platform, game)


def _art_tags(platform, game):
    """The tags a game's pictures can have: none (the game's), a version's id (cover.ja), a language's code (cover.fr-fr)."""
    ids = [v["id"] for v in sources.versions(platform, game) if v["id"]] if platform in sources.GAME_EXTS or platform == "mobile" else []
    return [""] + ids + [lang["code"] for lang in sources.languages()]


def artwork(platform, game):
    """{kind: file name} of the pictures the player gave for a game; a version's own ones as kind.version (cover.ja), a
    language's own ones as kind.language (cover.fr-fr: the box of its country)."""
    folder = data() / "artwork" / platform / game
    out = {}
    if not folder.is_dir():
        return out
    names, tags = {f.name for f in folder.iterdir()}, _art_tags(platform, game)
    for kind in ART:
        for tag in tags:
            for ext in IMAGES:
                name = kind + ("." + tag if tag else "") + ext
                if name in names:
                    out[kind + ("." + tag if tag else "")] = name
                    break
    return out


def import_artwork(platform, game, kind, path):
    path = Path(path)
    base, _, tag = kind.partition(".")
    if base not in ART or tag not in _art_tags(platform, game):
        raise ValueError(f"unknown picture {kind}")
    from . import media
    if path.suffix.lower() not in media.PICTURE_IN:
        raise ValueError(f"{path.name}: a picture is expected (PNG, JPG, WebP, GIF, BMP, AVIF, TIFF)")
    folder = data() / "artwork" / platform / game
    folder.mkdir(parents=True, exist_ok=True)
    for ext in IMAGES:
        (folder / (kind + ext)).unlink(missing_ok=True)
    media.settle(path, folder, kind, video=False)
    return artwork(platform, game)


def delete_artwork(platform, game, kind):
    """Deletes a picture the player gave for a game (kind: net, cover, logo, icon, or kind.version, kind.language) from its
    folder."""
    base, _, tag = kind.partition(".")
    if base not in ART or tag not in _art_tags(platform, game):
        raise ValueError(f"unknown picture {kind}")
    folder = data() / "artwork" / platform / game
    for ext in IMAGES:
        (folder / (kind + ext)).unlink(missing_ok=True)
    return artwork(platform, game)


def platform_logo(platform):
    for ext in IMAGES:
        if (data() / "artwork" / "platforms" / (platform + ext)).is_file():
            return platform + ext
    return None


# --- what the hub can do with a game ---
def game_info(platform, game):
    """Everything the library and the game page show about a game."""
    p = next(x for x in catalog()["platforms"] if x["id"] == platform)
    g = next(x for x in p["games"] if x["id"] == game)
    key = f"{platform}/{game}"
    port = g.get("port")
    provided = has_files(platform, game)
    info = {"platform": platform, "platform_name": p["name"], "importable": platform in FILE_KIND, "id": game, "key": key, "title": g["title"], "mark": g.get("mark") or _mark(g["title"]),
            "files": files(platform, game), "provided": provided, "folder": str(game_dir(platform, game)), "artwork": artwork(platform, game), "art_folder": str(data() / "artwork" / platform / game),
            "video_folder": str(data() / "artwork" / platform / game / "videos"), "port": port,
            "reference_for": g.get("reference_for"), "translation": bool(g.get("translation")), "released": g.get("released", ""),
            "subtitle": g.get("subtitle", ""), "region": g.get("region", ""), "description": g.get("description", game),
            "box": g.get("box") or p.get("box"), "edge": g.get("edge") or p.get("edge"), "material": p.get("material"), "scripts": (g.get("translation") or {}).get("scripts", []), "videos": videos(platform, game),
            "screens": screens(platform, game), "screen_folder": str(data() / "artwork" / platform / game / "screens")}
    if port:
        info["status"] = "playable" if provided else "files"
    elif g.get("reference_for"):
        info["status"] = "source"
    else:
        info["status"] = "soon"
    native = {lang["code"]: lang["native"] for lang in sources.languages()}
    vs = sources.versions(platform, game)
    info["versions"] = [{**v, "box": v.get("box") or g.get("box") or p.get("box"), "port": bool(port) and v.get("port", True),
                         "provided": has_files(platform, game, v["id"] if len(vs) > 1 else None)} for v in vs]
    main = sources.main_version(platform, game)
    # the languages of the game: those of its versions (as published), then those of its packs (on the main version); with
    # one version, its first language is the original one, the others are official versions (the mobile games' Japanese...)
    langs = [{"code": c, "name": native.get(c, c), "kind": "version", "version": v["id"],
              "original": v.get("original") or (len(vs) == 1 and c == v.get("original_language", v["languages"][0]))}
             for v in sorted(vs, key=lambda v: not v.get("original")) for c in v["languages"]]
    packs = []
    if g.get("translation"):
        folder = PACKS / key
        for f in sorted(folder.glob("*.json")) if folder.exists() else []:
            packs.append(pack_stats(f))
    info["packs"] = packs
    have = {x["code"] for x in langs}
    if platform == "mobile" and game in ("dq4", "dq5", "dq6"):
        info["patch_version"] = _patch_version(int(game[2:]))
        from . import games
        st = games.status(key)
        info["rom"] = st["rom"]
        for c in st["patch_languages"]:
            if c not in have:
                langs.append({"code": c, "name": native.get(c, c), "kind": "patch", "version": main, "patch": info["patch_version"]})
    elif platform == "nes" and game == "dq1":
        rom = sources.nes_rom()
        info["rom_patch"] = {}                              # (Patch the ROM: the name the save dialog proposes, per language)
        for pk in packs:
            if pk["language"] not in have:
                langs.append({"code": pk["language"], "name": native.get(pk["language"], pk["language"]), "kind": "port", "version": main})
                if rom and not pk.get("received"):
                    info["rom_patch"][pk["language"]] = f"{rom.stem} ({file_code(pk['language'])}){rom.suffix}"
    done = {pk["language"]: pk["percent"] for pk in packs if not pk.get("received")}
    for lang in langs:
        lang["percent"] = None if lang["kind"] == "version" else done.get(lang["code"])
    info["languages"] = langs
    info["main_version"] = main
    info["saves"] = saves(platform, game) if port else None
    info["exports"] = [e for e in exports() if e["game"] == key]
    return info


def file_code(code):
    """A language in a file's name ("Dragon Warrior (USA) (FR).zip"): its language part, or its whole code
    when another language of the list has the same language part and the region is not the language's own (FR-CA, PT-BR)."""
    lang, _, region = code.partition("-")
    others = [c["code"] for c in sources.languages() if c["code"] != code and c["code"].partition("-")[0] == lang]
    return (lang if region == lang or not others else code).upper()


def library():
    """The platforms of the catalogue, each with its games (as the library shows them)."""
    out = []
    for p in catalog()["platforms"]:
        out.append({"id": p["id"], "name": p["name"], "short": p.get("short") or p["name"], "group": p.get("group", "other"), "logo": platform_logo(p["id"]), "box": p.get("box"), "edge": p.get("edge"), "material": p.get("material"),
                    "games": [_brief(p, g) for g in p["games"]]})
    return {"platforms": out, "settings": settings()}


def exports():
    """[{game, language, folder, files, date}] of the patched files made for another device (data/exports)."""
    out = []
    root = data() / "exports"
    for stamp in sorted(root.glob("*/*/*/made_from.json")) if root.is_dir() else []:
        folder = stamp.parent
        out.append({"game": f"{folder.parent.parent.name}/{folder.parent.name}", "language": folder.name, "folder": str(folder),
                    "files": sorted(f.name for f in folder.glob("*.apk")),
                    "date": time.strftime("%Y-%m-%d %H:%M", time.localtime(stamp.stat().st_mtime))})
    return out


def _brief(p, g):
    provided = has_files(p["id"], g["id"])
    vs = sources.versions(p["id"], g["id"])
    status = ("playable" if provided else "files") if g.get("port") else ("source" if g.get("reference_for") else "soon")
    return {"id": g["id"], "key": f"{p['id']}/{g['id']}", "title": g["title"], "mark": g.get("mark") or _mark(g["title"]),
            "series": g.get("description", g["id"]), "edition": g.get("edition", ""),
            "status": status, "provided": provided, "importable": p["id"] in FILE_KIND, "artwork": artwork(p["id"], g["id"]), "port": g.get("port"),
            "translation": bool(g.get("translation")), "released": g.get("released", ""), "subtitle": g.get("subtitle", ""),
            "region": g.get("region", ""), "box": g.get("box") or p.get("box"), "edge": g.get("edge") or p.get("edge"),
            "theme": g.get("theme") or p.get("theme") or "",
            "versions": [{"id": v["id"], "title": v["title"], "subtitle": v.get("subtitle", ""), "languages": v["languages"], "original": v.get("original", False),
                          "box": v.get("box") or g.get("box") or p.get("box")} for v in vs] if len(vs) > 1 else []}


# --- saves ---
def saves(platform, game):
    """{folder, files: [{name, size, date}], savestates} where the port of the game keeps its saves today."""
    if platform == "mobile":
        folder = PORTS["dq456-portage"] / "data" / "saves" / game
        names = [f for f in sorted(folder.glob("data*.dat"))] if folder.is_dir() else []
        states = folder / "savestates"
    elif f"{platform}/{game}" in ("nes/dq1", "famicom/dq1"):         # (the same port: each ROM its own files)
        rom = sources.nes_rom() if platform == "nes" else sources.famicom_rom()
        folder = PORTS["dw-nes-portage"] / "data" / "saves"
        names = [folder / (rom.stem + ".sav")] if rom and (folder / (rom.stem + ".sav")).is_file() else []
        states = PORTS["dw-nes-portage"] / "data" / "savestates" / (rom.stem if rom else "-")
    else:
        return None
    count = sum(1 for _ in states.rglob("*") if _.is_file()) if states.is_dir() else 0
    return {"folder": str(folder), "files": [{"name": f.name, "size": f.stat().st_size,
                                             "date": time.strftime("%Y-%m-%d %H:%M", time.localtime(f.stat().st_mtime))} for f in names],
            "savestates": count, "savestates_folder": str(states)}


def save_files(platform, game, mode=None):
    """The game's own save files kept by its port, in the format the game writes them (the 8 KB battery RAM of the
    cartridge, the phone's adventure logs), of one game mode (progress.MODES: the one the Play tab has
    chosen, by default): [(path, name in a zip)]."""
    from . import progress
    mode = mode or (progress.play_options(platform, game) or {}).get("key", "enhanced")
    if mode not in progress.MODES:
        raise ValueError(f"{mode}: not a game mode")
    if platform == "mobile":
        folder = progress._dq456_saves(game, mode)
        found = sorted(folder.glob("data*.dat")) if folder.is_dir() else []
    elif platform == "nes" and game == "dq1":
        rom = sources.nes_rom()
        found = [sav for sav in ([progress._battery_file(rom.stem, mode)] if rom else []) if sav.is_file()]
    else:
        found = []
    return [(path, path.name) for path in found]


def export_saves(platform, game, dest, mode=None):
    """A zip of the game's own save files (save_files), at dest."""
    found = save_files(platform, game, mode)
    if not found:
        raise FileNotFoundError("no save of this game yet")
    dest = Path(dest)
    with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED) as z:
        for path, name in found:
            z.write(path, name)
    return {"file": str(dest), "files": [n for _, n in found]}


# --- language packs ---
_stats = {}                                                     # (a pack counted once, until it or its game's texts change)


def pack_stats(path):
    path = Path(path)
    now = (sources.stamp(path), sources.stamp(sources.cache_path(f"{path.parent.parent.name}/{path.parent.name}")))
    if _stats.get(path, (None,))[0] != now:
        _stats[path] = (now, _pack_stats(path))
    return copy.deepcopy(_stats[path][1])


def _pack_stats(path):
    p = Pack.load(path)
    count = {"total": len(p.texts), "official": 0, "corrected": 0, "own": 0, "none": 0, "empty": 0}
    known = p.game in sources.translatable()
    empty = sources.empty_keys(p.game) if known else set()
    silent = sources.silent_official(p.game, p.language) if known else set()
    for k, e in p.texts.items():
        f = fields(e)
        if k in empty:                                      # the game's text says nothing: translated whatever is there
            count["empty"] += 1
        elif not translates(e, k, silent):                  # nothing, a proposal, a text that says nothing
            count["none"] += 1
        elif "official" in f:
            count["corrected" if f.get("edits") else "official"] += 1
        else:
            count["own"] += 1
    return {"game": p.game, "language": p.language, "path": str(Path(path)), "count": count,
            "percent": int(100 * (count["total"] - count["none"]) / max(1, count["total"])),
            "received": PACKS not in Path(path).resolve().parents}


def packs():
    out = []
    for folder in (PACKS, data() / "language-packs"):
        for f in sorted(folder.rglob("*.json")) if folder.exists() else []:
            try:
                out.append(pack_stats(f))
            except (ValueError, KeyError, json.JSONDecodeError) as e:
                out.append({"path": str(f), "error": str(e), "received": True})
    return out


def ui_texts(code):
    """{key: text} of the hub's interface in a language (translation/packs/hub/ui/<code>.json), English where it has none."""
    en = Pack.load(PACKS / "hub" / "ui" / "en-us.json").texts
    path = PACKS / "hub" / "ui" / f"{code}.json"
    mine = Pack.load(path).texts if path.exists() else {}
    return {k: fields(mine.get(k)).get("text") or v for k, v in en.items()}


def set_ui_source_text(key, text):
    """The hub's English text `key` (the source of its packs) becomes `text` (the edit mode; the other languages: the
    workshop's change, hub/server.py)."""
    path = PACKS / "hub" / "ui" / "en-us.json"
    pack = Pack.load(path)
    if key not in pack.texts:
        raise KeyError(key)
    if not text.strip():
        raise ValueError("an English text is never empty")
    note_ui_change("en-us", key, fields(pack.texts[key]).get("text", ""), text)
    pack.texts[key] = text
    pack.save(path)
    return text


# --- the player's own changes to the hub's texts: each one noted in data/settings/hub-texts.json with
# the official text it replaced, so that an update of the hub keeps them: they become its official texts, then the file
# is emptied (take_ui_changes) ---
def _ui_changes_path():
    return data() / "settings" / "hub-texts.json"


def ui_changes(path=None):
    """{language: {key: {official, text, date}}} of the player's changes not yet taken into the hub."""
    try:
        return json.loads(Path(path or _ui_changes_path()).read_text("utf-8")).get("changes", {})
    except (OSError, ValueError, AttributeError):
        return {}


def _write_ui_changes(changes, path=None):
    path = Path(path or _ui_changes_path())
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"about": "The hub's texts changed by the player since the last update of the hub: the update "
                                         "takes them as its official texts, then empties this list.", "changes": changes},
                               ensure_ascii=False, indent=1), "utf-8")


def note_ui_change(language, key, before, text):
    """A text of the hub changed by the player: noted with the official text it replaced (the first one); dropped when it
    is that text again."""
    changes = ui_changes()
    mine = changes.setdefault(language, {})
    official = mine.get(key, {}).get("official", before or "")
    if text == official:
        mine.pop(key, None)
    else:
        mine[key] = {"official": official, "text": text, "date": time.strftime("%Y-%m-%d")}
    if not mine:
        changes.pop(language)
    _write_ui_changes(changes)


def take_ui_changes(path):
    """The changes of a hub-texts.json (the player's, copied here) written into the hub's packs as their official texts.
    -> how many"""
    n = 0
    for language, mine in ui_changes(path).items():
        pack_file = PACKS / "hub" / "ui" / f"{language}.json"
        pack = Pack.load(pack_file)
        for key, c in mine.items():
            if key in pack.texts or language != "en-us":
                pack.texts[key] = c["text"]
                n += 1
        pack.save(pack_file)
    return n


def ui_languages():
    """[{code, name, percent}] of the hub's interface languages."""
    from translation.sources import languages
    names = {x["code"]: x["native"] for x in languages()}
    out = []
    for f in sorted((PACKS / "hub" / "ui").glob("*.json")):
        out.append({"code": f.stem, "name": names.get(f.stem, f.stem), "percent": pack_stats(f)["percent"]})
    return out


def import_pack(path):
    """A pack received from another player: checked, then copied to data/language-packs/<platform>/<game>/<code>.json."""
    p = Pack.load(path)
    problems = p.validate()
    if problems:
        raise ValueError("invalid pack: " + "; ".join(problems[:3]))
    if p.game not in sources.translatable():
        raise ValueError(f"{p.game}: a game the hub does not translate")
    dest = data() / "language-packs" / p.game / f"{p.language}.json"
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(path, dest)
    return pack_stats(dest)


# --- settings ---
# The look: its elements, each a setting of its own, their options and the themes, each a choice of
# every element at once (hub/web/themes.json, read by the page too); "theme": the one chosen last, "defaut" once an element
# is changed ("Custom": "custom", the player's own choices, kept when a theme is chosen).
THEMES = json.loads((Path(__file__).with_name("web") / "themes.json").read_text("utf-8"))
ELEMENTS = THEMES["elements"]
DEFAULTS = {**THEMES["presets"]["defaut"], "scale": "m", "theme": "defaut", "custom": {}, "follow_game": False, "language": "",
            "last_game": "", "view": "list", "game_languages": {}, "video_muted": False,
            "reduce_motion": False, "box_fixed": False, "achievement_cards": True, "contrast": False, "focus_ring": False, "speak": False, "dictation": False, "unlocked": {},
            "media_source": "hub", "media_fallback": True,           # pictures and videos: the source used first, the others after
            "studio_titles": {},                                     # {game: {mode: False}}: the Studio's title screen left out (hub/studio.py)
            "look": 3}
# the look's first defaults (until 2026-12-05): a hub left on them takes the new ones (the "Custom" theme's night and gold)
OLD_LOOK = {"ground": "neutre", "accent": "vermillon"}
# the look until 2026-12-07: a font, the titles' with it (their capitals); a ready-made theme, now its elements
OLD_TITLES = {"barlow": ("barlow", "capitales"), "ibm-plex": ("ibm-plex", "capitales"), "inter": ("inter", "normale"),
              "lexend": ("lexend", "normale"), "lisible": ("lisible", "normale"), "pixel": ("pixel", "normale")}


def _settings_path():
    return data() / "settings" / "hub.json"


def settings():
    try:
        saved = json.loads(_settings_path().read_text("utf-8"))
    except (OSError, ValueError):
        return dict(DEFAULTS)
    s = {**DEFAULTS, **saved}
    s.pop("unlock_all", None)                                   # (every bonus at once, until 2026-11-29: now a tab at a time)
    if saved.get("look", 1) < 2 and all(s.get(k) == v for k, v in OLD_LOOK.items()):    # (saved before 2026-12-05, on the old defaults)
        s.update(ground=DEFAULTS["ground"], accent=DEFAULTS["accent"])
    if saved.get("look", 1) < 3:                                 # (saved before 2026-12-07: the Custom theme's four settings, or a theme)
        own = {k: s[k] for k in ELEMENTS}
        own["title"], own["case"] = OLD_TITLES.get(own["font"], (DEFAULTS["title"], DEFAULTS["case"]))
        s["custom"] = own
        s.update(THEMES["presets"].get(s["theme"]) if s["theme"] != "defaut" and s["theme"] in THEMES["presets"] else own)
    for k in ELEMENTS:                                           # (an option no longer there: the default one)
        if s[k] not in THEMES["options"][k]:
            s[k] = DEFAULTS[k]
    s["look"] = 3
    return s


def set_settings(**changes):
    s = settings()
    s.update({k: v for k, v in changes.items() if k in DEFAULTS and k != "look"})
    _settings_path().parent.mkdir(parents=True, exist_ok=True)
    _settings_path().write_text(json.dumps(s, ensure_ascii=False, indent=1), "utf-8")
    return s


# The look of the hub's own screens while it starts or reloads (hub/__main__.py's window, before its page):
# the theme the page showed last, its colours and font as the page computed them (CSS values, nothing else).
# Its attributes too ("attrs": the theme, or its mode, ground, accent, font): the page's first look (hub/server.py: index.html).
LOOK_KEYS, LOOK_VALUE = ("bg", "page", "size", "text", "accent", "font"), re.compile(r"[#\w\s.,%()'\"/+-]{0,1500}")
LOOK_ATTRS, LOOK_ATTR = ("theme", *ELEMENTS, "light", "pcmode"), re.compile(r"[a-z0-9-]{1,40}")


def set_screen_look(look):
    """Kept in the hub's settings ("screen"), when it changed. -> what is kept"""
    look = look if isinstance(look, dict) else {}
    kept = {k: v for k, v in look.items() if k in LOOK_KEYS and isinstance(v, str) and LOOK_VALUE.fullmatch(v)}
    attrs = look.get("attrs") if isinstance(look.get("attrs"), dict) else {}
    attrs = {k: v for k, v in attrs.items() if k in LOOK_ATTRS and isinstance(v, str) and LOOK_ATTR.fullmatch(v)}
    if attrs:
        kept["attrs"] = attrs
    try:
        saved = json.loads(_settings_path().read_text("utf-8"))
    except (OSError, ValueError):
        saved = {}
    if saved.get("screen") != kept:
        saved["screen"] = kept
        _settings_path().parent.mkdir(parents=True, exist_ok=True)
        _settings_path().write_text(json.dumps(saved, ensure_ascii=False, indent=1), "utf-8")
    return kept


def first_look():
    """The page's first look, before its scripts (its #app's data attributes): the theme it showed last, else the settings'."""
    s = settings()
    attrs = (s.get("screen") or {}).get("attrs") if isinstance(s.get("screen"), dict) else None
    if not isinstance(attrs, dict) or not attrs.get("ground"):              # (none, or kept before 2026-12-07: a theme's name alone)
        mode = pc_mode() if s["mode"] == "systeme" else s["mode"]
        attrs = {"theme": s.get("theme") or "defaut", **{k: s[k] for k in ELEMENTS}, "mode": mode, **({"light": "1"} if mode == "clair" else {}),
                 **({"pcmode": "1"} if s["mode"] == "systeme" else {})}
    return {k: v for k, v in attrs.items() if k in LOOK_ATTRS and isinstance(v, str) and LOOK_ATTR.fullmatch(v)}


def pc_mode():
    """The PC's mode for the look that follows it ("systeme"): Windows' apps' mode, else light."""
    if os.name != "nt":
        return "clair"
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as key:
            return "clair" if winreg.QueryValueEx(key, "AppsUseLightTheme")[0] else "sombre"
    except OSError:
        return "clair"


# --- the system ---
def system():
    from . import __version__
    try:
        import webview                                          # noqa: F401
        window = True
    except Exception:
        window = False
    return {"version": __version__, "python": sys.version.split()[0], "window": window, "webview2": _webview2(), "data": str(data()),
            "root": str(ROOT), "os": sys.platform}


def _webview2():
    """The version of Microsoft Edge WebView2 (the engine of the hub's window), or None."""
    if os.name != "nt":
        return None
    import winreg
    key = r"SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}"
    for hive, path in ((winreg.HKEY_LOCAL_MACHINE, key), (winreg.HKEY_CURRENT_USER, key.replace("WOW6432Node\\", ""))):
        try:
            with winreg.OpenKey(hive, path) as k:
                v = winreg.QueryValueEx(k, "pv")[0]
                if v and v != "0.0.0.0":
                    return v
        except OSError:
            pass
    return None


def open_folder(path):
    """Opens a folder of the hub (data/, a project's data) in the file explorer."""
    p = Path(path).resolve()
    if not (p == ROOT or ROOT in p.parents):
        raise ValueError("only the folders of the hub")
    p.mkdir(parents=True, exist_ok=True)
    if os.name == "nt":
        os.startfile(str(p))
    else:
        subprocess.Popen(["xdg-open", str(p)])
    return str(p)


# --- Windows' own help for the eyes and the hands (a mode for the visually impaired, Windows' dictation) ---
def windows_assist(what):
    """Starts Windows' Narrator ("narrator"), or its voice typing in the text field the hub's page has chosen ("dictation":
    Win+H). False elsewhere than on Windows."""
    if os.name != "nt":
        return False
    if what == "narrator":
        root = Path(os.environ.get("SystemRoot", r"C:\Windows"))
        exe = next((p for p in (root / "System32" / "Narrator.exe", root / "Sysnative" / "Narrator.exe") if p.is_file()), None)
        if not exe:
            raise FileNotFoundError("Narrator.exe")
        os.startfile(str(exe))                       # (ShellExecute: Narrator asks for UI access, which CreateProcess refuses: WinError 740)
        return True
    if what == "dictation":
        import ctypes
        key, LWIN, H, UP = ctypes.windll.user32.keybd_event, 0x5B, 0x48, 0x0002
        key(LWIN, 0, 0, 0); key(H, 0, 0, 0); key(H, 0, UP, 0); key(LWIN, 0, UP, 0)
        return True
    raise ValueError(what)


# The gamepad read by Windows (XInput), for the hub's window: its WebView2 may give the page no gamepad at all
# (the gamepad did nothing in the hub). The page asks while its own Gamepad API has none.
XINPUT_BUTTONS = ((0x1000, 0), (0x2000, 1), (0x4000, 2), (0x8000, 3), (0x0100, 4), (0x0200, 5), (0x0020, 8), (0x0010, 9),
                  (0x0040, 10), (0x0080, 11), (0x0001, 12), (0x0002, 13), (0x0004, 14), (0x0008, 15))     # (bit, the standard mapping's button)
_xinput = []


def pad_state():
    """{buttons: [16 booleans], axes: [lx, ly, rx, ry]} of the first XInput gamepad (the Gamepad API's standard mapping: y
    down), or None (none, or not Windows)."""
    if os.name != "nt":
        return None
    import ctypes

    class State(ctypes.Structure):
        _fields_ = [("packet", ctypes.c_uint32), ("buttons", ctypes.c_uint16), ("lt", ctypes.c_uint8), ("rt", ctypes.c_uint8),
                    ("lx", ctypes.c_int16), ("ly", ctypes.c_int16), ("rx", ctypes.c_int16), ("ry", ctypes.c_int16)]
    if not _xinput:
        for name in ("xinput1_4", "xinput1_3", "xinput9_1_0"):
            try:
                _xinput.append(getattr(ctypes.windll, name).XInputGetState)
                break
            except OSError:
                continue
        else:
            _xinput.append(None)
    if not _xinput[0]:
        return None
    st = State()
    for i in range(4):
        if _xinput[0](i, ctypes.byref(st)) == 0:
            b = [False] * 16
            for bit, n in XINPUT_BUTTONS:
                b[n] = bool(st.buttons & bit)
            b[6], b[7] = st.lt > 30, st.rt > 30
            k = 1 / 32768
            return {"buttons": b, "axes": [st.lx * k, -st.ly * k, st.rx * k, -st.ry * k]}
    return None


# --- gathering the files of earlier layouts ---
def old_files():
    """[(source path, platform, game)] of the player's files that the earlier tools of this project kept elsewhere:
    the APK of DQ456_Tool (projects/dq456-translate/games/DQn/apks), its DS ROMs (roms/), the Dragon Warrior ROM of the
    port (projects/dw-nes-portage/data/rom). Only those whose place in data/games is still empty."""
    out = []
    for n in (4, 5, 6):
        for f in APKS:
            src = ROOT / "projects" / "dq456-translate" / "games" / f"DQ{n}" / "apks" / f
            if src.is_file() and not (game_dir("mobile", f"dq{n}") / f).is_file():
                out.append((src, "mobile", f"dq{n}"))
    roms = ROOT / "projects" / "dq456-translate" / "roms"
    for src in sorted(roms.glob("*")) if roms.is_dir() else []:
        if src.suffix.lower() in (".nds", ".zip"):
            n = sources.DS_CODES.get(sources._ds_code(src))
            if n and not has_files("ds", f"dq{n}"):
                out.append((src, "ds", f"dq{n}"))
    rom_dir = PORTS["dw-nes-portage"] / "data" / "rom"
    for src in sorted(rom_dir.glob("*")) if rom_dir.is_dir() else []:
        if src.suffix.lower() in (".nes", ".zip") and not has_files("nes", "dq1"):
            out.append((src, "nes", "dq1"))
            break
    return out


def split_famicom():
    """Until 2026-11-29 the Famicom's Dragon Quest I-IV were the Japanese versions of the NES games: their files (versions.json
    "ja" in data/games/nes/<game>) and pictures (<kind>.ja.<ext> in data/artwork/nes/<game>) go to the Famicom's games, the
    same names (the pictures without .ja). Run at each start of the hub (nothing to do once done). -> [(source, destination)]"""
    done = []
    for game in ("dq1", "dq2", "dq3", "dq4"):
        known = sources.version_of_files("nes", game)
        left = dict(known)
        for name, version in known.items():
            src, dest = game_dir("nes", game) / name, game_dir("famicom", game) / name
            if version != "ja":
                continue
            if src.is_file() and not dest.exists():
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(src), str(dest))
                done.append((str(src), str(dest)))
            if not src.exists():
                del left[name]
        if left != known:
            path = game_dir("nes", game) / sources.VERSIONS_FILE
            if left:
                path.write_text(json.dumps(left, indent=1, ensure_ascii=False) + "\n", "utf-8")
            else:
                path.unlink(missing_ok=True)
        art = data() / "artwork" / "nes" / game
        for f in sorted(art.glob("*.ja.*")) if art.is_dir() else []:
            dest = data() / "artwork" / "famicom" / game / f.name.replace(".ja.", ".", 1)
            if not dest.exists():
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(f), str(dest))
                done.append((str(f), str(dest)))
    return done


def gather(move=True):
    """Moves (or copies) the files of old_files() into data/games, checked (a ROM keeps its name, the APK files take
    their usual ones). -> [(source, destination or reason)]"""
    done = []
    for src, platform, game in old_files():
        try:
            slot, name = check_file(platform, game, src)
        except ValueError as e:
            done.append((str(src), "refused: " + str(e)))
            continue
        dest = game_dir(platform, game) / name
        if dest.exists():
            continue
        dest.parent.mkdir(parents=True, exist_ok=True)
        if move:
            shutil.move(str(src), str(dest))
        else:
            shutil.copyfile(src, dest)
        done.append((str(src), str(dest)))
    return done
