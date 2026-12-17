"""The patched ROM (dw_pc/patched_rom.py): its 6502 code, the title screen's data and letters (no game needed); with the game
(DW_ROM set), built with the port's French: every dialog, name and window read back from it is what the port shows, the rest of
the game as it was, and the port's emulation core (no translation hook) plays it as the port plays its translation: the same
pictures from a new quest to the king's speech, then dialogs with an enemy's article, a name joined at its hyphen, an item; the
last battle's letters (CHR bank 4) shown with their accents."""

import os
import sys
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from dw_pc import patched_rom, texts, translation  # noqa: E402


class CodeTest(unittest.TestCase):
    def test_link(self):
        code = (patched_rom.Code("x").imm(0xC9, "value").rel(0xF0, "end").abs(0x20, "routine").label("end").op(0x60))
        self.assertEqual(code.size, 8)
        self.assertEqual(code.link(0x9000, {"value": 0x12, "routine": 0xFF54}),
                         bytes((0xC9, 0x12, 0xF0, 0x03, 0x20, 0x54, 0xFF, 0x60)))

    def test_routines_fit(self):
        fixed, bank1 = patched_rom._routines()
        room = sum(end - start for start, end in patched_rom.FIXED_FREE)
        self.assertLessEqual(sum(c.size for c in fixed.values()), room)
        for code in list(fixed.values()) + list(bank1.values()):
            code.link(0x8000, {"first_of_5": 19, "pool_size": 10, "articles": 0x9000, "pool": 0x9100, "build_names": 0xFF54})

    def test_title_data(self):
        """The title's name table written as IntroGFXTbl reads it: repeats for runs, never a lone $F7 or $FC, $FC at the end."""
        table = bytearray(b"\x5f" * 1024)
        table[10:15] = b"\x24\xf7\xfc\x25\x26"
        stream = patched_rom._run_length(table)
        out, i = bytearray(), 0
        while stream[i] != 0xFC:
            if stream[i] == 0xF7:
                out += bytes((stream[i + 2],)) * stream[i + 1]
                i += 3
            else:
                out.append(stream[i])
                i += 1
        self.assertEqual((bytes(out), i), (bytes(table), len(stream) - 1))

    def test_tiles(self):
        pixels = np.arange(64, dtype=np.uint8).reshape(8, 8) & 3
        chr_rom = patched_rom.tile_bytes(pixels) * 2
        self.assertTrue((patched_rom.tile_pixels(chr_rom, 1) == pixels).all())

    def test_accented_capital(self):
        """A capital of the title font (8 rows) keeps its top and bottom rows, under its accent."""
        e = np.zeros((8, 8), dtype=np.uint8)
        for r, row in enumerate(("13333332", "1122...2", "1122.2..", "113333..", "1122.2..", "1122....", "11331112", ".2222222")):
            e[r] = [0 if c == "." else int(c) for c in row]
        tile = patched_rom._accented_capital(e, "É")
        self.assertTrue(tile[:2].any())
        self.assertTrue((tile[2] == e[0]).all() and (tile[7] == e[7]).all())
        self.assertTrue(any((tile[r] == e[3]).all() for r in range(2, 8)))     # (the E's middle bar kept)


