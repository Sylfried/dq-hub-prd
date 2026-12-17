"""The Japanese version, a game of its own (versions.py, japanese.py, core/cnrom.py). Without the games: CNROM's banks, the APU's
frame interrupt, a log written as the US game writes its own (its CRC, its 10 copies) and read back, a hero's name in kana. With
the Japanese ROM (DW_ROM_JA): the port's hooks in its game (a level through LoadStats, an item refused with the cursed music and
the game's dialog, a fight against a chosen enemy, the permadeath challenge); a new adventure saved in a log by the king's
password, continued from that log at the password screen, saved there again; what Dragon Warrior has, the Japanese game too,
the same way: a new game's pages before its name entry, the pointer in its name entry and its windows, its messages in the
history, its own texts (japanese.texts). With the US ROM too (DW_ROM): the logs' CRC is the US game's."""

import copy
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dw_pc import adventures, japanese  # noqa: E402
from dw_pc.core.apu import APU, FRAME_STEPS  # noqa: E402
from dw_pc.core.cnrom import CNROM  # noqa: E402

HOLD = 18                              # (the Japanese game reads the pad in its windows once every 16 frames)


def record(exp, gold, name, hp=0, mp=0, status=japanese.KEEP):
    r = bytearray(32)
    r[0:4] = bytes((exp & 0xFF, exp >> 8, gold & 0xFF, gold >> 8))
    r[adventures.NAME_LOW], r[adventures.NAME_HIGH] = bytes(reversed(name)), bytes((japanese.BLANK,)) * 4
    r[12], r[22], r[23], r[24], r[25] = japanese.LEFT_THRONE_ROOM, 1, hp, mp, status
    r[26:30] = b"\xc8" * 4
    return r


class WithoutTheGamesTest(unittest.TestCase):
    def test_cnrom_banks(self):
        mapper = CNROM(bytes(0x8000), bytes(0x8000))
        self.assertEqual(mapper.chr_slots, [0, 1])
        mapper.write(0x8000, 3)
        self.assertEqual((mapper.chr_slots, mapper.state()), ([6, 7], {"chr_bank": 3}))
        self.assertIs(mapper.prg_slots[1], mapper.prg_banks[1])

    def test_frame_interrupt(self):
        apu = APU()
        apu.quiet = True
        due = apu.irq_due(0)
        self.assertEqual(due, FRAME_STEPS[0][-1])
        self.assertTrue(apu.irq_due(due + 1))
        self.assertEqual(apu.read_status(due + 2) & 0x40, 0x40)          # (read: the flag goes)
        self.assertEqual(apu.irq_due(due + 3), due + 29830)
        apu.write(0x4017, 0x40, due + 4)                                  # (inhibited)
        self.assertIsNone(apu.irq_due(due + 40000))

    def test_names(self):
        tiles = bytes((0x0A, 0x2E, 0x0C, 0x15, 0x53, 0x39, 0x5F, 0x5F))        # あゆうし゛ゃ and blanks
        self.assertEqual(japanese.hero_text(tiles.hex()), "あゆうし゛ゃ")

    def test_log_written_and_read(self):
        battery = bytearray(0x2000)
        log = record(1234, 500, bytes((0x0A, 0x0B, 0x0C, 0x0D)), 7, 3)
        japanese.write_log(battery, 1, log)
        self.assertEqual(battery[adventures.VALID_SAVE:adventures.VALID_SAVE + 3], b"\x00\xc8\x00")
        self.assertEqual(battery[adventures.SAVE_BIT_MASK], 2)
        read = japanese.read_log(battery, 1)
        self.assertEqual(read[:30], log[:30])
        start = adventures.SAVED_GAME + adventures.LOG_SIZE
        battery[start + 5] ^= 0xFF                                     # (a damaged copy: the next one is read)
        self.assertEqual(japanese.read_log(battery, 1), read)
        self.assertIsNone(japanese.read_log(battery, 0))


