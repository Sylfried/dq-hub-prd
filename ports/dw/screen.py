"""The picture in the window, drawn through a shader: the filters of the NES emulators (Display > Filter).

The picture (NES pixels) is a texture read pixel by pixel (texelFetch); the shader computes each window pixel:
- nearest: the NES pixels, as they are (uneven by one window pixel at sizes that are not whole);
- sharp: the NES pixels with their edges smoothed over one window pixel (even pixels at any size, still sharp);
- smooth: bilinear;
- scanlines: a dark line between the NES lines, as on a television (the beam lights each line);
- crt, crt_curved: a television tube: beams that widen with brightness and blur a little across, scanlines, the red, green and
  blue stripes of an aperture grille, a darker border; curved: the tube's bulge;
- composite: the NES's composite video (NTSC): colour bleeding across (chroma blurred wider than luma), soft scanlines;
- lcd: the grid between the pixels of a handheld's screen;
- scale2x: the EPX / Scale2x pixel-art smoothing (each NES pixel made of 4, its diagonals following the neighbours' edges).
Light is computed in linear space (gamma 2.2) for the television filters.
"""

from pyglet import gl
from pyglet.graphics.shader import Shader, ShaderProgram

FILTERS = ("nearest", "sharp", "smooth", "scanlines", "crt", "crt_curved", "composite", "lcd", "scale2x")

VERTEX = """#version 150 core
in vec2 position;
in vec2 tex_coords;
out vec2 uv;

uniform WindowBlock
{
    mat4 projection;
    mat4 view;
} window;

void main()
{
    gl_Position = window.projection * window.view * vec4(position, 0.0, 1.0);
    uv = tex_coords;
}
"""

