"""What a map of Dragon Quest IV holds at a moment of the game, from the game's own engine (the hub's Maps tab): a process
apart, `python -m ports.dq456.core.map_state <the APK files' folder> <a folder of its own>`, which answers each line of JSON it reads by one:

  {log: an adventure log (data<n>.dat), map: a map or world<n>, at: the exit arrived by (none: its first; go false: the log is there),
   step, time: as at this step of the story and time of day (1 dawn, 2 day, 3 evening, 4 night; none: as the log has them)}
  -> {map, chapter, music, tint, top, bottom (colours of the sky, or none), me: [x, y, z, way], people: [[sheet, x, y, z, way,
      scale, opacity, lying: [its turn, its quarter, its height] or none, shadow]], objects: {object: {on, anim, pos, rot, alpha}}, event, links: [[exit or place of a world, kind
      (0, 4: none; 1, 3, 13, 14: a map; 2: a world), where, the map it is on, the one it leads to]], places: [those of a world shown]}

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
PLACES, PLACES_COUNT, PLACE_SIZE = 0x170, 0x1A0, 10          # FieldData: + 3 n a place shown, its rows (+ 2 its number), how many
LINK, LINK_SIZE = 8, 0x30                                    # cmn::ExtraMapLink: + 0 how many, + 8 each: + 0 its exit, + 4 where, + 0x18 its kind, + 0x1c the map it is on, + 0x26 the one it leads to


class Worker:
    def __init__(self, apk, folder):
        os.environ['DQ_GAME'] = 'dq4'
        from ports.dq456.core import engine as ENGINE
        from ports.dq456.debug import catalog as CAT
        self.ENGINE, self.CAT, self.apk = ENGINE, CAT, apk
        self.folder = folder
        self.engine = self.loaded = self.battle = None                                       # (battle: the monsters', an engine of its own)

    def start(self):
        self.engine = self.ENGINE.Engine(self.apk, self.folder, self.folder)
        self.engine.core.read_only = True                                                     # (the game's auto-save)
        fs = self.engine.core.fs
        self.links = self.CAT.map_links(fs.names[self.CAT.MAP_LINK].read(self.CAT.MAP_LINK))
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
            obj, fn = CAT.GO_TO_FIELD['dq4']; where = core.malloc(16); core.uc.mem_write(where, bytes(16))
            todo = [lambda: core.call(core.export(fn), core.export(obj), (at or 0) & CAT.SYMBOL_MASK['dq4'], where, label=fn)]
        else:
            obj, fn = CAT.GO_TO_EXIT['dq4']; key = self.entrances.get(name, -1) if at is None else at
            todo = [lambda: core.call(core.export(fn), core.export(obj), core.cstr(name.encode()), key & 0xffffffff, label=fn)]
        def calls(): now = list(todo); todo.clear(); return now
        e.step_calls = calls; e.state.object_cmds = []
        for _ in range(LOADED):
            e.step(0, 0)
            if not todo and (e.state.part == WORLD if world else e.state.loaded_maps > before): break
        e.step_calls = None

    def view(self, q):
        from ports.dq456.core import battle_view
        if self.engine is None or self.battle is None: self.start(); self.run(SETTLED); self.battle = battle_view.View(self.engine, self.CAT); self.battle.start()
        return self.battle.answer(q['view'], q['sizes'], q.get('stances'), q.get('changes') or ())

    def answer(self, q):
        if 'view' in q: return self.view(q)
        if self.engine is None or self.battle is not None: self.start(); self.battle = None
        e = self.engine; name = q['map']
        self.load(q['log'])
        if q.get('step') is not None:
            self.memory_clear('_ZN6status10g_AreaFlagE', 128)                                 # (the containers: none taken)
            self.call(self.CAT.SET_EVENT_FLAG, q['step']); self.call(self.CAT.SET_EVENT_PARTY, q['step'])
        if q.get('time') is not None: self.call('_ZN6status11StageStatus11setTimeZoneE9TIME_ZONE', e.core.export('_ZN6status7g_StageE'), q['time'])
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
            people.append([p['id'], *r(p['pos']), way(p['dir']), round(float(p.get('scale', 1.0)), 3), round(float(p['col'][3]), 3), [*p.get('sleeping_rot', (0.0, 0)), round(float(s.sleeping_height), 4)] if p.get('sleeping') else None,
                           p.get('shadow', True) is not False])
        me = s.sprites.get(0); links = []
        g = self.memory('_ZN3cmn14g_extraMapLinkE', LINK)
        for i in range(min(struct.unpack_from('<I', g)[0], 45)):
            d = self.memory('_ZN3cmn14g_extraMapLinkE', LINK_SIZE, LINK + LINK_SIZE * i); text = lambda at: d[at:at + 10].split(b'\0')[0].decode('latin1')
            links.append([struct.unpack_from('<I', d)[0], struct.unpack_from('<I', d, 0x18)[0], struct.unpack_from('<I', d, 4)[0], text(0x1c), text(0x26)])
        return {'map': s.game_map, 'part': s.part, 'chapter': struct.unpack('<I', self.memory('_ZN6status7g_StoryE', 4, 4))[0], 'music': s.music, 'tint': r(s.tint),
                'top': r(s.top_background) if s.top_background else None, 'bottom': r(s.bottom_background) if s.bottom_background else None,
                'me': r(me['pos']) + [way(me['dir'])] if me and me['pos'] else None, 'people': people, 'objects': objects, 'event': event,
                'links': links, 'places': self.places() if s.part == WORLD else []}

    def places(self):
        core = self.engine.core; at = self.call('_ZN10FieldStage12getSingletonEv')
        rows, n = struct.unpack('<Q', core.mem(at + PLACES, 8))[0], struct.unpack('<i', core.mem(at + PLACES_COUNT, 4))[0]
        return [struct.unpack('<H', core.mem(rows + PLACE_SIZE * i + 2, 2))[0] for i in range(max(0, min(n, 114))) if core.mem(at + 3 * i, 1)[0]]


def main():
    out = os.fdopen(os.dup(1), 'w', encoding='utf-8'); os.dup2(2, 1)                          # (the engine's own messages: not in the answers)
    note = lambda text: print(time.strftime('%H:%M:%S'), text, file=sys.stderr, flush=True)
    note('started')
    w = Worker(*sys.argv[1:3]); note('modules read')
    try: w.start(); note('engine ready')
    except Exception as ex: note('engine: %r' % ex); w.engine = None
    for line in sys.stdin:
        q = json.loads(line); note('asked %s' % q.get('map', q.get('view')))
        for _ in range(2):                                                                   # (an engine that stopped: another one, once)
            try: a = w.answer(q); break
            except Exception as ex: a = {'error': '%s: %s' % (type(ex).__name__, str(ex).splitlines()[0] if str(ex) else '')}; w.engine = None; note(ex)
        out.write(json.dumps(a) + '\n'); out.flush(); note('answered')


if __name__ == '__main__': main()
