"""The Studio (a main tab between the Library and the Translator): a game's title screen redrawn from
what the hub reads in the player's own files (hub/gallery.py models: the title screen and its animation, the logo, the
graphics; the game's font), on as many frames as an animation needs. Dragon Warrior and Dragon Quest (Famicom)
(GAMES); DQ IV, V and VI: hub/titles.py.

A title screen for each language, as the translations' packs: data/studio/<platform>.<game>/
<language>.json {format, language, w, h, layers: [{id, name, hidden, opacity}] from the bottom, frames:
[{cels: {layer: a PNG data URL}, ms: how long it shows, items: the elements added on it, moved with the mouse until put
in their layer's drawing: [{id, png, x, y, layer, text: a text's words, colour and size, to change
it again}]}], updated}; a frame saved before the layers: {png, ms, items}, its drawing the first layer's. Nothing of them
in git. Exported: a still picture through hub/gallery.py save_image; an
animation as GIF or WebP in data/images (export_animation). Put into the game (as the translations, an
option for each game mode, on unless turned off: the hub's settings, studio_titles): the port shows the language's title
screen, the exported ROM carries it (Dragon Warrior: IN_GAME; check says what the NES cannot show of it). Imported: only the format the game's
title screen has, an animated GIF when it is animated, else a PNG, of its size in pixels (import_picture)."""
import base64
import io
import json
import os
import re
import time

from translation import sources

GAMES = ("nes/dq1", "famicom/dq1")
IN_GAME = ("nes/dq1", "mobile/dq4", "mobile/dq5", "mobile/dq6")      # the games whose port and exported files take a title screen of the Studio (ports/dw/studio_title.py)
FORMAT = 1
MAX_SIDE, MAX_FRAMES, MAX_MS, MAX_ITEMS, MAX_LAYERS = 4096, 600, 60000, 256, 32
PNG = "data:image/png;base64,"
MAX_FILE = 32 << 20
ANIMATIONS = {"gif": "GIF", "webp": "WEBP"}
SCALES = range(1, 9)


def folder(key):
    """Where the title screens of a game are, a file a language."""
    return sources.DATA / "studio" / key.replace("/", ".")


def _folder(platform, game):
    if f"{platform}/{game}" not in GAMES:
        raise LookupError(f"{platform}/{game}: not in the Studio")
    return folder(f"{platform}/{game}")


def _path(platform, game, language):
    if language not in {x["code"] for x in sources.languages()}:      # (the project's languages: translation/languages.json)
        raise ValueError("unknown language")
    return _folder(platform, game) / f"{language}.json"


def designs(platform, game):
    """The game's title screens, a language each: [{language, w, h, frames (their count), updated}]."""
    folder, out = _folder(platform, game), []
    for f in sorted(folder.glob("*.json")) if folder.is_dir() else ():
        try:
            d = json.loads(f.read_text("utf-8"))
            out.append({"language": d["language"], "w": d["w"], "h": d["h"], "frames": len(d["frames"]), "updated": d.get("updated", 0)})
        except (OSError, ValueError, KeyError, TypeError):
            continue                                         # (a file broken or not one of them: left alone)
    return out


def design_load(platform, game, language):
    return json.loads(_path(platform, game, language).read_text("utf-8"))


