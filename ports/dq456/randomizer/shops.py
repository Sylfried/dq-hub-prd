"""Randomizer, shops (the Dragon Warrior port's "Shops" setting): what the weapon, armour and item shops sell.

Where the game keeps them (read in libdq4core.so and the game files): `assets/param/param_map_shop_first.dat` and `param_map_shop_second.dat` (the game reads the second
one in its last part, status::ShopList::section_), a 4-byte header then entries of 4 bytes (u16 item, u16 price), loaded as they are (ShopList::shopDataFirst_ /
shopDataSecond_ point at the entries). A town has a block of 52 entries (param::ShopData*::getIndex: its first entry, from the two letters of its map's name); its shops
of each kind at fixed places in the block (ShopList::getDataIndex: kind 2 the weapons, entries 2 to 7; 3 the armour, 8 to 13; 4 the items, 14 to 19), a list ended by item 0.
ShopList::getShopCount, getShopItem and getShopPrice read them where the game opens a shop or shows a town's shops: the plan is written into the loaded entries before
(Engine._shop_hooks, at getDataIndex), the game's own lists put back for a game without it.

DQ V (GAMES): one file a generation (`assets/leveldata/dq5ds_shop_data_<1, 2, 3>.dat`: a 0x14-byte header, entries of 8 bytes: u32 price, u16 item), a block of 64 entries a town, its two halves
alike (the second one's shops); besides the three kinds, the shops that sell a bit of everything (entries 20 to 25); a half's last list is the casino's prizes, left alone, as are the T'n'T boards'
shops. The engine reads them in the file: Engine._randomizer_files. DQ VI: the same, one file.

Settings ('shops'): 0 unchanged; 1 shuffled, the lists of each kind given in the reversed order (the first shops sell what the last ones did), none keeping a list like
its own (the Dragon Warrior port's); 2 random, each shop's list drawn among what its kind sells anywhere, what it did not sell first (one that sold all of it: one less),
as long as its own, cheapest first. An item keeps the price a shop of the game sells it at. The same seed gives the same shops again.
"""
import random, struct

FILES = ('param/param_map_shop_first.dat', 'param/param_map_shop_second.dat')
HEADER, BLOCK, SLOTS = 4, 52, 6
KINDS = {'weapons': 2, 'armour': 8, 'items': 14}                  # the kind's first entry in a town's block
# each game's files, their header, an entry (its format, the item's place in it), a town's block, where its lists begin; DQ V: where the engine keeps the rows it read
GAMES = {'dq4': dict(files=FILES, header=HEADER, entry='<HH', item=0, block=BLOCK, kinds={k: (e,) for k, e in KINDS.items()}),
         'dq5': dict(files=tuple('leveldata/dq5ds_shop_data_%d.dat' % n for n in (1, 2, 3)), header=0x14, entry='<IHH', item=1, block=64,
                     kinds={'weapons': (2, 34), 'armour': (8, 40), 'items': (14, 46), 'general': (20, 52)}, kept=tuple('_ZN3dq55level9ShopData%d7binary_E' % n for n in (1, 2, 3))),
         'dq6': dict(files=('leveldata/dq6ds_shop_data.dat',), header=0x14, entry='<IHH', item=1, block=64,
                     kinds={'weapons': (2, 34), 'armour': (8, 40), 'items': (14, 46), 'general': (20, 52)}, kept=('_ZN3dq65level8ShopData7binary_E',))}
UNCHANGED, SHUFFLED, RANDOM = 0, 1, 2


