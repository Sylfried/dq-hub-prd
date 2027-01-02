"""Checks of a translation against its source text: the rules of the French patches, applied by the tool.

check(method, source, text, info, measure) -> [(level, code, values)]: level "problem" (the game shows it wrong, or not
at all) or "potential" (worth a look: it may be right); code names the rule (the hub's texts "chk.<code>" say it to the
translator, MESSAGES in English); values fill it in. measure: the width check of the text (Project.measure), or None.
Nothing is ever changed here. A mark of the game used otherwise than in the source, left out, or added where the game
takes it (a pause, a bubble, a name, a sign) is the translator's choice, never a check; a code the
game cannot fill there is one.
"""
import re
from collections import Counter

_FIELD = re.compile(r"@[0-9abc]?")                      # message fields of DQ IV-VI: @a speaker @b text @c0@ end, @1 label...
_BRACES = re.compile(r"\{[a-z_]+\}")                    # codes of the Dragon Warrior texts ({hero}, {wait}...)
_ANY_BRACES = re.compile(r"\{(?![a-z_]+(?:\.\w+)+\|)[^{}\n]*\}")    # (not a game's thing named: {item.06|Erdrick's Sword})
# Dragon Warrior: the codes the port knows (ports.dw.texts.CODES, {empty}); those any dialog takes; the others the game
# fills only where it sets them (an enemy, an item, a number...)
_DW_CODES = {"{indent}", "{blank}", "{s}", "{points}", "{a_enemy}", "{a_item}", "{amount_points}", "{enemy}", "{amount}",
             "{spell}", "{item}", "{hero}", "{copy}", "{end_sub}", "{wait}", "{nop}", "{empty}"}
_DW_FREE = {"{wait}", "{hero}", "{indent}", "{blank}"}
_DW_GROUPS = ({"{amount}", "{amount_points}", "{points}", "{s}"}, {"{enemy}", "{a_enemy}"}, {"{item}", "{a_item}"}, {"{spell}"})
# (a code of a group the source has works too: "{amount} {points}" for "{amount_points}", "{a_enemy}" for "{enemy}"...)
# Dragon Quest (Famicom), the same (ports.dw.japanese.CODES; a name, whatever it is: one code of the game).
_FC_CODES = {"{hero}", "{wait}", "{pause}", "{amount}", "{enemy}", "{item}", "{spell}", "{name}", "{empty}"}
_FC_FREE = {"{wait}", "{hero}", "{pause}"}
_FC_GROUPS = ({"{amount}"}, {"{enemy}", "{item}", "{spell}", "{name}"})

MESSAGES = {
    "speaker": "the speaker fields (@a…@b) of the dialog are missing",
    "end": "the end of message (\\n@c0@) is missing",
    "variants": "the variants (%X…%Y…%Z) are not closed: each %X needs its %Z",
    "nbsp_break": "« ; » (line break of a label) after a non-breaking space: nothing is shown",
    "too_long": "too long: {length} letters for {limit}",
    "fields": "fields of the source missing: {fields}",
    "braces": "“{codes}”: the game fills no such name here, it would show as typed",
    "glued_break": "« ; » (line break of a label) right after a letter: the words will be glued",
    "typography": "curly apostrophe or ellipsis character: the mobile uses ' and ...",
    "spaces": "double space, or a space at the start or the end of a line",
    "unknown_codes": "codes the game does not know, they will be dropped: {codes}",
    "unfilled": "codes the source does not have, the game may not fill them here: {codes}",
    "wider": "wider than the English texts beside it ({width} for {max}), its place in the game is not known: it may not fit",
    "room": "wider than its place in the game ({width} for {max}): it overflows",
    "room_lines": "more lines than its place in the game has ({lines} for {max_lines}): it overflows",
    "who": "the name of who speaks is wider than its tab ({width} for {max}): it overflows",
    "same_as_source": "the same as the source text: not translated?",
    "official_empty": "the official text says nothing where the English does: nothing will show",
    "chars": "characters the game cannot show here: {chars}",
    "marks": "{codes} missing: the port writes a value there",
    "marks_extra": "{codes}: the port has no value to write there",
}


def extra_space(source, text):
    """Whether a message shows a space too many: two together (a non-breaking one is a space too), one before its first word, where its source has none."""
    said, of = (re.sub(r"^@a[^@]*@b", "", x) for x in (text, source))
    return bool(re.search(r"(?<=\S)[ \u00a0]{2,}(?=\S)", said) or re.match(r" +[^\s%]", said) and not of.startswith(" "))      # (before a code: a narration, in the middle of its window)


