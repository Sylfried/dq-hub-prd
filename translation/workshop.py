"""The translation workshop, without its screen: one project per game and language (its language pack, the source texts
and official references of translation/sources.py, the game's method), and what the screen asks of it.

The pack is the only file the workshop writes (and, for Dragon Warrior, the port's language file: translation/legacy.py).
For DQ IV-VI in French, the texts shown as the game will show them come from the patch itself (build_patch.py, read
with the player's ROM and APK): the same code builds the patch, so the screen and the game cannot disagree.
"""
import json, re, struct, zipfile
from collections import Counter

from . import checks, legacy, sources
from .analysis import ENGLISH, TRANSLATION, dq456_canon, dq456_english, pack_stats, translation
from .pack import TAGS, Pack, apply_edits, content, fields, make_edits, official_key, own_text, pack_path, similar

_LEGACY = {"nes/dq1", "mobile/dq4", "mobile/dq5", "mobile/dq6"}   # (the games whose ports' files a change writes: translation/legacy.py)
ON_CHANGE = []                     # f(game, language, key, entry before, entry after) after each change saved (the hub notes its own texts')
NEAR, MAX_EDITS = 0.7, 4             # a text this close to the official one (by words), in at most 4 pieces: official + corrections


def _plain(text):
    return re.sub(r"^@a[^@]*@b|\n?@c\d+@$|@$", "", text or "").strip()


def technical(text):
    """A technical term: what the text says has no word (no two lowercase letters in a row): digits, signs, symbols,
    capitals and abbreviations (0, ???, ⑪, HP, G, Lv.). The editor offers it as the mobile has it."""
    said = content(text)
    return bool(said) and not any(a.islower() and b.islower() for a, b in zip(said, said[1:]))


def language_name(code):
    return next((x["native"] for x in sources.languages() if x["code"] == code), code)


# --- the editor's form: the parts of a text the translator types, without the codes the game always has ---
_DIALOG = re.compile(r"@a([^@]*)@b(.*?)(\r?\n@c\d+@)", re.S)

# DQ IV-VI, what the game's code says (libdqNcore.so and the Unity data of the APK). The messages (files
# b0...) are drawn by the game's TextCanvas with English.font, the only font it loads in English (Large.font is the
# Japanese one); its message windows break their lines themselves (CTextAutoReturn) at 410 units (field, shops) or 470
# (battle). The menus and lists (files b1...) are drawn by Unity with the bitmap font SE-GARRIR (data.unity3d), whose
# widths the game keeps in FONTINFO1.dat to size them.
# What the editor offers beside the keyboard, where the font of the place has it: the language's letters that a keyboard hardly gives, the signs, the game's own.
LETTERS = {"fr": "ÉÈÊËÀÂÇÎÏÔÙÛÜŸŒÆœæ", "de": "ÄÖÜß„“‚‘", "es": "ÁÉÍÓÚÜÑ¡¿", "it": "ÀÈÉÌÒÙ", "pt": "ÁÂÃÀÇÉÊÍÓÔÕÚ"}
SIGNS, GAME_SIGNS = "«»“”‘’–—•°×½¼¾", "♪♫★☆♛▼ⒸⒹⓅяиЯИдД"
# The DS's own signs, which its font draws and the phone writes otherwise: what they say (the figures: read at the same texts of the phone).
DS_SIGNS = {"ⓚⓛ": "—", "ⓗ": "‘", "ⓘ": "’", "ⓙ": "'", "ⓕ": "“", "ⓖ": "”", "ⓓ": ";", "Ⓠ": "♪", "Ⓡ": "♫", "⒦": " ", "⑪": "G", "⑫": "HP", "⑬": "MP", "⑭": "LV", "⑮": "Exp.", "⑯": "E", "⑰": "+", "⑱": "P",
            "⑴": "G", "⑵": "PV", "⑶": "PM", "⑷": "NV.", "⑸": "Exp.", "⑹": "E", "⑺": "+", "⑻": "P"}
_DS_SIGN = re.compile("|".join(DS_SIGNS))
_BATTLE = {4: ("b0801000",), 5: ("b0801000",), 6: ("b0801000", "b0802000")}
_MENU_FONT = {}
# The window a menu text shows in, in the hub's words: win.<its name>, but those the hub names already, or that go by one name.
_WINDOWS = {"SlimeRace": "mg.race", "SlimeTouch": "mg.touch", "Sugoroku": "mg.tnt", "BattleSlime": "mg.slimopolis", "Contest": "mg.contest", "Curling": "mg.curling", "FightStadium": "mg.arena", "Dama": "tip.job",
            "MonG": "gl.svc.keeper", "MonsG": "gl.svc.keeper", "Museum": "music.mobile.dq5.30", "BlackSmith": "sfx.mobile.dq6.111", "ChangeName": "win.ChangeName", "TargetCharaList": "win.TargetCharaList",
            "NENE": "win.TorunekoMiseban", "Network": None}


def window_word(name):
    """What the hub calls a window of the game (a key of its texts), or None."""
    return next((w for start, w in _WINDOWS.items() if name.startswith(start)), "win." + name)


def _text_places(n):
    """{"texts": {key: [place]}, "lists": {file: [place]}}: where DQ n shows a menu text, and the room it has there ({"window", "type", "cell", "kind":
    "button" or "cell", "align": 0 from the left, 1 in the middle, 2 up to the right, "width" and "height" in the menus' font pixels, "lines"}), as the port reads it from the game when it is prepared
    (ports/dq456/layout/text_rooms.py, ui_text_rooms.json in its cache); {} before."""
    path = _rooms_file(n)

    def read():
        try:
            return json.loads(path.read_text("utf-8"))
        except (OSError, ValueError):
            return {}
    return sources.latest(("rooms", n), sources.stamp(path), read)


def _rooms_file(n):
    return sources.DATA / "cache" / "ports" / f"dq{n}" / "ui_text_rooms.json"


_LABEL = re.compile(r"([^@]*)((?:@\d[^@]*)+)@", re.S)


def ds_shown(text):
    """A text of the DS as it is read there: its own signs as plain ones (DS_SIGNS)."""
    return _DS_SIGN.sub(lambda m: DS_SIGNS[m.group()], text or "")


def split_form(text, like=""):
    """{kind: "dialog", who, body, end} for a message (@a who @b body \n@c0@), {kind: "fields", prefix, fields: [[n, value]]}
    for a label (@1 text @, or the fields @0 @2... of a name), else {kind: "raw", text}. like: the source text, whose shape
    an empty text takes."""
    text = text or ""
    m = _DIALOG.fullmatch(text) or (not text and _DIALOG.fullmatch(like))
    if m:
        return {"kind": "dialog", "who": m.group(1), "body": m.group(2) if text else "", "end": m.group(3)}
    m = _LABEL.fullmatch(text) or (not text and _LABEL.fullmatch(like))
    if m:
        return {"kind": "fields", "prefix": m.group(1), "fields": [[n, v] for n, v in re.findall(r"@(\d)([^@]*)", m.group(2))]}
    shape = text or like
    if TAGS.search(shape):                                  # other codes: the words between them, in their places
        tags = TAGS.findall(shape)
        parts = TAGS.split(shape) if text else [""] * (len(tags) + 1)
        said = [i for i, x in enumerate(TAGS.split(shape)) if x.strip()]
        return {"kind": "parts", "tags": tags, "parts": parts, "shown": said or [len(parts) - 1]}
    return {"kind": "raw", "text": text}


# The codes of a DQ IV-VI text the translator never types (what the game's code does with them,
# libdqNcore.so: ardq::MessageMacro::processMessage, ardq::TextAPI::getMessage, CTextAutoReturn::AutoReturn):
# - variants %A0120%X…%Y…%Z (the game keeps one: for one hero, one count...): ⟨…|…⟩, their conditions (A0120) kept
#   aside in the form ("conds", in order; "conds_en": the English's);
# - names %a000090 (what the game puts there: a name, a number): {hero}, {name}, {name 2}, {number} in the words of
#   the hub's language; %0 before one (the game puts its first letter in capital): {Hero}, {Name}; the form keeps
#   "names": {token: code}, those of the English too;
# - %3 at the start and %4 at the end of a narration (a wider window; each bubble between them: "wrap"), %0 at the
#   start with no name after it: kept aside ("lead", "tail"); another %0 not before a name: ^;
# - " ;", the line break of a label: a new line ("break": how the English writes it); "$", where a long name may be cut: ‧.
_VAR = re.compile(r"%([A-Z]\d*)%X|%Y|%Z")
_NAMES = re.compile(r"(%0)?(%a\d{5,6})")
_TOKEN = re.compile(r"\{([^{}\n]+)\}")
_LEAD = re.compile(r"^(?:\s*(?:%3|%0(?!%a)))+")
_TAIL = re.compile(r"%4\s*$")
CUT = "‧"
_LABEL_BREAK = r"[ \t]*\r?\n?[ \t]*;|\r?\n"
WORDS = {"name": "name", "hero": "hero", "number": "number"}
NUMBERS = {"0430", "0770", "0810", "0820", "0821", "0822", "0823", "0824", "0825", "0826", "0827", "0828", "0829",
           "0840", "0850", "0860"}                       # (the patch's NUMERIC_VARS: names that are numbers)


