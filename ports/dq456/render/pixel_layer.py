"""The battle's monsters on the game's own pixels ("Pixel perfect"): drawn off screen, one pixel for one of their pictures' whatever the turn and the size of their pieces (as the DS showed
them), then laid on the scene a whole number of times larger, on its pixels: every pixel of a monster is a square, all of the same size."""
import ctypes, math
import numpy as np
from pyglet import gl
from pyglet.graphics.shader import Shader, ShaderProgram
from ports.dq456.render import gl_errors as GE

UNIT = 20.0                                          # pixels of the monsters' pictures a unit of the battle (the three games)
GROUND = (0.0, 3.5625, -29.859375, 1.0)              # where the monsters stand (the three games): the point that stays in place, whatever the scale
REST = (0.0, 4.75, -39.8125)                         # where a battle's camera comes to rest after its opening zoom (the three games)

VERTEX = '''#version 330 core
in vec2 position; uniform float depth;
void main() { gl_Position = vec4(position, depth, 1.0); }'''

FRAG = '''#version 330 core
uniform sampler2D tex; uniform vec2 origin; uniform float k; out vec4 fragColor;
void main() {
    ivec2 p = ivec2(floor((gl_FragCoord.xy - origin) / k));
    if (any(lessThan(p, ivec2(0))) || any(greaterThanEqual(p, textureSize(tex, 0)))) discard;
    fragColor = texelFetch(tex, p, 0); }'''


class WholeSize:
    """How many pixels of the screen a pixel of the game's pictures takes: a whole number, the nearest one, while the camera keeps its distance; its zooms followed as they go, never by steps."""
    real = None; still = 0

    def at(self, real, rest=None):
        """`real`: its size for the camera, now; `rest`: the one its zoom ends at, when it is known."""
        if real < 1: self.real = None; return real          # (smaller than a pixel of the screen: as it is)
        if self.real is None or abs(real / self.real - 1) > 0.25: self.k = max(1, round(rest or real)); self.f = self.k / (rest or real)          # (the first picture, or another one)
        self.still = self.still + 1 if self.real is not None and abs(real / self.real - 1) < 1e-4 else 0
        if self.still > 6:          # (come to rest: gently brought to the nearest whole number)
            if abs(real - self.k) > 0.6: self.k = max(1, round(real))
            self.f += (self.k / real - self.f) * 0.2
        self.real = real; k = self.f * real
        return float(round(k)) if abs(k - round(k)) < 0.01 else k


def whole_scale(M, size, whole):
    """(the battle's matrix M brought to the scale at which a pixel of the monsters is k pixels of the scene of `size` (W, H), around the point where they stand; k, `whole`'s (WholeSize); that
    point, in pixels of the scene)."""
    W, H = size; c = M @ np.array(GROUND)
    x, y = (c[0] / c[3] * 0.5 + 0.5) * W, (c[1] / c[3] * 0.5 + 0.5) * H
    real = float(np.linalg.norm(M[0, :3])) * W / 2 / c[3] / UNIT; k = whole.at(real, real * c[3] / float(M[3, :3] @ (np.array(GROUND[:3]) - REST))); f = k / real
    S = np.diag([f, f, 1.0, 1.0]); S[0, 3] = 2 * (round(x) + (W / 2 - x) * f) / W - 1; S[1, 3] = 2 * (round(y) + (H / 2 - y) * f) / H - 1
    return S @ M, k, (int(round(x)), int(round(y)))


