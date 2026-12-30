"""A game's translation as an Excel workbook, and back: the workshop's view as the old workbooks had it.

export(project, path, labels): one sheet per file of texts after a summary sheet. DQ IV-VI (official alignment): ID,
context, English of the DS, English of the phone, what changes between them (deleted words red and struck, added words
blue and bold), the DS text of the language, your translation, and a formula that shows the words your translation
takes out of the DS text and those it adds. Dragon Warrior and the hub: ID, context, English, your translation.

read(project, path): the texts whose translation in the workbook is missing from the pack or differs from it, for the
translator to take all at once or one by one (Workshop.change). Empty cells change nothing.

A text appears as the workshop's editor shows it: a message without its codes (who speaks stays aside), the fields of a
label one per line ("n: value"), else the text itself.
"""
import difflib, re

from openpyxl import Workbook, load_workbook
from openpyxl.cell.rich_text import CellRichText, TextBlock
from openpyxl.cell.text import InlineFont
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.formula import ArrayFormula

from .workshop import hub_words, join_form, split_form

HEAD = PatternFill("solid", fgColor="1F3864")
YOURS = PatternFill("solid", fgColor="FFF2CC")
RED, BLUE = "CC0000", "1155CC"
FIELD = re.compile(r"^(\d)\s*:\s?(.*)$")


def cell_text(form):
    if form["kind"] == "dialog":
        return form["body"]
    if form["kind"] == "fields":
        if len(form["fields"]) == 1:
            return form["fields"][0][1]
        return "\n".join(f"{n}: {v}" for n, v in form["fields"])
    if form["kind"] == "parts":                             # the words between the codes, one place per line
        return "\n".join(form["parts"][i] for i in form["shown"])
    return form["text"]


def from_cell(value, like):
    """The full text for a cell typed in the workbook, in the shape of like (the form of the current text)."""
    value = str(value)
    if like["kind"] == "dialog":
        return join_form({**like, "body": value})
    if like["kind"] == "fields":
        if len(like["fields"]) == 1:
            return join_form({**like, "fields": [[like["fields"][0][0], value]]})
        got = []
        for line in value.split("\n"):
            m = FIELD.match(line)
            if m:
                got.append([m.group(1), m.group(2)])
            elif got:                                       # a field of several lines
                got[-1][1] += "\n" + line
            elif line.strip():
                raise ValueError("one field per line is expected: n: value")
        return join_form({**like, "fields": got})
    if like["kind"] == "parts":
        lines, parts = value.split("\n"), list(like["parts"])
        if len(like["shown"]) == 1:
            lines = [value]
        elif len(lines) != len(like["shown"]):
            raise ValueError(f"{len(like['shown'])} lines are expected, one per place of the text")
        for i, line in zip(like["shown"], lines):
            parts[i] = line
        return join_form({**like, "parts": parts})
    return join_form({**like, "text": value})


def editable(project, key):
    """The text the translator has for a key (own, official with its corrections, official), "" when nothing is decided."""
    return project.editable(key)


def form_of(project, text, key):
    return project.form(key, text)


def _words_diff(a, b):
    """Rich text of b against a: deleted words red and struck, added words blue and bold."""
    wa, wb = a.split(" "), b.split(" ")
    out = CellRichText()
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, wa, wb, autojunk=False).get_opcodes():
        if op == "equal":
            out.append(" ".join(wa[i1:i2]) + " ")
            continue
        if i2 > i1:
            out.append(TextBlock(InlineFont(color=RED, strike=True), " ".join(wa[i1:i2])))
            out.append(" ")
        if j2 > j1:
            out.append(TextBlock(InlineFont(color=BLUE, b=True), " ".join(wb[j1:j2])))
            out.append(" ")
    return out


def _diff_formula(cell_ds, cell_yours):
    """Excel 365: the words of the translation missing from the DS text (−) and the new ones (+)."""
    split = lambda c: f'_xlfn.TEXTSPLIT(SUBSTITUTE({c},CHAR(10)," ")," ")'
    gone = f'_xlfn.TEXTJOIN(" ",TRUE,_xlfn._xlws.FILTER({split(cell_ds)},ISNA(_xlfn.XMATCH({split(cell_ds)},{split(cell_yours)})),""))'
    new = f'_xlfn.TEXTJOIN(" ",TRUE,_xlfn._xlws.FILTER({split(cell_yours)},ISNA(_xlfn.XMATCH({split(cell_yours)},{split(cell_ds)})),""))'
    return f'=IF({cell_yours}="","",IF({cell_yours}={cell_ds},"=","− "&{gone}&"   + "&{new}))'


def _sheet_name(file_id, label, used):
    name = re.sub(r"[\[\]:*?/\\]", " ", f"{file_id} - {label}" if label else file_id)[:31]
    n = 2
    while name in used:
        name = name[:28] + f" {n}"
        n += 1
    used.add(name)
    return name


