"""A monster's battle as the game's own engine plays it, recorded frame by frame for the hub's bestiary: each of its actions (its animation, its effect, its
camera's moves, its sounds) and a boss's changes of form. Nothing is fought, nothing is saved, no adventure log is needed. Asked to the process of core/map_state.py:

  {view: a monster, stances: [the numbers whose actions it plays (its own by default)], changes: [[the form it changes from, the one it changes into]],
   sizes: {a texture m<n>: [its width, its height]}}
  -> {cells: [[a texture m<n>, x, y, w, h]], acts: [{of: whose it is, action, frames, sounds}], changes: [{to: the form, frames, sounds}]}

frames: [[pieces, camera, fade]]: pieces [[a cell, a, b, c, d, e, f: from the cell's pixels to the screen's, from the monster's feet, a pixel of its texture one of
the screen when the camera is at rest, its opacity]] in the order they are drawn; camera: the matrix the battle's scenery is seen with, by columns, none when it is the one at rest; fade: [r, g, b, opacity] over everything, or none.
sounds: [[a frame, a sound effect's number]]."""
import math
import struct

import numpy as np

from ports.dq456.core import engine as ENGINE
from ports.dq456.window.constants import CB_FAR, CB_FOV_NOMINAL, CB_NEAR, CB_SCENERY_SCALE, CB_YOFFSET
from ports.dq456.window.helpers import rot_unity

SCREEN = (256, 192)                                          # the DS's
PIXEL = 0.048828125                                          # a pixel of a monster's texture in the world
ROW, SCENERY = 1, b'btl_pl_d'                                # an encounters' row and a scenery that every game file has (neither shows)
STEP = 1                                                     # a step of the story: the party it gives
STARTED, LONGEST = 900, 900                                  # steps waited for at most: the battle's start; an action, a change of form
MONSTERS, MONSTER_SIZE, MONSTER_ANIM, MONSTER_GROUP, SLOTS = '_ZN18BattleMonsterDraw211m_singletonE', 0xa90, 0x24, 0xa68, 12        # BattleMonsterDraw2: its BattleMonsters (their animation: 0 at rest)
STATUS_MONSTER = 0x444                                       # CharacterStatus: the monster
PARAM = 'assets/param/param_monster_monster.dat'             # 60 bytes a row after 4: + 0x12 its six actions, + 0x28 their kinds
EFFECT_UNIT = (0x1848, 0x130)                                # BattleEffectManager's units
LAST_ANIM = 13                                               # a MonsterAnim row's animation (+ 0x12): one of the monster's 14, above: none
TURN_SOUND, HIT_SOUND, HIT_AFTER, ATTACK = 401, 403, 19, 71  # a turn's own sounds (ExecMessageTask, AfterMessageTask): its action begins; a hit, so many steps after an attack began
CHANGED = 6                                                  # BattleExecEvent02::execChange: its last state


def camera(state):
    """(the matrix a battle is seen with on a 4:3 screen, its scenery's, the turn of what faces it)."""
    turn = rot_unity(*ENGINE.battle_camera_euler(state.cam_rot))
    place, ahead, up = np.array(state.cam_pos, float), turn @ (0.0, 0.0, 1.0), turn @ (0.0, 1.0, 0.0)
    side = np.cross(up, ahead); side /= np.linalg.norm(side); up = np.cross(ahead, side)
    aspect = SCREEN[0] / SCREEN[1]; high = math.tan(math.radians((state.cam_fov or CB_FOV_NOMINAL) * 4 / 3) / 2) / aspect
    m = np.zeros((4, 4))
    m[0, :3], m[0, 3] = side / (high * aspect), -place @ side / (high * aspect)
    m[1, :3], m[1, 3] = up / high + CB_YOFFSET * ahead, -place @ up / high - CB_YOFFSET * (place @ ahead)
    m[2, :3], m[2, 3] = ahead * (CB_FAR + CB_NEAR) / (CB_FAR - CB_NEAR), -place @ ahead * (CB_FAR + CB_NEAR) / (CB_FAR - CB_NEAR) - 2 * CB_FAR * CB_NEAR / (CB_FAR - CB_NEAR)
    m[3, :3], m[3, 3] = ahead, -place @ ahead
    return m, m @ np.diag([CB_SCENERY_SCALE] * 3 + [1.0]), turn @ rot_unity(0.0, 180.0, 0.0)


