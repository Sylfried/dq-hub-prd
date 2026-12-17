"""The pictures and videos of the games' sheets (Settings › Pictures and videos; Sylfried, 2026-12-03), downloaded into
data/artwork from the sources the player chooses: the hub's catalogue (games/catalog.json: a game's "media", {kind: link or
[link, ...] tried in turn, "videos" and "screens": [link or [link, ...], ...]}; a platform's {"logo": ...}) and the scrapers he connects
to (ScreenScraper, TheGamesDB, SteamGridDB, IGDB): one source for every game, the others when it has nothing.

A file the hub downloaded is noted in data/artwork/downloaded.json (its size and date): any other one there, or one changed
since, is the player's, never replaced nor deleted. The accounts are in data/settings/accounts.json, their secrets
protected by Windows for the player's account (DPAPI); the page never gets them back, the logs never show them.
Pictures: those the page shows as they are, TIFF made PNG (Pillow); videos: MP4 and WebM played as they are, the others
(AVI, MKV, MOV, WMV...) made MP4 by ffmpeg (data/programs/ffmpeg, downloaded in Settings › Dependencies).
"""
import base64, hashlib, json, os, re, shutil, tempfile, threading, time, urllib.error, urllib.parse, urllib.request, zipfile
from pathlib import Path

from translation import sources

from . import library, phone

PARTS = library.ART + ("videos", "screens")                 # (screens: the screenshots of the sheet's carousel, 2026-12-05)

PICTURE_IN = library.IMAGES[:-1] + (".tif", ".tiff")      # (no SVG from a link or the player)
VIDEO_IN = library.VIDEOS + (".avi", ".mkv", ".mov", ".wmv", ".flv", ".mpg", ".mpeg", ".m2ts", ".ts", ".3gp", ".ogv", ".vob")
FFMPEG_URL = os.environ.get("DQ_URL_FFMPEG", "https://github.com/BtbN/FFmpeg-Builds/releases/download/latest/ffmpeg-master-latest-win64-gpl.zip")
_LOCK = threading.Lock()

# The scrapers: what each one gives (the parts of a sheet), the fields of its account (secret ones never sent back), where
# to get them. A platform's id in each one's database.
SCRAPERS = {
    "screenscraper": {"name": "ScreenScraper", "parts": ("net", "cover", "logo", "videos", "screens"), "site": "https://www.screenscraper.fr/",
                      "fields": (("user", False), ("password", True), ("dev_id", False), ("dev_password", True)), "needs": ("dev_id", "dev_password")},
    "thegamesdb": {"name": "TheGamesDB", "parts": ("cover", "logo"), "site": "https://forums.thegamesdb.net/viewforum.php?f=10",
                   "fields": (("api_key", True),), "needs": ("api_key",)},
    "steamgriddb": {"name": "SteamGridDB", "parts": ("cover", "logo", "icon"), "site": "https://www.steamgriddb.com/profile/preferences/api",
                    "fields": (("api_key", True),), "needs": ("api_key",)},
    "igdb": {"name": "IGDB", "parts": ("cover",), "site": "https://dev.twitch.tv/console/apps",
             "fields": (("client_id", False), ("client_secret", True)), "needs": ("client_id", "client_secret")},
}
SOURCES = ("hub",) + tuple(SCRAPERS)
SS_SYSTEMS = {"famicom": 3, "nes": 3, "snes": 4, "gb": 9, "gba": 12, "ds": 15, "3ds": 17, "wii": 16, "switch": 225, "ps1": 57,
              "ps2": 58, "ps3": 59, "ps4": 60, "ps5": 284, "psp": 61, "vita": 62, "msx": 113, "msx2": 116, "pc": 138, "mobile": 63}
TGDB_PLATFORMS = {"famicom": 7, "nes": 7, "snes": 6, "gb": 4, "gba": 5, "ds": 8, "3ds": 4912, "wii": 9, "switch": 4971, "ps1": 10,
                  "ps2": 11, "ps3": 12, "ps4": 4919, "ps5": 4980, "psp": 13, "vita": 39, "pc": 1, "xbox": 4920, "mobile": 4916, "msx": 4929}
