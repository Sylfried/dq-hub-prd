"""The picture of each achievement: a medal drawn for it (hub/blazon.py: its shape and its colours by its section, its metal by what it is worth, its ribbon, its laurel, its crown...), what it is about on it, of
its game alone, a pixel of the game two of the picture's; all of a game's on one sheet kept in data/cache/gallery (sheet); shown by the hub's Achievements tab and by the ports' cards
(ports/hub_card.py).

A picture is a line of layers, one over another (PICTURES; an achievement without a line: what its kind says, _own):
  m<n> a monster (s<n>: its shape alone), i<n> an icon of the game's sheet (its items'...), f<n> a member of the party (its icon in the menus), c<h> a character of the maps (c<h>.<row>: another of its
  ways), x<n> the icon of the item n, w<n> or w<map> a place as the world's map shows it, p<texture>[:<x>.<y>.<w>.<h>] a texture or a piece of it, o<kind> a container (maps4.container); Dragon Warrior:
  its models by their names (nhero_gwaelin, ntile.town.14), its monsters;
  after it *<scale> (a pixel of the game: 2 of the picture's; a big monster's: 1), %<its opacity> and @<place> (against a side or a corner, PLACES, or <x>.<y> from its middle);
  first ~<a battle's scenery> or ^<map>:<x>_<z>[*<scale>] (a place of a map): what the medal's field shows, else its colours and its pattern (a monster alone: the scenery of its battles, and it comes out
  of the medal by the top);
  =<shape>.<colour>.<pattern> (any of them may be left out): instead of its section's (SECTIONS);
  +<ornament>[:<words>][@<place>]: what goes with the medal (blazon.ornament), its ribbon's words in the game's font; what its kind and its points bring by themselves: _look.
"""

import io
import math
import re
import threading
import zlib

from translation import sources
from translation.workshop import Workshop

from . import allies, blazon, gallery, gallery4, gallery56, maps4

