"""A monster's battle as the game's own engine plays it, recorded frame by frame for the hub's bestiary: each of its actions (its animation, its effect, its
camera's moves, its sounds) and a boss's changes of form. Nothing is fought, nothing is saved, no adventure log is needed. Asked to the process of core/map_state.py:

  {view: a monster, stances: [the numbers whose actions it plays (its own by default)], changes: [[the form it changes from, the one it changes into]],
   sizes: {a texture m<n>: [its width, its height]}}
  -> {cells: [[a texture m<n>, x, y, w, h]], acts: [{of: whose it is, action, frames, sounds}], changes: [{to: the form, frames, sounds, music: the one it begins, if any}]}
  {view: a monster, casts: [[an action of the party's (0: a blow), its effect, the monster's own move once hit (HURT, FALLEN, GONE; 0: none), the sound then (0: none), how many it reaches (1 one, 2 a group, 3 all),
   how many blows, a critical hit]], sizes}: what the party does to two groups of two of a monster -> {cells, acts: [{action, effect, frames, sounds}], troop}
  {view: which of its monsters, fight: a row of the encounters, sizes}: a fight of the story as its script starts it, the actions of one of the monsters met together
  -> {cells, acts, troop: [[a monster, its feet from the middle: x, y]]}

frames: [[pieces, camera, fade, solids, how many of the pieces are drawn before them (no more than the first three without any)]]: pieces [[a cell, a, b, c, d, e, f: from the cell's pixels to the screen's, from the monster's feet, a pixel of its texture one of
the screen when the camera is at rest, its opacity]] in the order they are drawn; one of its monsters as at rest is a single one: [-1 - which of them, how much larger, its feet: x, y, its opacity] (the page draws it at the
moment of its own moves: none jumps when an action begins or ends); camera: the matrix the battle's scenery is seen with, by columns, none when it is the one at rest; fade: [r, g, b, opacity] over everything, or none.
sounds: [[a frame, a sound effect's number]].
solids: the effects' 3D models (tornadoes, ice): [[which of the answer's `solids`, its color, its picture's placement: scale and offset, its corners on the screen: x, y...]]; the answer's: [{w, h, picture: RGBA rows from
the top, in base64, uv: its corners in it, tri: its triangles' corners, in the order they are drawn}]."""
import base64
import itertools
import math
import struct

import numpy as np

from ports.dq456 import paths as PATHS
from ports.dq456.core import engine as ENGINE
from ports.dq456.window.constants import CB_FAR, CB_FOV_NOMINAL, CB_NEAR, CB_SCENERY_SCALE
from ports.dq456.window.helpers import rot_unity
from ports.dq456.world import data as DATA
from ports.dq456.world import fbx as FBX

SCREEN = (256, 192)                                          # the DS's
RAISED = 0.04                                                # DQ IV's vertical offset of the picture, for the three games: the hub's sceneries have it (hub/gallery4.py)
PIXEL = 0.048828125                                          # a pixel of a monster's texture in the world
ROW, SCENERY = 1, b'btl_pl_d'                                # an encounters' row and a scenery that every game has (neither shows)
STEP = 1                                                     # a step of the story: the party it gives
STARTED, LONGEST = 900, 900                                  # steps waited for at most: the battle's start; an action, a change of form
EFFECTS_AT_ONCE = 8                                          # (BattleEffectManager's units)
MONSTER_ANIM, SLOTS, LAST_ANIM = 0x24, 12, 13                # a BattleMonster's animation (0 at rest); how many of them there are; the last of a monster's own (its 14), above: none
PARAM = 'assets/param/param_monster_monster.dat'             # DQ IV: 60 bytes a row after 4: + 0x12 its six actions, + 0x28 their kinds
BARRIER = 103                                                # DQ V: the effect of Kon the Knight's barrier going
HIT_SOUND, HIT_AFTER = 403, 19                               # a hit's sound (AfterMessageTask), so many steps after an attack began
MOVED = 14                                                   # steps a monster hurt blinks for, one knocked down is there
LOOP, LOOP_MOST = 60, 600                                    # a monster's moves at rest are known once so many steps showed nothing new; at most
HARD_SOUND, HARD_AFTER, HARD = 407, 4, 12                    # a critical hit's sound (SpecialMessageTask), so many steps after the blow; those until the monster is hurt
CHANGED = 6                                                  # BattleExecEvent02::execChange: its last state