FRAGMENT = """#version 150 core
in vec2 uv;
out vec4 final_colour;

uniform sampler2D picture;
uniform int mode;
uniform vec2 source_size;      // the picture, in NES pixels
uniform vec2 output_size;      // the window pixels it covers
uniform vec4 whole;            // where it is in the whole picture (x, y, width, height, 0 to 1): the television's tube is the whole's

vec3 fetch(vec2 texel)        // the NES pixel at integer coordinates (clamped to the picture)
{
    return texelFetch(picture, ivec2(clamp(texel, vec2(0.0), source_size - 1.0)), 0).rgb;
}

vec3 lin(vec3 c) { return pow(c, vec3(2.2)); }
vec3 unlin(vec3 c) { return pow(max(c, 0.0), vec3(1.0 / 2.2)); }

vec3 interpolated(vec2 pos, vec2 sharpness)    // bilinear between the 4 nearest NES pixels; sharpness 1: plain bilinear
{
    vec2 p = pos - 0.5;
    vec2 i = floor(p);
    vec2 f = clamp((fract(p) - 0.5) * sharpness + 0.5, 0.0, 1.0);
    return mix(mix(fetch(i), fetch(i + vec2(1.0, 0.0)), f.x), mix(fetch(i + vec2(0.0, 1.0)), fetch(i + vec2(1.0, 1.0)), f.x), f.y);
}

vec3 row_blur(float x, float row, float width)   // linear light of a NES line around x, a gaussian `width` NES pixels wide
{
    float start = floor(x - 0.5) - 1.0;
    vec3 sum = vec3(0.0);
    float total = 0.0;
    for (int k = 0; k < 4; k++) {
        float cx = start + float(k);
        float d = (cx + 0.5 - x) / width;
        float w = exp(-d * d);
        sum += lin(fetch(vec2(cx, row))) * w;
        total += w;
    }
    return sum / total;
}

vec3 scanlined(vec2 pos, float depth, float blur)   // linear light: each NES line a beam, darker between the lines
{
    float y = pos.y - 0.5;
    float row = floor(y);
    float d = y - row;
    vec3 a = row_blur(pos.x, row, blur);
    vec3 b = row_blur(pos.x, row + 1.0, blur);
    float la = dot(a, vec3(0.3, 0.6, 0.1)), lb = dot(b, vec3(0.3, 0.6, 0.1));
    float sa = mix(0.22, 0.42, sqrt(la)), sb = mix(0.22, 0.42, sqrt(lb));   // a brighter beam is wider
    float wa = exp(-0.5 * d * d / (sa * sa)), wb = exp(-0.5 * (1.0 - d) * (1.0 - d) / (sb * sb));
    vec3 beams = a * wa + b * wb;
    vec3 flat_ = mix(a, b, smoothstep(0.0, 1.0, d));
    return mix(flat_, beams * 1.25, depth);
}

vec2 bulge(vec2 p)            // a curved tube
{
    vec2 c = p * 2.0 - 1.0;
    c *= vec2(1.0 + c.y * c.y * 0.035, 1.0 + c.x * c.x * 0.05);
    return c * 0.5 + 0.5;
}

vec3 tube(vec2 at, bool curved)
{
    vec3 c = scanlined(at * source_size, 1.0, 0.75);
    float m = mod(floor(gl_FragCoord.x), 3.0);              // the aperture grille's stripes
    vec3 grille = m < 1.0 ? vec3(1.0, 0.72, 0.72) : (m < 2.0 ? vec3(0.72, 1.0, 0.72) : vec3(0.72, 0.72, 1.0));
    c *= grille * 1.3;
    vec2 p = whole.xy + at * whole.zw, v = p * (1.0 - p);     // darker towards the border
    c *= pow(clamp(v.x * v.y * 16.0, 0.0, 1.0), curved ? 0.25 : 0.12);
    return unlin(c);
}

vec3 yiq(vec3 c) { return mat3(0.299, 0.596, 0.211, 0.587, -0.274, -0.523, 0.114, -0.322, 0.312) * c; }
vec3 rgb(vec3 c) { return mat3(1.0, 1.0, 1.0, 0.956, -0.272, -1.106, 0.621, -0.647, 1.703) * c; }

vec3 composite(vec2 pos)      // luma a little soft, chroma blurred wider (colour bleeding), soft scanlines
{
    float row = floor(pos.y);
    float luma = 0.0, lw = 0.0;
    vec2 chroma = vec2(0.0);
    float cw = 0.0;
    for (int k = -4; k <= 4; k++) {
        float x = pos.x + float(k) * 0.5;
        vec3 s = yiq(fetch(vec2(floor(x), row)));
        float wl = exp(-float(k * k) / 2.0), wc = exp(-float(k * k) / 10.0);
        luma += s.x * wl; lw += wl;
        chroma += s.yz * wc; cw += wc;
    }
    vec3 c = lin(clamp(rgb(vec3(luma / lw, chroma / cw)), 0.0, 1.0));
    float d = fract(pos.y) - 0.5;
    c *= mix(1.0, 1.15 - 1.2 * d * d * 2.0, 0.6);
    return unlin(c);
}

vec3 lcd(vec2 pos)
{
    vec2 scale = output_size / source_size;
    vec2 inside = fract(pos) * scale;                         // window pixels from the NES pixel's corner
    vec3 c = fetch(floor(pos));
    float edge = (inside.x < 1.0 || inside.y < 1.0) && scale.x >= 3.0 ? 0.72 : 1.0;
    return c * edge;
}

bool same(vec3 a, vec3 b) { return all(equal(a, b)); }

vec3 scale2x(vec2 pos)
{
    vec2 i = floor(pos), f = fract(pos);
    vec3 p = fetch(i);
    vec3 up = fetch(i + vec2(0.0, 1.0)), down = fetch(i - vec2(0.0, 1.0));     // (the texture's rows go up)
    vec3 left = fetch(i - vec2(1.0, 0.0)), right = fetch(i + vec2(1.0, 0.0));
    if (same(up, down) || same(left, right))
        return p;
    if (f.y >= 0.5)
        return f.x < 0.5 ? (same(left, up) ? left : p) : (same(up, right) ? right : p);
    return f.x < 0.5 ? (same(down, left) ? left : p) : (same(right, down) ? right : p);
}

void main()
{
    vec2 at = mode == 5 ? (bulge(whole.xy + uv * whole.zw) - whole.xy) / whole.zw : uv;
    if (at.x < 0.0 || at.y < 0.0 || at.x > 1.0 || at.y > 1.0) {
        final_colour = vec4(0.0, 0.0, 0.0, whole.z == 1.0 ? 1.0 : 0.0);
        return;
    }
    vec2 pos = at * source_size;
    vec3 c;
    if (mode == 0)
        c = fetch(floor(pos));
    else if (mode == 1)
        c = interpolated(pos, output_size / source_size);
    else if (mode == 2)
        c = interpolated(pos, vec2(1.0));
    else if (mode == 3)
        c = unlin(scanlined(pos, 0.75, 0.5));
    else if (mode == 4 || mode == 5)
        c = tube(at, mode == 5);
    else if (mode == 6)
        c = composite(pos);
    else if (mode == 7)
        c = lcd(pos);
    else
        c = scale2x(pos);
    final_colour = vec4(c, texelFetch(picture, ivec2(clamp(floor(pos), vec2(0.0), source_size - 1.0)), 0).a);
}
"""