IGDB_PLATFORMS = {"famicom": 99, "nes": 18, "snes": 19, "gb": 33, "gba": 24, "ds": 20, "3ds": 37, "wii": 5, "switch": 130, "ps1": 7,
                  "ps2": 8, "ps3": 9, "ps4": 48, "ps5": 167, "psp": 38, "vita": 46, "pc": 6, "xbox": 49, "mobile": 34, "msx": 27, "msx2": 53}
REGIONS = {"na": ("us", "wor", "eu"), "eu": ("eu", "fr", "wor", "us"), "jp": ("jp", "wor"), "west": ("wor", "us", "eu"), "ww": ("wor", "us", "eu")}


# --- the files there, the hub's ones ---
def _art():
    return library.data() / "artwork"


def _ledger():
    try:
        return json.loads((_art() / "downloaded.json").read_text("utf-8"))
    except (OSError, ValueError):
        return {}


def _write_ledger(ledger):
    _art().mkdir(parents=True, exist_ok=True)
    tmp = _art() / "downloaded.json.tmp"
    tmp.write_text(json.dumps({k: v for k, v in sorted(ledger.items()) if (_art() / k).is_file()}, indent=1), "utf-8")
    os.replace(tmp, _art() / "downloaded.json")


def _stamp(f):
    s = f.stat()
    return [s.st_size, s.st_mtime_ns]


def _ours(f, ledger):
    entry = ledger.get(f.relative_to(_art()).as_posix())
    return bool(entry) and entry["stamp"] == _stamp(f)


# --- formats ---
def sniff(f):
    """The kind of a picture or video by its first bytes (whatever its name says): its usual extension, or None."""
    with open(f, "rb") as h:
        b = h.read(64)
    if b.startswith(b"\x89PNG"):
        return ".png"
    if b.startswith(b"\xff\xd8\xff"):
        return ".jpg"
    if b[:4] == b"RIFF":
        return {b"WEBP": ".webp", b"AVI ": ".avi"}.get(b[8:12])
    if b[:4] == b"GIF8":
        return ".gif"
    if b[:4] in (b"II*\x00", b"MM\x00*"):
        return ".tif"
    if b[4:8] == b"ftyp":
        brand = b[8:12]
        return ".avif" if brand in (b"avif", b"avis") else ".mov" if brand == b"qt  " else ".3gp" if brand.startswith(b"3g") else ".mp4"
    if b.startswith(b"\x1a\x45\xdf\xa3"):
        return ".webm" if b"webm" in b else ".mkv"
    if b.startswith(b"\x30\x26\xb2\x75\x8e\x66\xcf\x11"):
        return ".wmv"
    if b.startswith(b"FLV"):
        return ".flv"
    if b.startswith(b"OggS"):
        return ".ogv"
    if b.startswith((b"\x00\x00\x01\xba", b"\x00\x00\x01\xb3")):
        return ".mpg"
    if b.startswith(b"BM"):
        return ".bmp"
    return None


LOADING_COVERS, COVER_HEIGHT, COVER_GAP, BAND_COVERS = ("loading-covers-1.webp", "loading-covers-2.webp"), 200, 18, 24      # the hub's loading screen: its two bands of covers (at most so many each: WEBP's 16383 pixels)


