"""The hub's jukebox (hub/jukebox.py): the sounds of a game read from its files, sorted as the port sorts them, sent to
the page as they are (Ogg Vorbis) or decoded (MS-ADPCM). Made-up AKB files in a made-up APK: no game content."""
import io, json, struct, tempfile, unittest, wave, zipfile
from pathlib import Path
from unittest import mock

from hub import jukebox
from translation import sources

try:
    import numpy                                                    # noqa: F401
except ImportError:
    numpy = None


def akb(codec, channels, freq, samples, start=0, end=0, volume=1.0, payload=b"", block=0):
    h = bytearray(jukebox.DATA_START)
    h[0:4] = b"AKB "
    struct.pack_into("<BBHIII", h, 0x0c, codec, channels, freq, samples, start, end)
    struct.pack_into("<f", h, 0x20, volume)
    struct.pack_into("<H", h, 0xc2, block)
    return bytes(h) + payload


# one mono MS-ADPCM block of 512 bytes: predictor 0, delta 16, both first samples 1000, then nibbles 0 (the same sample)
BLOCK = bytes([0]) + struct.pack("<hhh", 16, 1000, 1000) + bytes(512 - 7)
ADPCM_SAMPLES = 2 + (512 - 7) * 2


class Jukebox(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        folder = Path(tmp.name) / "games" / "mobile" / "dq4"
        folder.mkdir(parents=True)
        vol = [1.0] * 410
        vol[2] = 0.5
        with zipfile.ZipFile(folder / "split_UnityDataAssetPack.apk", "w") as z:
            z.writestr("assets/sound/snd_vol.dat", struct.pack("<410f", *vol))
            z.writestr("assets/sound/BGM01.akb", akb(5, 2, 44100, 44100 * 100, volume=0.8, payload=b"OggS-overture"))
            z.writestr("assets/sound/BGM02.akb", akb(5, 2, 44100, 44100 * 60, 44100 * 3, 44100 * 57, 0.9, b"OggS"))
            z.writestr("assets/sound/BGM06.akb", akb(5, 2, 44100, 44100 * 10, payload=b"OggS"))
            z.writestr("assets/sound/BGM60.akb", akb(2, 1, 22050, ADPCM_SAMPLES, 0, ADPCM_SAMPLES, 0.4, bytes(4) + BLOCK, 512))
            z.writestr("assets/sound/SE0300.akb", akb(2, 1, 22050, ADPCM_SAMPLES, payload=bytes(4) + BLOCK, block=512))
            z.writestr("assets/sound/SE0409.akb", akb(2, 1, 22050, ADPCM_SAMPLES, payload=bytes(4) + BLOCK, block=512))
        patch = mock.patch.object(sources, "DATA", Path(tmp.name))
        patch.start()
        self.addCleanup(patch.stop)
        jukebox._INDEX.clear()

    def test_the_sounds_sorted_as_the_port_sorts_them(self):
        got = {x["id"]: x for x in jukebox.tracks("mobile", "dq4")["tracks"]}
        self.assertEqual({k: v["kind"] for k, v in got.items()},
                         {"BGM01": "music", "BGM02": "music", "BGM06": "jingles", "BGM60": "ambience", "SE0300": "effects", "SE0409": "jingles"})
        self.assertIsNone(got["BGM01"]["loop"], "longer than 30 s without a loop: music, played once")
        self.assertEqual(got["BGM02"]["loop"], [3.0, 57.0])
        self.assertAlmostEqual(got["BGM02"]["gain"], 0.45, 4, "the file's volume x snd_vol.dat")

    def test_the_titles_in_every_language_of_the_hub(self):
        packs = {f.stem: json.loads(f.read_text("utf-8"))["texts"] for f in (sources.ROOT / "translation" / "packs" / "hub" / "ui").glob("*.json")}
        titles = [k for k in packs["en-us"] if k.startswith(("music.", "sfx."))]
        self.assertIn("music.mobile.dq4.1", titles)
        for code, texts in packs.items():
            self.assertEqual([k for k in titles if not texts.get(k)], [], code)
        self.assertEqual(packs["ja-jp"]["music.mobile.dq4.1"], "序曲", "the official title")

    def test_ogg_as_it_is_adpcm_decoded(self):
        data, ctype = jukebox.sound("mobile", "dq4", "BGM01")
        self.assertEqual((data, ctype), (b"OggS-overture", "audio/ogg"))
        if numpy is None:
            self.skipTest("numpy")
        data, ctype = jukebox.sound("mobile", "dq4", "SE0300")
        self.assertEqual(ctype, "audio/wav")
        with wave.open(io.BytesIO(data)) as w:
            self.assertEqual((w.getnchannels(), w.getframerate(), w.getnframes()), (1, 22050, ADPCM_SAMPLES))
            self.assertEqual(set(struct.unpack(f"<{ADPCM_SAMPLES}h", w.readframes(ADPCM_SAMPLES))), {1000})

    def test_only_its_own_games_and_names(self):
        for args in (("mobile", "dq1", "BGM01"), ("mobile", "dq4", "../x"), ("mobile", "dq4", "BGM99")):
            with self.assertRaises((LookupError, KeyError)):
                jukebox.sound(*args)
        self.assertEqual([g["ready"] for g in jukebox.games()], [False, False, True, False, False])

    def test_dragon_quest_pieces_copied_from_its_chr_rom(self):
        """Dragon Quest's copies from its CHR ROM into its RAM before a piece plays (jukebox._dq_copies), in a made-up
        program: cnrom_load's start, a routine that sets the destination, a call followed by the piece played."""
        prg = bytearray(0x8000)
        load = bytes.fromhex("a504d0fca53d29608543a53d291f853d")               # (src in $3C-$3D)
        prg[0x70FA:0x70FA + len(load)] = load                                   # cnrom_load at $F0FA
        prg[0x4A2E:0x4A37] = bytes.fromhex("a900853ea904853f60")                # dest $0400, then RTS
        call = bytes.fromhex("a9bc853ca95a853d202eca") + bytes.fromhex("a9038540a9008541") + bytes.fromhex("20faf0a9102031f4")
        prg[0x7192:0x7192 + len(call)] = call                                   # bank 2, $1ABC: 3 bytes to $0400; piece $10
        chr_rom = bytearray(0x8000)
        chr_rom[0x4000 + 0x1ABC:0x4000 + 0x1ABF] = b"\xff\x82\xfb"
        self.assertEqual(jukebox._dq_copies(bytes(prg), bytes(chr_rom)), {0x10: [(0x400, b"\xff\x82\xfb")]})



def excel(rows, size):
    return struct.pack("<5I", 1, len(rows), size, 0, 0) + b"".join(r.ljust(size, b"\0") for r in rows)


def mpt(msgs):
    return sources.patch(5)["mpt_build"]({"tbl": 32, "h2": 0, "h3": 0, "h6": 0}, [(mid, text.encode("utf-8"), b"") for mid, text in msgs])


class SoundContexts(unittest.TestCase):
    """DQ IV-VI's sound effects named from where the game plays them (hub/sound_contexts.py): made-up tables, messages
    and a script in a made-up DQ V APK."""
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        folder = Path(tmp.name) / "games" / "mobile" / "dq5"
        folder.mkdir(parents=True)
        anim = [bytes(24), struct.pack("<I3H", 0xfff, 1, 71, 700), struct.pack("<I3H", 0xfff, 0, 2, 701),      # (DQ V: 0, the monster above)
                struct.pack("<I3H", 0xfff, 2, 71, 700), struct.pack("<I3H", 0xfff, 0, 3, 702)]
        effects = [struct.pack("<IHHHH", 0xfff, 1, 0, 0, 511), struct.pack("<IHHHH", 0xfff, 305, 0, 0, 414),
                   struct.pack("<IHHHH", 0xfff, 366, 0, 0, 452), struct.pack("<IHHHH", 0xfff, 306, 0, 0, 415)]
        items = [bytes(32) + bytes([1 if i == 5 else 2]) for i in range(8)]                 # item 5 a weapon, item 6 an armour
        action = lambda message, effect: struct.pack("<I", message).ljust(0x1e, b"\0") + struct.pack("<H", effect)
        actions = [b"", action(801010, 1), action(801012, 0), action(801014, 0)]
        script = bytearray(0x60)                                    # a block: its name, + 0x14 the header's size, + 0x24
        script[0:8] = b"execute\0"                                 # the commands, the offsets' table, its commands
        struct.pack_into("<I", script, 0x14, 0x40)
        struct.pack_into("<5I", script, 0x24, 1, 0, 0, 4, 8)
        struct.pack_into("<IHHI", script, 0x40, 0, 208, 0, 1101)   # cmd_set_se 1101
        with zipfile.ZipFile(folder / "split_UnityDataAssetPack.apk", "w") as z:
            z.writestr("assets/leveldata/dq5ds_monster_anim.dat", excel(anim, 24))
            z.writestr("assets/leveldata/dq5ds_effect_param.dat", excel(effects, 24))
            z.writestr("assets/leveldata/dq5ds_action.dat", excel(actions, 64))
            z.writestr("assets/leveldata/dq5ds_item_list.dat", excel(items, 44))
            z.writestr("assets/script/test.bin", bytes(script))
            z.writestr("assets/msg/en/b1002000.mpt", mpt([(0, "@0N@2the @3a @4slime@5the @6some @7slimes@8N@"), (1, "@0N@2the @3a @4boring ;bug@5@8N@")]))
            z.writestr("assets/msg/en/b1003000.mpt", mpt([(0, "@4Frizz@"), (1, "@4Frizzle@")]))
            z.writestr("assets/msg/en/b1000000.mpt", mpt([(4, "@0N@2the @3a @4copper ;sword@5@8N@"), (5, "@0N@2the @3a @4chain ;mail@5@8N@")]))
            z.writestr("assets/msg/en/b0801000.mpt", mpt([(12, "@a@b%0%a020010 calls for backup!\n@c0@")]))
            z.writestr("assets/msg/ja/b1002000.mpt", mpt([(0, "@1スラ;イム@")]))
        patch = mock.patch.object(sources, "DATA", Path(tmp.name))
        patch.start()
        self.addCleanup(patch.stop)
        from hub import sound_contexts
        self.S = sound_contexts
        self.S._CACHE.clear()
        self.words = json.loads((sources.ROOT / "translation" / "packs" / "hub" / "ui" / "en-us.json").read_text("utf-8"))["texts"]

    def test_where_each_sound_plays(self):
        got, messages = self.S.contexts("mobile/dq5")
        self.assertEqual(got[700], [("monster", 1, 71), ("monster", 2, 71)])
        self.assertEqual(got[701], [("monster", 1, 2)], "0: the monster of the row above")
        self.assertEqual((got[511], got[414], got[452]), ([("action", 1)], [("weapon", 5)], [("bare",)]))
        self.assertNotIn(415, got, "300 + an armour: not a weapon's effect")
        self.assertEqual(got[1101], [("event", "test")])
        self.assertEqual(messages[3], 801014)

    def test_titles_with_the_games_own_names(self):
        en = self.S.titles("mobile/dq5", "en-us", self.words)
        self.assertEqual({k: en[k] for k in (700, 701, 702, 511, 414, 452)},
                         {700: "Slime, Boring bug: Attack", 701: "Slime: Frizzle", 702: "Boring bug: Call for Backup",
                          511: "Frizz", 414: "Copper sword: Strike", 452: "Bare-Handed Strike"},
                         "DQ V: a monster or a weapon named as the game names the one before it (b1002000, b1000000)")
        self.assertNotIn(1101, en, "an event: a hub text names it, or nothing")
        ja = self.S.titles("mobile/dq5", "ja-jp", self.words)
        self.assertEqual(ja[701], "スライム: Frizzle", "the game's Japanese name; English where it has none")

if __name__ == "__main__":
    unittest.main()
