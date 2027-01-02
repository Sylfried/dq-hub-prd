"use strict";
// Dragon Quest IV's maps, as Dragon Warrior's (gallery.js): a journal's, as its latest save has it (the
// maps it explored, its party where and as the game has it: its order, its dead in their coffins, its guests, its wagon), or
// Libre's (every map, walked freely by the characters chosen, with the wagon or not). The towns, castles and dungeons in 3D
// as the game shows them (its own maps, its camera, turned and leaned at will), the three worlds from above, revealed as
// they were explored. hub/maps4.py reads the player's files; what a map holds at a moment of the story (a journal's, or the
// one Libre chose: its chapter, how far, the time of day) is the game's own engine's answer (its state()).
const M4 = { maps: new Map(), files: new Map(), sheets: new Map(), lanes: [Promise.resolve(), Promise.resolve()], moments: new Map(), live: new Map(), keys: new Set(), view: { yaw: 0, tilt: 0, zoom: 1, at: null }, me: null, key: null, tiles: [] };
const M4_TILT = Math.atan2(28.94, 26.96) - 0.2 * Math.PI / 180, M4_FOV = 9.5 * 4 / 3 * Math.PI / 180, M4_DIST = 35.55, M4_RISE = 0.138, M4_SHOWS = 96;      // the game's camera in a town
const M4_R = 0.35, M4_SPEED = 4.8, M4_GAP = 0.8;              // a character's room, its pace (units a second), the party's line
const M4_WR = 5, M4_WSPEED = 90, M4_WVIEW = 256;              // on a world, in pixels of the map (the sight: 256 high)
const M4_PIXEL = 0.036, M4_BODY = [0.65, 1];                  // a pixel of a character's sheet in a town, what of one shows
const M4_KEEP = 120, M4_FILES = 500;                          // the maps kept ready, those whose files are (a megabyte each at most)
const M4_TWO = 2 * Math.PI;
const M4_WORLD_MUSIC = { 1: 5, 2: 7, 3: 9, 4: 12 }, M4_WAGON_MUSIC = 20;
const M4_SOUND = { exit: "SE0305", door: "SE0309", found: "SE0326", words: "SE0300" };      // (a container's: its kind's own, S.stage.sounds; someone's words: the phone's one beep)
const M4_WELL = 5;                                            // (a way out's number, its high four bits: a well, or its rope below)
const M4_ROSE = 135, M4_MOST = 4;                             // (DQ IV's; the most who walk together)
// what is a game's own: its horse and its wagon, how far one behind another on a world, the chapter its other worlds are open from (one each), the icon of some gold, its medal, how fast what is found
// shows and fades (of 31, a frame), its sheets that are not cut as the characters' (a cell's size, the steps from one to the next, how many, their ways, how many a line of the sheet)
const M4_OWN = { "mobile/dq4": { wagon: [136, 137], gap: 21, open: [1, 5, 5], gold: 189, medal: 132, fade: [18, 2], cells: { 193: [40, 40, 40, 40, 7, 8, 12] } },
  "mobile/dq5": { wagon: [301, 300], recruits: [18, 2], gap: 24.4, open: [1, 1, 3, 3], gold: 349, medal: 209, fade: [18, 1], cells: { 302: [40, 32, 64, 32, 1, 8], 303: [32, 24, 32, 32, 7, 8], 306: [64, 64, 64, 64, 1, 1], 307: [64, 64, 64, 64, 4, 1, 2], 308: [64, 64, 64, 64, 1, 1], 309: [64, 64, 64, 64, 3, 8] } },
  "mobile/dq6": { wagon: [301, 300], recruits: [9, 3], gap: 24.4, open: [1, 1, 3, 4], gold: 348, medal: 237, fade: [12, 1],
    cells: { 302: [40, 32, 64, 32, 1, 8], 303: [32, 24, 32, 32, 7, 8], 306: [64, 32, 64, 32, 4, 8], 311: [64, 64, 64, 64, 4, 1], 313: [64, 32, 64, 32, 4, 8], 314: [40, 32, 64, 32, 1, 8] } } };
// what one rides on a world, by its sheet: where it goes (on: a bit of the tiles' kinds; 0: anywhere), its music, how high it is over its point (up; the sight as high, all else is smaller beside it: big; a ship's
// moves up and down: bob, 400 ms each), its shadow's sheet (shade; a ship's: its wake, or that many lines down its own sheet: wake), the leader shown on it, how high (lead; before it rises: sit), the cloud under it
// (mist), what it pulls and its shadow (tow); from: the step of the story it is called from, on the worlds `in` (none: it waits where the story leaves it).
// Getting on it and off it, as the engine plays it, in its steps, 30 a second (read in it, compared with it: docs/research.md): where the party gathers (at) and its own point (foot), both from the place it waits at;
// how many steps it rises (rise), from how high (low), going ahead or not (ahead); its cloud's coming (fog); how it comes (come) and turns to land (turn): steps, how far, how high; quiet: its music goes that many
// steps before it is on the ground. pace: its steps beside one's own (3 pixels). One that goes anywhere never stops once it has a way, and lands on the land alone, its corners too, away from the places (shut: nor there)
const M4_BOB = [5, 4, 3, 3, 4, 5, 6, 5];
const M4_RIDES = {
  "mobile/dq4": { 193: { name: "ship", on: 2, music: 25, at: -9, wake: 5 }, 183: { name: "balloon", on: 0, pace: 4 / 3, music: 28, up: 32, big: 1.25, rise: 32, quiet: 15, shut: [3680, 400, 3720, 420] } },
  "mobile/dq5": { 302: { name: "ship", on: 2, music: 9, bob: M4_BOB, shade: 303, at: -6, foot: 5 }, 306: { name: "castle", on: 0, pace: 4 / 3, music: 18, up: 20, big: 1.16, shade: 308, mist: 307, rise: 41, fog: 9 },
    304: { name: "carpet", on: 16, pace: 2, music: 17, up: 5, shade: 305, lead: 10, rise: 8, under: true, from: 183, in: [0] },
    309: { name: "dragon", on: 0, pace: 2, music: 17, up: 44, big: 1.25, shade: 310, foot: 12, rise: 34, ahead: true, come: [30, 192, 48], turn: [45, 32, 34], from: 276, in: [0] } },
  "mobile/dq6": { 307: { name: "island", on: 2 }, 314: { name: "ship", on: 2, bob: M4_BOB, shade: 303, at: -6, foot: 5 }, 309: { name: "bed", on: 16, pace: 2, music: 13, up: 6, shade: 310, lead: 20, sit: 8, at: -8, rise: 10 },
    304: { name: "carpet", on: 16, pace: 2, music: 13, up: 7, shade: 305, lead: 13, sit: 6, foot: 6, rise: 8, under: true, from: 125, in: [0, 1] },
    306: { name: "pegasus", on: 0, pace: 2, music: 25, up: 64, big: 1.25, shade: 313, tow: [300, 308], low: 16, foot: 16, rise: 48, ahead: true, from: 156, in: [0, 1] } } };
const m4Pace = (me) => (me.ride && m4Ride(me.ride).pace) || 1, m4Flies = (me) => !!me.ride && !m4Ride(me.ride).on;
const M4_DEEP = [314, 311], m4Deep = (S) => GL.key === "mobile/dq6" && S.world === 2;      // (DQ VI's bottom of the sea: the ship in its bubble alone)
// what is found rises out of its container (the engine's TownRiseupIcon, 30 frames a second): what it waits, how high it goes, a frame, what it stays; its size
const M4_FOUND = { wait: 8, high: 1.625, step: 0.25, stay: 16, size: 1 };
// what shines on the ground (something to take there: the game's effect 908): its texture, its pictures ([x, y, w, h] in quarters of it, turned), 2 frames each, then nothing up to 40; a quarter of it, in units
const M4_GLINT = { "mobile/dq4": ["m325", 0.297], "mobile/dq5": ["m542", 0.337], "mobile/dq6": ["m606", 0.337] };
const M4_GLINTS = [[0, 0, 1, 1], [1, 0, 1, 2], [0, 2, 2, 2, 1], [2, 0, 2, 2], [0, 2, 2, 2], [1, 0, 1, 2], [2, 2, 1, 1], [0, 1, 1, 1]];
const m4Own = () => M4_OWN[GL.key], m4Ride = (h) => M4_RIDES[GL.key][h], m4Four = () => GL.key === "mobile/dq4";
const M4_RIDE_ICON = "M3 15.5h18l-2.5 5h-13zM12 15.5V3M12 4l6.5 8.5H12M9.5 6.5 5 12.5h4.5";
const M4_WHO_ICON = "M9 11a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7zM2.5 20c.6-3.6 3.2-5.5 6.5-5.5s5.9 1.9 6.5 5.5M16 4.6a3.3 3.3 0 0 1 0 6M18.5 14.9c1.6.8 2.6 2.4 3 5.1";
const m4World = (id) => (/^world\d$/.test(id || "") ? +id[5] : -1);
const m4All = () => GL.data.maps4.groups.flatMap((g) => g.maps);
const m4Has = (id) => m4World(id) >= 0 || m4All().some((m) => m.id === id);
const m4Night = () => { const f = glFile(); return f ? !!(f.save.state && f.save.state.night) : m4Time() === 1 || m4Time() === 4; };
const m4Chapters = () => Object.keys(GL.data.maps4.chapters).map(Number);
const m4ChapterName = (n) => t({ "mobile/dq5": "gl.map5.chapter" + Math.min(n, 3), "mobile/dq6": "gl.map6.chapter" }[GL.key] || "gl.map4.chapter", { n });
// several of them, named: "Chapters 1, 2"
const m4ChapterNames = (list) => (list.length > 1 && GL.key !== "mobile/dq5" ? t(m4Four() ? "gl.shop.when" : "gl.map6.chapters", { list: list.join(", ") }) : [...new Set(list.map(m4ChapterName))].join(", "));
const m4Chapter = () => { const f = glFile(), all = m4Chapters(), n = f ? (f.save.state || {}).chapter : +store(m4Kept("chapter")); return f ? n || 5 : all.includes(n) ? n : all.at(-1); };
const m4Kept = (what) => "hub.gallery.m4" + what + (m4Four() ? "" : "." + GL.key);      // (what Libre chose, kept a game)
// Libre's chapter: its maps, its characters, how far in its story (the game's own step), the time of day (1 dawn, 2 day, 3 evening, 4 night)
const m4Story = () => GL.data.maps4.chapters[m4Chapter()] || Object.values(GL.data.maps4.chapters).pop();
const m4Step = () => { const all = m4Story().steps, n = +store(m4Kept("step")); return (all.find((x) => x[0] === n) || all[all.length - 1])[0]; };
const m4Time = () => Math.max(1, Math.min(4, +store(m4Kept("time")) || 2));
const m4Allowed = (id, ch = m4Chapter()) => { const n = m4World(id), c = (GL.data.maps4.chapters[ch] || {}).maps; return n >= 0 ? ch >= m4Own().open[n] : !c || c.includes(id.slice(0, 2)); };      // (a chapter of the story has it)
// a map's place (named by the game or not); the second world: its only town's
const m4Group = (id) => GL.data.maps4.groups.find((x) => x.maps.some((m) => m.id === id));
const m4Named = (id) => { const g = m4Group(id); return !!g && (!!g.place || g.kind.startsWith("at.")); };
const m4Place = (id) => { const g = m4Group(id); return g ? g.place || t("gl.map4." + g.kind, { x: g.x }) : ""; };
const m4PlaceOn = (id, n) => m4Place(id).replace(` (${m4Name("world" + n)})`, "");      // (a place on its world: its name without the world's)
function m4Name(id) {
  const n = m4World(id);
  if (n >= 0) return GL.data.maps4.names ? GL.data.maps4.names[n] : n === 2 ? t("gl.map4.nadiria") : n ? m4Place("msout") : t("gl.map4.world");
  const m = m4All().find((x) => x.id === id);
  return m ? gl4MapName(m.label) : "???";
}
// --- what is unlocked: a journal's maps explored (an adventure kept before the port noted them: those the player saw), all of
// them once its Psaro is defeated; Libre: every one (a chapter's alone, m4Allowed, on its worlds and through its ways out) ---
const m4Won = (f) => !f || !GL.seen || !!(f.adventure.explored || {}).won;
const m4Seen = (f) => (f.adventure.explored || {}).maps || GL.seen.maps || [];
const m4Open = (id) => !!id && m4Has(id) && m4Explored(id) && (!!glFile() || m4Allowed(id));
// (Libre, a place asked that its chapter does not have, or that is not one of `among`: the next one that has it, else the one before)
function m4ChapterFor(id, among = m4Chapters()) {
  const now = m4Chapter(), all = among.filter((n) => m4Allowed(id, n));
  if (glFile() || !all.length || all.includes(now)) return;
  store(m4Kept("chapter"), all.find((n) => n > now) || all[all.length - 1]); store(m4Kept("step"), "");
}
function m4Explored(id) {
  const f = glFile(), n = m4World(id);
  if (!f || m4Won(f)) return true;
  if (f.save.state && f.save.state.map === id && !f.adventure.explored.since) return true;      // (after a reset: what was entered since alone)
  return n >= 0 ? m4SeenTiles(n).some((v) => v) : m4Seen(f).includes(id) || (GL.data.maps4.wells[id] || []).some((from) => m4Seen(f).includes(from));      // (a well: seen from beside it)
}
// the tiles of a world a journal explored: the port's notes (and the game's own veil), around the places it entered too
const M4_AROUND = 6;
function m4SeenTiles(n) {
  const f = glFile(), E = f.adventure.explored || {}, raw = atob((E.worlds || [])[n] || ""), size = Math.sqrt(raw.length * 8) || 256, key = [f.adventure.id, f.save.time, (E.worlds || [])[n], m4Seen(f).length, !!M4.worlds].join("|");
  if (M4.tiles[n] && M4.tiles[n].key === key) return M4.tiles[n].out;
  const out = new Uint8Array(size * size);
  for (let i = 0; i < out.length; i++) out[i] = (raw.charCodeAt(i >> 3) || 0) >> (7 - (i & 7)) & 1;
  const around = (x, y) => { for (let dy = -M4_AROUND; dy <= M4_AROUND; dy++) for (let dx = -M4_AROUND; dx <= M4_AROUND; dx++) if (dx * dx + dy * dy <= M4_AROUND * M4_AROUND + 4) out[((y + dy + size) % size) * size + (x + dx + size) % size] = 1; };
  const st = f.save.state, W = M4.worlds && M4.worlds[n];
  if (st && m4World(st.map) === n && !E.since) around(st.x >> 4, st.y >> 4);
  const been = new Set(m4Seen(f).map((id) => (GL.data.maps4.outside[id] || []).join()));
  if (W) for (const p of W.places) if (been.has(n + "," + p.id)) around(p.x >> 4, (p.y - p.h / 2) >> 4);
  M4.tiles[n] = { key, out };
  return out;
}

// --- the graphics card: one canvas for every map ---
const M4_VERT = `#version 300 es
layout(location=0) in vec3 pos; layout(location=1) in vec2 uv; layout(location=2) in vec4 col; layout(location=3) in vec4 pivot; layout(location=4) in vec4 cuts;
uniform mat4 vp, obj; uniform vec3 right, up, ahead, up1, ahead1; uniform int real; out vec2 t; out vec4 c; flat out vec4 b; out vec3 at;
void main() {
  if (pivot.w > 2.5) { vec4 q = vp * vec4(pos - ahead * pivot.x, 1.); gl_Position = vp * vec4(pos, 1.); gl_Position.z = q.z / q.w * gl_Position.w; }
  else if (pivot.w > .5) {
    vec3 d = mat3(obj) * (pos - pivot.xyz); bool full = pivot.w > 1.5;
    vec4 f = vp * vec4(pivot.xyz + obj[3].xyz, 1.), v = vp * vec4(right * d.x + (full ? up : up1) * d.y + (full ? ahead : ahead1) * d.z, 0.);
    gl_Position = real == 1 ? f + v : vec4(f.xy + v.xy, (f.z + v.z) / (f.w + v.w) * f.w, f.w);      // (a flat picture never leans, as wide as the sight is)
  } else gl_Position = vp * (obj * vec4(pos, 1.));
  t = uv; c = col; b = cuts; at = (obj * vec4(pos, 1.)).xyz;
}`;
const M4_FRAG = `#version 300 es
precision highp float; in vec2 t; in vec4 c; flat in vec4 b; in vec3 at; uniform sampler2D tex; uniform float cut, glow, edge; uniform vec3 tint, lo, hi; out vec4 o;      // (glow: a light over it, dark or not; edge: inside a box alone, going out over so much around it)
void main() {
  vec2 size = vec2(textureSize(tex, 0)), w = fwidth(t * size), m = (b.xy + b.zw) / 2., h = .5 * exp2(ceil(max(0., log2(max(w.x, w.y))))) / size;      // (nothing taken beyond where its piece of the texture stops: hub/maps4.py _cuts)
  o = textureGrad(tex, clamp(t, min(b.xy + h, m), max(b.zw - h, m)), dFdx(t), dFdy(t)) * c; o.rgb = o.rgb * tint + glow; if (o.a < cut) discard;
  if (edge > 0.) { vec3 d = max(lo - at, at - hi); o.a *= 1. - smoothstep(0., edge, max(d.x, max(d.y, d.z))); }
}`;
// the sky behind a map: from one colour, at the top, to another
const M4_SFRAG = `#version 300 es
precision mediump float; uniform vec3 top, bottom; uniform float high; out vec4 o;
void main() { o = vec4(mix(bottom, top, gl_FragCoord.y / high), 1.); }`;
// a world: its tiles from the game's texture, the moving ones (the sea...) as the game moves them, what is not explored covered (maps.js glVeil); nothing under the magnifier (lens: drawn before, whole)
const M4_WVERT = `#version 300 es
void main() { gl_Position = vec4(vec2(gl_VertexID & 1, gl_VertexID >> 1) * 4. - 1., 0., 1.); }`;
const M4_WFRAG = `#version 300 es
precision highp float; precision highp int; precision highp usampler2D;
uniform usampler2D tiles, kinds, under; uniform sampler2D atlas; uniform vec2 view, mid, size; uniform vec3 tint, lens, veil; uniform ivec3 moves[2]; uniform ivec4 sea; uniform vec4 holes[4];
uniform float scale; uniform int veiled, deep; out vec4 o;
int moving(int n) {                                          // (moves: the first tile of a kind that moves, the one after its last, how far its picture of the moment is)
  for (int i = 0; i < 2; i++) if (n >= moves[i].x && n < moves[i].y) return n + moves[i].z;
  return n;
}
ivec2 turned(ivec2 q, int o) {                               // (a tile of DQ V and VI: turned, mirrored, a part of it: the port's CH_ORIENT_V2)
  if (o == 8) return ivec2(q.x / 2, 15 - q.y / 2);
  if (o == 9) return ivec2(8 + q.x / 2, 7 - q.y / 2);
  if (o == 2 || o == 3 || o == 5 || o == 7) q = q.yx;
  if (o == 1 || o == 4 || o == 5 || o == 7) q.x = 15 - q.x;
  if (o == 3 || o == 4 || o == 6 || o == 7) q.y = 15 - q.y;
  return q;
}
vec4 tile(int told, vec2 p) {
  int n = moving(told & 4095), row = textureSize(atlas, 0).x / 16;
  ivec2 q = turned(ivec2(mod(floor(p), 16.)), told >> 12);
  return texelFetch(atlas, ivec2(n % row * 16 + q.x, n / row * 16 + q.y), 0);
}
vec4 second(vec2 p) {                                        // (its second picture, again and again; deep 2: slid, each hole its own way: the nearest)
  vec4 h = holes[0];
  if (deep == 2) { for (int i = 1; i < 4; i++) if (distance(p, holes[i].xy) < distance(p, h.xy)) h = holes[i]; p -= h.zw; }
  ivec2 s = textureSize(under, 0);
  return tile(int(texelFetch(under, ivec2(mod(floor(p / 16.), vec2(s))), 0).r), p);
}
vec3 at(vec2 p) {
  vec2 f = floor(p / 16.); ivec2 c = ivec2(clamp(f, vec2(0.), size - 1.)), two = ivec2(mod(f, 2.)); bool off = vec2(c) != f;      // (beyond its edges: its sea goes on, two tiles by two as in it)
  int k = int(texelFetch(kinds, c, 0).r);
  vec4 t = tile(off ? sea[two.y * 2 + two.x] : int(texelFetch(tiles, c, 0).r), p);
  vec3 v = t.rgb;
  if (deep == 3) { vec4 s = second(p); v = mix(v, s.rgb, s.a); } else if (deep > 0 && t.a < .5) v = second(p).rgb;      // (over it, else through its empty tiles)
  if (veiled == 1 && (k & 128) == 0 && (k & 4) == 0 && !((k & 8) != 0 && v.b > v.r + .15 && v.b > v.g)) return veil;
  return v * tint;
}
void main() {
  if (distance(gl_FragCoord.xy, lens.xy) < lens.z) discard;
  vec2 p = mid + (vec2(gl_FragCoord.x, view.y - gl_FragCoord.y) - view / 2.) / scale;
  if (scale >= 1.) { o = vec4(at(p), 1.); return; }
  float s = .25 / scale;
  o = vec4((at(p + vec2(-s, -s)) + at(p + vec2(s, -s)) + at(p + vec2(-s, s)) + at(p + vec2(s, s))) / 4., 1.);
}`;
// a colour of the page's as the shaders take it
function m4Rgb(css) {
  const g = document.createElement("canvas").getContext("2d");
  g.fillStyle = css; g.fillRect(0, 0, 1, 1);
  return [...g.getImageData(0, 0, 1, 1).data.slice(0, 3)].map((v) => v / 255);
}
function m4Program(gl, vert, frag) {
  const p = gl.createProgram();
  for (const [type, src] of [[gl.VERTEX_SHADER, vert], [gl.FRAGMENT_SHADER, frag]]) {
    const s = gl.createShader(type);
    gl.shaderSource(s, src); gl.compileShader(s);
    if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s) || "shader");
    gl.attachShader(p, s);
  }
  gl.linkProgram(p);
  const u = {};
  for (let i = 0; i < gl.getProgramParameter(p, gl.ACTIVE_UNIFORMS); i++) { const a = gl.getActiveUniform(p, i); u[a.name] = gl.getUniformLocation(p, a.name); }
  return { p, u };
}
function m4Gl() {
  if (M4.gl && !M4.gl.isContextLost()) return M4.gl;
  M4.cv = document.createElement("canvas"); M4.cv.className = "m4cv";
  const gl = (M4.gl = M4.cv.getContext("webgl2", { antialias: true, alpha: false, powerPreference: "high-performance" }));
  if (!gl) throw new Error(t("gl.map4.nogl"));
  M4.maps.clear(); M4.sheets.clear(); M4.atlas = {}; M4.point = M4.iconing = null;
  M4.prog = m4Program(gl, M4_VERT, M4_FRAG); M4.wprog = m4Program(gl, M4_WVERT, M4_WFRAG); M4.sprog = m4Program(gl, M4_WVERT, M4_SFRAG);
  M4.empty = gl.createVertexArray();
  M4.spriteBuf = gl.createBuffer(); M4.spriteVao = m4Vao(gl, M4.spriteBuf);
  const dark = new Uint8Array(64 * 64 * 4);                   // (a character's shadow: the port's own)
  for (let i = 0; i < 4096; i++) { const r = Math.hypot((i % 64 - 31.5) / 32, ((i >> 6) - 31.5) / 32), k = Math.max(0, Math.min(1, (r - 0.45) / 0.55)); dark[i * 4 + 3] = 96 * (1 - k * k * (3 - 2 * k)); }
  M4.white = m4Texture(gl, () => gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, 1, 1, 0, gl.RGBA, gl.UNSIGNED_BYTE, new Uint8Array([255, 255, 255, 255])));
  M4.shadow = m4Texture(gl, () => gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, 64, 64, 0, gl.RGBA, gl.UNSIGNED_BYTE, dark), true);
  return gl;
}
function m4Forget() {                                         // (another game: the worlds, the maps and the characters kept are the former one's, under the same names)
  for (const S of M4.maps.values()) if (S.free) S.free();
  for (const s of M4.sheets.values()) for (const tex of s.parts ? s.parts.map((p) => p[0]) : s.tex ? [s.tex] : []) M4.gl.deleteTexture(tex);
  for (const tex of Object.values(M4.atlas || {})) M4.gl.deleteTexture(tex);
  M4.maps.clear(); M4.files.clear(); M4.sheets.clear(); M4.atlas = {}; M4.tiles = [];
  M4.worlds = M4.shown = M4.me = M4.free = M4.key = M4.iconing = null; M4.view.at = null; M4.run = M4.want = M4.ahead = {};
}
function m4Vao(gl, buf, cuts) {
  const vao = gl.createVertexArray();
  gl.bindVertexArray(vao); gl.bindBuffer(gl.ARRAY_BUFFER, buf);
  [[3, gl.FLOAT, false, 0], [2, gl.FLOAT, false, 12], [4, gl.UNSIGNED_BYTE, true, 20], [4, gl.FLOAT, false, 24]].forEach(([n, type, norm, at], i) => { gl.enableVertexAttribArray(i); gl.vertexAttribPointer(i, n, type, norm, 40, at); });
  if (cuts) { gl.bindBuffer(gl.ARRAY_BUFFER, cuts); gl.enableVertexAttribArray(4); gl.vertexAttribPointer(4, 4, gl.FLOAT, false, 16, 0); }
  gl.bindVertexArray(null);
  gl.vertexAttrib4f(4, -1e6, -1e6, 1e6, 1e6);                 // (none: nowhere)
  return vao;
}
function m4Texture(gl, fill, smooth) {                         // (its pixels sharp; smooth: where it is made smaller)
  const tex = gl.createTexture();
  gl.bindTexture(gl.TEXTURE_2D, tex);
  fill();
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.NEAREST);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, smooth ? gl.LINEAR_MIPMAP_LINEAR : gl.NEAREST);
  if (smooth) gl.generateMipmap(gl.TEXTURE_2D);
  return tex;
}
// a sheet's cells: their size, the steps from one to the next, how many of each way, their ways (DQ V, VI: the port's MESHES_V2: a cell at the bottom of its box)
function m4Cells(s, h) {
  const W = s.img.width, H = s.img.height;
  const own = m4Own().cells[h];
  Object.assign(s, own ? Object.fromEntries(["w", "h", "dx", "dy", "n", "rows", "line"].map((k, i) => [k, own[i]])) : m4Four() ? { w: 24, h: 32, dx: 24, dy: 32, n: 3, rows: H >= 256 ? 8 : 4 } : W === 256 ? { w: 40, h: 48, dx: 64, dy: 64, n: 3, rows: 4 } : { w: 32, h: 32, dx: 32, dy: 32, n: 3, rows: H / 32 });
}
const m4Image = (src) => new Promise((ok, no) => { const i = new Image(); i.onload = () => ok(i); i.onerror = () => no(new Error(src)); i.src = src; });
// a character's sheet: its picture (a texture once drawn), its rows (4 or 8 ways); or a texture of the game by its name (a battle's model: m<n>)
function m4Sheet(h) {
  let s = M4.sheets.get(h);
  if (!s) {
    M4.sheets.set(h, (s = { img: null, tex: null }));
    const has = GL.data.maps4 && GL.data.maps4.sheets, own = typeof h === "string";
    if (has && !own && !has.includes(h)) { s.ready = Promise.resolve(); return s; }      // (the game draws none for it)
    const get = (n) => m4Image(`/gallery/${GL.key}/res.${own ? h : "h" + String(h).padStart(3, "0")}.png${n ? "?" + n : ""}`).catch((e) => { if (n > 2) throw e; return new Promise((ok) => setTimeout(ok, 800)).then(() => get(n + 1)); });
    const lane = M4.lane = 1 - (M4.lane || 0);                  // (two at a time: the other questions of the page pass)
    s.ready = (M4.lanes[lane] = M4.lanes[lane].then(() => get(0))).then((img) => { s.img = img; if (!own) m4Cells(s, h); }).catch(() => {});      // (none: not drawn)
    M4.lanes[lane] = M4.lanes[lane].catch(() => {});
  }
  if (s.img && !s.tex && M4.gl) s.tex = m4Texture(M4.gl, () => M4.gl.texImage2D(M4.gl.TEXTURE_2D, 0, M4.gl.RGBA, M4.gl.RGBA, M4.gl.UNSIGNED_BYTE, s.img));
  return s;
}

