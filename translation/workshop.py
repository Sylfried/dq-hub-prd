"""The translation workshop, without its screen: one project per game and language (its language pack, the source texts
and official references of translation/sources.py, the game's method), and what the screen asks of it.

The pack is the only file the workshop writes (and, for Dragon Warrior, the port's language file: translation/legacy.py).
For DQ IV-VI in French, the texts shown as the game will show them come from the patch itself (build_patch.py, read
with the player's ROM and APK): the same code builds the patch, so the screen and the game cannot disagree.
"""
import difflib, json, re, struct, textwrap, unicodedata, zipfile
from collections import Counter, defaultdict

from . import checks, legacy, sources
from .analysis import ENGLISH, TRANSLATION, dq456_canon, dq456_english, pack_stats, translation
from .pack import TAGS, TOKEN, Pack, apply_edits, content, fields, make_edits, official_key, own_text, pack_path, percent, similar

_LEGACY = {"nes/dq1", "famicom/dq1", "mobile/dq4", "mobile/dq5", "mobile/dq6"}   # (the games whose ports' files a change writes: translation/legacy.py)
ON_CHANGE = []                     # f(game, language, key, entry before, entry after) after each change saved (the hub notes its own texts')
NEAR, MAX_EDITS = 0.7, 4             # a text this close to the official one (by words), in at most 4 pieces: official + corrections
BANDS = (100, 90, 75, 50, 25, 0)     # how much alike two texts are, in percent: the filters' values (each from its number to the one before)


def _plain(text):
    return re.sub(r"^@a[^@]*@b|\n?@c\d+@$|@$", "", text or "").strip()


def _plain_name(text):
    """A name as it is read: that of a thing (@4), else a label (@1), without the marks of where it may be cut."""
    m = re.search(r"@4([^@]*)", text or "") or re.search(r"@1([^@]*)", text or "")
    return re.sub(r"\s+", " ", re.sub(r"[;$]", "", m.group(1))).strip() if m else ""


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
_ENCOUNTER = {4: {*range(46), 909, 911}, 5: set(range(38)), 6: set(range(38))}      # (who appears, who is asleep, who strikes first: BattleExecEncount, BattleExecStatus, BattleExecFirstAttack)
_MESSAGES = {"message": (410, 3), "battle": (470, 2), "encounter": (418, 4), "narration": (430, 3)}      # (the message windows, their width and their lines: ui_MsgSetup; a narration's width: CTextAutoReturn::AutoReturn, %3)
_WHO = 226                                                                            # (the tab over a message: the name of who speaks, in the menus' font)
_MENU_FONT = {}
FONTS = {"en-us": "English.font", "ja-jp": "Large.font", "ko-kr": "Korea.font", "zh-cn": "ChinaSL.font", "zh-tw": "ChinaTL.font"}      # (the font of the messages in each language of the mobile games)
# The window a menu text shows in, in the hub's words: win.<its name>, but those the hub names already, or that go by one name.
_WINDOWS = {"SlimeRace": "mg.race", "SlimeTouch": "mg.touch", "Sugoroku": "mg.tnt", "BattleSlime": "mg.slimopolis", "Contest": "mg.contest", "Curling": "mg.curling", "FightStadium": "mg.arena", "Dama": "tip.job",
            "MonG": "gl.svc.keeper", "MonsG": "gl.svc.keeper", "Museum": "win.Museum", "BlackSmith": "file.forge", "ChangeName": "win.ChangeName", "TargetCharaList": "win.TargetCharaList",
            "NENE": "win.TorunekoMiseban", "Network": None}


def window_word(name):
    """What the hub calls a window of the game (a key of its texts), or None."""
    return next((w for start, w in _WINDOWS.items() if name.startswith(start)), "win." + name)


def _text_places(n):
    """{"texts": {key: [place]}, "lists": {file: [place]}, "more": {key of a list: [its other places]}, "spoken": [a file whose other texts a message alone says], "never": [key]}: where DQ n shows its menu texts, its names and its descriptions, and the room they have there, as measured in the game by
    tools/dq456/text_rooms.py. A place: {"window", "cell", "kind": "button" or "cell", "align": 0 from the left, 1 in the middle, 2 up to the right, "width" in pixels of the menus' font, "lines",
    "whole": a name on one line there, whatever its line break}."""
    def read():
        d = json.loads(sources.PLACES.read_text("utf-8"))[f"dq{n}"]
        rooms = [{**dict(zip(("window", "cell", "kind", "align", "width", "lines", "whole"), r)), "kind": "button" if r[2] else "cell"} for r in d["rooms"]]
        return {**{k: {x: [rooms[i] for i in at] for x, at in d[k].items()} for k in ("texts", "lists", "more")}, "spoken": d["spoken"], "never": set(d["never"])}
    return sources.latest(("rooms", n), sources.stamp(sources.PLACES), read)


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
# libdqNcore.so: ardq::MessageMacro::processMessage, ardq::macro_getMacroStat, ardq::TextHook, ardq::TextAPI::getMessage, CTextAutoReturn::AutoReturn):
# - names %a000090 (what the game puts there: %a, its form, its place): {hero}, {leader} (who leads the party), {group} (how many they are), {number}, else {name};
#   {name 2}, {name 3}... the others (Values); a form of a name: {names}, {the name}, {a name}... (FORMS); all in the words of the text's own language (sources.words);
#   %0 before one (the game puts its first letter in capital): {Hero}, {Name}; the form keeps "names": {token: code}, and "names_en", the same in English words (typed,
#   or pasted from the English);
# - variants %A0120%X…%Y…%Z (the game shows the first side when the condition is true: a letter, then the place of the value it goes by): ⟨{leader} masculine: …|…⟩
#   (CONDITIONS; one without a word of its own, as the game has it: ⟨S1500: …|…⟩; "goes_by": {what it goes by: its code}); typed without it, ⟨…|…⟩: that of the text's own
#   variants, in order ("conds"), else of the English's ("conds_en");
# - %3 at the start and %4 at the end of a narration (a wider window; each bubble between them: "wrap"), %0 at the
#   start with no name after it: kept aside ("lead", "tail"); another %0 not before a name: ^;
# - " ;", the line break of a label: a new line ("break": how it is written back, " ;" or the "\n" of the few labels that have it); "$", where a long name may be cut: ‧.
_VAR = re.compile(r"%([A-Z]\d*)%X|%Y|%Z")
_NAMES = re.compile(r"(%0)?(%a\d{5,6})")
_ASKED = re.compile(r"%a\d\d(\d{3,4})|%([A-Z])(\d{3,4})%X")
_LEADER = re.compile(r"%(?:a\d\d|[A-Z])(0?1[12]0)(?!\d)")
_TOKEN = re.compile(r"\{([^{}\n]+)\}")
_LEAD = re.compile(r"^(?:\s*(?:%3|%0(?!%a)))+")
_TAIL = re.compile(r"%4\s*$")
FORMS = {"00": "name", "01": "names", "02": "the_name", "03": "the_names", "04": "a_name", "05": "some_names"}
# What a variant goes by: its letter -> the word said after the value at its place ("= 1", "≤ 1": a number, the same in every language). F and G, J and K: one and the same for the engine.
CONDITIONS = {"A": "masculine", "B": "feminine", "C": "neuter", "M": "plural", "E": "bare", "F": "vowel", "G": "vowel", "J": "ends_s", "K": "ends_s", "D": "alone", "N": "self",
              "H": "= 1", "I": "≤ 1"}
PARTY = {("R", "0000"): "feminine", ("L", "0000"): "sisters"}      # (the whole party, no value of its own: women alone; DQ IV's two sisters both there)
LEADS = "096"                                                      # (O, these three digits, then who leads it: 0 the hero; DQ IV's others: Project.spoken)
# The values by their place (the others: a number when a variant counts them, else a name): who leads is 0120, a guest of the party too, or 0110, its own members alone; what a variant can go by for
# each (Values.asks).
KINDS = {"0090": "hero", "0110": "leader", "0120": "leader", "0860": "group"}
GOES_BY = {"hero": "ABGK", "leader": "ABCGK", "group": "HI", "number": "HI", "name": "ABCMEGKDN"}
CUT = "‧"
_LABEL_BREAK = r"[ \t]*\r?\n?[ \t]*;|\r?\n"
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


def _spaced_as(base, shown, text):
    """A text typed over `shown`, which is `base` as the editor shows it, with the spaces and line breaks of base where what is around them stays: what is left apart is what was typed."""
    a, b, c = (TOKEN.findall(x) for x in (base, shown, text))
    if len(a) != len(b):
        return text
    for tag, i1, i2, j1, _ in difflib.SequenceMatcher(None, b, c, autojunk=False).get_opcodes():
        if tag == "equal":
            c[j1:j1 + i2 - i1] = [x if x.isspace() else y for x, y in zip(a[i1:i2], b[i1:i2])]
    return "".join(c)


def french_spaces(text):
    """The non-breaking spaces the game expects in a French message (it breaks a line at a normal space only:
    CTextAutoReturn; the patch draws them as a space): before ! ? : ; », after «; never the space after the mark "*:" of
    a character. Not in the menus: there SE-GARRIR draws a wider one, and the official texts put a normal space."""
    text = re.sub(r"(?<!\*:) (?=[!?:;»])", "\u00a0", text)
    return re.sub(r"(?<=«) ", "\u00a0", text)


