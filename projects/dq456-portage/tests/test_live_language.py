"""One engine on the original files for every language: the language played changes while the game runs.

  1. without the game: what a patched language changes (language_files: the engine's assets, the literals, the title pictures' data pack, the fingerprint of the patched
     engine), and the engine's helpers on a fake memory: the text canvases' table and their wiping, the data pack's index found and repaired after a savestate of other
     files, the buffers followed after a savestate of another start, the texts of the menus MenuItem::SystemInit fills;
  2. with the game (DQ_ORIGINALS: the original APK files, DQ_PATCHED: the folder of a patched language, French; DQ_GAME): the real engine played in English, French,
     Japanese, then English again, its texts, its menus' texts and punctuation, its message font, and a savestate saved in Japanese loaded in English.

    python3 tests/test_live_language.py"""
import hashlib, os, struct, sys, tempfile, types, unittest, zipfile
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE)); sys.path.insert(0, HERE)
import _paths
from dq456_pc.core import engine as E, language_files as LF


def metadata(strings):
    """A global-metadata.dat holding these string literals only (header: magic, version, literal table offset and size, data offset and size)."""
    data = b''.join(x.encode() for x in strings); table = b''; at = 0
    for x in strings: table += struct.pack('<Ii', len(x.encode()), at); at += len(x.encode())
    head = struct.pack('<Ii4i', 0xFAB11BAF, 29, 24, len(table), 24 + len(table), len(data))
    return head + table + data


def apk(path, members):
    with zipfile.ZipFile(path, 'w') as z:
        for name, data in members.items(): z.writestr(name, data)


class Files(unittest.TestCase):
    def test_engine_assets(self):
        self.assertEqual(LF.engine_asset('assets/msg/en/b0001000.mpt'), 'msg/en/b0001000.mpt'); self.assertEqual(LF.engine_asset('assets/font/English.font'), 'font/English.font')
        for name in ('assets/bin/Data/datapack.unity3d', 'assets/dq4_patch_fr.txt', 'lib/arm64-v8a/x.so', 'assets/camera/a.cam'): self.assertIsNone(LF.engine_asset(name), name)

    def test_literals_and_french(self):
        self.assertEqual(LF.literals(metadata(['Shift', 'Delete', 'Enter'])), ['Shift', 'Delete', 'Enter']); self.assertEqual(LF.literals(b'not metadata'), [])
        self.assertTrue(LF.is_french(b'x@2la Slime')); self.assertTrue(LF.is_french(b"@2l'ornicryo")); self.assertFalse(LF.is_french(b'@2the slime')); self.assertFalse(LF.is_french(None))

    def test_read(self):
        """only what the patch changed is taken: the engine's members that differ, the changed literals, the data pack's CRC when the title pictures changed; the patched
        engine's code changes are known for its savestates."""
        t = tempfile.mkdtemp(prefix='live_files_'); orig, fr = os.path.join(t, 'en'), os.path.join(t, 'fr'); os.makedirs(orig); os.makedirs(fr)
        common = {'assets/msg/en/b0000000.mpt': b'same', 'assets/camera/a.cam': b'cam'}
        apk(os.path.join(orig, LF.PACK), dict(common, **{'assets/msg/en/b1002000.mpt': b'@2the slime', 'assets/English.font': b'font en', LF.DATAPACK: b'logo en'}))
        apk(os.path.join(fr, LF.PACK), dict(common, **{'assets/msg/en/b1002000.mpt': b'@2le gluant', 'assets/English.font': b'font fr', LF.DATAPACK: b'logo fr', 'assets/dq4_patch_fr.txt': b'x'}))
        for folder in (orig, fr): apk(os.path.join(folder, LF.CONFIG), {'lib/arm64-v8a/libx.so': b'lib'})
        apk(os.path.join(orig, LF.BASE), {LF.METADATA: metadata(['Shift', 'Delete', 'Yes'])}); apk(os.path.join(fr, LF.BASE), {LF.METADATA: metadata(['Maj.', 'Suppr.', 'Yes'])})
        changes = [(0x100, b'\x01', b'\x02')]
        with mock.patch.object(LF, 'code_changes', return_value=changes), mock.patch.dict(LF.KNOWN, clear=True):
            f = LF.LanguageFiles.read('fr-fr', orig, fr, library='lib/arm64-v8a/libx.so')
            self.assertEqual(LF.KNOWN, {(LF.GM.profile().key, 'fr-fr'): changes})
        self.assertEqual(f.assets, {'msg/en/b1002000.mpt': b'@2le gluant', 'English.font': b'font fr'}); self.assertTrue(f.french)
        self.assertEqual(f.literals, {'Shift': 'Maj.', 'Delete': 'Suppr.'}); self.assertEqual(f.code_bytes, changes); self.assertIsNotNone(f.datapack_crc)

    def test_patched_fingerprint(self):
        image = bytes(range(64)); changes = [(4, b'\x04\x05', b'\xaa\xbb')]
        self.assertEqual(LF.patched_fingerprint(image, changes), hashlib.sha256(image[:4] + b'\xaa\xbb' + image[6:]).hexdigest()[:16])


