"""Language packs: the translation of one game into one language, as the translator decided it, and nothing from the
game itself. A pack is the file that is shared; the hub reads it to show the texts, to patch the game and to play.

    {
     "format": "dq-language-pack/2",
     "game": "mobile/dq5",
     "language": "fr-fr",
     "official": "ds/dq5",
     "texts": {
      "b0001000#3": {"official": true},
      "b0001000#4": {"official": "b0106000#593"},
      "b0001000#5": {"official": true, "edits": [["Bonjour", "Salut"]]},
      "b0005000#608": "@aPrince Harry@b............\\n@c0@",
      "b0005000#609": null
     }
    }

- `game`: `<platform>/<game>`, the ids of the data folder (data/games/<platform>/<game>/).
- `original` (optional, true): the language is one of the game's own: the texts are corrections of it, those corrected alone.
- `official` (optional): another version of the game the player owns, whose texts in the pack's language are official
  translations (the European DS ROM of DQ IV-VI); its texts are read from the player's file, never written in the pack.
- `texts`: every text of the game, in the game's order, one per line. A text is
  - null: not translated (the game's text stays);
  - a string: the translation, in the game's own notation (codes kept as they are);
  - an object: {"official": true} the official text of the same key, {"official": "<key>"} the official text of another
    key; with "edits": [[old, new], ...] corrections of that official text (each old part found once in it, all
    replaced together); or {"text": ...} a translation; and optionally "proposal" (a text suggested, not applied) and
    "note".
"""
import difflib, json, re
from pathlib import Path

FORMAT = "dq-language-pack/2"
PACKS = Path(__file__).resolve().parent / "packs"           # the packs of the repository: translation/packs/<platform>/<game>/<code>.json
_FIELDS = {"text", "official", "edits", "proposal", "note"}


def sort_key(key):
    """Natural order: numbers compared as numbers (b0005000#9 before b0005000#10, dialog.2 before dialog.10)."""
    return [int(p) if p.isdigit() else p for p in re.split(r"(\d+)", key)]


# --- one entry ---
def normalize(entry):
    """The shortest form of an entry: None when nothing is decided, a string for a translation alone."""
    if isinstance(entry, dict):
        e = {k: v for k, v in entry.items() if v not in (None, "", [])}
        if not e:
            return None
        if set(e) == {"text"}:
            return e["text"]
        return e
    return entry or None


def fields(entry):
    """The entry as an object (never None)."""
    if entry is None:
        return {}
    if isinstance(entry, str):
        return {"text": entry}
    return dict(entry)


# the codes that frame a text of DQ IV-VI: @a speaker @b, @1 label @, the fields of a name (@0...@9), the end of a
# message (@c0@), the mark some labels start with
TAGS = re.compile(r"(?:\r?\n@c\d+@|@c\d+@|@[0-9ab]?|[\ufffd\xfe])+")       # (no other letter follows a code)


def content(text):
    """What a text says, without the codes that frame it (one space where they were)."""
    return re.sub(r"\s+", " ", TAGS.sub(" ", str(text or ""))).strip()


def translates(entry, key="", silent=()):
    """An entry gives a translation: the official text (corrected, or one that is not silent: keys whose official text
    says nothing), or an own text, even one left empty on purpose (saved empty, it is done)."""
    f = fields(entry)
    if "official" in f:
        return bool(f.get("edits")) or official_key(entry, key) not in silent
    return f.get("text") is not None


def own_text(entry):
    return fields(entry).get("text")


def official_key(entry, key):
    """The key whose official text the entry takes, or None."""
    ref = fields(entry).get("official")
    if not ref:
        return None
    return key if ref is True else ref


# --- corrections of an official text ---
_TOKEN = re.compile(r"\w+|\s+|.", re.S)


def apply_edits(text, edits):
    """The official text with its corrections: each old part must be found exactly once in it, the parts must not
    overlap; all are replaced together. None when one cannot be applied (the official text is not the expected one)."""
    spans = []
    for old, new in edits:
        i = text.find(old)
        if not old or i < 0 or text.find(old, i + 1) >= 0:
            return None
        spans.append((i, i + len(old), new))
    out, pos = [], 0
    for s, e, new in sorted(spans):
        if s < pos:
            return None
        out += [text[pos:s], new]
        pos = e
    return "".join(out + [text[pos:]])


def make_edits(base, text):
    """The corrections that turn the official text base into text: [[old, new], ...], each old part the smallest piece
    of base around a change (whole words) that is found only once in it. [] when they are equal."""
    if base == text:
        return []
    a, b = _TOKEN.findall(base), _TOKEN.findall(text)
    ops = difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes()
    off = [0]
    for t in a:
        off.append(off[-1] + len(t))
    left, right = {}, {}                          # token boundary of base -> token boundary of text (both sides)
    for tag, i1, i2, j1, j2 in ops:
        if tag == "equal":
            for k in range(i2 - i1 + 1):
                left.setdefault(i1 + k, j1 + k)
                right[i1 + k] = j1 + k
        else:
            left[i1] = min(left.get(i1, j1), j1)
            right[i2] = max(right.get(i2, j2), j2)
    valid = lambda i: i in left and i in right

    def unique(lo, hi):
        old = base[off[lo]:off[hi]]
        i = base.find(old)
        return bool(old) and base.find(old, i + 1) < 0

    spans = []
    for tag, i1, i2, j1, j2 in ops:
        if tag == "equal":
            continue
        lo, hi = i1, i2
        while True:
            if spans and lo <= spans[-1][1] + 2:            # close to the previous change (a space, a word): one edit
                plo, phi = spans.pop()
                lo, hi = min(lo, plo), max(hi, phi)
            if unique(lo, hi):
                break
            grow_right = hi < len(a) and (lo == 0 or (hi - i2) < (i1 - lo))      # the word before first, then after
            if grow_right:
                hi += 1
                while hi < len(a) and not valid(hi):
                    hi += 1
            elif lo > 0:
                lo -= 1
                while lo > 0 and not valid(lo):
                    lo -= 1
            else:
                break
        spans.append((lo, hi))
    edits = [[base[off[lo]:off[hi]], "".join(b[left[lo]:right[hi]])] for lo, hi in spans]
    if apply_edits(base, edits) != text:
        raise ValueError("corrections not found")
    return edits