def camera(state):
    """(the matrix a battle is seen with on a 4:3 screen, its scenery's, the turn of what faces it)."""
    turn = rot_unity(*ENGINE.battle_camera_euler(state.cam_rot))
    place, ahead, up = np.array(state.cam_pos, float), turn @ (0.0, 0.0, 1.0), turn @ (0.0, 1.0, 0.0)
    side = np.cross(up, ahead); side /= np.linalg.norm(side); up = np.cross(ahead, side)
    aspect = SCREEN[0] / SCREEN[1]; high = math.tan(math.radians((state.cam_fov or CB_FOV_NOMINAL) * 4 / 3) / 2) / aspect
    m = np.zeros((4, 4))
    m[0, :3], m[0, 3] = side / (high * aspect), -place @ side / (high * aspect)
    m[1, :3], m[1, 3] = up / high + RAISED * ahead, -place @ up / high - RAISED * (place @ ahead)
    m[2, :3], m[2, 3] = ahead * (CB_FAR + CB_NEAR) / (CB_FAR - CB_NEAR), -place @ ahead * (CB_FAR + CB_NEAR) / (CB_FAR - CB_NEAR) - 2 * CB_FAR * CB_NEAR / (CB_FAR - CB_NEAR)
    m[3, :3], m[3, 3] = ahead, -place @ ahead
    return m, m @ np.diag([CB_SCENERY_SCALE] * 3 + [1.0]), turn @ rot_unity(0.0, 180.0, 0.0)


class Drawn:
    """One of a battle's monsters on a frame: which, as at rest (or none), its pieces."""
    def __init__(self, who, rest, pieces): self.who, self.rest, self.pieces, self.still = who, rest, pieces, False


