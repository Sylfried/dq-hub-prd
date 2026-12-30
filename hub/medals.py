"""The picture of each achievement: a window of its game's own, its inside plain as in its menus or what the achievement is about seen in the game (the scenery of a monster's battles, a piece of a map), and
on it the game's own sprites, a pixel of the game two of the picture's; all of a game's on one sheet kept in data/cache/gallery (sheet); shown by the hub's Achievements tab and by the ports' cards
(ports/hub_card.py).

A picture is a line of layers, one over another (PICTURES; an achievement without a line: what its kind says, _own):
  m<n> a monster (s<n>: its shape alone), i<n> an icon of the game's sheet (its items'...), f<n> a member of the party (its icon in the menus), c<h> a character of the maps (c<h>.<row>: another of its
  ways), x<n> the icon of the item n, w<n> or w<map> a place as the world's map shows it, p<texture>[:<x>.<y>.<w>.<h>] a texture or a piece of it, o<kind> a container (maps4.container), t<text> in
  the game's font; Dragon Warrior: its models by their names (hero_gwaelin, tile.town.14), its monsters,
  after it *<scale> (a pixel of the game: 2 of the picture's; a big monster's: 1), %<its opacity> and @<place> (against a side or a corner of the window, PLACES, or <x>.<y> from its middle);
  several pictures between "/": side by side, a strip of each (four: a quarter each); first ~<a battle's scenery> or ^<map>:<x>_<z>[*<scale>] (a place of a map): what is behind them, else the window's own inside.
"""

import io
import math
import re
import threading
import zlib

from translation import sources
from translation.workshop import Workshop

from . import allies, gallery, gallery4, gallery56, maps4