class FakeCore:
    """A flat memory from LIB_BASE (library, its data) and a heap: what the engine's helpers read and write."""
    LIB_BASE, SIZE = 0x10000000, 0x20000

    def __init__(self, exports=None):
        self.ram = bytearray(self.SIZE); self.exports = exports or {}; self.elf = types.SimpleNamespace(size=0x8000, img=bytes(0x8000), exports={})
    def mem(self, a, n): return bytes(self.ram[a - self.LIB_BASE:a - self.LIB_BASE + n])
    def mem_w(self, a, data): self.ram[a - self.LIB_BASE:a - self.LIB_BASE + len(data)] = data
    def export(self, name): return self.exports.get(name)
    def put(self, a, fmt, *v): self.mem_w(a, struct.pack(fmt, *v))


def engine(core):
    e = E.Engine.__new__(E.Engine); e.core = core; e.L = core.LIB_BASE; e.E = core.export; e.missing_hooks = []
    e.ui = E.Interface(); e.msg_visible = False
    return e


def adr(rd, at, target):
    imm = target - at; return 0x10000000 | ((imm & 3) << 29) | (((imm >> 2) & 0x7ffff) << 5) | rd


def adrp(rd, at, target):
    imm = (target >> 12) - (at >> 12); return 0x90000000 | ((imm & 3) << 29) | (((imm >> 2) & 0x7ffff) << 5) | rd


def add_imm(rd, rn, imm): return 0x91000000 | (imm << 10) | (rn << 5) | rd