class View:
    """The engine's battle against one monster, or a fight of the story (DQ IV; DQ V and VI: View5, View6)."""
    key, FIRST, ATTACK, TURN_SOUND = 'dq4', 0, 71, 401       # (the first monster; the number of an attack; the sound a turn begins with: ExecMessageTask)
    MONSTERS, DRAW = '_ZN18BattleMonsterDraw211m_singletonE', '_ZN18BattleMonsterDraw2'      # (BattleMonsterDraw2: its BattleMonsters)
    BECOME, MOVE = ('7cleanupEi', '5setupEii', '5setupEv'), '_ZN13BattleMonster14startAnimationEii'
    SIZE, GROUP, MONSTER = 0xa90, 0xa68, 0x444               # (one's size, its group in it; the monster in a CharacterStatus)
    DOWN, DRAWN = -1, 1.0                                    # (a texture's rows, from its v; how big a monster's pieces are drawn, those the game does not make larger or smaller)
    CAMERA, EFFECTS, UNIT, UNITS = '_ZN12BattleCamera', '_ZN19BattleEffectManager', '_ZN16BattleEffectUnit', (0x1848, 0x130)      # (BattleEffectManager's units, one's size)
    USE, AIMED, MEMBER = (0x1d8, 0x1e4), 'b', ('_ZN6status7g_PartyE', '_ZN6status11PartyStatus15getPlayerStatusEi')      # (a UseActionParam: its action, how many it is for; the party's first)
    MAGIC, BLOW, HURT, FALLEN, GONE, PAUSE = 306, 400, 35, 34, 31, 8      # (the sounds an action of the party begins with; a monster's moves: hurt, knocked down, gone; BattleAutoFeed's shortest wait)
    CRITICAL, PLACE = 344, (0x12, 0x87, 0x15, 1, 0x78)       # (the effect of a critical hit; an effect's place in its row, what is kept there, where a MonsterAnim row has it, how far it is moved, what is taken)

    def __init__(self, engine, catalog):
        self.e, self.catalog, self.sizes = engine, catalog, {}          # sizes: {a texture: [its width, its height]}
        self.first, self.fight, self.actor = self.FIRST, None, 0          # (the monster alone in it; the fight's row, none: one monster alone; the monster that acts)
        self.models, self.solids = {}, {}; engine.fbx_clips = lambda no: {k: {'dur': c['dur'], 'wrap': c['wrap']} for k, c in (self.model(no).clips if self.model(no) else {}).items()}      # (the effects' 3D models; the engine is told when one is over)
        self.cells = {}; self.feet, self.scale, self.rest = np.zeros(2), 1.0, None      # (the screen's place of its feet, a pixel of its texture there, its scenery's camera: at rest)
        self.loops, self.who = {}, {}                         # (what each monster shows at rest: {its number: {a mesh: its opacity}}; the monsters by the mesh each has)

    def call(self, name, *args):
        core = self.e.core
        return core.call(core.export(name), *args, label=name)

    def later(self, fn):
        """Made in the next step, as the game's own calls."""
        todo = [fn]

        def calls(): now = list(todo); todo.clear(); return now
        self.e.step_calls = calls

    # --- the battle ---
    def start(self, first, row=None, groups=None):
        """Against one monster alone, set up by the game itself (where it stands, how high it flies), groups of them ([(a monster, how many)]), or the fight of the story of a row."""
        e = self.e; c = e.core; self.first, self.fight = first, row
        self.call(self.catalog.SET_EVENT_FLAG, STEP); self.call(self.catalog.SET_EVENT_PARTY, STEP)
        stage, name = c.export(self.catalog.BATTLE_MAP[self.key][0]), c.scratch('battle map', 32)
        c.mem_w(name, SCENERY + b'\0'); self.call(self.catalog.BATTLE_MAP[self.key][1 if row is None else 2], stage, name)
        if self.key == 'dq4': c.mem_w(stage, b'\0')          # (StageStatus: its place's kind, out of a dungeon)
        single, event, brew = self.catalog.ENCOUNT[self.key]
        if row is None: e.force_next = groups or first
        self.later(lambda: self.call(brew if row is None else event, self.call(single), ROW if row is None else row))
        for n in range(STARTED):
            k = ENGINE.A if e.msg_visible and n % 8 == 0 else 0
            e.step(k, k)
            if e.state.part == ENGINE.PART_BATTLE and not e.msg_visible and e.active_menu() is not None: break
        else: raise ValueError('battle')
        still = 0
        while still < 5: was = e.state.cam_pos; e.step(0, 0); still = still + 1 if e.state.cam_pos == was else 0      # (DQ VI: its camera still coming nearer)
        e.state.sounds = []

        m, scenery, facing = camera(e.state); feet = np.array(next(e.state.meshes[k]['pos'] for k in sorted(e.state.meshes_seen & set(e.state.meshes))), float); feet[0] = 0.0
        at = lambda p: (lambda v: np.array([(v[0] / v[3] * 0.5 + 0.5) * SCREEN[0], (0.5 - v[1] / v[3] * 0.5) * SCREEN[1]]))(m @ np.array([*p, 1.0]))      # noqa: E731
        self.feet = at(feet); self.scale = float(np.linalg.norm(at(feet + facing @ (PIXEL, 0, 0)) - self.feet)) * self.DRAWN; self.rest = self.pieces()[1]; self.cells = {}
        party = c.export('_ZN6status9g_MonsterE'); self.troop = [None] * (self.call('_ZN6status12MonsterParty8getCountEv', party) & 0xff)
        for k, i in self.slots().items(): self.troop[i] = [self.monster(i)[2], *(round(float(v)) for v in (at(np.array(e.state.meshes[k]['pos'], float)) - self.feet) / self.scale)]

    def slots(self):
        """{a mesh: which of its monsters has it}."""
        party = self.e.core.export('_ZN6status9g_MonsterE')
        return {self.call('_ZN6status12MonsterParty9getCtrlIdEi', party, i) & 0xffffffff: i for i in range(len(self.troop))}

    def still(self):
        """Its monsters' moves at rest seen once: told afterwards by where each one is (pieces)."""
        slots = self.slots(); new = {i: self.monster(i)[2] for i in slots.values() if self.monster(i)[2] not in self.loops}; last = 0
        for n in range(LOOP_MOST if new else 0):
            self.e.step(0, 0)
            for k, i in slots.items():
                mesh = self.e.state.meshes.get(k)
                if i not in new or mesh is None or k not in self.e.state.meshes_seen: continue
                loop = self.loops.setdefault(new[i], {}); key = np.round(mesh['v'], 4).tobytes()
                if key not in loop: loop[key] = max(mesh.get('col') or [255]); last = n
            if n - last > LOOP: break
        self.who = slots; self.e.state.sounds = []

    def monster(self, i=None):
        """(Its BattleMonster, its status, its number)."""
        c = self.e.core; party = c.export('_ZN6status9g_MonsterE'); i = self.actor if i is None else i
        k = self.call('_ZN6status12MonsterParty9getCtrlIdEi', party, i) & 0xffffffff
        status = self.call('_ZN6status12MonsterParty16getMonsterStatusEi', party, i)
        return c.export(self.MONSTERS) + self.SIZE * k if k < SLOTS else None, status, struct.unpack('<i', c.mem(status + self.MONSTER, 4))[0]

    def effects(self):
        """Whether an effect still plays (one left would play over the next action recorded)."""
        units = self.e.core.export(self.EFFECTS + '11m_singletonE') + self.UNITS[0]
        return any(self.call(self.UNIT + '8isEnableEv', units + self.UNITS[1] * i) & 1 for i in range(EFFECTS_AT_ONCE))

    def busy(self):
        return self.effects() or self.call('_ZN12BattleCamera17isCameraAnimationEv', self.call('_ZN12BattleCamera12getSingletonEv')) & 1 or self.moves()

    def moves(self):
        """Whether one of the monsters does something."""
        all_ = [self.monster(i)[0] for i in range(len(self.troop))]
        return any(m is not None and struct.unpack('<i', self.e.core.mem(m + MONSTER_ANIM, 4))[0] != 0 for m in all_)

    def become(self, form):
        """(in a step) The monster is `form` at once, set up as a battle sets up its monsters, its moves at rest with it."""
        c = self.e.core; draw, party = c.export(self.MONSTERS), c.export('_ZN6status9g_MonsterE')
        monster, status, _ = self.monster(); c.mem_w(status + self.MONSTER, struct.pack('<i', form))
        k = self.call('_ZN6status12MonsterParty9getCtrlIdEi', party, self.actor) & 0xffffffff
        group = struct.unpack('<i', c.mem(monster + self.GROUP, 4))[0] if monster else 0
        cleanup, setup, line_up, *more = self.BECOME
        self.call(self.DRAW + cleanup, draw, k, *more)
        self.call('_ZN6status12MonsterParty9setCtrlIdEii', party, self.actor, self.call(self.DRAW + setup, draw, max(group, 0), form, 0) & 0xffffffff)
        self.call(self.DRAW + line_up, draw)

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
        self.call('_ZN12SoundManager6playSeEi', self.TURN_SOUND)
        self.call(self.MOVE, monster, action, kind)
        r = self.row(number, action, kind)
        if r is None or not r[0x11]: return
        effects = c.export('_ZN19BattleEffectManager11m_singletonE'); p = self.effect_row(r[0x11]); at, kept, of, by, taken = self.PLACE
        c.mem_w(p, r[0:4]); c.mem_w(p + 6, r[0xa:0xc]); c.mem_w(p + at, bytes([c.mem(p + at, 1)[0] & kept | r[of] << by & taken]))
        i = self.call('_ZN19BattleEffectManager11setupEffectEi', effects, r[0x11]) & 0xffffffff
        if i & 0x80000000: return
        unit = effects + self.UNITS[0] + self.UNITS[1] * i
        self.call('_ZN16BattleEffectUnit9setTargetEPN6status15CharacterStatusEi', unit, status, r[0x12])
        self.call('_ZN16BattleEffectUnit11setWaitTimeEi', unit, struct.unpack_from('<H', r, 0xc)[0])

    def effect_row(self, effect):
        """Where an effect's row is (+ 6: how late it comes)."""
        return self.call(self.EFFECTS + '14getEffectParamEi', self.e.core.export(self.EFFECTS + '11m_singletonE'), effect)

    def hit(self, monster, action, kind):
        """The steps from the start of an attack to its hit."""
        return HIT_AFTER

    def begins(self, action, param):
        """(in a step) The sound an action of the party begins with (ExecActionTask::initialize)."""
        magic = action and self.call('_ZN6status9UseAction9isMahotonEi', action) & 1
        self.call('_ZN12SoundManager6playSeEi', self.MAGIC if magic else self.BLOW)

    def critical(self, effect):
        """(in a step) The effect of a critical hit made to come where and when the blow's does. -> how long it waits more."""
        c = self.e.core; blow, hard = self.effect_row(effect), self.effect_row(self.CRITICAL)
        c.mem_w(hard + 6, c.mem(blow + 6, 2)); c.mem_w(hard + 0x12, bytes([c.mem(hard + 0x12, 1)[0] & 0x87 | max(c.mem(blow + 0x12, 1)[0] & 0x78, 2 << 3)]))
        return 0

    def cast(self, action, effect, targets, hard):
        """(in a step) What the party's first does to these monsters: BattleActorEffect::setPlayerEffect's steps. -> the steps until they are hit."""
        c = self.e.core; param = c.scratch('viewer action', 0x300); c.mem_w(param, bytes(0x300)); party, member = self.MEMBER; hit = 0
        c.mem_w(param, struct.pack('<%dQ' % (1 + len(targets)), self.call(member, c.export(party), 0), *(self.monster(i)[1] for i in targets)))
        c.mem_w(param + self.USE[0], struct.pack('<i', action)); c.mem_w(param + self.USE[1], struct.pack('<i', len(targets)))
        self.begins(action, param)
        effects = c.export(self.EFFECTS + '11m_singletonE')
        for one, late in ((effect, 0), *([(self.CRITICAL, self.critical(effect))] if hard else [])) if effect else ():
            i = self.call(self.EFFECTS + '11setupEffectEi', effects, one) & 0xffffffff
            if i & 0x80000000: break
            unit = effects + self.UNITS[0] + self.UNITS[1] * i
            self.call(self.UNIT + '11setWaitTimeEi', unit, self.PAUSE + late)
            self.call(self.UNIT + '9setTargetERN6status14UseActionParamE' + self.AIMED, unit, param, 0)
            hit = ((self.call(self.UNIT + '11getHitFrameEv', unit) & 0xffff) + self.PAUSE) // 2
        return hit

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

    def turn(self, form):
        """The change into `form`, recorded."""
        event = self.e.core.scratch('viewer event', 0x40); self.e.core.mem_w(event, bytes(0x40)); over = []

        def step():
            if self.change(event, form): over.append(True)
            else: self.later(step)
        self.later(step)
        return self.record(lambda n: bool(over))

    # --- what shows ---
    def pieces(self):
        s = self.e.state; m, scenery, facing = camera(s); w, h = SCREEN; drawn = []; scenery = [round(x, 4) for x in scenery.T.ravel().tolist()]
        for slot, mesh in s.meshes.items():
            texture, look = s.models.get(slot), s.mesh_state.get(slot) or {'shader': 1, 'visible': True, 'col': (1.0, 1.0, 1.0), 'off': (0.0, 0.0)}
            if slot not in s.meshes_seen or texture is None or not look['visible'] or len(mesh['v']) < 4: continue
            queue = {0: 2100, 1: 2150, 2: 2200, 3: 3850}.get(look['shader'], 2150); rest = self.at_rest(slot, mesh, m, facing)
            v = np.array(mesh['v'], np.float64)[:len(mesh['v']) // 4 * 4]; tw, th = self.sizes.get(texture, (256, 256))
            world = v[:, 2:5] @ facing.T + np.array(mesh['pos'], float); q = np.c_[world, np.ones(len(world))] @ m.T
            px = ((np.c_[(q[:, 0] / q[:, 3] * 0.5 + 0.5) * w, (0.5 - q[:, 1] / q[:, 3] * 0.5) * h] - self.feet) / self.scale).reshape(-1, 4, 2)
            uv = np.c_[(v[:, 0] + look['off'][0]) * tw, (v[:, 1] + look['off'][1]) * th * self.DOWN].reshape(-1, 4, 2)
            if self.DOWN > 0: uv -= np.floor(uv.min(1) / (tw, th) + 1e-6)[:, None] * (tw, th)          # (its texture again and again)
            first, last = np.round(uv.min(1)).astype(int), np.round(uv.max(1)).astype(int); shown = np.array(mesh.get('col') or [255], int)
            uv = np.where(uv < ((first + last) / 2)[:, None], first[:, None] - 0.5, last[:, None] + 0.5)          # (the engine draws half a pixel more on each side)
            a, b = uv[:, 1] - uv[:, 0], uv[:, 2] - uv[:, 0]; c, d = px[:, 1] - px[:, 0], px[:, 2] - px[:, 0]; flat = a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]
            some = (last > first).all(1) & (np.abs(flat) > 1e-6); area = np.where(some, flat, 1)[:, None]
            across, down = (c * b[:, 1:] - d * a[:, 1:]) / area, (d * a[:, :1] - c * b[:, :1]) / area          # (the cell's pixels to the screen's: a pixel to the right, one down)
            start = px[:, 0] + (first[:, :1] - uv[:, 0, :1]) * across + (first[:, 1:] - uv[:, 0, 1:]) * down
            depth = float(((world.min(0) + world.max(0)) / 2 - np.array(s.cam_pos)) @ (facing @ (0, 0, -1)))
            row = []
            for i in np.nonzero(some)[0]:
                alpha = int(shown[min(i, len(shown) - 1)])
                if alpha < 1: continue
                cell = self.cells.setdefault((texture, *first[i].tolist(), *(last[i] - first[i]).tolist()), len(self.cells))
                row.append([cell, *(round(x) if abs(x - round(x)) < 0.004 else round(x, 3) for x in (*across[i].tolist(), *down[i].tolist())), *(round(x, 1) for x in start[i].tolist()), alpha])
            drawn.append((queue, -depth, slot, row if slot not in self.who else [Drawn(self.who[slot], rest, row)]))
        self.under = [len(row) for queue, *_, row in drawn if queue < 3850]      # (those drawn before the 3D models of the effects: how many meshes)
        return [row for *_, row in sorted(drawn, key=lambda x: x[:3])], scenery

    def at_rest(self, slot, mesh, m, facing):
        """One of its monsters as at rest (the module's single piece), or none."""
        i = self.who.get(slot); bright = i is not None and self.loops.get(self.monster(i)[2], {}).get(np.round(mesh['v'], 4).tobytes())
        if not bright: return None
        foot, beside = (((p[0] / p[3] * 0.5 + 0.5) * SCREEN[0], (0.5 - p[1] / p[3] * 0.5) * SCREEN[1]) for p in (m @ np.array([*(np.array(mesh['pos'], float) + facing @ (x, 0, 0)), 1.0]) for x in (0, PIXEL)))
        big = math.hypot(beside[0] - foot[0], beside[1] - foot[1]) * self.DRAWN / self.scale
        return [-1 - i, *(round(x) if abs(x - round(x)) < 0.004 else round(x, 3) for x in (big, *((np.array(foot) - self.feet) / self.scale).tolist())), int(round(255 * max(mesh.get('col') or [255]) / bright))]

    def model(self, no):
        """A 3D model of the effects, read once (the port's cache, else the game's data); None: not handled."""
        if no not in self.models:
            data = DATA.Data(self.e.apk_data, PATHS.Folders(game=self.key).cache, log=lambda *a: None)
            try: self.models[no] = FBX.FbxModel(data.fbx_model(no))
            except Exception: self.models[no] = None
            data.free_up()
        return self.models[no]

    def solid(self, no, i, group):
        """Which of the answer's solids is the i-th part of a model, and its corners among the model's."""
        if (no, i) not in self.solids:
            tex, tri = group; corners, tri = np.unique(tri, return_inverse=True); h, w = tex.shape[:2]
            self.solids[no, i] = len(self.solids), corners, {'w': w, 'h': h, 'picture': base64.b64encode(np.ascontiguousarray(tex).tobytes()).decode(), 'uv': np.round(self.models[no].uv0[corners], 4).ravel().tolist(), 'tri': tri.ravel().tolist()}
        return self.solids[no, i][:2]

    def effect_models(self):
        """The 3D models shown, as the port's window draws them (window/field.py _paint_fbx): the module's `solids`."""
        s, out = self.e.state, []; m = camera(s)[0]
        for slot, mod in sorted(s.fbx.items()):
            model = self.model(mod['id']) if mod['visible'] else None
            if model is None: continue
            play = FBX.AnimPlayer({k: {'dur': c['dur'], 'wrap': c['wrap']} for k, c in model.clips.items()})
            for image, seq, force in mod['anim']: play.play(seq, force, image)
            size = 0.4 if mod['id'] == 10 else 1.0                       # (FbxObject.m_defScale)
            poses = play.poses(self.e.frames - 1); world = model.vertices(FBX.object_matrix(mod['pos'], mod['rot'], [x * size for x in mod['scl']]), poses)
            q = np.c_[world, np.ones(len(world))] @ m.T; w, h = SCREEN; near = np.maximum(q[:, 3], 1e-3)
            px = (np.c_[(q[:, 0] / near * 0.5 + 0.5) * w, (0.5 - q[:, 1] / near * 0.5) * h] - self.feet) / self.scale
            for i, (group, (color, placed)) in enumerate(zip(model.groups, model.materials(poses, mod['col'] if mod.get('col_set') else None))):
                if color[3] <= 0.004: continue
                n, corners = self.solid(mod['id'], i, group); at = px[corners]
                if (np.ptp(at, axis=0) < 0.5).all(): continue                 # (nothing of it is seen yet)
                out.append([n, [round(float(x), 3) for x in color], [round(float(x), 4) for x in placed], np.round(at, 1).ravel().tolist()])
        return out

    def told(self):
        """The answer's cells and solids."""
        return {'cells': [list(c) for c in self.cells], **({'solids': [s for *_, s in self.solids.values()]} if self.solids else {})}

    def record(self, stop):
        """The frames of what was just asked, until `stop`(how many) and nothing plays any more."""
        e, frames, sounds = self.e, [], []; self.who = self.slots()
        for n in range(LONGEST):
            e.step(0, 0)
            sounds += [[n, v] for t, v in e.state.sounds if t == 35 and v > 0]; e.state.sounds = []
            rows, scenery = self.pieces(); moves = [struct.unpack('<i', self.e.core.mem(self.monster(i)[0] + MONSTER_ANIM, 4))[0] if self.monster(i)[0] else 0 for i in range(len(self.troop))]
            fade = next(([round(float(x), 3) for x in f['col']] + [round(float(f['a']), 3)] for f in (e.state.fade, e.state.background_fade) if f['a'] > 0.004), None)
            solids = self.effect_models()
            frames.append([rows, moves, None if scenery == self.rest else scenery, fade, *([solids, len(self.under)] if solids else [])])
            if stop(n) and not self.busy(): break
        # (each move of a monster: drawn as at rest where it never shows anything else)
        for i in range(len(self.troop)):
            for move, run in itertools.groupby(frames, lambda f: f[1][i]):
                all_ = [d for f in run for row in f[0] for d in row if isinstance(d, Drawn) and d.who == i]; still = all(d.rest for d in all_)
                for d in all_: d.still = still or not move and d.rest
        flat = lambda row: [p for d in row for p in (([d.rest] if d.still else d.pieces) if isinstance(d, Drawn) else [d])]      # noqa: E731
        return {'frames': [[[p for row in rows for p in flat(row)], scenery, fade, *([more[0], sum(len(flat(row)) for row in rows[:more[1]])] if more else [])] for rows, _, scenery, fade, *more in frames], 'sounds': sounds}

    def answer(self, monster, sizes, stances=None, changes=()):
        """(the module's question)"""
        self.cells, self.solids, self.sizes = {}, {}, {int(n): size for n, size in sizes.items()}
        acts, forms = [], []

        def shown(form):
            if self.monster()[2] == form: return
            self.later(lambda: self.become(form)); self.e.step(0, 0); self.e.state.sounds = []

        def play(of):
            shown(of); self.still()
            for action, kind in self.actions(of):
                hit = self.hit(of, action, kind) if action == self.ATTACK else 0
                self.later(lambda: self.act(action, kind))
                got = self.record(lambda n: n >= hit)
                if hit: got['sounds'].append([hit, HIT_SOUND])
                if len(got['frames']) > 2: acts.append({'of': of, 'action': action, **got})          # (else it shows nothing: a message alone)
        for of in [monster] if stances is None else stances: play(of)
        for was, form in changes:
            shown(was); self.still(); music = self.e.state.music
            forms.append({'to': form, **self.turn(form)})
            if self.e.state.music not in (music, None): forms[-1]['music'] = self.e.state.music
        return {**self.told(), 'acts': acts, 'changes': forms}

    def answer_casts(self, casts, sizes):
        """(the module's question on the party's actions)"""
        self.cells, self.solids, self.sizes, acts, dummy = {}, {}, {int(n): size for n, size in sizes.items()}, [], self.monster()[2]; self.still()
        for action, effect, move, sound, reach, times, hard in casts:
            targets, frames, sounds = range(len(self.troop) if reach > 2 else reach), [], []
            for _ in range(times):
                hit = []
                self.later(lambda: hit.append(self.cast(action, effect, targets, hard)))

                def struck(n):
                    """Once they are hit: each one's own move in its turn, its sound (AfterMessageTask)."""
                    if hard and hit and n == hit[0] + HARD_AFTER: self.later(lambda: self.call('_ZN12SoundManager6playSeEi', HARD_SOUND))
                    first = hit[0] + HARD * hard if hit else n + 1
                    if n < first: return False
                    turn, step = divmod(n - first, MOVED)
                    if step == 0 and turn < (len(targets) if move else 1):
                        self.later(lambda: (move and self.call(self.MOVE, self.monster(targets[turn])[0], 0, move), sound and self.call('_ZN12SoundManager6playSeEi', sound)))
                    return n >= first + (MOVED * len(targets) if move else 1)
                got = self.record(struck)
                sounds += [[len(frames) + n, s] for n, s in got['sounds']]; frames += got['frames']
            acts.append({'action': action, 'effect': effect, 'frames': frames, 'sounds': sounds})
            if move and move != self.HURT:                    # (gone: there again)
                for self.actor in targets: self.later(lambda: self.become(dummy)); self.e.step(0, 0); self.e.step(0, 0)
                self.actor = 0; self.e.state.sounds = []
        return {**self.told(), 'acts': acts, 'troop': self.troop}

    def answer_fight(self, i, sizes):
        """(the module's other question)"""
        self.actor = i; got = self.answer(None, sizes, [self.troop[i][0]])
        return {**self.told(), 'acts': got['acts'], 'troop': self.troop}


