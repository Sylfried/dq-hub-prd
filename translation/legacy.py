"""The language packs -> the files the ports read at each launch. The workshop writes them after every change.

- Dragon Warrior (ports/dw/languages/<code>.json): their "game" part, and their "menus", the port's own
  texts, the pack's "port.<key>". The corrections of a game's own texts (a pack "original"): the "game" of en-us.json for
  Dragon Warrior, of ja-jp.json for Dragon Quest (Famicom), no more there once the last one is taken back; its menus are the
  port's, never a pack's.
- DQ IV, V, VI (ports/dq456/languages/<game>/<code>.json, each game its own): their "entries", the
  port's own texts, the pack's "port.<key>", for the languages a pack has. Their game texts: the patch
  reads the pack itself (build_patch.py --pack).

    python -m translation.legacy export    packs -> the ports' files
    python -m translation.legacy import    the ports' files -> packs (after a change made in them)
    python -m translation.legacy check     exit 1 if the ports' files do not hold what the packs say
"""
import json, sys
from pathlib import Path

from .pack import Pack, own_text, pack_path, sort_key
from .sources import DQ456_ENGLISH_ONLY, DQ456_LANGUAGES, PORT, PORTS, original_languages

ROOT = Path(__file__).resolve().parent.parent
DW_LANGUAGES = PORTS / "dw" / "languages"
DQ456_GAMES = ("dq4", "dq5", "dq6")
DW_OWN = {code: game for game in ("nes/dq1", "famicom/dq1") for code in original_languages(game)}        # (the ROMs' own languages: that game's corrections)


def dw_to_pack(doc, code):
    """A pack from a language file of the port: every key of its "game" part, in its order, then its "menus" as
    "port.<key>" (empty text: null); in a ROM's own language, its corrections."""
    if code in DW_OWN:
        return Pack(DW_OWN[code], code, {e["key"]: e["text"] or None for e in doc.get("game", [])}, original=True)
    return Pack("nes/dq1", code, {**{e["key"]: e["text"] or None for e in doc.get("game", [])},
                                  **{PORT + e["key"]: e["text"] or None for e in doc.get("menus", [])}})


def _english_menus():
    try:
        return json.loads((DW_LANGUAGES / "en-us.json").read_text("utf-8"))["menus"]
    except (OSError, ValueError, KeyError):
        return []


def dw_into_document(p, doc):
    """The language file with its "game" part and its "menus" from the pack: same keys in the same order (empty text:
    not translated, the port shows the English), the pack's new keys at the end (a menu: as the English file has it)."""
    texts = {k: own_text(e) for k, e in p.texts.items() if own_text(e)}
    if p.original:
        return {**{k: v for k, v in doc.items() if k != "game"}, **({"game": [{"key": k, "text": t} for k, t in texts.items()]} if texts else {})}
    port = {k[len(PORT):]: texts.pop(k) for k in [k for k in texts if k.startswith(PORT)]}
    game = [{"key": e["key"], "text": texts.pop(e["key"], "")} for e in doc.get("game", [])]
    game += [{"key": k, "text": texts[k]} for k in sorted(texts, key=sort_key)]
    menus = [{**e, "text": port.pop(e["key"], "")} for e in doc.get("menus", [])]
    menus += [{**e, "text": port.pop(e["key"])} for e in _english_menus() if e["key"] in port]
    return {**doc, "game": game, "menus": menus}


def dw_dumps(doc):
    """The layout of the port's language files (tools/translation_sheet.py)."""
    lines = ["{", f' "name": {json.dumps(doc["name"], ensure_ascii=False)},', f' "help": {json.dumps(doc["help"], ensure_ascii=False)},']
    sections = [s for s in ("menus", "game") if s in doc]
    for n, section in enumerate(sections):
        entries = [f"  {json.dumps(e, ensure_ascii=False)}," for e in doc[section]]
        if entries:
            entries[-1] = entries[-1].rstrip(",")
        lines += [f' "{section}": ['] + entries + [" ]," if n < len(sections) - 1 else " ]"]
    return "\n".join(lines + ["}", ""])


def _dw_packs():
    """[(code, the pack's path)] of the port's language files that hold a game's texts, or have a pack."""
    of = lambda code: pack_path(DW_OWN.get(code, "nes/dq1"), code)
    return sorted((p.stem, of(p.stem)) for p in DW_LANGUAGES.glob("*.json") if "game" in json.loads(p.read_text("utf-8")) or p.stem in DW_OWN and of(p.stem).is_file())


def current():
    """{pack path: Pack} built from the port's files."""
    return {path: dw_to_pack(json.loads((DW_LANGUAGES / f"{code}.json").read_text("utf-8")), code) for code, path in _dw_packs()}


