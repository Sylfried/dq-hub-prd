"""Choose or impose the engine state for the real-engine tests.

The saves read by the tests are the player's (`DQ_SAVES`): their content changes as soon as the player plays. A test that hard-codes
"save 1 is at chapter 1, map `mak1f1`, party Ragnar + Doc" breaks without any port defect being at fault
(20 failures and 6 errors in 7 files, all due to this one drift: save 1 had moved on to chapter 2).

Two ways to avoid it, in this order of preference:

1. **impose the wanted state** (`force_chapter`): the test no longer depends on any save. Measured: from save 1
   (chapter 2), `force_chapter(m, 1)` then `start_town('taf1')` gives back exactly packets 17 [1040, 1863] and 16 0x0c000508 of the
   lying-down soldier, which chapter 2 does not have;
2. **choose the save that fits** (`pick_save`) when the state cannot be imposed (the party's position, the world time), and
   **skip with a message saying what was missing** rather than failing opaquely.

What must never again be hard-coded in a test: a save number, a map name, a chapter, the party size,
a character's row in a list, their HP.
"""
import struct
import unittest

SLOTS = (1, 2, 3, 4, 5)

G_STORY = '_ZN6status7g_StoryE'                  # status::g_Story: +4 = the chapter
G_STAGE = '_ZN6status7g_StageE'                  # status::g_Stage: +0xcc = the world time
SET_CHAPTER = '_ZN6status11StoryStatus10setChapterEi'
CLOCK = 0xcc
EVENING = range(1984, 2240)                      # the world time at which the game switches the scenery and tints to evening (measured: 1000 = day, 1984 and 2239 = evening, 2240 and 64 = night)


def chapter(eng):
    """The current chapter (1 to 9)."""
    c = eng.core; return struct.unpack('<I', c.mem(c.export(G_STORY) + 4, 4))[0]


def force_chapter(eng, n):
    """Sets chapter `n` (`StoryStatus::setChapter`), as the game does between two chapters. Does not change the party, which comes from the save."""
    c = eng.core; c.call(c.export(SET_CHAPTER), c.export(G_STORY), n)


def world_clock(eng):
    """The world time, 0 to 0xd3f."""
    c = eng.core; return struct.unpack('<i', c.mem(c.export(G_STAGE) + CLOCK, 4))[0]


def party(eng):
    """The party slots shown on screen (0 = the hero), in order."""
    return sorted(k for k in eng.state.sprites if k < 8)


def settle(eng, frames=250, limit=1500):
    """Lets the map load, closes the save's welcome message and gives control back to the player."""
    from dq456_pc.core import engine as ENGINE
    for _ in range(frames): eng.step(0, 0)
    n = 0
    while (eng.msg_visible or eng.active_menu() is not None) and n < limit:
        n += 1
        if n % 6 == 0: eng.step(ENGINE.A, ENGINE.A)
        else: eng.step(0, 0)
    for _ in range(40): eng.step(0, 0)
    return eng


def calm(eng, frames=200):
    """`settle`, then `frames` frames in which no message and no menu opens: the player has control (a save in the middle of a scripted scene shows its next message
    and does not fit). -> bool"""
    settle(eng)
    for _ in range(frames):
        eng.step(0, 0)
        if eng.msg_visible or eng.active_menu() is not None: return False
    return True


def shown_slot(apk, saves, frames, slots=SLOTS):
    """The number of the first save whose town is on screen `frames` engine frames after it is loaded (both fade planes open: the opening of a chapter keeps its text over
    black): for the window tests, which start a save by its number and take their pictures at fixed frames."""
    import tempfile
    from dq456_pc.core import engine as ENGINE
    def want(e):
        for _ in range(frames): e.step(0, 0)
        return e.state.part == ENGINE.PART_TOWN and e.state.fade['a'] == 0.0 and e.state.background_fade['a'] == 0.0
    return pick_save(lambda: ENGINE.Engine(apk, saves, tempfile.mkdtemp(prefix='sv_slot_')), want, 'a save whose town is on screen after %d frames' % frames, slots)[1]


def load_any(eng, slots=SLOTS):
    """Loads the first non-empty save: for a test that then imposes everything it cares about (chapter, map). -> its number."""
    for slot in slots:
        if eng.load_save(slot): return slot
    raise unittest.SkipTest('no readable save in DQ_SAVES')


def pick_save(make_engine, want, hint, slots=SLOTS):
    """Returns (engine, number) for the first save that `want(engine)` accepts, otherwise skips the test, saying what was missing.

    `make_engine()` returns a **new** engine on each attempt: reloading a save into an engine that has already been used leaves the state of the
    previous one (measured: after an empty save, the previous save's map is still in place). `want` receives the engine right
    after loading and brings it into the state it wants itself (`settle` is there for the common case).
    """
    tried = []
    for slot in slots:
        eng = make_engine()
        if not eng.load_save(slot):
            tried.append('%d : vide' % slot); continue
        ok = False
        try: ok = bool(want(eng))
        except Exception as e: tried.append('%d : %s' % (slot, type(e).__name__)); continue
        tried.append('%d : %s (%s, chapitre %d)' % (slot, 'convient' if ok else 'non', eng.state.game_map, chapter(eng)))
        if ok: return eng, slot
    raise unittest.SkipTest('no save of DQ_SAVES fits — it would need %s. Tried: %s' % (hint, ' ; '.join(tried)))


G_PARTY = '_ZN6status7g_PartyE'
PARTY_CLEAR, PARTY_ADD, PARTY_COUNT = '_ZN6status11PartyStatus5clearEv', '_ZN6status11PartyStatus3addEi', '_ZNK6status11PartyStatus8getCountEv'


def force_party(eng, *who):
    """Imposes the party composition (`status::PartyStatus`), by slots of `originalPlayer_`: 3 = Ragnar, 12 = Doc...

    The `originalPlayer_` registry holds all the characters of the game and does not depend on the save; only the party does. Imposing
    the party makes everything that follows from it deterministic: the list of characters in the menus and each one's row (measured:
    from save 1, clear + add(3) + add(12) gives back "Ragnar" row 2 and "Doc" row 3). -> the number of members.
    """
    c = eng.core; p = c.export(G_PARTY)
    c.call(c.export(PARTY_CLEAR), p)
    for k in who: c.call(c.export(PARTY_ADD), p, k)
    for _ in range(30): eng.step(0, 0)
    return c.call(c.export(PARTY_COUNT), p)


def enter_town(eng, name):
    """Loads the town `name` with the hero at its most obvious entrance, as the game sends him through a link (the debug panel's way, debug/catalog.py):
    `Engine.start_town` puts him at the map's origin (in the church of `mak1f1`: behind its counter). DQ IV."""
    from dq456_pc.debug import catalog as CA
    c = eng.core; links = CA.map_links(c.fs.names[CA.MAP_LINK].read(CA.MAP_LINK))
    obj, fn = CA.GO_TO_EXIT['dq4']
    c.call(c.export(fn), c.export(obj), c.cstr(name.encode()), CA.entrances(links).get(name, -1) & 0xffffffff, label=fn)


def world_map(eng):
    """`settle`, then the world map if the save is in a town (`Engine.start_field`: the hero in front of that place). -> True on the world map."""
    from dq456_pc.core import engine as ENGINE
    settle(eng, 200, 600)
    if eng.state.part != ENGINE.PART_FIELD: eng.start_field(); settle(eng, 200, 600)
    return eng.state.part == ENGINE.PART_FIELD
