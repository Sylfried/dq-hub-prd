"""A battle as the game's own engine plays it, recorded frame by frame for the hub's bestiary and skills: each action of a monster or of the party is a real turn of the engine's, the only one of its
round (its animation, its effect, its camera's moves, all it does to each of those it is for, every sound), what it draws at random answered as asked (LUCK); a boss's changes of form. No battle is
fought for itself, nothing is saved, no adventure log is needed. Asked to the process of core/map_state.py:

  {view: a monster, stances: [the numbers whose actions it plays (its own by default)], changes: [[the form it changes from, the one it changes into]],
   sizes: {a texture m<n>: [its width, its height]}}
  -> {cells: [[a texture m<n>, x, y, w, h]], acts: [{of: whose it is, action, frames, sounds, said, numbers, troop: what it does with others of its kind alone: them]}], changes: [{to: the form, frames, sounds,
   musics: [[a frame, the music that begins then]]}]}
  {view: a monster, party: {kind: BLOW, SPELL or ITEM, n: a weapon (0: bare hands), an action or an item, aim: which of two groups of two of the monster, ally: for another one of the party alone, hard: a critical hit, adds: which of the
   additions drawn come (a bit each), pick: which of its outcomes, needs: DEAD, ILL: the others of the party}, sizes}
  -> {cells, acts: [{frames, sounds, said, numbers}], troop, adds: [out of how many each addition comes once], picks: how many outcomes it has}
  {view: which of its monsters, fight: a row of the encounters, sizes}: a fight of the story as its script starts it, the actions of one of the monsters met together
  -> {cells, acts, troop: [[a monster, its feet from the middle: x, y]]}

  {between: [a map, a step of the story, the switch its scene begins at], sizes}: a boss's change of form told on that map, between two battles, as its script plays it from the first one's start
  -> {cells, frames, sounds: its first form beaten, scene: {moment: the map as its second part begins (core/map_state.py), views: [[a matrix, by columns, how far what it looks at is]], shapes: [[a texture m<n>, whether it
   lies on the map, [[its corners: u, v, x, y, z] by 4, their opacity]]], frames: [[a view, black over it, [[a shape, x, y, z]]]], sounds (below 0: one that stops), musics (none: silence)}}, the steps where someone speaks left out

frames (none: nothing moves, its sounds alone): [[pieces, camera, fade, solids, how many of the pieces are drawn before them (no more than the first three without any)]]: pieces [[a cell, a, b, c, d, e, f: from the cell's pixels to the screen's, from the monster's feet, a pixel of its texture one of
the screen when the camera is at rest, its opacity]] in the order they are drawn; one of its monsters as at rest is a single one: [-1 - which of them, how much larger, its feet: x, y, its opacity] (the page draws it at the
moment of its own moves: none jumps when an action begins or ends); camera: the matrix the battle's scenery is seen with, by columns, none when it is the one at rest; fade: [r, g, b, opacity] over everything, or none.
sounds: [[a frame, a sound effect's number]].
said: what the game's message window says meanwhile: [[a frame, a message's number in the game's files, what its text is made of: [the calls of TextAPI::setMACRO*]]], [a frame] alone: the window closes (the text itself, in the
language asked: core/map_state.py `said`).
numbers: what those of each text of `said` may be: [[which of what it is made of, the least, the most]] a text. Any question on actions with quick: these alone, nothing looked at: {of, action, state, numbers} each.
solids: the effects' 3D models (tornadoes, ice): [[which of the answer's `solids`, its color, its picture's placement: scale and offset, its corners on the screen: x, y...]]; the answer's: [{w, h, picture: RGBA rows from
the top, in base64, uv: its corners in it, tri: its triangles' corners, in the order they are drawn}]."""
import base64
import functools
import itertools
import math
import re
import struct

import numpy as np
import unicorn
from unicorn.arm64_const import UC_ARM64_REG_PC as PC, UC_ARM64_REG_SP as SP

from ports.dq456 import paths as PATHS
from ports.dq456.battle.targets import LAYOUTS as TARGETS
from ports.dq456.core import engine as ENGINE
from ports.dq456.persistence import savestates
from ports.dq456.window.constants import CB_FAR, CB_FOV_NOMINAL, CB_NEAR, CB_SCENERY_SCALE, LOOK_DOWN_DEFAULT, TOWN_FAR, TOWN_FOV_DEFAULT, TOWN_NEAR
from ports.dq456.window.helpers import matrix, portrait_base_height, rot_unity
from ports.dq456.world import data as DATA
from ports.dq456.world import fbx as FBX

SCREEN = (256, 192)                                          # the DS's
RAISED = 0.04                                                # DQ IV's vertical offset of the picture, for the three games: the hub's sceneries have it (hub/gallery4.py)
PIXEL = 0.048828125                                          # a pixel of a monster's texture in the world
ROW, SCENERY = 1, b'btl_pl_d'                                # an encounters' row and a scenery that every game has (neither shows)
STARTED, LONGEST = 900, 900                                  # steps waited for at most: the battle's start; an action, a change of form
EFFECTS_AT_ONCE = 8                                          # (BattleEffectManager's units)
MONSTER_ANIM, SLOTS, LAST_ANIM = 0x24, 12, 13                # a BattleMonster's animation (0 at rest); how many of them there are; the last of a monster's own (its 14), above: none
PARAM = 'assets/param/param_monster_monster.dat'             # DQ IV: 60 bytes a row after 4: + 0x12 its six actions, + 0x28 their kinds
BARRIER = 103                                                # DQ V: the effect of Kon the Knight's barrier going
LOOP, LOOP_MOST = 60, 600                                    # a monster's moves at rest are known once so many steps showed nothing new; at most
COMMANDS, ROUND, ROUND_END = 3, 4, 5                         # the battle's tasks: the commands asked for, a round played, its end
BLOW, SPELL, ITEM = 0, 2, 3                                  # a command's kind
DEAD, ILL = 'dead', 'ill'                                    # what the others of the party are in for an action to be of some use
TEXTS = {'dq4': '_ZN7TextAPI'}                               # (whose functions make a message's text, DQ V's and VI's: ardq::TextAPI)
MACRO = 0x14                                                 # what every setMACRO* goes on with, after its own first instructions: (slot, form, kind, value, letter, more)
MEMBER = 0x5000000                                           # (a macro's kind: the name of one of the party)
WEAK = 250                                                   # (of 1000 HP)
ACTORS_AT_MOST, AFTER, LOOK, AGAIN, DRAWN_MOST = 16, 8, 30, 20, 3000   # (the steps kept after the last move, the last sound of a turn, one that left another monster there; how many times the same draw is given the same answer; how many are answered in a turn)
INFO, MEMBERS = '_ZN6status14HaveStatusInfo', ('_ZNK6status11PartyStatus8getCountEv', '_ZN6status11PartyStatus8getCountEv')
RAND = '_ZN3dss4randEi', '_ZN2ar4randEi'                     # (how the engines draw: a number under the one given)
# What is drawn, by the function that asks: whom an action is for; a critical hit, what a thing worn adds (0: it comes); whether one comes back to life (0: yes);
# which of its outcomes an action has; what would make it fail (0: it does)
LUCK = {k: re.compile(v) for k, v in {
    'aim': r'personalCheck|TargetOne|TargetNone|PersonalTarget|secondCheckTarget|randomTarget|RandomForAlive', 'hard': r'Kaishin(?!AttackEffect)',
    'adds': r'ItemForceE|checkItemOther|ImmediateItem|isAddActionType0', 'works': r'actionTypeRebirth',
    'picks': r'[Pp]arupunte|setupTarot',
    'fails': r'Jouk|Manusa|MissA|Mahokanta|ReleaseConfusion|isCurse|PowerSave|isMultiAction|isJob|ActorChangeAction|getMosyasAction|execBefore'}.items()}
