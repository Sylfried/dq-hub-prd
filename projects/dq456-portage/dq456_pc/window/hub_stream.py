"""The hub's battles shown in the hub's own page (--hub-stream, with --hub-battles): the game's window stays hidden, what it draws goes to the page as pictures, the page's keys and mouse
come back, and the page asks what the Rush page of the Esc menu asks elsewhere (window/rush_window.py).

Drawn in a framebuffer of its own (a hidden window's own one holds nothing): what the port draws "in the window" (framebuffer 0) goes there. A server on this computer alone (any free port, a
secret in its address), told on the console once the game runs ("HUB STREAM <address>"):

  GET <address>frame?after=N&state=S   waits for a picture newer than the Nth, or a state newer than the Sth (1 second at most): the picture (JPEG, or nothing), its number, the state
                                       (JSON: RushMixin.hub_state) and its number in the headers X-Frame, X-State, X-States
  POST <address>input                  [[kind, ...]...]: "key" name down, "mouse" x y (0 to 1, from the top left), "button" name down, "wheel" by, "focus" yes
  POST <address>do                     {"do": ...}: RushMixin.hub_do

Nothing of the player's is written but the battles' results (progress.json). Without the page for a while, or without battles, the process closes."""
import ctypes, json, os, queue, secrets, sys, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse
import pyglet
from pyglet import gl
from pyglet.event import EventDispatcher

RATE = 60                                                    # pictures a second at most
QUALITY = 88
IDLE, ALONE = 900.0, 90.0                                    # seconds before the process closes: no battle, no page
K = pyglet.window.key
KEYS = {**{n: getattr(K, n) for n in ('UP', 'DOWN', 'LEFT', 'RIGHT', 'RETURN', 'SPACE', 'BACKSPACE', 'ESCAPE', 'TAB', 'LSHIFT')}, **{chr(c): getattr(K, chr(c)) for c in range(ord('A'), ord('Z') + 1)}}
ACTIONS = {K.UP: 'up', K.DOWN: 'down', K.LEFT: 'left', K.RIGHT: 'right', K.RETURN: 'A', K.SPACE: 'A'}          # (what the page's keys do, whatever the player's: the hub's own keys)
BUTTONS = {'left': pyglet.window.mouse.LEFT, 'right': pyglet.window.mouse.RIGHT}


def _made(function):
    v = gl.GLuint(0); function(1, ctypes.byref(v)); return v.value


def full_speed():
    """Windows 11 slows down a process that shows no window (its processor, its timers): not this one."""
    if sys.platform != 'win32': return
    class Throttling(ctypes.Structure): _fields_ = [('version', ctypes.c_ulong), ('control', ctypes.c_ulong), ('state', ctypes.c_ulong)]
    t = Throttling(1, 1 | 4, 0)          # (the execution speed and the timers' resolution: neither throttled)
    try: ctypes.windll.kernel32.SetProcessInformation(ctypes.c_void_p(-1), 4, ctypes.byref(t), ctypes.sizeof(t))          # (this process; ProcessPowerThrottling)
    except (AttributeError, OSError): pass          # (Windows before 10)


