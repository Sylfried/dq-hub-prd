"""Export of the name entry keyboard (InputName, the "Enter a name" screen of a new adventure): the game's own InputName.Setup, SetLanguage and SetMode run
under Unicorn, as the Make_* window builders (layout.py); the objects they build are read back in the same node format.

InputName is a MonoBehaviour with a camera of its own: the letter grid scrolls inside a viewport of the screen (Setup: Camera.WorldToScreenPoint of two
heights; the grid's top row sits just under its top edge). What is exported:
- type: the nodes (frames, name line, tabs, letter cells and their labels, scroll knob, function buttons, OK, back), in the format of a window type of
  ui_layout.json (the three frames get their frameData mesh: Setup builds them with MenuParts.CreateBuildFrameParts);
- roles: node id -> role ('frame', 'name', 'tab', 'cell', 'knob', 'function', 'ok', 'back') and the button's number;
- frames: [node id, frameData number] (the upper frame's number + mode is the frame of mode `mode`: SetMode, `add w1, w20, #0x11f` in DQ IV);
- viewport: [bottom, top] of the grid's viewport (interface units, 800 high), letter sets (lower case then upper case) and the function labels.

Usage: python input_name.py output.json   (variables DQ_IL2, DQ_META, DQ_FRAME as in layout.py)"""
import sys, json, re, struct
import scene as S, runall2 as R, menusys as M, tracer as t, reloc as rl, addresses as A
T = S.T
r4 = lambda x: round(float(x), 4)

METHODS = {sg['name']: a for a, sg in t.SIG.items() if sg['cls'] == 'InputName'}
OBJLIST = {sg['name']: a for a, sg in t.SIG.items() if sg['cls'] == 'UnityOBJList'}
F = lambda name: A.field('InputName', name)


def real_strings():
    """The string literals as .NET strings in memory (MakeDispName reads its argument's characters)."""
    for slot, text in rl.S.items():
        v = T.u(slot, 8)
        if v and v in T.obj: continue
        o = T.alloc(0x18 + 2 * len(text) + 16); T.w(o + 0x10, len(text), 4); T.uc.mem_write(o + 0x14, text.encode('utf-16-le'))
        T.obj[o] = len(T.obj) + 1; T.strs[o] = text; T.w(slot, o)


def chars(arr):
    n = T.u(arr + 0x18, 8)
    return bytes(T.uc.mem_read(arr + 0x20, 2 * n)).decode('utf-16-le')


def items(lst):
    if not lst: return []
    arr, n = T.u(lst + 0x10, 8), T.u(lst + 0x18, 4)
    return [T.u(arr + 0x20 + 8 * i, 8) for i in range(n)] if arr else []