def export(project, path, labels, progress=None):
    """The workbook of a project at path. labels: {key: text} of the hub's language (the column titles); progress(f):
    how far it is (0 to 1)."""
    L = lambda k, **v: _fill(labels.get(k, k), v)
    project.words = {**project.words, **{w: labels[k] for w, k in (("name", "chip.name"), ("hero", "chip.hero"), ("number", "chip.number")) if labels.get(k)}}
    aligned = project.method == "official-alignment"
    lang = project.summary()["language_name"]
    wb = Workbook()
    summary = wb.active
    summary.title = L("xl.summary")[:31]
    summary.append([L("xl.sheet"), L("xl.texts"), L("xl.translated"), L("xl.left")])
    if aligned:
        heads = [L("xl.id"), L("xl.context"), L("xl.en_ds"), L("xl.en_mobile"), L("xl.en_changes"), L("xl.lang_ds", lang=lang), L("xl.yours"), L("xl.diff")]
        widths = [14, 22, 40, 40, 40, 40, 40, 30]
        yours = "G"
    else:
        heads = [L("xl.id"), L("xl.context"), L("xl.en"), L("xl.yours")]
        widths = [16, 34, 48, 48]
        yours = "D"
    used = {summary.title}
    files = project.files()
    for i, f in enumerate(files):
        if progress:
            progress(i / len(files))
        keys = [k for k in project.keys if project._file(k) == f["id"]]
        ws = wb.create_sheet(_sheet_name(f["id"], hub_words(f["label"], labels), used))
        ws.append(heads)
        for i, w in enumerate(widths):
            ws.column_dimensions[chr(65 + i)].width = w
        for c in ws[1]:
            c.font, c.fill, c.alignment = Font(b=True, color="FFFFFF"), HEAD, Alignment(wrap_text=True, vertical="center")
        for r, k in enumerate(keys, start=2):
            row = project.row(k)
            context = hub_words("\n".join(row["context"]), labels)
            mine = editable(project, k)
            mine = cell_text(form_of(project, mine, k)) if mine else ""
            if aligned:
                official = cell_text(split_form(row["official"], project.source[k])) if row["official"] else ""
                en_ds, en_mobile = row["plain_en"], row["plain_source"]
                changes = _words_diff(en_ds, en_mobile) if en_ds and en_ds != en_mobile else ""
                ws.append([k, context, en_ds, en_mobile, changes, official, mine])
                ws[f"H{r}"] = ArrayFormula(f"H{r}", _diff_formula(f"F{r}", f"G{r}"))
            else:
                ws.append([k, context, row["source"], mine])
            for c in ws[r]:
                c.alignment = Alignment(wrap_text=True, vertical="top")
            ws[f"{yours}{r}"].fill = YOURS
        ws.freeze_panes = "C2"
        ws.auto_filter.ref = f"A1:{chr(64 + len(heads))}{max(2, len(keys) + 1)}"
        q = "'" + ws.title.replace("'", "''") + "'"
        last = len(keys) + 1
        eng, n = ("D" if aligned else "C"), summary.max_row + 1        # left: an English that says something, no translation
        summary.append([ws.title, f"=ROWS({q}!A2:A{last})", f"=B{n}-D{n}", f'=COUNTIFS({q}!{yours}2:{yours}{last},"",{q}!{eng}2:{eng}{last},"?*")'])
    n = summary.max_row
    summary.append([L("xl.total"), f"=SUM(B2:B{n})", f"=SUM(C2:C{n})", f"=SUM(D2:D{n})"])
    for c in summary[1]:
        c.font, c.fill = Font(b=True, color="FFFFFF"), HEAD
    for c in summary[n + 1]:
        c.font = Font(b=True)
    summary.column_dimensions["A"].width = 40
    summary.freeze_panes = "B2"
    wb.save(path)
    return {"file": str(path), "sheets": len(wb.sheetnames) - 1}


def read(project, path):
    """[{key, file, context, current, excel}] of the texts whose translation in the workbook is new or differs, and
    [{key, error}] for the cells that cannot be read back."""
    aligned = project.method == "official-alignment"
    col = 7 if aligned else 4
    wb = load_workbook(path, read_only=True, rich_text=False)
    changes, errors = [], []
    for ws in wb.worksheets[1:]:
        for row in ws.iter_rows(min_row=2, values_only=True):
            if not row or not row[0] or len(row) < col:
                continue
            key, value = str(row[0]), row[col - 1]
            if key not in project.source or value is None or str(value).strip() == "":
                continue
            current = editable(project, key)
            like = form_of(project, current or project.source[key], key)
            if like["kind"] == "dialog" and not current:
                like = {**like, "body": ""}
            value = str(value).replace("\r\n", "\n")
            if current and value == cell_text(form_of(project, current, key)).replace("\r\n", "\n"):      # (as it was exported)
                continue
            if "\r\n" in cell_text(form_of(project, current or project.source[key], key)):    # the line ends of the game's text
                value = value.replace("\n", "\r\n")
            try:
                text = from_cell(value, like)
            except ValueError as e:
                errors.append({"key": key, "error": str(e)})
                continue
            if text != current:
                changes.append({"key": key, "file": project._file(key), "context": project.context(key),
                                "current": cell_text(form_of(project, current, key)) if current else "", "excel": cell_text(form_of(project, text, key)), "text": text})
    wb.close()
    return {"changes": changes, "errors": errors}


def _fill(s, v):
    for k, x in v.items():
        s = s.replace("{" + k + "}", str(x))
    return s