SIZE, STEP, COLUMNS, INSIDE = 96, 100, 16, 80                  # (a picture, from one to the next on the sheet: nothing of its neighbours beside it, the pictures a row, the room on a medal)
KEPT = 6                                                       # (raised when the pictures change)
SHAPE, GROUND, FIELD = "#1c0c34", 8, 76                         # a shape alone, the ground shown under a monster's feet (the picture's pixels), where Dragon Warrior's stand in their window
FOOT = 31                                                      # (how far under the middle of its medal a monster stands)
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
mercenaries f10@-16_0 f11@16_0
own_shop c118 i189*1@br
takings i189
royal_order i7 i46*1@br
tunnel w10 =arch.orange.bricks
chapter_3 f6
secret_door c34 i188*1@tr
oojam_farewell ^ceout:0_0 c132
chapter_4 c121@l c124@r
village ^mlout1:0_0 c151
token_gesture ^dfb1a:0_-5 c17 +ribbon:1000
sisters_join f7@-16_0 f8@16_0
wagon c137
holy_embers x146
torneko_joins ^mfout:0_0 c118
three_lights f0*1@-19_-17 f3*1@19_-17 f4*1@-19_15 f5*1@19_15 +sparks
colossus w15
demon_council ^cjf2b:0_4 c127
balloon c183
orifiela f15
zenithia ^ckout:-1_14.5*1
nadiria_guardians m146 +ribbon:4
psaro m174
foo_chow m300@-16_0 m302@16_0
rose pdpoe10 c135
waaargh c13 i190*1@tr
aamon m304
eggquality c80@l c168@r
pandemonium x42*1@tl x72*1@tr x82*1@bl x94*1@br
town_1 w7 +ribbon:1
town_2 w6 +ribbon:2
town_3 wss0out +ribbon:3
town_4 wss3out +ribbon:4
migrant_town wss5out +crown
old_psaro pdpoe06:0.0.64.80*1
jackpot pdq4slot4f.tim:68.14.80.80*1 +crown
long_shot c157@l c160@r
double_or_nothing pm8500:0.0.40.62*1@l pm8500:144.64.40.62*1@r
first_victory m0 +ribbon:1
excellent pm5017:28.2.60.60 x7 +sparks
by_a_thread f0%70 i242*1@bl +ribbon:1
cursed x90 +skull@br
uncursed c21 +sparks
level_20 f0
level_40 f1
level_99 f0@-16_0 f1@16_0 +laurel +crown
level_99_all f0*1@-27_-26 f2*1@0_-26 f3*1@27_-26 f4*1@-27_0 f5*1 f6*1@27_0 f7*1@-27_26 f8*1@0_26 f17*1@27_26 +crown
spells_hero pm5017:0.0.28.128*1@l pm5017:0.0.28.128*1@r c100
spells_kiryl pm5030:0.0.32.32 c112
spells_borya pm5610:0.0.40.36 c115
spells_torneko c118 x147*1@tr
spells_meena c121 x9*1@tr
spells_maya c151 c124
spells_psaro pm5019:50.4.56.56 c127
all_spells x17 +ribbon:59 +sparks
treasure_c ojar +ribbon:C
treasure_b odrawer*1 +ribbon:B
treasure_a ochest +ribbon:A
treasure_s ochest i244*1@tl +ribbon:S
mini_medals c79 x132*1@br
collector i229
rich i215
rowand i230
zoom_all i227 x114*1@tr
big_book x157 +laurel
all_defeated c157@l c160@r c163 +swords
all_loot c159@l i215*1@br
bare_minimalist x71
no_zenith_sword x33 +barred
no_death c83 +heart@br +laurel
low_level c100 +ribbon:30 +swords
swift c49.1 +wings +glass@br
hard_exp m244 +flame@br
hard_gold x43 +flame@br
hard_casino pm8500:48.0.40.62*1 +flame@br
hard_party f0 pm5033 +flame@br
hard_enemies m110 +flame@br +swords
hard_encounters x116 +flame@br
dragon_god m135 +flame@br +crown
ch_no_purchases c9 +barred
ch_no_weapons x7 +barred
ch_no_armor x47 +barred
ch_no_items x111 +barred
ch_no_magic x29 +barred
ch_permadeath c83 +skull@br
ch_leader_down c100@t c83*1@bl c83*1@br
ch_no_church c21 +barred
ch_no_bank i189 +barred
ch_speedrun c100 +glass@br +wings
rd_items ochest +die@br
rd_loot i215 +die@br
rd_encounters s0 +die@br
rd_bosses s174*0.5 +die@br
rd_shops c9 +die@br
rd_spells x17 +die@br
rd_boss_encounters s174*0.5 m0*1@bl m0*1@br +die@br
rd_two_bosses s178*0.5@-13_0 s184*0.5@13_0 +die@br
rd_musics x155 +die@br
""",
    "mobile/dq5": """
