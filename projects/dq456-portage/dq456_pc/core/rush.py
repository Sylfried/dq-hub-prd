"""The hub's battles (its Bestiary's: as Dragon Warrior's, the port fighting them; --hub-battles): one monster (a duel: no points, the party dead noted for the hub,
progress.json "duels"; running away costs nothing) or a rush of the monsters and bosses chosen there (its order, its healing, endless or not), from the adventure log the hub loads (--slot);
the port closes once they are over (back to the hub).

- A monster: its encounter row (forceBrew) with that monster alone (Engine.force_next); a boss: its own fight (FIGHTS), in its own scenery (the event battle map of the map where it is
  fought: param_map_floor.dat, set by StageStatus::setBtlMapName before the fight).
- As "Who wants to be a millionaire" (hub/bonus.py, hub/web/battles.js): the battle at position k gives 5 x k points; every 5 battles a step secures them and asks
  whether to go on (stopped there: all of them); at its end, all of them; the party wiped out, or running away (given up): half of what the last step secured. The party healed before each
  battle: half the points; at each step: three quarters; never: all of them; as the player chooses (asked between two battles, 5 points at first, 5 more every 5
  battles, paid with the points left the hub gives: progress.json "rush" "heals"): all of them. Shuffled: half as much again. An adventure where a cheat was used wins none. (progress.json "rush")
- A monster that runs away: the battle passed (the Dragon Warrior hub's rule).
- No usual defeat penalty: the state from before the lost battle comes back (the game's church and its lost gold never happen), the rush is over.
"""
import random, re

STEP, GAIN, RANDOM_PCT = 5, 5, 150
HEALS = {'none': 100, 'five': 75, 'each': 50, 'choice': 100}
HEAL_PRICE = 5
# the boss fights (randomizer/encounters.py BOSS_ROWS, in the story's order): (EncountData row, the boss's monster, the map where its script starts it)
BOSS_FIGHTS = ((157, 179, 'tab1b'), (158, 35, 'mcout2'), (170, 180, 'cef1c'), (172, 192, 'dhb2a'), (173, 191, 'tcf5'), (174, 190, 'zaout'), (175, 181, 'cbf2'),
               (176, 194, 'djb3'), (177, 193, 'mqtf3'), (179, 188, 'cmf3b'), (180, 143, 'snb2'), (182, 147, 'spf1'), (183, 146, 'sqf4'), (184, 144, 'sob1'),
               (185, 174, 'srout'), (243, 300, 'dpout'), (241, 304, 'cjf2a'))
DQ5_FIGHTS = ((143, 225, 'caout1'), (144, 226, 'dcout'), (145, 227, 'dcout'), (150, 61, 'xbb1b2a'), (152, 64, 'cbf4'), (155, 67, 'dfb4b'), (156, 76, 'djb3'), (161, 141, 'tbout'),
              (162, 165, 'tbout'), (163, 17, 'tbf10c'), (164, 228, 'tdoutev2'), (165, 82, 'teb2'), (166, 87, 'teb3d'), (169, 88, 'xb2f1c'), (171, 230, 'xb2b3'), (173, 235, 'dnout2'),
              (175, 231, 'dnboss'), (176, 232, 'dnboss'), (184, 229, 'dob5'))
DQ6_FIGHTS = ((121, 200, 't01uf3'), (122, 201, 't01uout'), (123, 202, 'd03db4'), (124, 203, 'd04ub5'), (125, 204, 't02df1'), (126, 205, 's01dout'), (127, 207, 'd06ub7'), (128, 208, 'c00df3'),
              (129, 209, 'c00df1c'), (130, 210, 'c00df2d'), (131, 211, 'c00df2d'), (132, 212, 'm08dout'), (134, 213, 'c08dout'), (133, 215, 'c08df1a'), (135, 216, 'c08df1c'), (139, 217, 'd11uf1'),
              (140, 218, 'd13db2a'), (141, 219, 'd13db3a'), (142, 220, 'd13db4a'), (143, 221, 't03uf6'), (144, 222, 'd08db2b'), (156, 223, 'm01dm4f1'), (157, 224, 'm01dm4f1'), (182, 225, 'm01dm4f1'),
              (158, 226, 's22df1'), (160, 227, 'c09df3f5'), (161, 228, 'c09df3f5'), (164, 229, 's18mout'), (165, 230, 'm20mout'), (166, 231, 'm20mb2b'), (167, 233, 'm20mb2b'), (168, 232, 'm20mout'),
              (169, 234, 'm20mf3b'), (170, 236, 's23mev'), (171, 238, 'c06mf6'), (174, 246, 'd18ub1b'))