def _picture(png):
    """A PNG data URL checked (its bytes a PNG) -> it, else ValueError."""
    if not isinstance(png, str) or not png.startswith(PNG):
        raise ValueError("a frame is not a PNG picture")
    if base64.b64decode(png[len(PNG):len(PNG) + 24])[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("a frame is not a PNG picture")
    return png


def _whole(v, low, high):
    if not isinstance(v, int) or isinstance(v, bool) or not low <= v <= high:
        raise ValueError("wrong number")
    return v


def _items(items, layers, smooth=False):
    """A frame's elements checked -> [{id, png, x, y, layer, text}]; smooth (DQ IV, V, VI's drawings): each as big as it is shown too (w, h)."""
    if not isinstance(items, list) or len(items) > MAX_ITEMS or not all(isinstance(it, dict) for it in items):
        raise ValueError("wrong items")
    if any(it.get("layer", min(layers)) not in layers for it in items):
        raise ValueError("an element on no layer")
    return [{"id": _whole(it.get("id"), 1, 1 << 31), "png": _picture(it.get("png")), "x": _whole(it.get("x"), -MAX_SIDE, MAX_SIDE),
             "y": _whole(it.get("y"), -MAX_SIDE, MAX_SIDE), "layer": it.get("layer", min(layers)),
             **({"w": _whole(it.get("w"), 1, MAX_SIDE), "h": _whole(it.get("h"), 1, MAX_SIDE)} if smooth else {}),
             **({"text": _words(it["text"]) if smooth else _text(it["text"])} if "text" in it else {})} for it in items]


def _layers(layers):
    """The layers checked, from the bottom -> [{id, name, hidden, opacity}] (a name: only when the player gave one; opacity
    0-100, only when not 100)."""
    if not isinstance(layers, list) or not 0 < len(layers) <= MAX_LAYERS or not all(isinstance(lay, dict) for lay in layers):
        raise ValueError("wrong layers")
    out = []
    for lay in layers:
        name, hidden, opacity = lay.get("name"), lay.get("hidden", False), _whole(lay.get("opacity", 100), 0, 100)
        if (name is not None and (not isinstance(name, str) or len(name) > 60)) or not isinstance(hidden, bool):
            raise ValueError("wrong layer")
        out.append({"id": _whole(lay.get("id"), 1, 999), **({"name": name} if name else {}), **({"hidden": True} if hidden else {}),
                    **({"opacity": opacity} if opacity != 100 else {})})
    if len({lay["id"] for lay in out}) != len(out):
        raise ValueError("two layers of one number")
    return out


def _cels(frame, layers, first):
    """A frame's drawings, a layer each -> {layer: PNG} (a frame saved before the layers: its picture, the first one's)."""
    if not isinstance(frame, dict):
        raise ValueError("wrong frame")
    cels = frame["cels"] if "cels" in frame else {str(first): frame.get("png")}
    if not isinstance(cels, dict) or not all(isinstance(k, str) and k.isdigit() and int(k) in layers for k in cels):
        raise ValueError("a drawing of no layer")
    return {k: _picture(v) for k, v in cels.items()}


def _text(text):
    """A text element's words, colour (#rrggbb) and size (1-4) checked."""
    if not isinstance(text, dict) or not isinstance(text.get("value"), str) or len(text["value"]) > 500 \
            or not isinstance(text.get("color"), str) or not re.fullmatch(r"#[0-9A-Fa-f]{6}", text["color"]):
        raise ValueError("wrong text")
    return {"value": text["value"], "color": text["color"], "size": _whole(text.get("size"), 1, 4)}


def _words(text):
    """A text of a smooth drawing: its words and its look (hub/titles.py STYLE)."""
    from . import titles
    if not isinstance(text, dict) or not isinstance(text.get("value"), str) or len(text["value"]) > 500:
        raise ValueError("wrong text")
    return {"value": text["value"], "style": titles._style(text.get("style"), titles.STYLE["tap"])}


def checked(d, smooth=False):
    """A drawing checked: {w, h, layers, frames}; smooth: DQ IV, V and VI's (one frame, its elements at any size)."""
    d = d if isinstance(d, dict) else {}
    w, h, frames = d.get("w"), d.get("h"), d.get("frames")
    if not all(isinstance(v, int) and not isinstance(v, bool) and 0 < v <= MAX_SIDE for v in (w, h)):
        raise ValueError("wrong size")
    if not isinstance(frames, list) or not 0 < len(frames) <= MAX_FRAMES:
        raise ValueError("wrong frames")
    layers = _layers(d.get("layers", [{"id": 1}]))
    ids = {lay["id"] for lay in layers}
    clean = [{"cels": _cels(f, ids, layers[0]["id"]),
              "ms": max(1, min(MAX_MS, int(f["ms"]) if isinstance(f.get("ms"), (int, float)) and not isinstance(f.get("ms"), bool) else 100)),
              "items": _items(f.get("items", []), ids, smooth)} for f in frames]
    return {"w": w, "h": h, "layers": layers, "frames": clean}


def design_save(platform, game, language, design):
    """Saves the title screen of a language -> its summary (designs())."""
    out = {"format": FORMAT, "language": language, **checked(design), "updated": round(time.time(), 3)}
    path = _path(platform, game, language)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(out, separators=(",", ":")), "utf-8")
    os.replace(temporary, path)
    return {"language": language, "w": out["w"], "h": out["h"], "frames": len(out["frames"]), "updated": out["updated"]}