# One side of a variant shows, and one alone of the variants that follow one another for a name's gender (%A0120%X…%Z%B0120%X…%Z).
_SIDES = r"%[{}]\d*%X((?:(?!%[A-Z]\d*%X|%Z).)*)%Z"             # (the innermost: a side may hold others)
_SHOWN = re.compile(f"(?:{_SIDES.format('ABCQ')})+|{_SIDES.format('A-Z')}", re.S)


def widest_sides(text, width):
    """A text with the widest side alone of each of its variants."""
    while m := _SHOWN.search(text):
        text = text[:m.start()] + max((s for b in re.findall(_SIDES.format("A-Z"), m.group(0), re.S) for s in b.split("%Y")), key=width) + text[m.end():]
    return text


def _pieces(form):
    """The texts of a form the translator edits, by name: [(field, index), text]."""
    out = [(("who", None), form["who"])] if form.get("who") else []
    out += [((n, None), form[n]) for n in ("body", "text") if n in form]
    out += [(("fields", i), v) for i, (_, v) in enumerate(form.get("fields", []))]
    out += [(("parts", i), v) for i, v in enumerate(form.get("parts", []))]
    return out


def _put(form, pieces):
    form = dict(form)
    for (name, i), text in pieces:
        if i is None:
            form[name] = text
        elif name == "fields":
            form["fields"] = [[n, text if j == i else v] for j, (n, v) in enumerate(form["fields"])]
        else:
            form["parts"] = [text if j == i else v for j, v in enumerate(form["parts"])]
    return form


def french_spaces(text):
    """The non-breaking spaces the game expects in a French message (it breaks a line at a normal space only:
    CTextAutoReturn; the patch draws them as a space): before ! ? : ; », after «; never the space after the mark "*:" of
    a character. Not in the menus: there SE-GARRIR draws a wider one, and the official texts put a normal space."""
    text = re.sub(r"(?<!\*:) (?=[!?:;»])", "\u00a0", text)
    return re.sub(r"(?<=«) ", "\u00a0", text)


def name_tokens(texts, words=None):
    """{token: code} of the names of texts (the English first), in the order they come: {hero}, {number}, {name}, and
    {name 2}... when there are several of a kind."""
    words = {**WORDS, **(words or {})}
    codes = []
    for text in texts:
        for m in _NAMES.finditer(text or ""):
            if m.group(2) not in codes:
                codes.append(m.group(2))
    kind = lambda c: "hero" if c[-4:] == "0090" else "number" if c[-4:] in NUMBERS else "name"
    count = Counter(kind(c) for c in codes)
    seen, names = Counter(), {}
    for c in codes:
        k = kind(c)
        seen[k] += 1
        names["{%s}" % (words[k] + (" %d" % seen[k] if count[k] > 1 else ""))] = c
    return names


def capital(token):
    """The token of a name the game writes with a capital (%0): {Name}; {^名前} where the word has no capital."""
    up = token[:2].upper() + token[2:]
    return up if up != token else "{^" + token[1:]


def hide_codes(form, english="", words=None):
    """The form with what the translator types instead of the codes (see above); the English gives the names and
    the conditions a text without them can take."""
    words = {**WORDS, **(words or {})}
    pieces = _pieces(form)
    out = dict(form)
    # %3 … %4 (narration; each bubble of one between them), %0 at the start with no name after it
    body = "body" if "body" in out else ("text" if "text" in out else None)
    if body:
        en = _DIALOG.fullmatch(english)
        en_body = en.group(2) if en else english
        text, empty = out[body], not out[body].strip()
        lead = (_LEAD.match(en_body if empty else text) or [""])[0]
        tail = (_TAIL.search(en_body if empty else text) or [""])[0]
        wrap = "%4\n㈡\n%3" in (en_body if empty else text)
        if lead or tail or wrap:
            if not empty:
                text = text[len(lead):len(text) - len(tail)]
            out["lead"], out["tail"], out["wrap"] = lead, tail, wrap
            out[body] = text.replace("%4\n㈡\n%3", "\n㈡\n")
    pieces = _pieces(out)
    # names
    names = name_tokens([english] + [t for _, t in pieces], words)
    token = {c: t for t, c in names.items()}

    def hide(text):
        text = _NAMES.sub(lambda m: capital(token[m.group(2)]) if m.group(1) else token[m.group(2)], text)
        text = text.replace("%0", "^")                    # (another %0: ^, the capital of what follows)
        def rep(m):
            if m.group(1):
                conds.append(m.group(1))
                return "⟨"
            return "|" if m.group(0) == "%Y" else "⟩"
        return _VAR.sub(rep, text)
    conds = []
    out = _put(out, [(where, hide(text)) for where, text in pieces])
    if names:
        out["names"] = names
    if any("^" in t for _, t in _pieces(out)):
        out["caret"] = True
    en_conds = [m.group(1) for m in _VAR.finditer(english) if m.group(1)]
    if conds or en_conds:
        out["conds"], out["conds_en"] = conds or en_conds, en_conds
    if out["kind"] == "fields":                         # (a label's line break, " ;" or a new line as its English has it: typed as a new line)
        own = next((m for m in re.finditer(r"([^\s;])?(" + _LABEL_BREAK + ")", english) if m.group(1) != "-"), None)
        out["break"] = " ;" if not own or own.group(2) == ";" and (own.group(1) or "").isalnum() else own.group(2)
        out["fields"] = [[n, re.sub(_LABEL_BREAK, "\n", v).replace("$", CUT)] for n, v in out["fields"]]
    return out


def _show_names(text, names):
    """The tokens of a text back to their codes ({Name}, {^名前}: %0 and the code); an unknown {…} stays as it is."""
    exact, low = {}, {}
    for t, c in names.items():
        exact[t], exact[capital(t)] = c, "%0" + c
        low[t.lower()] = c

    def rep(m):
        t = m.group(0)
        if t in exact:
            return exact[t]
        c = low.get("{" + m.group(1).lstrip("^").lower() + "}")
        return ("%0" if m.group(1).startswith("^") else "") + c if c else t
    return _TOKEN.sub(rep, text)


def _show_variants(texts, form):
    """The texts of a form with their variants as the game writes them (the inverse of hide_codes)."""
    marks = sum(t.count("⟨") for t in texts)
    conds = form["conds"] if marks <= len(form["conds"]) else form.get("conds_en", [])
    if marks > len(conds):
        raise ValueError("%d variants ⟨…⟩, the English has %d" % (marks, len(form.get("conds_en", []))))
    out, k = [], 0
    for text in texts:
        res, depth = [], 0
        for ch in text:
            if ch == "⟨":
                res.append("%" + conds[k] + "%X")
                k += 1
                depth += 1
            elif ch == "⟩" and depth:
                res.append("%Z")
                depth -= 1
            elif ch == "|" and depth:
                res.append("%Y")
            else:
                res.append(ch)
        out.append("".join(res))
    return out


def show_codes(form):
    """The form with the codes of its text again (the inverse of hide_codes)."""
    if "break" in form:
        form = {k: v for k, v in form.items() if k != "break"} | {"fields": [[n, re.sub(r"(-?)[ \t]*\r?\n[ \t]*", lambda m: "-;" if m[1] else form["break"], v.strip("\r\n")).replace(CUT, "$")] for n, v in form["fields"]]}      # (after a hyphen: no space)
    if not any(k in form for k in ("conds", "names", "lead", "tail", "wrap", "caret")):
        return form
    pieces = _pieces(form)
    texts = [t for _, t in pieces]
    if "names" in form:
        texts = [_show_names(t, form["names"]) for t in texts]
    texts = [t.replace("^", "%0") for t in texts]
    if "conds" in form:
        texts = _show_variants(texts, form)
    out = _put(form, list(zip([w for w, _ in pieces], texts)))
    body = "body" if "body" in out else ("text" if "text" in out else None)
    if body and out[body].strip():
        said = re.sub(r"[ \t]*\n?㈡\n?[ \t]*", "%4\n㈡\n%3", out[body]) if form.get("wrap") else out[body]   # (a bubble typed " ㈡ " too)
        out[body] = form.get("lead", "") + said + form.get("tail", "")
    return {k: v for k, v in out.items() if k not in ("conds", "conds_en", "names", "lead", "tail", "wrap", "caret")}


