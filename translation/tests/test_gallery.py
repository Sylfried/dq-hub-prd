"""The hub's gallery (hub/gallery.py): Dragon Warrior's characters and monsters read from a made-up ROM laid out as the
game's (its tables at the game's places, through its own pointers), and Dragon Quest's (Famicom) from a made-up ROM laid out
as its own: no game content."""
import base64, importlib.util, io, json, struct, tempfile, types, unittest
from pathlib import Path
from unittest import mock

from hub import gallery as G, gallery4 as G4


def made_up_rom():
    prg, chr_rom = bytearray(0x10000), bytearray(0x4000)
    for o, v, *_ in G.DW_POINTERS.values():
        struct.pack_into("<H", prg, o, v)
    chars, sp_pal, en_pals = (G.DW_POINTERS[k][1] - 0x8000 for k in ("chars", "sp_pal", "en_pals"))
    page_down = chars + 2 * 256                                     # the hero (row $80), facing down, first frame
    prg[page_down + 0x80: page_down + 0x88] = bytes([1, 0, 2, 0x41, 0, 0, 0, 0])   # top left: tile 1; top right: tile 2, palette 1, mirrored
    chr_rom[2 * 0x1000 + 16 + 0] = 0x80                            # map sprites (CHR bank 2), tile 1: its top left pixel, colour 1
    chr_rom[2 * 0x1000 + 32 + 8] = 0x80                            # tile 2: its top left pixel, colour 2
    prg[sp_pal: sp_pal + 12] = bytes([0x16, 0x27, 0x30, 0x01, 0x11, 0x21, 0, 0, 0, 0, 0, 0])
    data = 0x4000 + 0x1B0E
    for n in range(G.DW_MONSTERS):                                  # every enemy: one sprite; the second one mirrored
        struct.pack_into("<H", prg, G.DW_ENEMIES + 2 * n, 0x1B0E | (0x8000 if n == 1 else 0))
    prg[data: data + 4] = bytes([5, 0x00, (0x20 << 2) | 1, 0])      # tile 5, y 0, x 4 right of the centre, palette 1
    chr_rom[3 * 0x1000 + 5 * 16] = 0x80                             # battle sprites (CHR bank 3), tile 5: top left pixel, colour 1
    prg[en_pals: en_pals + 12] = bytes([0x01, 0x02, 0x03, 0x2A, 0x2B, 0x2C, 0, 0, 0, 0, 0, 0])
    bg, sp = G.DW_POINTERS["end_bg"][1] - 0x8000, G.DW_POINTERS["end_sp"][1] - 0x8000   # the true form
    prg[bg: bg + 3] = bytes([7, 0x24, 0x20])                        # tile 7 at $2022 (row 1, column 2): the game takes 2
    prg[bg + 3 * 19: bg + 3 * 20] = bytes([0b0100, 0xC0, 0x23])     # attribute table: that tile, palette 1
    prg[sp: sp + 8] = bytes([0x0F, 7, 0x02, 0x20, 0x10, 0xFF, 0x01, 0x28])   # a sprite (palette 2); another, its tile $FF
    chr_rom[7 * 16] = chr_rom[0xFF * 16] = 0x80                     # CHR bank 0, tiles 7 and $FF: top left pixel, colour 1
    end_bg, end_sp, red = (G.DW_POINTERS[k][1] - (0x8000 if k != "end_red" else 0) for k in ("end_bg_pal", "end_sp_pal", "end_red"))
    prg[end_bg: end_bg + 12] = bytes([0x30, 0x0E, 0x30, 0x17, 0x15, 0x30] + [0x21] * 6)
    prg[end_sp: end_sp + 12] = bytes([0x21] * 6 + [0x07, 0x15, 0x30] + [0x21] * 3)
    prg[red: red + 12] = bytes([0x30, 0x0E, 0x30] + [0x16] * 9)
    at = {k: G._dw_offset(v, *bank) for k, (o, v, *bank) in G.DW_POINTERS.items()}      # the maps
    prg[at["gen_conv"]: at["gen_conv"] + 40] = bytes([0x0F] + [0x17 + i for i in range(1, 16)] + [0x00, 0x01, 0x0F, 0x0C, 0x10, 0x03, 0x04, 0x05, 0x0B, 0x06, 0x0D, 0x11, 0x13, 0x14, 0x0A, 0x0E] + [0x00, 0x03, 0x04, 0x05, 0x0C, 0x11, 0x17, 0x16])
    prg[at["world_conv"]: at["world_conv"] + 13] = bytes([0x00, 0x01, 0x02, 0x12, 0x0F, 0x10, 0x0B, 0x06, 0x07, 0x08, 0x09, 0x0A, 0x05])
    prg[at["maps"] + 5: at["maps"] + 10] = bytes([0x00, 0x90, 2, 2, 0x0F])            # the world: 3 x 3, its rows at $9000
    for y, row in enumerate((b"\x02", b"\x00\x40\x00", b"\x02")):                    # grass, then grass, water, grass, then grass
        struct.pack_into("<H", prg, at["world"] + 2 * y, 0x9000 + 4 * y)
        prg[0x1000 + 4 * y: 0x1000 + 4 * y + len(row)] = row
    prg[at["maps"] + 5 * 8: at["maps"] + 5 * 8 + 5] = bytes([0x20, 0x90, 1, 0, 0x00])  # Brecconary: 2 x 1 at $9020
    prg[0x1020] = 0x3B                                                                  # chest, door (the town's part)
    prg[at["maps"] + 5 * 0x10: at["maps"] + 5 * 0x10 + 5] = bytes([0x30, 0x90, 1, 0, 0x10])   # a dungeon's: 2 x 1 at $9030
    prg[0x1030] = 0xF3                                                                  # 7 (8 blocks: F), stairs down
    prg[G.DW_LINKS_SIZE] = 3                                                            # one connection: the world (2, 1) <-> Brecconary (1, 0)
    prg[at["map_entry"]: at["map_entry"] + 3], prg[at["map_target"]: at["map_target"] + 3] = bytes([1, 2, 1]), bytes([8, 1, 0])
    prg[at["map_dir"]] = 0                                                              # (arriving there: facing up)
    prg[at["music"] + 8] = 0x04                                                         # what lives there: Brecconary's music,
    for i in range(12):                                                                 # no one, but in Brecconary and the throne room
        struct.pack_into("<H", prg, at["npcs"] + 2 * i, {4: 0x9802, 1: 0x9820, 2: 0x9830, 11: 0x9834}.get(i, 0x9800))
    prg[0x1800: 0x1802] = b"\xFF\xFF"
    prg[0x1802: 0x1802 + 14] = bytes([0x61, 0x40, 0x01, 0xFF,                          # a merchant at (1, 0) facing down, moving: weapons shop 1
                                      0xA0, 0x40, 0x67, 0x00, 0x20, 0x0C, 0x00, 0x60, 0x11, 0xFF])   # a wizard (curses), a key shop, an inn
    prg[0x1820: 0x1820 + 14] = bytes([0xFF, 0x83, 0x43, 0x6E, 0x43, 0x26, 0x23, 0x45, 0x66, 0x24, 0xC6, 0x43, 0x6F, 0xFF])   # the king, 2 guards, Gwaelin
    prg[0x1830: 0x1830 + 4] = bytes([0xFF, 0xA0, 0x40, 0x70])                           # the Dragonlord's floor: him (static)
    prg[0x1834: 0x1834 + 5] = bytes([0xFF, 0xE9, 0x49, 0xFD, 0xFF])                     # Tantegel after him: a guard on duty
    for k in ("cover_08", "cover_09", "cover_0a", "cover_0b"):
        struct.pack_into("<H", prg, at[k], 0x9840)
    prg[0x1840] = 0x80                                                                  # (0, 0) under a roof
    struct.pack_into("<HH", prg, at["level_exp"], 0, 7)                                  # the hero: level 2 at 7 experience,
    prg[at["level_stats"]: at["level_stats"] + 6] = bytes([4, 4, 15, 0, 0, 0])          # level 1's stats, a weapon's bonus
    prg[at["weapon_bonus"] + 1] = 2
    struct.pack_into("<HH", prg, at["costs"], 10, 0)
    struct.pack_into("<H", prg, at["costs"] + 2 * 7, 20)
    prg[at["key_costs"]], prg[at["inn_costs"]] = 98, 20
    prg[at["shops"]: at["shops"] + 4] = bytes([0xFD, 0x00, 0x07, 0xFD])                  # shop 1: bamboo pole, clothes
    prg[G.DW_TREASURES_SIZE] = 3
    prg[at["treasures"]: at["treasures"] + 4] = bytes([8, 0, 0, 0x13])                  # Brecconary's chest: 6 to 13 gold
    return types.SimpleNamespace(prg=bytes(prg), chr=bytes(chr_rom), version="made up")


