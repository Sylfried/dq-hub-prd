"""Source texts and official references, read from the player's own files into data/cache/translation/ (never in git).

    python -m translation.sources [game ...]      games such as mobile/dq5 or nes/dq1; none: every game the catalogue
                                                  can translate whose files are found

The files are read in data/games/<platform>/<game>/ (their own names; versions.json says which version each one is when a
game has several): one copy of each game, the original one; the hub makes the other languages from it and the language
packs.

A cache file, data/cache/translation/<platform>/<game>.json:
    {"game", "source_language", "files": {...}, "source": {key: text}, "info": {key: {...}},
     "official": {"game": "ds/dq5", "texts": {language code: {key: text}}}}
"""
import collections, functools, json, os, pickle, re, runpy, sys, threading, time, zipfile, zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = Path(os.environ.get("DQ_DATA") or ROOT / "data")       # (DQ_DATA: another one, for the tests)
CACHE = DATA / "cache" / "translation"
CATALOG = ROOT / "games" / "catalog.json"
PATCHES = ROOT / "patches"                              # the DQ IV-VI patch: dq4/, dq5/, dq6/ (build_patch.py, title_art/)
PORTS = ROOT / "ports"                                  # dq456/ (DQ IV, V, VI), dw/ (Dragon Warrior, Dragon Quest)
PLACES = PORTS / "dq456" / "layout" / "text_places.json"        # where DQ IV, V and VI show their menu texts, and the room they have there (tools/dq456/text_rooms.py)
DS_CODES = {"YIVP": 4, "YV5P": 5, "YVIP": 6}               # game codes of the European DS ROMs (header, 0x0C)
DS_FOLDERS = {"en-us": "EN", "fr-fr": "FR", "de-de": "DE", "es-es": "ES", "it-it": "IT"}


def _short(path):                                             # (the data may be elsewhere: DQ_DATA)
    return str(path.relative_to(ROOT) if path.is_relative_to(ROOT) else path)


def stamp(path):
    """What tells a file from the one it was: its place, its date, its size; None for one that is not there."""
    try:
        st = Path(path).stat()
    except OSError:
        return None
    return str(path), st.st_mtime_ns, st.st_size


def code_stamp():
    """When the hub's code (its Python side, its page) or its catalogue last changed (an update while it runs: restart it)."""
    return max((p.stat().st_mtime for p in [*ROOT.glob("hub/*.py"), *ROOT.glob("hub/web/*"), *ROOT.glob("translation/*.py"), CATALOG] if p.is_file()), default=0)


@functools.lru_cache(maxsize=None)
def code_mark(*patterns):
    """What tells the code of some files from what it was: its content (an update that does not touch it makes nothing again)."""
    return zlib.crc32(b"".join(p.read_bytes() for pattern in patterns for p in sorted(ROOT.glob(pattern))))


JUDGES = "translation/*.py", "patches/dq*/build_patch.py", "ports/dq456/layout/text_places.json"    # (what reads the texts and tells their state)


def texts_stamp(game):
    """What the state of a game's texts follows: its texts as read from the player's files, those its port adds, the code that judges them."""
    return [code_mark(*JUDGES), stamp(cache_path(game)), stamp(port_file(game) or CATALOG)]


_games = [0.0, ""]


def games_stamp():
    """The games' files as they are (data/games/<platform>/<game>/*): what the pictures and sounds the hub draws from them follow.
    Read again at most every few seconds: a gallery asks for it with each of its pictures, and reading every game's folder took
    about a tenth of a second each time."""
    now = time.monotonic()
    if now - _games[0] > 3:
        root = DATA / "games"
        marks = sorted((str(f), st.st_size, st.st_mtime_ns) for d in root.glob("*/*") if d.is_dir() for f in d.iterdir()
                       if f.is_file() for st in (f.stat(),)) if root.is_dir() else []
        _games[:] = [now, f"{zlib.crc32(repr(marks).encode()):08x}"]
    return _games[1]


