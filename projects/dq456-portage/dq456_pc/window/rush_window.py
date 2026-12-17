"""The hub's battles in the window (core/rush.py): chained as soon as the party is free, each one the game's own (Engine.start_rush_battle) after the state was
kept (a lost battle: that state back, no penalty); at each step, the Esc menu's Rush page (there only then) asks whether to go on, and between two battles whether to heal
where the hub's choice is to ask; at their end, their points go
to the hub (progress.json "rush") and the port closes.

Shown in the hub's page (window/hub_stream.py): the page asks instead, and the port stays for other battles, each from the adventure log as it was loaded; a rush of DQ IV is fought in the
colosseum of its second chapter (ARENA: its map between two battles, with its music, its battle map).

The hub's viewer (a plan with "view", DQ IV): a battle against the sheet's monster alone, never fought (no window of the battle drawn, no key of the page sent to it); the page asks for
its actions ("act", each in turn, as the game plays them on its turn) and its next form ("phase" with "to": the game's own change of form, Engine.TRANSFORMS, or that form's battle).
Nothing of it is noted."""
import os
from dq456_pc import games as GM
from dq456_pc import paths as CH
from dq456_pc.core import engine as ENGINE
from dq456_pc.core import rush as RU
from dq456_pc.language import tr
from dq456_pc.persistence import savestates as SS

VIEW_KEPT = 5                       # the viewer's kept battles: raised when what they hold changes (5: a boss in its own fight, with its allies)

WAIT = 20                                         # engine steps between two battles (the return fade, the field shown again)
VIEW_WAIT = 900                                   # engine steps a viewer's battle may take to show (30 s of the game: its start, a boss's coming)
ARENA, ARENA_BATTLE, ARENA_WAIT = 'cccf2', 'btlcc1_d', 600          # the colosseum, its battle map; engine steps waited for there at most
HUB_QUIT = 90                                     # engine steps before the port closes after the hub's battles (its last message read)


class RushObserver:
    """Told of each battle finished (core/history.py observers): the rush's battle, its outcome."""
    def __init__(self, window): self.w = window

    def message(self, mid): pass

    def battle(self, report, engine=None):
        w = self.w; r = w.rush
        if r is None or not w._rush_fighting: return
        w._rush_fighting = False
        r.ended(report)
        if r.dead: w._rush_restore = True          # (the state from before that battle: no church, no gold lost)