class Gallery(unittest.TestCase):
    def setUp(self):
        items, self.maps = G._dw_models(made_up_rom())
        self.models = {m["id"]: m for m in items}

    def pixels(self, m, i):
        f = m["frames"][i]
        return f["w"], f["h"], base64.b64decode(f["px"])

    def test_a_character_as_the_game_draws_it(self):
        hero = self.models["hero"]
        self.assertEqual(hero["orients"], ["up", "right", "down", "left"])
        w, h, px = self.pixels(hero, hero["poses"]["down"])
        self.assertEqual((w, h), (16, 16), "4 sprites, 2 by 2")
        self.assertEqual(px[0], 1, "palette 0, colour 1")
        self.assertEqual(px[15], 4 + 2, "the top right sprite mirrored: its left pixel on the right, palette 1, colour 2")
        self.assertIsNone(hero["palettes"][0][0], "colour 0: transparent")
        walk = hero["anims"][0]["steps"][2]
        self.assertEqual((walk["orient"], walk["times"]), ("down", [G.DW_STEP, G.DW_STEP]), "two frames, 16 frames each")
        self.assertEqual(self.models["king"]["orients"], ["down"], "the king always faces the player")
        self.assertEqual(self.models["sentry"]["anims"], [], "a guard on duty does not walk")
        self.assertEqual((hero["idle"], self.models["sentry"]["idle"]), ("walk", None), "standing still, the characters step in place")

    def test_a_monster_hit_flashes_red(self):
        slime, mirrored = self.models["monster.00"], self.models["monster.01"]
        w, h, px = self.pixels(slime, 0)
        self.assertEqual((w, h, px[0]), (8, 8, 4 + 1))
        self.assertEqual(self.pixels(mirrored, 0)[2][7], 4 + 1, "mirrored: the sprite turned left to right")
        self.assertEqual(slime["palettes"][1][5], slime["palettes"][1][1], "hit: every colour the same red")
        self.assertIsNone(slime["idle"], "at rest, a monster does not move")
        self.assertEqual(slime["at"], [0x84 + 4 - 80, 0x44 + 1 - 64], "its place in the battle's background: x 4 right of $84, y $44, a line lower")
        self.assertEqual(list(slime["stats"]), ["hp", "atk", "def", "gold", "exp"], "EnStatTbl: those its window shows, the hero's 5 rows")
        self.assertEqual(set(slime["resist"]), {"sleep", "stopspell", "hurt", "dodge"}, "its resistances: the nibbles of its bytes 4 and 5")
        self.assertEqual(slime["article"], "enemy.00.article", "{a_enemy}: its article")
        self.assertEqual((slime["battle"], self.models["monster.%02d" % G.DW_MONSTERS]["battle"]), ("outside", "dungeon"), "met on the overworld: row 0 of the grid")
        bg = self.maps["battle"]
        self.assertEqual((bg["outside"]["w"], bg["dungeon"]["h"], len(base64.b64decode(bg["outside"]["px"]))), (112, 112, 112 * 112))
        self.assertEqual((bg["sounds"]["hit"], bg["sounds"]["attack"], bg["sounds"]["spell"]), ("SE08", "SE10", "SE18"), "SFX_ENMY_HIT, SFX_ATTACK, SFX_SPELL")
        self.assertEqual((bg["texts"]["fight"], len(bg["texts"]["spell_names"]), len(bg["texts"]["items"])), ("window.command_battle.02", 10, len(bg["items"])),
                         "the game's own windows and messages; the items that do something in a battle")
        hero = bg["hero"]
        self.assertEqual((hero["levels"][:2], hero["stats"][0], hero["weapons"][:2], len(hero["stats"]), len(hero["shields"])),
                         ([0, 7], [4, 4, 15, 0, 0, 0], [0, 2], 30, 4), "LoadStats' tables: the hero of a log (hub/progress.py)")
        hit = slime["anims"][0]["steps"][0]
        self.assertEqual(hit["times"], G.DW_HIT)
        self.assertEqual([slime["frames"][i]["pal"] for i in hit["frames"][:2]], [0, 1])

    def test_the_true_form_background_and_sprites(self):
        dragon = self.models["monster.%02d" % G.DW_MONSTERS]
        w, h, px = self.pixels(dragon, 0)
        self.assertEqual((w, h), (25, 10), "from the tile (16, 8) to the second sprite (40, 17)")
        self.assertEqual(dragon["at"], [(112 - 25) // 2, (112 - 10) // 2], "in the middle of the battle's window")
        self.assertEqual(px[0], 4 + 1, "the background's tile: palette 1 of the attribute table, colour 1")
        self.assertEqual(px[8 * w + 16], 16 + 8 + 1, "a sprite one line under its y, in front: sprite palette 2")
        self.assertEqual(px[9 * w + 24], 16 + 4 + 1, "tile $FF as the table has it (not the game's loop's next byte), palette 1")
        normal, red = dragon["palettes"]
        self.assertEqual((red[1], red[5], red[16 + 5]), (normal[1], red[16 + 1], red[16 + 1]), "hit: the background's palette 0 stays")
        self.assertEqual(dragon["anims"][0]["steps"][0]["times"], G.DW_HIT)
        self.assertEqual(dragon["phase"], 2, "the game names both forms the same: the hub adds the phase")

    def test_the_maps_as_the_game_reads_them(self):
        maps = {m["id"]: m for g in self.maps["groups"] for m in g["maps"]}
        cells = lambda k: list(base64.b64decode(maps[k]["cells"]))
        self.assertEqual(cells("world"), [0, 0, 0, 0, 0x26, 0, 0, 0, 0], "water among land: its shores on its four sides")
        self.assertEqual((cells("brecconary"), maps["brecconary"]["set"]), ([0x0C, 0x11], "town"), "two blocks a byte, the high ones first")
        self.assertEqual((cells("charlock_b2"), maps["charlock_b2"]["set"]), ([0x16, 0x05], "dungeon"), "a dungeon: 8 blocks, its part of the table")
        self.assertEqual(len(self.maps["blocks"]), G.DW_BLOCKS)
        zones = self.maps["zones"]
        self.assertEqual(zones["world"], [{"x": 2, "y": 1, "w": 1, "h": 1, "to": ["brecconary", 1, 0], "d": 0, "sound": "SE03"}],
                         "MapEntryTbl -> MapTargetTbl; the hero facing as MapEntryDirTbl says; the stairs' sound")
        self.assertEqual(zones["brecconary"], [{"x": -1, "y": -1, "w": 4, "h": 3, "to": ["world", 2, 1], "d": 2, "sound": "SE03", "ring": True}],
                         "back: one zone all around it, an edge's block walkable (the chest), the hero facing down; where one arrives: nothing")

    def test_the_map_editor_blocks(self):
        e = self.maps["editor"]
        self.assertEqual(e["water"][0], 0x0F)
        self.assertEqual(e["water"][1 + 2 + 4 + 8], 0x26, "water among land: its shores on its four sides, as DoWtrConv")
        self.assertEqual(e["wet"], [0x0F, 0x0A], "water and the bridge: no shore between them")
        self.assertNotIn(0x18, e["sets"]["world"], "the shores are drawn, not chosen")
        self.assertEqual(e["base"], {"world": 0x0F, "town": 0x00, "dungeon": 0x16})

    def test_what_the_characters_say(self):
        self.assertEqual(G._dw_talk(0x16), ["dialog.05.05"], "a text: the byte + $2F, its block and entry")
        self.assertEqual(G._dw_talk(0x23), ["dialog.17.01", "dialog.06.02"], "a guard of the throne room: his first words before")
        self.assertEqual(G._dw_talk(0x5E), ["dialog.09.13", "dialog.10.02", "dialog.10.07"], "a question, its answers yes and no")
        self.assertIsNone(G._dw_talk(0x05), "a shop: its card")
        self.assertEqual(self.maps["start"], {"map": "tantegel_throne", "x": 3, "y": 4, "dir": "up"}, "StartAtThroneRoom")

    def test_what_lives_on_the_maps(self):
        maps = {m["id"]: m for g in self.maps["groups"] for m in g["maps"]}
        town = maps["brecconary"]
        self.assertEqual((town["music"], maps["world"]["music"]), ("BGM04", None), "ResumeMusicTbl; none: silence")
        self.assertEqual(town["chests"], [{"gold": [6, 13], "x": 0, "y": 0, "sound": "SE20"}], "TreasureTbl; the chest's sound")
        self.assertEqual(base64.b64decode(town["cover"]), bytes([1, 0]), "bit 3 of its nibble: under a roof")
        self.assertEqual(town["doors"], [{"x": 1, "y": 0, "sound": "SE21"}], "a door: the sound of one opening")
        merchant, wizard, keys, inn = town["npcs"]
        self.assertEqual((merchant["model"], merchant["x"], merchant["y"], merchant["dir"], merchant["mobile"], merchant["slot"]), ("merchant", 1, 0, "down", True, 0))
        self.assertEqual(merchant["service"], {"kind": "weapons", "items": [{"name": ["item.00.1", "item.00.2"], "price": 10}, {"name": ["item.07.1", "item.07.2"], "price": 20}], "shop": 1})
        self.assertEqual((wizard["mobile"], wizard["slot"], wizard["service"]["kind"], wizard["service"]["items"][1]["name"]), (False, 10, "curse", ["item_b.01.1", "item_b.01.2"]))
        self.assertEqual((keys["dir"], keys["service"]["items"][0]["price"], keys["service"]["max"], inn["service"]), ("right", 98, 6, {"kind": "inn", "price": 20}))
        throne = [(n["model"], n.get("when")) for n in maps["tantegel_throne"]["npcs"]]
        self.assertEqual(throne, [("king", None), ("guard", None), ("guard", None), ("gwaelin", "gwaelin_back")], "Gwaelin there once brought back")
        named = G._named({"gold": self.maps["gold"], "chests": [{"gold": [6, 13]}], "name": "brecconary", "items": [{"name": ["item.00.1", "item.00.2"]}]}, "en-us",
                         {"window.popup.04": "G", "item.00.1": "Bamboo", "item.00.2": "Pole"})
        self.assertEqual(named, {"gold": "G", "chests": [{"gold": [6, 13]}], "name": "brecconary", "items": [{"name": "Bamboo Pole"}]}, "the game's names, in the hub's language")

    def test_the_triggers_change_the_maps(self):
        maps = {m["id"]: m for g in self.maps["groups"] for m in g["maps"]}
        lord = maps["charlock_bottom"]["npcs"]
        self.assertEqual([(n["model"], n["x"], n["y"], n.get("unless")) for n in lord], [("dragonlord", 0, 0, "dragonlord")], "the wizard there: him, until defeated")
        after = [(n["model"], n["x"], n["y"], n["dir"], n["when"]) for n in maps["tantegel"]["npcs"] if n.get("when")]
        self.assertEqual(after, [("sentry", 9, 9, "right", "dragonlord")], "Tantegel after him: its other table, a guard on duty (row $70)")
        self.assertIn({"id": "dragonlord", "map": "charlock_bottom", "x": 0, "y": 0, "sound": "BGM25"}, self.maps["triggers"], "MSC_VICTORY")
        self.assertNotIn("bridge", [t["id"] for t in self.maps["triggers"]], "a world too small for the bridge: no trigger")

    def test_the_title_screen_shines_every_256_frames(self):
        title = self.models["title.title_screen"]
        shine = title["anims"][0]["steps"][0]
        self.assertEqual((title["idle"], sum(shine["times"]), shine["frames"][0], shine["times"][0]), ("shine", 256, 0, 32))
        self.assertEqual((title["frames"][0]["w"], title["frames"][0]["h"], self.models["title.logo"]["frames"][0]["h"]), (256, 240, 96))
        self.assertTrue(title["fit"], "a whole screen: its own scale in close-up")
        water = self.models["tile.world.26"]
        self.assertEqual((water["block"], water["shores"]), ("water", ["top", "left", "right", "bottom"]))

    def test_another_version_refused(self):
        rom = made_up_rom()
        rom.prg = bytes(0x10000)
        with self.assertRaises(ValueError):
            G._dw_models(rom)


def made_up_famicom_rom():
    """A made-up Dragon Quest: its tables where the gallery reads them (hub/gallery.py DQ_TABLES)."""
    prg, chr_rom = bytearray(0x8000), bytearray(0x8000)
    cpu = lambda k: G.DQ_TABLES[k] - 0x8000
    in_chr = lambda k: G.DQ_TABLES[k][1]
    prg[cpu("chars") + 0x80: cpu("chars") + 0x82] = bytes([3, 0])                    # the hero (row $80): tile 3 top left
    chr_rom[1 * 0x1000 + 3 * 16] = 0x80                                              # its sprites' bank (1): tile 3, colour 1
    prg[cpu("sp_pal"): cpu("sp_pal") + 3] = bytes([0x16, 0x27, 0x30])
    prg[cpu("world_conv"): cpu("world_conv") + 16] = bytes([0x00, 0x01, 0x02, 0x12, 0x0F, 0x10, 0x0B, 0x06, 0x07, 0x08, 0x09, 0x0A, 0x05, 0x16, 0x16, 0x16])
    town = cpu("gen_conv") + 16
    prg[town: town + 24] = bytes([0x00, 0x01, 0x0F, 0x0C, 0x10, 0x03, 0x04, 0x05, 0x0B, 0x06, 0x0D, 0x11, 0x13, 0x14, 0x0A, 0x0E,
                                  0x10, 0x03, 0x04, 0x05, 0x0C, 0x11, 0x17, 0x16])
    prg[cpu("maps") + 5: cpu("maps") + 10] = bytes([0x00, 0xB0, 2, 2, 0x0F])          # the world: 3 x 3, its rows at $B000
    for y, row in enumerate((b"\x02", b"\x00\x40\x00", b"\x02")):
        struct.pack_into("<H", prg, cpu("world") + 2 * y, 0xB000 + 4 * y)
        prg[0x3000 + 4 * y: 0x3000 + 4 * y + len(row)] = row
    prg[cpu("maps") + 5 * 8: cpu("maps") + 5 * 8 + 5] = bytes([0x20, 0xB0, 1, 0, 0x00])   # Brecconary: 2 x 1 at $B020
    for i in range(13):
        struct.pack_into("<H", prg, cpu("npcs") + 2 * i, 0xB102 if i == 4 else 0xB100)
    prg[0x3100: 0x3102] = b"\xFF\xFF"
    prg[0x3102: 0x3102 + 5] = bytes([0x61, 0x00, 0x01, 0xFF, 0xFF])                  # a merchant at (1, 0): no way of facing
    for n in range(G.DW_MONSTERS):                                                  # every enemy: one sprite, in the CHR ROM
        struct.pack_into("<H", prg, cpu("enemies") + 2 * n, 0x0010)
    chr_rom[G.DQ_ENEMY_BASE + 0x10: G.DQ_ENEMY_BASE + 0x13] = bytes([5, 0x00, 0x20 << 2])
    bg, sp = in_chr("end_bg"), in_chr("end_sp")                                     # the true form
    chr_rom[bg: bg + 3] = bytes([7, 0x22, 0x20])                                     # tile 7 at $2022: the address as it is
    chr_rom[sp: sp + 5] = bytes([0x0F, 9, 0x02, 0x20, 0xFF])                         # one sprite (palette 2), then the end
    chr_rom[4 * 0x1000 + 7 * 16] = chr_rom[5 * 0x1000 + 9 * 16] = 0x80              # its banks: background 4, sprites 5
    intro = in_chr("intro")                                                          # the title screen: blank, then the logo's row 6
    chr_rom[intro: intro + 12] = bytes([0xF7, 192, 0x5F, 0x41, 0xF7, 255, 0x5F, 0xF7, 255, 0x5F, 0xF7, 255])
    chr_rom[intro + 12: intro + 14] = bytes([0x5F, 0xF7])
    chr_rom[intro + 14: intro + 16] = bytes([66, 0x00])
    chr_rom[4 * 0x1000 + 0x41 * 16] = 0x80
    return types.SimpleNamespace(prg=bytes(prg), chr=bytes(chr_rom), version=G.DQ_VERSION)


class FamicomGallery(unittest.TestCase):
    """Dragon Quest (Famicom): the same readers through its image laid out as Dragon Warrior's; what differs."""
    def setUp(self):
        items, self.maps = G._dw_models(made_up_famicom_rom())
        self.models = {m["id"]: m for m in items}

    def test_its_characters_face_one_way(self):
        hero = self.models["hero"]
        self.assertEqual((hero["orients"], hero["front"]), (["down"], "down"))
        self.assertEqual(base64.b64decode(hero["frames"][0]["px"])[0], 1, "its tile in the sprites' bank")
        self.assertEqual(self.models["sentry"]["orients"], ["right", "left"])
        self.assertEqual(self.maps["start"]["dir"], "down")

    def test_its_water_has_no_shores(self):
        maps = {m["id"]: m for g in self.maps["groups"] for m in g["maps"]}
        self.assertEqual(list(base64.b64decode(maps["world"]["cells"])), [0, 0, 0, 0, 0x0F, 0, 0, 0, 0])
        self.assertEqual((len(self.maps["blocks"]), set(self.maps["editor"]["water"])), (24, {0x0F}))
        self.assertEqual(maps["world"]["ring"]["top"], [0x0F] * 3)
        merchant = maps["brecconary"]["npcs"][0]
        self.assertEqual((merchant["model"], merchant["x"], merchant["dir"]), ("merchant", 1, "down"))

    def test_its_own_true_form_and_title(self):
        dragon = self.models["monster.%02d" % G.DW_MONSTERS]
        w, h, px = dragon["frames"][0]["w"], dragon["frames"][0]["h"], base64.b64decode(dragon["frames"][0]["px"])
        self.assertEqual((w, h), (17, 9), "from the tile's pixel (16, 8), at its address, to the sprite's (32, 16)")
        self.assertEqual((px[0], px[8 * w]), (1, 0), "the tile's pixel, then nothing under it")
        self.assertEqual(px[8 * w + 16], 16 + 8 + 1, "the sprite from the sprites' bank (5), palette 2")
        title, logo = self.models["title.title_screen"], self.models["title.logo"]
        self.assertEqual((title["frames"][0]["h"], logo["frames"][0]["h"], title["idle"]), (240, 64, None))
        self.assertEqual(base64.b64decode(logo["frames"][0]["px"])[0], 1, "row 6: the logo's first tile")
        self.assertEqual(len([m for m in self.models.values() if m["id"].startswith("sheet.")]), 4, "its graphics' banks only")

    def test_its_messages_in_japanese(self):
        m = self.maps["message"]
        self.assertEqual((m["cols"], m["rows"], m["win"], m["line"]), (18, 4, [6, 18, 20, 10], 2), "its window: 4 lines under their marks")
        self.assertEqual(len(base64.b64decode(m["font"]["letters"]["あ"])), 64)
        self.assertEqual(sorted(m["font"]["marks"]), ["\u3099", "\u309a"], "゛ ゜ above their letter")
        self.assertNotIn("サ", m["font"]["letters"], "the katakana it lacks (the page writes them as hiragana)")

    @unittest.skipUnless(importlib.util.find_spec("PIL"), "Pillow not installed")
    def test_its_letters_as_the_gallerys_font(self):
        from unittest import mock
        from translation import charset
        rom = made_up_famicom_rom()
        chr_rom = bytearray(rom.chr)
        chr_rom[0x0F * 16] = chr_rom[0x51 * 16] = 0x80                                 # か, ゛: their first pixel
        rom.chr = bytes(chr_rom)
        with mock.patch.object(charset.sources, "famicom_rom", lambda: "dq.nes"), mock.patch("dw_pc.rom.load", lambda path: rom):
            g = charset._dq_fc()
        (ka, _, top, _), (ga, _, above, _) = g["か"], g["が"]
        self.assertEqual((ka.size, top, ga.size, above), ((8, 8), 0, (8, 16), -8), "が: か with its mark on the row above")
        self.assertEqual((ga.getpixel((0, 0)), ga.getpixel((0, 8)), ga.getpixel((1, 8))), (255, 255, 0))


if __name__ == "__main__":
    unittest.main()


class DesignsTest(unittest.TestCase):
    """The Designer's scenes (hub/gallery.py designs): saved under a name, checked, deleted; the player's data folder."""
    def test_saved_and_deleted(self):
        import tempfile
        from pathlib import Path
        from unittest import mock
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(G.sources, "DATA", Path(tmp)):
            cells = base64.b64encode(bytes(6)).decode()
            out = G.design_save("nes", "dq1", "  Mon   village ", {"set": "town", "w": 3, "h": 2, "cells": cells, "npcs": [{"model": "king", "x": 1, "y": 0}]})
            self.assertEqual(list(out), ["Mon village"])
            self.assertEqual(out["Mon village"]["npcs"], [{"model": "king", "x": 1, "y": 0, "dir": "down"}])
            with self.assertRaises(ValueError):
                G.design_save("nes", "dq1", "x", {"set": "town", "w": 3, "h": 3, "cells": cells})       # (its cells: not 3 x 3)
            self.assertEqual(G.design_delete("nes", "dq1", "Mon village"), {})
            self.assertEqual(G.designs("famicom", "dq1"), {})


class StudioTest(unittest.TestCase):
    """The Studio's title screens, one a language (hub/studio.py): saved, listed, read, deleted; checked (PNG frames, sizes,
    a language of the project, a game of the Studio); an animation exported as GIF and WebP, a still picture in a folder of its own (hub/gallery.py save_image)."""
    def test_creations(self):
        import tempfile, zlib
        from pathlib import Path
        from unittest import mock
        from hub import studio as S

        def png(colour):                                             # (a PNG 4 x 3 of one colour, made here: Pillow may not be there)
            chunk = lambda kind, data: struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))   # noqa: E731
            rows = b"".join(b"\x00" + bytes(colour) * 4 for _ in range(3))
            data = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 4, 3, 8, 6, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b"")
            return S.PNG + base64.b64encode(data).decode()
        pillow = importlib.util.find_spec("PIL") is not None
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(S.sources, "DATA", Path(tmp)), mock.patch.object(G.sources, "DATA", Path(tmp)):
            frames = [{"png": png((255, 0, 0, 255)), "ms": 50, "items": [{"id": 1, "png": png((0, 0, 0, 255)), "x": -2, "y": 1, "text": {"value": "Ô Roi", "color": "#FCFCFC", "size": 2}}]}, {"png": png((0, 0, 255, 255)), "ms": 0}]
            out = S.design_save("nes", "dq1", "fr-fr", {"w": 4, "h": 3, "frames": frames})
            S.design_save("nes", "dq1", "en-us", {"w": 4, "h": 3, "frames": frames[:1]})
            self.assertEqual((out["language"], out["frames"]), ("fr-fr", 2))
            self.assertEqual([(d["language"], d["frames"]) for d in S.designs("nes", "dq1")], [("en-us", 1), ("fr-fr", 2)])
            self.assertEqual([(f["ms"], [(i["id"], i["x"], i["y"]) for i in f["items"]]) for f in S.design_load("nes", "dq1", "fr-fr")["frames"]], [(50, [(1, -2, 1)]), (1, [])])
            self.assertEqual(S.design_load("nes", "dq1", "fr-fr")["frames"][0]["items"][0]["text"], {"value": "Ô Roi", "color": "#FCFCFC", "size": 2})
            out = S.design_save("nes", "dq1", "de-de", {"w": 4, "h": 3, "layers": [{"id": 1, "opacity": 40}, {"id": 3, "name": "Logo", "hidden": True}],
                                                         "frames": [{"cels": {"1": png((0, 0, 0, 255)), "3": png((9, 9, 9, 255))}, "ms": 5, "items": [dict(frames[0]["items"][0], layer=3)]}]})
            got = S.design_load("nes", "dq1", "de-de")                       # (layers: their drawings, a name given, one hidden, an element on one)
            self.assertEqual((got["layers"], sorted(got["frames"][0]["cels"]), got["frames"][0]["items"][0]["layer"]), ([{"id": 1, "opacity": 40}, {"id": 3, "name": "Logo", "hidden": True}], ["1", "3"], 3))
            self.assertEqual(sorted(S.design_load("nes", "dq1", "fr-fr")["frames"][0]["cels"]), ["1"])      # (saved before the layers: the first one's)
            for bad in ({"layers": [{"id": 1}, {"id": 1}]}, {"layers": []}, {"layers": [{"id": 1, "opacity": 101}]}, {"frames": [{"cels": {"2": png((0, 0, 0, 255))}}]},
                        {"frames": [{"png": png((0, 0, 0, 255)), "items": [dict(frames[0]["items"][0], layer=2)]}]}):
                with self.assertRaises(ValueError):
                    S.design_save("nes", "dq1", "de-de", {"w": 4, "h": 3, "frames": [{"png": png((0, 0, 0, 255))}], **bad})
            S.design_remove("nes", "dq1", "de-de")
            for bad in ({"w": 0, "h": 3, "frames": frames}, {"w": 4, "h": 3, "frames": []}, {"w": 4, "h": 3, "frames": [{"png": "data:image/png;base64,AAAA"}]},
                        {"w": 4, "h": 3, "frames": [{"png": png((0, 0, 0, 255)), "items": [{"id": 1, "png": png((0, 0, 0, 255)), "x": 0.5, "y": 0}]}]},
                        {"w": 4, "h": 3, "frames": [{"png": png((0, 0, 0, 255)), "items": [{"id": 1, "png": png((0, 0, 0, 255)), "x": 0, "y": 0, "text": {"value": "a", "color": "red", "size": 1}}]}]}):
                with self.assertRaises(ValueError):
                    S.design_save("nes", "dq1", "fr-fr", bad)
            with self.assertRaises(LookupError):
                S.designs("mobile", "dq5")
            with self.assertRaises(ValueError):
                S.import_picture(None, 4, 3, False)
            with self.assertRaises(ValueError):
                S.design_load("nes", "dq1", "../progress")
            if pillow:                                                       # (the exports: Pillow's)
                from PIL import Image
                for fmt in ("gif", "webp"):
                    r = S.export_animation("Mon titre", frames, fmt, 2)
                    with Image.open(r["file"]) as img:
                        self.assertEqual((img.size, getattr(img, "n_frames", 1)), ((8, 6), 2))
                r = G.save_image("Logo", png((0, 255, 0, 255)), "png", folder="Dragon Warrior Ressources")
                self.assertEqual(Path(r["file"]).parent.name, "Dragon-Warrior-Ressources")
                gif = io.BytesIO()                                           # (imported: only the title screen's format and size)
                Image.new("RGB", (4, 3), "red").save(gif, "GIF", save_all=True, append_images=[Image.new("RGB", (4, 3), "blue")], duration=[80, 120])
                gif = "data:image/gif;base64," + base64.b64encode(gif.getvalue()).decode()
                self.assertEqual([f["ms"] for f in S.import_picture(gif, 4, 3, True)["frames"]], [80, 120])
                self.assertEqual(len(S.import_picture(png((1, 2, 3, 255)), 4, 3, False)["frames"]), 1)
                for args in ((gif, 4, 3, False), (gif, 8, 6, True), (png((1, 2, 3, 255)), 4, 3, True), ("data:,AAAA", 4, 3, False)):
                    self.assertEqual(S.import_picture(*args), {"wrong": True})
            from hub import library                                          # (in the game: the option of each game mode, on unless turned off)
            with mock.patch.object(library, "settings", return_value={"studio_titles": {"nes/dq1": {"normal": False}}}):
                self.assertEqual(S.in_game("nes", "dq1", "fr-fr", "enhanced"), S._path("nes", "dq1", "fr-fr"))
                self.assertIsNone(S.in_game("nes", "dq1", "fr-fr", "normal"))
                self.assertIsNone(S.in_game("nes", "dq1", "it-it", "enhanced"))      # (no title screen in that language)
                self.assertFalse(S.in_game_on("mobile/dq4", "enhanced"))
            self.assertEqual([d["language"] for d in S.design_remove("nes", "dq1", "en-us")], ["fr-fr"])


