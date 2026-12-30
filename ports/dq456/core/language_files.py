"""The game in a language other than those of its original files, with ONE engine for every language.

The engine always runs on the original APK files (their library, their data pack): the languages of the published game (English, Japanese, Korean, Chinese) as they
are; another language (French...) from the APK files its patch made (the hub's, or a folder of patched files), of which only what the patch changed is taken, here:
  - assets: the data pack's files the engine reads (`ReadFileAlloc`: the messages `msg/en/b<NNNNNNN>.mpt`, the message font `English.font`), given to the engine in
    place of the original ones when it asks for them (Engine.set_language): the game asks a text by its number, the language played answers;
  - code: the bytes of the engine library the patch changed (DQ IV: the articles before the letters of a group of monsters, the accented capitals), written into the
    running engine and taken out again (Engine.set_language);
  - literals: the string literals of the game's code the patch changed (the name keyboard's labels: Shift -> Maj.), for the port's own drawing of that keyboard;
  - titles: the title screen's pictures (`m8901`: the logo and its subtitle; `taptostart`), read once into the cache from the files of the language played.
So a language can change while the game runs, and a savestate or an adventure log is the same in every language (Engine.lib_prints: the savestates of the earlier
engines, the patched library's, load too)."""
import hashlib
import io
import os
import struct
import zipfile

import numpy as np

from ports.dq456 import games as GM
from ports.dq456.core.emu_core import Elf

PACK = 'split_UnityDataAssetPack.apk'
CONFIG = 'split_config.arm64_v8a.apk'
BASE = 'base.apk'
DATAPACK = 'assets/bin/Data/datapack.unity3d'
METADATA = 'assets/bin/Data/Managed/Metadata/global-metadata.dat'
NAMES_MSG = 'msg/en/b1002000.mpt'             # monster names with their articles ("@2" = definite article): "le", "la", "l'" in French
TITLE_TEXTURES = ('m8901', 'taptostart')      # the title screen's pictures a translation changes (the logo's subtitle, "Tap to Start")


def engine_asset(name):
    """The path the engine asks for a member of the data pack (`ReadFileAlloc`: without `assets/`), or None for a member it does not read (Unity's files, the patch's marker)."""
    if not name.startswith('assets/') or name.startswith('assets/bin/'): return None
    rel = name[len('assets/'):]
    return rel if rel.startswith('msg/') or rel.endswith('.font') else None


def _infos(path):
    with zipfile.ZipFile(path) as z: return {i.filename: (i.CRC, i.file_size) for i in z.infolist()}


def code_changes(original_lib, patched_lib):
    """[(address in the library's image, original bytes, patched bytes)]: the runs of bytes the patch changed in the engine library (its loaded image, by virtual address)."""
    a, b = np.frombuffer(bytes(Elf(original_lib).img), np.uint8), np.frombuffer(bytes(Elf(patched_lib).img), np.uint8)
    if a.shape != b.shape: raise ValueError('the patched library has another size')
    idx = np.flatnonzero(a != b); out = []
    for i in idx.tolist():
        if out and i <= out[-1][1] + 4: out[-1][1] = i
        else: out.append([i, i])
    return [(s, bytes(a[s:e + 1]), bytes(b[s:e + 1])) for s, e in out]


