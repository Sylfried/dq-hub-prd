"""What the port shows over the enemies of a battle, and the choice of the enemy aimed at (the enhanced game; read in the engine by battle/targets.py), in the game's own pictures, a pixel of theirs a
whole number of the screen's.

- An arrow (the game's gold pointer, turned down) over each enemy a command of this turn aims at, one for each member who aims at him, side by side; the one of the command being given moves up and
  down. The commands taken back lose theirs, all go as the turn starts.
- With "Automatic target" off, an action on one enemy is aimed with that arrow, in the list of the groups: left / right (up / down) go from one enemy to the next, the group's button follows, the
  mouse points at him; a click on an enemy chooses him (with the option on: his group).
- The Difficulty page's options: how well the action looked at works on each group ("show_effect"; "show_state": for what puts an enemy in a state), under the arrows; each enemy's states
  ("show_state"), which follow what the battle shows: a blow as its number hops; what is left of his HP ("show_hp"): the colour of his name alone, as in the latest games of the series, from yellow to red
  once half of them are gone."""
import math

import numpy as np
import pyglet
from pyglet import gl

from hub import odds
from ports.dq456.core import engine as ENGINE
from ports.dq456.language import tr, N_
from ports.dq456.menus import sheets as SH
from ports.dq456.window.helpers import rot_unity

COMMANDS, GROUPS, LISTS, INFO = 32, (33, 39), (35, 36, 37), 38          # the windows of a command: its first menu, the groups to aim at (an attack's; a spell's, an item's), the lists of the spells and items, the sheet of the one chosen
ARROW = (194, 297, 238, 328)                           # MenuTexture: the gold pointer (menus/pause.py CURSOR)
ICONS, MARKS = 224, 288                                # MenuTexture: its row of icons (32 x 32), its small marks (16 x 16)
SWORD, SHIELD, PUFF, DROP, SWAP = 10, 8, 14, 21, 22    # (its icons, by their place in that row)
BUBBLES = {'dq4': (160, 30, 31), 'dq5': (320, 30, 31), 'dq6': (320, 29, 30)}          # its bubbles: their row, "!" and "?"
UP, DOWN, CROSS, SKULL, EYE = (32, 0), (16, 0), (48, 0), (32, 16), (48, 16)          # (its marks, from the first one)
PLATES = 31                                            # the window of the enemies' names, over them
YELLOW, RED, HALF = (255, 228, 64), (255, 56, 40), 0.5          # an enemy's name at half of his HP, at none
RAISED, LOWERED = (110, 240, 90, 255), (255, 80, 60, 255)          # (the arrow of a raise, of a fall)
WORDS = {'very': (N_('window.works_very_well'), (255, 220, 80, 255)), 'well': (N_('window.works_well'), (255, 255, 255, 255)), 'little': (N_('window.works_little'), (160, 190, 225, 255)),
         'not': (N_('window.works_not'), (255, 120, 100, 255))}
LATE = 45                                              # engine steps before what no number told shows (a state)
OPAQUE = 40                                            # (the least alpha of a drawn pixel)