generation_2 f2
first_recruit m222 i594*1@tr
sabrecat f20
pawns m141@-16_0 m165@16_0
generation_3 c204@l c213@r
twins f13@-16_0 f16@16_0
flying_carpet c304
dr_agon c56
dragon_eyes x201@l x202@r
nimzo m231
jackpot pdq5sl777b2.tim:88.14.80.80*1 +crown
long_shot c432@l c409@r
double_or_nothing pm8500:0.0.40.62*1@l pm8500:144.64.40.62*1@r
race_first c80 +ribbon:1
race_win psgcoin.tim:20.0.80.48*1@b c83@0_-14
boards pm9001:0.66.42.42
slime_touch pm10900:88.16.80.80*1
museum x250
first_victory m222 +ribbon:1
excellent pm5018:52.4.56.56 x12 +sparks
by_a_thread f2%70 i594*1@bl +ribbon:1
cursed x145 +skull@br
uncursed c28 +sparks
level_20 f2
level_40 f2
level_99 f2 +laurel +crown
family_99 f2*1@-16_-16 f5*1@16_-16 f13*1@-16_14 f16*1@16_14 +laurel +crown
all_spells x33 +ribbon:56 +sparks
treasure_c ojar +ribbon:C
treasure_b odrawer +ribbon:B
treasure_a ochest +ribbon:A
treasure_s ochest i596*1@tl +ribbon:S
collector i581
rich i349
zoom_all i579 x164*1@tr
recruits_20 c402@l c409@r c421
recruits_all c421 i594*1@tr
big_book x254 +laurel
all_defeated c425@l c434@r c432 +swords
all_loot c424@l i349*1@br
no_zenith_sword x27 +barred
no_death c89 +heart@br +laurel
low_level f1 +ribbon:30 +swords
swift x192 +wings +glass@br
hard_exp m55 +flame@br
hard_gold x67 +flame@br
hard_casino pm8500:48.0.40.62*1 +flame@br
hard_party f2 pm5030 +flame@br
hard_enemies m117 +flame@br +swords
hard_encounters x170 +flame@br
dragon_god m181 +flame@br +crown
ch_no_purchases c12 +barred
ch_no_weapons x12 +barred
ch_no_armor x86 +barred
ch_no_items x161 +barred
ch_no_magic x35 +barred
ch_permadeath c89 +skull@br
ch_leader_down c200@t c89*1@bl c89*1@br
ch_no_church c28 +barred
ch_no_bank i349 +barred
ch_speedrun c200 +glass@br +wings
ch_no_recruit c80 +barred
ch_monster_death c80@t c89@b
ch_recruit_limit c80@-22_-14 c80@22_-14 c80@0_16
rd_items ochest +die@br
rd_loot i349 +die@br
rd_encounters s222 +die@br
rd_bosses s231*0.5 +die@br
rd_shops c12 +die@br
rd_spells x33 +die@br
rd_boss_encounters s231*0.5 m222*1@bl m222*1@br +die@br
rd_two_bosses s226*0.5@-13_0 s245*0.5@13_0 +die@br
rd_musics x198 +die@br
past =.sky.quarters f1@-17_6 f2@17_0 +sparks
starkers c468 +crown +flame@br
medal_prizes x209 +crown
""",
    "mobile/dq6": """
murdaw m210
vocation c28 i590*1@tr
tests m218*1@-24_4 m219*1@0_-4 m220*1@24_4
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
all_jobs_all f1*1@-16_-16 f2*1@16_-16 f3*1@-16_14 f5*1@16_14 +laurel +crown
jackpot pdq5sl777b2.tim:88.14.80.80*1 +crown
double_or_nothing pm8500:0.0.40.62*1@l pm8500:144.64.40.62*1@r
slime_arena ^s10ub1a:5_1.3 c80 pmedal3.tim*1@tr
best_dresser ^s30db1b:0_-0.5 c200 x199*1@tr
curling ^h01uk1f1:-2.5_3.5 c80
dreams i590*1@tl i582*1@br c74
first_victory m15 +ribbon:1
excellent pm5018:52.4.56.56 x11 +sparks
by_a_thread f1%70 i594*1@bl +ribbon:1
cursed x152 +skull@br
uncursed c28 +sparks
level_20 f1
level_40 f1
level_99 f1 +laurel +crown
party_99 f1@-24_4 f2@0_-4 f3@24_4
all_spells x36 +ribbon:60 +sparks
treasure_c ojar +ribbon:C
treasure_b odrawer +ribbon:B
treasure_a ochest +ribbon:A
treasure_s ochest i596*1@tl +ribbon:S
mini_medals c55 x237*1@br
collector i581
rich i348
zoom_all i579 x212*1@tr
slime_friends c416@l c400@r c406
big_book x229 +laurel
all_defeated c427@l c425@r c428 +swords
all_loot c426@l i348*1@br
no_ramias x66 +barred
no_death c89 +heart@br +laurel
low_level c200 +ribbon:30 +swords
swift c74.1 +wings +glass@br
hard_exp m155 +flame@br
hard_gold x82 +flame@br
hard_casino pm8500:48.0.40.62*1 +flame@br
hard_party f1 pm5032 +flame@br
hard_enemies m167 +flame@br +swords
hard_encounters m15*1@-17_-18 m21*1@17_-18 m47*1@-17_16 m14*1@17_16 +flame@br
dragon_god m148 +flame@br +crown
ch_no_purchases c12 +barred
ch_no_weapons x11 +barred
ch_no_armor x94 +barred
ch_no_items x209 +barred
ch_no_magic x38 +barred
ch_permadeath c89 +skull@br
ch_leader_down c200@t c89*1@bl c89*1@br
ch_no_church c28 +barred
ch_no_bank i348 +barred
ch_speedrun c200 +glass@br +wings
ch_vocations c57@l c196@r
rd_items ochest +die@br
rd_loot i348 +die@br
rd_encounters s15 +die@br
rd_bosses s238*0.5 +die@br
rd_shops c12 +die@br
rd_spells x36 +die@br
rd_boss_encounters s238*0.5 m15*1@bl m15*1@br +die@br
rd_two_bosses s204*0.5@-13_0 s218*0.5@13_0 +die@br
rd_musics x241 +die@br
flying_bed c309 =.sky.waves +wings
nokturnus_mortamor =hex.night. m246*0.5 +crown +skull@br
""",
    "nes/dq1": """