def join_parts(parts):
    """A Dragon Warrior name in two parts as the port shows it in dialogs: joined by a space, or, the first part ending
    with "-", the second over the hyphen (one word cut over the two lines of a window)."""
    out = ""
    for x in (p for p in parts if p):
        out = out[:-1] + x if out.endswith("-") else (out + " " + x if out else x)
    return out


def join_form(form):
    form = show_codes(form)
    if form["kind"] == "dialog":
        return "@a" + form["who"] + "@b" + form["body"] + form["end"]
    if form["kind"] == "fields":
        return form.get("prefix", "") + "".join("@%s%s" % (n, v) for n, v in form["fields"]) + "@"
    if form["kind"] == "parts":
        return "".join(p + t for p, t in zip(form["parts"], form["tags"] + [""]))
    if form.get("end") and form["text"].strip():           # the English's final line breaks come back
        return form["text"].rstrip("\n") + form["end"]
    return form["text"]


def _dw_letters():
    """What the port of Dragon Warrior draws (ports/dw: the game's letters, those the translation adds, the signs it
    writes with them)."""
    from ports.dw import texts as T, translation as TR
    taken = set(TR.LETTERS.values()) | {0x51, 0x53, 0x54}        # (tiles the accented letters are drawn in: texts.encode)
    return {c for b, c in T.CHARS.items() if len(c) == 1 and b not in taken} | set(TR.LETTERS) | set("'’«»\u00a0…")


def _menu_font(base):
    """{char: advance} of SE-GARRIR, the menus' font, from the Unity data of base.apk (UnityPy); None without them."""
    if not base:
        return None
    stamp = (str(base), base.stat().st_mtime_ns)
    if stamp not in _MENU_FONT:
        _MENU_FONT[stamp] = None
        try:
            import UnityPy
            with zipfile.ZipFile(base) as z:
                env = UnityPy.load(z.read("assets/bin/Data/data.unity3d"))
            for o in env.objects:
                if o.type.name == "Font":
                    t = o.read_typetree()
                    if t.get("m_Name") == "SE-GARRIR":
                        _MENU_FONT[stamp] = {chr(r["index"]): int(r["advance"]) for r in t["m_CharacterRects"]}
                        break
        except Exception:
            pass
    return _MENU_FONT[stamp]


# A text of the hub (its interface's packs) told by its key, in the language the page or the workbook is in: {@win.Equip}, {@dw.at.row|row=2|column=5}.
HUB_WORD = re.compile(r"\{@([\w.]+)((?:\|\w+=[^|}]*)*)\}")


def hub_words(text, texts):
    """A text with its {@…} replaced by the hub's texts (`texts`: {key: text} of a language)."""
    def one(m):
        out = texts.get(m[1], m[1])
        for k, v in re.findall(r"(\w+)=([^|}]*)", m[2]):
            out = out.replace("{%s}" % k, v)
        return out
    return HUB_WORD.sub(one, text)


def dw_word(text, **values):
    """Where a text of Dragon Warrior shows, as the text of the hub that says it: its key is the English of ports/dw/text_contexts.json and texts.py (the places: the maps')."""
    key = _DW_PLACES.get(text) or "dw.at." + re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")
    return "{@%s}" % "|".join([key] + ["%s=%s" % v for v in values.items()])


_DW_PLACES = {"Tantegel Castle": "gl.map.tantegel", "Tantegel throne room": "gl.map.tantegel_throne", "Tantegel cellar": "gl.map.tantegel_cellar", "Brecconary": "gl.map.brecconary",
              "Garinham": "gl.map.garinham", "Kol": "gl.map.kol", "Rimuldar": "gl.map.rimuldar", "Cantlin": "gl.map.cantlin", "Staff of Rain shrine": "gl.map.rain_shrine",
              "Rainbow Drop shrine": "gl.map.rainbow_shrine"}