class EngineParts(unittest.TestCase):
    def canvases(self, short):
        """A TextCanvasTransfer that finds its table with `adr` (DQ IV) or `adrp; add` (DQ V / VI), and two canvases registered."""
        c = FakeCore(); f = c.LIB_BASE + 0x1000; table = c.LIB_BASE + 0x6f60
        c.exports[E.CANVAS_TRANSFER] = f
        words = [0xa9be7bfd, 0xa9014ff4, 0x910003fd, 0xaa1f03f3]
        words += [adr(20, f + 16, table)] if short else [adrp(20, f + 16, table), add_imm(20, 20, table & 0xfff)]
        c.put(f, '<%dI' % len(words), *words)
        for i, (cv, buf, size) in enumerate(((0x7000, 0x9000, 64), (0x7100, 0x9100, 32))):
            c.put(table + 8 * i, '<Q', c.LIB_BASE + cv); c.put(c.LIB_BASE + cv + 0x10, '<QQ', c.LIB_BASE + buf, size); c.mem_w(c.LIB_BASE + buf, b'\x7f' * size)
        return c, engine(c)

    def test_canvases_wiped(self):
        for short in (True, False):
            c, e = self.canvases(short)
            self.assertEqual(e._canvases(), [c.LIB_BASE + 0x7000, c.LIB_BASE + 0x7100], short)
            e._canvas_wipe = True; e._wipe_canvases()
            self.assertEqual(c.mem(c.LIB_BASE + 0x9000, 64) + c.mem(c.LIB_BASE + 0x9100, 32), bytes(96)); self.assertFalse(e._canvas_wipe)
            self.assertEqual(struct.unpack('<i', c.mem(c.LIB_BASE + 0x7000 + 0x28, 4))[0], 1)                       # (the transfer asked, as TextCanvas::Clear(true))

    def test_no_canvas_table(self):
        c = FakeCore({E.CANVAS_TRANSFER: FakeCore.LIB_BASE + 0x1000}); e = engine(c)
        with mock.patch('builtins.print'): self.assertIsNone(e._canvases()); e._wipe_canvases()
        self.assertEqual(len(e.missing_hooks), 1)

    def pack(self):
        """ReadFileAlloc calling the pack's lookup, whose code reads the number of members and the table (`adrp x8; ldr w23, [x8, #n]`, `adrp x8; ldr x21, [x8, #t]`)."""
        c = FakeCore(); L = c.LIB_BASE; read, look, count, tab = L + 0x2000, L + 0x2100, L + 0x6668, L + 0x6670
        c.exports[E.READ_FILE] = read
        c.put(read, '<6I', 0xa9bd7bfd, 0xa90157f6, 0xa90253f4, 0x910003fd, 0xaa0103f3, 0x94000000 | ((look - read - 0x14) // 4))
        code = [0xa9bb7bfd, adrp(8, look + 4, count), 0xb9400117 | ((count & 0xfff) // 4) << 10, adrp(8, look + 12, tab), 0xf9400115 | ((tab & 0xfff) // 8) << 10, E.PACK_STEP]
        c.put(look, '<%dI' % len(code), *code)
        names = [b'english.font', b'msg/en/b0000000.mpt', b'patch.txt']; entries = L + 0x8000; strings = L + 0x8800
        c.put(count, '<i', len(names)); c.put(tab, '<Q', entries)
        for i, n in enumerate(names):
            c.mem_w(strings + 32 * i, n); c.put(entries + E.PACK_ENTRY * i, '<QIIHHQ', strings + 32 * i, 1000 + i, 10 + i, len(n), 40, 0)
        return c, engine(c), entries

    def test_pack_index(self):
        c, e, entries = self.pack()
        self.assertEqual(e._pack_index_places(), (c.LIB_BASE + 0x6668, c.LIB_BASE + 0x6670))
        e._pack_entries = e._read_pack_index()
        self.assertEqual(e._pack_entries, {b'english.font': (1000, 10, 40), b'msg/en/b0000000.mpt': (1001, 11, 40), b'patch.txt': (1002, 12, 40)})
        e._pack_entries = {b'english.font': (5000, 20, 52), b'msg/en/b0000000.mpt': (1001, 11, 40)}               # (the files played: another layout, no patch.txt)
        c.put(entries + 0x14, '<Q', 0xdead)                                                                         # (FileOpen's open file, from the savestate's session)
        e._repair_pack_index()
        self.assertEqual(struct.unpack('<IIHHQ', c.mem(entries + 8, 20)), (5000, 20, 12, 52, 0))
        self.assertEqual(struct.unpack('<II', c.mem(entries + E.PACK_ENTRY + 8, 8)), (1001, 11))
        self.assertEqual(struct.unpack('<II', c.mem(entries + 2 * E.PACK_ENTRY + 8, 8)), (1002, 12))               # (a member only the savestate's files had: as it was)

    def test_buffers_followed(self):
        c = FakeCore(); e = engine(c); L = c.LIB_BASE
        c.inp, c.outp, c.outf, c.strb, c.particles = L + 0x9000, L + 0x9100, L + 0x9200, L + 0x9300, [L + 0x9400]; e.buf1, e.buf2 = L + 0x9500, L + 0x9600
        c.elf = types.SimpleNamespace(size=0x8000)
        for i, p in enumerate((e.buf1, e.buf2, c.inp, c.outp, c.outf, c.strb, c.particles[0])): c.put(L + 0x7000 + 8 * i, '<Q', p)
        e._buffer_slots = e._find_buffer_slots(); self.assertEqual(len(e._buffer_slots), 7)
        for i in range(7): c.put(L + 0x7000 + 8 * i, '<Q', L + 0xa000 + 0x100 * i)                                   # (the savestate of another start: its buffers elsewhere)
        e._follow_buffers()
        self.assertEqual((e.buf1, e.buf2, c.inp, c.outp, c.outf, c.strb, c.particles), (L + 0xa000, L + 0xa100, L + 0xa200, L + 0xa300, L + 0xa400, L + 0xa500, [L + 0xa600]))

    def test_menu_texts(self):
        """the menus MenuItem::SystemInit fills once take the texts of the language played; a cell the interface does not have is not added."""
        e = engine(FakeCore()); e.files = None; e.engine_language = 0
        e._menu_text_cache = {(None, 0): {2: {(0, 0): 'はい', (1, 0): 'いいえ'}, 4: {(0, 1): 'どうぐ'}}}
        e.ui.win(2)['cells'].update({(0, 0): 'Oui', (1, 0): 'Non'}); e.ui.win(5)['cells'][(0, 0)] = 'autre'
        e._apply_menu_texts()
        self.assertEqual(e.ui.f[2]['cells'], {(0, 0): 'はい', (1, 0): 'いいえ'}); self.assertEqual(e.ui.f[5]['cells'], {(0, 0): 'autre'}); self.assertNotIn(4, e.ui.f)


ORIGINALS, PATCHED = os.environ.get('DQ_ORIGINALS') or os.environ.get('DQ_APK_EN', ''), os.environ.get('DQ_PATCHED') or os.environ.get('DQ_APK', '')          # (or the variables of the other tests)


@unittest.skipUnless(all(os.path.isfile(os.path.join(f, LF.PACK)) for f in (ORIGINALS, PATCHED)), 'with the game: DQ_ORIGINALS (or DQ_APK_EN), DQ_PATCHED (French, or DQ_APK), DQ_GAME')
class RealEngine(unittest.TestCase):
    def text(self, e, n):
        c = e.core; buf = c.scratch('test_text', 4096); c.mem_w(buf, bytes(64))
        c.call(c.export('_ZN7TextAPI11extractTextEPci' if LF.GM.profile().key == 'dq4' else '_ZN4ardq7TextAPI11extractTextEPci'), buf, n, label='extractText')
        return c.read_cstr(buf).decode('utf-8', 'replace')

    def test_languages_while_running(self):
        from dq456_pc.persistence import savestates as SS
        t = tempfile.mkdtemp(prefix='live_engine_'); fr = LF.LanguageFiles.read('fr-fr', ORIGINALS, PATCHED)
        e = E.Engine(ORIGINALS, t, t, 1, None); box = (1 << 24) | E.MSG_RETURN_TITLE
        yes = lambda: e.ui.f[2]['cells'][(0, 0)]; marks = lambda: ''.join(v.decode('utf-16-le') for v in e._read_punctuation().values())
        def font():                                                                                           # (the message font read, as the engine keeps it)
            p = struct.unpack('<Q', e.core.mem(e.core.call(e.E(E.GET_FONT), 0), 8))[0]
            return hashlib.sha256(bytes(e.core.mem(p, e.core.heap_blocks[p]))).hexdigest()
        self.assertIsNotNone(e.language_places(), e.missing_hooks)
        english = self.text(e, box); self.assertTrue(english.startswith('Returning'), english); self.assertEqual(yes(), 'Yes'); english_font = font()
        for _ in range(10): e.step(0, 0)
        e.set_language(fr, 1); self.assertTrue(self.text(e, box).startswith('Retour'), self.text(e, box)); self.assertEqual(yes(), 'Oui'); self.assertTrue(e.french_texts)
        french_font = font(); self.assertNotEqual(french_font, english_font)                                  # (the patch's font, its accented letters)
        for _ in range(10): e.step(0, 0)
        e.set_language(None, 0); self.assertNotIn(font(), (english_font, french_font)); japanese = self.text(e, box); self.assertNotEqual(japanese[:1], 'R'); self.assertEqual(yes(), 'はい'); self.assertIn('？', marks()); self.assertFalse(e.french_texts)
        for _ in range(10): e.step(0, 0)
        state = SS.snapshot(e)
        e.set_language(None, 1); self.assertEqual(self.text(e, box), english); self.assertEqual(yes(), 'Yes'); self.assertNotIn('？', marks()); self.assertEqual(font(), english_font)
        SS.apply(e, state)                                                                                    # (saved in Japanese, loaded in English)
        self.assertEqual(self.text(e, box), english); self.assertEqual(yes(), 'Yes'); self.assertNotIn('？', marks()); self.assertEqual(font(), english_font)
        before = e.frames
        for _ in range(20): e.step(0, 0)
        self.assertEqual(e.frames, before + 20); self.assertEqual(e.missing_hooks, [])


if __name__ == '__main__':
    unittest.main()