@unittest.skipUnless(os.environ.get("DW_ROM"), "DW_ROM not set")
class GameTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from dw_pc import rom
        cls.english = rom.load(os.environ["DW_ROM"])
        data = Path(os.environ["DW_ROM"]).read_bytes()
        if data[:2] == b"PK":
            data = patched_rom.read_rom(os.environ["DW_ROM"])[0]
        cls.found = translation.read("fr-fr")
        cls.patcher = patched_rom.Patcher(data, cls.found)
        cls.data = cls.patcher.build()
        cls.header, cls.prg, cls.chr = patched_rom.parse(cls.data)
        cls.banks = [cls.prg[i * 0x4000:(i + 1) * 0x4000] for i in range(8)]

    def word(self, bank, address):
        o = address - (0xC000 if bank == 7 else 0x8000)
        return self.banks[bank][o] | (self.banks[bank][o + 1] << 8)

    def read(self, bank, address, end_bytes=(0xFC, 0xFF)):
        o, out = address - 0x8000, bytearray()
        while self.banks[bank][o] not in end_bytes:
            out.append(self.banks[bank][o])
            o += 1
        return bytes(out)

    def test_layout(self):
        self.assertEqual((self.header[4], self.header[5], len(self.prg), len(self.chr)), (8, 4, 0x20000, 0x8000))
        self.assertEqual(self.banks[3], self.banks[7])
        for bank in (0, 1, 2, 4, 5, 6):                         # (the game's reset routine and vectors in every switched bank)
            self.assertEqual(self.banks[bank][patched_rom.TAIL:], self.english.prg[patched_rom.TAIL:0x4000], bank)

    def test_dialogs(self):
        p = self.patcher
        for key, item in p.items.items():
            if item.kind != "dialog":
                continue
            block, entry = int(key[7:9]), int(key[10:12])
            bank = 4 if block < p.first_of_5 else 5
            at = self.word(bank, 0x8000 + 2 * block)
            for _ in range(entry):
                at += len(self.read(bank, at)) + 1
            self.assertEqual(self.read(bank, at), p.dialog_bytes(key), key)
        self.assertEqual(p.dialog_bytes("dialog.15.02")[0], patched_rom.ART_CAPITAL)   # ({a_enemy} at a sentence's start)

    def test_names(self):
        p = self.patcher
        for n, pattern in ((1, "spell.{:02}"), (2, "item.{:02}.1"), (3, "item.{:02}.2"), (7, "enemy.{:02}.1"), (8, "enemy.{:02}.2")):
            at = self.word(1, patched_rom.DESC_TABLES + 2 * n)
            i = 0
            while pattern.format(i) in p.items:
                name = self.read(6, at, (0xFF,))
                self.assertEqual(name, p.text_bytes(pattern.format(i)))
                at += len(name) + 1
                i += 1

    def test_windows_as_the_port_makes_them(self):
        from dw_pc.core import nes
        machine = nes.NES(self.english)
        tr = translation.Translation(machine, self.english.crc)
        tr.apply("fr-fr")
        port = bytes(machine.mapper.prg_banks[1])
        built, _ = translation.window_data(self.english.prg, tr.items, tr.text_bytes)
        sizes = {start: len(data) for start, data in built if data}
        for i in range(translation.WINDOW_COUNT):
            old = self.english.prg[0x4000 + translation.WINDOW_POINTERS - 0x8000 + 2 * i:][:2]
            size = sizes[old[0] | (old[1] << 8)]
            at_port = port[translation.WINDOW_POINTERS - 0x8000 + 2 * i] | (port[translation.WINDOW_POINTERS - 0x8000 + 2 * i + 1] << 8)
            at_rom = self.word(1, translation.WINDOW_POINTERS + 2 * i)
            self.assertEqual(self.banks[1][at_rom - 0x8000:][:size], port[at_port - 0x8000:][:size], i)

    def test_the_rest_unchanged(self):
        """Outside what the patch changes, the game's bytes as they were."""
        p, prg = self.patcher, self.english.prg
        self.assertEqual(self.banks[2], prg[0x8000:0xC000])
        changed = {0: [(0xBDCA, patched_rom.TITLE_END), (patched_rom.BOSS_CHR_AT, patched_rom.BOSS_CHR_AT + 6)],
                   3: [(a, b) for a, b in patched_rom.FIXED_FREE]}
        spans = [(start, start + size) for name, (bank, start, size) in p.places.items() if bank == 1]
        spans += [(a, a + len(b)) for a, b in patched_rom.EXPECTED.items()] + [(at, at + 1) for at in translation.SCROLL_TEXT_LIMIT]
        spans += [(patched_rom.DESC_TABLES, patched_rom.DESC_TABLES + 18), (translation.WINDOW_POINTERS, translation.WINDOW_POINTERS + 68),
                  (patched_rom.CREDITS_PTR, patched_rom.CREDITS)]
        original = bytes(prg[0x4000:0x8000])
        for n in patched_rom.NAME_TABLES:                        # (the old names, windows, credits: unused bytes now)
            start = original[patched_rom.DESC_TABLES - 0x8000 + 2 * n] | (original[patched_rom.DESC_TABLES - 0x8000 + 2 * n + 1] << 8)
            spans.append((start, start + sum(len(d) + 1 for d in texts._table(prg, n))))
        _, (first, last) = translation.window_data(prg, p.items, p.text_bytes)
        spans += [(first, last), (patched_rom.CREDITS, texts.CREDITS_END), patched_rom.FREE]
        changed[1] = spans
        for bank in (0, 1, 3):
            mine = np.frombuffer(self.banks[bank], np.uint8).copy()
            theirs = np.frombuffer(prg[bank * 0x4000:(bank + 1) * 0x4000], np.uint8).copy()
            base = 0xC000 if bank == 3 else 0x8000
            for a, b in changed.get(bank, []):
                mine[a - base:b - base] = theirs[a - base:b - base] = 0
            self.assertTrue((mine == theirs).all(), bank)
        tiles = {256 + t for t in translation.LETTERS.values()} | set(patched_rom.TITLE_EXTRA)
        for t in range(len(self.english.chr) // 16):
            if t not in tiles:
                self.assertEqual(self.chr[t * 16:(t + 1) * 16], self.english.chr[t * 16:(t + 1) * 16], t)
        boss = patched_rom.BOSS_CHR * 256                       # (the last battle's: bank 0, with the accented letters of bank 1)
        for t in range(256):
            source = 256 + t if t in translation.LETTERS.values() else t
            chr_rom = self.chr if t in translation.LETTERS.values() else self.english.chr
            self.assertEqual(self.chr[(boss + t) * 16:(boss + t + 1) * 16], chr_rom[source * 16:(source + 1) * 16], t)

    def test_played_as_the_port_plays_its_translation(self):
        """A new quest, the name entry, the king's speech: the same pictures, the port's translation on the game and the
        patched ROM in the port's core without the translation; then dialogs from the main loop."""
        import tempfile
        from dw_pc import game, rom, script
        from dw_pc.core import nes
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "patched.nes"
            path.write_bytes(self.data)
            machines = [nes.NES(self.english), nes.NES(rom.load(path))]
        tr = translation.Translation(machines[0], self.english.crc)
        self.assertTrue(tr.apply("fr-fr"))
        free, waits = [0, 0], [0, 0]
        for i, m in enumerate(machines):
            game.install_idle_skip(m)
            game.install_text_speed(m, lambda: "fast")          # (a letter a frame: none read while A is held)
            script.chain(m, CHECK_INPUTS, lambda cpu, i=i: free.__setitem__(i, free[i] + 1) or False)

            def waiting(cpu, i=i, m=m):
                waits[i] += 1
                m.ram[0x4F] = 0                                  # (FrameCounter: the arrow blinks the same in both)
                return False
            script.chain(m, DO_WAIT, waiting, bank=1)
            script.chain(m, RESUME_GAME_PLAY, waiting)

        def background(m):
            return m.ppu.colours(m.ppu.background_view())

        def still(m):
            """The picture once it no longer changes (the port gives the letters faster than the ROM's reads: a frame apart)."""
            last, same = background(m), 0
            while same < 12 and m.frame < 30000:
                m.run_frame()
                now = background(m)
                same = same + 1 if (now == last).all() else 0
                last = now
            return last

        def press(button, after):
            for m in machines:
                m.buttons = button
                for _ in range(4):
                    m.run_frame()
                m.buttons = 0
                for _ in range(after):
                    m.run_frame()
            a, b = (still(m) for m in machines)
            if not (a == b).all() and os.environ.get("DW_SHOTS"):
                from PIL import Image
                Image.fromarray(np.concatenate([a, b], axis=1)).save(os.environ["DW_SHOTS"])
            self.assertTrue((a == b).all())

        for m in machines:
            for _ in range(900):
                m.run_frame()
        for button, after in [(nes.START, 70), (nes.A, 70), (nes.A, 70)] + [(nes.A, 10)] * 3 + [(nes.DOWN, 10)] * 5 \
                + [(nes.RIGHT, 10), (nes.A, 10)] + [(nes.RIGHT, 10)] * 6 + [(nes.A, 70), (nes.A, 40)]:
            press(button, after)
        while not all(free):                                     # (the king's speech, page after page)
            press(nes.A, 30)
            self.assertLess(machines[0].frame, 20000)
        # dialogs shown from the main loop: an enemy with its article, an enemy joined at its hyphen, an item
        states = [m.state() for m in machines]
        for key, enemy, item in (("dialog.15.02", 3, 1), ("dialog.15.02", 4, 1), ("dialog.01.00", 14, 1), ("dialog.14.00", 0, 9)):
            pictures = []
            for i, m in enumerate(machines):
                m.set_state(states[i])
                m.ram[0xE0], m.ram[0xA3] = enemy, item
                block, entry = int(key[7:9]), int(key[10:12])
                routine = script.Routine().window(script.WND_DIALOG).dialog(((block - 1) << 4) | entry).call(RESUME_GAME_PLAY)
                hooked = [routine.jump(CHECK_INPUTS)]

                def inject(cpu, m=m, hooked=hooked):
                    return hooked.pop().run(m) if hooked else False
                script.chain(m, CHECK_INPUTS, inject, first=True)
                waits[i], seen, shots = 0, 0, []
                for _ in range(600):
                    m.run_frame()
                    if waits[i] != seen:
                        seen += 1
                        for _ in range(8):
                            m.run_frame()
                        shots.append(background(m))
                        m.buttons = nes.A
                        for _ in range(4):
                            m.run_frame()
                        m.buttons = 0
                pictures.append(shots)
            self.assertTrue(pictures[0], key)
            self.assertEqual(len(pictures[0]), len(pictures[1]), key)
            for a, b in zip(*pictures):
                self.assertTrue((a == b).all(), (key, enemy))
        # the last battle (the Dragonlord's second form): its own CHR bank, with the accented letters
        m = machines[1]
        m.set_state(states[1])
        fight = [script.Routine().load_a(EN_DRAGONLORD2).jump(INIT_FIGHT)]
        script.chain(m, CHECK_INPUTS, lambda cpu: fight.pop().run(m) if fight else False, first=True)
        for _ in range(400):
            m.run_frame()
        self.assertEqual(m.mapper.chr_slots, [patched_rom.BOSS_CHR] * 2)


CHECK_INPUTS = 0xCA9F                    # GameEngineLoop's CheckInputs: the hero waits for the player
DO_WAIT = 0xBA5E                         # DoWait (bank 1), no button held: a dialog waits for one
RESUME_GAME_PLAY = 0xCFD9
INIT_FIGHT, EN_DRAGONLORD2 = 0xE4DF, 0x27


if __name__ == "__main__":
    unittest.main()