class Project:
    def __init__(self, game, language):
        self.game, self.language = game, language
        entry = sources.translatable()[game]
        t = entry["translation"]
        self.title, self.method = entry["title"], t["method"]
        self.file_names = t.get("files", {})
        self.path = pack_path(game, language)
        self.cache = sources.latest(("texts", game), sources.texts_stamp(game), lambda: sources.load(game))      # (one for all its languages: never changed)
        self.source = self.cache["source"]
        self.info = self.cache.get("info", {})
        self.keys = list(self.source)                       # the game's order
        self._load_pack(t.get("official"))
        self.official_en, self.official, self.engine, self.font, self.adv = {}, {}, None, None, None
        self.canon = lambda s: s
        if self.method == "official-alignment":
            self.n = int(game.rsplit("dq", 1)[1])
            self.P = sources.patch(self.n)
            texts = self.cache["official"]["texts"]
            self.official_en, self.official = texts["en-us"], texts.get(language, {})
            self.canon = dq456_canon(self.n)
            self.font = self._font()
            self.adv = self.P["make_adv"](self.font) if self.font else None
            if language == "fr-fr":
                self.engine = self._engine()
        self.empty = sources.empty_keys(game)               # English that says nothing: nothing to do
        self.silent = sources.silent_official(game, language)   # official texts that say nothing: no translation
        self.english, others = dq456_english(game, self.cache) if self.method == "official-alignment" else ({}, {})
        self.moved = {k: self._nearest(k, keys) for k, keys in others.items()}
        self.moved = {k: v for k, v in self.moved.items() if v}
        self._classify()
        self.contexts = sources.contexts(game)
        self._final, self._rooms, self._fonts, self._levels, self._was = {}, {}, None, {}, None
        self.words = dict(WORDS)                            # the words of the hub's language for the names (hide_codes)

    def file_label(self, f):
        """What a file of texts holds: a text of the hub (hub_words), by the first letters of its name (games/catalog.json "files", the longest)."""
        kind = "port" if f == "port" else next((self.file_names[f[:n]] for n in range(len(f), 1, -1) if f[:n] in self.file_names), None)
        return "{@file.%s}" % kind if kind else ""

    def where(self, key):
        """Where a text shows, to read at a glance: [{title, lines}], in texts of the hub (hub_words). DQ IV-VI: its file's kind, then who speaks
        (who.npc: an anonymous character, who.narration: nobody; a name the game puts: its code) or the windows a menu text shows in (win.…). Dragon Warrior
        (text_contexts.json of the port, "what: place, who at x,y; ..." | ...; the English of the dw.at.… texts): what, then one line per
        character (place · who (x, y)); else its window."""
        if self.method == "official-alignment":
            m = re.match(r"@a([^@]*)@b(.*)", self.source[key], re.S)
            who = (m.group(1) or ("{@who.npc}" if m.group(2).lstrip().startswith("*:") else "{@who.narration}")) if m else ""
            rooms = self._menu_rooms() if self.adv and key.startswith("b1") else {}
            shown = dict.fromkeys(window_word(p["window"]) for p in rooms.get(key) or rooms.get(key.split("#")[0]) or ())
            return [{"title": self.file_label(self._file(key)), "lines": [who] if who else ["{@%s}" % w for w in shown if w]}]
        out, at = [], dw_word
        for part in [x.strip() for x in self.contexts.get(key, "").split(" | ") if x.strip()]:
            title, sep, rest = part.partition(": ")
            entries = [x.strip() for x in (rest if sep else part).split("; ") if x.strip()]
            found = [re.fullmatch(r"(.+?), (.+?) at (\d+),(\d+)", e) for e in entries]
            for e, m in zip(entries, found):                # (without a "what": the place, then who)
                who = "%s (%s, %s)" % (at(m[2]), m[3], m[4]) if m else ""
                head, line = (at(title), [f"{at(m[1])} · {who}" if m else at(e)]) if sep else (at(m[1]), [who]) if m else (at(e), [])
                if out and out[-1]["title"] == head:
                    out[-1]["lines"] += line
                else:
                    out.append({"title": head, "lines": line})
        where = self.info.get(key, {}).get("where") or ""
        n = re.fullmatch(r"(.+?)(?:, row (\d+), column (\d+)|, ((?:line|part) \d .+))?", where)     # (a window: which, then where in it)
        line = at("row {row}, column {column}", row=n[2], column=n[3]) if n and n[2] else at(n[4]) if n and n[4] else ""
        return out or ([{"title": at(n[1]), "lines": [line] if line else []}] if n else [])

    def context(self, key):
        """Where a text shows, as a list of lines (where(), its titles and lines in order)."""
        return [x for g in self.where(key) for x in [g["title"]] + g["lines"] if x]

    def _font(self):
        """The game's font (English.font of the player's APK), for the widths of the texts; None without the APK."""
        apk = sources.mobile_files(self.n)["apk"]
        if not apk:
            return None
        with zipfile.ZipFile(apk) as z:
            return z.read(self.P["FONT_PATH"]) if self.P["FONT_PATH"] in z.namelist() else None

    def fonts(self):
        """The game's two fonts (DQ IV-VI), {char: width} as the game counts it: "message" (English.font, with the
        letters the patch adds to it: Я я И и, Д д), "menu" (SE-GARRIR; None without UnityPy or base.apk)."""
        if self._fonts is None:
            self._fonts = {"message": {}, "menu": None}
            if self.font:
                tab = struct.unpack_from("<65536I", self.font, 28)
                width = lambda v: (v & 0x7F) - 2 if v & 0x80 else v       # (TextCanvas::PutChar: a glyph marked 0x80 is 2 narrower)
                msg = {chr(c): width(v >> 24) for c, v in enumerate(tab) if v >> 24}
                msg["\u00a0"], msg[" "] = msg.get(" ", 5), 6         # (the patch gives it the space's glyph; the engine has a space of its own)
                try:
                    patched, added = self.P["add_russian_letters"](self.font, b"")
                    ptab = struct.unpack_from("<65536I", patched, 28)
                    msg.update({ch: width(ptab[ord(ch)] >> 24) for ch in added})
                except Exception:
                    pass
                self._fonts["message"] = msg
            self._fonts["menu"] = _menu_font(sources.mobile_files(self.n)["base"])
        return self._fonts

    def marks(self, key):
        """The marks the game takes in a text besides those its source holds (the editor's keyboard offers both). DQ IV-VI,
        a message: a new bubble and a pause (not in the bar of a description), a line break where the patch keeps it
        (wrap_like: a message of a dialog window whose English breaks its lines; elsewhere the game breaks them itself);
        a label: a line break where the English has one; a name: where it may be cut. Dragon Warrior, a dialog: a line break, the ▼ waiting for a
        button, the hero's name, the other blank, the indent."""
        if self.method != "official-alignment":
            return ["newline", "wait", "hero", "indent", "blank"] if self.info.get(key, {}).get("kind") == "dialog" else []
        file, src = key.split("#")[0], self.source[key]
        if not file.startswith("b0"):
            return (["newline"] if re.search(r"[\n;]", src) else []) + (["cut"] if file in self.NAMES else [])
        if self._described(key):
            return []
        out = ["bubble", "pause"]
        m = _DIALOG.fullmatch(src)
        lines = re.split(r"\r?\n", m.group(2)) if m else []
        if len(lines) > 1 and (not self.adv or max(self.P["text_width"](x, self.adv) for x in lines) > 215):   # (not a narrow box)
            out.insert(0, "newline")
        return out

    def place(self, key):
        """The narrowest place where the game shows this menu text (its own, or one of its list's its English fits in), or None when it is not known."""
        if self.method != "official-alignment" or not self.adv:         # (without the game's files, no font to measure with)
            return None
        rooms = self._menu_rooms()
        places = rooms.get(key) or [p for p in rooms.get(key.split("#")[0], ()) if p["width"] >= self._said(self.source.get(key, ""), p["width"])[0]]
        return min(places, key=lambda p: p["width"]) if places else None

    def _menu_rooms(self):
        """{key or file: [place]}: the places the port read from the game (_text_places). A cell is at least as wide and as high as the English texts the game puts in it by their
        numbers take; a list leaves the cells where many of its names do not fit (the game shows only some of them there)."""
        places = _text_places(self.n)
        if self._rooms.get("of") is not places:
            most = {}
            cell = lambda p: (p["type"], *p["cell"])
            for k, L in places.get("texts", {}).items():
                w, n = self._said(self.source.get(k, ""))
                for p in L:
                    a = most.get(cell(p), (0, 0))
                    most[cell(p)] = max(a[0], w), max(a[1], n)
            wide = lambda p: {**p, "width": max(p["width"], most[cell(p)][0]), **({"lines": max(p["lines"], most[cell(p)][1])} if "lines" in p else {})}
            rooms = {k: [wide(p) for p in L] for k, L in places.get("texts", {}).items()}
            for file, L in places.get("lists", {}).items():
                names = [self.source[k] for k in self.keys if k.startswith(file + "#")]
                rooms[file] = [p for p in L if sum(self._said(x, p["width"])[0] > p["width"] for x in names) * 10 <= len(names)]
            self._rooms = {"of": places, "rooms": rooms, "near": self._near()}
        return self._rooms["rooms"]

    def _near(self):
        """{key: the width of the widest English of the texts numbered beside it}: what a text whose place is not known is measured against (the texts of a menu follow one another)."""
        out, run, last = {}, [], None
        for k in [*self.keys, ""]:
            file, _, n = k.partition("#")
            if last and (file != last[0] or int(n) - last[1] > 2):
                most = max(w for _, w in run)
                out.update((x, most) for x, _ in run)
                run = []
            if not file.startswith("b1"):
                last = None
            else:
                last = file, int(n)
                run.append((k, self._said(self.source[k])[0]))
        return out

    def zone(self, key):
        """Where a text shows, in the game's units, to draw it in a window of that size in the workshop's list:
        {"kind", "width", "lines", "exact"} (width None: unknown; lines None: the game turns the pages). DQ IV-VI: a
        message (its window 410 wide, battle 470, narration 430), a description (the bar, 385 wide, 2 lines), a menu
        text (a button: its room and its height, "height"; a cell of a window: its room; "label", not exact: a place not
        known, the widest English beside it). Dragon Warrior: a dialog 22 letters a line, a window's text its letters."""
        if key.startswith(sources.PORT):                    # (a port's own text: in its menus, as wide as they let it)
            return {"kind": "port", "width": 22 if self.method == "from-scratch" else 410, "lines": None, "exact": False}
        if self.method != "official-alignment":
            info = self.info.get(key, {})
            if info.get("kind") == "dialog":
                return {"kind": "dialog", "width": 22, "lines": None, "exact": True}
            per, limit = info.get("per_line"), info.get("limit")
            return {"kind": info.get("kind") or "window", "width": per or limit, "exact": bool(per or limit),
                    "lines": (limit + per - 1) // per if per and limit else (1 if limit else None)}
        file, src = key.split("#")[0], self.source[key]
        if file.startswith("b0"):
            if self._described(key):
                return {"kind": "desc", "width": 385, "lines": 2, "exact": True}
            if file in _BATTLE.get(self.n, ()):
                return {"kind": "battle", "width": 470, "lines": None, "exact": True}
            return {"kind": "narration" if "%3" in src else "message", "width": 430 if "%3" in src else 410, "lines": None, "exact": True}
        p = self.place(key)
        if p:
            return {"kind": p["kind"], "width": p["width"], "lines": None, "exact": True, "align": p.get("align", 1),
                    "height": p.get("height") if p["kind"] == "button" else None}
        return {"kind": "label", "width": (self.measure(key, src) or {}).get("max"), "lines": None, "exact": False}

    def unshown(self, key, text):
        """The characters of a text the game cannot show where it shows (DQ IV-VI: not in the font of its place, a name
        in both; Dragon Warrior: drawn without their accent, or as "?"), those of the English aside. [] when unknown (a
        port's own text: its own font)."""
        if key.startswith(sources.PORT):
            return []
        if self.method == "official-alignment":
            f = self.fonts()
            if not f["message"]:
                return []
            msg, menu = set(f["message"]), set(f["menu"] or f["message"])
            file = key.split("#")[0]
            ok = msg if file.startswith("b0") else (msg & menu if file in self.NAMES else menu)
            form = split_form(text)                          # (a name's fields 0 and 8: codes, never shown)
            said = " ".join(v for n, v in form["fields"] if n in "1234567") if form["kind"] == "fields" else content(text)
            said = re.sub(r"%[A-Za-z]\d*", "", said)
        elif self.game == "nes/dq1":
            ok = _dw_letters()
            said = re.sub(r"\{[^}]*\}", "", text)
        else:
            return []
        skip = set(self.source[key]) | set("\r\n\t㈡㈢\ufffd")
        return sorted({c for c in said if c not in ok and c not in skip})

    def charset(self):
        """The characters the game shows, as pictures in its fonts and windows (translation/charset.py)."""
        if getattr(self, "_charset", None) is None:
            from . import charset
            self._charset = charset.charset(self)
        return self._charset

    def specials(self, key):
        """The special characters the editor offers for a text, [the language's letters, the signs, the game's own]: those the font of the place where it shows has
        (messages: English.font; menus and lists: SE-GARRIR; a name, shown in both, both; Dragon Warrior: what the port draws)."""
        if self.method == "official-alignment":
            f = self.fonts()
            msg = set(f["message"])
            menu = set(f["menu"]) if f["menu"] is not None else {c for c in msg if ord(c) <= 0xFF}   # (the menus' widths: Latin-1)
            file = key.split("#")[0]
            ok = msg if file.startswith("b0") else (msg & menu if file in self.NAMES else menu)
        elif self.game == "nes/dq1":
            ok = _dw_letters()
        else:
            return []
        letters = LETTERS.get(self.language[:2], "")
        return [[c for c in of if c in ok] for of in (letters, [c for c in SIGNS if c not in letters], GAME_SIGNS)]

    def _engine(self):
        """The patch's texts (build_patch.Texts) from the player's ROM and APK; None without them."""
        rom, apk = sources.ds_rom(self.n), sources.mobile_files(self.n)["apk"]
        if not rom or not apk:
            return None
        P = self.P
        with sources.Zip(apk) as z:
            raw = (self.path.read_bytes() if self.path.exists() else b"") + b"".join(z.read(x) for x in z.namelist() if x.endswith(".mpt"))

        def messages():                                         # (the English and French ones alone, unpacked: long in Python)
            files = P["nds_files"](P["load_rom"](str(rom)))
            return {k: P["lz10"](v) if "lz10" in P else v for k, v in files.items() if re.match(r"data/(MESS|MENULIST)\d?/(EN|FR)/", k, re.I)}
        return P["Texts"](sources.kept(f"translation/{self.game}/messages", [sources.texts_stamp(self.game)[0], sources.stamp(rom)], messages), self.font, raw)

    NAMES = ("b1000000", "b1001000", "b1002000", "b1003000", "b1005000", "b1007000")     # items, characters, monsters, spells, tactics, places: a message can show them too

    def measure(self, key, text):
        """How wide what the text says is in the font of its place, as the game counts it, against the room of that
        place (never against the text it translates): {width, max, over, lines, max_lines, exact}; DQ IV-VI only. A message: the
        game breaks its lines itself (CTextAutoReturn, whatever line breaks it has), as a port does its own texts ("auto": they
        always fit; a description too when its English has no line break); a description: its lines of 385 units, as the patch breaks them, against the two of its bar. A label, in the menus' font: against the room of its
        place in the game ("room") and its lines ("room_lines"); its place not known, against the widest English beside it
        ("wider", not exact)."""
        if not self.adv or text is None:
            return None
        P = self.P
        f = self.fonts()
        m = _DIALOG.fullmatch(text)
        src = _DIALOG.fullmatch(self.source[key])
        file = key.split("#")[0]
        if key.startswith(sources.PORT) or m and not (src and self._described(key) and re.search(r"\n.*\S", src.group(2))):
            return {"auto": True, "over": None}
        if m:
            count = lambda t: P["text_width"](t, lambda c: f["message"].get(c, 0))
            m = _DIALOG.fullmatch(self.given(key, text)) or m
            lines = re.split(r"\r?\n", m.group(2))
            most = max(2, len(re.split(r"\r?\n", src.group(2))))        # (a few of the English have three)
            return {"width": max(count(widest_sides(x, count)) for x in lines), "max": 385, "over": "room_lines" if len(lines) > most else None, "exact": True, "lines": len(lines), "max_lines": most}
        if not file.startswith("b1"):
            return None
        place = self.place(key)
        w, lines = self._said(text, place and place["width"])
        if place:                                           # its button or cell in the game: its room (to the pixel), and the lines a button has
            room = round(place["width"])
            over = "room" if w > room else "room_lines" if lines > place.get("lines", lines) else None
            return {"width": w, "max": room, "over": over, "lines": lines, "max_lines": place.get("lines"), "exact": True}
        most = self._rooms["near"][key]
        return {"width": w, "max": most, "over": "wider" if w > most else None, "exact": False}

    def given(self, key, text):
        """A text as the patch gives it to the game (DQ IV-VI's messages: its own line breaks; the game then breaks what is too wide)."""
        if self.method != "official-alignment" or not self.adv or not text or not key.startswith("b0"):
            return text
        desc = self._described(key)
        return self.P["wrap_like"](text, self.source[key], self.adv, own=True, flow=desc, wide_cap=self.P["DESC_CAP" if desc else "DIALOG_CAP"])

    def _described(self, key):
        """A description, in the two lines of its bar (its file's: DESC_FILE_RE; what someone says there is a message)."""
        return bool(self.P["DESC_FILE_RE"].match(key.split("#")[0] + ".mpt")) and not re.match(r"@a(?:[^@]+@b|@b\s*\*:)", self.source[key])

    def _said(self, text, room=None):
        """(the width of the widest line of what a menu shows of a text, in the menus' font; its lines). A "$" is never drawn: a line too long for its room is cut there, with a hyphen."""
        menu, lines = self.fonts()["menu"], []
        count = lambda t: self.P["text_width"](t.replace("$", ""), self.adv if menu is None else lambda c: menu.get(c, 0))
        for x in self._shown(widest_sides(text or "", count)):
            while room and "$" in x and count(x) > room:
                parts = x.split("$")
                cut = max([i for i in range(1, len(parts)) if count("".join(parts[:i]) + "-") <= room], default=1)
                lines.append("".join(parts[:cut]) + "-")
                x = "$".join(parts[cut:])
            lines.append(x)
        return max(map(count, lines)), len(lines)

    def _shown(self, text):
        """What a menu shows of a text, line by line: a label (@1), a name (@4), else what it says."""
        f = split_form(text or "")
        shown = [v for n, v in f["fields"] if n in "14"] if f["kind"] == "fields" else [content(text)]
        return [x for v in (shown or [""]) for x in re.split(r";|\r?\n", v) if x.strip()] or [""]

    # --- what a text becomes ---
    def official_text(self, ref, key):
        """The official text at ref, in the mobile's notation (what the corrections of the pack read)."""
        fr = self.official.get(ref)
        if not fr:
            return ""
        return self.P["official_base"](fr, self.source[key]) if self.method == "official-alignment" else fr

    def official_mobile(self, ref, key):
        """The official text at ref as the mobile takes it (what "Take the official text" gives): in the mobile's
        notation, a label with the mobile's codes (@4 of the DS -> @1)."""
        base = self.official_text(ref, key)
        if self.method != "official-alignment" or not base:
            return base
        mine, src = split_form(base), split_form(self.source[key])
        if mine["kind"] == src["kind"] == "fields" and len(mine["fields"]) == len(src["fields"]):
            return join_form({"kind": "fields", "prefix": src["prefix"],
                              "fields": [[n, v.rstrip(" ")] for (n, _), (_, v) in zip(src["fields"], mine["fields"])]})
        return base

    def editable(self, key, prefill=False):
        """The text the translator has for a key: own, official with its corrections, official (as the mobile takes it);
        nothing decided: "" (prefill: what the editor offers, in this order: the translation already proposed for it,
        the official text that says something, the mobile's English of a technical term, else nothing)."""
        e = fields(self.pack.texts.get(key))
        if "text" in e:
            return e["text"]
        ref = self._ref(key) if "official" in e else None
        if ref and e.get("edits"):
            fixed = apply_edits(self.official_text(ref, key), e["edits"])
            if fixed is not None:
                return fixed
        if ref:
            return self.official_mobile(ref, key)
        if not prefill:
            return ""
        if e.get("proposal"):
            return e["proposal"]
        ref = self._ref(key)
        official = self.official_mobile(ref, key) if ref else ""
        if content(official):
            return official
        return self.source[key] if technical(self.source[key]) else ""

    def _load_pack(self, official=None):
        old = Pack.load(self.path) if self.path.exists() else Pack(self.game, self.language, official=official)
        self.pack = Pack(self.game, self.language, {k: old.texts.get(k) for k in self.keys}, old.official)
        self.pack.texts.update({k: e for k, e in old.texts.items() if k not in self.pack.texts})   # (keys the game no longer has: kept)
        self._stamp = self._mtime()

    def _classify(self):
        """self.state: {key: its translation state} (analysis.TRANSLATION); self.english (DQ IV-VI): {key: how its
        English stands against the official version's} (analysis.ENGLISH)."""
        self.state = {k: self._state(k) for k in self.keys}

    def _state(self, key):
        return translation(self.pack.texts.get(key), key, self.empty, self.silent)

    def _mtime(self):
        try:
            return self.path.stat().st_mtime_ns
        except OSError:
            return None

    def fresh(self):
        """The pack read again when its file changed outside (another program, git): the screen never writes over it."""
        if self._mtime() != self._stamp:
            self._load_pack()
            self._classify()
            self._final.clear()
            self._levels.clear()
            self._values = None
        return self

    def form(self, key, text):
        """The form the translator fills for a text (_form), without the codes he never types (DQ IV-VI: hide_codes)."""
        f = self._form(key, text)
        return hide_codes(f, self.source[key], self.words) if self.method == "official-alignment" else f

    def _form(self, key, text):
        """The form the translator fills for a text: its own codes when it says something in the shape of the English
        (a message, a label, a name; a label takes the English's code: @4 of the DS
        becomes @1), else the English's codes with nothing in them but what the text says. The words typed never take
        the place of a code."""
        if self.method != "official-alignment":                # (the English's final line breaks: kept out of the box)
            end = re.search(r"\n*$", self.source[key]).group()
            return {"kind": "raw", "text": text[:-len(end)] if end and text.endswith(end) else text, **({"end": end} if end else {})}
        src = split_form(self.source[key])
        f = split_form(text, self.source[key])
        if content(text) and f["kind"] == src["kind"] == "fields" and len(f["fields"]) == len(src["fields"]) == 1:
            return {**src, "fields": [[src["fields"][0][0], f["fields"][0][1]]]}   # the English's code (@4 -> @1)
        if content(text) and (f["kind"] == src["kind"] or src["kind"] not in ("dialog", "fields")):
            return f
        said = content(text)
        if src["kind"] == "dialog":                         # (a speaker the game names: kept)
            return {**src, "who": src["who"] if _NAMES.fullmatch(src["who"]) else "", "body": said}
        if src["kind"] == "fields":
            return {**src, "fields": [[n, said if i == 0 else ""] for i, (n, _) in enumerate(src["fields"])]}
        if src["kind"] == "parts":
            parts = [""] * len(src["parts"])
            parts[src["shown"][0]] = said
            return {**src, "parts": parts}
        return {"kind": "raw", "text": text}

    def result(self, key):
        """(origin, text) of what the game will show: "official", "own" (a translation, or a corrected official text)
        or "source" (the game's text stays)."""
        if key in self._final:
            return self._final[key]
        e = self.pack.texts.get(key)
        if self.engine and "#" in key:                          # (the port's own texts: not the patch's)
            f, i = key.split("#")
            origin, text = self.engine.text(f + ".mpt", int(i), self.source[key], e)
            out = ({"rom": "official", "patch": "own"}.get(origin, "source"), self.source[key] if text is None else text)
        else:
            ref = official_key(e, key)
            out = ("source", self.source[key])
            if own_text(e):
                out = ("own", own_text(e))
            elif ref and ref in self.official:
                base = self.official_text(ref, key)
                edits = fields(e).get("edits")
                fixed = apply_edits(base, edits) if edits else None
                out = ("own", fixed) if fixed is not None else ("official", base)
        self._final[key] = out
        return out

    def _ref(self, key):
        """The official key the text takes or would take: the pack's; else, its English moved, the key of the official
        version with the same English; else the same key."""
        return official_key(self.pack.texts.get(key), key) or self.moved.get(key) or (key if key in self.official else None)

    def _nearest(self, key, keys):
        """Of the official version's keys with the same English as a moved text, the one whose official text says
        something, in the same file and the nearest; None if none says something."""
        file, n = key.split("#")[0], int(key.split("#")[1])
        said = [k for k in keys if content(self.official.get(k, ""))]
        return min(said, key=lambda k: (k.split("#")[0] != file, abs(int(k.split("#")[1]) - n), k), default=None)

    def found(self, key, text, origin="own", measure=None):
        """The checks of a text at its place, saved or being typed: [(level, code, values)]."""
        mine = text if origin == "own" else None
        found = checks.check("port" if key.startswith(sources.PORT) else self.method, self.source[key], mine, self.info.get(key), measure if mine else None)
        if key not in self.empty and origin == "official" and not content(text):   # the official says nothing, the English does
            found.append(("potential", "official_empty", {}))
        bad = self.unshown(key, text) if origin != "source" else []
        if bad:
            found.append(("problem", "chars", {"chars": " ".join(bad)}))
        return found

    def row(self, key):
        origin, text = self.result(key)
        e = fields(self.pack.texts.get(key))
        ref = self._ref(key)
        measure = self.measure(key, text)
        found = self.found(key, text, origin, measure)
        who = re.match(r"@a([^@]*)@b", text) or re.match(r"@a([^@]*)@b", self.source[key])
        self._levels[key] = {lv for lv, _, _ in found} | ({"note"} if e.get("note") else set())     # (the checks filter)
        return {"key": key, "file": key.split("#")[0] if "#" in key else key.split(".")[0],
                "english": self.english.get(key, ""), "translation": self.state[key], "source": self.source[key], "origin": origin, "text": text, "given": self.given(key, text),
                "official_key": ref, "official_en": ds_shown(self.official_en.get(ref, "")) if ref else "",
                "official": ds_shown(self.official_text(ref, key)) if ref else "", "who": who.group(1) if who else "",
                "plain_en": _plain(self.canon(self.official_en.get(ref, ""))) if ref else "", "plain_source": _plain(self.canon(self.source[key])),
                "note": e.get("note", ""), "edits": e.get("edits", []),
                "checks": found_json(found),
                "measure": measure, "zone": self.zone(key), "length": len(text) if self.method == "from-scratch" else None, "info": self.info.get(key, {}),
                "context": self.context(key), "where": self.where(key),
                "names": {c: t for t, c in name_tokens([self.source[key], text, self.official_text(ref, key) if ref else ""], self.words).items()}
                if self.method == "official-alignment" else {}}

    # --- the screen's questions ---
    def files(self):
        count = Counter(self._file(k) for k in self.keys)
        return [{"id": f, "label": self.file_label(f), "count": n} for f, n in count.items()]

    # the name files a key of a text can draw from, by kind (the previews show a name the translator picks)
    VALUE_FILES = {"official-alignment": {"character": "b1001000", "monster": "b1002000", "item": "b1000000", "spell": "b1003000", "place": "b1007000"},
                   "from-scratch": {"item": "item", "enemy": "enemy", "spell": "spell"}}

    def values(self):
        """The names the keys of a text can show in the workshop's previews (a character, a monster, an item...): {kind:
        [{"en", "fr"}, ...]}, from the game's name files, this language's as translated so far, else the English. DQ IV-VI:
        the fields of each name ({"0": gender, "2": "the ", "3": "a ", "4": name, "5", "6": the plural's articles, "7":
        plural, "8": "Y" a noun said in the plural...; a character: "1"), the page builds the form a code asks for;
        Dragon Warrior: the texts of its item, enemy and spell windows (a name's parts joined as in dialogs: join_parts),
        an enemy with its article ("art": [English, this language], {a_enemy})."""
        files = self.VALUE_FILES.get(self.method, {})
        if self.method == "from-scratch" and self.game != "nes/dq1":
            return {}
        if getattr(self, "_values", None) is not None:
            return self._values
        prefix = (lambda k: k.split("#")[0]) if self.method == "official-alignment" else (lambda k: k.split(".")[0])
        def name_fields(text):
            f = split_form(text or "")
            if f["kind"] != "fields":
                return {"4": content(text or "")}
            return {n: re.sub(r"\s+", " ", re.sub(r" ?;", " ", v.replace("$", ""))).strip() if n in "1467" else v for n, v in f["fields"]}
        out = {}
        for kind, file in files.items():
            seen, names = set(), []
            if self.method == "official-alignment":
                for k in self.keys:
                    if prefix(k) != file:
                        continue
                    en = name_fields(self.source[k])
                    if not (en.get("4") or en.get("1")):
                        continue
                    fr = name_fields(self.result(k)[1])
                    if not (fr.get("4") or fr.get("1")):
                        fr = en
                    sig = (en.get("4") or en.get("1"), fr.get("4") or fr.get("1"))
                    if sig not in seen:
                        seen.add(sig)
                        names.append({"en": en, "fr": fr})
            else:
                whole = {}                                  # (item.00.1 and .2: one name; enemy.00.article: {a_enemy}'s article)
                for k in self.keys:
                    if prefix(k) != file:
                        continue
                    one = whole.setdefault(k.rsplit(".", 1)[0] if k.count(".") == 2 else k, {"en": [], "fr": [], "art": ["", ""]})
                    if k.endswith(".article"):
                        one["art"] = [self.source[k], self.result(k)[1] or self.source[k]]
                    else:
                        bare = lambda t: re.sub(r"\s+", " ", re.sub(r"\{[^}]*\}", " ", content(t or ""))).strip()     # (its codes: {empty}...)
                        one["en"].append(bare(self.source[k])); one["fr"].append(bare(self.result(k)[1]))
                for one in whole.values():
                    en, fr = join_parts(one["en"]), join_parts(one["fr"]) or join_parts(one["en"])
                    if en and (en, fr) not in seen:
                        seen.add((en, fr))
                        names.append({"en": en, "fr": fr, **({"art": one["art"]} if any(one["art"]) else {})})
            out[kind] = names
        self._values = out
        return out

    def levels(self, key):
        """What the checks filter knows of a text: "problem", "potential", "note" (row, kept until the text changes)."""
        if key not in self._levels:
            entry, was = json.dumps(self.pack.texts.get(key)), self._checked().get(key)
            if was and was[0] == entry:
                self._levels[key] = was[1]
            else:
                self.row(key)
        return self._levels[key]

    def _checked(self):
        """{key: (its entry in the pack, its levels)} as last checked (seconds for a whole game: kept on the disk, a text checked again only once it, or what the checks go by, changed)."""
        if self._was is None:
            self._was = sources.unpickled(_checks_file(self.game, self.language), _checks_by(self.game)) or {}
        return self._was

    def check_counts(self, complete=True):
        """How many texts have a problem, a possible problem, a note (the checks filter). The checks of every text take
        a few seconds the first time: without complete, None until they are known."""
        was = self._checked()
        if not complete and not was and sum(1 for k in self.keys if k not in self._levels) > 200:
            return None
        c = Counter(lv for k in self.keys for lv in self.levels(k))
        now = {k: (json.dumps(self.pack.texts.get(k)), self._levels[k]) for k in self.keys}
        if now != was:
            self._was = now
            sources.pickled(_checks_file(self.game, self.language), _checks_by(self.game), now)
        return {"problem": c["problem"], "potential": c["potential"], "note": c["note"]}

    def summary(self):
        table = Counter((self.english.get(k, ""), s) for k, s in self.state.items())
        return {"game": self.game, "language": self.language, "title": self.title, "method": self.method,
                "language_name": language_name(self.language), "total": len(self.keys), "measured": bool(self.adv),
                "english": list(ENGLISH) if self.english else [], "translation": list(TRANSLATION), "files": self.files(),
                "percent": self.percent(), "engine": bool(self.engine), "checks": self.check_counts(complete=False),
                "table": [{"english": e, "translation": t, "count": n} for (e, t), n in sorted(table.items())]}

    def _file(self, key):
        if key.startswith(sources.PORT):                 # (a port's own texts: one file of their own)
            return "port"
        return key.split("#")[0] if self.method == "official-alignment" else key.split(".")[0]

    def _hay(self, key):
        """What a search looks in, as the list shows it: the key, the English (DS and mobile), the official
        text, the translation and its note (case and non-breaking spaces aside)."""
        e = fields(self.pack.texts.get(key))
        ref = self._ref(key)
        parts = [key, self.official_en.get(ref, "") if ref else "", self.source[key],
                 self.official.get(ref, "") if ref else "", self.result(key)[1], e.get("note", "")]
        return " ".join(parts).replace("\u00a0", " ").lower()

    def _view(self, file="", all_files=False, search="", english=(), translation=(), checks=(), problems=""):
        """The keys the filters keep, in the game's order: each filter a list of values (or one), any of them kept; the
        filters together. english (DQ IV-VI), translation: those of the summary; checks: "problem" (the game shows it
        wrong), "potential" (worth a look), "note" (a note of the translator). With all_files, a search covers every
        file."""
        many = lambda v: ({v} if v else set()) if isinstance(v, str) else set(v or ())
        english, translation, checks = many(english), many(translation), many(checks) | many(problems)
        search = search.replace("\u00a0", " ").lower()
        keys = []
        for k in self.keys:
            if english and self.english.get(k) not in english or translation and self.state[k] not in translation:
                continue
            if file and not (all_files and search) and self._file(k) != file:
                continue
            if search and search not in self._hay(k):
                continue
            keys.append(k)
        if checks:
            keys = [k for k in keys if self.levels(k) & checks]
        return keys

    def facets(self, english=(), translation=(), checks=(), problems="", **_):
        """What the filters keep, every file together: {files: [{id, label, count}] the files holding
        texts they keep (every file when none is chosen), with how many; english, translation, checks: {value: the texts
        that value would keep with the other filters as they are}; checks: None while the checks of every text are not
        known (the first time: counted aside)."""
        many = lambda v: ({v} if v else set()) if isinstance(v, str) else set(v or ())
        chosen = {"english": many(english), "translation": many(translation), "checks": many(checks) | many(problems)}
        known = bool(chosen["checks"]) or not any(k not in self._levels for k in self.keys)
        counts = {kind: Counter() for kind in chosen}
        files = Counter()
        for k in self.keys:
            values = {"english": {self.english.get(k, "")}, "translation": {self.state[k]},
                      "checks": self.levels(k) if known else set()}
            ok = {kind: not chosen[kind] or bool(values[kind] & chosen[kind]) for kind in chosen}
            if all(ok.values()):
                files[self._file(k)] += 1
            for kind in chosen:
                if all(v for other, v in ok.items() if other != kind):
                    counts[kind].update(values[kind])
        any_chosen = any(chosen.values())
        return {"files": [dict(f, count=files[f["id"]]) for f in self.files() if files[f["id"]] or not any_chosen],
                "english": dict(counts["english"]) if self.english else {}, "translation": dict(counts["translation"]),
                "checks": {c: counts["checks"][c] for c in ("problem", "potential", "note")} if known else None}

    def rows(self, offset=0, limit=3000, **filters):
        """The texts the filters keep (_view), from offset, limit of them; count: all the texts kept."""
        keys = self._view(**filters)
        return {"count": len(keys), "rows": [self.row(k) for k in keys[offset:offset + limit]]}

    def find(self, find="", all_files=False, **filters):
        """Where a text is found in the list the filters make (the search moves, never filters): {count: texts in the
        list, at: the places (0, 1...) of those that hold it, keys: their keys, files: their files}. With all_files, in every file's list (the other filters kept): at, each one's place in its own file's."""
        keys = self._view(**{**filters, "search": ""} if not all_files else {**filters, "file": "", "search": ""})
        find = find.replace("\u00a0", " ").lower()
        seen, at, hits = {}, [], []
        for k in keys:
            f = self._file(k) if all_files else filters.get("file", "")
            i = seen[f] = seen.get(f, -1) + 1
            if find and find in self._hay(k):
                at.append(i); hits.append(k)
        return {"count": len(keys), "at": at, "keys": hits, "files": [self._file(k) for k in hits]}

    def detail(self, key):
        d = self.row(key)
        d["diff_from"], d["diff_to"] = d["plain_en"], d["plain_source"]
        d["entry"] = fields(self.pack.texts.get(key))
        d["editable"] = self.editable(key, prefill=True)    # the text the translator edits
        d["official_mobile"] = self.official_mobile(d["official_key"], key) if d["official"] else ""
        d["form"] = self.form(key, d["editable"])
        d["specials"] = self.specials(key)
        d["source_view"] = self.form(key, self.source[key]) if self.method == "official-alignment" else {"kind": "raw", "text": self.source[key]}
        d["marks"] = self.marks(key)
        d["source_form"] = split_form(self.source[key]) if self.method == "official-alignment" else {"kind": "raw", "text": self.source[key]}
        return d

    # --- changes ---
    def _from_text(self, key, text):
        """The entry for a text typed by the translator: the official text when it is the same, the official text with
        corrections when it is close to it, else the translation itself."""
        ref = self._ref(key)
        base = self.official_text(ref, key) if ref else ""
        if base:                                            # compared by what they say, not by their codes
            if text in (base, self.official_mobile(ref, key)) or content(text) == content(base):
                return {"official": True if ref == key else ref}
            if similar(base, text) >= NEAR and len(make_edits(content(base), content(text))) <= MAX_EDITS:
                return {"official": True if ref == key else ref, "edits": make_edits(base, text)}
        return {"text": text}

    def change(self, key, change):
        """change: {"official": true | key} | {"text": ...} | {"note": ...} | {"clear": true} | {"restore": entry}; a
        text can come as {"form": {...}} (split_form), put back together here. restore: the entry as it was (the hub's
        undo and redo). The row of the text, with its entry before and after ("before", "entry")."""
        self._values = None                                 # (a name may change: the previews' names read again)
        if key not in self.source:
            raise KeyError(key)
        if isinstance(change.get("text"), dict):
            change = {**change, "text": join_form(change["text"])}
        if change.get("text") and self.method == "official-alignment" and self.language.startswith("fr") and key.startswith("b0"):
            change = {**change, "text": french_spaces(change["text"])}
        e = fields(self.pack.texts.get(key))
        before = dict(e)
        keep = {"note": e["note"]} if "note" in e else {}
        if "restore" in change:
            change, e = {}, fields(change["restore"])
        if change.get("clear"):
            e = dict(keep)
        if "official" in change:
            if not self.pack.official:
                raise ValueError("this pack names no official version")
            e = {**keep, "official": True if change["official"] in (True, key) else change["official"]}
        if "text" in change:                                # (saved empty: left empty on purpose, done)
            text = change["text"] or ""
            if not content(text):
                e = {**keep, "text": "{empty}" if self.game.startswith("nes/") else text}      # (Dragon Warrior's port: its mark)
            else:
                e = {**keep, **self._from_text(key, text)}
        if "note" in change:
            if change["note"]:
                e["note"] = change["note"]
            else:
                e.pop("note", None)
        self.pack.set(key, e)
        problems = self.pack.validate()
        if problems:
            raise ValueError("; ".join(problems[:3]))
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.pack.save(self.path)
        self._stamp = self._mtime()
        if self.game in _LEGACY and (self.game == "nes/dq1" or key.startswith(sources.PORT)):   # (DQ IV-VI: the port's texts alone)
            legacy.export(self.game, self.language)
        self._final.pop(key, None)
        self.state[key] = self._state(key)
        for f in ON_CHANGE:
            f(self.game, self.language, key, before, fields(self.pack.texts.get(key)))
        return {**self.row(key), "before": before, "entry": fields(self.pack.texts.get(key))}

    def percent(self):
        """How far the translation is: the texts done, or with nothing to do."""
        return int(100 * sum(1 for s in self.state.values() if s != "to do") / max(1, len(self.keys)))


def found_json(found):
    return [{"level": lv, "code": c, "values": v, "message": checks.message(c, v)} for lv, c, v in found]


def _checks_file(game, language):
    return sources.CACHE / game / f"{language}-checks.pickle"


def _checks_by(game):
    """What the checks of a game's texts go by: its texts, the code that judges them, its fonts, the room of its texts."""
    n = int(game[-1]) if game.startswith("mobile/") else None
    return [*sources.texts_stamp(game), *(sources.stamp(x) for x in ((*sources.mobile_files(n).values(), _rooms_file(n)) if n else ()) if x)]


class Workshop:
    """What the screen calls: projects(), then one project at a time."""
    def __init__(self):
        self._open = {}
        self.words = dict(WORDS)

    def set_words(self, words):
        """What the names are called in the hub's language ({hero}, {name}, {number}: hide_codes)."""
        self.words = {**WORDS, **(words or {})}
        for p in self._open.values():
            p.words = self.words
        return self.words

    def projects(self):
        """The games that can be translated, by platform (the catalogue's order, the hub last) then by release."""
        order = [p["id"] for p in sources.catalog()["platforms"]] + ["hub"]
        names = {p["id"]: p["name"] for p in sources.catalog()["platforms"]}
        out = []
        for game, entry in sources.translatable().items():
            folder = pack_path(game, "x").parent
            codes = sorted(p.stem for p in folder.glob("*.json")) if folder.exists() else []
            platform = game.split("/")[0]
            out.append({"game": game, "title": entry["title"], "platform": platform, "platform_name": names.get(platform, "DQ HUB"),
                        "released": entry.get("released", ""), "method": entry["translation"]["method"],
                        "scripts": entry["translation"].get("scripts", ["Latn"]),
                        "languages": [{"code": c, "name": language_name(c), "percent": pack_stats(pack_path(game, c))["percent"]} for c in codes if not (game == sources.HUB and c == "en-us")],
                        "ready": sources.ready(game)})
        out.sort(key=lambda x: (order.index(x["platform"]), x["released"]))
        return out

    def add_language(self, game, code):
        """A new language pack for the game: every key, nothing translated yet."""
        if code not in {x["code"] for x in sources.languages()}:
            raise ValueError(f"{code}: not in translation/languages.json")
        path = pack_path(game, code)
        if path.exists():
            raise FileExistsError(f"{game} already has {code}")
        t = sources.translatable()[game]["translation"]
        keys = list(sources.load(game)["source"])
        official = t.get("official") if code in t.get("official_languages", []) else None
        p = Pack(game, code, {k: None for k in keys}, official)
        path.parent.mkdir(parents=True, exist_ok=True)
        p.save(path)
        return {"game": game, "code": code}

    def project(self, game, language):
        p = self._open.pop((game, language), None) or Project(game, language)
        p.words = self.words
        self._open[(game, language)] = p                        # (the last ones alone kept: a hundred megabytes each)
        for k in list(self._open)[:-3]:
            del self._open[k]
        return p.fresh()

    # --- bookmarks: one per tab of the workshop, kept in the player's data (never in git) ---
    def _marks_path(self):
        return sources.DATA / "settings" / "workshop-marks.json"

    def marks(self):
        """The bookmarks: {"<game>|<language>|<file>": key}."""
        try:
            return json.loads(self._marks_path().read_text("utf-8"))
        except (OSError, ValueError):
            return {}

    def set_mark(self, tab, key=None):
        """A tab's bookmark set (key) or removed (None); all the bookmarks back."""
        m = self.marks()
        if key:
            m[tab] = key
        else:
            m.pop(tab, None)
        self._marks_path().parent.mkdir(parents=True, exist_ok=True)
        self._marks_path().write_text(json.dumps(m, ensure_ascii=False, indent=1), "utf-8")
        return m

    def game_font(self, game, kind):
        """The web font of a game (translation/gamefont.py) made from the player's files, or None."""
        from . import gamefont
        if (game, kind) in (("nes/dq1", "nes"), ("famicom/dq1", "famicom")):     # (made from the ROM alone: no project to read,
            from types import SimpleNamespace                                     # the hub's start not slowed)
            return gamefont.font_file(SimpleNamespace(game=game), kind)
        entry = next((x for x in self.projects() if x["game"] == game), None)
        if not entry or not entry["languages"] or game == sources.HUB:
            return None
        return gamefont.font_file(self.project(game, entry["languages"][0]["code"]), kind)

    def read_files(self, game):
        doc = sources.build(game)
        for k in [k for k in self._open if k[0] == game]:
            del self._open[k]
        return {"game": game, "source": len(doc["source"])}

    def summary(self, game, language):
        return self.project(game, language).summary()

    def check_counts(self, game, language):
        return self.project(game, language).check_counts()

    def checked(self, game, language):
        """The checks of a language were kept since it, or its game's texts, last changed (Project._checked reads them)."""
        f = _checks_file(game, language)
        return sources.unpickled(f, _checks_by(game)) is not None and f.stat().st_mtime > pack_path(game, language).stat().st_mtime

    def values(self, game, language):
        return self.project(game, language).values()

    def rows(self, game, language, **filters):
        return self.project(game, language).rows(**filters)

    def facets(self, game, language, **filters):
        return self.project(game, language).facets(**filters)

    def find(self, game, language, **filters):
        return self.project(game, language).find(**filters)

    def detail(self, game, language, key):
        return self.project(game, language).detail(key)

    def charset(self, game, language):
        return self.project(game, language).charset()

    def change(self, game, language, key, change):
        return self.project(game, language).change(key, change)

    # --- Excel (translation/excel.py) ---
    def measure(self, game, language, key, text):
        """The width of a text being typed (a form or a text), against the room of its place, its checks, and that text in the
        game's notation."""
        p = self.project(game, language)
        try:
            text = join_form(text) if isinstance(text, dict) else text
        except ValueError:                                                # (variants not closed yet)
            return {"text": None}
        m = p.measure(key, text)
        return {**(m or {}), "text": text, "given": p.given(key, text), "checks": found_json(p.found(key, text, measure=m))}            # (the text as the game takes it: the viewer's window shows it as typed)

    def excel_export(self, game, language, path, labels, progress=None):
        from . import excel
        return excel.export(self.project(game, language), path, labels, progress)

    def excel_read(self, game, language, path):
        from . import excel
        return excel.read(self.project(game, language), path)

    def excel_apply(self, game, language, changes):
        """Takes the texts chosen among those of excel_read ([{key, text}])."""
        p = self.project(game, language)
        done = [p.change(c["key"], {"text": c["text"]})["key"] for c in changes]
        return {"done": len(done)}