def literals(data):
    """The string literals of an IL2CPP global-metadata.dat, in their order; [] when it is not one."""
    if len(data) < 24 or struct.unpack_from('<I', data, 0)[0] != 0xFAB11BAF: return []
    lit_off, lit_size, dat_off, dat_size = struct.unpack_from('<4i', data, 8)
    out = []
    for i in range(lit_size // 8):
        ln, idx = struct.unpack_from('<Ii', data, lit_off + 8 * i)
        out.append(data[dat_off + idx:dat_off + idx + ln].decode('utf-8', 'replace') if 0 <= idx and idx + ln <= dat_size else '')
    return out


def is_french(names_mpt):
    """The monster names (b1002000.mpt) are French: the first definite article ("@2") is "le", "la" or "l'"."""
    i = names_mpt.find(b'@2') if names_mpt else -1
    return i >= 0 and (names_mpt[i + 2:i + 5] in (b'le ', b'la ') or names_mpt[i + 2:i + 4] == b"l'")


KNOWN = {}                                    # {(game, language): code changes} of the languages read in this session (Engine.lib_prints: the savestates of the patched engines)


class LanguageFiles:
    """What a patched language changes in the original files (see the module). `code`: the language; `original`, `folder`: the APK folders (original, patched)."""

    def __init__(self, code, original, folder, assets, code_bytes, literal_map, datapack_crc):
        self.code, self.original, self.folder = code, original, folder
        self.assets = assets                    # {path the engine asks: bytes}
        self.code_bytes = code_bytes            # [(address, original bytes, patched bytes)]
        self.literals = literal_map             # {original literal: patched literal}
        self.datapack_crc = datapack_crc        # (the patch changed the title pictures)
        self.french = is_french(assets.get(NAMES_MSG))

    @classmethod
    def read(cls, code, original, folder, library=None):
        """The changes of the patched files of `folder` against the original files of `original` (a second or so: the data pack's index, the changed members, the
        library, the metadata)."""
        library = library or GM.profile().library
        a, b = _infos(os.path.join(original, PACK)), _infos(os.path.join(folder, PACK))
        assets = {}
        with zipfile.ZipFile(os.path.join(folder, PACK)) as z:
            for name, info in b.items():
                rel = engine_asset(name)
                if rel and a.get(name) != info: assets[rel] = z.read(name)
        with zipfile.ZipFile(os.path.join(original, CONFIG)) as zo, zipfile.ZipFile(os.path.join(folder, CONFIG)) as zp:
            changes = code_changes(zo.read(library), zp.read(library))
        with zipfile.ZipFile(os.path.join(original, BASE)) as zo, zipfile.ZipFile(os.path.join(folder, BASE)) as zp:
            lo, lp = literals(zo.read(METADATA)), literals(zp.read(METADATA))
        literal_map = {x: y for x, y in zip(lo, lp) if x != y} if len(lo) == len(lp) else {}
        crc = b.get(DATAPACK, (0, 0))
        if changes: KNOWN[(GM.profile().key, code)] = changes
        return cls(code, original, folder, assets, changes, literal_map, '%08x-%d' % crc if crc != a.get(DATAPACK) else None)

    def title_pictures(self, cache, log=print):
        """{name: PNG file} of the title pictures of its data pack (TITLE_TEXTURES), read once into the cache (title_pictures)."""
        return title_pictures(os.path.join(self.folder if self.datapack_crc else self.original, PACK), cache, log)


def title_pictures(apk, cache, log=print):
    """{name: PNG file} of TITLE_TEXTURES in the data pack of the APK file `apk` (its datapack.unity3d), read once into `cache`/titles/<the data pack's CRC and size>/
    (UnityPy: a few seconds the first time); {} when they cannot be read. The title screen takes them from the files of the language played: the cache may hold another
    language's."""
    try:
        with zipfile.ZipFile(apk) as z: info = z.getinfo(DATAPACK)
    except (OSError, KeyError, zipfile.BadZipFile) as ex:
        log('Title pictures unavailable: %r' % (ex,)); return {}
    folder = os.path.join(cache, 'titles', '%08x-%d' % (info.CRC, info.file_size))
    files = {n: os.path.join(folder, n + '.png') for n in TITLE_TEXTURES}
    if not all(os.path.isfile(p) for p in files.values()):
        try:
            import UnityPy
            log('Reading the title pictures (once)...')
            with zipfile.ZipFile(apk) as z: env = UnityPy.load(z.read(DATAPACK))
            os.makedirs(folder, exist_ok=True)
            for o in env.objects:
                if o.type.name != 'Texture2D': continue
                t = o.read()
                if t.m_Name in files and not os.path.isfile(files[t.m_Name]):
                    t.image.convert('RGBA').save(files[t.m_Name] + '.tmp', 'PNG'); os.replace(files[t.m_Name] + '.tmp', files[t.m_Name])
        except Exception as ex:
            log('Title pictures unavailable: %r' % (ex,)); return {}
    return {n: p for n, p in files.items() if os.path.isfile(p)}


def title_screen(folder, language, pics, cache, log=print):
    """The title pictures `pics` ({name: PNG file}, title_pictures) with the language's title screen (hub/titles.py `shown`: the one made in the hub's Studio, in the folder `folder`, else the
    language's own), written in `cache`/titles/studio, and where its parts then are on the phone's screen (450 x 800): {'taptostart', 'copyright': [left, top, right, bottom],
    'subtitle': (the logo's piece that holds it, where that piece is drawn)}. `pics` as they are when the game's own is shown."""
    try:
        from pathlib import Path
        from hub import titles as HT
        game = GM.profile().key; n = int(game[2:]); made = HT.shown('mobile/' + game, language, Path(folder) if folder else None); out, places = {}, {}
        for part, name in (('tap', 'taptostart'), ('rights', 'copyright')):
            if part in made: out[name] = made[part]['png']; places[name] = made[part]['box']
        if 'subtitle' in made and 'm8901' in pics:
            piece = HT.around(made['subtitle']['box']); buf = io.BytesIO()
            with open(pics['m8901'], 'rb') as f: HT.logo(n, made['subtitle'], piece, f.read()).save(buf, 'PNG', compress_level=1)
            out['m8901'] = buf.getvalue(); places['subtitle'] = (HT.cell(n), piece)
        own = os.path.join(cache, 'titles', 'studio'); os.makedirs(own, exist_ok=True)
        for name, png in out.items():
            with open(os.path.join(own, name + '.png'), 'wb') as f: f.write(png)
        return {**pics, **{name: os.path.join(own, name + '.png') for name in out}}, places
    except Exception as ex:
        log("The language's title screen is not shown: %r" % (ex,)); return pics, {}


def patched_fingerprint(image, changes):
    """The fingerprint (savestates.lib_fingerprint) of a library image with these changes applied: the engine an earlier version of the port ran on the patched files."""
    img = bytearray(image)
    for at, _orig, new in changes: img[at:at + len(new)] = new
    return hashlib.sha256(bytes(img)).hexdigest()[:16]
