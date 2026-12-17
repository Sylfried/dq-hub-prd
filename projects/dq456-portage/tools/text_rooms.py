"""Writes data/cache/<game>/<version>/ui_text_rooms.json (the cache of the game, paths.py; game: DQ_GAME): for each menu text the engine
puts in a window by its fixed number, the window and cell that show it and the room the text has there (the translation workshop of the
hub draws each label at that size and marks what overflows).

Read from the game itself, nothing copied: the engine (libdqNcore.so) sets a window's text by its number with MenuItem::SetItemParamExtactId
(menu item, cell id, cell number, text number), or with MenuItem::ExtractTextUTF16 / TextAPI::extractText then MenuItem::SetItemParam;
MenuItem::SystemInit gives each menu item (gMI_*) its window type (Make_* of ui_layout.json). A text number is a kind (bits 24-27) and an
index: MsgVar::extract_var turns the kind into the first number of its message file (its jump table), and a message file (assets/msg/en/bXXXXXXX.mpt)
numbers its texts from the number in its header (offset 8): the key "bXXXXXXX#N" of the translation is N = number - that first number. The
room is that of the cell's text node in the window's layout (ui_menu.Window): from its anchor point to the edges of the button plate that
holds it, else of the smallest frame or plate that holds it; the plate's height gives the lines.

Not covered: texts whose number the engine computes (names of items, spells, monsters... : lists), and cells set by a code the scan does not
follow (a number read from a table). Needs ui_layout.json (tools/ui_il2cpp/generate_ui.py) and capstone.
Usage: python tools/text_rooms.py [apk_folder [cache_folder]]"""
import json, os, re, struct, sys, zipfile
import capstone
from capstone.arm64 import ARM64_OP_IMM, ARM64_OP_MEM, ARM64_OP_REG

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..'))
sys.path.insert(0, ROOT)
GEN = 1                       # (a file of an older version is written again: tools/launch_game.bat)


class Elf:
    """The parts of an ARM64 shared library the scan reads: symbols, relocations, the PLT, the code."""
    def __init__(self, data):
        self.b = b = data
        phoff, shoff = struct.unpack_from('<QQ', b, 0x20)
        phsize, phnum, shsize, shnum, shstr = struct.unpack_from('<HHHHH', b, 0x36)
        self.loads = []
        for i in range(phnum):
            typ, _, off, vaddr, _, filesz = struct.unpack_from('<IIQQQQ', b, phoff + i * phsize)
            if typ == 1: self.loads.append((vaddr, off, filesz))
        secs = [struct.unpack_from('<IIQQQQIIQQ', b, shoff + i * shsize) for i in range(shnum)]
        names = secs[shstr][4]
        self.sec = {b[names + s[0]:b.index(b'\0', names + s[0])].decode(): s for s in secs}
        dynstr = self.sec['.dynstr'][4]
        _, _, _, _, off, size, *_ = self.sec['.dynsym']
        self.syms = []
        for o in range(off, off + size, 24):
            nm, info, _, _, value, sz = struct.unpack_from('<IBBHQQ', b, o)
            self.syms.append((b[dynstr + nm:b.index(b'\0', dynstr + nm)].decode('latin1'), info & 0xf, value, sz))
        self.got = {}
        for rel in ('.rela.plt', '.rela.dyn'):
            if rel not in self.sec: continue
            _, _, _, _, off, size, *_ = self.sec[rel]
            for o in range(off, off + size, 24):
                r_off, r_info = struct.unpack_from('<QQ', b, o)
                if r_info >> 32: self.got[r_off] = self.syms[r_info >> 32][0]
        self.funcs = {v: (n, s) for n, t, v, s in self.syms if v and t == 2}
        self.data = {v: n for n, t, v, s in self.syms if v and t != 2}
        self.by_name = {n: v for n, t, v, s in self.syms if v}
        self.plt = {}                                   # PLT entry -> name: the library calls its own exported functions through it
        _, _, _, pb, poff, psize, *_ = self.sec['.plt']
        for o in range(0, psize - 8, 4):
            w0, w1 = struct.unpack_from('<2I', b, poff + o)
            if (w0 & 0x9f00001f) == 0x90000010 and (w1 & 0xffc003ff) == 0xf9400211:
                imm = (((w0 >> 5) & 0x7ffff) << 2) | ((w0 >> 29) & 3)
                if imm & 0x100000: imm -= 0x200000
                slot = ((pb + o) & ~0xfff) + (imm << 12) + ((w1 >> 10) & 0xfff) * 8
                if slot in self.got: self.plt[pb + o] = self.got[slot]

    def read(self, a, n):
        for vaddr, off, size in self.loads:
            if vaddr <= a < vaddr + size: return self.b[off + a - vaddr:off + a - vaddr + n]
        return b''

    def callee(self, a):
        return self.plt.get(a) or (self.funcs[a][0] if a in self.funcs else None)


