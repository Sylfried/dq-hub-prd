"""The port's menu (Esc): its pages and their logic, without drawing (menu_view.py draws it).

`build(host)` makes the main page. The host is the window; it gives the settings and does what the items ask:
resume(), quit(), apply_settings(), save_slot(n), load_slot(n), delete_slot(n), slot_status(n) -> (text, document or None),
savestates_title() (the savestates page's title: whose adventure), in_adventure() (savestates only then), start_binding(action).
"""

import time

from . import achievements, cheats as cheat_actions, game_rules, history, language, settings as settings_file
from .language import text as _text, tr, words
from .savestates import SLOTS

# the names of the game's items for the Cheats page (cheats.ITEMS: the bag's ITM_ numbers, then herbs and keys): their keys in
# the game's texts (translation.Translation.name)
ITEM_NAMES = {1: "item.18", 2: "item.22", 3: "item.20", 4: "item.19", 5: "item.25", 6: "item_b.02", 7: "item_b.03", 8: "item.29",
              9: "item_b.00", 10: "item.26", 11: "item_b.01", 12: "item.28", 13: "item.27", 14: "item.30", "herb": "item.17",
              "key": "item.21"}


# the names of the text and battle speeds (the dq456 port's)
TEXT_SPEEDS = {"normal": "common.normal", "fast": "common.fast", "very_fast": "common.very_fast", "instant": "display.instant"}
BATTLE_SPEEDS = {1: "common.normal", 2: "common.fast", 3: "common.very_fast"}

ARROWS = {"UP": "↑", "DOWN": "↓", "LEFT": "←", "RIGHT": "→"}
NAMED_KEYS = ("SPACE", "BACKSPACE", "RETURN", "ENTER", "TAB", "LSHIFT", "RSHIFT", "LCTRL", "RCTRL", "LALT", "RALT")


def percent(value):
    """A setting's value as a percentage (1.2 -> "120 %")."""
    return f"{round(value * 100)} %"


def key_name(name, text=None):
    """How a key is shown: arrows as arrows, the named keys in the current language (`text`: another one's texts, the hub's), the
    others as pyglet names them."""
    text = text or tr
    if name in ARROWS:
        return ARROWS[name]
    if name in NAMED_KEYS:
        return text(f"keys.{name.lower()}")
    if name.startswith("NUM_"):
        return text("keys.numpad") % name[4:]
    return name


# the sections of the achievements' page (achievements.SECTIONS)
SECTION_TITLES = {"story": "achievements.s_story", "battles": "achievements.s_battles", "levels": "achievements.s_levels", "collection": "achievements.s_collection",
                  "feats": "achievements.s_feats", "difficulty": "menu.difficulty", "challenges": "menu.challenges", "randomizer": "menu.randomizer"}


class Item:
    """kind: "action" (confirming runs `action`), "choice" (confirming opens the list of its `values` over the page; left / right go
    to the previous / next one), "toggle" (Yes / No: confirming switches it; left = No, right = Yes), "slider" (a value from `low`
    to `high`: left / right take `step` off or add it, as dq456's sliders; with `mute` (get, set), confirming mutes or unmutes it,
    as dq456's speaker button), "header" (a section's title: never chosen). `off`: the line cannot be used now (a boolean or a
    function: grayed, never chosen, its `hint` shown). `label` and `value_text` give the texts shown (keys of the language files,
    or callables)."""

    def __init__(self, label, kind="action", action=None, values=(), get=None, set=None, value_text=None, slot=None, off=False,
                 hint=None, low=0, high=100, step=5, mute=None):
        self.label, self.kind, self.action = label, kind, action
        self.values, self.get, self.set, self.value_text = tuple(values), get, set, value_text
        self.slot = slot                  # savestate slot shown by this item (its thumbnail)
        self.off, self.hint = off, hint
        self.low, self.high, self.step, self.mute = low, high, step, mute

    def text(self):
        return self.label() if callable(self.label) else tr(self.label)

    def inactive(self):
        return bool(self.off() if callable(self.off) else self.off)

    def selectable(self):
        return self.kind != "header" and not self.inactive()

    def value(self):
        if self.kind in ("action", "header"):
            return self.value_text(None) if self.value_text else ""
        if self.get is None:
            return ""
        current = self.get()
        if self.kind == "toggle":
            return tr("common.on" if current else "common.off")
        if self.kind == "slider" and self.mute and not self.mute[0]():
            return tr("sound.muted")
        return self.value_text(current) if self.value_text else str(current)

    def value_name(self, value):
        return self.value_text(value) if self.value_text else str(value)

    def change(self, delta):
        if self.kind == "toggle":
            self.set(delta > 0)
        elif self.kind == "choice" and self.values:
            current = self.get()
            index = self.values.index(current) if current in self.values else 0
            self.set(self.values[(index + delta) % len(self.values)])
        elif self.kind == "slider":
            value = round((self.get() + delta * self.step) / self.step) * self.step       # (on the steps, within the range)
            self.set(round(min(self.high, max(self.low, value)), 6))
            if self.mute and not self.mute[0]():
                self.mute[1](True)                                                       # (a volume changed is heard)

    def activate(self, menu):
        if self.kind == "action":
            if self.action:
                self.action()
        elif self.kind == "toggle":
            self.set(not self.get())
        elif self.kind == "choice":
            menu.open_list(self)
        elif self.kind == "slider" and self.mute:
            self.mute[1](not self.mute[0]())