PLAIN = """#version 150 core
in vec2 uv;
out vec4 final_colour;
uniform sampler2D picture;
uniform vec2 source_size;

void main()
{
    final_colour = texelFetch(picture, ivec2(clamp(floor(uv * source_size), vec2(0.0), source_size - 1.0)), 0);
}
"""


class Screen:
    """The quad a picture is drawn on, and its shader (the plain NES pixels if the graphics driver refuses the filters'). `over`:
    the Screen of the picture this one is drawn over (its shader)."""

    def __init__(self, over=None):
        self.over = over
        self.program, self.filters = (over.program, over.filters) if over else self._programs()
        self.quad = self.program.vertex_list_indexed(4, gl.GL_TRIANGLES, [0, 1, 2, 0, 2, 3],
                                                     position=("f", [0.0] * 8), tex_coords=("f", [0, 0, 1, 0, 1, 1, 0, 1]))
        self.x = self.y = 0.0
        self.width = self.height = 1.0

    @staticmethod
    def _programs():
        """(the shader, whether it has the filters)"""
        try:
            return ShaderProgram(Shader(VERTEX, "vertex"), Shader(FRAGMENT, "fragment")), True
        except Exception as error:
            print(f"Display filters unavailable ({error}): the NES pixels as they are", flush=True)
            return ShaderProgram(Shader(VERTEX, "vertex"), Shader(PLAIN, "fragment")), False

    def place(self, x, y, width, height):
        """The picture's rectangle in the window (window units)."""
        self.x, self.y, self.width, self.height = x, y, width, height
        self.quad.position[:] = [x, y, x + width, y, x + width, y + height, x, y + height]

    def draw(self, texture, filter_name, pixel_ratio=1.0):
        program = self.program
        program.use()
        program["source_size"] = (float(texture.width), float(texture.height))
        program["picture"] = 0
        if self.filters:
            program["mode"] = FILTERS.index(filter_name) if filter_name in FILTERS else 0
            program["output_size"] = (self.width * pixel_ratio, self.height * pixel_ratio)
            below = self.over or self
            program["whole"] = ((self.x - below.x) / below.width, (self.y - below.y) / below.height, self.width / below.width, self.height / below.height)
        gl.glActiveTexture(gl.GL_TEXTURE0)
        gl.glBindTexture(texture.target, texture.id)
        gl.glEnable(gl.GL_BLEND)
        gl.glBlendFunc(gl.GL_SRC_ALPHA, gl.GL_ONE_MINUS_SRC_ALPHA)
        self.quad.draw(gl.GL_TRIANGLES)
        program.stop()
