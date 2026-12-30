"""The picture of each achievement, made of its game's own pictures (its monsters on their scenery, its items, its party, its characters, its places, its effects): drawn once, all of a game's
on one sheet kept in data/cache/gallery (sheet); shown by the hub's Achievements tab and by the ports' cards (ports/hub_card.py).

A picture is a line of layers, one over another (PICTURES; an achievement without a line: what its kind says, _own):
  m<n> a monster (s<n>: its shape alone), i<n> an icon of the game's sheet (its items'...), f<n> a face of the party (the battles' windows'), c<h> a character of the maps (c<h>.<row>: another of its ways),
  x<n> the icon of the item n, p<texture>[:<x>.<y>.<w>.<h>] a texture or a piece of it, o<kind> a container (maps4.container), t<text> in the game's font; Dragon Warrior: its models by their names (hero_gwaelin, tile.town.14), its monsters, its letters;
  after it *<scale> (a pixel of the game: 2 of the picture's; a big monster's: 1), %<its opacity> and @<place> (from the middle: a corner of PLACES or <x>.<y>);
  several pictures between "/": side by side, a strip of each; first ~<a battle's scenery> or ^<map>:<x>.<z>.<span> (a place seen as in the game, span units wide): what is behind them, else the colours of the achievement's section.
"""

import io
import math
import re
import threading
import zlib

from translation import sources

from . import allies, gallery, gallery4, gallery56, maps4, titles

SIZE, COLUMNS = 96, 16
KEPT = 1                                                       # (raised when the pictures change)
PLACES = {"tl": (-22, -22), "tr": (22, -22), "bl": (-22, 22), "br": (22, 22), "l": (-22, 0), "r": (22, 0), "t": (0, -22), "b": (0, 22), "c": (0, 0)}
# behind a picture without a scenery: the colours of its section (its middle, its edges)
SECTIONS = {"battles": ("#a8483f", "#3d1418"), "levels": ("#4a78c8", "#142350"), "collection": ("#c79a3c", "#4a300c"), "feats": ("#8a58c0", "#2a1450"), "difficulty": ("#c0562c", "#45160a"),
            "challenges": ("#5a6478", "#1a2030"), "randomizer": ("#3aa088", "#0c3a34"), "jobs": ("#4d9a4a", "#163a1a"), "games": ("#c04a88", "#46122e"), "casino": ("#c04a88", "#46122e"),
            "town": ("#6aa84a", "#1e3c16")}