class Popup:
    """A window over the page, as the game opens one over another, holding the focus: a list (an option's values, a slot's actions,
    Yes / No). Confirming an entry runs it and closes the window; Esc, B, the right click or a click outside it only closes it."""

    def __init__(self, title, entries, cursor=0):
        self.title = title                # key, text or callable
        self.entries = entries            # [(text or key or callable, function run when chosen)]
        self.cursor = cursor

    def texts(self):
        return [label() if callable(label) else tr(label) for label, _ in self.entries]


class TextEdit:
    """A text being changed (the edit mode, editing.py), over the page: the letters typed go in at the cursor; Enter keeps
    it (`save(text)`), Shift + Enter makes a new line, Esc leaves it as it was."""

    def __init__(self, title, text, save):
        self.title, self.text, self.save = title, text or "", save
        self.cursor = len(self.text)

    def type(self, letters):
        letters = "".join(c for c in letters if c >= " ")
        self.text = self.text[:self.cursor] + letters + self.text[self.cursor:]
        self.cursor += len(letters)

    def key(self, name):
        """BACKSPACE, DELETE, LEFT, RIGHT, HOME, END, NEWLINE."""
        if name == "BACKSPACE" and self.cursor:
            self.text, self.cursor = self.text[:self.cursor - 1] + self.text[self.cursor:], self.cursor - 1
        elif name == "DELETE":
            self.text = self.text[:self.cursor] + self.text[self.cursor + 1:]
        elif name == "LEFT":
            self.cursor = max(0, self.cursor - 1)
        elif name == "RIGHT":
            self.cursor = min(len(self.text), self.cursor + 1)
        elif name == "HOME":
            self.cursor = self.text.rfind("\n", 0, self.cursor) + 1
        elif name == "END":
            end = self.text.find("\n", self.cursor)
            self.cursor = len(self.text) if end < 0 else end
        elif name == "NEWLINE":
            self.text, self.cursor = self.text[:self.cursor] + "\n" + self.text[self.cursor:], self.cursor + 1


class Page:
    def __init__(self, title, items, note=None):
        self.title, self.items, self.note = title, items, note
        self.cursor = 0

    @property
    def item(self):
        return self.items[self.cursor]

    def first(self):
        """The first line that can be chosen."""
        return next((i for i, item in enumerate(self.items) if item.selectable()), 0)


