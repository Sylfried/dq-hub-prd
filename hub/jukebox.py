"""The jukebox (#/jukebox): the music and sounds of a game, read from the player's own files; nothing is written.

DQ IV, V, VI (mobile): the AKB files of split_UnityDataAssetPack.apk (assets/sound/BGM%02d.akb, SE%04d.akb; the
format: ports/dq456/sound.py, whose decoder is copied here). An Ogg Vorbis sound goes to the page
as it is, an MS-ADPCM one as a WAV file decoded here; the page plays it with its loop, at the volume the game gives it
(the file's own volume x assets/sound/snd_vol.dat, as the port).

Kinds, as the port sorts the sounds: music (BGM with a loop, or longer than 30 s); jingles and fanfares (the other BGM,
and the victory fanfare SE 409); ambiences (BGM 60 and up, DQ V and VI: the sounds of places, noise rather than
music, MS-ADPCM at 22 kHz); sound effects (the other SE). The pieces' titles are hub texts (language packs, music.<platform>.<game>.<n>):
the official Japanese ones where an album's order was checked against the files (DQ IV: KICA-1471 disc 1, 1-34; DQ VI:
the Super Famicom album KICA-1468 disc 3, 1-23; DQ V: the overture), in the hub's other languages too.

Dragon Warrior (NES): the game's own sound engine (bank 1: InitMusicSFX $81A0, A = the music or sound effect number;
UpdateSound $8028, once a frame; its variables in $E6-$FF; numbers and names: the disassembly nmikstas/dragon-warrior-
disassembly) run on the port's CPU and APU (ports/dw/core), from the player's ROM. A piece's loop is
found where the engine comes back to a state it had (its data pointers, return addresses, note counters, tempo; compared
when the tempo makes a step), then moved back as long as the steps before are the same; a jingle ends where the game waits
for it (its first $FC, WaitForMusicEnd), a sound effect when the engine says it is over. The sound is rendered once
(WAV, 48 kHz) into data/cache/jukebox/nes/dq1/, as the game's files are never written.

Dragon Quest (Famicom): the same engine, the same numbers, in the Japanese program (32 KB at $8000: apu_play $F431, A = the
music or sound effect number; the frame's update is the IRQ handler, the vector's, run on the APU's frame interrupt: it reads
$4015 and returns with RTI; names of the community disassembly segaloco/dq1disasm), its sounds into data/cache/jukebox/famicom/dq1/.
Two of its pieces are in its CHR ROM, copied into the RAM before they play (cnrom_load: the title screen's code with its music at
$0340, the ending's music at $0400): the copies the program makes (_dq_copies) are made again before the piece they go with.
"""
import io, re, struct, threading, wave, zipfile

from translation import sources

from . import sound_contexts
from .library import ui_texts

GAMES = ("famicom/dq1", "nes/dq1", "mobile/dq4", "mobile/dq5", "mobile/dq6")
NES_GAMES = ("nes/dq1", "famicom/dq1")      # (the same port's: their own sound engine run)
NAME = re.compile(r"^(BGM|SE)(\d+)$")
DATA_START = 0xcc
JINGLE_MAX = 30.0                    # seconds: a BGM without a loop and not longer is a jingle (the port's JINGLE_DURATION_MAX)
FANFARES = {409}                     # SE played as a fanfare (the victory: the port's SFX_JINGLES)
AMBIENCE_FROM = 60                   # BGM numbers from which the files are the sounds of places
LOOP_END_TOLERANCE = 2048            # samples beyond the data a loop end may name (the rest of an ADPCM block: the port's)
ADAPT = (230, 230, 230, 230, 307, 409, 512, 614, 768, 614, 512, 409, 307, 230, 230, 230)
COEF = ((256, 0), (512, -256), (0, 0), (192, 64), (240, 0), (460, -208), (392, -232))
_INDEX = {}                          # (file, size, mtime) -> the tracks read from it


def _apk(key):
    if key not in GAMES:
        raise LookupError("no jukebox for " + key)
    if key == "nes/dq1":
        return sources.nes_rom()
    if key == "famicom/dq1":
        return sources.famicom_rom()
    return sources.DATA / "games" / key / "split_UnityDataAssetPack.apk"


