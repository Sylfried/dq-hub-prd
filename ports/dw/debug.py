"""The debug mode (--debug), as the dq456 port's: the time (pause, one frame at a time, slower or faster: keys F3 to F7), an overlay
(F2), a bug report (F8: the state, the picture and the values, zipped in data/logs) and a web panel on this computer only
(http://127.0.0.1:8766, F9 opens it: debug.html): the places, the story's flags, the battles, the hero, the items, the savestates, the
memory. Nothing is noted for the achievements in this mode (window.py: progress.off).

The panel's requests run on the window's thread, between two frames (`gate`). What needs the game's code (another map, a battle) waits
for the hero to wait for the player on the map (GameEngineLoop's CheckInputs) and runs as a routine called from there.
"""

import io
import json
import queue
import threading
import time
import urllib.parse
import webbrowser
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pyglet
from pyglet.window import key

from . import cheats, language, menu, paths, progress, savestates, script, versions

PORT = 8766
PAGE = Path(__file__).with_name("debug.html")
SPEEDS = (0.1, 0.25, 0.5, 1.0, 2.0, 4.0, 8.0, 16.0)
KEYS = {key.F2: "overlay", key.F3: "pause", key.F4: "step", key.F5: "slower", key.F6: "faster", key.F7: "normal", key.F8: "report", key.F9: "panel"}
STEP_BURST, NOTE_SECONDS, TIMEOUT, MEMORY_MAX = 10, 4.0, 3.0, 4096
INIT_FIGHT, CHANGE_MAP = 0xE4DF, 0xD986           # A = the enemy; the map change once MapNumber and the hero's place are written
PLACE = {"map": (0x45,), "x": (0x3A, 0x8E, 0x90), "y": (0x3B, 0x8F, 0x92)}
# map -> where the hero arrives: (x, y), the stairs or the entrance (the overworld: before Tantegel Castle)
ARRIVALS = {1: (43, 43), 4: (11, 29), 5: (8, 8), 12: (0, 4), 8: (0, 15), 9: (0, 14), 7: (19, 23), 11: (29, 14), 10: (15, 0), 3: (0, 10),
            2: (10, 19), 15: (9, 0), 16: (8, 0), 17: (7, 0), 18: (0, 9), 19: (9, 0), 20: (0, 0), 6: (10, 29), 21: (0, 0), 22: (0, 7),
            23: (0, 0), 24: (6, 11), 25: (11, 2), 26: (14, 1), 27: (0, 4), 28: (0, 0), 29: (8, 9), 13: (4, 9), 14: (0, 4)}
BYTES = {"level": 0xC7, "hp": 0xC5, "mp": 0xC6, "herbs": 0xC0, "keys": 0xBF}
WORDS = {"exp": 0xBA, "gold": 0xBC}
EQUIPMENT = {"weapon": (5, 7, 0), "armor": (2, 7, 7), "shield": (0, 3, 14)}     # part -> its first bit, how many, the first one's name - 1
TEXTS = {"en": {"title": "DEBUG", "paused": "PAUSED", "state": "frame %d · map %d (%d, %d) · level %d · HP %d / %d · MP %d / %d", "battle": "battle: %s",
                "keys": "F2 overlay · F3 pause · F4 one frame (Shift: 10) · F5 / F6 slower / faster · F7 normal speed · F8 bug report · F9 panel",
                "panel": "Panel: %s (F9)", "speed": "Game speed: %s", "report": "Bug report written: %s", "report_failed": "Bug report failed: %s",
                "waiting": "As soon as the hero can move"},
         "fr": {"title": "DÉBOGAGE", "paused": "EN PAUSE", "state": "image %d · carte %d (%d, %d) · niveau %d · PV %d / %d · PM %d / %d", "battle": "combat : %s",
                "keys": "F2 infos · F3 pause · F4 une image (Maj : 10) · F5 / F6 plus lent / plus rapide · F7 vitesse normale · F8 rapport de bug · F9 panneau",
                "panel": "Panneau : %s (F9)", "speed": "Vitesse du jeu : %s", "report": "Rapport de bug écrit : %s", "report_failed": "Rapport de bug impossible : %s",
                "waiting": "Dès que le héros peut bouger"}}


