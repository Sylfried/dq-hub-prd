"""What a map of Dragon Quest IV, V or VI holds at a moment of the game, from the game's own engine (the hub's Maps tab): a process
apart, `python -m ports.dq456.core.map_state <the APK files' folder> <a folder of its own> <dq4, dq5 or dq6>`, which answers each line of JSON it reads by one:

  {log: an adventure log (data<n>.dat), map: a map or world<n>, at: the exit arrived by (none: its first; go false: the log is there),
   step, time: as at this step of the story and time of day (1 dawn, 2 day, 3 evening, 4 night; none: as the log has them)}
  -> {map, chapter, music, tint, top, bottom (colours of the sky, or none), me: [x, y, z, way], people: [[sheet, x, y, z, way,
      scale, opacity, lying: [its turn, its quarter, its height] or none, shadow, the sound of its words]], objects: {object: {on, anim, pos, rot, alpha}}, event, line: the sheets of its party, party: DQ IV's members, those in
      the wagon too, or none, glints: [the place of what shines on the ground], shows: (shows), links: [[exit or place of a world, kind
      (0, 4: none; 1, 3, 13, 14: a map; 2, DQ VI's 9: a world), where, the map it is on, the one it leads to]], places: [those of a world shown]}

Another question, a monster's battle: ports/dq456/core/battle_view.py ({view: a monster, stances, changes, sizes} or {view, fight, sizes}).

The log is only read, from a copy; nothing is ever saved. What it does, and when, goes to its error output."""
import json
import os
import shutil
import struct
import sys
import time

WAYS = {4: (0.5, 0.25, 0.0, 0.75), 8: tuple((4 - d) % 8 / 8 for d in range(8))}      # a sheet's rows -> the way each one faces (a turn: 1; 0 south, a quarter east)
EIGHT = frozenset((83, 100, 103, 106, 109, 112, 115, 118, 121, 124, 126, 127, 136, 137, 193))      # DQ IV's sheets of 8 rows (DQ V and VI: a character's identifier says how many, bits 16 to 19)
LOADED, SETTLED = 90, 24                                     # steps waited for at most, then those of the map's first scripts
PARTY = 8                                                    # the party's characters, in the engine's list
WORLD = 14                                                   # the game's part: a world
GROUND_SHADER = 4                                            # DQ V, VI: a model laid on the map (Custom/DssaNormal)
PLACE_SIZE = 10                                              # a row of a world's places (+ 2 its number)
# FieldData: a place's state (its size; + 0 shown, + 2 how much, DQ V and VI), its rows, how many
PLACES = {'dq4': (3, 0x170, 0x1A0), 'dq5': (3, 0x1F8, 0x200), 'dq6': (4, 0x6C8, 0x6D0)}
# the links the story changes (cmn::ExtraMapLink, BasicMapLink::setData): how many, the first one, its size, then in it: its exit, where it leads, its kind, the map it is on, the one it leads
# to, how a map is written
LINKS = {'dq4': (0, 8, 0x30, 0, 4, 0x18, 0x1c, 0x26, '10s'), 'dq5': (0, 8, 0x24, 0, 4, 0x18, 0x1c, 0x20, '<I'), 'dq6': (0x3B0, 0x68, 0x1c, 0x10, 0x14, 0xc, 0x18, 0x1a, '<H')}
LINKS_MOST = 45
PARTY_MEMBERS, PARTY_SLOTS = 0x304, 13                       # status::g_Party: its members' numbers (core/engine.py)
TIME = {'dq4': ('_ZN6status11StageStatus11setTimeZoneE9TIME_ZONE', '_ZN6status7g_StageE'), 'dq5': ('_ZN6status9StageInfo11setTimeZoneEN3dq59TIME_ZONEE', '_ZN6status11g_StageInfoE'),
        'dq6': ('_ZN6status9StageInfo11setTimeZoneEN3dq69TIME_ZONEE', '_ZN6status11g_StageInfoE')}
ANY_MAP = 'm01uout'
FIRST_CHAPTER = {'dq6': 1}                                   # (DQ VI counts its first chapter 2)
WORDS, WORDS_FROM = 300, 252                                 # the sound of a character's words (one a line), what the engine takes off its number; DQ IV: by its sheet, else as its script says
VOICES = 217                                                 # DQ IV's table of them: [a sheet, a sound]
GLINTS = {'dq4': 325, 'dq5': 542, 'dq6': 606}                # the model of what shines on the ground (the page's own: hub/web/maps4.js M4_GLINT)
GLINT_EVERY = 40                                             # (steps: how often it shines)
WATCHED = 240                                                # steps a town's models are looked at for, to know how they move