class Dq4MonsterTest(unittest.TestCase):
    """DQ IV's monsters (hub/gallery4.py _dssa): a DSSA block's pieces and frames as the game lays them out."""
    def test_a_map_named_by_its_code(self):
        names = ["maout", "mak1f1", "mam1f1", "mam2f1", "may1f1", "may1f2", "mai1f1", "maa1f1", "cbf1", "cbf2", "dab1", "tatop", "ev03"]
        label = lambda n: {k: v for k, v in G4.dq4_map_label(n, names).items() if v not in (None, 0, "")}   # noqa: E731
        self.assertEqual(label("maout"), {"x": "A", "part": "out"})
        self.assertEqual(label("mak1f1"), {"x": "A", "part": "church"})
        self.assertEqual(label("mam2f1"), {"x": "A", "part": "house", "n": 2})
        self.assertEqual(label("may1f2"), {"x": "A", "part": "inn", "level": "floor", "ln": 2})
        self.assertEqual(label("maa1f1"), {"x": "A", "part": "building", "n": 1})          # (two buildings of no known kind: numbered)
        self.assertEqual(label("cbf2"), {"x": "B", "level": "floor", "ln": 2})
        self.assertEqual(label("dab1"), {"x": "A", "kind": "cave", "level": "basement", "ln": 1})
        self.assertEqual(label("tatop"), {"x": "A", "kind": "tower", "level": "top"})
        self.assertEqual(label("ev03"), {"x": "3", "kind": "scene"})

    def test_a_maps_ground(self):
        """A map's polygons (its collision) and its containers, in the port's coordinates (the game's z the other way)."""
        from hub import maps4 as M
        poly = lambda flags, surface, obj, *v: struct.pack("<12i3i", *(int(4096 * x) for x in v), 0, 4096, 0) + struct.pack("<4H", flags, surface, 0, obj).ljust(0x24, b"\0")      # noqa: E731
        furniture = b"\x32\xbc\0\0" + struct.pack("<10H4B", 0, 0, 8001, 111, 0, 0, 0, 0, 0, 2, 7, 0, 1, 0)
        head = struct.pack("<H", 1).ljust(0x24, b"\0") + struct.pack("<I", 0x28)
        at = 0x10 + len(furniture)
        data = struct.pack("<4I", 0x12345678, 0x10, at, at) + furniture + bytes(0x10) + head + poly(0x201, 0x1001, 5, 0, 0, 0, 1, 0, 0, 1, 0, 2, 0, 0.5, 2)
        (points, normal, kind, surface, obj), = M.polygons(data)
        self.assertEqual((points[2], points[3], normal, kind, surface, obj), ((1.0, 0.0, -2.0), (0.0, 0.5, -2.0), (0.0, 1.0, 0.0), 2, 0x1001, 5))
        self.assertEqual(M.furniture(data), {8001: {"item": 111, "gold": 0, "monster": 0, "flag": 2, "kind": 7}})

    def test_where_a_log_left_its_party(self):
        """An adventure log of DQ IV (hub/maps4.py log): its map, its place, its party as the game shows it (a dead one's
        coffin, a guest), its switches and containers; what its adventure explored."""
        from hub import maps4 as M, progress
        progress.port_path()
        from dq456_pc.persistence import logfile_format
        d, B = bytearray(0x3C00), M.LOG
        d[B:B + 4], d[B + 0x20], d[B + 0x21], d[B + 0x256] = b"caf1", 1, 1, 4
        struct.pack_into("<H3i", d, B + 0x22, 0x4000, 4096, 0, 2 * 4096)
        struct.pack_into("<4I2I", d, B + 0xC4, 3, 4, 0, 0, 12, 0)
        d[B + 0x23C:B + 0x23F] = bytes((3, 4, 12))
        for k, hp in enumerate((25, 0, 9)):
            struct.pack_into("<H", d, M.LOG_PLAYERS + M.LOG_PLAYER * k + M.LOG_HP, hp)
        d[B + 0xDC + 1], d[B + 0x1BC] = 0x40, 0x04
        struct.pack_into("<16H", d, B + 0x19C, 0xFFFD, *[0xFFFF] * 15)
        with tempfile.TemporaryDirectory() as t:
            f = Path(t) / "data1.dat"
            f.write_bytes(logfile_format.decrypt(bytes(d)))
            got = M.log(str(f), 0)
        self.assertEqual((got["map"], got["x"], got["z"], got["a"], got["chapter"], got["night"], got["wagon"]), ("caf1", 1.0, -2.0, 0.25, 1, True, True))
        self.assertEqual([(p["n"], p["h"]) for p in got["party"]], [(3, 106), (4, M.SHEET_COFFIN), (12, 130)])
        self.assertEqual((got["switches"], got["taken"]), ([9], [2]))
        seen = M.explored({"maps": ["caf1"], "facts": {"beaten": [174]}, "worlds": {"1": "?"}}, got)
        self.assertIsNone(M.explored(None, None)["maps"])
        world = base64.b64decode(seen["worlds"][0])
        self.assertEqual((seen["maps"], seen["won"], world[1], world[2:4], any(base64.b64decode(seen["worlds"][1]))), (["caf1"], True, 0, b"\xff\xff", False))      # (the veil's second square)

    def test_what_is_kept_of_its_files(self):
        """What the gallery reads of DQ IV's files (hub/gallery4.py _dq4_kept): read once, again when they or its version change (not the hub's code);
        kept in memory once read, on the disk for the next start."""
        made = []
        with tempfile.TemporaryDirectory() as t, mock.patch.object(G.sources, "DATA", Path(t)), mock.patch.dict(G4.DQ4_KEPT, {"x": 1}), \
                mock.patch.dict(G4._DQ4_KEPT_MEM, clear=True):
            apk = Path(t) / "x.apk"
            read = lambda: G4._dq4_kept("x", (apk,), lambda: made.append(1) or [len(made)])        # noqa: E731
            apk.write_bytes(b"1")
            self.assertEqual((read(), read()), ([1], [1]))
            apk.write_bytes(b"22")
            self.assertEqual(read(), [2])
            G4._DQ4_KEPT_MEM.clear()                                                  # (the next start: from the disk)
            self.assertEqual(read(), [2])
            (Path(t) / "cache/gallery/mobile-dq4/x.pickle").write_bytes(b"?")
            self.assertEqual(read(), [2])                                            # (in memory: the disk not read again)
            G4._DQ4_KEPT_MEM.clear()                                                  # (unreadable at the next start: made again)
            self.assertEqual(read(), [3])
            G4.DQ4_KEPT["x"] = 2
            self.assertEqual((read(), read()), ([4], [4]))

    def test_other_battles_of_a_monster_are_not_phases(self):
        """A monster of two stances (Foo Yung's) has no phase: the sceneries of both, its other stance not named a phase; a boss that changes (DQ4_CHANGES, the port's
        engine.TRANSFORMS: the first form of each change) keeps its phases."""
        import re
        m = lambda n, name, scenes: {"n": n, "name": name, "boss": True, "scenes": [{"id": x, "at": [""]} for x in scenes]}     # noqa: E731
        out = {x["n"]: x for x in G4._dq4_phases([m(300, "Foo", ["btl_a"]), m(301, "Foo", ["btl_b", "btl_a"]), m(304, "Aamon", ["btlc"]), m(305, "Aamon", ["btlc"])])}
        self.assertEqual((out[300].get("battles"), [x["id"] for x in out[300]["scenes"]], out[301].get("phase")), (True, ["btl_a", "btl_b"], None))
        self.assertEqual((out[304].get("battles"), out[304]["forms"], out[305]["phase"]), (None, [304, 305], 2))
        engine = (Path(__file__).resolve().parents[2] / "projects" / "dq456-portage" / "dq456_pc" / "core" / "engine.py").read_text(encoding="utf-8")
        changes = {int(a): int(b) for a, b in re.findall(r"(\d+): (\d+)", re.search(r"^TRANSFORMS = \{(.*)\}", engine, re.M).group(1))}
        self.assertEqual(G4.DQ4_CHANGES, set(changes) - set(changes.values()))

    def test_a_scenery_the_same_at_every_time_has_no_choice_of_time(self):
        """A battle scenery whose files of each time of day hold the same scenery (indoors) is offered once, the day's; another keeps its times."""
        with tempfile.TemporaryDirectory() as t, mock.patch.dict("os.environ", {"DQ_MAP_CACHE": t}):
            for x in "nde":
                Path(t, f"map15_btlin_{x}.pkl").write_bytes(b"same")
                Path(t, f"map15_btlout_{x}.pkl").write_bytes(x.encode())
            self.assertEqual(G4._dq4_scenes({"btlin", "btlout"}), {"btlin": {2: "btlin_d"}, "btlout": {1: "btlout_n", 2: "btlout_d", 3: "btlout_e", 4: "btlout_n"}})

    def test_its_battles_prepared_as_the_sheets_ask_them(self):
        """hub/prepare.py: a monster's battle as its sheet asks it (its scenery at the day's time, else the first time it has; none without a scenery), in the
        language its sheet plays it in (hub/web/app.js gameLanguage)."""
        from hub import prepare as P
        scenes = {"btl_pl": {"times": {"1": "/gallery/mobile/dq4/scene.btl_pl_m.jpg", "2": "/gallery/mobile/dq4/scene.btl_pl_d.jpg"}},
                  "btlcj4": {"times": {3: "/gallery/mobile/dq4/scene.btlcj4.jpg"}}}
        self.assertEqual([P._scenery({"battle": b}, scenes) for b in ("btl_pl", "btlcj4", None)], [("btl_pl", "btl_pl_d"), ("btlcj4", "btlcj4"), (None, None)])
        with mock.patch("hub.library.settings", return_value={"language": "fr-fr", "game_languages": {"mobile/dq4": "ja-jp"}}):
            self.assertEqual((P._language("mobile/dq4", ["en-us", "ja-jp", "fr-fr"]), P._language("mobile/dq4", ["en-us", "fr-fr"]), P._language("mobile/dq4", ["en-us", "ko-kr"])),
                             ("ja-jp", "fr-fr", "en-us"))

    def test_the_chapters_of_its_maps(self):
        """What each chapter holds (hub/maps4.py chapters): its maps, its characters, the steps of its story (the journal's, at the game's own steps)."""
        from hub import maps4 as M
        row = lambda step, chapter, name: struct.pack("<H", step).ljust(0x93, b"\0") + name.ljust(8, b"\0") + bytes((chapter,))        # noqa: E731
        steps = [row(0, 1, b"MLB1A"), row(1, 1, b"CAF1"), row(0xFFFF, 0, b"0"), row(2, 1, b"HAOUT"), row(3, 5, b"HCOUT"), row(4, 6, b"DPB1A")]
        flag = lambda *on: struct.pack("<8H", *on, *[0xFFFF] * (5 - len(on)), 0, 0, 0)        # noqa: E731
        files = {"param/param_player_flag.dat": bytes(4) + flag() + flag() + flag(54) + flag(303) + flag(0xFFFF)}
        files.update({f"param/param_player_event{n}.dat": bytes(4) + (b"".join(steps) if n == 1 else b"") for n in range(1, 5)})
        with mock.patch.object(M, "_asset", files.get):
            got = M.chapters(["caf1", "dpb1a", "haout", "hcout"])
        self.assertEqual(got[1], {"start": "caf1", "choice": [3, 11, 12], "steps": [[1, None], [2, "angus"]], "maps": ["ca", "ha"]})
        self.assertEqual((got[5]["steps"], got[5]["maps"], got[6]["maps"]), ([[3, "village"]], ["ca", "ha", "hc"], None))

    def test_a_map_at_a_moment(self):
        """A map as the game's engine has it (hub/maps4.py state): its characters, its ways out as the story has them."""
        from hub import maps4 as M, progress
        answer = {"map": "caf1", "part": 12, "chapter": 1, "music": 5, "tint": [1, 1, 1], "top": None, "bottom": None, "me": None, "objects": {}, "event": 0, "places": [],
                  "people": [[0x1003, 1, 0, 2, 0.5, 1, 1, None, True]], "links": [[7, 4, 0, "caf1", ""], [0x1190, 1, 9, "caf1", "haout"], [0x1191, 2, 3, "caf1", ""], [8, 1, 9, "caf1", "haout"], [7, 1, 9, "haout", "caf1"]]}
        asked = []
        with tempfile.TemporaryDirectory() as t, mock.patch.object(M, "log", lambda *_: {"chapter": 1, "map": "caf1"}), mock.patch.object(M, "links", lambda: {"caf1": {}}), \
                mock.patch.object(M, "_there", lambda _: True), mock.patch.object(M._Engine, "ask", lambda q: asked.append(q) or answer):
            f = Path(t) / "data1.dat"
            f.write_bytes(b"")
            with mock.patch.object(progress, "_dq456_logs", lambda _: [("normal", 1, f)]):
                got = M.state("caf1", progress._dq456_id("normal", 1))
                self.assertIsNone(M.state("caf1", "another"))
                self.assertIsNone(M.state("nowhere"))
                M.state("caf1", None, 8, 12, 4)
        self.assertEqual([(q["go"], q["step"], q["time"], q["at"]) for q in asked], [(False, None, None, None), (True, 12, 4, 8)])
        self.assertEqual((got["people"][0]["h"], got["people"][0]["z"], got["exits"]), (3, 2, {7: None, 0x1190: [9, "haout"], 0x1191: [0x7003, "world"]}))

    def test_a_maps_picture(self):
        """A 3D map for the page (hub/maps4.py geometry): its objects' vertices, their other models, a panel before its own turn."""
        import numpy as np
        from hub import maps4 as M
        o = lambda i, flag, rot: {"i": i, "pos": (1.0, 0.0, 0.0), "rot": rot, "scl": (1.0, 1.0, 1.0), "flag": flag, "model": 0, "canim": 0, "sequence_object": 0, "pmv": -1, "uid": 0}        # noqa: E731
        pos = np.array([[2, 0, 0]] * 9, np.float32)
        cache = {"objects": [o(0, 0, (0, 0, 0)), o(1, 4, (0, 90, 0))], "nobj": 2, "names": {0: "000_tubo01", 1: "001_tree"}, "spans": {0: [(7, 0, 3)], 1: [(7, 3, 3)]},
                 "var": {(0, 5): {"spans": [(7, 6, 3)], "images": [{"pos": np.zeros((2, 3, 3), np.float32), "uv": None, "col": None}]}}, "imgobj": {}, "pamdef": {}, "pam": [], "sra": [], "sra_plages": [],
                 "groups": {7: (pos, np.zeros((9, 2), np.float32), np.ones((9, 4), np.float32))}, "textures": {7: np.zeros((2, 2, 4), np.uint8)},
                 "tabs": [[(0, -1, -1), (5, 0, -1)]], "motions": [], "sequences": [], "sequence_entries": [], "ean": []}
        with mock.patch.object(G4, "_dq4_map_cache", lambda *_, **__: cache), mock.patch.object(G4, "_dq4_cache_folders", lambda: []):
            raw = M.geometry("x")
        size, = struct.unpack_from("<I", raw)
        head = json.loads(raw[4:4 + size])
        v = np.frombuffer(raw, M.VERTEX, head["vertices"], 4 + size)
        self.assertEqual(head["groups"][0]["parts"], [[0, 0, 3, -1], [1, 3, 3, -1], [0, 6, 3, 5]])
        self.assertEqual((head["images"], head["objects"][0]["name"], head["textures"]), ([[0, 5, 6, 3, 2, 0, -1, -1]], "tubo01", [[2, 2, 72]]))
        self.assertEqual((v["pos"][0].tolist(), np.round(v["pos"][3], 5).tolist(), v["turn"].tolist()), ([2, 0, 0], [1, 0, 1], [0] * 3 + [1] * 3 + [0] * 3))

    def test_what_the_shops_sell(self):
        from hub import maps4 as M, sound_contexts
        pairs = lambda of: struct.pack("<104H", *(v for i in range(52) for v in of.get(i, (0, 0))))        # noqa: E731
        first = pairs({0: (0, 4), 2: (2, 30), 3: (3, 100), 20: (9, 500)})             # (a town: its inn, two weapons, a casino's prize)
        later = pairs({0: (0, 6), 2: (3, 120), 28: (12, 350)})                        # (an item again: its first price; another shop's)
        with mock.patch.object(sound_contexts, "_dq4_table", lambda lib, x: {"shop": [first] * 19, "shop5": [first] * 35 + [later]}[x]):
            self.assertEqual(G4._dq4_shops(b""), {2: 30, 3: 100, 12: 350})
        rows = [[struct.unpack("<104H", first)] * 19, [struct.unpack("<104H", first)] * 35 + [struct.unpack("<104H", later)]]
        with mock.patch.object(M, "_shops", lambda: rows):
            self.assertEqual(M.service("haout", 1, 2), {"kind": "weapons", "items": [[2, 30], [3, 100]]})
            self.assertEqual(M.service("ss5f1a", 5, 8), {"kind": "weapons", "items": [[12, 350]]})
            self.assertEqual((M.service("ss5f1a", 5, 0), M.service("haout", 1, 4)), ({"kind": "inn", "price": 6}, None))

    def test_what_an_item_does(self):
        """The glossary's items: the game's words without its codes, an action told in numbers, a text of the hub for each effect."""
        self.assertEqual(G4._dq4_words("@aTorneko@bUne épéeⓠ\r\n Vraimentⓡ\n@c0@"), "Une épée\xa0! Vraiment\xa0?")
        self.assertEqual((G4._dq4_words("@a@bトルネコ「ふむ。\n@c2@"), G4._dq4_words("@a@b%0%a00220 can wear it.@c0@"), G4._dq4_words(None)), ("ふむ。", "", ""))

        def action(what, who, many, *values):
            r = bytearray(0x48)
            r[0x38], r[0x43], r[0x44] = what, who << 5, many
            struct.pack_into("<4H", r, 0x2C, *values)
            return bytes(r)
        self.assertEqual(G4._dq4_used(action(1, 3, 2, 30, 42, 22, 34), 0), ["use.hit2", 30, 42])
        self.assertEqual([G4._dq4_used(action(2, w, 1, 75, 95, 75, 95), out) for w, out in ((1, 0), (2, 0), (2, 1))], [["use.heal0", 75, 95], ["use.heal1", 75, 95], ["heal1", 75, 95]])
        self.assertEqual((G4._dq4_used(action(5, 1, 1, 20, 30, 20, 30), 1), G4._dq4_used(action(2, 2, 3, 1023, 1023, 1023, 1023), 1)), (["mp0", 20, 30], None))
        texts = json.loads((Path(G.__file__).parents[1] / "translation/packs/hub/ui/en-us.json").read_text("utf-8"))["texts"]
        told = {f[0] for t in (G4.DQ4_FX, G.DW_ITEM_FX) for fx in t.values() for f in fx} | {"raise", "cursed", "heal1", "mp0", "mp1", "use.heal0", "use.heal1", "use.heal3", "use.hit1", "use.hit2", "use.hit3"}
        self.assertEqual([k for k in sorted(told) if f"gl.ifx.{k}" not in texts], [])

    def test_a_frame_of_pieces(self):
        cells = struct.pack("<8H", 1, 0, 0, 0, 1, 1, 0, 0) + struct.pack("<8H", 0, 0, 8, 40, 24, 56, 8, 4) + struct.pack("<8H", 2, 5, 0, 0, 0, 0, 65536 - 26, 3)   # (a point; a piece x 40-56, y 8-24; an effect's place)
        parts = struct.pack("<BBBBhhhhhBB", 0, 1, 0, 0, 2, -3, 0, 0, 0, 31, 0) + struct.pack("<BBBBhhhhhBB", 1, 0x10, 0, 0, 3, -9, 4096, 4096, 0, 31, 2)
        frame = b"FRAM" + struct.pack("<III", 0, 2, 0) + parts
        head = b"DSSA" + struct.pack("<HH8x", 5, 1) + struct.pack("<II8x", 3, 1)
        table_at = len(head) + len(cells) + 8
        block = head + cells + bytes(8) + struct.pack("<II", table_at + 8, len(frame)) + frame
        got_cells, frames, nulls = G4._dssa(block, 0)
        self.assertEqual((got_cells, nulls), ({1: [40, 8, 16, 16, 8, 8]}, {5: (3, -26)}))          # (x, y, w, h, its middle x, y; the point left out)
        self.assertEqual(frames, [[[0, 1, 2, -3, 0, 0, 0, 31], [1, 0x10, 3, -9, 4096, 4096, 0, 31]]])
        pieces = G4._dq4_pieces(got_cells, frames[0])                         # (the part of kind 1 moves the whole monster: its jumps)
        self.assertEqual(pieces, [[1, 0x10, 5, -12, 4096, 4096, 0, 31]])
        self.assertEqual(G4._dq4_box(got_cells, [pieces]), (-3, -20, 13, -4))
        self.assertEqual(G4._dq4_parts([[1, 0, 2, 3, 4096, 2048, -4096, 31]], {1: 0}, 1, 1), [[0, 0, 1, 2, 1.0, 0.5, 1.0, 1.0]])      # (turned clockwise)

    def test_a_triangle_behind_the_camera_is_cut(self):
        import numpy as np
        pos = np.array([[0, 0, 1], [0, 0, -1], [2, 0, 1], [0, 0, -1], [1, 0, -1], [0, 1, -1]], float)      # (one that passes behind it, one behind it)
        got, uv, _ = G4._dq4_near(pos, pos[:, :2], np.ones((6, 4)), np.array([0, 0, 1, 0]), 0)
        self.assertEqual((len(got), got[:, 2].min(), sorted(set(got[:, 0]))), (6, 0, [0, 1, 2]))

    def test_the_feet_where_the_battle_camera_sees_them(self):
        """A monster's feet (the engine's mesh, a battle of the port: 9.95 units before the camera, 1.19 under it) on the DS's screen."""
        import numpy as np
        M, _ = G4._dq4_camera(4 / 3)
        v = M @ np.array([0.0, 3.562, -29.859, 1.0])
        x, y = (v[0] / v[3] * 0.5 + 0.5) * G4.DQ4_SCENE[0], (0.5 - v[1] / v[3] * 0.5) * G4.DQ4_SCENE[1]
        self.assertEqual((round(x), round(y)), G4.DQ4_FEET)