_CODES = re.compile(r"@[0-9a-z]@?|@|%[A-Za-z]\d*|[㈡㈢]")             # the games' notation (speaker, fields, names, bubbles)


def similar(base, text):
    """How close a text is to an official text, 0 to 1: its words (codes of the game's notation left out)."""
    words = lambda s: re.findall(r"\w+|[^\w\s]", _CODES.sub(" ", s))
    return difflib.SequenceMatcher(None, words(base), words(text), autojunk=False).ratio()


def percent(base, text):
    """How much alike two texts are, by their words (similar): 100 when they say the same, never otherwise (a capital: 99)."""
    a, b = content(base), content(text)
    return 100 if a == b else min(99, round(100 * similar(a.lower(), b.lower())))


class Pack:
    def __init__(self, game, language, texts=None, official=None, original=False):
        self.game, self.language, self.official, self.original = game, language, official, original
        self.texts = {}                                     # key -> entry, in the game's order
        for key, entry in (texts or {}).items():
            self.texts[key] = normalize(entry)

    def set(self, key, entry):
        self.texts[key] = normalize(entry)

    def validate(self):
        """The problems of the pack, as messages (empty: valid)."""
        out = []
        if not re.fullmatch(r"[a-z0-9]+/[a-z0-9-]+", self.game or ""):
            out.append("game: <platform>/<game> expected, got %r" % self.game)
        if not re.fullmatch(r"[a-z]{2}-[a-z]{2}", self.language or ""):
            out.append("language: a code such as fr-fr expected, got %r" % self.language)
        for key, entry in self.texts.items():
            if entry is None or isinstance(entry, str):
                continue
            if not isinstance(entry, dict):
                out.append("%s: null, a text or an object expected" % key)
                continue
            extra = set(entry) - _FIELDS
            if extra:
                out.append("%s: unknown fields %s" % (key, sorted(extra)))
            if "text" in entry and "official" in entry:
                out.append("%s: text and official together" % key)
            if "official" in entry:
                if not self.official:
                    out.append("%s: official text, but the pack names no official version" % key)
                if entry["official"] is not True and not isinstance(entry["official"], str):
                    out.append("%s: official must be true or a key" % key)
            if "edits" in entry:
                if "official" not in entry:
                    out.append("%s: edits without an official text" % key)
                if not isinstance(entry["edits"], list) or not all(
                        isinstance(p, list) and len(p) == 2 and all(isinstance(x, str) for x in p) and p[0] for p in entry["edits"]):
                    out.append("%s: edits must be [[old, new], ...]" % key)
            for f in ("text", "proposal", "note"):
                if f in entry and not isinstance(entry[f], str):
                    out.append("%s: %s must be text" % (key, f))
        return out

    # --- files ---
    def dumps(self):
        head = {"format": FORMAT, "game": self.game, "language": self.language}
        if self.official:
            head["official"] = self.official
        if self.original:
            head["original"] = True
        lines = ["{"] + [" %s: %s," % (json.dumps(k), json.dumps(v, ensure_ascii=False)) for k, v in head.items()] + [' "texts": {']
        keys = [k for k, e in self.texts.items() if e is not None or not self.original]
        for i, k in enumerate(keys):
            lines.append("  %s: %s%s" % (json.dumps(k), json.dumps(self.texts[k], ensure_ascii=False), "," if i < len(keys) - 1 else ""))
        return "\n".join(lines + [" }", "}"]) + "\n"

    def save(self, path):
        problems = self.validate()
        if problems:
            raise ValueError("invalid pack: " + "; ".join(problems[:5]))
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(self.dumps())

    @classmethod
    def loads(cls, s):
        d = json.loads(s)
        if d.get("format") != FORMAT:
            raise ValueError("not a language pack (%s expected): %r" % (FORMAT, d.get("format")))
        return cls(d["game"], d["language"], d.get("texts", {}), d.get("official"), bool(d.get("original")))

    @classmethod
    def load(cls, path):
        with open(path, encoding="utf-8") as f:
            return cls.loads(f.read())


def pack_path(game, code):
    return PACKS / game / f"{code}.json"


def corrected(game, code):
    """{key: text}: what the player corrected in a game's own texts, in one of its languages (a pack that says "original"); {} without any."""
    path = pack_path(game, code)
    p = Pack.load(path) if path.is_file() else None
    return {k: own_text(e) for k, e in p.texts.items() if own_text(e)} if p and p.original else {}