class View:
    """The engine's battle against one monster, then another in its place."""
    def __init__(self, engine, catalog):
        self.e, self.catalog, self.sizes = engine, catalog, {}          # sizes: {a texture: [its width, its height]}
        self.cells = {}; self.feet, self.scale, self.rest = np.zeros(2), 1.0, None      # (the screen's place of its feet, a pixel of its texture there, its scenery's camera: at rest)

    def call(self, name, *args):
        core = self.e.core
        return core.call(core.export(name), *args, label=name)

    def later(self, fn):
        """Made in the next step, as the game's own calls."""
        todo = [fn]

        def calls(): now = list(todo); todo.clear(); return now
        self.e.step_calls = calls

    # --- the battle ---
    def start(self):
        e = self.e; c = e.core
        self.call(self.catalog.SET_EVENT_FLAG, STEP); self.call(self.catalog.SET_EVENT_PARTY, STEP)
        stage, name = c.export('_ZN6status7g_StageE'), c.scratch('battle map', 32)
        c.mem_w(name, SCENERY + b'\0'); self.call('_ZN6status11StageStatus13setBtlMapNameEPKc', stage, name); c.mem_w(stage, b'\0')
        e.force_next = 0
        self.later(lambda: self.call('_ZN7Encount9forceBrewEi', self.call('_ZN7Encount12getSingletonEv'), ROW))
        for n in range(STARTED):
            k = ENGINE.A if e.msg_visible and n % 8 == 0 else 0
            e.step(k, k)
            if e.state.part == ENGINE.PART_BATTLE and not e.msg_visible and e.active_menu() is not None: break
        else: raise ValueError('battle')
        e.state.sounds = []

        m, scenery, facing = camera(e.state); feet = np.array(next(e.state.meshes[k]['pos'] for k in sorted(e.state.meshes_seen & set(e.state.meshes))), float)
        at = lambda p: (lambda v: np.array([(v[0] / v[3] * 0.5 + 0.5) * SCREEN[0], (0.5 - v[1] / v[3] * 0.5) * SCREEN[1]]))(m @ np.array([*p, 1.0]))      # noqa: E731
        self.feet = at(feet); self.scale = float(np.linalg.norm(at(feet + facing @ (PIXEL, 0, 0)) - self.feet)); self.rest = self.pieces()[1]

    def monster(self):
        """(Its BattleMonster, its status, its number)."""
        c = self.e.core; party = c.export('_ZN6status9g_MonsterE')
        k = self.call('_ZN6status12MonsterParty9getCtrlIdEi', party, 0) & 0xffffffff
        status = self.call('_ZN6status12MonsterParty16getMonsterStatusEi', party, 0)
        return c.export(MONSTERS) + MONSTER_SIZE * k if k < SLOTS else None, status, struct.unpack('<i', c.mem(status + STATUS_MONSTER, 4))[0]

    def busy(self):
        monster = self.monster()[0]
        if self.call('_ZN12BattleCamera17isCameraAnimationEv', self.call('_ZN12BattleCamera12getSingletonEv')) & 1: return True
        return monster is not None and struct.unpack('<i', self.e.core.mem(monster + MONSTER_ANIM, 4))[0] != 0

    def become(self, form):
        """(in a step) The monster is `form` at once, set up as a battle sets up its monsters, its moves at rest with it."""
        c = self.e.core; draw, party = c.export(MONSTERS), c.export('_ZN6status9g_MonsterE')
        monster, status, _ = self.monster(); c.mem_w(status + STATUS_MONSTER, struct.pack('<i', form))
        k = self.call('_ZN6status12MonsterParty9getCtrlIdEi', party, 0) & 0xffffffff
        group = struct.unpack('<i', c.mem(monster + MONSTER_GROUP, 4))[0] if monster else 0
        self.call('_ZN18BattleMonsterDraw27cleanupEi', draw, k)
        self.call('_ZN6status12MonsterParty9setCtrlIdEii', party, 0, self.call('_ZN18BattleMonsterDraw25setupEii', draw, max(group, 0), form) & 0xffffffff)
        self.call('_ZN18BattleMonsterDraw25setupEv', draw)

    # --- its actions (MonsterAnim: 24 bytes a row: + 0 its effect's scale, + 8 its sound, + 0xa, + 0xc twice its effect's delay, + 0x11 its effect, + 0x12 its animation, + 0x15 its effect's place) ---
    def row(self, monster, action, kind):
        c = self.e.core; table = struct.unpack('<Q', c.mem(c.export('_ZN6status10excelParamE') + 0x90, 8))[0]
        n = self.call('_ZN5param11MonsterAnim11getAnimDataEPS0_jtt', table, monster, action, kind) & 0xffffffff
        return None if n & 0x80000000 else bytes(c.mem(table + 24 * n, 24))

    def actions(self, monster):
        """[(an action, its kind)] of a monster that show something, each once: what the game's book of monsters plays."""
        data = self.e.core.fs.names[PARAM].read(PARAM)[4 + 60 * monster:64 + 60 * monster]; out, seen = [], set()
        for a, k in ((struct.unpack_from('<H', data, 0x12 + 2 * i)[0], data[0x28 + i]) for i in range(6)):
            r = self.row(monster, a, k)
            if r is None or (r[0x12] > LAST_ANIM and not r[0x11]) or (r[0x12], r[0x11], r[8:10]) in seen: continue
            seen.add((r[0x12], r[0x11], r[8:10])); out.append((a, k))
        return out

    def act(self, action, kind):
        """(in a step) The monster plays an action as on its turn: BattleMonster::startAnimation (its sound, its camera's animation, its own), then BattleActorEffect::setEnemyEffect's steps."""
        c = self.e.core; monster, status, number = self.monster()
        self.call('_ZN12SoundManager6playSeEi', TURN_SOUND)
        self.call('_ZN13BattleMonster14startAnimationEii', monster, action, kind)
        r = self.row(number, action, kind)
        if r is None or not r[0x11]: return
        effects = c.export('_ZN19BattleEffectManager11m_singletonE'); p = self.call('_ZN19BattleEffectManager14getEffectParamEi', effects, r[0x11])
        c.mem_w(p, r[0:4]); c.mem_w(p + 6, r[0xa:0xc]); c.mem_w(p + 0x12, bytes([(c.mem(p + 0x12, 1)[0] & 0x87) | ((r[0x15] << 1) & 0x78)]))
        i = self.call('_ZN19BattleEffectManager11setupEffectEi', effects, r[0x11]) & 0xffffffff
        if i & 0x80000000: return
        unit = effects + EFFECT_UNIT[0] + EFFECT_UNIT[1] * i
        self.call('_ZN16BattleEffectUnit9setTargetEPN6status15CharacterStatusEi', unit, status, r[0x12])
        self.call('_ZN16BattleEffectUnit11setWaitTimeEi', unit, struct.unpack_from('<H', r, 0xc)[0])

    def change(self, event, form):
        """(in a step) One step of the game's own change of form (BattleExecEvent02::execChange: its camera, the old form leaving, the new one). -> over."""
        c = self.e.core; self.call('_ZN17BattleExecEvent0210execChangeEv', event)
        if struct.unpack('<i', c.mem(event + 0x10, 4))[0] != CHANGED: return False
        self.become(form)                                    # (in place of the change's last picture, which has no moves at rest)
        self.call('_ZN15BattleTransform7cleanupEv', c.export('_ZN15BattleTransform11m_singletonE'))
        self.call('_ZN12BattleCamera5resetEv', self.call('_ZN12BattleCamera12getSingletonEv'))
        message = c.export('gTownMenu_MESSAGE')
        if self.call('_ZN8MenuBase6isOpenEv', message) & 1: self.call('_ZN8MenuBase5closeEv', message)
        return True

    # --- what shows ---
    def pieces(self):
        s = self.e.state; m, scenery, facing = camera(s); w, h = SCREEN; drawn = []
        for slot, mesh in s.meshes.items():
            texture, look = s.models.get(slot), s.mesh_state.get(slot) or {'shader': 1, 'visible': True, 'col': (1.0, 1.0, 1.0), 'off': (0.0, 0.0)}
            if slot not in s.meshes_seen or texture is None or not look['visible'] or len(mesh['v']) < 4: continue
            v = np.array(mesh['v'], np.float64)[:len(mesh['v']) // 4 * 4]; tw, th = self.sizes.get(texture, (256, 256))
            world = v[:, 2:5] @ facing.T + np.array(mesh['pos'], float); q = np.c_[world, np.ones(len(world))] @ m.T
            px = ((np.c_[(q[:, 0] / q[:, 3] * 0.5 + 0.5) * w, (0.5 - q[:, 1] / q[:, 3] * 0.5) * h] - self.feet) / self.scale).reshape(-1, 4, 2)
            uv = np.c_[(v[:, 0] + look['off'][0]) * tw, -(v[:, 1] + look['off'][1]) * th].reshape(-1, 4, 2)
            first, last = np.round(uv.min(1)).astype(int), np.round(uv.max(1)).astype(int); shown = np.array(mesh.get('col') or [255], int)
            uv = np.where(uv < ((first + last) / 2)[:, None], first[:, None] - 0.5, last[:, None] + 0.5)          # (the engine draws half a pixel more on each side)
            a, b = uv[:, 1] - uv[:, 0], uv[:, 2] - uv[:, 0]; c, d = px[:, 1] - px[:, 0], px[:, 2] - px[:, 0]; flat = a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]
            some = (last > first).all(1) & (np.abs(flat) > 1e-6); area = np.where(some, flat, 1)[:, None]
            across, down = (c * b[:, 1:] - d * a[:, 1:]) / area, (d * a[:, :1] - c * b[:, :1]) / area          # (the cell's pixels to the screen's: a pixel to the right, one down)
            start = px[:, 0] + (first[:, :1] - uv[:, 0, :1]) * across + (first[:, 1:] - uv[:, 0, 1:]) * down
            queue = {0: 2100, 1: 2150, 2: 2200, 3: 3850}.get(look['shader'], 2150); depth = float(((world.min(0) + world.max(0)) / 2 - np.array(s.cam_pos)) @ (facing @ (0, 0, -1)))
            row = []
            for i in np.nonzero(some)[0]:
                alpha = int(shown[min(i, len(shown) - 1)])
                if alpha < 1: continue
                cell = self.cells.setdefault((texture, *first[i].tolist(), *(last[i] - first[i]).tolist()), len(self.cells))
                row.append([cell, *(round(x, 3) for x in (*across[i].tolist(), *down[i].tolist())), *(round(x, 1) for x in start[i].tolist()), alpha])
            drawn.append((queue, -depth, slot, row))
        return [p for *_, row in sorted(drawn, key=lambda x: x[:3]) for p in row], [round(x, 4) for x in scenery.T.ravel().tolist()]

    def record(self, stop):
        """The frames of what was just asked, until `stop`(how many) and nothing plays any more."""
        e, frames, sounds = self.e, [], []
        for n in range(LONGEST):
            e.step(0, 0)
            sounds += [[n, v] for t, v in e.state.sounds if t == 35 and v > 0]; e.state.sounds = []
            pieces, scenery = self.pieces()
            fade = next(([round(float(x), 3) for x in f['col']] + [round(float(f['a']), 3)] for f in (e.state.fade, e.state.background_fade) if f['a'] > 0.004), None)
            frames.append([pieces, None if scenery == self.rest else scenery, fade])
            if stop(n) and not self.busy(): break
        return {'frames': frames, 'sounds': sounds}

    def answer(self, monster, sizes, stances=None, changes=()):
        """(the module's question)"""
        self.cells, self.sizes = {}, {int(n): size for n, size in sizes.items()}
        acts, forms = [], []

        def shown(form):
            if self.monster()[2] == form: return
            self.later(lambda: self.become(form)); self.e.step(0, 0); self.e.state.sounds = []

        def play(of):
            shown(of)
            for action, kind in self.actions(of):
                hit = HIT_AFTER if action == ATTACK else 0
                self.later(lambda: self.act(action, kind))
                got = self.record(lambda n: n >= hit)
                if hit: got['sounds'].append([hit, HIT_SOUND])
                acts.append({'of': of, 'action': action, **got})
        for of in [monster] if stances is None else stances: play(of)
        for was, form in changes:
            shown(was)
            event = self.e.core.scratch('viewer event', 0x40); self.e.core.mem_w(event, bytes(0x40)); over = []

            def step():
                if self.change(event, form): over.append(True)
                else: self.later(step)
            self.later(step)
            forms.append({'to': form, **self.record(lambda n: bool(over))})
        return {'cells': [list(c) for c in self.cells], 'acts': acts, 'changes': forms}
