"""What the port shows over the enemies of a battle, and the choice of the enemy aimed at (the enhanced game; read in the engine by battle/targets.py), in the game's own pictures, a pixel of theirs a
whole number of the screen's.

- An arrow (the game's gold pointer, turned down) over each enemy a command of this turn aims at, one for each member who aims at him, side by side; the one of the command being given moves up and
  down. The commands taken back lose theirs, all go as the turn starts.
- With "Automatic target" off, an action on one enemy is aimed with that arrow, in the list of the groups: left / right (up / down) go from one enemy to the next, the group's button follows, the
  mouse points at him; a click on an enemy chooses him (with the option on: his group).
- The Difficulty page's options: how well the action looked at works on each group ("show_effect"; "show_state": for what puts an enemy in a state), each enemy's states ("show_state"), what is left
  of his HP ("show_hp": the game's gauge, from orange to red under half of them), which follow what the battle shows: a blow as its number hops."""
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
GAUGE, GAUGE_ROWS, GAUGE_FILL, GAUGE_CELL = (352, 105, 400, 119), (0, 1, 2, 3, 4, 5, 6, 11, 12, 13), (4, 3, 40, 4), (420, 107)          # Button: the HP gauge (its frame, the rows kept: thinner; where it is filled; its colour's cell)
GAUGE_ROW = 0.3245                                     # (of the picture's height: just under the game's marks of the groups)
ORANGE, RED, HALF = (255, 150, 20), (225, 25, 25), 0.5
RAISED, LOWERED = (110, 240, 90, 255), (255, 80, 60, 255)          # (the arrow of a raise, of a fall)
WORDS = {'very': (N_('window.works_very_well'), (255, 220, 80, 255)), 'well': (N_('window.works_well'), (255, 255, 255, 255)), 'little': (N_('window.works_little'), (160, 190, 225, 255)),
         'not': (N_('window.works_not'), (255, 120, 100, 255))}
LATE = 45                                              # engine steps before what no number told shows (a state, HP given back)
OPAQUE = 40                                            # (the least alpha of a drawn pixel)