def loading_covers():
    """The two bands of the hub's loading screen (hub/__main__.py screen): the games' covers the player gave (data/artwork/<platform>/<game>/cover.*),
    side by side at one height, every other one in each band, in data/cache/gallery; made again when the covers change. -> the files, or () without covers."""
    from PIL import Image
    folder = library.data() / "cache" / "gallery"
    covers = sorted(f for f in _art().glob("*/*/cover.*") if f.stem == "cover" and f.parent.parent.name != "platforms" and f.suffix.lower() in (".png", ".jpg", ".jpeg", ".jfif", ".webp", ".gif", ".bmp"))      # (each game's own, not its versions')
    covers = covers[::max(1, -(-len(covers) // (2 * BAND_COVERS)))][:2 * BAND_COVERS]                   # (taken all along the list)
    stamp = [[str(f), f.stat().st_size, f.stat().st_mtime] for f in covers]
    kept, out = folder / "loading-covers.json", [folder / n for n in LOADING_COVERS]
    try:
        if json.loads(kept.read_text("utf-8")) == stamp and all(f.is_file() for f in out):
            return out
    except (OSError, ValueError):
        pass
    if len(covers) < 2:
        return ()
    folder.mkdir(parents=True, exist_ok=True)
    for band, f in zip((covers[0::2], covers[1::2]), out):
        pictures = []
        for c in band:
            try:
                with Image.open(c) as im:
                    im = im.convert("RGBA")
                    pictures.append(im.resize((max(1, round(im.width * COVER_HEIGHT / im.height)), COVER_HEIGHT), Image.LANCZOS))
            except OSError:                                     # (a picture the hub cannot read: left out)
                continue
        strip = Image.new("RGBA", (sum(p.width + COVER_GAP for p in pictures) or 1, COVER_HEIGHT), (0, 0, 0, 0))
        x = 0
        for p in pictures:
            strip.paste(p, (x, 0)); x += p.width + COVER_GAP
        strip.save(f, "WEBP", quality=80)
    kept.write_text(json.dumps(stamp), "utf-8")
    return out


def find_ffmpeg():
    p = phone.programs_dir() / "ffmpeg" / phone._exe("ffmpeg")
    if p.is_file():
        return p
    w = shutil.which("ffmpeg")
    return Path(w) if w else None


def install_ffmpeg(job):
    """Downloads ffmpeg (data/programs/ffmpeg): the videos the page cannot play made MP4."""
    work = Path(tempfile.mkdtemp(prefix="dq_hub_dl_"))
    try:
        z = phone._download(job, FFMPEG_URL, work / "ffmpeg.zip", "ffmpeg")
        job.progress(None, "unpacking")
        dest = phone.programs_dir() / "ffmpeg"
        dest.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(z) as zf:
            exe = next(n for n in zf.namelist() if n.endswith("/bin/ffmpeg.exe"))
            with zf.open(exe) as src, open(dest / "ffmpeg.exe", "wb") as out:
                shutil.copyfileobj(src, out)
        job.log(f"ffmpeg: {dest / 'ffmpeg.exe'}", "ok")
        return str(dest / "ffmpeg.exe")
    finally:
        shutil.rmtree(work, ignore_errors=True)


def _to_mp4(src, dest):
    ff = find_ffmpeg()
    if not ff:
        raise RuntimeError("ffmpeg is missing (Settings › Dependencies)")
    tmp = dest.with_name(dest.name + ".converting")
    rc, out = phone.run([ff, "-y", "-v", "error", "-i", src, "-map", "0:v:0", "-map", "0:a:0?", "-vf", "scale=trunc(iw/2)*2:trunc(ih/2)*2",
                         "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k",
                         "-movflags", "+faststart", "-f", "mp4", tmp], timeout=4 * 3600)
    if rc or not tmp.is_file():
        tmp.unlink(missing_ok=True)
        raise RuntimeError("ffmpeg: " + ((out.strip().splitlines() or ["failed"])[-1]))
    os.replace(tmp, dest)


def _to_png(src, dest):
    try:
        from PIL import Image
    except ImportError:
        raise RuntimeError("a TIFF picture needs Pillow (Settings › Dependencies: the title screen's modules)")
    tmp = dest.with_name(dest.name + ".converting")
    with Image.open(src) as im:
        im.save(tmp, "PNG")
    os.replace(tmp, dest)


def settle(src, folder, name, video, move=False):
    """Puts a picture or video (src: the player's file, or one downloaded: move) in folder as name + its extension, as
    the page can show it: checked by its first bytes, made PNG or MP4 when needed. -> its path"""
    ext = sniff(src)
    if video and ext not in VIDEO_IN or not video and ext not in PICTURE_IN:
        raise ValueError(f"{Path(src).name}: not a {'video' if video else 'picture'} the hub knows")
    folder.mkdir(parents=True, exist_ok=True)
    if ext in (".tif", ".tiff"):
        dest = folder / (name + ".png")
        _to_png(src, dest)
    elif video and ext not in library.VIDEOS:
        dest = folder / (name + ".mp4")
        _to_mp4(src, dest)
    else:
        dest = folder / (name + ext)
        if move:
            os.replace(src, dest)
        else:
            shutil.copyfile(src, dest)
    if move:
        Path(src).unlink(missing_ok=True)
    return dest


def _unshown():
    """The player's pictures and videos the page cannot show yet (put in the folders by hand): no twin it can show."""
    out = []
    for f in sorted(_art().rglob("*")) if _art().is_dir() else []:
        ext = f.suffix.lower()
        if f.is_file() and ext in (VIDEO_IN if f.parent.name == "videos" else (".tif", ".tiff")) and ext not in library.VIDEOS:
            twin = f.with_suffix(".mp4" if f.parent.name == "videos" else ".png")
            if not twin.exists():
                out.append(f)
    return out


def convert(job):
    """Makes MP4 and PNG copies of the player's videos and pictures the page cannot show (the originals stay)."""
    todo, done = _unshown(), 0
    for i, f in enumerate(todo):
        job.progress(i / len(todo), f"{i + 1} / {len(todo)} · {f.name}")
        try:
            settle(f, f.parent, f.stem, video=f.parent.name == "videos")
            done += 1
        except Exception as e:
            job.log(f"{f.relative_to(_art()).as_posix()}: {e}", "error")
    job.log(f"{done} converted, {len(todo) - done} failed.")
    return done


# --- the accounts of the scrapers ---
def _accounts_path():
    return library.data() / "settings" / "accounts.json"


def _protect(text):
    """A secret as written in accounts.json: protected by Windows for this Windows account (elsewhere: as it is)."""
    if os.name != "nt":
        return {"plain": text}
    import ctypes
    from ctypes import wintypes

    class Blob(ctypes.Structure):
        _fields_ = [("n", wintypes.DWORD), ("p", ctypes.POINTER(ctypes.c_char))]
    data = text.encode("utf-8")
    buf = ctypes.create_string_buffer(data, len(data))
    src, out = Blob(len(data), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char))), Blob()
    if not ctypes.windll.crypt32.CryptProtectData(ctypes.byref(src), None, None, None, None, 0, ctypes.byref(out)):
        raise OSError("Windows could not protect the secret")
    try:
        return {"dpapi": base64.b64encode(ctypes.string_at(out.p, out.n)).decode("ascii")}
    finally:
        ctypes.windll.kernel32.LocalFree(ctypes.cast(out.p, ctypes.c_void_p))


def _reveal(stored):
    if "plain" in stored:
        return stored["plain"]
    import ctypes
    from ctypes import wintypes

    class Blob(ctypes.Structure):
        _fields_ = [("n", wintypes.DWORD), ("p", ctypes.POINTER(ctypes.c_char))]
    data = base64.b64decode(stored["dpapi"])
    buf = ctypes.create_string_buffer(data, len(data))
    src, out = Blob(len(data), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char))), Blob()
    if not ctypes.windll.crypt32.CryptUnprotectData(ctypes.byref(src), None, None, None, None, 0, ctypes.byref(out)):
        raise OSError("Windows could not read the secret (saved by another Windows account?)")
    try:
        return ctypes.string_at(out.p, out.n).decode("utf-8")
    finally:
        ctypes.windll.kernel32.LocalFree(ctypes.cast(out.p, ctypes.c_void_p))