STORY = ("#4a8ac0", "#12304e")
# the pictures of each game's achievements, but those their kind says (_own): an achievement, its line
PICTURES = {k: dict(x.split(" ", 1) for x in v.strip().splitlines()) for k, v in {
    "mobile/dq4": """
prologue ^haout:0_8_14 c106
angus c1@l c2@r
chapter_1 c7@l c8@r
castle_escape ^cbout:0_0_20 c109
armlet x134
tsar_voice c36 i190@tr
tourney ^cccf2:0_0_24 c109
chapter_2 c112@-28.0 c115@28.0 c109
old_man_finn ^mfout:0_0_14 c5@l c118@r
finn_junior c62
fox c141
war x139
statue c33@l x140@br
mercenaries f10/f11
own_shop pshop:60.60.96.96*1 c118
takings i189
royal_order i7@tl i46@br
tunnel ^dfb1b:0_0_16
chapter_3 f6
secret_door c34 i188@tr
oojam_farewell ^ceout:0_0_14 c132
chapter_4 c121@l c124@r
village ^mlout1:0_0_14 c151
token_gesture ^dfb1a:0_-5_16 c17 t1000@b
sisters_join f7/f8
wagon c137
holy_embers x146
torneko_joins ^mfout:0_0_14 c118
three_lights f3/f4/f5
colossus ^sjout:0_24_30
demon_council ^cjf2b:0_4_12 c127
balloon c183
orifiela f15
zenithia ^ckout:0_10_30
nadiria_guardians m143/m144/m146/m147
psaro m174
foo_chow m300/m302
rose pdpoe10*1.5 c135
waaargh c13 i190@tr
aamon m304
eggquality c80@l c168@r
pandemonium x42*1@tl x72*1@tr x82*1@bl x94*1@br
town_1 ^ss1out:0_0_30
town_2 ^ss2out:0_0_30
town_3 ^ss3out:0_0_30
town_4 ^ss4out:0_0_30
migrant_town ^ss5out:0_0_30
old_psaro pdpoe06:0.0.64.110*1.5
jackpot pdq4slot4f.tim*.5
long_shot c157@l c160@r
double_or_nothing pm8500:0.0.40.62*1@l pm8500:144.64.40.62*1@r
first_victory m0 i234*1@tr
excellent pm5017:28.2.60.60*1.5 x7
by_a_thread f0%70 i242@bl t1@br
cursed x90
uncursed c21
level_20 f0 t20@br
level_40 f1 t40@br
level_99 f0/f1
level_99_all f0*.334@-32.-32 f2*.334@0.-32 f3*.334@32.-32 f4*.334@-32.0 f5*.334 f6*.334@32.0 f7*.334@-32.32 f8*.334@0.32 f17*.334@32.32
spells_hero pm5017:0.0.28.128*.9@l pm5017:0.0.28.128*.9@r c100
spells_kiryl pm5030:0.0.32.32*3 c112
spells_borya pm5610:0.0.64.64*2 c115
spells_torneko x147 c118@bl
spells_meena x9@tr c121@bl
spells_maya c151*3 c124
spells_psaro pm5019:0.0.128.128*1 c127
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
all_defeated c157@t c160@bl c163@br
all_loot c159@l i215@br
bare_minimalist x71
no_zenith_sword x33 i159@br
no_death c83 i159@br
low_level c100 t30@br
swift c49.1
hard_exp m244
hard_gold x43
hard_party f0 pm5033*1.5
hard_enemies m110
hard_encounters x116
dragon_god m135
ch_no_purchases pshop:0.0.256.256*.5 c9 i159@br
ch_no_weapons x7 i159@br
ch_no_armor x47 i159@br
ch_no_items x111 i159@br
ch_no_magic x29 i159@br
ch_permadeath c83
ch_leader_down c100@t c83*1@bl c83*1@br
ch_no_church c21 i159@br
ch_no_bank pshcoin1.tim i159@br
rd_items ochest i191@tr
rd_loot i215 i191@tr
rd_encounters s0 i191@tr
rd_bosses s174 i191@tr
rd_shops pshop:0.0.256.256*.5 c9 i191@tr
rd_spells x17 i191@tr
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
jackpot pdq5sl777b2.tim*.5
long_shot c432@-20.0 c409@26.6
double_or_nothing pm8500:0.0.40.62*1@l pm8500:144.64.40.62*1@r
race_first c80 t1@br
race_win psgcoin.tim:0.0.128.46*.75@0.-20 c83@0.18
boards pm9001:0.66.42.42
slime_touch pm10900:0.0.256.384*.28
museum x250
first_victory m222 i586*1@tr
excellent pm5018:44.0.62.64*1.5 x12
by_a_thread f2%70 i594@bl t1@br
cursed x145
uncursed c28
level_20 f2 t20@br
level_40 f2 t40@br
level_99 f2 t99@br
family_99 f2*1@-24.-24 f5*1@24.-24 f13*1@-24.24 f16*1@24.24
all_spells x33 t56@br
treasure_c ojar tC@br
treasure_b odrawer tB@br
treasure_a ochest tA@br
treasure_s ochest i596*1@tl tS@br
collector i581
rich i349
zoom_all i579 x164*1@tr
recruits_20 c421@t c402@bl c409@br
recruits_all c421 i594*1@tr
big_book x254
all_defeated c432@t c425@bl c434@br
all_loot c424@l i349@br
no_zenith_sword x27 i333@br
no_death c89 i333@br
low_level f1 t30@br
swift x192
hard_exp m55
hard_gold x67
hard_party f2 pm5030*1.5
hard_enemies m117
hard_encounters x170
dragon_god m181
ch_no_purchases pyorozu_pic:60.0.160.160*.6 i333@br
ch_no_weapons x12 i333@br
ch_no_armor x86 i333@br
ch_no_items x161 i333@br
ch_no_magic x35 i333@br
ch_permadeath c89
ch_leader_down c200@t c89*1@bl c89*1@br
ch_no_church c28 i333@br
ch_no_bank pshcoin1.tim i333@br
ch_no_recruit c80 i333@br
ch_monster_death c80@t c89@b
ch_recruit_limit c80@-24.-14 c80@24.-14 c80@0.16
rd_items ochest i351@tr
rd_loot i349 i351@tr
rd_encounters s222 i351@tr
rd_bosses s231 i351@tr
rd_shops pyorozu_pic:60.0.160.160*.6 i351@tr
rd_spells x33 i351@tr
""",
    "mobile/dq6": """
murdaw m210
vocation c28 i590*1@tr
tests m218/m219/m220
flying_carpet c304
ramias x66
demons_at_arms m223
celestial_reins c301 x212@tr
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
all_jobs c57@tl c122@tr c28@bl c196@br
all_jobs_all f1*1@-24.-24 f2*1@24.-24 f3*1@-24.24 f5*1@24.24
jackpot pdq5sl777b2.tim*.5
double_or_nothing pm8500:0.0.40.62*1@l pm8500:144.64.40.62*1@r
slime_arena ^s10ub1a:5_1.3_12 c80 pmedal3.tim*1@tr
best_dresser ^s30db1b:0_-0.5_8 c200 x199*1@tr
curling ^h01uk1f1:-2.5_3.5_3 c80@b
dreams i590@t i582@b
first_victory m15 i586*1@tr
excellent pm5018:44.0.62.64*1.5 x11
by_a_thread f1%70 i594@bl t1@br
cursed x152
uncursed pkyokai_pic:50.20.160.160*.6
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
rich i349
zoom_all i579 x212*1@tr
slime_friends c406@t c416@bl c400@br
big_book x229
all_defeated c428@t c427@bl c425@br
all_loot c426@l i349@br
no_ramias x66 x243@br
no_death c89 x243@br
low_level c200 t30@br
swift c74.1
hard_exp m155
hard_gold x82
hard_party f1 pm5032*1.5
hard_enemies m167
hard_encounters m15@tl m21@tr m47@bl m14@br
dragon_god m148
ch_no_purchases pyorozu_pic:60.0.160.160*.6 x243@br
ch_no_weapons x11 x243@br
ch_no_armor x94 x243@br
ch_no_items x209 x243@br
ch_no_magic x38 x243@br
ch_permadeath c89
ch_leader_down c200@t c89*1@bl c89*1@br
ch_no_church c28 x243@br
ch_no_bank pshcoin1.tim x243@br
ch_vocations c57@l c196@r
rd_items ochest i351@tr
rd_loot i349 i351@tr
rd_encounters s15 i351@tr
rd_bosses s238 i351@tr
rd_shops pyorozu_pic:60.0.160.160*.6 i351@tr
rd_spells x36 i351@tr
""",
    "nes/dq1": """
leave_throne ^tile.town.04 nking
magic_key ^tile.dungeon.04 ntile.dungeon.11
green_dragon m30
gwaelin_rescued ^tile.dungeon.04 nhero_gwaelin
gwaelin_home ^tile.town.04 ngwaelin*3@l nking*3@r
stones ^tile.town.10 ntile.town.0c
silver_harp ^tile.dungeon.10 m3
staff ^tile.town.04 nwizard
golem m24
erdrick_token ^tile.world.06 nhero
axe_knight m33*2
erdrick_armor ^tile.town.01 nhero_both
rainbow_drop ^tile.town.0f nwizard
bridge ^tile.world.0f ntile.world.0a
passage ^tile.town.04 ntile.town.05
erdrick_sword ^tile.dungeon.04 nhero_weapon
dragonlord m39
first_victory m0
excellent nhero_weapon m1*1@br
by_a_thread nhero t1@br
metal_slime m16
cursed ^tile.dungeon.16 nhero x@br
uncursed nwizard
level_10 nhero t10@br
level_20 nhero_weapon t20@br
level_30 nhero_both t30@br
all_spells nwizard t10@br
collector ntile.town.0c
rich nmerchant
bestiary m0*1@tl m2*1@tr m11*1@bl m6*1@br
dragonlord_gwaelin m39 nhero_gwaelin*2@br
no_erdrick_sword nhero_shield x@br
no_death nking x@br
low_level nhero t20@br
swift nhero t3@br
hard_exp m9
hard_gold nvillager
hard_party m11
hard_enemies m35
hard_encounters m0*1@tl m1*1@tr m16*1@bl m0*1@br
dragon_god m38
ch_no_armor nhero_weapon x@br
ch_no_weapons nhero x@br
ch_no_magic nwizard x@br
ch_no_items ntile.town.0c x@br
ch_permadeath m36*2
ch_no_purchases ntile.town.13 x@br
rd_enemies s0 t?@tr
rd_bosses s38 t?@tr
rd_items ntile.town.0c t?@tr
rd_shops ntile.town.13 t?@tr
rd_spells nwizard t?@tr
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


def _halo(colours):
    import numpy as np
    from PIL import Image
    a, b = (np.array([int(c[i:i + 2], 16) for i in (1, 3, 5)], np.float32) for c in colours)
    y, x = np.mgrid[0:SIZE, 0:SIZE] / (SIZE - 1) * 2 - 1
    d = np.clip(np.hypot(x, y * 0.9 + 0.1) / 1.15, 0, 1)[..., None]
    return Image.fromarray((a * (1 - d) + b * d).astype(np.uint8)).convert("RGBA")


def _faded(img, opacity):
    img.putalpha(img.getchannel("A").point(lambda v: v * opacity // 100))
    return img


class _Mobile:
    """The pictures of DQ IV, V or VI."""

    def __init__(self, key):
        self.key, self.kept = key, {}
        self.models, self.atlases = gallery4._dq4_read(key)

    def texture(self, name):
        from PIL import Image
        if name not in self.kept:
            data = self.atlases.get(name) or gallery4._dq4_picture_res(self.key, name)
            self.kept[name] = Image.open(io.BytesIO(data)).convert("RGBA")
        return self.kept[name]

    def modelled(self, name):
        """A texture of the maps' models (its Unity data pack's: upside down there)."""
        import zipfile
        from PIL import Image
        if "models" not in self.kept:
            from . import games
            games._sound_stand_in()
            import UnityPy
            with zipfile.ZipFile(gallery4._dq456_files(self.key)[0]) as z:
                env = UnityPy.load(z.read("assets/bin/Data/datapack.unity3d"))
            self.kept["models"] = {o.peek_name(): o for o in env.objects if o.type.name == "Texture2D" and "." in o.peek_name()}
        if name not in self.kept:
            self.kept[name] = self.kept["models"][name].read().image.convert("RGBA").transpose(Image.Transpose.FLIP_TOP_BOTTOM)
        return self.kept[name]

    def items(self):
        return gallery4.dq4_items(self.key) if self.key == gallery4.DQ4 else gallery56.items(self.key)

    def monster(self, n):
        """A monster at rest, as large as it is (its first picture's pieces, as hub/web/models.js glParts draws them)."""
        from PIL import Image
        m = next(x for x in self.models if x["n"] == n)
        sheet, f = self.texture(m["atlas"].rsplit("/", 1)[1][:-4]), m["frames"][0]
        out = Image.new("RGBA", (f["w"], f["h"]))
        for ci, fl, x, y, sx, sy, rot, alpha in f["parts"]:
            u, v, w, h, mx, my = m["cells"][ci]
            kx, ky, co, si = sx * (-1 if fl & 0x10 else 1), sy * (-1 if fl & 0x20 else 1), math.cos(rot), math.sin(rot)
            a, b, c, d = kx * co, kx * si, -ky * si, ky * co
            e, g, area = x - mx * a - my * c, y - mx * b - my * d, a * d - b * c
            if abs(area) < 1e-9 or not alpha:
                continue
            back = (d / area, -c / area, (g * c - e * d) / area, -b / area, a / area, (e * b - g * a) / area)      # (from the picture's pixels to the piece's)
            piece = sheet.crop((u, v, u + w, v + h)).transform(out.size, Image.Transform.AFFINE, back, Image.Resampling.NEAREST)
            out.alpha_composite(_faded(piece, round(alpha * 100)) if alpha < 1 else piece)
        return out.crop(out.getbbox())

    def scenery(self, n):
        """The scenery a monster is met on."""
        m = next(x for x in self.models if x["n"] == n)
        return next((s["id"] for s in m["scenes"]), None)

    def behind(self, name, scale):
        """A battle's scenery, its ground where the monster stands at the bottom of the picture."""
        from PIL import Image
        data = gallery4._dq4_picture_scene(self.key, name, True)
        if data is None:
            return None
        img, feet = Image.open(io.BytesIO(data)).convert("RGBA"), next(m["feet"] for m in self.models)
        x, y = img.width // 2, 2 * feet[1] - 48
        if scale == 1:
            img, x, y = img.resize((img.width // 2, img.height // 2), Image.Resampling.LANCZOS), x // 2, y // 2
        top = max(0, min(img.height - SIZE, y + 8 - SIZE))
        return img.crop((x - SIZE // 2, top, x + SIZE // 2, top + SIZE))

    def place(self, name, x, z, span, y=0.0):
        """A place of a map as the game shows it, `span` units wide."""
        import numpy as np
        from PIL import Image
        c = gallery4._dq4_map_cache(self.key, name, day_first=False)
        if c is None:
            return None
        ct, st, k = math.cos(math.radians(maps4.TAKE_LEAN)), math.sin(math.radians(maps4.TAKE_LEAN)), SIZE * 3
        seen = lambda p: (p[:, 0], p[:, 1] * ct + p[:, 2] * st, p[:, 2] * ct - p[:, 1] * st)      # noqa: E731
        up, groups = y * ct + z * st, {}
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
        far = gallery4._dq4_raster({**c, "groups": groups}, k, k, lambda p: (lambda a, b, d: ((a - x) / span * k + k / 2, k / 2 - (b - up) / span * k, np.ones(len(p)), d))(*seen(p)), img)
        rgba = np.dstack([np.clip(img, 0, 1), np.isfinite(far)])
        return Image.fromarray((rgba * 255).astype(np.uint8)).resize((SIZE, SIZE), Image.Resampling.LANCZOS)

    def layer(self, kind, what):
        """(a picture, its scale unless said)."""
        from PIL import Image
        if kind in ("m", "s"):
            img = self.monster(int(what))
            if kind == "s":
                img = Image.composite(Image.new("RGBA", img.size, "#10131c"), Image.new("RGBA", img.size), img.getchannel("A").point(lambda v: 255 * (v > 60)))
            return img, 2 if max(img.size) * 2 <= SIZE + 4 else 1
        if kind == "i":
            n = int(what)
            return self.texture("MenuTexture").crop((n % 32 * 32, n // 32 * 32, n % 32 * 32 + 32, n // 32 * 32 + 32)), 2
        if kind == "f":
            x, y, s = allies.face_at(self.key, int(what))
            return self.texture("MenuTexture").crop((x, y, x + s, y + s)), SIZE // s
        if kind == "c":
            h, _, way = what.partition(".")
            img = self.texture(f"h{int(h):03d}")
            w, high, dx, dy, rows = (24, 32, 24, 32, 8 if img.height >= 256 else 4) if self.key == gallery4.DQ4 else (40, 48, 64, 64, 4) if img.width == 256 else (32, 32, 32, 32, img.height // 32)
            row = int(way) if way else rows // 2 if rows > 1 else 0
            out = img.crop((dx, row * dy + dy - high, dx + w, row * dy + dy))
            return out.crop(out.getbbox()), 2
        if kind == "x":
            return self.layer("i", next(i["icon"] for i in self.items() if i["n"] == int(what)))
        if kind == "p":
            name, _, cell = what.partition(":")
            img = self.texture(name) if "." not in name else self.modelled(name)
            x, y, w, h = map(int, cell.split(".")) if cell else (0, 0, *img.size)
            return img.crop((x, y, x + w, y + h)), 2
        if kind == "o":
            return Image.open(io.BytesIO(maps4.container(self.key, what, 80))).convert("RGBA"), 1
        if kind == "t":
            from PIL import ImageDraw, ImageFont
            font = ImageFont.truetype(io.BytesIO(titles.font(self.key)), 34)
            x0, y0, x1, y1 = font.getbbox(what, stroke_width=4)
            img = Image.new("RGBA", (int(x1 - x0) + 1, int(y1 - y0) + 1))
            d = ImageDraw.Draw(img)
            d.text((-x0, -y0), what, font=font, fill="#fff", stroke_width=4, stroke_fill="#10131c"); d.text((-x0, -y0), what, font=font, fill="#fff", stroke_width=1, stroke_fill="#fff")
            return img, 1
        raise ValueError(kind)


class _Famicom:
    """The pictures of Dragon Warrior or Dragon Quest."""

    def __init__(self, key):
        self.key, self.models = key, {m["id"]: m for m in gallery._read(*key.split("/"))[0]}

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
        return None

    def place(self, name):
        """A tile of its maps, repeated."""
        from PIL import Image
        tile = self.picture(name)
        tile, out = tile.resize((tile.width * 3, tile.height * 3), Image.Resampling.NEAREST), Image.new("RGBA", (SIZE, SIZE))
        for i in range(0, SIZE, tile.width):
            for j in range(0, SIZE, tile.height):
                out.paste(tile, (i, j))
        return out

    def layer(self, kind, what):
        from PIL import Image, ImageDraw
        if kind in ("m", "s"):
            img = self.picture(f"monster.{int(what):02d}")
            img = img.crop(img.getbbox())
            if kind == "s":
                img = Image.composite(Image.new("RGBA", img.size, "#10131c"), Image.new("RGBA", img.size), img.getchannel("A"))
            return img, max(1, (SIZE + 4) // max(img.size))
        if kind == "n":
            return self.picture(what), 4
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
        if kind == "x":                                        # (a cross: without)
            img = Image.new("RGBA", (9, 9))
            d = ImageDraw.Draw(img)
            for i in range(9):
                d.point([(i, i), (min(8, i + 1), i), (8 - i, i), (min(8, 9 - i), i)], "#e0304c")
            return img, 4
        raise ValueError(kind)


def draw(game, line, section):
    """A picture (SIZE x SIZE) from its line."""
    from PIL import Image
    strips = line.split("/")
    if len(strips) > 1:                                        # (the middle of each)
        out, w = Image.new("RGB", (SIZE, SIZE)), SIZE // len(strips)
        for i, one in enumerate(strips):
            out.paste(draw(game, one, section).crop(((SIZE - w) // 2, 0, (SIZE + w) // 2, SIZE)), (i * w, 0))
        return out
    parts, back, first = line.split(), None, None
    if parts[0][0] == "^":
        name, _, at = parts.pop(0)[1:].partition(":")
        back = game.place(name, *(map(float, at.split("_")) if at else ()))
    elif parts[0][0] == "~":
        first = parts.pop(0)[1:]
    out = _halo(SECTIONS.get(section, STORY))
    layers = []
    for p in parts:
        kind, what, scale, opacity, at = LAYER.fullmatch(p).groups()
        img, own = game.layer(kind, what)
        scale = float(scale) if scale else own
        x, y = PLACES[at] if at in PLACES else map(int, at.split(".")) if at else (0, 0)
        if first is None and kind == "m" and not layers and not at and back is None:
            first = game.scenery(int(what))
            y = SIZE // 2 - 6 - img.height * scale / 2 if img.height * scale <= SIZE - 6 else 0     # (it stands on its ground; higher than the picture: its top)
        layers.append((img, scale, opacity, x, y))
    if first:
        back = game.behind(first, layers[0][1] if layers else 2)
    if back:
        out.alpha_composite(back)
    for img, scale, opacity, x, y in layers:
        if scale != 1:
            img = img.resize((round(img.width * scale), round(img.height * scale)), Image.Resampling.NEAREST if scale == int(scale) else Image.Resampling.LANCZOS)
        if opacity:
            img = _faded(img, int(opacity))
        left, top = round(SIZE / 2 + x - img.width / 2), round(SIZE / 2 + y - img.height / 2)
        if img.height > SIZE and y == 0:
            top = 4
        whole = Image.new("RGBA", (SIZE, SIZE)); whole.paste(img, (left, top)); out.alpha_composite(whole)
    return out.convert("RGB")


def lines(key):
    """[(an achievement, its line or None, its section)] in the order of the game's list."""
    from . import bonus
    a, own, section = bonus.achievements(key), PICTURES["nes/dq1" if key == "famicom/dq1" else key], None
    return [(n, own.get(n) or _own(key, kind), section := a.SECTIONS.get(n, section)) for n, _, kind in a.LIST]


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
        out = Image.new("RGBA", (COLUMNS * SIZE, -(-len(todo) // COLUMNS) * SIZE))
        for i, (n, line, section) in enumerate(todo):
            try:
                out.paste(draw(game, line, section), (i % COLUMNS * SIZE, i // COLUMNS * SIZE))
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
