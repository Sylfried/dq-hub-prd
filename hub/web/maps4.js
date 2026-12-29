"use strict";
// Dragon Quest IV's maps, as Dragon Warrior's (gallery.js): a journal's, as its latest save has it (the
// maps it explored, its party where and as the game has it: its order, its dead in their coffins, its guests, its wagon), or
// Libre's (every map, walked freely by the characters chosen, with the wagon or not). The towns, castles and dungeons in 3D
// as the game shows them (its own maps, its camera, turned and leaned at will), the three worlds from above, revealed as
// they were explored. hub/maps4.py reads the player's files; what a map holds at a moment of the story (a journal's, or the
// one Libre chose: its chapter, how far, the time of day) is the game's own engine's answer (its state()).
const M4 = { maps: new Map(), files: new Map(), sheets: new Map(), lanes: [Promise.resolve(), Promise.resolve()], moments: new Map(), shots: new Map(), keys: new Set(), view: { yaw: 0, tilt: 0, zoom: 1, wzoom: 1, at: null }, me: null, key: null, tiles: [] };
const M4_TILT = Math.atan2(28.94, 26.96) - 0.2 * Math.PI / 180, M4_FOV = 9.5 * 4 / 3 * Math.PI / 180, M4_DIST = 35.55, M4_RISE = 0.138;      // the game's camera in a town
const M4_R = 0.35, M4_SPEED = 4.8, M4_GAP = 0.8;              // a character's room, its pace (units a second), the party's line
const M4_WR = 5, M4_WSPEED = 80, M4_WGAP = 20, M4_WVIEW = 256;      // on a world, in pixels of the map (the sight: 256 high)
const M4_PIXEL = 0.036, M4_BODY = [0.65, 1];                  // a pixel of a character's sheet in a town, what of one shows
const M4_KEEP = 8, M4_FILES = 16;                             // the maps kept ready, those whose files are
const M4_TWO = 2 * Math.PI;
const M4_WORLD_MUSIC = { 1: 5, 2: 7, 3: 9, 4: 12 }, M4_WAGON_MUSIC = 20, M4_BALLOON_MUSIC = 28;
const M4_SOUND = { exit: "SE0305", door: "SE0309" };          // (a container's: its kind's own, S.stage.sounds)
const M4_WELL = 5;                                            // (a way out's number, its high four bits: a well, or its rope below)
const M4_HORSE = 136, M4_WAGON = 137, M4_BALLOON = 183, M4_ROSE = 135;      // (DQ IV's)
// what is a game's own: its ship's sheet and music, the chapter its other worlds are open from (one each)
const M4_OWN = { "mobile/dq4": { ship: 193, sail: 25, open: [1, 5, 5] }, "mobile/dq5": { ship: 302, sail: null, open: [1, 1, 3, 3] }, "mobile/dq6": { ship: 302, sail: null, open: [1, 1, 3, 4] } };
const m4Own = () => M4_OWN[GL.key], m4Four = () => GL.key === "mobile/dq4";
const M4_WHO_ICON = "M9 11a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7zM2.5 20c.6-3.6 3.2-5.5 6.5-5.5s5.9 1.9 6.5 5.5M16 4.6a3.3 3.3 0 0 1 0 6M18.5 14.9c1.6.8 2.6 2.4 3 5.1";
const m4World = (id) => (/^world\d$/.test(id || "") ? +id[5] : -1);
const m4All = () => GL.data.maps4.groups.flatMap((g) => g.maps);
const m4Has = (id) => m4World(id) >= 0 || m4All().some((m) => m.id === id);
const m4Night = () => { const f = glFile(); return f ? !!(f.save.state && f.save.state.night) : m4Time() === 1 || m4Time() === 4; };
const m4Chapters = () => Object.keys(GL.data.maps4.chapters).map(Number);
const m4ChapterName = (n) => t({ "mobile/dq5": "gl.map5.chapter" + Math.min(n, 3), "mobile/dq6": "gl.map6.chapter" }[GL.key] || "gl.map4.chapter", { n });
// several of them, named: "Chapters 1, 2"
const m4ChapterNames = (list) => (list.length > 1 && GL.key !== "mobile/dq5" ? t(m4Four() ? "gl.shop.when" : "gl.map6.chapters", { list: list.join(", ") }) : [...new Set(list.map(m4ChapterName))].join(", "));
const m4Chapter = () => { const f = glFile(), all = m4Chapters(), n = f ? (f.save.state || {}).chapter : +store(m4Kept("chapter")); return f ? n || 5 : all.includes(n) ? n : all.includes(5) ? 5 : 1; };
const m4Kept = (what) => "hub.gallery.m4" + what + (m4Four() ? "" : "." + GL.key);      // (what Libre chose, kept a game)
// Libre's chapter: its maps, its characters, how far in its story (the game's own step), the time of day (1 dawn, 2 day, 3 evening, 4 night)
const m4Story = () => GL.data.maps4.chapters[m4Chapter()] || Object.values(GL.data.maps4.chapters).pop();
const m4Step = () => { const all = m4Story().steps, n = +store(m4Kept("step")); return (all.find((x) => x[0] === n) || all[all.length - 1])[0]; };
const m4Time = () => Math.max(1, Math.min(4, +store(m4Kept("time")) || 2));
const M4_LATER = {};                                          // (a moment still asked)
const M4_LATE = 5;                                            // (from this chapter on: the other worlds, the wagon, the ship, the balloon)
const m4Allowed = (id) => { const n = m4World(id), c = m4Story().maps; return n >= 0 ? m4Chapter() >= m4Own().open[n] : !c || c.includes(id.slice(0, 2)); };
// a map's place (named by the game or not); the second world: its only town's
const m4Group = (id) => GL.data.maps4.groups.find((x) => x.maps.some((m) => m.id === id));
const m4Named = (id) => !!(m4Group(id) || {}).place;
const m4Place = (id) => { const g = m4Group(id); return g ? g.place || t("gl.map4." + g.kind, { x: g.x }) : ""; };
const m4PlaceOn = (id, n) => m4Place(id).replace(` (${m4Name("world" + n)})`, "");      // (a place on its world: its name without the world's)
function m4Name(id) {
  const n = m4World(id);
  if (n >= 0) return GL.data.maps4.names ? GL.data.maps4.names[n] : n === 2 ? t("gl.map4.nadiria") : n ? m4Place("msout") : t("gl.map4.world");
  const m = m4All().find((x) => x.id === id);
  return m ? gl4MapName(m.label) : "???";
}
// --- what is unlocked: a journal's maps explored (an adventure kept before the port noted them: those the player saw), all of
// them once its Psaro is defeated; Libre's: those of its chapter ---
const m4Won = (f) => !f || !GL.seen || !!(f.adventure.explored || {}).won;
const m4Seen = (f) => (f.adventure.explored || {}).maps || GL.seen.maps || [];
function m4Explored(id) {
  const f = glFile(), n = m4World(id);
  if (!f) return m4Allowed(id);
  if (m4Won(f)) return true;
  if (f.save.state && f.save.state.map === id) return true;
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
  if (st && m4World(st.map) === n) around(st.x >> 4, st.y >> 4);
  const been = new Set(m4Seen(f).map((id) => (GL.data.maps4.outside[id] || []).join()));
  if (W) for (const p of W.places) if (been.has(n + "," + p.id)) around(p.x >> 4, (p.y - p.h / 2) >> 4);
  M4.tiles[n] = { key, out };
  return out;
}