def item_name(sym):
    """gMI_BattleRoot from its mangled name (DQ V / VI: in the ardq namespace)."""
    m = re.match(r'_ZN(?:4ardq)?(\d+)(gMI_\w+)', sym or '')
    return m.group(2)[:int(m.group(1))] if m else sym


def scan(elf):
    """{'calls': [{fn, item, cell, number}], 'types': {menu item: window type}, 'passes': [(function, menu item)]}: one pass over every
    exported function, the registers followed instruction by instruction (constants, GOT entries, stack buffers)."""
    ns = '4ardq' if any(n.startswith('_ZN4ardq8MenuItem') for n in elf.by_name) else ''
    name = lambda cls, rest: '_ZN%s%d%s%s' % (ns, len(cls), cls, rest)
    SET, EXT = name('MenuItem', '20SetItemParamExtactIdEssibPFvPtE'), name('MenuItem', '16ExtractTextUTF16EPtib')
    PARAM = (name('MenuItem', '12SetItemParamEssPKt'), name('MenuItem', '12SetItemParamEssPKc'))
    TX = name('TextAPI', '11extractTextEPci')
    md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_ARM); md.detail = True
    _, _, _, tb, toff, tsize, *_ = elf.sec['.text']
    code = elf.b[toff:toff + tsize]
    out = {'calls': [], 'types': {}, 'passes': []}
    def reg(ins, op):
        n = ins.reg_name(op.reg); return 'x' + n[1:] if n[0] in 'wx' and n[1:].isdigit() else n
    for a in sorted(elf.funcs):
        fn, size = elf.funcs[a]
        if not size or not tb <= a < tb + tsize: continue
        st, ext, last = {}, {}, None
        for ins in md.disasm(code[a - tb:a - tb + size], a):
            ops, m = ins.operands, ins.mnemonic
            if m in ('mov', 'movz') and len(ops) == 2:
                d = reg(ins, ops[0])
                if ops[1].type == ARM64_OP_IMM: st[d] = ('c', ops[1].imm & 0xffffffff)
                elif ops[1].type == ARM64_OP_REG:
                    s = reg(ins, ops[1]); st[d] = ('c', 0) if s in ('xzr', 'wzr') else ('sp', 0) if s == 'sp' else st.get(s)
            elif m == 'movk' and len(ops) == 2:
                d = reg(ins, ops[0]); v = st.get(d); sh = ops[1].shift.value if ops[1].shift.type else 0
                st[d] = ('c', (v[1] & ~(0xffff << sh) | (ops[1].imm << sh)) & 0xffffffff) if v and v[0] == 'c' else None
            elif m in ('orr', 'and', 'eor') and len(ops) == 3 and ops[1].type == ARM64_OP_REG:     # (a kind and an index joined: orr w3, w20, #1)
                v = ('c', 0) if ins.reg_name(ops[1].reg) in ('wzr', 'xzr') else st.get(reg(ins, ops[1]))
                w = ('c', ops[2].imm & 0xffffffff) if ops[2].type == ARM64_OP_IMM else st.get(reg(ins, ops[2])) if ops[2].type == ARM64_OP_REG and not ops[2].shift.type else None
                f = {'orr': lambda x, y: x | y, 'and': lambda x, y: x & y, 'eor': lambda x, y: x ^ y}[m]
                st[reg(ins, ops[0])] = ('c', f(v[1], w[1]) & 0xffffffff) if v and w and v[0] == w[0] == 'c' else None
            elif m == 'adrp': st[reg(ins, ops[0])] = ('p', ops[1].imm)
            elif m == 'adr': v = ops[1].imm; st[reg(ins, ops[0])] = ('o', elf.data[v]) if v in elf.data else None
            elif m == 'ldr' and len(ops) == 2 and ops[1].type == ARM64_OP_MEM:
                b = st.get('x' + ins.reg_name(ops[1].mem.base)[1:])
                st[reg(ins, ops[0])] = ('o', elf.got[b[1] + ops[1].mem.disp]) if b and b[0] == 'p' and b[1] + ops[1].mem.disp in elf.got else None
            elif m in ('add', 'sub') and len(ops) == 3 and ops[2].type == ARM64_OP_REG and not ops[2].shift.type and not ops[2].ext:
                v, w = st.get(reg(ins, ops[1])), st.get(reg(ins, ops[2]))
                st[reg(ins, ops[0])] = ('c', (v[1] + (w[1] if m == 'add' else -w[1])) & 0xffffffff) if v and w and v[0] == w[0] == 'c' else None
            elif m in ('add', 'sub') and len(ops) == 3 and ops[2].type == ARM64_OP_IMM:
                d, s = reg(ins, ops[0]), reg(ins, ops[1]); v = ('sp', 0) if s == 'sp' else st.get(s)
                imm = (ops[2].imm << (ops[2].shift.value if ops[2].shift.type else 0)) * (1 if m == 'add' else -1)
                if v and v[0] == 'sp': st[d] = ('sp', v[1] + imm)
                elif v and v[0] == 'c': st[d] = ('c', (v[1] + imm) & 0xffffffff)
                elif v and v[0] == 'p' and imm > 0: st[d] = ('o', elf.data[v[1] + imm]) if v[1] + imm in elf.data else None
                else: st[d] = None
            elif m == 'strh' and len(ops) == 2 and ops[1].type == ARM64_OP_MEM and ops[1].mem.disp == 0x60:       # MenuItem::SystemInit: the item's window type
                b = st.get('x' + ins.reg_name(ops[1].mem.base)[1:])
                v = ('c', 0) if ins.reg_name(ops[0].reg) == 'wzr' else st.get(reg(ins, ops[0]))
                if b and b[0] == 'o' and v and v[0] == 'c': out['types'][item_name(b[1])] = v[1]
            elif m in ('bl', 'b') and ops and ops[0].type == ARM64_OP_IMM:
                t = elf.callee(ops[0].imm); g = st.get
                if t == SET: out['calls'].append([fn, g('x0'), g('x1'), g('x2'), g('x3')])
                elif t in (EXT, TX): ext[str(g('x0'))] = last = g('x1')
                elif t in PARAM: out['calls'].append([fn, g('x0'), g('x1'), g('x2'), ext.get(str(g('x3'))) if g('x3') else last])
                if t and g('x0') and g('x0')[0] == 'o' and item_name(g('x0')[1]).startswith('gMI_'): out['passes'].append((t, item_name(g('x0')[1])))
                if m == 'bl':
                    for r in range(19): st.pop('x%d' % r, None)
            elif ops and ops[0].type == ARM64_OP_REG and not m.startswith(('st', 'cmp', 'tst', 'cb', 'tb', 'b.', 'ret', 'br', 'blr', 'ccmp', 'fcmp')):
                st[reg(ins, ops[0])] = None
                if m == 'ldp' and len(ops) > 1 and ops[1].type == ARM64_OP_REG: st[reg(ins, ops[1])] = None
    out['extract'] = elf.by_name.get(TX)
    return out