leave_throne ^tile.town.04 nking*3 +ribbon:GO
magic_key =arch.. ^tile.dungeon.04 ntile.dungeon.11*3 +sparks
green_dragon m30
gwaelin_rescued ^tile.dungeon.04 nhero_gwaelin*3 +heart@tr
gwaelin_home ^tile.town.04 ngwaelin*3@l nking*3@r +heart@t
stones =.orange. ^tile.town.10 ntile.town.0c*3 +sparks
silver_harp m3
staff =..waves nwizard*3 +sparks
golem m24
erdrick_token ^tile.world.06 nhero*3 +sparks
axe_knight m33
erdrick_armor =.gold. nhero_both*3 +sparks +laurel
rainbow_drop =.violet.waves nwizard*3 +sparks
bridge ^tile.world.0f ntile.world.0a*3
passage =arch.night. ^tile.town.04 ntile.town.05*3
erdrick_sword =.gold. nhero_weapon*3 +swords +sparks
dragonlord m39 +crown +swords
first_victory m0 +ribbon:1
excellent nhero_weapon*3 +sparks +swords
by_a_thread nhero*3 +heart@bl +ribbon:1
metal_slime m16
cursed =.night. nhero*3 +skull@br
uncursed =.sky. nwizard*3 +sparks
level_10 nhero*3
level_20 nhero_weapon*3
level_30 nhero_both*3 +laurel +crown
all_spells nwizard*3 +ribbon:10 +sparks
collector =.. ntile.town.13*3 +laurel
rich nmerchant*3 +sparks
bestiary m0*1@-17_-14 m2*1@17_-14 m11*1@-17_16 m6*1@17_16 +laurel
dragonlord_gwaelin m39*1@-8_0 nhero_gwaelin*2@br +heart@tr
no_erdrick_sword nhero_weapon*3 +barred
no_death nhero*3 +heart@br +laurel
low_level nhero*3 +swords +ribbon:20
swift nhero*3 +wings +glass@br
hard_exp m9 +flame@br
hard_gold nvillager*3 +flame@br
hard_party m11 +flame@br
hard_enemies m35 +flame@br +swords
hard_encounters m0*2@-17_-14 m1*2@17_-14 m16*2@-17_14 m0*2@17_14 +flame@br
dragon_god m38 +flame@br +crown
ch_no_armor nhero_shield*3 +barred
ch_no_weapons nhero_weapon*3 +barred
ch_no_magic nwizard*3 +barred
ch_no_items ntile.town.0c*3 +barred
ch_permadeath m36 +skull@br
ch_speedrun nhero*3 +glass@br +wings
ch_no_purchases ntile.town.13*3 +barred
rd_enemies s0 +die@br
rd_bosses s39*0.5 +die@br
rd_items ntile.town.0c*3 +die@br
rd_shops ntile.town.13*3 +die@br
rd_spells nwizard*3 +die@br
rd_musics s24 +die@br
tablet =.teal.bricks ntile.town.0c*3 +sparks
fairy_flute =.green.waves m3 +sparks
golem_asleep =hex.night. m24*1
treasure_c ntile.town.0c*3 +ribbon:C
treasure_b ntile.town.0c*3 +ribbon:B
treasure_a ntile.town.0c*3 +ribbon:A
treasure_s ntile.town.0c*3 +ribbon:S +laurel
towns =arch.green.bricks ntile.world.08*3 +wings +ribbon:6
but_thou_must =round.pink.fine ngwaelin*3 +ribbon:NO
gwaelin_inn =round.night.fine nhero*3@-15_0 ngwaelin*3@15_0 +heart@t
dark_offer =.night. m38 +skull@br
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
    if what == "level_of" and len(rest) > 1:                   # (a companion's own: a monster as it fights, large)
        m = next(m for m in allies.members(key) if m["n"] == allies.member(key, of[0] if isinstance(of, tuple) else of))
        if m["monster"]:
            return f"m{m['monster']}"
        of = m["n"]
        what = "joined"
    if what in ("event", "events") and re.match(r"(knows|jobs)\.\d", of):
        of, what = int(of.split(".")[1]), "joined"
    if what == "beaten":
        return f"m{of}"
    if what in ("owned", "owned_any"):
        return f"x{of if what == 'owned' else of[0]}"
    if what in ("joined", "joined_all", "joined_any", "level_of"):
        members = {m["n"]: m for m in allies.members(key)}
        m = members.get(of[0] if isinstance(of, tuple) else of)
        n = m and allies.face_of(key, m["icon"])
        return None if m is None else (f"f{n}" if n is not None else f"c{m['sheet']}") 
    return None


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

    def words(self, text):
        """What a ribbon says, in the game's font."""
        if "font" not in self.kept:
            self.kept["font"] = Workshop().game_font(self.key, "message")
        return _written(text, self.kept["font"], 17)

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
        raise ValueError(kind)