// a character that is a 3D model (DQ V's rocks to push, Estark...): its picture and its poses (hub/maps4.py solid), once asked
function m4Solid(h) {
  const name = "solid" + h;
  let s = M4.sheets.get(name);
  if (s) return s;
  M4.sheets.set(name, (s = {}));
  s.ready = fetch(`/gallery/${GL.key}/m4.solid.${h}.bin`).then((r) => (r.ok ? r.arrayBuffer() : Promise.reject(new Error(name)))).then((buf) => {
    const n = new DataView(buf).getUint32(0, true), at = 4 + n, d = JSON.parse(new TextDecoder().decode(new Uint8Array(buf, 4, n))), gl = M4.gl, all = d.parts.reduce((k, p) => k + p.count, 0);
    s.corners = new Uint16Array(buf, at + d.corners, all); s.poses = new Uint32Array(buf, at + d.poses, d.frames * d.points * 4); s.frames = d.frames; s.points = d.points; s.at = -1;
    const uv = new Uint32Array(buf, at + d.uv, d.points * 2);
    s.data = new Uint32Array(all * 10);
    s.corners.forEach((p, i) => { s.data[i * 10 + 3] = uv[p * 2]; s.data[i * 10 + 4] = uv[p * 2 + 1]; });
    s.parts = d.parts.map((p) => [m4Texture(gl, () => gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, p.w, p.h, 0, gl.RGBA, gl.UNSIGNED_BYTE, new Uint8Array(buf, at + p.at, p.w * p.h * 4))), p.first, p.count]);
    s.buf = gl.createBuffer(); s.vao = m4Vao(gl, s.buf);
  }).catch(() => {});                                          // (none: not drawn)
  return s;
}
// the game's icons (its items', some gold's): a texture, once asked
function m4Icons() {
  const key = GL.key, gl = M4.gl;
  return GL.data.icons && (M4.iconing = M4.iconing || m4Image(GL.data.icons).then((img) => { m4Mine(key); M4.atlas.icons = Object.assign(m4Texture(gl, () => gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, img)), { size: img.height }); }).catch(() => { M4.iconing = null; }));
}
// --- a map read: its picture, its floors, walls, exits and characters; a world: its tiles and places ---
const m4Mine = (key) => { if (GL.key !== key) throw new Error(key); };      // (another game opened while they came: what is of the one left is not kept, their names are the same)
async function m4Worlds() {
  if (M4.worlds) return M4.worlds;
  const key = GL.key, all = await Promise.all(GL.data.maps4.worlds.map((_, n) => fetch(`/gallery/${key}/m4.world.${n}.json`).then((r) => r.json())));
  for (const w of all) { w.kinds = Uint8Array.from(atob(w.kinds), (c) => c.charCodeAt(0)); for (const x of [w, w.under]) if (x) x.tiles = new Uint16Array(Uint8Array.from(atob(x.tiles), (c) => c.charCodeAt(0)).buffer); }
  m4Mine(key);
  return (M4.worlds = all);
}
async function m4Load(id) {
  const gl = m4Gl(), n = m4World(id), key = GL.key;
  if (!m4Bare(id)) await m4Worlds();
  if (M4.maps.has(id)) { const S = M4.maps.get(id); M4.maps.delete(id); M4.maps.set(id, S); return S; }
  const S = n >= 0 ? await m4LoadWorld(gl, id, n) : await m4LoadMap(gl, id);
  m4Mine(key);
  M4.maps.set(id, S);
  for (const [old, o] of M4.maps) if (M4.maps.size > M4_KEEP && old !== id && ![...M4.live].some(([b, c]) => c.S === o && b.isConnected)) { if (o.free) o.free(); M4.maps.delete(old); }
  return S;
}
// a map's files, asked once: also ahead, for those one can go to from the one shown (a battle's scenery, a title screen: its picture alone)
const m4Bare = (id) => /^(btl|ev01$|ev17$|e02din1$)/.test(id), M4_BARE = { floors: [], walls: [], exits: [], things: [], people: [], shown: [], sounds: {} };
function m4Files(id, key = GL.key) {
  const kept = key + "/" + id;
  if (!M4.files.has(kept)) {
    const get = (name, as) => fetch(`/gallery/${key}/m4.${name}`).then((r) => { if (!r.ok) throw new Error(id); return r[as](); }), p = Promise.all([m4Bare(id) ? M4_BARE : get(`stage.${id}.json`, "json"), get(`map.${id}.bin`, "arrayBuffer")]);
    p.catch(() => M4.files.delete(kept));
    M4.files.set(kept, p);
    for (const old of M4.files.keys()) if (M4.files.size > M4_FILES) M4.files.delete(old); else break;
  }
  return M4.files.get(kept);
}
async function m4Ahead(ids) {
  const mine = (M4.ahead = {});
  for (const id of new Set(ids)) {
    await new Promise((ok) => setTimeout(ok, 200));
    if (M4.ahead !== mine || M4.going) return;
    if (m4World(id) < 0 && !M4.maps.has(id)) await m4Files(id).catch(() => {});
  }
}
async function m4LoadWorld(gl, id, n) {
  const w = M4.worlds[n], key = GL.key;
  for (const name of new Set([w.atlas, w.symbols])) if (!M4.atlas[name]) {
    const img = await m4Image(`/gallery/${key}/res.${name}.png`);
    m4Mine(key);
    const tex = m4Texture(gl, () => { gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, true); gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, img); gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, false); });
    if (name === w.symbols) m4Bounds(img, w.icons);
    M4.atlas[name] = Object.assign(tex, { size: img.height });
  }
  gl.pixelStorei(gl.UNPACK_ALIGNMENT, 1);
  const grid = (t, W, H) => m4Texture(gl, () => gl.texImage2D(gl.TEXTURE_2D, 0, gl.R16UI, W, H, 0, gl.RED_INTEGER, gl.UNSIGNED_SHORT, t)), tiles = grid(w.tiles, w.w, w.h), kinds = gl.createTexture();
  const under = w.under ? grid(w.under.tiles, w.under.w, w.under.h) : null, edge = [new Map(), new Map(), new Map(), new Map()];
  w.tiles.forEach((t, i) => { const x = i % w.w, y = i / w.w | 0; if (x < 2 || y < 2 || x > w.w - 3 || y > w.h - 3) { const m = edge[(y & 1) * 2 + (x & 1)]; m.set(t, (m.get(t) || 0) + 1); } });      // (the sea around it: two tiles by two, those the most at its edges)
  return { id, world: n, w, tiles, kinds, under, sea: edge.map((m) => [...m].sort((a, b) => b[1] - a[1])[0][0]), places: w.places, veil: null, free: () => { for (const x of [tiles, kinds, under]) if (x) gl.deleteTexture(x); } };
}
// the upper world of DQ VI with `n` of its holes filled, as the story fills them
function m4Fill(S, n) {
  const w = S.w, gl = m4Gl();
  if (!w.changes || (w.filled || 0) === n) return;
  w.first = w.first || [w.tiles.slice(), w.kinds.slice()];
  w.tiles.set(w.first[0]); w.kinds.set(w.first[1]);
  const [at, tiles, kinds] = w.changes[n - 1] || [[], [], []];
  at.forEach((c, i) => { w.tiles[c] = tiles[i]; w.kinds[c] = kinds[i]; });
  w.filled = n;
  gl.bindTexture(gl.TEXTURE_2D, S.tiles); gl.texSubImage2D(gl.TEXTURE_2D, 0, 0, 0, w.w, w.h, gl.RED_INTEGER, gl.UNSIGNED_SHORT, w.tiles);
}
async function m4LoadMap(gl, id, key) {
  const [stage, buf] = await m4Files(id, key);
  const len = new DataView(buf).getUint32(0, true), head = JSON.parse(new TextDecoder().decode(new Uint8Array(buf, 4, len)));
  const size = head.vertices * 40, vb = gl.createBuffer(), src = new Uint8Array(buf, 4 + len, size), blob = 4 + len + size, floats = (at, n) => (at < 0 ? null : new Float32Array(buf.slice(blob + at, blob + at + n * 4)));
  gl.bindBuffer(gl.ARRAY_BUFFER, vb);
  gl.bufferData(gl.ARRAY_BUFFER, src, gl.STATIC_DRAW);
  const live = [...head.images.map((x) => [x[2], x[3]]), ...head.colours.flatMap((c) => c.parts)], vl = live.length ? gl.createBuffer() : null;      // (what changes: drawn from a copy)
  if (vl) { gl.bindBuffer(gl.ARRAY_BUFFER, vl); gl.bufferData(gl.ARRAY_BUFFER, src, gl.DYNAMIC_DRAW); }
  for (const g of head.groups) for (const p of g.parts) p.push(live.some(([a, n]) => a < p[1] + p[2] && p[1] < a + n));
  gl.pixelStorei(gl.UNPACK_ALIGNMENT, 4);
  const made = new Map(), textures = head.textures.map(([w, h, at]) => {
    if (!made.has(at)) made.set(at, m4Texture(gl, () => gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, w, h, 0, gl.RGBA, gl.UNSIGNED_BYTE, new Uint8Array(buf, blob + at, w * h * 4)), true));
    return made.get(at);
  });
  const cuts = head.cuts >= 0 ? gl.createBuffer() : null;
  if (cuts) { gl.bindBuffer(gl.ARRAY_BUFFER, cuts); gl.bufferData(gl.ARRAY_BUFFER, new Uint8Array(buf, blob + head.cuts, head.vertices * 16), gl.STATIC_DRAW); }
  if (m4Bare(id)) {                                           // (a texture that is not repeated takes nothing of its other edge, where it is made smaller)
    const F = new Float32Array(buf, 4 + len, size / 4), away = (a, n) => { for (let v = a * 10 + 3; v < (a + n) * 10; v += 10) if (Math.min(F[v], F[v + 1]) < -0.001 || Math.max(F[v], F[v + 1]) > 1.001) return true; return false; };
    const slides = (a, n) => head.images.some((x) => x[6] >= 0 && x[2] < a + n && a < x[2] + x[3]), once = new Set(textures);
    for (const g of head.groups) if (g.parts.some(([, a, n]) => slides(a, n) || away(a, n))) for (const i of g.pam ? g.pam[2] : [g.t]) once.delete(textures[i]);
    for (const tex of once) { gl.bindTexture(gl.TEXTURE_2D, tex); for (const way of [gl.TEXTURE_WRAP_S, gl.TEXTURE_WRAP_T]) gl.texParameteri(gl.TEXTURE_2D, way, gl.CLAMP_TO_EDGE); }
  }
  const S = { id, world: -1, head, stage, textures, vl, src, now: src.slice(), images: new Map(), vao: m4Vao(gl, vb, cuts), vaoLive: vl && m4Vao(gl, vl, cuts), free: () => { gl.deleteBuffer(vb); if (vl) gl.deleteBuffer(vl); if (cuts) gl.deleteBuffer(cuts); made.forEach((x) => gl.deleteTexture(x)); } };
  for (const [i, m, first, n, frames, pos, uv, col] of head.images) { if (!S.images.has(i)) S.images.set(i, []); S.images.get(i).push({ m, first, n, frames, pos: floats(pos, frames * n * 3), uv: floats(uv, frames * n * 2), col: floats(col, frames * n * 4) }); }
  S.drawn = new Set(head.groups.flatMap((g) => g.parts.map((p) => p[0])));
  m4Ground(S);
  return S;
}
// --- what a map holds at the moment shown: the game's engine's answer, kept; none without it (what its files say) ---
const m4Told = (q) => api("map_state", { key: GL.key, ...q });
async function m4Moment(id, at) {
  const f = glFile(), q = f ? { map: id, adventure: f.adventure.id } : { map: id, at: at == null ? null : at, step: m4Step(), time: m4Time() }, key = JSON.stringify([GL.key, q, f && f.save.time]);
  M4.ask = key;
  while (M4.asking && !M4.moments.has(key)) await M4.asking;      // (one question at a time: the last one asked)
  if (M4.moments.has(key)) return M4.moments.get(key);
  if (M4.ask !== key) return null;
  M4.asking = m4Told(q).catch(() => null);
  const v = await M4.asking;
  M4.asking = null;
  if (v) { if (M4.moments.size > 40) M4.moments.clear(); M4.moments.set(key, v); }
  return v;
}
// --- a map's objects, as the game moves them (the port's world/map_objects.py): their other models, their motions, their meshes'
// images, the palettes and colours that change; 30 times a second, by 2 ---
const m4Clock = (delay, gap, loops, end) => ({ delay, gap, loops, end, t: 0, over: !(end > 0) });
function m4Advance(h) {
  if (h.delay >= 1) { h.delay -= 2; h.t = 0; return; }
  h.t += 2;
  if (h.t <= h.end) return;
  const rest = h.t - h.end;
  if (h.loops >= 1) h.loops--;
  if (h.loops === 0) { h.t = h.end; h.over = true; } else h.t = rest;
  h.delay = h.gap;
}
function m4Between(keys, t) {                                 // [the key before, the one after, how far]
  for (let i = 0; i + 1 < keys.length; i++) if (t >= keys[i][0] && t < keys[i + 1][0]) return [i, i + 1, (t - keys[i][0]) / (keys[i + 1][0] - keys[i][0])];
  return t >= keys[keys.length - 1][0] ? [keys.length - 1, keys.length - 1, 0] : [0, 0, 0];
}
const m4Mix = (a, b, k) => a.map((v, i) => v + (b[i] - v) * k);
function m4Turned(x, y, z) {                                  // (an object's turn: its rows)
  const D = Math.PI / 180, a = -x * D, b = y * D, c = -z * D, ca = Math.cos(a), sa = Math.sin(a), cb = Math.cos(b), sb = Math.sin(b), cc = Math.cos(c), sc = Math.sin(c);
  return [[cb * cc, -cb * sc * ca + sb * sa, cb * sc * sa + sb * ca], [sc, cc * ca, -cc * sa], [-sb * cc, sb * sc * ca + cb * sa, -sb * sc * sa + cb * ca]];
}
const m4By = (M, v) => M.map((r) => r[0] * v[0] + r[1] * v[1] + r[2] * v[2]);
const M4_ID = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1];
function m4Place3(S, i) {                                     // (where an object is: from where its map has it)
  const o = S.head.objects[i], st = S.obj[i];
  let p = st.pos || o.p, r = st.rot ? [st.rot[0], st.rot[1], 0] : o.r, z = o.s;
  if (st.motion) {
    const { w, c } = st.motion, [a, b, k] = m4Between(w.keys, c.t), key = (j) => m4Mix(w.keys[a][j], w.keys[b][j], k), d = key(1), dr = key(2), dz = key(3);
    const far = w.flag & 4 ? m4By(m4Turned(...r), d.map((v, j) => v * z[j])) : d;
    p = p.map((v, j) => v + far[j]); r = r.map((v, j) => v + dr[j]); z = z.map((v, j) => v * dz[j]);
  }
  const panel = o.flag & 36, R = panel ? m4Turned(...r.map((v, j) => v - o.r[j])) : m4Turned(...r), O = panel ? [[1, 0, 0], [0, 1, 0], [0, 0, 1]] : m4Turned(...o.r), k = z.map((v, j) => (o.s[j] ? v / o.s[j] : 1));
  const M = R.map((u) => O.map((v) => u[0] * k[0] * v[0] + u[1] * k[1] * v[1] + u[2] * k[2] * v[2])), q = panel ? o.p : m4By(M, o.p);
  st.m = [M[0][0], M[1][0], M[2][0], 0, M[0][1], M[1][1], M[2][1], 0, M[0][2], M[1][2], M[2][2], 0, p[0] - q[0], p[1] - q[1], p[2] - q[2], 1];
}
function m4Shape(S, i) {                                      // (an object's mesh: its image of the moment)
  const st = S.obj[i], o = S.head.objects[i], F = new Float32Array(S.now.buffer);
  for (const g of S.images.get(i) || []) {
    if ((g.m < 0 ? o.model : g.m) !== st.model) continue;
    S.now.set(S.src.subarray(g.first * 40, (g.first + g.n) * 40), g.first * 40);
    let keys = st.seq && st.seq.q.keys;
    if (keys) keys = !(st.seq.q.flag & 1) ? keys.slice(0, -1) : keys.length < 2 ? keys : [...keys.slice(0, -1), [keys[keys.length - 1][0], (o.flag & 2 ? keys[0] : keys[keys.length - 2])[1]]];
    if (keys && keys.length) {
      const [a, b, k] = m4Between(keys, st.seq.c.t), im = (j) => Math.max(0, Math.min(g.frames - 1, keys[j][1])), va = im(a), vb = im(b);
      const mix = (list, size, n) => { const x = list[va * g.n * size + n]; return x + (list[vb * g.n * size + n] - x) * k; };
      for (let v = 0; v < g.n; v++) {
        const at = (g.first + v) * 10;
        for (let j = 0; j < 3; j++) F[at + j] = mix(g.pos, 3, v * 3 + j);
        if (g.uv) for (let j = 0; j < 2; j++) F[at + 3 + j] = mix(g.uv, 2, v * 2 + j);
        if (g.col) for (let j = 0; j < 4; j++) S.now[at * 4 + 20 + j] = Math.max(0, Math.min(255, mix(g.col, 4, v * 4 + j) * 255));
      }
    }
    S.touched.push([g.first, g.n]);
  }
}
function m4Seed(S, i) {                                       // (the animation an object plays by itself, from its start)
  const H = S.head, o = H.objects[i], st = S.obj[i], e = H.entries[o.seq], q = e && S.images.has(i) && e[7] !== 0 ? H.sequences[e[1]] : null, w = H.motions[o.pmv];
  st.seq = q && q.keys.length && q.end > 0 ? { q, c: m4Clock(e[3], e[4], e[5], q.end) } : null;
  st.motion = w && w.keys.length && w.repeat !== 0 && w.end > 0 ? { w, c: m4Clock(w.delay, w.loop_delay, w.repeat, w.end) } : null;
  if (st.motion) m4Place3(S, i);
  if (st.seq) m4Shape(S, i);
}
// one of an object's own animations (0: as it was at first; 2: opened, broken): from its start, or already over
function m4Anim(S, i, no, over) {
  const H = S.head, o = H.objects[i], st = S.obj[i], tab = H.tabs[o.tab] || [];
  if (o.seq === -1 || S.hidden.has(i) || no > tab.length) return;
  const [m, sq, mp] = no > 0 ? tab[no - 1] : [o.model, -1, -1], play = (x) => { const c = m4Clock(0, 0, x.repeat === -1 ? -1 : 1, x.end); if (over && x.repeat !== -1) { c.t = x.end; c.over = true; } return c; };
  const w = H.motions[mp], q = H.entries[sq] && H.sequences[H.entries[sq][1]];
  st.model = m; st.no = no;
  st.motion = w && w.keys.length ? { w, c: play(w) } : null; st.seq = q ? { q, c: play(q) } : null;
  m4Place3(S, i); m4Shape(S, i);
  S.dirty = true;
}
// an animation of the story's scenes: its objects shown in the place of others (0: none)
function m4Event(S, no) {
  const H = S.head, from = H.events[no - 1];
  if (no && !from) return;
  S.event = no;
  if (!no) S.hidden = new Set([...H.objects.keys()].filter((i) => i >= H.base));
  else for (let i = Math.max(0, from[0]); i < Math.min(from[1], H.objects.length); i++) {
    S.hidden.delete(i); m4Seed(S, i);
    const uid = H.objects[i].uid;
    if (uid) H.objects.forEach((o, j) => { if (j < H.base && o.uid === uid) S.hidden.add(j); });
  }
  H.colours.forEach((c, n) => { if (c.event >= 1 && c.event === no) S.colours[n] = m4Clock(c.delay, c.loop_delay, c.repeat, c.end); });
  S.dirty = true;
}
// a map as it is at a moment (none: at first, its journal's containers taken)
function m4Reset(S, moment) {
  const H = S.head;
  S.moment = moment; S.touched = []; S.beat = 0; S.dirty = true; S.used = new Set();
  S.now.set(S.src); S.touched.push([0, H.vertices]);
  S.obj = H.objects.map((o) => ({ model: o.model, on: true, alpha: 31, pos: null, rot: null, motion: null, seq: null, no: 0, m: M4_ID }));
  S.hidden = new Set(H.objects.map((o, i) => i).filter((i) => i >= H.base)); S.event = 0;
  S.palettes = H.palettes.map(() => ({ t: 0, k: 0 }));
  S.colours = H.colours.map((c) => (c.keys.length && c.parts.length && c.repeat !== 0 && c.end > 0 ? m4Clock(c.delay, c.loop_delay, c.repeat, c.end) : null));
  H.objects.forEach((o, i) => { if (i < H.base) m4Seed(S, i); });
  const f = glFile();
  if (moment) {
    if (moment.event) m4Event(S, moment.event);
    for (const [k, c] of Object.entries(moment.objects)) {
      const i = +k, st = S.obj[i];
      if (!st) continue;
      if (c.on === false) st.on = false;
      if (c.alpha != null) st.alpha = c.alpha;
      if (c.pos) st.pos = c.pos;
      if (c.rot) st.rot = c.rot;
      if (c.pos || c.rot) m4Place3(S, i);
      if (c.anim) { m4Anim(S, i, c.anim, true); if (c.anim > 1) S.used.add(i); }
    }
  } else if (f) for (const x of S.stage.things) if (x.kind !== "door" && m4Taken(S, x)) for (const i of x.i) { m4Anim(S, i, H.tabs[H.objects[i].tab] && H.tabs[H.objects[i].tab].length > 2 ? 3 : 2, true); S.used.add(i); }
  m4Ways(S);
}
const m4Alive = (S, i) => i < 0 || (S.obj[i].on && S.obj[i].alpha > 0 && !S.hidden.has(i));
const m4AsNow = (S, i, m) => m4Alive(S, i) && (i < 0 || (m < 0 ? S.head.objects[i].model : m) === S.obj[i].model);      // (its model of the moment)
// what is drawn of each group: the vertices of what has not moved together, the others one by one
function m4Runs(S) {
  S.dirty = false;
  for (const g of S.head.groups) {
    g.runs = [];
    for (const [i, first, n, m, live] of g.parts) {
      if (!m4AsNow(S, i, m)) continue;
      const st = S.obj[i], own = i >= 0 && (st.pos || st.rot || st.motion || (S.wide && S.wide[i])) ? i : -1, last = g.runs[g.runs.length - 1];
      if (own < 0 && last && last[0] < 0 && last[3] === live && last[1] + last[2] === first) last[2] += n; else g.runs.push([own, first, n, live]);
    }
  }
}
// a map seen wider than it was made for: some of its objects (told by their names) go on beyond their two edges, as in a mirror
function m4Widen(S, names) {
  const at = new Float32Array(S.src.buffer, S.src.byteOffset, S.src.byteLength / 4);
  S.wide = {}; S.dirty = true;
  for (const g of S.head.groups) for (const [i, first, n] of g.parts) {
    if (i < 0 || !names.some((x) => S.head.objects[i].name.toLowerCase().includes(x))) continue;
    const e = S.wide[i] = S.wide[i] || [Infinity, -Infinity];
    for (let v = first * 10; v < (first + n) * 10; v += 10) { if (at[v] < e[0]) e[0] = at[v]; if (at[v] > e[1]) e[1] = at[v]; }
  }
}
function m4Mirrored(gl, u, S, i, draw) {
  const m = S.obj[i].m;
  gl.frontFace(gl.CCW);
  for (const edge of S.wide[i]) { gl.uniformMatrix4fv(u.obj, false, m.map((v, k) => (k < 4 ? -v : k > 11 ? v + 2 * edge * m[k - 12] : v))); draw(); }
  gl.frontFace(gl.CW);
}
// what moved since the last time (30 a second)
function m4Beat(S, dt) {
  S.beat = Math.min(0.2, S.beat + dt);
  while (S.beat >= 1 / 30) {
    S.beat -= 1 / 30;
    S.obj.forEach((st, i) => {
      if (st.motion && !st.motion.c.over) { m4Advance(st.motion.c); m4Place3(S, i); }
      if (st.seq && !st.seq.c.over) { m4Advance(st.seq.c); m4Shape(S, i); }
    });
    S.palettes.forEach((p, n) => { const d = S.head.palettes[n]; if (d.length && (p.t += 2) >= d[p.k]) { p.t -= d[p.k]; p.k = (p.k + 1) % d.length; } });
    S.colours.forEach((h, n) => {
      const c = S.head.colours[n];
      if (!h || (c.event >= 1 && c.event !== S.event)) return;
      if (!h.over) m4Advance(h); else if (h.told) return;
      h.told = h.over;
      const [a, b, k] = m4Between(c.keys, h.t), v = m4Mix(c.keys[a][1], c.keys[b][1], k);
      for (const [first, count, alpha] of c.parts) {
        for (let x = first; x < first + count; x++) for (let j = 0; j < 4; j++) S.now[x * 40 + 20 + j] = Math.max(0, Math.min(255, S.src[x * 40 + 20 + j] * (j < 3 ? v[j] : v[3] / alpha)));
        S.touched.push([first, count]);
      }
    });
  }
  if (S.vl && S.touched.length) {
    M4.gl.bindBuffer(M4.gl.ARRAY_BUFFER, S.vl);
    const send = ([a, b]) => M4.gl.bufferSubData(M4.gl.ARRAY_BUFFER, a * 40, S.now, a * 40, (b - a) * 40);
    let run = null;                                           // (what touches sent together)
    for (const [first, n] of S.touched.sort((a, b) => a[0] - b[0])) if (run && first <= run[1]) run[1] = Math.max(run[1], first + n); else { if (run) send(run); run = [first, first + n]; }
    send(run);
    S.touched = [];
  }
}
// what one can change on a map (Libre): what opens or breaks (its doors, chests, jars, furniture), what its story shows or hides, its scenes
function m4Acts(S) {
  const H = S.head, by = new Map();
  H.objects.forEach((o, i) => {
    if (i >= H.base || !S.drawn.has(i)) return;
    const open = o.seq !== -1 && (H.tabs[o.tab] || []).length > 1, kind = open ? "open" : S.stage.shown.includes(o.uid) ? "show" : null;
    if (!kind) return;
    const leaf = open && o.name.startsWith("wdoor") && [...by.values()].find((a) => a.name === o.name && a.i.length < 2 && Math.abs(a.o.p[1] - o.p[1]) < 0.1 && Math.hypot(a.o.p[0] - o.p[0], a.o.p[2] - o.p[2]) < 1.7 && Math.abs(a.o.r[1] - o.r[1]) > 90);      // (a double door)
    if (leaf) { leaf.i.push(i); return; }
    const key = kind + (o.uid || "n" + i);
    if (!by.has(key)) by.set(key, { kind, i: [], name: o.name, o });
    by.get(key).i.push(i);
  });
  const out = [...by.values()];
  H.events.forEach(([a, b], n) => { const i = [...Array(Math.max(0, b - a)).keys()].map((k) => a + k).filter((k) => S.drawn.has(k)); if (i.length) out.push({ kind: "event", n: n + 1, i, name: "" }); });
  for (const a of out) [a.x, a.y, a.z] = [0, 1, 2].map((j) => a.i.reduce((v, i) => v + H.objects[i].p[j], 0) / a.i.length);
  return out;
}
const m4Opened = (S, a) => (a.kind === "event" ? S.event === a.n : a.kind === "show" ? !m4Alive(S, a.i[0]) : S.used.has(a.i[0]));
// one changed, or put back: a door opens away from the party
function m4Act(S, a, me) {
  const H = S.head, on = m4Opened(S, a);
  if (a.kind === "event") { m4Event(S, on ? 0 : a.n); return; }
  if (a.kind === "show") { for (const i of a.i) { S.obj[i].on = on; if (on) { S.obj[i].alpha = 31; S.hidden.delete(i); } } S.dirty = true; return; }
  for (const i of a.i) {
    const o = H.objects[i], size = H.tabs[o.tab].length, door = size > 4, was = S.obj[i].no;
    if (on) { m4Anim(S, i, size === 4 ? 4 : size === 7 ? (was > 3 ? 7 : 6) : 0); S.used.delete(i); continue; }
    let no = 2;
    if (door) {                                               // (the side its free end goes to: away from who opens it)
      const from = me && Math.hypot(me.x - a.x, me.z - a.z) < 4 ? me : { x: a.x, z: a.z - 1 }, end = m4Leaf(S, i), r = (k) => { const c = Math.cos(k), s = Math.sin(k); return [o.p[0] + end[0] * c + end[1] * s, o.p[2] - end[0] * s + end[1] * c]; };
      const far = (k) => { const [x, z] = r(k); return Math.hypot(x - from.x, z - from.z); };
      if (far(-Math.PI / 2) > far(Math.PI / 2)) no = 4;
    }
    m4Anim(S, i, no); S.used.add(i);
  }
  glSound(H.tabs[H.objects[a.i[0]].tab].length > 4 ? M4_SOUND.door : m4Noise(S.stage.sounds[H.objects[a.i[0]].uid]));
}
const m4Noise = (n) => n && "SE" + String(n).padStart(4, "0");
// an object's corners, once each: [x, y, z, what it turns around, how (hub/maps4.py VERTEX)]
function m4Corners(S, i) {
  const k = i + "|" + S.obj[i].model, all = S.corners || (S.corners = new Map());
  if (!all.has(k)) {
    const F = new Float32Array(S.src.buffer, S.src.byteOffset, S.src.byteLength / 4), out = new Map();
    for (const g of S.head.groups) for (const [j, first, count, m] of g.parts) if (j === i && (m < 0 ? S.head.objects[i].model : m) === S.obj[i].model) for (let v = first * 10; v < (first + count) * 10; v += 10) out.set(F[v] + "," + F[v + 1] + "," + F[v + 2], [F[v], F[v + 1], F[v + 2], F[v + 6], F[v + 7], F[v + 8], F[v + 9]]);
    all.set(k, [...out.values()]);
  }
  return all.get(k);
}
// the points of a way out's pieces (m4Ways)
function m4Bits(S, w) {
  if (!w.at) {
    const F = new Float32Array(S.src.buffer, S.src.byteOffset, S.src.byteLength / 4), all = new Map();
    for (const [, , first, count] of w.bits) for (let v = first * 10; v < (first + count) * 10; v += 10) all.set(F[v] + "," + F[v + 1] + "," + F[v + 2], [F[v], F[v + 1], F[v + 2]]);
    w.at = [...all.values()];
  }
  return w.at;
}
// a door's leaf: its middle, from its hinge
function m4Leaf(S, i) {
  const F = new Float32Array(S.src.buffer, S.src.byteOffset), o = S.head.objects[i];
  let x = 0, z = 0, n = 0;
  for (const g of S.head.groups) for (const [j, first, count, m] of g.parts) if (j === i && m < 0) for (let v = first; v < first + count; v++) { x += F[v * 10]; z += F[v * 10 + 2]; n++; }
  return n ? [x / n - o.p[0], z / n - o.p[2]] : [0, 0];
}
// the floors and walls, in squares of 2 units
const M4_SQ = 2;
function m4Ground(S) {
  const floors = new Map(), walls = new Map(), st = S.stage;
  const put = (map, x0, z0, x1, z1, v) => { for (let x = Math.floor(x0 / M4_SQ); x <= Math.floor(x1 / M4_SQ); x++) for (let z = Math.floor(z0 / M4_SQ); z <= Math.floor(z1 / M4_SQ); z++) { const k = x * 4096 + z; if (!map.has(k)) map.set(k, []); map.get(k).push(v); } };
  const floor = (f) => {
    for (let i = 3; i + 5 < f.length; i += 3) {
      const v = [f[0], f[1], f[2], f[i], f[i + 1], f[i + 2], f[i + 3], f[i + 4], f[i + 5]];
      put(floors, Math.min(v[0], v[3], v[6]), Math.min(v[2], v[5], v[8]), Math.max(v[0], v[3], v[6]), Math.max(v[2], v[5], v[8]), v);
    }
  };
  st.floors.forEach(floor);
  for (const w of st.walls) put(walls, Math.min(w[0], w[2]) - M4_R, Math.min(w[1], w[3]) - M4_R, Math.max(w[0], w[2]) + M4_R, Math.max(w[1], w[3]) + M4_R, w);
  const near = (map, x, z) => map.get(Math.floor(x / M4_SQ) * 4096 + Math.floor(z / M4_SQ)) || [];
  // the floor under a point: the highest one no higher than a step above y (none: null)
  S.floor = (x, z, y) => {
    let best = null;
    for (const v of near(floors, x, z)) {
      const d = (v[5] - v[8]) * (v[0] - v[6]) + (v[6] - v[3]) * (v[2] - v[8]);
      if (Math.abs(d) < 1e-9) continue;
      const a = ((v[5] - v[8]) * (x - v[6]) + (v[6] - v[3]) * (z - v[8])) / d, b = ((v[8] - v[2]) * (x - v[6]) + (v[0] - v[6]) * (z - v[8])) / d, c = 1 - a - b;
      if (a < -0.002 || b < -0.002 || c < -0.002) continue;
      const h = a * v[1] + b * v[4] + c * v[7];
      if (h <= y + 0.6 && h >= y - 1.5 && (best === null || h > best)) best = h;
    }
    return best;
  };
  S.walls = (x, z) => near(walls, x, z);
  for (const e of st.exits) {
    e.mid = [0, 1, 2].map((k) => e.p.reduce((s, p) => s + p[k], 0) / e.p.length);
    if (e.flat && S.floor(e.mid[0], e.mid[2], e.mid[1] + 0.1) === null) {
      if (e.n[1] > 0.9 && Math.abs(e.mid[1] - 2) < 0.01) for (let y = 0.6; e.fall == null && y > -6; y--) e.fall = S.floor(e.mid[0], e.mid[2], y);      // (a hole in the ceiling, always 2 high: one falls to the floor)
      if (e.fall == null) floor(e.p.flat());                  // (stairs: a hole in the floor)
    }
    e.well = e.id >> 12 === M4_WELL;
    if (!e.well || e.flat || st.exits.some((o) => o !== e && o.id === e.id)) continue;
    for (let y = e.mid[1]; y > e.mid[1] - 9; y--) {           // (one side alone: the top of the rope at the bottom of a well, left from its foot)
      const foot = S.floor(e.mid[0], e.mid[2], y);
      if (foot !== null) { e.mid[1] = foot; break; }
    }
  }
}
// the ways out, as the story has them: those of one target near one another together (a town's edges: one)
function m4Ways(S) {
  S.ways = [];
  for (const [n, e] of S.stage.exits.entries()) {
    const now = S.moment && S.moment.exits[e.id];
    e.go = now === undefined ? e.to : now;
    if (!e.go) continue;
    const k = e.go.join("|"), by = S.ways.find((w) => w.k === k && w.p.some((a) => e.p.some((b) => Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]) < 1)));      // (the pieces of a way out: together)
    const w = by || { k, to: e.go, p: [], flat: e.flat, i: [], bits: [] }, [own, bits] = S.head.ways[n];
    w.p.push(...e.p); w.i.push(...own.filter((i) => !w.i.includes(i))); w.bits.push(...bits.filter((b) => !w.bits.some((x) => x[2] === b[2])));
    if (!by) S.ways.push(w);
  }
}
// where the light goes for what has no shape of its own (m4Painter glow): a way out, as high as a door, or down to the floor under a hole; a square or a place on the ground -> [its lowest corner, its highest]
const M4_LIGHT = 0.5;
function m4LitRoom(x) {
  const all = x.k ? x.p : [-1, 1].map((d) => { const r = x.kind === "ground" ? 0.25 : 0.875; return [x.x + d * r, x.y, x.z + d * r]; }), at = [0, 1, 2].map((k) => all.map((p) => p[k]));
  return [at.map((v, k) => Math.min(...v) - (k === 1 ? (x.flat ? 2.2 : 0.1) : 0)), at.map((v, k) => Math.max(...v) + (k === 1 ? (x.k && !x.flat ? 0.6 : 0.1) : 0))];
}
// where one stands before a way out, turned away from it
function m4Before(S, e) {
  const len = Math.hypot(e.n[0], e.n[2]), n = len > 0.2 ? [e.n[0] / len, e.n[2] / len] : null;
  // (in front of a way out: the way its side faces; beside stairs)
  for (const [nx, nz, d] of n ? [1, M4_R + 0.3, -1, -(M4_R + 0.3), 0].map((k) => [...n, k]) : [...[1, 1.3].flatMap((k) => [[0, -1, k], [1, 0, k], [-1, 0, k], [0, 1, k]]), [0, -1, 0]]) {
    const x = e.mid[0] + nx * d, z = e.mid[2] + nz * d, side = Math.sign(d) || 1;
    for (const up of [0.2, 1.4, -0.6]) {
      const y = S.floor(x, z, e.mid[1] + up);
      if (y !== null && !m4Blocked(S, x, y, z)) return { x, y, z, a: (Math.atan2(nx * side, -nz * side) / M4_TWO + 1) % 1 };
    }
  }
  return { x: e.mid[0], y: e.mid[1], z: e.mid[2], a: 0 };
}
// where one arrives on a map by the exit `at` (its number; none: the one from the world, else the first), as the game has it: before it; on it, the way they go down, by stairs; the back turned at the
// foot of a rope
function m4Arrival(S, at) {
  const st = S.stage, e = st.exits.find((x) => x.id === at) || st.exits.find((x) => x.to && x.to[1] === "world") || st.exits.find((x) => x.to) || st.exits[0], f = st.floors[0];
  if (!e) return f ? { x: (f[0] + f[6]) / 2, y: (f[1] + f[7]) / 2, z: (f[2] + f[8]) / 2, a: 0 } : { x: 0, y: 0, z: 0, a: 0 };
  if (e.flat) { const [x, y, z] = e.mid; return { x, y: e.fall == null ? y : e.fall, z, a: Math.hypot(e.n[0], e.n[2]) > 0.2 ? (Math.atan2(e.n[0], -e.n[2]) / M4_TWO + 1) % 1 : 0.5 }; }
  const p = m4Before(S, e);
  if (e.well) p.a = st.exits.some((x) => x !== e && x.id === e.id) ? Math.round(p.a * 4) / 4 % 1 : 0.5;
  return p;
}
const m4Shut = (S, w) => { const i = w[6], o = i >= 0 && S.head.objects[i]; return !o || (m4Alive(S, i) && !(S.used.has(i) && (S.head.tabs[o.tab] || []).length !== 4)); };      // (a door opened, a jar broken, what the story took away: no wall)
function m4Touch(w, x, z) {                                   // the nearest point of a wall, and its distance
  const dx = w[2] - w[0], dz = w[3] - w[1], l = dx * dx + dz * dz, k = l ? Math.max(0, Math.min(1, ((x - w[0]) * dx + (z - w[1]) * dz) / l)) : 0;
  const px = w[0] + dx * k, pz = w[1] + dz * k;
  return [px, pz, Math.hypot(x - px, z - pz)];
}
const m4Tall = (w, y) => w[4] < y + 0.9 && w[5] > y + 0.25;
const m4Blocked = (S, x, y, z) => S.walls(x, z).some((w) => m4Shut(S, w) && m4Tall(w, y) && m4Touch(w, x, z)[2] < M4_R * 0.6);
// a step of the leader in a town: along the walls it meets, on the floor, its doors opened -> whether it moved
function m4Walk(S, me, dx, dz) {
  let x = me.x + dx, z = me.z + dz;
  for (let i = 0; i < 3; i++) for (const w of S.walls(x, z)) {
    if (!m4Tall(w, me.y)) continue;
    const [px, pz, d] = m4Touch(w, x, z);
    if (d >= M4_R) continue;
    const door = w[6] >= 0 && !S.used.has(w[6]) && /door/.test((S.head.objects[w[6]] || {}).name) && S.acts.find((a) => a.kind === "open" && a.i.includes(w[6]));
    if (door) m4Act(S, door, me);
    if (!m4Shut(S, w)) continue;
    if (d > 1e-5) { x += (x - px) / d * (M4_R - d); z += (z - pz) / d * (M4_R - d); } else { x = me.x; z = me.z; }
  }
  for (const [tx, tz] of [[x, z], [x, me.z], [me.x, z]]) {
    if (tx === me.x && tz === me.z) continue;
    const y = S.floor(tx, tz, me.y);
    if (y === null || m4Blocked(S, tx, y, tz)) continue;
    const far = Math.hypot(tx - me.x, tz - me.z);
    if (far > 0.4) continue;
    me.x = tx; me.y = y; me.z = tz;
    return far > 1e-4;
  }
  return false;
}
// whether one stands on a way out (flat: on it; upright: against it)
function m4On(e, me) {
  if (Math.abs(e.mid[1] - me.y) > 1.6) return false;
  if (!e.seg) e.seg = e.p.flatMap((p) => e.p.map((q) => [p[0], p[2], q[0], q[2]])).sort((u, v) => Math.hypot(v[0] - v[2], v[1] - v[3]) - Math.hypot(u[0] - u[2], u[1] - u[3]))[0];
  if (!e.flat) return m4Touch(e.seg, me.x, me.z)[2] < M4_R + 0.2;
  let on = false;
  for (let i = 0, j = e.p.length - 1; i < e.p.length; j = i++) if (e.p[i][2] > me.z !== e.p[j][2] > me.z && me.x < (e.p[j][0] - e.p[i][0]) * (me.z - e.p[i][2]) / (e.p[j][2] - e.p[i][2]) + e.p[i][0]) on = !on;
  return on || e.p.some((p, i) => { const q = e.p[(i + 1) % e.p.length]; return m4Touch([p[0], p[2], q[0], q[2]], me.x, me.z)[2] < 0.3; });
}
// on a world: the land, the sea...
const m4Kind = (W, x, y) => { const k = ((Math.floor(y / 16) % W.h + W.h) % W.h) * W.w + (Math.floor(x / 16) % W.w + W.w) % W.w; return W.shut && W.shut.has(k) ? 0 : W.kinds[k]; };
const m4Can = (W, x, y, bit) => [[-M4_WR, -M4_WR], [M4_WR, -M4_WR], [-M4_WR, M4_WR], [M4_WR, M4_WR]].every(([a, b]) => m4Kind(W, x + a, y + b) & bit);
// a step on a world, on foot or on what one rides -> whether it moved; at the shore: off the ship, or aboard the one that waits there; one walks onto what waits on the land
function m4Sail(S, me, dx, dy) {
  const W = S.w, bit = me.ride ? m4Ride(me.ride).on : 1;
  if (me.x + dx < 8 || me.x + dx > W.w * 16 - 8) dx = 0; if (me.y + dy < 8 || me.y + dy > W.h * 16 - 8) dy = 0;     // (at its edges: stopped, no way round)
  if (!me.ride) for (const [h, p] of m4Parked(S)) if (Math.hypot(p.x - me.x, p.y - me.y) > 24) p.left = false; else if (m4Ride(h).on !== 2 && !p.left && Math.hypot(p.x - me.x, p.y - me.y) < 10) return m4Board(S, me, h);
  const tight = !!bit && !m4Can(W, me.x, me.y, bit), can = (x, y) => !bit || (tight ? m4Kind(W, x, y) & bit : m4Can(W, x, y, bit));      // (against the shore, where the story leaves a ship: its middle alone)
  for (const [ax, ay] of [[dx, dy], [dx, 0], [0, dy]]) if ((ax || ay) && can(me.x + ax, me.y + ay)) { me.x += ax; me.y += ay; return true; }
  const l = Math.hypot(dx, dy) || 1;
  if (bit === 2) for (const far of [10, 16, 24, 32]) { const x = me.x + dx / l * far, y = me.y + dy / l * far; if (m4Can(W, x, y, 1)) return m4Leave(S, me, x, y); }
  if (!me.ride) for (const [h, p] of m4Parked(S)) { const x = p.x - me.x, y = p.y - me.y, far = Math.hypot(x, y); if (m4Ride(h).on === 2 && far < 48 && x * dx + y * dy > 0.3 * far * l) return m4Board(S, me, h); }
  return false;
}
// what one is on, or getting on or off (0: on foot)
const m4Me = (S) => { const me = M4.me; return me && me.map === S.id ? me.ride || (me.go ? me.go.h : 0) : 0; };
// what waits on a world at the moment shown, for one to ride: [[its sheet, its place]], from where the story leaves it (S.moment), then where one left it
function m4Parked(S) {
  const now = [M4.key, glFile() ? "" : m4Step()].join(), all = M4.parked || (M4.parked = {}), it = all[S.id];
  if (m4Deep(S)) return [];
  if (S.moment && (!it || it.now !== now)) all[S.id] = { now, at: new Map(S.moment.people.filter((p) => m4Ride(p.h) && !m4Ride(p.h).from).map((p) => [p.h, { ...p }])) };
  return [...(all[S.id] ? all[S.id].at : [])].filter(([h]) => !(M4.me && M4.me.map === S.id && M4.me.ride === h));
}
// aboard (where it waits, or here for what one calls), off it (at a place): m4Going plays it
function m4Board(S, me, h) {
  const p = (m4Parked(S).find(([o]) => o === h) || [])[1], r = m4Ride(h), to = p && { x: p.x, y: p.y + (r.at || 0) };
  if (me.go) return true;
  if (me.ride) { m4Moor(S.id, me); me.ride = 0; }
  if (to && Math.hypot(to.x - me.x, to.y - me.y) > 64) Object.assign(me, to, { trail: null, sides: null, back: false });      // (chosen from afar: there at once)
  me.go = { h, k: "in", t: 0, near: 0, from: p, to: to || { x: me.x, y: me.y } };
  me.fly = null;
  if (r.quiet) glHush();
  return true;
}
function m4Leave(S, me, x, y) {
  if (!me.go) me.go = { h: me.ride, k: m4Ride(me.ride).turn ? "turn" : "down", t: 0, x: me.x, y: me.y, a: me.a, to: { x, y } };
  return true;
}
const m4Way = (dx, dy) => (Math.atan2(dx, dy) / M4_TWO + 1) % 1, m4Toward = (a, l) => [Math.sin(a * M4_TWO) * l, Math.cos(a * M4_TWO) * l];
// getting on and off, `n` of the engine's steps more (file: its party's, one behind another)
function m4Going(S, me, file, n) {
  const g = me.go, r = m4Ride(g.h), next = (k) => { g.k = k; g.t = 0; }, rest = Math.max(0, ...file.map(([back]) => back));
  const toward = (l) => { const dx = g.to.x - me.x, dy = g.to.y - me.y, d = Math.hypot(dx, dy); if (d < 0.01) return false; me.a = m4Way(dx, dy); me.x += dx / d * Math.min(d, l); me.y += dy / d * Math.min(d, l); return true; };
  const land = () => {                                        // (off it: it waits there; or it goes away)
    m4Moor(S.id, me);
    Object.assign(me, { ride: 0, y: me.y - (r.foot || 0) + (r.at || 0), trail: null, sides: null, back: false });
    if (r.on === 2) return next("out");
    if (r.turn) return next("away");
    me.go = null; m4Music(S);
  };
  g.t += n;
  if (g.k === "in") {                                         // the party there, then all of it on the leader
    if (toward(3 * n)) return;
    if ((g.near += 3 * n) < rest) return;
    Object.assign(me, g.from ? { x: g.from.x, y: g.from.y } : {}, { ride: g.h, trail: null, sides: null, back: false });
    me.y += r.foot || 0;
    next(r.come ? "come" : "up"); m4Music(S);
  } else if (g.k === "come") { if (g.t >= r.come[0]) next("up"); }
  else if (g.k === "up") {
    if (r.ahead && !noMotion()) { const [dx, dy] = m4Toward(me.a, m4Pace(me) * M4_WSPEED / 30 * n); m4Sail(S, me, dx, dy); }
    if (g.t >= (r.rise || 0) + (r.fog || 0)) me.go = null;
  } else if (g.k === "turn") {                                 // once around, to its left, down to the ground where it was
    const [cx, cy] = m4Toward(g.a + 0.25, r.turn[1]), k = Math.min(1, g.t / r.turn[0]), [dx, dy] = m4Toward(g.a + 0.25 + k, r.turn[1]);
    Object.assign(me, { x: g.x + cx - dx, y: g.y + cy - dy, a: (g.a + k) % 1 });
    if (k === 1) land();
  } else if (g.k === "down") {
    if (r.quiet && !g.quiet && g.t >= r.rise - r.quiet) { g.quiet = true; glHush(); }
    if (g.t >= (r.rise || 0) + (r.fog || 0)) { land(); if (r.quiet) me.a = 0; }
  }
  else if (g.k === "out") {                                    // ashore, one after another
    g.far = g.far || Math.hypot(g.to.x - me.x, g.to.y - me.y);
    toward(3 * n);
    if (g.t >= 8 * file.length + g.far / 3) { me.go = null; m4Music(S); }
  } else if (g.t >= r.turn[2]) { me.go = null; m4Music(S); }
}
// how far up what one rides is: 0 on the ground to 1
function m4Lift(r, g) {
  const all = r.rise || 0;
  return !g ? 1 : Math.min(1, Math.max(0, g.k === "up" ? (g.t - (r.fog || 0)) / all : g.k === "down" ? 1 - g.t / all : g.k === "turn" ? 1 - g.t / r.turn[0] : g.k === "in" || g.k === "come" || g.k === "away" ? 0 : 1));
}
// what one rides as it is drawn, what is around it too: [[a sheet, where: up, how high; flat: on the ground; o: its opacity; wake: lines down its sheet; grown: how large, 0 on the ground to 1 (big)]]
function m4Ridden(me, h, leader, now) {
  const r = m4Ride(h), g = me.go || { k: "", t: 0 }, all = r.rise || 0, fog = r.fog || 0, k = m4Lift(r, me.go);
  const high = (low, up) => Math.floor(low + (up - low) * k + 1e-6), o = !fog ? 1 : g.k === "up" ? Math.min(1, g.t / fog) : g.k === "down" ? Math.min(1, Math.max(0, 1 - (g.t - all) / fog)) : 1;
  let at = me, up = r.bob ? r.bob[Math.floor(now / 400) % 8] : high(r.low || 0, r.up || 0);
  if (g.k === "come" || g.k === "away") {                      // (it comes from the side; it goes straight on)
    const left = me.a > 0 && me.a <= 0.5 ? 1 : -1, c = r.come, far = g.k === "come" ? c[1] * (1 - g.t / c[0]) : 0, [dx, dy] = g.k === "away" ? m4Toward(me.a, 7.4 * g.t) : [-left * far, 0];
    at = { ...me, x: me.x + dx, y: me.y + dy + (g.k === "away" ? r.foot : 0), a: g.k === "come" ? (left > 0 ? 0.25 : 0.75) : me.a };
    up = Math.floor(c[2] * (g.k === "come" ? 1 - g.t / c[0] : g.t / r.turn[2]));
  }
  const pull = r.tow && m4Toward(me.a, g.k === "up" ? Math.min(30, 6 * g.t) : g.k === "down" ? Math.min(24, Math.max(0, 3 * (all - g.t))) : 30), tow = pull && { ...me, x: me.x - pull[0], y: me.y - pull[1] };
  const grown = r.big ? k : 0;
  return [r.shade && [r.shade, { ...at, flat: true, o: r.on === 2 ? 1 : 0.52, grown }], tow && [r.tow[1], { ...tow, flat: true, o: 0.52, grown }], r.mist && [r.mist, { ...at, up: up + 1, o, grown }], tow && [r.tow[0], { ...tow, up, grown }],
    [h, { ...at, up, grown }], r.wake && [h, { ...at, up, wake: r.wake }], g.k === "come" ? [leader, { ...me, y: me.y - r.foot }] : r.lead && leader && [leader, { ...me, up: high(r.sit || 0, r.lead) }]].filter(Boolean);
}
const m4Moor = (id, me) => { const it = (M4.parked || {})[id]; if (it && !m4Ride(me.ride).from) it.at.set(me.ride, { ...it.at.get(me.ride), x: me.x, y: me.y - (m4Ride(me.ride).foot || 0), a: me.a, left: true }); };      // (it waits where one leaves it: one goes away before one gets on again)
// where one gets off what one rides: where it is, the shore beside a ship (none: nowhere)
function m4Shore(S, me) {
  const r = m4Ride(me.ride), [x0, y0, x1, y1] = r.shut || [];
  if (!r.on) return [[0, 0], [-6, -6], [6, -6], [6, 6], [-6, 6]].every(([a, b]) => m4Kind(S.w, me.x + a, me.y + b) & 1) && !S.places.some((p) => m4At(p, me.x, me.y)) && !(me.x >= x0 && me.x <= x1 && me.y >= y0 && me.y <= y1) ? [me.x, me.y] : null;
  for (const far of r.on === 2 ? [10, 16, 24, 32, 40] : [0]) for (let k = 0; k < (far ? 16 : 1); k++) {
    const a = (me.a + (k % 2 ? 1 : -1) * Math.ceil(k / 2) / 16) * M4_TWO, x = me.x + Math.sin(a) * far, y = me.y + Math.cos(a) * far;
    if (m4Can(S.w, x, y, 1)) return [x, y];
  }
  return null;
}
// a place of a world: its picture stands on its point (the middle of its foot); one enters it there, and leaves it below
const m4At = (p, x, y) => Math.abs(x - p.x) <= 14 && y - p.y >= -12 && y - p.y <= 6;
function m4Below(S, p) {
  for (let r = 8; r < 64; r += 4) for (const [dx, dy] of [[0, 1], [1, 0], [-1, 0], [0, -1], [1, 1], [-1, 1]]) {
    const x = p.x + dx * (12 + r), y = p.y + dy * r;
    if (!m4At(p, x, y) && m4Can(S.w, x, y, 1)) return { x, y, z: 0, a: 0 };
  }
  return { x: p.x, y: p.y + 8, z: 0, a: 0 };
}
// the places of a world at the moment shown, where they lead; a bridge out of use shuts its way
function m4WorldReset(S, moment) {
  const W = S.w;
  S.moment = moment; S.spots = null;
  if (moment) m4Fill(S, moment.holes || 0);
  S.places = W.places.filter((p) => (moment ? moment.places.includes(p.id) : !p.holes)).map((p) => { const go = moment && moment.exits[p.id]; return go === undefined || !moment ? p : { ...p, map: go && go[1], at: go && go[0] }; });
  W.shut = new Set();
  for (const p of S.places) if (p.icon === 1) for (const d of [0, 1]) W.shut.add((((p.y - (p.h >> 1)) >> 4) - d) * W.w + ((p.x - (p.w >> 1)) >> 4) + 1);
}

