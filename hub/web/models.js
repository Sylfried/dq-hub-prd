// The games' models drawn (characters, monsters, blocks, sheets): a frame's picture, its animation, the close-up of one of them.
"use strict";

// --- drawing: a frame's palette indices -> its picture (made once), at the model's scale (whole pixels) ---
// (an enemy on the background of where it is met: where the game shows it on it; hub/gallery.py)
// (DQ IV: its scenes, a picture each behind the monster: hub/gallery4.py _dq4_scene; Dragon Warrior: its two, palette indices)
const glBackdrop = (m) => { const B = GL.data && GL.data.battle; return m.kind === "monsters" && m.at && B ? (B.scenes ? B.scenes[m.battle] || null : B[m.battle || "dungeon"]) : null; };
const glRgb = (c) => (c ? [parseInt(c.slice(1, 3), 16), parseInt(c.slice(3, 5), 16), parseInt(c.slice(5, 7), 16)] : null);
const GL_SHAPE = [60, 60, 60];                              // (an enemy not met yet: its shape only, dark, seen on a dungeon's black too)
function glImage(m, fi, dark) {
  if (m.atlas && !m._atlas) return glParts(m, m.frames[fi], dark);     // (its picture not loaded yet: drawn, not kept)
  const bd = glBackdrop(m), at = fi + (dark ? (dark === "mask" ? "m" : "s") : "");
  m._img = m._img || {};
  if (!m._img[at] && m.frames[fi].parts) m._img[at] = glParts(m, m.frames[fi], dark);
  if (!m._img[at]) {
    const f = m.frames[fi], rgb = m.palettes[f.pal].map((c) => (c && dark ? GL_SHAPE : glRgb(c))), raw = atob(f.px), img = new ImageData(bd ? bd.w : f.w, bd ? bd.h : f.h);
    const put = (i, c) => { if (c) { img.data[4 * i] = c[0]; img.data[4 * i + 1] = c[1]; img.data[4 * i + 2] = c[2]; img.data[4 * i + 3] = 255; } };
    if (bd && dark !== "mask") { const back = atob(bd.px), brgb = bd.palette.map(glRgb); for (let i = 0; i < back.length; i++) put(i, brgb[back.charCodeAt(i)]); }
    const [ox, oy] = bd ? m.at : [0, 0];
    for (let i = 0; i < raw.length; i++) {
      const x = ox + (i % f.w), y = oy + Math.floor(i / f.w);
      if (x >= 0 && y >= 0 && x < img.width && y < img.height) put(y * img.width + x, rgb[raw.charCodeAt(i)]);
    }
    m._img[at] = img;
  }
  return m._img[at];
}
// (DQ IV's monsters: a frame made of pieces of the monster's texture, each placed, turned, scaled, mirrored and faded as the game
// draws it: hub/gallery4.py _dssa; pixel perfect, glPiece; on its battle's screen at m.at; the pictures loaded first, glAtlases)
const GL_TEXELS = new WeakMap();
function glTexels(pic) {
  if (!GL_TEXELS.has(pic)) {
    const c = document.createElement("canvas"), g = c.getContext("2d", { willReadFrequently: true });
    c.width = pic.naturalWidth; c.height = pic.naturalHeight; g.drawImage(pic, 0, 0);
    GL_TEXELS.set(pic, g.getImageData(0, 0, c.width, c.height));
  }
  return GL_TEXELS.get(pic);
}
function glParts(m, f, dark) {
  const bd = glBackdrop(m), [W, H] = bd ? [bd.w, bd.h] : [f.w, f.h], [ox, oy] = bd ? m.at : [0, 0], img = Object.assign(new ImageData(W, H), { rim: [] }), out = img.data;
  if (!m._atlas) return img;
  const tex = glTexels(m._atlas);
  for (const [ci, fl, x, y, sx, sy, rot, a] of f.parts) {
    const [, , , , mx, my] = m.cells[ci], c = Math.cos(rot), s = Math.sin(rot), kx = sx * (fl & 0x10 ? -1 : 1), ky = sy * (fl & 0x20 ? -1 : 1);
    glPiece(img, tex, m.cells[ci], kx * c, kx * s, -ky * s, ky * c, ox + x - mx * kx * c + my * ky * s, oy + y - mx * kx * s - my * ky * c, a, fl & 0x40);
  }
  glJoined(img);
  if (dark) for (let o = 0; o < out.length; o += 4) for (let j = 0; j < 3; j++) out[o + j] = GL_SHAPE[j];
  return img;
}
// a piece of a texture made 4 times bigger, its edges followed (Scale2x, twice), kept: what it is drawn from turned or scaled, so that its outlines stay whole (hub/gallery4.py _finer)
const GL_FINER = new WeakMap(), GL_FINE = 4, GL_FINE_MOST = 160 * 160;
function glFiner(tex, [u, v, w, h]) {
  if (!GL_FINER.has(tex)) GL_FINER.set(tex, new Map());
  const kept = GL_FINER.get(tex), id = [u, v, w, h].join();
  if (!kept.has(id)) {
    const all = new Uint32Array(tex.data.buffer);
    let a = new Uint32Array(w * h), W = w, H = h;
    for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) { const i = (v + y) * tex.width + u + x; if (tex.data[4 * i + 3]) a[y * w + x] = all[i]; }
    for (let n = 1; n < GL_FINE; n *= 2) {
      const o = new Uint32Array(4 * W * H);
      for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) {
        const i = y * W + x, p = a[i], up = y ? a[i - W] : p, down = y < H - 1 ? a[i + W] : p, left = x ? a[i - 1] : p, right = x < W - 1 ? a[i + 1] : p, j = 4 * y * W + 2 * x, k = j + 2 * W;
        o[j] = left === up && left !== down && up !== right ? up : p; o[j + 1] = up === right && up !== left && right !== down ? right : p;
        o[k] = down === left && down !== right && left !== up ? left : p; o[k + 1] = right === down && right !== up && down !== left ? down : p;
      }
      a = o; W *= 2; H *= 2;
    }
    kept.set(id, { width: W, data: new Uint8ClampedArray(a.buffer) });
  }
  return kept.get(id);
}
// A piece of a texture (its cell: x, y, w, h) drawn into a picture, on its own pixels: each shows the one pixel of the piece under its middle, nothing between two (a, b, c, d, e, f: from the cell's
// pixels to the picture's; glow: added); one turned or scaled: of its finer picture; img.rim: what its edges would show half a pixel further is noted there (glJoined)
function glPiece(img, from, [u, v, w, h], a, b, c, d, e, f, alpha = 1, glow = 0) {
  const { width: W, height: H, data: out, rim } = img;
  if (Math.abs(a * d - b * c) < 1e-9 || !alpha) return;
  let { width: tw, data: tex } = from;
  if (Math.abs(Math.abs(a) - 1) + Math.abs(Math.abs(d) - 1) > 1e-3 && Math.abs(Math.abs(b) - 1) + Math.abs(Math.abs(c) - 1) > 1e-3 && w * h <= GL_FINE_MOST) {
    ({ width: tw, data: tex } = glFiner(from, [u, v, w, h]));
    u = v = 0; w *= GL_FINE; h *= GL_FINE; a /= GL_FINE; b /= GL_FINE; c /= GL_FINE; d /= GL_FINE;
  }
  const area = a * d - b * c;
  const xs = [e, e + a * w, e + c * h, e + a * w + c * h], ys = [f, f + b * w, f + d * h, f + b * w + d * h];
  const more = rim && !glow ? .5 : 0, mx = more * (Math.abs(c) + Math.abs(d)) / Math.abs(area), my = more * (Math.abs(a) + Math.abs(b)) / Math.abs(area);
  const x0 = Math.max(0, Math.floor(Math.min(...xs) - more)), x1 = Math.min(W, Math.ceil(Math.max(...xs) + more)), y1 = Math.min(H, Math.ceil(Math.max(...ys) + more));
  for (let Y = Math.max(0, Math.floor(Math.min(...ys) - more)); Y < y1; Y++) for (let X = x0; X < x1; X++) {
    const dx = X + 0.5 - e, dy = Y + 0.5 - f, px = (dx * d - dy * c) / area, py = (dy * a - dx * b) / area, tx = Math.floor(px), ty = Math.floor(py);
    if (tx < 0 || ty < 0 || tx >= w || ty >= h) {
      if (more && px >= -mx && py >= -my && px <= w + mx && py <= h + my) rim.push(Y * W + X, tex, 4 * ((v + Math.max(0, Math.min(h - 1, ty))) * tw + u + Math.max(0, Math.min(w - 1, tx))));
      continue;
    }
    const i = 4 * ((v + ty) * tw + u + tx), al = tex[i + 3] / 255 * alpha;
    if (!al) continue;
    const o = 4 * (Y * W + X), was = out[o + 3] / 255, under = glow ? was : was * (1 - al), all = Math.min(1, al + under);
    for (let j = 0; j < 3; j++) out[o + j] = (tex[i + j] * al + out[o + j] * under) / all;
    out[o + 3] = 255 * all;
  }
}
// the gaps a pixel wide left between two pieces that touch, a pixel's middle falling between them, filled as the engine does, whose pieces go half a pixel further (img.rim: glPiece)
function glJoined(img) {
  const { width: W, data: out, rim } = img, full = (n) => out[4 * n + 3] > 200, fill = [];
  for (let k = 0; k < rim.length; k += 3) { const n = rim[k], x = n % W; if (out[4 * n + 3] < 128 && rim[k + 1][rim[k + 2] + 3] > 200 && ((full(n - W) && full(n + W)) || (x && x < W - 1 && full(n - 1) && full(n + 1)))) fill.push(k); }
  for (const k of fill) for (let j = 0; j < 4; j++) out[4 * rim[k] + j] = rim[k + 1][rim[k + 2] + j];
  img.rim = null;
  return img;
}
// --- the pieces of the games' pictures drawn by the graphics card, at the screen's own pixels: a pixel of the game stays a sharp square wherever its piece goes (turned, made larger, between two others:
// it moves smoothly); a piece half a pixel larger on each side, as the engine draws it: two that touch never part. A picture is a list of them (gfPiece, gfModel, gfSolid), drawn into a canvas (gfShow) ---
const GF = { kept: new Map() }, GF_KEEP = 160;
const GF_SHADERS = [[`#version 300 es
layout(location=0) in vec4 m; layout(location=1) in vec2 at; layout(location=2) in vec4 cell; layout(location=3) in float alpha; uniform vec2 size; out vec2 t; flat out vec4 c; flat out float al;
void main() { t = vec2(gl_VertexID & 1, gl_VertexID >> 1) * (cell.zw + 1.) - .5; c = cell; al = alpha; vec2 p = (m.xy * t.x + m.zw * t.y + at) / size * 2. - 1.; gl_Position = vec4(p.x, -p.y, 0., 1.); }`, `#version 300 es
precision highp float; in vec2 t; flat in vec4 c; flat in float al; uniform sampler2D tex; uniform vec4 shape; out vec4 o;
void main() { vec4 v = texelFetch(tex, ivec2(c.xy + clamp(floor(t), vec2(0.), c.zw - 1.)), 0); v.a *= al; o = vec4(mix(v.rgb, shape.rgb, shape.a) * v.a, v.a); }`], [`#version 300 es
layout(location=0) in vec2 pos; layout(location=1) in vec2 uv; uniform vec2 size; uniform vec4 placed; out vec2 t;
void main() { t = uv * placed.xy + placed.zw; vec2 p = pos / size * 2. - 1.; gl_Position = vec4(p.x, -p.y, 0., 1.); }`, `#version 300 es
precision highp float; in vec2 t; uniform sampler2D tex; uniform vec4 shape; out vec4 o;
void main() { vec2 s = vec2(textureSize(tex, 0)); vec4 v = texelFetch(tex, ivec2(min(fract(vec2(t.x, 1. - t.y)) * s, s - 1.)), 0) * shape; o = vec4(v.rgb * v.a, v.a); }`]];
function gfGl() {
  if (GF.gl === undefined) {
    const cv = (GF.cv = document.createElement("canvas")), gl = (GF.gl = cv.getContext("webgl2", { antialias: false, depth: false, stencil: false }));
    if (!gl) return null;
    GF.programs = GF_SHADERS.map(([v, f]) => m4Program(gl, v, f)); GF.buf = gl.createBuffer(); GF.vao = gl.createVertexArray();
    gl.bindVertexArray(GF.vao); gl.enable(gl.BLEND); gl.enable(gl.SCISSOR_TEST); gl.pixelStorei(gl.UNPACK_COLORSPACE_CONVERSION_WEBGL, gl.NONE);
    cv.addEventListener("webglcontextlost", () => { GF.gl = undefined; GF.kept.clear(); }, { once: true });
  }
  return GF.gl;
}
function gfTexture(gl, pic) {                                // (pic: a picture, or {w, h, data})
  let x = GF.kept.get(pic);
  GF.kept.delete(pic);
  if (!x) {
    x = gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D, x);
    for (const [k, v] of [[gl.TEXTURE_MIN_FILTER, gl.NEAREST], [gl.TEXTURE_MAG_FILTER, gl.NEAREST], [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE]]) gl.texParameteri(gl.TEXTURE_2D, k, v);
    if (pic.data) gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, pic.w, pic.h, 0, gl.RGBA, gl.UNSIGNED_BYTE, pic.data); else gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, pic);
  }
  GF.kept.set(pic, x);
  for (const [old, y] of GF.kept) if (GF.kept.size > GF_KEEP) { gl.deleteTexture(y); GF.kept.delete(old); } else break;
  return x;
}
// a piece of a picture (its cell: x, y, w, h; a, b, c, d, e, f: from the cell's pixels to the canvas's; glow: added)
function gfPiece(list, pic, cell, a, b, c, d, e, f, alpha = 1, glow = 0) {
  if (Math.abs(a * d - b * c) < 1e-9 || !alpha) return;
  let last = list[list.length - 1];
  if (!last || last.pic !== pic || last.glow !== glow || last.solid) list.push((last = { pic, glow, data: [] }));
  last.data.push(a, b, c, d, e, f, ...cell, alpha);
}
// a frame of a model made of pieces, s pixels of the canvas one of its own, its corner at X, Y
// (was, a: its pieces on their way from where they were in the frame before, 0 to 1: the same ones alone, none that jumps, turns at once or is mirrored)
function gfBetween(p, q, a) {
  if (!q || p[0] !== q[0] || p[1] !== q[1] || Math.abs(p[2] - q[2]) > 40 || Math.abs(p[3] - q[3]) > 40 || p[4] * q[4] <= 0 || p[5] * q[5] <= 0) return p;
  const r = Math.atan2(Math.sin(p[6] - q[6]), Math.cos(p[6] - q[6]));
  return Math.abs(r) > 1 ? p : p.map((v, k) => (k === 6 ? q[6] + r * a : k > 1 ? q[k] + (v - q[k]) * a : v));
}
function gfModel(list, m, fi, s, X, Y, alpha = 1, was = fi, a = 1) {
  const before = was !== fi && a < 1 ? m.frames[was].parts : null;
  for (const [ci, fl, x, y, sx, sy, rot, al] of before ? m.frames[fi].parts.map((p, i) => gfBetween(p, before[i], a)) : m.frames[fi].parts) {
    const [u, v, w, h, mx, my] = m.cells[ci], c = Math.cos(rot), n = Math.sin(rot), kx = sx * (fl & 0x10 ? -1 : 1), ky = sy * (fl & 0x20 ? -1 : 1);
    gfPiece(list, m._atlas, [u, v, w, h], kx * c * s, kx * n * s, -ky * n * s, ky * c * s, X + (x - mx * kx * c + my * ky * n) * s, Y + (y - mx * kx * n - my * ky * c) * s, al * alpha, fl & 0x40);
  }
}
// a 3D model's triangles, one over another, their texture repeated (solid: {w, h, data: RGBA rows from the top, uv, tri}; its color, 0 to 1; its texture's scale and offset; its corners: s pixels of the canvas one of xy's, from X, Y)
function gfSolid(list, solid, color, placed, xy, s, X, Y) {
  const data = new Float32Array(solid.tri.length * 4);
  solid.tri.forEach((n, i) => data.set([X + xy[2 * n] * s, Y + xy[2 * n + 1] * s, solid.uv[2 * n], solid.uv[2 * n + 1]], 4 * i));
  list.push({ solid, color, placed, data });
}
function gfShow(cv, W, H, list, shape) {                     // (shape: all of it of this colour)
  const gl = gfGl(), g = cv.getContext("2d");
  if (cv.width !== W || cv.height !== H) { cv.width = W; cv.height = H; } else g.clearRect(0, 0, W, H);
  if (!list.length || !gl) return;
  if (GF.cv.width < W || GF.cv.height < H) { GF.cv.width = Math.max(GF.cv.width, W); GF.cv.height = Math.max(GF.cv.height, H); }
  const low = GF.cv.height - H;
  gl.viewport(0, low, W, H); gl.scissor(0, low, W, H); gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT); gl.bindBuffer(gl.ARRAY_BUFFER, GF.buf);
  for (const { solid, pic, glow, data, color, placed } of list) {
    const { p, u } = GF.programs[solid ? 1 : 0], cuts = solid ? [2, 2] : [4, 2, 4, 1], size = cuts.reduce((a, b) => a + b);
    gl.useProgram(p); gl.uniform2f(u.size, W, H); gl.bindTexture(gl.TEXTURE_2D, gfTexture(gl, solid || pic));
    gl.bufferData(gl.ARRAY_BUFFER, solid ? data : new Float32Array(data), gl.STREAM_DRAW);
    for (const i of [2, 3]) gl.disableVertexAttribArray(i);
    cuts.reduce((at, n, i) => { gl.enableVertexAttribArray(i); gl.vertexAttribPointer(i, n, gl.FLOAT, false, 4 * size, 4 * at); gl.vertexAttribDivisor(i, solid ? 0 : 1); return at + n; }, 0);
    gl.blendFunc(gl.ONE, glow ? gl.ONE : gl.ONE_MINUS_SRC_ALPHA);
    gl.uniform4fv(u.shape, solid ? color : shape ? [...shape.map((v) => v / 255), 1] : [0, 0, 0, 0]);
    if (solid) { gl.uniform4fv(u.placed, placed); gl.drawArrays(gl.TRIANGLES, 0, data.length / size); } else gl.drawArraysInstanced(gl.TRIANGLE_STRIP, 0, 4, data.length / size);
  }
  g.drawImage(GF.cv, 0, 0, W, H, 0, 0, W, H);
}
// the pictures of a game's models (DQ IV's monsters: their textures), loaded before they are drawn
async function glAtlases(data) {
  const ms = ((data && data.models) || []).filter((m) => m.atlas && !m._atlas);
  await waitFor(Promise.all(ms.map(async (m) => { m._atlas = await picture(m.atlas); })));
}
// (dark: its shape only; "mask": its shape only, without its battle's backdrop)
function glDraw(cv, m, fi, dark) {
  const img = glImage(m, fi, dark);
  if (cv.width !== img.width || cv.height !== img.height) { cv.width = img.width; cv.height = img.height; }
  cv.getContext("2d").putImageData(img, 0, 0);
}
// The game's pictures pixel perfect: a model's frame drawn at the screen's own pixels, k pixels of the page a pixel of the game (a
// whole number of the screen's where it is 1 or more: every pixel of the game as large as the others), the canvas sized with it,
// without its scenery; one made of pieces: by the graphics card (gfModel); made smaller: smoothed (kept: where its frames are kept once made)
const glSnap = (k) => { const d = devicePixelRatio || 1; return k * d >= 1 ? Math.floor(k * d + 1e-6) / d : k; };      // (k made a whole number of the screen's pixels)
// (a zoom z made the nearest one at which a pixel of the game is a whole number of the screen's; one: how many of the page it takes at a zoom of 1)
const glWhole = (z, one = 1) => { const k = z * one * (devicePixelRatio || 1); return k < 1 ? z : z * Math.round(k) / k; };
// (the zoom the wheel asks, k times z: a notch: the next of those sizes; a pinch: freely, then, once left alone, the nearest one, never back to the one it began at)
const glNotch = (k) => Math.abs(Math.log(k)) > 0.1, glWheeled = (z, k, one = 1) => (glNotch(k) ? glZoomStep(z, k - 1, one) : z * k);
const glSettled = (z, from, one = 1) => { const w = glWhole(z, one); return Math.abs(w / from - 1) < 1e-3 && Math.abs(z / from - 1) > 0.03 ? glZoomStep(from, z - from, one) : w; };
function glDrawAt(cv, m, fi, dark, k, kept = {}, was = fi, a = 1) {
  const f = m.frames[fi], dpr = devicePixelRatio || 1, s = glSnap(k) * dpr, g = cv.getContext("2d");
  const W = Math.max(1, Math.round(f.w * s)), H = Math.max(1, Math.round(f.h * s));
  cv.classList.add("hd");
  cv.style.width = W / dpr + "px"; cv.style.height = H / dpr + "px";
  if (f.parts && s >= 1 && gfGl()) { const list = []; if (m._atlas) gfModel(list, m, fi, s, 0, 0, 1, was, a); gfShow(cv, W, H, list, dark ? GL_SHAPE : null); return; }
  if (cv.width !== W || cv.height !== H) { cv.width = W; cv.height = H; } else g.clearRect(0, 0, W, H);
  g.imageSmoothingEnabled = s < 1; g.imageSmoothingQuality = "high";
  if (!kept[fi]) {
    const img = f.parts ? glParts(m, f, dark) : glImage(m, fi, dark), c = document.createElement("canvas");
    c.width = img.width; c.height = img.height; c.getContext("2d").putImageData(img, 0, 0);
    if (!m.atlas || m._atlas) kept[fi] = c;
    g.drawImage(c, 0, 0, W, H);
  } else g.drawImage(kept[fi], 0, 0, W, H);
}
// a picture (ImageData or canvas) at s pixels a pixel, its pixels kept sharp
function glScaled(src, s) {
  if (src instanceof ImageData) { const o = document.createElement("canvas"); o.width = src.width; o.height = src.height; o.getContext("2d").putImageData(src, 0, 0); src = o; }
  const c = document.createElement("canvas"), g = c.getContext("2d");
  c.width = src.width * s; c.height = src.height * s; g.imageSmoothingEnabled = false;
  g.drawImage(src, 0, 0, c.width, c.height);
  return c;
}

