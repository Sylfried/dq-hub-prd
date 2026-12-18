// The games' models drawn (characters, monsters, blocks, sheets): a frame's picture, its animation, the close-up of one of them.
"use strict";

// --- drawing: a frame's palette indices -> its picture (made once), at the model's scale (whole pixels) ---
// (an enemy on the background of where it is met: where the game shows it on it; hub/gallery.py)
// (DQ IV: its scenes, a picture each behind the monster: bestiary4.js, hub/gallery4.py _dq4_scene; Dragon Warrior: its two, palette indices)
const glBackdrop = (m) => { const B = GL.data && GL.data.battle; return m.kind === "monsters" && m.at && B ? (B.scenes ? B.scenes[m.battle] || null : B[m.battle || "dungeon"]) : null; };
const glRgb = (c) => (c ? [parseInt(c.slice(1, 3), 16), parseInt(c.slice(3, 5), 16), parseInt(c.slice(5, 7), 16)] : null);
const GL_SHAPE = [60, 60, 60];                              // (an enemy not met yet: its shape only, dark, seen on a dungeon's black too)
function glImage(m, fi, dark, alone) {
  const line = !alone && !PRD && m.party && glLine(m);     // (the published edition: one enemy at a time)
  if (line) return glLineImage(m, line, fi, dark);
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
// (DQ IV's monsters: a frame made of pieces of the monster's texture, each placed, turned, scaled,
// mirrored and faded as the game draws it: hub/gallery4.py _dssa; on its battle's screen at m.at; the pictures loaded first,
// glAtlases)
function glParts(m, f, dark) {
  const c = document.createElement("canvas"), bd = glBackdrop(m), [W, H] = bd ? [bd.w, bd.h] : [f.w, f.h], [ox, oy] = bd ? m.at : [0, 0];
  c.width = W; c.height = H;
  const g = c.getContext("2d");
  g.imageSmoothingEnabled = false;
  for (const [ci, fl, x, y, sx, sy, rot, a] of f.parts) {
    const [u, v, w, h, mx, my] = m.cells[ci];
    g.setTransform(1, 0, 0, 1, ox + x, oy + y); g.rotate(rot); g.scale(sx * (fl & 0x10 ? -1 : 1), sy * (fl & 0x20 ? -1 : 1));
    g.globalAlpha = a; g.globalCompositeOperation = fl & 0x40 ? "lighter" : "source-over";     // (0x40: a glow, added)
    if (m._atlas) g.drawImage(m._atlas, u, v, w, h, -mx, -my, w, h);
  }
  if (dark) { g.setTransform(1, 0, 0, 1, 0, 0); g.globalAlpha = 1; g.globalCompositeOperation = "source-in"; g.fillStyle = `rgb(${GL_SHAPE})`; g.fillRect(0, 0, W, H); }
  return g.getImageData(0, 0, W, H);
}
// A DQ IV boss's fight (hub/gallery.py party, width: its picture shows its whole group): its monsters side by side as the game places
// them (BattleMonsterDraw2::setup: each as wide as it is, the row centred), [[model, its offset]], null for a boss alone
function glLine(m) {
  if (m._line !== undefined) return m._line;
  const ms = (m.party || []).flatMap((p) => Array(p.count).fill(p.n === m.n ? m : GL.data.models.find((x) => x.kind === "monsters" && x.n === p.n))).filter(Boolean);
  if (ms.length < 2) return (m._line = null);
  let at = -ms.reduce((s, x) => s + (x.width || 0), 0) / 2;
  return (m._line = ms.map((x) => { const dx = at + (x.width || 0) / 2; at += x.width || 0; return [x, Math.round(dx)]; }));
}
// (its frame fi; the others: their moves at rest, as the time goes)
function glLineImage(m, line, fi, dark) {
  const bd = glBackdrop(m), [W, H] = bd ? [bd.w, bd.h] : glSize(m), c = document.createElement("canvas"), now = performance.now();
  c.width = W; c.height = H;
  const g = c.getContext("2d");
  for (const [x, dx] of line) g.drawImage(glCanvas(x, x === m ? fi : glIdleAt(x, now), dark), dx, 0);
  return g.getImageData(0, 0, W, H);
}
// a model's frame as a canvas (kept once its picture is loaded)
function glCanvas(m, fi, dark) {
  const k = fi + (dark ? (dark === "mask" ? "m" : "s") : ""), kept = (m._cv = m._cv || {});
  if (kept[k]) return kept[k];
  const img = glImage(m, fi, dark, true), c = document.createElement("canvas");
  c.width = img.width; c.height = img.height; c.getContext("2d").putImageData(img, 0, 0);
  if (!m.atlas || m._atlas) kept[k] = c;
  return c;
}
// the frame of its moves at rest at a time (ms), as the game's pace
function glIdleAt(m, now) {
  const s = glIdle(m).steps[0], total = s.times.reduce((a, b) => a + b, 0);
  let f = Math.floor(now / 1000 * ((GL.data && GL.data.fps) || 60)) % total, i = 0;
  while (f >= s.times[i]) f -= s.times[i++];
  return s.frames[i];
}
// the pictures of a game's models (DQ IV's monsters: their textures), loaded before they are drawn
async function glAtlases(data) {
  const ms = ((data && data.models) || []).filter((m) => m.atlas && !m._atlas && (!["resources", "maps"].includes(m.kind) || data.resources));
  await waitFor(Promise.all(ms.map(async (m) => { m._atlas = await picture(m.atlas); })));
}
// (dark: its shape only; "mask": its shape only, without its battle's backdrop)
function glDraw(cv, m, fi, dark) {
  const img = glImage(m, fi, dark);
  if (cv.width !== img.width || cv.height !== img.height) { cv.width = img.width; cv.height = img.height; }
  cv.getContext("2d").putImageData(img, 0, 0);
}
// The game's pictures in HD (sharp pixels, as in the ports, nothing smoothed): a model's frame drawn at the screen's
// own pixels, k pixels of the page a pixel of the game (a whole number of the screen's where it is 1 or more), the canvas sized with it,
// without its scenery; a mobile game's pieces placed, turned and scaled there, as its port draws them; made smaller: smoothed
const glSnap = (k) => { const d = devicePixelRatio || 1; return k * d >= 1 ? Math.floor(k * d + 1e-6) / d : k; };      // (k made a whole number of the screen's pixels)
function glDrawAt(cv, m, fi, dark, k) {
  const f = m.frames[fi], dpr = devicePixelRatio || 1, s = glSnap(k) * dpr, g = cv.getContext("2d");
  const W = Math.max(1, Math.round(f.w * s)), H = Math.max(1, Math.round(f.h * s));
  if (cv.width !== W || cv.height !== H) { cv.width = W; cv.height = H; } else { g.setTransform(1, 0, 0, 1, 0, 0); g.clearRect(0, 0, W, H); }
  g.imageSmoothingEnabled = s < 1; g.imageSmoothingQuality = "high";
  if (!f.parts || (m.atlas && !m._atlas)) g.drawImage(glCanvas(m, fi, dark), 0, 0, W, H);
  else {
    for (const [ci, fl, x, y, sx, sy, rot, a] of f.parts) {
      const [u, v, w, h, mx, my] = m.cells[ci];
      g.setTransform(s, 0, 0, s, x * s, y * s); g.rotate(rot); g.scale(sx * (fl & 0x10 ? -1 : 1), sy * (fl & 0x20 ? -1 : 1));
      g.globalAlpha = a; g.globalCompositeOperation = fl & 0x40 ? "lighter" : "source-over";
      g.drawImage(m._atlas, u, v, w, h, -mx, -my, w, h);
    }
    g.setTransform(1, 0, 0, 1, 0, 0); g.globalAlpha = 1;
    if (dark) { g.globalCompositeOperation = "source-in"; g.fillStyle = `rgb(${GL_SHAPE})`; g.fillRect(0, 0, W, H); }
    g.globalCompositeOperation = "source-over";
  }
  cv.classList.add("hd");
  cv.style.width = W / dpr + "px"; cv.style.height = H / dpr + "px";
}
// What is not revealed yet: its shape swept by the light of the "???", the light masked by the
// shape (a picture at the size shown, so its edges stay pixels).
const glShapeUrl = (src, s) => glScaled(src, s).toDataURL();
// a file's name: the game's (its platform and title), then what it shows
function glFileName(m) {
  const p = ((GL.lib && GL.lib.platforms) || []).find((x) => x.games.some((g) => g.key === GL.key)), g = p && p.games.find((x) => x.key === GL.key);
  return [g ? g.title : GL.key, p ? p.name : "", m ? glName(m) : ""].filter(Boolean).join(" ");
}
// a picture (ImageData or canvas) at s pixels a pixel, its pixels kept sharp
function glScaled(src, s) {
  if (src instanceof ImageData) { const o = document.createElement("canvas"); o.width = src.width; o.height = src.height; o.getContext("2d").putImageData(src, 0, 0); src = o; }
  const c = document.createElement("canvas"), g = c.getContext("2d");
  c.width = src.width * s; c.height = src.height * s; g.imageSmoothingEnabled = false;
  g.drawImage(src, 0, 0, c.width, c.height);
  return c;
}
const glSweep = (url) => `<i class="glsweep" style="--shape:url(${url})" aria-hidden="true"></i>`;
// The size of a model's largest frame (its place, whatever its frame).
const glSize = (m) => { const bd = glBackdrop(m); return bd ? [bd.w, bd.h] : [Math.max(...m.frames.map((f) => f.w)), Math.max(...m.frames.map((f) => f.h))]; };

// --- animation: players drawn at the game's own pace (its frames, 60.1 a second) ---
// A player: a canvas, a model, the orientation shown, the animation playing (or none: its frame at rest). The
// animation at rest loops; another plays once (once: then at rest again, and done() if given).
function glPlayer(cv, m, orient) { return { cv, m, orient: orient || m.front, anim: null, t0: 0 }; }
const glPaint = (p, fi) => (p.k ? glDrawAt(p.cv, p.m, fi, false, p.k) : glDraw(p.cv, p.m, fi));     // (p.k: drawn in HD at that size, glDrawAt)
function glPose(p) { glPaint(p, p.m.poses[p.orient] ?? 0); }
const glIdle = (m) => m.anims.find((a) => a.id === m.idle);
function glPlay(p, anim, once) {
  const step = anim && anim.steps.find((s) => s.orient === p.orient);
  if (!step) { glStop(p); return; }
  p.anim = anim; p.step = step; p.once = !!once; p.t0 = performance.now(); p.total = step.times.reduce((a, b) => a + b, 0); p.shown = -1;
  GL.players.add(p);
  if (!GL.raf) GL.raf = requestAnimationFrame(glTick);
}
function glStop(p) { GL.players.delete(p); p.anim = null; glPose(p); }
// a monster in the list: its animation at rest under the pointer
function glHoverPlays(b, m) {
  if (!glIdle(m)) return;
  const p = glPlayer(b.querySelector("canvas"), m);
  b.onpointerenter = b.onfocus = () => glRest(p);
  b.onpointerleave = b.onblur = () => glStop(p);
}
function glRest(p) { glPlay(p, glIdle(p.m)); }                // (no animation at rest: its frame at rest)
function glTick(now) {
  GL.raf = 0;
  const fps = (GL.data && GL.data.fps) || 60;
  for (const p of [...GL.players]) {
    if (!p.cv.isConnected) { GL.players.delete(p); continue; }
    let f = Math.floor((now - p.t0) / 1000 * fps), i = 0;
    if (p.once && f >= p.total) { glRest(p); if (p.done) p.done(); continue; }
    f %= p.total;
    while (f >= p.step.times[i]) f -= p.step.times[i++];
    const fi = p.step.frames[i];
    if (fi !== p.shown) { p.shown = fi; glPaint(p, fi); }
  }
  if (GL.players.size && !GL.raf) GL.raf = requestAnimationFrame(glTick);
}
// (fewer animations: the frames still change, as the game's own)

// --- close-up, as a game's box: over everything (the page dimmed: a click there or Escape closes it), growing from
// its card; every model of the game at one whole scale, the largest that holds the largest of them
// (their sizes as in the game, in every tab), all on the same line (the bottom of the largest one's
// room, in its middle), its animation at rest playing; a click plays its other
// animations one after the other, each once; the left button held turns it (a quarter turn every 48 pixels; the
// other directions of its animation at rest), the wheel zooms (as the bar: from its feet), the wheel's button held moves it (sideways); a
// double click: whole and from the front again; a click of the wheel or on the zoom's percentage: its zoom and place
// as at first; the arrows on its sides, and ← →: the
// previous or next model of the kind, the window staying, its model sliding in. Under it, its other animations as
// buttons without pictures, if it has some: the one chosen plays once. A bar for the zoom (in
// its head), two arrows that turn the model (on its floor), a light behind the model (on its middle, following it), a
// floor under them: a block the stage's width down to its bottom (the bar of the animations on it), the models' feet
// always on it; Space plays its animations as a click. ---
const glIcon = (d, n = 22) => `<svg width="${n}" height="${n}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${d}"/></svg>`;
function glRoom(m, from, d) {
  if (m.kind === "monsters" && GL.data.battle) return glView(m, from, d);
  const old = d && GL.room, haloWas = old && old.room.querySelector(".glhalo").style.transform;
  if (old) { glDrop(old); GL.room = null; } else glClose(true);
  const others = m.anims.filter((a) => a.id !== m.idle), many = glList().length > 1;
  const grounded = m.kind === "characters" || m.kind === "monsters";      // (the others in the middle, no floor)
  const shade = old ? old.shade : document.createElement("div"), room = old ? old.room : document.createElement("section");
  if (!old) {
    shade.className = "boxshade"; shade.onclick = () => glClose();
    room.className = "glroom panel"; room.setAttribute("role", "dialog");
  }
  room.setAttribute("aria-label", glName(m));
  const tip = [m.orients.length > 1 ? t("gl.turn") : "", others.length ? t("gl.click") : ""].filter(Boolean).join("\n");
  const turns = m.orients.length > 1, spin = (c, d, label) => `<button type="button" class="glturn ${c}" title="${esc(t(label))}" aria-label="${esc(t(label))}">${glIcon(d, 30)}</button>`;
  room.innerHTML = `<div class="glhead"><span class="strong">${esc(glName(m))}</span>
      <div class="glzoom" title="${esc(t("gl.zoom"))}"><svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" aria-hidden="true"><circle cx="10.5" cy="10.5" r="6.5"/><path d="m20 20-4.8-4.8"/></svg>
        <input type="range" min="1" max="${GL_ZOOM}" step="0.05" value="1" aria-label="${esc(t("gl.zoom"))}"><button type="button" class="glzv" title="${esc(t("gl.zoom.reset"))}">100 %</button></div>
      <button type="button" class="btn icon ghost small" id="gl-save" title="${esc(t("gl.res.download"))}" aria-label="${esc(t("gl.res.download"))}">${glIcon(GL_ED_ICONS.export, 16)}</button>
      <button type="button" class="btn icon ghost small" id="gl-close" title="${esc(t("close"))}" aria-label="${esc(t("close"))}"><svg width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M3 3l10 10M13 3 3 13"/></svg></button></div>
    <div class="glstage" title="${esc(tip)}"><span class="glhalo"></span>${grounded ? `<span class="glfloor"></span>` : ""}<div class="glmove"><canvas id="gl-big"></canvas></div></div>
    ${turns ? spin("l", "M3 12c0-2.8 4-5 9-5s9 2.2 9 5-4 5-9 5M14.5 14.5 12 17l2.5 2.5", "gl.turn.left") + spin("r", "M21 12c0-2.8-4-5-9-5s-9 2.2-9 5 4 5 9 5M9.5 14.5 12 17l-2.5 2.5", "gl.turn.right") : ""}
    ${many ? `<button type="button" class="glnav prev" title="${esc(t("gl.prev"))}" aria-label="${esc(t("gl.prev"))}">${glIcon("M15 5l-7 7 7 7")}</button>
      <button type="button" class="glnav next" title="${esc(t("gl.next"))}" aria-label="${esc(t("gl.next"))}">${glIcon("M9 5l7 7-7 7")}</button>` : ""}
    ${others.length ? `<div class="glanims">${others.map((a, i) => `<button type="button" class="glanim" data-i="${i}"><span>${esc(t("gl.anim." + a.id))}</span></button>`).join("")}</div>` : ""}
`;
  if (!old) $("app").append(shade, room);
  const big = room.querySelector("#gl-big"), main = glPlayer(big, m), mover = room.querySelector(".glmove"), stage = room.querySelector(".glstage");
  if (!grounded && !others.length) stage.style.paddingBottom = "0";       // (no bar: the whole stage)
  // the common scale: from the largest model but whole screens and sheets, from the window, not the stage (the list
  // under it or not, the same scale; its arrows and head, a list's room kept); a whole screen or sheet: as high (or
  // wide) as the stage holds it; the box: the largest model's room on the floor, else its own
  const [w, h] = glSize(m), common = GL.data.models.filter((x) => !x.fit).reduce(([a, b], x) => { const [c, e] = glSize(x); return [Math.max(a, c), Math.max(b, e)]; }, [0, 0]);
  const [W, H] = grounded ? common : [w, h];
  const s = m.fit ? Math.min((stage.clientWidth - 140) / w, (stage.clientHeight - parseFloat(getComputedStyle(stage).paddingBottom) - 24) / h)
    : old && !old.m.fit ? old.scale : Math.max(1, Math.floor(Math.min((room.clientWidth - 120) * 0.9 / common[0], (room.clientHeight - 140) * 0.9 / common[1])));
  big.style.width = w * s + "px"; big.style.height = h * s + "px";
  mover.style.width = W * s + "px"; mover.style.height = H * s + "px";      // (the largest model's room: each model at its bottom, in its middle)
  // the scene: the floor, a block the stage's width, down against the bar of the animations
  // (its room kept without one), the models' feet in the middle of its top (GL_FEET above the bar), their room on it;
  // the light behind, at that room's middle; the arrows that turn the model on the floor, beside that room (from the
  // window: the same for every model)
  const bar = stage.clientHeight - parseFloat(getComputedStyle(stage).paddingBottom), line = bar - GL_FEET, floor = stage.querySelector(".glfloor");
  const lift = grounded ? line - (bar / 2 + H * s / 2) : 0;   // (the room of the models, centred in the stage, brought down onto it)
  stage.style.setProperty("--hr", Math.min(stage.clientWidth, stage.clientHeight) * 0.42 + "px");      // (the light: the same everywhere)
  const halo = stage.querySelector(".glhalo");
  room.style.setProperty("--half", W * s * 0.55 + "px");
  GL.room = { m, room, shade, main, scale: s, zoom: 1, pan: [0, 0], next: 0 };
  const mark = () => room.querySelectorAll(".glanim").forEach((b) => b.classList.toggle("on", others[+b.dataset.i] === main.anim));
  main.done = mark;
  const play = (a) => { glPlay(main, a, a.id !== m.idle); mark(); };
  const rest = () => { glRest(main); mark(); moved(); };
  const zoom = room.querySelector(".glzoom input"), zv = room.querySelector(".glzv");
  // the floor stays where it is, the model's feet on it: moved (sideways only) or zoomed, its bottom edge stays
  //
  if (floor) { floor.style.top = line - 22 + "px"; room.style.setProperty("--line", stage.offsetTop + line + "px"); }
  // the light on the model's middle, following it (zoomed, moved) half a second behind
  const place = () => {
    if (grounded) GL.room.pan[1] = lift + (1 - GL.room.zoom) * H * s / 2;
    mover.style.transform = `translate(${GL.room.pan[0]}px, ${GL.room.pan[1]}px) scale(${GL.room.zoom})`;
    halo.style.transform = `translate(${stage.clientWidth / 2 + GL.room.pan[0]}px, ${grounded ? line - h * s * GL.room.zoom / 2 : bar / 2 + GL.room.pan[1]}px)`;
    zoom.value = GL.room.zoom; zv.textContent = Math.round(GL.room.zoom * 100) + " %";
    moved();
  };
  const whole = () => { GL.room.zoom = 1; GL.room.pan = [0, 0]; place(); };      // (the percentage, the wheel's click: zoom and place as at first)
  zv.onclick = whole;
  // the zoom (the bar, the wheel): from the model's feet, where it stands (it stays centred: it grows upward)
  const zoomTo = (z) => { GL.room.zoom = z; place(); };
  zoom.oninput = () => zoomTo(+zoom.value);
  const turn = (d) => {
    const order = GL_TURN.filter((o) => m.orients.includes(o)), i = order.indexOf(main.orient);
    if (order.length < 2) return;
    main.orient = order[(i + d + order.length) % order.length]; rest();
  };
  // a click (or Space): its next other animation that it has facing this way, once
  const next = () => {
    const can = others.filter((a) => a.steps.some((st) => st.orient === main.orient));
    if (can.length) play(can[GL.room.next++ % can.length]);
  };
  GL.room.play = next;
  // at once where it stands (no sliding into place), the light from where it was (the model before)
  mover.style.transition = halo.style.transition = "none";
  rest(); place();
  const target = halo.style.transform;
  if (haloWas) halo.style.transform = haloWas;
  mover.getBoundingClientRect(); mover.style.transition = halo.style.transition = "";
  halo.style.transform = target;
  room.querySelectorAll(".glanim").forEach((b) => {
    const a = others[+b.dataset.i];
    b.onclick = () => { if (!a.steps.some((st) => st.orient === main.orient)) main.orient = a.steps[0].orient; play(a); };
  });
  room.querySelectorAll(".glnav").forEach((b) => (b.onclick = () => glSwap(b.classList.contains("next") ? 1 : -1)));
  room.querySelectorAll(".glturn").forEach((b) => (b.onclick = () => turn(b.classList.contains("r") ? 1 : -1)));
  room.querySelector("#gl-close").onclick = () => glClose();
  // (what the game has, downloaded: the picture shown, its frame as it is now)
  room.querySelector("#gl-save").onclick = (ev) => glDesignerExport(ev.currentTarget, [{ id: "picture", name: glFileName(m), render: (k) => glScaled(big, k) }]);
  // (a reload: its direction, zoom and place as they were)
  GL.room.set = (st) => { if (m.orients.includes(st.orient)) main.orient = st.orient; GL.room.zoom = Math.max(1, Math.min(GL_ZOOM, +st.zoom || 1)); GL.room.pan[0] = +st.x || 0; rest(); place(); };
  const again = () => { GL.room.zoom = 1; GL.room.pan = [0, 0]; GL.room.next = 0; main.orient = m.front; rest(); place(); };
  stage.onwheel = (ev) => wheelView(ev, (k) => zoomTo(Math.max(1, Math.min(GL_ZOOM, GL.room.zoom * k))), (dx, dy) => { GL.room.pan = [GL.room.pan[0] + dx, GL.room.pan[1] + dy]; place(); });
  stage.onmousedown = (ev) => { if (ev.button === 1) ev.preventDefault(); };   // (no autoscroll)
  stage.ondblclick = again;
  let drag = null, turned = false;
  stage.onpointerdown = (ev) => { if (ev.button !== 0 && ev.button !== 1) return; drag = { x: ev.clientX, y: ev.clientY, sx: ev.clientX, move: ev.button === 1, moved: false }; stage.setPointerCapture(ev.pointerId); };
  stage.onpointermove = (ev) => {
    if (!drag) return;
    if (!drag.moved && Math.hypot(ev.clientX - drag.x, ev.clientY - drag.y) < 4) return;
    drag.moved = true; stage.classList.toggle("moving", drag.move);
    if (drag.move) { GL.room.pan = [GL.room.pan[0] + ev.clientX - drag.x, GL.room.pan[1] + ev.clientY - drag.y]; place(); }
    else while (Math.abs(ev.clientX - drag.sx) >= GL_STEP) { const d = Math.sign(ev.clientX - drag.sx); turn(d); drag.sx += d * GL_STEP; }
    drag.x = ev.clientX; drag.y = ev.clientY;
  };
  stage.onpointerup = (ev) => { if (drag && !drag.moved && ev.button === 1) whole(); turned = !!(drag && drag.moved && !drag.move); drag = null; stage.classList.remove("moving"); };
  stage.onpointercancel = () => { drag = null; stage.classList.remove("moving"); };
  stage.onclick = (ev) => { if (ev.button === 0 && !turned && ev.detail < 2) next(); turned = false; };   // (the second click of a double click: none)
  const motion = $("app").dataset.motion !== "reduced";
  if (from && motion) {
    const a = from.getBoundingClientRect(), b = room.getBoundingClientRect();
    room.animate([{ transform: `translate(${a.left + a.width / 2 - b.left - b.width / 2}px, ${a.top + a.height / 2 - b.top - b.height / 2}px) scale(${Math.min(a.width / b.width, a.height / b.height)})` },
                  { transform: "none" }], { duration: 380, easing: "cubic-bezier(.22, .8, .24, 1)" });
  } else if (d && motion) {
    big.animate([{ opacity: 0, transform: `translateX(${d * 80}px)` }, { opacity: 1, transform: "none" }], { duration: 240, easing: "cubic-bezier(.22, .8, .24, 1)" });
    room.querySelector(".glhead .strong").animate([{ opacity: 0 }, { opacity: 1 }], { duration: 240 });
  }
  room.querySelector("#gl-close").focus();
}

function glSwap(d) {
  const list = glList().filter(glMet), i = list.indexOf(GL.room.m);
  if (list.length > 1) glRoom(list[(i + d + list.length) % list.length], null, d);
}
const glDrop = (r) => r.room.querySelectorAll("canvas").forEach((cv) => { for (const p of GL.players) if (p.cv === cv) GL.players.delete(p); });
function glClose(now) {
  const r = GL.room;
  if (!r) return;
  if (r.rush && !r.rush.ended) {                               // (a rush: RUN asked when it can be, else given up)
    if (!now && r.quit && r.quit()) return;
    glRushStop();
  }
  GL.room = null;
  glDrop(r);
  if (r.closed) r.closed(now);                                // (a battle: its music stops)
  moved();
  if (now) { r.room.remove(); r.shade.remove(); return; }
  fadeOut(r.room); fadeOut(r.shade);
}
window.addEventListener("keydown", (ev) => {
  if (!GL.room) return;
  if (GL.room.key) { if (GL.room.key(ev)) { ev.preventDefault(); ev.stopPropagation(); } return; }
  if (ev.key === "Escape") { ev.preventDefault(); ev.stopPropagation(); glClose(); }
  else if (ev.key === "ArrowLeft" || ev.key === "ArrowRight") { ev.preventDefault(); ev.stopPropagation(); glSwap(ev.key === "ArrowRight" ? 1 : -1); }
  else if (ev.key === " ") { ev.preventDefault(); ev.stopPropagation(); if (!ev.repeat) GL.room.play(); }   // (Space: its animations, as a click)
}, true);
window.addEventListener("keyup", (ev) => { if (GL.room && ev.key === " ") { ev.preventDefault(); ev.stopPropagation(); } }, true);   // (not the button in focus)
window.addEventListener("hashchange", () => glClose(true));
