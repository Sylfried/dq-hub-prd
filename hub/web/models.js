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
// A 3D model's triangles drawn into a picture, one over another, their texture repeated ({w, h, data: RGBA rows from the top, uv, tri}; its color, 0 to 1; its texture's scale and offset; its corners in the picture)
function glSolid({ width: W, height: H, data: out }, { w, h, data: tex, uv, tri }, [r, g, b, alpha], [su, sv, ou, ov], xy, ox = 0, oy = 0) {
  const tint = [r, g, b], turn = (v) => v - Math.floor(v);
  for (let t = 0; t < tri.length; t += 3) {
    const [p, q, s] = [tri[t] * 2, tri[t + 1] * 2, tri[t + 2] * 2], x = xy[p] + ox, y = xy[p + 1] + oy, x1 = xy[q] + ox - x, y1 = xy[q + 1] + oy - y, x2 = xy[s] + ox - x, y2 = xy[s + 1] + oy - y, area = x1 * y2 - x2 * y1;
    if (Math.abs(area) < 1e-6) continue;
    const left = Math.max(0, Math.ceil(x + Math.min(0, x1, x2) - .5)), right = Math.min(W, Math.floor(x + Math.max(0, x1, x2) + .5)), low = Math.min(H, Math.floor(y + Math.max(0, y1, y2) + .5));
    for (let Y = Math.max(0, Math.ceil(y + Math.min(0, y1, y2) - .5)); Y < low; Y++) for (let X = left; X < right; X++) {
      const dx = X + .5 - x, dy = Y + .5 - y, m = (dx * y2 - x2 * dy) / area, n = (x1 * dy - dx * y1) / area;
      if (m < 0 || n < 0 || m + n >= 1) continue;
      const u = turn((uv[p] + m * (uv[q] - uv[p]) + n * (uv[s] - uv[p])) * su + ou), v = turn(1 - (uv[p + 1] + m * (uv[q + 1] - uv[p + 1]) + n * (uv[s + 1] - uv[p + 1])) * sv - ov);
      const i = 4 * (Math.min(h - 1, Math.floor(v * h)) * w + Math.min(w - 1, Math.floor(u * w))), al = tex[i + 3] / 255 * alpha;
      if (!al) continue;
      const o = 4 * (Y * W + X), under = out[o + 3] / 255 * (1 - al), all = al + under;
      for (let j = 0; j < 3; j++) out[o + j] = (tex[i + j] * tint[j] * al + out[o + j] * under) / all;
      out[o + 3] = 255 * all;
    }
  }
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
// without its scenery; made smaller: smoothed (kept: where its frames are kept once made)
const glSnap = (k) => { const d = devicePixelRatio || 1; return k * d >= 1 ? Math.floor(k * d + 1e-6) / d : k; };      // (k made a whole number of the screen's pixels)
// (a zoom z made the nearest one at which a pixel of the game is a whole number of the screen's; one: how many of the page it takes at a zoom of 1)
const glWhole = (z, one = 1) => { const k = z * one * (devicePixelRatio || 1); return k < 1 ? z : z * Math.round(k) / k; };
// (the zoom the wheel asks, k times z: a notch: the next of those sizes; a pinch: freely, then, once left alone, the nearest one, never back to the one it began at)
const glNotch = (k) => Math.abs(Math.log(k)) > 0.1, glWheeled = (z, k, one = 1) => (glNotch(k) ? glZoomStep(z, k - 1, one) : z * k);
const glSettled = (z, from, one = 1) => { const w = glWhole(z, one); return Math.abs(w / from - 1) < 1e-3 && Math.abs(z / from - 1) > 0.03 ? glZoomStep(from, z - from, one) : w; };
function glDrawAt(cv, m, fi, dark, k, kept = {}) {
  const f = m.frames[fi], dpr = devicePixelRatio || 1, s = glSnap(k) * dpr, g = cv.getContext("2d");
  const W = Math.max(1, Math.round(f.w * s)), H = Math.max(1, Math.round(f.h * s));
  if (cv.width !== W || cv.height !== H) { cv.width = W; cv.height = H; } else g.clearRect(0, 0, W, H);
  g.imageSmoothingEnabled = s < 1; g.imageSmoothingQuality = "high";
  if (!kept[fi]) {
    const img = f.parts ? glParts(m, f, dark) : glImage(m, fi, dark), c = document.createElement("canvas");
    c.width = img.width; c.height = img.height; c.getContext("2d").putImageData(img, 0, 0);
    if (!m.atlas || m._atlas) kept[fi] = c;
    g.drawImage(c, 0, 0, W, H);
  } else g.drawImage(kept[fi], 0, 0, W, H);
  cv.classList.add("hd");
  cv.style.width = W / dpr + "px"; cv.style.height = H / dpr + "px";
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
const glPaint = (p, fi) => (p.k ? glDrawAt(p.cv, p.m, fi, false, p.k, (p.kept = p.kept || {})) : glDraw(p.cv, p.m, fi));     // (p.k: drawn pixel perfect at that size, glDrawAt)
function glPose(p) { glPaint(p, p.m.poses[p.orient] ?? 0); }
function glRest(p) {                                          // (no animation at rest: its frame at rest)
  const anim = p.m.anims.find((a) => a.id === p.m.idle), step = anim && anim.steps.find((s) => s.orient === p.orient);
  if (!step) { GL.players.delete(p); p.anim = null; glPose(p); return; }
  p.anim = anim; p.step = step; p.t0 = performance.now(); p.total = step.times.reduce((a, b) => a + b, 0); p.shown = -1;
  GL.players.add(p);
  if (!GL.raf) GL.raf = requestAnimationFrame(glTick);
}
function glTick(now) {
  GL.raf = 0;
  const fps = (GL.data && GL.data.fps) || 60;
  for (const p of [...GL.players]) {
    if (!p.cv.isConnected) { GL.players.delete(p); continue; }
    let f = Math.floor((now - p.t0) / 1000 * fps), i = 0;
    f %= p.total;
    while (f >= p.step.times[i]) f -= p.step.times[i++];
    const fi = p.step.frames[i];
    if (fi !== p.shown) { p.shown = fi; glPaint(p, fi); }
  }
  if (GL.players.size && !GL.raf) GL.raf = requestAnimationFrame(glTick);
}
// (fewer animations: the frames still change, as the game's own)

const glIcon = (d, n = 22) => `<svg width="${n}" height="${n}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${d}"/></svg>`;