FIGHTS = {'dq4': BOSS_FIGHTS, 'dq5': DQ5_FIGHTS, 'dq6': DQ6_FIGHTS}
FLOOR = 'param/param_map_floor.dat'                       # rows of 42 bytes: 12 of the map's settings, its name (8), its battle map (11), its event battle map (11)


def points(done, heal, shuffled=False):
    """What `done` battles have won (5 x 1 + 5 x 2 + ...), by the healing and the order (hub/bonus.py rush_points)."""
    return GAIN * done * (done + 1) // 2 * HEALS[heal] * (RANDOM_PCT if shuffled else 100) // 10000


def kept(done, outcome, heal, shuffled=False):
    """What a rush gives: all it won at its end or stopped at a step, else half of what its last step secured (hub/bonus.py rush_kept)."""
    if outcome == 'out': return points(done // STEP * STEP, heal, shuffled) // 2
    return points(done, heal, shuffled)


def heal_price(done):
    """What healing the party after `done` battles costs (hub/bonus.py rush_heal)."""
    return HEAL_PRICE * (1 + done // STEP)


def fights():
    """The boss fights of the game played."""
    from dq456_pc import games as GM
    return FIGHTS.get(GM.profile().key, ())


def scenery_v2(fs, key, game_map):
    """`scenery` in DQ V / VI: the rows of <game>ds_floor_list.dat (the map's name at + 4) and <game>ds_floor_param.dat (its battle map's number, the event one's), <game>ds_battle_map.dat their names."""
    from dq456_pc.debug.catalog import BATTLE_MAPS, FLOOR_BATTLE, FLOOR_LIST, FLOOR_PARAM, level_rows
    rows = lambda n: level_rows(fs.names[n % key].read(n % key)); text = lambda b: b.split(b'\0')[0].decode('ascii', 'replace')
    maps = {r[3]: text(r[4:]) for r in rows(BATTLE_MAPS) if len(r) > 4}
    own, event = FLOOR_BATTLE[key]
    prm = next((p for r, p in zip(rows(FLOOR_LIST), rows(FLOOR_PARAM)) if text(r[4:]) == game_map), None)
    return next((n for n in (maps.get(prm[event]), maps.get(prm[own])) if n and n.startswith('btl')), None) if prm is not None else None


def scenery(fs, game_map):
    """The battle map of a map's fights (its event one, else its own), or None (an outdoor map: the game's own by the land)."""
    from dq456_pc import games as GM
    if GM.profile().key != 'dq4':
        try: return scenery_v2(fs, GM.profile().key, game_map)
        except Exception: return None
    try: data = fs.open(FLOOR)
    except Exception: return None
    i = next((m.start() for m in re.finditer(re.escape(game_map.encode()) + rb'\x00', data) if (m.start() - 6) % 42 == 0), None)
    if i is None: return None
    names = [data[i + 8 + 11 * k:i + 19 + 11 * k].split(b'\x00')[0].decode('latin-1') for k in (0, 1)]
    for n in (names[1], names[0]):
        if n.startswith('btl'): return n
    return None


class Rush:
    """A rush under way: its battles, where it is, what it won."""

    def __init__(self, fights, heal='none', shuffled=False, cheated=False, endless=False, duel=False, left=0):
        self.fights, self.pool, self.heal, self.shuffled, self.cheated, self.endless, self.duel = list(fights), list(fights), heal, shuffled, cheated, endless, duel
        self.done = 0; self.outcome = None; self.asking = False; self.dead = False
        self.left = left; self.healing = False; self.healed = False          # (the points left to pay with; whether to heal: to answer; answered yes)

    def next(self):
        """The next battle (row, map), or None (over, or waiting for the step's answer)."""
        if self.outcome is not None or self.asking or self.healing or self.done >= len(self.fights): return None
        return self.fights[self.done]

    def heals_now(self):
        """The party healed before the next battle."""
        return self.healed or self.heal == 'each' or (self.heal == 'five' and self.done % STEP == 0 and self.done > 0)

    def won(self):
        """A battle passed: at a step (not the last battle), the rush asks whether to go on."""
        self.done += 1
        if self.duel: self.outcome = 'end'; return
        if self.done >= len(self.fights):
            if not self.endless: self.outcome = 'end'; return
            more = list(self.pool); random.shuffle(more); self.fights += more          # (endless: the list again, shuffled)
        if self.done % STEP == 0: self.asking = True
        self.healed = False; self.healing = self.heal == 'choice' and self.left >= heal_price(self.done)

    def heal_answer(self, yes):
        """The healing offered taken or not; what it cost."""
        if not self.healing: return 0
        self.healing = False
        if not yes: return 0
        self.healed = True; self.left -= heal_price(self.done)
        return heal_price(self.done)

    def go_on(self): self.asking = False

    def stop(self):
        if self.asking: self.outcome = 'stop'; self.asking = False

    def lost(self, dead=False): self.outcome = 'out'; self.dead = dead

    def ended(self, report):
        """A battle of it over (core/history.py's report): won, or every monster gone (they ran away): passed; else over, the party dead or not (it ran away)."""
        gone = bool(report.get('enemies')) and all(e['defeated'] + e.get('fled', 0) + e.get('vanished', 0) >= e['total'] for e in report['enemies'])
        if report.get('outcome') == 'victory' or (report.get('outcome') == 'escape' and gone): self.won()
        else: self.lost(report.get('outcome') == 'defeat')

    def gained(self):
        """Its points once over (none for an adventure with a cheat)."""
        return 0 if self.cheated or self.duel or self.outcome is None else kept(self.done, self.outcome, self.heal, self.shuffled)

    def secured(self):
        """What a stop now would keep, and what losing would."""
        return points(self.done, self.heal, self.shuffled), kept(self.done, 'out', self.heal, self.shuffled)


FINAL = {'dq4': (210, 306, 307, 308, 309)}               # the last forms of DQ IV's last bosses (BattleExecEvent03 and 13: their own music)


def from_hub(plan, cheated=False):
    """The hub's battles (its file, --hub-battles: {"fights": [{"monster", "row", "scenery", "chosen"}], "scenery", "heal", "random", "endless", "duel", "points": those left, "groups"}) as a Rush,
    already in the hub's order; a boss of BOSS_FIGHTS: its own fight, in its own scenery unless the hub gives one ("chosen": a fight's; "scenery" of the plan: every fight's). "groups" (its rush's
    enemies): true, a monster in a group its row draws (a fight (row, None, monster, scenery, True)); false, a boss alone too; none (a duel): a monster alone. None for a plan with no fight."""
    bosses = {boss: (row, game_map) for row, boss, game_map in fights()}
    found = []
    for f in plan.get("fights") or ():
        try: monster = int(f["monster"])
        except (KeyError, TypeError, ValueError): continue
        scenery = f.get("chosen") or plan.get("scenery") or None
        if monster in bosses: found.append(bosses[monster] + ((monster, scenery) if plan.get("groups") is False else (None, scenery) if scenery else ()))
        elif isinstance(f.get("row"), int) and f["row"] >= 0: found.append((f["row"], None, monster, scenery or f.get("scenery") or None) + ((True,) if plan.get("groups") else ()))
    if not found: return None
    heal = plan.get("heal") if plan.get("heal") in HEALS else 'none'
    left = plan.get("points")
    return Rush(found, heal, bool(plan.get("random")), cheated, bool(plan.get("endless")), bool(plan.get("duel")), left if isinstance(left, int) else 0)
