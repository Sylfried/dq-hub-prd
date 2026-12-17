"""Savestates: file round trip (no game), one folder per adventure (the savestates made before go to theirs, those of an adventure
no log holds any more go), a state loaded keeps the current adventure logs; with the game (DW_ROM set): a state loaded runs exactly as
the original run did."""

import hashlib
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dw_pc import adventures, paths, savestates  # noqa: E402
from test_adventures import fake_machine, write_log  # noqa: E402


class FakeMachine:
    frame = 7

    def __init__(self):
        self.restored = None

    def state(self):
        return {"ram": bytes(range(16)), "cpu": {"pc": 0xC000, "nmi_pending": False}, "apu": {"filters": [0.5, -0.25]}}

    def set_state(self, state):
        self.restored = state


class SavestateFileTest(unittest.TestCase):
    def test_round_trip_and_version_check(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "slot1.dwstate"
            self.assertIsNone(savestates.read(path))
            savestates.save(path, FakeMachine(), rom_crc=1234, picture=np.zeros((240, 256, 3), dtype=np.uint8))
            machine = FakeMachine()
            self.assertTrue(savestates.load(path, machine, rom_crc=1234))
            self.assertEqual(machine.restored, FakeMachine().state())
            self.assertEqual(savestates.thumbnail_rgb(savestates.read(path)).shape, (120, 128, 3))
            with self.assertRaises(ValueError):
                savestates.load(path, FakeMachine(), rom_crc=99)            # another version of the game
            path.write_bytes(b"garbage")
            with self.assertRaises(ValueError):
                savestates.read(path)
            self.assertTrue(savestates.delete(path))
            self.assertFalse(savestates.delete(path))


class PerAdventureTest(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.data, paths.DATA = paths.DATA, Path(self.folder.name)

    def tearDown(self):
        paths.DATA = self.data
        self.folder.cleanup()

    def test_folders_sort_and_prune(self):
        rom = "Dragon Warrior (USA).nes"
        base = Path(self.folder.name) / "savestates" / "Dragon Warrior (USA)"
        self.assertEqual(savestates.slot_path(rom, 3, "0123abcd"), base / "0123abcd" / "slot3.dwstate")
        prg_ram = bytearray(0x2000)
        write_log(prg_ram, 1, [0x24, 0x21])
        logs = adventures.Adventures(fake_machine(prg_ram), savestates.folder(rom) / "logs.json")

        class Machine:                                      # a state of the time before: log 2's hero in play, or the title
            frame = 0

            def __init__(self, in_play):
                self.prg = bytearray(prg_ram)
                self.prg[adventures.SAVE_NUMBER] = 1
                self.prg[adventures.CURRENT_GAME:adventures.CURRENT_GAME + 32] = prg_ram[adventures.SAVED_GAME + adventures.LOG_SIZE:][:32]
                self.ram = bytes([0] * savestates.MAP_NUMBER + [in_play])

            def state(self):
                return {"ram": self.ram, "prg_ram": bytes(self.prg)}

        for slot, in_play in ((1, 4), (2, 0)):                  # (made before the savestates followed the adventures)
            savestates.save(base / f"slot{slot}.dwstate", Machine(in_play), 1)
        self.assertEqual(savestates.sort_by_game(rom, logs), 1)
        self.assertTrue(savestates.slot_path(rom, 1, logs.games[1]).is_file())
        self.assertTrue((base / "slot2.dwstate").is_file())                    # (the title's: no adventure)
        savestates.save(savestates.slot_path(rom, 5, "0123abcd"), Machine(4), 1, game="0123abcd")
        self.assertEqual(savestates.prune(rom, logs.kept(), log=lambda text: None), ["0123abcd", "slot2.dwstate"])
        self.assertFalse(savestates.slot_path(rom, 5, "0123abcd").parent.exists())
        self.assertFalse((base / "slot2.dwstate").exists())
        self.assertTrue(savestates.slot_path(rom, 1, logs.games[1]).is_file())

    def test_each_mode_its_saves(self):
        # (each game mode its battery save and logs; an adventure another mode's logs hold keeps its states)
        rom = "Dragon Warrior (USA).nes"
        self.assertEqual(paths.battery_file(rom), paths.SAVES / "Dragon Warrior (USA).sav")
        self.assertEqual(paths.battery_file(rom, "enhanced_speedrun"), paths.SAVES / "enhanced_speedrun" / "Dragon Warrior (USA).sav")
        self.assertEqual(savestates.logs_file(rom, "normal").name, "logs-normal.json")
        prg_ram = bytearray(0x2000)
        write_log(prg_ram, 0, [0x24])
        logs = adventures.Adventures(fake_machine(prg_ram), savestates.logs_file(rom))
        savestates.logs_file(rom, "normal").write_text(json.dumps({"format": 1, "logs": {"1": {"game": "0000beef", "name": "24"}}}))
        for game in ("0000beef", "0000dead"):
            savestates.slot_path(rom, 1, game).parent.mkdir(parents=True)
        self.assertEqual(savestates.prune(rom, savestates.kept(rom, "enhanced", logs), log=lambda text: None), ["0000dead"])
        self.assertTrue(savestates.slot_path(rom, 1, "0000beef").parent.is_dir())
        savestates.logs_file(rom, "normal_speedrun").write_text("{")         # (a file that cannot be read: nothing deleted)
        self.assertIsNone(savestates.kept(rom, "enhanced", logs))
        self.assertEqual(savestates.prune(rom, None), [])

    def test_load_keeps_the_current_logs(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "slot1.dwstate"
            before = fake_machine()
            before.frame, before.state = 0, lambda: {"ram": b"\x07", "prg_ram": bytes(0x2000)}
            savestates.save(path, before, 1)
            now = fake_machine()
            write_log(now.prg_ram, 0, [0x24])
            now.prg_ram[adventures.SAVE_NUMBER] = 2
            loaded = {}
            now.set_state = loaded.update
            self.assertTrue(savestates.load(path, now, 1))
            self.assertEqual(loaded["prg_ram"][adventures.VALID_SAVE], adventures.VALID)       # (the log of now)
            self.assertEqual(loaded["prg_ram"][adventures.SAVE_NUMBER], 0)                   # (the state's working memory)


@unittest.skipUnless(os.environ.get("DW_ROM"), "DW_ROM not set")
class SavestateGameTest(unittest.TestCase):
    def test_deterministic_after_load(self):
        from dw_pc import game, rom
        from dw_pc.core.nes import NES, START
        cartridge = rom.load(os.environ["DW_ROM"])

        def fingerprint(machine, frames, press_at=()):
            digest = hashlib.sha1()
            for i in range(frames):
                machine.buttons = START if i in press_at else 0
                machine.run_frame()
                digest.update(machine.ram)
                digest.update(machine.audio.tobytes())
            digest.update(machine.ppu.render().tobytes())
            return digest.hexdigest()

        machine = NES(cartridge)
        game.install_idle_skip(machine)
        for _ in range(700):
            machine.run_frame()
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "slot.dwstate"
            savestates.save(path, machine, cartridge.crc, machine.ppu.render())
            first = fingerprint(machine, 400, press_at=range(250, 255))
            other = NES(cartridge)
            game.install_idle_skip(other)
            self.assertTrue(savestates.load(path, other, cartridge.crc))
            self.assertEqual(fingerprint(other, 400, press_at=range(250, 255)), first)


if __name__ == "__main__":
    unittest.main()
