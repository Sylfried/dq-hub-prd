"""What the player has seen of Dragon Warrior and Dragon Quest (Famicom) and the state of their saves (hub/progress.py), from
made-up files laid out as the port's (data/progress.json, the battery save's adventure logs, a savestate): no game content."""
import base64, json, os, struct, tempfile, unittest, zlib
from pathlib import Path
from unittest import mock

from hub import bonus as B, progress as P

ROM = "Dragon Warrior (USA)"


def write(folder, logs=(), state=None, seen=None, seen_file="progress.json"):
    """A port's data folder: adventure logs [(n, 32 bytes)], a savestate {ram offset: value} in adventure "0a0b0c0d"."""
    cart = bytearray(0x2000)
    for n, record in logs:
        cart[P.VALID_SAVE + n] = P.VALID
        cart[P.SAVED_GAME + n * P.LOG_SIZE: P.SAVED_GAME + n * P.LOG_SIZE + 32] = record
    (folder / "saves").mkdir(parents=True)
    (folder / "saves" / f"{ROM}.sav").write_bytes(bytes(cart))
    games = folder / "savestates" / ROM
    games.mkdir(parents=True)
    (games / "logs.json").write_text(json.dumps({"format": 1, "logs": {"1": {"game": "0a0b0c0d", "name": "0000000000000000", "saved": 100.0}}}))
    if state is not None:
        ram, prg = bytearray(0x800), bytearray(0x2000)
        for at, v in state.get("ram", {}).items():
            ram[at] = v
        for at, v in state.get("cart", {}).items():
            prg[at] = v
        b = lambda x: {"bytes": base64.b64encode(bytes(x)).decode()}
        doc = {"format": 1, "rom_crc": 0, "game": "0a0b0c0d", "time": 200.0, "frame": 0, "thumbnail": None, "state": {"ram": b(ram), "prg_ram": b(prg)}}
        (games / "0a0b0c0d").mkdir()
        (games / "0a0b0c0d" / "slot3.dwstate").write_bytes(zlib.compress(json.dumps(doc).encode()))
    if seen is not None:
        (folder / seen_file).write_text(json.dumps(seen))


class ProgressTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.data = Path(self.tmp.name)
        patches = [mock.patch.object(P, "DW_DATA", self.data), mock.patch.object(P, "_rom_name", lambda key: ROM)]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)
        self.addCleanup(self.tmp.cleanup)

    def test_nothing_played(self):
        self.assertEqual(P.seen("nes", "dq1"), {"enemies": [], "maps": [], "musics": [], "sounds": [], "chests": [], "doors": [],
                                                "story": [], "world": "", "achievements": [], "items": []})
        self.assertEqual(P.saves("nes", "dq1"), {"adventures": [], "latest": None})
        self.assertIsNone(P.seen("mobile", "dq7"))

    def test_what_the_port_noted_and_the_saves_show(self):
        record = bytearray(32)
        record[P.LOG_STORY] = 0x02 | 0x04                    # the golem and the Dragonlord defeated
        record[P.LOG_PLAYER] = 0x02                          # Gwaelin brought back
        record[P.LOG_EQUIPMENT] = 0x20 | 0x01                # a weapon and a shield
        world = bytearray(P.WORLD * P.WORLD // 8)
        world[0] = 0x80                                      # (0, 0) seen by the port
        write(self.data, logs=[(0, bytes(record))], seen={"enemies": [1], "maps": [4], "musics": [5], "sounds": [0x85],
                                                          "chests": [[4, 1, 13]], "doors": [[4, 3, 2]], "facts": {"flags": {"mods": 0x08}, "owned": ["armor.7", "item.14", "key"]},
                                                          "flags": {"mods": 0x04},
                                                          "world": base64.b64encode(bytes(world)).decode()},
              state={"ram": {P.MAP_NUMBER: 1, P.CHAR_X: 60, P.CHAR_Y: 60}, "cart": {P.TREASURES: 5, P.TREASURES + 1: 7}})
        s = P.seen("nes", "dq1")
        self.assertEqual(s["enemies"], [1, 0x18, 0x26, 0x27])
        self.assertEqual(s["maps"], [P.OVERWORLD, P.CHARLOCK, 4, P.THRONE_ROOM, P.CHARLOCK_LORD, P.SWAMP_CAVE])
        self.assertEqual((s["musics"], s["sounds"], s["chests"], s["doors"]), ([5], [0x85], [[1, 5, 7], [4, 1, 13]], [[4, 3, 2]]),
                         "the doors and chests the port noted, and those of a savestate's map")
        self.assertEqual(s["story"], ["bridge", "dragonlord", "gwaelin", "gwaelin_back", "passage"], "everything played: the logs, the port's flags")
        self.assertEqual(s["items"], [0, 13, 14, 18, 32], "the items owned: the port's facts (Erdrick's armour, the rainbow drop, a key), the logs' equipment")
        bits = base64.b64decode(s["world"])
        bit = lambda x, y: bool(bits[(y * P.WORLD + x) >> 3] & (0x80 >> ((y * P.WORLD + x) & 7)))
        self.assertTrue(bit(0, 0) and bit(60 - 5, 60) and bit(60 + 3, 60 + 4))     # (5 blocks around the hero)
        self.assertFalse(bit(60 + 6, 60) or bit(60 + 4, 60 + 4) or bit(30, 30))

    def test_the_play_tabs_choices(self):
        """The game mode (the speedrun mode, the normal game timed), the best time of each game (within the rules, over; a run
        given up: none), the play time."""
        from hub import ports
        rules = self.data / "savestates" / ROM / "rules"
        rules.mkdir(parents=True)
        run = lambda end, broken=(): {"time": end or 50.0, "end": end, "broken": list(broken), "started": "2026-12-01 10:00:00"}     # noqa: E731
        for name, doc in {"a": {"speedrun": run(120.0)}, "b": {"speedrun": run(90.0, ["savestate"])}, "c": {"speedrun": run(None)},
                          "d": {"speedrun": run(300.0), "mode": "normal"}, "e": {"speedrun": dict(run(60.0), abandoned=True)}}.items():
            (rules / f"{name}.json").write_text(json.dumps(doc))
        (self.data / "play_time.json").write_text(json.dumps({"format": 1, "seconds": 3725.5}))
        settings = self.data / "settings.json"
        settings.write_text(json.dumps({"play": {"mode": "enhanced", "speedrun": True}}))
        with mock.patch.object(ports, "_port", lambda key: ("dw", [], settings, None)):
            self.assertEqual(P.play_options("nes", "dq1"), {"mode": "enhanced", "speedrun": True, "timed": True, "key": "enhanced_speedrun", "resume": None,
                                                            "best": {"enhanced": 120.0, "normal": 300.0}, "runs": P.speedruns("nes", "dq1"), "played": 3725.5})
            ports.set_setting("nes/dq1", "play.mode", "normal"); ports.set_setting("nes/dq1", "play.speedrun", False)
            self.assertEqual(P.play_options("nes", "dq1")["key"], "normal")
        self.assertIsNone(P.play_options("mobile", "dq7"))

    def test_continue_goes_on_from_the_newest_save(self):
        """The newest log the game would load, of the mode played alone (hub/progress.py _resume)."""
        with tempfile.TemporaryDirectory() as folder:
            data = Path(folder)
            for name, at in (("data1.dat", 100), ("data5.dat", 300), ("data2.dat", 400), ("normal/data1.dat", 900)):
                f = data / "saves" / "dq5" / name
                f.parent.mkdir(parents=True, exist_ok=True)
                f.write_bytes(b"log")
                os.utime(f, (at, at))
            uid = lambda path, mtime, game: None if path.endswith("data2.dat") else 7          # noqa: E731 (data2: not a log)
            with mock.patch.object(P, "DQ456_DATA", data), mock.patch.object(P, "_dq456_uid", uid), mock.patch.object(P, "_dq456_hero", lambda *a: "Abel"):
                self.assertEqual(P._resume("dq5", "enhanced"), {"slot": 5, "hero": "Abel", "chapter": None, "time": 300})
                self.assertEqual(P._resume("dq5", "normal")["slot"], 1)
                self.assertIsNone(P._resume("dq5", "normal_speedrun"))

    def test_the_play_tabs_choices_dq4(self):
        """The dq456 port's: its flat settings, its rules' files in data/saves/dq4/rules, its running time beside them; a DQ IV run's key moments."""
        from hub import ports
        saves = self.data / "dq456" / "saves" / "dq4"
        (saves / "rules").mkdir(parents=True)
        run = {"time": 4000.0, "end": 3990.5, "broken": [], "started": "2026-12-01 10:00:00", "hero": "Solo",
               "moments": {"chapter_2": {"time": 1800.0, "name": "Chapitre 2"}, "chapter_1": {"time": 600.0, "name": "Chapitre 1"}, "x": None}}
        (saves / "rules" / "0000abcd.json").write_text(json.dumps({"speedrun": run, "mode": "enhanced"}))
        (saves / "rules" / "0000abce.json").write_text(json.dumps({"speedrun": dict(run, end=100.0, broken=["accelerator"])}))
        (saves / "normal_speedrun" / "rules").mkdir(parents=True)                # (each game mode its saves and rules, timed or not)
        (saves / "normal_speedrun" / "rules" / "0000abcf.json").write_text(json.dumps({"speedrun": dict(run, end=3000.0), "mode": "normal"}))
        (saves / "data2.dat").write_bytes(b"x"); (saves / "normal_speedrun" / "data1.dat").write_bytes(b"x")
        (saves / "play_time.json").write_text(json.dumps({"format": 1, "seconds": 7200.0}))
        settings = self.data / "dq456" / "settings.json"
        settings.write_text(json.dumps({"play_mode": "normal", "play_speedrun": True}))
        with mock.patch.object(P, "DQ456_DATA", self.data / "dq456"), mock.patch.object(ports, "_port", lambda key: ("dq456", [], settings, None)):
            self.assertEqual(P.play_options("mobile", "dq4"), {"mode": "normal", "speedrun": True, "timed": True, "key": "normal_speedrun", "resume": None,
                                                               "best": {"enhanced": 3990.5, "normal": 3000.0}, "runs": P.speedruns("mobile", "dq4"), "played": 7200.0})
            runs = P.speedruns("mobile", "dq4")
            self.assertEqual([r["id"] for r in runs], ["0000abcd", "0000abce", "0000abcf"]); self.assertEqual([(m["name"], m["time"]) for m in runs[0]["moments"]], [("Chapitre 1", 600.0), ("Chapitre 2", 1800.0)])
            logs = P.saves("mobile", "dq4")["adventures"]
            self.assertEqual([(a["id"], a["log"], a["mode"]) for a in logs], [("slot2", 2, "enhanced")], "the normal game, timed or not: no bonus")
            o = P.play_options("mobile", "dq6")                        # (the same options: its own saves)
            self.assertEqual((o["mode"], o["speedrun"], o["timed"], o["key"], o["played"]), ("normal", True, True, "normal_speedrun", None))
            from hub import library
            self.assertEqual([n for _, n in library.save_files("mobile", "dq4")], ["data1.dat"])          # (the export: the mode played's)
            self.assertEqual([n for _, n in library.save_files("mobile", "dq4", "enhanced")], ["data2.dat"])
            self.assertRaises(ValueError, library.save_files, "mobile", "dq4", "../x")
            self.assertEqual(runs[0]["hero"], "Solo")
            ports.set_setting("mobile/dq4", "play.mode", "enhanced"); ports.set_setting("mobile/dq4", "play.speedrun", False)
            self.assertEqual(json.loads(settings.read_text()), {"play_mode": "enhanced", "play_speedrun": False})
            self.assertRaises(ValueError, ports.set_setting, "mobile/dq4", "play.mode", "speedrun")          # (an option)
            settings.write_text(json.dumps({"play_mode": "speedrun"}))
            self.assertEqual(P.play_options("mobile", "dq4")["key"], "normal_speedrun")          # (the speedrun mode until then)

    def test_the_saves_for_the_maps(self):
        record = bytearray(32)
        record[P.LOG_MODS] = 0x08                            # the rainbow bridge
        record[P.LOG_PLAYER] = 0x01                          # carrying Gwaelin
        ram = {P.MAP_NUMBER: 4, P.CHAR_X: 11, P.CHAR_Y: 26, P.RAM_EQUIPMENT: 0x20, P.RAM_STORY: 0x04}
        write(self.data, logs=[(0, bytes(record))], state={"ram": ram, "cart": {P.TREASURES: 1, P.TREASURES + 1: 13, P.CHAR_DIRECTION: 3}})
        out = P.saves("nes", "dq1")
        self.assertEqual(out["latest"], ["0a0b0c0d", "slot3"])
        [adventure] = out["adventures"]
        self.assertEqual((adventure["id"], adventure["log"]), ("0a0b0c0d", 1))
        king, slot = adventure["saves"]
        self.assertEqual((king["id"], king["time"]), ("king", 100.0))
        self.assertEqual(king["state"], {"map": P.THRONE_ROOM, "x": 3, "y": 4, "dir": "up", "look": "hero_gwaelin", "story": ["bridge", "gwaelin"]})
        self.assertEqual(slot["state"], {"map": 4, "x": 11, "y": 26, "dir": "left", "look": "hero_weapon", "story": ["dragonlord"]})
        explored = adventure["explored"]                                 # (its maps: the logs' flags and the savestate's map)
        self.assertEqual((explored["maps"], explored["chests"], explored["doors"]), ([4, P.SWAMP_CAVE], [[4, 1, 13]], []))     # (Gwaelin carried: the swamp cave)
        self.assertEqual(P.seen("nes", "dq1")["story"], ["bridge", "dragonlord", "gwaelin"], "the log's and the savestate's")
        self.assertEqual(adventure["story"], ["bridge", "dragonlord", "gwaelin"], "the adventure's: the most advanced of its saves")
        for mode in ("normal", "normal_speedrun", "enhanced_speedrun"):      # (another game mode's battery save: its adventures too,
            (self.data / "saves" / mode).mkdir()                             # but the normal game's, timed or not)
            (self.data / "saves" / mode / f"{ROM}.sav").write_bytes((self.data / "saves" / f"{ROM}.sav").read_bytes())
        ids = [(a["id"], a["log"], a["mode"]) for a in P.saves("nes", "dq1")["adventures"]]
        self.assertEqual(ids, [("0a0b0c0d", 1, "enhanced"), ("enhanced_speedrun.log1", 1, "enhanced_speedrun")])
        rules = self.data / "savestates" / ROM / "rules"                     # (an adventure of the normal game: its savestates neither)
        rules.mkdir()
        (rules / "0a0b0c0d.json").write_text(json.dumps({"mode": "normal", "speedrun": {"time": 5.0}}))
        self.assertEqual(P.seen("nes", "dq1")["story"], ["bridge", "gwaelin"])
        self.assertEqual([s["id"] for s in P.saves("nes", "dq1")["adventures"][0]["saves"]], ["king"])

    def test_the_hero_of_each_save(self):
        """The battles' hero: a savestate's as its RAM holds him, a log's as the game makes him when it continues (LoadStats)."""
        tables = {"levels": [0, 7, 23] + [60000] * 27, "stats": [[4, 4, 15, 0, 0, 0], [5, 4, 22, 0, 0, 0], [7, 6, 24, 5, 0, 1]] + [[9] * 6] * 27,
                  "weapons": [0, 2, 4, 10, 15, 20, 28, 40], "armors": [0, 2, 4, 10, 16, 24, 24, 28], "shields": [0, 4, 10, 20]}
        record = bytearray(32)
        record[0], record[2], record[P.LOG_BAG], record[P.LOG_HERBS] = 30, 120, 0x45, 2      # (level 3; 120 gold; a scale and a flute)
        record[P.LOG_EQUIPMENT], record[P.LOG_MODS] = 0x20 | 0x04 | 0x01, 0x10                # (a club, clothes, a small shield; the scale worn)
        record[14:18] = bytes([0x24, 0x24, 0x24, 0x29])     # (the name's sum $95: the MP and the agility lowered, a bonus of 1)
        ram = {P.MAP_NUMBER: 1, 0xC7: 12, 0xCC: 40, 0xCA: 70, P.RAM_SPELLS: 0x0F, P.RAM_MODS: 0x01, P.RAM_BAG: 0x10, 0xBC: 0x34, 0xBD: 0x12}
        write(self.data, logs=[(0, bytes(record))], state={"ram": ram})
        with mock.patch.object(P, "_hero_tables", lambda key: tables):
            log, played = P.saves("nes", "dq1")["adventures"]          # (another name in the log: another adventure)
        king, slot = log["saves"][0]["hero"], played["saves"][0]["hero"]
        self.assertEqual({k: king[k] for k in ("level", "strength", "agility", "max_hp", "max_mp", "attack", "defense", "spells", "gold", "items", "herbs")},
                         {"level": 3, "strength": 7, "agility": 6, "max_hp": 24, "max_mp": 5, "attack": 9, "defense": 3 + 2 + 4 + 2,
                          "spells": 1, "gold": 120, "items": [5, 4], "herbs": 2})
        self.assertEqual((slot["level"], slot["attack"], slot["max_hp"], slot["spells"], slot["gold"], slot["items"]), (12, 40, 70, 0x10F, 0x1234, [1]))
        self.assertFalse(played["cheated"])

    def test_dragon_quest(self):
        """The Famicom's game: its own file of what was seen; its savestates' doors and chests in the zero page, its hero's
        name in kana, facing down."""
        ram = {P.MAP_NUMBER: 4, P.CHAR_X: 11, P.CHAR_Y: 26, P.TREASURES_JP: 1, P.TREASURES_JP + 1: 13, P.DOORS_JP: 2, P.DOORS_JP + 1: 3,
               P.NAME_JP: 0x0A, P.NAME_JP + 1: 0x0B, P.NAME_JP + 2: 0x5F, P.NAME_JP + 3: 0x5F}
        write(self.data, state={"ram": ram}, seen={"enemies": [3]}, seen_file="progress-ja.json")
        self.assertEqual(P.seen("nes", "dq1")["enemies"], [])
        s = P.seen("famicom", "dq1")
        self.assertEqual((s["enemies"], s["chests"], s["doors"]), ([3], [[4, 1, 13]], [[4, 2, 3]]))
        [adventure] = P.saves("famicom", "dq1")["adventures"]
        self.assertEqual((adventure["hero"], adventure["saves"][0]["state"]["dir"]), ("あい", "down"))


class BonusTest(unittest.TestCase):
    """Bonus's points (hub/bonus.py): the port's achievements give them, the bonuses cost them, all of one paying for all of the
    other but the maps; a purchase, its points short; the progression's reset (the port's file: a reset mark, the hub's emptied)."""
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.data = Path(self.tmp.name)
        for p in (mock.patch.object(P, "DW_DATA", self.data / "port"), mock.patch.object(P, "DQ456_DATA", self.data / "dq456"), mock.patch.object(P.sources, "DATA", self.data / "hub")):
            p.start()
            self.addCleanup(p.stop)
        self.addCleanup(self.tmp.cleanup)
        (self.data / "port").mkdir()

    def test_everything_to_buy(self):
        for key in ("nes/dq1", "famicom/dq1"):
            kinds = [b.split(".")[0] for b in B.PRICES[key]]
            self.assertEqual({k: kinds.count(k) for k in B.ITEMS}, {"map": 29, "enemy": 40, "music": 26, "sound": 22, "tile": 39, "char": 16, "item": 33})
            self.assertLess(sum(v for b, v in B.PRICES[key].items() if b.split(".")[0] not in B.ITEMS), B.achievements().TOTAL,
                            "the achievements pay for the tabs and the walkthrough")
        for key in B.PRICES:                                      # (one price list, whatever the game)
            self.assertEqual({b: B.PRICES[key].get(b) for b in B.TABS}, B.TABS, key)
            self.assertIn(key, B.POINTS_NAMES)
        self.assertIsNone(B.state("mobile", "dq7"))

    def test_the_loading_slime(self):
        """The loading screens' slime, one of those made, drawn by game then by its weight; other files left out."""
        import hub
        folder = self.data / "slimes"
        folder.mkdir()
        self.assertIsNone(hub.pick_slime(str(folder)))
        for name in ("slime-dq4-0-x4.png", "slime-dq4-68-x4.png", "slime-dq5-999-x4.png", "slime-dq4-slime.png", "other.png", "slime-nes-dq1-16-x6.png", "slime-nes-dq1-2-x6.png", "slime-dq4-12.png"):
            (folder / name).write_bytes(b"x")
        drawn = {Path(hub.pick_slime(str(folder))).name for _ in range(200)}
        self.assertEqual(drawn, {"slime-dq4-0-x4.png", "slime-dq4-68-x4.png", "slime-nes-dq1-16-x6.png"})

    def test_the_logs_shown(self):
        """The adventure logs alone in the menus, an automatic save (4, 5) in place of the log whose adventure it holds."""
        folder = self.data / "dq456" / "saves" / "dq4"
        folder.mkdir(parents=True)
        for n in (1, 2, 4, 5):
            (folder / f"data{n}.dat").write_bytes(b"x")
        uids = {"data1.dat": 7, "data2.dat": 8, "data4.dat": 9, "data5.dat": 8}
        with mock.patch.object(P, "DQ456_DATA", self.data / "dq456"), mock.patch.object(P, "_dq456_uid", lambda path, mtime, game: uids[Path(path).name]):
            self.assertEqual([(n, k) for _, n, k, _ in P._dq456_shown("dq4")], [(1, 1), (2, 5)])

    def test_dq4_dq5_dq6_the_same_rules(self):
        """What DQ IV, V and VI have follows Dragon Warrior's rules: their sounds to buy, free once heard in the enhanced game; the points'
        reset; DQ IV's battles, fought by its port, counted as the hub's are: 10 points a battle lost alone, at most those left then; a cheat used in a log's adventure known."""
        folder = self.data / "dq456" / "saves"
        with mock.patch.object(P, "DQ456_DATA", self.data / "dq456"), mock.patch.dict(B._tracks, {f"mobile/{g}": {"music.1": 10, "sound.300": 5} for g in ("dq4", "dq5", "dq6")}):
            for game in ("dq4", "dq5", "dq6"):
                (folder / game).mkdir(parents=True)
                self.assertIsNotNone(P.stamp("mobile", game))
                (folder / game / "progress.json").write_text(json.dumps({"musics": [1]}))
                s = B.state("mobile", game)
                self.assertEqual((s["points_name"], s["prices"]["music.1"], s["prices"]["sound.300"], s["free"], s["left"]), (game.upper() + "M", 10, 5, ["music.1"], 0))
                with self.assertRaises(ValueError):
                    B.buy("mobile", game, "sound.300")                           # (no points)
                B.reset("mobile", game); self.assertEqual(B.state("mobile", game)["free"], [])
            self.assertEqual(([len(B.state("mobile", g)["achievements"]) for g in ("dq5", "dq6")], B.state("mobile", "dq6")["journal"]), ([105, 114], None))
            port = folder / "dq4" / "progress.json"
            noted = lambda **battles: port.write_text(json.dumps({"achievements": {"prologue": 1.0}, **battles}))          # noqa: E731
            noted(); self.assertFalse(B.unsettled("mobile", "dq4"))
            noted(duels={"lost": 2}); self.assertTrue(B.unsettled("mobile", "dq4")); B.settle("mobile", "dq4")
            self.assertEqual((B.state("mobile", "dq4")["left"], B.unsettled("mobile", "dq4")), (0, False), "5 points: no more lost")
            noted(duels={"lost": 2}, rush={"points": 40, "runs": 1}); B.settle("mobile", "dq4")
            self.assertEqual(B.state("mobile", "dq4")["left"], 40, "what was not lost then is not owed")
            noted(duels={"lost": 3}, rush={"points": 40, "runs": 1}); B.settle("mobile", "dq4")
            h = B.history("mobile", "dq4")
            self.assertEqual((h["left"], [(e["kind"], e["points"]) for e in h["entries"]]), (30, [("duel", -10), ("rush", 40), ("duel", -5), ("ach", 5)]))
            self.assertTrue(all(e["at"] for e in h["entries"]))
            noted(duels={"lost": 3}, rush={"points": 40, "runs": 1, "heals": 15}); B.settle("mobile", "dq4")
            self.assertEqual((B.state("mobile", "dq4")["left"], B.history("mobile", "dq4")["entries"][0]["kind"]), (15, "rush.heal"), "a rush's healing, paid in the port")
            log = folder / "dq4" / "data1.dat"; log.write_bytes(b"")
            self.assertFalse(P.saves("mobile", "dq4")["adventures"][0]["cheated"])
            from dq456_pc.persistence import logfile_format as LF
            plain = bytearray(LF.LOGFILE_SIZE); struct.pack_into("<2I", plain, 0, LF.MAGIC1, LF.MAGIC2); struct.pack_into("<I", plain, LF.UID_OFFSET, 0xABCD)
            log.write_bytes(LF.decrypt(bytes(plain))); os.utime(log, (5, 5))
            (folder / "dq4" / "rules").mkdir(); (folder / "dq4" / "rules" / "0000abcd.json").write_text(json.dumps({"cheated": True}))
            self.assertTrue(P.saves("mobile", "dq4")["adventures"][0]["cheated"])

    def test_dq4_achievements(self):
        """Dragon Quest IV's (the dq456 port's progress.json, its language files, the descriptions with the game's names the port keeps): DQ4M, the monsters met free, its
        content hidden until Psaro is defeated, a counted one's total in its text; the reset gives the port its mark."""
        folder = self.data / "dq456" / "saves" / "dq4"
        folder.mkdir(parents=True)
        (folder / "progress.json").write_text(json.dumps({"format": 1, "achievements": {"prologue": 1.0, "jackpot": 2.0}, "unearned": {"metal_king": 3.0},
                                                          "facts": {"counts": {"treasures": 150}, "joined": [3], "chapter": 3, "owned": [111]}, "texts": {"fr-fr": {"healie": "Faire rejoindre Healie", "treasure_c": "Trouver 100 trésors"}},
                                                          "rush": {"points": 40, "runs": 2}, "musics": [1, 14], "sounds": [300], "maps": ["ev01"], "enemies": [5]}))
        with mock.patch.object(P, "DQ456_DATA", self.data / "dq456"):
            B.settle("mobile", "dq4")
            s = B.state("mobile", "dq4", "fr-fr")
            a = {x["id"]: x for x in s["achievements"]}
            self.assertEqual((s["points_name"], s["journal_texts"], s["finished"], s["earned"], s["total"]), ("DQ4M", "gl.journal.dq4", False, 5 + 15 + 40, B.achievements("mobile/dq4").TOTAL)); self.assertEqual(s["rush"], 40)
            self.assertEqual((a["healie"]["desc"], a["prologue"]["name"], a["metal_king"]["unearned"]), ("Doc le médigluant rejoint Ragnar", "Ainsi commence l'histoire", 3.0))
            self.assertEqual([a[n]["desc"] for n in ("treasure_c", "chapter_1", "level_20")], ["Trouver 100 trésors", "Terminer le chapitre 1", "Atteindre le niveau 20 avec le héros"])
            self.assertEqual([n for n, x in a.items() if not x["desc"]], ["treasure_b", "treasure_a"], "each its description, without the port having run")
            self.assertEqual(a["treasure_c"]["progress"], (100, 100)); self.assertIn("167", a["collector"]["desc"])
            self.assertEqual([a[n]["section"] for n in ("prologue", "chapter_1", "castle_escape", "swift")], ["chapter_1", "chapter_1", "chapter_2", "feats"])
            self.assertEqual((a["level_20"]["progress"], a["spells_kiryl"]["desc"]), ((0, 20), "Apprendre les 13 sorts de Kiryl"))
            self.assertEqual(s["prices"]["ach.psaro"], B.ACHIEVEMENT_PRICE)
            self.assertEqual(s["free"], ["enemy.5", "music.1", "music.14", "sound.300", "item.111"])
            self.assertEqual((s["prices"]["journal"], s["prices"]["journal.estark"], type(s["names"])), (20, 20, dict))
            seen = P.seen("mobile", "dq4")
            self.assertEqual((seen["musics"], seen["sounds"], seen["maps"], seen["enemies"], seen["sound_base"], seen["achievements"], seen["items"]),
                             ([1, 14], [300], ["ev01"], [5], 0, ["jackpot", "prologue"], [111]))
            with mock.patch.dict(B._tracks, {"mobile/dq4": {"music.1": 10, "music.2": 10, "sound.300": 5}}):
                p = B.state("mobile", "dq4")["prices"]
                self.assertEqual((p["music.2"], p["sound.300"]), (10, 5))
            B.reset("mobile", "dq4"); self.assertIn("reset", json.loads((folder / "progress.json").read_text()))

    def test_the_published_edition(self):
        """Hub/edition.py prd: nothing to spend, every tab open, the achievements' points alone, their texts and the journal's steps
        revealed for free, the jukebox whole once the last hidden boss is beaten (the glossary: what was met only), the quizzes' best scores."""
        port = self.data / "port" / "progress.json"
        port.write_text(json.dumps({"achievements": {"bestiary": 2.0}, "facts": {"defeated": [0]}}))
        P._hub_write("nes", "dq1", {"rush": {"points": 50, "fees": 5}, "quiz": {"points": 9}, "bought": {"battles": 1.0}, "paid": {"battles": 100}})
        with mock.patch.object(B.edition, "PRD", True):
            s = B.state("nes", "dq1")
            self.assertFalse(set(B.TABS) & set(s["prices"]) or "journal" in s["prices"], "every tab open")
            self.assertEqual((set(s["prices"].values()), s["spent"], s["earned"], s["left"]), ({0}, 0, s["left"], B.achievements().POINTS["bestiary"]))
            for b in ("enemy.3", "ach.dragonlord"):               # (met in the game only; revealed by the page)
                with self.assertRaises(LookupError):
                    B.buy("nes", "dq1", b)
            self.assertEqual((s["bought"], s["spent"]), ({}, 0), "bought before: not counted")
            self.assertNotIn("music.5", B.state("nes", "dq1")["free"])
            port.write_text(json.dumps({"achievements": {"bestiary": 2.0, "dragonlord": 3.0}}))
            free = set(B.state("nes", "dq1")["free"])
            self.assertLessEqual({b for b in s["prices"] if b.startswith(("music.", "sound."))}, free, "the last boss beaten: the jukebox whole")
            self.assertFalse({b for b in s["prices"] if b.startswith(("enemy.", "item."))} & free, "the glossary: what was met only")
            for good in (3, 5, 4):
                r = B.quiz_end("nes", "dq1", 5, good, module="sound")
            self.assertEqual(([x[0] for x in r["quiz_scores"]["sound"]], r["left"]), ([B.quiz_points(5, 5), B.quiz_points(5, 4), B.quiz_points(5, 3)], r["earned"]))
            with self.assertRaises(LookupError):
                B.rush_start("nes", "dq1", 0)
            self.assertEqual([e["kind"] for e in B.history("nes", "dq1")["entries"]], ["ach", "ach"])

    def test_buy_and_reset(self):
        (self.data / "port" / "progress.json").write_text(json.dumps({"achievements": {"dragonlord": 1.0, "bestiary": 2.0, "level_30": 3.0},
                                                                          "facts": {"defeated": [0, 1, 2]}}))
        s = B.state("nes", "dq1", "fr-fr")
        self.assertEqual((s["earned"], s["left"]), (190, 190))
        self.assertEqual(next(a for a in s["achievements"] if a["id"] == "dragonlord")["name"], "La lumière revient")
        self.assertEqual(next(a for a in s["achievements"] if a["id"] == "collector")["progress"], (0, 33))
        self.assertEqual((s["prices"]["battles"], B.prices("nes/dq1")["battles"], s["reveal"]), (75, 100, 4), "finished: 25 % off")
        s = B.buy("nes", "dq1", "battles")
        self.assertEqual((s["spent"], s["left"], list(s["bought"])), (75, 115, ["battles"]))
        s = B.buy("nes", "dq1", "jukebox")
        self.assertEqual(s["left"], 115 - 23)
        hub = P._hub("nes", "dq1")
        P._hub_write("nes", "dq1", {**hub, "rush": {"fees": 90}})
        with self.assertRaises(ValueError):
            B.buy("nes", "dq1", "designer")                       # (23: 2 left)
        P._hub_write("nes", "dq1", {**hub, "bought": {**hub["bought"], "messages": 1.0}})
        s2 = B.state("nes", "dq1")
        self.assertEqual(("designer" in s2["bought"], s2["spent"]), (True, 75 + 23 + 60), "the messages bought: the Designer, as it cost then")
        self.assertTrue(s["finished"])                            # (the Dragonlord defeated: the game finished)
        self.assertTrue(all("ach." + x["id"] in s["free"] for x in s["achievements"]), "every achievement shown, free")
        P._hub_write("nes", "dq1", {**hub, "paid": {"battles": 75}})
        self.assertEqual(B.state("nes", "dq1")["spent"], 75 + 30, "bought before what was paid was kept: its price then")
        P._hub_write("nes", "dq1", {**hub, "bought": {**hub["bought"], "resources": 1.0}})
        self.assertEqual(B.state("nes", "dq1")["spent"], 75 + 23, "the Resources, removed: given back")
        P._hub_write("nes", "dq1", hub)
        self.assertEqual((B.rush_heal("nes", "dq1", 4)["spent"], B.rush_heal("nes", "dq1", 5)["spent"]), (75 + 23 + 5, 75 + 23 + 5 + 10), "a rush's healing: 5 more every 5 battles")
        P._hub_write("nes", "dq1", hub)
        port = self.data / "port" / "progress.json"
        doc = json.loads(port.read_text())
        port.write_text(json.dumps({**doc, "unearned": {"dragonlord": 4.0, "level_10": 5.0}}))
        s = B.state("nes", "dq1")                                 # (obtained with a cheat: no points, the game finished all the same)
        self.assertEqual((s["finished"], next(a for a in s["achievements"] if a["id"] == "level_10")["unearned"], s["earned"]), (True, 5.0, 190))
        self.assertIsNone(next(a for a in s["achievements"] if a["id"] == "dragonlord")["unearned"], "obtained with points: done")
        free = B.state("nes", "dq1")["free"]
        self.assertEqual(len([b for b in free if b.split(".")[0] in ("tile", "char")]), 39 + 16, "and every block and character of the Designer")
        self.assertLessEqual({b for b in s["prices"] if b.startswith("map.")}, set(free), "and every map")
        port.write_text(json.dumps(doc))
        # a rush (his rules): the battle at position k gives 5 x k, a step every 5 secures them; stopped there or at its end:
        # all of them; dead or given up: half of the last step's; healed at each battle: half, at each step: three quarters
        self.assertEqual([B.rush_points(n, "none") for n in (1, 2, 5, 7)], [5, 15, 75, 140])
        self.assertEqual((B.rush_kept(7, "out", "none"), B.rush_kept(4, "out", "none"), B.rush_kept(10, "stop", "each")), (37, 0, 137))
        self.assertEqual((B.rush_points(10, "five"), B.rush_points(10, "none", True)), (206, 412))   # (shuffled: x1.5)
        s = B.rush_end("nes", "dq1", 5, "stop")
        self.assertEqual((s["gained"], s["rush"], s["left"]), (75, 75, 167))
        rules = self.data / "port" / "savestates" / ROM / "rules"
        rules.mkdir(parents=True)
        (rules / "0a0b0c0d.json").write_text(json.dumps({"cheated": True}))
        with mock.patch.object(P, "_rom_name", lambda key: ROM):
            self.assertEqual(B.rush_end("nes", "dq1", 5, "stop", adventure="0a0b0c0d")["gained"], 0, "a hero who cheated: no points")
        with self.assertRaises(LookupError):
            B.rush_end("nes", "dq1", 7, "stop")                   # (no stop between two steps)
        # a quiz's set: a point a question; 5 a right answer (6 answers to choose from: x1.25, 9: x1.5), all of them right x1.5
        with self.assertRaises(ValueError):
            B.quiz_start("nes", "dq1", 5)                         # (the quizzes bought first: their tab)
        before = B.buy("nes", "dq1", "quiz")["left"]
        self.assertEqual(B.quiz_start("nes", "dq1", 5)["left"], before - 5)
        self.assertEqual(B.quiz_end("nes", "dq1", 5, 5)["gained"], 37)
        self.assertEqual((B.quiz_end("nes", "dq1", 5, 5, timer=30)["gained"], B.quiz_points(5, 5, 3, 5)), (46, 93), "timed: x1.25 to x2.5")
        with self.assertRaises(LookupError):
            B.quiz_end("nes", "dq1", 5, 5, timer=4)
        with self.assertRaises(ValueError):
            B.quiz_start("nes", "dq1", 5, "sound")                # (another module: 20 more)
        B.buy("nes", "dq1", "quiz.sound")
        B.quiz_start("nes", "dq1", 5, "sound")
        self.assertEqual(B.quiz_end("nes", "dq1", 10, 7)["gained"], 35)
        self.assertEqual((B.quiz_points(10, 7, 6), B.quiz_points(15, 15, 9)), (43, 168))
        with self.assertRaises(LookupError):
            B.quiz_start("nes", "dq1", 7)
        before = B.state("nes", "dq1")["left"]
        s = B.rush_start("nes", "dq1", 30)                        # (a rush paid first, as at the casino)
        self.assertEqual(s["left"], before - 30)
        with self.assertRaises(ValueError):
            B.rush_start("nes", "dq1", s["left"] + 1)
        with self.assertRaises(LookupError):
            B.rush_end("nes", "dq1", [40], "end")
        left = B.state("nes", "dq1")["left"]                     # (a hidden achievement seen: 5 points; finished: free already)
        self.assertEqual(B.prices("nes/dq1")["ach.level_10"], 5)
        s = B.buy("nes", "dq1", "ach.level_10")
        self.assertEqual((s["left"], "ach.level_10" in s["bought"]), (left, False))
        left = B.state("nes", "dq1")["left"]                     # (a map's thing revealed: 5 points, once; finished: 4)
        self.assertEqual(B.reveal("nes", "dq1", "4:chest:1,13")["left"], left - 4)
        s = B.reveal("nes", "dq1", "4:chest:1,13")
        self.assertEqual((s["left"], s["revealed"]), (left - 4, ["4:chest:1,13"]), "known: free")
        s = B.duel_lost("nes", "dq1")                             # (the hero dead in a battle alone: 10 points, at most those left)
        self.assertEqual((s["lost"], s["left"]), (10, left - 14))
        B.rush_start("nes", "dq1", s["left"] - 3)
        self.assertEqual((B.duel_lost("nes", "dq1")["lost"], B.duel_lost("nes", "dq1")["left"]), (3, 0))
        h = B.history("nes", "dq1")                               # (the points' history: everything, adding up to what is left)
        self.assertEqual(sum(e["points"] for e in h["entries"]), h["left"])
        self.assertTrue({"ach", "buy", "quiz", "quiz.fee", "rush.fee", "reveal", "duel"} <= {e["kind"] for e in h["entries"]})
        self.assertEqual([e["at"] is None for e in h["entries"]], sorted(e["at"] is None for e in h["entries"]), "newest first, the undated last")
        s = B.reset("nes", "dq1")
        self.assertEqual((s["earned"], s["bought"], s["rush"]), (0, {}, 0))
        self.assertIn("reset", json.loads((self.data / "port" / "progress.json").read_text()))
        B.progress._hub_write("nes", "dq1", {"rush": {"points": 40, "fees": 10}})   # (kept before the history: undated, what it came to)
        self.assertEqual([(e["kind"], e["at"], e["points"]) for e in B.history("nes", "dq1")["entries"]], [("rush", None, 40), ("rush.fee", None, -10)])

    def test_what_playing_gives(self):
        port = self.data / "port" / "progress.json"
        port.write_text(json.dumps({"maps": [5, 0x1C], "enemies": [1], "sounds": [0x85]}))
        self.assertEqual(B.state("nes", "dq1")["free"], ["map.5", "map.28", "enemy.1", "sound.6", "char.hero"], "what was met playing: free")

    def test_the_journal(self):
        """The walkthrough becomes a journal: the steps the adventure played last did (its record), when,
        the next one; its history 30 points, each next step 20, bought again for each new one."""
        rules = self.data / "port" / "savestates" / ROM / "rules"
        rules.mkdir(parents=True)
        with mock.patch.object(P, "_rom_name", lambda key: ROM):
            j = B.journal("nes", "dq1")
            self.assertEqual((j["adventure"], j["next"], len(j["steps"])), (None, "throne", len(B.DW_JOURNAL)), "nothing played: the first step")
            (rules / "aaaa0001.json").write_text(json.dumps({"achievements": {
                "facts": {"owned": ["key", "weapon.2", "item.13"], "flags": {"player": 0x08, "story": 0, "mods": 0}},
                "explored": {"maps": [5, 4, 1, 8, 9]}, "times": {"flags.player.8": 100, "owned.item.13": 300, "maps.9": 200}}}))
            (rules / "aaaa0002.json").write_text(json.dumps({"cheats": False}))         # (written later, nothing done: not an adventure's record)
            j = B.journal("nes", "dq1")
            steps = {x["id"]: x for x in j["steps"]}
            self.assertEqual(j["adventure"], "aaaa0001")
            self.assertEqual([x["id"] for x in j["steps"] if x["done"]], ["throne", "equip", "garinham", "harp", "staff"],
                             "the staff of rain: the harp traded for it")
            self.assertEqual((steps["throne"]["at"], steps["harp"]["at"], steps["equip"]["at"]), (100, 300, None), "when (the harp: as the staff came)")
            self.assertEqual((steps["tablet"]["passed"], steps["flute"]["passed"], steps["rimuldar"]["passed"]), (True, False, True),
                             "Erdrick's cave left for Garinham; keys found elsewhere")
            self.assertEqual(j["next"], "flute")
            self.assertEqual((B.journal("nes", "dq1", "aaaa0002")["next"], B.journal("nes", "dq1", "aaaa0002")["adventure"]), ("throne", "aaaa0002"),
                             "the adventure chosen: its own steps")
            s = B.state("nes", "dq1")
            self.assertEqual((s["prices"]["journal"], s["prices"]["journal.flute"], s["journal"]["next"], s["journal_texts"]), (20, 20, "flute", "gl.journal"))
            with self.assertRaises(ValueError):
                B.buy("nes", "dq1", "journal.flute")              # (no points)

    def test_dq4_journal(self):
        """Dragon Quest IV's (the walkthrough made Dragon Warrior's journal): the steps its story switches tell, the adventure
        named after the log that holds it; every step told in every language."""
        folder = self.data / "dq456" / "saves" / "dq4"
        (folder / "rules").mkdir(parents=True)
        (folder / "data2.dat").write_bytes(b"")
        with mock.patch.object(P, "DQ456_DATA", self.data / "dq456"), mock.patch.object(P, "_dq456_uid", lambda *log: 0xABCD):
            self.assertEqual((B.journal("mobile", "dq4")["adventure"], B.journal("mobile", "dq4")["next"]), (None, "prologue"))
            (folder / "rules" / "0000abcd.json").write_text(json.dumps({"achievements": {
                "facts": {"joined": [3, "3@1"], "switches": [51, 57, 60, 84], "chapter": 2}, "times": {"joined.3": 100, "switches.60": 300, "chapter.2": 400}}}))
            j = B.journal("mobile", "dq4")
            steps = {x["id"]: x for x in j["steps"]}
            self.assertEqual((j["adventure"], j["next"], len(steps)), ("slot2", "kung", len(B.DQ4_JOURNAL)))
            self.assertEqual([x["id"] for x in j["steps"] if x["done"]], ["prologue", "talaria", "pawn", "children", "escape"])
            self.assertEqual([steps[n]["at"] for n in ("prologue", "talaria", "pawn", "children")], [100, None, 300, 400])
            self.assertEqual([x["id"] for x in j["steps"] if x["passed"]], ["angus", "agnes", "healie"], "optional, or the next chapter begun")
            self.assertEqual((B.journal("mobile", "dq4", "slot2")["next"], B.journal("mobile", "dq4", "slot1")["next"]), ("kung", "prologue"))
            self.assertEqual(B.journal("mobile", "dq5"), None)
        from translation.pack import Pack, fields, pack_path
        wanted = {f"gl.journal.dq4.{s}{do}" for s, _, _ in B.DQ4_JOURNAL for do in ("", ".do")}
        for code in ("en-us", "fr-fr", "de-de", "es-es", "it-it", "ja-jp", "ko-kr", "zh-cn", "zh-tw"):
            texts = Pack.load(pack_path("hub/ui", code)).texts
            self.assertEqual({k for k, v in texts.items() if k.startswith("gl.journal.dq4.") and fields(v).get("text")}, wanted, code)

    def test_each_game_its_points(self):
        (self.data / "port" / "progress-ja.json").write_text(json.dumps({"achievements": {"dragonlord": 1.0}}))
        self.assertEqual((B.state("nes", "dq1")["earned"], B.state("famicom", "dq1")["earned"]), (0, B.achievements().POINTS["dragonlord"]))
        sp = B.sp()                                               # (the SP: every game's achievements' points together)
        self.assertEqual((sp["earned"], sp["total"]), (B.achievements().POINTS["dragonlord"], sum(g["total"] for g in sp["games"])))
        self.assertEqual([g["key"] for g in sp["games"]], ["nes/dq1", "famicom/dq1", "mobile/dq4", "mobile/dq5", "mobile/dq6"])
        self.assertEqual([(g["done"], g["count"]) for g in sp["games"][:2]], [(0, 52), (1, 52)])
        self.assertEqual((B.state("nes", "dq1")["points_name"], B.state("famicom", "dq1")["points_name"]), ("DW1N", "DQ1F"))
        desc = lambda key: next(a for a in B.state(*key.split("/"), "fr-fr")["achievements"] if a["id"] == "golem")["desc"]   # noqa: E731
        with mock.patch.object(B, "japanese_names", lambda: {"enemy.24": "ゴーレム", "place.cantlin": "メルキド"}):
            self.assertEqual((desc("nes/dq1"), desc("famicom/dq1")), ("Vaincre le Golem qui garde Cantelin", "Vaincre ゴーレム qui garde メルキド"),
                             "the game's things: Dragon Quest's names (its own texts)")
        B.buy("famicom", "dq1", "music.1")
        self.assertEqual((B.state("nes", "dq1")["bought"], list(B.state("famicom", "dq1")["bought"])), ({}, ["music.1"]))


if __name__ == "__main__":
    unittest.main()