@unittest.skipUnless(os.environ.get("DW_ROM_JA"), "DW_ROM_JA not set")
class WithTheGameTest(unittest.TestCase):
    def setUp(self):
        from dw_pc import rom
        self.jp = rom.load(os.environ["DW_ROM_JA"])
        self.folder = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.folder.cleanup()

    def console(self, cartridge, battery=None):
        from dw_pc import game
        from dw_pc.core import nes
        machine = nes.NES(cartridge)
        game.install_idle_skip(machine)
        if battery is not None:
            machine.prg_ram[:] = battery
        return machine

    @staticmethod
    def press(machine, buttons, hold=4, each=None):
        for button, after in buttons:
            for frame in range(hold + after):
                machine.buttons = button if frame < hold else 0
                machine.run_frame()
                if each:
                    each()

    def jp_game(self, battery):
        from dw_pc import cheats, script
        machine = self.console(self.jp)
        logs = adventures.Adventures(machine, Path(self.folder.name) / "logs.json", battery, japanese.hero_text)
        japanese_logs = japanese.Logs(machine, logs)
        waiting = []
        script.chain(machine, cheats.CHECK_INPUTS, lambda cpu: waiting.append(1) and False)
        return machine, logs, japanese_logs, waiting

    def control(self, machine, waiting, each=None):
        from dw_pc.core import nes
        for i in range(80):
            waiting.clear()
            self.press(machine, [(0, 10)], 0, each)
            if waiting:
                return True
            self.press(machine, [(nes.B if i % 2 else nes.A, 30)], HOLD, each)
        return False

    def test_logs(self):
        from dw_pc.core import nes
        battery, saved = bytearray(0x2000), []
        # a new adventure ("ああああ"), saved in log 1 by the king's password
        machine, logs, japanese_logs, waiting = self.jp_game(battery)
        japanese_logs.on_saved = saved.append
        self.press(machine, [(0, 300), (nes.START, 60), (nes.START, 120)] + [(nes.A, 30)] * 4 + [(0, 200)], HOLD)
        self.assertTrue(self.control(machine, waiting))
        quest = logs.current
        machine.ram[japanese.PLAYER_FLAGS] |= japanese.LEFT_THRONE_ROOM   # (the king gives his password once the hero has left)
        machine.ram[0xBA:0xBE] = bytes((0xD2, 0x04, 0x2C, 0x01))           # (1234 experience, 300 gold)
        hp = machine.ram[0xC5]
        self.press(machine, [(nes.A, 30), (nes.A, 40), (nes.A, 60)] + [(nes.A, 40)] * 30, HOLD)
        self.assertEqual((set(saved), logs.games), ({0}, {0: quest}))
        self.assertEqual(japanese_logs.held(), [(0, "ああああ")])
        logs.follow()                                                      # (the window does it when it writes the file)
        # the next start: continued from log 1 at the password screen, the king saves it there again
        machine, logs, japanese_logs, waiting = self.jp_game(battery)
        offered = []
        japanese_logs.on_password_screen = lambda: (offered.append(japanese_logs.held()), japanese_logs.choose(0))
        japanese_logs.on_saved = saved.append
        self.press(machine, [(0, 300), (nes.START, 60), (nes.DOWN, 20), (nes.START, 200)], HOLD)
        self.assertEqual((offered, logs.current), ([[(0, "ああああ")]], quest))
        self.assertTrue(self.control(machine, waiting))
        ram = machine.ram
        self.assertEqual((bytes(ram[0xB5:0xB9]), ram[0xBA] | ram[0xBB] << 8, ram[0xBC] | ram[0xBD] << 8, ram[0xC5]),
                         (bytes((0x0A,)) * 4, 1234, 300, hp))
        ram[0xBC] = 0x90                                                   # (400 gold)
        saved.clear()
        self.press(machine, [(nes.A, 30), (nes.A, 40), (nes.A, 60)] + [(nes.A, 40)] * 30, HOLD)
        self.assertEqual((set(saved), logs.games), ({0}, {0: quest}))
        self.assertEqual(japanese.read_log(battery, 0)[2:4], b"\x90\x01")

    @unittest.skipUnless(os.environ.get("DW_ROM"), "DW_ROM not set")
    def test_the_us_games_crc(self):
        from dw_pc import rom
        from dw_pc.core import nes
        machine = self.console(rom.load(os.environ["DW_ROM"]))
        self.press(machine, [(0, 900), (nes.START, 70), (nes.A, 70), (nes.A, 70)] + [(nes.A, 10)] * 3 + [(nes.DOWN, 10)] * 5
                   + [(nes.RIGHT, 10), (nes.A, 10)] + [(nes.RIGHT, 10)] * 6 + [(nes.A, 70), (nes.A, 40)])
        self.assertIsNotNone(japanese.read_log(machine.prg_ram, 0))      # (the new quest's log, as the US game wrote it)

    def test_what_dragon_warrior_has(self):
        from dw_pc import history, pointer, script
        from dw_pc.core import nes
        machine, logs, japanese_logs, waiting = self.jp_game(bytearray(0x2000))
        mouse, said = pointer.for_version(machine), history.History(machine)
        held = []                                                          # (a new game's pages: the game waits at its name entry)
        japanese_logs.on_new_game = lambda cpu: len(held) < 30 and (held.append(1) or script.wait_here(machine, japanese.NEW_GAME, native=True))
        self.press(machine, [(0, 300), (nes.START, 60), (nes.START, 120)], HOLD)
        self.assertEqual(len(held), 30)
        self.assertEqual(mouse.mode, "name")

        def pick(option):
            (left, top, right, bottom), *_ = next(o for o in mouse.options() if o[1:] == option)
            self.assertTrue(mouse.hover((left + right) // 2, (top + bottom) // 2))
            self.press(machine, [(0, 6)], 0)
        for option in ((15, 17), (9, 13), (7, 13), (7, 13)):          # (そ い あ あ, each chosen with A: held less than its
            pick(option)                                                 # repeat, 16 frames)
            self.press(machine, [(nes.A, 30)], 4)
        self.assertEqual(bytes(machine.ram[japanese.NAME:japanese.NAME + 4]), bytes((0x18, 0x0B, 0x0A, 0x0A)))
        self.press(machine, [(0, 200)], 0)
        self.assertTrue(self.control(machine, waiting))
        self.assertTrue(said.dialogs and said.dialogs[0]["text"].startswith("*「おお そいああ!\nゆうしゃロトの"))      # (the king's)
        self.press(machine, [(nes.A, 40)], HOLD)                         # (the commands: two columns of four)
        self.assertEqual([o[1:] for o in mouse.options()][:3], [(0, 0), (1, 0), (0, 1)])
        pick((1, 2))
        self.assertEqual((machine.ram[pointer.JP_COLUMN], machine.ram[pointer.JP_CHOSEN]), (1, 2))
        texts = japanese.texts(bytes(self.jp.prg), bytes(self.jp.chr))
        self.assertEqual((texts["enemy.00.1"], texts["spell.02"], texts["item.21.1"], texts["window.yes_no.01"]),
                         ("スライム", "ラリホー", "かぎ", "はい"))
        self.assertTrue(texts["dialog.01.01"].endswith("しにました"))

    def test_title_and_password_with_the_pointer(self):
        from dw_pc import game, pointer
        from dw_pc.core import nes
        machine = self.jp_game(bytearray(0x2000))[0]
        mouse = pointer.for_version(machine)
        tile = lambda x, y: machine.ppu.ciram[machine.ppu._nametable_offset(0x2000 + y * 32 + x)]     # noqa: E731

        def pick(option):
            (left, top, right, bottom), *_ = next(o for o in mouse.options() if o[1:] == option)
            self.assertTrue(mouse.hover((left + right) // 2, (top + bottom) // 2))
            self.press(machine, [(0, 6)], 0)
        self.press(machine, [(0, 300), (nes.START, 60)], HOLD)
        self.assertEqual(mouse.mode, "title")
        self.assertEqual([o[1:] for o in mouse.options()], [(11, 16), (11, 18), (5, 23), (12, 23), (21, 23)])
        pick((21, 23))                                                     # (FAST)
        self.assertEqual((machine.ram[japanese.MESSAGE_SPEED], tile(21, 23), tile(12, 23)), (0, japanese.TITLE_ARROW, japanese.BLANK))
        pick((11, 18))                                                     # (CONTINUE)
        self.assertEqual((machine.ram[japanese.TITLE_ROW], tile(11, 18), tile(11, 16)), (18, japanese.TITLE_ARROW, japanese.BLANK))
        self.assertEqual((mouse.button(nes.A), mouse.button(nes.B)), (nes.START, nes.B))
        self.press(machine, [(nes.START, 120)], HOLD)
        self.assertEqual(mouse.mode, "password")
        self.assertNotIn((17, 25), [o[1:] for o in mouse.options()])     # (the bottom row: its commands, 3 letters each)
        pick((19, 25))                                                     # (すすむ)
        self.assertEqual((machine.ram[pointer.JP_NAME_X], machine.ram[pointer.JP_NAME_Y]), (19, 25))
        self.assertEqual(mouse.button(nes.A), nes.A)
        # the enhanced game: no message speed on the title (as Dragon Warrior's new quest)
        machine = self.jp_game(bytearray(0x2000))[0]
        mouse = pointer.for_version(machine)
        game.install_no_speed_window(machine)
        self.press(machine, [(0, 300), (nes.START, 60), (nes.LEFT, 30)], HOLD)
        self.assertEqual([o[1:] for o in mouse.options()], [(11, 16), (11, 18)])
        self.assertEqual({tile(x, y) for y in japanese.TITLE_SPEED_TEXT for x in range(32)}, {japanese.BLANK})
        self.assertEqual(machine.ram[japanese.MESSAGE_SPEED], 1)

    def test_hooks_in_the_japanese_game(self):
        from dw_pc import cheats, game, game_rules, progress, rules, script, settings
        from dw_pc.core import nes
        machine, logs, japanese_logs, waiting = self.jp_game(bytearray(0x2000))
        s = copy.deepcopy(settings.DEFAULTS)
        adventure = game_rules.Rules(self.folder.name)
        the_rules = rules.Rules(machine, s, adventure)
        seen = progress.Progress(machine, Path(self.folder.name) / "progress.json")
        done = cheats.Cheats(machine, the_rules)
        fight = [None]

        def start_fight(cpu):
            if fight[0] is None:
                return False
            enemy, fight[0] = fight[0], None
            return script.Routine().load_a(enemy).call(progress.INIT_FIGHT).jump(cheats.CHECK_INPUTS).run(machine, script.SHORT)
        script.chain(machine, cheats.CHECK_INPUTS, start_fight)

        def each():
            the_rules.frame()
            seen.frame()
        new_game = []
        japanese_logs.on_new_game = lambda cpu: new_game.append(1)
        self.press(machine, [(0, 300), (nes.START, 60), (nes.START, 120)] + [(nes.A, 30)] * 4 + [(0, 200)], HOLD, each)
        self.assertEqual(new_game, [1])                                    # (a new game: the port's panel asked once)
        wait = bytes(machine.mapper.prg_slots[1][(game.TEXT_WAIT_JP & 0x3FFF) + i] for i in range(10))     # (the letters' wait the text speed skips)
        self.assertEqual((wait[:5], wait[7:]), (bytes((0xA6, game.MESSAGE_SPEED, 0xF0, 0x06, 0x20)), bytes((0xCA, 0xD0, 0xFA))))
        adventure.play("0123abcd", True, s)
        self.assertTrue(self.control(machine, waiting, each))
        ram = machine.ram
        done.add_levels(5)
        self.press(machine, [(0, 20)], 0, each)
        self.assertEqual((ram[cheats.LEVEL], ram[0xCE]), (6, 0x03))        # (LoadStats: level 6, its two spells)
        adventure.data["challenges"]["no_items"] = "on"
        done.add_item("herb")
        self.press(machine, [(nes.A, 30)], HOLD, each)
        self.press(machine, [(nes.DOWN, 20), (nes.RIGHT, 20)], 4, each)   # (a direction held repeats)
        self.press(machine, [(nes.A, 40), (nes.A, 200)], HOLD, each)
        self.assertEqual((ram[cheats.HERBS], 0x17 in seen.musics), (1, True))     # (refused: the cursed music, the herb kept)
        self.assertTrue(self.control(machine, waiting, each))              # (the game goes on after the game's own dialog)
        fight[0] = 0x0C
        self.press(machine, [(0, 210)], 0, each)
        self.assertIn(0x0C, seen.enemies)
        adventure.data["challenges"]["permadeath"] = "on"
        ram[cheats.HIT_POINTS] = 1
        for _ in range(60):
            self.press(machine, [(nes.A, 40)], HOLD, each)
            if the_rules.dead:
                break
        self.assertTrue(the_rules.dead)


if __name__ == "__main__":
    unittest.main()