def number_bases(elf, extract):
    """{kind: first message number} from MsgVar::extract_var's jump table, reached from TextAPI::extractText (a branch with the kind and
    the index): each case adds a constant to the index before looking the message up."""
    md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_ARM); md.detail = True
    ins = list(md.disasm(elf.read(extract, 16), extract))
    fn = next(i.operands[0].imm for i in ins if i.mnemonic == 'b')
    head = list(md.disasm(elf.read(fn, 0x80), fn))
    n = next(i.operands[1].imm for i in head if i.mnemonic == 'cmp' and i.op_str.startswith('w8')) + 1
    tbl, base = [i.operands[1].imm for i in head if i.mnemonic == 'adr'][:2]
    idx = next(i.reg_name(i.operands[0].reg) for i in head if i.mnemonic == 'mov' and i.op_str.endswith(', w2'))
    out, table = {}, elf.read(tbl, n)
    for k in range(n):
        a, st = base + table[k] * 4, {idx: 0}
        for _ in range(40):
            i = next(md.disasm(elf.read(a, 4), a)); o = i.operands; m = i.mnemonic
            if m == 'add' and len(o) == 3 and o[2].type == ARM64_OP_IMM and o[1].type == ARM64_OP_REG:
                v = st.get(i.reg_name(o[1].reg)); st[i.reg_name(o[0].reg)] = None if v is None else v + (o[2].imm << (o[2].shift.value if o[2].shift.type else 0))
            elif m == 'mov' and len(o) == 2: st[i.reg_name(o[0].reg)] = st.get(i.reg_name(o[1].reg)) if o[1].type == ARM64_OP_REG else None
            elif m == 'b': a = o[0].imm; continue
            elif m in ('bl', 'ret', 'br', 'cbz', 'cbnz', 'tbz', 'tbnz') or m.startswith('b.'):
                if isinstance(st.get('w2'), int) and k + 1 != 3: out[k + 1] = st['w2']      # (kind 3: a macro, not a message)
                break
            a += 4
    return out