NUMBERS = re.compile(r'getEffectValueTo|getUsuallyAttackEffectValue')      # what decides a number the game says: one of its action's, a blow's share
PLACED = re.compile(r'checkSENTOUTOKUGI_\w+_(117|118|119|120|121)E')      # DQ VI: the actions some places alone allow


def camera(state):
    """(the matrix a battle is seen with on a 4:3 screen, its scenery's, the turn of what faces it)."""
    return seen_from(tuple(state.cam_rot), tuple(state.cam_pos), state.cam_fov)


@functools.lru_cache(maxsize=2)                              # (most often where it was on the frame before)
def seen_from(cam_rot, cam_pos, cam_fov):
    turn = rot_unity(*ENGINE.battle_camera_euler(cam_rot))
    place, ahead, up = np.array(cam_pos, float), turn @ (0.0, 0.0, 1.0), turn @ (0.0, 1.0, 0.0)
    side = np.cross(up, ahead); side /= np.linalg.norm(side); up = np.cross(ahead, side)
    aspect = SCREEN[0] / SCREEN[1]; high = math.tan(math.radians((cam_fov or CB_FOV_NOMINAL) * 4 / 3) / 2) / aspect
    m = np.zeros((4, 4))
    m[0, :3], m[0, 3] = side / (high * aspect), -place @ side / (high * aspect)
    m[1, :3], m[1, 3] = up / high + RAISED * ahead, -place @ up / high - RAISED * (place @ ahead)
    m[2, :3], m[2, 3] = ahead * (CB_FAR + CB_NEAR) / (CB_FAR - CB_NEAR), -place @ ahead * (CB_FAR + CB_NEAR) / (CB_FAR - CB_NEAR) - 2 * CB_FAR * CB_NEAR / (CB_FAR - CB_NEAR)
    m[3, :3], m[3, 3] = ahead, -place @ ahead
    return m, m @ np.diag([CB_SCENERY_SCALE] * 3 + [1.0]), turn @ rot_unity(0.0, 180.0, 0.0)


def town_view(state):
    """What a map is seen with on a 4:3 screen, as the port's window does (window/camera.py _town_camera): its matrix by columns, then how far what it looks at is."""
    place, target = (np.array(v, float) for v in (ENGINE.scene_camera_position(state), state.cam_target)); d = target - np.array(state.cam_pos, float)
    yaw, pitch = math.atan2(d[0], d[2]), math.asin(-d[1] / np.linalg.norm(d)) - math.radians(state.cam_down if state.cam_down is not None else LOOK_DOWN_DEFAULT)
    ahead = np.array([math.sin(yaw) * math.cos(pitch), -math.sin(pitch), math.cos(yaw) * math.cos(pitch)]); aspect = SCREEN[0] / SCREEN[1]
    high = math.tan(math.radians((state.cam_fov if state.cam_fov is not None else TOWN_FOV_DEFAULT) * 4 / 3) / 2) * portrait_base_height(aspect)
    m = matrix(place, place + ahead * 10, math.degrees(2 * math.atan(high)), aspect, n=state.cam_near or TOWN_NEAR, f=state.cam_far or TOWN_FAR)[0]; m[1] += (state.cam_yoff or 0.0) * m[3]
    return (*(round(float(x), 5) for x in m.T.ravel()), round(float((target - place) @ ahead), 3))


class Drawn:
    """One of a battle's monsters on a frame: which, as at rest (or none), its pieces (pieces(): read only if it is not drawn so)."""
    def __init__(self, who, rest, pieces): self.who, self.rest, self.pieces, self.still = who, rest, pieces, False