def _header(d):
    """codec (2 MS-ADPCM, 5 Ogg Vorbis), channels, frequency, samples, loop start and end (samples; end 0: no loop),
    volume, ADPCM block size; None when it is not an AKB file."""
    if len(d) < DATA_START or d[:4] != b"AKB ":
        return None
    codec, channels, freq, n, start, end = struct.unpack_from("<BBHIII", d, 0x0c)
    volume = struct.unpack_from("<f", d, 0x20)[0]
    return dict(codec=codec, channels=channels, frequency=freq, samples=n, start=start, end=end,
                volume=volume if 0.0 < volume <= 2.0 else 1.0, block=struct.unpack_from("<H", d, 0xc2)[0] or 512)


def games():
    """The games the jukebox can play, with whether the player's files are there: [{key, platform, game, title,
    subtitle, released, ready}]."""
    cat = {f"{p['id']}/{g['id']}": g for p in sources.catalog()["platforms"] for g in p["games"]}
    return [{"key": k, "platform": k.split("/")[0], "game": k.split("/")[1], "title": cat[k]["title"], "subtitle": cat[k].get("subtitle", ""),
             "released": cat[k].get("released", ""), "ready": bool(_apk(k) and _apk(k).is_file())} for k in GAMES]


def tracks(platform, game, lang="en-us"):
    """The sounds of a game: {tracks: [{id, kind, n, rank, seconds, loop: [start, end] in seconds or None, gain, title, unused}]};
    kind: music, jingles, ambience, effects; title: DQ IV-VI's sounds named from where the game plays them, in the hub's
    language (hub/sound_contexts.py), else none (the hub's own texts name the others); unused: one the game never plays."""
    apk = _apk(f"{platform}/{game}")
    if f"{platform}/{game}" in NES_GAMES:
        return {"tracks": _ranked(_dw_tracks(apk, f"{platform}/{game}"))}
    st = apk.stat()
    stamp = (str(apk), st.st_size, st.st_mtime)
    if stamp not in _INDEX:
        out = []
        with sources.Zip(apk) as z:
            try:
                table = z.read("assets/sound/snd_vol.dat")
            except KeyError:
                table = b""
            own = lambda i: struct.unpack_from("<f", table, 4 * i)[0] if 4 * i + 4 <= len(table) else 1.0
            for name in sorted(z.namelist()):
                m = re.fullmatch(r"assets/sound/(BGM|SE)(\d+)\.akb", name)
                if not m:
                    continue
                with z.open(name) as f:
                    h = _header(f.read(DATA_START))
                if not h or h["codec"] not in (2, 5) or not h["frequency"]:
                    continue
                n, fr = int(m.group(2)), h["frequency"]
                seconds = h["samples"] / fr
                loops = 0 < h["end"] <= h["samples"] + LOOP_END_TOLERANCE and h["start"] < h["end"]
                if m.group(1) == "SE":
                    kind = "jingles" if n in FANFARES else "effects"
                else:
                    kind = "ambience" if n >= AMBIENCE_FROM else "music" if loops or seconds > JINGLE_MAX else "jingles"
                g = own(n)
                out.append({"id": f"{m.group(1)}{m.group(2)}", "kind": kind, "n": n, "seconds": round(seconds, 3),
                            "loop": [h["start"] / fr, min(h["end"], h["samples"]) / fr] if loops else None,
                            "gain": round(h["volume"] * (g if 0.0 < g <= 1.0 else 1.0), 4)})
        out.sort(key=lambda t: (t["id"][0] != "B", t["n"]))
        for old in [s for s in _INDEX if s[0] == stamp[0]]:       # (each game's kept: Bonus goes from one to another)
            del _INDEX[old]
        _INDEX[stamp] = out
    key, words, named, songs, jingles, unused = f"{platform}/{game}", ui_texts(lang), {}, {}, {}, ()
    if key in sound_contexts.GAMES:
        try:
            jingles, unused = sound_contexts.JINGLES[sound_contexts.GAMES[key]], sound_contexts.UNUSED[sound_contexts.GAMES[key]]
            named, songs = sound_contexts.titles(key, lang, words), sound_contexts.songs(key, lang, words)
        except (OSError, KeyError, ValueError, struct.error, zipfile.BadZipFile):
            pass                                            # (the sounds still play, by their number)
    out, same = [], {}
    for t in _INDEX[stamp]:                                  # (a sound the hub has no text of its own for: from where the game plays it; several alike: numbered)
        n, effect, never = t["n"], t["id"].startswith("SE"), t["id"] in unused
        if effect:
            title = named.get(n)
        elif n in jingles:
            title = words.get("music.j." + jingles[n])
        else:
            title = words.get("jb.at." + t["kind"], "").replace("{place}", songs[n]) if songs.get(n) else words.get("jb.sfx.story") if n in songs else ""
        if f"{'sfx' if effect else 'music'}.{key.replace('/', '.')}.{n}" not in words:
            if title:
                same.setdefault(title, []).append(n)
            elif named:
                title, never = words.get("jb.sfx.spare", ""), True
        out.append(dict(t, title=title or "", **({"unused": True} if never else {})))
    for t in out:
        at = same.get(t["title"], [])
        if t["title"] and len(at) > 1 and t["n"] in at:
            t["title"] += f" ({at.index(t['n']) + 1})"
    return {"tracks": _ranked(out)}


