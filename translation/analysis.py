"""What each text of a game needs, by the game's translation method (games/catalog.json), from the cache of
translation/sources.py and the language pack. A report only: nothing is changed.

    python -m translation.analysis <game> [language]      e.g. mobile/dq5 fr-fr (default fr-fr)

Each text has a translation state: done (a translation that says something), to do, or nothing (none needed: the
English says nothing, nor does the text). official-alignment (DQ IV-VI mobile), its English against the official
version's (the DS):
    unchanged   the same English at the same key: the official text there fits
    moved       the same English at another key: its official text is there
    changed     another English at the same key: a decision is needed
    added       no such English in the official version (texts the port added, interface the port rewrote)
    removed     a text of the official version the port no longer has, at that key nor elsewhere
    no text     the English says nothing (only codes)
from-scratch (Dragon Warrior): the translation state, by kind of text.
"""
import copy, re, sys, zlib
from collections import Counter
from pathlib import Path

from . import sources
from .pack import PACKS, Pack, content, fields, pack_path, percent, translates

ENGLISH = ("unchanged", "moved", "changed", "added", "removed", "no text")
TRANSLATION = ("done", "to do", "nothing")
# glyphs of the DS fonts that stand for punctuation (tools/text_context.py of the DQ IV-VI patch)
DS_GLYPHS = {"ⓚⓛ": "—", "ⓗ": "‘", "ⓘ": "’", "ⓚ": "–", "ⓛ": "", "ⓠ": "!", "ⓡ": "?", "ⓢ": ":", "ⓣ": ";", "ⓐ": "!", "ⓑ": "?",
             "ⓥ": "«", "ⓦ": "»", "Ⓠ": "♪", "Ⓡ": "♫", "ⓙ": "’", "ⓓ": ".", "ⓕ": "“", "ⓖ": "”", "⒦": " "}
QUOTES = str.maketrans({"‘": "'", "’": "'", "“": '"', "”": '"', "\xa0": " "})


def english(source, official_en, canon=lambda t: t, moved=None):
    """{key: how its English stands against the official version's (ENGLISH)}. source: {key: English of the port};
    official_en: {key: English of the official version}; canon: the comparison form of an English text; moved: a
    dict to fill with {key: the other keys of the official version with the same English} for the texts moved. The texts
    removed come last, with the official version's keys (the port has no such key, or nothing there)."""
    where = {}
    for key, text in official_en.items():
        where.setdefault(canon(text), set()).add(key)
    out = {}
    for key, text in source.items():
        c = canon(text)
        if not content(text):
            out[key] = "no text"
        elif key in official_en and canon(official_en[key]) == c:
            out[key] = "unchanged"
        elif where.get(c, set()) - {key}:
            out[key] = "moved"
            if moved is not None:
                moved[key] = where[c] - {key}
        else:
            out[key] = "changed" if key in official_en else "added"
    here = {canon(text) for text in source.values()}
    return {**out, **{k: "removed" for k, text in official_en.items() if content(text) and not content(source.get(k, "")) and canon(text) not in here}}


def translation(entry, key, empty=(), silent=()):
    """The translation state of a text (TRANSLATION): done, a translation that says something (`pack.translates`: the
    official text, corrected or not, unless it says nothing (silent: the keys whose official text says nothing), or an
    own text); nothing, none needed (empty: the keys whose English says nothing); else to do (the patch keeps the
    English)."""
    if translates(entry, key, silent):
        return "done"
    return "nothing" if key in empty else "to do"


def dq456_canon(n):
    """The comparison form of an English text: neither the end code of a message (@c0@, @c2@...), nor the codes of a
    label (@4 of the DS, @1 of the mobile, its closing @), nor the DS's own glyphs for punctuation, nor the kind of
    quotes and spaces count as a change of its English."""
    P = sources.patch(n)

    def canon(text):
        text = re.sub(r"\r?\n?@c\d+@$", "", text)
        text = re.sub(r"@\d|@(?![0-9ab])", " ", text)
        for glyph, char in DS_GLYPHS.items():
            text = text.replace(glyph, char)
        text = P["en_canon"](text).translate(QUOTES)
        return re.sub(r"\s+", " ", text).strip()
    return canon


NEVER_SHOWN = ("b0999000", "b1090000")                   # (files of the DS alone: its tests of the codes, its actions' names in Japanese)


def dq456_english(game, doc):
    """(english() of a DQ IV-VI game, its texts moved: {key: the other keys}, {key: how much alike its English and the DS's are, in percent}), whatever the language: compared once until its
    texts change (seconds: kept on the disk). The port's own texts: not the game's, never moved to one of its keys."""
    def make():
        moved, canon = {}, dq456_canon(int(game.rsplit("dq", 1)[1]))
        source, ds = doc["source"], {k: v for k, v in doc["official"]["texts"]["en-us"].items() if not k.startswith(NEVER_SHOWN)}
        out = english(source, ds, canon, moved)
        for k in [k for k in moved if k.startswith(sources.PORT)]:
            moved.pop(k)
            out[k] = "added"
        return out, moved, {k: percent(canon(ds[k]), canon(source[k])) if how == "changed" else 100 for k, how in out.items() if how in ("unchanged", "moved", "changed")}
    return sources.kept(f"translation/{game}/english", sources.texts_stamp(game), make)


def pack_stats(path):
    """How far a pack is, counted once until it or its game's texts change (kept on the disk)."""
    path = Path(path)
    now = [sources.stamp(path), *sources.texts_stamp(f"{path.parent.parent.name}/{path.parent.name}")]
    return copy.deepcopy(sources.kept(f"packs/{zlib.crc32(str(path).encode()):08x}", now, lambda: _pack_stats(path)))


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
    return {"game": p.game, "language": p.language, "path": str(path), "count": count,
            "percent": int(100 * (count["total"] - count["none"]) / max(1, count["total"])),
            "received": PACKS not in path.resolve().parents}


def report(game, code="fr-fr"):
    t = sources.translatable()[game]["translation"]
    cache = sources.load(game)
    pack = Pack.load(pack_path(game, code)) if pack_path(game, code).exists() else Pack(game, code)
    empty, silent = sources.empty_keys(game), sources.silent_official(game, code)
    state = {k: translation(pack.texts.get(k), k, empty, silent) for k in cache["source"]}
    if t["method"] == "official-alignment":
        eng = dq456_english(game, cache)[0]
        return {"method": t["method"], "total": len(state), "table": Counter((eng[k], s) for k, s in state.items())}
    return {"method": t["method"], "total": len(state),
            "table": Counter((cache["info"].get(k, {}).get("kind", "?"), s) for k, s in state.items())}


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 2
    game, code = argv[1], (argv[2] if len(argv) > 2 else "fr-fr")
    r = report(game, code)
    print(f"{game} ({code}), method {r['method']}: {r['total']} texts")
    rows = ENGLISH if r["method"] == "official-alignment" else sorted({kind for kind, _ in r["table"]})
    print("%-10s" % "" + "".join("%9s" % s for s in TRANSLATION))
    for row in rows:
        print("%-10s" % row + "".join("%9d" % r["table"].get((row, s), 0) for s in TRANSLATION))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