class Values:
    """What the game fills in a text of DQ IV-VI: `at`, {place: (its kind, its number among those of its kind ("" the first, unless the English has several), the codes that ask
    for it)}, the English's (texts[0]) first, in the order they come, then those of the other texts; a place as the game writes it: three digits in DQ IV, four in V and VI."""
    def __init__(self, *texts):
        self.conds, found, numbers, english = {}, {}, set(), ()
        for i, text in enumerate(texts):
            for m in _ASKED.finditer(text or ""):
                place, letter = m[1] or m[3], m[2]
                if letter:
                    self.conds[letter + place] = None
                    if (letter, place.zfill(4)) in PARTY or letter == "O":
                        continue
                    if letter in "HI":
                        numbers.add(place)
                found.setdefault(place, []).append("%a00" + place if letter else m[0])
            if i == 0:
                english = tuple(found)
        kind = lambda p: KINDS.get(p.zfill(4)) or ("number" if p in numbers or p.zfill(4) in NUMBERS else "name")       # noqa: E731
        several, seen, self.at = Counter(map(kind, english)), Counter(), {}
        for place, codes in found.items():
            k = kind(place)
            seen[k] += 1
            self.at[place] = k, " %d" % seen[k] if max(seen[k], several[k]) > 1 else "", codes

    def token(self, place, words, form="00"):
        kind, n, _ = self.at[place]
        word = words[FORMS[form]] if kind == "name" and form in FORMS else words[kind] + ("" if form == "00" else "·" + form)
        return "{%s}" % (word + n)

    def tokens(self, words=None, forms=False):
        """{token: code} of every value, in the words given (sources.words), else as the page knows them ("{the_name 2}"). `forms`: a name in every form it has, asked for or not."""
        words = words or PLAIN
        return {self.token(p, words, c[2:4]): c for p, (kind, _, codes) in self.at.items()
                for c in dict.fromkeys(["%a00" + p, *codes, *("%%a%s%s" % (f, p) for f in FORMS if forms and kind == "name")])}

    def said(self, cond, words=None):
        """What a variant goes by, as the translator reads it before its sides: "{hero} masculine"; the game's own code when it has no word."""
        words, letter, place = words or PLAIN, cond[:1], cond[1:]
        full, word = place.zfill(4), CONDITIONS.get(letter)
        if (letter, full) in PARTY:
            return "{%s} %s" % (words["group"], words[PARTY[letter, full]])
        if letter == "O" and full[:3] == LEADS:
            who = "{%s}" % words["hero"] if full[3] == "0" else words.get("O" + full[3])
            return "{%s} %s" % (words["leader"], who) if who else cond
        return f"{self.token(place, words)} {words.get(word, word)}" if word and place in self.at else cond

    def asks(self, place):
        """The codes of what a variant can go by at a place: what the engine answers there (macro_getMacroStat and TextHook::getMacroStat: in DQ V and VI the hero is a man, never asked, and there are no
        sisters; the party's names, 0220, are one or several; who acts, 0010, may be his own target, 0180), then what the texts ask of it beside."""
        kind, full, n = self.at[place][0], place.zfill(4), len(place)
        never = ("AB" if kind == "hero" and n == 4 else "") + ("" if full == "0220" else "D") + ("" if full == "0180" and "0010"[-n:] in self.at else "N")
        party = {"group": [x + p[-n:] for (x, p), word in PARTY.items() if n == 3 or word != "sisters"], "leader": ["O" + (LEADS + str(i))[-n:] for i in range(10 if n == 3 else 1)]}.get(kind, [])
        of = lambda c: kind == "leader" if c[0] == "O" else kind == "group" if (c[0], c[1:].zfill(4)) in PARTY else c[1:] == place       # noqa: E731
        return list(dict.fromkeys([*(x + place for x in GOES_BY[kind] if x not in never), *party, *filter(of, self.conds)]))

    def goes_by(self, words=None):
        """{what a variant typed can go by: its code}: what each value can answer in one game or another, the party, then the texts' own."""
        digits = len(next(iter(self.at), "0000"))
        party = [x + p[-digits:] for x, p in PARTY] + ["O" + (LEADS + str(i))[-digits:] for i in range(10)]
        return {self.said(c, words): c for c in (*(x + p for p, (kind, _, _) in self.at.items() for x in GOES_BY[kind]), *party, *self.conds)}


PLAIN = {**{w: w for w in sources.WORDS}, "colon": ": "}


def capital(token):
    """The token of a name the game writes with a capital (%0): {Name}; {^名前} where the word has no capital."""
    up = token[:2].upper() + token[2:]
    return up if up != token else "{^" + token[1:]


def hide_codes(form, english="", words=None, given=""):
    """The form with what the translator types instead of the codes (see above); the English gives the names and
    the conditions a text without them can take, `given` those the game fills there too (Project.given_values)."""
    words = words or PLAIN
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
    values = Values(english, given, *(t for _, t in pieces))
    if values.at or values.conds:
        names, plain = values.tokens(words, forms=True), sources.words("en-us")
        token = {c: t for t, c in names.items()}

        def hide(text):
            text = _NAMES.sub(lambda m: capital(token[m.group(2)]) if m.group(1) else token[m.group(2)], text)
            return _VAR.sub(lambda m: "⟨" + values.said(m.group(1), words) + words["colon"] if m.group(1) else "|" if m.group(0) == "%Y" else "⟩", text)
        out = _put(out, [(where, hide(text)) for where, text in pieces])
        out["names"], out["names_en"] = names, values.tokens(plain, forms=True)
        out["goes_by"] = {**values.goes_by(plain), **values.goes_by(words)}
        en, own = ([m.group(1) for m in _VAR.finditer(t) if m.group(1)] for t in (english, "".join(t for _, t in pieces)))
        out["conds"], out["conds_en"] = own or en, en
    if any("%0" in t for _, t in _pieces(out)):           # (another %0: ^, the capital of what follows)
        out = _put(out, [(where, text.replace("%0", "^")) for where, text in _pieces(out)])
        out["caret"] = True
    if out["kind"] in ("fields", "parts"):               # (a label's line break: typed as a new line; a lone \r, which the game draws as nothing, left out)
        out["break"] = "\n" if "\n" in english and ";" not in english else " ;"
        out = _put(out, [(where, re.sub(_LABEL_BREAK, "\n", v).replace("\r", "").replace("$", CUT)) for where, v in _pieces(out)])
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


_SAID = re.compile(r"\s*((?:\{[^{}]+\})?[^{}⟨⟩|:：]*(?:\{[^{}]+\})?) ?[:：] ?")         # (what a variant goes by, at its start: Values.said)


def _show_variants(texts, form):
    """The texts of a form with their variants as the game writes them (the inverse of hide_codes)."""
    goes_by, own = {k.lower(): c for k, c in form.get("goes_by", {}).items()}, form.get("conds", [])
    bare = iter(own if sum(t.count("⟨") for t in texts) <= len(own) else form.get("conds_en", []))
    out = []
    for text in texts:
        res, depth, i = [], 0, 0
        while i < len(text):
            ch = text[i]
            i += 1
            if ch == "⟨":
                m, given = _SAID.match(text, i), next(bare, None)          # (one typed without what it goes by: that of the variant at the same place)
                said = re.sub(r"\s+", " ", m.group(1).strip()) if m else ""
                cond = goes_by.get(said.lower()) or (said if re.fullmatch(r"[A-Z]\d{3,4}", said) else None)
                if cond:
                    i = m.end()
                elif not given:
                    from hub.library import said as error
                    raise ValueError(error("said.variant"))
                res.append("%" + (cond or given) + "%X")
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
        cut = lambda m: "-;" if m[1] else form["break"]                                          # noqa: E731 (after a hyphen: no space)
        form = _put({k: v for k, v in form.items() if k != "break"}, [(where, re.sub(r"(-?)[ \t]*\r?\n[ \t]*", cut, v.strip("\r\n")).replace(CUT, "$")) for where, v in _pieces(form)])
    if "codes" in form:                                     # (Dragon Warrior's {hero}, {wait}...: typed in the language of the text)
        codes = {t.lower(): c for t, c in form["codes"].items()}
        form = {k: v for k, v in form.items() if k != "codes"} | {"text": _TOKEN.sub(lambda m: codes.get(m.group().lower(), m.group()), form["text"])}
    extra = ("conds", "conds_en", "goes_by", "names", "names_en", "lead", "tail", "wrap", "caret")
    if not any(k in form for k in extra):
        return form
    pieces = _pieces(form)
    texts = [t for _, t in pieces]
    if "goes_by" in form or any("⟨" in t for t in texts):
        texts = _show_variants(texts, form)                 # (before the names: what a variant goes by names one)
    if "names" in form:
        texts = [_show_names(t, {**form.get("names_en", {}), **form["names"]}) for t in texts]
    if "caret" in form or "goes_by" in form:
        texts = [t.replace("^", "%0") for t in texts]
    out = _put(form, list(zip([w for w, _ in pieces], texts)))
    body = "body" if "body" in out else ("text" if "text" in out else None)
    if body and out[body].strip():
        said = re.sub(r"[ \t]*\n?㈡\n?[ \t]*", "%4\n㈡\n%3", out[body]) if form.get("wrap") else out[body]   # (a bubble typed " ㈡ " too)
        out[body] = form.get("lead", "") + said + form.get("tail", "")
    return {k: v for k, v in out.items() if k not in extra}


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
              "Rainbow Drop shrine": "gl.map.rainbow_shrine", "Charlock lowest level": "gl.map.charlock_bottom", "Swamp Cave": "gl.map.swamp_cave", "Never shown": "ctx.never"}