class Zip(zipfile.ZipFile):
    """A game's file, opened again and again: its list (up to 20,000 names, 30 to 50 ms) read once, until the file changes."""
    _lists = {}

    def _RealGetContents(self):
        st = os.fstat(self.fp.fileno())
        was, now = self._lists.get(self.filename), (st.st_size, st.st_mtime_ns)
        if not was or was[0] != now:
            super()._RealGetContents()
            was = self._lists[self.filename] = (now, self.filelist, self.NameToInfo, self.start_dir, self._comment)
        _, self.filelist, self.NameToInfo, self.start_dir, self._comment = was


_latest, _making = {}, collections.defaultdict(threading.RLock)


def latest(name, now, make):
    """What `make` gives, kept in memory until `now` (stamps) changes, one value a name; asked twice at once: made once. Shared: never changed by who asks."""
    with _making[name]:
        if name not in _latest or _latest[name][0] != now:
            _latest[name] = (now, make())
        return _latest[name][1]


def unpickled(f, now):
    """What pickled() kept in a file, if `now` has not changed since; else None."""
    try:
        with f.open("rb") as h:
            was, value = pickle.load(h)
        return value if was == now else None
    except (OSError, EOFError, ValueError, TypeError, pickle.UnpicklingError):
        return None


def pickled(f, now, value):
    try:
        f.parent.mkdir(parents=True, exist_ok=True)
        tmp = f.with_suffix(f".{threading.get_ident()}.tmp")
        tmp.write_bytes(pickle.dumps((now, value)))
        tmp.replace(f)
    except OSError:                                          # (the disk's: made again the next time)
        pass


def kept(name, now, make):
    """latest, kept on the disk too (data/cache/<name>.pickle): what takes long to make, the hub's next start reads it."""
    f = DATA / "cache" / f"{name}.pickle"

    def read():
        value = unpickled(f, now)
        if value is None:
            value = make()
            pickled(f, now, value)
        return value
    return latest(name, now, read)


_catalog = (None, None)


def catalog():
    """The games' catalogue, read again only when its file changes (hundreds of calls a page): shared, so never changed by who reads it."""
    global _catalog
    now = stamp(CATALOG)
    if now is None or _catalog[0] != now:
        with open(CATALOG, encoding="utf-8") as f:
            _catalog = (now, json.load(f))
    return _catalog[1]


HUB = "hub/ui"                                          # the hub's own interface: its English pack is the source
HUB_ENTRY = {"id": "ui", "title": "Hub interface", "translation": {"method": "from-scratch", "source_language": "en-us", "scripts": ["*"]}}


def translatable():
    """{"<platform>/<game>": its catalogue entry} of the games that have a translation method, and the hub's interface."""
    out = {f"{p['id']}/{g['id']}": g for p in catalog()["platforms"] for g in p["games"] if "translation" in g}
    out[HUB] = HUB_ENTRY
    return out


def languages():
    """The language list of the project (translation/languages.json): [{code, name, native, script, dir}]."""
    with open(ROOT / "translation" / "languages.json", encoding="utf-8") as f:
        return json.load(f)["languages"]


# Dragon Warrior's and Dragon Quest's codes, then those of DQ IV-VI (workshop.py: the values, a name's forms, what a variant goes by).
CODES_DW = ("name", "hero", "enemy", "a_enemy", "item", "a_item", "spell", "amount", "points", "amount_points", "wait", "pause", "blank", "indent")
WORDS = (*CODES_DW, "number", "leader", "group", "names", "the_name", "the_names", "a_name", "some_names",
         "masculine", "feminine", "neuter", "plural", "bare", "vowel", "ends_s", "alone", "self", "sisters")