class View5(View):
    """DQ V's: the same battle, its tables rows of files of its own (assets/leveldata: args::ExcelBinaryData)."""
    key, FIRST, TURN_SOUND, DOWN, DRAWN = 'dq5', 1, 400, 1, 0.99
    MONSTERS, DRAW, BECOME = '_ZN3btl18BattleMonsterDraw211m_singletonE', '_ZN3btl18BattleMonsterDraw2', ('7cleanupEi', '5setupEiib', '16setupBattleArrayEv')
    SIZE, GROUP, MONSTER = 0xcd0, 0xc90, 0x454
    CAMERA, EFFECTS, UNIT, UNITS = '_ZN3btl12BattleCamera', '_ZN3btl19BattleEffectManager', '_ZN3btl16BattleEffectUnit', (0x1730, 0x128)
    USE, AIMED, MOVE = (0xb8, 0xcc), '', '_ZN3btl13BattleMonster14startAnimationEii'
    ACTIONS, KINDS = 0xe, 0x22                               # (a monster's row: its six actions, their kinds)
    START, SPOKEN = 0x2e, 0x1e                               # (an action's row: the sound it starts with, 1 and 2 two common ones; where it has a message of its own, none)
    CRITICAL, PLACE = 367, (0x14, 0x87, 0x17, 3, 0x78)

    def table(self, name):
        """Its rows."""
        fs, file = self.e.core.fs, 'assets/leveldata/%sds_%s.dat' % (self.key, name)
        d = fs.names[file].read(file); _, count, size = struct.unpack_from('<3I', d)
        return [d[20 + size * i:20 + size * (i + 1)] for i in range(count)]

    def start(self, *what):
        self.monsters, self.rows, self.own_actions = self.table('monster'), self.table('monster_anim'), self.table('action')
        super().start(*what)

    def busy(self):
        return self.effects() or self.moves() or self.pieces()[1] != self.rest

    def effect_row(self, effect):
        c = self.e.core; param = '_ZN3%s5level11EffectParam' % self.key; u64 = lambda name: struct.unpack('<Q', c.mem(c.export(param + name), 8))[0]      # noqa: E731
        return self.call('_ZN4args15ExcelBinaryData9getRecordEiPvPKcN2ar4File10LoadSwitchE', c.export(param + '7binary_E'), super().effect_row(effect) & 0xffffffff, u64('5addr_E'), u64('9filename_E'),
                         struct.unpack('<I', c.mem(c.export(param + '11loadSwitch_E'), 4))[0])

    def critical(self, effect):
        c = self.e.core; blow, hard = self.effect_row(effect), self.effect_row(self.CRITICAL); at, kept, _, _, taken = self.PLACE; late = c.mem(blow + 6, 2)
        c.mem_w(hard + 6, late); c.mem_w(hard + at, bytes([c.mem(hard + at, 1)[0] & kept | c.mem(blow + at, 1)[0] & taken]))
        return struct.unpack('<H', late)[0]

    def begins(self, action, param):
        sound = struct.unpack_from('<H', self.own_actions[action], self.START)[0] if action else 2
        if sound in (1, 2) or sound and not struct.unpack_from('<H', self.own_actions[action], self.SPOKEN)[0]: self.call('_ZN12SoundManager6playSeEi', {1: self.MAGIC, 2: self.BLOW}.get(sound, sound))

    # (MonsterAnim: + 0 its effect's scale, + 8 its sound, + 0xa its effect's delay, + 0xe its effect, + 0x15 its animation, + 0x16 the effect's wait: in 1/60 s)
    def row(self, monster, action, kind):
        n = self.call('_ZN3btl19getMonsterAnimIndexEttt', monster, action, kind) & 0xffffffff
        return self.rows[n] if 0 < n < len(self.rows) else None

    def actions(self, monster):
        r, out, seen = self.monsters[monster], [], set()
        for a, k in ((struct.unpack_from('<H', r, self.ACTIONS + 2 * i)[0], r[self.KINDS + i]) for i in range(6)):
            m = self.row(monster, a, k)
            if m is None or (m[0x15] > LAST_ANIM and not m[0xe:0x10].strip(b'\0')) or (m[0x15], m[0xe:0x10], m[8:10]) in seen: continue
            seen.add((m[0x15], m[0xe:0x10], m[8:10])); out.append((a, k))
        return out

    def hit(self, monster, action, kind):
        r = self.row(monster, action, kind)
        return (struct.unpack_from('<H', r, 0xa)[0] + r[0x16]) // 2 if r else 0

    def act(self, action, kind):
        """(in a step) BattleActorSound::playActionStartSound, BattleMonster::startAnimation, then BattleActorEffect::setEnemyEffect's steps."""
        c = self.e.core; monster, status, number = self.monster(); a = self.own_actions[action]
        sound = struct.unpack_from('<H', a, self.START)[0]
        if sound in (1, 2) or sound and not struct.unpack_from('<H', a, self.SPOKEN)[0]: self.call('_ZN12SoundManager6playSeEi', {1: 306, 2: self.TURN_SOUND}.get(sound, sound))
        self.call(self.MOVE, monster, action, kind)
        r = self.row(number, action, kind); effect = struct.unpack_from('<H', r, 0xe)[0] if r else 0
        if not effect: return
        effects, p = c.export(self.EFFECTS + '11m_singletonE'), self.effect_row(effect); at, kept, of, by, taken = self.PLACE
        c.mem_w(p, r[0:4]); c.mem_w(p + 6, r[0xa:0xc]); c.mem_w(p + at, bytes([c.mem(p + at, 1)[0] & kept | r[of] << by & taken]))
        i = self.call(self.EFFECTS + '11setupEffectEi', effects, effect) & 0xffffffff
        if i & 0x80000000: return
        unit = effects + self.UNITS[0] + self.UNITS[1] * i
        self.call(self.UNIT + '9setTargetEPN6status15CharacterStatusEi', unit, status, r[0x15])
        self.call(self.UNIT + '11setWaitTimeEi', unit, r[0x16])


    def turn(self, form):
        """Kon the Knight without his barrier (BattleExecEvent15: an effect on him, then another monster)."""
        units = []

        def lose():
            effects = self.e.core.export(self.EFFECTS + '11m_singletonE'); monster, _, number = self.monster(); r = self.row(number, 35, 5)
            i = self.call(self.EFFECTS + '11setupEffectEi', effects, BARRIER) & 0xffffffff
            unit = effects + self.UNITS[0] + self.UNITS[1] * i; units.append(unit)
            self.call(self.UNIT + '16setSpecialTargetEii', unit, self.call('_ZN6status12MonsterParty9getCtrlIdEi', self.e.core.export('_ZN6status9g_MonsterE'), 0), r[0x15] if r else 0)
            self.call(self.UNIT + '11setWaitTimeEi', unit, struct.unpack_from('<H', r, 0xa)[0] if r else 0)
        self.later(lose)
        got = self.record(lambda n: not self.call(self.UNIT + '8isEnableEv', units[0]) & 1)
        self.later(lambda: self.become(form)); self.e.step(0, 0); self.e.state.sounds = []
        return got