class View:
    """The engine's battle against one monster, or a fight of the story (DQ IV; DQ V and VI: View5, View6)."""
    key, FIRST, ATTACK = 'dq4', 0, 71                        # (the first monster; the number of an attack)
    MONSTERS, DRAW = '_ZN18BattleMonsterDraw211m_singletonE', '_ZN18BattleMonsterDraw2'      # (BattleMonsterDraw2: its BattleMonsters)
    BECOME = '7cleanupEi', '5setupEii', '5setupEv'
    SIZE, GROUP, MONSTER = 0xa90, 0xa68, 0x444               # (one's size, its group in it; the monster in a CharacterStatus)
    DOWN, DRAWN = -1, 1.0                                    # (a texture's rows, from its v; how big a monster's pieces are drawn, those the game does not make larger or smaller)
    CAMERA, EFFECTS, UNIT, UNITS = '_ZN12BattleCamera', '_ZN19BattleEffectManager', '_ZN16BattleEffectUnit', (0x1848, 0x130)      # (BattleEffectManager's units, one's size)
    ACTORS, TASKS, FIRST_STRIKE = ('_ZN19BattleActorManager2', False), ('g_PartTaskManager', '_ZN15PartTaskManager'), '14setFirstAttackE11FirstAttack'      # (who acts in a round: found by a function or not; the battle's tasks)
    ACTOR, PLAYS, STEP = '_ZN12BattleActor2', '7executeEv', 200                   # (one of them; a step of the story whose party has four in front, more in the wagon)
    CHOOSE, SELECT, CHOICE = '_ZN6status16HaveBattleStatus', '25setActionSelectForMonsterENS0_9CallStartE', (0x440, 0x4c)      # (a monster's choice, in its CharacterStatus; which of its six actions)
    ONLY, NAMED = {9: 8}, (0x58, 0x444)                      # (an item for one of the party alone: the silver tarot, Meena's; where who a member is stands)
    CHANGING = {212: 286, 213: 287, 214: 288}                # (the forms a monster takes by itself: the action that does it)
    TOLD, STATUS, SHORT = (0x49c, 0x4a0, 0x4a4), 0x10, 't'  # (a member's command: its kind, its action or its item, the group, then the member it is for; its HaveStatusInfo; how its HP are given)
    WORKS = '_ZN6status13ActionDefence4execE17ActionDefenceKind17ActionDefenceType'      # (how much of an action goes through what its target resists, out of 1000)
    BARE = 'h'                                               # (how its resilience is given)
    BAG, WORN = 0x78, 0x160                                  # (its items, in its HaveStatusInfo; its HaveEquipment)
    UNDER, ILLS = (0x1a8, 'NS0_6StatusEb'), (22, 10, 9)       # (what it is under: its StatusChange; poisoned, asleep, paralysed)

    def __init__(self, engine, catalog):
        self.e, self.catalog, self.sizes = engine, catalog, {}          # sizes: {a texture: [its width, its height]}
        self.first, self.fight, self.actor = self.FIRST, None, 0          # (the monster alone in it; the fight's row, none: one monster alone; the monster that acts)
        self.models, self.solids = {}, {}; engine.fbx_clips = lambda no: {k: {'dur': c['dur'], 'wrap': c['wrap']} for k, c in (self.model(no).clips if self.model(no) else {}).items()}      # (the effects' 3D models; the engine is told when one is over)
        self.cells = {}; self.feet, self.scale, self.rest = np.zeros(2), 1.0, None      # (the screen's place of its feet, a pixel of its texture there, its scenery's camera: at rest)
        self.said, self.macros, self.n = [], [], 0           # (the messages of what is recorded; what the next one is made of; the frame recorded)
        self.loops, self.who, self.over, self.kept = {}, {}, False, None                         # (what each monster shows at rest: {its number: {a mesh: its opacity}}; the monsters by the mesh each has; whether the turn played is over; the battle each is played from)
        self.now = self.target = None                        # (its monsters on the frame recorded: monster(), asked once; the one an action on one of them is for, its status)
        self.quick, self.end = False, None                   # (what is played is not looked at; what decides its numbers, out of how many: None, as it comes)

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
        c.mem_w(c.export('_ZN6status8g_OptionE') + 5, b'\0')  # (OptionStatus.battleSpeed: a message waits as little as it can, as at the port's normal speed)
        self.call(self.catalog.SET_EVENT_FLAG, self.STEP); self.call(self.catalog.SET_EVENT_PARTY, self.STEP)
        stage, name = c.export(self.catalog.BATTLE_MAP[self.key][0]), c.scratch('battle map', 32)
        c.mem_w(name, SCENERY + b'\0'); self.call(self.catalog.BATTLE_MAP[self.key][1 if row is None else 2], stage, name)
        if self.key == 'dq4': c.mem_w(stage, b'\0')          # (StageStatus: its place's kind, out of a dungeon)
        single, event, brew = self.catalog.ENCOUNT[self.key]
        if row is None: e.force_next = groups or first
        self.later(lambda: self.call(brew if row is None else event, self.call(single), ROW if row is None else row)); self.begins(STARTED)

    def begins(self, most):
        """A battle on its way: until its first commands are asked for, then where it is seen from."""
        e = self.e; c = e.core
        for n in range(most):
            k = ENGINE.A if e.msg_visible and n % 8 == 0 else 0
            e.step(k, k)
            if e.state.part == ENGINE.PART_BATTLE and not e.msg_visible and e.active_menu() is not None: break
        else: raise ValueError('battle')
        still = 0
        while still < 5: was = e.state.cam_pos; e.step(0, 0); still = still + 1 if e.state.cam_pos == was else 0      # (DQ VI: its camera still coming nearer)
        e.state.sounds = []

        m, scenery, facing = camera(e.state); feet = np.array(next(e.state.meshes[k]['pos'] for k in sorted(e.state.meshes_seen & set(e.state.meshes))), float); feet[0] = 0.0
        at = lambda p: (lambda v: np.array([(v[0] / v[3] * 0.5 + 0.5) * SCREEN[0], (0.5 - v[1] / v[3] * 0.5) * SCREEN[1]]))(m @ np.array([*p, 1.0]))      # noqa: E731
        self.feet = at(feet); self.scale = float(np.linalg.norm(at(feet + facing @ (PIXEL, 0, 0)) - self.feet)) * self.DRAWN; self.rest = self.seen()
        party = c.export('_ZN6status9g_MonsterE'); self.troop = [None] * (self.call('_ZN6status12MonsterParty8getCountEv', party) & 0xff)
        for k, i in self.slots().items(): self.troop[i] = [self.monster(i)[2], *(round(float(v)) for v in (at(np.array(e.state.meshes[k]['pos'], float)) - self.feet) / self.scale)]

    def slots(self):
        """{a mesh: which of its monsters has it}."""
        party = self.e.core.export('_ZN6status9g_MonsterE')
        return {self.call('_ZN6status12MonsterParty9getCtrlIdEi', party, i) & 0xffffffff: i for i in range(len(self.troop))}

    def still(self):
        """Its monsters' moves at rest seen once: told afterwards by where each one is (pieces)."""
        slots = self.who = self.slots()
        if self.quick: return
        new = {i: self.monster(i)[2] for i in slots.values() if self.monster(i)[2] not in self.loops}; last = 0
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

    # --- a turn, played by the engine itself: what one of the party or of the monsters does, the others waiting ---
    def ready(self):
        """Its battle as it is at the start of a turn, kept: each turn is played from there. Both sides healthy enough for none to fall by chance."""
        export = self.e.core.export; self.ours = self.luck = self.at = self.choice = None; self.drawn, self.actor = [], self.actor or 0
        party = export('_ZN6status7g_PartyE'); member = '_ZN6status11PartyStatus15getPlayerStatusEi'; manager, called = self.ACTORS
        self.members = [self.call(member, party, i) for i in range(self.call(next(n for n in MEMBERS if export(n)), party) & 0xff)]; troop = [self.monster(i)[1] for i in range(len(self.troop))]
        for who, hp in (*((m, 999) for m in self.members), *((m, 1000) for m in troop)): self.healthy(who, hp)
        for m in self.members: self.holds(m, 0); self.call(INFO + '13setProtectionE' + self.BARE, m + self.STATUS, 0)      # (an enemy's weakest blow is felt)
        self.there = {*self.members, *troop}; self.manager = self.call(manager + '12getSingletonEv') if called else export(manager + '11m_singletonE')
        self.actor_at = self.call(manager + '14getBattleActorEi', self.manager, 0); self.actor_size = self.call(manager + '14getBattleActorEi', self.manager, 1) - self.actor_at
        self.watch(); self.plain = (self.record(lambda n: True)['frames'] or [None])[-1]; self.kept = savestates.snapshot(self.e)

    def watch(self):
        """The engine's choices, those of the turns played here answered (once an engine: its view of the moment)."""
        e = self.e; c = e.core; watched, e.viewer = hasattr(e, 'viewer'), self
        if watched: return
        get, put, X, export, manager = c.uc.reg_read, c.uc.reg_write, c.XREG, c.export, self.ACTORS[0]
        u64 = lambda at: struct.unpack('<Q', c.mem(at, 8))[0]       # noqa: E731

        def leave(value): put(X[0], value); put(PC, get(X[30]))

        def others(v):                                       # (another one's turn, but one's it has called: its own is over; the other does nothing)
            if v.ours is not None and (v.over or u64(get(X[0]) + 0x10) in v.there - {v.ours}): v.over = True; leave(0)

        def begins(v):                                       # (an enemy that acts twice: once)
            if v.ours is not None and v.ours == u64(get(X[0]) + 0x10) and v.choice is not None: v.over, v.began = v.began, True
            others(v)

        def first(v):                                        # (the one who acts in the place of the first)
            i = get(X[1]) & 0xffffffff
            if v.ours is None: return
            if v.at is None: v.at = next((k for k in range(ACTORS_AT_MOST) if u64(v.actor_at + v.actor_size * k + 0x10) == v.ours), 0)
            if i in (0, v.at): put(X[1], v.at - i)

        def chosen(v):                                       # (a monster: the action asked among its six)
            at = get(X[0])
            if v.choice is None or at != v.ours + v.CHOICE[0]: return
            v.asked += 1
            if v.asked > 4 * AGAIN: v.choice = None; return      # (one it may not do: what it does instead)
            c.mem_w(at + v.CHOICE[1], struct.pack('<i', v.choice)); put(PC, export(v.CHOOSE + '24setActionIndexForMonsterEv'))

        def draws(v):
            if v.luck is None: return
            where, n = c.where(get(X[30])), get(X[0]) & 0xffffffff
            if v.end and NUMBERS.search(where): leave(v.end(n)); return
            rule = next((r for r, what in LUCK.items() if what.search(where)), None); v.drawn.append((rule, where, n))
            again = v.drawn[-AGAIN:]; got = None if len(again) == AGAIN and len(set(again)) == 1 or len(v.drawn) > DRAWN_MOST or v.asked > AGAIN else v.luck(rule, n)      # (drawn until it suits: as it comes)
            if got is not None: leave(min(max(got, 0), max(n - 1, 0)))

        def works(v):                                        # (nobody resists: all of it goes through)
            if v.luck is not None: leave(1000)

        def can(v):                                          # (the place lends itself to it)
            if v.luck is not None: leave(1)

        (f, at, _, stack, reg), blow = TARGETS[self.key]['draw'], TARGETS[self.key]['blow']; kept = export(blow['kept'])

        def given(v):                                        # (a blow goes to the one it is asked on too)
            if v.target is not None: c.mem_w(kept, struct.pack('<Q', v.target))

        def aimed(v):                                        # (the one of its group it is asked on, where the engine draws it: battle/targets.py)
            if v.target is None: return
            if stack is None: put(X[0], v.target); return
            possible = struct.unpack('<18Q', c.mem(get(SP) + stack, 144))
            if v.target in possible: put(X[reg], possible.index(v.target))
        for fn, where in ((aimed, export(f) + at), (given, export(blow['at'][0]) + blow['at'][1])): c.uc.hook_add(unicorn.UC_HOOK_CODE, lambda uc, a, size, user, fn=fn: fn(e.viewer), None, where, where)

        number = lambda i: struct.unpack('<i', struct.pack('<I', get(X[i]) & 0xffffffff))[0]      # noqa: E731
        def says(v): v.said.append([v.n, number(0), [list(m) for m in v.macros]])
        def closes(v):
            if v.said and len(v.said[-1]) > 1: v.said.append([v.n])
        text = TEXTS.get(self.key, '_ZN4ardq7TextAPI'); made = export(text + '9setMACRO0Eiiiii') + MACRO
        for at, fn in ((made, lambda v: v.macros.append([number(i) for i in range(6)])), (export(text + '10resetMacroEv'), lambda v: v.macros.clear()), (export('_Z9ui_MsgAddib'), says), (export('_Z11ui_MsgClosev'), closes)):
            c.uc.hook_add(unicorn.UC_HOOK_CODE, lambda uc, a, size, user, fn=fn: fn(e.viewer), None, at, at)
        for name, fn in (*((n, can) for n in c.elf.exports if PLACED.search(n)), (self.WORKS, works), (self.ACTOR + '5setupEv', begins), (self.ACTOR + self.PLAYS, others), (manager + '14getBattleActorEi', first),
                         (self.CHOOSE + self.SELECT, chosen), (next(n for n in RAND if export(n)), draws)):
            c.uc.hook_add(unicorn.UC_HOOK_CODE, lambda uc, at, size, user, fn=fn: fn(e.viewer), None, export(name), export(name))
        e._flush_tb('the turns shown')

    def healthy(self, who, hp, mp=999):
        for name, value in (('8setHpMaxE', hp), ('5setHpE', hp), ('8setMpMaxE', mp), ('5setMpE', mp)): self.call(INFO + name + self.SHORT, who + self.STATUS, value)

    def command(self, who, kind, param, group=0, ally=-1):
        """What a member is told to do (BLOW; SPELL: an action's number; ITEM: which of its items), to a group or to one of its own."""
        for off, value in zip((*self.TOLD, self.TOLD[-1] + 4), (kind, param, group, ally)): self.e.core.mem_w(who + off, struct.pack('<i', value))

    def holds(self, who, item):
        """A member with this item alone, worn or held if it can be (0: bare hands)."""
        bag, worn, own = who + self.STATUS + self.BAG, who + self.WORN, '_ZN6status13HaveEquipment'; self.call('_ZN6status12BaseHaveItem5clearEv', bag); self.call(own + '5clearEv', worn)
        if item: self.call('_ZN6status12BaseHaveItem3addEi', bag, item)
        if self.key == 'dq4': item and self.call(own + '12setEquipmentEi', worn, item); return
        if item: self.call('_ZN6status12BaseHaveItem12setEquipmentEi', bag, 0)
        self.call(own + '10calcEffectEv', worn)

    def play(self, who, begin, luck=None, until=None):
        """One's turn, recorded from the battle kept (begin(): the command given, what comes before; luck(its rule: LUCK, how many it is among): what is drawn, None: as it comes); until(): what it waits for
        after it, the messages passed."""
        savestates.apply(self.e, self.kept); self.e.state.sounds = []; (manager, _), (at, tasks) = self.ACTORS, self.TASKS; at = self.e.core.export(at)
        self.drawn, self.choice, self.at, self.over, self.began, self.asked = [], None, None, False, False, 0; begin(); self.ours, self.luck = who, luck or (lambda *_: None)
        self.call(manager + self.FIRST_STRIKE, self.manager, 1 if who in self.members else 2)
        number = self.monster()[2]; self.later(lambda: self.call(tasks + '11setNextTaskEi', at, ROUND)); begun, ended = [], []

        def over(n):
            now = self.call(tasks + '14getCurrentTaskEv', at) & 0xffffffff
            if now == ROUND: begun.append(n)
            if self.over and now == ROUND: self.later(lambda: self.call(tasks + '11setNextTaskEi', at, COMMANDS if until is None else ROUND_END)); self.ours = None if until else self.ours      # (what its effect still shows goes on)
            if not begun or (not until() if until else now == ROUND): return False
            ended.append(n)
            return n >= ended[0] + (LOOK if self.monster()[2] != number else 0)      # (another monster now: some time to see it)
        try: got = self.record(over, until is not None)
        finally: self.ours = self.luck = None
        frames = got['frames']; moved = [n for n, f in enumerate(frames) if f != self.plain]; heard = [n for n, _ in got['sounds']]; said = self.said
        frames = frames[:max(moved + heard + [n + 1 - AFTER for n, *_ in said], default=-1) + AFTER] if moved else []; return {'frames': frames, 'sounds': got['sounds'], 'said': said}      # (nothing seen: its sounds and its words alone)

    def numbers(self, who, begin, luck):
        """What the numbers a turn says may be (the module's `numbers`): played again, not looked at, what decides them drawn at its most, then at its least (or near: a blow that does nothing says something else)."""
        texts, looked = lambda: [x for x in self.play(who, begin, luck)['said'] if len(x) > 1], self.quick
        try:
            self.quick = True; self.end = lambda n: n - 1; most = texts()
            for self.end in (lambda n: 0, lambda n: min(1, n - 1), lambda n: n // 4, lambda n: n // 2):
                least = texts()
                if [x[1] for x in least] == [x[1] for x in most]: break
            else: return []
        finally: self.quick, self.end = looked, None
        return [[[i, *sorted((a[3], b[3]))] for i, (a, b) in enumerate(zip(x[2], y[2])) if a[:3] == b[:3] and a[3] != b[3]] for x, y in zip(least, most)]

    def six(self, monster):
        """[(an action, its kind)]: what it chooses from."""
        data = self.e.core.fs.names[PARAM].read(PARAM)[4 + 60 * monster:64 + 60 * monster]
        return [(struct.unpack_from('<H', data, 0x12 + 2 * i)[0], data[0x28 + i]) for i in range(6)]

    def drawn_for(self, aim=0, hard=False, adds=0, pick=None):
        """What is drawn (play's luck): the action works, on the one `aim` of those it may be for, a critical hit or none, the additions of the bits of `adds`, the outcome `pick`."""
        given = {'aim': lambda n: aim, 'hard': lambda n: 0 if hard else n, 'works': lambda n: 0, 'fails': lambda n: n, 'adds': lambda n: 0 if adds >> sum(r == 'adds' for r, *_ in self.drawn) - 1 & 1 else n,
                 'picks': lambda n: pick if sum(r == 'picks' for r, *_ in self.drawn) == 1 else None}
        return lambda rule, n: given[rule](n) if rule in given else None

    def asleep(self, who):
        """Whether it begins its battle asleep (DQ IV's Estark, a monster that dozes)."""
        name = '8isEnableE' + self.UNDER[1][:-1]; name = next(n for n in ('_ZNK6status12StatusChange' + name, '_ZN6status12StatusChange' + name) if self.e.core.export(n))
        return bool(self.call(name, who + self.UNDER[0], self.ILLS[1]) & 1)

    def monsters_turns(self, monster, those=None):
        """Each of its actions that shows something, on its turn (those: these alone); refused: those it may not do as it is there. One that begins asleep: its turn as it sleeps, the one it wakes up at, then its actions awake."""
        acts, seen = [], set(); who = self.monster()[1]; sleeps = self.asleep(who)
        under = lambda what, *args: self.call('_ZN6status12StatusChange' + what, who + self.UNDER[0], self.ILLS[1], *args)      # noqa: E731
        def turns(n): self.choice = 0; under('7setTurnE' + self.UNDER[1][:-1] + ('c' if self.key == 'dq4' else 'h'), n)
        for state, begins in (('asleep', lambda: turns(99)), ('wakes', lambda: turns(1))) if sleeps and those is None else ():
            got = self.play(who, begins, self.drawn_for())
            if got['said']: acts.append({'of': monster, 'action': 0, 'state': state, **got, 'numbers': []})
        for i, (action, kind) in enumerate(self.six(monster)):
            if (action, kind) in seen or those is not None and action not in those: continue
            seen.add((action, kind))
            for hp, guard, dead in (WEAK, 0, False), (1000, 0, False), (1000, 200, False), *([(1000, 0, True)] if len(self.troop) > 1 else []):      # (some of what it does asks for one of them to be weak, or
                def begin():                                                                                                                    # none, for the party to have something to lose, for one fallen)
                    self.choice = i
                    if sleeps: under('7releaseE' + self.UNDER[1][:-1])
                    for m in self.members if guard else (): self.call(INFO + '13setProtectionE' + self.BARE, m + self.STATUS, guard)
                    for k in range(len(self.troop)): self.call(INFO + '5setHpE' + self.SHORT, self.monster(k)[1] + self.STATUS, hp)
                    if dead: self.call(INFO + '8setDeathEv', self.monster(len(self.troop) - 1)[1] + self.STATUS)
                got = self.play(who, begin, self.drawn_for())
                if self.choice is not None: break
            if self.choice is None: self.refused.append(action)
            elif got['frames'] or len(got['sounds']) > 1 or got['said']: acts.append({'of': monster, 'action': action, **got, 'numbers': self.numbers(who, begin, self.drawn_for()) if got['said'] else []})
        return acts

    def answer_party(self, kind, n, sizes, aim=0, ally=False, hard=False, adds=0, pick=None, needs=None):
        """(the module's question on the party)"""
        self.cells, self.solids, self.sizes = {}, {}, {int(k): size for k, size in sizes.items()}; who, best = self.members[0], None; self.target = None if ally else self.monster(aim)[1]
        for need in self.ILLS if needs == ILL else (needs,):
            def begin(need=need):
                self.before(need); self.holds(who, 0 if kind == SPELL else n)
                for at in self.NAMED if kind == ITEM and n in self.ONLY else (): self.e.core.mem_w(who + at, struct.pack('<H', self.ONLY[n]))
                self.command(who, kind, n if kind == SPELL else 0, aim // 2, 1 if ally else -1)
            got = self.play(who, begin, self.drawn_for(aim % 2, hard, adds, pick)); drawn = lambda what: [k for rule, _, k in self.drawn if rule == what]      # noqa: E731
            if best is None or len(got['sounds']) > len(best[0]['sounds']): best = got, drawn('adds'), next(iter(drawn('picks')), 0), begin
        got = {**best[0], 'numbers': self.numbers(who, best[3], self.drawn_for(aim % 2, hard, adds, pick)) if best[0]['said'] else []}
        self.target = None
        return {**self.told(), 'acts': [got], 'troop': self.troop, 'adds': best[1], 'picks': best[2]}

    def before(self, needs):
        """What an action of the party's needs to be of some use: its members hurt, fallen, or under what it cures."""
        others = self.members[1:]
        for m in self.members: self.call(INFO + '5setHpE' + self.SHORT, m + self.STATUS, 300)
        for m in others if needs == DEAD else (): self.call(INFO + '8setDeathEv', m + self.STATUS)
        for m in others if needs and needs != DEAD else (): self.call('_ZN6status12StatusChange5setupE' + self.UNDER[1], m + self.UNDER[0], needs, 0)

    def turn(self, form):
        """The change into `form`, recorded: one of its own actions, else the one before beaten, then what the engine makes of it (DQ IV: BattleExecEvent02)."""
        self.ready()
        if form in self.CHANGING: return {k: v for k, v in self.monsters_turns(self.monster()[2], {self.CHANGING[form]})[0].items() if k in ('frames', 'sounds')}
        return self.short(self.play(self.members[0], self.beaten, self.drawn_for(), lambda: self.monster()[2] == form))

    def leaves(self, begin, sizes):
        """A boss beaten in the battle that `begin` leads to, until the game goes back to the map: recorded."""
        self.sizes = {int(k): size for k, size in sizes.items()}; self.first = None; self.later(begin); self.begins(4 * STARTED); self.still(); self.ready()
        return {**self.short(self.play(self.members[0], self.beaten, self.drawn_for(), lambda: self.e.state.part != ENGINE.PART_BATTLE)), **self.told()}

    def beaten(self):
        """The command of a blow that fells it."""
        it = self.monster()[1]; self.healthy(it, 1); self.call(INFO + '10setDefenceE' + self.SHORT, it + self.STATUS, 0); self.command(self.members[0], BLOW, 0)

    def short(self, got):
        """Without the steps nothing happens at while a message waits."""
        heard = dict.fromkeys(n for n, _ in got['sounds']); kept, still = [], 0
        for n, f in enumerate(got['frames']):
            still = still + 1 if f == self.plain and n not in heard else 0
            if still <= AFTER: kept.append(n)
        rank = {n: i for i, n in enumerate(kept)}
        return {'frames': [got['frames'][n] for n in kept], 'sounds': [[rank[n], s] for n, s in got['sounds'] if n in rank]}

    # --- what shows ---
    def seen(self):
        """What the scenery is seen with."""
        return [round(x, 4) for x in camera(self.e.state)[1].T.ravel().tolist()]

    def pieces(self):
        s = self.e.state; m, _, facing = camera(s); ahead, drawn = facing @ (0, 0, -1), []
        for slot, mesh in s.meshes.items():
            texture, look = s.models.get(slot), s.mesh_state.get(slot) or {'shader': 1, 'visible': True, 'col': (1.0, 1.0, 1.0), 'off': (0.0, 0.0)}
            if slot not in s.meshes_seen or texture is None or not look['visible'] or len(mesh['v']) < 4: continue
            v = np.array(mesh['v'], np.float64); rest, v = self.at_rest(slot, mesh, v, m, facing), v[:len(v) // 4 * 4]; world = v[:, 2:5] @ facing.T + np.array(mesh['pos'], float)
            depth = float(((world.min(0) + world.max(0)) / 2 - np.array(s.cam_pos)) @ ahead); cut = functools.partial(self.cut, texture, v, look['off'], list(mesh.get('col') or [255]), world, m)
            drawn.append(({0: 2100, 1: 2150, 2: 2200, 3: 3850}.get(look['shader'], 2150), round(-depth, 3), self.who.get(slot, slot), [Drawn(self.who[slot], rest, cut)] if slot in self.who else cut()))      # (those as far: always in the same order)
        self.under = [len(row) for queue, *_, row in drawn if queue < 3850]      # (those drawn before the 3D models of the effects: how many meshes)
        return [row for *_, row in sorted(drawn, key=lambda x: x[:3])]

    def cut(self, texture, v, off, shown, world, m):
        """The pieces of a mesh: its points v, where they are in the world, the matrix it is seen with."""
        w, h = SCREEN; tw, th = self.sizes.get(texture, (256, 256)); q = np.c_[world, np.ones(len(world))] @ m.T
        px = ((np.c_[(q[:, 0] / q[:, 3] * 0.5 + 0.5) * w, (0.5 - q[:, 1] / q[:, 3] * 0.5) * h] - self.feet) / self.scale).reshape(-1, 4, 2)
        uv = np.c_[(v[:, 0] + off[0]) * tw, (v[:, 1] + off[1]) * th * self.DOWN].reshape(-1, 4, 2)
        if self.DOWN > 0: uv -= np.floor(uv.min(1) / (tw, th) + 1e-6)[:, None] * (tw, th)          # (its texture again and again)
        first, last = np.round(uv.min(1)).astype(int), np.round(uv.max(1)).astype(int)
        uv = np.where(uv < ((first + last) / 2)[:, None], first[:, None] - 0.5, last[:, None] + 0.5)          # (the engine draws half a pixel more on each side)
        a, b = uv[:, 1] - uv[:, 0], uv[:, 2] - uv[:, 0]; c, d = px[:, 1] - px[:, 0], px[:, 2] - px[:, 0]; flat = a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]
        some = (last > first).all(1) & (np.abs(flat) > 1e-6); area = np.where(some, flat, 1)[:, None]
        across, down = (c * b[:, 1:] - d * a[:, 1:]) / area, (d * a[:, :1] - c * b[:, :1]) / area          # (the cell's pixels to the screen's: a pixel to the right, one down)
        start = px[:, 0] + (first[:, :1] - uv[:, 0, :1]) * across + (first[:, 1:] - uv[:, 0, 1:]) * down; row = []
        for i in np.nonzero(some)[0]:
            alpha = int(shown[min(i, len(shown) - 1)])
            if alpha < 1: continue
            cell = self.cells.setdefault((texture, *first[i].tolist(), *(last[i] - first[i]).tolist()), len(self.cells))
            row.append([cell, *(round(x) if abs(x - round(x)) < 0.004 else round(x, 3) for x in (*across[i].tolist(), *down[i].tolist())), *(round(x, 1) for x in start[i].tolist()), alpha])
        return row

    def at_rest(self, slot, mesh, v, m, facing):
        """One of its monsters (v: its mesh's points) as at rest (the module's single piece), or none."""
        i = self.who.get(slot); bright = i is not None and self.loops.get((self.now[i] if self.now else self.monster(i))[2], {}).get(np.round(v, 4).tobytes())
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

    def record(self, stop, pass_=False):
        """The frames of what was just asked, until `stop`(how many) and nothing plays any more; pass_: the messages that wait for the player passed."""
        e, frames, sounds = self.e, [], []; self.who = self.slots(); self.said = []
        for n in range(LONGEST * (1 + pass_)):
            k = ENGINE.A if pass_ and e.msg_visible and n % 10 == 0 else 0; self.n = n
            e.step(k, k)
            sounds += [[n, v] for t, v in e.state.sounds if t == 35 and v > 0 and 'assets/sound/SE%04d.akb' % v in e.core.fs.names]; e.state.sounds = []      # (one the game asks for and has not: silent)
            if self.quick:                                   # (all is said as its turn ends)
                if stop(n) or self.over: break
                continue
            self.now = [self.monster(i) for i in range(len(self.troop))]; rows, scenery = self.pieces(), self.seen(); moves = [struct.unpack('<i', self.e.core.mem(m + MONSTER_ANIM, 4))[0] if m else 0 for m, *_ in self.now]
            fade = next(([round(float(x), 3) for x in f['col']] + [round(float(f['a']), 3)] for f in (e.state.fade, e.state.background_fade) if f['a'] > 0.004), None)
            solids = self.effect_models()
            frames.append([rows, moves, None if scenery == self.rest else scenery, fade, *([solids, len(self.under)] if solids else [])])
            if stop(n) and not self.busy(): break
        self.now = None
        # (each move of a monster: drawn as at rest where it never shows anything else)
        for i in range(len(self.troop)):
            for move, run in itertools.groupby(frames, lambda f: f[1][i]):
                all_ = [d for f in run for row in f[0] for d in row if isinstance(d, Drawn) and d.who == i]; still = all(d.rest for d in all_)
                for d in all_: d.still = still or not move and d.rest
        flat = lambda row: [p for d in row for p in (([d.rest] if d.still else d.pieces()) if isinstance(d, Drawn) else [d])]      # noqa: E731
        return {'frames': [[[p for row in rows for p in flat(row)], scenery, fade, *([more[0], sum(len(flat(row)) for row in rows[:more[1]])] if more else [])] for rows, _, scenery, fade, *more in frames], 'sounds': sounds}

    def answer(self, monster, sizes, stances=None, changes=(), those=None, after=None):
        """(the module's question; those: these actions alone, told after what the view `after` told)"""
        self.cells, self.solids, self.sizes = {}, {}, {int(n): size for n, size in sizes.items()}
        if after: self.cells, self.solids, self.models = after.cells, after.solids, after.models
        acts, forms, self.refused = [], [], []

        def shown(form):
            if self.monster()[2] == form: return
            self.later(lambda: self.become(form)); self.e.step(0, 0); self.e.state.sounds = []
        for of in [monster] if stances is None else stances:
            if self.kept: savestates.apply(self.e, self.kept)
            shown(of); self.still(); self.ready(); acts += self.monsters_turns(of, those)
        for was, form in changes:
            if self.kept: savestates.apply(self.e, self.kept)
            shown(was); self.still(); forms.append({'to': form, **self.turn(form)})
        return {**self.told(), 'acts': acts, 'changes': forms}

    def answer_fight(self, i, sizes):
        """(the module's other question)"""
        self.actor = i; got = self.answer(None, sizes, [self.troop[i][0]])
        return {**self.told(), 'acts': got['acts'], 'troop': self.troop}


class View5(View):
    """DQ V's: the same battle, its tables rows of files of its own (assets/leveldata: args::ExcelBinaryData)."""
    key, FIRST, DOWN, DRAWN = 'dq5', 1, 1, 0.99
    MONSTERS, DRAW, BECOME = '_ZN3btl18BattleMonsterDraw211m_singletonE', '_ZN3btl18BattleMonsterDraw2', ('7cleanupEi', '5setupEiib', '16setupBattleArrayEv')
    SIZE, GROUP, MONSTER = 0xcd0, 0xc90, 0x454
    CAMERA, EFFECTS, UNIT, UNITS = '_ZN3btl12BattleCamera', '_ZN3btl19BattleEffectManager', '_ZN3btl16BattleEffectUnit', (0x1730, 0x128)
    ONLY, CHANGING = {}, {}
    ACTIONS, KINDS = 0xe, 0x22                               # (a monster's row: its six actions, their kinds)
    ACTORS, TASKS, FIRST_STRIKE = ('_ZN3btl18BattleActorManager', True), ('_ZN3btl12taskManager_E', '_ZN4args17RandomTaskManager'), '14setFirstAttackENS_11FirstAttackE'
    SELECT, CHOICE, TOLD = '25setActionSelectForMonsterENS0_9CallStartEb', (0x450, 0x4c), (0x4ac, 0x4b0, 0x4b4)
    WORKS = '_ZN6status13ActionDefence4calcEN3dq55level11ActionParam7DEFENCEENS3_11DEFENCETYPEEi'
    ACTOR, BAG, WORN, UNDER, ILLS = '_ZN3btl11BattleActor', 0xf0, 0x1c0, (0x1e8, 'N3dq55level11ActionParam10ACTIONTYPEEb'), (33, 20, 19)

    def table(self, name):
        """Its rows."""
        fs, file = self.e.core.fs, 'assets/leveldata/%sds_%s.dat' % (self.key, name)
        d = fs.names[file].read(file); _, count, size = struct.unpack_from('<3I', d)
        return [d[20 + size * i:20 + size * (i + 1)] for i in range(count)]

    def start(self, *what):
        self.monsters, self.rows = self.table('monster'), self.table('monster_anim')
        super().start(*what)

    def busy(self):
        return self.effects() or self.moves() or self.seen() != self.rest

    # (MonsterAnim: + 0 its effect's scale, + 8 its sound, + 0xa its effect's delay, + 0xe its effect, + 0x15 its animation, + 0x16 the effect's wait: in 1/60 s)
    def row(self, monster, action, kind):
        n = self.call('_ZN3btl19getMonsterAnimIndexEttt', monster, action, kind) & 0xffffffff
        return self.rows[n] if 0 < n < len(self.rows) else None

    def six(self, monster):
        r = self.monsters[monster]
        return [(struct.unpack_from('<H', r, self.ACTIONS + 2 * i)[0], r[self.KINDS + i]) for i in range(6)]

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
    FORMS = {240: (274, 275, 300, 72, 28), 242: (275, 276, 301, 73, 29)}      # (assets/script/battle.bin, its commands 426 and 452: the look it changes from, to, its pictures, the music then, the one after)
    MONSTERS, DRAW, BECOME = '_ZN3btl17BattleMonsterDraw11m_singletonE', '_ZN3btl17BattleMonsterDraw', ('7cleanupEib', '5setupEiib', '16setupBattleArrayEv', 1)
    SIZE, GROUP, MONSTER, UNITS = 0xe28, 0xdf8, 0x530, (0x1308, 0x128)
    ACTIONS, KINDS, STEP, BARE, PLAYS, WORKS = 0xc, 0x21, 170, 's', '4execEv', '_ZN6status13ActionDefence4calcEN3dq65level11ActionParam7DEFENCEENS3_11DEFENCETYPEEi'
    FIRST_STRIKE, CHOOSE, CHOICE, TOLD, STATUS, SHORT, BAG, WORN, UNDER, ILLS = '14setFirstAttackEN3dq611FirstAttackE', '_ZN6status17HaveMonsterAction', (0x588, 0x20), (0x8, 0xc, 0x10), 0x70, 's', 0xd8, 0x208, (0x274, 'N3dq65level11ActionParam10ACTIONTYPEEb'), (38, 22, 21)

    def command(self, who, kind, param, group=0, ally=-1):
        super().command(who, kind, param, group)             # (its action too, then whom it is for)
        action = {BLOW: self.ATTACK, SPELL: param}.get(kind) or self.call('_ZN6status7UseItem18getBattleUseActionEi', self.call('_ZNK6status12BaseHaveItem7getItemEi', who + self.STATUS + self.BAG, param) & 0xffff) & 0xffff
        self.e.core.mem_w(who + 0x20, struct.pack('<iiQ', action, 0, self.members[max(ally, 0)])); self.call(self.CHOOSE + '14setActionIndexEi', who + self.CHOICE[0], action)

    def turn(self, form):
        """Mortamor beaten, then his change, played by the game itself as the next battle begins (script::CmdSetMetamorphoseAnim)."""
        c = self.e.core; manager = c.export('_ZN3btl22BattleTransformManager11m_singletonE'); was, to, pictures, *musics = self.FORMS[form]
        self.ready(); fall = self.play(self.members[0], self.beaten, self.drawn_for()); savestates.apply(self.e, self.kept); self.e.state.sounds = []
        self.later(lambda: self.call('_ZN3btl22BattleTransformManager5startEiiii', manager, was, to, form, pictures))
        got = self.record(lambda n: n > 1 and self.call('_ZN3btl22BattleTransformManager5isEndEv', manager) & 1); n = len(fall['frames'])
        return {'frames': fall['frames'] + got['frames'], 'sounds': fall['sounds'] + [[n + k, s] for k, s in got['sounds']], 'musics': [[n, musics[0]], [n + len(got['frames']) - 1, musics[1]]]}


OF = {v.key: v for v in (View, View5, View6)}