def words(code):
    """What the codes a game's text holds are called in a language, {code: word}: {hero}, {name}, {number}, Dragon Warrior's {enemy}, {wait}...; the hub's own texts
    when it speaks it (chip.*), else those of languages.json, else the codes as they are (English)."""
    packs = ROOT / "translation" / "packs" / HUB
    path = next((p for p in [packs / f"{code}.json", *sorted(packs.glob(f"{code[:2]}-*.json"))] if p.is_file()), None)
    own = latest(("words", path.name), stamp(path), lambda: json.loads(path.read_text("utf-8"))["texts"]) if path else {}
    given = next((x.get("words", {}) for x in languages() if x["code"] == code), {})
    return {**{w: own.get("chip." + w) or given.get(w) or w for w in WORDS}, "colon": " : " if code.startswith("fr") else ": "}


_patches = {}


def patch(n):
    """The build_patch.py of DQ n, as a module (its readers of the APK and the ROM)."""
    if n not in _patches:
        _patches[n] = runpy.run_path(str(PATCHES / f"dq{n}" / "build_patch.py"), run_name="dq456_patch")
    return _patches[n]


def _first(*paths):
    for p in paths:
        if p and Path(p).is_file():
            return Path(p)
    return None


# --- the player's game files: any name, one or more versions of a game ---
GAME_EXTS = {"famicom": (".nes", ".zip"), "nes": (".nes", ".zip"), "msx": (".rom", ".mx1", ".zip"), "msx2": (".rom", ".mx2", ".zip"),
             "snes": (".sfc", ".smc", ".zip"), "gb": (".gb", ".gbc", ".zip"), "gba": (".gba", ".zip"),
             "ds": (".nds", ".zip"), "3ds": (".3ds", ".cci"), "ps1": (".cue", ".chd"), "ps2": (".iso", ".chd"),
             "psp": (".iso", ".cso", ".chd"), "wii": (".iso", ".wbfs", ".rvz"), "ps3": (".iso",), "ps4": (".pkg",),
             "vita": (".vpk",), "switch": (".nsp", ".xci")}
VERSIONS_FILE = "versions.json"                         # in a game's folder: {file name: version id}, for games with several


def game_entry(platform, game):
    p = next(x for x in catalog()["platforms"] if x["id"] == platform)
    return p, next(x for x in p["games"] if x["id"] == game)


def versions(platform, game):
    """The versions of a game the hub knows ([{id, languages, original, ...}], the catalogue's "versions"), each with the
    game's own title, release and region unless it gives its own; one version (id "") when the catalogue names none."""
    _, g = game_entry(platform, game)
    base = {k: g.get(k, "") for k in ("title", "subtitle", "released", "region")}
    listed = g.get("versions") or [{"id": "", "languages": [(g.get("translation") or {}).get("source_language", "en-us")]}]
    return [{**base, "original": False, **v} for v in listed]


def main_version(platform, game):
    """The version the hub plays and translates from by default: the first one that is not the original Japanese."""
    vs = versions(platform, game)
    return next((v["id"] for v in vs if not v.get("original")), vs[0]["id"])


