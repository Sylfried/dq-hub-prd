"""What a map of Dragon Quest IV, V or VI holds at a moment of the game, from the game's own engine (the hub's Maps tab): a process
apart, `python -m ports.dq456.core.map_state <the APK files' folder> <a folder of its own> <dq4, dq5 or dq6>`, which answers each line of JSON it reads by one:

  {log: an adventure log (data<n>.dat), map: a map or world<n>, at: the exit arrived by (none: its first; go false: the log is there),
   step, time: as at this step of the story and time of day (1 dawn, 2 day, 3 evening, 4 night; none: as the log has them)}
  -> {map, chapter, music, tint, top, bottom (colours of the sky, or none), me: [x, y, z, way], people: [[sheet, x, y, z, way,
      scale, opacity, lying: [its turn, its quarter, its height] or none, shadow, the sound of its words]], solids: [[a character
      that is a 3D model, x, y, z, its turn: 0 south]], objects: {object: {on, anim, pos, rot, alpha}}, event, line: the sheets of its party, party: DQ IV's members, those in
      the wagon too, or none, glints: [the place of what shines on the ground], shows: (shows), links: [[exit or place of a world, kind
      (0, 4: none; 1, 3, 13, 14: a map; 2, DQ VI's 9: a world), where, the map it is on, the one it leads to]], places: [those of a world shown],
      holes: DQ VI's, how many of its upper world's are filled}

{log, standing: true} -> how the adventure stands (Worker.standing).

{said: [[a message's number, what it is made of (core/battle_view.py)]], language, folder: of its patched files or none, hero: what its hero is called} -> {said: [their texts]}

{casts: [[an action, what its target needs: dead, ill or none, whether it is for everyone]], places: [[a map or world<n>, the exit arrived by]]} -> {casts: [a place: [an action: {said, sounds}]]} (core/field_cast.py).

Another question, a monster's battle: ports/dq456/core/battle_view.py ({view: a monster, stances, changes, sizes} or {view, fight, sizes}; {between, sizes}).

The log is only read, from a copy; nothing is ever saved. What it does, and when, goes to its error output."""
import json
import os
import shutil
import struct
import sys
import time

WAYS = {4: (0.5, 0.25, 0.0, 0.75), 8: tuple((4 - d) % 8 / 8 for d in range(8))}      # a sheet's rows -> the way each one faces (a turn: 1; 0 south, a quarter east)
SHIP = 193
SOLID = 1000                                          # a character that is a 3D model (DQ V's rocks to push, Estark...): n is "fbx/c<1000 + n>" (args::ModelObject)
EIGHT = frozenset((83, 100, 103, 106, 109, 112, 115, 118, 121, 124, 126, 127, 136, 137, 193))      # DQ IV's sheets of 8 rows (DQ V and VI: a character's identifier says how many, bits 16 to 19)
LOADED, SETTLED = 90, 24                                     # steps waited for at most, then those of the map's first scripts
PARTY = 8                                                    # the party's characters, in the engine's list
# The sound of what a townsman says, one of four by his look, or as a script gives him (the DS's voices: the phone's version plays the first alone): in his record, 48 for the first
WORDS, VOICE, NEXT = (300, 301, 302, 303), 48, {'dq6': 0x120}      # (NEXT: how far the next townsman's record is, DQ IV and V: a list of them)
WORLD = 14                                                   # the game's part: a world
GROUND_SHADER = 4                                            # DQ V, VI: a model laid on the map (Custom/DssaNormal)
HOLES = 0x1dc                                                # status::StageInfo::setFieldChange: how many of the holes of DQ VI's upper world are filled
PLACE_SIZE = 10                                              # a row of a world's places (+ 2 its number)
# FieldData: a place's state (its size; + 0 shown, + 2 how much, DQ V and VI), its rows, how many
PLACES = {'dq4': (3, 0x170, 0x1A0), 'dq5': (3, 0x1F8, 0x200), 'dq6': (4, 0x6C8, 0x6D0)}
# the links the story changes (cmn::ExtraMapLink, BasicMapLink::setData): how many, the first one, its size, then in it: its exit, where it leads, its kind, the map it is on, the one it leads
# to, how a map is written
LINKS = {'dq4': (0, 8, 0x30, 0, 4, 0x18, 0x1c, 0x26, '10s'), 'dq5': (0, 8, 0x24, 0, 4, 0x18, 0x1c, 0x20, '<I'), 'dq6': (0x3B0, 0x68, 0x1c, 0x10, 0x14, 0xc, 0x18, 0x1a, '<H')}
LINKS_MOST = 45
PARTY_MEMBERS, PARTY_SLOTS = 0x304, 13                       # status::g_Party: its members' numbers (core/engine.py)
LOOKS = {'dq5': 0x10, 'dq6': 0x70}                           # what a member looks like, in its record (status::HaveStatusInfo in PlayerStatus)
TIME = {'dq4': ('_ZN6status11StageStatus11setTimeZoneE9TIME_ZONE', '_ZN6status7g_StageE'), 'dq5': ('_ZN6status9StageInfo11setTimeZoneEN3dq59TIME_ZONEE', '_ZN6status11g_StageInfoE'),
        'dq6': ('_ZN6status9StageInfo11setTimeZoneEN3dq69TIME_ZONEE', '_ZN6status11g_StageInfoE')}