// --- the party: as the game has it at the moment shown; Libre: among those who travel then, four at most, as chosen (kept), with the wagon where the game has it ---
// who can be chosen: DQ IV's of the chapter; DQ V's and VI's who travel then, and the monsters that join (M4_OWN recruits: from which number, which chapter), those known: {a member: its sheet}
function m4Folk(S) {
  const now = S.moment, M = GL.data.maps4.members;
  if (m4Four()) return new Map(((now && now.party) || m4Story().choice).map((n) => [n, M[n].h]));
  const out = new Map((now && now.party) || []), [from, chapter] = m4Own().recruits;
  if (now && m4Chapter() >= chapter) for (const a of GL.data.allies) if (a.n >= from && !out.has(a.n) && alKnown(a)) out.set(a.n, a.sheet);
  return out;
}
const m4FourKey = () => m4Kept("four") + (m4Four() ? "" : "." + m4Chapter());
function m4Chosen(S) {
  let c = null;
  try { c = JSON.parse(store(m4FourKey()) || "null"); } catch (e) { /* (as the game has it) */ }
  const now = S.moment, folk = m4Folk(S), all = [...folk.keys()], every = c && Array.isArray(c.n) ? c.n : [], n = every.filter((x) => folk.has(x)).slice(0, M4_MOST), has = !!now && now.line.includes(m4Own().wagon[1]);
  return { folk, all, every, n: n.length ? n : all.slice(0, M4_MOST), has, wagon: has && !(c && c.wagon === false), own: !!c };
}
function m4Party(S) {
  const f = glFile(), st = f && f.save.state, out = [], four = m4Four(), c = f ? st && { wagon: st.wagon && (S.world >= 0 || S.stage.wagon) } : m4Chosen(S);
  if (S.moment && (f || (!four && !c.own && (S.world >= 0 || S.moment.line.length)))) return S.moment.line;      // (none in a town: hidden by a scene that begins there)
  if (!c || (!four && !S.moment)) return out;
  out.push(...(f ? st.party.filter((p) => p.h !== M4_ROSE || /^(mq|dn|td)/.test(st.map)).map((p) => p.h) : c.n.map((n) => c.folk.get(n))));
  if (c.wagon && out.length) out.splice(1, 0, ...m4Own().wagon);      // (the game's order: the leader, the wagon, the others)
  return out;
}
// where each one walks behind the leader: how far back, how far to the left of its way: one behind another; on a world, the third beside the wagon, at its left, the fourth at its right
function m4File(S, who) {
  const gap = S.world < 0 ? M4_GAP : m4Own().gap, sides = S.world >= 0 && who[2] === m4Own().wagon[1];
  return who.slice(1).map((_, i) => (sides && (i === 3 || i === 4) ? [2 * gap, i === 3 ? gap : -gap] : [(sides && i > 4 ? i - 1 : i + 1) * gap, 0]));
}
// the line behind the leader: where it walked; a journal's, backed up the way it came (as far behind it as the place allows)
function m4Back(S, me, far) {
  const world = S.world >= 0, step = world ? 4 : 0.2, back = [-Math.sin(me.a * M4_TWO), Math.cos(me.a * M4_TWO)], n = Math.ceil(far / step);
  const first = { x: me.x, y: me.y, z: me.z, i: 0, j: 0, from: null, d: 0, a: me.a }, seen = new Set(["0,0"]), todo = [first];
  let best = first, top = -Infinity;
  for (let k = 0; k < todo.length; k++) {
    const p = todo[k], score = p.d * 10 + p.i * back[0] + p.j * back[1];
    if (score > top) { top = score; best = p; }
    if (p.d >= n) continue;
    for (const [i, j] of [[0, 1], [1, 0], [0, -1], [-1, 0]].sort((u, v) => (v[0] - u[0]) * back[0] + (v[1] - u[1]) * back[1])) {
      const key = (p.i + i) + "," + (p.j + j);
      if (seen.has(key)) continue;
      const x = p.x + i * step, z = world ? 0 : p.z + j * step, y = world ? p.y - j * step : S.floor(x, z, p.y);
      if (world ? !m4Can(S.w, x, y, 1) : y === null || m4Blocked(S, x, y, z)) continue;
      seen.add(key);
      todo.push({ x, y, z, i: p.i + i, j: p.j + j, from: p, d: p.d + 1, a: (Math.atan2(-i, j) / M4_TWO + 1) % 1 });      // (it came the other way)
    }
  }
  const out = [];
  for (let p = best; p; p = p.from) out.unshift(p);
  return out;
}
// beside the wagon, as the engine has it (FieldParty::getSidePos, 30 steps a second): at its side, nearer a little more each step where the land stops, going there in 20 steps each time the wagon turns
function m4Beside(S, me, i, side, wagon, at) {
  const now = performance.now(), all = me.sides || (me.sides = {}), way = Math.round(wagon.a * 8) % 8, dx = Math.sign(side) * Math.cos(way / 8 * M4_TWO), dy = -Math.sign(side) * Math.sin(way / 8 * M4_TWO);
  const own = M4_BESIDE[GL.key] || M4_BESIDE.any, near = at(own.back) || wagon, s = all[i] || (all[i] = { t: now, c: me.back ? 20 : 0, way, in: 0, x: wagon.x, y: wagon.y }), n = Math.min(20, (now - s.t) * 0.03);
  if (s.way !== way) { s.way = way; s.c = 0; }
  let x = wagon.x + dx * Math.abs(side), y = wagon.y + dy * Math.abs(side);
  s.in = Math.max(0, Math.min(20, s.in + (m4Kind(S.w, near.x + dx * own.out, near.y + dy * own.out) & m4Kind(S.w, x, y) & 1 ? -n : n)));
  x -= dx * s.in * own.step; y -= dy * s.in * own.step;
  const k = noMotion() ? 1 : 1 - Math.pow(1 - Math.min(20, s.c + n / 2) / 20, n);
  s.x = me.back && !s.t0 ? x : s.x + (x - s.x) * k; s.y = me.back && !s.t0 ? y : s.y + (y - s.y) * k;
  s.t0 = s.t0 || now; s.t = now; s.c = Math.min(20, s.c + n);
  return { ...wagon, x: s.x, y: s.y };
}
// (where it looks for land: so far back on the way, so far out of it; how much nearer a step)
const M4_BESIDE = { "mobile/dq4": { back: 30, out: 7, step: 2 / 3 }, any: { back: 24.4, out: 13, step: 7 / 8 } };
function m4Line(S, me, file) {
  const world = S.world >= 0, need = Math.max(0, ...file.map(([back]) => back)), dist = (p, q) => (world ? Math.hypot(p.x - q.x, p.y - q.y) : Math.hypot(p.x - q.x, p.z - q.z)), gap = world ? 2 : M4_GAP / 10;
  if (!me.trail) {
    me.trail = me.back && need ? m4Back(S, me, need + 0.01) : [{ x: me.x, y: me.y, z: me.z, a: me.a }];
    me.tight = me.back ? Math.min(1, (me.trail.length - 1) * (world ? 4 : 0.2) / Math.max(1e-3, need)) : 1;      // (no room: closer together)
  }
  const d = dist(me, me.trail[0]);
  if (d > gap && !me.back) { if (d > 40 * gap) me.trail = []; me.trail.unshift({ x: me.x, y: me.y, z: me.z, a: me.a }); if (me.trail.length > 400) me.trail.length = 400; }
  const at = (left) => {                                      // (on its way, so far back; none: not yet)
    let prev = me;
    for (const p of me.trail) {
      const step = dist(p, prev);
      if (step > 0 && step >= left) { const k = left / step; return { x: prev.x + (p.x - prev.x) * k, y: prev.y + (p.y - prev.y) * k, z: prev.z + (p.z - prev.z) * k, a: p.a }; }
      left -= step; prev = p;
    }
    return null;
  };
  const g = me.go, total = g && g.k === "out" ? me.trail.reduce((l, p, i) => l + dist(p, i ? me.trail[i - 1] : me), 0) : 0;
  return file.map(([back, side], i) => {
    let left = back * me.tight;
    if (g && g.k === "in") { left -= g.near; side *= Math.max(0, left) / (back || 1); if (left <= 0) return null; }      // (aboard: each comes onto the leader; ashore: each after the one before)
    if (g && g.k === "out") { left = Math.min(total - 0.01, total - 3 * (g.t - 8 * (i + 1))); side = 0; if (left <= 0) return null; }
    const p = at(left);                                       // (none: on the leader, not shown)
    return p && side ? m4Beside(S, me, i, side, p, at) : p;
  });
}
const m4One = (p, q) => ({ x0: p.x, z0: p.z, wait: Math.random() * 3, go: 0, s: 1, o: 1, shadow: true, lying: null, ...p, stroll: !!q && q.stroll, k: q ? q.k : null, svc: q ? q.svc : [] });
// the characters of a map, as the story has them (what its script says of each: the nearest of its own)
function m4People(S) {
  const f = glFile(), st = f && f.save.state, ch = m4Chapter(), on = new Set((st && st.switches) || []), night = m4Night(), all = S.stage.people[ch] || [];
  if (S.moment) {
    const left = [...all];
    return S.moment.people.map((p) => {
      const near = left.filter((q) => q.h === p.h).sort((a, b) => Math.hypot(a.x - p.x, a.z - p.z) - Math.hypot(b.x - p.x, b.z - p.z))[0], q = near && Math.hypot(near.x - p.x, near.z - p.z) < 3 ? near : null;
      if (q) left.splice(left.indexOf(q), 1);
      return m4One(p, q);
    });
  }
  const met = (c) => (c[0] === "time" ? (night ? c[1] === 3 : c[1] !== 3) : (on.has(c[0]) ? 1 : 0) === c[1]);
  return all.filter((p) => !p.when.length || p.when.some((l) => l.every(met))).map((p) => {
    const y = S.floor(p.x, p.z, p.y + 0.2);
    return m4One({ h: p.h, x: p.x, y: y === null ? p.y : y, z: p.z, a: p.d / 4 }, p);
  });
}
function m4Stroll(S, p, dt, me) {
  if (!p.stroll || p.lying) return;
  if (p.go > 0) {
    p.go -= dt;
    const dx = Math.sin(p.a * M4_TWO) * dt * 1.2, dz = -Math.cos(p.a * M4_TWO) * dt * 1.2, y = S.floor(p.x + dx, p.z + dz, p.y);
    if (y === null || m4Blocked(S, p.x + dx, y, p.z + dz) || Math.hypot(p.x + dx - p.x0, p.z + dz - p.z0) > 1.6 || (me && Math.hypot(p.x + dx - me.x, p.z + dz - me.z) < 0.8)) { p.go = 0; return; }
    p.x += dx; p.z += dz; p.y = y;
  } else if ((p.wait -= dt) < 0) { p.wait = 1 + Math.random() * 3; p.go = 0.5 + Math.random() * 0.6; p.a = Math.floor(Math.random() * 4) / 4; }
}

