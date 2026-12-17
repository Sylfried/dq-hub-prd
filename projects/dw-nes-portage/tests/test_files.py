"""ROM search and battery save files (no window, no game: a fake ROM and temporary folders)."""

import os
import sys
import tempfile
import unittest
from unittest import mock
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dw_pc import battery, paths, rom  # noqa: E402


def fake_rom():
    header = bytes([0x4E, 0x45, 0x53, 0x1A, 4, 2, 0x12, 0x08]) + bytes(8)
    return header + bytes(4 * 0x4000) + bytes(2 * 0x2000)


class FilesTest(unittest.TestCase):
    def test_rom_from_zip(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "game.zip"
            with zipfile.ZipFile(path, "w") as archive:
                archive.writestr("game.nes", fake_rom())
            loaded = rom.load(path)
            self.assertEqual((loaded.mapper, len(loaded.prg), len(loaded.chr), loaded.battery), (1, 0x10000, 0x4000, True))
            self.assertEqual(loaded.version, "unknown")

    def test_find_rom(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch.dict(os.environ):      # (DW_ROM back for the tests with the game)
            os.environ.pop("DW_ROM", None)
            old = paths.ROM_DIR, paths.ROOT
            paths.ROM_DIR, paths.ROOT = Path(folder) / "rom", Path(folder)
            try:
                self.assertIsNone(paths.find_rom())
                (Path(folder) / "b.zip").write_bytes(b"")
                self.assertEqual(paths.find_rom().name, "b.zip")             # the project folder
                paths.ROM_DIR.mkdir()
                (paths.ROM_DIR / "a.nes").write_bytes(b"")
                self.assertEqual(paths.find_rom().name, "a.nes")             # data/rom first
                self.assertEqual(paths.find_rom("x.nes"), Path("x.nes"))     # the command line first of all
            finally:
                paths.ROM_DIR, paths.ROOT = old

    def test_battery_round_trip(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "saves" / "game.sav"
            ram = bytearray(battery.SIZE)
            writer = battery.Writer(path, ram)
            self.assertFalse(writer.flush())                                 # nothing changed: nothing written
            ram[0x10] = 0x42
            self.assertTrue(writer.flush())
            other = bytearray(battery.SIZE)
            self.assertTrue(battery.load(path, other))
            self.assertEqual(other, ram)
            path.write_bytes(b"short")
            self.assertFalse(battery.load(path, other))                      # not 8 KB: ignored

    def test_replace_tried_again(self):
        # (Windows refuses a rename onto a file open elsewhere for an instant: the hub reading the save; the game went on to crash)
        real, calls = os.replace, []

        def busy(a, b):
            calls.append(1)
            if len(calls) < 3:
                raise PermissionError(5, "Access is denied")
            real(a, b)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "game.sav"
            ram = bytearray(battery.SIZE)
            writer = battery.Writer(path, ram)
            ram[0] = 1
            with mock.patch("os.replace", busy):
                self.assertTrue(writer.flush())
            self.assertEqual((len(calls), path.read_bytes()[0]), (3, 1))
            with mock.patch("os.replace", mock.Mock(side_effect=PermissionError(5, "Access is denied"))):
                with self.assertRaises(PermissionError):
                    paths.replace(Path(folder) / "x", path, tries=3, wait=0)


if __name__ == "__main__":
    unittest.main()
