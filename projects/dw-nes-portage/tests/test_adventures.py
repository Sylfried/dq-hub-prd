"""The adventure of each adventure log (no game needed: the hooks on a fake console): IDs kept from one session to the next, a log
changed outside the port is another adventure, new quest / copy / erase / continue / the king's save, a savestate's logs replaced by
the current ones. With the game (DW_ROM set): a new quest (the port's panel of a new game asked, the text speeds), then on the next start a copy, an
erase and a continue in the title menus."""

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dw_pc import adventures  # noqa: E402

A, X, BLANK = 0x24, 0x21, 0x60                      # the game's tiles of "A", "x" and the blank


def write_log(prg_ram, n, name):
    """Log n valid, its hero named `name` (tiles, at most 8) in its 10 copies, as the game writes it (letters 4 to 1, then 8 to 5)."""
    tiles = (list(name) + [BLANK] * 8)[:8]
    record = bytearray(32)
    record[adventures.NAME_LOW] = bytes(reversed(tiles[:4]))
    record[adventures.NAME_HIGH] = bytes(reversed(tiles[4:]))
    start = adventures.SAVED_GAME + n * adventures.LOG_SIZE
    for copy in range(10):
        prg_ram[start + copy * 32:start + copy * 32 + 32] = record
    prg_ram[adventures.VALID_SAVE + n] = adventures.VALID


def fake_machine(prg_ram=None):
    return SimpleNamespace(cpu=SimpleNamespace(hooks={}, a=0), prg_ram=prg_ram if prg_ram is not None else bytearray(0x2000))