class PixelLayer:
    def __init__(self):
        self.size = None; self.tex = gl.GLuint(); self.fbo = gl.GLuint(); self.prog = None; self.vl = None

    def _create(self, w, h):
        GE.clear()
        if self.size is None: gl.glGenTextures(1, ctypes.byref(self.tex)); gl.glGenFramebuffers(1, ctypes.byref(self.fbo))
        gl.glBindTexture(gl.GL_TEXTURE_2D, self.tex)
        gl.glTexImage2D(gl.GL_TEXTURE_2D, 0, gl.GL_RGBA8, w, h, 0, gl.GL_RGBA, gl.GL_UNSIGNED_BYTE, None)
        for p, v in ((gl.GL_TEXTURE_MIN_FILTER, gl.GL_NEAREST), (gl.GL_TEXTURE_MAG_FILTER, gl.GL_NEAREST), (gl.GL_TEXTURE_WRAP_S, gl.GL_CLAMP_TO_EDGE), (gl.GL_TEXTURE_WRAP_T, gl.GL_CLAMP_TO_EDGE)):
            gl.glTexParameteri(gl.GL_TEXTURE_2D, p, v)
        gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, self.fbo); gl.glFramebufferTexture2D(gl.GL_FRAMEBUFFER, gl.GL_COLOR_ATTACHMENT0, gl.GL_TEXTURE_2D, self.tex, 0)
        GE.check('pixel layer'); self.size = (w, h)

    def begin(self, M, size, k, at, region):
        """Draws from now on into the layer: M, k, at: whole_scale's for the scene of `size`; region: (x, y, w, h), the part of the scene it covers. -> the matrix to draw with."""
        self.scene = gl.GLint(); gl.glGetIntegerv(gl.GL_DRAW_FRAMEBUFFER_BINDING, ctypes.byref(self.scene)); self.view = size; self.k = k
        x, y, w, h = region; size_px = (math.ceil(w / k) + 2, math.ceil(h / k) + 2)
        if self.size is None or self.size[0] < size_px[0] or self.size[1] < size_px[1]: self._create(*(max(a, b) for a, b in zip(size_px, self.size or (0, 0))))
        self.origin = tuple(a - ((a - b) // k + 1) * k for a, b in zip(at, (x, y)))          # (the scene's pixel of its first one: a corner of a pixel of the monsters')
        gl.glDisable(gl.GL_SCISSOR_TEST); gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, self.fbo); gl.glViewport(0, 0, *size_px)
        gl.glClearColor(0.0, 0.0, 0.0, 0.0); gl.glClear(gl.GL_COLOR_BUFFER_BIT)
        gl.glBlendFuncSeparate(gl.GL_SRC_ALPHA, gl.GL_ONE_MINUS_SRC_ALPHA, gl.GL_ONE, gl.GL_ONE_MINUS_SRC_ALPHA)
        S = np.eye(4); c = M @ np.array(GROUND); self.depth = float(c[2] / c[3])
        for i in (0, 1): S[i, i] = size[i] / (k * size_px[i]); S[i, 3] = (size[i] - 2 * self.origin[i]) / (k * size_px[i]) - 1
        return S @ M

    def end(self, region):
        """The layer laid on the scene, inside `region`, where the monsters stand: behind what of the scenery is nearer (DQ V: Bjørn the Behemoose behind the rampart), as their shader's ZTest LEqual."""
        if self.prog is None:
            self.prog = ShaderProgram(Shader(VERTEX, 'vertex'), Shader(FRAG, 'fragment'))
            self.vl = self.prog.vertex_list(6, gl.GL_TRIANGLES, position=('f', [-1, -1, 1, -1, 1, 1, -1, -1, 1, 1, -1, 1]))
        gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, self.scene.value); gl.glViewport(0, 0, *self.view)
        gl.glEnable(gl.GL_SCISSOR_TEST); gl.glScissor(*region); gl.glBlendFunc(gl.GL_ONE, gl.GL_ONE_MINUS_SRC_ALPHA)
        self.prog.use(); self.prog['depth'] = self.depth; self.prog['origin'] = tuple(float(v) for v in self.origin); self.prog['k'] = float(self.k)
        gl.glActiveTexture(gl.GL_TEXTURE0); gl.glBindTexture(gl.GL_TEXTURE_2D, self.tex); self.vl.draw(gl.GL_TRIANGLES); self.prog.stop()
        gl.glBlendFunc(gl.GL_SRC_ALPHA, gl.GL_ONE_MINUS_SRC_ALPHA)