def version_of_files(platform, game):
    """{file name: version id} given by the game folder's versions.json."""
    try:
        with open(DATA / "games" / platform / game / VERSIONS_FILE, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def game_files(platform, game):
    """{version id: [file names]} of the player's files of a game, with any name: versions.json says which version each
    one is; the main version otherwise."""
    folder = DATA / "games" / platform / game
    exts = GAME_EXTS.get(platform, ())
    known, main = version_of_files(platform, game), main_version(platform, game)
    ids = {v["id"] for v in versions(platform, game)}
    out = {}
    for f in sorted(folder.iterdir()) if folder.is_dir() else []:
        if f.is_file() and f.suffix.lower() in exts:
            v = known.get(f.name, main)
            if v in ids or f.name not in known:
                out.setdefault(v if v in ids else main, []).append(f.name)     # (a version the catalogue no longer has: not this game's)
    return out


def game_file(platform, game, version=None):
    """The file of one version of a game (the main one by default): its own format before a zip; None when absent."""
    names = game_files(platform, game).get(main_version(platform, game) if version is None else version, [])
    names = sorted(names, key=lambda n: n.lower().endswith(".zip"))
    return DATA / "games" / platform / game / names[0] if names else None


# --- DQ IV, V, VI: mobile APK, European DS ROM ---
def mobile_dir(n):
    """The folder of the original APK files of DQ n (base.apk, split_config.arm64_v8a.apk, split_UnityDataAssetPack.apk)."""
    return DATA / "games" / "mobile" / f"dq{n}"


def mobile_files(n):
    return {"apk": _first(mobile_dir(n) / "split_UnityDataAssetPack.apk"), "base": _first(mobile_dir(n) / "base.apk")}


def ds_rom(n):
    """The player's European DS ROM of DQ n in data/games/ds/dqN/ (.nds or .zip, any name; checked by its game code)."""
    rom = game_file("ds", f"dq{n}")
    if rom and DS_CODES.get(_ds_code(rom)) != n:
        raise ValueError(f"{_short(rom)} is not the European DS ROM of Dragon Quest {'IV V VI'.split()[n - 4]}")
    return rom


def _ds_code(path):
    try:
        if path.suffix.lower() == ".nds":
            with open(path, "rb") as f:
                head = f.read(16)
        else:
            with zipfile.ZipFile(path) as z:
                name = next(i for i in z.namelist() if i.lower().endswith(".nds"))
                with z.open(name) as f:
                    head = f.read(16)
        return head[12:16].decode("latin1")
    except Exception:
        return None


MSG_FOLDERS = {"en-us": "en", "ja-jp": "ja", "ko-kr": "ko", "zh-cn": "sl", "zh-tw": "tl"}     # where the texts of each language of the mobile games are (assets/msg/)


def read_mobile(n, apk, code="en-us"):
    """{"bXXXXXXX#N": text} of the message files of the mobile game, in one of its languages."""
    mpt_parse = patch(n)["mpt_parse"]
    out = {}
    with zipfile.ZipFile(apk) as z:
        for name in sorted(z.namelist()):
            m = re.fullmatch(rf"assets/msg/{MSG_FOLDERS[code]}/(b\d+)\.mpt", name)
            if m:
                for mid, data, _ in mpt_parse(z.read(name))["msgs"]:
                    out[f"{m.group(1)}#{mid}"] = data.decode("utf-8", "replace")
    return out


def read_ds(n, rom):
    """{language code: {"bXXXXXXX#N": text}} of the European DS ROM, every language it has, its codes as the mobile's engine has them."""
    P = patch(n)
    codes = P.get("actors_to_mobile", str)
    files = P["nds_files"](P["load_rom"](str(rom)))
    out = {}
    for code, folder in DS_FOLDERS.items():
        texts = {}
        for name, data in sorted(P["rom_texts"](files, folder).items()):
            for mid, raw, _ in P["mpt_parse"](data)["msgs"]:
                texts[f"{name[:-4]}#{mid}"] = codes(raw.decode("utf-8", "replace"))
        if texts:
            out[code] = texts
    return out


# --- Dragon Warrior (NES) ---
def nes_rom():
    """The ROM of Dragon Warrior (USA), the version the port plays and the translation starts from."""
    return game_file("nes", "dq1", "en")


def famicom_rom():
    """The ROM of Dragon Quest (Japan), a game of its own (the Famicom's) the same port plays."""
    return game_file("famicom", "dq1")


def read_nes_dq1(rom):
    from ports.dw import rom as ROM, texts as TEXTS
    texts = TEXTS.extract(ROM.load(rom).prg)
    source = {t.key: t.english for t in texts}
    info = {t.key: {k: v for k, v in (("kind", t.kind), ("where", t.where), ("limit", t.limit), ("per_line", t.per_line), ("note", t.note)) if v}
            for t in texts}
    return source, info


def read_famicom_dq1(rom, english):
    """Dragon Quest's own texts, numbered as Dragon Warrior's (ports/dw/japanese.py); `english`: those, whose placeholders it takes."""
    from ports.dw import japanese as JP, rom as ROM
    r = ROM.load(rom)
    source, rooms = JP.texts(r.prg, r.chr, english, exact=True), JP.rooms(r.prg)
    info = {k: {"kind": "dialog", "per_line": JP.LINE} if k.startswith("dialog.") else {"kind": k.split(".")[0], "limit": rooms[k]} for k in source}
    return source, info


def contexts(game):
    """{key: "place | place..."}: where each text of a game shows, when the project knows it (Dragon Warrior, Dragon Quest: the port's
    text_contexts.json; "<key>@famicom": Dragon Quest's own, where it is another text)."""
    if game not in ("nes/dq1", "famicom/dq1"):
        return {}
    try:
        with open(PORTS / "dw" / "text_contexts.json", encoding="utf-8") as f:
            both = json.load(f)
        own = {k.removesuffix("@famicom"): both.pop(k) for k in list(both) if k.endswith("@famicom")}
        return {**both, **own} if game == "famicom/dq1" else both
    except (OSError, ValueError):
        return {}


# --- a game's own languages: its texts as they were published, which the translator can correct ---
def original_languages(game):
    """The languages a game was published in (the catalogue's versions)."""
    return [c for v in versions(*game.split("/")) for c in v["languages"]] if game != HUB else []


def original_texts(game, code):
    """{key: text} of a game in one of its own languages (original_languages), as its files have it: none of its port's own. Shared: never changed by who asks."""
    def english():
        return {k: v for k, v in load(game)["source"].items() if not k.startswith(PORT)}
    if not game.startswith("mobile/") or code == "en-us":
        return latest(("original", game, code), texts_stamp(game), english)
    n = int(game.rsplit("dq", 1)[1])
    apk = mobile_files(n)["apk"]
    return kept(f"translation/{game}/original-{code}", [code_mark(*JUDGES), stamp(apk)], lambda: read_mobile(n, apk, code))


# --- the port's own texts (the texts a port adds to its game, its menus, in the translator too) ---
PORT = "port."                                       # (their keys in the game's packs: "port." + the port's own key)
PORT_GAMES = ("nes/dq1", "mobile/dq4", "mobile/dq5", "mobile/dq6")   # (the games whose packs hold them)


DQ456_LANGUAGES = PORTS / "dq456" / "languages"
DQ456_ENGLISH_ONLY = "new_language."                 # (the port's screens that add a language: always in English, never translated)


def port_file(game):
    """The English of the texts a port adds to its game: Dragon Warrior's languages/en-us.json, DQ IV, V, VI's ports/dq456/languages/<game>/en-us.json (each game its own);
    the hub's own English pack; None for the other games."""
    if game == HUB:
        return ROOT / "translation" / "packs" / HUB / "en-us.json"
    return PORTS / "dw" / "languages" / "en-us.json" if game == "nes/dq1" else DQ456_LANGUAGES / game.split("/")[1] / "en-us.json" if game in PORT_GAMES else None


def port_texts(game):
    """{"port.<key>": English} of the texts a port adds to its game, read from the port's English file at each load ("menus" of Dragon Warrior's, "entries" of the others'); {} for the other games."""
    try:
        doc = json.loads(port_file(game).read_text("utf-8")) if game in PORT_GAMES else {}
    except (OSError, ValueError):
        return {}
    return {PORT + e["key"]: e.get("text") or e.get("en") or "" for e in doc.get("menus" if game == "nes/dq1" else "entries", []) if not e["key"].startswith(DQ456_ENGLISH_ONLY)}


# --- cache ---
def cache_path(game):
    return CACHE / f"{game}.json"


def build(game):
    entry = translatable()[game]
    t = entry["translation"]
    doc = {"game": game, "source_language": t["source_language"], "files": {}, "source": {}, "info": {}}
    if t["method"] == "official-alignment":
        n = int(game.rsplit("dq", 1)[1])
        apk, rom = mobile_files(n)["apk"], ds_rom(n)
        if not apk or not rom:
            raise FileNotFoundError(f"{game}: " + ("no APK " if not apk else "") + ("no European DS ROM" if not rom else ""))
        doc["files"] = {"apk": _short(apk), "rom": _short(rom)}
        doc["source"] = read_mobile(n, apk)
        doc["official"] = {"game": t["official"], "texts": read_ds(n, rom)}
    elif game == "nes/dq1":
        rom = nes_rom()
        if not rom:
            raise FileNotFoundError(f"{game}: no ROM")
        doc["files"] = {"rom": _short(rom)}
        doc["source"], doc["info"] = read_nes_dq1(rom)
    elif game == "famicom/dq1":
        rom, us = famicom_rom(), nes_rom()
        if not rom:
            raise FileNotFoundError(f"{game}: no ROM")
        doc["files"] = {"rom": _short(rom), **({"reference": _short(us)} if us else {})}
        english = read_nes_dq1(us)[0] if us else {}
        doc["source"], doc["info"] = read_famicom_dq1(rom, english)
        doc["reference"] = {k: english[k] for k in doc["source"] if english.get(k)}          # (Dragon Warrior's English, beside it)
    else:
        raise ValueError(f"{game}: no reader yet")
    path = cache_path(game)
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(doc, ensure_ascii=False).encode("utf-8")
    if not path.is_file() or path.read_bytes() != text:     # (the same: its date too, what was made of it stays)
        path.write_bytes(text)
    return doc


def build_new(game):
    """build, only when the player's files or the code that reads them changed since the last time."""
    f, now = CACHE / game / "built.pickle", [code_mark(*JUDGES), games_stamp()]
    if not ready(game) or not unpickled(f, now):
        build(game)
        pickled(f, now, True)


def load(game):
    if game == HUB:                                     # the hub's texts: nothing to read in a game file
        from .pack import Pack, pack_path
        return {"game": HUB, "source_language": "en-us", "source": dict(Pack.load(pack_path(HUB, "en-us")).texts), "info": {}}
    with open(cache_path(game), encoding="utf-8") as f:
        doc = json.load(f)
    doc["source"].update(port_texts(game))              # (after the game's own texts)
    return doc


def _says_nothing(game):
    """{"source": keys whose source text says nothing, language: keys whose official text says nothing}: only codes,
    or nothing (pack.content). Read once until they change (kept on the disk)."""
    if not ready(game):
        return {}

    def make():
        from .pack import content
        cache = load(game)
        out = {"source": {k for k, v in cache["source"].items() if not content(v)}}
        for code, texts in cache.get("official", {}).get("texts", {}).items():
            out[code] = {k for k, v in texts.items() if not content(v)}
        return out
    return kept(f"translation/{game}/silent", texts_stamp(game), make)


def empty_keys(game):
    """The keys whose source text says nothing: they count as translated whatever is there."""
    return _says_nothing(game).get("source", set())


def silent_official(game, language):
    """The keys whose official text in this language says nothing: taken, they translate nothing."""
    return _says_nothing(game).get(language, set())


def ready(game):
    return game == HUB or cache_path(game).exists()


def main(argv):
    games = argv[1:] or sorted(translatable())
    for game in games:
        try:
            doc = build(game)
        except (FileNotFoundError, ValueError) as e:
            print("skipped:", e)
            continue
        official = doc.get("official", {}).get("texts", {})
        print(f"{game}: {len(doc['source'])} source texts" +
              (f"; official {', '.join(f'{c} {len(v)}' for c, v in official.items())}" if official else "") +
              f" -> {_short(cache_path(game))}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