ANY_MAP = 'm01uout'
# a character's own record (status::PlayerData): its size, in it its experience, its strength (then its resilience, its HP...), its agility (then its wisdom, its luck or style), its level; how many characters
WAITS, WAIT_MOST = {'dq5': (0x130, 0x28, 0x2c, 0x38, 0x3b), 'dq6': (0x178, 0x24, 0x28, 0x38, 0x3e)}, {'dq5': 0xe8, 'dq6': 0x40}
WORN4 = 5                                                    # DQ IV: what one wears, a byte each
FIRST_CHAPTER = {'dq6': 1}                                   # (DQ VI counts its first chapter 2)
GLINTS = {'dq4': 325, 'dq5': 542, 'dq6': 606}                # the model of what shines on the ground (the page's own: hub/web/maps4.js M4_GLINT)
GLINT_EVERY = 40                                             # (steps: how often it shines)
MANY = 3, 8                                                  # how many of a monster are shown together for what it does alone with others (slimes merge at eight)
ARRIVED = 5                                                  # steps after which a map's first scripts have placed who is there
WATCHED = 240                                                # steps a town's models are looked at for, to know how they move


class Worker:
    def __init__(self, apk, folder, key='dq4'):
        os.environ['DQ_GAME'] = self.key = key
        from ports.dq456.core import engine as ENGINE
        from ports.dq456.debug import catalog as CAT
        self.ENGINE, self.CAT, self.apk = ENGINE, CAT, apk
        self.folder = folder
        self.quick = False; self.engine = self.loaded = self.battle = self.dummy = self.fights = None            # (quick: the battles' next ones; battle: the monsters', an engine of its own; dummy: the one the party's actions are shown on; fights: that engine as each battle starts from)

    def start(self):
        self.engine = self.ENGINE.Engine(self.apk, self.folder, self.folder)
        self.engine.core.read_only = True                                                     # (the game's auto-save)
        fs = self.engine.core.fs
        floors = self.CAT.FLOOR_LIST % self.key
        self.names = self.CAT.floor_names(fs.names[floors].read(floors)) if self.key != 'dq4' else None      # (DQ V, VI: their maps by number)
        self.numbers = {name: n for n, name in (self.names or {}).items()}
        self.links = self.CAT.map_links(fs.names[self.CAT.MAP_LINK].read(self.CAT.MAP_LINK), self.names)
        self.entrances, self.exits = self.CAT.entrances(self.links), self.CAT.world_exits(self.links)

    def call(self, name, *args):
        core = self.engine.core
        return core.call(core.export(name), *args, label=name)

    def memory(self, name, size, at=0):
        core = self.engine.core
        return core.mem(core.export(name) + at, size)

    def run(self, n):
        for _ in range(n): self.engine.step(0, 0)

    def load(self, log):
        """The log, as it was saved."""
        e = self.engine; before = e.state.loaded_maps
        shutil.copyfile(log, os.path.join(self.folder, 'data1.dat'))
        e.state.object_cmds = []
        if not e.load_save(1): raise ValueError('log')
        for _ in range(LOADED):
            e.step(0, 0)
            if e.state.loaded_maps > before or e.state.field: break
        self.run(SETTLED)

    def go(self, name, at):
        """To the map (a world: its place `at`), as the game sends the party through a link."""
        e, core, CAT = self.engine, self.engine.core, self.CAT; before = e.state.loaded_maps
        world = name.startswith('world')
        if world:
            obj, fn = CAT.GO_TO_FIELD[self.key]; where = core.malloc(16); core.uc.mem_write(where, bytes(16))
            todo = [lambda: core.call(core.export(fn), core.export(obj), (at or 0) & 0xfff, where, label=fn)]
        else:
            obj, fn = CAT.GO_TO_EXIT[self.key]; key = self.entrances.get(name, -1) if at is None else at if self.names is None else at >> 12 << 16 | at & 0xfff      # (an exit as DQ IV writes it)
            todo = [lambda: core.call(core.export(fn), core.export(obj), self.numbers[name] if self.names else core.cstr(name.encode()), key & 0xffffffff, label=fn)]
        def calls(): now = list(todo); todo.clear(); return now
        e.step_calls = calls; e.state.object_cmds = []
        if world: e.state.symbols.clear(); e.state.sprites.clear()                            # (from a world to another: what the new one shows alone)
        for _ in range(LOADED):
            e.step(0, 0)
            if not todo and (e.state.part == WORLD and e.state.symbols if world else e.state.loaded_maps > before): break
        e.step_calls = None

    def ground(self):
        """The game just begun, in the same state each time."""
        from ports.dq456.persistence import savestates
        if self.fights is None:
            self.start(); self.run(SETTLED)
            for _ in range(5 if self.key == 'dq6' else 0):                                    # (no fight starts out of a map: the opening's scene, left)
                if self.engine.state.game_map != ANY_MAP: self.run(SETTLED); self.go(ANY_MAP, None); self.run(SETTLED)
            self.fights = savestates.snapshot(self.engine)
        else: savestates.apply(self.engine, self.fights)
        self.battle = self.dummy = None

    def cast(self, q):
        """(the module's question: what each action does out of a battle, in each place)"""
        from ports.dq456.core import battle_view, field_cast
        from ports.dq456.persistence import savestates
        self.ground(); view, out = battle_view.OF[self.key], []
        if getattr(self.engine, 'caster', None) is None: self.engine.caster = field_cast.Caster(self.engine, self.key, battle_view.TEXTS.get(self.key, '_ZN4ardq7TextAPI'), battle_view.MACRO)
        for name, at in q['places']:
            self.ground(); self.call(self.CAT.SET_EVENT_FLAG, view.STEP); self.call(self.CAT.SET_EVENT_PARTY, view.STEP)
            self.go(name, at); self.run(SETTLED)
            party = self.engine.core.export('_ZN6status7g_PartyE'); who = [self.call('_ZN6status11PartyStatus15getPlayerStatusEi', party, i) for i in range(2)]
            for m in who:                                                                     # (its first two hurt: what heals is of some use)
                for fn, value in (('8setHpMaxE', 500), ('5setHpE', 100), ('8setMpMaxE', 500), ('5setMpE', 500)): self.call(battle_view.INFO + fn + view.SHORT, m + view.STATUS, value)
            kept = savestates.snapshot(self.engine); rows = []
            for action, needs, everyone in q['casts']:
                savestates.apply(self.engine, kept)
                if needs == battle_view.DEAD: self.call(battle_view.INFO + '8setDeathEv', who[1] + view.STATUS)
                if needs == battle_view.ILL: self.call('_ZN6status12StatusChange5setupE' + view.UNDER[1], who[0] + view.UNDER[0], view.ILLS[0], 0)
                rows.append(self.engine.caster.cast(action, int(needs == battle_view.DEAD), everyone))
            out.append(rows)
        return {'casts': out}

    def fight(self, first, row=None, groups=None):
        """A battle against one monster, groups of them or the fight of the story of a row, from the same state each time."""
        from ports.dq456.core import battle_view
        self.ground(); battle = battle_view.OF[self.key](self.engine, self.CAT); battle.quick = self.quick
        battle.start(first, row, groups); self.battle = battle

    def view(self, q):
        from ports.dq456.core import battle_view
        monster, row, sizes, self.quick = q['view'], q.get('fight'), q['sizes'], False
        if q.get('party'):                                                                    # (what the party does to a monster: its battle goes on)
            if self.battle is None or self.dummy != monster: self.fight(monster, None, [(monster, 2), (monster, 2)]); self.battle.still(); self.battle.ready(); self.dummy = monster
            self.battle.quick = q.get('quick', False)
            return self.battle.answer_party(**q['party'], sizes=sizes)
        self.quick = q.get('quick', False)
        if row is not None:
            if self.battle is None or self.battle.fight != row: self.fight(None, row)
            return self.battle.answer_fight(monster, sizes)
        stances, changes = q.get('stances'), q.get('changes') or (); first = changes[0][0] if changes else (stances or [monster])[0]
        try: self.fight(*(None, q['row']) if q.get('row') else (first,))                       # (row: the fight of the story whose monster changes)
        except ValueError: self.fight(battle_view.View5.FIRST)                                # (a monster whose battle does not begin by itself: in the place of another)
        got = self.battle.answer(monster, sizes, stances, changes)
        for many in MANY if len(stances or [monster]) == 1 else ():                           # (what it does with others of its kind alone)
            if not self.battle.refused: break
            was = self.battle
            try: self.fight(monster, None, [(monster, many)])
            except ValueError: break
            more = self.battle.answer(monster, sizes, [monster], (), was.refused, was); got = {**more, 'acts': got['acts'] + [{**a, 'troop': self.battle.troop} for a in more['acts']]}
        return got

    def answer(self, q):
        if 'view' in q: return self.view(q)
        if 'between' in q: return self.between(q)
        if 'said' in q: return {'said': self.said(q)}
        if 'casts' in q: return self.cast(q)
        if self.engine is None or self.fights is not None: self.start(); self.battle = self.fights = None
        self.load(q['log'])
        if q.get('standing'): return self.standing()
        e = self.engine; name = q['map']
        if q.get('step') is not None:
            self.memory_clear('_ZN6status10g_AreaFlagE', 128)                                 # (the containers: none taken)
            self.call(self.CAT.SET_EVENT_FLAG, q['step']); self.call(self.CAT.SET_EVENT_PARTY, q['step'])
        if q.get('time') is not None: self.call(TIME[self.key][0], e.core.export(TIME[self.key][1]), q['time'])
        if q.get('go', True): self.go(name, q.get('at')); self.run(SETTLED)
        return self.state()

    def said(self, q):
        """(the module's question: the game's own function writes each text, in the language played)"""
        from ports.dq456 import games as GM, language as LG
        from ports.dq456.core import battle_view, history, language_files as LF
        from ports.dq456.persistence import savestates
        if self.engine is None: self.start()
        e = self.engine; c, kept, out = e.core, savestates.snapshot(e), []; text = battle_view.TEXTS.get(self.key, '_ZN4ardq7TextAPI')
        try:
            e.set_language(LF.LanguageFiles.read(q['language'], self.apk, q['folder'], GM.profile().library) if q.get('folder') else None, LG.engine_language(q['language']))
            at = c.scratch('said', 8192); get, made = c.export(text + '10getMessageEPcS%d_i' % (self.key != 'dq4')), c.export(text + '9setMACRO0Eiiiii') + battle_view.MACRO
            hero = c.scratch('hero', 64); c.mem_w(hero, q['hero'].encode()[:60] + b'\0'); self.call(text + '11setHeroNameEPc', hero)
            for n in range(1, WAIT_MOST[self.key]) if self.key != 'dq4' else ():             # (DQ V, VI keep everyone's name, in the language the game began in: theirs is the hero's mark and their number)
                if n > 1: c.mem_w(hero, f"{q['hero']}{n}".encode() + b'\0')
                self.call('_ZN6status10PlayerData13setNameStringEPc', c.export('_ZN6status13PlayerDataAll11playerData_E') + WAITS[self.key][0] * n, hero)
            c.mem_w(hero, q['hero'].encode()[:60] + b'\0')
            for n, macros in q['said']:
                self.call(text + '10resetMacroEv'); c.mem_w(at, bytes(16))
                for m in macros: c.call(made, *(v & 0xffffffff for v in m), label='macro')
                c.call(get, at, at + 4096, n, label='message'); out.append(history.clean(c.read_cstr(at).decode('utf-8', 'replace')))
        finally: e.set_language(None, 1); savestates.apply(e, kept)
        return out

    def memory_clear(self, name, size):
        core = self.engine.core; core.uc.mem_write(core.export(name), bytes(size))

    def state(self, party=PARTY):
        """(party: the first of its people: those of the party too from 0 on)"""
        s = self.engine.state; r = lambda v: [round(float(x), 4) for x in v]
        def way(p):
            rows, row = 8 if p['id'] >> 16 & 15 == 8 or self.key == 'dq4' and p['id'] & 0xfff in EIGHT else 4, p['dir']
            if self.key == 'dq4' and p['id'] & 0xfff == SHIP: row = (row * 12 + (p.get('pose') or 0)) // 7      # (its pictures one after another: 7 a way, 12 a line of the sheet)
            return WAYS[rows][row % rows]
        objects, event = {}, 0
        for kind, *v in s.object_cmds:
            if kind == 'map': objects, event = {}, 0; continue                                # (the map loaded: its objects as they are at first)
            i, *v = v
            if kind == 'event': event = i if i < 0x1000 else event
            elif kind == 'onoff': objects.setdefault(i, {})['on'] = not v[0]
            elif kind == 'anim': objects.setdefault(i, {})['anim'] = v[0]
            elif kind in ('pos', 'rot'): objects.setdefault(i, {})[kind] = r(v[0])
            elif kind == 'alpha': objects.setdefault(i, {})['alpha'] = v[0]
        people, voices = [], self.voices()
        for slot, p in sorted(s.sprites.items()):
            if slot < party or p['pos'] is None or len(p['pos']) < 3 or not p.get('visible', True) or p['col'][3] < 0.02: continue
            people.append([p['id'] & 0xfff, *r(p['pos']), way(p), round(float(p.get('scale', 1.0)), 3), round(float(p['col'][3]), 3), [*p.get('sleeping_rot', (0.0, 0)), round(float(s.sleeping_height), 4)] if p.get('sleeping') else None,
                           p.get('shadow', True) is not False, self.voice(slot - PARTY, p['id'] & 0xfff, voices)])
        me = s.sprites.get(0); line = [p['id'] & 0xfff for slot, p in sorted(s.sprites.items()) if slot < PARTY and p['pos'] is not None and p.get('visible', True)]
        solids = [[m['id'] - SOLID, *r(m['pos']), round(float(m['rot'][1]) - 180.0, 2)] for _, m in sorted(s.fbx.items()) if m['id'] > SOLID and m['visible'] and s.part != WORLD]
        return {'line': line, 'glints': self.glints(), 'shows': self.shows(), 'map': s.game_map, 'part': s.part, 'chapter': struct.unpack('<I', self.memory('_ZN6status7g_StoryE', 4, 4))[0] - FIRST_CHAPTER.get(self.key, 0), 'music': s.music, 'tint': r(s.tint),
                'top': r(s.top_background) if s.top_background else None, 'bottom': r(s.bottom_background) if s.bottom_background else None,
                'me': r(me['pos']) + [way(me)] if me and me['pos'] else None, 'party': self.members(), 'people': people, 'solids': solids, 'objects': objects, 'event': event,
                'links': self.changed(), 'places': self.places() if s.part == WORLD else [], 'holes': struct.unpack('<i', self.memory('_ZN6status11g_StageInfoE', 4, HOLES))[0] if self.key == 'dq6' else 0}

    def voices(self):
        """DQ IV's voices by look (param::CharaVoice); DQ V's and VI's records have theirs."""
        if self.key != 'dq4': return {}
        n = struct.unpack('<I', self.memory('_ZN5param10CharaVoice5size_E', 4))[0]
        rows = struct.unpack('<%dH' % (2 * n), self.engine.core.mem(self.call('_ZN5param13getCharaVoiceEv'), 4 * n)); return dict(zip(rows[::2], rows[1::2]))

    def voice(self, i, look, looks):
        """The sound of what the town's character i says."""
        if i < 0 or self.engine.state.part == WORLD: return WORDS[0]
        space = '_ZN' if self.key == 'dq4' else '_ZN3twn'; core = self.engine.core; at = core.export(space + '20TownCharacterManager11m_singletonE') + 8
        who = at + NEXT[self.key] * i if self.key in NEXT else struct.unpack('<Q', core.mem(at + 8 * i, 8))[0]
        if self.key == 'dq4' and not self.call(space + '17TownCharacterBase10checkVoiceEv', who) & 1: return looks[look] if looks.get(look) in WORDS else WORDS[0]
        v = (self.call(space + '17TownCharacterBase8getVoiceEv', who) & 0xff) - VOICE
        return WORDS[v] if 0 <= v < len(WORDS) else WORDS[0]

    def glints(self):
        s = self.engine.state; ours = [k for k, m in s.models.items() if m == GLINTS[self.key]] if s.part != WORLD else []
        for k in ours: s.meshes.pop(k, None)
        for _ in range(GLINT_EVERY if ours else 0):
            self.run(1)
            if all(k in s.meshes for k in ours): break
        return [[round(float(c), 3) for c in s.meshes[k]['pos']] for k in ours if k in s.meshes]

    def shows(self):
        """The battles' models a town shows (a boss that waits, the board of T'n'T): [{m: its texture m<n>, at: its place, flat: its points are the map's (else it faces who looks), loop: [[its
        steps, its pieces: [[u, v, x, y, z] by 4, their opacity]]]}], over and over."""
        s, out = self.engine.state, []; own = [k for k, m in sorted(s.models.items()) if m != GLINTS[self.key]] if s.part != WORLD else []
        if not own: return out
        ground = lambda k: self.key != 'dq4' and (s.mesh_state.get(k) or {}).get('shader') == GROUND_SHADER      # noqa: E731
        seen = {k: [] for k in own}
        for _ in range(WATCHED):
            s.meshes_seen = set(); self.run(1)
            for k in own: seen[k].append(self.shown(k, ground(k)))
        for k, all_ in seen.items():
            if not any(all_): continue
            n = next((n for n in range(1, WATCHED // 2) if all_[n:] == all_[:-n]), WATCHED); loop = []
            for x in all_[:n]:
                pieces = x[1] if x else []
                if loop and loop[-1][1] == pieces: loop[-1][0] += 1
                else: loop.append([1, pieces])
            out.append({'m': s.models.get(k), 'at': [round(c, 4) for c in next(x for x in all_ if x)[0]], 'flat': bool(ground(k)), 'loop': loop})
        return out

    def shown(self, k, ground=False):
        """A battles' model of this step: (its place, [[its points by 4, their opacity]]), or none."""
        s = self.engine.state; m, st = s.meshes.get(k), s.mesh_state.get(k) or {}
        if m is None or not st.get('visible', True) or st.get('ortho') or not (k in s.meshes_seen or ground): return None
        u, v = st.get('off') or ((0.0, 0.0) if self.key == 'dq4' else (0.0, 1.0))
        points = [[round(float(c), 4) for c in (p[0] + u, -p[1] - v if self.key == 'dq4' else 1 - v + p[1], *p[2:5])] for p in m['v']]
        return tuple(float(c) for c in m['pos']), [[points[i:i + 4], c / 255] for i, c in zip(range(0, len(points), 4), m.get('col') or [255] * len(points))]

    def between(self, q):
        """(battle_view's question `between`)"""
        from ports.dq456.core import battle_view
        from ports.dq456.persistence import savestates
        (name, step, switch), e = q['between'], None
        try:
            self.start(); self.battle = self.fights = None; self.run(SETTLED); e = self.engine; s, local = e.state, e.core.export('_ZN6status11g_LocalFlagE')
            self.call(self.CAT.SET_EVENT_FLAG, step); self.call(self.CAT.SET_EVENT_PARTY, step); self.go(name, None); self.run(SETTLED)
            battle = battle_view.OF[self.key](e, self.CAT)
            out = battle.leaves(lambda: e.core.mem_w(local + switch // 8, bytes([1 << switch % 8])), q['sizes'])
            frames, sounds, musics, views, shapes, said, moment = [], [], [], {}, {}, [], None; s.sounds = []
            for n in range(4 * battle_view.LONGEST):
                k = self.ENGINE.A if e.msg_visible and n % 10 == 0 else 0; s.meshes_seen = set(); e.step(k, k); s = e.state
                if s.part == self.ENGINE.PART_BATTLE: break                               # (never: the screen falls in pieces first, s.effect)
                if s.game_map != name or s.cam_target is None: s.sounds = []; continue
                at = len(frames); said += [at] if e.msg_visible else []
                for kind, v in s.sounds:
                    if kind == 37 and (v >= 0x4000 or not v & 0x1000): musics.append([at, v & 0xff if 0 <= v < 0x4000 else None])      # (a level of its own: it goes on)
                    elif kind in (35, 36) and v > 0: sounds.append([at, v if kind == 35 else -v])
                s.sounds = []
                here = [(s.models[k], self.shown(k)) for k in sorted(s.models)]
                frames.append([views.setdefault(battle_view.town_view(s), len(views)), round(float(s.fade['a']), 3),
                               [[shapes.setdefault(json.dumps([m, 0, x[1]]), len(shapes)), *(round(c, 4) for c in x[0])] for m, x in here if x]])
                if at == ARRIVED: kept = savestates.snapshot(e); moment = self.state(0); savestates.apply(e, kept); s = e.state
                if s.effect is not None: break
            first, last = (said[0], said[-1] + 1) if said else (0, 0); late = lambda rows: [[i - (last - first if i >= last else 0), v] for i, v in rows if not first <= i < last]      # noqa: E731
            return {**out, 'scene': {'moment': moment, 'views': [list(v) for v in views], 'shapes': [json.loads(x) for x in shapes], 'frames': frames[:first] + frames[last:], 'sounds': late(sounds), 'musics': late(musics)}}
        finally: self.engine = self.battle = self.fights = None                                     # (in the middle of a story of its own)

    def standing(self):
        """How an adventure stands, its log loaded: {played: its play time (seconds), gold, party: [{n: a character's number, name, level (0: a guest, who grows no more), exp, now: [its HP, its MP], stats: [strength, agility, resilience, wisdom, luck
        (DQ VI: style), HP and MP at most], shown: what its sheet in the menus says, its equipment and its vocation in it: [the five first of them, attack, defence], worn, has: the items it wears, all it carries, knows: the actions it learnt, icon: DQ V's, VI's (its look at that moment), job, jobs: DQ VI's vocation (0: none) and [[the rank it reached in one, the
        battles won in it]]}], waits: the same of those who joined it but are not with it (DQ V, VI), bag: {item: how many}, book: {monster: [times beaten, times its item was obtained]}}"""
        from ports.dq456.core import challenges_v2 as C2, progress as P1, progress_v2 as P2
        from ports.dq456.debug.book import DQ4_MONSTERS, ENTRY, PAGES
        c, ch, key = self.engine.core, self.engine.cheats, self.key; X = c.export; old = key == 'dq4'
        def slots(have):                                                                      # (4 bytes each: the item, how many, worn or not)
            at, n = struct.unpack('<Qi', c.mem(have + 8, 12)); raw = bytes(c.mem(at, 4 * n)) if at and 0 < n <= 512 else b''
            return [(raw[i] if old else struct.unpack_from('<H', raw, i)[0], raw[i + 2], raw[i + 3] & 1) for i in range(0, len(raw), 4) if raw[i] or raw[i + 1]]
        get = lambda what, hs: self.call('_ZNK6status10HaveStatus%d%sEv' % (len(what), what), hs) & 0xffff      # noqa: E731
        last = 'getCool' if key == 'dq6' else 'getLuck'; party = X('_ZN6status7g_PartyE')
        def one(n, hs):
            info = hs - (P1.HAVE_STATUS - P1.HAVE_STATUS_INFO if old else ch.STATUS_IN_INFO); has = slots(info + (P1.INVENTORY if old else C2.INVENTORY[key]))
            if key == 'dq6': bits = int.from_bytes(c.mem(info + P2.ACTION_BITS, 28), 'little'); knows = [k for k in range(1, 224) if bits >> k & 1 and k not in P2.FIELD_FORMS]
            else: at, many = P1.ACTIONS[key]; v = struct.unpack('<%dH' % (3 * many), c.mem(info + at, 6 * many)); knows = sorted({a or b for a, b in zip(v[::3], v[1::3])} - {0})
            out = {'n': n, 'name': ch.name(n), 'level': 0 if ch.guest(n) else c.mem(hs + ch.LEVEL, 1)[0], 'exp': struct.unpack('<I', c.mem(hs + 8, 4))[0], 'now': [get('getHp', hs), get('getMp', hs)],
                   'stats': [get(k, hs) for k in ('getAttack', 'getAgility', 'getDefence', 'getWisdom', last, 'getHpMax', 'getMpMax')],
                   'shown': [c.call(X('_ZN6status14HaveStatusInfo%d%sEi' % (len(k), k)), info, 0, label=k) & 0xffff for k in ('getStrength', 'getAgility', 'getProtection', 'getWisdom', last, 'getAttack', 'getDefence')],
                   'worn': [i for i in c.mem(info + P1.WORN, WORN4) if i] if old else [i for i, _, w in has if w], 'has': [i for i, _, _ in has], 'knows': knows}
            if not old: out['icon'] = get('getIconIndex', hs)
            if key == 'dq6':
                at = hs + P2.HAVE_JOB; out['job'] = struct.unpack('<I', c.mem(at + P2.JOB, 4))[0]
                out['jobs'] = [c.mem(at + P2.JOB_LEVELS + j, 1)[0] for j in P2.JOBS]
            return out
        def away(n):                                                                          # (one who waits: its own record alone, PlayerDataAll)
            size, exp, str_, small, level = WAITS[key]; b = bytes(c.mem(X('_ZN6status13PlayerDataAll11playerData_E') + size * n, size)); h = lambda at: struct.unpack_from('<H', b, at)[0]      # noqa: E731
            strength, resilience, hp = (h(str_ + 2 * i) for i in range(3)); low = [b[small + i] for i in range(3)] if key == 'dq5' else [h(small + 2 * i) for i in range(3)]
            most, mp = (h(str_ + 6), h(str_ + 10)) if key == 'dq5' else (h(str_ + 8), h(str_ + 14)); has = [(struct.unpack_from('<H', b, 0x54 + 4 * i)[0], b[0x57 + 4 * i] & 1) for i in range(12)]
            return {'n': n, 'name': ch.name(n), 'icon': c.call(X('_ZN6status10PlayerData12getIconIndexEv'), X('_ZN6status13PlayerDataAll11playerData_E') + size * n, label='getIconIndex') & 0xffff, 'level': b[level], 'exp': struct.unpack_from('<I', b, exp)[0], 'now': [hp, h(str_ + (8 if key == 'dq5' else 10))],
                    'stats': [strength, low[0], resilience, low[1], low[2], most, mp], 'worn': [i for i, w in has if i and w], 'has': [i for i, _ in has if i], 'knows': []}
        members = ch.members(); here = {n for n, _ in members}; waits = []
        if not old:
            flags = [f for f in ('_ZN6status13PlayerDataAll11isRuidaFlagEi', '_ZN6status13PlayerDataAll19isMonsterOldManFlagEi') if X(f)]; data = X('_ZN6status13PlayerDataAll11playerData_E')
            waits = [n for n in range(1, WAIT_MOST[key]) if n not in here and any(c.call(X(f), data, n, label='waits') & 1 for f in flags)]
        br = X(P1.RESULT); pages = range(PAGES[key])
        monster = (lambda p: struct.unpack('<H', c.mem(br + DQ4_MONSTERS + 2 * p, 2))[0]) if old else (lambda p: c.call(X(P2.PAGE_MONSTER), br, p, label='getMonsterIndex') & 0xffffffff)
        counts = {p: struct.unpack('<2H', c.mem(br + ENTRY * p, 4)) for p in pages}
        return {'played': P1.play_seconds(self.engine), 'gold': struct.unpack('<I', c.mem(party + (P1.GOLD if old else ch.GOLD), 4))[0], 'party': [one(n, hs) for n, hs in members], 'waits': [away(n) for n in waits],
                'bag': {str(i): n for i, n, _ in slots(party + (P1.BAG if old else ch.SACK))}, 'book': {str(monster(p)): list(v) for p, v in counts.items() if any(v)}}

    def members(self):
        """Who travels at this moment, in the party's order: a member's number each; DQ V, VI: its sheet too, as old as it is then."""
        if self.key != 'dq4':
            core = self.engine.core; party = core.export('_ZN6status7g_PartyE'); of = lambda what, i: self.call('_ZN6status11PartyStatus%sEi' % what, party, i)
            return [[of('14getPlayerIndex', i) & 0xffff, self.call('_ZN6status14HaveStatusInfo13getCharaIndexEv', of('15getPlayerStatus', i) + LOOKS[self.key]) & 0xfff] for i in range(min(self.call('_ZN6status11PartyStatus8getCountEv', party), PARTY_SLOTS))]
        return [n for n in struct.unpack('<%dI' % PARTY_SLOTS, self.memory('_ZN6status7g_PartyE', 4 * PARTY_SLOTS, PARTY_MEMBERS)) if n]

    def changed(self):
        """The links the story changed: [[exit, kind, where it leads, the map it is on, the one it leads to]]."""
        count, first, size, exit_, to, kind, here, there, form = LINKS[self.key]; name = self.CAT.GO_TO_EXIT[self.key][0]; out = []
        u32 = lambda d, at: struct.unpack_from('<I', d, at)[0]
        link = lambda a: a if self.names is None else a >> 16 << 12 | a & 0xfff              # (as DQ IV writes it)
        def called(d, at):
            v = struct.unpack_from(form, d, at)[0]
            return v.split(b'\0')[0].decode('latin1') if self.names is None else self.names.get(v, '')
        for i in range(min(u32(self.memory(name, 4, count), 0), LINKS_MOST)):
            d = self.memory(name, size, first + size * i)
            out.append([link(u32(d, exit_)), u32(d, kind), link(u32(d, to)), called(d, here), called(d, there)])
        return out

    def places(self):
        core, at = self.engine.core, self.engine.fielddata; size, rows, count = PLACES[self.key]
        rows, n = struct.unpack('<Q', core.mem(at + rows, 8))[0], struct.unpack('<i', core.mem(at + count, 4))[0]
        shown = lambda i: (lambda d: d[0] and (self.key == 'dq4' or d[2]))(core.mem(at + size * i, 3))
        return [struct.unpack('<H', core.mem(rows + PLACE_SIZE * i + 2, 2))[0] for i in range(max(0, min(n, 384))) if shown(i)]


def main():
    out = os.fdopen(os.dup(1), 'w', encoding='utf-8'); os.dup2(2, 1)                          # (the engine's own messages: not in the answers)
    note = lambda text: print(time.strftime('%H:%M:%S'), text, file=sys.stderr, flush=True)
    note('started')
    w = Worker(*sys.argv[1:4]); note('modules read')
    try: w.start(); note('engine ready')
    except Exception as ex: note('engine: %r' % ex); w.engine = None
    for line in sys.stdin:
        q = json.loads(line); note('asked %s' % q.get('map', q.get('view')))
        for _ in range(2):                                                                   # (an engine that stopped: another one, once)
            try: a = w.answer(q); break
            except Exception as ex: a = {'error': '%s: %s' % (type(ex).__name__, str(ex).splitlines()[0] if str(ex) else '')}; w.engine = w.battle = w.fights = None; note(ex)
        out.write(json.dumps(a) + '\n'); out.flush(); note('answered')


if __name__ == '__main__': main()