def read(fs, key='dq4'):
    """The game's shops: [(file, entry of the list's first slot, kind, [(item, price)...])] in the files' order (the lists not empty), and {(file, entry): (item, price)}
    of every slot of the three kinds as the files have them."""
    G = GAMES[key]; size, block_size = struct.calcsize(G['entry']), G['block']
    shops, raw_slots = [], {}
    for f, name in enumerate(G['files']):
        raw = fs.open(name)
        n = (len(raw) - G['header']) // size
        for block in range(n // block_size):
            for kind, first in ((k, e) for k, places in G['kinds'].items() for e in places):
                e = block * block_size + first; got = []
                for i in range(SLOTS):
                    v = struct.unpack_from(G['entry'], raw, G['header'] + size * (e + i)); raw_slots[(f, e + i)] = (v[G['item']], v[1 - G['item']])
                for i in range(SLOTS):
                    if not raw_slots[(f, e + i)][0]: break
                    got.append(raw_slots[(f, e + i)])
                if got: shops.append((f, e, kind, got))
    return shops, raw_slots


def written(data, f, plan, key):
    """The bytes of the file number `f` with the plan's entries (DQ V: an entry's last two bytes stay)."""
    G = GAMES[key]; size = struct.calcsize(G['entry']); out = bytearray(data)
    for (g, e), (item, price) in plan.items():
        if g == f: struct.pack_into('<IH', out, G['header'] + size * e, price, item)
    return bytes(out)


def _same(a, b): return sorted(x for x, _p in a) == sorted(x for x, _p in b)


def _reversed(lists):
    """The lists in the reversed order, none keeping a list like its own: a shop that would gets the next one's (swapped)."""
    out = lists[::-1]
    for i in range(len(out)):
        if not _same(out[i], lists[i]): continue
        for j in list(range(i + 1, len(out))) + list(range(i)):
            if not _same(out[j], lists[i]) and not _same(out[i], lists[j]): out[i], out[j] = out[j], out[i]; break
    return out


def _drawn(own, kind_items, price, r):
    """A shop's list drawn among its kind (as long as its own): what it did not sell first; one that sold all of it: one less; cheapest first."""
    mine = [x for x, _p in own]
    fresh = [x for x in kind_items if x not in mine]
    if not fresh: take = r.sample(mine, max(1, len(mine) - 1))
    else:
        take = r.sample(fresh, min(len(mine), len(fresh)))
        take += r.sample(mine, len(mine) - len(take))
    return sorted(((x, price[x]) for x in take), key=lambda p: (p[1], p[0]))


def plan(shops, number, mode):
    """{(file, entry): (item, price)} of every slot of every list (0, 0 past a list's end)."""
    if mode == UNCHANGED: return {}
    r = random.Random(number * 31 + 7); out = {}
    price = {}
    for _f, _e, _k, got in shops:
        for x, p in got: price.setdefault(x, p)
    for kind in dict.fromkeys(k for _f, _e, k, _got in shops):
        mine = [s for s in shops if s[2] == kind]
        lists = [got for _f, _e, _k, got in mine]
        if mode == SHUFFLED: new = _reversed(lists)
        else:
            kind_items = sorted({x for got in lists for x, _p in got})
            new = [_drawn(got, kind_items, price, r) for got in lists]
        for (f, e, _k, _got), got in zip(mine, new):
            for i in range(SLOTS): out[(f, e + i)] = got[i] if i < len(got) else (0, 0)
    return out


_shops, _plans = {}, {}


def plan_for_code(code, fs):
    """{(file, entry): (item, price)} for a game's seed code: its shops, or the game's own (no randomizer, "Shops" unchanged); read once per game files."""
    from ports.dq456.randomizer import seed as SD
    from ports.dq456 import games as GM
    if id(fs) not in _shops: _shops[id(fs)] = read(fs, GM.profile().key) if GM.profile().key in GAMES else ([], {})
    shops, own = _shops[id(fs)]
    s = SD.parse(code) if code else None
    mode = s['options'].get('shops', UNCHANGED) if s else UNCHANGED
    key = (id(fs), s['code'] if s and mode else None)
    if key not in _plans:
        _plans[key] = dict(own)
        if s and mode: _plans[key].update(plan(shops, s['number'], mode))
    return _plans[key]