// --- what is taken: Libre's containers opened, a journal's those its adventure took, or searched (nothing in them: noted by the port) ---
const m4Taken = (S, x) => {
  const f = glFile();
  return !f ? x.i.some((i) => S.used.has(i)) || S.used.has(-x.n) : x.flag ? ((f.save.state || {}).taken || []).includes(x.flag) : m4Searched(S.id, x.i);
};
const m4Searched = (map, i) => { const f = glFile(), open = (f && (f.adventure.explored || {}).opened || {})[map] || []; return i.some((n) => open.includes(n)); };      // (with nothing in it)
function m4ThingText(x) {
  if (x.monster) { const m = GL.data.models.find((o) => (o.kind === "monsters" || o.kind === "forms") && o.n === x.monster); return m ? glName(m) : "???"; }
  if (x.item) { const i = (GL.data.items || []).find((o) => o.n === x.item); return i ? i.name : "???"; }
  return x.gold ? `${x.gold} ${t("gl.stat.gold")}` : t("gl.chest.nothing");
}

function m4SvcCard(s) {                                     // (a character's shop: what it sells, or what is said of it, as its own tab)
  const name = (n) => ((GL.data.items || []).find((o) => o.n === n) || {}).name || "???";
  const rows = (list) => `<table class="glprices">${list.map(([a, b]) => `<tr><td>${esc(a)}</td><td>${esc(glShopPrice(s.kind, b))}</td></tr>`).join("")}</table>`;
  return `<p class="glptitle">${esc(glSvcTitle(s))}</p>` + (s.items ? rows(s.items.map(([n, price]) => [name(n), price])) : s.price != null ? rows([[t(s.kind === "inn" ? "gl.map4.night" : "gl.shop.coin"), s.price]]) : glShopNotes(s).map((x) => `<p>${esc(x)}</p>`).join(""));
}