class Debug:
    def __init__(self, window):
        self.window, self.machine = window, window.machine
        self.overlay, self.paused, self.steps, self.speed = True, False, 0, 1.0
        self.commands, self.notes, self.todo = queue.Queue(), [], None
        self.thread = threading.get_ident()
        self.label = self.box = self.server = None
        script.chain(self.machine, cheats.CHECK_INPUTS, self._waiting)
        try:
            self._serve()
        except OSError as error:
            print(f"Debug panel not started: {error}")

    @staticmethod
    def text(name):
        return TEXTS["fr" if language.current().startswith("fr") else "en"][name]

    # --- the time ---
    def key(self, symbol, modifiers):
        """A debug key -> True. (Alt + F4 closes the window.)"""
        action = KEYS.get(symbol) if not modifiers & key.MOD_ALT else None
        if action is None:
            return False
        if action == "overlay":
            self.overlay = not self.overlay
        elif action == "pause":
            self.set_paused(not self.paused)
        elif action == "step":
            self.step(STEP_BURST if modifiers & key.MOD_SHIFT else 1)
        elif action == "report":
            self.report()
        elif action == "panel":
            webbrowser.open(self.url())
        else:
            i = min(range(len(SPEEDS)), key=lambda n: abs(SPEEDS[n] - self.speed)) + {"slower": -1, "faster": 1}.get(action, 0)
            self.set_speed(1.0 if action == "normal" else SPEEDS[max(0, min(len(SPEEDS) - 1, i))])
        return True

    def set_paused(self, on):
        self.paused, self.steps = on, 0
        self.window.pacer.reset()

    def set_speed(self, speed):
        self.speed = max(SPEEDS[0], min(SPEEDS[-1], float(speed)))
        self.note(self.text("speed") % f"x{self.speed:g}")

    def step(self, count=1):
        if not self.paused:
            self.set_paused(True)
        self.steps += count

    def gate(self, frames):
        """At each refresh: the panel's commands, then how many frames to run (`frames`: those owed)."""
        while True:
            try:
                do, box = self.commands.get_nowait()
            except queue.Empty:
                break
            try:
                box["result"] = do()
            except Exception as error:
                box["error"] = f"{type(error).__name__}: {error}"
            box["done"].set()
        if not self.paused:
            return frames
        count = min(self.steps, 8)
        self.steps -= count
        return count

    def call(self, do):
        """Runs do() on the window's thread -> its result."""
        if threading.get_ident() == self.thread:
            return do()
        box = {"done": threading.Event()}
        self.commands.put((do, box))
        if not box["done"].wait(TIMEOUT):
            return {"error": "the window did not answer"}
        return {"error": box["error"]} if "error" in box else box.get("result")

    def note(self, text):
        self.notes = self.notes[-3:] + [(text, time.monotonic() + NOTE_SECONDS)]

    # --- what the game's code does: when the hero waits for the player ---
    def _waiting(self, cpu):
        do, self.todo = self.todo, None
        return bool(do and do(cpu))

    def _run(self, cpu, address):
        """The game's routine at `address`, as if called from where the hero waits."""
        back = versions.code(self.machine, cheats.CHECK_INPUTS) - 1
        for value in (back >> 8, back & 0xFF):
            self.machine.ram[0x100 | cpu.s] = value
            cpu.s = (cpu.s - 1) & 0xFF
        cpu.pc = address
        return True

    def _soon(self, do):
        self.todo = do
        self.note(self.text("waiting"))

    def go(self, number, x=None, y=None):
        """The hero on another map, at (x, y) (its entrance)."""
        number = int(number)
        if number not in ARRIVALS:
            raise ValueError(f"map {number}")
        at = {"map": number, "x": ARRIVALS[number][0] if x in (None, "") else int(x), "y": ARRIVALS[number][1] if y in (None, "") else int(y)}
        if not all(0 <= v < 120 for v in at.values()):
            raise ValueError(f"({at['x']}, {at['y']})")

        def change(cpu):
            for name, addresses in PLACE.items():
                for address in addresses:
                    self.machine.ram[address] = at[name]
            return self._run(cpu, CHANGE_MAP)
        self._soon(change)

    def fight(self, enemy):
        enemy = int(enemy)
        if not 0 <= enemy < progress.achievements.ENEMIES:
            raise ValueError(f"enemy {enemy}")

        def start(cpu):
            cpu.a = enemy
            return self._run(cpu, INIT_FIGHT)
        self._soon(start)

    # --- what the panel shows and changes ---
    def name(self, reference):
        return self.window.translation.name(reference)

    def state(self):
        ram, w = self.machine.ram, self.window
        word = lambda a: ram[a] | ram[a + 1] << 8
        equipment = ram[progress.EQUIPMENT]
        return {"frame": self.machine.frame, "paused": self.paused, "speed": self.speed, "speeds": SPEEDS, "language": language.current(),
                "game": "Dragon Quest" if w.japanese else "Dragon Warrior", "playing": w.in_adventure(),
                "map": ram[PLACE["map"][0]], "x": ram[PLACE["x"][0]], "y": ram[PLACE["y"][0]],
                "battle": self.name(f"enemy.{ram[progress.EN_NUMBER]:02}") if w.history.battle is not None else None,
                "hero": {**{k: ram[a] for k, a in BYTES.items()}, **{k: word(a) for k, a in WORDS.items()}, "max_hp": ram[cheats.MAX_HP], "max_mp": ram[cheats.MAX_MP]},
                "equipment": {k: equipment >> bit & count for k, (bit, count, _) in EQUIPMENT.items()},
                "bag": [n for i in range(4) for n in (ram[cheats.BAG + i] & 15, ram[cheats.BAG + i] >> 4)],
                "flags": {k: ram[a] for k, a in progress.FLAGS.items()}, "notes": [t for t, until in self.notes if until > time.monotonic()]}

    def lists(self):
        """What does not change: the maps, the enemies, the items in the game's language."""
        return {"maps": sorted(ARRIVALS), "enemies": [self.name(f"enemy.{n:02}") for n in range(progress.achievements.ENEMIES)],
                "items": {n: self.name(menu.ITEM_NAMES[n]) for n in cheats.ITEMS},
                "equipment": {k: [self.name(f"item.{first + n:02}") for n in range(count)] for k, (_, count, first) in EQUIPMENT.items()}}

    def slots(self):
        out = {}
        for n in range(1, 10) if self.window.in_adventure() else ():
            text, document = self.window.slot_status(n)
            out[n] = text if document is not None else None
        return out

    def memory(self, where, length):
        start, count = int(where, 16), max(1, min(int(length), MEMORY_MAX))
        data = bytes(self._byte(a) for a in range(start, min(start + count, 0x10000)))
        return {"lines": [f"{start + i:04X}  {data[i:i + 16].hex(' ')}" for i in range(0, len(data), 16)]}

    def _byte(self, address):
        if address < 0x2000:
            return self.machine.ram[address & 0x7FF]
        if 0x6000 <= address < 0x8000:
            return self.machine.prg_ram[address - 0x6000]
        return self.machine.cpu.read(address) if address >= 0x8000 else 0          # (the registers: reading them would change them)

    def write(self, where, data):
        start, data = int(where, 16), bytes.fromhex(data)
        for address, value in enumerate(data, start):
            if address < 0x2000:
                self.machine.ram[address & 0x7FF] = value
            elif 0x6000 <= address < 0x8000:
                self.machine.prg_ram[address - 0x6000] = value
            else:
                raise ValueError(f"${address:04X}: not RAM")

    def set_hero(self, name, value):
        value, ram, do = int(value), self.machine.ram, self.window.cheats
        if name == "level":
            do._set_word(cheats.EXP, do.level_exp(value))
            do.load_stats = True
        elif name in WORDS:
            do._set_word(WORDS[name], value)
            do.load_stats = do.load_stats or name == "exp"
        elif name in BYTES:
            most = {"hp": ram[cheats.MAX_HP], "mp": ram[cheats.MAX_MP], "herbs": cheats.MAX_HERBS, "keys": cheats.MAX_KEYS}[name]
            ram[BYTES[name]] = max(1 if name == "hp" else 0, min(most, value))
        elif name in EQUIPMENT:
            bit, count, _ = EQUIPMENT[name]
            ram[progress.EQUIPMENT] = ram[progress.EQUIPMENT] & ~(count << bit) & 0xFF | max(0, min(count, value)) << bit
            do.load_stats = True
        elif name.startswith("bag."):
            i, value = int(name[4:]), max(0, min(14, value))
            if not 0 <= i < 8:
                raise ValueError(name)
            address, shift = cheats.BAG + i // 2, 4 * (i % 2)
            ram[address] = ram[address] & ~(15 << shift) & 0xFF | value << shift
        else:
            raise ValueError(name)

    def command(self, c):
        what = c.get("cmd")
        if what == "pause":
            self.set_paused(True)
        elif what == "resume":
            self.set_paused(False)
        elif what == "step":
            self.step(max(1, min(int(c.get("n", 1)), 600)))
        elif what == "speed":
            self.set_speed(c["value"])
        elif what == "report":
            self.report()
        elif what == "go":
            self.go(c["map"], c.get("x"), c.get("y"))
        elif what == "fight":
            self.fight(c["enemy"])
        elif what == "hero":
            self.set_hero(c["name"], c["value"])
        elif what == "heal":
            self.window.cheats.heal()
        elif what == "flag":
            address, bit = progress.FLAGS[c["flag"]], 1 << int(c["bit"])
            self.machine.ram[address] = (self.machine.ram[address] | bit if c["on"] else self.machine.ram[address] & ~bit) & 0xFF
        elif what == "save_state":
            self.window.save_slot(int(c["slot"]))
        elif what == "load_state":
            self.window.load_slot(int(c["slot"]))
        elif what == "write":
            self.write(c["where"], c["bytes"])
        else:
            return {"error": f"unknown command {what}"}
        return {"ok": True}

    def report(self):
        """F8: data/logs/bug_<date>.zip: the console's state (a savestate: it opens as one), the picture, the values."""
        try:
            folder = paths.DATA / "logs"
            folder.mkdir(parents=True, exist_ok=True)
            path = folder / time.strftime("bug_%Y%m%d_%H%M%S.zip")
            state = folder / "bug.tmp"
            savestates.save(state, self.machine, self.window.rom_crc, None, self.window.logs.current)
            picture = io.BytesIO()
            pyglet.image.get_buffer_manager().get_color_buffer().save("bug.png", file=picture)
            with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
                z.write(state, "State.dwstate")
                z.writestr("Picture.png", picture.getvalue())
                z.writestr("Values.json", json.dumps({**self.state(), "ram": bytes(self.machine.ram).hex()}, ensure_ascii=False, indent=1))
            state.unlink()
            self.note(self.text("report") % path)
        except Exception as error:
            self.note(self.text("report_failed") % error)

    # --- the panel ---
    def url(self):
        return f"http://127.0.0.1:{self.server.server_address[1]}/" if self.server else ""

    def _serve(self):
        debug = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def _send(self, code, body, kind="application/json; charset=utf-8"):
                raw = body if isinstance(body, bytes) else json.dumps(body).encode("utf-8")
                self.send_response(code)
                self.send_header("Content-Type", kind)
                self.send_header("Content-Length", str(len(raw)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(raw)

            def _ours(self):
                """Asked by the panel's own page (no other site's: its Host, and for a command its Origin)."""
                here = debug.url().rstrip("/")
                return self.headers.get("Host") == here[len("http://"):] and self.headers.get("Origin", here) == here

            def do_GET(self):
                at = urllib.parse.urlparse(self.path)
                asked = dict(urllib.parse.parse_qsl(at.query))
                pages = {"/api/state": debug.state, "/api/lists": debug.lists, "/api/slots": debug.slots,
                         "/api/memory": lambda: debug.memory(asked.get("where", "0"), asked.get("len", 256))}
                if not self._ours():
                    self._send(403, {"error": "local only"})
                elif at.path == "/":
                    self._send(200, PAGE.read_bytes(), "text/html; charset=utf-8")
                elif at.path in pages:
                    self._send(200, debug.call(pages[at.path]))
                else:
                    self._send(404, {"error": "not found"})

            def do_POST(self):
                try:
                    asked = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
                except ValueError:
                    return self._send(400, {"error": "not JSON"})
                if not self._ours() or self.path != "/api/cmd":
                    return self._send(403, {"error": "local only"})
                self._send(200, debug.call(lambda: debug.command(asked)))

        for port in (PORT, 0):                             # (the usual port, or any free one)
            try:
                self.server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
                break
            except OSError:
                if not port:
                    raise
        self.server.daemon_threads = True
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        print(f"Debug panel: {self.url()}", flush=True)

    # --- the overlay ---
    def lines(self):
        s = self.state()
        hero = s["hero"]
        out = [f"{self.text('title')} x{s['speed']:g}" + (f"  {self.text('paused')}" if s["paused"] else ""),
               self.text("state") % (s["frame"], s["map"], s["x"], s["y"], hero["level"], hero["hp"], hero["max_hp"], hero["mp"], hero["max_mp"])]
        if s["battle"]:
            out.append(self.text("battle") % s["battle"])
        return out + s["notes"] + [self.text("keys")] + ([self.text("panel") % self.url()] if self.server else [])

    def draw(self):
        if not self.overlay:
            return
        if self.label is None:
            self.label = pyglet.text.Label("", font_name=("Consolas", "DejaVu Sans Mono", "Courier New"), font_size=10, color=(180, 255, 180, 255),
                                           multiline=True, width=1400, anchor_y="top")
            self.box = pyglet.shapes.Rectangle(0, 0, 10, 10, color=(0, 0, 0, 170))
        text = "\n".join(self.lines())
        if self.label.text != text:
            self.label.text = text
        self.label.x, self.label.y = 10, self.window.height - 8
        self.box.x, self.box.y = 4, self.window.height - 12 - self.label.content_height
        self.box.width, self.box.height = self.label.content_width + 14, self.label.content_height + 8
        self.box.draw()
        self.label.draw()