class Menu:
    def __init__(self, root):
        self.stack = [root]
        self.popup = None                 # the list open over the page (it has the focus), or None
        self.edit = None                  # the text being changed over the page (TextEdit), or None
        self.root_back = None             # a new game's pages: Esc on one of them, the one before (wizard)
        self.full = False                 # a new game's pages: on the whole screen

    @property
    def page(self):
        return self.stack[-1]

    def open(self, page):
        page.cursor = page.first()
        self.stack.append(page)

    def move(self, delta):
        if self.popup:
            self.popup.cursor = (self.popup.cursor + delta) % len(self.popup.entries)
            return
        page = self.page
        for step in range(1, len(page.items) + 1):            # (the next line that can be chosen: headers and grayed lines skipped)
            index = (page.cursor + delta * step) % len(page.items)
            if page.items[index].selectable():
                page.cursor = index
                return

    def scroll(self, delta):
        """The wheel over a page longer than its window: its lines `delta` up or down, the cursor kept
        among those in sight (menu_view.py: fits, body). False when the whole page is in sight."""
        page = self.page
        fits, body = getattr(page, "fits", None), getattr(page, "body", len(page.items))
        if not fits or self.popup:
            return False
        page.top = max(0, min(body - fits, getattr(page, "top", 0) + delta))
        if page.cursor < body and not page.top <= page.cursor < page.top + fits:
            inside = [i for i in range(page.top, page.top + fits) if page.items[i].selectable()]
            if inside:
                page.cursor = min(inside, key=lambda i: abs(i - page.cursor))
        return True

    def change(self, delta):
        side = getattr(self.page.item, "side", None) if not self.popup else None
        if side:                                              # (Back and Confirm side by side: left / right from one to the other)
            if delta == (1 if side == "left" else -1):
                self.page.cursor += delta
            return
        if not self.popup and self.page.item.selectable():
            self.page.item.change(delta)

    def activate(self):
        if self.popup:
            popup, self.popup = self.popup, None
            popup.entries[popup.cursor][1]()                    # (it may open another window: a confirmation)
            return
        if self.page.item.selectable():
            self.page.item.activate(self)

    def back(self):
        """Close the window over the page, or go back one page; False when the main page was shown (the menu closes)."""
        if self.edit:
            self.edit = None
            return True
        if self.popup:
            self.popup = None
            return True
        if len(self.stack) > 1:
            self.stack.pop()
            return True
        if self.root_back:                # (a new game's page: the one before; from the first, the game's title menu)
            self.root_back()
            return True
        return False

    def open_list(self, item):
        """An option's values in a window over the page, the current one chosen."""
        current = item.get()
        entries = [((lambda v=v: item.value_name(v)), (lambda v=v: item.set(v))) for v in item.values]
        self.popup = Popup(item.label, entries, item.values.index(current) if current in item.values else 0)

    def confirm(self, question, yes):
        """Yes / No over the page ("No" chosen first): `yes` runs on Yes."""
        self.popup = Popup(question, [("common.yes", yes), ("common.no", lambda: None)], 1)