// --- animation: players drawn at the game's own pace (its frames, 60.1 a second) ---
// A player: a canvas, a model, the orientation shown, the animation playing (or none: its frame at rest). The
// animation at rest loops.
function glPlayer(cv, m) { return { cv, m, orient: m.front, anim: null, t0: 0 }; }
const glPaint = (p, fi) => (p.k ? glDrawAt(p.cv, p.m, fi, false, p.k, (p.kept = p.kept || {}), p.was, p.way) : glDraw(p.cv, p.m, fi));     // (p.k: drawn pixel perfect at that size, glDrawAt; p.was, p.way: gfBetween)
function glPose(p) { glPaint(p, p.m.poses[p.orient] ?? 0); }
function glRest(p) {                                          // (no animation at rest: its frame at rest)
  const anim = p.m.anims.find((a) => a.id === p.m.idle), step = anim && anim.steps.find((s) => s.orient === p.orient);
  p.was = undefined;
  if (!step) { GL.players.delete(p); p.anim = null; glPose(p); return; }
  p.anim = anim; p.step = step; p.t0 = performance.now(); p.total = step.times.reduce((a, b) => a + b, 0); p.shown = -1;
  GL.players.add(p);
  if (!GL.raf) GL.raf = requestAnimationFrame(glTick);
}
function glTick(now) {
  GL.raf = 0;
  const fps = (GL.data && GL.data.fps) || 60, from = performance.now();
  for (const p of [...GL.players]) {
    if (!p.cv.isConnected) { GL.players.delete(p); continue; }
    const { times, frames } = p.step;
    let f = Math.max(0, now - p.t0) / 1000 * fps % p.total, i = 0;
    while (f >= times[i]) f -= times[i++];
    const fi = frames[i], was = frames.at(i - 1), way = p.k && was !== fi && !GL.slow ? Math.min(1, f) : 1;      // (a pose reached in the time of a frame, as the screen shows it: smoothly)
    if (fi !== p.shown || way !== p.way) { p.shown = fi; p.was = was; p.way = way; if (!p.off) glPaint(p, fi); }      // (off: drawn elsewhere meanwhile, fights.js ftPlay)
  }
  GL.cost = (GL.cost || 0) * 0.95 + (performance.now() - from) * 0.05;
  if (GL.cost > 6) GL.slow = true;                          // (a PC that takes long to draw them: a pose after another, nothing between two)
  if (GL.players.size && !GL.raf) GL.raf = requestAnimationFrame(glTick);
}
// (fewer animations: the frames still change, as the game's own)

const glIcon = (d, n = 22) => `<svg width="${n}" height="${n}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${d}"/></svg>`;