class _Famicom:
    """The pictures of Dragon Warrior or Dragon Quest."""

    def __init__(self, key):
        models, data, _ = gallery._read(*key.split("/"))
        self.key, self.models, self.battle = key, {m["id"]: m for m in models}, data["battle"]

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

    def words(self, text):
        """What a ribbon says, in the game's letters (8 x 8, white, a black edge)."""
        from PIL import Image
        font, first = self.picture("sheet.1"), {"0": 0, "A": 0x24} if self.key == "nes/dq1" else {"0": 0, "A": 0x24}
        out, shape = Image.new("RGBA", (16 * len(text) + 2, 18)), Image.new("L", (16 * len(text) + 2, 18))
        for i, c in enumerate(text):
            n = first["0"] + int(c) if c.isdigit() else first["A"] + ord(c) - 65
            shape.paste(font.crop((n % 16 * 8, n // 16 * 8, n % 16 * 8 + 8, n // 16 * 8 + 8)).convert("L").point(lambda v: 255 * (v > 40)).resize((16, 16), Image.Resampling.NEAREST), (1 + 16 * i, 1))
        for dx, dy in ((-2, 0), (2, 0), (0, -2), (0, 2), (0, 0)):
            moved = Image.new("L", out.size); moved.paste(shape, (dx, dy))
            out.paste("#000" if dx or dy else "#fff", (0, 0), moved)
        return out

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
        raise ValueError(kind)


def _at(img, x, y):
    """A picture on one of the medal's whole size, its middle x, y from that one's."""
    from PIL import Image
    out = Image.new("RGBA", (SIZE, SIZE))
    out.paste(img, (round(SIZE / 2 + x - img.width / 2), round(SIZE / 2 + y - img.height / 2)))
    return out


def draw(game, line, look=("shield", "blue", "rays", "silver", ())):
    """A picture (SIZE x SIZE) from its line; look: the shape, the colour and the pattern of its medal, its metal, what goes with it (_look)."""
    from PIL import Image, ImageChops
    *medal, metal, more = look
    parts, more, back, out = [], list(more), None, Image.new("RGBA", (SIZE, SIZE))
    for p in line.split():
        if p[0] == "=":
            medal = [own or given for own, given in zip((p[1:] + "..").split("."), medal)]
        elif p[0] == "+":
            more = [x for x in more if x.split(":")[0] != p.split(":")[0]] + [p]
        elif p[0] == "^":
            name, _, at = p[1:].partition(":")
            at, _, big = at.partition("*")
            back = game.place(name, *(map(float, at.split("_")) if at else ()), **({"scale": int(big)} if big else {}))
        elif p[0] == "~":
            back = game.behind(p[1:], 2)
        else:
            parts.append(p)
    body, field = blazon.medal(medal[0], metal, medal[1], medal[2])
    alone = len(parts) == 1 and parts[0][0] == "m" and "@" not in parts[0] and back is None
    layers = []
    for p in parts:
        kind, what, scale, opacity, at = LAYER.fullmatch(p).groups()
        img, own = game.layer(kind, what)
        scale = float(scale) if scale else own / 2 if alone and img.height > SIZE else own      # (one too tall for a medal: half of it)
        w, h = round(img.width * scale), round(img.height * scale)
        x, y = (((INSIDE - v) / 2 * side for v, side in zip((w, h), PLACES[at])) if at in PLACES else map(float, at.split("_")) if at else (0, 0))
        if alone:                                              # (it stands on the ground of its battles, as large as the medal at least, its top out of it)
            scene = game.scenery(int(what))
            back, y = scene and game.behind(scene, 2 if scale == 2 * own or own == 2 else 1), FOOT - h / 2
        img = img if (w, h) == img.size else img.resize((w, h), Image.Resampling.NEAREST if scale >= 1 else Image.Resampling.BOX)
        layers.append((_faded(img, int(opacity)) if opacity else img, x, y, kind == "s" or kind == "p" and max(w, h) > INSIDE - 8 or w > SIZE, kind == "s"))
    if back:
        edge = body.copy()
        edge.putalpha(ImageChops.subtract(body.getchannel("A"), field))
        body.paste(back.convert("RGBA"), (0, 0), ImageChops.multiply(field, back.getchannel("A")))
        body.alpha_composite(edge)
    ribbon = {"ash": "red", "red": "blue", "blood": "violet"}.get(medal[1], "red")
    ornaments = []
    for x in sorted(more, key=lambda x: x.startswith("+ribbon")):      # (a ribbon over the laurel)
        name, _, rest = x[1:].partition(":")
        name, _, at = (name + "@" + rest.partition("@")[2] if "@" in rest else name).partition("@")
        words, place = rest.partition("@")[0], PLACES.get(at)
        ornaments.append((name in blazon.BEHIND, blazon.ornament(name, metal, ribbon, game.words(words) if words else None, place and (24 + 15 * place[0], 24 + 15 * place[1]) or (alone and name == "crown" and (24, 42) or None))))      # (a boss's crown at its feet)
    for behind, img in ornaments:
        if behind:
            out.alpha_composite(img)
    out.alpha_composite(body)
    low = field.copy()                                         # (nothing of what stands in the medal under its edge)
    low.paste(255, (0, 0, SIZE, SIZE // 2))
    for img, x, y, within, shape in layers:                    # (a picture as large as the medal, a shape: in its field alone)
        whole = _at(img, x, y)
        whole = blazon.outlined(whole, blazon.COLOURS[medal[1]][3]) if shape else whole if within else blazon.outlined(whole)
        if alone or within:
            whole.putalpha(ImageChops.multiply(whole.getchannel("A"), field if within else low))
        out.alpha_composite(whole)
    for behind, img in ornaments:
        if not behind:
            out.alpha_composite(img)
    return out


# each section's medal: its shape, its colour, its pattern
SECTIONS = {"chapter_1": ("shield", "pink", "rays"), "chapter_2": ("shield", "violet", "chevron"), "chapter_3": ("shield", "orange", "checks"), "chapter_4": ("shield", "teal", "waves"), "chapter_5": ("shield", "green", "rays"),
            "chapter_6": ("shield", "night", "lozenges"), "story": ("shield", "blue", "rays"), "town": ("arch", "green", "bricks"), "casino": ("token", "violet", "checks"), "games": ("token", "violet", "checks"),
            "jobs": ("shield", "teal", "quarters"), "battles": ("hex", "red", "rays"), "levels": ("star", "sky", "fine"), "companions": ("star", "green", "rays"), "collection": ("round", "gold", "fine"), "feats": ("octagon", "blue", "lozenges"),
            "difficulty": ("hex", "blood", "flames"), "challenges": ("pennon", "ash", "bend"), "randomizer": ("diamond", "violet", "checks")}
WORTH = ((5, "bronze"), (15, "silver"), (30, "gold"), (1000, "royal"))      # (points: a metal)
ROMAN = ("", "I", "II", "III", "IV", "V", "VI", "VII", "VIII")


def _look(key, section, name, points, kind):
    """The medal of an achievement: (its shape, its colour, its pattern, its metal, what goes with it)."""
    shape, colour, pattern = SECTIONS[section]
    metal, more = next(m for most, m in WORTH if points <= most), []
    if kind[0].startswith("beaten") and shape == "shield":
        shape, colour = "hex", "blood"
        more += ["+swords"] * (points >= 15) + ["+crown"] * (points >= 30)
    elif kind[0] == "chapter":
        more += ["+laurel", "+ribbon:" + ROMAN[kind[1] - 1]]
    elif kind[0] in ("level", "level_of"):
        more += ["+ribbon:" + str(kind[1] if kind[0] == "level" else kind[2] if len(kind) > 2 else 99)]
    elif section == "companions":
        shape, colour, pattern = ("arch", "violet", "lozenges") if kind[0] == "events" else ("shield", "teal", "quarters")
        more += ["+sparks"] if kind[0] == "events" else ["+laurel", "+crown"]
    elif kind[0].startswith("owned") and shape == "shield":
        more += ["+sparks"]
    elif kind[0] in ("count", "events") and points >= 30:
        more += ["+laurel"]
    return shape, colour, pattern, metal, tuple(more)


def lines(key):
    """[(an achievement, its line or None, its medal)] in the order of the game's list."""
    from . import bonus
    a, own, section, out = bonus.achievements(key), PICTURES["nes/dq1" if key == "famicom/dq1" else key], None, []
    for n, points, kind in a.LIST:
        section = a.SECTIONS.get(n, section)
        out.append((n, own.get(n) or _own(key, kind), _look(key, section, n, points, kind)))
    return out


def standing(key, who):
    """A character of a game as it stands, facing the player, as PNG bytes: the number of its sheet (DQ IV, V, VI), its name in the gallery (Dragon Warrior, Dragon Quest)."""
    out = io.BytesIO()
    (_Mobile(key).layer("c", who) if key in gallery4.DQ456_GALLERY else _Famicom(key).layer("n", who))[0].save(out, "PNG")
    return out.getvalue()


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
        for i, (n, line, look) in enumerate(todo):
            try:
                out.paste(draw(game, line, look), (i % COLUMNS * STEP, i // COLUMNS * STEP))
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