def build(host, new_quest=False):
    """The pages, organized as the dq456 port's menu (the same pages in the same order). `new_quest`: a new game's pages, one after
    another (wizard): the settings, the rules of the adventure about to begin, then the game's name entry."""
    s = host.settings
    menu = Menu(None)

    def setting(section, name):
        def get():
            return s[section][name]

        def set_(value):
            s[section][name] = value
            host.apply_settings()
        return get, set_

    def choice(section, name, label, text):
        get, set_ = setting(section, name)
        return Item(label, "choice", values=settings_file.CHOICES[(section, name)], get=get, set=set_, value_text=text)

    def slider(section, name, label):                       # (a percentage, 5 % a step, as dq456's sliders)
        get, set_ = setting(section, name)
        low, high = settings_file.RANGES[(section, name)]
        return Item(label, "slider", get=get, set=set_, value_text=percent, low=low, high=high, step=0.05)

    zoom = slider("display", "zoom", "display.zoom")
    zoom.off, zoom.hint = (lambda: s["display"]["picture"] != "extended"), "display.zoom_extended"

    def toggle(section, name, label):
        get, set_ = setting(section, name)
        return Item(label, "toggle", get=get, set=set_)

    # --- display (the language first, as in dq456) ---
    names = language.available()

    def set_language(code):
        s["language"] = code
        host.apply_settings()
    display = Page("menu.display", [          # (the dq456 port's order: the window and its texts, the picture, its colors)
        *([Item("menu.language", "choice", values=("auto", *names), get=lambda: s["language"], set=set_language,
                value_text=lambda v: tr("language.auto") if v == "auto" else names.get(v, v))]
          if len(names) > 1 else []),                  # (no choice in a version of one language: the Japanese)
        toggle("display", "fullscreen", "display.fullscreen"),
        Item("display.text_speed", "choice", values=settings_file.CHOICES[("display", "text_speed")], get=setting("display", "text_speed")[0],
             set=setting("display", "text_speed")[1], value_text=lambda v: tr(TEXT_SPEEDS[v])),
        choice("display", "picture", "display.picture", lambda v: tr(f"display.picture_{v}")),
        zoom,
        choice("display", "aspect", "display.aspect", lambda v: tr(f"display.aspect_{v}")),
        choice("display", "filter", "display.filter", lambda v: tr(f"display.filter_{v}")),
        choice("display", "palette", "display.palette", lambda v: tr(f"display.palette_{v}")),
        slider("display", "brightness", "display.brightness"),
        slider("display", "contrast", "display.contrast"),
        choice("display", "colours", "display.colours", lambda v: tr(f"display.colours_{v}"))])

    # --- sound: "General", then one line per channel of the console, all five whether the game uses them or not (requested: the
    # game's music and sound effects share them): a volume each (←→, 5 % a step), Enter mutes or unmutes it ---
    def volume(label, name, enabled):
        get, set_ = setting("sound", name)
        return Item(label, "slider", get=get, set=set_, value_text=lambda v: f"{v} %", mute=setting("sound", enabled))
    sound = Page("menu.sound", [
        volume("sound.general", "volume", "enabled"),
        Item("sound.channels", "header"),
        *[volume(f"sound.{c}", c, f"{c}_enabled") for c in settings_file.CHANNELS]])

    # --- controls: sections as in dq456 ---
    def binding_item(action):
        return Item(f"controls.{action}", action=lambda: host.start_binding(action),
                    value_text=lambda _: " / ".join(key_name(k) for k in s["keys"][action]) or "-")

    def reset_keys():
        settings_file.reset_keys(s)
        host.apply_settings()

    controls = Page("menu.controls", [
        Item("controls.movement", "header"), *[binding_item(a) for a in ("up", "down", "left", "right")],
        Item("controls.game_actions", "header"), *[binding_item(a) for a in ("a", "b", "start", "select")],
        Item("controls.speeds", "header"), binding_item("fast"),
        choice("speed", "accelerator", "controls.accelerator", lambda v: tr("controls.speed") % v),
        Item("controls.battle_speed", "choice", values=settings_file.CHOICES[("speed", "battle")], get=setting("speed", "battle")[0],
             set=setting("speed", "battle")[1], value_text=lambda v: tr(BATTLE_SPEEDS[v])),
        Item("controls.other", "header"), binding_item("special"),
        Item("controls.reset", action=reset_keys)],
        note="controls.pad")

    # --- savestates: an empty slot saves at once, a full one opens its actions ---
    def slot_item(n):
        def act():
            if host.slot_status(n)[1] is None:
                host.save_slot(n)
                return
            menu.popup = Popup(lambda: tr("savestates.slot") % n, [
                ("savestates.load", lambda: host.load_slot(n)),
                ("savestates.save", lambda: host.save_slot(n)),
                ("savestates.delete", lambda: menu.confirm(lambda: tr("savestates.delete_question") % n, lambda: host.delete_slot(n)))])
        return Item((lambda: tr("savestates.slot") % n), action=act, value_text=lambda _: host.slot_status(n)[0], slot=n)

    slots = Page(host.savestates_title, [slot_item(n) for n in SLOTS], note="savestates.keys")

    # --- difficulty (the game's rules, as the dq456 port's page: Normal is the original game). An adventure keeps its own
    # (game_rules.py); one locked from its start cannot change it; the lock is chosen before a new quest ---
    rules = host.game_rules
    playing = host.in_adventure() and not new_quest
    locked = lambda: playing and rules.locked()                             # noqa: E731
    rate = lambda v: tr(f"game.rate_{round(v * 100)}")                      # noqa: E731

    def level_set(value):
        was, s["game"]["difficulty"] = s["game"]["difficulty"], value
        if value != settings_file.DIFFICULTY_CUSTOM:
            s["game"].update(settings_file.difficulty_rates(value))
        elif was != value:                                  # (Custom: each line from Normal, as in dq456)
            s["game"].update({k: 1.0 for k in settings_file.RATE_KEYS})
        host.apply_settings()

    def difficulty_line(item):
        item.off = locked
        item.hint = "difficulty.locked"
        return item

    def rate_line(name, label):
        item = choice("game", name, label, rate)
        item.off = lambda: locked() or s["game"]["difficulty"] != settings_file.DIFFICULTY_CUSTOM
        item.hint = "difficulty.locked" if playing and rules.locked() else "difficulty.set_by_difficulty_choose_custom"
        return item

    def set_lock(value):
        s["next"]["lock"] = value
        host.apply_settings()
    lock = (Item("difficulty.lock", "toggle", get=lambda: rules.locked(), set=lambda v: None, off=True, hint="difficulty.lock_hint")
            if playing else Item("difficulty.lock_next", "toggle", get=lambda: s["next"]["lock"], set=set_lock))

    # the cheats: turned on, the adventure's achievements give no points (unlocked dashed), its cheats'
    # page in the menu; on or off as one likes before the adventure, never off again once it has started; the lock keeps the choice made before it
    def cheats_on(value):
        if not playing:
            s["next"]["cheats"] = bool(value)
            return host.apply_settings()
        if not value:
            return None
        lines = wrap(tr("difficulty.cheats_warning"))

        def go():
            rules.enable_cheats()
            host.apply_settings()
            if cheats_item not in main.items:              # (its page in the menu at once)
                main.items.insert([i.label for i in main.items].index("menu.display"), cheats_item)
        menu.popup = Popup("difficulty.cheats", [((lambda x=x: x), lambda: None) for x in lines] + [("common.yes", go), ("common.no", lambda: None)],
                           len(lines) + 1)
    enabled = (lambda: rules.cheats_on()) if playing else (lambda: bool(s["next"].get("cheats")))   # noqa: E731
    cheats_line = Item("difficulty.cheats", "toggle", get=enabled, set=cheats_on, off=lambda: playing and (enabled() or locked()),
                       hint="difficulty.cheats_for_good")
    difficulty = Page("menu.difficulty", [
        difficulty_line(Item("difficulty.difficulty_level", "choice", values=settings_file.DIFFICULTIES, get=lambda: s["game"]["difficulty"],
                             set=level_set, value_text=lambda v: tr(f"difficulty.level_{v}"))),
        rate_line("exp_rate", "game.exp_rate"),
        rate_line("gold_rate", "game.gold_rate"),
        rate_line("party_damage_rate", "difficulty.damage_taken_party"),
        rate_line("enemy_damage_rate", "difficulty.damage_taken_enemies"),
        rate_line("encounter_rate", "game.encounter_rate"),
        difficulty_line(toggle("game", "level_up_heal", "game.level_up_heal")),
        difficulty_line(toggle("game", "battle_end_heal", "difficulty.hp_mp_restored_battle_end")),
        *(difficulty_line(toggle("game", name, f"difficulty.{name}")) for name in ("show_effect", "show_state", "show_hp")),
        lock,
        cheats_line],
        note="game.note")

    # --- challenges: chosen before a new quest; during an adventure, one can be given up, never taken again ---
    def challenge_line(name):
        if not playing:
            def set_(value):
                chosen = [c for c in s["next"]["challenges"] if c != name] + ([name] if value else [])
                s["next"]["challenges"] = [c for c in game_rules.CHALLENGES if c in chosen]
                host.apply_settings()
            return Item(f"challenges.{name}", "toggle", get=lambda: name in s["next"]["challenges"], set=set_)
        state = lambda: (rules.data or {}).get("challenges", {}).get(name)                 # noqa: E731
        return Item(f"challenges.{name}", action=lambda: menu.confirm("challenges.give_up_question", lambda: rules.abandon(name)),
                    value_text=lambda _: tr({"on": "challenges.on", "abandoned": "challenges.abandoned"}.get(state(), "common.off")),
                    off=lambda: state() != "on", hint="challenges.not_on")
    # (the speedrun, a challenge: the next adventure timed; given up, its timer gone)
    def speedrun_line():
        if not playing:
            def set_(value):
                s["next"]["speedrun"] = value
                host.apply_settings()
            return Item("challenges.speedrun", "toggle", get=lambda: bool(s["next"]["speedrun"]), set=set_)
        timer = host.speedrun
        return Item("challenges.speedrun", action=lambda: menu.confirm("challenges.give_up_question", timer.abandon),
                    value_text=lambda _: tr({"on": "challenges.on", "abandoned": "challenges.abandoned"}.get(timer.state(), "common.off")),
                    off=lambda: timer.state() != "on" or timer.run()["end"] is not None, hint="challenges.not_on")
    timed_all = s["play"].get("speedrun") and not playing              # (the speedrun option: every new adventure timed already)
    challenges = Page("menu.challenges", [challenge_line(c) for c in game_rules.CHALLENGES] + ([] if timed_all else [speedrun_line()]),
                      note="challenges.note_playing" if playing else "challenges.note")

    # --- randomizer: chosen before a new quest (its seed drawn then); during an adventure, its own, shown ---
    RANDOMIZER = (("safety", None), ("items", 3), ("shops", 3), ("spell_levels", 2), ("spell_order", 2), ("enemies", 2), ("bosses", 2), ("musics", 2))
    if playing:
        own = rules.randomizer()
        lines = [Item("randomizer.seed", value_text=lambda _: str(own.get("seed", "")), off=True)] if own else [
            Item("randomizer.game_without_randomizer", "header")]
        for name, count in RANDOMIZER if own else ():
            value = own.get(name, True if count is None else 0)
            lines.append(Item(f"randomizer.{name}", value_text=lambda _, n=name, v=value, c=count: tr("common.on" if v else "common.off")
                              if c is None else tr(f"randomizer.{n}_{v}"), off=True, hint="randomizer.kept"))
        randomizer_page = Page("menu.randomizer", lines, note="randomizer.note_playing")
    else:
        chosen = s["next"]["randomizer"]

        def set_mode(value):
            s["next"]["randomizer"] = ({"on": True, "enemies": 1, "bosses": 0, "items": 1, "safety": True, "shops": 0, "spell_levels": 0,
                                        "spell_order": 0} | {k: v for k, v in chosen.items() if k != "on"}) if value else {}
            host.apply_settings()

        def randomizer_line(name, count):
            def get():
                return s["next"]["randomizer"].get(name, True if count is None else 0)

            def set_(value):
                s["next"]["randomizer"][name] = value
                host.apply_settings()
            off = lambda: not s["next"]["randomizer"].get("on")                    # noqa: E731
            if count is None:
                return Item(f"randomizer.{name}", "toggle", get=get, set=set_, off=off, hint="randomizer.off")
            return Item(f"randomizer.{name}", "choice", values=tuple(range(count)), get=get, set=set_, off=off, hint="randomizer.off",
                        value_text=lambda v: tr(f"randomizer.{name}_{v}"))
        randomizer_page = Page("menu.randomizer", [         # (Safety at the top, apart)
            randomizer_line(*RANDOMIZER[0]), Item("", "header"),
            Item("randomizer.randomizer_mode", "toggle", get=lambda: bool(s["next"]["randomizer"].get("on")), set=set_mode),
            *[randomizer_line(name, count) for name, count in RANDOMIZER[1:]]], note="randomizer.note")

    # --- cheats (in the menu once they are on for the adventure: the Difficulty page; its achievements give no points): those
    # that last, then those done once ---
    act = host.cheats

    def cheat_toggle(section, name, label):
        get, set_ = setting(section, name)
        return Item(label, "toggle", get=get, set=set_)

    def once(run):
        return lambda *a: (host.game_rules.cheat(), run(*a), host.toast(tr("cheats.done")))
    amounts = lambda values, run, text=str: lambda: setattr(menu, "popup", Popup(menu.page.item.label, [            # noqa: E731
        ((lambda v=v: text(v)), (lambda v=v: once(run)(v))) for v in values]))
    game_name = host.translation.name
    cheats = Page("menu.cheats", [
        cheat_toggle("game", "encounters", "game.encounters"),
        *[cheat_toggle("cheats", name, f"cheats.{name}") for name in s["cheats"]],
        Item("cheats.once", "header"),
        Item("cheats.heal_hp", action=once(lambda: act.heal(mp=False))),
        Item("cheats.heal_mp", action=once(lambda: act.heal(hp=False))),
        Item("cheats.heal_all", action=once(lambda: act.heal())),
        Item("cheats.add_exp", action=amounts(cheat_actions.AMOUNTS, act.add_exp)),
        Item("cheats.add_levels", action=amounts(cheat_actions.LEVELS, act.add_levels)),
        Item("cheats.add_gold", action=amounts(cheat_actions.AMOUNTS, act.add_gold)),
        Item("cheats.add_item", action=amounts(list(ITEM_NAMES), act.add_item, lambda v: game_name(ITEM_NAMES[v]))),
        Item("cheats.force_battle", action=amounts(cheat_actions.ENEMIES, act.force_battle, lambda v: game_name(f"enemy.{v:02}")))],
        note="cheats.note")

    # --- history (as the dq456 port's): the messages, the battles (each replayed, or its messages read), the newest first ---
    past = host.history

    def wrap(text, width=30):
        lines = []
        for paragraph in text.split("\n"):
            line = ""
            for word in words(paragraph):
                if line and len(line) + 1 + len(word) > width:
                    lines.append(line)
                    line = word
                else:
                    line = f"{line} {word}" if line else word
            lines.append(line)
        return lines

    def read(title, text):
        menu.popup = Popup(title, [(line, lambda: None) for line in wrap(text)])

    def when(t):
        return time.strftime("%d/%m %H:%M" if language.current().startswith("fr") else "%m-%d %H:%M", time.localtime(t))

    dialog_lines = [Item((lambda d=d: d["text"].replace("\n", " ")), action=lambda d=d: read(lambda: when(d["t"]), d["text"]))
                    for d in reversed(past.dialogs)] or [Item("history.no_dialogue_yet", "header")]
    dialogs = Page("history.dialogues", dialog_lines)
    result_name = {"victory": "history.victory", "escaped": "history.escaped", "defeat": "history.defeat"}

    def battle_actions(b):
        title = lambda: host.translation.name(f"enemy.{b['enemy']:02}")            # noqa: E731
        menu.popup = Popup(title, [("history.battle_replay", lambda: host.start_replay(b)),
                                   ("history.messages", lambda: read(title, "\n".join(b.get("messages", ()))))])

    def battle_page(title, none, boss):
        fought = [b for b in reversed(past.battles) if history.is_boss(b) == boss]
        page = Page(title, [Item((lambda b=b: host.translation.name(f"enemy.{b['enemy']:02}")), action=lambda b=b: battle_actions(b),
                                 value_text=lambda _, b=b: tr(result_name.get(b.get("result"), "history.escaped")))
                            for b in fought] or [Item(none, "header")], note="history.replay_note")
        return Item(title, action=lambda: menu.open(page), value_text=lambda _: str(len(fought)))

    history_page = Page("menu.history", [
        Item("history.dialogues", action=lambda: menu.open(dialogs), value_text=lambda _: str(len(past.dialogs))),
        battle_page("history.battles", "history.no_battle_yet", False), battle_page("history.bosses", "history.no_boss_yet", True)])

    # --- achievements: for every adventure; what is done and what is left ---
    progress = host.progress

    def achievement_value(name, kind):
        if name in progress.unlocked:
            return tr("achievements.done")
        if name in getattr(progress, "unearned", {}):              # (obtained in an adventure with a cheat: no points yet)
            return tr("achievements.unearned")
        counted = progress.progress_of(name)
        return f"{counted[0]}/{counted[1]}" if counted else ""
    def achievement_lines():
        for name, _, kind in achievements.LIST:
            section = achievements.SECTIONS.get(name)
            if section:
                yield Item(SECTION_TITLES[section], "header")
            yield Item(f"achievements.{name}", value_text=lambda _, n=name, k=kind: achievement_value(n, k),
                       action=lambda n=name: read(f"achievements.{n}", tr(f"achievements.{n}.desc")))      # (its text: no help window any more)
    unlocked = sum(1 for name, _, _ in achievements.LIST if name in progress.unlocked)
    achievement_page = Page(lambda: tr("achievements.title") % (unlocked, len(achievements.LIST)), list(achievement_lines()), note="achievements.note")

    cheats_item = Item("menu.cheats", action=lambda: menu.open(cheats))
    main = Page("menu.title", [
        Item("menu.resume", action=host.resume),
        Item("menu.savestates", action=lambda: menu.open(slots)),
        Item("menu.history", action=lambda: menu.open(history_page)),
        Item("menu.achievements", action=lambda: menu.open(achievement_page)),
        Item("menu.difficulty", action=lambda: menu.open(difficulty)),
        Item("menu.challenges", action=lambda: menu.open(challenges)),
        Item("menu.randomizer", action=lambda: menu.open(randomizer_page)),
        cheats_item,
        Item("menu.display", action=lambda: menu.open(display)),
        Item("menu.sound", action=lambda: menu.open(sound)),
        Item("menu.controls", action=lambda: menu.open(controls)),
        Item("menu.return_title_screen", action=lambda: menu.confirm("common.sure", host.back_to_title),
             off=lambda: not host.in_adventure(), hint="menu.title_screen_hint"),
        Item("menu.quit", action=lambda: menu.confirm("common.sure", host.quit))])
    if not host.in_adventure():                         # (outside an adventure: the settings and the exit, nothing of an adventure)
        main.items = [item for item in main.items if item.label in ("menu.resume", "menu.display", "menu.sound", "menu.controls", "menu.quit")]
    if not (playing and rules.cheats_on()):             # (the cheats: an adventure that turned them on)
        main.items = [item for item in main.items if item is not cheats_item]
    if settings_file.normal(s):                         # (the normal game: nothing of the port's on the game;
        rules_pages = ("menu.difficulty", "menu.challenges", "menu.randomizer", "menu.cheats")      # the menu's language and the
        main.items = [item for item in main.items if item.label not in rules_pages]                 # full screen only)
        display.items = [item for item in display.items if item.label in ("menu.language", "display.fullscreen")]
    # the adventure's rules that are not the game's, in a window under the first page (once it is begun,
    # all its choices made; there only; not among its lines, which scroll on a short screen)
    changed = [key for key, on in (
        ("menu.difficulty", rules.locked() or any(s["game"][k] != settings_file.DEFAULTS["game"][k] for k in game_rules.DIFFICULTY_KEYS)),
        ("menu.cheats", rules.cheats_on()),
        ("menu.challenges", any(rules.challenge_on(c) for c in game_rules.CHALLENGES)),
        ("menu.randomizer", bool(rules.randomizer())),
        ("challenges.speedrun", host.speedrun.run() is not None)) if on] if playing else []
    main.recap = tr("menu.rules_changed") % ", ".join(tr(k) for k in changed) if changed else ""
    menu.stack = [main]
    if new_quest:
        wizard(menu, host, [difficulty, challenges, randomizer_page])     # (display, sound, controls: the Esc menu's and the
                                                                          # hub's; the speedrun: the hub's; the cheats: Difficulty)
    return menu


