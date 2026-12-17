"""The workbook to translate a language, and back to its file: everything of a language is in languages/.

    python tools/translation_sheet.py export fr-fr [--rom PATH] [--out PATH]
    python tools/translation_sheet.py import fr-fr [--sheet PATH]

export: languages/<code>.xlsx, one row per text of the game (its key, where it is shown, its room, the English read from your ROM,
the translation already done), then one per text of the port's menus. It stays on your computer: git ignores the workbooks (they
hold the ROM's English).
import: the translation column into languages/<code>.json: "game" (keys and translations only) and "menus".
"""

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from dw_pc import language, paths, rom as rom_file, texts  # noqa: E402

CONTEXTS = ROOT / "tools" / "text_contexts.json"
SHEET = "Translation"
COLUMNS = ("Key", "Type", "Where it is shown", "Limit", "English (your ROM)", "Translation", "Length", "Check", "Notes")
KEY, KIND, WHERE, LIMIT, ENGLISH, TRANSLATION, LENGTH, CHECK, NOTES = range(1, 10)
FOLDER = ROOT / "languages"
KINDS = {"dialog": "Dialog", "item": "Item name", "spell": "Spell", "enemy": "Enemy", "article": "Article", "window": "Window",
         "credits": "Credits", "title": "Title screen", "menus": "Port menu"}
LANGUAGE_NAMES = {"fr-fr": "Français"}
CODES = (("{hero}", "The hero's name (up to 8 letters)"),
         ("{enemy}", "An enemy's name"),
         ("{a_enemy}", "An enemy's name with its article: the article of enemy.NN.article (un / une...), then the name"),
         ("{item}", "An item's name"),
         ("{a_item}", "An item's name after “a” / “an”"),
         ("{spell}", "A spell's name"),
         ("{amount}", "A number"),
         ("{amount_points}", "A number then “Point” or “Points”"),
         ("{points}", "“Point” or “Points” (after a number)"),
         ("{s}", "The plural s (or nothing)"),
         ("{wait}", "The ▼: the game waits for a button before going on"),
         ("{blank}", "The game's other blank (an empty place, often at the start of a line)"),
         ("{indent}", "The following lines are indented by one letter"),
         ("{empty}", "Nothing on purpose (an empty cell keeps the English): a name on one line where the English has two"),
         ("line break", "A new line (Alt + Enter in a cell); the game also breaks lines itself after 22 letters"))


def translation_path(code):
    return FOLDER / f"{code}.json"


def workbook_path(code):
    return FOLDER / f"{code}.xlsx"


def _document(code):
    path = translation_path(code)
    return json.loads(path.read_text("utf-8")) if path.is_file() else {}


def read_translation(code):
    """{key: text} of the game's texts of a language."""
    return {e["key"]: e.get("text", "") for e in _document(code).get("game", [])}


def read_menus(code):
    """{key: text} of the port's texts of a language."""
    return {e["key"]: e.get("text", "") for e in _document(code).get("menus", [])}


def menu_reference():
    """[(key, English)] of the port's texts (languages/en-us.json)."""
    return [(e["key"], e["en"]) for e in _document(language.REFERENCE).get("menus", [])]


def write_translation(code, keys, done, menus=None):
    """languages/<code>.json: "game", one entry per key (its translation or empty); "menus" replaced when given ({key: text}),
    else kept."""
    old = _document(code)
    document = {"name": old.get("name") or LANGUAGE_NAMES.get(code, code), "help": old.get("help") or HELP}
    if menus is not None:
        document["menus"] = [{"key": key, "en": english, "text": menus.get(key, "")} for key, english in menu_reference()]
    elif "menus" in old:
        document["menus"] = old["menus"]
    document["game"] = [{"key": key, "text": done.get(key, "")} for key in keys]
    lines = ["{", f' "name": {json.dumps(document["name"], ensure_ascii=False)},', f' "help": {json.dumps(document["help"], ensure_ascii=False)},']
    sections = [section for section in ("menus", "game") if section in document]
    for n, section in enumerate(sections):
        entries = [f"  {json.dumps(e, ensure_ascii=False)}," for e in document[section]]
        if entries:
            entries[-1] = entries[-1].rstrip(",")
        lines += [f' "{section}": ['] + entries + [" ]," if n < len(sections) - 1 else " ]"]
    lines += ["}", ""]
    path = translation_path(code)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines), "utf-8")
    return path