def _ranked(tracks):
    """Each with its rank among those of its kind (the game's own numbers skip many), those the game never plays after the others: the last rank to hear is how many there are."""
    tracks.sort(key=lambda t: bool(t.get("unused")))
    at = {}
    for t in tracks:
        at[t["kind"]] = t["rank"] = at.get(t["kind"], 0) + 1
    return tracks


def sound(platform, game, name):
    """(data, content type) of one sound: an Ogg Vorbis file as it is, an MS-ADPCM one as a WAV file."""
    if not NAME.match(name):
        raise LookupError(name)
    if f"{platform}/{game}" in NES_GAMES:
        return _dw_sound(_apk(f"{platform}/{game}"), name, f"{platform}/{game}"), "audio/wav"
    with sources.Zip(_apk(f"{platform}/{game}")) as z:
        d = z.read(f"assets/sound/{name}.akb")
    h = _header(d)
    if h is None:
        raise ValueError(name + " is not an AKB file")
    if h["codec"] == 5:
        return d[DATA_START:], "audio/ogg"
    if h["codec"] != 2:
        raise ValueError(f"{name}: codec {h['codec']} unknown")
    pcm = decode_msadpcm(d[DATA_START + 4:], h["channels"], h["block"])
    out = io.BytesIO()
    with wave.open(out, "wb") as w:
        w.setnchannels(h["channels"]); w.setsampwidth(2); w.setframerate(h["frequency"])
        w.writeframes(pcm.astype("<i2").tobytes())
    return out.getvalue(), "audio/wav"


def decode_msadpcm(d, channels, block):
    """Block-based MS-ADPCM (four bits per sample) -> int16 (n, channels); the blocks are independent (their header gives
    the state): all of them are decoded at once (the port's decode_msadpcm)."""
    import numpy as np
    num = len(d) // block
    if num == 0:
        return np.zeros((0, channels), np.int16)
    b = np.frombuffer(d[:num * block], np.uint8).reshape(num, block)
    ent = 7 * channels
    pred = [b[:, c].astype(np.int64) for c in range(channels)]
    # header: prediction indices (1 byte per channel), deltas (s16), sample 1 (s16), sample 2 (s16), each grouped by channel
    def s16(o):
        return (b[:, o].astype(np.int64) | (b[:, o + 1].astype(np.int64) << 8)).astype(np.int16).astype(np.int64)
    delta = [s16(channels + 2 * c) for c in range(channels)]
    s1 = [s16(channels + 2 * channels + 2 * c) for c in range(channels)]
    s2 = [s16(channels + 4 * channels + 2 * c) for c in range(channels)]
    k1 = np.array([k[0] for k in COEF], np.int64)
    k2 = np.array([k[1] for k in COEF], np.int64)
    c1 = [k1[np.minimum(pc, 6)] for pc in pred]
    c2 = [k2[np.minimum(pc, 6)] for pc in pred]
    raw = b[:, ent:]
    nibs = np.empty((num, raw.shape[1] * 2), np.int64)
    nibs[:, 0::2] = raw >> 4
    nibs[:, 1::2] = raw & 15
    per_channel = nibs.shape[1] // channels
    output = np.zeros((num, 2 + per_channel, channels), np.int64)
    adapt = np.array(ADAPT, np.int64)
    for c in range(channels):
        output[:, 0, c] = s2[c]
        output[:, 1, c] = s1[c]
        a, z, dl = s1[c].copy(), s2[c].copy(), delta[c].copy()
        nc = nibs[:, c::channels]                       # stereo: the nibbles alternate left (high-order) / right
        for i in range(per_channel):
            n = nc[:, i]
            sn = n - ((n & 8) << 1)
            t = a * c1[c] + z * c2[c]
            p = np.where(t < 0, -((-t) >> 8), t >> 8)   # integer division toward zero (Microsoft's reference code)
            p = np.clip(p + sn * dl, -32768, 32767)
            z, a = a, p
            dl = np.maximum(16, (adapt[n] * dl) >> 8)
            output[:, 2 + i, c] = p
    return output.reshape(-1, channels).astype(np.int16)