def _stored():
    try:
        return json.loads(_accounts_path().read_text("utf-8"))
    except (OSError, ValueError):
        return {}


def _account(sid):
    """The fields of a scraper's account, secrets revealed (for its requests only)."""
    return {k: (_reveal(v) if isinstance(v, dict) else v) for k, v in _stored().get(sid, {}).items()}


def _ready(sid, stored=None):
    return all((stored if stored is not None else _stored()).get(sid, {}).get(k) for k in SCRAPERS[sid]["needs"])


def accounts():
    """What the page shows of the scrapers: their parts, their fields (a secret: only whether it is saved), ready."""
    st = _stored()
    return [{"id": sid, "name": s["name"], "parts": s["parts"], "site": s["site"], "ready": _ready(sid, st),
             "fields": [{"key": k, "secret": secret, "set": bool(st.get(sid, {}).get(k)), "value": "" if secret else st.get(sid, {}).get(k, "")}
                        for k, secret in s["fields"]]} for sid, s in SCRAPERS.items()]


def set_account(id, values):
    """Saves the fields given of a scraper's account (an empty secret keeps the one saved)."""
    fields = dict(SCRAPERS[id]["fields"])
    with _LOCK:
        st = _stored()
        acc = st.setdefault(id, {})
        for k, v in values.items():
            if k not in fields or (fields[k] and not v):
                continue
            v = str(v).strip()
            if v:
                acc[k] = _protect(v) if fields[k] else v
            else:
                acc.pop(k, None)
        _accounts_path().parent.mkdir(parents=True, exist_ok=True)
        _accounts_path().write_text(json.dumps(st, indent=1), "utf-8")
    return accounts()