class BattleMarksMixin:
    _marked = None                                     # the enemies shown: {record: {"foe", "hp" (shown), "goal", "full", "seen" (what the engine last said), "since", "states", "gone"}}; None: no battle's commands yet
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
        self._follow_foes(eng, t)
        if port is None or t.member < 0: self._aim_list = None
        elif self.aiming() is not None: self._first_aim(eng, t, port, lit)
        if t.member < 0: self._looked_at = 0
        elif port is not None: self._looked_at = t.action(t.actor)
        elif any(k in shown for k in LISTS): self._looked_at = t.shown(self._lit(next(shown[k] for k in LISTS if k in shown)))
        elif COMMANDS in shown: self._looked_at = t.L['attack'] if self._lit(shown[COMMANDS]) == 0 else 0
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
                k = self._marked[f.at] = dict(hp=float(f.hp), goal=f.hp, full=f.hp if k is None else f.hp_max, seen=None, since=0, states=[])
            if (f.hp, f.statuses) != k['seen']: k['seen'] = (f.hp, f.statuses); k['since'] = eng.frames
            k['foe'], k['gone'] = f, False
        there = {f.at for f in t.foes}
        for at, k in list(self._marked.items()):
            if at not in there and not k['gone']: k['gone'] = True; k['seen'] = (0, ()); k['since'] = eng.frames
            if quiet or k['foe'].slot in hit or eng.frames - k['since'] > LATE:
                if k['gone'] and not k['hp']: del self._marked[at]; continue          # (fallen: his gauge empties first)
                if k['goal'] != k['seen'][0]: k['goal'] = k['seen'][0]; k['full'] = max(k['full'], k['goal'])
                k['states'] = t.states(k['foe']) if self.reg['show_state'] and k['seen'][1] else []
            k['hp'] = k['goal'] if abs(k['goal'] - k['hp']) < 1 else k['hp'] + (k['goal'] - k['hp']) * 0.2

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

    def _gauge_picture(self, n):
        """The game's HP gauge with `n` of its columns filled: its own colour, from orange to red under half."""
        b = SH.rgba(self.args.cache, 'ui_Button.png'); x0, y0, x1, y1 = GAUGE; a = np.array(b[y0:y1, x0:x1])[list(GAUGE_ROWS)]; x, y, w, h = GAUGE_FILL
        a[y:y + h, x:x + w] = (0, 0, 0, 200); part = n / w
        for j in range(h):
            light = b[GAUGE_CELL[1] + 1 + 2 * j, GAUGE_CELL[0]].astype(float)
            if part <= HALF: tone = np.array(RED) + (np.array(ORANGE) - RED) * part / HALF; light[:3] = tone + (255 - tone) * (0.4, 0.12, 0.0, 0.0)[j]
            a[y + j, x:x + n] = light
        return a

    # --- drawn over the battle, under the game's windows
    def _draw_marks(self, e):
        t = self.engine.targets
        if self._marked is None or self._replay is not None or e.part != ENGINE.PART_BATTLE or getattr(self, '_M_battle', None) is None: return
        there = [k for k in self._marked.values() if e.meshes.get(k['foe'].slot) and k['foe'].slot in e.meshes_seen and (e.mesh_state.get(k['foe'].slot) or {}).get('visible', True)]
        if not there: return
        if self._mark_pictures is None: self._mark_pictures = {}
        x0, y0, w, h = self.battle_frame((self.width, self.height)); s = max(1, round(h / 720)); limit = y0 + round(h * 0.8)
        spots = {k['foe'].at: self._spot(e, k['foe'].slot) for k in there}; line = sorted(p[0] for p in spots.values()); room = min([b - a for a, b in zip(line, line[1:]) if b - a > 8] or [160 * s])
        gl.glDisable(gl.GL_DEPTH_TEST); gl.glEnable(gl.GL_BLEND); gl.glBlendFunc(gl.GL_SRC_ALPHA, gl.GL_ONE_MINUS_SRC_ALPHA)
        def put(tex, x, y): tex.blit(round(x), round(y), width=tex.width * s, height=tex.height * s)
        tops, bob = {}, round(3 + 3 * math.sin((self.engine.frames + self.alpha) / 4.0)) * s
        for k in there:
            x, _foot, top, _half = spots[k['foe'].at]; foe = k['foe']
            if self.reg['show_hp'] and k['full']:
                n = max(1 if k['hp'] > 0 else 0, round(GAUGE_FILL[2] * min(1.0, k['hp'] / k['full']))); g = self._mark_tex(('hp', n), lambda: self._gauge_picture(n)); put(g, x - g.width * s / 2, y0 + GAUGE_ROW * h - g.height * s / 2)
            aims = [now for _m, _a, _r, foes, now in (t.aims or ()) if any(f.at == foe.at for f in foes)]; icons = k['states'] if self.reg['show_state'] else []
            y = min(top + 2 * s, limit - (34 * s if icons else 0) - (52 * s if aims else 0))
            if icons:
                step = min(34 * s, max(room - 32 * s, 8 * s) / max(1, len(icons) - 1)) if len(icons) > 1 else 0
                for i, name in enumerate(icons): put(self._mark_tex(name, lambda: self._state_picture(name)), x + (i - (len(icons) - 1) / 2) * step - 16 * s, y)
                y += 34 * s
            if aims:
                a = self._mark_tex('arrow', self._arrow_picture); step = min((a.width + 1) * s, max(room - a.width * s, 6 * s) / max(1, len(aims) - 1)) if len(aims) > 1 else 0
                for i, now in enumerate(aims): put(a, x + (i - (len(aims) - 1) / 2) * step - a.width * s / 2, y + (bob if now else 0))
                y += (a.height + 8) * s
            tops[foe.at] = y
        self._draw_effect_words(t, spots, tops, h / 720.0, limit)

    def _draw_effect_words(self, t, spots, tops, scale, limit):
        """How well the action looked at works on each group, over it."""
        action = self._looked_at
        if not action or not t.aimed(action) or not (self.reg['show_effect'] or (self.reg['show_state'] and 'often' in odds.works('mobile/' + t.key, t.rows[action])[1])): return
        plain = action == t.L['attack'] and not (t.aims and t.aims[-1][4])          # (an attack only looked at: what is out of the ordinary alone)
        for g in t.groups():
            foes = [f for f in t.foes if f.group == g and f.at in spots]; how = t.works(action, foes[0]) if foes else None
            if how is None or (plain and how == 'well'): continue
            word, color = WORDS[how]; l = self._lbl(tr(word), 10.5 * scale, color); xs = [spots[f.at][0] for f in foes]; x = (min(xs) + max(xs)) / 2; pad = 7 * scale
            wide, high = l.content_width + 2 * pad, 22 * scale; y = min(max(tops[f.at] for f in foes) + 2 * scale, limit + 26 * scale)
            if getattr(self, 'ui_render', None) is not None: self.ui_render.plate(round(x - wide / 2), round(y), round(wide), round(high), (self.width, self.height), corner=8 * scale)
            gl.glEnable(gl.GL_BLEND); gl.glBlendFunc(gl.GL_SRC_ALPHA, gl.GL_ONE_MINUS_SRC_ALPHA)
            l.x = round(x - l.content_width / 2); l.y = round(y + high / 2 - l.content_height * 0.32); l.draw()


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