# --- Dragon Warrior (NES) ---
DW_MUSIC = range(0x01, 0x1B)            # MSC_INTRO ... MSC_LEVEL_UP
DW_SFX = range(0x80, 0x96)              # SFX_FFDAMAGE ... SFX_FIRE
DW_JINGLES = set(range(0x11, 0x18)) | {0x19, 0x1A}   # silver harp ... cursed, victory, level up: the game waits for their end
NES_FRAME = 29780.5                     # CPU cycles a frame
NES_FPS = 1789773.0 / NES_FRAME
DW_GAIN = 3.0                           # (the game's mixer peaks near 0.27)
DW_TAIL = 45                            # frames heard after a jingle or a sound effect ends (its notes fading)
DW_MAX = 9000                           # frames at most (the ending: 7 236)
DQ_PLAY = 0xF431                        # Dragon Quest: apu_play (its frame's update: the IRQ vector's handler)
_PLAYING = threading.Lock()


# cnrom_load's start: LDA ppu_nmi_entry_index, BNE (wait), LDA src+1, AND #$60 (the CHR bank), STA bank, LDA src+1, AND #$1F
DQ_LOAD = re.compile(rb"\xA5.\xD0\xFC\xA5(.)\x29\x60\x85.\xA5\1\x29\x1F\x85\1", re.S)
DQ_STEPS = re.compile(rb"(?:\xA9.\x85.|\x20..)+", re.S)    # LDA #value STA zero page, JSR: the arguments of a copy
DQ_SETS = re.compile(rb"(?:\xA9.\x85.)+", re.S)


def _dq_copies(prg, chr_rom):
    """{music number: [(RAM address, bytes)]}: the copies of Dragon Quest's program from its CHR ROM into its RAM (its calls of
    cnrom_load: source (the CHR bank in bits 5-6 of its high byte), destination and count in the zero page, set by the
    instructions before the call, or a routine it calls that only sets them) that go with a piece: the program plays it just
    after (LDA #number, JSR apu_play), or the code copied does."""
    m = DQ_LOAD.search(prg)
    if not m:
        return {}
    load, src = 0x8000 + m.start(), m.group(1)[0] - 1
    play = lambda n: bytes((0xA9, n, 0x20, DQ_PLAY & 0xFF, DQ_PLAY >> 8))
    call = bytes((0x20, load & 0xFF, load >> 8))
    out, at = {}, prg.find(call)
    while at >= 0:
        zp = {}
        for start in range(max(0, at - 48), at):             # (the longest run of such instructions that ends at the call)
            run = DQ_STEPS.fullmatch(prg, start, at)
            if run:
                break
        else:
            run = None
        i = run.start() if run else at
        while i < at:
            if prg[i] == 0xA9:
                zp[prg[i + 3]] = prg[i + 1]
                i += 4
            else:                                             # (a routine that only sets them: LDA #, STA zp ... RTS)
                t = (prg[i + 1] | prg[i + 2] << 8) - 0x8000
                sets = DQ_SETS.match(prg, t) if t >= 0 else None
                if sets and prg[sets.end():sets.end() + 1] == b"\x60":
                    for j in range(sets.start(), sets.end(), 4):
                        zp[prg[j + 3]] = prg[j + 1]
                i += 3
        if all(k in zp for k in range(src, src + 6)):
            source, dest, count = (zp[src] | zp[src + 1] << 8), zp[src + 2] | zp[src + 3] << 8, zp[src + 4] | zp[src + 5] << 8
            o = ((source >> 13) & 3) * 0x2000 + (source & 0x1FFF)
            data = bytes(chr_rom[o:o + count])
            if dest + count <= 0x800 and len(data) == count:
                for n in range(0x100):
                    if play(n) in prg[at + 3:at + 11] or play(n) in data:
                        out.setdefault(n, []).append((dest, data))
        at = prg.find(call, at + 1)
    return out