def forget_account(id):
    with _LOCK:
        st = _stored()
        st.pop(id, None)
        _accounts_path().parent.mkdir(parents=True, exist_ok=True)
        _accounts_path().write_text(json.dumps(st, indent=1), "utf-8")
    return accounts()


def open_site(id):
    """Opens where to make a scraper's account or key, in the browser (its own address alone)."""
    import webbrowser
    return webbrowser.open(SCRAPERS[id]["site"])


def _request(url, headers=None, data=None):
    req = urllib.request.Request(url, data=data, headers={"User-Agent": "DQ HUB", "Accept": "application/json", **(headers or {})})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode("utf-8"))


def _hidden(url):
    """A link as the logs and downloaded.json show it: without its query (where ScreenScraper puts the passwords)."""
    return url.split("?")[0]


def _ss_auth(acc):
    return {"devid": acc.get("dev_id", ""), "devpassword": acc.get("dev_password", ""), "softname": "DQHUB", "output": "json",
            **({"ssid": acc["user"], "sspassword": acc.get("password", "")} if acc.get("user") else {})}


_IGDB_TOKEN = {}


def _igdb_token(acc):
    t = _IGDB_TOKEN.get(acc["client_id"])
    if t and t[1] > time.time() + 60:
        return t[0]
    q = urllib.parse.urlencode({"client_id": acc["client_id"], "client_secret": acc["client_secret"], "grant_type": "client_credentials"})
    r = _request("https://id.twitch.tv/oauth2/token?" + q, data=b"")
    _IGDB_TOKEN[acc["client_id"]] = (r["access_token"], time.time() + r.get("expires_in", 3600))
    return r["access_token"]


def test_account(id):
    """Checks a scraper's account with one request. -> {"ok", "message"}"""
    acc = _account(id)
    if not _ready(id):
        return {"ok": False, "message": "missing fields"}
    try:
        if id == "screenscraper":
            r = _request("https://api.screenscraper.fr/api2/ssuserInfos.php?" + urllib.parse.urlencode(_ss_auth(acc)) if acc.get("user") else
                         "https://api.screenscraper.fr/api2/systemesListe.php?" + urllib.parse.urlencode(_ss_auth(acc)))
            user = (r.get("response") or {}).get("ssuser") or {}
            return {"ok": True, "message": f"{user.get('id', '')} · {user.get('requeststoday', '?')} / {user.get('maxrequestsperday', '?')}" if user else ""}
        if id == "thegamesdb":
            r = _request("https://api.thegamesdb.net/v1/Genres?apikey=" + urllib.parse.quote(acc["api_key"]))
            return {"ok": r.get("code") == 200, "message": str(r.get("remaining_monthly_allowance", ""))}
        if id == "steamgriddb":
            r = _request("https://www.steamgriddb.com/api/v2/search/autocomplete/dragon%20quest", {"Authorization": "Bearer " + acc["api_key"]})
            return {"ok": bool(r.get("success")), "message": ""}
        _igdb_token(acc)
        return {"ok": True, "message": ""}
    except Exception as e:
        return {"ok": False, "message": str(e)}