def wizard(menu, host, steps):
    """A new game: its pages one after another, on the whole screen, the game's rules, each with "Confirm" (the next one; after the last, the game's name entry, then the adventure) and "Back" (the
    one before; from the first, the game's title menu) under its lines, a line apart; Esc goes back too. No other way from one
    to another."""
    def go(n):
        if n >= len(steps):
            host.resume()
            return
        if n < 0:                                                         # (back from the first: the game's title menu)
            host.new_game_back()
            return
        page = steps[n]
        page.cursor = len(page.items) - 1                                 # (on "Confirm": Enter goes on)
        menu.stack = [page]

    for n, page in enumerate(steps):
        title = page.title
        page.title = lambda title=title, n=n: f"{_text(title)} {n + 1}/{len(steps)}"
        back, confirm = Item("new_game.back", action=lambda n=n: go(n - 1)), Item("new_game.confirm", action=lambda n=n: go(n + 1))
        back.side, confirm.side = "left", "right"   # (on the last line, Back at its left, Confirm at its right)
        page.items = page.items + [Item("", "header"), back, confirm]
        page.footer = 3                   # (always in sight, under the lines that scroll: menu_view.py)
    menu.root_back = lambda: go(steps.index(menu.stack[0]) - 1)
    menu.full = True                      # (on the whole screen, the game hidden: menu_view.py)
    go(0)