SIZE, STEP, COLUMNS, INSIDE = 96, 100, 16, 80                  # (a picture, from one to the next on the sheet: nothing of its neighbours beside it, the pictures a row, the inside of a window)
KEPT = 3                                                       # (raised when the pictures change)
PLAIN, SHAPE, GROUND, FIELD = "#141416", "#9a9aa4", 8, 76               # the inside of a window over nothing, a shape alone, the ground shown under a monster's feet (the picture's pixels), where Dragon Warrior's stand in their window
PLACES = {"tl": (-1, -1), "tr": (1, -1), "bl": (-1, 1), "br": (1, 1), "l": (-1, 0), "r": (1, 0), "t": (0, -1), "b": (0, 1), "c": (0, 0)}
# the pictures of each game's achievements, but those their kind says (_own): an achievement, its line
PICTURES = {k: dict(x.split(" ", 1) for x in v.strip().splitlines()) for k, v in {
    "mobile/dq4": """
prologue ^haout:0_8 c106
angus c1@l c2@r
chapter_1 c7@l c8@r
castle_escape ^cbout:0_0 c109
armlet x134
tsar_voice c36 i190*1@tr
tourney ^cccf2:0_0 c109
chapter_2 c112@l c115@r c109
old_man_finn ^mfout:0_0 c5@l c118@r
finn_junior c62
fox c141
war x139
statue c33@l x140*1@br
mercenaries f10/f11
own_shop c118 i189*1@br
takings i189
royal_order i7 i46*1@br
tunnel w10
chapter_3 f6
secret_door c34 i188*1@tr
oojam_farewell ^ceout:0_0 c132
chapter_4 c121@l c124@r
village ^mlout1:0_0 c151
token_gesture ^dfb1a:0_-5 c17 t1000@b
sisters_join f7/f8
wagon c137
holy_embers x146
torneko_joins ^mfout:0_0 c118
three_lights f0*1@tl f3*1@tr f4*1@bl f5*1@br
colossus w15
demon_council ^cjf2b:0_4 c127
balloon c183
orifiela f15
zenithia ^ckout:-1_14.5*1
nadiria_guardians m143/m144/m146/m147
psaro m174
foo_chow m300/m302
rose pdpoe10 c135
waaargh c13 i190*1@tr
aamon m304
eggquality c80@l c168@r
pandemonium x42*1@tl x72*1@tr x82*1@bl x94*1@br
town_1 w7
town_2 w6
town_3 wss0out
town_4 wss3out
migrant_town wss5out
old_psaro pdpoe06:0.0.64.80*1
jackpot pdq4slot4f.tim:68.14.80.80*1
long_shot c157@l c160@r
double_or_nothing pm8500:0.0.40.62*1@l pm8500:144.64.40.62*1@r
first_victory m0 i234*1@tr
excellent pm5017:28.2.60.60 x7
by_a_thread f0%70 i242*1@bl t1@br
cursed x90
uncursed c21
level_20 f0 t20@br
level_40 f1 t40@br
level_99 f0/f1
level_99_all f0*1@-27_-26 f2*1@0_-26 f3*1@27_-26 f4*1@-27_0 f5*1 f6*1@27_0 f7*1@-27_26 f8*1@0_26 f17*1@27_26
spells_hero pm5017:0.0.28.128*1@l pm5017:0.0.28.128*1@r c100
spells_kiryl pm5030:0.0.32.32 c112
spells_borya pm5610:0.0.40.36 c115
spells_torneko c118 x147*1@tr
spells_meena c121 x9*1@tr
spells_maya c151 c124
spells_psaro pm5019:50.4.56.56 c127
all_spells x17 t58@br
treasure_c ojar tC@br
treasure_b odrawer tB@br
treasure_a ochest tA@br
treasure_s ochest i244*1@tl tS@br
mini_medals c79 x132*1@br
collector i229
rich i215
rowand i230
zoom_all i227 x114*1@tr
big_book x157
all_defeated c157@l c160@r c163
all_loot c159@l i215*1@br
bare_minimalist x71
no_zenith_sword x33 i159
no_death c83 i159
low_level c100 t30@br
swift c49.1
hard_exp m244
hard_gold x43
hard_casino pm8500:48.0.40.62*1
hard_party f0 pm5033
hard_enemies m110
hard_encounters x116
dragon_god m135
ch_no_purchases c9 i159
ch_no_weapons x7 i159
ch_no_armor x47 i159
ch_no_items x111 i159
ch_no_magic x29 i159
ch_permadeath c83
ch_leader_down c100@t c83*1@bl c83*1@br
ch_no_church c21 i159
ch_no_bank i189 i159
ch_speedrun c100 x151*1@br
rd_items ochest i191*1@tr
rd_loot i215 i191*1@tr
rd_encounters s0 i191*1@tr
rd_bosses s174 i191*1@tr
rd_shops c9 i191*1@tr
rd_spells x17 i191*1@tr
rd_boss_encounters s174 m0*1@bl m0*1@br i191*1@tr
rd_two_bosses s178*1@l s184*1@r i191*1@tr
rd_musics x155 i191*1@tr
""",
    "mobile/dq5": """
generation_2 f2
first_recruit m222 i594*1@tr
sabrecat f20
pawns m141/m165
generation_3 c204@l c213@r
twins f13/f16
flying_carpet c304
dr_agon c56
dragon_eyes x201@l x202@r
nimzo m231
jackpot pdq5sl777b2.tim:88.14.80.80*1
long_shot c432@l c409@r
double_or_nothing pm8500:0.0.40.62*1@l pm8500:144.64.40.62*1@r
race_first c80 t1@br
race_win psgcoin.tim:20.0.80.48*1@b c83@0_-14
boards pm9001:0.66.42.42
slime_touch pm10900:88.16.80.80*1
museum x250
first_victory m222 i586*1@tr
excellent pm5018:52.4.56.56 x12
by_a_thread f2%70 i594*1@bl t1@br
cursed x145
uncursed c28
level_20 f2 t20@br
level_40 f2 t40@br
level_99 f2 t99@br
family_99 f2*1@tl f5*1@tr f13*1@bl f16*1@br
all_spells x33 t56@br
treasure_c ojar tC@br
treasure_b odrawer tB@br
treasure_a ochest tA@br
treasure_s ochest i596*1@tl tS@br
collector i581
rich i349
zoom_all i579 x164*1@tr
recruits_20 c402@l c409@r c421
recruits_all c421 i594*1@tr
big_book x254
all_defeated c425@l c434@r c432
all_loot c424@l i349*1@br
no_zenith_sword x27 i333
no_death c89 i333
low_level f1 t30@br
swift x192
hard_exp m55
hard_gold x67
hard_casino pm8500:48.0.40.62*1
hard_party f2 pm5030
hard_enemies m117
hard_encounters x170
dragon_god m181
ch_no_purchases c12 i333
ch_no_weapons x12 i333
ch_no_armor x86 i333
ch_no_items x161 i333
ch_no_magic x35 i333
ch_permadeath c89
ch_leader_down c200@t c89*1@bl c89*1@br
ch_no_church c28 i333
ch_no_bank i349 i333
ch_speedrun c200 x257*1@br
ch_no_recruit c80 i333
ch_monster_death c80@t c89@b
ch_recruit_limit c80@-22_-14 c80@22_-14 c80@0_16
rd_items ochest i351*1@tr
rd_loot i349 i351*1@tr
rd_encounters s222 i351*1@tr
rd_bosses s231 i351*1@tr
rd_shops c12 i351*1@tr
rd_spells x33 i351*1@tr
rd_boss_encounters s231 m222*1@bl m222*1@br i351*1@tr
rd_two_bosses s226*1@l s245*1@r i351*1@tr
rd_musics x198 i351*1@tr
""",
    "mobile/dq6": """
murdaw m210
vocation c28 i590*1@tr
tests m218/m219/m220
flying_carpet c304
ramias x66
demons_at_arms m223
celestial_reins c301 x212*1@tr
mortamor m238
job_1 c196 x11*1@br
job_2 c122 x44*1@br
job_3 c57 x37*1@br
job_4 c28 x41*1@br
job_5 c149 x31*1@br
job_6 c45 x251*1@br
job_7 c116 x24*1@br
job_8 c12 i585*1@br
job_9 c505
job_10 c159 x54*1@br
job_11 c27 x71*1@br
job_12 c120 x146*1@br
job_13 c108 x221*1@br
job_14 c115 x62*1@br
job_15 c62 x191*1@br
job_16 c181 x66*1@br
job_17 m116
job_18 m137
all_jobs c122@l c28@r c57
all_jobs_all f1*1@tl f2*1@tr f3*1@bl f5*1@br
jackpot pdq5sl777b2.tim:88.14.80.80*1
double_or_nothing pm8500:0.0.40.62*1@l pm8500:144.64.40.62*1@r
slime_arena ^s10ub1a:5_1.3 c80 pmedal3.tim*1@tr
best_dresser ^s30db1b:0_-0.5 c200 x199*1@tr
curling ^h01uk1f1:-2.5_3.5 c80
dreams i590*1@tl i582*1@br c74
first_victory m15 i586*1@tr
excellent pm5018:52.4.56.56 x11
by_a_thread f1%70 i594*1@bl t1@br
cursed x152
uncursed c28
level_20 f1 t20@br
level_40 f1 t40@br
level_99 f1 t99@br
party_99 f1/f2/f3
all_spells x36 t60@br
treasure_c ojar tC@br
treasure_b odrawer tB@br
treasure_a ochest tA@br
treasure_s ochest i596*1@tl tS@br
mini_medals c55 x237*1@br
collector i581
rich i348
zoom_all i579 x212*1@tr
slime_friends c416@l c400@r c406
big_book x229
all_defeated c427@l c425@r c428
all_loot c426@l i348*1@br
no_ramias x66 x243
no_death c89 x243
low_level c200 t30@br
swift c74.1
hard_exp m155
hard_gold x82
hard_casino pm8500:48.0.40.62*1
hard_party f1 pm5032
hard_enemies m167
hard_encounters m15/m21/m47/m14
dragon_god m148
ch_no_purchases c12 x243
ch_no_weapons x11 x243
ch_no_armor x94 x243
ch_no_items x209 x243
ch_no_magic x38 x243
ch_permadeath c89
ch_leader_down c200@t c89*1@bl c89*1@br
ch_no_church c28 x243
ch_no_bank i348 x243
ch_speedrun c200 x217*1@br
ch_vocations c57@l c196@r
rd_items ochest i350*1@tr
rd_loot i348 i350*1@tr
rd_encounters s15 i350*1@tr
rd_bosses s238 i350*1@tr
rd_shops c12 i350*1@tr
rd_spells x36 i350*1@tr
rd_boss_encounters s238 m15*1@bl m15*1@br i350*1@tr
rd_two_bosses s204*1@l s218*1@r i350*1@tr
rd_musics x241 i350*1@tr
""",
    "nes/dq1": """
leave_throne ^tile.town.04 nking
magic_key ^tile.dungeon.04 ntile.dungeon.11
green_dragon m30
gwaelin_rescued ^tile.dungeon.04 nhero_gwaelin
gwaelin_home ^tile.town.04 ngwaelin*3@l nking*3@r
stones ^tile.town.10 ntile.town.0c
silver_harp m3
staff ^tile.town.04 nwizard
golem m24
erdrick_token ^tile.world.06 nhero
axe_knight m33
erdrick_armor ^tile.town.01 nhero_both
rainbow_drop ^tile.town.0f nwizard
bridge ^tile.world.0f ntile.world.0a
passage ^tile.town.04 ntile.town.05
erdrick_sword ^tile.dungeon.04 nhero_weapon
dragonlord m39
first_victory m0
excellent nhero_weapon m1*2@br
by_a_thread nhero t1@br
metal_slime m16
cursed nhero m3*1@br
uncursed nwizard
level_10 nhero t10@br
level_20 nhero_weapon t20@br
level_30 nhero_both t30@br
all_spells nwizard t10@br
collector ntile.town.0c
rich nmerchant
bestiary m0*1@tl m2*1@tr m11*1@bl m6*1@br
dragonlord_gwaelin m39 nhero_gwaelin*2@br
no_erdrick_sword nhero_shield x*4@br
no_death nking x*4@br
low_level nhero t20@br
swift nhero t3@br
hard_exp m9
hard_gold nvillager
hard_party m11
hard_enemies m35
hard_encounters m0*2@tl m1*2@tr m16*2@bl m0*2@br
dragon_god m38
ch_no_armor nhero_weapon x*4@br
ch_no_weapons nhero x*4@br
ch_no_magic nwizard x*4@br
ch_no_items ntile.town.0c x*4@br
ch_permadeath m36
ch_speedrun nhero t0@bl t0@br
ch_no_purchases ntile.town.13 x*4@br
rd_enemies s0 t?@tr
rd_bosses s39 t?@tr
rd_items ntile.town.0c t?@tr
rd_shops ntile.town.13 t?@tr
rd_spells nwizard t?@tr
rd_musics s24 t?@tr
""",
}.items()}
_LOCKS = {}
LAYER = re.compile(r"([a-z])([^*%@]*)(?:\*([\d.]+))?(?:%(\d+))?(?:@(\S+))?")