# --- what a scraper finds for a game: {part: [links, the best first]} ---
def _rom(platform, game):
    """(name, size, md5) of the player's ROM of a game, for ScreenScraper (a zip: the file in it), or None."""
    exts = tuple(e for e in sources.GAME_EXTS.get(platform, ()))
    folder = library.game_dir(platform, game)
    for f in sorted(folder.iterdir()) if folder.is_dir() else []:
        if f.suffix.lower() not in exts:
            continue
        if f.suffix.lower() == ".zip":
            with zipfile.ZipFile(f) as z:
                inner = next((i for i in z.infolist() if not i.is_dir()), None)
                if inner:
                    h = hashlib.md5()
                    with z.open(inner) as fh:
                        for chunk in iter(lambda: fh.read(1 << 20), b""):
                            h.update(chunk)
                    return inner.filename.rsplit("/", 1)[-1], inner.file_size, h.hexdigest()
            continue
        h = hashlib.md5()
        with open(f, "rb") as fh:
            for chunk in iter(lambda: fh.read(1 << 20), b""):
                h.update(chunk)
        return f.name, f.stat().st_size, h.hexdigest()
    return None


def _screenscraper(acc, game):
    sysid = SS_SYSTEMS.get(game["platform"])
    q = {**_ss_auth(acc), **({"systemeid": sysid} if sysid else {})}
    rom = _rom(game["platform"], game["id"])
    jeu = None
    if rom and sysid:
        try:
            r = _request("https://api.screenscraper.fr/api2/jeuInfos.php?" + urllib.parse.urlencode(
                {**q, "romtype": "rom", "romnom": rom[0], "romtaille": rom[1], "md5": rom[2]}))
            jeu = (r.get("response") or {}).get("jeu")
        except urllib.error.HTTPError as e:
            if e.code != 404:
                raise
    if not jeu:
        r = _request("https://api.screenscraper.fr/api2/jeuRecherche.php?" + urllib.parse.urlencode({**q, "recherche": game["title"]}))
        jeu = ((r.get("response") or {}).get("jeux") or [None])[0]
    if not jeu or not jeu.get("id"):
        return {}
    regions = REGIONS.get(game["region"], ("wor", "us", "eu", "jp"))
    rank = lambda m: (regions.index(m.get("region")) if m.get("region") in regions else len(regions))
    out = {}
    for part, types in (("cover", ("box-2D",)), ("net", ("box-texture",)), ("logo", ("wheel-hd", "wheel")), ("videos", ("video-normalized", "video")),
                        ("screens", ("ss", "sstitle"))):
        found = [m for t in types for m in sorted((m for m in jeu.get("medias", []) if m.get("type") == t and m.get("url")), key=rank)]
        out[part] = [m["url"] for m in found]
    return out


def _thegamesdb(acc, game):
    key = urllib.parse.quote(acc["api_key"])
    plat = TGDB_PLATFORMS.get(game["platform"])
    r = _request(f"https://api.thegamesdb.net/v1.1/Games/ByGameName?apikey={key}&name={urllib.parse.quote(game['title'])}"
                 + (f"&filter%5Bplatform%5D={plat}" if plat else ""))
    games = (r.get("data") or {}).get("games") or []
    if not games:
        return {}
    gid = games[0]["id"]
    r = _request(f"https://api.thegamesdb.net/v1/Games/Images?apikey={key}&games_id={gid}&filter%5Btype%5D=boxart,clearlogo")
    d = r.get("data") or {}
    base = (d.get("base_url") or {}).get("original", "https://cdn.thegamesdb.net/images/original/")
    images = (d.get("images") or {}).get(str(gid), [])
    return {"cover": [base + i["filename"] for i in images if i.get("type") == "boxart" and i.get("side") == "front"],
            "logo": [base + i["filename"] for i in images if i.get("type") == "clearlogo"]}


def _steamgriddb(acc, game, parts):
    head = {"Authorization": "Bearer " + acc["api_key"]}
    r = _request("https://www.steamgriddb.com/api/v2/search/autocomplete/" + urllib.parse.quote(game["title"]), head)
    found = r.get("data") or []
    if not found:
        return {}
    gid, out = found[0]["id"], {}
    for part, path in (("cover", "grids/game/{}?dimensions=600x900"), ("logo", "logos/game/{}"), ("icon", "icons/game/{}")):
        if part in parts:
            out[part] = [x["url"] for x in (_request("https://www.steamgriddb.com/api/v2/" + path.format(gid), head).get("data") or []) if x.get("url")]
    return out