class View6(View5):
    key, ATTACK = 'dq6', 70
    FORMS = {240: (274, 275, 300), 242: (275, 276, 301)}     # (assets/script/battle.bin, its commands 426: the look it changes from, to, its pictures)
    MONSTERS, DRAW, BECOME = '_ZN3btl17BattleMonsterDraw11m_singletonE', '_ZN3btl17BattleMonsterDraw', ('7cleanupEib', '5setupEiib', '16setupBattleArrayEv', 1)
    SIZE, GROUP, MONSTER, UNITS = 0xe28, 0xdf8, 0x530, (0x1308, 0x128)
    ACTIONS, KINDS, START, SPOKEN, PLACE, USE, CRITICAL = 0xc, 0x21, 0x3c, 0x28, (0x15, 0x0f, 0x18, 4, 0xf0), (0x168, 0x180), 383

    def turn(self, form):
        """Mortamor's, played by the game itself (script::CmdSetMetamorphoseAnim)."""
        c = self.e.core; manager = c.export('_ZN3btl22BattleTransformManager11m_singletonE')
        self.later(lambda: self.call('_ZN3btl22BattleTransformManager5startEiiii', manager, *self.FORMS[form][:2], form, self.FORMS[form][2]))
        return self.record(lambda n: n > 1 and self.call('_ZN3btl22BattleTransformManager5isEndEv', manager) & 1)


OF = {v.key: v for v in (View, View5, View6)}