# --- DQ IV, V, VI: the port's own texts of each game ---
def dq456_files():
    """[(game, code, the port's file)] of the languages a DQ IV-VI pack and the port's files both have (the game's own aside: their packs hold no text of the port)."""
    return [(f"mobile/{g}", f.stem, f) for g in DQ456_GAMES for f in sorted((DQ456_LANGUAGES / g).glob("*.json"))
            if f.stem not in original_languages(f"mobile/{g}") and pack_path(f"mobile/{g}", f.stem).exists()]


def dq456_port_texts(doc):
    """{"port.<key>": text or None} of a port's language file (its "entries", those translated)."""
    return {PORT + e["key"]: e["text"] or None for e in doc.get("entries", []) if not e["key"].startswith(DQ456_ENGLISH_ONLY)}


def dq456_into_document(p, doc):
    """The port's language file with its texts from the pack's "port.<key>": same keys in the same order (empty: the port
    shows the English)."""
    port = {k[len(PORT):]: own_text(e) for k, e in p.texts.items() if k.startswith(PORT) and own_text(e)}
    return {**doc, "entries": [{**e, "text": port.get(e["key"], "")} for e in doc.get("entries", [])]}


def dq456_dumps(doc):
    """The layout the port writes its language files in (ports/dq456/language.py write_file)."""
    js = lambda v: json.dumps(v, ensure_ascii=False)
    body = ['  {"key": %s, "en": %s, "text": %s}' % (js(e["key"]), js(e["en"]), js(e["text"])) for e in doc["entries"]]
    return "\n".join(['{', ' "name": %s,' % js(doc["name"]), ' "flag": %s,' % js(doc["flag"]), ' "help": %s,' % js(doc["help"]), ' "entries": ['] +
                     [x + ',' for x in body[:-1]] + body[-1:] + [' ]', '}']) + "\n"


def _files(game=None, code=None):
    """[(the port's file, its document from the pack, the document as it is, its layout)] of every port file a pack writes
    (only those of one game and language: after a change in the workshop)."""
    out = []
    for c, path in _dw_packs():
        if code in (None, c) and game in (None, DW_OWN.get(c, "nes/dq1")):
            f = DW_LANGUAGES / f"{c}.json"
            doc = json.loads(f.read_text("utf-8"))
            p = Pack.load(path) if path.is_file() or c not in DW_OWN else Pack(DW_OWN[c], c, original=True)      # (the last correction taken back)
            out.append((f, dw_into_document(p, doc), doc, dw_dumps))
    for g, c, f in dq456_files():
        if game in (None, g) and code in (None, c):
            doc = json.loads(f.read_text("utf-8"))
            out.append((f, dq456_into_document(Pack.load(pack_path(g, c)), doc), doc, dq456_dumps))
    return out


def check():
    """Differences between the packs and the ports' files, as messages."""
    return [f"{f.relative_to(ROOT)} differs from its pack" for f, new, doc, _ in _files() if new != doc]


def export(game=None, code=None):
    for f, new, doc, dumps in _files(game, code):
        if new != doc:
            f.write_text(dumps(new), "utf-8", newline="\n")
            print("written:", f.relative_to(ROOT))


def main(argv):
    action = argv[1] if len(argv) > 1 else ""
    if action == "import":
        for path, p in current().items():
            if path.exists():                               # keep what only the pack holds (proposals, notes)
                old = Pack.load(path)
                for k, e in old.texts.items():
                    if isinstance(e, dict) and ("proposal" in e or "note" in e) and k in p.texts:
                        p.set(k, {**{f: e[f] for f in ("proposal", "note") if f in e}, **({"text": p.texts[k]} if p.texts[k] else {})})
            path.parent.mkdir(parents=True, exist_ok=True)
            if p.original and not any(p.texts.values()):
                path.unlink(missing_ok=True)
                continue
            p.save(path)
            print(f"{path.relative_to(ROOT)}: {len(p.texts)} texts")
        for game, code, f in dq456_files():                 # (DQ IV-VI: the port's texts alone; the game's own stay as they are)
            path, p = pack_path(game, code), Pack.load(pack_path(game, code))
            for k, text in dq456_port_texts(json.loads(f.read_text("utf-8"))).items():
                old = p.texts.get(k)
                if isinstance(old, dict) and ("proposal" in old or "note" in old):
                    p.set(k, {**{x: old[x] for x in ("proposal", "note") if x in old}, **({"text": text} if text else {})})
                else:
                    p.set(k, text)
            p.save(path)
            print(f"{path.relative_to(ROOT)}: {len(p.texts)} texts")
    elif action == "export":
        export()
    elif action == "check":
        problems = check()
        print("\n".join(problems) or "The port's files hold what the packs say.")
        return 1 if problems else 0
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