// --- the graphics card: one canvas for every map ---
const M4_VERT = `#version 300 es
layout(location=0) in vec3 pos; layout(location=1) in vec2 uv; layout(location=2) in vec4 col; layout(location=3) in vec4 pivot; layout(location=4) in vec4 cuts;
uniform mat4 vp, obj; uniform vec3 right, up, ahead, up1, ahead1; out vec2 t; out vec4 c; flat out vec4 b;
void main() {
  if (pivot.w > 2.5) { vec4 q = vp * vec4(pos - ahead * pivot.x, 1.); gl_Position = vp * vec4(pos, 1.); gl_Position.z = q.z / q.w * gl_Position.w; }
  else if (pivot.w > .5) {
    vec3 d = mat3(obj) * (pos - pivot.xyz); bool full = pivot.w > 1.5;
    gl_Position = vp * vec4(pivot.xyz + obj[3].xyz + right * d.x + (full ? up : up1) * d.y + (full ? ahead : ahead1) * d.z, 1.);
  } else gl_Position = vp * (obj * vec4(pos, 1.));
  t = uv; c = col; b = cuts;
}`;
const M4_FRAG = `#version 300 es
precision highp float; in vec2 t; in vec4 c; flat in vec4 b; uniform sampler2D tex; uniform float cut; uniform vec3 tint; out vec4 o;
void main() {
  vec2 size = vec2(textureSize(tex, 0)), w = fwidth(t * size), m = (b.xy + b.zw) / 2., h = .5 * exp2(ceil(max(0., log2(max(w.x, w.y))))) / size;      // (nothing taken beyond where its piece of the texture stops: hub/maps4.py _cuts)
  o = textureGrad(tex, clamp(t, min(b.xy + h, m), max(b.zw - h, m)), dFdx(t), dFdy(t)) * c; o.rgb *= tint; if (o.a < cut) discard;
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
uniform usampler2D tiles, kinds; uniform sampler2D atlas; uniform vec2 view, mid, size; uniform vec3 tint, lens, veil; uniform float scale; uniform int beat, veiled, still; out vec4 o;
int moving(int n) {
  if (still == 1) return n;
  if (n > 326 && n <= 403) return n + beat * 76 % 608;
  if (n > 403 && n <= 940) return n + beat * 4 % 96;
  if (n > 1195 && n <= 1260) return n + beat * 64 % 512;
  if (n > 1260 && n <= 1713) return n + beat * 4 % 96;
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
vec3 at(vec2 p) {
  ivec2 c = ivec2(clamp(floor(p / 16.), vec2(0.), size - 1.)), q = ivec2(mod(floor(p), 16.));      // (beyond its edges: its edge's tiles)
  int told = int(texelFetch(tiles, c, 0).r), n = moving(told & 4095), k = int(texelFetch(kinds, c, 0).r), row = textureSize(atlas, 0).x / 16;
  q = turned(q, told >> 12);
  vec3 v = texelFetch(atlas, ivec2(n % row * 16 + q.x, n / row * 16 + q.y), 0).rgb;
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
  M4.maps.clear(); M4.sheets.clear(); M4.atlas = {}; M4.point = null;
  M4.prog = m4Program(gl, M4_VERT, M4_FRAG); M4.wprog = m4Program(gl, M4_WVERT, M4_WFRAG); M4.sprog = m4Program(gl, M4_WVERT, M4_SFRAG);
  M4.empty = gl.createVertexArray();
  M4.spriteBuf = gl.createBuffer(); M4.spriteVao = m4Vao(gl, M4.spriteBuf);
  const dark = new Uint8Array(64 * 64 * 4);                   // (a character's shadow: the port's own)
  for (let i = 0; i < 4096; i++) { const r = Math.hypot((i % 64 - 31.5) / 32, ((i >> 6) - 31.5) / 32), k = Math.max(0, Math.min(1, (r - 0.45) / 0.55)); dark[i * 4 + 3] = 96 * (1 - k * k * (3 - 2 * k)); }
  M4.shadow = m4Texture(gl, () => gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, 64, 64, 0, gl.RGBA, gl.UNSIGNED_BYTE, dark), true);
  return gl;
}
function m4Forget() {                                         // (another game: the worlds, the maps and the characters kept are the former one's, under the same names)
  for (const S of M4.maps.values()) if (S.free) S.free();
  for (const s of M4.sheets.values()) if (s.tex) M4.gl.deleteTexture(s.tex);
  for (const tex of Object.values(M4.atlas || {})) M4.gl.deleteTexture(tex);
  M4.maps.clear(); M4.files.clear(); M4.sheets.clear(); M4.atlas = {}; M4.tiles = [];
  M4.worlds = M4.shown = M4.me = M4.free = M4.key = null; M4.view.at = null; M4.run = M4.want = M4.ahead = {};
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
function m4Texture(gl, fill, smooth, soft) {
  const tex = gl.createTexture();
  gl.bindTexture(gl.TEXTURE_2D, tex);
  fill();
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, soft ? gl.LINEAR : gl.NEAREST);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, smooth ? gl.LINEAR_MIPMAP_LINEAR : gl.NEAREST);
  if (smooth) gl.generateMipmap(gl.TEXTURE_2D);
  return tex;
}
// a sheet's cells: their size, the steps from one to the next, how many of each way, their ways (DQ V, VI: the port's MESHES_V2: a cell at the bottom of its box; the ship: one a way)
function m4Cells(s, h) {
  const W = s.img.width, H = s.img.height;
  Object.assign(s, m4Four() ? { w: 24, h: 32, dx: 24, dy: 32, n: 3, rows: H >= 256 ? 8 : 4 } : W === 64 ? { w: 40, h: 32, dx: 0, dy: 32, n: 1, rows: 8 } : W === 256 ? { w: 40, h: 48, dx: 64, dy: 64, n: 3, rows: 4 } : { w: 32, h: 32, dx: 32, dy: 32, n: 3, rows: H / 32 });
  if (m4Four() && h === m4Own().ship) Object.assign(s, { w: 40, h: 40, n: 7, rows: 8 });
}
const m4Image = (src) => new Promise((ok, no) => { const i = new Image(); i.onload = () => ok(i); i.onerror = () => no(new Error(src)); i.src = src; });
// a character's sheet: its picture (a texture once drawn), its rows (4 or 8 ways)
function m4Sheet(h) {
  let s = M4.sheets.get(h);
  if (!s) {
    M4.sheets.set(h, (s = { img: null, tex: null }));
    const has = GL.data.maps4 && GL.data.maps4.sheets;
    if (has && !has.includes(h)) { s.ready = Promise.resolve(); return s; }      // (the game draws none for it)
    const get = (n) => m4Image(`/gallery/${GL.key}/res.h${String(h).padStart(3, "0")}.png${n ? "?" + n : ""}`).catch((e) => { if (n > 2) throw e; return new Promise((ok) => setTimeout(ok, 800)).then(() => get(n + 1)); });
    const lane = M4.lane = 1 - (M4.lane || 0);                  // (two at a time: the other questions of the page pass)
    s.ready = (M4.lanes[lane] = M4.lanes[lane].then(() => get(0))).then((img) => { s.img = img; m4Cells(s, h); }).catch(() => {});      // (none: not drawn)
    M4.lanes[lane] = M4.lanes[lane].catch(() => {});
  }
  if (s.img && !s.tex && M4.gl) s.tex = m4Texture(M4.gl, () => M4.gl.texImage2D(M4.gl.TEXTURE_2D, 0, M4.gl.RGBA, M4.gl.RGBA, M4.gl.UNSIGNED_BYTE, s.img));
  return s;
}

// --- a map read: its picture, its floors, walls, exits and characters; a world: its tiles and places ---
const m4Mine = (key) => { if (GL.key !== key) throw new Error(key); };      // (another game opened while they came: what is of the one left is not kept, their names are the same)
async function m4Worlds() {
  if (M4.worlds) return M4.worlds;
  const key = GL.key, all = await Promise.all(GL.data.maps4.worlds.map((_, n) => fetch(`/gallery/${key}/m4.world.${n}.json`).then((r) => r.json())));
  for (const w of all) { w.kinds = Uint8Array.from(atob(w.kinds), (c) => c.charCodeAt(0)); w.tiles = new Uint16Array(Uint8Array.from(atob(w.tiles), (c) => c.charCodeAt(0)).buffer); }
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
  for (const [old, o] of M4.maps) if (M4.maps.size > M4_KEEP && old !== id) { if (o.free) o.free(); M4.maps.delete(old); }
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
  const tiles = m4Texture(gl, () => gl.texImage2D(gl.TEXTURE_2D, 0, gl.R16UI, w.w, w.h, 0, gl.RED_INTEGER, gl.UNSIGNED_SHORT, w.tiles));
  const kinds = gl.createTexture();
  return { id, world: n, w, tiles, kinds, places: w.places, veil: null, free: () => { gl.deleteTexture(tiles); gl.deleteTexture(kinds); } };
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
    if (!made.has(at)) made.set(at, m4Texture(gl, () => gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, w, h, 0, gl.RGBA, gl.UNSIGNED_BYTE, new Uint8Array(buf, blob + at, w * h * 4)), true, m4Bare(id)));
    return made.get(at);
  });
  const cuts = head.cuts >= 0 ? gl.createBuffer() : null;
  if (cuts) { gl.bindBuffer(gl.ARRAY_BUFFER, cuts); gl.bufferData(gl.ARRAY_BUFFER, new Uint8Array(buf, blob + head.cuts, head.vertices * 16), gl.STATIC_DRAW); }
  if (m4Bare(id)) {                                           // (its textures smoothed, as the game's: one that is not repeated takes nothing of its other edge)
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
async function m4Moment(id, at) {
  const f = glFile(), q = f ? { map: id, adventure: f.adventure.id } : { map: id, at: at == null ? null : at, step: m4Step(), time: m4Time() }, key = JSON.stringify([GL.key, q, f && f.save.time]);
  M4.ask = key;
  while (M4.asking && !M4.moments.has(key)) await M4.asking;      // (one question at a time: the last one asked)
  if (M4.moments.has(key)) return M4.moments.get(key);
  if (M4.ask !== key) return null;
  M4.asking = api("map_state", { key: GL.key, ...q }).catch(() => null);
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
// what is drawn of each group: the vertices of what has not moved together, the others one by one
function m4Runs(S) {
  S.dirty = false;
  for (const g of S.head.groups) {
    g.runs = [];
    for (const [i, first, n, m, live] of g.parts) {
      if (!m4Alive(S, i) || (i >= 0 && (m < 0 ? S.head.objects[i].model : m) !== S.obj[i].model)) continue;
      const st = S.obj[i], own = i >= 0 && (st.pos || st.rot || st.motion) ? i : -1, last = g.runs[g.runs.length - 1];
      if (own < 0 && last && last[0] < 0 && last[3] === live && last[1] + last[2] === first) last[2] += n; else g.runs.push([own, first, n, live]);
    }
  }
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
    if (e.flat && S.floor(e.mid[0], e.mid[2], e.mid[1] + 0.1) === null) floor(e.p.flat());      // (stairs: a hole in the floor)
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
  for (const e of S.stage.exits) {
    const now = S.moment && S.moment.exits[e.id];
    e.go = now === undefined ? e.to : now;
    if (!e.go) continue;
    const k = e.go.join("|"), old = S.ways.find((w) => w.k === k);
    if (!old) S.ways.push({ k, to: e.go, mid: e.mid, e, n: 1 });
    else if (e.well) { old.n++; old.mid = old.mid.map((v, j) => v + (e.mid[j] - v) / old.n); }      // (a well's sides: its middle)
    else if (e.mid[2] < old.mid[2]) Object.assign(old, { mid: e.mid, e });      // (the southernmost)
  }
}
// where one arrives on a map: in front of the exit `at` (none: of the one from the world, else the first)
function m4Arrival(S, at) {
  const st = S.stage, e = st.exits.find((x) => x.id === at) || st.exits.find((x) => x.to && x.to[1] === "world") || st.exits.find((x) => x.to) || st.exits[0];
  const any = () => { const f = st.floors[0]; return f ? { x: (f[0] + f[6]) / 2, y: (f[1] + f[7]) / 2, z: (f[2] + f[8]) / 2, a: 0 } : { x: 0, y: 0, z: 0, a: 0 }; };
  if (!e) return any();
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
// on a world: the land, the sea (its ship), or anywhere (the balloon)
const m4Kind = (W, x, y) => { const k = ((Math.floor(y / 16) % W.h + W.h) % W.h) * W.w + (Math.floor(x / 16) % W.w + W.w) % W.w; return W.shut && W.shut.has(k) ? 0 : W.kinds[k]; };
const m4Can = (W, x, y, bit) => [[-M4_WR, -M4_WR], [M4_WR, -M4_WR], [-M4_WR, M4_WR], [M4_WR, M4_WR]].every(([a, b]) => m4Kind(W, x + a, y + b) & bit);
function m4Sail(S, me, dx, dy, free) {
  const W = S.w, turn = (v, n) => (v + n) % n;
  if (me.x + dx < 8 || me.x + dx > W.w * 16 - 8) dx = 0; if (me.y + dy < 8 || me.y + dy > W.h * 16 - 8) dy = 0;     // (at its edges: stopped, no way round)
  if (free) { me.x = turn(me.x + dx, W.w * 16); me.y = turn(me.y + dy, W.h * 16); return !!(dx || dy); }
  for (const [ax, ay] of [[dx, dy], [dx, 0], [0, dy]]) {
    if (!ax && !ay) continue;
    if (m4Can(W, me.x + ax, me.y + ay, me.ship ? 2 : 1)) { me.x = turn(me.x + ax, W.w * 16); me.y = turn(me.y + ay, W.h * 16); return true; }
  }
  // (the shore: aboard, or ashore)
  const l = Math.hypot(dx, dy) || 1;
  for (const far of [10, 16, 24, 32]) {
    const x = me.x + dx / l * far, y = me.y + dy / l * far;
    if (m4Can(W, x, y, me.ship ? 1 : 2)) { me.ship = !me.ship; me.x = turn(x, W.w * 16); me.y = turn(y, W.h * 16); me.trail = null; me.back = false; m4Music(S); return true; }
  }
  return false;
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
  S.places = W.places.filter((p) => !moment || moment.places.includes(p.id)).map((p) => { const go = moment && moment.exits[p.id]; return go === undefined || !moment ? p : { ...p, map: go && go[1], at: go && go[0] }; });
  W.shut = new Set();
  for (const p of S.places) if (p.icon === 1) for (const d of [0, 1]) W.shut.add((((p.y - (p.h >> 1)) >> 4) - d) * W.w + ((p.x - (p.w >> 1)) >> 4) + 1);
}

// --- the party: a journal's as its save has it; Libre's as chosen (kept) ---
function m4Chosen() {
  let c = null;
  try { c = JSON.parse(store("hub.gallery.m4party") || "null"); } catch (e) { /* (as at first) */ }
  const all = m4Story().choice, late = m4Four() && m4Chapter() >= M4_LATE, every = c && Array.isArray(c.n) ? c.n : [], n = every.filter((x) => all.includes(x));
  return { every, n: n.length ? n : [all[0]], wagon: late && !!(c && c.wagon), air: late && !!(c && c.air) };
}
function m4Party(S) {
  const f = glFile(), M = GL.data.maps4.members, out = [];
  if (!m4Four()) return (S.moment && S.moment.line) || [];    // (DQ V, VI: as the game has it at the moment shown)
  let wagon;
  if (f) {
    const st = f.save.state;
    if (!st) return [];
    out.push(...st.party.filter((p) => p.h !== M4_ROSE || /^(mq|dn|td)/.test(st.map)).map((p) => p.h));
    wagon = st.wagon && (S.world >= 0 || S.stage.wagon);
  } else {
    const c = m4Chosen();
    out.push(...c.n.map((n) => M[n].h));
    wagon = c.wagon;
  }
  if (wagon && out.length) out.splice(1, 0, M4_HORSE, M4_WAGON);      // (the game's order: the leader, the wagon, the others)
  return out;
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
      if (world ? !m4Can(S.w, x, y, me.ship ? 2 : 1) : y === null || m4Blocked(S, x, y, z)) continue;
      seen.add(key);
      todo.push({ x, y, z, i: p.i + i, j: p.j + j, from: p, d: p.d + 1, a: (Math.atan2(-i, j) / M4_TWO + 1) % 1 });      // (it came the other way)
    }
  }
  const out = [];
  for (let p = best; p; p = p.from) out.unshift(p);
  return out;
}
function m4Line(S, me, count) {
  let gap = S.world >= 0 ? M4_WGAP : M4_GAP;
  if (!me.trail) {
    me.trail = me.back && count > 0 ? m4Back(S, me, gap * count + 0.01) : [{ x: me.x, y: me.y, z: me.z, a: me.a }];
    if (me.back) me.gap = Math.min(gap, (me.trail.length - 1) * (S.world >= 0 ? 4 : 0.2) / Math.max(1, count));      // (no room: closer together)
  }
  if (me.back) gap = me.gap;
  const last = me.trail[0], d = S.world >= 0 ? Math.hypot(me.x - last.x, me.y - last.y) : Math.hypot(me.x - last.x, me.z - last.z);
  if (d > gap / 10 && !me.back) { if (d > 40 * gap / 10) me.trail = []; me.trail.unshift({ x: me.x, y: me.y, z: me.z, a: me.a }); if (me.trail.length > 400) me.trail.length = 400; }
  const out = [];
  let far = 0, prev = me;
  for (const p of me.trail) {
    const step = S.world >= 0 ? Math.hypot(p.x - prev.x, p.y - prev.y) : Math.hypot(p.x - prev.x, p.z - prev.z);
    while (out.length < count && step > 0 && far + step >= gap * (out.length + 1)) {
      const k = (gap * (out.length + 1) - far) / step;
      out.push({ x: prev.x + (p.x - prev.x) * k, y: prev.y + (p.y - prev.y) * k, z: prev.z + (p.z - prev.z) * k, a: p.a });
    }
    far += step; prev = p;
    if (out.length >= count) break;
  }
  return out;                                                  // (those not yet behind: on the leader, not shown)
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
  return !f ? x.i.some((i) => S.used.has(i)) : x.flag ? ((f.save.state || {}).taken || []).includes(x.flag) : m4Searched(S.id, x.i);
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
const M4_ACT_ICON = "M4 12a8 8 0 0 1 13.7-5.6L20 8.5M20 4v4.5h-4.5M20 12a8 8 0 0 1-13.7 5.6L4 15.5M4 20v-4.5h4.5";
// the places explored, in the order of the story, what each one holds (hub/maps4.py holds) and what a journal took of it; with nothing in it: once its map is explored
function m4Sites() {
  const M = GL.data.maps4, f = glFile(), took = new Set(((f && f.save.state) || {}).taken || []), wild = new Set(gpZones().flatMap((z) => z.maps || [])), first = (g) => Math.min(...Object.values(g.story), 1e9);
  return M.groups.filter((g) => g.maps.some((m) => m4Explored(m.id))).sort((a, b) => first(a) - first(b)).map((g) => {
    const id = g.maps[0].id, c = id[0], all = new Map(), have = {};      // (one container for a place's states: the same flag)
    for (const m of g.maps) (M.holds[m.id] || []).forEach(([kind, flag, ...i], n) => { if (flag || m4Explored(m.id)) all.set(flag || m.id + n, [kind, flag ? took.has(flag) : m4Searched(m.id, i)]); });
    for (const [kind, got] of all.values()) { const h = (have[kind] = have[kind] || [0, 0]); h[0] += got; h[1]++; }
    return { id, name: m4Place(id), icon: c === "c" ? "castle" : c === "m" || c === "h" ? "town" : c === "t" || c === "z" ? "tower" : c === "d" || g.maps.some((m) => wild.has(m.id)) ? "cave" : "place",      // (the game's own letters)
      to: g.maps.find((m) => m4Explored(m.id)).id, world: (M.outside[id] || [])[0], have: glHold([have]) };
  });
}
function m4Side(id) {
  const n = m4World(id), sites = id ? m4Sites() : [], here = id && n < 0 ? (m4Group(id) || { maps: [{}] }).maps[0].id : null;
  glMapSide({ menus: [[t("gl.site.adventure"), glFileMenu()], [t("gl.maps"), m4Menu(id)], ["", id && m4StoryMenu()]], sites, here, go: (to) => m4Go(to), at: n < 0 ? sites.find((s) => s.id === here) : { name: m4Name(id), have: glHold(sites.filter((s) => s.world === n).map((s) => s.have)) } });
  const box = $("gl-side");
  box.querySelector(".glmsel").onchange = (ev) => m4Go(ev.target.value);
  const file = box.querySelector(".glsave");
  if (file) file.onchange = () => { GL.source = file.value; M4.key = null; GL.mapId = null; m4Show(true); };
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
  const id = [GL.mapId, me && me.map, m4Story() && m4Story().start, "world0", ...m4All().map((m) => m.id)].find(can);
  if (!id) { m4None(box); return; }
  const want = (M4.want = {}), other = GL.mapId !== id || !M4.shown || M4.shown.id !== id;
  GL.mapId = id;
  if (!box.contains(M4.cv)) { box.innerHTML = skeleton.block(); m4Unbind(box); }
  let S = null, moment = M4_LATER;
  const told = m4Moment(id, at), here = () => M4.want === want && GL.kind === "maps" && box.isConnected;
  try { const p = Promise.all([m4Load(id), Promise.race([told, new Promise((ok) => setTimeout(ok, 600, M4_LATER))])]); await busy(box, p); [S, moment] = await p; } catch (e) { if (M4.want === want) { box.innerHTML = ""; toast(e.message, true); } return; }
  if (!here()) return;
  const show = (m, anew) => {
    if (S.world >= 0) m4WorldReset(S, m);
    else { if (other || !S.obj || S.moment !== m || S.of !== M4.key) m4Reset(S, m); S.of = M4.key; }
    m4Draw(S, anew, at);
  };
  show(moment === M4_LATER ? (S.of === M4.key && !other && S.moment) || null : moment, fresh || other);
  if (moment === M4_LATER) told.then((m) => { if (m && here()) show(m, !!glFile()); });      // (the engine still starting: the map as its files have it, meanwhile)
}
// to another map: its sound, through black; Libre's party goes there, a journal's stays where its save has it
async function m4Go(id, at, sound) {
  if (!id || !m4Has(id) || !m4Explored(id) || M4.going) return;
  M4.going = true;
  const black = document.querySelector("#gl-grid .glblack"), slow = $("app").dataset.motion !== "reduced";
  if (sound) glSound(sound);
  if (m4World(id) < 0) m4Files(id).catch(() => {});            // (read during the fade)
  m4Moment(id, at);
  if (black && slow) { black.hidden = false; await black.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 160, fill: "forwards" }).finished.catch(() => {}); }
  M4.run = null; M4.view.at = null;
  GL.mapId = id;
  if (!glFile()) M4.free.map = null;                          // (placed by the map: m4Draw)
  try { await m4Show(true, at); } finally { M4.going = false; }
  const now = document.querySelector("#gl-grid .glblack");
  if (now && slow) { now.hidden = false; now.animate([{ opacity: 1 }, { opacity: 0 }], { duration: 200 }).finished.then(() => (now.hidden = true), () => {}); } else if (now) now.hidden = true;
}
function m4Music(S) {
  const heard = S.moment && S.moment.music, n = heard && !(S.world >= 0 && M4.me && M4.me.map === S.id && (M4.me.ship || (!glFile() && m4Chosen().air))) ? heard : S.world >= 0 ? (M4.me && M4.me.map === S.id && !glFile() && m4Chosen().air ? M4_BALLOON_MUSIC : M4.me && M4.me.ship && m4Own().sail ? m4Own().sail : heard || (m4Four() ? M4_WORLD_MUSIC[m4Chapter()] || M4_WAGON_MUSIC : null)) : S.stage.music[m4Night() ? 1 : 0];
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
// what draws a map: V where one looks (at, its lean), ease how close and turned, size() its room on the screen; o: its people, line() the
// party ([sheet, place], its leader first), near() who they step aside for; a world: fog, what is explored (none: all of it), lit(a place)
function m4Painter(S, V, ease, size, o) {
  const gl = M4.gl, world = S.world >= 0, batch = new Map();
  const cam = {};
  const look = () => {
    const [w, h] = size();
    if (world) { cam.k = h / M4_WVIEW * ease.zoom; return; }
    const y = ease.yaw * M4_TWO, ct = Math.cos(V.tilt), sn = Math.sin(V.tilt), D = M4_DIST / ease.zoom;
    cam.right = [Math.cos(y), 0, Math.sin(y)]; cam.flat = [-Math.sin(y), 0, Math.cos(y)];
    cam.ahead = [cam.flat[0] * ct, -sn, cam.flat[2] * ct]; cam.up = [cam.flat[0] * sn, ct, cam.flat[2] * sn];
    const lean = V.tilt - M4_TILT, cl = Math.cos(lean), sl = Math.sin(lean);      // (the upright panels: they lean with the sight)
    cam.up1 = [cam.flat[0] * sl, cl, cam.flat[2] * sl]; cam.ahead1 = [cam.flat[0] * cl, -sl, cam.flat[2] * cl];
    const eye = [0, 1, 2].map((j) => [V.at.x, V.at.y, V.at.z][j] - cam.ahead[j] * D + cam.up[j] * M4_RISE);
    const n = Math.max(0.5, D - 60), F = D + 120, p = 1 / Math.tan(M4_FOV / 2), a = w / h, dot = (u) => u[0] * eye[0] + u[1] * eye[1] + u[2] * eye[2];
    const R = cam.right, U = cam.up, A = cam.ahead, A2 = (F + n) / (n - F), B2 = 2 * F * n / (n - F);
    cam.vp = [p / a * R[0], p * U[0], -A2 * A[0], A[0], p / a * R[1], p * U[1], -A2 * A[1], A[1], p / a * R[2], p * U[2], -A2 * A[2], A[2], -p / a * dot(R), -p * dot(U), A2 * dot(A) + B2, -dot(A)];
    cam.upp = 2 * D * Math.tan(M4_FOV / 2) / h;             // (units a pixel, where one looks)
  };
  const screen = (x, y, z) => {
    const [w, h] = size(), m = cam.vp, q = m[3] * x + m[7] * y + m[11] * z + m[15];
    return [((m[0] * x + m[4] * y + m[8] * z + m[12]) / q * 0.5 + 0.5) * w, (0.5 - (m[1] * x + m[5] * y + m[9] * z + m[13]) / q * 0.5) * h, q > 0];
  };
  const onWorld = (x, y) => { const [w, h] = size(); return [w / 2 + (x - V.at.x) * cam.k, h / 2 + (y - V.at.y) * cam.k]; };      // (a point of a world on the screen)
  const quad = (tex, pts, uv, d, o = 1) => { let b = batch.get(tex); if (!b) batch.set(tex, (b = [])); b.push([pts, uv, d, o]); };
  const cell = (s, a, frame) => {                             // (a sheet's cell: its way seen from here, its step)
    const r = ((a - (world ? 0 : ease.yaw)) % 1 + 1) % 1, row = s.rows === 8 ? (12 - Math.round(r * 8)) % 8 : [2, 1, 0, 3][Math.round(r * 4) % 4], iw = s.img.width, ih = s.img.height;
    if (s.n > 3) { const i = row * 7 + frame % 7, x = i % 12 * 40, y = Math.floor(i / 12) * 40; return [x / iw, y / ih, (x + 40) / iw, (y + 40) / ih]; }      // (DQ IV's ship)
    const x = frame % s.n * s.dx, y = (row + 1) * s.dy;
    return [x / iw, (y - s.h) / ih, (x + s.w) / iw, y / ih];
  };
  const shade = (p) => {                                      // (a character's shadow)
    if (world) { const [sx, sy] = onWorld(p.x, p.y), w = 10 * cam.k, h = 4.8 * cam.k; quad(M4.shadow, [[sx - w, sy - h, 0], [sx + w, sy - h, 0], [sx + w, sy + h, 0], [sx - w, sy + h, 0]], [0, 0, 1, 1], 0); return; }
    const R = cam.right, G = cam.flat, A = cam.ahead, c = [p.x - A[0] * 0.25, p.y + 0.0625 - A[1] * 0.25, p.z - A[2] * 0.25], at = (i, j) => [c[0] + R[0] * i + G[0] * j, c[1], c[2] + R[2] * i + G[2] * j];
    quad(M4.shadow, [at(-0.347, 0.206), at(0.347, 0.206), at(0.347, -0.206), at(-0.347, -0.206)], [0, 0, 1, 1], 0, p.o);
  };
  // (pixel perfect: a character's pixel a whole number of the screen's, on them, at any depth)
  const sprite = (h, p, frame, big = 1) => {
    const s = m4Sheet(h), dpr = M4.cv.width / size()[0], on = (v) => Math.round(v * dpr) / dpr;
    if (!s.tex) return;
    if (world) {
      const [sx, sy] = onWorld(p.x, p.y).map(on), k = glWhole(1, cam.k * big) * cam.k * big;
      const w = s.w * k, hh = s.h * k, uv = cell(s, p.a, frame), top = sy - hh;      // (its feet on its point)
      quad(s.tex, [[sx - w / 2, top, 0], [sx + w / 2, top, 0], [sx + w / 2, top + hh, 0], [sx - w / 2, top + hh, 0]], uv, 0);
      return;
    }
    const m = cam.vp, one = size()[1] / 2 / Math.tan(M4_FOV / 2) / (m[3] * p.x + m[7] * p.y + m[11] * p.z + m[15]);      // (pixels a unit, where it stands)
    const uv = cell(s, p.a, frame), z = glWhole(big * (p.s || 1), one * M4_PIXEL) * M4_PIXEL, w = s.w / 2 * z, hh = s.h * z, R = cam.right, U = cam.up;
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
        F[o] = p[c][0]; F[o + 1] = p[c][1]; F[o + 2] = p[c][2]; F[o + 3] = c === 1 || c === 2 ? uv[2] : uv[0]; F[o + 4] = c > 1 ? uv[3] : uv[1];
        B.fill(255, at_ * 40 + 20, at_ * 40 + 24); B[at_ * 40 + 23] = op * 255;
        F[o + 6] = d ? (c > 1 ? 0.333 : 1.17) : 0; F[o + 9] = d ? 3 : 0;
        at_++;
      }
    }
    gl.bindVertexArray(M4.spriteVao); gl.bindBuffer(gl.ARRAY_BUFFER, M4.spriteBuf); gl.bufferData(gl.ARRAY_BUFFER, data, gl.STREAM_DRAW);
    for (const [tex, first, count] of ranges) { gl.bindTexture(gl.TEXTURE_2D, tex); gl.drawArrays(gl.TRIANGLES, first, count); }
    batch.clear();
  };
  // a map's scenery, as the game shows it from here (a wall, a roof: only its front)
  const scene = () => {
    const u = M4.prog.u;
    gl.enable(gl.DEPTH_TEST); gl.depthFunc(gl.LEQUAL); gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA); gl.frontFace(gl.CW); gl.cullFace(gl.BACK);
    gl.useProgram(M4.prog.p);
    gl.uniformMatrix4fv(u.vp, false, cam.vp); gl.uniform3fv(u.right, cam.right); gl.uniform3fv(u.up, cam.up); gl.uniform3fv(u.ahead, cam.ahead); gl.uniform3fv(u.up1, cam.up1); gl.uniform3fv(u.ahead1, cam.ahead1); gl.uniform1i(u.tex, 0);
  };
  const paint = (which, tint) => {
    const u = M4.prog.u;
    gl.bindVertexArray(S.vao); gl.enable(gl.CULL_FACE); gl.enable(gl.POLYGON_OFFSET_FILL);
    S.head.groups.forEach((g, n) => {
      if ((g.blend ? (g.late ? 2 : 1) : 0) !== which || !g.runs.length) return;
      if (which) { gl.enable(gl.BLEND); gl.depthMask(g.z); gl.uniform1f(u.cut, 0.004); } else { gl.disable(gl.BLEND); gl.depthMask(true); gl.uniform1f(u.cut, 0.5); }
      gl.polygonOffset(0, -4 * n);
      gl.uniform3fv(u.tint, g.lit ? [1, 1, 1] : tint);
      gl.bindTexture(gl.TEXTURE_2D, S.textures[g.pam ? g.pam[2][g.pam[1] >= 1 && g.pam[1] !== S.event ? 0 : Math.min(S.palettes[g.pam[0]] ? S.palettes[g.pam[0]].k : 0, g.pam[2].length - 1)] : g.t]);
      for (const [i, first, count, live] of g.runs) { gl.bindVertexArray(live ? S.vaoLive : S.vao); gl.uniformMatrix4fv(u.obj, false, i < 0 ? M4_ID : S.obj[i].m); gl.drawArrays(gl.TRIANGLES, first, count); }
    });
    gl.uniformMatrix4fv(u.obj, false, M4_ID); gl.disable(gl.CULL_FACE); gl.disable(gl.POLYGON_OFFSET_FILL); gl.uniform3f(u.tint, 1, 1, 1); gl.enable(gl.BLEND);
  };
  // whether nothing of the map shows at a point (from the middle): its scenery drawn on that point alone
  const nothing = ([x, y]) => {
    const [w, h] = size(), cw = M4.cv.width, chh = M4.cv.height, at = [Math.floor((x / w + 0.5) * cw), Math.floor((0.5 - y / h) * chh)], got = new Uint8Array(4);
    if (S.dirty) m4Runs(S);
    if (!M4.point) {
      M4.point = gl.createFramebuffer();
      gl.bindFramebuffer(gl.FRAMEBUFFER, M4.point);
      gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, m4Texture(gl, () => gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, 1, 1, 0, gl.RGBA, gl.UNSIGNED_BYTE, null)), 0);
    }
    gl.bindFramebuffer(gl.FRAMEBUFFER, M4.point); gl.viewport(-at[0], -at[1], cw, chh); gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT);
    scene();
    for (const which of [0, 1, 2]) paint(which, [1, 1, 1]);
    gl.readPixels(0, 0, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, got);
    gl.bindFramebuffer(gl.FRAMEBUFFER, null);
    return !got[3];
  };
  const draw = (now, dt) => {
    const dpr = Math.min(2, window.devicePixelRatio || 1), [w, h] = size(), cw = Math.max(1, Math.round(w * dpr)), chh = Math.max(1, Math.round(h * dpr));
    if (M4.cv.width !== cw || M4.cv.height !== chh) { M4.cv.width = cw; M4.cv.height = chh; }
    gl.viewport(0, 0, cw, chh);
    const step = [0, 1, 2, 1][Math.floor(now / 180) % 4], u = M4.prog.u, tint = (S.moment && S.moment.tint) || [1, 1, 1];
    if (world) {
      const q = M4.wprog.u, places = [...S.places].sort((a, b) => a.y - b.y);
      const land = (fog, lens, lit) => {                      // (its tiles, then its places)
        gl.disable(gl.DEPTH_TEST); gl.disable(gl.BLEND);
        gl.useProgram(M4.wprog.p); gl.bindVertexArray(M4.empty);
        [[S.tiles, q.tiles], [S.kinds, q.kinds], [M4.atlas[S.w.atlas], q.atlas]].forEach(([tex, at_], i) => { gl.activeTexture(gl.TEXTURE0 + i); gl.bindTexture(gl.TEXTURE_2D, tex); gl.uniform1i(at_, i); });
        gl.activeTexture(gl.TEXTURE0);
        gl.uniform2f(q.view, cw, chh); gl.uniform2f(q.mid, V.at.x, V.at.y); gl.uniform2f(q.size, S.w.w, S.w.h); gl.uniform1f(q.scale, cam.k * dpr);
        gl.uniform1i(q.beat, Math.floor(now / 1000 * 30 / 17)); gl.uniform1i(q.veiled, fog ? 1 : 0); gl.uniform1i(q.still, m4Four() ? 0 : 1); gl.uniform3fv(q.tint, tint); gl.uniform3fv(q.veil, o.veil || [0, 0, 0]);
        gl.uniform3fv(q.lens, lens ? [lens[0] * dpr, chh - lens[1] * dpr, GL_LENS * dpr] : [0, 0, 0]);
        gl.drawArrays(gl.TRIANGLES, 0, 3);
        gl.useProgram(M4.prog.p); gl.enable(gl.BLEND); gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA); gl.disable(gl.CULL_FACE);
        gl.uniformMatrix4fv(u.vp, false, [2 / w, 0, 0, 0, 0, -2 / h, 0, 0, 0, 0, 1, 0, -1, 1, 0, 1]); gl.uniformMatrix4fv(u.obj, false, M4_ID); gl.uniform1f(u.cut, 0.05); gl.uniform1i(u.tex, 0); gl.uniform3fv(u.tint, tint);
        for (const p of places) {
          const r = S.w.icons[p.icon], tex = M4.atlas[S.w.symbols], side = tex.size;
          if (!r || !lit(p)) continue;
          const [sx, sy] = onWorld(p.x - (p.w >> 1) - 1, p.y - p.h), y0 = side - r[1], x1 = sx + r[2] * cam.k, y1 = sy + r[3] * cam.k;
          quad(tex, [[sx, sy, 0], [x1, sy, 0], [x1, y1, 0], [sx, y1, 0]], [r[0] / side, y0 / side, (r[0] + r[2]) / side, (y0 + r[3]) / side], 0);
        }
        flush();
      };
      if (M4.lens) land(false, null, () => true);             // (the magnifier: the whole of it first, then what is explored around the glass)
      land(o.fog, M4.lens, o.lit);
      gl.uniform3f(u.tint, 1, 1, 1); gl.uniform1f(u.cut, 0);
      const l = o.line(), left = S.moment ? S.moment.people.filter((p) => !l.some(([h_]) => h_ === p.h) && (!o.fog || o.fog[(p.y >> 4) * S.w.w + (p.x >> 4)])).map((p) => [p.h, p]) : [], all = [...l, ...left].sort((a, b) => a[1].y - b[1].y);      // (its ship, its balloon, where they were left)
      for (const [hh, p] of all) if (hh !== m4Own().ship) shade(p);
      flush(); gl.uniform1f(u.cut, 0.05);
      for (const [hh, p] of all) { sprite(hh, hh === M4_BALLOON && l.some((x) => x[1] === p) ? { ...p, y: p.y - 10 } : p, hh === m4Own().ship ? Math.floor(now / 160) : step, hh === M4_BALLOON ? 1.3 : 1); flush(); }
      return;
    }
    if (S.dirty) m4Runs(S);
    m4Beat(S, dt);
    const sky = S.moment && S.moment.top ? [S.moment.top, S.moment.bottom] : [S.head.background || [0, 0, 0], S.head.background || [0, 0, 0]], k = M4.sprog.u;
    gl.disable(gl.DEPTH_TEST); gl.disable(gl.BLEND); gl.disable(gl.CULL_FACE); gl.depthMask(true); gl.clear(gl.DEPTH_BUFFER_BIT);
    gl.useProgram(M4.sprog.p); gl.bindVertexArray(M4.empty); gl.uniform3fv(k.top, sky[0]); gl.uniform3fv(k.bottom, sky[1]); gl.uniform1f(k.high, chh); gl.drawArrays(gl.TRIANGLES, 0, 3);
    scene();
    paint(0, tint); paint(1, tint);
    const l = o.line();
    gl.depthMask(false); gl.uniform1f(u.cut, 0);
    const near = o.near();
    for (const p of o.people) { m4Stroll(S, p, dt, near); if (p.shadow && !p.lying) shade(p); }
    for (const [, p] of l) shade(p);
    flush();
    gl.depthMask(true); gl.uniform1f(u.cut, 0.05);
    for (const p of o.people) sprite(p.h, p, step);
    for (const [hh, p] of l) sprite(hh, p, step);
    flush();
    paint(2, tint);
    gl.depthMask(true);
  };
  M4.again = () => draw(performance.now(), 0);               // (what it shows drawn once more: a copy of the page, app.js holdSnap)
  return { cam, look, screen, onWorld, draw, nothing };
}
// a place of a map alone, as the game shows it, with who is there at a chapter (a minigame's sheet: minigames.js; a shop: shops.js): what draws it at `zoom` in a room (size())
function m4Spot(S, chapter, who, zoom, size) {
  m4Reset(S, null); S.of = M4.shown = null;                   // (the Maps tab draws its own again)
  const far = (p) => Math.hypot(p.x - who.x, p.z - who.z), all = (S.stage.people[chapter] || []).filter((p) => far(p) < 9 && (far(p) < 0.1 || (far(p) > (who.cast ? 3 : 0.8) && !p.when.length))).concat((who.cast || []).map(([h, x, y, z, d]) => ({ h, x, y, z, d })));
  const people = all.map((p) => { const y = S.floor(p.x, p.z, p.y + 0.2); return m4One({ h: p.h, x: p.x, y: y === null ? p.y : y, z: p.z, a: p.d / 4 }, null); });
  return { map: S, people, ...m4Painter(S, { at: { x: who.x, y: who.y + 0.5, z: who.z - 0.5 }, tilt: M4_TILT }, { zoom, yaw: 0 }, size, { people, line: () => [], near: () => null }) };
}
async function m4Scene(box, id, chapter, who) {
  const want = (M4.want = {}), run = (M4.run = {}), here = () => M4.want === want && box.isConnected;
  glMusic(null);                                              // (the maps' own, left)
  let S;
  try { m4Gl(); await m4Worlds(); S = await m4Load(id); } catch (e) { return; }      // (its sheet without its picture)
  if (!here()) return;
  let wide = [box.clientWidth, box.clientHeight], last = performance.now();
  const P = m4Spot(S, chapter, who, 1.4, () => wide);
  box.prepend(M4.cv);
  const tick = (now) => {
    if (M4.run !== run || !M4.cv.isConnected) return;
    wide = [box.clientWidth, box.clientHeight];
    P.look(); P.draw(now, Math.min(0.1, (now - last) / 1000));
    last = now;
    requestAnimationFrame(tick);
  };
  tick(last);
}
// the same, still, in a canvas of its own, kept (a page shows many of them), a pixel of the game two of the page's or so
async function m4Shot(box, id, chapter, who) {
  const size = [box.clientWidth, box.clientHeight], key = [GL.key, id, chapter, who.x, who.z, ...size, devicePixelRatio].join("|"), here = () => box.isConnected && !M4.cv.isConnected;
  if (!M4.shots.has(key)) {
    let P;
    try { m4Gl(); P = m4Spot(await m4Load(id), chapter, who, glWhole(2) / (size[1] / (2 * M4_DIST * Math.tan(M4_FOV / 2) / M4_PIXEL)), () => size); } catch (e) { return; }      // (the shop without its picture)
    await Promise.all(P.people.map((p) => m4Sheet(p.h).ready));
    if (!here()) return;
    m4Reset(P.map, null); P.look(); P.draw(0, 0);             // (as it is at first, whatever was drawn meanwhile)
    const cv = document.createElement("canvas");
    cv.width = M4.cv.width; cv.height = M4.cv.height; cv.getContext("2d").drawImage(M4.cv, 0, 0);
    M4.shots.set(key, cv);
  }
  if (box.isConnected) box.replaceChildren(M4.shots.get(key));
}
// A battle's scenery, seen as in the game (GL.data.battle.camera: its screen's w x h pixels) at k pixels of the page one of the game's, the
// point where the monsters stand (feet) at `at` in the box -> {show, look: seen from another camera of the game's, the one at rest without one}, or null (no 3D here)
async function m4Battle(box, id, k, at) {
  const want = (M4.want = {}), run = (M4.run = {}), B = GL.data.battle, size = () => [box.clientWidth, box.clientHeight];
  glMusic(null);                                              // (the maps' own, left)
  let S;
  try { S = await m4Load(id); } catch (e) { return null; }
  if (M4.want !== want || !box.isConnected) return null;
  const [w, h] = size(), kx = B.w * k / w, ky = B.h * k / h, dx = 2 * (at[0] - B.feet[0] * k) / w + kx - 1, dy = 1 - ky - 2 * (at[1] - B.feet[1] * k) / h;
  const seen = (m) => m.map((v, i) => (i % 4 === 0 ? v * kx + m[i + 3] * dx : i % 4 === 1 ? v * ky + m[i + 2] * dy : v));
  const still = m4Still(box, S, seen(B.camera), run);
  return { show: still.show, look: (m) => still.look(seen(m || B.camera)) };
}
// a map alone in a box, seen from a camera of the game's (vp: its matrix, column by column), its colours those of `moment`; M4.run === run: still the one asked -> {show, look: from another one}
function m4Still(box, S, vp, run, moment = null) {
  m4Reset(S, moment); S.of = M4.shown = null;                   // (the Maps tab draws its own again)
  const P = m4Painter(S, { at: { x: 0, y: 0, z: 0 }, tilt: 0 }, { zoom: 1, yaw: 0 }, () => [box.clientWidth, box.clientHeight], { people: [], line: () => [], near: () => null }), c = P.cam;
  c.vp = vp;
  c.right = [1, 0, 0]; c.up = c.up1 = [0, 1, 0]; c.ahead = c.ahead1 = [0, 0, 1];
  const moves = S.head.palettes.length || S.colours.some(Boolean) || S.obj.some((o) => o.motion || o.seq);
  return {
    show() {
      let last = performance.now();
      box.prepend(M4.cv);
      const tick = (now) => {
        if (M4.run !== run || !M4.cv.isConnected) return;
        if (now - last > 30 || now === last) { P.draw(now, Math.min(0.1, (now - last) / 1000)); last = now; }      // (at the game's own pace)
        if (moves) requestAnimationFrame(tick);
      };
      tick(last);
    },
    look(m) { if (M4.run === run) { c.vp = m; P.draw(performance.now(), 0); } } };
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
    Object.assign(me, p, { map: S.id, trail: null, ship: false, armed: false, since: performance.now() });
  }
  const here = !!me && me.map === S.id, party = here ? m4Party(S) : [];
  if (here && f && S.moment && S.moment.me && me.led !== S.moment) { const [x, y, z, way] = S.moment.me; Object.assign(me, world ? { x, y } : { x, y, z }, { a: way, led: S.moment, trail: null }); }      // (the game's own: a scene as it starts)
  if (here && f && !world) { const y = S.floor(me.x, me.z, me.y + 0.3); if (y !== null) me.y = y; }
  if (here && world && f) me.ship = !m4Can(S.w, me.x, me.y, 1) && m4Can(S.w, me.x, me.y, 2);
  if (fresh || !V.at) { V.at = null; V.yaw = 0; V.tilt = M4_TILT; }
  const from = world && at != null && S.w.places.find((p) => p.id === (at & 0xFFF));      // (the place one comes from: in the middle)
  const start = from ? { x: from.x, y: from.y - from.h / 2 } : here ? me : world ? { x: S.w.w * 8, y: S.w.h * 8 } : m4Arrival(S, at);
  if (!V.at) V.at = world ? { x: start.x, y: start.y } : { x: start.x, y: start.y, z: start.z };
  const people = world ? [] : m4People(S), acts = world ? [] : (S.acts = f ? [] : m4Acts(S));
  const fog = world && f && !m4Won(f) ? m4SeenTiles(S.world) : null;
  if (world) {                                                // (its kinds, with what was explored)
    const k = Uint8Array.from(S.w.kinds, (v, i) => v | (!fog || fog[i] ? 128 : 0));
    gl.bindTexture(gl.TEXTURE_2D, S.kinds); gl.pixelStorei(gl.UNPACK_ALIGNMENT, 1);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.R8UI, S.w.w, S.w.h, 0, gl.RED_INTEGER, gl.UNSIGNED_BYTE, k);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.NEAREST); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.NEAREST);
  }
  const lit = (p) => !fog || fog[((p.y - 4) >> 4) * S.w.w + (p.x >> 4)];
  const hots = world ? m4Places(S).filter((p) => p.map && m4Has(p.map) && m4Explored(p.map) && lit(p)) : S.ways.filter((w) => m4Has(m4To(w)) && m4Explored(m4To(w)));
  const things = world ? [] : [...S.stage.things.filter((x) => x.kind !== "door"), ...people.filter((p) => p.svc.length).map((p) => ({ kind: "svc", p }))];
  const twice = (h, i) => hots.some((o, j) => j < i && Math.abs(o.x - h.x) < 160 && Math.abs(o.y - h.y) < 16 && m4Place(o.map) === m4Place(h.map));      // (both ends of a passage: its name once)
  const tool = (cls, icon, name, more = "") => `<button type="button" class="btn icon ghost ${cls}"${more} title="${esc(t(name))}" aria-label="${esc(t(name))}">${glIcon(icon, 18)}</button>`;
  const tools = [world ? "" : tool("m4turn", "M4 4v6h6M4.5 10A8.5 8.5 0 1 1 4 15", "gl.map4.turn", ' data-d="-1"') + tool("m4turn", "M20 4v6h-6M19.5 10A8.5 8.5 0 1 0 20 15", "gl.map4.turn", ' data-d="1"') + glRevealButton(), acts.length ? tool("m4acts", M4_ACT_ICON, "gl.map4.acts", ` aria-pressed="${m4ActsOn()}"`) : "",
    !f && m4Story().choice.length ? tool("m4who", M4_WHO_ICON, "gl.map4.who") : "", glWalkButton()];
  box.innerHTML = `<div class="glmlabels m4labels">${hots.map((h, i) => {
      const name = world ? m4PlaceOn(h.map, S.world) : m4Name(m4To(h));
      return world ? `<button type="button" class="glhot m4place${m4Named(h.map) && !twice(h, i) ? "" : " dim"}" data-i="${i}" aria-label="${esc(name)}"><span class="m4tag">${esc(name)}</span></button>` : `<button type="button" class="m4way" data-i="${i}" title="${esc(name)}" aria-label="${esc(name)}">${glIcon("M12 4v13M6.5 11.5 12 17l5.5-5.5", 14)}</button>`;
    }).join("")}${things.map((x, i) => `<button type="button" class="glchest m4thing" data-i="${i}" aria-label="${esc(x.p ? x.p.svc.map(glSvcTitle).join(", ") : t("gl.block.chest"))}"><span class="glrv" aria-hidden="true"></span></button>`).join("")}${acts.map((x, i) => `<button type="button" class="m4way m4act" data-i="${i}" title="${esc(t("gl.map4.act"))}" aria-label="${esc(t("gl.map4.act"))}" hidden>${glIcon(M4_ACT_ICON, 12)}</button>`).join("")}<div class="win w-dq glpop m4pop" hidden></div></div><div class="glblack" hidden></div>
    ${glMapBar(!!fog, tools.join(""))}${glMapKey(!f ? [] : fog ? ["veil"] : S.stage && S.stage.things.some((x) => x.kind !== "door") ? ["left", "taken"] : [])}`;
  box.prepend(M4.cv);
  glGameFont();
  m4Side(S.id);
  m4Music(S);
  [...Object.values(M4_SOUND), ...(world ? [] : Object.values(S.stage.sounds).map(m4Noise))].forEach(glFetchSound);
  if (!world) m4Ahead(hots.map(m4To)); else if (at != null || here) m4Ahead(hots.map((p) => [Math.hypot(p.x - start.x, p.y - start.y), p.map]).sort((a, b) => a[0] - b[0]).slice(0, 3).map((x) => x[1]));
  const spots = [...box.querySelectorAll(world ? ".m4place" : ".m4way:not(.m4act)")], chestEls = [...box.querySelectorAll(".m4thing")], actEls = [...box.querySelectorAll(".m4act")], pop = box.querySelector(".glpop");
  const zv = box.querySelector(".glzv");
  let wide = [box.clientWidth, box.clientHeight];
  const size = () => wide;                                    // (read once a picture: each reading has the page laid out again)
  // --- the sight ---
  const zk = world ? "wzoom" : "zoom", zMin = () => (world ? Math.min(0.25, size()[1] / (S.w.h * 16) / (size()[1] / M4_WVIEW)) : 0.2), zMax = 4;
  const one = () => size()[1] / (world ? M4_WVIEW : 2 * M4_DIST * Math.tan(M4_FOV / 2) / M4_PIXEL);      // (pixels of the page one of the game's takes at a zoom of 1: glWhole)
  V[zk] = glWhole(Math.max(zMin(), Math.min(zMax, V[zk])), one());
  const ease = { zoom: V[zk], yaw: V.yaw };                   // (what is shown goes to what is asked)
  const { cam, look, screen, onWorld, draw, nothing } = m4Painter(S, V, ease, size, { people, line: () => line(), near: () => (here ? me : null), fog, lit, veil: fog && m4Rgb(glVeil()) });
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
  let resting = 0;                                            // (the zoom left alone: pixel perfect)
  const zoomTo = (z, p) => { V[zk] = Math.max(zMin(), Math.min(zMax, z)); hold = p || null; clearTimeout(resting); resting = setTimeout(() => { if (M4.run === run) V[zk] = glWhole(V[zk], one()); }, 180); };
  const shift = (dx, dy) => {
    if (world) { V.at.x -= dx / cam.k; V.at.y -= dy / cam.k; } else {
      const u = cam.upp, s = Math.max(0.3, Math.sin(V.tilt));
      V.at.x += -cam.right[0] * dx * u + cam.flat[0] * dy * u / s; V.at.z += -cam.right[2] * dx * u + cam.flat[2] * dy * u / s;
    }
    clamp();
  };
  const pan = (dx, dy) => { M4.follow = false; shift(dx, dy); };
  const home = () => { V[zk] = glWhole(1, one()); hold = null; V.yaw = Math.round(V.yaw); V.tilt = M4_TILT; if (here) M4.follow = true; };
  // the sight on the party: joined smoothly, then exactly on it (a step's height smoothly)
  let far = null;
  const follow = (calm) => {
    if (!here || !M4.follow) { far = null; return; }
    const axes = world ? ["x", "y"] : ["x", "y", "z"];
    far = axes.map((k, i) => (far && (world || k !== "y") ? far[i] : V.at[k] - me[k]) * (1 - calm));
    axes.forEach((k, i) => (V.at[k] = me[k] + far[i]));
  };
  M4.follow = here && W.on && !from;
  box.querySelectorAll("[data-z]").forEach((b) => (b.onclick = () => zoomTo(glZoomStep(V[zk], +b.dataset.z, one()))));
  zv.onclick = () => zoomTo(glWhole(1, one()));
  box.querySelector(".mphome").onclick = home;
  box.querySelectorAll(".m4turn").forEach((b) => (b.onclick = () => { V.yaw = Math.round(V.yaw * 8 + +b.dataset.d) / 8; }));
  const middle = (ev) => { const r = box.getBoundingClientRect(); return [ev.clientX - r.left - r.width / 2, ev.clientY - r.top - r.height / 2]; };
  box.onwheel = (ev) => { if (!ev.target.closest(".mpbar, .mpkey, .glpop")) wheelView(ev, (k) => zoomTo(V[zk] * k, middle(ev)), pan); };
  let drag = null, over = null, asked = 0;
  // the outside of a map (nothing of it under the pointer): back on its world, where it is
  const out = !world && ((o) => o && m4Explored("world" + o[0]) && o)(GL.data.maps4.outside[S.id]);
  const outside = (on) => { if (box.classList.contains("m4out") === on) return; box.classList.toggle("m4out", on); box.title = on ? m4Name("world" + out[0]) : ""; };
  const own = ".mpbar, .mpkey, .glhot, .m4way, .glchest, .glpop";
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
    if (d.wheel) V.yaw = Math.round(V.yaw); else if (open) close(); else if (ev.type === "pointerup" && ev.button === 0 && out && nothing(middle(ev))) m4Go("world" + out[0], 0x7000 | out[1], M4_SOUND.exit);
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
  const tell = (x) => { if (glRevealOn()) show(x.p ? x.p.svc.map(m4SvcCard).join("") : `<p>${esc(m4ThingText(x))}</p>`, x); };
  const actOf = (x) => acts.find((a) => a.kind === "open" && x.i && a.i.some((i) => x.i.includes(i)));
  const change = (a) => { m4Act(S, a, here ? me : null); marks(); };
  const use = (x) => { if (open === x) return close(); close(); const a = !f && !x.p && actOf(x); if (a && !m4Opened(S, a)) change(a); tell(x); };
  actEls.forEach((b, i) => (b.onclick = () => { b.blur(); change(acts[i]); }));
  chestEls.forEach((b, i) => (b.onclick = () => use(things[i])));
  const marks = () => {
    const on = glRevealOn();
    box.classList.toggle("gljournal", !!f);
    chestEls.forEach((b, i) => {
      const x = things[i], now = !x.p && m4Taken(S, x) ? "taken" : on ? "unknown" : "left";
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
  const walkBtn = box.querySelector(".glwalkbtn"), whoBtn = box.querySelector(".m4who"), actsBtn = box.querySelector(".m4acts");
  if (actsBtn) actsBtn.onclick = () => { store("hub.gallery.m4acts", m4ActsOn() ? "0" : "1"); actsBtn.setAttribute("aria-pressed", m4ActsOn()); actsBtn.blur(); marks(); };
  if (walkBtn) walkBtn.onclick = () => { W.on = !W.on; M4.keys.clear(); walkBtn.setAttribute("aria-pressed", W.on); if (W.on) M4.follow = true; walkBtn.blur(); };
  if (whoBtn) whoBtn.onclick = () => m4Who(whoBtn, S);
  W.act = () => {                                             // (Space, Enter: what is in front of it)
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
      if (m4Chosen().air) return;
      const p = m4Places(S).find((o) => o.map && m4Has(o.map) && m4Explored(o.map) && m4At(o, me.x, me.y));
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
    if (!here || !W.on || !glWalking() || M4.going) return;
    const d = input();
    if (!d) return;
    const y = ease.yaw * M4_TWO;
    let dx = d[0], dz = d[1];
    if (world) {
      const air = m4Chosen().air, v = (air || me.ship ? 1.8 : 1) * M4_WSPEED * dt;
      me.a = (Math.atan2(d[0], -d[1]) / M4_TWO + 1) % 1;
      me.moving = m4Sail(S, me, d[0] * v, -d[1] * v, air);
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
  const line = () => {                                      // (the party, its leader first)
    if (!here || !party.length) return [];
    const who = world && !f && m4Chosen().air ? [M4_BALLOON] : world && me.ship ? [m4Own().ship] : party;
    const behind = m4Line(S, me, who.length - 1), out = [];
    who.forEach((h, i) => { const p = i ? behind[i - 1] : me; if (p) out.push([h, p]); });
    return out;
  };
  // the rectangle on the screen of a thing as it is drawn: its objects' corners, a character's sprite (none: not shown)
  const frame = (x) => {
    let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
    const put = (X, Y, Z) => { const [sx, sy] = screen(X, Y, Z); x0 = Math.min(x0, sx); y0 = Math.min(y0, sy); x1 = Math.max(x1, sx); y1 = Math.max(y1, sy); };
    const R = cam.right, U = cam.up;
    if (x.p) {
      const z = x.p.s || 1, w = M4_BODY[0] / 2 * z, h = M4_BODY[1] * z;
      for (const [i, j] of [[-w, 0], [w, h]]) put(x.p.x + R[0] * i + U[0] * j, x.p.y + U[1] * j, x.p.z + R[2] * i + U[2] * j);
    } else for (const i of x.i) {
      if (!m4Alive(S, i)) continue;
      const m = S.obj[i].m;
      for (const [X, Y, Z, px, py, pz, turn] of m4Corners(S, i)) {
        if (turn > 0.5) {                                     // (it faces the camera: as the shader does)
          const V_ = turn > 1.5 ? U : cam.up1, A = turn > 1.5 ? cam.ahead : cam.ahead1, a = X - px, b = Y - py, c = Z - pz, dx = m[0] * a + m[4] * b + m[8] * c, dy = m[1] * a + m[5] * b + m[9] * c, dz = m[2] * a + m[6] * b + m[10] * c;
          put(px + m[12] + R[0] * dx + V_[0] * dy + A[0] * dz, py + m[13] + R[1] * dx + V_[1] * dy + A[1] * dz, pz + m[14] + R[2] * dx + V_[2] * dy + A[2] * dz);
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
    spots.forEach((b, i) => round(b, ...hots[i].mid, 28));
    actEls.forEach((b, i) => { if (!b.hidden) round(b, acts[i].x, acts[i].y + (acts[i].name.includes("door") ? 0.9 : 0.4), acts[i].z, 22); });
    chestEls.forEach((b, i) => { if (!b.hidden) around(b, frame(things[i]), 16); });
    if (open) {
      const r = frame(open);
      if (r) pop.style.transform = `translate(${Math.round(Math.max(8, Math.min(w - pop.offsetWidth - 8, (r[0] + r[2] - pop.offsetWidth) / 2)))}px, ${Math.round(Math.max(64, r[1] - pop.offsetHeight - 8))}px)`;
    }
  };
  let last = performance.now(), shownZ = 0, told = "";
  const tick = (now) => {
    if (M4.run !== run) return;
    if (!M4.cv.isConnected || GL.kind !== "maps") { M4.run = null; glMusic(null); return; }      // (the maps left: their music stops)
    const dt = Math.min(0.1, (now - last) / 1000);
    last = now;
    if (wide[1] !== box.clientHeight) { wide = [box.clientWidth, box.clientHeight]; V[zk] = glWhole(V[zk], one()); }
    wide = [box.clientWidth, box.clientHeight];
    if (here) walk(dt);
    if (M4.run !== run) return;
    const calm = $("app").dataset.motion === "reduced" ? 1 : 1 - Math.exp(-dt * 12), was = ease.zoom;
    ease.zoom *= Math.pow(V[zk] / ease.zoom, Math.abs(V[zk] / ease.zoom - 1) < 1e-3 ? 1 : calm); ease.yaw += (V.yaw - ease.yaw) * (Math.abs(V.yaw - ease.yaw) < 1e-4 ? 1 : calm);
    follow(calm);
    look();
    if (hold && !M4.follow && ease.zoom !== was) { const k = 1 - ease.zoom / was; shift(hold[0] * k, hold[1] * k); look(); }
    draw(now, dt); labels();
    const point = out && over && !drag && [over.clientX, over.clientY, sight].join();
    if (point && point !== told && now - asked > 100) { asked = now; told = point; outside(nothing(middle(over))); }
    if (Math.abs(shownZ - V[zk]) > 1e-4) { shownZ = V[zk]; zv.textContent = Math.round(V[zk] / glWhole(1, one()) * 100) + " %"; }
    requestAnimationFrame(tick);
  };
  look();
  tick(performance.now());
}
// the world a place is on (its number in the game's links: 0x7000 | its own)
const m4WorldOf = (id) => Math.max(0, (M4.worlds || []).findIndex((w) => w.places.some((p) => p.id === (id & 0xFFF))));
// the places' pictures in the worlds' texture (a world's icons): x, its bottom, w, h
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
// the characters shown (Libre): its chapter's, each one on or off, in the order chosen; from the fifth chapter on, the wagon and, on a world, the balloon
function m4Who(btn, S) {
  if (document.querySelector(".m4party")) { document.querySelectorAll(".m4party").forEach((x) => x.remove()); return; }
  const M = GL.data.maps4, name = (n) => (n > 2 && M.members[n].name) || t(n === 2 ? "gl.map4.heroine" : "gl.map4.hero"), late = m4Chapter() >= M4_LATE;
  const one = (id, h, label) => `<button type="button" class="btn ghost glskin" data-id="${id}" data-h="${h}" title="${esc(label)}" aria-label="${esc(label)}"><canvas width="24" height="32"></canvas></button>`;
  const { pop } = glPopover(btn, "m4party", `<div class="m4row">${m4Story().choice.map((n) => one(n, M.members[n].h, name(n))).join("")}</div>${late ? `<div class="m4row">${one("wagon", M4_WAGON, t("gl.map4.wagon"))}${S.world >= 0 ? one("air", M4_BALLOON, t("gl.map4.balloon")) : ""}</div>` : ""}`, true);
  const mark = () => { const c = m4Chosen(); pop.querySelectorAll(".glskin").forEach((b) => { const id = b.dataset.id, on = id === "wagon" ? c.wagon : id === "air" ? c.air : c.n.includes(+id); b.classList.toggle("on", on); b.setAttribute("aria-pressed", on); }); };
  pop.querySelectorAll(".glskin").forEach((b) => {
    const s = m4Sheet(+b.dataset.h), cv = b.querySelector("canvas");
    s.ready.then(() => { if (s.img) cv.getContext("2d").drawImage(s.img, s.dx, (s.rows === 8 ? (b.dataset.id === "wagon" ? 6 : 4) : 2) * s.dy, s.w, s.h, 0, 0, s.w, s.h); });
    b.onclick = () => {
      const c = m4Chosen(), id = b.dataset.id;
      if (id === "wagon") c.wagon = !c.wagon; else if (id === "air") { c.air = !c.air; M4.me.trail = null; } else {
        const n = +id;
        if (!c.n.includes(n)) c.n.push(n); else if (c.n.length > 1) c.n = c.n.filter((x) => x !== n);      // (one at least)
      }
      store("hub.gallery.m4party", JSON.stringify({ n: [...c.n, ...c.every.filter((n) => !m4Story().choice.includes(n))], wagon: c.wagon, air: c.air }));
      mark(); m4Show(false);
    };
  });
  mark();
}
// its keys, held: the arrows or W A S D (maps.js glWalking: Libre, walking), Q and E turn the sight
window.addEventListener("keydown", (ev) => {
  if (!GL.data || !GL.data.maps4 || GL.kind !== "maps" || !M4.shown) return;
  if (glWalking() && ev.code in GL_WALK_KEYS) M4.keys.add(GL_WALK_KEYS[ev.code]);
  else if ((ev.code === "KeyQ" || ev.code === "KeyE") && M4.shown.world < 0 && !ev.repeat && !ev.ctrlKey && !["INPUT", "TEXTAREA", "SELECT"].includes(document.activeElement.tagName)) M4.view.yaw = Math.round(M4.view.yaw * 8 + (ev.code === "KeyQ" ? -1 : 1)) / 8;
}, true);
window.addEventListener("keyup", (ev) => { if (ev.code in GL_WALK_KEYS) M4.keys.delete(GL_WALK_KEYS[ev.code]); }, true);
window.addEventListener("blur", () => M4.keys.clear());