// --- the page ---
function m4Menu(id) {
  const M = GL.data.maps4, opt = (x, name) => `<option value="${esc(x)}"${x === id ? " selected" : ""}>${esc(name)}</option>`;
  const worlds = M.worlds.filter(m4Explored), free = !glFile(), hiddenW = free ? 0 : M.worlds.length - worlds.length, some = free ? "" : '<option disabled>???</option>';
  const group = (g) => {
    const on = g.maps.filter((m) => m4Explored(m.id));
    return on.length ? `<optgroup label="${esc(g.place || t("gl.map4." + g.kind, { x: g.x }))}">${on.map((m) => opt(m.id, m4Name(m.id))).join("")}${on.length < g.maps.length ? some : ""}</optgroup>` : "";
  };
  return `<select class="sel glmsel">${id ? "" : `<option value="" selected hidden>${esc(t("gl.maps.go"))}</option>`}<optgroup label="${esc(t("gl.map4.worlds"))}">${worlds.map((w) => opt(w, m4Name(w))).join("")}${hiddenW ? some : ""}</optgroup>${
    M.groups.map(group).join("")}${!free && M.groups.some((g) => !g.maps.some((m) => m4Explored(m.id))) ? `<optgroup label="???">${some}</optgroup>` : ""}</select>`;
}
// Libre's moment: its chapter, how far in its story (what was just done: the journal's own words), the time of day
function m4StoryMenu() {
  if (glFile()) return "";
  const one = (cls, title, list, now) => `<select class="sel m4story ${cls}" aria-label="${esc(title)}" title="${esc(title)}">${list.map(([v, name]) => `<option value="${v}"${v === now ? " selected" : ""}>${esc(name)}</option>`).join("")}</select>`;
  return one("m4chapter", t("gl.map4.chapters"), m4Chapters().map((n) => [n, m4ChapterName(n)]), m4Chapter()) +
    one("m4step", t("gl.map4.steps"), m4Story().steps.map(([n, k], i) => [n, k ? glJourText(k) : t(i ? "gl.map4.end" : "gl.map4.start")]), m4Step()) +
    one("m4time", t("gl.map4.time"), [1, 2, 3, 4].map((n) => [n, t("gl.map4.time." + n)]), m4Time());
}
const m4To = (w) => (w.to[1] === "world" ? "world" + m4WorldOf(w.to[0]) : w.to[1]);      // (the map a way out leads to)
const m4ActsOn = () => store("hub.gallery.m4acts") === "1";
const M4_PLAN_ICON = "M9 4 3.5 6.5v13.5L9 17.5l6 2.5 5.5-2.500V4L15 6.500zM9 4v13.500M15 6.500V20";
// the game's own drawn maps of the town a map is in (hub/maps4.py PLANS): the map's, else its place's -> their pictures' names
function m4Plans(id) {
  const of = (ids) => GL.data.maps4.plans.filter(([stem]) => ids.some((x) => x.startsWith(stem))), own = of([id]), g = m4Group(id);
  return (own.length || !g ? own : of(g.maps.map((m) => m.id))).flatMap(([stem, n]) => Array.from({ length: n }, (_, i) => `${stem}_map${i + 1}`));
}
// (over the map, one at a time, a pixel of the game a whole number of the screen's; closed by a click beside it, its button or Escape)
function m4Plan(box, btn, plans) {
  const open = box.querySelector(".m4plan");
  if (open) { open.remove(); btn.setAttribute("aria-pressed", "false"); btn.focus({ preventScroll: true }); return; }
  const el = document.createElement("div"), h = m4Four() ? 256 : 192, k = glSnap(Math.min((box.clientHeight - 150) / h, (box.clientWidth - 40) / 256)), shut = () => m4Plan(box, btn, plans);
  let at = 0;
  el.className = "m4plan"; el.tabIndex = -1; el.setAttribute("role", "group"); el.setAttribute("aria-label", t("gl.map4.plan"));
  el.innerHTML = `<img alt="${esc(t("gl.map4.plan"))}" style="width:${256 * k}px;height:${h * k}px">${plans.length < 2 ? "" : `<div>${[[-1, "carousel.prev", "M15 5l-7 7 7 7"], [1, "carousel.next", "M9 5l7 7-7 7"]].map(([d, name, icon]) =>
    `<button type="button" class="btn icon small" data-d="${d}" title="${esc(t(name))}" aria-label="${esc(t(name))}">${glIcon(icon, 16)}</button>`).join("<span></span>")}</div>`}`;
  const img = el.querySelector("img"), n = el.querySelector("div > span");
  const show = (i) => { at = (i + plans.length) % plans.length; img.src = `/gallery/${GL.key}/res.${plans[at]}.png`; if (n) n.textContent = `${at + 1} / ${plans.length}`; };
  show(0);
  el.onclick = (ev) => { const b = ev.target.closest("[data-d]"); if (b) show(at + +b.dataset.d); else if (ev.target === el) shut(); };
  el.onkeydown = (ev) => {
    const d = { ArrowLeft: -1, ArrowRight: 1 }[ev.key];
    if (ev.key !== "Escape" && !d) return;
    ev.preventDefault(); ev.stopPropagation();
    if (d) show(at + d); else shut();
  };
  box.append(el); btn.setAttribute("aria-pressed", "true"); el.focus({ preventScroll: true });
}
const M4_ACT_ICON = "M4 12a8 8 0 0 1 13.7-5.6L20 8.5M20 4v4.5h-4.5M20 12a8 8 0 0 1-13.7 5.6L4 15.5M4 20v-4.5h4.5";
// the places explored, in the order of the story, what each one holds (hub/maps4.py holds) and what a journal took of it; with nothing in it: once its map is explored
function m4Icon(g, wild = new Set(gpZones().flatMap((z) => z.maps || []))) {      // (a place's kind: the game's own letters)
  const c = g.maps[0].id[0];
  return c === "c" ? "castle" : c === "m" || c === "h" ? "town" : c === "t" || c === "z" ? "tower" : c === "d" || g.maps.some((m) => wild.has(m.id)) ? "cave" : "place";
}
function m4Sites() {
  const M = GL.data.maps4, f = glFile(), took = new Set(((f && f.save.state) || {}).taken || []), wild = new Set(gpZones().flatMap((z) => z.maps || [])), first = (g) => Math.min(...Object.values(g.story), 1e9);
  return M.groups.filter((g) => g.maps.some((m) => m4Explored(m.id))).sort((a, b) => first(a) - first(b)).map((g) => {
    const id = g.maps[0].id, all = new Map(), have = {};      // (one container for a place's states: the same flag)
    for (const m of g.maps) (M.holds[m.id] || []).forEach(([kind, flag, ...i], n) => { if (flag || m4Explored(m.id)) all.set(flag || m.id + n, [kind, flag ? took.has(flag) : m4Searched(m.id, i)]); });
    for (const [kind, got] of all.values()) { const h = (have[kind] = have[kind] || [0, 0]); h[0] += got; h[1]++; }
    return { id, name: m4Place(id), icon: m4Icon(g, wild),
      to: g.maps.find((m) => m4Explored(m.id)).id, world: (M.outside[id] || [])[0], have: glHold([have]) };
  });
}
function m4Side(id) {
  const n = m4World(id), sites = id ? m4Sites() : [], here = id && n < 0 ? (m4Group(id) || { maps: [{}] }).maps[0].id : null;
  const out = GL.data.maps4.outside[id], go = (to) => csTravel(to, out && to === "world" + out[0] ? 0x7000 | out[1] : null);      // (a world: where one leaves for it)
  glMapSide({ menus: [[t("gl.site.adventure"), glFileMenu()], [t("mg.col.place"), m4Menu(id)], ["", id && m4StoryMenu()]], sites, here, go, at: n < 0 ? sites.find((s) => s.id === here) : { name: m4Name(id), have: glHold(sites.filter((s) => s.world === n).map((s) => s.have)) } });
  const box = $("gl-side");
  box.querySelector(".glmsel").onchange = (ev) => go(ev.target.value);
  const file = box.querySelector(".glsave");
  if (file) file.onchange = () => { glSource(file.value); GL.mapId = "world0"; GL.mapLook = null; M4.view.all = true; m4Show(true); };      // (its world, whole in the sight)
  box.querySelectorAll(".m4story").forEach((b) => (b.onchange = () => {
    const kind = b.classList.contains("m4chapter") ? "chapter" : b.classList.contains("m4step") ? "step" : "time";
    store(m4Kept(kind), b.value);
    if (kind === "chapter") { store(m4Kept("step"), ""); if (!m4Allowed(GL.mapId)) { GL.mapId = m4Story().start; M4.free.map = null; } }
    m4Show(kind === "chapter");
  }));
}
function m4None(box) {
  m4Unbind(box);
  glMusic(null);
  box.innerHTML = `<p class="glmnone muted">${esc(t("gl.maps.none.play"))}</p>`;
  m4Side(null);
}
const m4Unbind = (box) => { box.onwheel = box.onmousedown = box.onpointerdown = box.onpointermove = box.onpointerup = box.onpointercancel = box.ondblclick = box.oncontextmenu = box.onkeydown = null; box.style.backgroundImage = ""; };
// the party's place: a journal's save's; Libre's where it walked (at first: before Endor)
function m4State() {
  const f = glFile(), key = f ? ["file", GL.key, f.adventure.id, f.save.time].join("|") : "free|" + GL.key;
  if (M4.key === key) return;
  M4.key = key; M4.run = null; M4.view.at = null;
  const st = f && f.save.state;
  if (f) { GL.walk.on = false; M4.me = st ? { map: st.map, x: st.x, y: st.y, z: st.z, a: st.a, back: true } : null; }
  else M4.me = M4.free || (M4.free = { map: null });
}
async function m4Show(fresh, at) {
  const box = glStage();
  if (!glFile() && !glEnded()) { m4None(box); return; }
  try { m4Gl(); await m4Worlds(); } catch (e) { m4Unbind(box); box.innerHTML = `<p class="glmnone muted">${esc(e.message)}</p>`; return; }
  if (GL.kind !== "maps" || !box.isConnected) return;
  m4State();
  const me = M4.me, can = (id) => id && m4Has(id) && m4Explored(id);
  if (!glFile() && !GL.mapId && !me.map) { GL.mapId = "world0"; M4.view.all = true; }      // (Libre, at first: the same)
  const id = [GL.mapId, me && me.map, m4Story() && m4Story().start, "world0", ...m4All().map((m) => m.id)].find(can);
  if (!id) { m4None(box); return; }
  m4ChapterFor(id);
  const want = (M4.want = {}), other = GL.mapId !== id || !M4.shown || M4.shown.id !== id;
  GL.mapId = id;
  if (!box.contains(M4.cv)) { box.innerHTML = skeleton.block(); m4Unbind(box); }
  let S = null, moment;                                       // (undefined: still asked)
  const told = m4Moment(id, at), here = () => M4.want === want && GL.kind === "maps" && box.isConnected;
  try { const p = Promise.all([m4Load(id), atMost(told, 600)]); await busy(box, p); [S, moment] = await p; } catch (e) { if (M4.want === want) { box.innerHTML = ""; toast(e.message, true); } return; }
  if (!here()) return;
  const show = (m, anew) => {
    if (S.world >= 0) m4WorldReset(S, m);
    else { if (other || !S.obj || S.moment !== m || S.of !== M4.key) m4Reset(S, m); S.of = M4.key; }
    m4Draw(S, anew, at);
  };
  show(moment === undefined ? (S.of === M4.key && !other && S.moment) || null : moment, fresh || other);
  if (moment === undefined) told.then((m) => { if (m && here()) show(m, !!glFile()); });      // (the engine still starting: the map as its files have it, meanwhile)
}
// to another map, read first: then its sound, through black; Libre's party goes there, a journal's stays where its save has it
async function m4Go(id, at, sound, light) {      // (light: already in the dark, a spell's: how many steps it takes to see again)
  if (!id || !m4Has(id) || !m4Explored(id) || M4.going) return;
  M4.going = true; GL.mapLook = null; M4.view.all = false;
  const told = m4Moment(id, at);
  await busy($("gl-grid"), Promise.all([m4Load(id), atMost(told, 600)]).catch(() => {}));
  if (GL.kind !== "maps") { M4.going = false; return; }
  const black = document.querySelector("#gl-grid .glblack"), slow = !noMotion();
  if (sound) glSound(sound);
  if (black && slow && !light) { black.hidden = false; await black.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 160, fill: "forwards" }).finished.catch(() => {}); }
  M4.run = null; M4.view.at = null;
  GL.mapId = id;
  if (!glFile()) M4.free.map = null;                          // (placed by the map: m4Draw)
  try { await m4Show(true, at); } finally {                    // (a map that cannot be drawn: never left under the black)
    const now = document.querySelector("#gl-grid .glblack");
    M4.going = false;
    if (now && slow) { now.hidden = false; now.animate([{ opacity: 1 }, { opacity: 0 }], { duration: light && !M4.skip ? light / 0.03 : 200 }).finished.then(() => (now.hidden = true), () => {}); } else if (now) now.hidden = true;
  }
}
function m4Music(S) {
  const me = M4.me, rides = S.world >= 0 && me && me.map === S.id && me.ride && m4Ride(me.ride).music, heard = S.moment && S.moment.music;
  const n = rides || heard || (S.world < 0 ? S.stage.music[m4Night() ? 1 : 0] : m4Four() ? M4_WORLD_MUSIC[m4Chapter()] || M4_WAGON_MUSIC : null);
  glMusic(n ? "BGM" + String(n).padStart(2, "0") : null);
}
// the places of a world: each one's entrance once, what it looks like
function m4Places(S) {
  if (S.spots) return S.spots;
  const out = [], f = glFile(), outer = new Map(m4All().filter((m) => m.label.part === "out").map((m) => [m.id, (GL.data.maps4.outside[m.id] || []).join()]));
  for (let p of [...S.places].sort((a, b) => (a.icon === 18) - (b.icon === 18) || a.id - b.id)) {
    const was = f && p.map && !m4Explored(p.map) && m4Seen(f).find((id) => outer.get(id) === S.world + "," + p.id);
    if (was) p = { ...p, map: was, at: null };                // (a town the story changed since it was explored: as it was)
    if (!p.map || !m4Has(p.map)) { if (p.icon !== 18 && !out.some((o) => o.x === p.x && o.y === p.y)) out.push({ ...p, map: null }); continue; }
    if (out.some((o) => Math.hypot(o.x - p.x, o.y - p.y) < 16 || (p.icon === 18 && o.map && o.map.slice(0, 2) === p.map.slice(0, 2)))) continue;
    out.push(p);
  }
  return (S.spots = out);
}
// a box's room: whole pixels of the screen, all it covers (the canvas in it as large: never stretched, which would blur it)
function m4Room(box) { const s = getComputedStyle(box), d = Math.min(2, devicePixelRatio || 1); return [s.width, s.height].map((v) => Math.max(1, Math.ceil((parseFloat(v) || 0) * d - 0.01)) / d); }
// how what faces the sight is turned: its turn, its lean
function m4Turns(cam, y, tilt) {
  const ct = Math.cos(tilt), sn = Math.sin(tilt), lean = tilt - M4_TILT, cl = Math.cos(lean), sl = Math.sin(lean);      // (the upright panels: they lean with the sight)
  cam.right = [Math.cos(y), 0, Math.sin(y)]; cam.flat = [-Math.sin(y), 0, Math.cos(y)];
  cam.ahead = [cam.flat[0] * ct, -sn, cam.flat[2] * ct]; cam.up = [cam.flat[0] * sn, ct, cam.flat[2] * sn];
  cam.up1 = [cam.flat[0] * sl, cl, cam.flat[2] * sl]; cam.ahead1 = [cam.flat[0] * cl, -sl, cam.flat[2] * cl];
}
// what draws a map: V where one looks (at, its lean), ease how close and turned, size() its room on the screen; o: its people, line() the
// party ([sheet, place], its leader first), near() who they step aside for; a world: fog, what is explored (none: all of it), lit(a place)
function m4Painter(S, V, ease, size, o) {
  const gl = M4.gl, world = S.world >= 0, batch = new Map();
  const cam = {};
  const look = () => {
    const [w, h] = size();
    if (world) { cam.k = h / M4_WVIEW * ease.zoom; return; }
    const D = M4_DIST / ease.zoom;
    m4Turns(cam, ease.yaw * M4_TWO, V.tilt);
    const eye = [0, 1, 2].map((j) => [V.at.x, V.at.y, V.at.z][j] - cam.ahead[j] * D + cam.up[j] * M4_RISE);
    const n = Math.max(0.5, D - 60), F = D + 120, p = 1 / Math.tan(M4_FOV / 2), a = w / h, dot = (u) => u[0] * eye[0] + u[1] * eye[1] + u[2] * eye[2];
    const R = cam.right, U = cam.up, A = cam.ahead, A2 = (F + n) / (n - F), B2 = 2 * F * n / (n - F);
    cam.vp = [p / a * R[0], p * U[0], -A2 * A[0], A[0], p / a * R[1], p * U[1], -A2 * A[1], A[1], p / a * R[2], p * U[2], -A2 * A[2], A[2], -p / a * dot(R), -p * dot(U), A2 * dot(A) + B2, -dot(A)];
    cam.upp = 2 * D * Math.tan(M4_FOV / 2) / h;             // (units a pixel, where one looks)
  };
  const screen = (x, y, z, v = [0, 0, 0]) => {                 // (v: from that point, on a flat picture that stands there)
    const [w, h] = size(), m = cam.vp, q = m[3] * x + m[7] * y + m[11] * z + m[15], at = (r) => m[r] * (x + v[0]) + m[4 + r] * (y + v[1]) + m[8 + r] * (z + v[2]) + m[12 + r];
    return [(at(0) / q * 0.5 + 0.5) * w, (0.5 - at(1) / q * 0.5) * h, q > 0];
  };
  const onWorld = (x, y) => { const [w, h] = size(); return [w / 2 + (x - V.at.x) * cam.k, h / 2 + (y - V.at.y) * cam.k]; };      // (a point of a world on the screen)
  const quad = (tex, pts, uv, d, o = 1) => { let b = batch.get(tex); if (!b) batch.set(tex, (b = [])); b.push([pts, uv, d, o]); };
  const cell = (s, a, frame, down = 0) => {                   // (a sheet's cell: its way seen from here, its step; so many lines lower)
    const r = ((a - (world ? 0 : ease.yaw)) % 1 + 1) % 1, row = s.rows === 8 ? (12 - Math.round(r * 8)) % 8 : s.rows === 4 ? [2, 1, 0, 3][Math.round(r * 4) % 4] : 0, iw = s.img.width, ih = s.img.height;
    if (s.line) { const i = row * s.n + frame % s.n, x = i % s.line * s.dx, y = (Math.floor(i / s.line) + down) * s.dy; return [x / iw, y / ih, (x + s.w) / iw, (y + s.h) / ih]; }      // (DQ IV's ship: one after another)
    const x = frame % s.n * s.dx, y = (row + 1) * s.dy;
    return [x / iw, (y - s.h) / ih, (x + s.w) / iw, y / ih];
  };
  const shade = (p) => {                                      // (a character's shadow)
    if (world) { const [sx, sy] = onWorld(p.x, p.y), w = 10 * cam.k, h = 4.8 * cam.k; quad(M4.shadow, [[sx - w, sy - h, 0], [sx + w, sy - h, 0], [sx + w, sy + h, 0], [sx - w, sy + h, 0]], [0, 0, 1, 1], 0); return; }
    const R = cam.right, G = cam.flat, A = cam.ahead, c = [p.x - A[0] * 0.25, p.y + 0.0625 - A[1] * 0.25, p.z - A[2] * 0.25], at = (i, j) => [c[0] + R[0] * i + G[0] * j, c[1], c[2] + R[2] * i + G[2] * j];
    quad(M4.shadow, [at(-0.347, 0.206), at(0.347, 0.206), at(0.347, -0.206), at(-0.347, -0.206)], [0, 0, 1, 1], 0, p.o);
  };
  // (a character's pixel as large as the map's where one looks, whatever its depth: always at the same scale beside it, whole at rest: glWhole)
  const sprite = (h, p, frame, big = 1) => {
    const s = m4Sheet(h), dpr = M4.cv.width / size()[0], on = (v) => Math.round(v * dpr) / dpr;
    if (!s.tex) return;
    if (world) {
      const [sx, sy] = onWorld(p.x, p.y - (p.up || 0)).map(on), k = cam.k * big;
      const w = s.w * k, hh = s.h * k, uv = cell(s, p.a, frame, p.wake), top = sy - hh;      // (its feet on its point)
      quad(s.tex, [[sx - w / 2, top, 0], [sx + w / 2, top, 0], [sx + w / 2, top + hh, 0], [sx - w / 2, top + hh, 0]], uv, 0, p.o);
      return;
    }
    const m = cam.vp, one = size()[1] / 2 / Math.tan(M4_FOV / 2) / (m[3] * p.x + m[7] * p.y + m[11] * p.z + m[15]);      // (pixels a unit, where it stands)
    const uv = cell(s, p.a, frame), z = big * (p.s || 1) * M4_PIXEL / cam.upp / one, w = s.w / 2 * z, hh = s.h * z, R = cam.right, U = cam.up;
    if (p.lying) {                                            // (lying: seen from above, turned as its bed is)
      const [turn, quarter, high] = p.lying, [ox, oz] = [[0, 0.2], [-0.1, 0], [0, -0.2], [0.1, 0]][quarter & 3], c = Math.cos(turn * Math.PI / 180), s_ = Math.sin(turn * Math.PI / 180), G = cam.flat;
      const at = (i, j) => { const mx = -i, mz = -j, dx = mx * c + mz * s_, dz = -mx * s_ + mz * c, r = dx * R[0] + dz * R[2], u = dx * G[0] + dz * G[2]; return [p.x + ox + R[0] * r + U[0] * u, p.y + high + 0.1 + U[1] * u, p.z + oz + R[2] * r + U[2] * u]; };
      quad(s.tex, [at(-w, hh / 2), at(w, hh / 2), at(w, -hh / 2), at(-w, -hh / 2)], uv, 1, p.o);
      return;
    }
    const [sx, sy] = screen(p.x, p.y, p.z), dx = (on(sx - w * one) - (sx - w * one)) / one, dy = (sy - on(sy)) / one;
    const at = (i, j) => [p.x + R[0] * (i + dx) + U[0] * (j + dy), p.y + U[1] * (j + dy), p.z + R[2] * (i + dx) + U[2] * (j + dy)];
    quad(s.tex, [at(-w, hh), at(w, hh), at(w, 0), at(-w, 0)], uv, 1, p.o);
  };
  const flush = () => {
    let n = 0;
    for (const b of batch.values()) n += b.length;
    if (!n) return;
    const data = new ArrayBuffer(n * 240), F = new Float32Array(data), B = new Uint8Array(data);
    let at_ = 0;
    const ranges = [];
    for (const [tex, list] of batch) {
      ranges.push([tex, at_, list.length * 6]);
      for (const [p, uv, d, op] of list) for (const c of [0, 1, 2, 0, 2, 3]) {
        const o = at_ * 10;
        F[o] = p[c][0]; F[o + 1] = p[c][1]; F[o + 2] = p[c][2];
        if (uv.length > 4) { F[o + 3] = uv[2 * c]; F[o + 4] = uv[2 * c + 1]; } else { F[o + 3] = c === 1 || c === 2 ? uv[2] : uv[0]; F[o + 4] = c > 1 ? uv[3] : uv[1]; }
        B.fill(255, at_ * 40 + 20, at_ * 40 + 24); B[at_ * 40 + 23] = op * 255;
        F[o + 6] = d ? (c > 1 ? 0.333 : 1.17) : 0; F[o + 9] = d ? 3 : 0;
        at_++;
      }
    }
    gl.bindVertexArray(M4.spriteVao); gl.bindBuffer(gl.ARRAY_BUFFER, M4.spriteBuf); gl.bufferData(gl.ARRAY_BUFFER, data, gl.STREAM_DRAW);
    for (const [tex, first, count] of ranges) { gl.bindTexture(gl.TEXTURE_2D, tex); gl.drawArrays(gl.TRIANGLES, first, count); }
    batch.clear();
  };
  // what shines on the ground, and the battles' models the map shows (S.moment.shows: core/map_state.py)
  const shine = (x, now) => {
    const [name, size] = M4_GLINT[GL.key], s = m4Sheet(name), f = Math.floor(now * 0.03) % 40 >> 1, g = M4_GLINTS[f], R = cam.right, U = cam.up;
    if (!s.tex || !g) return;
    const [gx, gy, gw, gh, turned] = g, w = gw * size / 2, h = gh * size / 2, u = [gx / 4, gy / 4, (gx + gw) / 4, (gy + gh) / 4], at = (i, j) => [x.x + R[0] * i + U[0] * j, x.y + 0.15 + U[1] * j, x.z + R[2] * i + U[2] * j];
    quad(s.tex, [at(-w, h), at(w, h), at(w, -h), at(-w, -h)], turned ? [u[0], u[3], u[0], u[1], u[2], u[1], u[2], u[3]] : u, 1);
  };
  const model = (m, now, flat) => {
    const s = m4Sheet("m" + String(m.m).padStart(3, "0")), all = m.all || (m.all = m.loop.reduce((n, l) => n + l[0], 0)), R = cam.right, U = cam.up, A = cam.ahead;
    if (!s.tex || !!m.flat !== flat) return;
    let f = Math.floor(now * 0.03) % all;
    const [, pieces] = m.loop.find((l) => (f -= l[0]) < 0) || m.loop[0], [x, y, z] = m.at;
    for (const [p, op] of pieces) quad(s.tex, p.map(([, , a, b, c]) => (flat ? [x + a, y + b, z + c] : [x - R[0] * a + U[0] * b - A[0] * c, y + U[1] * b - A[1] * c, z - R[2] * a + U[2] * b - A[2] * c])), p.flatMap((v) => [v[0], v[1]]), flat ? 0 : 1, op > 0.9 ? 1 : op);      // (240 of 255: the DS never mixes the pieces of one figure; seen through each other here, their edges would show)
  };
  // what is found in a container, risen out of it, then gone (S.found: {x: the container, cell: its icon, t0}): over everything
  const found = (now) => {
    const { x, cell, t0 } = S.found, F = M4_FOUND, f = (now - t0) * 0.03 - F.wait, up = F.high / F.step, [show, fade] = m4Own().fade, tex = M4.atlas.icons;
    const o = f < up + F.stay ? Math.min(31, 1 + show * f) : 31 - fade * (f - up - F.stay);
    if (o <= 0 && f > 0) S.found = null;
    if (f < 0 || o <= 0 || !tex) return;
    const y = x.y + Math.min(F.high, f * F.step), m = cam.vp, one = size()[1] / 2 / Math.tan(M4_FOV / 2) / (m[3] * x.x + m[7] * y + m[11] * x.z + m[15]), dpr = M4.cv.width / size()[0], on = (v) => Math.round(v * dpr) / dpr;
    const w = glWhole(F.size / cam.upp / 32) * 32 / one, [sx, sy] = screen(x.x, y, x.z), dx = (on(sx - w / 2 * one) - (sx - w / 2 * one)) / one, dy = (sy - on(sy)) / one, R = cam.right, U = cam.up;
    const at = (i, j) => [x.x + R[0] * (i + dx) + U[0] * (j + dy), y + U[1] * (j + dy), x.z + R[2] * (i + dx) + U[2] * (j + dy)], u = cell % 32 / 32, v = (cell >> 5) * 32 / tex.size;
    gl.disable(gl.DEPTH_TEST);
    quad(tex, [at(-w / 2, w), at(w / 2, w), at(w / 2, 0), at(-w / 2, 0)], [u, v, u + 1 / 32, v + 32 / tex.size], 0, o / 31);
    flush();
    gl.enable(gl.DEPTH_TEST);
  };
  // a map's scenery, as the game shows it from here (a wall, a roof: only its front)
  const scene = () => {
    const u = M4.prog.u;
    gl.enable(gl.DEPTH_TEST); gl.depthFunc(gl.LEQUAL); gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA); gl.frontFace(gl.CW); gl.cullFace(gl.BACK);
    gl.useProgram(M4.prog.p);
    gl.uniformMatrix4fv(u.vp, false, cam.vp); gl.uniform3fv(u.right, cam.right); gl.uniform3fv(u.up, cam.up); gl.uniform3fv(u.ahead, cam.ahead); gl.uniform3fv(u.up1, cam.up1); gl.uniform3fv(u.ahead1, cam.ahead1); gl.uniform1i(u.real, cam.real ? 1 : 0); gl.uniform1i(u.tex, 0);
  };
  const skin = (g) => S.textures[g.pam ? g.pam[2][g.pam[1] >= 1 && g.pam[1] !== S.event ? 0 : Math.min(S.palettes[g.pam[0]] ? S.palettes[g.pam[0]].k : 0, g.pam[2].length - 1)] : g.t];
  const runs = (g, all) => { for (const [i, first, count, live] of all) { gl.bindVertexArray(live ? S.vaoLive : S.vao); gl.uniformMatrix4fv(M4.prog.u.obj, false, i < 0 ? M4_ID : S.obj[i].m); gl.drawArrays(gl.TRIANGLES, first, count); if (S.wide && S.wide[i]) m4Mirrored(gl, M4.prog.u, S, i, () => gl.drawArrays(gl.TRIANGLES, first, count)); } };
  const paint = (which, tint) => {
    const u = M4.prog.u;
    gl.bindVertexArray(S.vao); gl.enable(gl.CULL_FACE); gl.enable(gl.POLYGON_OFFSET_FILL);
    S.head.groups.forEach((g, n) => {
      if ((g.blend ? (g.late ? 2 : 1) : 0) !== which || !g.runs.length) return;
      if (which) { gl.enable(gl.BLEND); gl.depthMask(g.z); gl.uniform1f(u.cut, 0.004); } else { gl.disable(gl.BLEND); gl.depthMask(true); gl.uniform1f(u.cut, 0.5); }
      gl.polygonOffset(0, -4 * n);
      gl.uniform3fv(u.tint, g.lit ? [1, 1, 1] : tint);
      gl.bindTexture(gl.TEXTURE_2D, skin(g));
      runs(g, g.runs);
    });
    gl.uniformMatrix4fv(u.obj, false, M4_ID); gl.disable(gl.CULL_FACE); gl.disable(gl.POLYGON_OFFSET_FILL); gl.uniform3f(u.tint, 1, 1, 1); gl.enable(gl.BLEND);
  };
  // what is under the pointer, lit in its own shape: a thing or someone drawn once more over itself, a way out where it is, "out": all around the map (where nothing was drawn: the farthest depth)
  const glow = (x, step) => {
    const u = M4.prog.u, bright = () => { gl.blendFunc(gl.SRC_ALPHA, gl.ONE); gl.uniform3f(u.tint, 0.3, 0.3, 0.3); gl.uniform1f(u.glow, 0.18); };
    gl.enable(gl.BLEND); gl.depthMask(false);
    if (x === "out") {
      const k = M4.sprog.u;
      gl.useProgram(M4.sprog.p); gl.bindVertexArray(M4.empty); gl.uniform3f(k.top, 1, 1, 1); gl.uniform3f(k.bottom, 1, 1, 1);
      gl.depthRange(1, 1); gl.blendColor(0, 0, 0, 0.22); gl.blendFunc(gl.CONSTANT_ALPHA, gl.ONE_MINUS_CONSTANT_ALPHA); gl.drawArrays(gl.TRIANGLES, 0, 3); gl.depthRange(0, 1); gl.useProgram(M4.prog.p);
    } else if (x.p && !x.k) { bright(); gl.uniform1f(u.cut, 0.05); sprite(x.p.h, x.p, step); flush(); } else {
      // (what it is in the picture, whole: its objects, or its pieces of the big ones; an opening, a place on the ground: what is drawn there, its light going out around)
      const own = x.i || [], bits = x.bits || [], room = !own.length && !bits.length && m4LitRoom(x);
      bright(); gl.uniform1f(u.cut, room ? 0.004 : 0.5); gl.enable(gl.CULL_FACE); gl.enable(gl.POLYGON_OFFSET_FILL);
      if (room) { gl.uniform1f(u.edge, M4_LIGHT); gl.uniform3fv(u.lo, room[0]); gl.uniform3fv(u.hi, room[1]); }
      S.head.groups.forEach((g, n) => {
        const all = room ? g.runs : [...g.parts.filter(([i, , , m]) => own.includes(i) && m4AsNow(S, i, m)).map(([i, first, count, , live]) => [i, first, count, live]), ...bits.filter(([k, i]) => k === n && m4AsNow(S, i, -1)).map(([, i, first, count]) => [i, first, count])];
        if (all.length) { gl.polygonOffset(0, -4 * n); gl.bindTexture(gl.TEXTURE_2D, skin(g)); runs(g, all); }
      });
      gl.uniform1f(u.edge, 0); gl.uniformMatrix4fv(u.obj, false, M4_ID); gl.disable(gl.CULL_FACE); gl.disable(gl.POLYGON_OFFSET_FILL);
    }
    gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA); gl.uniform3f(u.tint, 1, 1, 1); gl.uniform1f(u.glow, 0); gl.depthMask(true);
  };
  // its characters that are 3D models, with the scenery that hides what is behind it
  const solids = (now) => {
    const u = M4.prog.u;
    gl.enable(gl.CULL_FACE); gl.disable(gl.BLEND); gl.depthMask(true); gl.uniform1f(u.cut, 0.05);
    for (const [h, x, y, z, turn] of (S.moment && S.moment.solids) || []) {
      const s = m4Solid(h), f = Math.floor(now * 0.03) % s.frames, c = Math.cos(turn * M4_TWO / 360), n = Math.sin(turn * M4_TWO / 360);
      if (!s.parts) continue;
      gl.bindVertexArray(s.vao);
      if (s.at !== f) {
        s.at = f;
        const o = f * s.points * 4;
        s.corners.forEach((p, i) => { for (let k = 0; k < 3; k++) s.data[i * 10 + k] = s.poses[o + p * 4 + k]; s.data[i * 10 + 5] = s.poses[o + p * 4 + 3]; });
        gl.bindBuffer(gl.ARRAY_BUFFER, s.buf); gl.bufferData(gl.ARRAY_BUFFER, s.data, gl.DYNAMIC_DRAW);
      }
      gl.uniformMatrix4fv(u.obj, false, [c, 0, -n, 0, 0, 1, 0, 0, n, 0, c, 0, x, y, z, 1]);
      for (const [tex, first, count] of s.parts) { gl.bindTexture(gl.TEXTURE_2D, tex); gl.drawArrays(gl.TRIANGLES, first, count); }
    }
    gl.uniformMatrix4fv(u.obj, false, M4_ID); gl.disable(gl.CULL_FACE); gl.enable(gl.BLEND);
  };
  // where the map shows: its scenery alone, drawn w x h, on n x m of its points from a corner (at most M4_SHOWS each way) -> their colours, nothing: an alpha of 0
  const shows = (n, m, x, y, w, h) => {
    const got = new Uint8Array(4 * n * m);
    if (S.dirty) m4Runs(S);
    if (!M4.point) {
      M4.point = gl.createFramebuffer();
      gl.bindFramebuffer(gl.FRAMEBUFFER, M4.point);
      gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, m4Texture(gl, () => gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, M4_SHOWS, M4_SHOWS, 0, gl.RGBA, gl.UNSIGNED_BYTE, null)), 0);
    }
    gl.bindFramebuffer(gl.FRAMEBUFFER, M4.point); gl.viewport(-x, -y, w, h); gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT);
    scene();
    for (const which of [0, 1, 2]) paint(which, [1, 1, 1]);
    gl.readPixels(0, 0, n, m, gl.RGBA, gl.UNSIGNED_BYTE, got);
    gl.bindFramebuffer(gl.FRAMEBUFFER, null);
    return got;
  };
  // whether nothing of it shows at a point (from the middle)
  const nothing = ([x, y]) => { const [w, h] = size(), cw = M4.cv.width, chh = M4.cv.height; return !shows(1, 1, Math.floor((x / w + 0.5) * cw), Math.floor((0.5 - y / h) * chh), cw, chh)[3]; };
  const draw = (now, dt) => {
    const dpr = Math.min(2, window.devicePixelRatio || 1), [w, h] = size(), cw = Math.max(1, Math.round(w * dpr)), chh = Math.max(1, Math.round(h * dpr));
    if (M4.cv.width !== cw || M4.cv.height !== chh || !M4.cv.style.width) Object.assign(M4.cv, { width: cw, height: chh }), Object.assign(M4.cv.style, { width: w + "px", height: h + "px" });
    gl.viewport(0, 0, cw, chh);
    const step = [0, 1, 2, 1][Math.floor(now / 200) % 4], u = M4.prog.u, tint = (S.moment && S.moment.tint) || [1, 1, 1];
    if (world) {
      const q = M4.wprog.u, places = [...S.places].sort((a, b) => a.y - b.y);
      const land = (fog, lens, lit) => {                      // (its tiles, then its places)
        gl.disable(gl.DEPTH_TEST); gl.disable(gl.BLEND);
        gl.useProgram(M4.wprog.p); gl.bindVertexArray(M4.empty);
        [[S.tiles, q.tiles], [S.kinds, q.kinds], [M4.atlas[S.w.atlas], q.atlas], [S.under || S.tiles, q.under]].forEach(([tex, at_], i) => { gl.activeTexture(gl.TEXTURE0 + i); gl.bindTexture(gl.TEXTURE_2D, tex); gl.uniform1i(at_, i); });
        gl.activeTexture(gl.TEXTURE0);
        gl.uniform2f(q.view, cw, chh); gl.uniform2f(q.mid, V.at.x, V.at.y); gl.uniform2f(q.size, S.w.w, S.w.h); gl.uniform1f(q.scale, cam.k * dpr);
        gl.uniform3iv(q["moves[0]"], [0, 1].flatMap((i) => { const [first, many, all, steps] = S.w.moves[i] || [0, 0, 1, 1]; return [first, first + many, Math.floor(now * .03 / steps) % all * many]; }));
        gl.uniform4iv(q.sea, S.sea); gl.uniform1i(q.deep, !S.under ? 0 : S.w.under.holes ? 2 : S.w.under.over ? 3 : 1); gl.uniform1i(q.veiled, fog ? 1 : 0);
        if (S.w.under && S.w.under.holes) gl.uniform4fv(q["holes[0]"], S.w.under.holes.flatMap(([x, y]) => [x, y, (x - 128 & ~15) + (V.at.x - x) / 4, (y - 96 & ~15) + 80.5 + (V.at.y - y) / 4])); gl.uniform3fv(q.tint, tint); gl.uniform3fv(q.veil, o.veil || [0, 0, 0]);
        gl.uniform3fv(q.lens, lens ? [lens[0] * dpr, chh - lens[1] * dpr, GL_LENS * dpr] : [0, 0, 0]);
        gl.drawArrays(gl.TRIANGLES, 0, 3);
        gl.useProgram(M4.prog.p); gl.enable(gl.BLEND); gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA); gl.disable(gl.CULL_FACE);
        gl.uniformMatrix4fv(u.vp, false, [2 / w, 0, 0, 0, 0, -2 / h, 0, 0, 0, 0, 1, 0, -1, 1, 0, 1]); gl.uniformMatrix4fv(u.obj, false, M4_ID); gl.uniform1f(u.cut, 0.05); gl.uniform1i(u.tex, 0); gl.uniform3fv(u.tint, tint);
        const icons = (all) => {
          for (const [icon, x, y, big, op] of all.flatMap((p) => m4Drawn(p, now))) {
            const r = S.w.icons[icon], tex = M4.atlas[S.w.symbols], side = tex.size;
            if (!r) continue;
            const [sx, sy] = onWorld(x, y), y0 = side - r[1], x1 = sx + r[2] * cam.k * big, y1 = sy + r[3] * cam.k * big;
            quad(tex, [[sx, sy, 0], [x1, sy, 0], [x1, y1, 0], [sx, y1, 0]], [r[0] / side, y0 / side, (r[0] + r[2]) / side, (y0 + r[3]) / side], 0, op);
          }
          flush();
        };
        icons(places.filter(lit));
        const hot = o.hot && o.hot();                         // (the one under the pointer: lit, in its own shape)
        if (hot) { gl.blendFunc(gl.SRC_ALPHA, gl.ONE); gl.uniform3f(u.tint, 0.6, 0.6, 0.6); icons([hot]); gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA); gl.uniform3fv(u.tint, tint); }
      };
      if (M4.lens) land(false, null, () => true);             // (the magnifier: the whole of it first, then what is explored around the glass)
      land(o.fog, M4.lens, o.lit);
      gl.uniform3f(u.tint, 1, 1, 1); gl.uniform1f(u.cut, 0);
      // (on the ground, then what waits, then who walks or rides; what one rides at its own pace: 100 ms a picture, a wake 200, a cloud 1000)
      const waits = m4Parked(S).filter(([, p]) => !o.fog || o.fog[(p.y >> 4) * S.w.w + (p.x >> 4)]), line = o.line(), low = ([, p]) => (p.flat ? 0 : p.under ? 2 : 3), big = m4Me(S) && m4Ride(m4Me(S)), one = cam.k * dpr, more = big && big.big ? Math.round(one * big.big) / one - 1 : 0;
      const all = [...line.map((x) => [low(x), ...x]), ...waits.map((x) => [1, ...x, true])].sort((a, b) => a[0] - b[0] || (a[0] === 3 ? a[2].y - b[2].y : 0));
      const beat = (h, waits_) => (waits_ ? (m4Four() ? { 193: 4, 183: 1 }[h] : 0) : m4Four() && h === 193 ? Math.floor(now / 100) : h === 303 ? Math.floor(now / 200) : h === (big && big.mist) ? Math.floor(now / 1000) % 2 : step);
      for (const [, h, p] of all) if (!p.flat && !p.wake && (m4Ride(h) ? m4Ride(h).up && !m4Ride(h).shade : !p.up)) shade(p);      // (the balloon's own shadow: a character's)
      flush(); gl.uniform1f(u.cut, 0.05);
      for (const [, h, p, still] of all) { sprite(h, p, beat(h, still), p.grown !== undefined && M4.me.large || 1 + more * (p.grown || 0)); flush(); }
      return;
    }
    if (S.dirty) m4Runs(S);
    m4Beat(S, dt);
    const sky = S.moment && S.moment.top ? [S.moment.top, S.moment.bottom] : [S.head.background || [0, 0, 0], S.head.background || [0, 0, 0]], k = M4.sprog.u;
    gl.disable(gl.DEPTH_TEST); gl.disable(gl.BLEND); gl.disable(gl.CULL_FACE); gl.depthMask(true); gl.clear(gl.DEPTH_BUFFER_BIT);
    gl.useProgram(M4.sprog.p); gl.bindVertexArray(M4.empty); gl.uniform3fv(k.top, sky[0]); gl.uniform3fv(k.bottom, sky[1]); gl.uniform1f(k.high, chh); gl.drawArrays(gl.TRIANGLES, 0, 3);
    scene();
    paint(0, tint); solids(now); paint(1, tint);
    const l = o.line(), shows = (S.moment && S.moment.shows) || [];
    gl.depthMask(false); gl.uniform1f(u.cut, 0);
    for (const m of shows) model(m, now, true);
    flush();
    const near = o.near();
    for (const p of o.people) { m4Stroll(S, p, dt, near); if (p.shadow && !p.lying) shade(p); }
    for (const [, p] of l) shade(p);
    flush();
    gl.depthMask(true); gl.uniform1f(u.cut, 0.05);
    for (const p of o.people) sprite(p.h, p, step);
    for (const [hh, p] of l) sprite(hh, p, step);
    flush();
    gl.depthMask(false);
    for (const m of shows) model(m, now, false);
    for (const x of o.lies ? o.lies() : []) shine(x, now);
    flush();
    paint(2, tint);
    if (S.found) { gl.uniform3f(u.tint, 1, 1, 1); gl.uniform1f(u.cut, 0.004); found(now); }
    gl.depthMask(true);
    const hot = o.hot && o.hot();
    if (hot) glow(hot, step);
  };
  M4.again = () => draw(performance.now(), 0);               // (what it shows drawn once more: a copy of the page, app.js holdSnap)
  return { cam, look, screen, onWorld, draw, nothing, shows };
}
// a place of a map alone, as the game shows it, with who is there at a chapter (a minigame's sheet: minigames.js; a shop: shops.js): what draws it at `zoom` in a room (size())
const m4Whole = (px, high) => glWhole(px) / (high / (2 * M4_DIST * Math.tan(M4_FOV / 2) / M4_PIXEL));      // (the zoom at which a pixel of the game is about px of the page's, whole ones of the screen's)
function m4Spot(S, chapter, who, zoom, size, moment = null) {
  m4Reset(S, moment); S.of = M4.shown = null;                   // (the Maps tab draws its own again)
  const far = (p) => Math.hypot(p.x - who.x, p.z - who.z), all = (S.stage.people[chapter] || []).filter((p) => (who.all || far(p) < 9) && (far(p) < 0.1 || (far(p) > (who.cast ? 3 : 0.8) && !p.when.length))).concat((who.cast || []).map(([h, x, y, z, d]) => ({ h, x, y, z, d })));
  const keeper = !who.cast && all.find((p) => far(p) < 0.1), way = keeper ? keeper.d / 4 * M4_TWO : 0;      // (its middle between who is there and what they look at: a counter)
  const people = all.map((p) => { const y = S.floor(p.x, p.z, p.y + 0.2); return m4One({ h: p.h, x: p.x, y: y === null ? p.y : y, z: p.z, a: p.d / 4 }, null); });
  const V = { at: { x: who.x + Math.sin(way) / 2, y: who.y + 0.5, z: who.z - Math.cos(way) / 2 }, tilt: M4_TILT };
  return { map: S, V, people, ...m4Painter(S, V, { zoom, yaw: 0 }, size, { people, line: () => [], near: () => null }) };
}
// the sight slid along (and up and down) so as to be full of the place, or in its middle, who it is about never far from the middle
function m4Slide(P, [wide, high], up) {
  const W = M4_SHOWS, H = Math.max(8, Math.min(M4_SHOWS, Math.round(W * high / wide)));
  P.look();
  for (const [k, n, across, half, lean] of [["x", W, H, wide / 2, 1], ...(up ? [["z", H, W, high / 2, -Math.sin(M4_TILT)]] : [])]) {      // (down the picture: z less)
    const from = P.V.at[k], unit = P.cam.upp / lean, px = 2 * half / n;
    let slid = 0;
    for (let i = 0; i < 4; i++) {
      const on = P.shows(W, H, 0, 0, W, H), full = (a) => { for (let b = Math.floor(across * 0.3); b < across * 0.7; b++) if (on[4 * (k === "x" ? b * W + a : (H - 1 - a) * W + b) + 3]) return true; return false; };
      let l = 0, r = 0;                                       // (how much of the picture is empty on each side of the place)
      while (l < n && !full(l)) l++;
      while (r < n - l && !full(n - 1 - r)) r++;
      const by = i || (l && r) ? (l - r) / 2 : l || -r;
      if (l === n || Math.abs(by) < 1) break;
      slid = Math.max(-half * 0.6, Math.min(half * 0.6, slid + by * px));
      P.V.at[k] = from + slid * unit; P.look();
    }
  }
}
async function m4Scene(box, id, chapter, who, board) {
  const want = (M4.want = {}), run = (M4.run = {}), here = () => M4.want === want && box.isConnected;
  glMusic(null);                                              // (the maps' own, left)
  let S;
  try { m4Gl(); await m4Worlds(); S = await m4Load(id); } catch (e) { return; }      // (its sheet without its picture)
  const moment = board && here() ? await m4Told({ map: id, at: null, step: m4Step(), time: 2 }).catch(() => null) : null;      // (a T'n'T board: its squares, as the game's engine lays them)
  if (!here()) return;
  const squares = (((moment || {}).shows || []).find((x) => x.m === 8100) || { loop: [[0, []]] }).loop[0][1].map(([p]) => [0, 2].map((j) => p.reduce((n, v) => n + v[2 + j], 0) / 4)), mid = (j) => squares.reduce((n, p) => n + p[j], 0) / squares.length;
  const P = m4Spot(S, chapter, squares.length ? { x: mid(0), y: 0, z: mid(1), all: true } : who, m4Whole(1.6, m4Room(box)[1]), () => m4Room(box), moment);      // (who it is about in the middle, whatever is around)
  m4Play(box, P, run);
}
// a place drawn on M4.cv in a box, until something else is (M4.run)
function m4Play(box, P, run) {
  const still = noMotion();
  let last = performance.now();
  box.prepend(M4.cv);
  const tick = (now) => {
    if (M4.run !== run || !M4.cv.isConnected) return;
    P.look(); P.draw(still ? 0 : now, still ? 0 : Math.min(0.1, (now - last) / 1000));
    last = now;
    requestAnimationFrame(tick);
  };
  tick(last);
}
// the same in a canvas of its own, a page showing many of them (its shops), a pixel of the game two of the page's or so: each one in sight drawn in its turn on M4.cv, as much
// as a frame allows, until it leaves (m4Rest); who: where it is looked at from, or what finds it, with the chapter, once the place is there
async function m4Live(box, id, chapter, who, zoom = 2) {
  const size = () => m4Room(box), here = () => box.isConnected && !M4.cv.isConnected, mine = {};
  M4.live.set(box, mine);
  try {
    m4Gl();
    const S = await m4Load(id), [ch, at] = typeof who === "function" ? who(S) : [chapter, who], P = m4Spot(S, ch, at, m4Whole(zoom, size()[1]), size);
    Object.assign(mine, { S, P });
    await Promise.all(P.people.map((p) => m4Sheet(p.h).ready));
    if (typeof who === "function" && here()) m4Slide(P, size(), true);
  } catch (e) { M4.live.delete(box); return; }                // (the shop without its picture)
  if (!here() || M4.live.get(box) !== mine) return;
  mine.cv = document.createElement("canvas"); mine.last = 0;
  m4Turn(mine, performance.now());
  box.replaceChildren(mine.cv);
  if (M4.living || noMotion()) return;
  const tick = (now) => {
    for (const [b] of M4.live) if (!b.isConnected) M4.live.delete(b);
    M4.living = !!M4.live.size && !M4.cv.isConnected;
    if (!M4.living) return;
    const from = performance.now();
    for (const c of [...M4.live.values()].filter((x) => x.cv).sort((x, y) => x.last - y.last)) if (now - c.last > 30 && performance.now() - from < 6) m4Turn(c, now);
    requestAnimationFrame(tick);
  };
  M4.living = true;
  requestAnimationFrame(tick);
}
const m4Rest = (box) => M4.live.delete(box);
function m4Turn(c, now) {
  const { S, P, cv } = c, dt = c.last ? Math.min(0.2, (now - c.last) / 1000) : 0;
  if (!S.obj || S.dirty === undefined) return;
  S.beat -= Math.min(dt, Math.max(0, ((S.lived || 0) - c.last) / 1000));      // (a map several of them share moves once)
  c.last = S.lived = now;
  P.look(); P.draw(now, dt);
  if (cv.width !== M4.cv.width || cv.height !== M4.cv.height) { cv.width = M4.cv.width; cv.height = M4.cv.height; cv.style.cssText = M4.cv.style.cssText; }
  cv.getContext("2d").drawImage(M4.cv, 0, 0);
}
// A battle's scenery, seen as in the game (GL.data.battle.camera: its screen's w x h pixels) at k pixels of the page one of the game's, on w x h of the page's, the point where the monsters stand (feet)
// at `at` -> {show(box), shown, look: seen from another camera of the game's, the one at rest without one, row: how high a point of it shows then}, or null (no 3D here, or another one asked meanwhile)
async function m4Battle(id, k, at, w, h) {
  const want = (M4.want = {}), B = GL.data.battle;
  if (GL.kind !== "monsters") glMusic(null);                  // (the maps' own, left)
  let S;
  try { S = await m4Load(id); } catch (e) { return null; }
  if (M4.want !== want) return null;
  const kx = B.w * k / w, ky = B.h * k / h, dx = 2 * (at[0] - B.feet[0] * k) / w + kx - 1, dy = 1 - ky - 2 * (at[1] - B.feet[1] * k) / h;
  const seen = (m) => m.map((v, i) => (i % 4 === 0 ? v * kx + m[i + 3] * dx : i % 4 === 1 ? v * ky + m[i + 2] * dy : v));
  const still = m4Still(S, seen(B.camera), () => [w, h]), look = still.look;
  const row = ([x, y, z], m) => { const v = seen(m || B.camera), at_ = (r) => v[r] * x + v[4 + r] * y + v[8 + r] * z + v[12 + r]; return (0.5 - at_(1) / at_(3) / 2) * h; };
  return Object.assign(still, { look: (m) => look(seen(m || B.camera)), row });
}
// a map alone, seen from a camera of the game's (vp: its matrix, column by column), its colours those of `moment` (people: who is there, none in a battle's) -> {show(box): in this box from now on, shown: whether it still is, look: from another camera}
function m4Still(S, vp, size, moment = null, people = []) {
  m4Reset(S, moment); S.of = M4.shown = null;                   // (the Maps tab draws its own again)
  const P = m4Painter(S, { at: { x: 0, y: 0, z: 0 }, tilt: 0 }, { zoom: 1, yaw: 0 }, size, { people, line: () => [], near: () => null }), c = P.cam;
  c.vp = vp;
  c.right = [1, 0, 0]; c.up = c.up1 = [0, 1, 0]; c.ahead = c.ahead1 = c.flat = [0, 0, 1]; c.upp = 1; c.real = true;
  const moves = S.head.palettes.length || S.colours.some(Boolean) || S.obj.some((o) => o.motion || o.seq), run = {};
  return {
    show(box) {
      let last = performance.now();
      M4.run = run; box.prepend(M4.cv);
      const tick = (now) => {
        if (M4.run !== run || !M4.cv.isConnected) return;
        if (now - last > 30 || now === last) { P.draw(now, Math.min(0.1, (now - last) / 1000)); last = now; }      // (at the game's own pace)
        if (moves) requestAnimationFrame(tick);
      };
      tick(last);
    },
    shown: () => M4.run === run && M4.cv.isConnected,
    look(m, far) {                                            // (far: how far what it looks at is, a town's: what faces it turned with it)
      if (M4.run !== run) return;
      c.vp = m;
      if (far) { c.real = false; c.upp = 2 * far / Math.hypot(m[1], m[5], m[9]) / size()[1]; m4Turns(c, Math.atan2(-m[3], m[11]), Math.asin(-m[7])); }
      P.draw(performance.now(), 0);
    } };
}
function m4Draw(S, fresh, at) {
  const box = glStage(), gl = M4.gl, f = glFile(), W = GL.walk, V = M4.view, world = S.world >= 0;
  M4.shown = S;
  // the party's place on this map
  let me = M4.me;
  if (!f && me.map !== S.id) {
    const start = m4Story().start.slice(0, 2), led = S.moment && S.moment.me, y = led && !world ? S.floor(led[0], led[2], led[1] + 0.3) : null;      // (where the game's engine puts the party)
    const p = world ? (() => { const s = S.places.find((x) => at != null && x.id === (at & 0xFFF)) || S.places.find((x) => x.map && x.map.startsWith(start)) || m4Places(S)[0]; return led && at != null ? { x: led[0], y: led[1], z: 0, a: led[3] } : m4Below(S, s); })()
      : y !== null ? { x: led[0], y, z: led[2], a: led[3] } : m4Arrival(S, at);
    if (me.ride) m4Moor(me.map, me);
    Object.assign(me, p, { map: S.id, trail: null, sides: null, ride: 0, go: null, armed: false, since: performance.now() });
  }
  const here = !!me && me.map === S.id, party = here ? m4Party(S) : [], deep = m4Deep(S);
  if (here && f && S.moment && S.moment.me && me.led !== S.moment) { const [x, y, z, way] = S.moment.me; Object.assign(me, world ? { x, y } : { x, y, z }, { a: way, led: S.moment, trail: null, sides: null }); }      // (the game's own: a scene as it starts)
  if (here && f && !world) { const y = S.floor(me.x, me.z, me.y + 0.3); if (y !== null) me.y = y; }
  if (here && world && S.moment && !S.moment.me && me.rode !== S.moment) {      // (what it rides then: the engine shows it alone)
    const on = S.moment.people.filter((p) => m4Ride(p.h) && (f || m4Ride(p.h).from)).map((p) => [Math.hypot(p.x - me.x, p.y - me.y), p]).sort((a, b) => a[0] - b[0])[0];
    if (on && (!f || on[0] < 80)) Object.assign(me, { ride: on[1].h, x: on[1].x, y: on[1].y + (m4Ride(on[1].h).from ? m4Ride(on[1].h).up : 0), a: on[1].a, trail: null });
    me.rode = S.moment;
  }
  if (fresh || !V.at) Object.assign(V, { at: null, yaw: 0, tilt: M4_TILT });      // (another map: where one arrives)
  const from = world && at != null && S.w.places.find((p) => p.id === (at & 0xFFF));      // (the place one comes from: in the middle)
  const start = GL.mapLook ? GL.mapLook : from ? { x: from.x, y: from.y - from.h / 2 } : here && (!f || at == null) ? me : world ? { x: S.w.w * 8, y: S.w.h * 8 } : m4Arrival(S, at);      // (mapLook: a shop's keeper, asked from its tab)
  if (!V.at) V.at = world ? { x: start.x, y: start.y } : { x: start.x, y: start.y, z: start.z };
  const people = world ? [] : m4People(S).filter((p) => GL.data.maps4.sheets.includes(p.h)), acts = world ? [] : (S.acts = f ? [] : m4Acts(S));
  const fog = world && f && !m4Won(f) ? m4SeenTiles(S.world) : null;
  if (world) {                                                // (its kinds, with what was explored)
    const k = Uint8Array.from(S.w.kinds, (v, i) => v | (!fog || fog[i] ? 128 : 0));
    gl.bindTexture(gl.TEXTURE_2D, S.kinds); gl.pixelStorei(gl.UNPACK_ALIGNMENT, 1);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.R8UI, S.w.w, S.w.h, 0, gl.RED_INTEGER, gl.UNSIGNED_BYTE, k);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.NEAREST); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.NEAREST);
  }
  const lit = (p) => !fog || fog[((p.y - 4) >> 4) * S.w.w + (p.x >> 4)];
  const hots = world ? m4Places(S).filter((p) => m4Open(p.map) && lit(p)) : S.ways.filter((w) => m4Open(m4To(w)));
  const things = world ? [] : [...S.stage.things.filter((x) => x.kind !== "door" && (x.kind !== "ground" || !S.moment || m4Taken(S, x) || S.moment.glints.some(([a, , c]) => Math.hypot(a - x.x, c - x.z) < 0.6))), ...people.map((p) => ({ kind: "svc", p }))];
  const twice = (h, i) => hots.some((o, j) => j < i && Math.abs(o.x - h.x) < 160 && Math.abs(o.y - h.y) < 16 && m4Place(o.map) === m4Place(h.map));      // (both ends of a passage: its name once)
  const tool = (cls, icon, name, more = "") => `<button type="button" class="btn icon ghost ${cls}"${more} title="${esc(t(name))}" aria-label="${esc(t(name))}">${glIcon(icon, 18)}</button>`;
  const plans = world ? [] : m4Plans(S.id);
  const tools = [world ? "" : tool("m4turn", "M4 4v6h6M4.5 10A8.5 8.5 0 1 1 4 15", "gl.map4.turn", ' data-d="-1"') + tool("m4turn", "M20 4v6h-6M19.5 10A8.5 8.5 0 1 0 20 15", "gl.map4.turn", ' data-d="1"'), plans.length ? tool("m4planb", M4_PLAN_ICON, "gl.map4.plan", ' aria-pressed="false"') : "", glRevealButton(), acts.length ? tool("m4acts", M4_ACT_ICON, "gl.map4.acts", ` aria-pressed="${m4ActsOn()}"`) : "",
    !f && m4Folk(S).size > 1 ? tool("m4who", M4_WHO_ICON, "gl.map4.who") : "", world && here && !f && !deep && m4Rides(S).length ? tool("m4rides", M4_RIDE_ICON, "gl.ride") : "", glWalkButton()];
  box.innerHTML = `<div class="glmlabels m4labels">${hots.map((h, i) => {
      const name = world ? m4PlaceOn(h.map, S.world) : m4Name(m4To(h));
      return world ? `<button type="button" class="glhot m4place${m4Named(h.map) && !twice(h, i) ? "" : " dim"}" data-i="${i}" aria-label="${esc(name)}"><span class="m4tag">${esc(name)}</span></button>` : `<button type="button" class="glhot m4exit" data-i="${i}" title="${esc(name)}" aria-label="${esc(name)}"></button>`;
    }).join("")}${things.map((x, i) => `<button type="button" class="glchest m4thing" data-i="${i}" aria-label="${esc(x.p ? x.p.svc.map(glSvcTitle).join(", ") || t("form.who") : t("gl.block.chest"))}"><span class="glrv" aria-hidden="true"></span></button>`).join("")}${acts.map((x, i) => `<button type="button" class="m4act" data-i="${i}" title="${esc(t("gl.map4.act"))}" aria-label="${esc(t("gl.map4.act"))}" hidden>${glIcon(M4_ACT_ICON, 12)}</button>`).join("")}<div class="win w-dq glpop m4pop" style="--gwin:url(/gallery/${GL.key}/window.png)" hidden></div></div><div class="glblack" hidden></div>
    ${glMapBar(!!fog, tools.join(""))}${glMapKey(!f ? [] : fog ? ["veil"] : S.stage && S.stage.things.some((x) => x.kind !== "door") ? ["left", "taken"] : [])}`;
  box.prepend(M4.cv);
  glGameFont();
  m4Side(S.id);
  m4Music(S);
  [...Object.values(M4_SOUND), ...(world ? [] : Object.values(S.stage.sounds).map(m4Noise))].forEach(glFetchSound);
  m4Icons();
  if (!world) m4Ahead(hots.map(m4To)); else if (at != null || here) m4Ahead(hots.map((p) => [Math.hypot(p.x - start.x, p.y - start.y), p.map]).sort((a, b) => a[0] - b[0]).slice(0, 3).map((x) => x[1]));
  const spots = [...box.querySelectorAll(world ? ".m4place" : ".m4exit")], chestEls = [...box.querySelectorAll(".m4thing")], actEls = [...box.querySelectorAll(".m4act")], pop = box.querySelector(".glpop");
  const zv = box.querySelector(".glzv");
  // what is lit under the pointer, or by the keyboard (m4Painter glow): a way out to a world is the whole outside
  let hot = null;
  const lights = (els, of) => els.forEach((b, i) => { const on = () => (hot = of(i)), off = () => { if (hot === of(i)) hot = null; }; b.onpointerenter = on; b.onpointerleave = off; b.onfocus = () => b.matches(":focus-visible") && on(); b.onblur = off; });
  // (the edges one leaves a map by: nothing beyond them, a few steps further; it is that outside alone, which no one walks on, that is lit and answers, going where the nearest one leads, as in Dragon
  // Warrior's maps; stairs are their own way out, and a door into a place of this one)
  const edge = (h) => {
    if (h.edge !== undefined) return h.edge;
    const at = [0, 1, 2].map((k) => h.p.map((p) => p[k])), mid = at.map((v) => v.reduce((a, b) => a + b, 0) / v.length), wide = at.map((v) => (Math.max(...v) - Math.min(...v)) / 2);
    const g = m4Group(m4To(h)), within = g && g === m4Group(S.id) && g.maps.find((x) => x.id === m4To(h)).label.part !== "out";
    return (h.edge = !h.flat && !within && (m4World(m4To(h)) >= 0 || [[1, 0], [-1, 0], [0, 1], [0, -1]].some(([x, z]) => { const p = [mid[0] + x * (wide[0] + 3), mid[1], mid[2] + z * (wide[2] + 3)], [sx, sy, front] = screen(...p), [w, hh] = size(); return front && nothing([sx - w / 2, sy - hh / 2]); })));
  };
  if (!world) box.addEventListener("pointermove", () => spots.forEach((b, i) => b.classList.toggle("edge", edge(hots[i]))), { once: true, capture: true });
  lights(spots, (i) => (!world && edge(hots[i]) ? "out" : hots[i])); lights(chestEls, (i) => things[i]);
  let wide = m4Room(box);
  const size = () => wide;                                    // (read once a picture: each reading has the page laid out again)
  // --- the sight ---
  const one = () => size()[1] / (world ? M4_WVIEW : 2 * M4_DIST * Math.tan(M4_FOV / 2) / M4_PIXEL);      // (pixels of the page one of the game's takes at a zoom of 1: glWhole)
  // 100 %: the game's own picture whole in the sight, its long side across, its short side up (as in the ports: portrait_base_height); V.asked: how near it is seen, 1: 100 %, the same from a map to another
  const whole = () => { const [w, h] = size(), a = w / h; return glWhole(a >= 16 / 9 ? 1 : a >= 1 ? a * 9 / 16 : Math.min(9 / 16, a), one()); };
  const zMin = () => (world ? Math.min(0.25, M4_WVIEW / (S.w.h * 16)) : 0.2), kept = (z) => Math.max(zMin(), Math.min(4 * whole(), z));
  const zoomed = () => glWhole(kept((V.asked || 1) * whole()), one());
  if (V.all && world) V.at = { x: S.w.w * 8, y: S.w.h * 8 };
  V.zoom = V.all && world ? zMin() : zoomed();
  const ease = { zoom: V.zoom, yaw: V.yaw };                   // (what is shown goes to what is asked)
  const { cam, look, screen, onWorld, draw, nothing } = m4Painter(S, V, ease, size, { people, line: () => line(), lies: () => things.filter((x) => x.kind === "ground" && !m4Taken(S, x)), near: () => (here ? me : null), hot: () => hot, fog, lit, veil: fog && m4Rgb(glVeil()) });
  const clamp = () => {
    if (world) {
      const W_ = S.w.w * 16, H_ = S.w.h * 16;
      V.at.x = Math.max(0, Math.min(W_, V.at.x)); V.at.y = Math.max(0, Math.min(H_, V.at.y));
      return;
    }
    const [lo, hi] = S.head.box;
    V.at.x = Math.max(lo[0], Math.min(hi[0], V.at.x)); V.at.z = Math.max(lo[2], Math.min(hi[2], V.at.z));
  };
  clamp();
  let hold = null;                                            // (the point the zoom keeps in place: the pointer's, from the middle)
  let resting = 0, began = 0;                                 // (the zoom left alone: pixel perfect)
  const zoomTo = (z, p) => { V.all = false; if (me) me.wide = false; if (!resting) began = V.zoom; V.zoom = kept(z); hold = p || null; V.asked = V.zoom / whole(); clearTimeout(resting); resting = setTimeout(() => { resting = 0; if (M4.run === run) { V.zoom = kept(glSettled(V.zoom, began, one())); V.asked = V.zoom / whole(); } }, 180); };
  const shift = (dx, dy) => {
    V.to = null;
    if (world) { V.at.x -= dx / cam.k; V.at.y -= dy / cam.k; } else {
      const u = cam.upp, s = Math.max(0.3, Math.sin(V.tilt));
      V.at.x += -cam.right[0] * dx * u + cam.flat[0] * dy * u / s; V.at.z += -cam.right[2] * dx * u + cam.flat[2] * dy * u / s;
    }
    clamp();
  };
  const pan = (dx, dy) => { M4.follow = false; shift(dx, dy); };
  const home = () => { V.all = false; V.asked = 1; V.zoom = whole(); hold = null; V.yaw = Math.round(V.yaw); V.tilt = M4_TILT; if (here) M4.follow = true; else V.to = { ...home.at }; };
  home.at = { x: start.x, y: start.y, z: start.z };
  // the sight on the party: joined smoothly, then exactly on it (a step's height smoothly)
  let far = null;
  const follow = (calm) => {
    if (!here || !M4.follow) { far = null; return; }
    const axes = world ? ["x", "y"] : ["x", "y", "z"];
    far = axes.map((k, i) => (far && (world || k !== "y") ? far[i] : V.at[k] - me[k]) * (1 - calm));
    axes.forEach((k, i) => (V.at[k] = me[k] + far[i]));
  };
  M4.follow = here && W.on && !from && !GL.mapLook;
  box.querySelectorAll("[data-z]").forEach((b) => (b.onclick = () => zoomTo(glZoomStep(V.zoom, +b.dataset.z, one()))));
  zv.onclick = () => zoomTo(whole());
  box.querySelector(".mphome").onclick = home;
  // the whole map in the sight, in its middle: a world by its size, a map in 3D by what its corners take on the screen
  box.querySelector(".mpwhole").onclick = () => {
    const [w, h] = size(), now = ease.zoom, was = V.at;
    M4.follow = false; hold = null; clearTimeout(resting); resting = 0;
    if (world) { V.at = { x: S.w.w * 8, y: S.w.h * 8 }; V.zoom = Math.min(w / S.w.w, h / S.w.h) / 16 / (h / M4_WVIEW); } else {
      const [lo, hi] = S.head.box, corners = [lo[0], hi[0]].flatMap((x) => [lo[2], hi[2]].map((z) => [x, 0, z]));
      V.at = { x: (lo[0] + hi[0]) / 2, y: 0, z: (lo[2] + hi[2]) / 2 }; ease.zoom = 0.2;
      for (let i = 0; i < 5; i++) { look(); ease.zoom = Math.min(whole(), ease.zoom / Math.max(...corners.map((c) => { const [x, y] = screen(...c); return Math.max(Math.abs(x / w - .5), Math.abs(y / h - .5)) / .47; }))); }
      V.zoom = ease.zoom; ease.zoom = now;
    }
    V.to = V.at; V.at = was; look();                            // (joined smoothly)
    V.all = world; V.asked = V.zoom / whole();
  };
  box.querySelectorAll(".m4turn").forEach((b) => (b.onclick = () => { V.yaw = Math.round(V.yaw * 8 + +b.dataset.d) / 8; }));
  const middle = (ev) => { const r = box.getBoundingClientRect(); return [ev.clientX - r.left - r.width / 2, ev.clientY - r.top - r.height / 2]; };
  box.onwheel = (ev) => { if (!ev.target.closest(".mpbar, .mpkey, .glpop")) wheelView(ev, (k) => zoomTo(glWheeled(V.zoom, k, one()), middle(ev)), pan); };
  let drag = null, over = null, asked = 0;
  // the outside of a map (nothing of it under the pointer): back on its world, where it is
  const out = !world && ((o) => o && m4Explored("world" + o[0]) && o)(GL.data.maps4.outside[S.id]);
  const nearest = ([x, y]) => { const [w, h] = size(), far = (o) => Math.min(...o.p.map((p) => { const [sx, sy] = screen(...p); return Math.hypot(sx - w / 2 - x, sy - h / 2 - y); })); return hots.filter(edge).map((o) => [far(o), o]).sort((a, b) => a[0] - b[0]).map(([, o]) => o)[0]; };
  const outside = (on) => { if (!on && !box.classList.contains("m4out")) return; box.classList.toggle("m4out", !!on); hot = on ? "out" : hot === "out" ? null : hot; box.title = on ? m4Name(on === true || !nearest(on) ? "world" + out[0] : m4To(nearest(on))) : ""; };
  const own = ".mpbar, .mpkey, .glhot, .m4act, .glchest, .glpop";
  box.oncontextmenu = (ev) => { if (!ev.target.closest(own)) ev.preventDefault(); };
  box.onpointerdown = (ev) => { if (ev.target.closest(own)) return; drag = { x: ev.clientX, y: ev.clientY, far: 0, turn: ev.button === 2 || ev.shiftKey, wheel: ev.button === 1 }; box.setPointerCapture(ev.pointerId); box.classList.add("moving"); };
  box.onmousedown = (ev) => { if (ev.button === 1) ev.preventDefault(); };      // (not the browser's scrolling)
  box.onpointermove = (ev) => {
    if (!drag) { over = ev.target === M4.cv ? { clientX: ev.clientX, clientY: ev.clientY } : null; if (!over) outside(false); return; }
    const dx = ev.clientX - drag.x, dy = ev.clientY - drag.y;
    Object.assign(drag, { x: ev.clientX, y: ev.clientY, far: drag.far + Math.abs(dx) + Math.abs(dy) });
    if (drag.wheel) { if (!world) V.yaw = ease.yaw = ease.yaw - dx / Math.max(1, size()[1]) / 2; }      // (the game's own: half a turn for the height of the picture)
    else if (drag.turn && !world) { V.yaw = ease.yaw = ease.yaw - dx / 900; V.tilt = Math.max(0.25, Math.min(1.55, V.tilt + dy / 300)); } else pan(dx, dy);
  };
  box.onpointerup = box.onpointercancel = (ev) => {
    const d = drag;
    drag = null; box.classList.remove("moving");
    if (!d || d.far >= 4) return;
    if (d.wheel) { if (here) home(); else { V.yaw = Math.round(V.yaw); zoomTo(whole()); } } else if (open) close(); else if (ev.type === "pointerup" && ev.button === 0 && !world && nothing(middle(ev))) { const way = nearest(middle(ev)); if (way) leave(way); else if (out) m4Go("world" + out[0], 0x7000 | out[1], M4_SOUND.exit); }
  };
  box.onpointerleave = () => { over = null; outside(false); };
  box.ondblclick = (ev) => { if (!ev.target.closest(own)) home(); };
  box.onkeydown = (ev) => { if (ev.key === "Escape" && open) { close(); ev.stopPropagation(); ev.preventDefault(); } };
  // --- what answers: the ways out, the containers (Reveal: what is in them, as Dragon Warrior's) ---
  let open = null;
  const close = () => { open = null; pop.hidden = true; };
  const show = (html, o) => { open = o; pop.innerHTML = html; pop.hidden = false; };
  const leave = (h) => { if (world) m4Go(h.map, h.at, M4_SOUND.exit); else m4Go(m4To(h), h.to[0], M4_SOUND.exit); };
  spots.forEach((b, i) => (b.onclick = () => leave(hots[i])));
  const tell = (x) => { if (glRevealOn() && (!x.p || x.p.svc.length)) show(x.p ? x.p.svc.map(m4SvcCard).join("") : `<p>${esc(m4ThingText(x))}</p>`, x); };
  const rise = (x) => {                                       // (what is in it comes out of it, as in the game: its icon, its sound, the medals' tune)
    const own = m4Own(), cell = x.monster ? 0 : x.item || (x.gold ? own.gold : 0), f = cell && (S.found = { x, cell, t0: performance.now() });
    if (f) setTimeout(() => { if (S.found === f && M4.shown === S) cell === own.medal ? glJingle("BGM48") : glSound(M4_SOUND.found); }, M4_FOUND.wait / 0.03);
  };
  const actOf = (x) => acts.find((a) => a.kind === "open" && x.i && a.i.some((i) => x.i.includes(i)));
  const change = (a) => { m4Act(S, a, here ? me : null); marks(); };
  const use = (x) => { if (open === x) return close(); close(); const a = !f && !x.p && actOf(x); if (a && !m4Opened(S, a)) change(a); else if (!f && !x.p && !x.i.length) { S.used.add(-x.n); marks(); } if (x.p) glSound(M4_SOUND.words); else if (glRevealOn()) rise(x); tell(x); };
  actEls.forEach((b, i) => (b.onclick = () => { b.blur(); change(acts[i]); }));
  chestEls.forEach((b, i) => (b.onclick = () => use(things[i])));
  const marks = () => {
    const on = glRevealOn();
    box.classList.toggle("gljournal", !!f); box.classList.toggle("glrevealing", on);
    chestEls.forEach((b, i) => {
      const x = things[i], now = !x.p && m4Taken(S, x) ? "taken" : "left";
      b.hidden = !on && (f ? !!x.p : x.kind !== "chest");     // (a journal: whether it took each container, always)
      b.title = f && !x.p ? t("gl.rv." + (now === "taken" && !x.flag ? "searched" : now)) : "";
      if (b.dataset.rv !== now) { b.dataset.rv = now; b.firstChild.innerHTML = GL_RV[now]; }
    });
    actEls.forEach((b, i) => { b.hidden = !m4ActsOn(); b.setAttribute("aria-pressed", m4Opened(S, acts[i])); });
  };
  const rv = box.querySelector(".glrevealbtn");
  if (rv) rv.onclick = () => { store("hub.gallery.reveal", glRevealOn() ? "0" : "1"); rv.setAttribute("aria-pressed", glRevealOn()); close(); marks(); };
  marks();
  M4.lens = null;
  if (fog) glLens(box, (x, y) => (M4.lens = x == null ? null : [x, y]));     // (drawn with the next picture)
  const walkBtn = box.querySelector(".glwalkbtn"), whoBtn = box.querySelector(".m4who"), rideBtn = box.querySelector(".m4rides"), actsBtn = box.querySelector(".m4acts");
  if (actsBtn) actsBtn.onclick = () => { store("hub.gallery.m4acts", m4ActsOn() ? "0" : "1"); actsBtn.setAttribute("aria-pressed", m4ActsOn()); actsBtn.blur(); marks(); };
  if (walkBtn) walkBtn.onclick = () => { W.on = !W.on; M4.keys.clear(); walkBtn.setAttribute("aria-pressed", W.on); if (W.on) M4.follow = true; walkBtn.blur(); };
  if (whoBtn) whoBtn.onclick = () => m4Who(whoBtn, S);
  if (plans.length) box.querySelector(".m4planb").onclick = (ev) => m4Plan(box, ev.currentTarget, plans);
  const ride = (h) => {                                       // (on what one chooses, or off it: where one can get off)
    if (me.go) return;
    if (me.ride !== h) { m4Board(S, me, h); M4.follow = true; return; }
    const at_ = m4Shore(S, me);
    if (at_) m4Leave(S, me, ...at_); else toast(t("gl.ride.no"));
  };
  if (rideBtn) rideBtn.onclick = () => m4RidesOf(rideBtn, S, ride);
  W.act = () => {                                             // (Space, Enter: what is in front of it)
    if (here && world && !f && me.ride) ride(me.ride);
    if (!here || world) return;
    const way = [Math.sin(me.a * M4_TWO), -Math.cos(me.a * M4_TWO)], all = [...things, ...acts.filter((a) => !things.some((x) => !x.p && actOf(x) === a))];
    const x = all.map((o) => { const q = o.p || o, dx = q.x - me.x, dz = q.z - me.z, d = Math.hypot(dx, dz); return [d - (dx * way[0] + dz * way[1]) * 0.4, d, o, q]; }).filter(([, d, , q]) => d < 1.6 && Math.abs(q.y - me.y) < 1.6).sort((u, v) => u[0] - v[0])[0];
    if (x) if (things.includes(x[2])) use(x[2]); else change(x[2]);
  };
  // --- walking (Libre): the arrows or W A S D, the gamepad's stick; the sight follows ---
  const input = () => {
    let x = 0, y = 0;
    for (const d of M4.keys) { if (d === 0) y++; else if (d === 1) x++; else if (d === 2) y--; else x--; }
    if (navigator.getGamepads && document.hasFocus()) for (const p of navigator.getGamepads()) {
      if (!p) continue;
      if (Math.hypot(p.axes[0], p.axes[1]) > 0.35) { x += p.axes[0]; y -= p.axes[1]; }
      const b = (n) => p.buttons[n] && p.buttons[n].pressed;
      if (b(12)) y++; if (b(13)) y--; if (b(15)) x++; if (b(14)) x--;
    }
    const l = Math.hypot(x, y);
    return l > 0.1 ? [x / l, y / l] : null;
  };
  const stepOn = (dx, dz) => {                                // (a place or a way out walked onto; the way out one came by: walked back to)
    if (world) {
      if (me.ride) return;
      const p = m4Places(S).find((o) => m4Open(o.map) && m4At(o, me.x, me.y));
      if (!p) { me.armed = true; return; }
      if (me.armed) { me.armed = false; m4Go(p.map, p.at, M4_SOUND.exit); }
      return;
    }
    let inside = false;
    for (const e of S.stage.exits) {
      if (!e.go || !m4On(e, me)) continue;
      inside = true;
      const [px, pz] = e.flat ? [0, 0] : m4Touch(e.seg, me.x, me.z), tx = px - me.x, tz = pz - me.z;
      if (!e.flat && tx * dx + tz * dz < 0.6 * Math.hypot(tx, tz)) continue;      // (beside it, not into it)
      if (me.armed || (!e.flat && performance.now() - me.since > 600)) { me.armed = false; leave({ to: e.go }); return; }
    }
    if (!inside) me.armed = true;
  };
  const walk = (dt) => {
    me.moving = false;
    if (here && me.go && !M4.going) { do m4Going(S, me, file, noMotion() ? 600 : dt * 30); while (noMotion() && me.go); M4.follow = true; return; }
    if (!here || !W.on || !glWalking() || M4.going) return;
    const d = input() || (world && m4Flies(me) && me.fly);
    if (!d) return;
    me.fly = d;
    const y = ease.yaw * M4_TWO;
    let dx = d[0], dz = d[1];
    if (world) {
      const v = m4Pace(me) * M4_WSPEED * dt;
      me.a = (Math.atan2(d[0], -d[1]) / M4_TWO + 1) % 1;
      me.moving = m4Sail(S, me, d[0] * v, -d[1] * v);
    } else {
      dx = d[0] * Math.cos(y) - d[1] * Math.sin(y); dz = d[0] * Math.sin(y) + d[1] * Math.cos(y);
      me.a = (Math.atan2(dx, -dz) / M4_TWO + 1) % 1;
      const far = M4_SPEED * dt, n = Math.ceil(far / 0.2);      // (a slow picture: by small steps)
      for (let i = 0; i < n && S === M4.shown; i++) me.moving = m4Walk(S, me, dx * far / n, dz * far / n) || me.moving;
      if (me.moving) close();
    }
    M4.follow = true;
    if (me.moving || !world) stepOn(dx, dz);
  };
  // --- drawn ---
  const run = (M4.run = {});
  const file = m4File(S, party);
  const line = () => csAloft(standing(), world);
  const standing = () => {                                  // (the party, its leader first; or what it rides, over its shadow, the leader on it)
    if (!here) return [];
    if (deep) return [[M4_DEEP[0], me], [M4_DEEP[1], { ...me, y: me.y + 15 }]];
    const g = world && me.go, on = world && me.ride && m4Ridden(me, me.ride, party[0], performance.now());
    if (on) return on;
    const behind = m4Line(S, me, file);
    const all = party.map((h, i) => [h, i ? behind[i - 1] : me]).filter((x) => x[1]);
    if (!g || !(g.k === "away" || g.k === "in" && m4Ride(g.h).under && Math.hypot(g.to.x - me.x, g.to.y - me.y) < 0.01)) return all;      // (what it left goes away; the carpet already under it)
    const with_ = m4Ridden({ ...me, y: me.y + (g.k === "in" ? m4Ride(g.h).foot || 0 : 0) }, g.h, 0, performance.now());
    return g.k === "in" ? [...with_.map(([h, p]) => [h, { ...p, under: true }]), ...all] : [...all, ...with_];
  };
  // the rectangle on the screen of a thing as it is drawn: its objects' corners, a character's sprite (none: not shown)
  const frame = (x) => {
    let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
    const put = (X, Y, Z, v) => { const [sx, sy] = screen(X, Y, Z, v); x0 = Math.min(x0, sx); y0 = Math.min(y0, sy); x1 = Math.max(x1, sx); y1 = Math.max(y1, sy); };
    const R = cam.right, U = cam.up;
    if (x.k) x.p.concat(m4Bits(S, x)).forEach((p) => put(...p));
    if (x.p && !x.k) {
      const z = x.p.s || 1, w = M4_BODY[0] / 2 * z, h = M4_BODY[1] * z;
      for (const [i, j] of [[-w, 0], [w, h]]) put(x.p.x + R[0] * i + U[0] * j, x.p.y + U[1] * j, x.p.z + R[2] * i + U[2] * j);
    } else if (x.kind === "chest" && !x.i.length) for (const [i, j] of [[-1, -1], [1, 1]]) put(x.x + 0.875 * i, x.y, x.z + 0.875 * j);      // (a square of a T'n'T board)
    else if (!x.i.length && !x.k) for (const [i, j] of [[-0.3, -0.15], [0.3, 0.45]]) put(x.x + R[0] * i + U[0] * j, x.y + U[1] * j, x.z + R[2] * i + U[2] * j);
    else for (const i of x.i) {
      if (!m4Alive(S, i)) continue;
      const m = S.obj[i].m;
      for (const [X, Y, Z, px, py, pz, turn] of m4Corners(S, i)) {
        if (turn > 0.5) {                                     // (it faces the camera, straight above its foot: as the shader does)
          const V_ = turn > 1.5 ? U : cam.up1, A = turn > 1.5 ? cam.ahead : cam.ahead1, a = X - px, b = Y - py, c = Z - pz, dx = m[0] * a + m[4] * b + m[8] * c, dy = m[1] * a + m[5] * b + m[9] * c, dz = m[2] * a + m[6] * b + m[10] * c;
          put(px + m[12], py + m[13], pz + m[14], [R[0] * dx + V_[0] * dy + A[0] * dz, R[1] * dx + V_[1] * dy + A[1] * dz, R[2] * dx + V_[2] * dy + A[2] * dz]);
        } else put(m[0] * X + m[4] * Y + m[8] * Z + m[12], m[1] * X + m[5] * Y + m[9] * Z + m[13], m[2] * X + m[6] * Y + m[10] * Z + m[14]);
      }
    }
    return x1 < x0 ? null : [x0, y0, x1, y1];
  };
  let sight = "", still = false;
  const place = (b, x, y, w, h) => {                          // (to the pixel once the sight has stopped)
    const [W_, H_] = size(), on = x + w > 0 && y + h > 0 && x < W_ && y < H_, k = still ? Math.round : (v) => v, at_ = on ? `translate(${k(x)}px, ${k(y)}px)|${k(w)}|${k(h)}` : "";
    if (b.at_ === at_) return;
    b.at_ = at_;
    b.style.visibility = on ? "" : "hidden";
    if (on) { b.style.transform = at_.split("|")[0]; b.style.width = k(w) + "px"; b.style.height = k(h) + "px"; }
  };
  const around = (b, r, least) => {                           // (a rectangle, at least so big, its margin)
    if (!r) return place(b, 0, 0, -1, -1);
    const w = Math.max(least, r[2] - r[0] + 6), h = Math.max(least, r[3] - r[1] + 6);
    place(b, (r[0] + r[2] - w) / 2, (r[1] + r[3] - h) / 2, w, h);
  };
  const labels = () => {                                      // (what answers, over the picture)
    const [w, h] = size(), was = sight;
    sight = [V.at.x, V.at.y, V.at.z, ease.yaw, V.tilt, ease.zoom, w, h].map((v) => (v ? v.toFixed(3) : "")).join();
    still = was === sight;
    if (world) {
      if (still && labels.done === was) return;
      labels.done = still ? was : "";
      box.querySelector(".m4labels").style.setProperty("--tagfs", Math.max(10, Math.min(15, 7 + 3 * cam.k)) + "px");
      spots.forEach((b, i) => { const [x, y, pw, ph] = m4Shown(hots[i]), [sx, sy] = onWorld(x, y); around(b, [sx, sy, sx + pw * cam.k, sy + ph * cam.k], 16 * cam.k); });
      return;
    }
    const round = (b, x, y, z, side) => { const [sx, sy, front] = screen(x, y, z); if (front) place(b, sx - side / 2, sy - side / 2, side, side); else place(b, 0, 0, -1, -1); };
    spots.forEach((b, i) => around(b, hots[i].p.every((p) => screen(...p)[2]) ? frame(hots[i]) : null, 20));
    actEls.forEach((b, i) => { if (!b.hidden) round(b, acts[i].x, acts[i].y + (acts[i].name.includes("door") ? 0.9 : 0.4), acts[i].z, 22); });
    chestEls.forEach((b, i) => { if (!b.hidden) around(b, frame(things[i]), 16); });
    if (open) {                                               // (over it, and over what rises out of it)
      const r = frame(open), top = r && (open.item || open.gold ? Math.min(r[1], screen(open.x, open.y + M4_FOUND.high + 1.3 * M4_FOUND.size, open.z)[1]) : r[1]);
      if (r) pop.style.transform = `translate(${Math.round(Math.max(8, Math.min(w - pop.offsetWidth - 8, (r[0] + r[2] - pop.offsetWidth) / 2)))}px, ${Math.round(Math.max(64, top - pop.offsetHeight - 8))}px)`;
    }
  };
  let last = performance.now(), shownZ = 0, told = "";
  const tick = (now) => {
    if (M4.run !== run) return;
    if (!M4.cv.isConnected || GL.kind !== "maps") { M4.run = null; glMusic(null); return; }      // (the maps left: their music stops)
    const dt = Math.min(0.1, (now - last) / 1000);
    last = now;
    const room = m4Room(box), other = room.join() !== wide.join();
    wide = room;
    if (other) V.zoom = V.all && world ? zMin() : zoomed();
    if (here) walk(dt);
    if (M4.run !== run) return;
    csTick(dt);
    const on = here && world && m4Me(S), r = on && m4Ride(on).big && m4Ride(on);
    if (r && me.go && me.go.k === "up" && !me.wide && Math.abs(V.zoom - whole()) < 1e-3) me.wide = true;      // (from 100 %: the sight goes up with it, as in the game; else all around it looks smaller beside it)
    if (me && me.wide) { const k = r ? m4Lift(r, me.go) : 0, far = whole() / (r ? 1 + (r.big - 1) * k : 1), rest = glWhole(far, one()); V.zoom = k === 1 && rest < whole() ? rest : far; if (!r) me.wide = false; }
    const calm = noMotion() ? 1 : 1 - Math.exp(-dt * 12), was = ease.zoom;
    ease.zoom *= Math.pow(V.zoom / ease.zoom, Math.abs(V.zoom / ease.zoom - 1) < 1e-3 ? 1 : calm); ease.yaw += (V.yaw - ease.yaw) * (Math.abs(V.yaw - ease.yaw) < 1e-4 ? 1 : calm);
    if (V.to) { let far = 0; for (const k in V.to) { const d = V.to[k] - V.at[k]; V.at[k] += d * calm; far += Math.abs(d); } if (M4.follow || far < 0.01) V.to = null; }
    if (me) me.large = me.wide ? whole() / ease.zoom : 0;      // (what one rides keeps its size meanwhile)
    follow(calm);
    look();
    if (hold && !M4.follow && ease.zoom !== was) { const k = 1 - ease.zoom / was; shift(hold[0] * k, hold[1] * k); look(); }
    draw(now, dt); labels();
    const point = !world && over && !drag && [over.clientX, over.clientY, sight].join();
    if (point && point !== told && now - asked > 100) { asked = now; told = point; outside(nothing(middle(over)) && (out || hots.some(edge)) && middle(over)); }
    if (Math.abs(shownZ - V.zoom) > 1e-4) { shownZ = V.zoom; zv.textContent = Math.round(V.zoom / whole() * 100) + " %"; }
    requestAnimationFrame(tick);
  };
  look();
  tick(performance.now());
}
// the world a place is on (its number in the game's links: 0x7000 | its own)
const m4WorldOf = (id) => Math.max(0, (M4.worlds || []).findIndex((w) => w.places.some((p) => p.id === (id & 0xFFF))));
// the places' pictures in the worlds' texture (a world's icons): x, its bottom, w, h
// what is drawn of a place at a moment: [[a picture, x, y, how large, its opacity]], as the game moves them: DQ IV's barrier of Nadiria (four rings that glow), DQ V's volcano (its crater, its smoke)
function m4Drawn(p, now) {
  const x = p.x - (p.w >> 1) - 1, y = p.y - p.h, f = Math.floor(now * 0.03), k = f * 3 / 11 % 20;
  if (p.icon !== 19 || GL.key === "mobile/dq6") return [[p.icon, x, y, 1, 1]];
  if (m4Four()) return [0, 1, 2, 3].map((i) => [19, x - 4 * i, y - 8 * i, 1 + i / 8, Math.floor(10 + Math.min(k, 20 - k)) / 31]);
  return [[19, x, y, 1, 1], [40, x + 4, y - 7, 1, 1], ...[0, 8, 16].map((from) => { const n = (from + 2 * (f >> 2)) % 24, s = n / 6; return [41, x + 4 - s, y - 16 - n - s, 1 + s / 16, Math.floor(31 * (24 - n) / 24) / 31]; })];
}
// what shows of each of them (its picture's empty edges aside), then of a place: [x, y, w, h] on its world
function m4Bounds(img, icons) {
  const cv = document.createElement("canvas"); cv.width = img.width; cv.height = img.height;
  const c = cv.getContext("2d", { willReadFrequently: true }); c.drawImage(img, 0, 0);
  M4.bounds = {};
  for (const [k, [x, bottom, w, h]] of Object.entries(icons)) {
    const d = c.getImageData(x, bottom - h, w, h).data, b = [w, h, 0, 0];
    for (let j = 0; j < h; j++) for (let i = 0; i < w; i++) if (d[(j * w + i) * 4 + 3] > 127) { b[0] = Math.min(b[0], i); b[1] = Math.min(b[1], h - 1 - j); b[2] = Math.max(b[2], i + 1); b[3] = Math.max(b[3], h - j); }      // (upside down in it)
    if (b[2]) M4.bounds[k] = b;
  }
}
function m4Shown(p) {
  const b = (M4.bounds || {})[p.icon];
  return b ? [p.x - (p.w >> 1) - 1 + b[0], p.y - p.h + b[1], b[2] - b[0], b[3] - b[1]] : [p.x - p.w / 2, p.y - p.h, p.w, p.h];
}
// sheets to choose from, over the page: rows of [what it is, its sheet, its name]; on: the ones chosen, off: those one cannot choose
function m4Pick(btn, rows, on, off, pick) {
  if (document.querySelector(".m4party")) { document.querySelectorAll(".m4party").forEach((x) => x.remove()); return; }
  const { pop } = glPopover(btn, "m4party", rows.filter((r) => r.length).map((r) => `<div class="m4row">${r.map(([id, h, name]) => `<button type="button" class="btn ghost glskin" data-id="${id}" data-h="${h}" title="${esc(name)}" aria-label="${esc(name)}"><canvas></canvas></button>`).join("")}</div>`).join(""), true);
  const all = [...pop.querySelectorAll(".glskin")], dot = glWhole(1.5), mark = () => all.forEach((b) => { b.classList.toggle("on", on(b.dataset.id)); b.setAttribute("aria-pressed", on(b.dataset.id)); b.disabled = off(b.dataset.id); });
  for (const b of all) {
    const s = m4Sheet(+b.dataset.h), cv = b.querySelector("canvas"), side = m4Ride(+b.dataset.h) || b.dataset.id === "wagon";
    s.ready.then(() => {
      if (!s.img) return;
      const row = s.rows === 8 ? (side ? 6 : 4) : s.rows === 4 ? 2 : 0, i = s.line && row * s.n;      // (a vehicle: from its side)
      cv.width = s.w; cv.height = s.h; cv.style.width = s.w * dot + "px"; cv.style.height = s.h * dot + "px";      // (each at its own size)
      cv.getContext("2d").drawImage(s.img, s.line ? i % s.line * s.dx : s.n > 1 ? s.dx : 0, s.line ? Math.floor(i / s.line) * s.dy : (row + 1) * s.dy - s.h, s.w, s.h, 0, 0, s.w, s.h);
    });
    b.onclick = () => { pick(b.dataset.id); mark(); };
  }
  mark();
}
// the characters shown (Libre): four at most of those who travel at the moment, in the order chosen; the wagon, where the game has it
function m4Who(btn, S) {
  const M = GL.data.maps4.members, name = (n) => (m4Four() ? (n > 2 && M[n].name) || t(n === 2 ? "gl.map4.heroine" : "gl.map4.hero") : alName(alOf(n))), now = () => m4Chosen(S), { folk, all, has } = now(), [from] = m4Own().recruits || [Infinity], row = (list) => list.map((n) => [n, folk.get(n), name(n)]);
  m4Pick(btn, [row(all.filter((n) => n < from)), row(all.filter((n) => n >= from)), has ? [["wagon", m4Own().wagon[1], t("gl.map4.wagon")]] : []], (id) => (id === "wagon" ? now().wagon : now().n.includes(+id)), (id) => id !== "wagon" && !now().n.includes(+id) && now().n.length >= M4_MOST, (id) => {
    const c = now(), n = +id;
    if (id === "wagon") c.wagon = !c.wagon; else if (!c.n.includes(n)) c.n.push(n); else if (c.n.length > 1) c.n = c.n.filter((x) => x !== n);      // (one at least)
    store(m4FourKey(), JSON.stringify({ n: [...c.n, ...c.every.filter((x) => !c.all.includes(x))], wagon: c.wagon }));
    m4Show(false);
  });
}
// what one can ride on a world at the moment shown (Libre): what waits there, what one calls
const m4Rides = (S) => [...new Set([...(M4.me && M4.me.map === S.id && M4.me.ride ? [M4.me.ride] : []), ...m4Parked(S).map(([h]) => h), ...Object.entries(M4_RIDES[GL.key]).filter(([, r]) => r.from && r.in.includes(S.world) && m4Step() >= r.from).map(([h]) => +h)])].sort((a, b) => a - b);
function m4RidesOf(btn, S, ride) {
  m4Pick(btn, [m4Rides(S).map((h) => [h, h, t("gl.ride." + m4Ride(h).name)])], (h) => M4.me.ride === +h, () => false, (h) => ride(+h));
}
// its keys, held: the arrows or W A S D (maps.js glWalking: Libre, walking), Q and E turn the sight
window.addEventListener("keydown", (ev) => {
  if (!GL.data || !GL.data.maps4 || GL.kind !== "maps" || !M4.shown) return;
  if (glWalking() && ev.code in GL_WALK_KEYS) M4.keys.add(GL_WALK_KEYS[ev.code]);
  else if ((ev.code === "KeyQ" || ev.code === "KeyE") && M4.shown.world < 0 && !ev.repeat && !ev.ctrlKey && !["INPUT", "TEXTAREA", "SELECT"].includes(document.activeElement.tagName)) M4.view.yaw = Math.round(M4.view.yaw * 8 + (ev.code === "KeyQ" ? -1 : 1)) / 8;
}, true);
window.addEventListener("keyup", (ev) => { if (ev.code in GL_WALK_KEYS) M4.keys.delete(GL_WALK_KEYS[ev.code]); }, true);
window.addEventListener("blur", () => M4.keys.clear());
