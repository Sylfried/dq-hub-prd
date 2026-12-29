"""What a map of Dragon Quest IV, V or VI holds at a moment of the game, from the game's own engine (the hub's Maps tab): a process
apart, `python -m ports.dq456.core.map_state <the APK files' folder> <a folder of its own> <dq4, dq5 or dq6>`, which answers each line of JSON it reads by one:

  {log: an adventure log (data<n>.dat), map: a map or world<n>, at: the exit arrived by (none: its first; go false: the log is there),
   step, time: as at this step of the story and time of day (1 dawn, 2 day, 3 evening, 4 night; none: as the log has them)}
  -> {map, chapter, music, tint, top, bottom (colours of the sky, or none), me: [x, y, z, way], people: [[sheet, x, y, z, way,
      scale, opacity, lying: [its turn, its quarter, its height] or none, shadow]], objects: {object: {on, anim, pos, rot, alpha}}, event, line: the sheets of its party, links: [[exit or place of a world, kind
      (0, 4: none; 1, 3, 13, 14: a map; 2, DQ VI's 9: a world), where, the map it is on, the one it leads to]], places: [those of a world shown]}

Another question, a monster's battle: ports/dq456/core/battle_view.py ({view: a monster, stances, changes, sizes}).

The log is only read, from a copy; nothing is ever saved. What it does, and when, goes to its error output."""
import json
import os
import shutil
import struct
import sys
import time

WAYS = (0.5, 0.25, 0.0, 0.75)                                # a sheet's row -> a way (a turn: 1; 0 south, a quarter east); on a world: 8 of them
LOADED, SETTLED = 90, 24                                     # steps waited for at most, then those of the map's first scripts
PARTY = 8                                                    # the party's characters, in the engine's list
WORLD = 14                                                   # the game's part: a world
PLACE_SIZE = 10                                              # a row of a world's places (+ 2 its number)
# FieldData: a place's state (its size; + 0 shown, + 2 how much, DQ V and VI), its rows, how many
PLACES = {'dq4': (3, 0x170, 0x1A0), 'dq5': (3, 0x1F8, 0x200), 'dq6': (4, 0x6C8, 0x6D0)}
# the links the story changes (cmn::ExtraMapLink, BasicMapLink::setData): how many, the first one, its size, then in it: its exit, where it leads, its kind, the map it is on, the one it leads
# to, how a map is written
LINKS = {'dq4': (0, 8, 0x30, 0, 4, 0x18, 0x1c, 0x26, '10s'), 'dq5': (0, 8, 0x24, 0, 4, 0x18, 0x1c, 0x20, '<I'), 'dq6': (0x3B0, 0x68, 0x1c, 0x10, 0x14, 0xc, 0x18, 0x1a, '<H')}
LINKS_MOST = 45
TIME = {'dq4': ('_ZN6status11StageStatus11setTimeZoneE9TIME_ZONE', '_ZN6status7g_StageE'), 'dq5': ('_ZN6status9StageInfo11setTimeZoneEN3dq59TIME_ZONEE', '_ZN6status11g_StageInfoE'),
        'dq6': ('_ZN6status9StageInfo11setTimeZoneEN3dq69TIME_ZONEE', '_ZN6status11g_StageInfoE')}
ANY_MAP = 'm01uout'
FIRST_CHAPTER = {'dq6': 1}                                   # (DQ VI counts its first chapter 2)


class Worker:
    def __init__(self, apk, folder, key='dq4'):
        os.environ['DQ_GAME'] = self.key = key
        from ports.dq456.core import engine as ENGINE
        from ports.dq456.debug import catalog as CAT
        self.ENGINE, self.CAT, self.apk = ENGINE, CAT, apk
        self.folder = folder
        self.engine = self.loaded = self.battle = None                                       # (battle: the monsters', an engine of its own)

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
        if self.engine is None or self.battle is None or self.battle.spent:
            self.start(); self.run(SETTLED)
            for _ in range(5 if self.key == 'dq6' else 0):                                    # (no fight starts out of a map: the opening's scene, left)
                if self.engine.state.game_map != ANY_MAP: self.run(SETTLED); self.go(ANY_MAP, None); self.run(SETTLED)
            self.battle = battle_view.OF[self.key](self.engine, self.CAT); self.battle.start()
        return self.battle.answer(q['view'], q['sizes'], q.get('stances'), q.get('changes') or ())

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
        s = self.engine.state; r = lambda v: [round(float(x), 4) for x in v]; way = lambda d: (12 - d) % 8 / 8 if s.part == WORLD else WAYS[d % 4]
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
            people.append([p['id'] & 0xfff, *r(p['pos']), way(p['dir']), round(float(p.get('scale', 1.0)), 3), round(float(p['col'][3]), 3), [*p.get('sleeping_rot', (0.0, 0)), round(float(s.sleeping_height), 4)] if p.get('sleeping') else None,
                           p.get('shadow', True) is not False])
        me = s.sprites.get(0); line = [p['id'] & 0xfff for slot, p in sorted(s.sprites.items()) if slot < PARTY and p['pos'] is not None and p.get('visible', True)]
        return {'line': line, 'map': s.game_map, 'part': s.part, 'chapter': struct.unpack('<I', self.memory('_ZN6status7g_StoryE', 4, 4))[0] - FIRST_CHAPTER.get(self.key, 0), 'music': s.music, 'tint': r(s.tint),
                'top': r(s.top_background) if s.top_background else None, 'bottom': r(s.bottom_background) if s.bottom_background else None,
                'me': r(me['pos']) + [way(me['dir'])] if me and me['pos'] else None, 'people': people, 'objects': objects, 'event': event,
                'links': self.changed(), 'places': self.places() if s.part == WORLD else []}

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