# who says it, as the gallery calls them (gl.char.…): those the contexts put at a place; those their titles tell
_DW_WHO = {"wizard": "wizard", "guard": "guard", "merchant": "merchant", "woman": "villager_woman", "man": "villager", "fighter": "fighter"}
_DW_LOOKS = (("King Lorik", "king"), ("Princess Gwaelin|Gwaelin's Love", "gwaelin"), ("The Dragonlord", "dragonlord"), ("Key shop", "wizard"), ("Tantegel Castle guard", "guard"),
             ("Fairy Water shop", "villager_woman"), ("Inn|.*[Ss]hop\\b", "merchant"))
# a name: what it is, what its halves are, where the game writes it
_DW_NAMES = {"item": ("Item name", "line", "inventory, shops, equipment, messages"), "item_b": ("Item name", "line", "inventory, messages"), "spell": ("Spell name", "", "SPELL window, dialogs"),
             "enemy": ("Enemy name", "part", "battle messages")}
_DW_VALUES = {"hero": 6, "enemy": 11, "a_enemy": 13, "item": 12, "a_item": 14, "spell": 8, "amount": 3, "points": 6, "amount_points": 9, "s": 1, "blank": 1, "indent": 1}      # (how long what the game puts there is, mostly)
_DW_GLUED = re.compile(r" (?=[!?:;»])|(?<=«) ")      # (the spaces that end no line: ports/dw/translation.py GLUED)
_PORT_PAGES = {"game": "menu.difficulty", "language": "language.title"}      # (the texts of a page whose name is not menu.<its section>)