class Worker:
    def __init__(self, apk, folder, key='dq4'):
        os.environ['DQ_GAME'] = self.key = key
        from ports.dq456.core import engine as ENGINE
        from ports.dq456.debug import catalog as CAT
        self.ENGINE, self.CAT, self.apk = ENGINE, CAT, apk
        self.folder = folder
        self.engine = self.loaded = self.battle = self.dummy = None                          # (battle: the monsters', an engine of its own; dummy: the one the party's actions are shown on)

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

    def view(self, q):
        from ports.dq456.core import battle_view
        row = q.get('fight'); first = None if row is not None else q['changes'][0][0] if q.get('changes') else (q.get('stances') or [q['view']])[0]
        kept = q['view'] if q.get('casts') else None                                          # (what the party does to a monster: its battle goes on)
        for one in (first, battle_view.View5.FIRST) if row is None else (None,):              # (a monster whose battle does not begin by itself: in the place of another)
            if self.battle is not None and (row is not None and self.battle.fight == row or kept is not None and self.dummy == kept): break
            self.start(); self.run(SETTLED)
            for _ in range(5 if self.key == 'dq6' else 0):                                    # (no fight starts out of a map: the opening's scene, left)
                if self.engine.state.game_map != ANY_MAP: self.run(SETTLED); self.go(ANY_MAP, None); self.run(SETTLED)
            self.battle = battle_view.OF[self.key](self.engine, self.CAT)
            try: self.battle.start(one, row, [(kept, 2), (kept, 2)] if kept is not None else None); break
            except ValueError: self.battle = None
        if self.battle is None: raise ValueError('battle')
        self.dummy = kept
        if q.get('casts'): return self.battle.answer_casts(q['casts'], q['sizes'])
        return self.battle.answer_fight(q['view'], q['sizes']) if row is not None else self.battle.answer(q['view'], q['sizes'], q.get('stances'), q.get('changes') or ())

    def answer(self, q):
        if 'view' in q: return self.view(q)
        if self.engine is None or self.battle is not None: self.start(); self.battle = None
        e = self.engine; name = q['map']
        self.load(q['log'])
        if q.get('step') is not None:
            self.memory_clear('_ZN6status10g_AreaFlagE', 128)                                 # (the containers: none taken)
            self.call(self.CAT.SET_EVENT_FLAG, q['step']); self.call(self.CAT.SET_EVENT_PARTY, q['step'])
        if q.get('time') is not None: self.call(TIME[self.key][0], e.core.export(TIME[self.key][1]), q['time'])
        if q.get('go', True): self.go(name, q.get('at')); self.run(SETTLED)
        return self.state()

    def memory_clear(self, name, size):
        core = self.engine.core; core.uc.mem_write(core.export(name), bytes(size))

    def state(self):
        s = self.engine.state; r = lambda v: [round(float(x), 4) for x in v]
        def way(p): rows = 8 if p['id'] >> 16 & 15 == 8 or self.key == 'dq4' and p['id'] & 0xfff in EIGHT else 4; return WAYS[rows][p['dir'] % rows]
        objects, event = {}, 0
        for kind, *v in s.object_cmds:
            if kind == 'map': objects, event = {}, 0; continue                                # (the map loaded: its objects as they are at first)
            i, *v = v
            if kind == 'event': event = i if i < 0x1000 else event
            elif kind == 'onoff': objects.setdefault(i, {})['on'] = not v[0]
            elif kind == 'anim': objects.setdefault(i, {})['anim'] = v[0]
            elif kind in ('pos', 'rot'): objects.setdefault(i, {})[kind] = r(v[0])
            elif kind == 'alpha': objects.setdefault(i, {})['alpha'] = v[0]
        people = []
        for slot, p in sorted(s.sprites.items()):
            if slot < PARTY or p['pos'] is None or len(p['pos']) < 3 or not p.get('visible', True) or p['col'][3] < 0.02: continue
            people.append([p['id'] & 0xfff, *r(p['pos']), way(p), round(float(p.get('scale', 1.0)), 3), round(float(p['col'][3]), 3), [*p.get('sleeping_rot', (0.0, 0)), round(float(s.sleeping_height), 4)] if p.get('sleeping') else None,
                           p.get('shadow', True) is not False, slot])
        me = s.sprites.get(0); line = [p['id'] & 0xfff for slot, p in sorted(s.sprites.items()) if slot < PARTY and p['pos'] is not None and p.get('visible', True)]
        voices = self.voices(sorted(slot for slot in s.sprites if slot >= PARTY) if s.part != WORLD else [], s.sprites)
        for p in people: p[-1] = voices.get(p[-1], WORDS)
        return {'line': line, 'glints': self.glints(), 'shows': self.shows(), 'map': s.game_map, 'part': s.part, 'chapter': struct.unpack('<I', self.memory('_ZN6status7g_StoryE', 4, 4))[0] - FIRST_CHAPTER.get(self.key, 0), 'music': s.music, 'tint': r(s.tint),
                'top': r(s.top_background) if s.top_background else None, 'bottom': r(s.bottom_background) if s.bottom_background else None,
                'me': r(me['pos']) + [way(me)] if me and me['pos'] else None, 'party': self.members(), 'people': people, 'objects': objects, 'event': event,
                'links': self.changed(), 'places': self.places() if s.part == WORLD else []}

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
            for k in own:
                m, st = s.meshes.get(k), s.mesh_state.get(k) or {}
                if m is None or not st.get('visible', True) or st.get('ortho') or not (k in s.meshes_seen or ground(k)): seen[k].append(None); continue
                u, v = st.get('off') or ((0.0, 0.0) if self.key == 'dq4' else (0.0, 1.0))
                points = [[round(float(c), 4) for c in (p[0] + u, -p[1] - v if self.key == 'dq4' else 1 - v + p[1], *p[2:5])] for p in m['v']]
                seen[k].append((tuple(float(c) for c in m['pos']), [[points[i:i + 4], c / 255] for i, c in zip(range(0, len(points), 4), m.get('col') or [255] * len(points))]))
        for k, all_ in seen.items():
            if not any(all_): continue
            n = next((n for n in range(1, WATCHED // 2) if all_[n:] == all_[:-n]), WATCHED); loop = []
            for x in all_[:n]:
                pieces = x[1] if x else []
                if loop and loop[-1][1] == pieces: loop[-1][0] += 1
                else: loop.append([1, pieces])
            out.append({'m': s.models.get(k), 'at': [round(c, 4) for c in next(x for x in all_ if x)[0]], 'flat': bool(ground(k)), 'loop': loop})
        return out

    def members(self):
        """Who travels at this moment (DQ IV): a member's number each, in the party's order."""
        return [n for n in struct.unpack('<%dI' % PARTY_SLOTS, self.memory('_ZN6status7g_PartyE', 4 * PARTY_SLOTS, PARTY_MEMBERS)) if n] if self.key == 'dq4' else None

    def voices(self, slots, sprites):
        """The sound of the words of a town's characters: {slot: its number}."""
        core = self.engine.core; ns = 'N' if self.key == 'dq4' else 'N3twn'; X = lambda name: core.export('_Z%s17TownCharacterBase%s' % (ns, name)); out = {}
        first = core.export('_Z%s20TownCharacterManager11m_singletonE' % ns) + 8
        by_sheet = {}
        if self.key == 'dq4': d = core.mem(self.call('_ZN5param13getCharaVoiceEv'), 4 * VOICES); by_sheet = dict(struct.unpack_from('<hh', d, 4 * i) for i in range(VOICES))
        for slot in slots:
            i = slot - PARTY; at = first + 0x120 * i if self.key == 'dq6' else struct.unpack('<Q', core.mem(first + 8 * i, 8))[0]
            if not at: continue
            own = core.call(X('10checkVoiceEv'), at, label='checkVoice') & 1
            out[slot] = (core.call(X('8getVoiceEv'), at, label='getVoice') & 0xff) + WORDS_FROM if own else max(WORDS, by_sheet.get(sprites[slot]['id'] & 0xfff, WORDS))
        return out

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
            except Exception as ex: a = {'error': '%s: %s' % (type(ex).__name__, str(ex).splitlines()[0] if str(ex) else '')}; w.engine = None; note(ex)
        out.write(json.dumps(a) + '\n'); out.flush(); note('answered')


if __name__ == '__main__': main()