def _own(key, kind):
    """The line of an achievement by what unlocks it (the ports' LIST): the monster beaten, the item owned, the member who joins or reaches the last level; None: none."""
    what, *rest = kind
    of = rest[0] if rest else None
    if key not in gallery4.DQ456_GALLERY:
        return None
    if what == "beaten":
        return f"m{of}"
    if what in ("owned", "owned_any"):
        return f"x{of if what == 'owned' else of[0]}"
    if what in ("joined", "joined_all", "joined_any", "level_of"):
        members = {m["n"]: m for m in allies.members(key)}
        m = members.get(of[0] if isinstance(of, tuple) else of)
        n = m and allies.face_of(key, m["icon"])
        return None if m is None else (f"f{n}" if n is not None else f"c{m['sheet']}") + (" t99@br" if what == "level_of" else "")
    return None


def _window(key):
    """(The game's own window as large as a picture, its inside, see-through, cut out; the inside alone, plain)."""
    import numpy as np
    from PIL import Image, ImageDraw
    frame, half = gallery.window(key), SIZE // 2
    out, edges = Image.new("RGBA", (half, half)), (0, 8, half - 8, half)
    for i in range(9):
        x, y = i % 3, i // 3
        out.paste(frame.crop((8 * x, 8 * y, 8 * x + 8, 8 * y + 8)).resize((edges[x + 1] - edges[x], edges[y + 1] - edges[y]), Image.Resampling.NEAREST), (edges[x], edges[y]))
    hole = out.copy()
    ImageDraw.floodfill(hole, (half // 2, half // 2), (1, 2, 3, 4))
    mask = Image.fromarray(((np.array(hole) == (1, 2, 3, 4)).all(-1) * 255).astype(np.uint8))
    out.paste((0, 0, 0, 0), (0, 0), mask)
    big = lambda im: im.resize((SIZE, SIZE), Image.Resampling.NEAREST)      # noqa: E731
    plain = Image.new("RGBA", (SIZE, SIZE)); plain.paste(PLAIN, (0, 0), big(mask))
    return big(out), plain


def _ground(img, scale):
    """A picture of the game that fills the inside of the window, `scale` times larger."""
    from PIL import Image
    out, edge = Image.new("RGBA", (SIZE, SIZE)), (SIZE - INSIDE) // 2
    out.paste(img.convert("RGBA").resize((img.width * scale, img.height * scale), Image.Resampling.NEAREST), (edge, edge))
    return out


def _written(text, font, size):
    """A text in a game's font, a pixel of it one of the picture's, white with a black edge."""
    from PIL import Image, ImageDraw, ImageFont
    font = ImageFont.truetype(str(font), size)
    x0, y0, x1, y1 = map(int, font.getbbox(text))
    shape = Image.new("1", (x1 - x0, y1 - y0))
    ImageDraw.Draw(shape).text((-x0, -y0), text, font=font, fill=1)
    out = Image.new("RGBA", (x1 - x0 + 2, y1 - y0 + 2))
    for dx, dy in ((0, 0), (1, 0), (2, 0), (0, 1), (2, 1), (0, 2), (1, 2), (2, 2)):
        out.paste("#000", (dx, dy), shape)
    out.paste("#fff", (1, 1), shape)
    return out


def _faded(img, opacity):
    img.putalpha(img.getchannel("A").point(lambda v: v * opacity // 100))
    return img


class _Mobile:
    """The pictures of DQ IV, V or VI."""

    def __init__(self, key):
        self.key, self.kept, self.window = key, {}, _window(key)
        self.models, self.atlases = gallery4._dq4_read(key)

    def texture(self, name):
        from PIL import Image
        if name not in self.kept:
            data = self.atlases.get(name) or gallery4._dq4_picture_res(self.key, name)
            self.kept[name] = Image.open(io.BytesIO(data)).convert("RGBA")
        return self.kept[name]

    def modelled(self, name):
        """A texture of the maps' models (its Unity data pack's: upside down there)."""
        from PIL import Image
        if "models" not in self.kept:
            from . import games
            games._sound_stand_in()
            import UnityPy
            with sources.Zip(gallery4._dq456_files(self.key)[0]) as z:
                env = UnityPy.load(z.read("assets/bin/Data/datapack.unity3d"))
            self.kept["models"] = {o.peek_name(): o for o in env.objects if o.type.name == "Texture2D" and "." in o.peek_name()}
        if name not in self.kept:
            self.kept[name] = self.kept["models"][name].read().image.convert("RGBA").transpose(Image.Transpose.FLIP_TOP_BOTTOM)
        return self.kept[name]

    def items(self):
        return gallery4.dq4_items(self.key) if self.key == gallery4.DQ4 else gallery56.items(self.key)

    def monster(self, n):
        """A monster at rest, as large as it is (its first picture)."""
        from PIL import Image
        m = next(x for x in self.models if x["n"] == n)
        f = m["frames"][0]
        out = Image.new("RGBA", (f["w"], f["h"]))
        gallery4.draw_parts(out, self.texture(m["atlas"].rsplit("/", 1)[1][:-4]), m["cells"], f["parts"])
        return out.crop(out.getbbox())

    def scenery(self, n):
        """The scenery a monster is met on."""
        m = next(x for x in self.models if x["n"] == n)
        return next((s["id"] for s in m["scenes"]), None)

    def behind(self, name, scale):
        """A battle's scenery, its ground where the monster stands at the bottom of the window."""
        c = gallery4._dq4_map_cache(self.key, name, day_first=False)
        if c is None:
            return None
        img, feet, room = gallery4._dq4_scene(self.key, c, 1, sharp=True), next(m["feet"] for m in self.models), INSIDE // scale
        x, y = img.width // 2 - room // 2, min(img.height - room, feet[1] + GROUND // scale - room)
        return _ground(img.crop((x, y, x + room, y + room)), scale)

    def place(self, name, x, z, scale=2):
        """A place of a map as the game shows it, a pixel of it `scale` of the picture's, (x, z) in its middle."""
        import numpy as np
        from PIL import Image
        c = gallery4._dq4_map_cache(self.key, name, day_first=False)
        if c is None:
            return None
        ct, st, k = math.cos(math.radians(maps4.TAKE_LEAN)), math.sin(math.radians(maps4.TAKE_LEAN)), INSIDE // scale
        seen, span = lambda p: (p[:, 0], p[:, 1] * ct + p[:, 2] * st, p[:, 2] * ct - p[:, 1] * st), k / 16      # noqa: E731  (16 pixels a step of the map)
        up, groups = z * st, {}
        for g, (pos, uv, col) in c["groups"].items():
            if uv is None or col is None or len(pos) < 3:
                continue
            n = len(pos) // 3 * 3
            sx, sy, _ = (v[:n].reshape(-1, 3) for v in seen(pos))
            keep = (sx[:, 1] - sx[:, 0]) * (sy[:, 2] - sy[:, 0]) - (sx[:, 2] - sx[:, 0]) * (sy[:, 1] - sy[:, 0]) < 0      # (its front alone, and what is in sight)
            keep &= (sx.max(1) > x - span / 2) & (sx.min(1) < x + span / 2) & (sy.max(1) > up - span / 2) & (sy.min(1) < up + span / 2)
            keep = np.repeat(keep, 3)
            if keep.any():
                groups[g] = [a[:n][keep] for a in (pos, uv, col)]
        img = np.zeros((k, k, 3), np.float32)
        gallery4._dq4_raster({**c, "groups": groups}, k, k, lambda p: (lambda a, b, d: ((a - x) / span * k + k / 2, k / 2 - (b - up) / span * k, np.ones(len(p)), d))(*seen(p)), img, sharp=True)
        return _ground(Image.fromarray((np.clip(img, 0, 1) * 255).astype(np.uint8)), scale)

    def symbol(self, what):
        """A place as the world's map shows it: its picture's number, or the one of a map."""
        from PIL import Image
        n = int(what) if what.isdigit() else next(p["icon"] for w in range(len(maps4.WORLDS[self.key])) for p in maps4.symbols(self.key, w) if p["map"] == what)
        x, bottom, w, h = maps4.CH_ICONS_V2.get(self.key[7:], maps4.CH_ICONS_DQ4)[n]
        sheet = self.texture("symbol" if self.key == "mobile/dq6" else "field").transpose(Image.Transpose.FLIP_TOP_BOTTOM)
        return sheet.crop((x, sheet.height - bottom, x + w, sheet.height - bottom + h))

    def layer(self, kind, what):
        """(a picture, its scale unless said)."""
        from PIL import Image
        if kind in ("m", "s"):
            img = self.monster(int(what))
            if kind == "s":
                img = Image.composite(Image.new("RGBA", img.size, SHAPE), Image.new("RGBA", img.size), img.getchannel("A").point(lambda v: 255 * (v > 60)))
            return img, 2 if max(img.size) * 2 <= INSIDE + 4 else 1
        if kind == "f":
            n, base = int(what), allies.FACES[allies._v(self.key)][3]
            return self.layer("i", base + n + (self.key == "mobile/dq6" and n > 6))      # (allies.face_of)
        if kind == "i":
            n = int(what)
            return self.texture("MenuTexture").crop((n % 32 * 32, n // 32 * 32, n % 32 * 32 + 32, n // 32 * 32 + 32)), 2
        if kind == "c":
            h, _, way = what.partition(".")
            img = self.texture(f"h{int(h):03d}")
            w, high, dx, dy, rows = (24, 32, 24, 32, 8 if img.height >= 256 else 4) if self.key == gallery4.DQ4 else (40, 48, 64, 64, 4) if img.width == 256 else (32, 32, 32, 32, img.height // 32)
            row = int(way) if way else rows // 2 if rows > 1 else 0
            out = img.crop((dx, row * dy + dy - high, dx + w, row * dy + dy))
            return out.crop(out.getbbox()), 2
        if kind == "x":
            return self.layer("i", next(i["icon"] for i in self.items() if i["n"] == int(what)))
        if kind == "w":
            img = self.symbol(what)
            return img.crop(img.getbbox()), 2 if max(img.getbbox()[2:]) <= 48 else 1
        if kind == "p":
            name, _, cell = what.partition(":")
            img = self.texture(name) if "." not in name else self.modelled(name)
            x, y, w, h = map(int, cell.split(".")) if cell else (0, 0, *img.size)
            return img.crop((x, y, x + w, y + h)), 2
        if kind == "o":
            return Image.open(io.BytesIO(maps4.container(self.key, what))).convert("RGBA"), 2
        if kind == "t":
            if "font" not in self.kept:
                self.kept["font"] = Workshop().game_font(self.key, "message")
            return _written(what, self.kept["font"], 24), 2
        raise ValueError(kind)


class _Famicom:
    """The pictures of Dragon Warrior or Dragon Quest."""

    def __init__(self, key):
        models, data, _ = gallery._read(*key.split("/"))
        self.key, self.models, self.battle, self.window = key, {m["id"]: m for m in models}, data["battle"], _window(key)

    def picture(self, name):
        """A model facing the player, still."""
        import base64
        from PIL import Image
        m = self.models[name]
        n = next((s["frames"][0] for a in m.get("anims") or () for s in a["steps"] if s["orient"] == m["front"]), 0)
        f = m["frames"][n]
        colours = [(*bytes.fromhex(c[1:]), 255) if c else (0, 0, 0, 0) for c in m["palettes"][f["pal"]]]
        img = Image.new("RGBA", (f["w"], f["h"]))
        img.putdata([colours[i] for i in base64.b64decode(f["px"])])
        return img

    def scenery(self, n):
        """What is behind an enemy in its battle: outside, its field (a dungeon: nothing)."""
        return "outside" if self.models[f"monster.{n:02d}"].get("battle") == "outside" else None

    def behind(self, name, scale):
        """The field of a battle, its ground at the bottom of the window."""
        import base64
        from PIL import Image
        sc, room = self.battle[name], INSIDE // scale
        colours = [bytes.fromhex(c[1:]) for c in sc["palette"]]
        img = Image.frombytes("RGB", (sc["w"], sc["h"]), b"".join(colours[i] for i in base64.b64decode(sc["px"])))
        x, y = (sc["w"] - room) // 2, FIELD - room + GROUND // scale
        return _ground(img.crop((x, y, x + room, y + room)), scale)

    def place(self, name):
        """A tile of its maps, repeated."""
        from PIL import Image
        tile, out = self.picture(name), Image.new("RGBA", (INSIDE // 4, INSIDE // 4))
        for i in range(0, out.width, tile.width):
            for j in range(0, out.height, tile.height):
                out.paste(tile, (i, j))
        return _ground(out, 4)

    def layer(self, kind, what):
        from PIL import Image
        if kind in ("m", "s"):
            img = self.picture(f"monster.{int(what):02d}")
            img = img.crop(img.getbbox())
            if kind == "s":
                img = Image.composite(Image.new("RGBA", img.size, SHAPE), Image.new("RGBA", img.size), img.getchannel("A"))
            return img, 2 if max(img.size) * 2 <= INSIDE + 4 else 1
        if kind == "n":
            img = self.picture(what)
            return img, 4 if max(img.size) <= 20 else 2
        if kind == "t":                                        # (its digits and its question mark: 8 x 8 letters, white, a black edge)
            sheet, mark = ("sheet.1", 0x4B) if self.key == "nes/dq1" else ("sheet.0", 0x60)
            font, out = self.picture(sheet), Image.new("RGBA", (8 * len(what) + 2, 10))
            shape = Image.new("L", out.size)
            for i, c in enumerate(what):
                n = mark if c == "?" else int(c)
                shape.paste(font.crop((n % 16 * 8, n // 16 * 8, n % 16 * 8 + 8, n // 16 * 8 + 8)).convert("L").point(lambda v: 255 * (v > 40)), (1 + 8 * i, 1))
            for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (1, 1), (-1, 1), (1, -1), (0, 0)):
                moved = Image.new("L", out.size); moved.paste(shape, (dx, dy))
                out.paste("#000" if dx or dy else "#fff", (0, 0), moved)
            return out, 3
        if kind == "x":                                        # (without: its letter that is a cross, in its red)
            sheet, n = ("sheet.1", 0x3B) if self.key == "nes/dq1" else ("sheet.0", 0x3F)
            shape = self.picture(sheet).crop((n % 16 * 8, n // 16 * 8, n % 16 * 8 + 8, n // 16 * 8 + 8)).convert("L").point(lambda v: 255 * (v > 40))
            return Image.composite(Image.new("RGBA", (8, 8), "#e0304c"), Image.new("RGBA", (8, 8)), shape), 8
        raise ValueError(kind)


def _inside(game, line):
    """What a line shows in the window (SIZE x SIZE, see-through where nothing is)."""
    from PIL import Image
    parts, back, first = line.split(), None, None
    if parts[0][0] == "^":
        name, _, at = parts.pop(0)[1:].partition(":")
        at, _, big = at.partition("*")
        back = game.place(name, *(map(float, at.split("_")) if at else ()), **({"scale": int(big)} if big else {}))
    elif parts[0][0] == "~":
        first = parts.pop(0)[1:]
    layers = []
    for p in parts:
        kind, what, scale, opacity, at = LAYER.fullmatch(p).groups()
        img, own = game.layer(kind, what)
        scale = float(scale) if scale else own
        w, h = round(img.width * scale), round(img.height * scale)
        x, y = (((INSIDE - v) / 2 * side for v, side in zip((w, h), PLACES[at])) if at in PLACES else map(float, at.split("_")) if at else (0, 0))
        if first is None and kind == "m" and not layers and not at and back is None:
            first = game.scenery(int(what))
            y = INSIDE / 2 - GROUND - h / 2 if h <= INSIDE - GROUND else 0      # (it stands on its ground; higher than the window: its top)
        layers.append((img, w, h, opacity, x, y))
    if first:
        back = game.behind(first, 2 if layers and layers[0][1] == 2 * layers[0][0].width else 1)
    out = back or Image.new("RGBA", (SIZE, SIZE))
    for img, w, h, opacity, x, y in layers:
        img = img if (w, h) == img.size else img.resize((w, h), Image.Resampling.NEAREST)
        if opacity:
            img = _faded(img, int(opacity))
        left, top = round(SIZE / 2 + x - w / 2), round(SIZE / 2 + y - h / 2)
        if h > INSIDE and y == 0:
            top = (SIZE - INSIDE) // 2 + 2
        whole = Image.new("RGBA", (SIZE, SIZE)); whole.paste(img, (left, top)); out.alpha_composite(whole)
    return out


def draw(game, line):
    """A picture (SIZE x SIZE) from its line."""
    frame, plain = game.window
    strips, out, edge = line.split("/"), plain.copy(), (SIZE - INSIDE) // 2
    if len(strips) == 1:
        out.alpha_composite(_inside(game, line))
    else:                                                      # (the middle of each)
        columns, rows = (2, 2) if len(strips) == 4 else (len(strips), 1)
        w, h = INSIDE // columns, INSIDE // rows
        for i, one in enumerate(strips):
            out.alpha_composite(_inside(game, one).crop(((SIZE - w) // 2, (SIZE - h) // 2, (SIZE + w) // 2, (SIZE + h) // 2)), (edge + i % columns * w, edge + i // columns * h))
    out.putalpha(plain.getchannel("A"))                        # (nothing out of the window)
    out.alpha_composite(frame)
    return out


def lines(key):
    """[(an achievement, its line or None)] in the order of the game's list."""
    from . import bonus
    own = PICTURES["nes/dq1" if key == "famicom/dq1" else key]
    return [(n, own.get(n) or _own(key, kind)) for n, _, kind in bonus.achievements(key).LIST]


def ready(key):
    return bool(gallery4._dq456_ready(key) if key in gallery4.DQ456_GALLERY else sources.nes_rom() if key == "nes/dq1" else sources.famicom_rom())


def file(key):
    return gallery4._kept_folder(key) / f"medals-{zlib.crc32(repr((KEPT, lines(key))).encode()):08x}.png"


def url(key):
    """The address of a game's sheet; None without the game."""
    return f"/gallery/{key}/medals.png?{file(key).stem}" if ready(key) else None


def sheet(key):
    """The pictures of a game's achievements on one sheet (PNG, COLUMNS a row, in the order of its list; see-through: one that could not be drawn), kept in data/cache/gallery as medals-<...>.png; None without the game."""
    from PIL import Image
    if not ready(key):
        return None
    todo, f = lines(key), file(key)
    with _LOCKS.setdefault(key, threading.Lock()):
        if f.is_file():
            return f.read_bytes()
        game, whole = _Mobile(key) if key in gallery4.DQ456_GALLERY else _Famicom(key), True
        out = Image.new("RGBA", (COLUMNS * STEP, -(-len(todo) // COLUMNS) * STEP))
        for i, (n, line) in enumerate(todo):
            try:
                out.paste(draw(game, line), (i % COLUMNS * STEP, i // COLUMNS * STEP))
            except Exception as e:                             # (what its port has not made yet: a map...)
                whole = False
                print(f"medals: {key} {n}: {e!r}")
        buf = io.BytesIO()
        out.save(buf, "PNG")
        if whole:
            f.parent.mkdir(parents=True, exist_ok=True)
            for old in f.parent.glob("medals-*.png"):
                old.unlink(missing_ok=True)
            tmp = f.with_suffix(".tmp")
            tmp.write_bytes(buf.getvalue())
            tmp.replace(f)
        return buf.getvalue()