def first_numbers(apks):
    """{'bXXXXXXX': number of its first text} from the header of each English message file."""
    out = {}
    for f in sorted(os.listdir(apks)):
        if not f.endswith('.apk'): continue
        with zipfile.ZipFile(os.path.join(apks, f)) as z:
            for nm in z.namelist():
                m = re.search(r'/msg/en/(b\d{7})\.mpt$', nm)
                if m:
                    with z.open(nm) as h: out[m.group(1)] = struct.unpack('<I', h.read(12)[8:12])[0]
    return out


def text_key(number, bases, firsts):
    """The translation key ("bXXXXXXX#N") of a text number of the engine, or None: its kind (bits 24-27, 0 as 1: a message number) gives
    the first number of its kind (number_bases), its file is that number's thousand, N its distance from the file's first text."""
    kind, index = (number >> 24) & 0xf or 1, number & 0xffffff
    if kind not in bases: return None
    n = bases[kind] + index; f = 'b%07d' % (n // 1000 * 1000)
    return '%s#%d' % (f, n - firsts[f]) if f in firsts else None


class Rooms:
    """The room of a window's cell, in the menus' font pixels (SE-GARRIR, at the cell's character size): from the text's anchor point to
    the edges of the button plate that holds it (part 7, as ui_menu.Render._plate_x), else of the smallest frame or plate that holds it."""
    def __init__(self, cache):
        import pyglet
        pyglet.options['shadow_window'] = False
        from dq456_pc.menus import ui_menu as U
        self.U = U
        self.ml = U.PageLayout(os.path.join(cache, 'ui_layout.json'), os.path.join(cache, 'ui_frameData.bin'))
        g = os.path.join(cache, 'ui_garrir.json')
        self.font = json.load(open(g, encoding='utf-8')) if os.path.exists(g) else None
        self.win = {}

    def __call__(self, typ, cell):
        U = self.U
        if str(typ) not in self.ml.types: return None
        win = self.win.get(typ) or self.win.setdefault(typ, U.Window(self.ml, typ))
        p = win.params.get(tuple(cell))
        if not p or 'custom' in p: return None
        _, ib = win._ib(p)
        node = win.N.get((ib or {}).get('go'))
        if not ib or ib.get('k') != 'text' or not node or node['text'] is None: return None
        tx = node['text']; xa = node['pos'][0]; za = node['pos'][2] - self.ml.hdr['lang']['dy']
        u = tx['characterSize'] * 0.1; col = tx['anchor'] % 3
        boxes = []
        for o in win.N.values():
            if o is node or not o['vtx'] or not o['mats']: continue
            xs = [o['pos'][0] + v[0] for v in o['vtx']]; zs = [o['pos'][2] + v[1] for v in o['vtx']]
            if min(xs) <= xa <= max(xs) and min(zs) <= za <= max(zs):
                plate = o['mats'][0].get('part') == 7 and o['buttonId'] is not None
                boxes.append((not plate, (max(xs) - min(xs)) * (max(zs) - min(zs)), min(xs), max(xs), min(zs), max(zs)))
        if not boxes: return None
        cell_only, _, x0, x1, z0, z1 = min(boxes)
        w = {0: x1 - xa, 1: 2 * min(xa - x0, x1 - xa), 2: xa - x0}[col]
        if w <= 0: return None
        r = {'kind': 'cell' if cell_only else 'button', 'width': round(w / u, 1), 'height': round((z1 - z0) / u, 1)}
        if self.font and not cell_only:          # lines that fit in the plate: the first one's full height, then a line step each
            step = self.font['lineSpacing'] * tx['lineSpacing']; full = self.font['ascent'] - self.font['descent']
            r['lines'] = max(1, int((r['height'] - full) // step) + 1)
        return r


def main():
    from dq456_pc import paths as CH, games as GM
    apks = sys.argv[1] if len(sys.argv) > 1 else CH.FOLDERS.code_apk()
    cache = sys.argv[2] if len(sys.argv) > 2 else CH.FOLDERS.cache
    profile = GM.profile()
    with zipfile.ZipFile(os.path.join(apks, 'split_config.arm64_v8a.apk')) as z: elf = Elf(z.read(profile.library))
    found = scan(elf)
    bases, firsts, rooms = number_bases(elf, found['extract']), first_numbers(apks), Rooms(cache)
    callers = {}
    for f, item in found['passes']: callers.setdefault(f, set()).add(item)
    texts = {}
    for fn, item, cell_id, cell_no, number in found['calls']:
        if not (number and number[0] == 'c' and cell_id and cell_id[0] == 'c' and cell_no and cell_no[0] == 'c'): continue
        key = text_key(number[1], bases, firsts)
        if not key: continue
        for it in ([item_name(item[1])] if item and item[0] == 'o' else sorted(callers.get(fn, ()))):
            typ = found['types'].get(it)
            if typ is None: continue
            place = {'window': rooms.ml.types.get(str(typ), {}).get('name', '').replace('Make_', '').split('(')[0], 'type': typ, 'cell': [cell_id[1], cell_no[1]]}
            place.update(rooms(typ, place['cell']) or {})
            if place not in texts.setdefault(key, []): texts[key].append(place)
    out = os.path.join(cache, 'ui_text_rooms.json')
    with open(out, 'w', encoding='utf-8') as f: json.dump({'gen': GEN, 'texts': texts}, f, indent=0)
    print('%s: %d texts' % (out, len(texts)))


if __name__ == '__main__':
    main()