def _igdb(acc, game):
    plat = IGDB_PLATFORMS.get(game["platform"])
    body = f'search "{game["title"].replace(chr(34), "")}"; fields name,cover.image_id;' + (f" where platforms = ({plat});" if plat else "") + " limit 1;"
    r = _request("https://api.igdb.com/v4/games", {"Client-ID": acc["client_id"], "Authorization": "Bearer " + _igdb_token(acc)}, body.encode("utf-8"))
    cover = (r[0].get("cover") or {}).get("image_id") if r else None
    return {"cover": [f"https://images.igdb.com/igdb/image/upload/t_original/{cover}.jpg"]} if cover else {}


def _scraped(sid, key, parts, cache):
    """{part: [links]} a scraper finds for a game (asked once per task)."""
    if (sid, key) not in cache:
        plat, _, gid = key.partition("/")
        g = next(x for x in next(p for p in library.catalog()["platforms"] if p["id"] == plat)["games"] if x["id"] == gid)
        game = {"platform": plat, "id": gid, "title": g["title"], "region": g.get("region", "")}
        acc = _account(sid)
        cache[(sid, key)] = (_screenscraper(acc, game) if sid == "screenscraper" else _thegamesdb(acc, game) if sid == "thegamesdb"
                             else _steamgriddb(acc, game, parts) if sid == "steamgriddb" else _igdb(acc, game))
    return cache[(sid, key)]


# --- what there is for each part, what can be downloaded ---
def _order():
    """The sources to use, in turn: the one chosen for every game, then (unless the player says no) the others."""
    s = library.settings()
    first = s.get("media_source") if s.get("media_source") in SOURCES else "hub"
    st = _stored()
    ok = lambda x: x == "hub" or _ready(x, st)
    return [x for x in [first] + ([y for y in SOURCES if y != first] if s.get("media_fallback", True) else []) if ok(x)]


def _alternatives(v):
    return [v] if isinstance(v, str) else [x for x in v or [] if isinstance(x, str)]


def _entries(key, part, order, cat, arts):
    """[(name, folder, the file there or None, the catalogue's links, the scrapers that may have it)] of a part ("net",
    "cover", "logo", "icon", "videos", "screens") of key ("<platform>/<game>", or "platforms/<platform>" and "logo")."""
    plat, _, game = key.partition("/")
    scrapers = [s for s in order if s != "hub" and part in SCRAPERS[s]["parts"]]
    if plat == "platforms":
        p = next(x for x in cat["platforms"] if x["id"] == game)
        have = library.platform_logo(game)
        links = _alternatives((p.get("media") or {}).get("logo")) if "hub" in order else []
        return [(game, _art() / "platforms", _art() / "platforms" / have if have else None, links, [])] if part == "logo" else []
    p = next(x for x in cat["platforms"] if x["id"] == plat)
    media = (next(x for x in p["games"] if x["id"] == game).get("media") or {}) if "hub" in order else {}
    folder = _art() / plat / game
    if part in ("videos", "screens"):                     # (a folder of files of any name: the catalogue's links, a scraper's one)
        kinds, shown = (VIDEO_IN, library.VIDEOS) if part == "videos" else (PICTURE_IN, library.IMAGES)
        have = {}
        for f in sorted((folder / part).iterdir()) if (folder / part).is_dir() else []:
            if f.suffix.lower() in kinds and (f.stem not in have or f.suffix.lower() in shown):
                have[f.stem] = f
        named = {}
        for v in media.get(part, []):
            links = _alternatives(v)
            if links:
                named[re.sub(r"[^\w.-]+", "_", Path(urllib.parse.urlparse(links[0]).path).stem) or part[:-1]] = links
        out = [(n, folder / part, have.get(n), named.get(n, []), [n] if n in scrapers else []) for n in sorted(set(have) | set(named))]
        if scrapers and not have:                          # (a scraper's file when the game has none)
            out += [(s, folder / part, None, [], [s]) for s in scrapers[:1]]
        return out
    if key not in arts:                                     # (read once per task)
        arts[key] = library.artwork(plat, game)
    have = arts[key]
    kinds = sorted({k for k in [*media, *have] if k.partition(".")[0] == part} | ({part} if scrapers else set()))
    return [(k, folder, folder / have[k] if k in have else None, _alternatives(media.get(k)), [] if "." in k else scrapers) for k in kinds]