HELP = ("menus: the port's own texts, translate each \"en\" into \"text\" (keep the codes such as %d and %s). "
        "game: the game's texts, key and translation only (the English is read from the player's ROM; "
        "workbook: python tools/translation_sheet.py export / import <code>). An empty text stays in English. Save as UTF-8.")


def export(code, rom_path, out):
    from openpyxl import Workbook
    from openpyxl.formatting.rule import FormulaRule
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

    game = rom_file.load(rom_path)
    items = texts.extract(game.prg)
    menus = read_menus(code)
    items += [texts.Text(key, english, "menus", "The port's menu (Esc)", note="Keep the codes such as %d and %s.")
              for key, english in menu_reference()]
    contexts = json.loads(CONTEXTS.read_text("utf-8")) if CONTEXTS.is_file() else {}
    done = {**read_translation(code), **menus}

    font, bold = Font(name="Arial", size=10), Font(name="Arial", size=10, bold=True)
    header_fill = PatternFill("solid", fgColor="1F1F1F")
    input_fill = PatternFill("solid", fgColor="FFF2CC")
    grey = Font(name="Arial", size=10, color="808080")
    thin = Side(style="thin", color="D9D9D9")
    border = Border(bottom=thin)
    wrap = Alignment(wrap_text=True, vertical="top")

    book = Workbook()
    sheet = book.active
    sheet.title = SHEET
    for column, title in enumerate(COLUMNS, 1):
        cell = sheet.cell(1, column, title)
        cell.font, cell.fill = Font(name="Arial", size=10, bold=True, color="FFFFFF"), header_fill
        cell.alignment = Alignment(vertical="center", wrap_text=True)
    first = {}
    for row, text in enumerate(items, 2):
        same = (text.kind, text.english)
        where = contexts.get(text.key) or text.where
        limit = text.limit if text.limit is not None else (f"{text.per_line} / line" if text.per_line else "")
        values = {KEY: text.key, KIND: KINDS[text.kind], WHERE: where, LIMIT: limit, ENGLISH: text.english, NOTES: text.note}
        for column, value in values.items():
            cell = sheet.cell(row, column, value)
            cell.font, cell.alignment, cell.border = font, wrap, border
        cell = sheet.cell(row, TRANSLATION)
        if text.key in done and done[text.key]:
            cell.value = done[text.key]
        elif text.kind in ("window", "item", "enemy") and same in first and text.english:
            cell.value = f'=IF(F{first[same]}="","",F{first[same]})'   # (the same text elsewhere: filled from its first row)
            sheet.cell(row, NOTES).value = (text.note + " " if text.note else "") + \
                f"Same text as {sheet.cell(first[same], KEY).value}: copied from it (type over it to differ)."
        cell.font, cell.alignment, cell.fill, cell.border = bold, wrap, input_fill, border
        if text.english and same not in first:
            first[same] = row
        length = sheet.cell(row, LENGTH, f'=IF(F{row}="","",LEN(F{row}))')
        length.font, length.alignment, length.border = grey, Alignment(vertical="top", horizontal="center"), border
        check = sheet.cell(row, CHECK, f'=IF(F{row}="","",IF(ISNUMBER(D{row}),IF(LEN(F{row})>D{row},"Too long","OK"),"OK"))')
        check.font, check.alignment, check.border = font, Alignment(vertical="top", horizontal="center"), border
        sheet.cell(row, LIMIT).alignment = Alignment(vertical="top", horizontal="center")
    last = len(items) + 1
    sheet.conditional_formatting.add(f"H2:H{last}", FormulaRule(formula=['H2="Too long"'], font=Font(color="C00000", bold=True),
                                                                 fill=PatternFill("solid", fgColor="F4CCCC")))
    sheet.conditional_formatting.add(f"H2:H{last}", FormulaRule(formula=['H2="OK"'], font=Font(color="38761D")))
    for column, width in zip("ABCDEFGHI", (15, 11, 42, 9, 48, 48, 8, 9, 34)):
        sheet.column_dimensions[column].width = width
    sheet.freeze_panes = "F2"
    sheet.auto_filter.ref = f"A1:I{last}"

    guide = book.create_sheet("Read me", 0)
    lines = [
        ("Dragon Warrior: translation of the game's texts", bold),
        ("", None),
        ("Write the translation in the yellow column (Translation) of the Translation sheet; leave a cell empty to keep the English.", font),
        ("Keep the codes in braces ({hero}, {item}...: list below) and put them where the sentence needs them.", font),
        ("Limit: letters at most (names, windows); dialogs: 22 letters per line, the game breaks the lines itself. Check turns red when it is too long.", font),
        ("Duplicates (same window text, item or enemy part): their cell repeats the first one (formula); type over it to differ.", font),
        ("Accented letters: write them normally; the port adds to the game's font those it needs (lowercase first: é è ê à â ç ù û ô î ï ë œ).", font),
        ("Quotes: the game uses ‘ ’ around what people say; « » can be used too (the port will draw them).", font),
        ("The last rows (type Port menu) are the port's own menus.", font),
        ("When done: python tools/translation_sheet.py import " + code + "  (writes languages/" + code + ".json).", font),
        ("", None),
        ("Example (an item name on two lines, 9 and 8 letters at most):", bold),
        ("item.00.1   English: Bamboo   →   Translation: Bâton de", font),
        ("item.00.2   English: Pole     →   Translation: bambou", font),
        ("", None),
        ("Codes", bold),
    ] + [(f"{name}   {meaning}", font) for name, meaning in CODES] + [
        ("", None),
        ("Keys", bold),
        ("dialog.BB.EE: a dialog text, block BB, entry EE (the game's order)", font),
        ("item.NN.1 / item.NN.2: an item's name, line 1 / line 2 (item_b: the game's second table of items)", font),
        ("spell.NN: a spell   enemy.NN.1 / enemy.NN.2: an enemy's name, part 1 / part 2   enemy.NN.article: its article", font),
        ("A name on two lines whose line 1 ends with “-” is one word cut in two: dialogs join it (Prestidi- + gitatueur).", font),
        ("window.NAME.NN: a text of a window, row by row   credits.NN: the end credits   title.NN: the title screen", font),
        ("The English column is read from your ROM: this workbook stays on your computer (git ignores the workbooks).", grey),
    ]
    for row, (value, style) in enumerate(lines, 1):
        cell = guide.cell(row, 1, value)
        if style:
            cell.font = style
    guide.column_dimensions["A"].width = 150

    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    book.save(out)
    if not translation_path(code).is_file():                   # (the translation file, every key, nothing translated yet)
        write_translation(code, [t.key for t in items], {})
    return out, len(items)