class Project:
    STATES, original = TRANSLATION, False

    def __init__(self, game, language):
        self.game, self.language = game, language
        entry = sources.translatable()[game]
        t = entry["translation"]
        self.title, self.method = entry["title"], t["method"]
        self.nes, self.kana = self.method == "from-scratch" and game != sources.HUB, game == "famicom/dq1"      # (ports/dw's two games; the Famicom's)
        self.file_names = t.get("files", {})
        self.path = pack_path(game, language)
        self.cache = sources.latest(("texts", game), sources.texts_stamp(game), lambda: sources.load(game))      # (one for all its languages: never changed)
        self.source = self._texts()
        self.info = self.cache.get("info", {})
        self.keys = list(self.source)                       # the game's order
        self._load_pack(t.get("official"))
        self.official_en, self.official, self.engine, self.font, self.adv = {}, {}, None, None, None
        self.canon = lambda s: s
        if self.method == "official-alignment":
            self.n = int(game.rsplit("dq", 1)[1])
            self.P = sources.patch(self.n)
            texts = self.cache["official"]["texts"]
            self.official_en, self.official = texts["en-us"], {} if self.original else texts.get(language, {})
            self.canon = dq456_canon(self.n)
            self.font = self._font()
            self.adv = self.P["make_adv"](self.font) if self.font else None
            if language == "fr-fr":
                self.engine = self._engine()
                self.adv = self.engine.adv if self.engine else self.adv      # (the letters the patch adds to the font, too)
        self.empty = sources.empty_keys(game)               # English that says nothing: nothing to do
        self.silent = sources.silent_official(game, language)   # official texts that say nothing: no translation
        self.english, others, self.alike_en = self._against_ds()
        self.removed = [k for k, how in self.english.items() if how == "removed" and k not in self.source]       # (texts of the DS the mobile no longer has: shown when asked for, nothing to translate)
        self.source = {**self.source, **dict.fromkeys(self.removed, "")} if self.removed else self.source
        self.moved = {k: self._nearest(k, keys) for k, keys in others.items()}
        self.moved = {k: v for k, v in self.moved.items() if v}
        self._classify()
        self.contexts = sources.contexts(game)
        self._final, self._rooms, self._fonts, self._used, self._twins, self._levels, self._alike, self._was = {}, None, None, None, None, {}, {}, None
        self.words = sources.words(language)                # what its codes are called in the language (hide_codes)

    def _texts(self):
        """The game's texts, to translate (shared: never changed)."""
        return self.cache["source"]

    def _against_ds(self):
        """analysis.dq456_english; nothing for a game without an official version."""
        return dq456_english(self.game, self.cache) if self.method == "official-alignment" else ({}, {}, {})

    def _kind(self, f):
        """What a file of texts holds, by the first letters of its name (games/catalog.json "files", the longest), or None."""
        return "port" if f == "port" else next((self.file_names[f[:n]] for n in range(len(f), 1, -1) if f[:n] in self.file_names), None)

    def file_label(self, f):
        """The same, as a text of the hub (hub_words)."""
        kind = self._kind(f)
        return "{@file.%s}" % kind if kind else ""

    def where(self, key):
        """What a text is and where, when it shows, to read at a glance: [{row, title, lines}], in texts of the hub (hub_words). Its rows: "who" says it ("pic": that one's picture, hub/medals.py
        standing) or "what" it is; "where": a place (its chapters), a window (its room there; "over": the text goes past it); "when"; "also": where else it is. DQ IV-VI: _in_game. Dragon Warrior,
        Dragon Quest: text_contexts.json of the port ("when: place, who at x,y; place; the question it answers; a detail..." | ..., read in the game's code; the English of the dw.at.… texts), else
        its window; a name: where the game writes it."""
        if key.startswith(sources.PORT):
            return self._in_port(key)
        if self.method == "official-alignment":
            return self._in_game(key)
        out, at, seen = [], dw_word, []
        def add(row, title, *lines, **more):
            g = {"row": row, "title": title, "lines": [x for x in lines if x], **more}
            out.extend([g] if g not in out else [])
        for part in [x.strip() for x in self.contexts.get(key, "").split(" | ") if x.strip()]:
            title, sep, rest = part.partition(": ")
            entries = [x.strip() for x in (rest if sep else part).split("; ") if x.strip()]
            found = [re.fullmatch(r"(.+?), (.+?) at (\d+),(\d+)", e) for e in entries]
            for look in [_DW_WHO[m[2]] for m in found if m] or [x for start, x in _DW_LOOKS if re.match(start, title)][:1]:
                if look not in seen:
                    seen.append(look)
                    add("who", "{@gl.char.%s}" % look, pic=look)
            for e, m in zip(entries, found):
                if m or e in _DW_PLACES:
                    add("where", at(m[1] if m else e), f"({m[3]}, {m[4]})" if m else "")
            said = [self._told(e) if e in self.source else at(e) for e, m in zip(entries, found) if not m and e not in _DW_PLACES]
            if sep:
                add("when", at(title), *said)
            else:
                for x in said:
                    add("when", x)
        file, name, part = (key.split(".") + ["", ""])[:3]
        if file in _DW_NAMES:
            what, line, place = _DW_NAMES[file]
            add("what", at("Article of the enemy's name in {a_enemy}" if part == "article" else what), at(f"{line} {part}") if line and part.isdigit() and not self.kana else "")
            add("where", at(place))
        elif not out:
            from ports.dw.texts import WINDOW_WHERE
            where = re.fullmatch(r"(.+?)(?:, row (\d+), column (\d+))?", self.info.get(key, {}).get("where") or WINDOW_WHERE.get(name, ""))
            if where:
                add("where", at(where[1]), at("row {row}, column {column}", row=where[2], column=where[3]) if where[2] else "")
        return out + self._same(key)

    def _in_port(self, key):
        """where() of a text a port adds to its game: the page of its Esc menu (the name it has there), or what it is for (ctx.port.…); what it explains."""
        section, _, name = key[len(sources.PORT):].partition(".")
        said = lambda k: re.sub(r"[{}|]", " ", self.result(k)[1] or self.source[k])                   # noqa: E731
        page = next((k for k in (sources.PORT + x for x in (f"menu.{section}", _PORT_PAGES.get(section, ""))) if k in self.source), None)
        of = re.fullmatch(r"(.+?)(?:[._](desc|hint|note))", name)
        of = of if of and f"{sources.PORT}{section}.{of[1]}" in self.source else None
        out = [{"row": "what", "title": "{@file.port}", "lines": []}, {"row": "where", "title": "{@ctx.port.page|page=%s}" % said(page) if page else "{@ctx.port.%s}" % section, "lines": []}]
        if of:
            out.append({"row": "when", "title": "{@ctx.port.%s|name=%s}" % ("goal" if section == "achievements" else "hint", said(f"{sources.PORT}{section}.{of[1]}")), "lines": []})
        return out

    def _in_game(self, key):
        """where() of DQ IV-VI, as the game's own files say it (hub/text_contexts.py). A message: who says it; its places and their chapters; when: what was just read that the party answers to, the
        action of a battle, what its file is for. A menu text, a name, a description: what it is, or what it is about; its windows, the least at ease first."""
        from hub import library, text_contexts
        out, file, kind = [], self._file(key), self._kind(self._file(key))
        add = lambda row, title, *lines, **more: out.append({"row": row, "title": title, "lines": [x for x in lines if x], **more})      # noqa: E731
        word = lambda k, **v: "{@%s}" % "|".join([k] + [f"{n}={x}" for n, x in v.items()])            # noqa: E731
        if key not in self.state or not kind:
            return [{"row": "what", "title": self.file_label(file), "lines": []}] if kind else []
        if self._used is None:
            self._used = text_contexts.used(self.game)
        U, text, windows = self._used, self.result(key)[1], {}
        name = lambda k: _plain_name(self.result(k)[1] or self.source[k]) if k in self.source else ""      # noqa: E731
        some = lambda names, most: ", ".join(names[:most]) + (f" +{len(names) - most}" if len(names) > most else "")      # noqa: E731
        for p in sorted((p for p in self.places(key) if window_word(p["window"])), key=lambda p: p["width"]):
            g = windows.setdefault(window_word(p["window"]), {"lines": [], "over": False, "button": False})
            line = word("ctx.px" if p["lines"] == 1 or p["lines"] > 5 else "ctx.px.lines", n=round(p["width"]), lines=p["lines"])
            g["lines"] += [line] if line not in g["lines"] else []
            g["over"] = g["over"] or bool(self._over(p, *self._said(self.given(key, text), p)))
            g["button"] = g["button"] or p["kind"] == "button"
        about, used = ([n for n in dict.fromkeys(map(name, U[x].get(key, ()))) if n] for x in ("about", "use"))
        m = _DIALOG.fullmatch(text or "") or _DIALOG.fullmatch(self.source[key] or self.official_en.get(key, ""))
        talk, npc, label = kind in ("map", "party", "pioneer"), bool(m) and m.group(2).lstrip().startswith("*:"), key.startswith("b1")
        at = U["at"].get(key) or U["at"].get(U["near"].get(key), ())
        if about or used:
            add("what", word("ctx.opinion" if kind == "torneko" else "ctx.about" if about else "ctx.use", name=some(about or used, 3)))
        elif label and not kind.startswith("menus"):
            add("what", self.file_label(file))
        elif label:
            add("what", word("ctx.button" if any(g["button"] for g in windows.values()) else "ctx.label"))
        elif m and not windows:
            mine = re.match(r"@a([^@]*)@b", self.source[key] or "")
            sheet = U["who"].get(mine.group(1).strip()) if mine and mine.group(1) else next((h for _, _, h in at if h is not None), None) if npc else None
            add("who", m.group(1) or word("who.npc" if npc else "who.narration"), **({"pic": sheet} if sheet is not None else {}))
        else:
            add("what", self.file_label(file))
        for w, g in windows.items():
            add("where", word(w), *g["lines"], over=g["over"])
        by = {}
        rows = lambda k: [(w, c) for w, c, _ in U["at"].get(k, ())] or [(w, [c]) for w, c, _ in U["after"].get(k, ())]      # noqa: E731
        near = not rows(key) and U["near"].get(key)
        if rows(near or key):
            places = text_contexts.names(self.game, library.settings().get("language") or "en-us")
            for where, chapters in rows(near or key):
                by.setdefault(places(where), set()).update(chapters)
        for where, chapters in by.items():
            when = text_contexts.chapters(self.game, sorted(chapters))
            if where or when:
                add("where", where or when, when if where else "", word("ctx.near") if near else "")
        never, spoken = (label and not windows and x in _text_places(self.n)[of] for x, of in ((key, "never"), (file, "spoken")))
        if label and not windows and not by:
            add("where", word("ctx.never" if never else "ctx.message" if spoken else "ctx.guess"), *([word("ctx.never.why")] if never else [self._told(k) for k in U["place"]] if spoken else []))
        elif not by and not windows:
            add("where", self.file_label(file) if not talk else word("ctx.nowhere"))
        answers = list(dict.fromkeys(b for _, _, b in U["after"].get(key, ()) if b))
        acts = [n for n in dict.fromkeys(name(f"{self.NAMES[3]}#{a - 1}") for a in U["acts"].get(key, ())) if n]
        for b in answers:
            add("when", word("ctx.answer"), self._told(b))
        if acts:
            add("when", word("ctx.acts"), some(acts, 6))
        if talk and not answers and (by or kind == "party"):
            add("when", word("ctx.party" if kind == "party" else "ctx.talk" if any(h is not None for _, _, h in at) else "ctx.scene"))
        elif not (talk or acts or never or spoken or label and kind.startswith("menus")):
            add("when", word(f"file.{kind}.tip"))
        if self._taken(key):
            add("also", word("ctx.taken", key=self._taken(key)), self._told(key, text=self.official_text(self._taken(key), key)))
        if U["told"].get(key) in self.source:
            add("also", word("ctx.told"), self._told(U["told"][key]))
        return out + self._same(key)

    def _same(self, key):
        """The texts with the same English, for one someone would say twice the same way: a sentence."""
        if self._twins is None:
            self._twins = defaultdict(list)
            for k, t in self.source.items():
                if not k.startswith((sources.PORT, "b1")) and len(t) > 24:
                    self._twins[re.sub(r"\s+", " ", t)].append(k)
        same = [k for k in self._twins.get(re.sub(r"\s+", " ", self.source[key]), ()) if k != key] if not key.startswith("b1") else []
        return [{"row": "also", "title": "{@ctx.same}", "lines": [", ".join(same[:6]) + (f" +{len(same) - 6}" if len(same) > 6 else "")]}] if same else []

    def _told(self, key, most=140, text=None):
        """What a message says (`text`: another text at its place), cut short, after who says it."""
        src = self.source[key]
        text = text or self.result(key)[1] or src
        f = hide_codes(split_form(widest_sides(text, len), src), src, self.words) if not self.nes else {"text": re.sub(r"\{\w+\}", " ", text)}
        said = re.sub(r"\s+", " ", re.sub(r"[㈡㈢^]", " ", f.get("body") or f.get("text") or _plain_name(text))).strip()
        said = said if len(said) <= most else said[:said.rfind(" ", 0, most)] + "..."
        return (f"{f['who']}{self.words['colon']}" if f.get("who") else "") + said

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
            self._fonts["menu"] = None if self.original and self.language != "en-us" else _menu_font(sources.mobile_files(self.n)["base"])      # (the menus' fonts of the other languages: not read here)
        return self._fonts

    def marks(self, key):
        """The marks the game takes in a text, whatever its source has: a message of DQ IV-VI a new bubble, a pause (not in the bar of a description), a capital (^), a line break where
        the patch keeps it (wrap_like: a message of a dialog window whose English breaks its lines; elsewhere the game breaks them itself); a label a line break where the English has
        one, or where one of its places has room for two lines; a name where it may be cut. Dragon Warrior, Dragon Quest, a dialog: a line break, the ▼ waiting for a button; the one's
        other blank and indent, the other's pause."""
        src = self.source[key]
        if self.nes:
            dialog = self.info.get(key, {}).get("kind") == "dialog"
            return ["newline", "wait", *(("pause",) if self.kana else ("blank", "indent"))] if dialog else [] if key.startswith(sources.PORT) or "\n" not in src else ["newline"]
        if self.method != "official-alignment" or "#" not in key:
            return []
        file = key.split("#")[0]
        if not file.startswith("b0"):
            lines = re.search(r"[\n;]", src) or any(p["lines"] > 1 and not p["whole"] for p in self.places(key))
            return (["newline"] if lines else []) + (["cut"] if file in self.NAMES else [])
        out = ["capital"] if self._described(key) else ["bubble", "pause", "capital"]
        m = _DIALOG.fullmatch(src)
        if m and "\n" in m.group(2) and not self._described(key):
            out.insert(0, "newline")
        return out

    # The editor's keyboard: what each mark writes; the codes of Dragon Warrior and those of Dragon Quest; what a variant's letter is told as in the guide (the hub's texts "cond.*").
    MARKS = {"newline": "\n", "cut": CUT, "bubble": "\n㈡\n", "pause": "㈢", "capital": "^"}
    NES_CODES = ("hero", "enemy", "a_enemy", "item", "a_item", "spell", "amount", "points", "amount_points", "s"), ("hero", "enemy", "item", "spell", "amount")
    COND_TEXTS = {"=": "one", "≤": "one_none"}

    def codes(self, key):
        """The editor's keyboard for a text: [["values" or "layout", [key...]]...], each key of the game always there, at its place. A key: "put", what it writes (‸: where the cursor goes),
        "mark", its name when that says nothing, "tip", what it does (two texts of the hub), "on", whether the game takes it in this text, "more", what else its value can be written as."""
        marks = self.marks(key)
        if self.nes:
            takes = checks.filled(self.source[key], self.info.get(key, {}).get("kind"), self.kana)
            code = lambda w: "{%s}" % self.words.get(w, w)                          # noqa: E731
            values = [{"put": code(w), "tip": "guide.dw." + w, "on": "{%s}" % w in takes} for w in self.NES_CODES[self.kana]]
            layout = [{"put": "\n" if w == "newline" else code(w), "mark": "chip.break" if w == "newline" else "", "tip": ("guide.fc." if self.kana and w == "newline" else "guide.dw.") + w, "on": w in marks}
                      for w in ("newline", "wait", *(("pause",) if self.kana else ("blank", "indent")))]
            return [["values", values], ["layout", layout]] if "." in key and not key.startswith(sources.PORT) else []
        if self.method != "official-alignment" or "#" not in key:
            return []
        words, of = self.spoken(), Values(self.source[key], self.given_values(key))
        def side(c, said):
            party = PARTY.get((c[0], c[1:].zfill(4)))
            tip = "leads" if c[0] == "O" else "women" if party == "feminine" else party or CONDITIONS[c[0]]
            return {"put": "⟨%s%s‸|⟩" % (said, words["colon"]), "say": said, "tip": "cond." + self.COND_TEXTS.get(tip[:1], tip)}
        order, values = ("hero", "leader", "group", "name", "number"), []
        spelled = self.language[:2] not in ("ja", "ko", "zh")            # (no article, no plural, no capital in the others)
        for place, (kind, _, _) in sorted(of.at.items(), key=lambda x: order.index(x[1][0])):
            names = [of.token(place, words, f) for f in (FORMS if spelled and kind == "name" else ("00",))]
            forms = [{"put": x} for n in names for x in (n, capital(n))] if spelled and kind not in ("group", "number") else []
            sides = [side(c, said) for c in of.asks(place) if (said := of.said(c, words)) != c]      # (one without a word of its own: not offered)
            values.append({"put": names[0], "tip": "guide.dq456." + kind, "on": True, "more": forms + sides})
        layout = [{"put": self.MARKS[m], "mark": "chip." + ("break" if m == "newline" else m), "tip": "guide.dq456." + m, "on": m in marks} for m in self.MARKS]
        return ([["values", values]] if values else []) + [["layout", layout]]

    def places(self, key):
        """Where the game shows a menu text, a name or a description, and the room it has there (_text_places); [] when it is not known. A name: of its list's places, those its English fits in (the
        game shows it in no other), or the widest."""
        file = key.split("#")[0]
        if self.method != "official-alignment" or not self.adv or not file.startswith("b1") and not self._described(key):      # (without the game's files, no font to measure with)
            return []
        at = _text_places(self.n)
        every = at["texts"].get(key) or at["lists"].get(file, []) + at["more"].get(key, [])
        fits = [p for p in every if not self._over(p, *self._said(self.source[key], p))] if key not in at["texts"] else every
        return fits or every and [max(every, key=lambda p: p["width"])]

    @staticmethod
    def _over(place, width, lines):
        """Whether a text goes past its place: too wide ("room"), too many lines ("room_lines"), or not (None)."""
        return "room" if width > round(place["width"]) else "room_lines" if lines > place["lines"] else None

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

    def zone(self, key, measure=None):
        """Where a text shows, in the game's units, to draw it in a window of that size in the workshop's list:
        {"kind", "width", "lines", "exact"} (width None: unknown; lines None: the game turns the pages). DQ IV-VI: a
        message (its window 410 wide; in battle 470, 418 as it begins; a narration 430: CTextAutoReturn), in the
        menus' font a description, a button or a cell of a window ("align": where its text begins), the place measure()
        told ("label", not exact: a place not known, the widest English beside it); "whole": a name on one line there, its line break left out (a message that says it too). Dragon Warrior: a dialog
        22 letters a line, a window's text its letters."""
        if key.startswith(sources.PORT):                    # (a port's own text: in its menus, as wide as they let it)
            return {"kind": "port", "width": 22 if self.method == "from-scratch" else 410, "lines": None, "exact": False}
        if self.method != "official-alignment":
            info = self.info.get(key, {})
            if info.get("kind") == "dialog":
                return {"kind": "dialog", "width": info["per_line"] if self.kana else 22, "lines": None, "exact": True}
            per, limit = info.get("per_line"), info.get("limit")
            return {"kind": info.get("kind") or "window", "width": per or limit, "exact": bool(per or limit),
                    "lines": (limit + per - 1) // per if per and limit else (1 if limit else None)}
        desc = self._described(key)
        if key.startswith("b0") and not desc:
            file, _, n = key.partition("#")
            kind = "narration" if "%3" in self.source[key] else "message" if file not in _BATTLE.get(self.n, ()) else "encounter" if file == "b0801000" and int(n) in _ENCOUNTER[self.n] else "battle"
            return {"kind": kind, "width": _MESSAGES[kind][0], "lines": None, "exact": True}
        m = measure or self.measure(key, self.source[key]) or {}
        p = m.get("at")
        if p:
            return {"kind": "desc" if desc else p["kind"], "width": round(p["width"]), "lines": p["lines"] if desc or p["kind"] == "button" else None, "exact": True, "align": p["align"], "whole": bool(p["whole"])}
        return {"kind": "label", "width": m.get("max"), "lines": None, "exact": False, "whole": key.split("#")[0] in _text_places(self.n)["spoken"]}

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
        elif self.nes:
            said, source = re.sub(r"\{[^}]*\}", "", text), self.source[key]
            if self.kana:
                lost = lambda c: not self._kana_shown(c, key)                          # noqa: E731
            elif key.startswith(("title.", "credits.")):        # (letters of their own; two alone added to the title's)
                from ports.dw import screens
                most = screens.added({k: text if k == key else own_text(self.pack.texts.get(k)) or "" for k in self.keys if k.startswith("title.")}, "title.")[:len(screens.TITLE_EXTRA)]
                lost = lambda c: screens.unshown(c) or key.startswith("title.") and screens.added({key: c}, "title.")[:1] not in [[], *([x] for x in most)]
            else:
                ok = _dw_letters()
                lost = lambda c: c not in ok                                          # noqa: E731
            return sorted({c for c in said if c not in source and not c.isspace() and lost(c)})
        else:
            return []
        skip = set(self.source[key]) | set("\r\n\t㈡㈢\ufffd")
        return sorted({c for c in said if c not in ok and c not in skip})

    @staticmethod
    def _kana_shown(c, key):
        """Whether Dragon Quest draws a letter there: one of its tiles, with its ゛ ゜ on the row above, which the top of a window leaves on the map (ド has a tile of its own)."""
        from ports.dw import japanese as J
        base, *marks = unicodedata.normalize("NFD", c)
        on_top = key.endswith(".title") or key in ("window.command.01", "window.command_battle.01", "window.spell.01")
        return c in J.TILES or base in J.TILES and not on_top and all(m in "\u3099\u309A" for m in marks)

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
        elif self.kana:
            return [list("ー、。「"), list("!?…*:"), []]
        elif self.nes:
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
            menu = z.read(P["MENU_FONT_PATH"]) if P["MENU_FONT_PATH"] in z.namelist() else None

        def messages():                                         # (the English and French ones alone, unpacked: long in Python)
            files = P["nds_files"](P["load_rom"](str(rom)))
            return {k: P["lz10"](v) if "lz10" in P else v for k, v in files.items() if re.match(r"data/(MESS|MENULIST)\d?/(EN|FR)/", k, re.I)}
        return P["Texts"](sources.kept(f"translation/{self.game}/messages", [sources.texts_stamp(self.game)[0], sources.stamp(rom)], messages), self.font, raw, menu)

    NAMES = ("b1000000", "b1001000", "b1002000", "b1003000", "b1005000", "b1007000")     # items, characters, monsters, spells, tactics, places: a message can show them too

    def measure(self, key, text):
        """How wide what the text says is in the font of its place, as the game counts it, against the room of that
        place (never against the text it translates): {width, max, over, lines, max_lines, exact}; DQ IV-VI only. A message: the
        game breaks its lines itself and turns the pages (CTextAutoReturn), as a port does its own texts ("auto": they
        always fit), but for the name of who speaks, in its tab ("who"). A menu text, a name, a description: in the
        menus' font, in the place where it is the least at ease of all those where the game shows it ("at": places()); too
        wide ("room"), too many lines ("room_lines"). A text the game shows nowhere: "never". Its place not known: against
        the widest English beside it ("wider", not exact)."""
        if not self.adv or text is None:
            return None
        m = _DIALOG.fullmatch(text)
        places = self.places(key)
        if key.startswith(sources.PORT) or m and not self._described(key) or not places and key.split("#")[0] in _text_places(self.n)["spoken"]:
            who = m.group(1) if m else ""
            w = self._width(who) if who and "%" not in who else 0
            return {"auto": True, "over": "who" if w > _WHO else None, **({"width": w, "max": _WHO} if w > _WHO else {})}
        if not m and not key.startswith("b1"):
            return None
        said = [(p, *self._said(self.given(key, text), p)) for p in places]
        if said:
            p, w, lines = max(said, key=lambda x: (self._over(*x) is not None, x[1] / x[0]["width"]))
            return {"width": w, "max": round(p["width"]), "over": self._over(p, w, lines), "lines": lines, "max_lines": p["lines"], "exact": True, "at": p}
        w = self._said(text)[0]
        if key in _text_places(self.n)["never"]:
            return {"width": w, "over": None, "never": True, "exact": True}
        if self._rooms is None:
            self._rooms = self._near()
        most = self._rooms.get(key)
        return {"width": w, "max": most, "over": "wider" if w > most else None, "exact": False} if most else None

    def turns(self, key, text):
        """{"lines": how many its longest window takes, "max_lines": how many it has} for a message of DQ IV-VI: past them the game goes on in another one. Broken as its engine does
        (CTextAutoReturn::AutoReturn): after the last space or hyphen before its width; the widest side of each variant, a name of an average width. Dragon Warrior: a dialog's, 22 letters each, no
        word cut, between two ▼: past them the first ones scroll away before the player is waited for."""
        if self.game == "nes/dq1" and self.info.get(key, {}).get("kind") == "dialog":
            said = re.sub(r"\{(\w+)\}", lambda m: "x" * _DW_VALUES.get(m[1], 0), _DW_GLUED.sub("x", text or "").replace("{wait}", "\f"))
            return {"auto": True, "lines": max(sum(len(textwrap.wrap(line, 22)) or 1 for line in turn.strip("\n").split("\n")) for turn in said.split("\f")), "max_lines": 8}
        m = _DIALOG.fullmatch(self.given(key, text) or "") if self.adv and key.startswith("b0") and not self._described(key) else None
        if not m or not m.group(2).strip():
            return {}
        wide, lines = lambda x: self.P["text_width"](x, self.adv), []
        width, most = _MESSAGES[self.zone(key)["kind"]]
        for window in widest_sides(m.group(2), wide).split("㈡"):
            n, w, last, broken = 1, 0, None, False           # last: the width since the last place where the line can be broken
            for c in re.findall(r"%a\d{6}|%[A-Za-z]?\d*|\n|[^\n]", window.strip()):
                if c == "\n":
                    n, w, last, broken = n + (not broken), 0, None, False          # (one that follows a line just broken counts for it)
                    continue
                w, last, broken = w + wide(c), None if last is None else last + wide(c), False
                if c in " -":
                    last = 0
                if w >= width:
                    n, w, last, broken = n + 1, last or 0, None, not last
            lines.append(n)
        return {"lines": max(lines), "max_lines": most}

    def given(self, key, text):
        """A text as the patch gives it to the game (DQ IV-VI's messages and descriptions: their line breaks; the game then breaks the lines of a message that are too wide)."""
        if self.method != "official-alignment" or not self.adv or not text or not key.startswith("b0"):
            return text
        cell = self._described(key)
        return self.P["wrap_cell"](text, self.source[key], self.menu_adv, *cell) if cell else self.P["wrap_like"](text, self.source[key], self.adv, own=True, wide_cap=self.P["DIALOG_CAP"])

    def _flow(self, key, text):
        """A message as the editor shows it and writes it: its line breaks where the game has them (given), all in one line where it breaks them itself; a new bubble on a line of its own."""
        if self.method != "official-alignment" or not key.startswith("b0") or not text:
            return text
        text = text.replace("\r", "")
        if self.original:                                       # (given as it is)
            return text
        cell, source = self._described(key), self.source[key].replace("\r", "")
        head, body, foot = self.P["split_msg"](self.P["wrap_like"](text, source.replace("\n", "") if cell else source, lambda c: 0, own=True))
        return head + (body.replace("\n", " ") if cell else body).rstrip() + foot

    def typed(self, key, text):
        """A text as it is kept once typed: the line breaks the game would not show left out (_flow), the spaces of its place (French: french_spaces; a label: its line break and no
        non-breaking space, as the patch gives it)."""
        if self.method != "official-alignment" or "#" not in key:
            return text
        if key.startswith("b0"):
            return french_spaces(self._flow(key, text)) if self.language.startswith("fr") else self._flow(key, text)
        return text if self.original else self.P["label_breaks"](text.replace("\u00a0", " "))

    def again(self, key, text):
        """What the editor gives back for a text nothing was typed in: the text saved again as it is."""
        return self.typed(key, join_form(self.form(key, text)))

    def menu_adv(self, c):
        """The width of a character in the menus' font, as the patch counts it: its non-breaking space is written as a space."""
        menu = self.fonts()["menu"]
        return self.adv(c) if menu is None else menu.get(" " if c == "\u00a0" else c, 0)

    def _width(self, text):
        return self.P["text_width"](text.replace("$", ""), self.menu_adv)

    def _described(self, key):
        """The cell of a menu a text of the messages' files shows in, (its width, its lines): a description; None for a message."""
        return self.P["cell_of"](key, self.source[key]) if key.startswith("b0") else None

    def _said(self, text, place=None):
        """(the width of the widest line of what a menu shows of a text, in the menus' font; its lines), in a place. A "$" is never drawn: a line too long for its room is cut there, with a hyphen."""
        lines, room = [], place and place["width"]
        for x in self._shown(widest_sides(text or "", self._width), place and place["whole"]):
            while room and "$" in x and self._width(x) > room:
                parts = x.split("$")
                cut = max([i for i in range(1, len(parts)) if self._width("".join(parts[:i]) + "-") <= room], default=1)
                lines.append("".join(parts[:cut]) + "-")
                x = "$".join(parts[cut:])
            lines.append(x)
        return max(map(self._width, lines)), len(lines)

    def _shown(self, text, whole=False):
        """What a menu shows of a text, line by line: a label (@1), a name (@4), else what it says; whole: on one line, its line breaks left out."""
        f = split_form(text or "")
        if f["kind"] == "dialog":
            return re.split(r"\r?\n", f["body"])
        shown = [v for n, v in f["fields"] if n in "14"] if f["kind"] == "fields" else [content(text)]
        if whole:
            return [re.sub(r"\s+", " ", re.sub(r";|\r?\n", "", v)).strip() for v in shown] or [""]
        return [x.rstrip() for v in (shown or [""]) for x in re.split(r";|\r?\n", v) if x.strip()] or [""]      # (the space before a line break: past its line, never seen)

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
        ref = official_key(e, key)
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
            self._alike.clear()
            self._values = None
        return self

    def given_values(self, key):
        """The codes of what the game fills in a text of DQ IV-VI beside what its English says: the values of its DS versions (one the English leaves out is there all the same) and,
        in a message, those it always knows: the hero, who leads the party (at the place this language's text asks), how many they are."""
        if "#" not in key:                                      # (a port's own text: its own places)
            return ""
        has = {kind for kind, _, _ in Values(self.source[key]).at.values()}
        ref, digits = self._ref(key) or key, 3 if self.n == 4 else 4
        lead = _LEADER.search(self.result(key)[1]) or _LEADER.search(self.official.get(ref) or "")
        known = ["%a00" + p for p in ("0090"[-digits:], lead[1] if lead else "0120"[-digits:], "0860"[-digits:]) if KINDS[p.zfill(4)] not in has] if key.startswith("b0") else []
        found = [m for T in self.cache["official"]["texts"].values() for m in _ASKED.finditer(T.get(ref) or "")]
        return "".join(known + [m[0] for m in found if (m[1] or m[3]).zfill(4) not in KINDS])

    LEADERS = (2, 3, 4, 5, 6, 8, 7, 24, 18)                 # DQ IV: who can lead the party beside the hero, by the number of his name (b1001000), as its variants count them

    def spoken(self, english=False):
        """What the codes are called in the text's language, or in English (sources.words); DQ IV: who can lead its party too ("O1" to "O9": ⟨{leader} Ragnar: …⟩)."""
        words = sources.words("en-us") if english else self.words
        if self.game != "mobile/dq4":
            return words
        names = [split_form(self.cache["source"].get(k, "") if english else self.result(k)[1]).get("fields", []) for k in ("b1001000#%d" % n for n in self.LEADERS) if k in self.source]
        return {**words, **{"O%d" % i: dict(f).get("1", "") for i, f in enumerate(names, 1)}}

    def form(self, key, text, english=False):
        """The form the translator fills for a text (_form), without the codes he never types (DQ IV-VI: hide_codes), those he does in the words of its language (or in English)."""
        f = self._form(key, self._flow(key, text))
        if self.method == "official-alignment":
            return hide_codes(f, self.source[key], self.spoken(english), self.given_values(key))
        codes = {"{%s}" % self.words[c]: "{%s}" % c for c in sources.CODES_DW if self.words[c] != c} if self.nes else {}
        back = {c: t for t, c in codes.items()}
        return {**f, "text": _TOKEN.sub(lambda m: back.get(m.group(), m.group()), f["text"]), "codes": codes} if codes else f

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

    def alike(self, key, text=None):
        """How much alike the translation (or `text`, as it is typed) and the official text (the DS's) are, in percent (pack.percent); None without one of them."""
        if text is None and key in self._alike:
            return self._alike[key]
        entry = self.pack.texts.get(key)
        e, ref = fields(entry), self._ref(key)
        was = self._checked().get(key) if text is None else None
        if was and was[0] == json.dumps(entry):
            out = was[2]
        elif text is None and official_key(e, key) == ref and ref and not e.get("edits"):
            out = 100 if ref not in self.silent else None
        else:
            base, said = self.official_text(ref, key) if ref else "", self.editable(key) if text is None else text
            out = percent(base, said) if content(base) and content(said) else None
        if text is None:
            self._alike[key] = out
        return out

    def _ref(self, key):
        """The official text that stands beside this one, whatever the translation takes (_taken): its English moved, the key of the official version with the same English; else the same key."""
        return self.moved.get(key) or (key if key in self.official else None)

    def _taken(self, key):
        """The official key the translation takes when it is not the one that stands beside it, or None."""
        ref = official_key(self.pack.texts.get(key), key)
        return ref if ref != self._ref(key) else None

    def _nearest(self, key, keys):
        """Of the official version's keys with the same English as a moved text, the one whose official text says
        something, in the same file and the nearest; None if none says something."""
        file, n = key.split("#")[0], int(key.split("#")[1])
        said = [k for k in keys if content(self.official.get(k, ""))]
        return min(said, key=lambda k: (k.split("#")[0] != file, abs(int(k.split("#")[1]) - n), k), default=None)

    def found(self, key, text, origin="own", measure=None):
        """The checks of a text at its place, saved or being typed: [(level, code, values)]."""
        mine = text if origin == "own" else None
        method = "port" if key.startswith(sources.PORT) else "famicom" if self.kana else self.method
        found = checks.check(method, self.source[key], mine, self.info.get(key), measure if mine else None)
        if origin == "official":
            if key not in self.empty and not content(text):   # the official says nothing, the English does
                found.append(("potential", "official_empty", {}))
            if self.method == "official-alignment" and checks.extra_space(self.source[key], text):
                found.append(("potential", "spaces", {}))
            found += checks.fit(measure)
        bad = self.unshown(key, text) if origin != "source" else []
        if bad:
            found.append(("problem", "chars", {"chars": " ".join(bad)}))
        return found

    def row(self, key):
        origin, text = self.result(key)
        e = fields(self.pack.texts.get(key))
        ref = self._ref(key)
        measure = self.measure(key, text)
        measure = {**(measure or {}), **self.turns(key, text)} or None
        found = self.found(key, text, origin, measure)
        who = re.match(r"@a([^@]*)@b", text) or re.match(r"@a([^@]*)@b", self.source[key])
        self._levels[key] = {lv for lv, _, _ in found} | ({"note"} if e.get("note") else set())     # (the checks filter)
        fills = Values(self.source[key], self.given_values(key), text, self.official_text(ref, key) if ref else "", *([] if key in self.state else [self.official_en[key]])) if self.method == "official-alignment" else None
        return {"key": key, "file": key.split("#")[0] if "#" in key else key.split(".")[0],
                "english": self.english.get(key, ""), "translation": self.state.get(key, ""), "alike_en": self.alike_en.get(key), "alike": self.alike(key), "source": self.source[key], "origin": origin, "text": text, "given": self.given(key, text),
                "official_key": ref, "taken": self._taken(key), "official_en": ds_shown(self.official_en.get(ref, "")) if ref else "",
                "official": ds_shown(self.official_text(ref, key)) if ref else "", "who": who.group(1) if who else "",
                "plain_en": _plain(self.canon(self.official_en.get(ref, ""))) if ref else "", "plain_source": _plain(self.canon(self.source[key])),
                "note": e.get("note", ""), "edits": e.get("edits", []),
                "checks": found_json(found),
                "measure": measure, "zone": self.zone(key, measure), "length": len(text) if self.method == "from-scratch" else None, "info": self.info.get(key, {}),
                "context": self.context(key), "where": self.where(key),
                "names": {c: t for t, c in fills.tokens().items()} if fills else {},      # (in English: the page says each in the language of its text)
                "goes_by": {p: "".join(dict.fromkeys(c[0] for c in fills.asks(p))) for p in fills.at} if fills else {}}      # (the letters of the variants that can go by each)

    # --- the screen's questions ---
    def files(self):
        """The files of texts, how many each holds (none: one the DS alone has, its texts removed)."""
        count = Counter(self._file(k) for k in self.keys)
        if self.removed:
            count.update(dict.fromkeys(map(self._file, self.removed), 0))
            count = dict(sorted(count.items(), key=lambda f: (f[0] == "port", f[0])))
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
        if self.method == "from-scratch" and not self.nes:
            return {}
        if getattr(self, "_values", None) is not None:
            return self._values
        prefix = (lambda k: k.split("#")[0]) if self.method == "official-alignment" else (lambda k: k.split(".")[0])
        def name_fields(text):
            f = split_form(text or "")
            if f["kind"] != "fields":
                return {"4": content(text or "")}
            return {n: re.sub(r"\s+", " ", re.sub(r" ?;", " ", v.replace("$", ""))).strip() if n in "1467" else v for n, v in f["fields"]}
        out, source = {}, self.cache["source"]               # (the English, whatever the language read here)
        for kind, file in files.items():
            seen, names = set(), []
            if self.method == "official-alignment":
                for k in self.keys:
                    if prefix(k) != file:
                        continue
                    en = name_fields(source.get(k))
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
                        one["art"] = [source[k], self.result(k)[1] or source[k]]
                    else:
                        bare = lambda t: re.sub(r"\s+", " ", re.sub(r"\{[^}]*\}", " ", content(t or ""))).strip()     # (its codes: {empty}...)
                        one["en"].append(bare(source[k])); one["fr"].append(bare(self.result(k)[1]))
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
        """{key: (its entry in the pack, its levels, alike())} as last checked (seconds for a whole game: kept on the disk, a text checked again only once it, or what the checks go by, changed)."""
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
        now = {k: (json.dumps(self.pack.texts.get(k)), self._levels[k], self.alike(k)) for k in self.keys}
        if now != was:
            self._was = now
            sources.pickled(_checks_file(self.game, self.language), _checks_by(self.game), now)
        return {"problem": c["problem"], "potential": c["potential"], "note": c["note"]}

    def summary(self):
        table = Counter((self.english.get(k, ""), s) for k, s in self.state.items())
        return {"game": self.game, "language": self.language, "title": self.title, "method": self.method,
                "language_name": language_name(self.language), "total": len(self.keys), "measured": bool(self.adv),
                "english": list(ENGLISH) if self.english else [], "translation": list(self.STATES), "original": self.original, "official": bool(self.official), "files": self.files(),
                "percent": self.percent(), "engine": bool(self.engine), "checks": self.check_counts(complete=False), "words": {"en": self.spoken(True), "own": self.spoken()},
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

    def _values_of(self, key):
        """What each filter knows of a text, {filter: its values} (its checks: levels). A text the DS alone has: only what its English is."""
        band = lambda p: {str(next(b for b in BANDS if p >= b))} if p is not None else set()
        if key not in self.state:
            return {"english": {"removed"}, "alike_en": set(), "alike": set(), "translation": set()}
        return {"english": {self.english.get(key, "")}, "alike_en": band(self.alike_en.get(key)), "alike": band(self.alike(key)) if self.official else set(), "translation": {self.state[key]}}

    def _chosen(self, checks=(), problems="", **filters):
        """{filter: the values chosen}, each given as a list or as one value."""
        many = lambda v: ({v} if v else set()) if isinstance(v, str) else set(map(str, v or ()))
        return {**{kind: many(filters.get(kind)) for kind in ("english", "alike_en", "alike", "translation")}, "checks": many(checks) | many(problems)}

    def _view(self, file="", all_files=False, search="", **filters):
        """The keys the filters keep, in the game's order: each filter a list of values (or one), any of them kept; the
        filters together. english, alike_en, alike (DQ IV-VI: how its English stands against the DS's, how much alike they are, and the two texts of the language: BANDS), translation: those of the
        summary; checks: "problem" (the game shows it wrong), "potential" (worth a look), "note" (a note of the translator). With all_files, a search covers every
        file. The texts the DS alone has: only when they are asked for ("removed")."""
        chosen = self._chosen(**filters)
        search = search.replace("\u00a0", " ").lower()
        keys = []
        for k in self.keys + (self.removed if "removed" in chosen["english"] else []):
            if file and not (all_files and search) and self._file(k) != file:
                continue
            values = self._values_of(k) if any(v for kind, v in chosen.items() if kind != "checks") else {}
            if any(chosen[kind] and not chosen[kind] & v for kind, v in values.items()):
                continue
            if search and search not in self._hay(k):
                continue
            keys.append(k)
        if chosen["checks"]:
            keys = [k for k in keys if k in self.state and self.levels(k) & chosen["checks"]]
        return keys

    def facets(self, **filters):
        """What the filters keep, every file together: {files: [{id, label, count}] the files holding
        texts they keep (every file when none is chosen), with how many; each filter: {value: the texts
        that value would keep with the other filters as they are}; checks: None while the checks of every text are not
        known (the first time: counted aside)."""
        chosen = self._chosen(**{k: v for k, v in filters.items() if k not in ("file", "all_files", "search")})
        known = bool(chosen["checks"]) or not any(k not in self._levels for k in self.keys)
        counts = {kind: Counter() for kind in chosen}
        files = Counter()
        for k in self.keys + self.removed:
            values = {**self._values_of(k), "checks": self.levels(k) if known and k in self.state else set()}
            ok = {kind: not chosen[kind] or bool(values[kind] & chosen[kind]) for kind in chosen}
            ok["english"] = ok["english"] and (k in self.state or "removed" in chosen["english"])
            if all(ok.values()):
                files[self._file(k)] += 1
            for kind in chosen:
                if all(v for other, v in ok.items() if other != kind):
                    counts[kind].update(values[kind])
        any_chosen = any(chosen.values())
        return {"files": [dict(f, count=files[f["id"]]) for f in self.files() if files[f["id"]] or f["count"] and not any_chosen],
                **{kind: dict(counts[kind]) if self.english or kind == "translation" else {} for kind in ("english", "alike_en", "alike", "translation")},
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
        d["source_view"] = self.form(key, self.source[key], english=not self.original) if self.method == "official-alignment" or self.original else {"kind": "raw", "text": self.source[key]}
        d["codes"], d["lines"] = self.codes(key), self.method != "official-alignment" or "#" not in key or "newline" in self.marks(key)      # (whether a line break can be typed)
        d["source_form"] = split_form(self.source[key]) if self.method == "official-alignment" else {"kind": "raw", "text": self.source[key]}
        return d

    # --- changes ---
    def _from_text(self, key, text):
        """The entry for a text typed by the translator: an official text, the one it takes or the one beside it, when it is that text as the editor gives it; with corrections when it is
        close to it, be they of a space alone; else the translation itself."""
        bases = {ref: self.official_text(ref, key) for ref in (official_key(self.pack.texts.get(key), key), self._ref(key)) if ref}
        official = {ref: {"official": True if ref == key else ref} for ref, base in bases.items() if base}
        shown = {ref: self.again(key, self.official_mobile(ref, key)) for ref in official}
        for ref in official:
            if text == shown[ref]:
                return official[ref]
        for ref in official:
            base = bases[ref]
            if similar(base, text) >= NEAR and len(make_edits(content(base), content(text))) <= MAX_EDITS:
                edits = make_edits(base, _spaced_as(base, shown[ref], text))
                if self.again(key, apply_edits(base, edits)) == text:
                    return {**official[ref], "edits": edits}
        return {"text": text}

    def change(self, key, change):
        """change: {"official": true | key} | {"text": ...} | {"note": ...} | {"clear": true} | {"restore": entry}; a
        text can come as {"form": {...}} (split_form), put back together here. restore: the entry as it was (the hub's
        undo and redo). The row of the text, with its entry before and after ("before", "entry")."""
        self._values = None                                 # (a name may change: the previews' names read again)
        if key not in self.state:
            raise KeyError(key)
        if isinstance(change.get("text"), dict):
            change = {**change, "text": join_form(change["text"])}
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
            text = self.typed(key, change["text"] or "")
            if self.original and text == self.again(key, self.source[key]):          # (as it was published: no correction)
                e = dict(keep)
            elif not content(text):
                e = {**keep, "text": "{empty}" if self.nes else text}      # (ports/dw: its mark)
            elif ("text" in before or "official" in before) and text == self.again(key, self.editable(key)):      # (nothing typed: what it takes stays as it is)
                e = dict(before)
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
        if self.original and not any(self.pack.texts.values()):      # (its last correction taken back)
            self.path.unlink(missing_ok=True)
        else:
            self.pack.save(self.path)
        self._stamp = self._mtime()
        if self.game in _LEGACY and (self.nes or key.startswith(sources.PORT)):   # (DQ IV-VI: the port's texts alone)
            legacy.export(self.game, self.language)
        self._final.pop(key, None)
        self._alike.pop(key, None)
        self.state[key] = self._state(key)
        for f in ON_CHANGE:
            f(self.game, self.language, key, before, fields(self.pack.texts.get(key)))
        return {**self.row(key), "before": before, "entry": fields(self.pack.texts.get(key))}

    def percent(self):
        """How far the translation is: the texts done, or with nothing to do."""
        return int(100 * sum(1 for s in self.state.values() if s != "to do") / max(1, len(self.keys)))


class Original(Project):
    """A game's own texts in one of the languages it was published in, to correct: the pack of that language ("original") holds the texts corrected alone, the game keeps the others. Beside them, for
    DQ IV-VI: the DS's English for the mobile's, the mobile's English for the other languages; for Dragon Quest: Dragon Warrior's."""
    STATES, original = ("corrected", "as published"), True

    def __init__(self, game, language):
        super().__init__(game, language)
        if language != "en-us":
            self.adv, self.official_en = None, {}            # (the widths, the places: known for the English alone)

    def _texts(self):
        return sources.original_texts(self.game, self.language)

    def _against_ds(self):
        self.empty, self.silent = {k for k, t in self.source.items() if not content(t)}, set()
        return super()._against_ds() if self.language == "en-us" else ({}, {}, {})

    def _load_pack(self, official=None):
        super()._load_pack()
        self.pack.original = True

    def _font(self):
        """The message font of the language (the engine's: English.font, Large.font the Japanese one...)."""
        apk, name = sources.mobile_files(self.n)["apk"], FONTS[self.language]
        with zipfile.ZipFile(apk) as z:
            return z.read(self.P["FONT_PATH"].replace("English.font", name)) if apk else None

    def _state(self, key):
        return self.STATES[own_text(self.pack.texts.get(key)) is None]

    def given(self, key, text):
        return text

    def where(self, key):
        """(In the languages that do not show who speaks, the makers' note of it: "0160 name", without its number.)"""
        return [{**g, "title": re.sub(r"^\d{4}\s*", "", g["title"])} for g in super().where(key)]

    def editable(self, key, prefill=False):
        own = own_text(self.pack.texts.get(key))
        return own if own is not None else self.source[key] if prefill else ""

    def found(self, key, text, origin="own", measure=None):
        """Its checks: none about what the published text has too, nor about a typography that is a translation's."""
        was = {c for _, c, _ in super().found(key, self.source[key], "own", self.measure(key, self.source[key]))} if text != self.source[key] else set()
        return [x for x in super().found(key, text, origin, measure) if x[1] not in was | {"typography", "same_as_source"}]

    def row(self, key):
        r = super().row(key)
        if self.method == "official-alignment" and self.language != "en-us":
            r["reference"] = self.cache["source"].get(key, "")
        elif self.kana:
            r["reference"] = self.cache["reference"].get(key, "")
        return r

    def _ref(self, key):
        return self.moved.get(key) or (key if key in self.official_en else None)

    def _from_text(self, key, text):
        return {"text": text}

    def levels(self, key):
        return super().levels(key) if self.pack.texts.get(key) else self._levels.setdefault(key, set())      # (only what was corrected is checked)

    def percent(self):
        return None


def found_json(found):
    return [{"level": lv, "code": c, "values": v, "message": checks.message(c, v)} for lv, c, v in found]


def _checks_file(game, language):
    return sources.CACHE / game / f"{language}-checks.pickle"


def _checks_by(game):
    """What the checks of a game's texts go by: its texts, what judges them, its fonts."""
    n = int(game[-1]) if game.startswith("mobile/") else None
    return [*sources.texts_stamp(game), *(sources.stamp(x) for x in (sources.mobile_files(n).values() if n else ()) if x)]


class Workshop:
    """What the screen calls: projects(), then one project at a time."""
    def __init__(self):
        self._open = {}

    def projects(self):
        """The games that can be translated, by platform (the catalogue's order, the hub last) then by release."""
        order = [p["id"] for p in sources.catalog()["platforms"]] + ["hub"]
        names = {p["id"]: p["name"] for p in sources.catalog()["platforms"]}
        out = []
        for game, entry in sources.translatable().items():
            folder, own = pack_path(game, "x").parent, sources.original_languages(game)
            codes = sorted(p.stem for p in folder.glob("*.json") if p.stem not in own) if folder.exists() else []
            fixes = {c: pack_stats(pack_path(game, c))["count"]["own"] if pack_path(game, c).is_file() else 0 for c in own}
            platform = game.split("/")[0]
            out.append({"game": game, "title": entry["title"], "platform": platform, "platform_name": names.get(platform, "DQ HUB"),
                        "released": entry.get("released", ""), "method": entry["translation"]["method"],
                        "scripts": entry["translation"].get("scripts", ["Latn"]),
                        "languages": [{"code": c, "name": language_name(c), "percent": pack_stats(pack_path(game, c))["percent"]} for c in codes if not (game == sources.HUB and c == "en-us")]
                        + [{"code": c, "name": language_name(c), "original": True, "corrections": n} for c, n in fixes.items()],      # (the game's own languages: to correct)
                        "ready": sources.ready(game)})
        out.sort(key=lambda x: (order.index(x["platform"]), x["released"]))
        return out

    def add_language(self, game, code):
        """A new language pack for the game: every key, nothing translated yet."""
        if code in sources.original_languages(game):
            raise FileExistsError(f"{game} was published in {code}")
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
        p = self._open.pop((game, language), None) or (Original if language in sources.original_languages(game) else Project)(game, language)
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
        if kind in gamefont.OWN:
            return gamefont.font_file(self.project(game, kind), kind)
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
            text = p.typed(key, join_form(text) if isinstance(text, dict) else text)
        except ValueError:                                                # (variants not closed yet)
            return {"text": None}
        m = p.measure(key, text)
        return {**(m or {}), **p.turns(key, text), "text": text, "zone": p.zone(key, m), "given": p.given(key, text), "alike": p.alike(key, text), "checks": found_json(p.found(key, text, measure=m))}            # (the text as the game takes it: the viewer's window shows it as typed)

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
