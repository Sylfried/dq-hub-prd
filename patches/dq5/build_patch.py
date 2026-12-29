#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
build_patch.py - builds the French patch of Dragon Quest V (mobile / Android)
from YOUR European multilingual DS ROM and YOUR installation of the game (run by hub/games.py).

  py build_patch.py --rom "my_rom.nds" --apk-dir apks --out build --pack fr-fr.json

  --rom             the European multilingual DS ROM (.nds, or a .zip that contains it)
  --apk-dir         folder with base.apk, split_UnityDataAssetPack.apk, split_config.arm64_v8a.apk
  --out             output folder (created): the modified APKs, ready to be signed
  --pack            the language pack (dq-language-pack/2): for each text, the official text to take (read from
                    the ROM), its corrections, or the translation
  --export-origins  writes the origin of each text (rom, patch, english) to this JSON file

The title screen functions (title_compose, patch_title_bundle) are called by the tool itself (step 3).
No game text is distributed with this patch: everything is read from YOUR files, on YOUR computer.
"""
import argparse, json, os, re, shutil, struct, sys, zipfile
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

GAME_NAME = "Dragon Quest V"
PATCH_VERSION = "3.2"
# technical byte 0xFE at the start of some menu labels of the mobile: True = kept on the translated labels (False = old behaviour)
KEEP_FE_PREFIX = True
PATCH_MARKER = "assets/dq5_patch_fr-fr.txt"   # present in an asset pack that is already patched
OLD_PATCH_MARKER = "assets/dq5_patch_fr.txt"   # same, patch built by the tool 1.29 and older
FONT_PATH = "assets/font/English.font"
NB = "\u00a0"
CYR = str.maketrans({  # "stylised" text (Russian letters) of the DS -> Latin letters
    "Д": "A", "д": "a", "я": "r", "и": "n", "И": "N", "ф": "o", "Ф": "O", "ч": "y", "Ч": "Y",
    "з": "e", "З": "E", "н": "h", "ц": "u", "Ц": "U", "ш": "w", "м": "m", "Г": "G", "г": "g", "Я": "R",
})

# ------------------------------------------------------------------ MPT0 format (same on DS / mobile)
def mpt_parse(b):
    assert b[:4] == b"MPT0", "not an MPT0 file"
    size, h2, h3, cnt, tbl, h6, h7 = struct.unpack("<7I", b[4:32])
    base = (tbl + cnt * 6 + 3) & ~3
    msgs = []
    for i in range(cnt):
        mid, ln, off = struct.unpack("<HHH", b[tbl + i * 6: tbl + i * 6 + 6])
        s = base + off * 4
        end = s + ln
        tail_end = (end - base + 3) // 4 * 4 + base          # original padding bytes
        msgs.append((mid, b[s:end], b[end:tail_end]))
    return dict(h2=h2, h3=h3, h6=h6, tbl=tbl, msgs=msgs)

def mpt_build(p, msgs):
    cnt, tbl = len(msgs), p["tbl"]
    base = (tbl + cnt * 6 + 3) & ~3
    body, ents = bytearray(), []
    for mid, m, tail in msgs:
        ents.append((mid, len(m), len(body) // 4))
        body += m
        need = (-len(body)) % 4
        t = (tail or b"")[:need]
        body += t + b"\xfe" * (need - len(t))
    head = bytearray(b"\xfe" * base)
    tb = b"".join(struct.pack("<HHH", *e) for e in ents)
    head[tbl:tbl + len(tb)] = tb
    total = base + len(body)
    head[0:32] = b"MPT0" + struct.pack("<7I", total, p["h2"], p["h3"], cnt, tbl, p["h6"], total - base)
    return bytes(head) + bytes(body)

# ------------------------------------------------------------------ text conversions DS -> mobile
EN_GLYPH = {"ⓗ": "‘", "ⓘ": "’", "ⓚⓛ": "—", "Ⓠ": "♪", "Ⓡ": "♫"}

def en_canon(t):
    for k, v in EN_GLYPH.items():
        t = t.replace(k, v)
    t = re.sub(r"\r?\n(?!@c)", " ", t)
    return re.sub(r" +", " ", t).strip()

BRK = "\x01"      # INTENDED line break (style effect) kept as it is until the end

def protect_breaks(t):
    """intended line breaks of the DS: ellipsis then ellipsis / lowercase (« ...ailees... ⏎ ... et s'eleve »)"""
    return re.sub(r"(\.\.\.|\u2026)[ \t]*\r?\n[ \t]*(?=\.\.\.|\u2026|[a-z\u00e0-\u00ff])", lambda m: m.group(1) + BRK, t)

def fix_hyphen_breaks(t, keep):
    """a compound word broken after its hyphen (« au- ⏎ dela »): the WHOLE word is kept (on the next line, or joined)"""
    if keep:
        return re.sub(r"[ \t]*(\S*\w-)[ \t]*\r?\n[ \t]*(?=\w)", lambda m: "\n" + m.group(1), t)
    return re.sub(r"(\w-)[ \t]*\r?\n[ \t]*(?=\w)", r"\1", t)

def fr_to_mobile(t, keep_nl=False):
    t = t.translate(CYR)
    # DS glyphs missing from the mobile font: inner quotes, signature dash, « ; », « Niv. », « G »
    t = t.replace("ⓥⓗ", "ⓥ").replace("ⓘⓦ", "ⓦ").replace("ⓗ", "ⓥ").replace("ⓘ", "ⓦ")
    t = t.replace("ⓚⓛ", "—").replace("ⓛ", "")
    t = t.replace("ⓣ", NB + ";").replace("⑴", "G")
    t = re.sub(r"⑷(?=[^\s\u00a0])", "Niv. ", t).replace("⑷", "Niv.")
    t = t.replace("Ⓠ", "♪").replace("Ⓡ", "♫")
    t = re.sub(r"(?<=\*)ⓢ", ":", t)
    t = t.replace("ⓢ", NB + ":")
    t = t.replace("ⓠ", NB + "!").replace("ⓡ", NB + "?")
    t = t.replace("ⓐ", "!").replace("ⓑ", "?")
    t = t.replace("ⓥ", "«" + NB).replace("ⓦ", NB + "»")
    t = t.replace("ⓚ", "–")
    t = re.sub(r"⒦(?=[:!?])", NB, t).replace("⒦", " ")
    t = protect_breaks(t)
    t = fix_hyphen_breaks(t, keep_nl)
    if keep_nl:
        t = re.sub(r"[ \t]*\r?\n(?!@c)[ \t]*", "\n", t)       # the line breaks of the DS are kept (without spaces around them)
    else:
        t = re.sub(r"\r?\n(?!@c)", " ", t)
    t = re.sub(r"(?<=[^\s\u00a0]) {2,}", " ", t)
    return t

# ------------------------------------------------------------------ text width and line breaks
def make_adv(font_bytes):
    """Width (in pixels of the game font) of each character, read from English.font."""
    tab = struct.unpack_from("<65536I", font_bytes, 28)
    def adv(ch):
        o = ord(ch)
        if o == 0xA0:
            o = 0x20                                   # the non-breaking space is fixed (same width as a space)
        if o < 0x20 or o >= 65536:
            return 0
        v = tab[o] >> 24
        return (v & 0x7F) if v else 12
    return adv

_CODE = re.compile(r"%[A-Za-z]\d*|@[a-z0-9]@?|㈡|㈢")

NUMERIC_VARS = {"0430", "0770", "0810", "0820", "0821", "0822", "0823", "0824", "0825", "0826", "0827", "0828", "0829",
                "0840", "0850", "0860"}

def text_width(t, adv):
    w = 0
    for part in re.split(r"(%a\d{6})", t):
        if re.fullmatch(r"%a\d{6}", part):
            w += 26 if part[4:] in NUMERIC_VARS else 80      # variable number / name (average width)
        else:
            w += sum(adv(c) for c in _CODE.sub("", part))
    return w

def split_msg(t):
    m = re.match(r"^(@a[^@]*@b)?(.*?)((?:\r?\n)?@c0@)?$", t, re.S)
    return m.group(1) or "", m.group(2), m.group(3) or ""

def flatten_nl(t):
    return re.sub(r"[ \t]*\r?\n(?!@c)[ \t]*", " ", t)

def greedy_wrap(text, adv, cap):
    out, cur = [], ""
    for word in text.split(" "):
        trial = word if not cur else cur + " " + word
        if cur and text_width(trial, adv) > cap:
            out.append(cur)
            cur = word
        else:
            cur = trial
    out.append(cur)
    return out


def sync_footer(fr, mob):
    """the footer of the message (@c0@, @c2@, @c3@...) must be the mobile one: the French DS one may differ
    (e.g. @c2@ showed a stray « @ »)"""
    m = re.search(r"@c\d+@$", mob)
    if m:
        fr = re.sub(r"@c\d+@$", m.group(0), fr)
    return fr

HMAP = {}      # name of the character (header @a...@b): English DS -> French DS, filled when the ROM is read
def build_hmap(pairs):
    """pairs: [(English DS text, French DS text)] with the same number -> table of the character names (the most frequent)"""
    import collections
    cnt = collections.defaultdict(collections.Counter)
    for en, fr in pairs:
        me = re.match(r"@a([^@]+)@b", en); mf = re.match(r"@a([^@]+)@b", fr)
        if me and mf:
            cnt[me.group(1)][fr_to_mobile(mf.group(1))] += 1
    HMAP.clear()
    HMAP.update({k: v.most_common(1)[0][0] for k, v in cnt.items()})

def sync_header(fr, mob):
    """the name shown above the line (header @a...@b) follows the mobile: the mobile removed or added this name
    on some lines of the DS; a name that does not exist on mobile would be shown in excess (and the other way round)"""
    mm = re.match(r"@a([^@]*)@b", mob); mf = re.match(r"@a([^@]*)@b", fr)
    if not mm or not mf:
        return fr
    hm, hf, body = mm.group(1), mf.group(1), fr[mf.end():]
    mbody = mob[mm.end():]
    if hm == hf:
        return fr
    if not hm and hf:
        if mbody.startswith("*: ") and not body.startswith("*: "):
            body = "*: " + body
        return "@a@b" + body
    if hm and not hf:
        name = hm if hm.startswith("%") else HMAP.get(hm)
        if not name:
            return fr
        if body.startswith("*: ") and not mbody.startswith("*: "):
            body = body[3:]
        return "@a" + name + "@b" + body
    return fr

LABEL_RE = re.compile(r"^((?:@0[A-Z])?)@([14])(.*)@$", re.S)

NAME_CAP = 125      # max width (font units) of an item name in a list (the workshop's room when it lacks the menus' font)

def fix_label(fr, mob, adv, name):
    """labels @1...@ and the fields of a name: the text as it is (Sylfried, 2026-11-25: the patch respects his text).
    A break « ; » or a line break only where the text has one: none is added after the English's, nor in a long item
    name (the workshop shows the width of each against its room)."""
    return fr


# ------------------------------------------------------------------ line breaks (no text change here: every text change is in the language pack)
def wrap_like(fr, mob, adv, own=False, wide_cap=409, flow=False):
    """Splits the French the way the mobile version does for the English.
      - The English has no line break: the engine breaks it by itself, the French is flattened.
      - The English has line breaks (the engine does not break this text itself):
          * NARROW box (~205 units; an English line wider than 215 units cannot fit in it) or
            DESCRIPTION text (flow=True, bottom bar ~385 units): flattened then broken again as close
            as possible to the width (trying slightly larger widths if that avoids one more line
            than the English);
          * DIALOGUE box: the line breaks of the original text (DS or text written for this patch)
            are KEPT, only a line that is really too wide is broken again. Lines with conditions (%X %Y %Z)
            are never broken again."""
    if not fr.startswith("@a") or not mob.startswith("@a"):
        return flatten_nl(fr).replace(BRK, "\n")
    _, mbody, _ = split_msg(mob)
    lines = re.split(r"\r?\n", mbody)
    if len(lines) < 2:
        return flatten_nl(fr).replace(BRK, "\n")
    nl = "\r\n" if "\r\n" in mbody else "\n"
    en_max = max(text_width(l, adv) for l in lines)
    narrow = en_max <= 215
    head, fbody, foot = split_msg(fr)
    if BRK in fbody and (flow or narrow):
        fbody = fbody.replace(BRK, " ")          # descriptions / narrow boxes: no forced break (limited height)
        fr = head + fbody + foot
    elif BRK in fbody:
        subs = [wrap_like(head + q.strip() + foot, mob, adv, own, wide_cap, flow) for q in fbody.split(BRK)]
        return head + nl.join(split_msg(x)[1] for x in subs) + foot
    if narrow or flow:
        cap = min(max(en_max * 1.12 + 6, 180), 205) if narrow else wide_cap
        extra = [205, 290, 365, 378, 385] if flow else [205]      # (290: the item's description in battle)
        para = re.sub(r"\s*\r?\n\s*", " ", fbody).strip()
        best = None
        for c in [cap] + [x for x in extra if x > cap]:
            cand = greedy_wrap(para, adv, c)
            if best is None or len(cand) < len(best):
                best = cand
            if len(cand) <= len(lines):
                break
        return head + nl.join(best) + foot
    cap = wide_cap
    if own and "\n" in fbody:
        paras = [p.strip() for p in re.split(r"\r?\n", fbody) if p.strip()]
    elif "\n" in fbody:
        paras = [p.strip() for p in re.split(r"\r?\n", fbody)]
    else:
        paras = [fbody.strip()]
    out = []
    for para in paras:
        if text_width(para, adv) <= cap or re.search(r"%[XYZ]", para):
            out.append(para)                       # line that fits (or conditional): left untouched
        else:
            out.extend(greedy_wrap(para, adv, cap))
    return head + nl.join(out) + foot

DESC_FILE_RE = re.compile(r"^b083[5-9]000\.mpt$|^b0840000\.mpt$")   # descriptions of items / spells: bottom bar (~385 units)
DESC_CAP = 365
DIALOG_CAP = 409       # the message window: lines shorter than 410 units (libdqNcore.so, CTextAutoReturn)

TOK = re.compile(r"%a(\d{2})(\d{4})")

def sync_a_codes(fr, dsen, mob):
    """The mobile fixed a few messages (code %a00xxxx -> %a02xxxx: name WITH article).
    The same fix is applied to the French for the same id."""
    ta, tb = TOK.findall(dsen), TOK.findall(mob)
    if len(ta) != len(tb):
        return fr
    for (t1, i1), (t2, i2) in zip(ta, tb):
        if i1 == i2 and t1 != t2:
            fr = fr.replace(f"%a{t1}{i1}", f"%a{t2}{i2}")
    return fr

# ------------------------------------------------------------------ file system of a DS ROM
def nds_files(rom):
    fnt_off, fnt_size, fat_off, fat_size = struct.unpack("<IIII", rom[0x40:0x50])
    fat = [struct.unpack("<II", rom[fat_off + i * 8: fat_off + i * 8 + 8]) for i in range(fat_size // 8)]
    fnt = rom[fnt_off: fnt_off + fnt_size]
    files = {}
    def walk(dirid, path):
        off, first, _ = struct.unpack("<IHH", fnt[(dirid & 0xFFF) * 8:(dirid & 0xFFF) * 8 + 8])
        p, fid = off, first
        while True:
            b = fnt[p]; p += 1
            if b == 0:
                break
            ln = b & 0x7F
            name = fnt[p:p + ln].decode("latin1"); p += ln
            if b & 0x80:
                sub = struct.unpack("<H", fnt[p:p + 2])[0]; p += 2
                walk(sub, path + name + "/")
            else:
                s, e = fat[fid]
                files[path + name] = rom[s:e]
                fid += 1
    walk(0xF000, "")
    return files

def load_rom(path):
    p = Path(path)
    if p.suffix.lower() == ".zip":
        with zipfile.ZipFile(p) as z:
            nds = [n for n in z.namelist() if n.lower().endswith(".nds")]
            if not nds:
                sys.exit("No .nds in this zip.")
            data = z.read(nds[0])
    else:
        data = p.read_bytes()
    if data[0x0C:0x10] != b"YV5P":
        print(f"WARNING: game code {data[0x0C:0x10]!r}. This patch is made for the European version (YV5P).")
    return data

# ------------------------------------------------------------------ font: narrower non-breaking space
def fix_font(data):
    """In English.font, the non-breaking space (U+00A0) is twice as wide as a normal space
    (11 px instead of 5), which gave two spaces before ! ? : ». It is made to point to the glyph of the space."""
    base = 28
    if len(data) < base + 65536 * 4 or data[:4] != b"TNOF":
        return data, False
    tab = struct.unpack_from("<I", data, base + 0x41 * 4)[0]
    if not (8 <= (tab >> 24) <= 30):
        return data, False
    b = bytearray(data)
    b[base + 0xA0 * 4: base + 0xA0 * 4 + 4] = b[base + 0x20 * 4: base + 0x20 * 4 + 4]
    return bytes(b), True

# ------------------------------------------------------------------ "Russian" letters of the DS (Я я и И) in the mobile font
# The DS writes some dialogues in fake Russian: R -> Я, r -> я, n -> и, N -> И (reversed letters).
# The mobile font does not have these glyphs. They are made from the R and N glyphs of the game (mirrored),
# and written IN PLACE of unused glyphs (Ð, Þ...): the size of the file does not change.
RUSSIAN_LETTERS = True        # False: back to Latin letters (Я->R, я->r, и->n, И->N)
_DONORS = [0xD0, 0xDE, 0xF0, 0xFE, 0xA4, 0xA6, 0xA8, 0xAF, 0xB4, 0xB8, 0xB9, 0xB2, 0xB3, 0xBC, 0xBD, 0xBE,
           0xD7, 0xF7, 0xC6, 0xD8, 0x152, 0xD1, 0xDC, 0xDB, 0xD2, 0xD3, 0xD5, 0xDA, 0xD6, 0x2030]

def _rle_dec(d, p):
    out = bytearray()
    while True:
        b = d[p]; p += 1
        if b == 0:
            return bytes(out), p
        if b & 0x80:
            out += bytes([d[p]]) * (b & 0x7F); p += 1
        else:
            out += d[p:p + b]; p += b

def _rle_enc(px, target):
    """Encodes px (RLE of the game) in EXACTLY target bytes (terminator included); None if impossible."""
    n = len(px)
    runmax = [0] * (n + 1)                       # runmax[i] = length of the run of identical bytes at i
    for i in range(n - 1, -1, -1):
        runmax[i] = 1 + (runmax[i + 1] if i + 1 < n and px[i + 1] == px[i] else 0)
    can = [0] * (n + 1)
    can[n] = 1
    for i in range(n - 1, -1, -1):
        m = 0
        for k in range(1, min(127, n - i) + 1):
            m |= can[i + k] << (k + 1)
        for r in range(2, min(127, runmax[i]) + 1):
            m |= can[i + r] << 2
        can[i] = m
    need = target - 1
    if not (can[0] >> need) & 1:
        return None
    out, i = bytearray(), 0
    while i < n:
        for r in range(min(127, runmax[i]), 1, -1):             # repeats are preferred (original encoding)
            if need >= 2 and (can[i + r] >> (need - 2)) & 1:
                out += bytes([0x80 | r, px[i]]); i += r; need -= 2; break
        else:
            for k in range(min(127, n - i), 0, -1):
                if need >= k + 1 and (can[i + k] >> (need - k - 1)) & 1:
                    out += bytes([k]) + px[i:i + k]; i += k; need -= k + 1; break
    out.append(0)
    return bytes(out)

def _rle_min(px):
    n = len(px); best = [0] * (n + 1)
    for i in range(n - 1, -1, -1):
        b = best[i + 1] + 2 if i + 1 <= n else 0
        b = 10 ** 9
        for k in range(1, min(127, n - i) + 1):
            b = min(b, best[i + k] + k + 1)
        r = 1
        while i + r < n and px[i + r] == px[i] and r < 127:
            r += 1
        for rr in range(2, r + 1):
            b = min(b, best[i + rr] + 2)
        best[i] = b
    return best[0] + 1

def add_russian_letters(data, raw_text):
    """Adds Я я и И (and д Д for Nimzo) to the font. raw_text: bytes of all the texts (so as not to overwrite a glyph in use).
    Returns (data, set of the letters added)."""
    base = 28
    if not RUSSIAN_LETTERS or len(data) < base + 65536 * 4 or data[:4] != b"TNOF":
        return data, set()
    tab = list(struct.unpack_from("<65536I", data, base))
    G = struct.unpack_from("<I", data, 12)[0]
    H = 24
    offs = sorted(set(v & 0xFFFFFF for v in tab if v))
    L = len(data) - G
    rec_len = {o: (offs[i + 1] if i + 1 < len(offs) else L) - o for i, o in enumerate(offs)}
    owners = {}
    for cp, v in enumerate(tab):
        if v:
            owners.setdefault(v & 0xFFFFFF, []).append(cp)

    def glyph(ch):
        v = tab[ord(ch)]
        if not v:
            return None
        adv = (v >> 24) & 0x7F
        px, _ = _rle_dec(data, G + (v & 0xFFFFFF))
        if len(px) != adv * H:
            return None
        return adv, [list(px[r * adv:(r + 1) * adv]) for r in range(H)]

    def ink(rows):
        ys = [r for r, row in enumerate(rows) if any(row)]
        xs = [x for x in range(len(rows[0])) if any(row[x] for row in rows)]
        return xs[0], xs[-1] + 1, ys[0], ys[-1] + 1

    def resize(rows, x0, x1, y0, y1, nw, nh):
        out = [[0] * nw for _ in range(nh)]
        sw, sh = x1 - x0, y1 - y0
        for j in range(nh):
            ya, yb = y0 + j * sh / nh, y0 + (j + 1) * sh / nh
            for i in range(nw):
                xa, xb = x0 + i * sw / nw, x0 + (i + 1) * sw / nw
                acc = area = 0.0
                yy = int(ya)
                while yy < yb:
                    hy = min(yb, yy + 1) - max(ya, yy)
                    xx = int(xa)
                    while xx < xb:
                        wx = min(xb, xx + 1) - max(xa, xx)
                        acc += rows[yy][xx] * hy * wx; area += hy * wx; xx += 1
                    yy += 1
                out[j][i] = int(round(acc / area)) if area else 0
        return out

    def small(src, adv_t, inkw, ytop, ybot):
        """mirrored capital reduced to the height of the lowercase letters (strokes thickened horizontally)"""
        adv, rows = src
        m = [r[::-1] for r in rows]
        x0, x1, y0, y1 = ink(m)
        sm = resize(m, x0, x1, y0, y1, inkw, ybot - ytop)
        sm = [[min(255, int(r[i] + 0.4 * ((r[i - 1] if i else 0) + (r[i + 1] if i + 1 < len(r) else 0)))) for i in range(len(r))] for r in sm]
        out = [[0] * adv_t for _ in range(H)]
        for j, r in enumerate(sm):
            for i, v in enumerate(r):
                if i < adv_t:
                    out[ytop + j][i] = v
        return adv_t, out

    R, N, n_, r_ = glyph("R"), glyph("N"), glyph("n"), glyph("r")
    if not (R and N and n_ and r_):
        return data, set()
    nx0, nx1, ny0, ny1 = ink(n_[1]); rx0, rx1, _, _ = ink(r_[1])
    new = {
        "Я": (R[0], [row[::-1] for row in R[1]]),
        "И": (N[0], [row[::-1] for row in N[1]]),
        "я": small(R, r_[0] + 1, rx1 - rx0 + 1, ny0, ny1),
        "и": small(N, n_[0], nx1 - nx0, ny0, ny1),
    }
    A_ = glyph("A")
    if A_:
        ax0, ax1, ay0, ay1 = ink(A_[1])
        def de(w, top, bot, adv_t):
            """letter д / Д (Nimzo): the A redrawn between top and bot, standing on a bar with two small feet"""
            body = resize(A_[1], ax0, ax1, ay0, ay1, w, bot - top)
            out = [[0] * adv_t for _ in range(H)]
            off = max(1, (adv_t - w) // 2)
            for j, r in enumerate(body):
                for i, v in enumerate(r):
                    if off + i < adv_t:
                        out[top + j][off + i] = max(out[top + j][off + i], v)
            for yy in (bot - 2, bot - 1):
                for xx in range(off - 1, min(adv_t, off + w + 1)):
                    out[yy][xx] = 255
            for yy in range(bot, min(H, bot + 3)):
                for xx in (off - 1, min(adv_t - 1, off + w)):
                    out[yy][xx] = 255
            return adv_t, out
        new["Д"] = de(ax1 - ax0, ay0, ay1, A_[0] + 2)
        new["д"] = de(max(6, nx1 - nx0), ny0, ny1, n_[0] + 1)
    used_cp = lambda cp: chr(cp).encode("utf-8") in raw_text
    donors = [cp for cp in _DONORS if tab[cp] and all(o_ == cp for o_ in owners[tab[cp] & 0xFFFFFF]) and not used_cp(cp)]
    b = bytearray(data)
    added = set()
    for ch, (adv, rows) in sorted(new.items(), key=lambda kv: -kv[1][0]):
        px = bytes(v for r in rows for v in r)
        mn = _rle_min(px)
        for cp in donors:
            off = tab[cp] & 0xFFFFFF
            ln = rec_len[off]
            if ln < mn or ln > len(px) + len(px) // 127 + 4:
                continue
            rec = _rle_enc(px, ln)
            if rec is None:
                continue
            b[G + off:G + off + ln] = rec
            tab[ord(ch)] = (adv << 24) | off          # the glyph is now shared with the donor (unused)
            tab[cp] = (adv << 24) | off                # ... whose width is made consistent
            donors.remove(cp)
            added.add(ch)
            break
    if not added:
        return data, set()
    b[base:base + 65536 * 4] = struct.pack("<65536I", *tab)
    return bytes(b), added

# ------------------------------------------------------------------ keyboard labels (game code)
# The buttons of the name input keyboard ("Alphabet", "Shift", "Delete", "Enter") are strings
# of the game code (global-metadata.dat). They are replaced by French versions SHORTER THAN OR
# OF THE SAME LENGTH in bytes (the string table cannot grow).
METADATA_PATH = "assets/bin/Data/Managed/Metadata/global-metadata.dat"
LITERALS_FR = {
    "Shift": "Maj.",      # 4 bytes <= 5
    "Delete": "Suppr.",   # 6 bytes <= 6
    "Enter": "OK",        # 2 bytes <= 5
}

def patch_metadata(data, mapping):
    """Replaces literal strings (UTF-8) by shorter strings. Returns (data, list_of_replacements)."""
    sanity, version = struct.unpack_from("<Ii", data, 0)
    if sanity != 0xFAB11BAF:
        return data, []
    lit_off, lit_size, dat_off, dat_size = struct.unpack_from("<4i", data, 8)
    b = bytearray(data)
    done = []
    index = {}
    for i in range(lit_size // 8):
        ln, idx = struct.unpack_from("<Ii", b, lit_off + i * 8)
        if 0 < ln <= 64 and 0 <= idx and idx + ln <= dat_size:
            index.setdefault(bytes(b[dat_off + idx: dat_off + idx + ln]), []).append((i, ln, idx))
    for old, new in mapping.items():
        ob, nb = old.encode("utf-8"), new.encode("utf-8")
        hits = index.get(ob, [])
        if len(hits) != 1 or len(nb) > len(ob):
            continue                                   # missing, ambiguous or too long: nothing is touched
        i, ln, idx = hits[0]
        b[dat_off + idx: dat_off + idx + len(ob)] = nb + b"\x00" * (len(ob) - len(nb))
        struct.pack_into("<I", b, lit_off + i * 8, len(nb))
        done.append((old, new))
    return bytes(b), done

# ------------------------------------------------------------------ title screen (called by the tool, "translated logo and title screen" option)
SUBTITLE_BOX = (8, 468, 378, 526)        # area of the English subtitle in the logo atlas (m8901, 1024x1024)

def title_compose(atlas, tap_tex, sub_img, tap_img):
    """atlas / tap_tex: PIL RGBA images of the game. Returns (modified atlas, modified taptostart image)."""
    if atlas.size != (1024, 1024) or tap_tex.size != (328, 61):
        raise ValueError(f"unexpected sizes: atlas {atlas.size}, taptostart {tap_tex.size}")
    band = (0, 462, 420, 545)
    bb = atlas.getchannel("A").crop(band).point(lambda v: 255 if v > 8 else 0).getbbox()
    expected = (SUBTITLE_BOX[0], SUBTITLE_BOX[1] - band[1], SUBTITLE_BOX[2] - 1, SUBTITLE_BOX[3] - 1 - band[1] + 1)
    if bb is None or any(abs(bb[i] - expected[i]) > 3 for i in (0, 1)) or any(abs(bb[i] - expected[i]) > 4 for i in (2, 3)):
        raise ValueError(f"the logo does not look like the expected one (area {bb}, expected about {expected})")
    if sub_img.size != (SUBTITLE_BOX[2] - SUBTITLE_BOX[0], SUBTITLE_BOX[3] - SUBTITLE_BOX[1]) or tap_img.size != (328, 61):
        raise ValueError("images of the title_art/ folder with the wrong dimensions")
    a2 = atlas.copy()
    a2.paste((0, 0, 0, 0), SUBTITLE_BOX)
    a2.alpha_composite(sub_img, (SUBTITLE_BOX[0], SUBTITLE_BOX[1]))
    return a2, tap_img.copy()


def patch_title_bundle(bundle_bytes, art_dir):
    """Returns (new_bytes, message). new_bytes is None if anything goes wrong:
    in that case the original bundle is kept as it is."""
    try:
        import UnityPy
        from PIL import Image, ImageChops
    except ImportError:
        return None, "UnityPy / Pillow missing. Install them with:  py -m pip install UnityPy pillow"
    try:
        sub = Image.open(Path(art_dir) / "subtitle_fr-fr.png").convert("RGBA")
        tap = Image.open(Path(art_dir) / "tap_to_start_fr-fr.png").convert("RGBA")
    except Exception as e:
        return None, f"images of the title_art/ folder unreadable ({e})"
    try:
        env = UnityPy.load(bundle_bytes)
        n_objects = len(list(env.objects))
        found = {}
        for o in env.objects:
            if o.type.name == "Texture2D":
                t = o.read()
                if t.m_Name in ("m8901", "taptostart"):
                    found.setdefault(t.m_Name, []).append(t)
        if any(len(found.get(k, [])) != 1 for k in ("m8901", "taptostart")):
            return None, "logo textures not found (different game version?)"
        t_atlas, t_tap = found["m8901"][0], found["taptostart"][0]
        new_atlas, new_tap = title_compose(t_atlas.image.convert("RGBA"), t_tap.image.convert("RGBA"), sub, tap)
        for t, img in ((t_atlas, new_atlas), (t_tap, new_tap)):
            try:
                t.image = img
            except Exception:
                t.set_image(img)
            t.save()
        new_bytes = env.file.save(packer="original")
        # --- check: the result is read again before it is accepted
        env2 = UnityPy.load(new_bytes)
        if len(list(env2.objects)) != n_objects:
            return None, "check failed (different number of objects)"
        ok = {}
        for o in env2.objects:
            if o.type.name == "Texture2D":
                t = o.read()
                if t.m_Name in ("m8901", "taptostart"):
                    want = new_atlas if t.m_Name == "m8901" else new_tap
                    got = t.image.convert("RGBA")
                    ok[t.m_Name] = got.size == want.size and ImageChops.difference(got, want).getbbox() is None
        if ok != {"m8901": True, "taptostart": True}:
            return None, f"check failed (textures read back: {ok})"
        return new_bytes, "logo and title screen replaced"
    except Exception as e:
        return None, f"failed ({type(e).__name__}: {e})"

# ------------------------------------------------------------------ engine adjustments (native library)
# Three small code changes in libdq5core.so (ARM 64 bits). Each one is only applied if the expected byte
# pattern is found EXACTLY ONCE; otherwise nothing is changed.
#  A) In English, a monster with a letter (A, B, C) loses its article (« Slime A attacks »). It is kept:
#     « Le Gluant A attaque ! ».
#  D) Names starting with an accented lowercase letter (« epee de cuivre ») get their capital in the lists.
#  B) At the start of a battle, the engine always uses the singular message (« %a040130 apparait »), even for a
#     group. For a group of several monsters the plural message of the game is used (« %a050130 apparaissent »)
#     -> « Des gluants apparaissent ! ».
ENGINE_LIB_RE = re.compile(r"^lib/arm64-v8a/libdq5core(_n)?\.so$")

def _arm_bl(src_pc, dst_pc):
    return 0x94000000 | (((dst_pc - src_pc) >> 2) & 0x03FFFFFF)

def _arm_bl_target(word, pc):
    imm = word & 0x03FFFFFF
    if imm & 0x02000000:
        imm -= 0x04000000
    return pc + (imm << 2)

def patch_engine(lib):
    """lib: bytes of libdq5core*.so (arm64).
    Returns (bytes, [messages])."""
    msgs, b = [], bytearray(lib)
    n = len(b) // 4
    W = struct.unpack_from("<%dI" % n, b, 0)
    # ---- A: articles with a letter
    patA = struct.pack("<3I", 0x39C0468A, 0x37F8006A, 0x3214004A)   # ldrsb w10,[x20,#0x11] ; tbnz w10,#31 ; orr w10,w2,#0x1000
    cnt = bytes(b).count(patA)
    if cnt == 1:
        off = bytes(b).index(patA) + 8
        struct.pack_into("<I", b, off, 0x2A0203EA)                   # mov w10,w2   (the 0x1000 bit is no longer added)
        msgs.append("articles kept before the letters (Le Gluant A)")
    else:
        msgs.append(f"articles with a letter: pattern found {cnt} times, skipped")
    # ---- B: plural message for a group
    hits = []
    for i in range(1, n - 14):
        if (W[i] == 0x8B140008 and W[i + 1] == 0xB9401D13 and W[i + 3] == 0x8B140008 and W[i + 4] == 0xB9402D08
                and (W[i + 5] & 0xFF00001F) == 0x34000008 and W[i + 6] == 0x528001A0 and W[i + 7] == 0x52A0C001
                and W[i + 8] == 0x2A1303E2 and W[i + 10] == 0x52871D40 and W[i + 11] == 0x72A00180
                and all((W[j] & 0xFC000000) == 0x94000000 for j in (i - 1, i + 2, i + 9, i + 12))):
            hits.append(i)
    if len(hits) == 1:
        i = hits[0]; S = (i - 1) * 4                                  # address (= file offset) of the 1st word
        skip = S + 14 * 4
        old_cbz = W[i + 5]
        imm19 = (old_cbz >> 5) & 0x7FFFF
        if imm19 & 0x40000:
            imm19 -= 0x80000
        cbz_target = (i + 5) * 4 + (imm19 << 2)
        setvar = _arm_bl_target(W[i + 9], (i + 9) * 4)
        new = [
            W[i - 1],                                                 # bl (singleton)
            0x8B140008,                                               # add x8,x0,x20
            0xB9402D13,                                               # ldr w19,[x8,#0x2c]   (number of monsters in the group)
            0x34000000 | (((cbz_target - (S + 12)) >> 2) & 0x7FFFF) << 5 | 19,   # cbz w19,<next>
            0xB9401D02,                                               # ldr w2,[x8,#0x1c]    (id of the monster)
            0x528001A0,                                               # mov w0,#0xd
            0x52A0C001,                                               # mov w1,#0x6000000
            _arm_bl(S + 28, setvar),                                  # bl (sets the variable)
            0x52871D40, 0x72A00180,                                   # w0 = 801002 (singular message)
            0x7100067F,                                               # cmp w19,#1
            0x54000049,                                               # b.ls +8
            0x11001000,                                               # add w0,w0,#4  -> 801006 (plural message)
            W[i + 12],                                                # bl (shows the message)
        ]
        assert cbz_target == skip, "unexpected structure"
        struct.pack_into("<14I", b, S, *new)
        msgs.append("plural message for a group of monsters (Des gluants apparaissent)")
    else:
        msgs.append(f"appearance message: pattern found {len(hits)} times, skipped")
    # ---- D: accented initial capitalised in the lists (« Epee de cuivre »)
    #  The game capitalises the first letter of the names shown in the menus, but only a-z.
    #  The rule is extended to the accented Latin lowercase letters (U+00E0 to U+00FE: e acute, grave accent, a circumflex...).
    #  Names starting with an oe ligature (U+0153) stay in lowercase. Outside these ranges (Japanese, Korean,
    #  Chinese), the behaviour is unchanged.
    oldD = [0x7940026A, 0x5101854B, 0x7100657F, 0x54000068, 0x5100814A, 0x7900026A, 0x52A0C00B, 0x6B0B013F]
    newD = [0x7940026A, 0x1218794C, 0x5101818C, 0x7100819F, 0x54000062, 0x121A794A, 0x7900026A, 0x6B0B013F]
    patD = struct.pack("<8I", *oldD)
    cntD = bytes(b).count(patD)
    if cntD == 1:
        off = bytes(b).index(patD)
        struct.pack_into("<8I", b, off, *newD)
        msgs.append("accented initials capitalised in the lists (Epee, Eclat...)")
    else:
        msgs.append(f"accented initials: pattern found {cntD} times, skipped")
    return bytes(b), msgs

def rewrite_zip(src, dst, replacements):
    """Copies an APK while replacing some entries; the old signatures are removed (it is signed again afterwards)."""
    with zipfile.ZipFile(src) as zb, zipfile.ZipFile(dst, "w") as zo:
        for info in zb.infolist():
            if re.match(r"META-INF/.*\.(SF|RSA|DSA|EC)$|META-INF/MANIFEST\.MF$", info.filename, re.I):
                continue
            zi = zipfile.ZipInfo(info.filename, info.date_time)
            zi.compress_type = info.compress_type
            zi.external_attr = info.external_attr
            zo.writestr(zi, replacements.get(info.filename, zb.read(info)))

# ------------------------------------------------------------------ modules of the title screen functions
TITLE_DEPS = (("UnityPy", "UnityPy"), ("PIL", "pillow"), ("numpy", "numpy"))

def check_title_deps():
    missing = []
    for mod, pkg in TITLE_DEPS:
        try:
            __import__(mod)
        except ImportError:
            missing.append(pkg)
    if missing:
        sys.exit("Python modules are missing for the title screen: " + ", ".join(missing) + "\n"
                 "Install them with:   py -m pip install " + " ".join(p for _, p in TITLE_DEPS) + "\n"
                 "The rest of the patch does not need them.")

def rom_texts(files, lang):
    """{file name bXXXXXXX.mpt: MPT0 bytes} of one language of the ROM (data/MESS5/<lang>/, data/MENULIST/<lang>/)."""
    r = {}
    for k, v in files.items():
        if k.startswith(f"data/MESS5/{lang}/") or k.startswith(f"data/MENULIST/{lang}/"):
            r[k.rsplit("/", 1)[1]] = v
    return r

# ------------------------------------------------------------------ the language pack
PACK_FORMAT = "dq-language-pack/2"

def read_pack(path):
    """{key "bXXXXXXX#N": entry} of a language pack (dq-language-pack/2, written by the translation workshop of the hub).
    An entry: null (not translated: the English stays), a text (the translation, in the game's notation), or an object
    {"text": ...} or {"official": true (the official text of the same key) or "bYYYYYYY#M" (of another key),
    "edits": [[old, new], ...] (optional: corrections of the official text)}; "proposal" and "note" are not used here."""
    d = json.loads(Path(path).read_text(encoding="utf-8"))
    if d.get("format") != PACK_FORMAT:
        sys.exit(f"{path}: not a language pack ({PACK_FORMAT} expected)")
    return d["texts"]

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

def official_base(fr, mob):
    """An official text as its corrections ("edits") read it: the French of the DS in the mobile's notation, with the
    mobile's end code."""
    return sync_footer(fr_to_mobile(fr, keep_nl=True), mob).replace(BRK, "\n")

def ref_label(f, mt, adv, name):
    """label text taken from the ROM -> mobile form: @1name@ (the DS sometimes uses @4, and some mobile labels have a strange prefix)"""
    if mt.startswith("@a") or "@1" not in mt:
        return f
    d = dict(re.findall(r"@(\d)([^@]*)", f))
    nm = d.get("1", d.get("4"))
    if nm is None:
        return f
    nm = re.sub(r" (?=[?!:;»])", " ", nm.rstrip())       # thin space before the high punctuation, as in the other texts
    nm = re.sub(r"(?<=«) ", " ", nm)
    return fix_label("@1" + nm + "@", mt, adv, name).replace(BRK, "\n")


class Texts:
    """What the texts of the patch are made from: the English and French texts of the ROM and the game's font.
    files: the files of the ROM (nds_files); font_bytes: assets/font/English.font of the game (None: absent);
    raw_text: bytes of the other texts (the pack, the game's messages), so that the letters added to the font take no
    glyph in use."""
    def __init__(self, files, font_bytes, raw_text):
        ds_en, ds_fr = rom_texts(files, "EN"), rom_texts(files, "FR")
        if not ds_fr:
            sys.exit("This ROM has no French texts (MESS5/FR folder). The European multilingual ROM is needed.")
        self.counts = (len(ds_fr), len(ds_en))
        self.en, self.fr = {}, {}
        for nm in ds_en:
            if nm in ds_fr:
                self.en[nm] = dict((i_, t_) for i_, t_, _ in mpt_parse(ds_en[nm])["msgs"])
                self.fr[nm] = dict((i_, t_) for i_, t_, _ in mpt_parse(ds_fr[nm])["msgs"])
        build_hmap([(self.en[n_][i_].decode("utf-8", "replace"), self.fr[n_][i_].decode("utf-8", "replace"))
                    for n_ in self.en for i_ in self.en[n_] if i_ in self.fr.get(n_, {})])
        self.font, self.added = font_bytes, set()
        if font_bytes is not None:
            self.font, self.added = add_russian_letters(font_bytes, b"".join(ds_fr.values()) + raw_text)
            for ch_ in self.added:
                CYR.pop(ord(ch_), None)                      # these letters are now displayed as they are
            if RUSSIAN_LETTERS and len(self.added) < 6:
                print("WARNING: Russian letters (Я я и И д Д) incomplete in the font, the others stay in Latin letters.")
        self.adv = make_adv(self.font) if self.font is not None else (lambda ch: 12)
        self.problems = []

    def official(self, ref):
        """(file, id) of an official key "bXXXXXXX#N", or None when the ROM has no text there."""
        f, i = ref.split("#")
        f, i = f + ".mpt", int(i)
        return (f, i) if i in self.fr.get(f, {}) and i in self.en.get(f, {}) else None

    def reuse(self, src_name, src_id, mob, name):
        ftxt = fr_to_mobile(self.fr[src_name][src_id].decode("utf-8"), keep_nl=True)
        ftxt = sync_a_codes(ftxt, self.en[src_name][src_id].decode("utf-8", "replace"), mob)
        ftxt = sync_footer(ftxt, mob)
        ftxt = sync_header(ftxt, mob)
        if not (LABEL_RE.match(ftxt) or name == "b1000000.mpt" and ftxt.startswith("@0")):   # (a label: as it is, its line breaks kept)
            ftxt = wrap_like(ftxt, mob, self.adv, wide_cap=DESC_CAP if DESC_FILE_RE.match(name) else DIALOG_CAP,
                             flow=bool(DESC_FILE_RE.match(name)))
        return fix_label(ftxt, mob, self.adv, name).replace(BRK, "\n")

    def text(self, name, mid, mob, entry):
        """(origin, text) of the message mid of name (bXXXXXXX.mpt), whose English is mob, by its entry in the pack:
        origin "patch" (own text), "rom" (official text) or "english" (text None: the message stays as it is)."""
        key = f"{name[:-4]}#{mid}"
        own, ref = (entry, None) if isinstance(entry, str) else (None, None)
        if isinstance(entry, dict):
            own = entry.get("text")
            if own is None and entry.get("official"):
                ref = key if entry["official"] is True else entry["official"]
        if ref is not None:
            src = self.official(ref)
            if src is None:
                self.problems.append(f"{key}: no official text at {ref}, the English stays")
                return "english", None
            if entry.get("edits"):
                own = apply_edits(official_base(self.fr[src[0]][src[1]].decode("utf-8"), mob), entry["edits"])
                if own is None:
                    self.problems.append(f"{key}: the corrections of the official text no longer apply, the official text is taken")
            if own is None:
                t = self.reuse(src[0], src[1], mob, name)
                return "rom", (t if ref == key else ref_label(t, mob, self.adv, name))      # same place: the DS form (@4 labels) is kept
        if own is None:
            return "english", None
        # the "@" terminator must follow the text IMMEDIATELY (before any padding byte),
        # otherwise the engine shows the padding bytes as stray characters
        if own.startswith("@a"):
            own = wrap_like(own, mob, self.adv, own=True, wide_cap=DESC_CAP if DESC_FILE_RE.match(name) else DIALOG_CAP,
                            flow=bool(DESC_FILE_RE.match(name)))
        return "patch", own.replace(BRK, "\n")      # label: text of the pack as it is (line breaks kept)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rom", required=True)
    ap.add_argument("--apk-dir", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--pack", required=True, help="the language pack (translation/packs/mobile/dq5/fr-fr.json)")
    ap.add_argument("--export-origins", default="", help="writes the origin of each text (rom, patch, english) to this JSON file")
    a = ap.parse_args()

    apkdir, out = Path(a.apk_dir), Path(a.out)
    pack = apkdir / "split_UnityDataAssetPack.apk"
    if not pack.exists():
        sys.exit(f"Not found: {pack}")
    out.mkdir(parents=True, exist_ok=True)

    print(f"French patch of Dragon Quest V (mobile) v{PATCH_VERSION}")
    entries = read_pack(a.pack)
    print(f"  {len(entries)} texts in the language pack ({Path(a.pack).name})")
    print("Reading the asset pack of the game (a few moments) ...")
    zin = zipfile.ZipFile(pack)
    if PATCH_MARKER in zin.namelist() or OLD_PATCH_MARKER in zin.namelist():
        sys.exit("These APKs are ALREADY patched (they come from the phone after the patch was installed).\n"
                 "Use the ORIGINAL APKs of the Play Store: run step 1 again after reinstalling the original game,\n"
                 "or keep an original apks/ folder aside.")
    font_path = FONT_PATH
    font_bytes = zin.read(font_path) if font_path in zin.namelist() else None
    raw_text = Path(a.pack).read_bytes() + b"".join(zin.read(n_) for n_ in zin.namelist() if n_.endswith(".mpt"))
    print("Reading the ROM ...")
    T = Texts(nds_files(load_rom(a.rom)), font_bytes, raw_text)
    print(f"  {T.counts[0]} FR files, {T.counts[1]} EN files in the ROM")
    new_files, report, origins = {}, [], {}
    tot = dict(rom=0, patch=0, english=0)

    for info in zin.infolist():
        m = re.fullmatch(r"assets/msg/en/(b\d+\.mpt)", info.filename)
        if not m:
            continue
        name = m.group(1)
        mob = mpt_parse(zin.read(info))
        built, c = [], dict(rom=0, patch=0, english=0)
        org = origins.setdefault(name, {})
        for mid, mtxt, tail in mob["msgs"]:
            origin, ftxt = T.text(name, mid, mtxt.decode("utf-8", "replace"), entries.get(f"{name[:-4]}#{mid}"))
            if ftxt is None:
                built.append((mid, mtxt, tail))
            else:
                b_ = ftxt.encode("utf-8")
                # technical byte 0xFE at the start of some labels of the mobile: kept when the label is translated
                if KEEP_FE_PREFIX and mtxt[:1] == b"\xfe" and b_ != mtxt and b_[:1] != b"\xfe":
                    b_ = b"\xfe" + b_
                built.append((mid, b_, b""))
            c[origin] += 1; org[str(mid)] = origin
        data = mpt_build(mob, built)
        chk = mpt_parse(data)
        assert [i_ for i_, _, _ in chk["msgs"]] == [i_ for i_, _, _ in mob["msgs"]], f"different ids in {name}"
        new_files[info.filename] = data
        for k_ in tot:
            tot[k_] += c[k_]
        report.append(f"{name:14s} official={c['rom']:5d} translated={c['patch']:4d} english={c['english']:4d}")
    for p_ in T.problems:
        print("WARNING: " + p_)

    # font: non-breaking space
    if font_bytes is not None:
        fixed, ok = fix_font(T.font)
        if ok:
            new_files[font_path] = fixed
            print("Font: non-breaking space fixed" + (f"; Russian letters {' '.join(sorted(T.added))} added." if T.added else "."))
        else:
            print("WARNING: font not recognised, the non-breaking space fix is skipped.")

    print(f"\n{len([f for f in new_files if f.endswith('.mpt')])} text files built:")
    print(f"  {tot['rom']:6d} messages taken from the official French of the ROM")
    print(f"  {tot['patch']:6d} messages translated by the patch")
    print(f"  {tot['english']:6d} messages left in English")

    if a.export_origins:
        p_ = Path(a.export_origins); p_.parent.mkdir(parents=True, exist_ok=True)
        p_.write_text(json.dumps({"game": GAME_NAME, "origins": origins}, ensure_ascii=False), encoding="utf-8")

    dest = out / "split_UnityDataAssetPack.apk"
    print(f"\nWriting {dest} ...")
    with zipfile.ZipFile(dest, "w") as zout:
        for info in zin.infolist():
            if re.match(r"META-INF/.*\.(SF|RSA|DSA|EC)$|META-INF/MANIFEST\.MF$", info.filename, re.I):
                continue                                   # old signatures: signed again afterwards
            data = new_files.get(info.filename)
            if data is None:
                data = zin.read(info)
            zi = zipfile.ZipInfo(info.filename, info.date_time)
            zi.compress_type = info.compress_type
            zi.external_attr = info.external_attr
            zout.writestr(zi, data)
        zout.writestr(PATCH_MARKER, f"Unofficial French patch v{PATCH_VERSION}\n")
    # ALL the other APKs of the game are processed too (base.apk, split_config.<architecture>.apk, etc.)
    others = sorted(p for p in apkdir.glob("*.apk") if p.name != "split_UnityDataAssetPack.apk")
    if not any(p.name == "base.apk" for p in others):
        print(f"WARNING: base.apk not found in {apkdir}")
    for src in others:
        repl, notes = {}, []
        try:
            with zipfile.ZipFile(src) as zb:
                names = zb.namelist()
                if src.name == "base.apk" and METADATA_PATH in names:
                    newmeta, done = patch_metadata(zb.read(METADATA_PATH), LITERALS_FR)
                    if done:
                        repl[METADATA_PATH] = newmeta
                        notes.append("keyboard: " + ", ".join(f"{o} -> {n}" for o, n in done))
                    else:
                        notes.append("keyboard: no string replaced (different game version?)")
                for nm in names:
                    if ENGINE_LIB_RE.match(nm):
                        newlib, msgs = patch_engine(zb.read(nm))
                        if newlib != zb.read(nm):
                            repl[nm] = newlib
                        notes.extend(f"engine ({Path(nm).name}): {m}" for m in msgs)
        except Exception as e:
            repl = {}
            notes.append(f"skipped ({type(e).__name__}: {e})")
        if repl:
            rewrite_zip(src, out / src.name, repl)
        else:
            shutil.copyfile(src, out / src.name)
        for n_ in notes:
            print("  " + n_)
        print(f"  {'modified' if repl else 'copied'} {src.name}")
    (out / "build_report.txt").write_text("\n".join(report), encoding="utf-8")
    print(f"\nDone. Contents of {out.resolve()}: {', '.join(sorted(os.listdir(out)))}")

if __name__ == "__main__":
    main()