def media():
    """What Settings › Pictures and videos shows: for each platform (its logo) and game (its parts), how many files can
    be downloaded and how many are there, downloaded by the hub or the player's; the sources and their accounts."""
    ledger, order, cat, arts = _ledger(), _order(), library.catalog(), {}

    def cell(key, part):
        c = {"offer": 0, "hub": 0, "yours": 0, "missing": 0}
        for _, _, f, links, scrapers in _entries(key, part, order, cat, arts):
            offer = bool(links or scrapers)
            c["offer"] += offer
            if f is None:
                c["missing"] += offer
            else:
                c["hub" if _ours(f, ledger) else "yours"] += 1
        return c
    s = library.settings()
    return {"source": s.get("media_source", "hub"), "fallback": s.get("media_fallback", True), "accounts": accounts(),
            "ffmpeg": bool(find_ffmpeg()), "unshown": len(_unshown()),
            "platforms": [{"id": p["id"], "name": p["name"], "logo": cell("platforms/" + p["id"], "logo"),
                           "games": [{"key": f"{p['id']}/{g['id']}", "title": g["title"], "series": g.get("description", g["id"]),
                                      "edition": g.get("edition", ""), "parts": {part: cell(f"{p['id']}/{g['id']}", part) for part in PARTS}}
                                     for g in p["games"]]} for p in cat["platforms"]]}


def download(job, items, again=False):
    """Downloads items ([[key, part], ...]) that have no file yet (again: and those the hub downloaded before), from the
    sources in turn; the player's own files are left as they are."""
    from . import jobs
    ledger, order, cache, cat, arts = _ledger(), _order(), {}, library.catalog(), {}
    todo = [(key, part, *e) for key, part in items for e in _entries(key, part, order, cat, arts) if (e[3] or e[4]) and (e[2] is None or (again and _ours(e[2], ledger)))]
    done, failed = 0, 0

    class Step:                                             # the progress of one file within the whole task
        def __init__(self, i):
            self.i = i

        def log(self, text, level="info"):
            job.log(text, level)

        def progress(self, fraction=None, text=""):
            job.progress((self.i + (fraction or 0)) / len(todo), f"{self.i + 1} / {len(todo)} · {text}")
    for i, (key, part, name, folder, f, links, scrapers) in enumerate(todo):
        job.progress(i / len(todo), f"{i + 1} / {len(todo)} · {key} {name}")
        got = None
        for source in [s for s in order if s == "hub" or s in scrapers]:
            try:
                tries = links if source == "hub" else _scraped(source, key, SCRAPERS[source]["parts"], cache).get(part, [])
            except jobs.Cancelled:
                raise
            except Exception as e:
                job.log(f"{SCRAPERS[source]['name']} · {key}: {e}", "error")
                continue
            for link in tries:
                tmp = folder / (name + ".download")
                try:
                    if not link.startswith(("https://", "http://")):
                        raise ValueError("not a web link")
                    phone._download(Step(i), link, tmp, f"{key} · {name}", shown=_hidden(link))
                    got = settle(tmp, folder, name, video=part == "videos", move=True)
                    if f is not None and f != got:
                        f.unlink(missing_ok=True)
                    with _LOCK:
                        ledger = _ledger()
                        ledger[got.relative_to(_art()).as_posix()] = {"source": source, "url": _hidden(link), "stamp": _stamp(got)}
                        _write_ledger(ledger)
                    break
                except jobs.Cancelled:
                    raise
                except Exception as e:
                    job.log(f"{_hidden(link)}: {e}", "error")
                finally:
                    tmp.unlink(missing_ok=True)
                    tmp.with_name(tmp.name + ".part").unlink(missing_ok=True)
            if got:
                break
        if got:
            done += 1
        else:
            failed += 1
    job.log(f"{done} downloaded, {failed} not found or failed.")
    return {"done": done, "failed": failed}


def delete(items):
    """Deletes the files of items ([[key, part], ...]) that the hub downloaded (the player's own stay). -> how many"""
    n = 0
    with _LOCK:
        ledger, cat, arts = _ledger(), library.catalog(), {}
        for key, part in items:
            for _, _, f, _, _ in _entries(key, part, SOURCES, cat, arts):
                if f is not None and _ours(f, ledger):
                    f.unlink()
                    n += 1
        _write_ledger(ledger)
    return n