class AdventuresTest(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.path = Path(self.folder.name) / "logs.json"

    def tearDown(self):
        self.folder.cleanup()

    def hook(self, logs, address, a=0):
        cpu = self.machine.cpu
        cpu.a = a
        self.assertFalse(cpu.hooks[address](cpu))           # (the game's code goes on)

    def test_hero_name(self):
        prg_ram = bytearray(0x2000)
        write_log(prg_ram, 0, [A, A, A, X])
        logs = adventures.Adventures(fake_machine(prg_ram), self.path)
        self.assertEqual(logs.name(0), "2424242160606060")
        self.assertEqual(adventures.hero_text(logs.name(0)), "AAAx")

    def test_ids_kept_from_one_session_to_the_next(self):
        prg_ram = bytearray(0x2000)
        write_log(prg_ram, 0, [A])
        write_log(prg_ram, 2, [X])
        first = adventures.Adventures(fake_machine(prg_ram), self.path)
        self.assertEqual(sorted(first.games), [0, 2])
        self.assertNotEqual(first.games[0], first.games[2])
        self.assertEqual(set(json.loads(self.path.read_text())["logs"]), {"1", "3"})
        again = adventures.Adventures(fake_machine(prg_ram), self.path)
        self.assertEqual(again.games, first.games)
        self.assertIsNone(again.current)
        write_log(prg_ram, 2, [A, A])                       # (log 3 changed outside the port: another adventure)
        prg_ram[adventures.VALID_SAVE] = 0                  # (log 1 erased outside the port)
        changed = adventures.Adventures(fake_machine(prg_ram), self.path)
        self.assertEqual(list(changed.games), [2])
        self.assertNotIn(changed.games[2], first.games.values())
        self.assertEqual(set(json.loads(self.path.read_text())["logs"]), {"3"})

    def test_title_menus_and_the_kings_save(self):
        prg_ram = bytearray(0x2000)
        self.machine = fake_machine(prg_ram)
        logs = adventures.Adventures(self.machine, self.path)
        self.assertEqual((logs.games, logs.kept()), ({}, set()))
        prg_ram[adventures.SAVE_NUMBER] = 2                 # new quest in log 3
        self.hook(logs, adventures.NEW_QUEST)
        quest = logs.games[2]
        self.assertEqual(logs.current, quest)
        write_log(prg_ram, 2, [A, X])
        self.assertTrue(logs.follow())
        self.assertFalse(logs.follow())                     # (nothing changed since)
        self.assertEqual(logs.hero_played(), "Ax")
        prg_ram[adventures.OPEN_SLOT] = 0                   # copy of log 3 into log 1: the same adventure
        self.hook(logs, adventures.COPY)
        self.assertEqual(logs.games[0], quest)
        write_log(prg_ram, 0, [A, X])
        self.hook(logs, adventures.ERASE)                   # log 3 erased: log 1 still holds the adventure
        prg_ram[adventures.VALID_SAVE + 2] = 0
        self.assertEqual(logs.games, {0: quest})
        self.assertEqual(logs.kept(), {quest})
        prg_ram[adventures.SAVE_NUMBER] = 1                 # another new quest, in log 2
        self.hook(logs, adventures.NEW_QUEST)
        other = logs.games[1]
        self.assertNotEqual(other, quest)
        write_log(prg_ram, 1, [X])
        self.hook(logs, adventures.CONTINUE, a=0)           # continue log 1
        self.assertEqual(logs.current, quest)
        self.assertEqual(logs.kept(), {quest, other})
        self.hook(logs, adventures.SAVE)                    # the king's save of log 1's adventure in log 2 (SaveNumber 1, as a state
        self.assertEqual(logs.games, {0: quest, 1: quest})  # of the adventure loaded after log 2 took its place): log 2 holds it now
        self.assertEqual(logs.kept(), {quest})
        prg_ram[adventures.SAVE_NUMBER] = 0
        self.hook(logs, adventures.ERASE)
        self.hook(logs, adventures.SAVE)                    # (log 1 erased, the adventure played saved there again)
        self.assertEqual(logs.games[0], quest)
        self.assertEqual(set(logs.saved), {0, 1})           # (when the king saved each log: the hub's latest save)
        logs.follow()
        again = adventures.Adventures(self.machine, self.path)
        self.assertEqual(again.saved, logs.saved)

    def test_a_savestate_keeps_the_current_logs(self):
        state = {"ram": b"\x01", "prg_ram": bytes([0xAA]) * 0x2000}
        current = bytes([0x55]) * 0x2000
        kept = adventures.keep_logs(state, current)["prg_ram"]
        for start, end in adventures.LOG_PARTS:
            self.assertEqual(kept[start:end], current[start:end])
        self.assertEqual(kept[adventures.SAVE_NUMBER], 0xAA)            # (the game's working memory is the state's)
        self.assertEqual(kept[adventures.CURRENT_GAME:adventures.SAVED_GAME], state["prg_ram"][0x48:0x68])
        self.assertEqual(kept[0x435:], state["prg_ram"][0x435:])
        self.assertEqual(state["prg_ram"], bytes([0xAA]) * 0x2000)       # (the state itself unchanged)
        self.assertEqual(adventures.keep_logs({"ram": b""}, current), {"ram": b""})


@unittest.skipUnless(os.environ.get("DW_ROM"), "DW_ROM not set")
class AdventuresGameTest(unittest.TestCase):
    def test_title_menus(self):
        from dw_pc import game, rom, script
        from dw_pc.core import nes
        cartridge = rom.load(os.environ["DW_ROM"])
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "logs.json"

            def start(prg_ram=None):
                machine = nes.NES(cartridge)
                game.install_idle_skip(machine)
                if prg_ram is not None:
                    machine.prg_ram[:] = prg_ram
                logs = adventures.Adventures(machine, path)
                for _ in range(900):
                    machine.run_frame()
                return machine, logs

            def press(machine, buttons):
                for button, after in buttons:
                    machine.buttons = button
                    for _ in range(4):
                        machine.run_frame()
                    machine.buttons = 0
                    for _ in range(after):
                        machine.run_frame()

            # New quest in log 1, hero "AAAx" (as tests/test_wide.py): the port's panel of a new game asked once, before the name
            # entry (the adventure not begun yet); then the king's first words at each text speed (game.py)
            machine, logs = start()
            panel, mode, letters = [], ["normal"], [0]
            logs.on_new_quest = lambda cpu: panel.append(logs.current)
            game.install_text_speed(machine, lambda: mode[0])
            script.chain(machine, game.TEXT_WAIT_US, lambda cpu: letters.__setitem__(0, letters[0] + 1), first=True, bank=1)
            press(machine, [(nes.START, 70), (nes.A, 70), (nes.A, 70)])
            self.assertEqual(panel, [None])
            press(machine, [(nes.A, 10)] * 3 + [(nes.DOWN, 10)] * 5 + [(nes.RIGHT, 10), (nes.A, 10)] + [(nes.RIGHT, 10)] * 6 + [(nes.A, 70), (nes.A, 40)])
            self.assertEqual(panel, [None])
            press(machine, [(nes.A, 30), (nes.A, 0)])            # (the commands, TALK: the king)
            state, shown = machine.state(), {}
            for mode[0] in ("normal", "fast", "very_fast", "instant"):
                machine.set_state(state)
                letters[0] = 0
                for _ in range(30):
                    machine.run_frame()
                shown[mode[0]] = letters[0]
            self.assertLess(shown["normal"], shown["fast"])          # (the game's normal speed: 2 frames a letter; fast: 1)
            self.assertLess(shown["fast"], shown["very_fast"])
            self.assertLessEqual(shown["very_fast"], shown["instant"])
            machine.set_state(state)
            mode[0] = "normal"
            self.assertTrue(logs.follow())
            quest = logs.games[0]
            self.assertEqual((logs.current, logs.hero_played()), (quest, "AAAx"))
            # Next start: the same adventure in log 1. Copy it into log 2 (4th choice), erase log 1 (5th), continue log 2.
            machine, logs = start(bytes(machine.prg_ram))
            self.assertEqual((logs.games, logs.current), ({0: quest}, None))
            press(machine, [(nes.START, 70)] + [(nes.DOWN, 10)] * 3 + [(nes.A, 40)] * 3 + [(nes.A, 60)])
            self.assertEqual(logs.games, {0: quest, 1: quest})
            self.assertTrue(logs.valid(1))
            press(machine, [(nes.DOWN, 10)] * 4 + [(nes.A, 40), (nes.A, 40), (nes.A, 60)])
            self.assertEqual(logs.games, {1: quest})
            self.assertFalse(logs.valid(0))
            press(machine, [(nes.A, 40), (nes.A, 60)])
            self.assertEqual(logs.current, quest)
            logs.follow()
            self.assertEqual(json.loads(path.read_text())["logs"], {"2": {"game": quest, "name": "2424242160606060"}})

    def test_a_new_games_pages(self):
        # The game waits at NewQuest while a new game's pages are open (no name entry behind them); back
        # from them, its title menu again; confirmed, its name entry, then the adventure without the message speed's window.
        from dw_pc import game, rom, script
        from dw_pc.core import nes
        with tempfile.TemporaryDirectory() as folder:
            machine = nes.NES(rom.load(os.environ["DW_ROM"]))
            game.install_idle_skip(machine)
            game.install_no_speed_window(machine)
            logs = adventures.Adventures(machine, Path(folder) / "logs.json")
            hold, played = {"go": None, "times": 0}, []
            logs.on_play = lambda game_id, new: played.append(new)

            def pages(cpu):
                hold["times"] += 1
                if hold["go"] is None:
                    return script.wait_here(machine, adventures.NAMING)
                go, hold["go"] = hold["go"], None
                if go == "back":
                    cpu.pc = adventures.BACK_TO_MAIN
                    return True
                return False
            logs.on_new_quest = pages

            def press(buttons):
                for button, after in buttons:
                    machine.buttons = button
                    for _ in range(4):
                        machine.run_frame()
                    machine.buttons = 0
                    for _ in range(after):
                        machine.run_frame()
            press([(0, 900), (nes.START, 70), (nes.A, 70), (nes.A, 70), (0, 120)])
            self.assertGreater(hold["times"], 100)                     # (waiting, a frame at a time)
            self.assertEqual(played, [])                                # (no name entry yet: the adventure not begun)
            hold["go"] = "back"
            press([(0, 60)])
            press([(nes.A, 70), (nes.A, 70), (0, 30)])                 # (the title menu again: a new quest, its log)
            hold["go"] = "on"
            press([(nes.A, 10)] * 3 + [(nes.DOWN, 10)] * 5 + [(nes.RIGHT, 10), (nes.A, 10)] + [(nes.RIGHT, 10)] * 6 + [(nes.A, 70), (0, 300)])
            self.assertEqual(played, [True])                            # (InitNewGame: the adventure begun, no speed asked)
            self.assertEqual(machine.ram[game.MESSAGE_SPEED], game.MSG_NORMAL)
            self.assertNotEqual(machine.ram[0x45], 0)                    # (a map: the throne room)


if __name__ == "__main__":
    unittest.main()