class BattleMarksMixin:
    _marked = None                                     # the enemies shown: {record: {"foe", "full" (the most HP it had), "seen" (what the engine last said), "since", "states"}}; None: no battle's commands yet
    _looked_at = 0                                     # the action the player looks at (0: none)
    _aim_list = None                                   # the list of the groups open: (port, its order, the button lit)
    _crowns = {}; _mark_pictures = None

    def marks_step(self, eng):
        """After each engine step."""
        t = eng.targets
        if not t.ready or not t.on or eng.state.part != ENGINE.PART_BATTLE:
            if self._marked is not None: self._marked = None; self._looked_at = 0; t.member = -1; t.aims = None
            self._crowns = {}; return
        shown = {f.get('type'): p for p, f in eng.ui.f.items() if p > 1 and f.get('visible')}; port = next((shown[k] for k in GROUPS if k in shown), None)
        lit = self._lit(port); t.step(lit, any(k in shown for k in (COMMANDS, INFO, *GROUPS, *LISTS)))
        if t.member >= 0 and self._marked is None: self._marked = {}
        self._follow_foes(eng, t); self._name_foes(eng, t)
        if port is None or t.member < 0: self._aim_list = None
        elif self.aiming() is not None: self._first_aim(eng, t, port, lit)
        if t.member < 0: self._looked_at = 0
        elif port is not None: self._looked_at = t.action(t.actor)
        elif any(k in shown for k in LISTS): self._looked_at = t.shown(self._lit(next(shown[k] for k in LISTS if k in shown)))
        elif INFO not in shown: self._looked_at = 0

    def _lit(self, port):
        """The button lit in a window (None: no window)."""
        if port is None: return None
        b = self._cursor(port); return b if isinstance(b, int) and b >= 0 else 0

    # --- the choice of the enemy
    def aiming(self):
        """What is being aimed: (the member, the enemies), while the player chooses one enemy himself; None."""
        t = self.engine.targets
        if not t.manual or not t.aims or not t.aims[-1][4] or t.aims[-1][2] > 1: return None
        return t.aims[-1][0], sorted(t.foes, key=lambda x: self._foot(x.slot)[0])

    def _first_aim(self, eng, t, port, lit):
        """The list of the groups opens, or another group is lit in it: the arrow on that group's first enemy."""
        member, line = self.aiming(); groups = t.groups(); opened = (port, eng.ui.f[port].get('order'), lit)
        if opened == self._aim_list: return
        self._aim_list = opened
        if lit < len(groups) and (member, groups[lit]) not in t.picks: t.picks[(member, groups[lit])] = next(x for x in line if x.group == groups[lit]).at

    def _aim(self, foe):
        """The arrow on an enemy: his group's button is lit."""
        t = self.engine.targets; port, order, _b = self._aim_list; b = t.groups().index(foe.group)
        t.picks[(t.member, foe.group)] = foe.at; self.cur_local[(port, order)] = b; self._aim_list = (port, order, b)

    def aim_keys(self, port, decl):
        """The direction keys in the list of the groups: from one enemy to the next. -> True when they were for it."""
        now = self.aiming(); step = (decl & (ENGINE.RIGHT | ENGINE.DOWN) and 1) or (decl & (ENGINE.LEFT | ENGINE.UP) and -1)
        if now is None or self._aim_list is None or port != self._aim_list[0] or not step: return False
        _m, line = now; at = self.engine.targets.aims[-1][3][0].at; i = next(i for i, x in enumerate(line) if x.at == at)
        self._aim(line[(i + step) % len(line)]); return True

    def aim_chosen(self, port):
        """The list of the groups is answered: the enemy under the arrow goes with it (in the battle's recording too)."""
        now = self.aiming(); t = self.engine.targets; groups = t.groups()
        if now is None or self._aim_list is None or port != self._aim_list[0] or not self._aim_list[2] < len(groups): return
        group = groups[self._aim_list[2]]; foe = t.pick(now[0], group)          # (not `aims`: it follows at the next step)
        if foe is not None: t.choose(now[0], group, foe)

    def foe_at(self, x, y):
        """The enemy under the pointer while a target is chosen, or None."""
        t = self.engine.targets
        if self._marked is None or t.member < 0 or not t.aims or not t.aims[-1][4]: return None
        e = self.engine.state; near = []
        for f in t.foes:
            if e.meshes.get(f.slot): cx, foot, top, half = self._spot(e, f.slot); near += [(abs(x - cx), f)] if foot <= y <= top and abs(x - cx) <= half else []
        return min(near, key=lambda n: n[0])[1] if near else None

    def aim_hover(self, x, y):
        foe = self.foe_at(x, y); t = self.engine.targets; port = next((p for p, f in self.engine.ui.f.items() if f.get('visible') and f.get('type') in GROUPS), None)
        if foe is None or port is None: return
        if self.aiming() is not None and self._aim_list is not None: self._aim(foe)
        elif t.aims[-1][2] <= 2: self.cur_local[(port, self.engine.ui.f[port]['order'])] = t.groups().index(foe.group)

    def aim_click(self, x, y):
        """A click on an enemy: he (or his group) is chosen. -> True when it was one."""
        foe = self.foe_at(x, y)
        if foe is None: return False
        self.aim_hover(x, y); port = next((p for p, f in self.engine.ui.f.items() if f.get('visible') and f.get('type') in GROUPS), None)
        if port is None: return False
        self.aim_chosen(port); self.engine.send_menu(port, 1, self.engine.targets.groups().index(foe.group), 0x10); self.menu_to_release = port; self.sound.play_sfx(300); return True

    # --- what is known of each enemy, as the battle shows it
    def _follow_foes(self, eng, t):
        if self._marked is None: return
        hit = {d['ch'] for d in self.damage_count if d['t0'] == eng.frames}; quiet = t.member >= 0
        for f in t.foes:
            k = self._marked.get(f.at)
            if k is None or k['foe'].number != f.number or k['foe'].slot != f.slot:          # (he comes, or changes form)
                k = self._marked[f.at] = dict(full=f.hp if k is None else f.hp_max, seen=None, since=0, states=[])
            if (f.hp, f.statuses) != k['seen']: k['seen'] = (f.hp, f.statuses); k['since'] = eng.frames
            k['foe'], k['full'] = f, max(k['full'], f.hp)
        there = {f.at for f in t.foes}
        for at, k in list(self._marked.items()):
            if at not in there and k['seen'] is not None: k['seen'] = None; k['since'] = eng.frames          # (fallen)
            if quiet or k['foe'].slot in hit or eng.frames - k['since'] > LATE:
                if k['seen'] is None: del self._marked[at]; continue
                k['states'] = t.states(k['foe']) if self.reg['show_state'] and k['seen'][1] else []

    def _name_foes(self, eng, t):
        """The names of the enemies, over them and in the lists of the groups, in the colour of their HP ("show_hp"): one alone under his name, the name itself; several, the letter each has in the
        battle's messages, in place of how many they are."""
        if self._marked is None: return
        for f in self.ui_g.f.values():
            if f.typ == PLATES: names = [(f.N[d['text']], [x for x in t.foes if d['mask'] >> x.slot & 1]) for d in getattr(f, 'pl', {}).values()]
            elif f.typ in GROUPS:
                buttons = dict(zip(t.groups(), (b['id'] for b in sorted((b for b in f.N.values() if b['pad'] and b['buttonId'] is not None and b['buttonId'] >= 0), key=lambda b: b['buttonId']))))
                names = [(n, [x for x in t.foes if buttons.get(x.group) == n['par']]) for n in f.N.values() if n['text'] is not None and n['par'] in buttons.values()]
            else: continue
            for n, foes in names:
                given, shown = n.get('named') or (None, None); text = n['text']['text']; given = given if text == shown else text          # (as the engine wrote it)
                n['text']['text'] = colored(given, [(x.letter, x.hp / self._marked[x.at]['full']) for x in foes if x.at in self._marked]) if self.reg['show_hp'] else given
                n['named'] = given, n['text']['text']

    # --- where an enemy is
    def _foot(self, slot):
        """An enemy's foot on the screen."""
        mm = self.engine.state.meshes.get(slot); M = getattr(self, '_M_battle', None)
        return self._on_screen(M, mm['pos']) if mm and M is not None else (0.0, 0.0)

    def _on_screen(self, M, at):
        c = M @ np.array([*at, 1.0]); w = c[3] if abs(c[3]) > 1e-6 else 1e-6
        return ((c[0] / w) * 0.5 + 0.5) * self.width, ((c[1] / w) * 0.5 + 0.5) * self.height

    def _spot(self, e, slot):
        """(The middle of an enemy, his foot, the top of his picture, half its width) on the screen."""
        pos = np.array(e.meshes[slot]['pos'], float); up, half = self._crown(e, slot); R = self._rot_camera(e) @ rot_unity(0.0, 180.0, 0.0); M = self._M_battle
        x, foot = self._on_screen(M, pos); _x, top = self._on_screen(M, pos + R @ np.array([0.0, up, 0.0])); side, _y = self._on_screen(M, pos + R @ np.array([half, 0.0, 0.0]))
        return x, foot, top, abs(side - x)

    def _crown(self, e, slot):
        """How high above his foot an enemy's picture goes, and how far on each side, its drawn pixels alone (his own units): read once for each picture, so that his moves at rest move no mark."""
        k = (slot, e.models.get(slot)); known = self._crowns.get(k)
        if known is not None: return known
        self._monster_texture(k[1]); arr = self.cb_tex[(k[1], 0)]['arr']; H, W = arr.shape[:2]; V = np.array(e.meshes[slot]['v'], float); off = (e.mesh_state.get(slot) or {}).get('off', (0.0, 1.0) if ENGINE.ENGINE_V2 else (0.0, 0.0))
        col, row = (V[:, 0] + off[0]) * W, (V[:, 1] + 1.0 - off[1] if ENGINE.ENGINE_V2 else -V[:, 1] - off[1]) * H; up = half = 0.0
        for q in range(0, len(V) - 3, 4):
            c, r = col[q:q + 4], row[q:q + 4]; c0, c1, r0, r1 = (int(round(v)) for v in (c.min(), c.max(), r.min(), r.max())); c0, r0 = max(0, c0), max(0, r0)
            drawn = arr[r0:r1, c0:c1, 3] > OPAQUE
            if not drawn.any(): continue
            rows, cols = np.flatnonzero(drawn.any(1)), np.flatnonzero(drawn.any(0))
            A = np.c_[c, r, np.ones(4)]; at, *_ = np.linalg.lstsq(A, V[q:q + 4, 2:4], rcond=None)          # (the sheet's pixels -> the picture's places)
            xy = np.array([[a, b, 1.0] for a in (c0 + cols[0], c0 + cols[-1] + 1) for b in (r0 + rows[0], r0 + rows[-1] + 1)]) @ at
            up = max(up, xy[:, 1].max()); half = max(half, abs(xy[:, 0]).max())
        self._crowns[k] = up, half
        return up, half

    # --- the pictures
    def _mark_tex(self, key, make):
        t = self._mark_pictures.get(key)
        if t is None:
            a = np.ascontiguousarray(make()[::-1]).astype(np.uint8); t = self._mark_pictures[key] = pyglet.image.ImageData(a.shape[1], a.shape[0], 'RGBA', a.tobytes(), pitch=a.shape[1] * 4).get_texture()
            gl.glBindTexture(t.target, t.id)
            for f in (gl.GL_TEXTURE_MIN_FILTER, gl.GL_TEXTURE_MAG_FILTER): gl.glTexParameteri(t.target, f, gl.GL_NEAREST)
        return t

    def _sheet_part(self, x, y, w, h):
        return np.array(SH.rgba(self.args.cache, 'ui_MenuTexture.png')[y:y + h, x:x + w])

    def _arrow_picture(self): x0, y0, x1, y1 = ARROW; return np.rot90(self._sheet_part(x0, y0 + SH.interface_dy(self), x1 - x0, y1 - y0), -1)

    def _state_picture(self, name):
        """A state's icon, 32 x 32, of the game's own pictures (asleep: letters)."""
        dy = SH.interface_dy(self); icon = lambda n: self._sheet_part(32 * n, ICONS + dy, 32, 32); mark = lambda m: self._sheet_part(m[0], MARKS + dy + m[1], 16, 16)
        def over(a, b, x, y):
            part = a[y:y + b.shape[0], x:x + b.shape[1]]; on = b[..., 3] > OPAQUE; part[on] = b[on]; return a
        double = lambda a: a.repeat(2, 0).repeat(2, 1)
        row, stop, ask = BUBBLES[ENGINE.GM.profile().key]
        if name == 'asleep': return _sleep()
        if name == 'stopped': return self._sheet_part(32 * stop, row, 32, 32)
        if name == 'confused': return self._sheet_part(32 * ask, row, 32, 32)
        if name == 'fizzled': return icon(DROP)
        if name == 'dazzled': return over(double(mark(EYE)), mark(CROSS), 15, 14)
        if name in ('poisoned', 'envenomed'):
            a = double(mark(SKULL)); on = a[..., 3] > OPAQUE; a[on, :3] = (a[on, :3] * np.array((0.55, 1.0, 0.45) if name == 'poisoned' else (0.85, 0.5, 1.0))).astype(np.uint8); return a
        if name == 'mirror': return icon(SWAP)
        if name == 'barrier': return icon(SHIELD)
        kind, way = name[:-1], name[-1]; a = np.pad(mark(UP if way == '+' else DOWN), ((1, 1), (1, 1), (0, 0))); on = a[..., 3] > OPAQUE; ys, xs = np.nonzero(on); near = _around(on)
        a[on] = RAISED if way == '+' else LOWERED; a[near & ~on] = (0, 0, 0, 255); a = a[max(0, ys.min() - 1):ys.max() + 2, max(0, xs.min() - 1):xs.max() + 2]
        return over(icon({'attack': SWORD, 'defence': SHIELD, 'agility': PUFF}[kind]), a, 32 - a.shape[1], 32 - a.shape[0])

    # --- drawn over the battle, under the game's windows
    def _draw_marks(self, e):
        t = self.engine.targets
        if self._marked is None or self._replay is not None or e.part != ENGINE.PART_BATTLE or getattr(self, '_M_battle', None) is None: return
        there = [k for k in self._marked.values() if e.meshes.get(k['foe'].slot) and k['foe'].slot in e.meshes_seen and (e.mesh_state.get(k['foe'].slot) or {}).get('visible', True)]
        if not there: return
        if self._mark_pictures is None: self._mark_pictures = {}
        x0, y0, w, h = self.battle_frame((self.width, self.height)); s = max(1, round(h / 720)); limit = y0 + round(h * 0.8)
        spots = {k['foe'].at: self._spot(e, k['foe'].slot) for k in there}; line = sorted(p[0] for p in spots.values()); room = min([b - a for a, b in zip(line, line[1:]) if b - a > 8] or [160 * s]); word_high = 24 * h / 720
        gl.glDisable(gl.GL_DEPTH_TEST); gl.glEnable(gl.GL_BLEND); gl.glBlendFunc(gl.GL_SRC_ALPHA, gl.GL_ONE_MINUS_SRC_ALPHA)
        def put(tex, x, y): tex.blit(round(x), round(y), width=tex.width * s, height=tex.height * s)
        tops, bob, words = {}, round(3 + 3 * math.sin((self.engine.frames + self.alpha) / 4.0)) * s, self._effect_words(t, spots)
        aims = {at: [now for _m, _a, _r, foes, now in (t.aims or ()) if any(f.at == at for f in foes)] for at in spots}
        for k in there:                                # (from his head up: his states, how well the action works on his group, the arrows)
            foe = k['foe']; x, _foot, top, _half = spots[foe.at]; icons = k['states'] if self.reg['show_state'] else []
            y = min(top + 2 * s, limit - (34 * s if icons else 0) - (word_high if self.reg['show_effect'] or self.reg['show_state'] else 0) - 52 * s)          # (their room kept, shown or not: nothing moves)
            if icons:
                step = min(34 * s, max(room - 32 * s, 8 * s) / max(1, len(icons) - 1)) if len(icons) > 1 else 0
                for i, name in enumerate(icons): put(self._mark_tex(name, lambda: self._state_picture(name)), x + (i - (len(icons) - 1) / 2) * step - 16 * s, y)
                y += 34 * s
            tops[foe.at] = y
        for group, (word, color) in words.items():
            foes = [f.at for f in t.foes if f.group == group and f.at in spots]; y = max(tops[at] for at in foes); tops.update(dict.fromkeys(foes, y + word_high))
            self._draw_word(word, color, [spots[at][0] for at in foes], y, h / 720)
        gl.glEnable(gl.GL_BLEND); gl.glBlendFunc(gl.GL_SRC_ALPHA, gl.GL_ONE_MINUS_SRC_ALPHA)
        for at, those in aims.items():
            if not those: continue
            a = self._mark_tex('arrow', self._arrow_picture); step = min((a.width + 1) * s, max(room - a.width * s, 6 * s) / max(1, len(those) - 1)) if len(those) > 1 else 0
            for i, now in enumerate(those): put(a, spots[at][0] + (i - (len(those) - 1) / 2) * step - a.width * s / 2, tops[at] + (bob if now else 0))

    def _effect_words(self, t, spots):
        """{a group: how well the action looked at works on it}: WORDS' (the text, its color)."""
        action = self._looked_at
        if not action or not t.aimed(action) or not (self.reg['show_effect'] or (self.reg['show_state'] and 'often' in odds.works('mobile/' + t.key, t.rows[action])[1])): return {}
        how = {f.group: t.works(action, f) for f in t.foes if f.at in spots}; return {g: WORDS[w] for g, w in how.items() if w is not None}

    def _draw_word(self, word, color, xs, y, scale):
        """A word in the middle of a group."""
        l = self._lbl(tr(word), 10.5 * scale, color); x = (min(xs) + max(xs)) / 2; wide, high = l.content_width + 14 * scale, 22 * scale
        if getattr(self, 'ui_render', None) is not None: self.ui_render.plate(round(x - wide / 2), round(y), round(wide), round(high), (self.width, self.height), corner=8 * scale)
        gl.glEnable(gl.GL_BLEND); gl.glBlendFunc(gl.GL_SRC_ALPHA, gl.GL_ONE_MINUS_SRC_ALPHA)
        l.x = round(x - l.content_width / 2); l.y = round(y + high / 2 - l.content_height * 0.32); l.draw()