def import_sheet(code, sheet_path, rom_path=None):
    from openpyxl import load_workbook
    book = load_workbook(sheet_path)
    sheet = book[SHEET]
    rows = {}
    for row in sheet.iter_rows(min_row=2):
        key = row[KEY - 1].value
        if key:
            rows[row[0].row] = (key, row[TRANSLATION - 1].value)

    def value(row, seen=()):
        key, text = rows[row]
        link = re.fullmatch(r'=(?:IF\(\$?F\$?(\d+)="","",)?\$?F\$?(\d+)\)?', text.strip()) if isinstance(text, str) else None
        if link:                                                # (a duplicate: the text of the row it repeats)
            target = int(link.group(2))
            return value(target, seen + (row,)) if target in rows and target not in seen else ""
        return "" if text is None else str(text).replace("\r\n", "\n").replace("\r", "\n")

    done = {rows[r][0]: value(r) for r in rows}
    menu_keys = {key for key, _ in menu_reference()}
    keys = [rows[r][0] for r in sorted(rows) if rows[r][0] not in menu_keys]
    menus = {key: text for key, text in done.items() if key in menu_keys}
    if not menus:
        menus = None                                            # (a workbook without the menus: they stay as they are)
    path = write_translation(code, keys, done, menus)
    return path, sum(1 for k in keys if done[k])


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("action", choices=("export", "import"))
    parser.add_argument("code", help="language code, as fr-fr")
    parser.add_argument("--rom", help="the ROM (default: the one the port finds)")
    parser.add_argument("--out", help="the workbook written (export)")
    parser.add_argument("--sheet", help="the workbook read (import)")
    args = parser.parse_args()
    workbook = workbook_path(args.code)
    if args.action == "export":
        rom_path = args.rom or paths.find_rom()
        if not rom_path:
            sys.exit("No ROM found: put it in data/rom or give --rom.")
        out, count = export(args.code, rom_path, args.out or workbook)
        print(f"{count} texts written in {out}")
    else:
        path, count = import_sheet(args.code, args.sheet or workbook)
        print(f"{count} texts translated, in {path}")


if __name__ == "__main__":
    main()
