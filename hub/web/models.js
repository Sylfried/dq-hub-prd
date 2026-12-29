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
// draws it: hub/gallery4.py _dssa; pixel perfect: all on the frame's own pixels, a piece turned too, none of its own size or
// askew; on its battle's screen at m.at; the pictures loaded first, glAtlases)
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
  const bd = glBackdrop(m), [W, H] = bd ? [bd.w, bd.h] : [f.w, f.h], [ox, oy] = bd ? m.at : [0, 0], img = new ImageData(W, H), out = img.data;
  if (!m._atlas) return img;
  const { width: tw, data: tex } = glTexels(m._atlas);
  for (const [ci, fl, x, y, sx, sy, rot, a] of f.parts) {
    const [u, v, w, h, mx, my] = m.cells[ci], c = Math.cos(rot), s = Math.sin(rot), kx = sx * (fl & 0x10 ? -1 : 1), ky = sy * (fl & 0x20 ? -1 : 1);
    if (!kx || !ky) continue;
    const far = [[-mx, -my], [w - mx, -my], [-mx, h - my], [w - mx, h - my]].map(([p, q]) => [ox + x + p * kx * c - q * ky * s, oy + y + p * kx * s + q * ky * c]), end = (k, f_) => f_(...far.map((p) => p[k]));
    const x1 = Math.min(W, Math.ceil(end(0, Math.max))), y1 = Math.min(H, Math.ceil(end(1, Math.max)));
    for (let Y = Math.max(0, Math.floor(end(1, Math.min))); Y < y1; Y++) for (let X = Math.max(0, Math.floor(end(0, Math.min))); X < x1; X++) {
      const dx = X + 0.5 - ox - x, dy = Y + 0.5 - oy - y, tx = Math.floor((dx * c + dy * s) / kx + mx), ty = Math.floor((dy * c - dx * s) / ky + my);
      if (tx < 0 || ty < 0 || tx >= w || ty >= h) continue;
      const i = 4 * ((v + ty) * tw + u + tx), o = 4 * (Y * W + X), al = tex[i + 3] / 255 * a, was = out[o + 3] / 255;
      if (!al) continue;
      const glow = fl & 0x40, under = glow ? was : was * (1 - al), all = Math.min(1, al + under);      // (0x40: a glow, added)
      for (let j = 0; j < 3; j++) out[o + j] = (tex[i + j] * al + out[o + j] * under) / all;
      out[o + 3] = 255 * all;
    }
  }
  if (dark) for (let o = 0; o < out.length; o += 4) for (let j = 0; j < 3; j++) out[o + j] = GL_SHAPE[j];
  return img;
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
// What is not revealed yet: its shape swept by the light of the "???", the light masked by the
// shape (a picture at the size shown, so its edges stay pixels).
const glShapeUrl = (src, s) => glScaled(src, s).toDataURL();
// a picture (ImageData or canvas) at s pixels a pixel, its pixels kept sharp
function glScaled(src, s) {
  if (src instanceof ImageData) { const o = document.createElement("canvas"); o.width = src.width; o.height = src.height; o.getContext("2d").putImageData(src, 0, 0); src = o; }
  const c = document.createElement("canvas"), g = c.getContext("2d");
  c.width = src.width * s; c.height = src.height * s; g.imageSmoothingEnabled = false;
  g.drawImage(src, 0, 0, c.width, c.height);
  return c;
}
const glSweep = (url) => `<i class="glsweep" style="--shape:url(${url})" aria-hidden="true"></i>`;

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