class HubStream:
    def __init__(self, window):
        full_speed()
        self.w = window; self.area = window.get_framebuffer_size(); self.lock = threading.Condition(); self.inbox = queue.Queue()
        self.jpeg, self.n, self.state, self.states = b'', 0, '{}', 0; self.raw = None; self.asked = self.busy = time.monotonic(); self.next = 0.0; self.pos = (0, 0)
        self._framebuffer(); self.server = self.address = None
        threading.Thread(target=self._encode, name='hub pictures', daemon=True).start()

    # --- drawing ---
    def _framebuffer(self):
        w, h = self.area; real = gl.glBindFramebuffer; fbo = _made(gl.glGenFramebuffers)
        depth, color = _made(gl.glGenRenderbuffers), _made(gl.glGenRenderbuffers)
        real(gl.GL_FRAMEBUFFER, fbo)
        for rb, form, where in ((color, gl.GL_RGBA8, gl.GL_COLOR_ATTACHMENT0), (depth, gl.GL_DEPTH24_STENCIL8, gl.GL_DEPTH_STENCIL_ATTACHMENT)):
            gl.glBindRenderbuffer(gl.GL_RENDERBUFFER, rb); gl.glRenderbufferStorage(gl.GL_RENDERBUFFER, form, w, h)
            gl.glFramebufferRenderbuffer(gl.GL_FRAMEBUFFER, where, gl.GL_RENDERBUFFER, rb)
        state = gl.glCheckFramebufferStatus(gl.GL_FRAMEBUFFER)
        if state != gl.GL_FRAMEBUFFER_COMPLETE: raise RuntimeError('incomplete framebuffer (%#x)' % state)
        gl.glBindFramebuffer = lambda target, n: real(target, n or fbo)          # (every module calls it as gl.glBindFramebuffer)
        self.rest = [(gl.GLubyte * (w * h * 4))() for _ in range(3)]             # (one read into, one waiting, one encoded)

    def show(self):
        """In place of showing the frame: read for the page, at RATE."""
        t = time.perf_counter()
        if self.w.hub_shown() and time.monotonic() - self.asked < 2.0:
            with self.lock: buf = self.rest.pop() if self.rest else None
            if buf is not None:
                gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, 0); gl.glPixelStorei(gl.GL_PACK_ALIGNMENT, 4)
                gl.glReadPixels(0, 0, *self.area, gl.GL_BGRA, gl.GL_UNSIGNED_BYTE, buf)
                with self.lock:
                    if self.raw is not None: self.rest.append(self.raw)
                    self.raw = buf; self.lock.notify_all()
        else: gl.glFlush()
        self.next = max(t, self.next + 1.0 / RATE)
        if self.next > time.perf_counter(): time.sleep(max(0.0, self.next - time.perf_counter()))

    def _encode(self):
        from PIL import Image
        import io
        while True:
            with self.lock:
                while self.raw is None: self.lock.wait()
                buf, self.raw = self.raw, None
            out = io.BytesIO()
            try: Image.frombuffer('RGB', self.area, buf, 'raw', 'BGRX', 0, -1).save(out, 'JPEG', quality=QUALITY, subsampling=0)
            except Exception as ex: print('Hub stream: picture not made (%r)' % (ex,), flush=True)
            with self.lock:
                self.rest.append(buf)
                if out.tell(): self.jpeg = out.getvalue(); self.n += 1; self.lock.notify_all()

    # --- each loop of the window ---
    def pump(self):
        """What the page sent; the state told. -> False when nothing runs (no battle: the engine is left alone)."""
        while True:
            try: kind, data = self.inbox.get_nowait()
            except queue.Empty: break
            try:
                if kind == 'do': self.w.hub_do(data)
                else:
                    for ev in data: self._input(*ev)
            except Exception as ex: print('Hub stream: %s %r not done (%r)' % (kind, data, ex), flush=True)
        quiet = self.w._focus_lost or not self.w.hub_shown()
        if quiet != self.w.sound.out_of_focus: self.w.sound.lose_focus(quiet)
        state = self.w.hub_state(); now = time.monotonic(); text = json.dumps(state)
        if text != self.state:
            with self.lock: self.state = text; self.states += 1; self.lock.notify_all()
        idle = state['state'] == 'over'
        if not idle: self.busy = now
        if now - self.busy > IDLE or now - self.asked > ALONE: os._exit(0)          # (nothing of the player's to keep)
        return not idle

    def _input(self, kind, *v):
        w = self.w
        if kind == 'focus': (w.on_activate if v[0] else w.on_deactivate)(); return
        if kind == 'key':
            symbol = KEYS.get(v[0]); down = bool(v[1])
            if symbol is None: return
            codes = [c for c in w.reg.codes(ACTIONS.get(symbol, '')) if c] if symbol in ACTIONS else []
            if w.reg.action_of(symbol) is None or symbol == K.RETURN: symbol = codes[0] if codes else symbol
            if down and not w.hub_playing(): return
            EventDispatcher.dispatch_event(w, 'on_key_press' if down else 'on_key_release', symbol, 0); return
        if not w.hub_playing(): return
        if kind == 'mouse':
            x, y = int(float(v[0]) * w.width), int((1.0 - float(v[1])) * w.height); dx, dy = x - self.pos[0], y - self.pos[1]; self.pos = (x, y)
            w.on_mouse_motion(x, y, dx, dy)
        elif kind == 'button' and v[0] in BUTTONS: (w.on_mouse_press if v[1] else w.on_mouse_release)(*self.pos, BUTTONS[v[0]], 0)
        elif kind == 'wheel': w.on_mouse_scroll(*self.pos, 0, float(v[0]))

    # --- the server ---
    def start(self):
        stream, token = self, '/' + secrets.token_urlsafe(16) + '/'

        class Handler(BaseHTTPRequestHandler):
            protocol_version = 'HTTP/1.1'; disable_nagle_algorithm = True

            def log_message(self, *a): pass

            def _send(self, code, body=b'', headers=()):
                head = ['HTTP/1.1 %d OK' % code, 'Content-Length: %d' % len(body), 'Content-Type: image/jpeg', 'Cache-Control: no-store', 'Access-Control-Allow-Origin: *',
                        'Access-Control-Expose-Headers: X-Frame, X-State, X-States'] + ['%s: %s' % h for h in headers]
                self.wfile.write(('\r\n'.join(head) + '\r\n\r\n').encode('ascii') + body)          # (in one go)

            def do_GET(self):
                u = urlparse(self.path)
                if u.path != token + 'frame': return self._send(404)
                q = {k: v[-1] for k, v in parse_qs(u.query).items()}; after = int(q.get('after', 0)); known = int(q.get('state', 0)); end = time.monotonic() + 1.0
                stream.asked = time.monotonic()
                with stream.lock:
                    while stream.n <= after and stream.states == known and time.monotonic() < end: stream.lock.wait(0.25)
                    n, jpeg, state, states = stream.n, stream.jpeg, stream.state, stream.states
                self._send(200, jpeg if n > after else b'', (('X-Frame', n), ('X-State', state), ('X-States', states)))

            def do_POST(self):
                try:
                    data = json.loads(self.rfile.read(int(self.headers.get('Content-Length') or 0)) or b'null'); kind = self.path[len(token):]
                    if not self.path.startswith(token) or kind not in ('input', 'do') or not isinstance(data, list if kind == 'input' else dict): return self._send(404)
                    stream.asked = time.monotonic(); stream.inbox.put((kind, data)); self._send(200)
                except (ValueError, OSError): pass

        self.server = ThreadingHTTPServer(('127.0.0.1', 0), Handler); self.server.daemon_threads = True
        threading.Thread(target=self.server.serve_forever, name='hub stream', daemon=True).start()
        self.address = 'http://127.0.0.1:%d%s' % (self.server.server_address[1], token)
        print('HUB STREAM ' + self.address, flush=True)