def export():
    real_strings()
    T.REAL = re.compile(T.REAL.pattern[:-1] + r'|InputName\.(MakeNameButton|SetMode|SetLanguage|SetVisible|MakeDispName))')
    errors = {'cctor': T.run(METHODS['cctor'])}
    obj = T.new_obj(M.klass_of(T, 'InputName'))
    go = T.newU('GameObject', 'UnityEngine.GameObject', comps=[obj], name='InputName', tr=0, active=True); T.tr_of(go)
    T.U[obj] = dict(kind='InputName', id=T.obj[obj], go=go)
    errors['ctor'] = T.run(METHODS['ctor'], [obj])
    uol = T.new_obj(M.klass_of(T, 'UnityOBJList')); T.run(OBJLIST['ctor'], [uol])
    keep = set(T.U)
    errors['Setup'] = T.run(METHODS['Setup'], [obj, uol])
    frames_no = [dict(e['args'])['frameNo'] for e in T.log if e['kind'] == 'enter' and e['name'] == 'MenuParts.CreateBuildFrameParts']
    heights = [e['args'][1][1][2] for e in T.log if e['kind'] == 'call' and e['name'] == 'Camera.WorldToScreenPoint']
    errors['SetLanguage'] = T.run(METHODS['SetLanguage'], [obj, 1, 8])
    errors['SetMode'] = T.run(METHODS['SetMode'], [obj, 0])
    st = R.statics(T, 'InputName')
    letters = chars(T.u(st + F('C_ALPHABET'), 8)); accents = chars(T.u(st + F('C_AA'), 8))
    etc = T.u(st + F('C_ALPHABET_ETC'), 8); labels = [T.read_cs(T.u(etc + 0x20 + 8 * i, 8)) for i in range(T.u(etc + 0x18, 8))]
    gos = {o: u for o, u in T.U.items() if u['kind'] == 'GameObject' and o not in keep}
    gid = {o: u['id'] for o, u in gos.items()}
    go_of = lambda comp: T.U[comp]['go'] if comp in T.U and 'go' in T.U[comp] else comp
    nodes = []
    for o, u in gos.items():
        tr = u['tr']; parent = T.U[tr]['parent']
        n = dict(id=u['id'], par=gid.get(T.U[parent]['go']) if parent else None, pos=[r4(x) for x in T.world(tr)], scale=[r4(x) for x in T.pscale(tr)], act=bool(u.get('active', True)))
        for c in u['comps']:
            cu = T.U[c]
            if cu['kind'] == 'MeshFilter' and cu.get('mesh'):
                m = T.U[cu['mesh']]
                if m['vtx']: n['mesh'] = dict(vtx=[[r4(v[0]), r4(v[2])] for v in m['vtx']], uv=[[r4(x) for x in v] for v in m['uv']], sub={str(k): v for k, v in m['tris'].items()})
            elif cu['kind'] == 'MeshRenderer':
                n['mats'] = [dict(sheet=T.U[mm].get('sheet'), part=T.U[mm].get('part'), color=T.U[mm].get('color')) for mm in cu.get('mat', []) if mm in T.U]
            elif cu['kind'] == 'TextMesh':
                n['text'] = {k: v for k, v in cu.items() if k not in ('kind', 'id', 'go')}
            elif cu['kind'] == 'MenuParts':
                n['parts'] = dict(nowParts=T.u(c + 0x20, 4, True), buttonId=T.u(c + 0x48, 2, True), gamepad=T.u(c + 0x4a, 2, True))
        nodes.append(n)
    roles = {}
    frame_parts = [p for p in (T.u(obj + F('m_upframe'), 8),) if p]
    frame_nodes = [n['id'] for n in nodes if n.get('mats') and n['mats'][0].get('sheet') == 0 and 'mesh' not in n and n.get('parts')]
    frames = [[i, no] for i, no in zip(frame_nodes, frames_no)]
    for i, _no in frames: roles[str(i)] = dict(role='frame')
    upper = gid.get(go_of(frame_parts[0])) if frame_parts else None
    name = gid.get(go_of(T.u(obj + F('m_text'), 8)))
    if name: roles[str(name)] = dict(role='name')
    for k, p in enumerate(items(T.u(obj + F('m_chars'), 8))):
        if p: roles[str(gid[go_of(p)])] = dict(role='cell', no=k)          # (a cell of no letter of the first set: none)
    knob = gid.get(go_of(T.u(obj + F('m_nobu'), 8)))
    if knob: roles[str(knob)] = dict(role='knob')
    for p in items(T.u(obj + F('m_etc'), 8)):
        i = gid.get(go_of(p))
        if i is None or str(i) in roles: continue
        b = T.u(p + 0x48, 2, True)
        roles[str(i)] = dict(role='tab' if b in (1, 2) else 'ok' if b == len(labels) else 'back' if b == len(labels) + 1 else 'function', no=b)
    by_id = {n['id']: n for n in nodes}
    for n in nodes:                                                          # (each label: the text node under its button)
        if n.get('text') is not None and n['par'] is not None and str(n['par']) in roles: roles.setdefault(str(n['id']), dict(role='label', of=n['par']))
    for i, no in frames:                                                     # (the frames' meshes: frameData, as CreateBuildFrameParts builds them)
        by_id[i]['frame'] = no
    return dict(type=dict(name='InputName', nodes=nodes, parts=[], params=[], codes=[]), roles=roles, frames=frames, upper=upper,
                viewport=sorted(r4(h) for h in heights), letters=letters, accents=accents, labels=labels, max=T.u(obj + F('m_max'), 4),
                tab_size=(by_id[name]['text'] or {}).get('tabSize') if name else None, errors={k: v for k, v in errors.items() if v})


if __name__ == '__main__':
    out = export()
    json.dump(out, open(sys.argv[1], 'w', encoding='utf-8'))
    rl_ = out['roles']
    print('nodes', len(out['type']['nodes']), 'roles', {r: sum(1 for v in rl_.values() if v['role'] == r) for r in {v['role'] for v in rl_.values()}},
          'frames', out['frames'], 'viewport', out['viewport'], 'labels', out['labels'], 'errors', out['errors'])