def design_remove(platform, game, language):
    path = _path(platform, game, language)
    if path.exists():
        path.unlink()
    return designs(platform, game)


def export_animation(name, frames, fmt="gif", scale=1):
    """An animation (frames: [{png, ms}]) saved as GIF or WebP, each pixel `scale` pixels -> {file, folder}."""
    from PIL import Image
    if fmt not in ANIMATIONS or scale not in SCALES or not isinstance(frames, list) or not 0 < len(frames) <= MAX_FRAMES:
        raise ValueError("wrong export")
    pics, times = [], []
    for f in frames:
        img = Image.open(io.BytesIO(base64.b64decode(_picture(f.get("png"))[len(PNG):]))).convert("RGBA")
        pics.append(img.resize((img.width * scale, img.height * scale), Image.NEAREST) if scale > 1 else img)
        times.append(max(20, min(MAX_MS, int(f.get("ms") or 100))))      # (GIF: 2 hundredths at least)
    from .gallery import image_path                       # (the same folder and names as the still pictures)
    path = image_path(name, fmt)
    more = {"disposal": 2} if fmt == "gif" else {"lossless": True}
    pics[0].save(path, ANIMATIONS[fmt], save_all=True, append_images=pics[1:], duration=times, loop=0, **more)
    return {"file": str(path), "folder": str(path.parent)}


def import_picture(data, w, h, animated):
    """A picture of the player (data: a data URL) -> {frames: [{png, ms}]} if it is what the title screen takes (an animated
    GIF when `animated`, else a PNG of one picture; w x h pixels), else {wrong: True}."""
    if not isinstance(data, str) or "," not in data or len(data) > MAX_FILE * 4 // 3 + 64 \
            or not all(isinstance(v, int) and not isinstance(v, bool) and 0 < v <= MAX_SIDE for v in (w, h)):
        raise ValueError("wrong picture")
    try:
        from PIL import Image
    except ImportError:
        raise RuntimeError("an imported picture needs Pillow (Settings › Dependencies: the title screen's modules)") from None
    try:
        img = Image.open(io.BytesIO(base64.b64decode(data.split(",", 1)[1], validate=True)))
        n = getattr(img, "n_frames", 1)
    except (ValueError, OSError):
        return {"wrong": True}
    if img.format != ("GIF" if animated else "PNG") or img.size != (w, h) or (n < 2 if animated else n != 1) or n > MAX_FRAMES:
        return {"wrong": True}
    frames = []
    for i in range(n):
        img.seek(i)
        out = io.BytesIO()
        img.convert("RGBA").save(out, "PNG")
        frames.append({"png": PNG + base64.b64encode(out.getvalue()).decode(), "ms": max(20, min(MAX_MS, int(img.info.get("duration") or 100)))})
    return {"frames": frames}


def in_game_on(game, mode):
    """The Play tab's option of a game for a game mode (progress.MODES: timed or not, each its own): its Studio title screens in
    the game (on unless turned off; the normal game of DQ IV, V and VI, the phone's: off unless turned on)."""
    from . import library
    usual = not (game.startswith("mobile/") and mode.startswith("normal"))
    return game in IN_GAME and (library.settings().get("studio_titles") or {}).get(game, {}).get(mode, usual) is not False


def in_game(platform, game, language, mode):
    """The title screen of `language` the game takes in `mode` (its file), or None."""
    if not in_game_on(f"{platform}/{game}", mode):
        return None
    path = _path(platform, game, language)
    return path if path.is_file() else None


def check(platform, game, language):
    """Whether the title screen of `language` goes into the game as it is (the NES's rules, the cartridge's room: as the exported
    ROM takes it) -> {ok: True} or {ok: False, kind, values}; None when the game takes none, or without its ROM."""
    if f"{platform}/{game}" not in IN_GAME:
        return None
    path, rom = _path(platform, game, language), sources.nes_rom()
    if not path.is_file() or rom is None:
        return None
    from ports.dw import patched_rom, studio_title
    from ports.dw.core.ppu import decode_tiles
    _, prg, chr_rom = patched_rom.parse(patched_rom.read_rom(rom)[0])
    try:
        studio_title.build(path, prg, decode_tiles(chr_rom), patched=True)
    except studio_title.TitleError as error:
        return {"ok": False, "kind": error.kind, "values": error.values}
    return {"ok": True}