def health(share):
    """The color of an enemy's name by what is left of his HP (1: all), as Unity writes it in a text; None: its own."""
    return None if share > HALF else '<color=#%02x%02x%02xff>' % tuple(round(r + (y - r) * share / HALF) for y, r in zip(YELLOW, RED))


def colored(text, foes):
    """The name of a group as it is shown: `foes`: (the letter, what is left of the HP) of each enemy of it."""
    paint = lambda part, share: part if health(share) is None else health(share) + part + '</color>'
    if len(foes) < 2: return paint(text, foes[0][1]) if foes else text
    name, end, _count = text.rpartition('\n')          # (its last line: how many they are)
    return (name + end or text + ' ') + ' '.join(paint(chr(65 + max(0, n)), share) for n, share in sorted(foes))


def _sleep():
    """Three Z, one larger than the other, white in a dark line (32 x 32)."""
    a = np.zeros((32, 32, 4), np.uint8)
    def z(x, y, n, thick):
        for i in range(n):
            for d in range(thick):
                a[y + d, x + i] = a[y + n - 1 - d, x + i] = 255
                a[y + i, min(x + n - 1, max(x, x + n - 1 - i + d))] = 255
    z(2, 17, 13, 3); z(15, 7, 10, 2); z(24, 1, 6, 1)
    on = a[..., 3] > 0; a[_around(on) & ~on] = (24, 40, 96, 255); a[on] = (255, 255, 255, 255)
    return a


def _around(on):
    """A shape and the pixels that touch it."""
    near = np.zeros_like(on)
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1): near |= np.roll(np.roll(on, dy, 0), dx, 1)
    return near