def _dq456(source, text, measure):
    out = []
    if source.startswith("@a") and not re.match(r"@a[^@]*@b", text):
        out.append(("problem", "speaker", {}))
    if source.endswith("\n@c0@") and not text.endswith("\n@c0@"):
        out.append(("problem", "end", {}))
    if text.count("%X") != text.count("%Z") or text.count("%Y") > text.count("%X"):
        out.append(("problem", "variants", {}))
    if "\xa0;" in text:
        out.append(("problem", "nbsp_break", {}))
    of, own = ([f for f in _FIELD.findall(t) if f[1:].isdigit()] for t in (source, text))
    missing = sorted(set(of) - set(own))
    if missing and not len(of) == len(own) == 1:          # (one field, whatever its number: the game shows it)
        out.append(("problem", "fields", {"fields": " ".join(missing)}))          # (the fields the game reads: required)
    left = _ANY_BRACES.findall(text)                    # (a name the workshop did not turn into the game's code)
    if left:
        out.append(("problem", "braces", {"codes": " ".join(dict.fromkeys(left))}))
    if re.search(r"\w;", text) and not re.search(r"\w;", source):
        out.append(("potential", "glued_break", {}))
    if "’" in text or "…" in text:
        out.append(("potential", "typography", {}))
    if extra_space(source, text) or re.search(r" +\r?\n", text):
        out.append(("potential", "spaces", {}))
    out += fit(measure)
    return out


def filled(source, kind, famicom=False):
    """The codes the game of ports/dw fills in a text of this kind: those its source has, with those of their groups, and in a dialog those any takes."""
    groups, free = (_FC_GROUPS, _FC_FREE) if famicom else (_DW_GROUPS, _DW_FREE)
    return set(_BRACES.findall(source)) | {c for g in groups if any(x in source for x in g) for c in g} | (free if kind == "dialog" else set()) | {"{empty}"}


def _nes(source, text, info, famicom=False):
    out, codes = [], _FC_CODES if famicom else _DW_CODES
    limit = info.get("limit")
    length = len(text)
    if famicom and info.get("per_line"):                    # (a dialog: the game breaks no line by itself)
        limit, length = info["per_line"], max(len(_BRACES.sub("", x)) for x in text.split("\n"))
    if limit and length > limit:
        out.append(("problem", "too_long", {"length": length, "limit": limit}))
    used = list(dict.fromkeys(_ANY_BRACES.findall(text)))
    unknown = [c for c in used if c not in codes and (famicom or not re.fullmatch(r"\{[0-9a-f]{2}\}", c))]
    if unknown:
        out.append(("problem", "unknown_codes", {"codes": " ".join(unknown)}))
    takes = filled(source, info.get("kind"), famicom)
    unfilled = [c for c in used if c in codes and c not in takes]
    if unfilled and info.get("kind") != "article":
        out.append(("potential", "unfilled", {"codes": " ".join(unfilled)}))
    if re.search(r"(?<=\S)  +(?=\S)", text):
        out.append(("potential", "spaces", {}))
    return out


def _port(source, text):
    """A port's own text: the places it fills (%s, %d, {name}) are those of its English, no more no less (the port stops there otherwise)."""
    marks = [sorted(re.findall(r"%(?:\d+\$)?[-+ 0-9.]*[sdfr]|\{[a-z_]*\}", t)) for t in (source, text)] if not re.search("%[YmHMB]", source) else [[], []]
    lost, extra = (list((Counter(a) - Counter(b)).elements()) for a, b in (marks, marks[::-1]))
    out = [("problem", "marks", {"codes": " ".join(lost)})] if lost else []
    if extra:
        out.append(("problem", "marks_extra", {"codes": " ".join(extra)}))
    if re.search(r"(?<=\S)  +(?=\S)| +\r?\n", text) and not re.search(r"\S  +\S| +\r?\n", source):
        out.append(("potential", "spaces", {}))
    return out


def fit(measure):
    """Whether a text goes past its place (Project.measure)."""
    if not measure or not measure.get("over"):
        return []
    return [("potential", measure["over"], {k: measure.get(k) for k in ("width", "max", "lines", "max_lines")})]


def check(method, source, text, info=None, measure=None):
    if not text:
        return []
    if method == "port":
        return _port(source or "", text)
    out = _dq456(source or "", text, measure) if method == "official-alignment" else _nes(source or "", text, info or {}, method == "famicom")
    if method == "from-scratch" and text == source and re.search(r"[A-Za-z]{3}", text):
        out.append(("potential", "same_as_source", {}))
    return out


def message(code, values):
    text = MESSAGES[code]
    for k, v in values.items():
        text = text.replace("{" + k + "}", str(v))
    return text