class RushMixin:
    rush = None
    hub_stream = None                             # the battles shown in the hub's page (window/hub_stream.py)

    def _rush_setup(self):
        self.rush = None; self._rush_wait = 0; self._rush_state = None; self._rush_fighting = False; self._rush_restore = False; self._rush_scenery = None
        self._hub_plan = self._hub_battles(getattr(self.args, 'hub_battles', None)); self._hub_quit = None; self._hub_free = 0
        self._hub_home = None; self._hub_over = None; self._hub_shown = False; self._hub_ask = None; self._hub_arena = 0          # (the page: the log as loaded; how it ended; shown; what is asked; steps since it left for the colosseum)
        self._hub_view = None                     # (the viewer: {plan, acts, i, event, to})
        self._view_music = False                  # (the viewer's battle with its own music: its sheet's button)
        if self.hub_stream is not None and self._hub_plan is None: self._hub_over = {'state': 'over'}
        self.history.observers.insert(0, RushObserver(self))

    # --- what the Esc menu asks ---
    def rush_go_on(self):
        if self.rush is not None: self.rush.go_on(); self._rush_wait = WAIT

    def rush_heal(self, yes):
        if self.rush is None: return
        price = self.rush.heal_answer(yes)
        pr = getattr(self, 'progress', None)
        if price and pr is not None:
            if self.hub_stream is not None: pr.read_again()
            pr.add_rush_heal(price); pr.save()

    def rush_stop(self):
        if self.rush is not None: self.rush.stop()

    def rush_give_up(self):
        if self.rush is not None and not self._rush_fighting: self.rush.lost()

    def _hub_battles(self, path):
        """The hub's battles to fight (its file, core/rush.py from_hub), or None."""
        if not path: return None
        try:
            import json
            with open(path, encoding='utf-8') as f: plan = json.load(f)
            return plan if isinstance(plan, dict) else None
        except (OSError, ValueError) as ex: print('Hub battles not read (%r)' % (ex,), flush=True); return None

    # --- the hub's page ---
    def flip(self): self.hub_stream.show() if self.hub_stream is not None else super().flip()

    def hub_shown(self): return self._hub_shown

    def hub_playing(self):
        """The page's keys are the battle's (not the viewer's)."""
        return self._hub_shown and self.engine.state.part == ENGINE.PART_BATTLE and self._hub_view is None

    def hub_hidden(self):
        """The viewer's battle on its way, not shown yet (the log put back, the party free, the battle's start): at full speed, silent (Sylfried,
        2026-12-09: a monster's sheet long to come)."""
        if self.hub_stream is None or not (self._hub_view is not None or (self._hub_plan or {}).get('view')): return False
        return self.hub_state().get('state') != 'view'

    def hub_viewing(self):
        """The viewer's battle shown: its windows are not drawn."""
        return self._hub_view is not None and self.engine.state.part == ENGINE.PART_BATTLE

    def hub_state(self):
        """{state: loading, fight, between, ask (whether to go on), heal (whether to heal), over; a rush's: done, total (none: endless), won, kept (what losing would keep), price (healing); over:
        outcome, dead, gained, cheated}."""
        r, v, e = self.rush, self._hub_view, self.engine
        if v is not None and r is not None:
            ready = self._hub_view_ready() and v.get('goal') is None             # (a later form: shown once its changes are played, out of sight)
            return {'state': 'view' if ready else 'loading', 'busy': v['busy'] or bool(v['queue']), 'monster': e.view_monster()[1] if ready else None}
        if r is None: return self._hub_over if self._hub_over is not None else {'state': 'loading'}
        won, kept = r.secured(); state = self._hub_ask or ('loading' if not self._hub_shown else 'fight' if self._rush_fighting or self.engine.state.part == ENGINE.PART_BATTLE else 'between')
        return {'state': state, 'duel': r.duel, 'done': r.done, 'total': None if r.endless else len(r.fights), 'won': won, 'kept': kept, 'price': RU.heal_price(r.done)}

    def _boss_with(self, eng, monster):
        """The boss of the boss fight `monster` is part of without being its boss nor met elsewhere (DQ IV: its special party's boss part, randomizer/encounters.py: Chow Mein),
        None otherwise."""
        if GM.profile().key != 'dq4' or monster in {b for _, b, _ in RU.fights()}: return None
        try:
            from dq456_pc.randomizer import encounters as EN
            parties = EN.Catalog.from_core(eng.core).bosses
        except Exception: return None
        for row, boss, _ in RU.fights():
            sp = parties.get(row)
            if sp and any(g[0] == monster for g in sp[1]): return boss          # (its boss part: met nowhere else; an ally also met elsewhere, a hellhound: alone, as every monster)
        return None

    def _hub_view_ready(self):
        """The viewer's battle there: its monster in sight, the battle's commands or its change of form under way (its message: not drawn)."""
        v, e = self._hub_view, self.engine
        return self._hub_shown and e.state.part == ENGINE.PART_BATTLE and (v['event'] is not None or not e.msg_visible and e.active_menu() is not None)

    def hub_do(self, c):
        """What the page asks: {"do": "plan" (other battles: "plan"), "go_on", "stop", "heal" ("yes"), "quit" (given up); the viewer's "act", "phase" ("to"), "music" ("on")}."""
        do, v = c.get('do'), self._hub_view
        if do == 'music': self._view_music = bool(c.get('on')); return     # (the viewer's battle with its own music, as the page's button asks)
        if v is not None and do in ('act', 'phase'):                       # (one after the other, each once the one before is over)
            if self.hub_state().get('state') == 'view' and (do == 'act' and not v['queue'] or isinstance(c.get('to'), int)): v['queue'].append(c)
            return
        if do == 'plan' and isinstance(c.get('plan'), dict):
            self._view_music = bool(c['plan'].get('music'))
            self.rush = None; self._hub_plan = c['plan']; self._hub_free = self._hub_arena = 0; self._hub_over = self._hub_ask = self._rush_scenery = None
            self._hub_shown = self._rush_fighting = self._rush_restore = False
            if self._hub_home is not None: self._apply_savestate(self._hub_home)
        elif do == 'quit' and v is not None:                               # (the viewer closed: its battle forgotten, nothing noted)
            if self._rush_state is not None and self.engine.state.part == ENGINE.PART_BATTLE: self._apply_savestate(self._rush_state)
            self.rush = self._hub_view = None; self._rush_fighting = self._hub_shown = False; self._hub_over = {'state': 'over'}
        elif do == 'quit':
            r = self.rush; self._hub_ask = None
            if r is None: self._hub_plan = None; self._hub_shown = False; self._hub_over = {'state': 'over'}; return
            if self._rush_state is not None and (self._rush_fighting or self.engine.state.part == ENGINE.PART_BATTLE): self._apply_savestate(self._rush_state)
            self._rush_fighting = self._rush_restore = False
            if r.outcome is None: r.lost()
            self._rush_end(r)
        elif self._hub_ask:
            self._hub_ask = None
            if do == 'go_on': self.rush_go_on()
            elif do == 'stop': self.rush_stop()
            elif do == 'heal': self.rush_heal(bool(c.get('yes')))

    def _hub_view_step(self, eng, v):
        """The viewer, each step: its change of form going on, the hit of its attack, what the page asked once nothing plays (an action, as the game plays it on the
        monster's turn; a next form: its own change when the game has one, else that form's battle)."""
        if None not in v['acts'] and v['event'] is None: self._view_acts(eng, v, None, [])        # (its monster's, ready; after a change of form: the new form's, once it is there)
        if v['event'] is not None:
            ev, to = v['event'], v['to']
            def step():
                if v['event'] is not None and eng.transform_step(ev, to): v['event'] = None
            eng.in_step = [*eng.in_step, step]; v['busy'] = True; return
        if v['hit'] > 0:
            v['hit'] -= 1
            if not v['hit']: eng.in_step = [*eng.in_step, lambda: eng.play_sound(ENGINE.HIT_SOUND)]
        v['busy'] = v['hit'] > 0 or eng.view_busy(v.get('busy_who'))
        if v['busy']: return
        if v.get('goal') is not None:                                       # (the form asked: its changes one after the other, out of sight)
            now = eng.view_monster()[1]
            if now == v['goal'] or ENGINE.TRANSFORMS.get(now) is None: v['goal'] = None; return
            c = {'do': 'phase', 'to': ENGINE.TRANSFORMS[now]}
        elif not v['queue']: return
        else: c = v['queue'].pop(0)
        if c['do'] == 'act':                                                # (its monster's, or one of the fight's others, `who`: a boss's allies)
            who = c.get('who') if isinstance(c.get('who'), int) else None
            forms = [n for n in (c.get('forms') or []) if isinstance(n, int)]
            acts = self._view_acts(eng, v, who, forms)
            if not acts: return
            wanted = None if who is None else {who, *forms}
            m, a, k = acts[v['i'].get(who, 0) % len(acts)]; v['i'][who] = v['i'].get(who, 0) + 1; v['busy'] = True; v['busy_who'] = wanted
            v['hit'] = ENGINE.HIT_AFTER if a == ENGINE.ATTACK else 0
            eng.in_step = [*eng.in_step, lambda: (eng.play_sound(ENGINE.TURN_SOUND), eng.play_monster_action(a, k, m, wanted))]
            return
        to, now = c['to'], eng.view_monster()[1]
        if ENGINE.TRANSFORMS.get(now) == to:
            v['event'], v['to'], v['acts'], v['i'], v['busy'], v['busy_who'] = eng.core.scratch('viewer event', 0x40), to, {}, {}, True, None; eng.core.mem_w(v['event'], bytes(0x40)); return
        plan = dict(v['plan']); plan['fights'] = [{**plan['fights'][0], 'monster': to}]          # (no change of its own: that form's battle)
        if self.hub_stream is not None: self.hub_stream.inbox.put(('do', {'do': 'plan', 'plan': plan}))          # (taken as the page's, between two steps: inside this one, the battle never came)
        else: self.hub_do({'do': 'plan', 'plan': plan})

    def _view_acts(self, eng, v, who, forms):
        """The actions the viewer plays for `who` (None: its own monster, its stances from the plan; else one of the fight's others, its `forms`), read once."""
        if who not in v['acts']:
            mine = [n for n in (v['plan']['fights'][0].get('forms') or []) if isinstance(n, int)] if who is None else (forms or [who])     # (a monster of two stances: the actions of both)
            v['acts'][who] = eng.monster_actions(mine); self.sound.preload([ENGINE.TURN_SOUND, ENGINE.HIT_SOUND, *eng.action_sounds(v['acts'][who])])
        return v['acts'][who]

    # --- the viewer's battles kept (from one monster to another without waiting): the engine's state once the monster shows, a file
    # per monster, scenery and row in the language's cache; the next time, that state is loaded instead of a battle started (made for every monster by the hub's
    # installation: hub/prepare.py)
    def _view_file(self, v):
        f = ((v or {}).get('plan') or {}).get('fights') or [{}]
        try: n = int(f[0]['monster'])
        except (KeyError, TypeError, ValueError): return None
        where = ''.join(c for c in str(f[0].get('chosen') or f[0].get('scenery') or v['plan'].get('scenery') or '') if c.isalnum() or c == '_')
        return os.path.join(CH.FOLDERS.cache_for(self.game_language), 'viewer', '%d-%s-%s.state' % (n, where, f[0].get('row')))

    def _view_keep(self, v):
        v['kept'] = True
        path = self._view_file(v)
        if path is None or os.path.isfile(path): return
        try: SS.write(path, self._complete_savestate(), {'viewer': os.path.basename(path), 'kept': VIEW_KEPT})
        except Exception as ex: print('Viewer: its battle not kept (%r)' % (ex,), flush=True)

    def _view_load(self, v):
        """The viewer's battle from its kept state -> True; False when there is none (or it no longer loads: removed, the battle started as usual)."""
        path = self._view_file(v)
        if path is None or not os.path.isfile(path): return False
        try:
            if (SS.info(path) or ({},))[0].get('kept') != VIEW_KEPT: raise ValueError('kept by an older port')
            d = SS.read(path); home = self._complete_savestate()
            self._apply_savestate(d)
        except Exception as ex:
            print('Viewer: kept battle not loaded (%r)' % (ex,), flush=True)
            try: os.remove(path)
            except OSError: pass
            return False
        self._rush_state = home; self._rush_fighting = True; self._hub_shown = True; v['kept'] = True
        return True

    def hub_keys(self, p):
        """The game's keys: the battle's alone (the party does not walk between two); the messages of the loading turned."""
        if self.hub_playing(): return p
        return ENGINE.A if self.engine.msg_visible and self.n % 8 == 0 else 0

    def _hub_to_arena(self, eng):
        from dq456_pc.debug import catalog as CAT
        links = CAT.map_links(eng.core.fs.names[CAT.MAP_LINK].read(CAT.MAP_LINK)); obj, fn = CAT.GO_TO_EXIT['dq4']; core = eng.core
        eng.in_step = [*eng.in_step, lambda: core.call(core.export(fn), core.export(obj), core.cstr(ARENA.encode()), CAT.entrances(links).get(ARENA, -1) & 0xffffffff, label=fn)]

    def _hub_ready(self, eng):
        """The party free where the battles start: where the log is, or in the colosseum (a rush shown in the page; where the log is when the party is not free there in time)."""
        if self.hub_stream is None: return True
        if self._hub_arena > 0:
            self._hub_arena += 1
            if self._hub_arena > ARENA_WAIT: self._hub_arena = -1; self._hub_free = 0; self._apply_savestate(self._hub_home)
            return self._hub_free >= WAIT and eng.state.game_map == ARENA
        if self._hub_home is None: self._hub_home = self._complete_savestate()
        if self._hub_arena < 0 or self._hub_plan.get('duel') or GM.profile().key != 'dq4': return True
        self._hub_arena = 1; self._hub_free = 0; self._hub_plan['scenery'] = ARENA_BATTLE; self._hub_to_arena(eng)
        return False

    # --- each engine step ---
    def _rush_step(self, eng):
        if self._hub_quit is not None:                                      # (the hub's battles over: back to the hub)
            self._hub_quit -= 1
            if self._hub_quit <= 0: self._hub_quit = None; self.quit_game()
            return
        if self.rush is None and self._hub_plan is not None:                # (the player free for a while, no fade: a battle started while the log is still loading locks the player for good after it)
            free = self.player_control() and not self.pause.opened and not eng.flags() & ENGINE.FADE_FLAG
            self._hub_free = self._hub_free + 1 if free else 0
            if (self._hub_free >= WAIT or self._hub_arena > 0) and self._hub_ready(eng):
                view = bool(self._hub_plan.get('view')) and GM.profile().key == 'dq4'
                plan, goal = self._hub_plan, None
                if view and plan.get('fights'):                             # (a battle starts with the first form, as the game's: a later one reached by its changes, Sylfried, 2026-12-10)
                    goal = plan['fights'][0].get('monster'); first = ENGINE.first_form(goal)
                    plan = {**plan, 'fights': [{**plan['fights'][0], 'monster': first}] + plan['fights'][1:]}; goal = goal if goal != first else None
                self._hub_view = {'plan': self._hub_plan, 'acts': {}, 'i': {}, 'event': None, 'to': None, 'queue': [], 'busy': False, 'hit': 0, 'goal': goal} if view else None
                if view and plan.get('fights'):                             # (its monster in its battle, a boss with its allies: its forms, as the battle goes)
                    f = plan['fights'][0]; n = ENGINE.first_form(f.get('monster')); chain = [n]
                    while ENGINE.TRANSFORMS.get(chain[-1]) is not None and len(chain) < 12: chain.append(ENGINE.TRANSFORMS[chain[-1]])
                    eng.view_wanted = {*chain, f.get('monster'), *[x for x in (f.get('forms') or []) if isinstance(x, int)]}
                    boss = self._boss_with(eng, n)                          # (one of a boss's allies, Chow Mein: that boss's fight)
                    if boss is not None: plan = {**plan, 'fights': [{**f, 'monster': boss}] + plan['fights'][1:]}
                self.rush = RU.from_hub({**plan, 'duel': True, 'groups': None} if view else plan, cheated=self.game_rules.cheated()); self._hub_plan = None          # (a boss: its own fight, as the game's; a monster: alone)
                if self.rush is None: self._hub_over, self._hub_quit = {'state': 'over'}, None if self.hub_stream is not None else 1
        r, v = self.rush, self._hub_view
        if self.hub_stream is not None:                                     # (the viewer's battles without their music unless its sheet asks for it, Sylfried, 2026-12-09; nothing heard before they show)
            R, view, hidden = self.reg, v is not None or (self._hub_plan or {}).get('view'), self.hub_hidden()
            want = {'music': (not view or self._view_music and not hidden) and bool(R['music_enabled']), 'jingles': not hidden and bool(R['jingles_enabled']), 'effects': not hidden and bool(R['sfx_enabled'])}
            if any(self.sound.mix.active.get(k) != x for k, x in want.items()): self.sound.set_mix(active_flags=want)
        if r is None: return
        if v is not None and eng.state.part == ENGINE.PART_BATTLE and self._hub_view_ready():
            if not v.get('kept') and v.get('goal') is None and v['event'] is None and not (v['busy'] or v['queue'] or v['hit'] or any(v['i'].values())): self._view_keep(v)          # (its monster as asked, nothing playing)
            self._hub_view_step(eng, v)
        elif v is not None and r is not None:                               # (a form the game never starts a battle with, Aamon's last: the sheet's own picture)
            v['wait'] = v.get('wait', 0) + 1
            if v['wait'] > VIEW_WAIT: print('Viewer: its battle not shown in time', flush=True); self.hub_do({'do': 'quit'}); return
        if self._rush_restore and eng.state.part != ENGINE.PART_BATTLE and self._rush_state is not None:
            self._rush_restore = False
            try: self._apply_savestate(self._rush_state)
            except Exception as ex: print('Rush: the state before the battle not put back (%r)' % (ex,), flush=True)
        if self._rush_fighting or eng.state.part == ENGINE.PART_BATTLE: return
        if self._rush_scenery is not None:                                  # (the stage's own battle map back)
            try: eng.set_battle_map(*self._rush_scenery)
            except Exception: pass
            self._rush_scenery = None
        if r.outcome is not None: self._rush_end(r); return
        if not self.player_control() or self.pause.opened: return
        if self._rush_wait > 0: self._rush_wait -= 1; return
        if r.asking or r.healing:
            if self.hub_stream is not None: self._hub_ask = 'ask' if r.asking else 'heal'
            else: self._rush_wait = WAIT; self.pause.open_menu(side='rush')          # (closed without an answer: asked again)
            return
        fight = r.next()
        if fight is None: return
        row, game_map, *alone = fight
        monster, scenery, group = (list(alone) + [None, None, False])[:3]  # (a hub's battle: a monster alone or in a group, its scenery)
        if v is not None and not v.get('kept') and self._view_load(v): return
        try:
            if r.heals_now() or r.done == 0: eng.cheats.heal()      # (the hub's battles: HP and MP full at first, as Dragon Warrior's)
            self._rush_state = self._complete_savestate()
            self._rush_fighting = True
            if monster is not None and not group: eng.force_next = monster          # (0: the slime)
            self._rush_scenery = eng.start_rush_battle(row, scenery or (RU.scenery(eng.core.fs, game_map) if game_map else None), monster in RU.FINAL.get(GM.profile().key, ()),
                                                       monster if group else None)
            self._hub_shown = self.hub_stream is not None
        except Exception as ex:
            print('Rush: battle not started (%r)' % (ex,), flush=True); self._rush_fighting = False; r.lost()

    def _rush_end(self, r):
        self.rush = None
        gained = r.gained()
        pr = getattr(self, 'progress', None)
        from dq456_pc.window.achievements_window import points_name
        if self.hub_stream is not None:
            self._hub_shown = False; self._hub_ask = None
            self._hub_over = {'state': 'over', 'outcome': r.outcome, 'dead': r.dead, 'duel': r.duel, 'done': r.done, 'gained': gained, 'cheated': r.cheated}
            if pr is not None: pr.read_again()                  # (the game may have been played since)
        if r.duel:
            if r.dead and pr is not None: pr.add_duel_lost()
        else:
            if pr is not None: pr.add_rush(gained)
            if self.hub_stream is None: self.toast(tr('rush.over_hub') % (gained, points_name()), duration=4.0)
        if pr is not None: pr.save()
        if self.hub_stream is None: self._hub_quit = HUB_QUIT