def _dw_run(prg, num, audio=False, chr_rom=b""):
    """Run the game's sound engine on `num`: (loop (first frame, end frame) or None, end frame or None, samples or None).
    `prg`: Dragon Warrior's 64 KB, or Dragon Quest's 32 KB (its CHR ROM: the pieces copied from it)."""
    from ports.dw.core.apu import APU
    from ports.dw.core.cpu import CPU
    japanese = len(prg) == 0x8000
    bank1, bank3 = (prg[:0x4000], prg[0x4000:]) if japanese else (prg[0x4000:0x8000], prg[0xC000:0x10000])
    ram, prg_ram, apu, box = bytearray(0x800), bytearray(0x2000), APU(), {}
    apu.quiet = not audio

    def read(a):
        if a == 0x4015:
            return 0x40                     # (Dragon Quest's update: run on the frame interrupt)
        return ram[a & 0x7FF] if a < 0x2000 else bank3[a - 0xC000] if a >= 0xC000 else bank1[a - 0x8000] if a >= 0x8000 else prg_ram[a - 0x6000] if a >= 0x6000 else 0

    def write(a, v):
        if a < 0x2000:
            ram[a & 0x7FF] = v
        elif 0x6000 <= a < 0x8000:
            prg_ram[a - 0x6000] = v
        elif 0x4000 <= a <= 0x4017:
            apu.write(a, v, cpu.cycles)
    cpu = CPU(read, write, ram)

    def back(c):                            # (the routine returned: to the cycle it ended at)
        box["end"] = c.cycles
        c.cycles = box["limit"]
        return True
    cpu.hooks = {0x0000: back}

    def call(address, a=0, interrupt=False):
        s = cpu.s
        if interrupt:                       # (RTI: the flags, then the return address $0000)
            ram[0x100 | s] = ram[0x100 | ((s - 1) & 0xFF)] = 0x00
            ram[0x100 | ((s - 2) & 0xFF)] = 0x24
            cpu.s = (s - 3) & 0xFF
        else:
            ram[0x100 | s] = ram[0x100 | ((s - 1) & 0xFF)] = 0xFF      # (return address $0000)
            cpu.s = (s - 2) & 0xFF
        cpu.pc, cpu.a = address, a
        box["limit"] = cpu.cycles + 100000
        cpu.run(box["limit"])
        if cpu.pc != 0:
            raise RuntimeError(f"Dragon Warrior's sound routine ${address:04X} did not return")
        cpu.cycles = box["end"]
    for a, v in ((0x4010, 0), (0x4017, 0), (0x4015, 0), (0x4015, 0x0F), (0x4001, 8), (0x4005, 8)):   # (ClearSoundRegs)
        write(a, v)
    ram[0xFB] = 0xFF                        # (its tempo)
    for dest, data in (_dq_copies(prg, chr_rom).get(num, ()) if japanese else ()):
        ram[dest:dest + len(data)] = data
    call(DQ_PLAY if japanese else 0x81A0, num)
    update = (prg[0x7FFE] | prg[0x7FFF] << 8) if japanese else 0x8028
    seen, ticks, cores, out = {}, [], [], []
    loop = end = None
    pointer = lambda lo: read(ram[lo] | (ram[lo + 1] << 8))
    for f in range(DW_MAX):
        cpu.cycles = max(cpu.cycles, int(f * NES_FRAME))
        step = ram[0xFC] + ram[0xFB] >= 256                            # (the tempo makes a step this frame)
        call(update, interrupt=japanese)
        if audio:
            out.append(apu.end_frame(int((f + 1) * NES_FRAME)))
        if num >= 0x80:
            if ram[0xFA] == 0:
                end = f
                break
            continue
        if num in DW_JINGLES and (pointer(0xE6) == 0xFC or pointer(0xEA) == 0xFC):
            end = f
            break
        if not step:
            continue
        core = bytes(ram[0xE6:0xEE]) + bytes(ram[0xF4:0xFC]) + bytes(ram[0xFD:0xFE])
        full = core + bytes(ram[0xEE:0xF4])
        ticks.append(f)
        cores.append(core)
        if full in seen:
            i1, i2 = seen[full], len(ticks) - 1
            while i1 > 0 and cores[i1 - 1] == cores[i2 - 1]:
                i1, i2 = i1 - 1, i2 - 1
            loop = (ticks[i1], ticks[i2])
            if loop[1] - loop[0] <= 2:      # (still: the piece is over)
                loop, end = None, loop[0]
            break
        seen[full] = len(ticks) - 1
    if not audio:
        return loop, end, None
    stop = loop[1] if loop else (end if end is not None else DW_MAX - 1) + 1
    for f in range(len(out), stop + (0 if loop else DW_TAIL)):          # (the notes fading after the end)
        out.append(apu.end_frame(int((f + 1) * NES_FRAME)))
    import numpy as np
    pcm = np.concatenate(out[:stop + (0 if loop else DW_TAIL)])
    return loop, end, np.clip(np.rint(pcm * DW_GAIN * 32767), -32768, 32767).astype("<i2")


