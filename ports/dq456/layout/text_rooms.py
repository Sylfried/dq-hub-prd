"""Writes ui_text_rooms.json in the cache of the game (paths.py; game: DQ_GAME): {"gen", "texts": {key: [place]}, "lists": {file: [place]}}, the windows and cells that show each menu
text and the room it has there; lists: the files whose texts the game chooses (items, characters, monsters...), shown in the same places. The translator of the hub draws each text at that
size and marks what does not fit.

Which text shows where: text_places.json (numbers only, read in the engine by tools/dq456/text_places.py). The room: that of the cell's text node in the player's own ui_layout.json
(ui_il2cpp/generate_ui.py).
Usage: python ports/dq456/layout/text_rooms.py [cache_folder]"""
import json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.abspath(os.path.join(HERE, '..', '..', '..')))
GEN = 3                                                  # (a file of an older version is written again)
CHURCH = 66                                              # Make_ChurchRoot
EDGE, ROW, NUMBER = 240, 8, 70                           # half the screen's width; what a row's cells may differ by; the room kept for a number written up to its right


def current(cache):
    """The file this version writes is in the game's cache."""
    try:
        with open(os.path.join(cache, 'ui_text_rooms.json'), encoding='utf-8') as f: return json.load(f).get('gen') == GEN
    except (OSError, ValueError): return False


class Rooms:
    """The room of a window's cell, in the menus' font pixels (SE-GARRIR, at the cell's character size): from the text's anchor point to the edges of the button plate that holds it (part 7,
    as ui_menu.Render._plate_x), else of the smallest frame or plate that holds it, else of the screen; no further than the texts of the same row."""
    def __init__(self, cache):
        import pyglet
        pyglet.options['shadow_window'] = False
        from ports.dq456.menus import ui_menu as U
        self.U, self.win = U, {}
        self.ml = U.PageLayout(os.path.join(cache, 'ui_layout.json'), os.path.join(cache, 'ui_frameData.bin'))
        g = os.path.join(cache, 'ui_garrir.json')
        self.font = json.load(open(g, encoding='utf-8')) if os.path.exists(g) else None

    def window(self, typ):
        """The window and its text nodes: {cell: node}."""
        if typ not in self.win:
            w = self.U.Window(self.ml, typ); cells = {}
            if w.church: w._church(0)                        # (its buttons, made by the game's own code)
            for cell, p in w.params.items():
                ib = None if 'custom' in p else w._ib(p)[1]
                node = w.N.get(ib.get('go')) if ib and ib.get('k') == 'text' else None
                if node and node['text'] is not None: cells[cell] = node
            self.win[typ] = w, cells
        return self.win[typ]

    def __call__(self, typ, cell):
        if str(typ) not in self.ml.types: return None
        win, cells = self.window(typ)
        node = cells.get(tuple(cell))
        if not node: return None
        tx = node['text']; xa, za = node['pos'][0], node['pos'][2] - self.ml.hdr['lang']['dy']
        u = tx['characterSize'] * 0.1; col = tx['anchor'] % 3; boxes = []
        for o in win.N.values():
            if o is node or not o['vtx'] or not o['mats']: continue
            xs = [o['pos'][0] + v[0] for v in o['vtx']]; zs = [o['pos'][2] + v[1] for v in o['vtx']]
            if min(xs) <= xa <= max(xs) and min(zs) <= za <= max(zs):
                plate = o['mats'][0].get('part') == 7 and o['buttonId'] is not None
                boxes.append((not plate, (max(xs) - min(xs)) * (max(zs) - min(zs)), min(xs), max(xs), min(zs), max(zs)))
        cell_only, _, x0, x1, z0, z1 = min(boxes) if boxes else (True, 0, -EDGE, EDGE, za, za)
        for o in cells.values():                         # the other texts of its row
            x = o['pos'][0]; side = o['text']['anchor'] % 3
            if o is node or abs(o['pos'][2] - node['pos'][2]) >= ROW or abs(x - xa) < 1 or not x0 <= x <= x1: continue
            if x > xa and side != 2: x1 = min(x1, x if side == 0 else (x + xa) / 2)
            elif x > xa and col != 2: x1 = min(x1, max(x - NUMBER, (x + xa) / 2))
            elif x < xa and side != 0: x0 = max(x0, x if side == 2 else (x + xa) / 2)
        w = {0: x1 - xa, 1: 2 * min(xa - x0, x1 - xa), 2: xa - x0}[col]
        if w <= 0 or not u: return None
        r = {'kind': 'cell' if cell_only else 'button', 'align': col, 'width': round(w / u, 1), 'height': round((z1 - z0) / u, 1)}
        if self.font and not cell_only:                  # lines that fit in the plate: the first one's full height, then a line step each
            step = self.font['lineSpacing'] * tx['lineSpacing']; full = self.font['ascent'] - self.font['descent']
            r['lines'] = max(1, int((r['height'] - full) // step) + 1)
        return r

    def places(self, where, button=None):
        """The places of a text, from the table's [window type, cell id (none: any of its rows), cell number]; `button`: which of the church's it is on, its buttons not all as wide."""
        out = []
        for typ, i, no in where:
            if str(typ) not in self.ml.types: continue
            if typ == CHURCH and i is None: i = button
            name = self.ml.types[str(typ)].get('name', '').replace('Make_', '').split('(')[0]
            for cell in ([(i, no)] if i is not None else sorted(c for c in self.window(typ)[1] if c[1] == no)):
                room = self(typ, cell)
                if room and not any(p['type'] == typ and p['width'] == room['width'] for p in out): out.append({'window': name, 'type': typ, 'cell': list(cell), **room})
        return out


def main():
    from ports.dq456 import paths as CH
    cache = sys.argv[1] if len(sys.argv) > 1 else CH.FOLDERS.cache
    table = json.load(open(os.path.join(HERE, 'text_places.json'), encoding='utf-8'))[CH.FOLDERS.game]; rooms = Rooms(cache)
    church = sorted((k for k, v in table['texts'].items() if [CHURCH, None, 0] in v), key=lambda k: int(k.split('#')[1]))          # (its services, in the order of their texts)
    found = {t: {k: p for k, p in ((k, rooms.places(v, church.index(k) if k in church else None)) for k, v in table[t].items()) if p} for t in ('texts', 'lists')}
    with open(os.path.join(cache, 'ui_text_rooms.json'), 'w', encoding='utf-8') as f: json.dump({'gen': GEN, **found}, f, indent=0)
    print('ui_text_rooms.json: %d texts, %d lists' % (len(found['texts']), len(found['lists'])))


if __name__ == '__main__':
    main()