def _dw_rom(path):
    from ports.dw import rom as ROM
    return ROM.load(path)


def _dw_tracks(path, key="nes/dq1"):
    def lengths():                                           # {number: (its loop's frames or None, its end's or None)}: each played by the console's own chip, two seconds in all
        rom = _dw_rom(path)
        return {n: _dw_run(rom.prg, n, chr_rom=rom.chr)[:2] for n in [*DW_MUSIC, *DW_SFX]}
    out = []
    for n, (loop, end) in sources.kept(f"jukebox/{key}/lengths", (sources.stamp(path), sources.code_mark("hub/jukebox.py", "ports/dw/core/*.py")), lengths).items():
        frames = loop[1] if loop else (end or 0) + DW_TAIL
        seconds = frames / NES_FPS
        if n >= 0x80:
            kind, k = "effects", n - 0x7F
        else:
            kind, k = ("music" if loop or seconds > JINGLE_MAX else "jingles"), n
        out.append({"id": f"{'SE' if n >= 0x80 else 'BGM'}{k:02d}", "kind": kind, "n": k, "seconds": round(seconds, 3),
                    "loop": [loop[0] / NES_FPS, loop[1] / NES_FPS] if loop else None, "gain": 1.0})
    return out


def _dw_sound(path, name, key="nes/dq1"):
    """A WAV file of one of Dragon Warrior's (Dragon Quest's) sounds, rendered once into data/cache/jukebox/<key>/."""
    rom = _dw_rom(path)
    m = NAME.match(name)
    num = int(m.group(2)) + (0x7F if m.group(1) == "SE" else 0)
    if num not in DW_MUSIC and num not in DW_SFX:
        raise LookupError(name)
    cache = sources.DATA / "cache" / "jukebox" / key / f"{rom.crc:08x}"
    f = cache / f"{name}.wav"
    with _PLAYING:                                           # (asked twice at once: played once)
        if not f.is_file():
            pcm = _dw_run(rom.prg, num, audio=True, chr_rom=rom.chr)[2]
            cache.mkdir(parents=True, exist_ok=True)
            out = io.BytesIO()
            with wave.open(out, "wb") as w:
                w.setnchannels(1); w.setsampwidth(2); w.setframerate(48000)
                w.writeframes(pcm.tobytes())
            tmp = f.with_suffix(".tmp")
            tmp.write_bytes(out.getvalue())
            tmp.replace(f)
    return f.read_bytes()
