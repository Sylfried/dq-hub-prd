// The library (#/library[/<platform>/<game>[/<tab>]]; Sylfried, 2026-11-29: the library and Bonus one page, named the
// library; #/bonus and #/gallery lead there): the platforms, their games, and a game's tabs: Play (its sheet, library.js),
// then its Bonus. Bonus: a part of bonuses unlocked by playing (Sylfried, 2026-11-29; hub/progress.py):
// the games' monsters (a battle), tiles (a map editor), maps (as a save shows them), title screens, graphics and palettes,
// read from the player's own files (hub/gallery.py), drawn as the game draws them (its pixels, its palettes, its frames
// and their durations).
// Sylfried, 2026-11-27: as the boxes in the library, a click shows a model in close-up, the button held turns it; the
// pointer on a model plays its animation at rest (idle: what it does when it does nothing; none for Dragon Warrior's
// monsters), the only one that loops; in close-up a click plays its other animations one after the other, each once,
// and the arrows go to the previous or next model; every model at the same scale. Dragon Warrior first.
"use strict";

const GL = { games: [], lib: null, key: null, platform: null, kind: "play", kinds: {},
             data: null, dataKey: "", players: new Set(), raf: 0, room: null };
const GL_SCALE = 3;                                         // pixels of the screen a pixel of the game, in the list (every tab)
const GL_TURN = ["down", "right", "up", "left"];            // a model turned with the pointer: to its right, step by step
const GL_STEP = 48;                                         // pixels the pointer moves for a quarter turn
const GL_ZOOM = 6;                                          // the close-up's largest zoom
const GL_FEET = 34;                                         // pixels from the models' feet down to the bar of the animations (the floor's top, its edge)
const GL_BOX = 64;                                          // pixels of the game a card holds: a larger model smaller in its card

// A model's name: the game's (in the hub's language), else a hub text by its kind; a boss's second form: the game's
// same name, its phase added (Sylfried, 2026-11-27).
const GL_NAMES = {
  titles: (m) => t("gl." + m.id),
  tiles: (m) => (m.block === "gwaelin" ? t("gl.char.gwaelin") : m.shores.length ? t("gl.block.water_shore", { sides: m.shores.map((x) => t("gl.side." + x)).join(", ") }) : t("gl.block." + m.block)),
  sheets: (m) => t("gl.sheet", { n: m.n }),
  palettes: (m) => t("gl." + m.id.replace("palette.", "pal.")),
};
// a map of DQ IV named (hub/gallery.py dq4_map_label): its place (the game's name, else its kind and letter), its part, its
// level, its area
function gl4MapName(L) {
  if (!L) return "";
  const stage = L.stage != null ? ` (${L.stage})` : "", place = (L.place || t("gl.map4." + L.kind, { x: L.x })) + stage;
  const bits = [L.part && t("gl.map4." + L.part, { n: L.n || "" }).trim(), L.level && t("gl.map4." + L.level, { n: L.ln })].filter(Boolean);
  const part = bits.join(", "), area = L.var ? ` (${L.var})` : "";
  return (part ? t("gl.map4.of", { place, part }) : place) + area;
}
const glName = (m) => {                                     // (the resources: by their group)
  const by = GL_NAMES[m.kind === "resources" ? m.group : m.kind], n = m.name || (by ? by(m) : t("gl.char." + m.id));
  return m.phase ? t(TEXTS["gl.phase." + m.phase] != null ? "gl.phase." + m.phase : "gl.phase.n", { name: n, n: m.phase }) : n;
};
const glGroupName = (g) => t("gl.group." + g);

// --- drawing: a frame's palette indices -> its picture (made once), at the model's scale (whole pixels) ---
// (an enemy on the background of where it is met, Sylfried, 2026-11-28: where the game shows it on it; hub/gallery.py)
// (DQ IV: its scenes, a picture each behind the monster: bestiary4.js, hub/gallery.py _dq4_scene; Dragon Warrior: its two, palette indices)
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
// (DQ IV's monsters, Sylfried, 2026-12-02: a frame made of pieces of the monster's texture, each placed, turned, scaled,
// mirrored and faded as the game draws it: hub/gallery.py _dssa; on its battle's screen at m.at; the pictures loaded first,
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
// A DQ IV boss's fight (hub/gallery.py party, width; Sylfried, 2026-12-14: its picture shows its whole group): its monsters side by side as the game places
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
// The game's pictures in HD (Sylfried, 2026-12-17: sharp pixels, as in the ports, nothing smoothed): a model's frame drawn at the screen's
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
// What is not revealed yet (Sylfried, 2026-12-07): its shape swept by the light of the "???", the light masked by the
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
// a monster in the list: its animation at rest under the pointer (Sylfried, 2026-12-09)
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

// --- the page (Sylfried, 2026-12-02: the games in the menu on the left, app.js): a game's header (its platforms as tabs; its
// title in its sheet, 2026-12-03; its game mode and language beside Play, 2026-12-05), then its tabs: Play and the sheet's
// sections held in place, then its Bonus, those scrolling, Reset after them; its points at the row's right end, always there ---
function glFrame() {
  if ($("gl-grid")) return;
  $("view").innerHTML = `<div class="page gpage">
    <header class="ghead">
      <div class="ghrow">${key("LB")}<div role="tablist" class="hscroll" id="gl-plats" aria-label="${esc(t("platforms"))}"></div>${key("RB")}<button type="button" class="glpoints glsp" id="gl-sp" hidden></button></div>
    </header>
    <section class="jside">
      <div class="stabs-row jkinds">${key("LT")}<div class="stabs-tabs" role="tablist" aria-label="${esc(t("key.section"))}"><div class="stabs-pin" id="gl-pin"><span class="marker"></span></div><div class="stabs-in" id="gl-kinds"><span class="marker"></span></div></div>${key("RT")}<button type="button" class="btn small unlockall" id="gl-all" hidden></button><button type="button" class="glpoints" id="gl-points" hidden></button></div>
      <div class="glgrid" id="gl-grid"></div><div class="gllock" id="gl-lock" hidden></div>
    </section></div>`;
  // the tab shown open whatever was played, or as it was again (Sylfried, 2026-11-29: that tab only)
  $("gl-all").onclick = () => { if (GL.data) glToggleAll(glUnlockTab(), glUnlockOn(), $("gl-grid")); };
}
// A tab's button (or a part's: the published glossary's items, its monsters): everything open, or as it was again. What changes goes out,
// then comes in as it is now: what was revealed by hand, or what was hidden (Sylfried, 2026-12-17, 2026-12-18; what was revealed already
// stays as it is). Libre locked again: the first journal, its hero where its save has him (2026-12-18).
async function glToggleAll(tab, on, root) {
  const was = new Set([...root.querySelectorAll(".glmanual[data-v]")].map((e) => e.dataset.v));
  await glOut(root.querySelectorAll(on ? ".glmanual" : ".hid[data-v], .unmet[data-v], .unheard[data-v]"));
  if (PRD && on && tab !== "maps") await glVeil(tab);       // (hidden again: those revealed one by one too; the maps: Libre alone)
  else await setUnlocked(GL.key, tab, !on);
  if (!on) GL.came = (b, byHand) => !!byHand && !was.has(b);
  const back = tab === "maps" && on;
  if (back) {
    const first = glLogs()[0];
    GL.source = first ? first.id : null; GL.walkKey = null; GL.opened = null; GL.mapId = null; GL.mapView = null;
    if (typeof M4 !== "undefined") M4.key = null;
  }
  glTabs(); glCards(back); GL.came = null;
}
// The header's platforms: the game's versions (app.js sideVersions), the one shown chosen
function glHead() { platTabs($("gl-plats"), sideVersions(GL.key), GL.key, (k) => go("#/library/" + k)); glSp(); }
// The SP (Sylfried, 2026-12-07: success points): every game's achievements' points together (not the rushes' nor the
// quizzes'), at the top right of the library; a click: each platform's games, their points of those to win (hub/bonus.py sp);
// their icon the points' of the game shown (2026-12-07: glPointsIcon, drawn again with them: glPoints)
async function glSp() {
  try { GL.sp = await api("bonus_sp", {}); } catch (e) { return; }
  glSpDraw();
}
function glSpDraw() {
  const el = $("gl-sp"), s = GL.sp;
  if (!el || !s) return;
  el.hidden = false;
  const html = `${glPointsIcon()}<b>${s.earned}</b> SP`;
  if (el.dataset.html !== html) { el.dataset.html = html; el.innerHTML = html; }
  el.title = t("sp.title", { earned: s.earned, total: s.total });
  el.onclick = glSpSummary;
}
function glSpSummary() {
  const S = GL.sp, plats = GL.lib ? GL.lib.platforms : [];
  const sum = (games, k) => games.reduce((a, g) => a + g[k], 0);
  const of = (games) => `<td class="spach muted">${esc(t("sp.ach", { done: sum(games, "done"), n: sum(games, "count") }))}</td><td class="hpts">${sum(games, "earned")} / ${sum(games, "total")} SP</td>`;
  const rows = plats.map((p) => {
    const games = S.games.filter((g) => p.games.some((x) => x.key === g.key));
    if (!games.length) return "";
    const name = (g) => { const x = p.games.find((y) => y.key === g.key); return listTitle(x) + (x.edition ? " · " + x.edition : ""); };
    return `<tr class="spplat"><th>${esc(p.name)}</th>${of(games)}</tr>` +
      games.map((g) => `<tr><td>${esc(name(g))}</td>${of([g])}</tr>`).join("");
  }).join("");
  modal(`<h2 class="t h2">${esc(t("sp.name"))}</h2><p class="muted">${esc(t("sp.title", { earned: S.earned, total: S.total }))}<br>${esc(t("sp.ach", { done: sum(S.games, "done"), n: sum(S.games, "count") }))}</p>
    <div class="histbox"><table class="simple hist sp">${rows}</table></div>`, "wide");
}
// LB / RB: the game's previous or next platform
function glPlatform(d) {
  const es = sideVersions(GL.key), to = es[es.findIndex((e) => e.key === GL.key) + d];
  if (to) go("#/library/" + to.key);
  return true;
}
// Up / down: the previous or next game of the menu (while the focus is in the menu or nowhere).
function glMove(d) {
  const a = document.activeElement;
  if (a && a !== document.body && !a.closest(".side")) return false;
  return sideStep(d);
}

// A game's tabs (Sylfried, 2026-11-29: Play, its sheet, first, every game's, held in place while the others scroll; then
// Achievements, Speedrun (2026-11-30, a game its port times), Journal (2026-12-07), Maps, Jukebox, Bestiary (the monsters and their
// battles; 2026-12-02: named so, the quizzes after it), Quiz, Designer (its messages a part of it since 2026-12-01))
// (the sheet's sections, 2026-12-02: tabs of their own after Play, #/library/<platform>/<game>/<section>; then the Bonus)
const GL_SECTIONS = ["settings", "files"];             // (display, sound and controls: one tab, Settings, 2026-12-07; the phone: Play's APK window)
const GL_ORDER = ["play", ...GL_SECTIONS, "achievements", "journal", "maps", "jukebox", "monsters", "quiz", "tiles"];
const GL_SECTION_NAMES = { settings: "nav.settings", files: "manage" };
const glTabName = (k) => t(k === "monsters" && glHasItems() ? "gl.glossary" : GL_SECTION_NAMES[k] || "gl." + k);     // (the bestiary and the items: the glossary, 2026-12-07)
function glKinds() {
  const g = GL.games.find((x) => x.key === GL.key) || {}, have = new Set(GL.data.kinds), info = LIB.info[GL.key];
  have.add("play");
  if (info) sheetTabs(info).forEach(([id]) => have.add(id));
  if (g.jukebox) have.add("jukebox");
  if (GL.bonus) { if (GL.bonus.achievements.length) have.add("achievements"); if (GL.bonus.journal) have.add("journal"); }    // (a game with points: hub/bonus.py)
  if (GL.bonus && g.gallery) have.add("quiz");              // (its quizzes: the monsters, the sounds)
  if (PRD) have.delete("tiles");                            // (the published edition: no Designer)
  return GL_ORDER.filter((k) => have.has(k));
}
function glTabs() {
  const box = $("gl-kinds"), counts = {};
  for (const m of GL.data.models) counts[m.kind] = (counts[m.kind] || 0) + 1;
  const tracks = JB.key === GL.key && JB.tracks.length ? JB.tracks : GL.tracks && GL.tracks.key === GL.key ? GL.tracks.list : null;
  if (tracks) counts.jukebox = tracks.length;              // (read when the game's Bonus opens: its count at once)
  if (GL.bonus) {
    counts.achievements = `${GL.bonus.achievements.filter((a) => a.done).length}/${GL.bonus.achievements.length}`;
    const J = GL.jour && GL.jour.key === GL.key ? GL.jour.data : GL.bonus.journal;     // (the adventure chosen's: glJournal)
    if (J) counts.journal = `${J.steps.filter((s) => s.done).length}/${J.steps.length}`;
  }
  const pending = GL.pending || new Set(), have = GL_ORDER.filter((k) => glKinds().includes(k) || pending.has(k));
  if (!have.includes(GL.kind) || pending.has(GL.kind)) GL.kind = have[0];
  box.closest(".stabs-row").hidden = !have.length;
  // (the glossary, Sylfried, 2026-12-07 14:49: open, its name and count those of its part chosen in its menu, Items or Bestiary;
  // elsewhere "Glossary", both counted; the map alone counts nothing, 2026-12-09)
  const items = glHasItems() ? GL.data.items : [], gloss = GL.kind === "monsters" && items.length && !glLocked("monsters") && !glMerged() ? glGloss() : null;
  const beasts = GL.data.models.filter((m) => m.kind === "monsters");
  if (gloss === "items") counts.monsters = items.length; else if (!gloss && items.length) counts.monsters = (counts.monsters || 0) + items.length;
  const seen = glAll() ? {} : { monsters: (gloss === "items" ? 0 : beasts.filter(glMet).length) + (gloss === "monsters" ? 0 : items.filter(glItemKnown).length) };
  if (counts.jukebox && GL.seen && !unlocked(GL.key, "jukebox"))
    seen.jukebox = tracks.filter((x) => (x.id.startsWith("BGM") ? GL.seen.musics.includes(x.n) : GL.seen.sounds.includes(x.n + seenSoundBase(GL.seen))) || glOwned(jbBonus(x))).length;
  const count = (k) => (counts[k] == null ? "" : k in seen ? `${seen[k]}/${counts[k]}` : counts[k]);
  const news = glNews();
  // (a tab whose data are still on their way, Sylfried, 2026-12-02: a ring on its button, not opened yet)
  const tab = (k) => (pending.has(k) ? `<button type="button" class="stab loading" role="tab" data-kind="${k}" aria-selected="false" aria-busy="true" aria-disabled="true" title="${esc(t("jb.loading"))}">${esc(glTabName(k))}<span class="jspin" aria-hidden="true"></span></button>`
    : `<button type="button" class="stab" role="tab" data-kind="${k}" aria-selected="${k === GL.kind}">${esc(k === "monsters" && gloss ? t("gl." + gloss) : glTabName(k))}<span class="jcount">${count(k)}</span>${news[k] ? `<span class="newdot" title="${esc(t("bonus.new"))}"></span>` : ""}</button>`);
  // (what is unlocked or not shown alone, Sylfried, 2026-12-02; 12-02 evening: a list under the tab shown, opened by
  // the arrow after its name; not in a tab still to buy)
  const filtered = GL.seen && GL_FILTERED.includes(GL.kind) && !glLocked(GL.kind);
  const arrow = (k) => (k === "monsters" && items.length && !glLocked(k) && !glMerged() ? `<button type="button" class="stabdd glglossdd" aria-haspopup="listbox" title="${esc(t("gl.glossary"))}" aria-label="${esc(t("gl.glossary"))}"><span class="caret">▾</span></button>`
    : filtered && k === GL.kind ? `<button type="button" class="stabdd${glFilter() === "all" ? "" : " on"}" aria-haspopup="listbox" title="${esc(t("gl.filter"))}" aria-label="${esc(t("gl.filter"))}"><span class="caret">▾</span></button>` : "");
  const pin = $("gl-pin");
  const fixed = have.filter((k) => k === "play" || GL_SECTIONS.includes(k));       // (held in place: Play and the sheet's sections)
  pin.innerHTML = `<span class="marker"></span>` + fixed.map(tab).join("") + (have.length > fixed.length ? `<span class="tabsep" aria-hidden="true"></span>` : "");
  // (Reset, after the last tab, Sylfried, 2026-12-05: the game's whole progression, everywhere; a game with points)
  const reset = GL.bonus ? `<button type="button" class="stab stabreset" id="gl-reset" title="${esc(t("gl.ach.reset"))}">${glIcon("M4 12a8 8 0 1 0 2.4-5.7M4 4v4.5h4.5", 15)}<span>${esc(t("gl.reset"))}</span></button>` : "";
  box.innerHTML = `<span class="marker"></span>` + have.filter((k) => !fixed.includes(k)).map((k) => tab(k) + arrow(k)).join("") + reset;
  if ($("gl-reset")) $("gl-reset").onclick = () => { if (!box.dataset.dragged) glReset(); };
  // (the glossary, Sylfried, 2026-12-07 15:15: its arrow always there; its tab clicked, its part chosen first in its menu)
  const glossMenu = () => {
    if (box.dataset.dragged) return;
    const list = dropdown(box.querySelector('[data-kind="monsters"]'), ["items", "monsters"].map((v) => ({ value: v, label: t("gl." + v) })), gloss, (v) => {
      store("hub.gallery.glossary", v); GL.want = null; GL.kind = "monsters"; GL.kinds[GL.key] = GL.kind; glDefault(); glTabs(); glShow();
    });
    list.querySelector(".menu").classList.add("glfiltermenu");
  };
  const gdd = box.querySelector(".glglossdd");
  if (gdd) gdd.onclick = glossMenu;
  const dd = box.querySelector(".stabdd:not(.glglossdd)");
  if (dd) dd.onclick = () => {
    if (box.dataset.dragged) return;
    const list = dropdown(box.querySelector("[aria-selected=true]"), ["all", "on", "off"].map((v) => ({ value: v, label: t("gl.filter." + v) })), glFilter(), (v) => {
      store("hub.gallery.filter", v); glTabs(); glCards(false); if (GL.kind === "jukebox" && typeof jbRows === "function") jbRows(true);
    });
    list.querySelector(".menu").classList.add("glfiltermenu");
  };
  const all = $("gl-all");
  if (all) {
    const on = glUnlockOn();
    all.hidden = !(GL.seen || GL.bonus) || !GL_UNLOCKS.includes(GL.kind) || (PRD && GL.kind === "quiz") || (GL.kind === "monsters" && glMerged());     // (the glossary's parts: each its own)
    all.setAttribute("aria-pressed", on); all.textContent = t((PRD && GL_PRD_UNLOCK[GL.kind] || ["unlock.all", "unlock.reset"])[+on]);
  }
  glPoints();
  [pin, box].forEach((el) => el.querySelectorAll("[data-kind]").forEach((b) => (b.onclick = () => {
    if (box.dataset.dragged) return;
    if (b.dataset.kind === "monsters" && items.length && !pending.has("monsters") && !glLocked("monsters") && !glMerged()) { glossMenu(); return; }     // (to buy: its purchase alone, Sylfried, 2026-12-08)
    if (pending.has(b.dataset.kind)) { GL.want = b.dataset.kind; return; }     // (opened once its data are there)
    GL.want = null;
    GL.kind = b.dataset.kind; GL.kinds[GL.key] = GL.kind; glDefault(); glTabs(); glShow();
  })));
  placeMarker(pin, pin.querySelector("[aria-selected=true]"), "x");
  placeMarker(box, box.querySelector("[aria-selected=true]"), "x");
  glTabsScroll(box);
}
// The tabs' strip scrolls (Sylfried, 2026-11-29): the wheel or a drag moves it, the tab shown in sight, its ends faded where
// more tabs are; Play stays in place before it, and choosing it brings the others back to their start (they slide right).
function glTabsScroll(box) {
  const ends = () => { box.classList.toggle("more-left", box.scrollLeft > 2); box.classList.toggle("more-right", box.scrollLeft + box.clientWidth < box.scrollWidth - 2); };
  const on = box.querySelector("[aria-selected=true]");
  if (!on && box.scrollLeft) box.scrollTo({ left: 0, behavior: $("app").dataset.motion === "reduced" ? "auto" : "smooth" });
  else if (on && (on.offsetLeft < box.scrollLeft || on.offsetLeft + on.offsetWidth > box.scrollLeft + box.clientWidth))
    box.scrollLeft = Math.max(0, on.offsetLeft - (box.clientWidth - on.offsetWidth) / 2);
  ends();
  if (box.dataset.scrolls) return;
  box.dataset.scrolls = "1";
  box.addEventListener("scroll", ends, { passive: true });
  box.addEventListener("wheel", (ev) => {
    if (box.scrollWidth <= box.clientWidth) return;
    ev.preventDefault();
    box.scrollLeft += Math.abs(ev.deltaX) > Math.abs(ev.deltaY) ? ev.deltaX : ev.deltaY;
  }, { passive: false });
  let drag = null;
  box.addEventListener("pointerdown", (ev) => { if (ev.button === 0 && box.scrollWidth > box.clientWidth) drag = { x: ev.clientX, left: box.scrollLeft, moved: false }; });
  box.addEventListener("pointermove", (ev) => {
    if (!drag) return;
    if (!drag.moved && Math.abs(ev.clientX - drag.x) < 6) return;
    drag.moved = true; box.dataset.dragged = "1";
    box.scrollLeft = drag.left - (ev.clientX - drag.x);
  });
  const stop = () => { if (drag && drag.moved) setTimeout(() => delete box.dataset.dragged, 0); drag = null; };
  box.addEventListener("pointerup", stop); box.addEventListener("pointercancel", stop); box.addEventListener("pointerleave", stop);
  new ResizeObserver(ends).observe(box);
}
function glKind(d) {
  const have = [...document.querySelectorAll("#gl-pin [data-kind], #gl-kinds [data-kind]")].map((b) => b.dataset.kind), i = have.indexOf(GL.kind);
  if (!have[i + d]) return true;
  GL.kind = have[i + d]; GL.kinds[GL.key] = GL.kind; glDefault(); glTabs(); glShow();
  return true;
}
// Each tab opened at its place by default (Sylfried, 2026-11-29: at each opening; Bonus entered, a game, a tab): the maps
// on the hero's map at their zoom and place by default, the walk stopped; the walkthrough's
// chapters hidden; the jukebox on its first kind; the lists at their top (glCards(true)); a close-up closed. What the
// player made stays (a message written, a map of the Designer: its view fitted again).
function glDefault() {
  if (GL.room) glClose(true);
  GL.mapId = null; GL.mapView = null;
  if (GL.walk) { GL.walk.on = false; GL.walk.held = null; }
  for (const m of Object.values(GL.msgs || {})) m.page = 0;
  if (GL.eds && GL.eds[GL.key]) GL.eds[GL.key].view = null;
  delete JB.kinds[GL.key];
}

// The models of the kind shown: each at rest, its animation at rest while the pointer is on it; a click: in close-up.
// Every model at the same scale, in every tab (Sylfried, 2026-11-27); a card holds a model of up to 64 pixels of the
// game: a larger one (Dragon Warrior's true Dragonlord) smaller in its card, at its true size in close-up. Whole
// screens and sheets (fit: none holds in a card) at the game's size; models in groups (the tiles by kind of map) under
// their group's name.
const glList = () => GL.data.models.filter((m) => m.kind === GL.kind && (!m.ally_of || PRD) && (!GL_FILTERED.includes(m.kind) || glShows(glMet(m))));      // (a boss's ally that is a boss too: on its boss's sheet, bestiary4.js b4Party)
// the filter of what is unlocked (Sylfried, 2026-12-02): all, unlocked alone, locked alone; the musics and sounds, the
// achievements (the maps no more, 2026-12-08)
const GL_FILTERED = ["jukebox", "achievements"];      // (the glossary: its menu chooses its part, 2026-12-07)
const glFilter = () => (["on", "off"].includes(store("hub.gallery.filter")) ? store("hub.gallery.filter") : "all");
const glShows = (on) => glFilter() === "all" || (glFilter() === "on") === !!on;
// --- what the player has seen (Sylfried, 2026-11-29: the gallery, a part of bonuses unlocked by playing; hub/progress.py):
// the enemies met; all of them when its tab is unlocked (unlocked()), or when nothing is known of the game. The maps work as
// before, whatever was played (his request, the same night): only what a save changes on them follows it. The tiles'
// editor and the battles: to buy (hub/bonus.py TABS). ---
const glAll = () => unlocked(GL.key, "monsters") || !GL.seen;
// (a card of several forms, DQ IV's: met as one of them is, 2026-12-09)
const glSeenAs = (m, k) => (m.forms || [m.n]).some((n) => GL[k].enemies.includes(n));
const glMet = (m) => glAll() || m.kind !== "monsters" || glSeenAs(m, "seen") || glOwned("enemy." + m.n);   // (or bought: 2026-11-29)
// new: met in the game, not opened in the hub yet (Sylfried, 2026-11-29); the musics and sounds: heard, not played here
const glNew = (m) => !!(m.kind === "monsters" && GL.seen && GL.viewed && glSeenAs(m, "seen") && !glSeenAs(m, "viewed"));
function glNews() {
  const S = GL.seen, V = GL.viewed;
  if (!S || !V) return {};
  const fresh = (k) => S[k].filter((n) => !V[k].includes(n)).length;
  return { monsters: fresh("enemies"), jukebox: fresh("musics") + fresh("sounds"), achievements: fresh("achievements") };
}
const GL_UNKNOWN = "???";
// The Play tab: the game's sheet (library.js), the library's data its own. (Its own name: as glPlay, the animations' player,
// it took that one's place, and no model moved any more; 2026-12-02.)
function glPlayTab(fresh) {
  const box = $("gl-grid");
  if (GL.kind !== "play" || !box.classList.contains("glplay")) return;
  if (box.dataset.sheet === GL.key && $("sheet")) return;  // (drawn while the game loaded: kept as it is, nothing moves)
  box.dataset.sheet = GL.key;
  box.onwheel = box.onpointerdown = box.onpointermove = box.onpointerup = box.onpointercancel = box.ondblclick = null;
  box.style.backgroundImage = "";
  box.innerHTML = `<section class="sheet" id="sheet"></section>`;
  return SHEET.sheet(fresh);
}
// A section of the sheet (Sylfried, 2026-12-02: a tab of its own): display and sound (the port's settings), controls, the
// files (Manage), the phone.
async function glSection(fresh) {
  const box = $("gl-grid"), k = GL.key, kind = GL.kind;
  box.onwheel = box.onpointerdown = box.onpointermove = box.onpointerup = box.onpointercancel = box.ondblclick = null;
  box.style.backgroundImage = "";
  box.innerHTML = skAt(k + "|" + kind, box.clientWidth) || `<div class="stab-body" id="stab"></div>`;   // (its places, while its game is read)
  const info = await gameInfo(k).catch(() => null);
  if (!info || GL.key !== k || GL.kind !== kind) return;
  if (!$("stab")) box.innerHTML = `<div class="stab-body" id="stab"></div>`;
  await SHEET["tab_" + kind](info, $("stab"));
  if (fresh) animateIn($("stab"), 0);
}
// Everything again after the game's files changed (its sheet, its state in the list, its Bonus).
async function glRefresh() {
  GL.lib = null; GL.dataKey = ""; GL.kept = {}; LIB.info = {}; APP.entered = false;
  await APP.views.gallery.show([...GL.key.split("/"), GL.kind]);
}
// a tab opened: the one shown stays until all of it is there (Sylfried, 2026-12-10: app.js hold)
const glShow = () => hold($("gl-grid"), () => glCards(true));
// a tab drawn; an error meanwhile (Sylfried, 2026-11-29: the Play tab's sheet left in the Resources tab): the tab emptied and
// the error told, nothing of the tab before left in it
function glCards(fresh) {
  const k = GL.key, kind = GL.kind;
  clearTimeout(GL.skTimer);                                 // (its parts' places, once drawn: its loading next time, app.js skKeep)
  if (kind !== "play") GL.skTimer = setTimeout(() => { if (GL.key === k && GL.kind === kind) skKeep($("gl-grid"), k + "|" + kind, kind); }, 1500);
  let drawn;
  try { drawn = glCardsIn(fresh); } catch (e) {
    console.error(e);
    const box = $("gl-grid");
    if (box) { box.className = "glgrid"; box.innerHTML = `<p class="muted glerr">${esc(String((e && e.message) || e))}</p>`; }
  }
  setTimeout(jbMini);                                       // (the maps: always there; elsewhere: as the sound is)
  return drawn;
}
// a tab still to buy (Sylfried, 2026-12-07 14:49): its content drawn behind, blurred, nothing in it answering (GL.peek: its
// bonus seen as owned meanwhile; no music, no keys), its price asked in a window in the middle
const glLocked = (k) => { const b = GL_BONUS_OF[k], was = GL.peek; if (!b || !GL.bonus) return false; GL.peek = null; const no = !glOwned(b); GL.peek = was; return no; };
function glCardsIn(fresh) {
  const box = $("gl-grid"), lock = $("gl-lock"), locked = glLocked(GL.kind) ? GL_BONUS_OF[GL.kind] : null;
  GL.peek = locked;
  box.classList.toggle("glpeek", !!locked); box.inert = !!locked;
  if (lock) {
    lock.hidden = !locked;
    lock.innerHTML = locked ? glShopCard(locked) : "";
    if (locked) { lock.style.top = box.offsetTop + "px"; glShopBind(lock); if (fresh) animateIn(lock, 0); }
  }
  return glCardsDraw(fresh);
}
function glCardsDraw(fresh) {
  const box = $("gl-grid"), list = glList();
  if (GL.edWant && GL.kind === "tiles" && GL.data.maps && GL.data.maps.editor) { glEd().mode = GL.edWant; GL.edWant = null; }
  box.classList.toggle("glplay", GL.kind === "play");
  // (another tab: nothing of the Play tab's sheet left in it, Sylfried, 2026-12-01: the sheet squeezed in the Resources tab)
  if (GL.kind !== "play") { if (LIB.big) SHEET.closeUp(false); stopVideo(); if (box.querySelector("#sheet")) box.innerHTML = ""; }
  if (GL.kind !== "quiz") glQuizStop();
  if (GL.kind === "play") { box.className = "glgrid glplay"; jbMini(); return glPlayTab(fresh); }
  if (GL_SECTIONS.includes(GL.kind)) { box.className = "glgrid glsection"; jbMini(); return glSection(fresh); }
  box.classList.remove("glsection");                         // (a section left for another tab: its block layout undid the tab's grid)
  box.classList.toggle("glmaps", GL.kind === "maps" && !!(GL.data.maps || GL.data.maps4));
  box.classList.toggle("glfights", !PRD && GL.kind === "monsters" && !!GL.data.battle && glGloss() === "monsters");
  box.classList.toggle("glitems", !PRD && GL.kind === "monsters" && glGloss() === "items");
  box.classList.toggle("glgloss", GL.kind === "monsters" && glMerged());     // (the published glossary: glGlossary)
  box.classList.toggle("gledit", GL.kind === "tiles" && !!(GL.data.maps && GL.data.maps.editor) && glOwned("designer") && glEdMode() !== "message");
  box.classList.toggle("gljuke", GL.kind === "jukebox");
  box.classList.toggle("glquizzes", GL.kind === "quiz" && glOwned("quiz"));
  const message = GL.kind === "tiles" && glOwned("designer") && !!GL.data.maps && glEdMode() === "message";
  box.classList.toggle("glmsgs", message);
  box.classList.toggle("glbonus", ["achievements", "journal"].includes(GL.kind) || !!(GL_BONUS_OF[GL.kind] && !glOwned(GL_BONUS_OF[GL.kind])));
  if (GL.kind === "jukebox") { box.onwheel = box.onpointerdown = box.onpointermove = box.onpointerup = box.onpointercancel = box.ondblclick = null; box.style.backgroundImage = ""; return jbMount(box, GL.key); }
  if (box.querySelector("#jb-list")) box.innerHTML = "";
  jbMini();                                                  // (the jukebox left: its mini player)
  if (GL.kind === "achievements") { return glAchievements(fresh); }
  if (GL.kind === "journal") { return glJournal(fresh); }
  if (GL.kind === "quiz") { return glQuiz(fresh); }
  if (GL.kind === "tiles" && GL.data.messages4) { box.classList.add("glmsgs"); return glMessages4(fresh); }
  if (GL.kind === "monsters" && glMerged()) { return glGlossary(fresh); }
  if (GL.kind === "monsters" && glGloss() === "items") { return glItems(fresh); }
  if (GL.kind === "monsters" && GL.data.battle) { return PRD ? glBeasts(fresh) : glFightCards(fresh); }
  if (message) { return glMessages(fresh); }
  if (GL.kind === "tiles" && GL.data.maps && GL.data.maps.editor) { return glEditor(fresh); }
  if (GL.kind === "maps" && GL.data.maps4) { return m4Show(fresh); }
  if (GL.kind === "maps" && GL.data.maps) { return glShowMap(fresh); }
  box.onwheel = box.onpointerdown = box.onpointermove = box.onpointerup = box.onpointercancel = box.ondblclick = null;
  box.style.backgroundImage = box.style.backgroundPosition = box.style.backgroundSize = "";
  // each group its own grid, its cards' size from its models (a palette and a title screen side by side: each its own)
  const groups = [];
  list.forEach((m, i) => { if (!groups.length || m.group !== list[i - 1].group) groups.push([]); groups[groups.length - 1].push(i); });
  const sizes = groups.map((ids) => {
    const ms = ids.map((i) => list[i]), fits = ms.filter((m) => Math.max(...glSize(m)) <= GL_BOX), s = fits.length ? GL_SCALE : 1;
    const [cw, ch] = (fits.length ? fits : ms).reduce(([w, h], m) => { const [a, b] = glSize(m); return [Math.max(w, a), Math.max(h, b)]; }, [0, 0]);
    const cap = ms[0].atlas ? Math.min(1, 192 / Math.max(cw, ch)) : 1;     // (DQ IV's pictures, up to 1024 pixels: each made smaller in its card)
    return { s, cw: cw * cap, ch: ch * cap };
  });
  box.innerHTML = groups.map((ids, g) => `<section class="glsub" style="--cell:${Math.max(120, sizes[g].cw * sizes[g].s + 28)}px">${
    list[ids[0]].group ? `<h3 class="glgroup">${esc(glGroupName(list[ids[0]].group))}</h3>` : ""}${ids.map((i) => `<button type="button" class="glcard" data-i="${i}" data-g="${g}" title="${esc(glName(list[i]))}">
      <span class="glpic" style="height:${sizes[g].ch * sizes[g].s}px"><canvas></canvas></span><span class="glname">${esc(glName(list[i]))}</span></button>`).join("")}</section>`).join("");
  box.querySelectorAll(".glcard").forEach((b) => {
    const m = list[+b.dataset.i], { s, cw, ch } = sizes[+b.dataset.g], cv = b.querySelector("canvas"), p = glPlayer(cv, m), [w, h] = glSize(m), k = Math.min(s, cw * s / w, ch * s / h);
    const draw = () => { glPose(p); cv.style.width = cv.width * k + "px"; cv.style.height = cv.height * k + "px"; };
    if (m.atlas && !m._atlas) glAtlases({ models: [m], resources: true }).then(() => cv.isConnected && draw());     // (DQ IV's pictures: each loaded as its card shows)
    else draw();
    b.onpointerenter = () => glRest(p);
    b.onpointerleave = () => glStop(p);
    b.onfocus = b.onpointerenter; b.onblur = b.onpointerleave;
    b.onclick = () => glRoom(m, b);
  });
  if (fresh) { box.scrollTop = 0; animateIn(box, 0); }
}

// --- the glossary (Sylfried, 2026-12-07): the bestiary's tab, its items and its monsters (the bestiary), one or the other
// chosen in the tab's menu (14:49); every item of the game by kind (hub/gallery.py ITEM_KINDS; no debug one), each shown once owned in the game or bought
// (5 points: hub/bonus.py ITEM_PRICE), like the monsters; its icon, its name, what it raises worn, what a shop asks and gives for it;
// the kinds side by side (2026-12-08); the one chosen: its sheet beside them (2026-12-09), all that the game has of it ---
const GL_ITEM_KINDS = ["weapon", "armor", "shield", "helmet", "accessory", "tool", "key"];     // (the armours before the shields, Sylfried, 2026-12-17)
const GL_ITEM_STATS = ["atk", "def", "str", "agi", "wis", "luck"];
const glHasItems = () => !!(GL.data && GL.data.items && GL.data.items.length);
const glGloss = () => (glHasItems() && store("hub.gallery.glossary") !== "monsters" ? "items" : "monsters");
const glMerged = () => PRD && glHasItems() && !!GL.data.battle;          // (the published edition: items and monsters in one tab, glGlossary)
const glItemKnown = (i) => !GL.seen || glItemMine(i) || glOwned("item." + i.n);     // (the items: a button of their own to unlock them, Sylfried, 2026-12-17)
// (shown only because it, or its tab, was unlocked by hand: not got in the game, nor bought, nor given)
const glByHand = (tab, mine, b) => (unlocked(GL.key, tab) || unlocked(GL.key, b)) && !mine && !(GL.bonus && (GL.bonus.bought[b] || (GL.bonus.free || []).includes(b)));
const glItemMine = (i) => !!GL.seen && (GL.seen.items || []).includes(i.n);
const glItemOf = (n) => (GL.data.items || []).find((i) => i.n === n);
const glItemStat = (k) => (GL.data.stats && GL.data.stats[k]) || glStatLabel(k);
const glItemPrice = (i) => (i.price ? (i.price[0] === i.price[1] ? String(i.price[0]) : i.price.join("-")) : "--");
// a cell of the game's icons (hub/gallery.py: 32 x 32 pixels, 32 a row), none in a game without any
const glItemIcon = (cell, more = "") => (GL.data.icons ? `<span class="giicon" style="--x:${cell % 32};--y:${cell >> 5}" ${more}></span>` : "");
// a place a shop is in, shown by its name once explored (DQ IV: any of its maps)
const glAllMaps = () => !PRD && unlocked(GL.key, "maps");       // (the published edition's button: Libre alone, nothing of a journal)
const glPlaceSeen = (id) => !GL.seen || glAllMaps() || m4Group(id).maps.some((m) => GL.seen.maps.includes(m.id));
const glHidden = (names) => [...new Set(names)].sort((a, b) => (a === GL_UNKNOWN) - (b === GL_UNKNOWN));      // (what is not known yet: last, once)
function glSoldAt(i) {
  if (GL.data.maps4) return glHidden((i.sold || []).filter(m4Group).map((id) => (glPlaceSeen(id) ? m4Place(id) : GL_UNKNOWN)));
  const seen = (m) => !GL.seen || glAllMaps() || GL.seen.maps.includes(m.number);
  const sells = (n) => n.service && ["weapons", "tools", "keys", "fairy"].includes(n.service.kind) && (n.service.items || []).some((x) => x.name === i.name);
  return GL.data.maps ? glHidden(GL.data.maps.groups.flatMap((g) => g.maps).filter((m) => (m.npcs || []).some(sells)).map((m) => (seen(m) ? glMapName(m) : GL_UNKNOWN))) : [];
}
// where a chest (DQ IV: a chest, a jar, a drawer) holds it, its place named once seen
function glFoundAt(i) {
  if (GL.data.maps4) return glHidden((i.found || []).filter(m4Group).map((id) => (glPlaceSeen(id) ? m4Place(id) : GL_UNKNOWN)));
  const seen = (m) => !GL.seen || glAllMaps() || GL.seen.maps.includes(m.number);
  return GL.data.maps ? glHidden(GL.data.maps.groups.flatMap((g) => g.maps).filter((m) => (m.chests || []).some((c) => c.name === i.name)).map((m) => (seen(m) ? glMapName(m) : GL_UNKNOWN))) : [];
}
// (a question mark in the game's own letters, made big: the sheet of one not known yet, Sylfried, 2026-12-17)
const glItemQ = () => `<span class="giq" style="font-family:${GL.key === "mobile/dq4" ? '"gf-dq4"' : '"gf-nes"'},serif" aria-hidden="true">?</span>`;
function glItemUnknown() {
  const q = `<p class="mystery">${GL_UNKNOWN}</p>`, part = (k) => `<section><h4>${esc(t("gl.item." + k, { who: GL.data.wearers && GL.data.wearers[6] ? GL.data.wearers[6].name : "" }))}</h4>${q}</section>`;
  return `<div class="gihead">${glItemQ()}<h3>${GL_UNKNOWN}</h3></div>${q}${["fx", "wear", "price", "sold", "drop", "found"].map(part).join("")}`;
}
// The published edition's glossary (his rules, 2026-12-17, 2026-12-18): its sheets in a carousel in the middle, the one chosen in front, as wide
// as they need; its list on the right, numbered (the items by kind), a click there brings its sheet. One not known: "???" in the list, its sheet
// a question mark and "???", a click on it unlocks it; one unlocked by hand: a click on its sheet hides it again (their tooltips say which).
// rows: [{b: its bonus key, num, name: its name or null, icon: html, known, hand, head: a heading before it}]; o: {width, sheet(r), at, pick(r, card, chosen)}
function glShelf(box, rows, o) {
  const tip = (r) => (!r.known ? ` title="${esc(t("bonus.unlock"))}"` : r.hand ? ` title="${esc(t("bonus.hide"))}"` : "");
  const card = (r) => `<article class="gisheet panel${r.known ? "" : " unmet"}${r.hand ? " glmanual" : ""}${r.known && !r.hand ? "" : " glclick"}${
    glCame(r.b, r.hand) ? " glreveal" : ""}" data-v="${esc(r.b)}"${tip(r)}></article>`;
  const fill = (r, el) => { if (!el.dataset.ready) { el.dataset.ready = 1; el.innerHTML = r.known ? o.sheet(r) : glItemUnknownOf(r); } };
  const on = !!o.tab && unlocked(GL.key, o.tab);
  const aside = `<aside class="glshelfl panel">${o.tab ? `<div class="glshelfbar"><button type="button" class="btn small glhalfall" aria-pressed="${on}">${esc(t(on ? "unlock.reset" : "unlock.all"))}</button></div>` : ""}${rows.map((r) => `${r.head || ""}<button type="button" class="glirow${r.known ? "" : " unmet"}${r.hand ? " glmanual" : ""}${glCame(r.b, r.hand) ? " glreveal" : ""}" data-v="${esc(r.b)}">
      <span class="ginum muted small">${r.num}</span><span class="giname">${r.icon || ""}${r.known ? `<span>${esc(r.name || GL_UNKNOWN)}</span>` : `<span class="mystery">${GL_UNKNOWN}</span>`}</span></button>`).join("")}</aside>`;
  box.classList.add("glshelves"); box.classList.toggle("flat", !!o.flat);
  const bind = () => { const b = box.querySelector(".glhalfall"); if (b) b.onclick = () => glToggleAll(o.tab, on, box); };
  let at = -1;
  const click = (ev, k) => {                                  // (the sheet in front: a click unlocks it, or hides it again)
    const r = rows[k];
    if (k !== at || ev.target.closest("button") || (r.known && !r.hand)) return;
    if (!r.known) glBuy(r.b); else glHide(r.b, rows.map((x) => x.b));
  };
  if (o.flat) {                                               // (Dragon Warrior's items, Sylfried, 2026-12-18: the list on the left, the sheet on the right)
    box.innerHTML = aside + `<div class="glshelf"></div>`;
    const list = [...box.querySelectorAll(".glshelfl button.glirow")], place = box.querySelector(".glshelf");
    const go = (k, first) => {
      at = k; list.forEach((x, j) => x.setAttribute("aria-pressed", j === k)); list[k].scrollIntoView({ block: "nearest" });
      place.innerHTML = card(rows[k]); const el = place.firstElementChild;
      fill(rows[k], el); o.pick(rows[k], el, true);
      if (!first) { el.classList.remove("glreveal"); void el.offsetWidth; el.classList.add("glreveal"); }
      el.onclick = (ev) => click(ev, k);
    };
    list.forEach((x, k) => (x.onclick = () => go(k)));
    if (rows.length) go(Math.max(0, o.at), true);
    bind();
    return null;
  }
  box.innerHTML = `<div class="glshelf" style="--shelfw:${o.width}px">${glCarouselHtml(rows.map(card), o.label, false)}</div>` + aside;
  const list = [...box.querySelectorAll(".glshelfl button.glirow")], slots = [...box.querySelectorAll(".glcslot")];
  const car = glCarousel(box.querySelector(".glcar"), Math.max(0, o.at), (i) => {
    at = i;
    list.forEach((x, k) => x.setAttribute("aria-pressed", k === i));
    list[i].scrollIntoView({ block: "nearest" });
    for (let k = Math.max(0, i - 3); k <= Math.min(rows.length - 1, i + 3); k++) {     // (the sheets in sight only, made once)
      fill(rows[k], slots[k].firstElementChild);
      o.pick(rows[k], slots[k].firstElementChild, k === i);
    }
  });
  list.forEach((x, k) => (x.onclick = () => car.go(k)));
  slots.forEach((slot, k) => (slot.firstElementChild.onclick = (ev) => click(ev, k)));
  bind();
  return car;
}
const glItemUnknownOf = (r) => (r.b.startsWith("item.") ? glItemUnknown() : glBeastUnknown(r.num));
function glItemSheet(i) {
  const list = (a) => (a.length ? `<ul>${a.map((x) => `<li>${esc(x)}</li>`).join("")}</ul>` : ""), line = (a) => (a.length ? `<p>${esc(a.join(", "))}</p>` : ""), part = (k, html, vars) => (html ? `<section><h4>${esc(t("gl.item." + k, vars))}</h4>${html}</section>` : "");
  const does = GL_ITEM_STATS.filter((k) => i[k] != null).map((k) => `${glItemStat(k)} +${i[k]}`)
    .concat((i.fx || []).map(([k, a, b, c]) => t("gl.ifx." + k, { a: k === "raise" ? glItemStat(a) : a || GL_UNKNOWN, b, c })), i.use ? [t("gl.iuse." + i.use)] : []);
  const wear = (i.wear || []).map((k) => [GL.data.wearers[k], k]).map(([w, k]) => glItemIcon(w.icon, `role="img" title="${esc(w.name || t(k ? "gl.map4.heroine" : "gl.map4.hero"))}" aria-label="${esc(w.name || t(k ? "gl.map4.heroine" : "gl.map4.hero"))}"`)).join("");
  const n = (v) => v.toLocaleString(LANG), costs = [...(i.kind === "key" ? [] : [["buy", i.price ? i.price.filter((v, k, all) => all.indexOf(v) === k).map(n).join("-") : "--"], ["sell", i.sell ? n(i.sell) : "--"]]),
    ...(i.tokens ? [["casino", t("gl.item.tokens", { n: n(i.tokens) })]] : []), ...(i.medals ? [["medals", n(i.medals)]] : [])];
  const drops = glHidden(GL.data.models.filter((m) => m.kind === "monsters" && m.drop === i.n).map((m) => (glMet(m) && glDropKnown(m) ? glName(m) + (m.rate > 1 ? ` (1/${n(m.rate)})` : "") : GL_UNKNOWN)));
  return `<div class="gihead">${glItemIcon(i.icon)}<h3>${esc(i.name || GL_UNKNOWN)}</h3></div>${i.desc ? `<p>${esc(i.desc)}</p>` : ""}${
    part("fx", list(does))}${part("wear", wear && `<div class="giwear">${wear}</div>`)}${
    part("price", costs.length ? `<dl>${costs.map(([k, v]) => `<dt>${esc(t("gl.item." + k))}</dt><dd>${esc(v)}</dd>`).join("")}</dl>` : "")}${
    part("sold", line(glSoldAt(i)))}${part("drop", line(drops))}${part("found", line(glFoundAt(i)))}${(i.said || []).length ? part("said", `<p class="muted">${esc(i.said.join(" "))}</p>`, { who: GL.data.wearers[6].name }) : ""}`;
}
function glGlossary(fresh) {                                  // (the items on the left, the monsters on the right, each with its list and its button)
  const box = $("gl-grid");
  box.onwheel = box.onpointerdown = box.onpointermove = box.onpointerup = box.onpointercancel = box.ondblclick = null;
  box.style.backgroundImage = "";
  if (!box.querySelector("#gl-hitems")) box.innerHTML = `<div class="glhalf" id="gl-hitems"></div><div class="glhalf" id="gl-hbeasts"></div>`;
  glItems(false, $("gl-hitems")); glBeasts(false, $("gl-hbeasts"));
  if (fresh) animateIn(box, 0);
}
function glItems(fresh, box = $("gl-grid")) {
  const its = GL.data.items, top = box.scrollTop;
  box.onwheel = box.onpointerdown = box.onpointermove = box.onpointerup = box.onpointercancel = box.ondblclick = null;
  box.style.backgroundImage = "";
  box.style.setProperty("--icons", GL.data.icons ? `url("${GL.data.icons}")` : "none");
  const raises = (i) => GL_ITEM_STATS.filter((k) => i[k] != null).map((k) => `${["atk", "def"].includes(k) ? glStatLabel(k) : glItemStat(k)} +${i[k]}`).join(", ");
  const row = (i) => (glItemKnown(i) ? `<button type="button" class="glirow" data-n="${i.n}"><span class="giname">${glItemIcon(i.icon)}<span>${esc(i.name || GL_UNKNOWN)}${raises(i) ? ` <span class="muted small">${esc(raises(i))}</span>` : ""}</span></span>${i.kind === "key" ? "" : `<span class="giprice small">${esc(glItemPrice(i))}</span><span class="giprice small">${esc(i.sell || "--")}</span>`}</button>`
    : `<button type="button" class="glirow unmet" data-n="${i.n}" title="${esc(glBuyHint("item." + i.n, t("gl.item.unmet")))}"><span class="giname">${glItemIcon(i.icon)}<span class="mystery">${GL_UNKNOWN}</span></span>${glTag("item." + i.n)}</button>`);
  if (PRD) {                                                 // (by kind, by their number in the game: glShelf)
    const one = Math.min(...its.map((i) => i.n)) === 0 ? 1 : 0;      // (numbered from 1, whatever the game counts from)
    const rows = GL_ITEM_KINDS.flatMap((k) => {
      const all = its.filter((i) => i.kind === k).sort((a, b) => a.n - b.n);
      return all.map((i, j) => ({ b: "item." + i.n, num: i.n + one, name: i.name, icon: glItemIcon(i.icon), known: glItemKnown(i), hand: glItemKnown(i) && glByHand("items", glItemMine(i), "item." + i.n), i,
        head: j ? "" : `<h3 class="glirow"><span>${esc(t("gl.ikind." + k))}<span class="jcount">${all.filter(glItemKnown).length}/${all.length}</span></span></h3>` }));
    });
    glShelf(box, rows, { width: 440, label: t("gl.items"), tab: "items", flat: /^(nes|famicom)\//.test(GL.key), sheet: (r) => glItemSheet(r.i), at: rows.findIndex((r) => GL.item && GL.item.key === GL.key && r.i.n === GL.item.n),
      pick: (r, card, chosen) => { if (chosen) GL.item = { key: GL.key, n: r.i.n }; } });
    if (fresh) animateIn(box, 0);
    return;
  }
  box.innerHTML = `<div class="glilists">` + GL_ITEM_KINDS.filter((k) => its.some((i) => i.kind === k)).map((k) => {
    const all = its.filter((i) => i.kind === k), head = `<span>${esc(t("gl.ikind." + k))}<span class="jcount">${all.filter(glItemKnown).length}/${all.length}</span></span>`;
    return `<section class="glisec panel"><h3 class="glirow">${head}${k === "key" ? "" : ["buy", "sell"].map((x) => `<span class="giprice muted small">${esc(t("gl.item." + x))}</span>`).join("")}</h3>${all.map(row).join("")}</section>`;
  }).join("") + `</div><aside class="gisheet panel" aria-live="polite" hidden></aside>`;
  const sheet = box.querySelector(".gisheet"), rows = [...box.querySelectorAll("button.glirow:not(.unmet)")];
  const show = (b) => {
    GL.item = { key: GL.key, n: +b.dataset.n };
    rows.forEach((x) => x.setAttribute("aria-pressed", x === b));
    sheet.hidden = false; sheet.scrollTop = 0; sheet.innerHTML = glItemSheet(glItemOf(GL.item.n));
    sheet.classList.remove("glreveal"); void sheet.offsetWidth; sheet.classList.add("glreveal");
  };
  rows.forEach((b) => (b.onclick = () => show(b)));
  const was = rows.find((b) => GL.item && GL.item.key === GL.key && +b.dataset.n === GL.item.n) || rows[0];
  if (was) show(was);
  box.querySelectorAll(".glirow.unmet").forEach((b) => (b.onclick = () => glBuy("item." + b.dataset.n)));
  box.scrollTop = fresh ? 0 : top;
  if (fresh) animateIn(box, 0);
}

// The published edition's bestiary (his rule, 2026-12-17): as the items, a list beside one enemy's sheet, one enemy at a time: its
// picture alone, its moves at rest, its stats and drop, its phases; no battle, no scenery, no music
const glSprite = (m) => ({ ...m, kind: "sprite", _img: null });       // (without its battle's scenery)
function glBox(m, dark) {                                   // -> [x0, y0, x1, y1] of its first frame's pixels, or null
  const { width: w, height: h, data: d } = glImage(glSprite(m), 0, dark);
  let x0 = w, y0 = h, x1 = -1, y1 = -1;
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) if (d[4 * (y * w + x) + 3]) { x0 = Math.min(x0, x); x1 = Math.max(x1, x); y0 = Math.min(y0, y); y1 = Math.max(y1, y); }
  return x1 < 0 ? null : [x0, y0, x1, y1];
}
// (a monster's size as the game draws it, its first picture's pieces, without loading its texture: [w, h])
function glExtent(m) {
  const f = m.frames[0];
  if (!f.parts) { const r = glBox(m); return r ? [r[2] - r[0] + 1, r[3] - r[1] + 1] : [1, 1]; }
  let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
  for (const [ci, , x, y, sx, sy, rot] of f.parts) {
    const [, , w, h, mx, my] = m.cells[ci], c = Math.cos(rot), s = Math.sin(rot);
    for (const [px, py] of [[-mx, -my], [w - mx, -my], [-mx, h - my], [w - mx, h - my]]) {
      const ax = px * sx, ay = py * sy, X = x + ax * c - ay * s, Y = y + ax * s + ay * c;
      x0 = Math.min(x0, X); x1 = Math.max(x1, X); y0 = Math.min(y0, Y); y1 = Math.max(y1, Y);
    }
  }
  return x1 > x0 ? [x1 - x0, y1 - y0] : [1, 1];
}
// (the monsters drawn at one scale, the biggest filling its frame: a slime smaller than the last boss; Sylfried, 2026-12-17)
function glBeastScale(w, h) {
  if (!GL.beastSize || GL.beastSize.key !== GL.key) {
    const all = GL.data.models.filter((m) => m.kind === "monsters" || m.kind === "forms").map(glExtent);
    GL.beastSize = { key: GL.key, w: Math.max(...all.map((x) => x[0])), h: Math.max(...all.map((x) => x[1])) };
  }
  return Math.min(w / GL.beastSize.w, h / GL.beastSize.h);
}
// A carousel (Sylfried, 2026-12-17: the quizzes, the bestiary): the card chosen in the middle, set apart from the others on each side,
// smaller, turned and dimmer; the arrows, the wheel, a click on a card or the slider move it, each step sliding there. Its cards
// are .glcslot in its .glctrack; `pick(i)` once a card is the one chosen.
function glCarousel(rail, at, pick) {
  const track = rail.querySelector(".glctrack"), slots = [...track.children], [prev, next] = rail.querySelectorAll(".glcnav"), bar = rail.querySelector(".glcbar");
  let i = Math.max(0, Math.min(slots.length - 1, at || 0)), wheel = 0;
  const place = (instant) => {
    slots.forEach((c, k) => { c.classList.toggle("on", k === i); c.style.setProperty("--d", Math.max(-3, Math.min(3, k - i))); c.firstElementChild.inert = k !== i; });
    const c = slots[i];
    if (!c) return;
    track.style.transition = instant ? "none" : "";
    track.style.transform = `translateX(${rail.clientWidth / 2 - (c.offsetLeft + c.offsetWidth / 2)}px)`;
    if (instant) void track.offsetWidth;
    track.style.transition = "";
    prev.disabled = i === 0; next.disabled = i === slots.length - 1;
    if (bar) { bar.value = i + 1; bar.nextElementSibling.textContent = `${i + 1}/${slots.length}`; }
  };
  const go = (k) => { k = Math.max(0, Math.min(slots.length - 1, k)); if (k === i) return; i = k; place(); pick(i, slots[i]); };
  prev.onclick = () => go(i - 1); next.onclick = () => go(i + 1);
  slots.forEach((c, k) => c.addEventListener("click", () => go(k)));
  if (bar) bar.oninput = () => go(+bar.value - 1);
  rail.onwheel = (ev) => {                                   // (the wheel: a card at a time, not a page)
    const own = ev.target.closest(".glcslot.on > *");
    if (ev.target.closest("input[type=range]") || (own && own.scrollHeight > own.clientHeight + 1 && !ev.deltaX)) return;     // (the card in front scrolls its own text)
    ev.preventDefault();
    if (performance.now() - wheel < 220) return;
    wheel = performance.now(); go(i + Math.sign(ev.deltaX || ev.deltaY));
  };
  new ResizeObserver(() => place(true)).observe(rail);
  place(true); pick(i, slots[i]);
  return { go, at: () => i };
}
const glCarouselHtml = (cards, label, bar) => `<div class="glcar" role="group" aria-label="${esc(label)}"><button type="button" class="btn icon glcnav prev" aria-label="${esc(t("gl.quiz.carousel.prev"))}">‹</button>
  <div class="glctrack">${cards.map((c) => `<div class="glcslot">${c}</div>`).join("")}</div><button type="button" class="btn icon glcnav next" aria-label="${esc(t("gl.quiz.carousel.next"))}">›</button>${
  bar ? `<div class="glcfoot"><input type="range" class="glcbar" min="1" max="${cards.length}" value="1" aria-label="${esc(label)}"><span class="muted small"></span></div>` : ""}</div>`;
// The published edition's bestiary (his rule, 2026-12-17): a list of its monsters' names beside the sheet of the one chosen: its name, its
// picture at the scale of every monster, playing its moves at rest, its stats and its drop (shown once got from it in the game, or revealed by a
// click on its "???"); a monster of the game's changes of form (Psaro, Aamon): a button for its next form, back to the first after the last.
// One not met: "???", its sheet a question mark and "???", a button to unlock it (hidden again by another).
const glFormsOf = (m) => (m.forms && !m.looks && !m.battles ? m.forms : [m.n]).map((n) => GL.data.models.find((x) => x.n === n && (x.kind === "forms" || x === m))).filter(Boolean);
function glBeastPic(cv, f, frame) {                         // (every monster at one scale, its feet on one ground: Sylfried, 2026-12-18)
  const go = () => {
    const r = cv.isConnected && glBox(f), W = frame.clientWidth, H = frame.clientHeight;
    if (!r || !W) return;
    const k = glSnap(glBeastScale(W * 0.9, H * 0.82)), ground = Math.round(H * GL_GROUND);
    const p = glPlayer(cv, glSprite(f));
    p.k = k; glPose(p);
    Object.assign(cv.style, { left: Math.round(W / 2 - (r[0] + r[2] + 1) / 2 * k) + "px", top: ground - (r[3] + 1) * k + "px" });
    glRest(p);
  };
  if (f.atlas && !f._atlas) glAtlases({ models: [f] }).then(go); else go();
}
const GL_GROUND = 0.88;                                       // (where the ground is, from the top of the monster's place)
function glBeastSheet(m, form, num) {
  const forms = glFormsOf(m), f = forms[form % forms.length] || m, B = GL.data.battle;
  const bgs = !B.scenes && m.scenes && m.scenes.length > 1 ? m.scenes : [];      // (Dragon Warrior: met outside and in the dungeons, its background chosen)
  const drop = !m.drop ? "--" : glDropKnown(m) ? esc(glDropOf(m)) : `<button type="button" class="btn small gldrop" data-d="${m.n}">${GL_UNKNOWN}</button>`;
  const more = (forms.length > 1 ? `<button type="button" class="btn small glform">${esc(t("gl.form.next"))}</button>` : "") + (bgs.length ? `<div class="opts glbgs" role="radiogroup" aria-label="${esc(t("gl.view.bg"))}" title="${esc(t("gl.view.bg"))}">${
    bgs.map((k) => `<button type="button" role="radio" class="opt" aria-checked="${k === m.battle}" data-bg="${k}">${esc(t("gl.view.bg." + k))}</button>`).join("")}</div>` : "");
  return `<div class="gihead"><span class="ginum">${num}</span><h3>${esc(glName(f))}</h3></div><div class="gimon"><div class="gimonbox"><canvas></canvas></div></div>
    <section><dl>${glStats().map((k) => `<dt>${esc(glStatLabel(k))}</dt><dd>${esc(glEnemyStat(f, k))}</dd>`).join("")}<dt>${esc(t("gl.stat.drop"))}</dt><dd>${drop}</dd></dl></section>
    ${more ? `<section class="giacts">${more}</section>` : ""}`;
}
const glBeastUnknown = (num) => `<div class="gihead"><span class="ginum">${num}</span><h3>${GL_UNKNOWN}</h3></div><div class="gimon"><div class="gimonbox">${glItemQ()}</div></div>
  <section><dl>${glStats().concat("drop").map((k) => `<dt>${esc(k === "drop" ? t("gl.stat.drop") : glStatLabel(k))}</dt><dd class="mystery">${GL_UNKNOWN}</dd>`).join("")}</dl></section>`;
function glBeasts(fresh, box = $("gl-grid")) {
  const list = glList();
  box.onwheel = box.onpointerdown = box.onpointermove = box.onpointerup = box.onpointercancel = box.ondblclick = null;
  box.style.backgroundImage = "";
  glGameFont();
  const forms = new Map(), bgs = new Map(), B = GL.data.battle;     // (the form each sheet shows, Dragon Warrior's background)
  const rows = list.map((m, i) => ({ b: "enemy." + m.n, num: i + 1, name: glName(m), known: glMet(m), hand: glMet(m) && glByHand("monsters", glSeenAs(m, "seen"), "enemy." + m.n), m,
    head: i ? "" : `<h3 class="glirow"><span>${esc(t("gl.monsters"))}<span class="jcount">${list.filter(glMet).length}/${list.length}</span></span></h3>` }));
  const draw = (r, card) => {
    const m = r.m, all = glFormsOf(m), form = forms.get(m.n) || 0, f = all[form % all.length] || m, place = card.querySelector(".gimonbox");
    place.innerHTML = "<canvas></canvas>";
    const cv = place.firstChild;
    if (B.scenes) { glBeastPic(cv, f, place); return; }
    // (Dragon Warrior, Dragon Quest: on its battle's background, as the game shows it, at the largest whole scale it holds; Sylfried, 2026-12-18)
    const kinds = m.scenes || ["dungeon"], sc = B[kinds.includes(bgs.get(m.n)) ? bgs.get(m.n) : m.battle || kinds[0]] || B.dungeon;
    cv.width = sc.w; cv.height = sc.h; cv.className = "hd glbd";
    glPaintBattle(cv.getContext("2d"), sc, f);
    card.querySelector(".gimon").classList.add("glbdon");   // (the battle as wide as the sheet, edge to edge)
    const fit = () => { const k = Math.min(place.clientWidth / sc.w, place.clientHeight / sc.h); cv.style.width = sc.w * k + "px"; cv.style.height = sc.h * k + "px"; };
    if (place.clientWidth) fit(); else requestAnimationFrame(fit);
  };
  glShelf(box, rows, { width: 480, label: t("gl.monsters"), tab: "monsters", sheet: (r) => glBeastSheet(r.m, 0, r.num), at: rows.findIndex((r) => GL.beast && GL.beast.key === GL.key && r.m.n === GL.beast.n),
    pick: (r, card, chosen) => {
      if (r.known && !card.dataset.drawn) { card.dataset.drawn = 1; draw(r, card); }
      if (!chosen) return;
      GL.beast = { key: GL.key, n: r.m.n };
      const f = card.querySelector(".glform");
      if (f) f.onclick = () => {                             // (its next form, back to the first after the last)
        forms.set(r.m.n, (forms.get(r.m.n) || 0) + 1);
        const all = glFormsOf(r.m), g = all[forms.get(r.m.n) % all.length] || r.m;
        card.querySelector(".gihead h3").textContent = glName(g);
        card.querySelectorAll("dd:not(:last-child)").forEach((dd, k) => (dd.textContent = glEnemyStat(g, glStats()[k])));
        draw(r, card);
      };
      card.querySelectorAll(".glbgs .opt").forEach((o) => (o.onclick = () => {
        bgs.set(r.m.n, o.dataset.bg);
        card.querySelectorAll(".glbgs .opt").forEach((x) => x.setAttribute("aria-checked", x === o));
        draw(r, card);
      }));
      const d = card.querySelector(".gldrop");
      if (d) d.onclick = async () => {
        await setUnlocked(GL.key, "drop." + d.dataset.d, true);
        const dd = d.parentNode; dd.classList.add("glreveal"); dd.textContent = glDropOf(r.m);
      };
    } });
  if (fresh) animateIn(box, 0);
}

// The enemies (Sylfried, 2026-11-28): each on its battle's window, the game's dialog window over its bottom with its name
// only, nothing around; 4 a row, at the largest whole scale they hold.
function glFightCards(fresh) {
  const box = $("gl-grid"), list = glList(), B = GL.data.battle;
  box.onwheel = box.onpointerdown = box.onpointermove = box.onpointerup = box.onpointercancel = box.ondblclick = null;
  box.style.backgroundImage = "";
  box.classList.toggle("b4grid", !!B.scenes);
  if (B.scenes) { b4Cards(fresh); if (fresh) { box.scrollTop = 0; animateIn(box, 0); } return; }
  const s = Math.max(1, Math.floor((box.clientWidth - 36 - 3 * 40) / 4 / (B.outside || B).w));
  box.style.setProperty("--s", s);
  // (one not met yet: its shape only, black, no name; Sylfried, 2026-11-29)
  box.innerHTML = glArena() + list.map((m, i) => glMet(m) ? `<button type="button" class="glfcard${glNew(m) ? " fresh" : ""}" data-i="${i}" aria-label="${esc(glName(m))}"><canvas></canvas><span class="glfname">${esc(glName(m))}</span>${glNew(m) ? newBadge() : ""}</button>`
    : `<button type="button" class="glfcard unmet" data-i="${i}" title="${esc(glBuyHint("enemy." + m.n, t("gl.unmet")))}" aria-label="${esc(t("gl.unmet"))}"><span class="glshape"><canvas></canvas></span><span class="glfname"><span class="mystery">${GL_UNKNOWN}</span></span>${glTag("enemy." + m.n)}</button>`).join("");
  glShopBind(box);
  glArenaDraw(box);
  box.querySelectorAll(".glfcard").forEach((b) => {
    const m = list[+b.dataset.i], cv = b.querySelector("canvas"), met = glMet(m);
    glDraw(cv, m, 0, !met);
    cv.style.width = cv.width * s + "px"; cv.style.height = cv.height * s + "px";
    if (!met) {
      const ready = !m.atlas || m._atlas, url = (ready && (m._sweep ||= {})[s]) || glShapeUrl(glImage(m, 0, "mask"), s);
      if (ready) m._sweep[s] = url;
      cv.insertAdjacentHTML("afterend", glSweep(url));
      b.onclick = () => glBuy("enemy." + m.n);              // (not met: its price on it, asked first; 2026-11-29, 2026-12-02)
    }
    else { glHoverPlays(b, m); b.onclick = () => glCardOpen(m, b); }
  });
  if (fresh) { box.scrollTop = 0; animateIn(box, 0); }
}
function glCardOpen(m, b) {
  if (glNew(m)) {                                           // (opened: no longer new)
    GL.viewed.enemies.push(m.n);
    markViewed(GL.key, "enemies", [m.n], GL.viewed);
    b.classList.remove("fresh"); const nb = b.querySelector(".newb"); if (nb) nb.remove();
    glTabs();
  }
  glRoom(m, b);
}

// --- the maps (Sylfried, 2026-11-27): one map at a time over the whole section, chosen in a menu by group, at 100 %
// (2 pixels of the screen a pixel of the game) in the middle of the sight; the left button held moves it, the wheel
// zooms toward the pointer (and the bar; its percentage, a double click: 100 % again); beyond the map its border's
// block as in the game (no black; a dungeon's black, as in the dark), a block of the map always in sight; the places that lead elsewhere
// (hub/gallery.py: zones; their frames shown, those side by side to the same place one) open the map they lead to, in
// the middle of the sight the place where they lead; on the world only, under each entrance, the name of where it
// leads in the game's window and font. Each map drawn once (its blocks in the palette of its kind). ---
const GL_MAP_Z = 2;                                         // the maps' 100 %
const GL_VEIL = "#8898a0";                                  // (the lands not explored: the grey of DQ IV's map)
function glMapCanvas(m, inside, clear) {
  const M = GL.data.maps;
  if (!GL.mapCache || GL.mapCache.key !== GL.dataKey) GL.mapCache = { key: GL.dataKey, imgs: {}, cvs: {} };
  const C = GL.mapCache;
  const fog = clear ? null : glFog(m);                       // (clear: under the magnifier)
  const key = m.id + "|" + (m.changes || []).filter((c) => glDone(c.when)).map((c) => c.when).join(",") + (inside ? "|in" : "") + "|" + glOpened(m).join(";") + (fog ? "|" + fog.key : "");
  if (C.cvs[key]) return C.cvs[key];
  if (!C.imgs[m.set]) {
    const rgb = M.palettes[m.set].map((c) => (c ? [parseInt(c.slice(1, 3), 16), parseInt(c.slice(3, 5), 16), parseInt(c.slice(5, 7), 16)] : [0, 0, 0]));
    C.imgs[m.set] = M.blocks.map((b) => {
      const raw = atob(b), img = new ImageData(16, 16);
      for (let i = 0; i < 256; i++) { const c = rgb[raw.charCodeAt(i)]; img.data[4 * i] = c[0]; img.data[4 * i + 1] = c[1]; img.data[4 * i + 2] = c[2]; img.data[4 * i + 3] = 255; }
      return img;
    });
  }
  // the map and a block around it (the block beyond it; the world: its water's shores toward the land), at -16, -16;
  // a dungeon: black around it, as the game shows it in the dark (Sylfried, 2026-11-27)
  const cv = document.createElement("canvas"), ctx = cv.getContext("2d"), cells = glCells(m, inside), img = C.imgs[m.set], dark = m.set === "dungeon" || inside;
  cv.width = (m.w + 2) * 16; cv.height = (m.h + 2) * 16; cv.className = "glmapcv";
  if (!dark) for (let y = 0; y < m.h + 2; y++) for (let x = 0; x < m.w + 2; x++) ctx.putImageData(img[m.border], x * 16, y * 16);
  if (m.ring) {
    m.ring.top.forEach((b, x) => ctx.putImageData(img[b], (x + 1) * 16, 0));
    m.ring.bottom.forEach((b, x) => ctx.putImageData(img[b], (x + 1) * 16, (m.h + 1) * 16));
    m.ring.left.forEach((b, y) => ctx.putImageData(img[b], 0, (y + 1) * 16));
    m.ring.right.forEach((b, y) => ctx.putImageData(img[b], (m.w + 1) * 16, (y + 1) * 16));
  }
  // (the overworld's lands not explored yet, Sylfried, 2026-12-08: their grey shape on the sea, as DQ IV's map in the game)
  ctx.fillStyle = GL_VEIL;
  for (let i = 0; i < cells.length; i++) {
    const b = cells.charCodeAt(i), x = i % m.w, y = Math.floor(i / m.w);
    if (fog && !fog.seen(x, y) && !M.editor.water.includes(b)) ctx.fillRect((x + 1) * 16, (y + 1) * 16, 16, 16);
    else ctx.putImageData(img[b], (x + 1) * 16, (y + 1) * 16);
  }
  // beyond: its block again and again (as the game shows it, no black: Sylfried, 2026-11-27)
  const tile = document.createElement("canvas");
  tile.width = tile.height = 16; tile.getContext("2d").putImageData(img[m.border], 0, 0);
  cv.dataset.beyond = dark ? "" : tile.toDataURL();
  return (C.cvs[key] = cv);
}
// --- the maps (Sylfried, 2026-12-01; as the monsters, a map unlocked stays unlocked), shown as a file has them or free. A file
// (the menu: an adventure, its latest save): its events, the maps its adventure explored, the doors and chests it opened for
// good, its chests' and shops' contents (its randomizer's), its hero where and as it is; nothing changed for good by hand (no
// trigger; a door or a chest opened by a click until one leaves the map). Libre: every map, the game's contents as its code has them, the events reached once (any
// adventure, deleted or not) made by hand, everything as at first again on another map; the hero walked there (free), in the
// look chosen. The hero always as the game puts him on a passage taken. ---
const glEnded = () => !GL.bonus || !GL.seen || GL.bonus.finished || unlocked(GL.key, "maps") || (GL.seen.story || []).includes("dragonlord");
const glMapByNumber = (n) => GL.data.maps.groups.flatMap((g) => g.maps).find((x) => x.number === n);
const glReached = () => new Set((GL.seen && GL.seen.story) || []);
// the file shown: an adventure's id, or "free" (its menu; by default the latest save's adventure, Libre without one)
// (Libre: open once the Dragonlord is defeated, Sylfried, 2026-12-07; until then an adventure's)
function glFile() {
  const S = GL.saves, list = glLogs(), libre = glEnded();
  const want = GL.source && ((GL.source === "free" && libre) || list.some((a) => a.id === GL.source)) ? GL.source : null;
  const id = want || (S && S.latest && list.some((a) => a.id === S.latest[0]) ? S.latest[0] : list.length ? list[0].id : "free");     // (a journal while there is one: Libre opened changes nothing)
  const adventure = list.find((a) => a.id === id);
  return adventure ? { adventure, save: glLatestOf(adventure) } : null;
}
// (an adventure's log, its game mode named when it is not the enhanced game's: each mode its saves, Sylfried, 2026-12-02; its hero's
// name alone, 2026-12-17: the adventure logs only, an automatic save shown as the log it comes from, hub/progress.py _dq456_shown)
const glLogName = (a) => (a.hero || t("gl.fight.log", { n: a.log })) + (a.mode && a.mode !== "enhanced" ? ` (${playModeName(a.mode)})` : "");     // (its hero's name: Sylfried, 2026-12-17)
const glLogs = () => (GL.saves ? GL.saves.adventures.filter((a) => a.saves.length && a.log) : []);
function glFileMenu() {
  const list = glLogs(), f = glFile();
  const opt = (v, text, on) => `<option value="${esc(v)}"${on ? " selected" : ""}>${esc(text)}</option>`;
  if (!list.length && !glEnded()) return "";
  return `<select class="sel glsave" aria-label="${esc(t("gl.source"))}" title="${esc(t("gl.source"))}">${glEnded() ? opt("free", t("gl.source.free"), !f) : ""}${
    list.map((a) => opt(a.id, glLogName(a), f && f.adventure.id === a.id)).join("")}</select>`;
}
// the events: a file's as its save has them; Libre's made by hand, kept on its map only
GL.story = new Set();
GL.freeStory = { map: null, ids: new Set() };
const glDone = (id) => GL.story.has(id);
const glNow = (x) => (!x.when || glDone(x.when)) && (!x.unless || !glDone(x.unless));
function glStory(id, on) {
  const F = GL.freeStory;
  if (id && on) F.ids.add(id); else if (id) F.ids.delete(id); else F.ids.clear();
  if (!glFile()) GL.story = new Set(F.ids);
}
// the doors and chests opened on a map: those opened by a click, until one leaves it (as in the game; Sylfried, 2026-11-28);
// a file's adventure's too, for good (where the map has one)
function glOpened(m) {
  const own = GL.opened && GL.opened.map === m.id ? [...GL.opened.cells] : [], f = glFile();
  if (!f) return own;
  const there = new Set([...(m.chests || []), ...(m.doors || [])].map((c) => c.x + "," + c.y)), E = f.adventure.explored || {};
  const game = [...(E.chests || []), ...(E.doors || [])].filter((c) => c[0] === m.number).map((c) => c[1] + "," + c[2]).filter((xy) => there.has(xy));
  return [...new Set([...game, ...own])];
}
// the hero's look in Libre (Sylfried, 2026-12-01: four, chosen over the walk's button)
const GL_SKINS = ["hero", "hero_weapon", "hero_shield", "hero_both"];
const glSkin = () => (GL_SKINS.includes(store("hub.gallery.skin")) ? store("hub.gallery.skin") : "hero_both");
// the state shown (each time the maps are drawn): its events and its hero (GL.walk)
function glGameState(m) {
  const W = GL.walk, M = GL.data.maps, f = glFile();
  if (f) {
    const st = f.save.state, map = glMapByNumber(st.map), key = ["file", GL.key, f.adventure.id, f.save.id, f.save.time].join("|");
    GL.story = new Set(f.adventure.story || st.story || []);     // (its saves' and its record's: the most advanced, Sylfried, 2026-12-07)
    if (GL.walkKey !== key) {                                // (the save's hero, again whenever another save is shown)
      GL.walkKey = key;
      Object.assign(W, { on: false, held: null, shown: !!map, model: st.look, map: map ? map.id : null, x: st.x, y: st.y, d: GL_DIRS[st.dir] ?? 2 });
    }
    W.on = false;
    GL.stateKey = key;
  } else {
    if (m && GL.freeStory.map !== m.id) GL.freeStory = { map: m.id, ids: new Set() };      // (another map: as at first)
    GL.story = new Set(GL.freeStory.ids);
    const key = "free|" + GL.key;
    if (GL.walkKey !== key) {                                // (at first: before the king)
      GL.walkKey = key;
      const s = M.start;
      Object.assign(W, { on: false, held: null, shown: true, map: s.map, x: s.x, y: s.y, d: GL_DIRS[s.dir] ?? 2 });
    }
    W.model = glSkin();
    GL.stateKey = key;
  }
}
// what was changed by hand (a button brings it back as at first)
const glChanged = (m) => (!glFile() && GL.freeStory.ids.size > 0) || (!!GL.opened && GL.opened.map === m.id && GL.opened.cells.size > 0);
// the overworld discovered (Sylfried, 2026-11-30): where a file's hero walked, 5 blocks around him, its other lands grey; the
// Dragonlord defeated (2026-12-08): a file's that did it, and Libre's (open since), shown whole, every map too
const glWon = (f) => !f || glAllMaps() || (f.adventure.story || f.save.state.story || []).includes("dragonlord");
function glFog(m) {
  const f = glFile();
  if (m.number !== 1 || !GL.seen || glWon(f)) return null;
  const src = (f.adventure.explored || {}).world || "";
  if (!GL.fog || GL.fog.src !== src) {
    const raw = atob(src), bits = new Uint8Array(raw.length);
    let hash = 0;
    for (let i = 0; i < raw.length; i++) { bits[i] = raw.charCodeAt(i); hash = (hash * 31 + bits[i]) | 0; }
    GL.fog = { src, bits, key: raw.length + ":" + hash };
  }
  const { bits, key } = GL.fog;
  return { key, seen: (x, y) => { const n = y * m.w + x; return x >= 0 && y >= 0 && x < m.w && y < m.h && !!(bits[n >> 3] & (0x80 >> (n & 7))); } };
}
// a map unlocked: one a file's adventure explored (its hero's map too), or all of them (glWon)
function glExplored(m) {
  const f = glFile();
  return !m || !GL.seen || glWon(f) || ((f.adventure.explored || {}).maps || []).includes(m.number) || glMapByNumber(f.save.state.map) === m;
}
// the maps' menu (Sylfried, 2026-11-29): every map, "???" (its group's name too) until unlocked
const GL_TANTEGEL = 0x04;                                    // MAP_TANTCSTL_GF: the castle the world map is centred on
function glMapMenu(m) {
  const M = GL.data.maps;
  return `<select class="sel glmsel" aria-label="${esc(t("gl.maps.go"))}">${m ? "" : `<option value="" selected hidden>${esc(t("gl.maps.go"))}</option>`}${
    M.groups.map((g) => `<optgroup label="${esc(g.maps.some(glExplored) ? (g.place || t("gl.mapgroup." + g.id)) : "???")}">${g.maps.map((x) => `<option value="${esc(x.id)}"${m && x.id === m.id ? " selected" : ""}${glExplored(x) ? "" : " disabled"}>${esc(glExplored(x) ? glMapName(x) : "???")}</option>`).join("")}</optgroup>`).join("")}</select>`;
}
function glMapMenuBind(box, m) {
  const sel = box.querySelector(".glmsel");
  sel.onchange = () => {
    const x = glMapOf(sel.value);
    if (!x) return;
    GL.mapId = x.id; GL.mapView = null; glShowMap(true);
  };
  const file = box.querySelector(".glsave");
  if (file) file.onchange = () => {                          // (another file: its hero's map; Libre: the world)
    GL.source = file.value; GL.walkKey = null; GL.opened = null;
    const f = glFile(), at = f ? glMapByNumber(f.save.state.map) : glMapOf(GL.data.maps.start.map);
    GL.mapId = at ? at.id : GL.data.maps.groups[0].maps[0].id;
    GL.mapView = null; glShowMap(true);
  };
}
// nothing explored yet: the menus alone, and what to do
function glMapsNone(box) {
  box.onwheel = box.onpointerdown = box.onpointermove = box.onpointerup = box.onpointercancel = box.ondblclick = null;
  box.style.backgroundImage = "";
  glMusic(null);
  box.innerHTML = `<p class="glmnone muted">${esc(t("gl.maps.none.play"))}</p><div class="glmbar">${glFileMenu()}${glMapMenu(null)}</div>`;
  glMapMenuBind(box, null);
}
// walking the hero: Libre only, free (Sylfried, 2026-12-01; a journal: no button, 2026-12-08); over its button, his four looks to
// choose, one of them walks
const glWalkButton = () => (glFile() ? "" : `<button type="button" class="btn icon glwalkbtn" aria-pressed="${!!GL.walk.on}" title="${esc(t("gl.walk"))}" aria-label="${esc(t("gl.walk"))}">${glIcon(GL_WALK_ICON, 18)}</button>`);
// (open while the pointer is over the button or the looks, closed a moment after it leaves them; a look chosen: the hero
// walks in it; small, centred under the button, Sylfried, 2026-12-02)
function glSkinHover(btn) {
  if (GL.skins && GL.skins.btn === btn) { clearTimeout(GL.skins.t); return; }
  glSkinShut();
  const models = GL_SKINS.map((id) => GL.data.models.find((x) => x.id === id)).filter(Boolean);
  const { pop, close } = glPopover(btn, "glskins", models.map((x) => `<button type="button" class="btn ghost glskin${x.id === glSkin() ? " on" : ""}" data-id="${esc(x.id)}" title="${esc(glName(x))}" aria-label="${esc(glName(x))}"><canvas></canvas></button>`).join(""), true);
  GL.skins = { btn, close, t: 0 };
  pop.querySelectorAll(".glskin").forEach((b) => {
    const model = models.find((x) => x.id === b.dataset.id), cv = b.querySelector("canvas");
    glDraw(cv, model, glNpcFrame({ model, d: 2 }, 0));
    b.onclick = () => { glSkinShut(); store("hub.gallery.skin", model.id); GL.walk.on = true; GL.walk.held = null; glMaps(false); };
  });
}
function glSkinShut() { if (!GL.skins) return; clearTimeout(GL.skins.t); GL.skins.close(); GL.skins = null; }
document.addEventListener("pointerover", (ev) => {
  const S = GL.skins;
  if (!S) return;
  if (!S.btn.isConnected) { glSkinShut(); return; }
  clearTimeout(S.t);
  if (!(S.btn.contains(ev.target) || (ev.target.closest && ev.target.closest(".glskins")))) S.t = setTimeout(glSkinShut, 300);
});
// a map's things revealed (Sylfried, 2026-11-29): the button on, a chest's content or what a character offers (a shop, an
// inn...) shown for 5 points each (11-30: always); since 2026-12-07 once only: a thing revealed (or a chest the game opened)
// is told again for free (hub/bonus.py reveal, its keys), its price asked first in a small window over it; Libre's free
// (open once the Dragonlord is defeated), a journal's always paid (Sylfried, 2026-12-08: the maps' tab unlocked whatever was
// played too); off, nothing told. Free without points.
const GL_EYE_ICON = "M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7S2 12 2 12zM12 9a3 3 0 1 1 0 6 3 3 0 0 1 0-6z";
const glRevealOn = () => store("hub.gallery.reveal") === "1";
// The magnifier (Sylfried, 2026-12-18): on, a round glass over the pointer shows a journal's lands not explored yet; move(x, y): where
// it is in the box's pixels, or null (gone: the pointer out, the glass off)
const GL_LENS = 90, GL_LENS_ICON = "M10.5 4a6.5 6.5 0 1 1 0 13 6.5 6.5 0 0 1 0-13zM20 20l-4.8-4.8";
const glLensOn = () => store("hub.gallery.lens") === "1";
const glLensButton = () => `<button type="button" class="btn icon gllensbtn" aria-pressed="${glLensOn()}" title="${esc(t("gl.lens"))}" aria-label="${esc(t("gl.lens"))}">${glIcon(GL_LENS_ICON, 18)}</button>`;
function glLens(box, move) {
  const ring = document.createElement("div"), btn = box.querySelector(".gllensbtn");
  ring.className = "gllens"; ring.hidden = true; box.append(ring);
  const off = () => { ring.hidden = true; move(null); };
  const on = (ev) => {
    if (!ring.isConnected) return;
    if (!glLensOn() || ev.target.closest(".glmbar, .glmzoom, .glpop")) return off();
    const r = box.getBoundingClientRect(), x = ev.clientX - r.left, y = ev.clientY - r.top;
    ring.hidden = false; ring.style.transform = `translate(${x - GL_LENS}px, ${y - GL_LENS}px)`; move(x, y);
  };
  for (const [k, f] of [["pointermove", on], ["pointerleave", off]]) { if (box["_" + k]) box.removeEventListener(k, box["_" + k]); box["_" + k] = f; box.addEventListener(k, f); }
  if (btn) btn.onclick = () => { store("hub.gallery.lens", glLensOn() ? "0" : "1"); btn.setAttribute("aria-pressed", glLensOn()); btn.blur(); off(); };
}
const glMapFree = () => PRD || !GL.bonus || !glFile();       // (the published edition: always free)
function glRevealButton() {
  const title = t("gl.reveal") + (glMapFree() ? "" : "\n" + t("gl.reveal.desc", { n: GL.bonus.reveal, p: glPointsName() }));
  return `<button type="button" class="btn icon glrevealbtn" aria-pressed="${glRevealOn()}" title="${esc(title)}" aria-label="${esc(t("gl.reveal"))}">${glIcon(GL_EYE_ICON, 18)}</button>`;
}
const glRevealed = (key) => !!GL.bonus && (GL.bonus.revealed || []).includes(key);
async function glMapPay(key) {                               // -> whether it is paid
  if (glMapFree()) return true;
  const p = glPointsName();
  if (GL.bonus.left < GL.bonus.reveal) { toast(t("bonus.short", { n: GL.bonus.reveal - GL.bonus.left, p, name: t("gl.reveal") }), true); return false; }
  const [platform, game] = GL.key.split("/");
  try { GL.bonus = await api("reveal", { platform, game, lang: LANG, key }); glPoints(); return true; } catch (e) { toast(e.message, true); return false; }
}
function glCells(m, inside) {                               // (inside: true / false, the view under roofs; else as the game reads it)
  const cells = atob(m.cells).split(""), cover = m.cover ? atob(m.cover) : null, R = GL.data.maps.roof;
  for (const c of m.changes || []) if (glDone(c.when)) cells[c.y * m.w + c.x] = String.fromCharCode(c.block);
  for (const xy of glOpened(m)) { const [x, y] = xy.split(",").map(Number); cells[y * m.w + x] = String.fromCharCode(GL.data.maps.opened); }
  // (under a roof, Sylfried, 2026-11-28: from outside the roofs, from inside the rest black; hub/gallery.py)
  if (cover && R && inside !== undefined) for (let i = 0; i < cells.length; i++) {
    const under = cover.charCodeAt(i) === 1;
    if (!inside && under) cells[i] = String.fromCharCode(R.outside);
    else if (inside && !under) cells[i] = String.fromCharCode(R.inside);
  }
  return cells.join("");
}
// a frame of a character, its sprite palettes darkened as the game fades them (their colour - $10 a step; below: black)
function glDimColour(code, step) { const F = GL.data.maps.fade; return code === null ? null : F.nes[code - 16 * step < 0 ? 0x0F : code - 16 * step]; }
function glDrawDim(cv, m, fi, step) {
  if (!step) return glDraw(cv, m, fi);
  const F = GL.data.maps.fade, f = m.frames[fi], raw = atob(f.px), img = new ImageData(f.w, f.h);
  const rgb = F.sprites.map((c) => { const x = glDimColour(c, step); return x && [parseInt(x.slice(1, 3), 16), parseInt(x.slice(3, 5), 16), parseInt(x.slice(5, 7), 16)]; });
  for (let i = 0; i < raw.length; i++) { const c = rgb[raw.charCodeAt(i)]; if (c) { img.data[4 * i] = c[0]; img.data[4 * i + 1] = c[1]; img.data[4 * i + 2] = c[2]; img.data[4 * i + 3] = 255; } }
  if (cv.width !== f.w || cv.height !== f.h) { cv.width = f.w; cv.height = f.h; }
  cv.getContext("2d").putImageData(img, 0, 0);
}
// a map's blocks, their palette darkened by a step of the fade (made once a kind of map and step)
function glDimBlocks(set, step) {
  const C = GL.mapCache, M = GL.data.maps, k = set + step;
  C.dim = C.dim || {};
  if (!C.dim[k]) {
    const rgb = M.fade.codes[set].map((c) => { const x = glDimColour(c, step); return [parseInt(x.slice(1, 3), 16), parseInt(x.slice(3, 5), 16), parseInt(x.slice(5, 7), 16)]; });
    C.dim[k] = M.blocks.map((b) => { const raw = atob(b), img = new ImageData(16, 16); for (let i = 0; i < 256; i++) { const c = rgb[raw.charCodeAt(i)]; img.data[4 * i] = c[0]; img.data[4 * i + 1] = c[1]; img.data[4 * i + 2] = c[2]; img.data[4 * i + 3] = 255; } return img; });
  }
  return C.dim[k];
}
const glWait = (frames) => new Promise((ok) => setTimeout(ok, frames * 1000 / ((GL.data && GL.data.fps) || 60)));
// the bridge's water (palette 0, colour 3 of the blocks, the map's and around it) in its own canvas, to flash it
function glMapMask(m, index) {
  const M = GL.data.maps, cells = glCells(m), cv = document.createElement("canvas"), ctx = cv.getContext("2d");
  const masks = M.blocks.map((b) => { const raw = atob(b), img = new ImageData(16, 16); for (let i = 0; i < 256; i++) if (raw.charCodeAt(i) === index) img.data[4 * i + 3] = 255; return img; });
  cv.width = (m.w + 2) * 16; cv.height = (m.h + 2) * 16; cv.className = "glmapcv";
  if (m.ring) {
    m.ring.top.forEach((b, x) => ctx.putImageData(masks[b], (x + 1) * 16, 0));
    m.ring.bottom.forEach((b, x) => ctx.putImageData(masks[b], (x + 1) * 16, (m.h + 1) * 16));
    m.ring.left.forEach((b, y) => ctx.putImageData(masks[b], 0, (y + 1) * 16));
    m.ring.right.forEach((b, y) => ctx.putImageData(masks[b], (m.w + 1) * 16, (y + 1) * 16));
  }
  for (let i = 0; i < cells.length; i++) ctx.putImageData(masks[cells.charCodeAt(i)], (i % m.w + 1) * 16, (Math.floor(i / m.w) + 1) * 16);
  return cv;
}
// a map's name; Dragon Quest's places its own texts name: their name (m.place, Japanese), their part in the hub's words
// (Sylfried, 2026-12-06: the game's things in the game's language, the hub's in the hub's)
const GL_PARTS = { tantegel_throne: "throne", tantegel_cellar: "cellar", garin_grave: "floor" };
const glMapName = (m) => (m.place ? (GL_PARTS[m.name] ? t("gl.mappart." + GL_PARTS[m.name], { place: m.place, n: m.n }) : m.place)
  : t("gl.map." + m.name, { n: m.n }));
// a place's name on the world map: a cave's without its floor (Sylfried, 2026-12-01)
const GL_PLACES = ["mountain_cave", "garin_grave", "erdrick_cave"];
const glPlaceName = (m) => (GL_PLACES.includes(m.name) ? m.place || t("gl.place." + m.name) : glMapName(m));
const glMapOf = (id) => GL.data.maps.groups.flatMap((g) => g.maps).find((m) => m.id === id);
function glSound(id) {                                       // (its end: a promise; at once without sound)
  const vol = typeof JB === "undefined" ? 1 : JB.muted ? 0 : JB.vol;
  return new Promise((ok) => {
    if (!id || !vol) return ok();
    const a = new Audio(GL.sfxUrl[GL.key + "|" + id] || `/sound/${GL.key}/${id}`);
    a.volume = Math.min(1, vol);
    a.onended = a.onerror = () => ok();
    a.play().catch(() => ok());
    setTimeout(ok, 30000);                                        // (a sound that never ends)
  });
}
// a jingle of the game: the map's music paused meanwhile, then on again (as the game does); done once it has ended
async function glJingle(id) {
  const ours = typeof JB !== "undefined" && JB.playing && JB.cur && JB.curKey === GL.key && JB.cur.id === GL.music;
  if (ours) jbPause();
  await glSound(id);
  if (ours && JB.cur && JB.cur.id === GL.music && !JB.playing) jbToggle();
}
function glGameFont() {                                     // the games' fonts, for their windows (/gamefont: translation/gamefont.py)
  if ($("gl-font")) return;
  const st = document.createElement("style");
  // (Dragon Quest's kana: its own ROM's letters, ゛ ゜ above them, in the same family: translation/gamefont.py "famicom")
  st.id = "gl-font"; st.textContent = `@font-face { font-family: "gf-nes"; src: url("/gamefont/nes/dq1/nes.ttf") format("truetype"); font-display: block; }
    @font-face { font-family: "gf-nes"; src: url("/gamefont/famicom/dq1/famicom.ttf") format("truetype"); unicode-range: U+3000-30FF; font-display: block; }
    @font-face { font-family: "gf-dq4"; src: url("/gamefont/mobile/dq4/message.ttf") format("truetype"); font-display: block; }`;
  document.head.appendChild(st);
}
// its texts shown only once it has loaded (a missing font answers at once; at most 8 s)
function glGameFontReady() {
  glGameFont();
  if (!document.fonts) return Promise.resolve();
  const family = GL.key === "mobile/dq4" ? "gf-dq4" : "gf-nes";
  return Promise.race([document.fonts.load(`8px "${family}"`, GL.key === "famicom/dq1" ? "Hあ" : undefined).catch(() => {}), new Promise((ok) => setTimeout(ok, 8000))]);
}
// A map's music (Sylfried, 2026-11-27): the game's, in the jukebox's player (its mini player, its volume), looping as
// in the game; the same music from one map to the next goes on; on with the map bar's button (kept; off by default:
// Sylfried, 2026-11-29), stopped when the maps are left; its own volume (an upright bar under the button, the pointer on
// it; half by default, kept: Sylfried, 2026-11-29), times the jukebox's. GL.music: the one the gallery plays. (A battle
// plays its own.)
const glMusicOn = () => store("hub.gallery.mapmusic") === "1";
const glMapVolume = () => { const v = parseFloat(store("hub.gallery.mapvolume")); return Number.isFinite(v) ? Math.max(0, Math.min(1, v)) : 0.5; };
const glTrackGain = (id) => ((GL.tracks && GL.tracks.list.find((x) => x.id === id)) || {}).gain || 1;
// the map's music named (the mini player, the music off); played or paused from the mini player (Sylfried, 2026-12-07: no
// button of its own on the map), paused: the next maps silent too
function glMapToggle() {
  const mine = JB.cur && JB.curKey === GL.key && JB.cur.id === GL.music;
  store("hub.gallery.mapmusic", mine && JB.playing ? "0" : "1");
  if (mine) jbToggle(); else glMusic(GL.musicWant);
}
const glMapTrackName = () => {
  const tr = GL.musicWant && GL.tracks && GL.tracks.key === GL.key && GL.tracks.list.find((x) => x.id === GL.musicWant);
  return tr ? jbName(tr, GL.key) : t("gl.music");
};
async function glMusic(id) {
  if (typeof JB === "undefined") return;
  GL.musicWant = id;
  const mine = () => JB.cur && JB.curKey === GL.key && JB.cur.id === GL.music;
  const key = GL.key, [platform, game] = key.split("/");
  const tracks = async () => {
    if (!GL.tracks || GL.tracks.key !== key) GL.tracks = { key, lang: LANG, list: (await api("jukebox_tracks", { platform, game, lang: LANG })).tracks };
    if (!JB.games.length) JB.games = await api("jukebox");                      // (the mini player names the game)
  };
  if (!id || !glMusicOn() || GL.peek) {                    // (paused: the mini player names the map's music, to play)
    if (mine()) jbStop();
    GL.music = null; jbShow();
    if (id) tracks().then(() => { if (GL.musicWant === id) jbShow(); }, () => {});
    return;
  }
  if (JB.cur && JB.curKey === GL.key && JB.cur.id === id) { GL.music = id; return; }
  try { await tracks(); } catch (e) { return; }
  const tr = GL.tracks.list.find((x) => x.id === id);
  if (!tr || GL.musicWant !== id || GL.key !== key || !glMusicOn()) return;
  GL.music = id;
  jbPlay(0, [{ ...tr, gain: (tr.gain || 1) * glMapVolume() }], key);
}

// What lives on a map (Sylfried, 2026-11-27), as at the start of the game (hub/gallery.py): its characters stepping in
// place as the game draws them (the two frames of their walk every 16 frames, all together; a guard on duty never), the
// moving ones moving as the game moves them (NPC movement: 2 of them at a time, 16 frames each, in turn: every 80
// frames one turns a way at random and, if it can, walks one block there in 16 frames: not off the map, not onto
// another one, not onto a block from $0D on, not from under a roof to outside or back); those who offer a service: a
// click shows their card (what they do, sell and at what price), the one shown stops, the others beep as a message
// written (2026-11-28); the chests: a click, what is in
// it and the game's sound (not opened; a chest with nothing to take: no sound, as in the game); the doors: a click, the
// sound of one opening (not opened).
const GL_DIRS = { up: 0, right: 1, down: 2, left: 3 }, GL_MOVES = [[0, -1], [1, 0], [0, 1], [-1, 0]];
const GL_NPC_WALL = 0x0D;                                   // BLK_FFIELD: NPCs walk on the blocks below it
function glNpcs(m, plane) {
  const models = new Map(GL.data.models.filter((x) => x.kind === "characters").map((x) => [x.id, x]));
  return (m.npcs || []).map((n) => {
    const model = models.get(n.model);
    if (!model) return null;
    const el = document.createElement("button"), cv = document.createElement("canvas");
    el.className = "glnpc" + (n.service ? " svc" : "");
    el.type = "button";
    if (n.service) { el.title = glSvcTitle(n.service); el.setAttribute("aria-label", `${t("gl.char." + n.model)} : ${glSvcTitle(n.service)}`); }
    else el.setAttribute("aria-label", t("gl.char." + n.model));
    el.append(cv); plane.append(el);
    return { ...n, model, el, cv, d: GL_DIRS[n.dir], mx: 0, my: 0, moving: false, shown: "" };
  }).filter(Boolean);
}
function glNpcFrame(n, f) {
  const orient = n.model.orients.includes(GL_DIRECTIONS[n.d]) ? GL_DIRECTIONS[n.d] : n.model.front;
  const walk = n.model.anims[0] && n.model.anims[0].steps.find((s) => s.orient === orient);
  return walk ? walk.frames[Math.floor(f / 16) % walk.frames.length] : n.model.poses[orient];
}
const GL_DIRECTIONS = ["up", "right", "down", "left"];
// a service's card: the game's names and prices, the hub's words (gl.svc.*)
const glSvcTitle = (s) => t("gl.svc." + s.kind);
function glSvcCard(s, G) {
  const rows = (items, price) => `<table class="glprices">${items.map((x) => `<tr><td>${esc(x.name)}</td>${price ? `<td>${esc(price(x))}</td>` : ""}</tr>`).join("")}</table>`;
  const cost = (x) => `${x.price} ${G}`, note = (k, a) => `<p>${esc(t(k, a))}</p>`;
  const body = {
    weapons: () => rows(s.items, cost) + note("gl.svc.weapons.back"),
    tools: () => rows(s.items, cost) + note("gl.svc.tools.sell"),
    keys: () => rows(s.items, cost) + note("gl.svc.keys.max", { n: s.max }),
    fairy: () => rows(s.items, cost),
    inn: () => rows([{ name: t("gl.svc.inn.night"), price: s.price }], cost) + note("gl.svc.inn.rest"),
    save: () => note("gl.svc.save.1") + note("gl.svc.save.2"),
    mp: () => note("gl.svc.mp.1"),
    curse: () => rows(s.items) + note("gl.svc.curse.1"),
    trade: () => [["give", s.give], ["take", s.take], ["need", s.need]].filter(([, v]) => v && v.length).map(([k, v]) => `<p class="glpsub">${esc(t("gl.svc.trade." + k))}</p>` + rows(v)).join(""),
  }[s.kind];
  return `<p class="glptitle">${esc(glSvcTitle(s))}</p>${body ? body() : ""}`;
}
function glChestText(c, G) {
  const gold = (g) => (g[0] === g[1] ? `${g[0]} ${G}` : `${g[0]}–${g[1]} ${G}`);
  if (c.chance) return t("gl.chest.chance", { item: c.name, n: c.chance, gold: gold(c.gold) });
  return c.name || (c.gold ? gold(c.gold) : t("gl.chest.nothing"));
}

// the rainbow bridge's flash: the water's colour through the game's colours, a few frames each (the game's pace)
function glFlash(m, plane, f) {
  const mask = glMapMask(m, f.index), cv = document.createElement("canvas"), ctx = cv.getContext("2d"), fps = (GL.data && GL.data.fps) || 60;
  cv.width = mask.width; cv.height = mask.height; cv.className = "glmapcv";
  plane.querySelector(".glmapcv").after(cv);
  return new Promise((ok) => {
    const t0 = performance.now();
    let shown = -1;
    const step = (now) => {
      const i = Math.floor((now - t0) / 1000 * fps / f.frames);
      if (i >= f.colours.length || !cv.isConnected) { cv.remove(); return ok(); }
      if (i !== shown) {
        shown = i;
        ctx.globalCompositeOperation = "copy"; ctx.drawImage(mask, 0, 0);
        ctx.globalCompositeOperation = "source-in"; ctx.fillStyle = f.colours[i]; ctx.fillRect(0, 0, cv.width, cv.height);
      }
      requestAnimationFrame(step);
    };
    requestAnimationFrame(step);
  });
}

// Everything a map needs, loaded before it shows (Sylfried, 2026-11-28: nothing appears before it is loaded): the game's
// font, the sounds of its places, chests, doors, characters and events (the server renders them once), its music
// decoded; then the map at once, its characters drawn.
GL.sfx = {}; GL.sfxUrl = {}; GL.prepped = new Set();
function glFetchSound(id) {
  const k = GL.key + "|" + id;
  if (!GL.sfx[k]) GL.sfx[k] = fetch(`/sound/${GL.key}/${id}`).then((r) => (r.ok ? r.blob() : null)).then((b) => { if (b) GL.sfxUrl[k] = URL.createObjectURL(b); }).catch(() => {});
  return GL.sfx[k];
}
async function glMusicBuffer(id) {
  if (typeof JB === "undefined") return;
  const key = GL.key, [platform, game] = key.split("/");
  if (!GL.tracks || GL.tracks.key !== key) GL.tracks = { key, lang: LANG, list: (await api("jukebox_tracks", { platform, game, lang: LANG })).tracks };
  const tr = GL.tracks.list.find((x) => x.id === id);
  if (tr) await jbBuffer(key, tr);
}
function glPrep(m) {
  const M = GL.data.maps, k = GL.key + "|" + m.id;
  if (GL.prepped.has(k)) return Promise.resolve();
  const ids = new Set([M.talk, ...(M.zones[m.id] || []).map((z) => z.sound), ...(m.chests || []).map((c) => c.sound), ...(m.doors || []).map((d) => d.sound),
                       ...(M.triggers || []).filter((x) => x.map === m.id).map((x) => x.sound)].filter(Boolean));
  const jobs = [glGameFontReady(), ...[...ids].map(glFetchSound),
                m.music && glMusicOn() ? glMusicBuffer(m.music).catch(() => {}) : null];
  const wait = new Promise((ok) => setTimeout(ok, 15000));      // (a file that never comes: the map anyway)
  return Promise.race([Promise.all(jobs), wait]).then(() => GL.prepped.add(k));
}
// the map shown once ready (the one asked last); the first time, the page's placeholder meanwhile
async function glShowMap(fresh, at, from) {
  const box = $("gl-grid"), M = GL.data.maps, m = glMapOf(GL.mapId) || M.groups[0].maps[0], want = (GL.mapWant = {});
  if (!box.querySelector(".glplane")) { box.innerHTML = skeleton.map(); box.onwheel = box.onpointerdown = null; }
  await busy(box, glPrep(m));
  if (GL.mapWant !== want || GL.kind !== "maps" || !$("gl-grid")) return;
  glMaps(fresh, at, from);
}

function glMaps(fresh, at, from) {
  const box = $("gl-grid"), M = GL.data.maps, all = M.groups.flatMap((g) => g.maps), W = GL.walk;
  if (!glFile() && !glEnded()) { glMapsNone(box); return; }       // (no adventure, Libre not open yet)
  glGameState();
  let m = glMapOf(GL.mapId) || (W.shown && glMapOf(W.map)) || all[0];                  // (by default: the hero's map)
  if (!glExplored(m)) m = (W.shown && glMapOf(W.map) && glExplored(glMapOf(W.map)) ? glMapOf(W.map) : all.find(glExplored));
  if (!m) { glMapsNone(box); return; }
  glGameState(m);
  const world = m.id === all[0].id, fog = glFog(m);
  GL.mapId = m.id;
  // the doors and chests opened by a click (as they were again on another map); the triggers in Libre only, those reached
  // once (Sylfried, 2026-11-30); one that follows another one is there before it too: Gwaelin brought back to the king,
  // rescued on the way (2026-11-28). A file: its chests and shops as its randomizer made them (2026-12-01).
  const file = glFile(), R = (file && file.adventure.randomized) || {}, randomChest = (c) => R.chests && R.chests[`${m.number},${c.x},${c.y}`];
  // (a journal, Sylfried, 2026-12-07: nothing opened by a click, its characters silent (their sprites animated: his request
  // of 13 h 44); only what can be revealed answers, its beep and its window)
  const hots = (M.zones[m.id] || []).filter(glNow), doors = file ? [] : m.doors || [];
  const chests = (m.chests || []).map((c) => (randomChest(c) ? { x: c.x, y: c.y, sound: c.sound, ...randomChest(c) } : c));
  const svcOf = (v) => (v && v.shop != null && R.shops && R.shops[v.shop] ? { ...v, items: R.shops[v.shop] } : v);
  const reached = glReached();
  // (what a thing revealed is called, kept: its map, its place; a randomized adventure's its own)
  const own_ = file ? "@" + file.adventure.id : "";
  const chestKey = (c) => `${m.id}:chest:${c.x},${c.y}${randomChest(c) ? own_ : ""}`;
  const npcKey = (n) => `${m.id}:npc:${n.slot}${n.service && n.service.shop != null && R.shops && R.shops[n.service.shop] ? own_ : ""}`;
  const takenOf = new Set(((file ? (file.adventure.explored || {}).chests : GL.seen && GL.seen.chests) || []).filter((c) => c[0] === m.number).map((c) => c[1] + "," + c[2]));
  const taken = (c) => takenOf.has(c.x + "," + c.y);             // (a chest the game opened: its content known)
  const trigs = file ? [] : (M.triggers || []).filter((x) => x.map === m.id && !glDone(x.id) && reached.has(x.id));
  // arrived by a place of another map: the frame of the one that leads back there, nearest where one arrives (on it or
  // beside it), in another colour (Sylfried, 2026-11-28)
  const dist = (h) => Math.max(h.x - at[0], 0, at[0] - h.x - h.w + 1) + Math.max(h.y - at[1], 0, at[1] - h.y - h.h + 1);
  const back = at && from ? hots.filter((h) => h.to[0] === from).sort((a, b) => dist(a) - dist(b))[0] : null;
  box.innerHTML = `<div class="glplane"></div><div class="glmlabels">${hots.map((h, i) => {
      const name = (world ? glPlaceName : glMapName)(glMapOf(h.to[0]));
      return `<button type="button" class="glhot${h.ring ? " ring" : ""}${h === back ? " here" : ""}" data-i="${i}" title="${esc(name)}" aria-label="${esc(name)}">${world ? `<span class="win w-nes glmtag">${esc(name)}</span>` : ""}</button>`;
    }).join("")}${chests.map((c, i) => `<button type="button" class="glchest" data-i="${i}" aria-label="${esc(t("gl.block.chest"))}"><span class="glrv" aria-hidden="true"></span></button>`).join("")}${doors.map((c, i) => `<button type="button" class="glchest gldoor" data-i="${i}" aria-label="${esc(t("gl.block.door"))}"></button>`).join("")}${trigs.map((x, i) => `<button type="button" class="gltrig" data-i="${i}" title="${esc(t("gl.trig." + x.id))}" aria-label="${esc(t("gl.trig." + x.id))}"></button>`).join("")}<div class="win w-nes glpop" hidden></div></div><div class="glblack" hidden></div>
    <div class="glmbar">${glFileMenu()}${glMapMenu(m)}
      <button type="button" class="btn small glreset"${glChanged(m) ? "" : " hidden"}>${esc(t("gl.map.reset"))}</button>
      ${glWalkButton()}${glRevealButton()}${fog ? glLensButton() : ""}
</div>
    <div class="glmzoom"><div class="glzoom" title="${esc(t("gl.zoom"))}"><svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" aria-hidden="true"><circle cx="10.5" cy="10.5" r="6.5"/><path d="m20 20-4.8-4.8"/></svg>
        <input type="range" min="0" max="1" step="0.001" value="0" aria-label="${esc(t("gl.zoom"))}"><button type="button" class="glzv" title="${esc(t("gl.zoom.reset"))}">100 %</button></div></div>`;
  const plane = box.querySelector(".glplane"), reset = box.querySelector(".glreset");
  const bar = box.querySelector(".glzoom input"), zv = box.querySelector(".glzv"), spots = [...box.querySelectorAll(".glhot")], labels = box.querySelector(".glmlabels");
  const chestEls = [...box.querySelectorAll(".glchest:not(.gldoor)")], doorEls = [...box.querySelectorAll(".gldoor")], trigEls = [...box.querySelectorAll(".gltrig")], pop = box.querySelector(".glpop");
  if (!GL.opened || GL.opened.map !== m.id) GL.opened = { map: m.id, cells: new Set() };     // (another map: all closed again)
  let opened = new Set(glOpened(m));
  const isOpen = (x, y) => opened.has(x + "," + y);
  const cover = m.cover ? atob(m.cover) : null, under = (x, y) => !!cover && x >= 0 && y >= 0 && x < m.w && y < m.h && cover.charCodeAt(y * m.w + x) === 1;
  if (fresh || GL.insideOf !== m.id) GL.mapInside = !!(at && under(at[0], at[1]));            // (arrived under a roof: inside)
  GL.insideOf = m.id;
  const npcs = glNpcs({ ...m, npcs: (m.npcs || []).filter(glNow) }, plane);
  // (the same map drawn again, Sylfried, 2026-11-29: walking or not, a trigger... its characters where they were)
  const before = GL.mapNpcs && GL.mapNpcs.map === m.id && GL.mapNpcs.key === GL.stateKey ? GL.mapNpcs.npcs : [];
  for (const n of npcs) {
    const o = before.find((v) => v.slot === n.slot && v.model === n.model);
    if (o) Object.assign(n, { x: o.x, y: o.y, mx: o.mx, my: o.my, d: o.d, moving: o.moving });
  }
  GL.mapNpcs = { map: m.id, key: GL.stateKey, npcs };
  glMusic(m.music);
  // the map as seen from where one is: outside the roofs, or inside them (a click on a roof: in; outside them: out); what
  // is on the other side hidden, as the game does
  let me = null;
  let cv = null;
  let lens = null;
  const paint = () => {
    const next = glMapCanvas(m, !!GL.mapInside);
    if (cv !== next) { if (cv) cv.replaceWith(next); else plane.prepend(next); cv = next; }
    if (lens) {                                               // (under the magnifier: the same map, its clouds gone)
      const c = glMapCanvas(m, !!GL.mapInside, true);
      lens.width = c.width; lens.height = c.height; lens.getContext("2d").drawImage(c, 0, 0); cv.after(lens);
    }
    box.style.backgroundImage = cv.dataset.beyond ? `url(${cv.dataset.beyond})` : "";
    const seen = (x, y) => !cover || under(x, y) === GL.mapInside;
    const lit = (h) => !fog || h.ring || [...Array(h.w * h.h).keys()].some((k) => fog.seen(h.x + k % h.w, h.y + Math.floor(k / h.w)));
    spots.forEach((s, i) => (s.hidden = (!hots[i].ring && !seen(hots[i].x, hots[i].y)) || !glExplored(glMapOf(hots[i].to[0])) || !lit(hots[i])));
    [[chestEls, chests], [doorEls, doors], [trigEls, trigs]].forEach(([els, list]) => els.forEach((s, i) => (s.hidden = !seen(list[i].x, list[i].y) ||
      (list !== trigs && isOpen(list[i].x, list[i].y) && !(list === chests && file && taken(list[i]))))));     // (a journal: the chests the game opened too, always)
    npcs.forEach((n) => (n.el.hidden = !seen(n.x, n.y)));
  };
  paint();
  if (fog) glLens(box, (x, y) => {
    if (x == null) { if (lens) { lens.remove(); lens = null; } return; }
    if (!lens) { lens = document.createElement("canvas"); lens.className = "glmapcv gllenscv"; paint(); }
    const v = GL.mapView;
    lens.style.clipPath = `circle(${GL_LENS / v.z}px at ${(x - v.x) / v.z + 16}px ${(y - v.y) / v.z + 16}px)`;
  });
  const size = () => [box.clientWidth, box.clientHeight];
  // the view: a point of the map at x + z * its place; the zoom from the whole map in sight (or 50 %) to 400 %
  const mw = m.w * 16, mh = m.h * 16;
  const fitZ = () => { const [vw, vh] = size(); return Math.min((vw - 80) / mw, (vh - 110) / mh); };
  const zMin = () => Math.min(GL_MAP_Z / 2, fitZ()), zMax = GL_MAP_Z * 4;
  const show = () => {
    const v = GL.mapView, [vw, vh] = size(), cx = vw / 2, cy = (vh + 40) / 2;
    // (no further than the game goes, Sylfried, 2026-11-30: its sight follows the hero, so its middle stays on a block of
    // the map; beyond the edges what the game shows there)
    v.x = Math.min(cx - 8 * v.z, Math.max(cx - v.z * (mw - 8), v.x)); v.y = Math.min(cy - 8 * v.z, Math.max(cy - v.z * (mh - 8), v.y));
    plane.style.transform = `translate(${v.x}px, ${v.y}px) scale(${v.z})`;
    box.style.backgroundPosition = `${v.x}px ${v.y}px`; box.style.backgroundSize = `${16 * v.z}px`;
    const lo = Math.log(zMin()), hi = Math.log(zMax);
    bar.value = (Math.log(v.z) - lo) / (hi - lo); zv.textContent = Math.round(v.z / GL_MAP_Z * 100) + " %";
    labels.style.setProperty("--tagfs", Math.max(10, Math.min(16, 8 + 8 * v.z)) + "px");      // (the names smaller when the map is far)
    spots.forEach((s, i) => {
      const h = hots[i];
      if (h.ring) {                       // (the edges: all the outside of the map, Sylfried, 2026-11-28; its hole the map)
        const [vw, vh] = size();
        s.style.transform = "none"; s.style.width = vw + "px"; s.style.height = vh + "px";
        s.style.setProperty("--x0", v.x + "px"); s.style.setProperty("--y0", v.y + "px");
        s.style.setProperty("--x1", v.x + v.z * m.w * 16 + "px"); s.style.setProperty("--y1", v.y + v.z * m.h * 16 + "px");
        return;
      }
      s.style.transform = `translate(${v.x + v.z * h.x * 16}px, ${v.y + v.z * h.y * 16}px)`;
      s.style.width = 16 * h.w * v.z + "px"; s.style.height = 16 * h.h * v.z + "px"; s.style.setProperty("--b", 16 * v.z + "px");
    });
    [[chestEls, chests], [doorEls, doors], [trigEls, trigs]].forEach(([els, list]) => els.forEach((s, i) => {
      s.style.transform = `translate(${v.x + v.z * list[i].x * 16}px, ${v.y + v.z * list[i].y * 16}px)`;
      s.style.width = s.style.height = 16 * v.z + "px";
    }));
    place();
    moved();
  };
  // the card or the chest's content: over what it tells of (below it near the top), in the sight
  let open = null;
  const place = () => {
    if (!open) return;
    const v = GL.mapView, [vw] = size(), [ax, ay] = open.at();
    const w = pop.offsetWidth, h = pop.offsetHeight, sx = v.x + v.z * ax, top = v.y + v.z * ay;
    const below = top - h - 8 < 64, y = below ? top + 16 * v.z + 8 : top - h - 8;
    pop.style.transform = `translate(${Math.round(Math.max(8, Math.min(vw - w - 8, sx - w / 2)))}px, ${Math.round(y)}px)`;
  };
  const close = () => { if (!open) return; if (open.npc) open.npc.held = false; open = null; pop.hidden = true; };
  const show_ = (html, o) => { open = o; pop.innerHTML = html; pop.hidden = false; place(); };
  // (Reveal on: what it holds, at once when known or in Libre, else its price asked in the window over it)
  const tell = (key, known, o, html) => {
    if (!glRevealOn()) return;
    if (known || glMapFree() || glRevealed(key)) { show_(html(), o); return; }
    show_(`<p>${esc(t("gl.reveal.ask", { n: GL.bonus.reveal, p: glPointsName() }))}</p><div class="glpbtns"><button type="button" class="btn small btn-a glpyes">${esc(t("gl.reveal"))}</button><button type="button" class="btn small glpno">${esc(t("cancel"))}</button></div>`, o);
    pop.querySelector(".glpno").onclick = close;
    pop.querySelector(".glpyes").onclick = async () => { if (!(await glMapPay(key)) || open !== o) return close(); show_(html(), o); marks(); };
  };
  npcs.forEach((n) => {
    if (!n.service) {                                         // (the others: the beep of their message; a journal: nothing)
      if (file) n.el.classList.add("inert"); else n.el.onclick = () => { close(); glSound(M.talk); };
      return;
    }
    n.el.onclick = () => {
      if (open && open.npc === n) return close();
      close();
      glSound(M.talk);                                        // (what it offers: revealed, else its beep only)
      if (!glRevealOn()) return;
      n.held = true;
      tell(npcKey(n), false, { npc: n, at: () => [n.x * 16 + n.mx + 8, n.y * 16 + n.my] }, () => glSvcCard(svcOf(n.service), M.gold));
    };
  });
  chestEls.forEach((s, i) => (s.onclick = () => {
    const c = chests[i];
    if (open && open.chest === c) return close();
    close();
    if (file) glSound(M.talk);                                // (a journal: its beep, nothing opened; Libre: opened, its sound)
    else if (c.sound) { glSound(c.sound); open_(c); }
    tell(chestKey(c), taken(c), { chest: c, at: () => [c.x * 16 + 8, c.y * 16] }, () => `<p>${esc(glChestText(c, M.gold))}</p>`);
  }));
  // revealing (Sylfried, 2026-12-07): on each chest of a journal, what the player knows of it: nothing, revealed in the hub,
  // opened in the game (revealed before or not); without Reveal, nothing in a journal answers but what changes the map
  const RV = { taken: "M5 12.5l4.5 4.5L19 7.5", known: GL_EYE_ICON, unknown: "", left: "" };
  const marks = () => {
    const on = glRevealOn();
    box.classList.toggle("revealing", on && !!file); box.classList.toggle("gljournal", !!file);
    chestEls.forEach((el) => el.classList.toggle("inert", !!file && !on));
    npcs.forEach((n) => n.service && n.el.classList.toggle("inert", !!file && !on));
    chestEls.forEach((el, i) => {
      const c = chests[i], was = taken(c) ? "taken" : glRevealed(chestKey(c)) ? "known" : "unknown", st = on || was === "taken" ? was : "left";
      el.title = file ? t("gl.rv." + st) : "";
      if (el.dataset.rv === st) return;
      el.dataset.rv = st;
      el.firstChild.innerHTML = RV[st] ? glIcon(RV[st], 10) : st === "left" ? "" : "?";
    });
    paint();
  };
  // a door: its sound, opened (a floor); a chest with something in it: its sound, what it holds, taken (a floor)
  const open_ = (x) => { GL.opened.cells.add(x.x + "," + x.y); opened = new Set(glOpened(m)); paint(); cells = glCells(m); reset.hidden = !glChanged(m); };      // (the characters walk there then)
  doorEls.forEach((s, i) => (s.onclick = () => { close(); glSound(doors[i].sound); open_(doors[i]); }));
  // a trigger: its sound (a jingle: the music paused meanwhile), its effect (the bridge: the water flashing meanwhile),
  // then the map as it leaves it; a button of the bar brings every map back as at the start (Sylfried, 2026-11-28)
  trigEls.forEach((s, i) => (s.onclick = async () => {
    const x = trigs[i];
    close(); s.disabled = true; s.classList.add("on");
    const flash = x.flash ? glFlash(m, plane, x.flash) : Promise.resolve();
    await Promise.all([glJingle(x.sound), flash]);
    for (let y = x; y; y = y.after && (M.triggers || []).find((z) => z.id === y.after)) glStory(y.id, true);
    if (GL.mapId === m.id && plane.isConnected) glMaps(false);
  }));
  reset.onclick = () => { if (!file) glStory(null, false); GL.opened = { map: m.id, cells: new Set() }; glMaps(false); };
  box.onkeydown = (ev) => { if (ev.key === "Escape" && open) { close(); ev.stopPropagation(); ev.preventDefault(); } };
  // the game's frames (60.1 a second): the characters' steps, the moving ones' walk (hidden, the page waits)
  const fps = GL.data.fps || 60, run = (GL.mapRun = {}), sim = { f: 0, t0: performance.now(), group: 0 };
  let cells = glCells(m);
  const frame = (f) => {
    for (const n of npcs) {
      if (!n.mobile || n.slot >> 1 !== sim.group) continue;
      if (f % 16 === 1) {                                       // (its turn: a way at random; the block there free?)
        if (n.held) { n.moving = false; continue; }
        n.d = Math.floor(Math.random() * 4);
        const [dx, dy] = GL_MOVES[n.d], x = n.x + dx, y = n.y + dy;
        n.moving = x >= 0 && y >= 0 && x < m.w && y < m.h && cells.charCodeAt(y * m.w + x) < GL_NPC_WALL &&
          under(x, y) === under(n.x, n.y) && !npcs.some((o) => o.x === x && o.y === y) && !(me && me.on(x, y));
      }
      if (!n.moving) continue;                                  // (a pixel a frame; its block as the game counts it)
      if (n.d === 0) { n.my = (n.my + 15) & 15; if (n.my === 15) n.y--; }
      else if (n.d === 2) { n.my = (n.my + 1) & 15; if (!n.my) n.y++; }
      else if (n.d === 1) { n.mx = (n.mx + 1) & 15; if (!n.mx) n.x++; }
      else { n.mx = (n.mx + 15) & 15; if (n.mx === 15) n.x--; }
    }
    if (f % 16 === 0) sim.group = (sim.group + 1) % 5;
    if (me) me.frame();
  };
  const tick = (now) => {
    if (GL.mapRun !== run) return;
    if (!plane.isConnected) { GL.mapRun = null; glMusic(null); return; }   // (the maps left: their music stops)
    let to = Math.floor((now - sim.t0) / 1000 * fps);
    if (to - sim.f > 240) { sim.t0 += (to - sim.f - 1) * 1000 / fps; to = sim.f + 1; }
    while (sim.f < to) frame(++sim.f);
    for (const n of npcs) {
      const fi = glNpcFrame(n, sim.f), pos = `translate(${n.x * 16 + n.mx}px, ${n.y * 16 + n.my}px)`, key = fi + ":" + dimmed;
      if (key !== n.shown) { n.shown = key; glDrawDim(n.cv, n.model, fi, dimmed); }
      if (pos !== n.pos) { n.pos = pos; n.el.style.transform = pos; if (open && open.npc === n) place(); }
    }
    if (me) me.draw(sim.f);
    requestAnimationFrame(tick);
  };
  let anim = 0;
  const go = (to, smooth) => {                              // (the zoom by its ratio and the middle together, in .45 s)
    cancelAnimationFrame(anim);
    if (!smooth || $("app").dataset.motion === "reduced") { GL.mapView = to; show(); return; }
    const [vw, vh] = size(), from = GL.mapView, t0 = performance.now();
    const mid = (v) => [(vw / 2 - v.x) / v.z, (vh / 2 - v.y) / v.z], a = mid(from), b = mid(to);
    const step = (now) => {
      const k = Math.min(1, (now - t0) / 450), e = 1 - Math.pow(1 - k, 3);
      const z = from.z * Math.pow(to.z / from.z, e), cx = a[0] + (b[0] - a[0]) * e, cy = a[1] + (b[1] - a[1]) * e;
      GL.mapView = { z, x: vw / 2 - z * cx, y: vh / 2 - z * cy };
      show();
      if (k < 1) anim = requestAnimationFrame(step); else { GL.mapView = to; show(); }
    };
    anim = requestAnimationFrame(step);
  };
  // 100 %, a place of the map (in pixels of the game) in the middle of the sight; by default (Sylfried, 2026-11-29) the hero,
  // on his map; the world map: Tantegel; else the map's middle
  const homeAt = () => {
    if (me) return [me.x * 16 + 8, me.y * 16 + 8];
    const castle = world && hots.find((h) => (glMapOf(h.to[0]) || {}).number === GL_TANTEGEL);
    return castle ? [(castle.x + castle.w / 2) * 16, (castle.y + castle.h / 2) * 16] : [mw / 2, mh / 2];
  };
  const home = (smooth, px, py) => { if (px == null) [px, py] = homeAt(); const [vw, vh] = size(), z = GL_MAP_Z; go({ z, x: vw / 2 - z * px, y: (vh + 40) / 2 - z * py }, smooth); };
  const zoomAt = (z, px, py) => { cancelAnimationFrame(anim); const v = GL.mapView; z = Math.max(zMin(), Math.min(zMax, z)); GL.mapView = { z, x: px - (px - v.x) * z / v.z, y: py - (py - v.y) * z / v.z }; show(); };
  GL.mapPlace = (v) => { GL.mapView = { z: +v.z || 1, x: +v.x || 0, y: +v.y || 0 }; show(); };
  glMapMenuBind(box, m);
  bar.oninput = () => { const lo = Math.log(zMin()), hi = Math.log(zMax), [vw, vh] = size(); zoomAt(Math.exp(lo + (hi - lo) * +bar.value), vw / 2, vh / 2); };
  zv.onclick = () => home(true);
  // a change of maps as the game fades (Sylfried, 2026-11-28): every 4 frames the map, its characters and what is beyond
  // it darker by a step ($10 off each colour), to black; the next one back the same way; the frames, names and cards
  // hidden meanwhile
  let fading = false, dimmed = 0, dimCv = null;
  const reduced = () => $("app").dataset.motion === "reduced";
  const black = box.querySelector(".glblack");
  const dim = (step) => {
    dimmed = step >= 4 ? 0 : step;
    black.hidden = step < 4;
    box.classList.toggle("fading", step > 0);
    if (dimCv) { dimCv.remove(); dimCv = null; }
    if (fog) {                                                // (the overworld with its clouds: darker as a whole)
      cv.style.filter = step && step < 4 ? `brightness(${(4 - step) / 4})` : "";
      if (!step) paint();
      return;
    }
    if (!step) { paint(); return; }
    if (step >= 4) return;
    const v = GL.mapView, [vw, vh] = size(), imgs = glDimBlocks(m.set, step), cells = glCells(m, GL.mapInside), dark = m.set === "dungeon" || GL.mapInside;
    const x0 = Math.max(-1, Math.floor(-v.x / v.z / 16)), y0 = Math.max(-1, Math.floor(-v.y / v.z / 16));
    const x1 = Math.min(m.w, Math.ceil((vw - v.x) / v.z / 16)), y1 = Math.min(m.h, Math.ceil((vh - v.y) / v.z / 16));
    dimCv = document.createElement("canvas"); dimCv.className = "glmapcv gldim";
    dimCv.width = (x1 - x0 + 1) * 16; dimCv.height = (y1 - y0 + 1) * 16;
    dimCv.style.left = x0 * 16 + "px"; dimCv.style.top = y0 * 16 + "px";
    const ctx = dimCv.getContext("2d");
    for (let y = y0; y <= y1; y++) for (let x = x0; x <= x1; x++) {
      let b = x >= 0 && y >= 0 && x < m.w && y < m.h ? cells.charCodeAt(y * m.w + x) : dark ? -1 : m.border;
      if (m.ring && (x < 0 || y < 0 || x >= m.w || y >= m.h) && !(x < 0 && y < 0) && !(x >= m.w && y < 0) && !(x < 0 && y >= m.h) && !(x >= m.w && y >= m.h))
        b = y < 0 ? m.ring.top[x] : y >= m.h ? m.ring.bottom[x] : x < 0 ? m.ring.left[y] : m.ring.right[y];
      if (b >= 0) ctx.putImageData(imgs[b], (x - x0) * 16, (y - y0) * 16);
    }
    cv.after(dimCv);
    if (!dark) {                                                  // (beyond: its block darker too)
      const tile = document.createElement("canvas");
      tile.width = tile.height = 16; tile.getContext("2d").putImageData(imgs[m.border], 0, 0);
      box.style.backgroundImage = `url(${tile.toDataURL()})`;
    }
  };
  const fade = async (steps) => {
    if (reduced()) return;
    fading = true; close();
    for (const s of steps) { await glWait(M.fade.frames); if (!plane.isConnected) return; dim(s / 16); }
    fading = false;
  };
  // under a roof (the four towns that have some): a click on a roof goes in, a click elsewhere out
  const roofAt = (ev) => {
    if (!cover) return null;
    const r = box.getBoundingClientRect(), v = GL.mapView;
    const x = Math.floor((ev.clientX - r.left - v.x) / v.z / 16), y = Math.floor((ev.clientY - r.top - v.y) / v.z / 16);
    return under(x, y) !== GL.mapInside ? [x, y] : null;
  };
  const goIn = (ev) => { if (fading || !roofAt(ev)) return false; GL.mapInside = !GL.mapInside; paint(); return true; };
  // a place that leads elsewhere: its sound (the game's, as the jukebox plays it, at its volume), the map it leads to,
  // the place where it leads in the middle of the sight (Sylfried, 2026-11-27)
  // (the hero there, facing as the game makes him face: Sylfried, 2026-12-01; hub/gallery.py zones)
  spots.forEach((s, i) => (s.onclick = async () => {
    const h = hots[i], to = h.to;
    if (fading) return;
    if (h.sound) glSound(h.sound);
    await fade(M.fade.out);
    if (GL.mapId !== m.id || !plane.isConnected) return;
    // (a journal's hero stays where its save has him, Sylfried, 2026-12-07; Libre's goes there)
    if (!file) Object.assign(W, { shown: true, held: null, map: to[0], x: to[1], y: to[2], d: h.d ?? 2 });
    GL.mapId = to[0]; GL.mapView = null; GL.fadeIn = !reduced();
    await busy(box, glPrep(glMapOf(to[0])));                             // (in the black: the next map's files)
    if (GL.mapId === to[0] && plane.isConnected) glMaps(true, [to[1], to[2]], m.id);
  }));
  box.onwheel = (ev) => {
    if (ev.target.closest(".glmbar, .glmzoom")) return;
    const r = box.getBoundingClientRect();
    wheelView(ev, (k) => zoomAt(GL.mapView.z * k, ev.clientX - r.left, ev.clientY - r.top), (dx, dy) => { cancelAnimationFrame(anim); GL.mapView.x += dx; GL.mapView.y += dy; show(); });
  };
  let drag = null;
  const own = ".glmbar, .glmzoom, .glhot:not(.ring), .glchest, .gltrig, .glnpc, .glpop";
  box.onpointerdown = (ev) => { if (ev.button !== 0 || ev.target.closest(own)) return; cancelAnimationFrame(anim); drag = { x: ev.clientX, y: ev.clientY, far: 0, on: ev.target }; box.setPointerCapture(ev.pointerId); box.classList.add("moving"); };
  box.onpointermove = (ev) => { if (!drag) return; GL.mapView.x += ev.clientX - drag.x; GL.mapView.y += ev.clientY - drag.y; drag.far += Math.abs(ev.clientX - drag.x) + Math.abs(ev.clientY - drag.y); drag.x = ev.clientX; drag.y = ev.clientY; show(); };
  box.onpointerup = box.onpointercancel = (ev) => {
    if (drag && drag.far < 4 && ev.type === "pointerup") { const ring = drag.on.closest && drag.on.closest(".glhot.ring"); close(); if (ring) ring.click(); else goIn(ev); }
    drag = null; box.classList.remove("moving");
  };
  box.onpointerover = box.onmousemove = (ev) => { if (!drag && cover) box.classList.toggle("roof", !ev.target.closest(own) && !!roofAt(ev)); };
  box.ondblclick = (ev) => { if (!ev.target.closest(own)) home(true); };
  // --- a character walked on the maps (Sylfried, 2026-11-28): the arrows (or the gamepad) move it a block in 16 frames
  // as the game moves the hero, where the hero can walk (the blocks below BLK_LRG_TILE, $0E; no one there); a door in
  // front of it opens, a place that leads elsewhere or the edge takes it there, a roof: under it, inside; Space or
  // Enter: talk to the one in front of it, open a chest under or in front of it, a trigger there; the sight follows it ---
  me = W.on || (W.shown && W.map === m.id) ? glWalker(m, { at: W.on ? at : null, cells: () => cells, npcs, plane, size, show, fading: () => fading, dimmed: () => dimmed, inside: (x, y) => {
    if (!cover || under(x, y) === GL.mapInside) return;
    GL.mapInside = !GL.mapInside; paint();
  }, door: (x, y) => { const i = doors.findIndex((o) => o.x === x && o.y === y && !isOpen(x, y)); if (i < 0) return false; doorEls[i].click(); return true; },
  step: (x, y) => {                                           // (Sylfried, 2026-12-07: a chest walked onto is taken, its content not told)
    const c = chests.find((o) => o.x === x && o.y === y && !isOpen(x, y));
    if (!c || !c.sound) return;
    close(); glSound(c.sound); open_(c);
  },
  leave: (x, y) => {
    const i = hots.findIndex((h) => (h.ring ? x < 0 || y < 0 || x >= m.w || y >= m.h : x >= h.x && y >= h.y && x < h.x + h.w && y < h.y + h.h));
    if (i < 0 || spots[i].hidden) return false;
    spots[i].click(); return true;
  }, act: (x, y, fx, fy) => {
    const n = npcs.find((o) => o.x === fx && o.y === fy && !o.el.hidden);
    if (n) { n.el.click(); return; }
    for (const [els, list] of [[chestEls, chests], [trigEls, trigs]]) {
      const i = list.findIndex((c) => (c.x === x && c.y === y) || (c.x === fx && c.y === fy));
      if (i >= 0 && !els[i].hidden && !els[i].disabled) { els[i].click(); return; }
    }
  } }) : null;
  // (Libre: walking; over the button, the hero's four looks, Sylfried, 2026-12-01)
  const walkBtn = box.querySelector(".glwalkbtn");
  if (walkBtn) {
    walkBtn.onclick = () => { W.on = !W.on; W.held = null; glMaps(false); };
    walkBtn.onpointerenter = () => glSkinHover(walkBtn);
  }
  const rv = box.querySelector(".glrevealbtn");
  rv.onclick = () => { store("hub.gallery.reveal", glRevealOn() ? "0" : "1"); rv.setAttribute("aria-pressed", glRevealOn()); marks(); };
  marks();
  if (me && W.on) me.follow();
  else if (at) home(false, at[0] * 16 + 8, at[1] * 16 + 8);
  else if (fresh || !GL.mapView) home(false);
  else show();
  tick(performance.now());                                     // (its characters drawn at once)
  if (GL.fadeIn) { GL.fadeIn = false; dim(4); fade(M.fade.in); }
}

// --- close-up, as a game's box: over everything (the page dimmed: a click there or Escape closes it), growing from
// its card; every model of the game at one whole scale, the largest that holds the largest of them (Sylfried,
// 2026-11-27: their sizes as in the game, in every tab), all on the same line (the bottom of the largest one's
// room, in its middle), its animation at rest playing; a click plays its other
// animations one after the other, each once; the left button held turns it (a quarter turn every 48 pixels; the
// other directions of its animation at rest), the wheel zooms (as the bar: from its feet), the wheel's button held moves it (sideways); a
// double click: whole and from the front again; a click of the wheel or on the zoom's percentage: its zoom and place
// as at first (Sylfried, 2026-11-27); the arrows on its sides, and ← →: the
// previous or next model of the kind, the window staying, its model sliding in. Under it, its other animations as
// buttons without pictures, if it has some: the one chosen plays once. Sylfried, 2026-11-27: a bar for the zoom (in
// its head), two arrows that turn the model (on its floor), a light behind the model (on its middle, following it), a
// floor under them: a block the stage's width down to its bottom (the bar of the animations on it), the models' feet
// always on it; Space plays its animations as a click. ---
const glIcon = (d, n = 22) => `<svg width="${n}" height="${n}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${d}"/></svg>`;
function glRoom(m, from, d) {
  if (m.kind === "monsters" && GL.data.battle) return glView(m, from, d);
  const old = d && GL.room, haloWas = old && old.room.querySelector(".glhalo").style.transform;
  if (old) { glDrop(old); GL.room = null; } else glClose(true);
  const others = m.anims.filter((a) => a.id !== m.idle), many = glList().length > 1;
  const grounded = m.kind === "characters" || m.kind === "monsters";      // (the others in the middle, no floor: Sylfried, 2026-11-27)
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
  // wide) as the stage holds it (Sylfried, 2026-11-27); the box: the largest model's room on the floor, else its own
  const [w, h] = glSize(m), common = GL.data.models.filter((x) => !x.fit).reduce(([a, b], x) => { const [c, e] = glSize(x); return [Math.max(a, c), Math.max(b, e)]; }, [0, 0]);
  const [W, H] = grounded ? common : [w, h];
  const s = m.fit ? Math.min((stage.clientWidth - 140) / w, (stage.clientHeight - parseFloat(getComputedStyle(stage).paddingBottom) - 24) / h)
    : old && !old.m.fit ? old.scale : Math.max(1, Math.floor(Math.min((room.clientWidth - 120) * 0.9 / common[0], (room.clientHeight - 140) * 0.9 / common[1])));
  big.style.width = w * s + "px"; big.style.height = h * s + "px";
  mover.style.width = W * s + "px"; mover.style.height = H * s + "px";      // (the largest model's room: each model at its bottom, in its middle)
  // the scene (Sylfried, 2026-11-27): the floor, a block the stage's width, down against the bar of the animations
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
  // (Sylfried, 2026-11-27)
  if (floor) { floor.style.top = line - 22 + "px"; room.style.setProperty("--line", stage.offsetTop + line + "px"); }
  // the light on the model's middle, following it (zoomed, moved) half a second behind (Sylfried, 2026-11-27)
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
  // (what the game has, downloaded: the picture shown, its frame as it is now; Sylfried, 2026-12-07)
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
// --- an enemy fought (Sylfried, 2026-11-28; the whole battle since 2026-11-29: the hero of the save
// chosen, the enemy fights back; a battle alone gives no points, a rush its own). The game's screen in its windows
// only, nothing around, in the middle of the screen: the battle's window first (the background of where it is met, a
// 2 x 2 block a frame from the middle outward, CmbtBGPlcmntTbl, then the enemy; the battle's music from its start:
// MSC_ENTR_FGHT, the true form's MSC_END_BOSS), then the dialog window (DialogDat) and its messages, then the hero's
// status window (PopupDat: his name, level, HP, MP, G, E) and the command window (CmdCmbtDat); the enemy's stats: the
// viewer's only (glView). The hero: the chosen save's (glFighter: hub/progress.py saves), HP and MP full, else the game's
// start. The commands and their outcomes are the game's (hub/gallery.py: its tables; the names of
// the community disassembly): FIGHT (SFX_ATTACK; an excellent move once in 32, never against the Dragonlord;
// PlyrCalcHitDmg; it dodges below its dodge out of 64, not asleep; else the red flashes, SFX_ENMY_HIT, its HP lost),
// SPELL (the spells he knows, their MP; those of the field refused; SFX_SPELL and the screen in greys 8 times; HURT
// and HURTMORE, SLEEP and STOPSPELL fail below its resistance out of 16; HEAL and HEALMORE), ITEM (those he holds
// that do something in a battle: the herb, the dragon's scale, the fairy flute that puts the golem to sleep, the
// fighter's ring, the cursed belt and the death necklace, the silver harp; their music, then the battle's again), RUN
// (SFX_RUN; TryRun). Then the enemy's turn (StartEnemyTurn: it may wake, run away, cast its spells, breathe fire,
// attack: EnCalcHitDmg; the hero shaken, his HP lost). Victory: the game's message, the victory music; death: the death
// music; the enemy fled: nothing. Over, a key
// or a click closes it. Its messages: the game's texts (the hub's language: the game's language pack), a letter every
// 2 frames (the normal speed), each message on a new line, 22 letters a line, 8 lines, scrolling a line at a time.
// Keys: the arrows move the cursor, Enter or Space (or a click) chooses (SFX_MENU_BTN), Escape closes a window, else
// the battle;
// Its files and font loaded first.
const GL_FIGHT = {                                          // the game's screen, in tiles (8 pixels)
  top: 2, bottom: 28, battle: [10, 8], dialog: [4, 18, 24, 10], command: [12, 2, 16, 6], spells: [18, 4, 12], items: [18, 6, 12],
  stats: [10, 4],                                           // (the status window's right edge and top: PopupDat's)
  cols: 22, rows: 8, speed: 2, flash: [2, 3, 8],            // (the dialog's letters a line, lines; frames a letter; BWScreenFlash)
  bosses: 38,                                               // (EN_DRAGONLORD1 and 2: no excellent move)
};
const GL_STATS = ["hp", "atk", "def", "gold", "exp"];
const glStats = () => (GL.data.battle.exact ? ["hp", "mp", "atk", "def", "agi", "gold", "exp"] : GL_STATS);     // (DQ IV: its MP and agility too, 2026-12-07)
// the item it may drop (Sylfried, 2026-12-07): "--" none (Dragon Warrior's never drop one), "???" one not known yet (the glossary)
// (DQ IV's, 2026-12-09: shown once it dropped in the game, or bought: glDropKnown)
const glDropOf = (m) => { const i = m.drop && glItemOf(m.drop); return !i ? "--" : glDropKnown(m) ? i.name || GL_UNKNOWN : GL_UNKNOWN; };
const glDropKnown = (m) => glAll() || !GL.seen || !GL.seen.drops || GL.seen.drops.includes(m.n) || glOwned("drop." + m.n);
const glStatLabel = (k) => GL.data.battle.texts[k] || t("gl.stat." + k);
// an enemy's stat as its window shows it (Sylfried, 2026-11-29): the game's, never changing in the battle; one the game draws
// at each battle, its lowest and highest ("3-4"): its HP (a quarter of them at most taken off; not the Dragonlord's true
// form), its gold (192 to 255 / 256 of it)
function glEnemyStat(m, k) {
  const v = m.stats[k];
  if (GL.data.battle.exact) return String(v);              // (DQ IV: as its table has them)
  const range = (lo, hi) => (lo === hi ? String(hi) : `${lo}-${hi}`);
  if (k === "hp" && m.phase !== 2) return range(v - (((v * 255) >> 8) >> 2), v);
  if (k === "gold") return range((v * 192) >> 8, (v * 255) >> 8);
  return String(v);
}
// The screen's part shown, the same for every enemy: from the hero's status window (its frame, his name; a label, its
// value: 2 digits of level, 3 of HP and MP, 5 of gold, experience or the rush's points) to the spells' and items' windows
// (the enemy's stats: the viewer's, glView; Sylfried, 2026-11-29)
function glFightBox(hero) {
  const B = GL.data.battle, T = B.texts, F = GL_FIGHT, len = (x) => [...x].length;
  const heroW = Math.max(6, ...[[glStatLabel("lv"), 2], [glStatLabel("hp"), 3], [glStatLabel("mp"), 3], [glStatLabel("gold"), 5], [glStatLabel("exp"), 5],
                                [glPointsName(), 5]].map(([k, n]) => len(k) + 1 + n)) + 2;
  const spells = Math.max(F.spells[2], ...T.spell_names.map((n) => len(n) + 3));
  const items = Math.max(F.items[2], ...T.items.map(([a, b]) => Math.max(len(a) + 3, len(b) + 4)));
  const w = Math.max(heroW, Math.min(len(hero || ""), 8) + 4);
  return { left: F.stats[0] - w, right: Math.max(F.dialog[0] + F.dialog[2], F.spells[0] + spells, F.items[0] + items), hero: w, spells, items };
}
// --- the hero of the battles and the rushes (Sylfried, 2026-11-29): the chosen save's (the Battles tab's menu: an adventure,
// its latest save; at first the latest save), his HP and MP full; no save: the game's start. An adventure where a cheat was
// used: its rushes give no points (the port's rule; hub/bonus.py rush_end) ---
const glLatestOf = (a) => a.saves.reduce((best, v) => ((v.time || 0) > (best.time || 0) ? v : best), a.saves[0]);
// (its hero the most advanced of its saves and savestates, Sylfried, 2026-12-07: his experience the highest, else the latest)
const glAheadOf = (a) => a.saves.reduce((best, v) => ((v.hero ? v.hero.exp : -1) > (best.hero ? best.hero.exp : -1) ? v : best), glLatestOf(a));
function glFighterOf() {
  const S = GL.saves, list = glLogs(), want = store("hub.gallery.fighter");
  const a = list.find((x) => x.id === want) || (S && S.latest && list.find((x) => x.id === S.latest[0])) || list[0];
  return a ? { adventure: a, save: glAheadOf(a) } : null;
}
function glFighter() {
  const pick = glFighterOf();
  return { name: (pick && pick.adventure.hero) || t("gl.char.hero"), id: pick ? pick.adventure.id : null, cheated: !!(pick && pick.adventure.cheated),
           hero: (pick && pick.save.hero) || null };
}
// the profiles to fight with: the adventures saved
const glFighters = glLogs;
// over the bestiary (Sylfried, 2026-12-08: one block in the middle): the rush, between some of the monsters met; the battles to buy, until bought
function glArena() {
  if (PRD) return "";                                       // (the published edition: no battles, no rushes)
  const own = glOwned("battles");
  return `<section class="glarena"><div class="glarside" aria-hidden="true"></div>
    <div class="glarmid"><h3 class="t">${glIcon(own ? "M13 2 4 14h7l-1 8 9-12h-7z" : GL_LOCK_ICON, 20)}${esc(own ? t("gl.rush") : glBonusName("battles"))}</h3><p class="muted">${esc(t(own ? "gl.rush.desc" : "bonus.battles.desc"))}</p>
      ${own ? `<button type="button" class="btn btn-a glrushgo">${esc(t("gl.rush.open"))}</button>` : `<button type="button" class="btn btn-a glbuy" data-b="battles">${esc(glBuyLabel("battles"))}</button>`}</div>
    <div class="glarside r" aria-hidden="true"></div></section>`;
}
function glArenaDraw(box) {
  const go = box.querySelector(".glrushgo"), [left, right] = box.querySelectorAll(".glarside");
  if (!left) return;
  if (go) go.onclick = glRushSetup;
  const pool = glRushPool("full").filter((m) => !m.atlas || m._atlas), n = Math.min(6, pool.length);
  [...Array(n).keys()].map((i) => pool[Math.round(i * (pool.length - 1) / Math.max(1, n - 1))]).forEach((m, i) => {     // (from the first met to the last)
    const cv = document.createElement("canvas");
    cv.className = m.atlas ? "" : "px";
    glDraw(cv, { ...m, kind: "sprite", _img: null }, 0);     // (without its battle's scenery)
    if (!m.atlas) cv.style.height = cv.height * 2 + "px";
    if (i % 2) right.prepend(cv); else left.append(cv);
  });
}
// the battle's window drawn: its background (its first `blocks` blocks, CmbtBGPlcmntTbl's order; all of them by default), the
// enemy (its frame `fi`) when `shown`, its colours through `tone`
function glPaintBattle(ctx, scene, m, { blocks = Infinity, shown = true, fi = 0, tone = (c) => c } = {}) {
  const B = GL.data.battle, BW = scene.w, BH = scene.h, raw = atob(scene.px), brgb = scene.palette.map((c) => glRgb(tone(c))), img = new ImageData(BW, BH);
  for (let k = 0; k < blocks && k < B.order.length; k++) {
    const [bx, by] = B.order[k];
    for (let y = by * 8; y < by * 8 + 16; y++) for (let x = bx * 8; x < bx * 8 + 16; x++) {
      const i = y * BW + x, c = brgb[raw.charCodeAt(i)];
      img.data[4 * i] = c[0]; img.data[4 * i + 1] = c[1]; img.data[4 * i + 2] = c[2];
    }
  }
  for (let i = 3; i < img.data.length; i += 4) img.data[i] = 255;
  if (shown) {
    const f = m.frames[fi], rgb = m.palettes[f.pal].map((c) => c && glRgb(tone(c))), px = atob(f.px), [ox, oy] = m.at;
    for (let i = 0; i < px.length; i++) {
      const c = rgb[px.charCodeAt(i)], x = ox + (i % f.w), y = oy + Math.floor(i / f.w);
      if (c && x >= 0 && y >= 0 && x < BW && y < BH) { const j = 4 * (y * BW + x); img.data[j] = c[0]; img.data[j + 1] = c[1]; img.data[j + 2] = c[2]; }
    }
  }
  ctx.putImageData(img, 0, 0);
}
// --- an enemy shown (Sylfried, 2026-11-29): its battle's window (the background of where it is met,
// another chosen here only; the true form: its own), windows of the game with its name and its stats ("3-4": those the
// game draws at each battle, glEnemyStat); the previous or next one with the arrows; between its stats and its drop, "Fight"
// (Sylfried, 2026-12-08: the game's arrow; a click or Enter: the profiles in a window, the one chosen fights it; the battle
// over, its sheet again) ---
function glView(m, from, d) {
  if (GL.data.battle.scenes) return b4View(m, from, d);
  const B = GL.data.battle, F = GL_FIGHT, len = (x) => [...x].length, old = d && GL.room;
  if (!d) GL.viewBg = null;                                  // (opened from the list: where it is met)
  const want = (GL.viewWant = {});
  busy(from || $("gl-grid"), glGameFontReady()).then(() => {
    if (GL.viewWant !== want) return;
    if (old && GL.room === old) { glDrop(old); GL.room = null; } else glClose(true);
    const monsters = GL.data.models.filter((x) => x.kind === "monsters" && x.stats);     // (their values' room: the same for all)
    const STATS = glStats(), values = Math.max(3, ...monsters.flatMap((x) => STATS.map((k) => len(glEnemyStat(x, k)))));
    const fights = !PRD && glOwned("battles"), FIGHT = t("gl.fight.start");
    const W2 = Math.max(Math.max(...STATS.map((k) => len(glStatLabel(k)))) + 3 + values, fights ? len(FIGHT) + 3 : 0), NW = len(glName(m)) + 2, SH = 2 * STATS.length + 1;
    const DROPW = len(t("gl.stat.drop")) + 4 + Math.max(...monsters.map((x) => len(glDropOf(x))));     // (its drop: a window under both)
    const kinds = PRD ? ["dungeon"] : m.only ? [m.only] : m.scenes || ["outside", "dungeon"], bg = kinds.includes(GL.viewBg) ? GL.viewBg : m.only || m.battle || "dungeon";
    const scene = B[bg], BW = scene.w / 8, BH = scene.h / 8, W = Math.max(BW + 1 + W2, NW, DROPW), DY = 5 + Math.max(BH, SH + (fights ? 4 : 0)), H = DY + 3;
    const s = Math.max(1, Math.floor(Math.min((innerWidth - 200) / (W * 8), (innerHeight - 160) / (H * 8))));
    const shade = old ? old.shade : document.createElement("div"), room = old ? old.room : document.createElement("section");
    if (!old) { shade.className = "boxshade"; shade.onclick = () => glClose(); room.className = "glfight glview"; room.setAttribute("role", "dialog"); room.onclick = (ev) => { if (ev.target === room) glClose(); }; }
    room.setAttribute("aria-label", glName(m));
    const many = glList().filter(glMet).length > 1, nes = GL.data.maps ? GL.data.maps.fade.nes : ["#000000"];
    const opt = (k) => `<button type="button" role="radio" class="opt" aria-checked="${k === bg}" data-bg="${k}">${esc(t("gl.view.bg." + k))}</button>`;
    room.innerHTML = `<div class="glscreen" style="--s:${s};--w:${W};--h:${H}${GL.data.maps ? `;--white:${nes[0x30]};--black:${nes[0x0F]};--grey:${nes[0x00]}` : ""}"><canvas id="gl-big"></canvas></div>
      ${kinds.length > 1 ? `<div class="glviewbar"><span class="muted small">${esc(t("gl.view.bg"))}</span><div class="opts" role="radiogroup" aria-label="${esc(t("gl.view.bg"))}">${kinds.map(opt).join("")}</div></div>` : ""}
      ${many ? `<button type="button" class="glnav prev" title="${esc(t("gl.prev"))}" aria-label="${esc(t("gl.prev"))}">${glIcon("M15 5l-7 7 7 7")}</button>
        <button type="button" class="glnav next" title="${esc(t("gl.next"))}" aria-label="${esc(t("gl.next"))}">${glIcon("M9 5l7 7-7 7")}</button>` : ""}`;
    if (!old) $("app").append(shade, room);
    const screen = room.querySelector(".glscreen"), cv = room.querySelector("#gl-big");
    cv.width = scene.w; cv.height = scene.h;
    cv.style.cssText = `--x:0;--y:${4 + (DY - 5 - BH) / 2};--w:${BW};--h:${BH}`;
    glPaintBattle(cv.getContext("2d"), scene, m, { blocks: PRD ? 0 : Infinity });     // (the published edition: the monster alone)
    // (its name in a window of its own over both, its stats' window as narrow as the stats: Sylfried, 2026-11-29)
    const nameWin = glWin("glvname", 0, 0, W, 3), win = glWin("glfstats", BW + 1, 4, W2, SH), dropWin = glWin("glvdrop", 0, DY, W, 3), drop = glDropOf(m);
    nameWin.innerHTML += glTxt(Math.floor((W - len(glName(m))) / 2), 1, glName(m));
    win.innerHTML += STATS.map((k, i) => { const v = glEnemyStat(m, k); return glTxt(1, 1 + 2 * i, glStatLabel(k)) + glTxt(W2 - 1 - len(v), 1 + 2 * i, v); }).join("");
    dropWin.innerHTML += glTxt(1, 1, t("gl.stat.drop")) + glTxt(W - 1 - len(drop), 1, drop);
    screen.append(nameWin, win, dropWin);
    // (the windows to choose in: Fight, then the profiles; the one open last answers)
    const menus = [], open = (el, choose) => {
      const mn = { el, items: [...el.querySelectorAll(".ntbtn")], sel: 0 };
      const mark = () => mn.items.forEach((b, i) => b.classList.toggle("on", i === mn.sel));
      mn.to = (i) => { mn.sel = i; mark(); };
      mn.pick = () => { if (menus[menus.length - 1] !== mn) return; if (B.sounds) glSound(B.sounds.menu); choose(mn.sel); };
      mn.items.forEach((b, i) => { b.onclick = (ev) => { ev.stopPropagation(); mn.to(i); mn.pick(); }; b.onpointerenter = b.onfocus = () => mn.to(i); });
      menus.push(mn); screen.append(el); mark();
      mn.items[0].focus({ preventScroll: true });
    };
    const fight = (a) => {
      if (a) store("hub.gallery.fighter", a.id);
      glClose();
      glFight(m);
    };
    const profiles = () => {
      const list = glFighters(), names = list.map((a) => glLogName(a)), now = glFighterOf();
      if (!list.length) return fight(null);
      const w = Math.max(W2, Math.max(...names.map(len)) + 3), h = 2 * list.length + 1, el = glWin("glvwho", BW + 1 + W2 - w, Math.max(0, FY - h), w, h);      // (over Fight)
      el.setAttribute("role", "menu");
      el.innerHTML += names.map((n, i) => glOption(1, 1 + 2 * i, n)).join("");
      open(el, (i) => fight(list[i]));
      menus[menus.length - 1].to(Math.max(0, list.indexOf(now && now.adventure)));
    };
    const FY = (SH + DY + 1) / 2;                             // (Fight: between its stats and its drop)
    if (fights) {
      const el = glWin("glvfight", BW + 1, FY, W2, 3);
      el.innerHTML += glOption(1, 1, FIGHT);
      open(el, profiles);
    }
    const key = (ev) => {
      const mn = menus[menus.length - 1], el = document.activeElement;
      if (ev.key === "Escape") { if (menus.length > 1) menus.pop().el.remove(); else glClose(); return true; }
      if (menus.length > 1 && (ev.key === "ArrowUp" || ev.key === "ArrowDown")) { mn.to((mn.sel + (ev.key === "ArrowDown" ? 1 : mn.items.length - 1)) % mn.items.length); return true; }
      if (menus.length < 2 && (ev.key === "ArrowLeft" || ev.key === "ArrowRight")) { glSwap(ev.key === "ArrowRight" ? 1 : -1); return true; }
      if (mn && (ev.key === "Enter" || ev.key === " ") && !(el && el.closest(".glnav, .glviewbar"))) { if (!ev.repeat) mn.pick(); return true; }
      return false;
    };
    room.querySelectorAll(".glnav").forEach((b) => (b.onclick = () => glSwap(b.classList.contains("next") ? 1 : -1)));
    room.querySelectorAll(".opt").forEach((b) => (b.onclick = () => { GL.viewBg = b.dataset.bg; glView(m, null, 1); }));
    GL.room = { m, room, shade, main: { orient: m.front }, scale: s, zoom: 1, pan: [0, 0], set: () => {}, play: () => {}, key };
    if (from && $("app").dataset.motion !== "reduced") {
      const a = from.getBoundingClientRect(), b = screen.getBoundingClientRect();
      screen.animate([{ transform: `translate(${a.left + a.width / 2 - b.left - b.width / 2}px, ${a.top + a.height / 2 - b.top - b.height / 2}px) scale(${Math.min(a.width / b.width, a.height / b.height)})` },
                      { transform: "none" }], { duration: 380, easing: "cubic-bezier(.22, .8, .24, 1)" });
    }
    moved();
  });
}
// a text of the game with what it names: the hero (his name, else the hub's name for him), the enemy, its article
// ({a_enemy}: the language's article, capital at a sentence's start; the ROM's English: "A" + "n" before a vowel), a
// spell, an item, an amount
function glFill(text, m, what, more = {}) {
  const name = m.name || glName(m), at = text.indexOf("{a_enemy}");
  if (at >= 0) {
    const before = text.slice(0, at), plain = before.replace(/\{[a-z_]+\}|\s/g, "");
    let art = m.article || "";
    const a = /[A-Za-z]$/.test(before) ? (art === "an" ? "n" : "") + " " + name
      : (art = !plain || /[.!?‘]$/.test(plain) ? art.charAt(0).toUpperCase() + art.slice(1) : art) ? art + " " + name : name;
    text = before + a + text.slice(at + 9);
  }
  return text.replace(/\{hero\}/g, more.hero || t("gl.char.hero")).replace(/\{enemy\}/g, name).replace(/\{(spell|item)\}/g, what || "")
    .replace(/\{amount\}/g, more.amount ?? "").replace(/\{blank\}/g, " ").replace(/\{[a-z_]+\}/g, "");
}
// the windows: a black box, its frame a line of 2 pixels a pixel inside (the game's border tiles), its texts on the tiles
function glWin(cls, x, y, w, h, title, at = 4) {
  const el = document.createElement("div");
  el.className = "nw " + cls;
  el.style.cssText = `--x:${x};--y:${y};--w:${w};--h:${h}`;
  if (title) el.innerHTML = `<span class="nt nttl" style="--c:${at};--r:0">${esc(title)}</span>`;
  return el;
}
const glTxt = (c, r, text, cls = "") => `<span class="nt ${cls}" style="--c:${c};--r:${r}">${esc(text)}</span>`;
const glOption = (c, r, text, more = "") => `<button type="button" class="nt ntbtn" style="--c:${c};--r:${r}" role="menuitem"><span class="ntcur">▶</span>${esc(text)}</button>${more}`;

async function glFight(m, from, d, rush) {                 // (rush: battles in a row, glRushStart)
  const B = GL.data.battle, F = GL_FIGHT, S = B.sounds, T = B.texts, want = (GL.fightWant = {});
  const fightMusic = m.phase === 2 ? B.boss : B.musics.fight;
  const ready = Promise.race([Promise.all([glGameFontReady(), ...Object.values(S).map(glFetchSound), ...Object.values(B.musics).map(glFetchSound),
                                           glMusicBuffer(m.phase === 2 ? B.boss : B.music).catch(() => {})]),
                              new Promise((ok) => setTimeout(ok, 15000))]);
  await busy(d && GL.room ? GL.room.room.querySelector(".glscreen") : from || $("gl-grid"), ready);       // (its card, or the battle shown)
  if (GL.fightWant !== want) return;
  const old = d && GL.room;
  if (old) { glDrop(old); GL.room = null; } else glClose(true);
  const fighter = rush ? rush.fighter : glFighter(), heroName = fighter.name;
  const box = glFightBox(heroName);
  const shade = old ? old.shade : document.createElement("div"), room = old ? old.room : document.createElement("section");
  if (!old) { shade.className = "boxshade"; shade.onclick = () => glClose(); room.className = "glfight"; room.setAttribute("role", "dialog"); room.onclick = (ev) => { if (ev.target === room) glClose(); }; }
  room.setAttribute("aria-label", glName(m));
  const W = box.right - box.left, SH = F.bottom - F.top;
  const s = Math.max(1, Math.floor(Math.min((innerWidth - 200) / (W * 8), (innerHeight - 40) / (SH * 8))));
  const nes = GL.data.maps.fade.nes;
  room.innerHTML = `<div class="glscreen" style="--s:${s};--w:${W};--h:${SH};--white:${nes[0x30]};--black:${nes[0x0F]};--grey:${nes[0x00]}"><canvas id="gl-big"></canvas></div>`;
  if (!old) $("app").append(shade, room);
  const screen = room.querySelector(".glscreen"), cv = room.querySelector("#gl-big"), ctx = cv.getContext("2d");
  const place = (el, x, y) => { el.style.setProperty("--x", x - box.left); el.style.setProperty("--y", y - F.top); screen.append(el); return el; };
  // the battle's window: its background block by block, the enemy, its red flashes, the screen in greys
  const scene = B[m.battle || "dungeon"], BW = scene.w, BH = scene.h;
  cv.width = BW; cv.height = BH;
  cv.style.cssText = `--x:${F.battle[0] - box.left};--y:${F.battle[1] - F.top};--w:${BW / 8};--h:${BH / 8}`;
  const grey = new Map(nes.map((c, i) => [c, nes[i & 0x30]]));
  let blocks = 0, seen = false, fi = 0, greys = false;
  const draw = () => glPaintBattle(ctx, scene, m, { blocks, shown: seen, fi, tone: (c) => (greys ? grey.get(c) || c : c) });
  // the battle's course: its steps one after the other, at the game's pace; stopped when it closes or another starts
  const run = {};
  const alive = () => GL.room && GL.room.run === run && room.isConnected;
  const frames = (n) => glWait(n).then(() => { if (!alive()) throw run; });
  const appear = async () => {
    for (blocks = 1; blocks <= B.order.length; blocks++) { draw(); await frames(1); }
    seen = true; draw();
  };
  const hit = async () => {
    const steps = (m.anims.find((a) => a.id === "hit") || { steps: [] }).steps[0];
    glSound(S.hit);
    if (steps) for (let i = 0; i < steps.frames.length; i++) { fi = steps.frames[i]; draw(); await frames(steps.times[i]); }
    fi = 0; draw();
  };
  const flash = async () => {                               // (BWScreenFlash: 2 frames in colour, 3 in greys, 8 times)
    const [on, off, n] = F.flash;
    for (let i = 0; i < n; i++) {
      await frames(on); greys = true; screen.classList.add("grey"); draw();
      await frames(off); greys = false; screen.classList.remove("grey"); draw();
    }
  };
  // a music of an item (the flute's, the harp's, the curse's): the battle's paused, then its own again from the start
  const tune = async (id) => {
    if (typeof JB !== "undefined" && JB.playing && JB.cur && JB.cur.id === GL.music) jbPause();
    await glSound(id);
    if (!alive()) return;
    glFightMusic(fightMusic);
  };
  // the dialog window: its 8 lines, a letter every 2 frames, each message on a new line, the words that would pass the
  // 22nd letter on the next line, the lines scrolling up a line at a time
  let dialog = null, lines = [""];
  const show = () => dialog.querySelectorAll(".nt").forEach((el, i) => (el.textContent = lines[i] || ""));
  const newline = () => { lines.push(""); if (lines.length > F.rows) lines.shift(); show(); };
  const say = async (text) => {
    if (!dialog) {
      dialog = place(glWin("gldialog", 0, 0, F.dialog[2], F.dialog[3]), F.dialog[0], F.dialog[1]);
      dialog.innerHTML += Array.from({ length: F.rows }, (_, r) => glTxt(1, r + 1, "")).join("");
    }
    if (lines[lines.length - 1]) newline();
    for (const part of text.split(/(\n| )/)) {
      if (part === "\n") { if (lines[lines.length - 1]) newline(); continue; }
      if (part === "") continue;
      const line = () => lines[lines.length - 1];
      if (part === " ") { if (!line()) continue; }                 // (a blank at a line's start: none, as the game)
      else if (line() && [...line()].length + [...part].length > F.cols) { newline(); }
      for (const ch of part) { lines[lines.length - 1] += ch; show(); await frames(F.speed); }
    }
  };
  // the hero of the save chosen (glFighter; Sylfried, 2026-11-29), else the game's start; his HP and MP full, his items as he
  // holds them, kept for this battle only
  const H = { level: 1, strength: 4, agility: 4, max_hp: 15, max_mp: 0, attack: 4, defense: 2, equipment: 0, herbs: 0, mods: 0, spells: 0,
              gold: 0, exp: 0, items: [], ...(fighter.hero || {}) };
  Object.assign(H, { hp: H.max_hp, mp: H.max_mp, asleep: false, stopped: false, name: heroName, items: [...H.items] });
  // (a rush: his HP, MP, herbs and items as the last battle left them, unless healed: at each battle, or at each step;
  // Sylfried, 2026-11-29: an option chosen before it, fewer points)
  const healed = rush && (rush.heal === "each" || (rush.heal === "five" && rush.done % GL_RUSH_STEP === 0));
  if (rush && rush.hero && !healed) Object.assign(H, rush.hero, { asleep: false, stopped: false, items: [...rush.hero.items] });
  const keep = () => { if (rush) rush.hero = { ...H, items: [...H.items] }; };
  const tell = (text, what, amount) => say(glFill(text, m, what, { hero: H.name, amount }));
  // the hero's window (PopupDat: his name, level, HP, MP, gold, experience; in a rush, its points so far instead of his gold
  // and experience: what its shares are taken from, Sylfried, 2026-11-29) and the command window, after the first messages
  const HERO_ROWS = rush ? [["lv", "level"], ["hp", "hp"], ["mp", "mp"], ["points", "points"]] : [["lv", "level"], ["hp", "hp"], ["mp", "mp"], ["gold", "gold"], ["exp", "exp"]];
  H.points = rush ? glRushPoints(rush.done, rush) : 0;
  let heroEl = null;
  const status = () => {
    const w = box.hero, el = heroEl || (heroEl = place(glWin("glfhero", 0, 0, w, 2 * HERO_ROWS.length + 2, [...H.name].slice(0, w - 4).join(""), 2), F.stats[0] - w, F.stats[1]));
    el.querySelectorAll(".nt:not(.nttl)").forEach((x) => x.remove());
    el.innerHTML += HERO_ROWS.map(([k, v], i) => glTxt(1, 2 + 2 * i, k === "points" ? glPointsName() : glStatLabel(k)) + glTxt(w - 1 - String(H[v]).length, 2 + 2 * i, String(H[v]))).join("");
  };
  // the windows to choose in: the commands, the spells, the items; the one open last answers the keys
  let menus = [];
  const menu = () => menus[menus.length - 1];
  const open = (el, choose) => {
    el.setAttribute("role", "menu");
    const mn = { el, items: [...el.querySelectorAll("button")], sel: 0, choose };
    menus.push(mn);
    mn.items.forEach((b, i) => {
      b.onclick = (ev) => { ev.stopPropagation(); if (menu() === mn) { mn.sel = i; pick(); } };
      b.onpointerenter = b.onfocus = () => { if (menu() === mn) { mn.sel = i; mark(); } };
    });
    mark(); mn.items[0].focus({ preventScroll: true });
  };
  const mark = () => menus.forEach((mn) => mn.items.forEach((b, i) => b.classList.toggle("on", i === mn.sel)));
  const shut = () => { menus.forEach((mn) => mn.el.remove()); menus = []; };
  const back = () => { const mn = menus.pop(); if (mn) mn.el.remove(); if (menu()) { mark(); menu().items[menu().sel].focus({ preventScroll: true }); } };
  const pick = () => { const mn = menu(); if (!mn) return; glSound(S.menu); mn.choose(mn.sel); };
  // a choice made: what it does, then whose turn it is ("enemy", "player", or nothing: the battle is over)
  const go = (f) => { shut(); f().then(flow).catch(() => {}); };
  const flow = async (next) => { while (next && alive()) next = next === "enemy" ? await enemyTurn() : await playerTurn(); };
  const cmds = [["fight", 0, 0], ["spell", 1, 0], ["run", 0, 1], ["item", 1, 1]];
  const command = () => {
    const el = glWin("glfcmd", 0, 0, F.command[2], F.command[3], T.command);
    el.innerHTML += cmds.map(([k, c, r]) => glOption(1 + 8 * c, 2 + 2 * r, T[k])).join("");
    place(el, F.command[0], F.command[1]);
    open(el, (i) => {
      const k = cmds[i][0];
      if (k === "spell") { if (known.length) spells(); else go(async () => { await tell(T.no_spell); return "player"; }); }
      else if (k === "item") { if (held().length) items(); else go(async () => { await tell(T.nothing); return "player"; }); }
      else if (k === "fight") go(fight);
      else go(rush ? quitRush : flee);                         // (a rush: RUN stops it, Sylfried, 2026-11-29)
    });
  };
  const known = T.spell_names.map((n, i) => i).filter((i) => H.spells & (1 << i));      // (SpellFlags, then ModsnSpells' 2 bits)
  const spells = () => {
    const el = glWin("glfspells", 0, 0, box.spells, 2 * known.length + 2, T.spells);
    el.innerHTML += known.map((i, r) => glOption(1, 2 + 2 * r, T.spell_names[i])).join("");
    place(el, F.spells[0], F.spells[1]);
    open(el, (r) => go(() => cast(known[r])));
  };
  const held = () => B.items.map((k, i) => [k, i]).filter(([k]) => (k === "herb" ? H.herbs > 0 : H.items.includes(B.bag[k])));
  const items = () => {
    const list = held(), el = glWin("glfitems", 0, 0, box.items, 2 * list.length + 2);
    el.innerHTML += list.map(([, i], r) => glOption(1, 1 + 2 * r, T.items[i][0], T.items[i][1] ? glTxt(3, 2 + 2 * r, T.items[i][1]) : "")).join("");
    place(el, F.items[0], F.items[1]);
    open(el, (r) => { const [k, i] = list[r]; go(() => use(k, T.items[i].filter(Boolean).join(" "))); });
  };
  // the game's rules (hub/gallery.py: its tables; the community disassembly's names): its random numbers, the damage
  // (PlyrCalcHitDmg, EnCalcHitDmg, NormalAttack), who acts first (CalcWhoIsNext), running away (TryRun, CheckEnRun)
  const R = m.resist || {}, roll = (n) => Math.floor(Math.random() * n), ai = m.ai || 0, base = m.stats.hp, boss2 = m.phase === 2;
  let enHp = boss2 ? base : base - (((base * roll(256)) >> 8) >> 2), enAsleep = false, enStopped = false, over = false;
  const fails = (resist) => roll(16) < (resist || 0);
  const normal = (a) => ((((roll(256) * (a + 1)) >> 8) + a) >> 2);
  const heroHit = () => { const a = H.attack - (m.stats.def >> 1); return a < 2 ? roll(2) : normal(a); };
  const enemyHit = () => {
    const att = m.stats.atk, a = att - (H.defense >> 1), half = (att >> 1) + 1;
    return a < half ? Math.floor((((roll(256) * half) >> 8) + 2) / 3) : normal(a);
  };
  const heroFirst = () => roll(256) * H.agility >= roll(64) * m.stats.def;
  const armour = () => H.equipment & B.armor.mask;
  const music = (id) => { if (typeof JB !== "undefined" && JB.playing && JB.cur && JB.cur.id === GL.music) jbPause(); return glSound(id); };
  const end = async () => { over = true; shut(); };
  const enemyRuns = async () => {                            // (CheckEnRun: the hero twice as strong, once in 4)
    if (H.strength >> 1 < m.stats.atk || roll(4)) return false;
    glSound(S.run); await tell(T.runs_away); await end();
    if (rush) await rushAfter();                             // (a rush: the battle passed)
    return true;
  };
  const shake = async () => {                                // (the hero hit: the screen shaken 2 pixels, 8 times)
    for (let i = 8; i > 0; i--) { screen.style.translate = i & 1 ? `0 ${2 * s}px` : `${2 * s}px 0`; await frames(2); screen.style.translate = ""; await frames(1); }
  };
  const heroHurt = async (dmg) => {                         // (PlayerHit)
    glSound(S.hurt);
    H.hp = Math.max(0, H.hp - dmg);
    await shake();
    await tell(T.hp_lost, "", dmg); status();
    if (H.hp) return "player";
    await music(B.musics.death); await tell(T.dead); await end();
    if (rush) await rushEnd("out");                          // (the hero dead: the rush over, half of what its last step secured)
    else await glDuelLost();                                 // (alone: 10 points lost, Sylfried, 2026-12-02)
    return null;
  };
  const enemyHurt = async (dmg) => {                        // (PlyrHitEn, UpdateEnHP)
    await hit();
    await tell(T.damage, "", dmg);
    enHp -= dmg;
    if (enHp > 0) return "enemy";
    return won();
  };
  const won = async () => {                                  // (EnemyDefeated: its message; no experience nor gold, Sylfried, 2026-11-29;
    enHp = 0; seen = false; draw();                          // a battle alone: no points either; a rush: its points told after, rushAfter)
    await music(B.musics.victory);
    await tell(T.won);
    await end();
    if (rush) await rushAfter();
    return null;
  };
  // the hero's turn (StartPlayerTurn): asleep, he wakes once in 2
  const playerTurn = async () => {
    if (H.asleep) {
      if (roll(2)) { H.asleep = false; await tell(T.wakes); }
      else { await tell(T.still_asleep); return "enemy"; }
    }
    await tell(T.what); command(); return null;
  };
  const fight = async () => {                                // (PlyrFight)
    glSound(S.attack);
    await tell(T.attacks);
    let dmg;
    if (m.n < F.bosses && roll(32) === 0) { glSound(S.excellent); await tell(T.excellent); dmg = H.attack - ((roll(256) * (H.attack >> 1)) >> 8); }
    else dmg = heroHit();
    if (!dmg) { glSound(S.missed); await tell(T.failed); return "enemy"; }
    if (!enAsleep && R.dodge && roll(64) < R.dodge) { glSound(S.missed); await tell(T.dodge); return "enemy"; }
    return enemyHurt(dmg);
  };
  const cast = async (i) => {                                // (SPL_*: HEAL, HURT, SLEEP, RADIANT, STOPSPELL, OUTSIDE, RETURN, REPEL, HEALMORE, HURTMORE)
    if ([3, 5, 6, 7].includes(i)) { await tell(T.not_here); return "player"; }
    if (H.mp < B.costs[i]) { await tell(T.low_mp); return "player"; }
    H.mp -= B.costs[i]; status();
    await tell(T.chant, T.spell_names[i]);
    const sound = glSound(S.spell);
    await flash(); await sound;
    if (!alive()) return null;
    if (H.stopped) { await tell(T.blocked); return "enemy"; }
    if (i === 0 || i === 8) { H.hp = Math.min(H.max_hp, H.hp + (i === 0 ? 10 + roll(8) : 85 + roll(16))); status(); return "enemy"; }
    if (i === 1 || i === 9) { if (fails(R.hurt)) { await tell(T.fails); return "enemy"; } return enemyHurt(i === 1 ? 5 + roll(8) : 58 + roll(8)); }
    if (i === 2) { if (fails(R.sleep)) { await tell(T.fails); return "enemy"; } await tell(T.asleep); enAsleep = true; await tell(T.asleep_still); return "player"; }
    if (fails(R.stopspell)) { await tell(T.fails); return "enemy"; }
    await tell(T.stopped); enStopped = true; return "enemy";
  };
  const use = async (k, name) => {                           // (ChkCmbtItemUsed)
    const worn = B.worn[k] && H.mods & B.worn[k];
    if (B.worn[k]) H.mods |= B.worn[k];
    if (k === "herb") { H.herbs--; await tell(T.herb); H.hp = Math.min(H.max_hp, H.hp + 23 + roll(8)); status(); }
    else if (k === "scale") { await tell(worn ? T.scale_again : T.scale); if (!worn) H.defense += 2; }
    else if (k === "ring") await tell(worn ? T.ring_again : T.ring);
    else if (k === "belt" || k === "necklace") { await tell(worn ? T.cursed_again : T.cursed, name); await tune(B.musics.cursed); }
    else if (k === "flute") {
      await tell(T.flute); await tune(B.musics.flute);
      if (m.n === B.golem) { await tell(T.golem); enAsleep = true; await tell(T.asleep_still); return "player"; }
      await tell(T.no_effect);
    } else if (k === "harp") { await tell(T.harp); await tune(B.musics.harp); await tell(T.happy); }
    return "enemy";
  };
  const flee = async () => {                                 // (PlyrRun, TryRun)
    glSound(S.run);
    await tell(T.flee);
    const r = m.n >= 0x23 ? roll(256) : m.n >= 0x1E ? roll(128) : m.n >= 0x14 ? roll(64) + roll(32) : roll(64);
    if (!enAsleep && roll(256) * H.agility < r * m.stats.def) { await tell(T.run_blocked); return "enemy"; }
    await frames(40);
    glClose();
    return null;
  };
  // --- a rush (Sylfried, 2026-11-29): its questions in the game's windows, a YES / NO window as the game's: RUN asks
  // whether to give it up (half of what its last step secured); every 5 battles, a step: whether to go on (stopped: all of
  // it); between two steps, the next battle; its end, what it gives ---
  const hub = (text, v) => text.replace(/\{(\w+)\}/g, (all, k) => (k in v ? v[k] : all));
  const ask = () => new Promise((ok) => {
    const el = glWin("glfyesno", 0, 0, Math.max(...[T.yes, T.no].map((x) => [...x].length)) + 3, 5);
    el.innerHTML += glOption(1, 1, T.yes) + glOption(1, 3, T.no);
    place(el, F.command[0], F.command[1]);
    open(el, (i) => { shut(); ok(i === 0); });
  });
  const rushEnd = async (outcome) => {
    const gained = await glRushEnd(outcome);
    await say(rush.cheated ? T.cheated.replace("{points}", glPointsName()) : hub(T.rush_result, { kept: gained, p: glPointsName() }));
  };
  const quitRush = async () => {
    await say(hub(T.rush_stop, { kept: glRushKept(rush.done, "out", rush), p: glPointsName() }));
    if (await ask()) { await end(); await rushEnd("out"); return null; }
    return "player";
  };
  const rushAfter = async () => {
    keep();
    const before = glRushPoints(rush.done, rush);
    glRushDone();
    const gain = glRushPoints(rush.done, rush) - before;
    H.points = before + gain; status();
    if (T.points && !rush.cheated) await say(T.points.replace("{n}", gain).replace("{points}", glPointsName()));
    if (rush.done >= rush.total) return rushEnd("end");
    const step = rush.done % GL_RUSH_STEP === 0, price = glRushHeal(rush.done);
    if (step) {
      await say(hub(T.rush_step, { kept: glRushPoints(rush.done, rush), p: glPointsName() }));
      if (!(await ask())) return rushEnd("stop");
    }
    if (rush.heal === "choice" && (H.hp < H.max_hp || H.mp < H.max_mp) && GL.bonus.left >= price) {
      await say(hub(T.rush_heal, { n: price, p: glPointsName() }));
      if (await ask()) {
        const [platform, game] = GL.key.split("/");
        try { GL.bonus = await api("rush_heal", { platform, game, lang: LANG, done: rush.done }); H.hp = H.max_hp; H.mp = H.max_mp; keep(); status(); glPoints(); glSound(S.spell); await frames(30); }
        catch (e) { toast(e.message, true); }
      }
    } else if (!step) await frames(90);
    glRushNext(true);
  };
  // the enemy's turn (StartEnemyTurn): asleep, it wakes once in 3; it may run away; then a spell of its upper kind
  // (SLEEP, STOPSPELL, HEAL or HEALMORE when its HP are a quarter or less), else of its lower kind (HURT, HURTMORE, fire,
  // the true form's fire), else it attacks (EnSpell: the kinds and their odds)
  const enemyChants = async (spell) => {
    await tell(T.en_chants); await tell(T.en_spell, T.spell_names[spell]);
    const sound = glSound(S.spell);
    await flash(); await sound;
    if (enStopped) { await tell(T.blocked); return false; }
    return true;
  };
  const lessened = (dmg, magicToo) => (armour() === B.armor.erdrick || (magicToo && armour() === B.armor.magic) ? Math.floor(dmg / 3) * 2 : dmg);
  const enemyTurn = async () => {
    if (enAsleep) {
      let r;
      do r = roll(4); while (!r);
      if (r !== 1) { await tell(T.asleep_still); return "player"; }
      enAsleep = false; await tell(T.woke);
    }
    if (await enemyRuns()) return null;
    if ((roll(256) & 0x30) < (ai & 0x30)) {
      const kind = ai & 0xC0, low = enHp <= base >> 2;
      if (kind === 0x00 && !H.asleep) {
        if (!(await enemyChants(2))) return "player";
        H.asleep = true; await tell(T.sleep); await tell(T.still_asleep); return "enemy";
      }
      if (kind === 0x40 && !H.stopped) {
        if (!(await enemyChants(4))) return "player";
        if (armour() !== B.armor.erdrick && roll(2)) { H.stopped = true; await tell(T.hero_blocked); } else await tell(T.fails);
        return "player";
      }
      if ((kind === 0x80 || kind === 0xC0) && low) {
        if (!(await enemyChants(kind === 0x80 ? 0 : 8))) return "player";
        enHp = Math.min(base, enHp + (kind === 0x80 ? 20 + roll(8) : 85 + roll(16)));
        await tell(T.recovered); return "player";
      }
    }
    if ((roll(256) & 0x03) < (ai & 0x03)) {
      const kind = ai & 0x0C;
      if (kind === 0x00 || kind === 0x04) {
        if (!(await enemyChants(kind ? 9 : 1))) return "player";
        return heroHurt(lessened(kind ? 30 + roll(16) : 3 + roll(8), true));
      }
      glSound(S.fire); await tell(T.fire);
      return heroHurt(lessened(kind === 0x08 ? 16 + roll(8) : 65 + roll(8), false));
    }
    glSound(S.prepare);
    await tell(T.en_attacks);
    const dmg = enemyHit();
    if (!dmg) { glSound(S.missed2); await tell(T.en_missed); return "player"; }
    return heroHurt(dmg);
  };
  const done = () => over && !menu() && (!rush || rush.ended);       // (over, nothing asked: a key or a click closes it)
  screen.onclick = () => { if (done()) glClose(); };
  const key = (ev) => {
    if (done() && (ev.key === " " || ev.key === "Enter")) { glClose(); return true; }
    if (ev.key === "Escape") {
      if (menus.length > 1) back();
      else if (!rush || rush.ended) glClose();
      else if (menu() && menu().el.classList.contains("glfcmd")) go(quitRush);       // (a rush: Escape as RUN)
      return true;
    }
    const mn = menu();
    if (!mn) return ev.key.startsWith("Arrow") || ev.key === " " || ev.key === "Enter";
    const at = mn.items.map((b) => [+b.style.getPropertyValue("--c"), +b.style.getPropertyValue("--r")]), [c, r] = at[mn.sel];
    const dirs = { ArrowUp: [0, -1], ArrowDown: [0, 1], ArrowLeft: [-1, 0], ArrowRight: [1, 0] };
    if (dirs[ev.key]) {
      const [dx, dy] = dirs[ev.key], next = at.findIndex(([x, y]) => (dx ? Math.sign(x - c) === dx && y === r : Math.sign(y - r) === dy && x === c));
      if (next >= 0) { mn.sel = next; mark(); mn.items[next].focus({ preventScroll: true }); }
      return true;
    }
    if ((ev.key === " " || ev.key === "Enter") && !ev.repeat) { pick(); return true; }
    return false;
  };
  GL.room = { m, room, shade, run, main: { orient: m.front }, scale: s, zoom: 1, pan: [0, 0], set: () => {}, key, closed: (now) => { glMusic(null); if (!rush && !now) glView(m); },     // (a battle alone: its enemy's sheet again)
              rush, over: () => over, quit: () => { if (!menu() || !menu().el.classList.contains("glfcmd")) return false; go(quitRush); return true; } };
  glFightMusic(m.phase === 2 ? B.boss : B.music);
  draw();
  (async () => {                                             // (InitFight: it appears; who acts first)
    await appear();
    await frames(8);
    await tell(boss2 ? T.reveal : T.near);
    status();
    if (await enemyRuns()) return;
    if (heroFirst()) return flow("player");
    await tell(T.first);
    return flow("enemy");
  })().catch(() => {});
  moved();
}
// --- the rush (Sylfried, 2026-11-29, his rules of the evening): the Monster Rush (every monster met or bought, once), the
// Boss Rush (the game's fixed fights: hub/gallery.py DW_BOSSES), the Full Rush (both); in the list's order or shuffled at its
// start; normal (each once) or endless (shuffled, again and again; free, open once the game is finished). As "Who wants to
// be a millionaire": the battle at position k gives 5 x k points; every 5 battles a step secures them and asks whether to go
// on (stopped there: all of them); at its end, all of them; between two steps no stop; the hero dead or the rush given up
// (RUN): half of what the last step secured. The hero healed at each battle (half the points), at each step (three
// quarters), never, or as the player chooses (2026-12-08: asked between two battles, 5 points at first, 5 more every 5
// battles): all of them. Its entry (his prices, the same evening): a point a monster, 5 a boss among those it
// fights; in a shuffled order, its entry and its points half as much again. An enemy that runs away: the battle passed. hub/bonus.py (rush_points,
// rush_kept) counts the same. ---
const GL_RUSH_KINDS = ["monsters", "bosses", "full"], GL_RUSH_LENGTHS = ["normal", "endless"], GL_RUSH_HEALS = ["none", "five", "each", "choice"];
const GL_RUSH_STEP = 5, GL_RUSH_GAIN = 5, GL_RUSH_PCT = { none: 100, five: 75, each: 50, choice: 100 };
const glRushHeal = (done) => 5 * (1 + Math.floor(done / GL_RUSH_STEP));     // (hub/bonus.py rush_heal)
const GL_RUSH_FEE = { monster: 1, boss: 5, random: 1.5 };
// (R: the rush or its settings: its healing, its order; shuffled: x1.5, his rule)
const glRushPoints = (done, R) => Math.floor(Math.floor(GL_RUSH_GAIN * done * (done + 1) / 2) * GL_RUSH_PCT[R.heal] * (R.order === "random" ? GL_RUSH_FEE.random * 100 : 100) / 10000);
const glRushKept = (done, outcome, R) => (outcome === "out" ? Math.floor(glRushPoints(Math.floor(done / GL_RUSH_STEP) * GL_RUSH_STEP, R) / 2) : glRushPoints(done, R));
function glRushPool(kind) {
  const boss = new Set(GL.data.battle.bosses || []);
  return GL.data.models.filter((m) => m.kind === "monsters" && glMet(m) && (kind === "full" || (kind === "bosses") === boss.has(m.n)));
}
// the endless one: open once the game is finished (or the tab unlocked whatever was played)
const glRushEndless = () => !GL.bonus || GL.bonus.finished || unlocked(GL.key, "monsters");
// the most it can give (every battle won; endless: none to tell) and its entry (none for a hero who cheated, nor endless)
function glRushPlan(c) {
  const pool = glRushPool(c.kind), most = c.length === "normal" ? glRushPoints(pool.length, c) : 0;
  const cheated = glFighter().cheated, boss = new Set(GL.data.battle.bosses || []);
  const base = pool.reduce((a, m) => a + (boss.has(m.n) ? GL_RUSH_FEE.boss : GL_RUSH_FEE.monster), 0);
  return { pool, most, fee: cheated || c.length !== "normal" ? 0 : Math.round(base * (c.order === "random" ? GL_RUSH_FEE.random : 1)) };
}
function glRushSetup() {
  let o = {};
  try { o = JSON.parse(store("hub.gallery.rush") || "{}") || {}; } catch (e) { o = {}; }
  const c = { kind: GL_RUSH_KINDS.includes(o.kind) ? o.kind : o.kind === "mixed" ? "full" : "monsters", order: o.order === "random" ? "random" : "list",
              length: GL_RUSH_LENGTHS.includes(o.length) ? o.length : "normal", heal: GL_RUSH_HEALS.includes(o.heal) ? o.heal : "none", group: o.group === "one" ? "one" : "normal" };
  const opt = (group, v, label, on, off) => `<button type="button" role="radio" class="opt" aria-checked="${on}" data-g="${group}" data-v="${v}"${off ? " disabled" : ""}>${esc(label)}</button>`;
  const box = modal(`<h2 class="t h2">${esc(t("gl.rush"))}</h2><p class="muted small">${esc(t("gl.rush.desc"))}</p><div class="rushset"></div>
    <p class="muted small">${esc(t("gl.rush.rules", { p: glPointsName() }))}</p><p class="rushcost"></p>`, "rush");
  box.querySelector(".acts").insertAdjacentHTML("afterbegin", `<button type="button" class="btn btn-a" id="rush-go" data-first></button>`);
  const set = box.querySelector(".rushset"), goBtn = box.querySelector("#rush-go"), cost = box.querySelector(".rushcost"), p = glPointsName();
  const draw = () => {
    if (c.length === "endless" && !glRushEndless()) c.length = "normal";
    if (c.length === "endless") c.order = "random";                  // (endless: shuffled, his rule)
    const n = (k) => glRushPool(k).length;
    const list = glFighters(), now = glFighterOf();
    set.innerHTML = (list.length ? `<span class="strong">${esc(t("gl.fight.hero"))}</span><select class="sel" id="rush-who" aria-label="${esc(t("gl.fight.hero"))}">${list.map((a) => `<option value="${esc(a.id)}"${a === now.adventure ? " selected" : ""}>${esc(glLogName(a))}</option>`).join("")}</select>` : "") +
      `<span class="strong">${esc(t("gl.rush.kind"))}</span><div class="opts" role="radiogroup">${GL_RUSH_KINDS.map((k) => opt("kind", k, `${t("gl.rush.kind." + k)} (${n(k)})`, c.kind === k, !n(k))).join("")}</div>
      ${GL.data.battle.scenes ? `<span class="strong">${esc(t("gl.rush.group"))}</span><div class="opts" role="radiogroup">${["one", "normal"].map((k) => opt("group", k, t("gl.rush.group." + k), c.group === k)).join("")}</div>` : ""}
      <span class="strong">${esc(t("gl.rush.order"))}</span><div class="opts" role="radiogroup">${opt("order", "list", t("gl.rush.order.list"), c.order === "list", c.length === "endless")}${opt("order", "random", t("gl.rush.order.random"), c.order === "random")}</div>
      <span class="strong">${esc(t("gl.rush.length"))}</span><div class="opts" role="radiogroup">${opt("length", "normal", t("gl.rush.length.normal"), c.length === "normal")}${
        glRushEndless() ? opt("length", "endless", t("gl.rush.length.endless"), c.length === "endless") : opt("length", "endless", t("gl.rush.length.endless.locked"), false, true)}</div>
      <span class="strong">${esc(t("gl.rush.heal"))}</span><div class="opts" role="radiogroup">${GL_RUSH_HEALS.map((k) => opt("heal", k, t("gl.rush.heal." + k, { share: GL_RUSH_PCT[k] }), c.heal === k)).join("")}</div>`;
    set.querySelectorAll(".opt").forEach((b) => (b.onclick = () => { c[b.dataset.g] = b.dataset.v; draw(); }));
    if ($("rush-who")) $("rush-who").onchange = (ev) => { store("hub.gallery.fighter", ev.target.value); draw(); };
    const plan = glRushPlan(c), short = plan.fee - GL.bonus.left;
    cost.hidden = c.length === "endless";                            // (endless: free, no price)
    cost.textContent = t(plan.fee ? "gl.rush.cost" : "gl.rush.cost.free", { fee: plan.fee, most: plan.most, p });
    goBtn.textContent = plan.fee ? t("gl.rush.start", { fee: plan.fee, p }) : t("gl.rush.start.free");
    goBtn.disabled = !plan.pool.length || short > 0;
    goBtn.title = !plan.pool.length ? t("gl.rush.none") : short > 0 ? t("bonus.short", { n: short, p, name: t("gl.rush") }) : "";
  };
  draw();
  goBtn.onclick = async () => {
    const plan = glRushPlan(c), [platform, game] = GL.key.split("/");
    store("hub.gallery.rush", JSON.stringify(c)); box.remove();
    if (plan.fee) { try { GL.bonus = await api("rush_start", { platform, game, lang: LANG, fee: plan.fee }); glPoints(); } catch (e) { toast(e.message, true); return; } }
    glRushStart(c);
  };
}
function glRushStart(c) {
  const pool = glRushPool(c.kind);
  if (!pool.length) { toast(t("gl.rush.none"), true); return; }
  if (GL.data.battle.scenes) {                               // (DQ IV: its port fights them, in the order drawn here)
    // (the enemies (Sylfried, 2026-12-09): "1 enemy" alone, bosses too; "Normal" a group of the game's with it, a boss's own fight)
    glPortBattles(c.order === "random" ? glShuffle([...pool]) : [...pool], { heal: c.heal, random: c.order === "random", endless: c.length === "endless", points: GL.bonus.left, groups: c.group !== "one" });
    return;
  }
  const fighter = glFighter();                               // (the hero of the save chosen, for the whole rush)
  GL.rush = { ...c, pool, queue: [], total: c.length === "endless" ? Infinity : pool.length, done: 0, state: "fight", ended: false, gained: 0, hero: null,
              fighter, cheated: fighter.cheated };
  glRushNext(false);
}
// DQ IV's battles (Sylfried, 2026-12-02: as Dragon Warrior's; 2026-12-09: in the hub's page): its port fights them from the
// adventure log chosen, a monster alone on its scenery or a boss's own fight, one after the other (bestiary4.js b4Battle);
// its points (a rush's) and its losses (a battle alone's) noted by it, the hub follows them (glFollow)
async function glPortBattles(ms, opts) {
  const pick = glFighterOf(), info = LIB.info[GL.key];
  if (!pick) { toast(t("gl.fight.hero.none4"), true); return false; }
  const code = info ? gameLanguage(GL.key, info.languages.map((l) => l.code)) : "en-us", { scenery, ...more } = opts;
  const plan = { fights: ms.map((m) => ({ monster: m.n, row: m.row, scenery: m.battle, chosen: scenery || null })), heal: "none", random: false, endless: false, duel: false, ...more };
  return b4Battle(ms[0], plan, { game: GL.key, code, slot: pick.adventure.log, saves: pick.adventure.mode });
}
function glRushNext(again) {
  const R = GL.rush;
  if (!R.queue.length) R.queue = R.order === "random" ? glShuffle([...R.pool]) : [...R.pool];
  R.state = "fight";
  glFight(R.queue.shift(), again ? null : $("gl-grid"), again ? 1 : 0, R);
}
const glShuffle = (a) => { for (let i = a.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [a[i], a[j]] = [a[j], a[i]]; } return a; };
// a battle of the rush passed (won, or the enemy ran away)
function glRushDone() {
  const R = GL.rush;
  if (!R || R.ended || R.state !== "fight") return;
  R.done++; R.state = "between";
}
// the hero dead in a battle alone (Sylfried, 2026-12-02): 10 points lost, at most those left (hub/bonus.py duel_lost)
async function glDuelLost() {
  if (!GL.bonus) return;
  const [platform, game] = GL.key.split("/");
  try { const r = await api("duel_lost", { platform, game, lang: LANG }); GL.bonus = r; glPoints(); if (r.lost) toast(t("gl.duel.lost", { n: r.lost, p: glPointsName() })); }
  catch (e) { toast(e.message, true); }
}
// the rush's room closed before its end (a click outside it while nothing can be asked, another page): given up
function glRushStop() { glRushEnd("out", true); }
async function glRushEnd(outcome, closing) {
  const R = GL.rush;
  if (!R || R.ended) return 0;
  R.ended = true; R.state = "over";
  const [platform, game] = GL.key.split("/");
  try { const r = await api("rush_end", { platform, game, lang: LANG, done: R.done, outcome, heal: R.heal, random: R.order === "random", adventure: R.fighter.id }); R.gained = r.gained; GL.bonus = r; glPoints(); }
  catch (e) { toast(e.message, true); }
  if (closing && R.done) toast(R.cheated ? t("gl.rush.cheated", { p: glPointsName() }) : t("gl.rush.result", { points: R.gained, p: glPointsName() }));
  return R.gained;
}
// --- the quizzes (Sylfried, 2026-11-29): a set of 5 or 10 questions costs as many points; each right answer 3, all of them
// right 20 % more (hub/bonus.py quiz_*). Silhouettes: a monster met (or bought) drawn black on its battle's background, its
// name among 3 (a monster of the same shape, its palette another, right too). Blind test: a music, jingle or sound effect
// heard (or bought) played, its name among 3; an item's music (the fairy flute's, the silver harp's, the curse's: the cursed
// belt's and the death necklace's), sometimes the item among 3 (the game's spells all sound the same: no spell asked). Only
// what was discovered is asked or offered. ---
// The tab bought first (50 points: its first module, the silhouettes; each other module 20, Sylfried, 2026-12-01), then each
// quiz open with enough discovered: monsters, sounds (the jukebox's musics, jingles and sound effects; 2026-11-29), and
// questions in words (2026-12-01): the monsters (what they cast, which one has the most HP, attack, gold, experience), the
// shops' items (their price, where they are sold: the towns explored).
// A set (his rules of the evening): 5, 10, 15... questions, at most as many as what was discovered, a point a question; each
// right answer 5 points, more with more answers to choose from (3: as they are, 6: x1.25, 9: x1.5), all of them right x1.5;
// timed (5 to 30 seconds a question; 2026-12-01): x1.25 to x2.5 (hub/bonus.py quiz_points: the same)
const GL_QUIZ_TYPES = ["silhouette", "sound", "monsters", "items"], GL_QUIZ_STEP = 5, GL_QUIZ_GAIN = 5, GL_QUIZ_PERFECT = 150;
const GL_QUIZ_MIN = { silhouette: 15, sound: 15, monsters: 15, items: 10 }, GL_QUIZ_TIMER = [5, 30];
const GL_QUIZ_CHOICES = { 3: 100, 6: 125, 9: 150 };
const glQuizTimed = (timer) => (timer ? 125 + 5 * (GL_QUIZ_TIMER[1] - timer) : 100);
const glQuizPoints = (n, good, choices, timer) => { const p = Math.floor(GL_QUIZ_GAIN * good * GL_QUIZ_CHOICES[choices] * glQuizTimed(timer) / 100); return Math.floor((good === n ? Math.floor(p * GL_QUIZ_PERFECT / 100) : p) / 100); };
const glQuizOwned = (type) => glOwned("quiz") && (type === GL_QUIZ_TYPES[0] || glOwned("quiz." + type));
// what a monster casts (EnSpell, as glFight plays it: its spells' kind in bits 6-7, breath or attack spells in bits 2-3), the
// hero's spell of the same name (the game's spell_names), the fire breath apart
const GL_ABILITIES = [["sleep", 0x30, 0xC0, 0x00, 2], ["stopspell", 0x30, 0xC0, 0x40, 4], ["heal", 0x30, 0xC0, 0x80, 0], ["healmore", 0x30, 0xC0, 0xC0, 8],
  ["hurt", 0x03, 0x0C, 0x00, 1], ["hurtmore", 0x03, 0x0C, 0x04, 9], ["fire", 0x03, 0x08, 0x08, -1]];
const glAbilities = (m) => GL_ABILITIES.filter(([, on, mask, v]) => (m.ai & on) && (m.ai & mask) === v);
// the shops' items of the towns explored (or all: the tab unlocked), each with its price and the towns that sell it
function glQuizShops(all) {
  const M = GL.data.maps, out = new Map();
  if (GL.data.shops) for (const o of GL.data.shops) out.set(o.name, { name: o.name, price: o.price, towns: new Set((GL.data.maps4 ? o.sold : []).filter((id) => m4Group(id) && (all || glPlaceSeen(id))).map(m4Place)) });     // (DQ IV's)
  if (!M) return out;
  for (const m of M.groups.flatMap((g) => g.maps)) {
    if (!all && !(GL.seen && GL.seen.maps.includes(m.number))) continue;
    for (const n of m.npcs || []) {
      const v = n.service;
      if (!v || !["weapons", "tools", "fairy"].includes(v.kind)) continue;          // (the keys: each town its price)
      for (const x of v.items || []) {
        const o = out.get(x.name) || { name: x.name, price: x.price, towns: new Set() };
        o.towns.add(glMapName(m)); out.set(x.name, o);
      }
    }
  }
  return out;
}
const glTimes = (pct) => (pct / 100).toLocaleString(LANG);             // (x1.25: as the language writes it)
const glPick = (a, n) => glShuffle([...a]).slice(0, n);
function glShape(m) {                                       // (its first frame's shape: what is drawn, whatever its colours)
  if (m.shape != null) return "a" + m.shape;                // (DQ IV: its animation's pieces)
  if (!m._shape) {
    const f = m.frames[0], pal = m.palettes[f.pal], raw = atob(f.px);
    let k = f.w + "x" + f.h + ":";
    for (let i = 0; i < raw.length; i++) k += pal[raw.charCodeAt(i)] ? "1" : "0";
    m._shape = k;
  }
  return m._shape;
}
const glHeard = (x) => !GL.seen || unlocked(GL.key, "jukebox") || (x.id.startsWith("BGM") ? GL.seen.musics.includes(x.n) : GL.seen.sounds.includes(x.n + seenSoundBase(GL.seen))) || glOwned(jbBonus(x));
function glQuizPool(type) {                                 // (each with its name, one of each name; the tab unlocked: all of them)
  const names = new Set(), out = [], all = unlocked(GL.key, "quiz");
  const add = (x, name) => { if (name && !names.has(name)) { names.add(name); out.push({ x, name }); } };
  if (type === "silhouette" || type === "monsters") { if (GL.data.battle) GL.data.models.filter((m) => m.kind === "monsters" && (all || glMet(m))).forEach((m) => add(m, glName(m))); }
  else if (type === "items") glQuizShops(all).forEach((o) => add(o, o.name));
  else if (GL.tracks && GL.tracks.key === GL.key) GL.tracks.list.filter((x) => all || glHeard(x)).forEach((x) => add(x, jbName(x, GL.key)));
  return out;
}
// an item's music: the items that play it (their names: the battle's inventory)
function glQuizItems() {
  const B = GL.data.battle;
  if (!B || !B.musics) return { of: {}, names: [] };
  const name = (k) => B.texts.items[B.items.indexOf(k)].filter(Boolean).join(" ");
  const of = { [B.musics.flute]: ["flute"], [B.musics.harp]: ["harp"], [B.musics.cursed]: ["belt", "necklace"] };
  for (const id in of) of[id] = of[id].map(name);
  return { of, names: [...new Set(B.items.map(name))] };
}
// a question in words on the monsters: what one casts (the others offered do not), else which has the most of a stat (one only)
function glQuizMonster(q, pool, wrong) {
  const B = GL.data.battle, have = glAbilities(q.x);
  if (have.length && Math.random() < 0.6) {
    const a = glPick(have, 1)[0], without = pool.filter((o) => !glAbilities(o.x).includes(a));
    if (without.length >= wrong) {
      const prompt = a[4] < 0 ? ["gl.quiz.fire", {}] : ["gl.quiz.ability", { spell: B.texts.spell_names[a[4]] }];
      return { type: "monsters", x: q.x, name: q.name, prompt, options: glShuffle([q, ...glPick(without, wrong)].map((o) => o.name)), right: [q.name] };
    }
  }
  for (let tries = 0; tries < 20; tries++) {
    const stat = glPick(["hp", "atk", "gold", "exp"], 1)[0], picked = [q, ...glPick(pool.filter((o) => o !== q), wrong)];
    const top = Math.max(...picked.map((o) => o.x.stats[stat])), best = picked.filter((o) => o.x.stats[stat] === top);
    if (best.length === 1) return { type: "monsters", x: q.x, name: best[0].name, prompt: ["gl.quiz.most." + stat, {}], options: glShuffle(picked.map((o) => o.name)), right: [best[0].name] };
  }
  return null;
}
// a question in words on the shops: where an item is sold (towns explored that do not, offered), else its price
function glQuizShop(q, pool, wrong) {
  const G = GL.data.maps ? GL.data.maps.gold : t("gl.stat.gold"), towns = [...new Set(pool.flatMap((o) => [...o.x.towns]))], not = towns.filter((x) => !q.x.towns.has(x));
  if (q.x.towns.size && not.length >= wrong && Math.random() < 0.5) {
    const right = glPick([...q.x.towns], 1)[0];
    return { type: "items", name: q.name, prompt: ["gl.quiz.where", { item: q.name }], options: glShuffle([right, ...glPick(not, wrong)]), right: [...q.x.towns] };
  }
  const prices = [...new Set([...glQuizShops(true).values()].map((o) => o.price))].filter((v) => v !== q.x.price);
  if (prices.length < wrong) return null;
  const cost = (v) => `${v} ${G}`;
  return { type: "items", name: q.name, prompt: ["gl.quiz.price", { item: q.name }], options: glShuffle([q.x.price, ...glPick(prices, wrong)].map(cost)), right: [cost(q.x.price)] };
}
function glQuizSet(type, n, choices) {
  const pool = glQuizPool(type), items = glQuizItems(), qs = [], wrong = choices - 1;
  let bag = [];
  for (let i = 0, tries = 0; i < n && tries < 20 * n; tries++) {
    if (!bag.length) bag = glShuffle([...pool]);
    const q = bag.shift(), others = pool.filter((o) => o.name !== q.name);
    if (type === "monsters" || type === "items") {
      const one = type === "monsters" ? glQuizMonster(q, pool, wrong) : glQuizShop(q, pool, wrong);
      if (one) { qs.push(one); i++; }
      continue;
    }
    i++;
    const own = type === "sound" && items.of[q.x.id];
    if (own && items.names.filter((nm) => !own.includes(nm)).length >= wrong && Math.random() < 0.5) {
      const right = glPick(own, 1)[0];
      qs.push({ type, x: q.x, name: q.name, prompt: ["gl.quiz.item", {}], options: glShuffle([right, ...glPick(items.names.filter((nm) => !own.includes(nm)), wrong)]), right: own });
      continue;
    }
    const same = others.filter((o) => type !== "sound" || o.x.kind === q.x.kind), from = same.length >= wrong ? same : others;
    const picked = [q, ...glPick(from, wrong)];
    const right = type === "silhouette" ? picked.filter((o) => glShape(o.x) === glShape(q.x)).map((o) => o.name) : [q.name];
    qs.push({ type, x: q.x, name: q.name, prompt: [type === "silhouette" ? "gl.quiz.who" : "gl.quiz.what", {}], options: glShuffle(picked.map((o) => o.name)), right });
  }
  return qs;
}
function glQuizStop() { if (GL.quizAudio) { GL.quizAudio.pause(); GL.quizAudio = null; } }
// the sound asked, in the jukebox's player (Sylfried, 2026-11-29): play or pause, where it is, the volume (the jukebox's);
// never its name
function glQuizPlayer(stage, x) {
  stage.innerHTML = `<div class="jplayer glqplayer"><div class="jctl"><button type="button" class="btn btn-a icon jplay" id="jq-play"></button></div>
    <div class="jnow"><div class="jseekrow"><span class="jtime muted small" id="jq-at">0:00</span><div class="jseekbox"><input type="range" class="jseek" id="jq-seek" min="0" max="1000" value="0" aria-label="${esc(t("jb.progress"))}"></div><span class="jtime muted small" id="jq-len">0:00</span></div></div>
    <div class="jvol"><button type="button" class="btn icon ghost" id="jq-mute"></button><input type="range" id="jq-vol" min="0" max="100" aria-label="${esc(t("video.volume"))}" title="${esc(t("video.volume"))}"></div></div>`;
  const same = GL.quizAudio && GL.quizAudio.dataset.id === x.id, a = same ? GL.quizAudio : new Audio(GL.sfxUrl[GL.key + "|" + x.id] || `/sound/${GL.key}/${x.id}`);
  const play = $("jq-play"), seek = $("jq-seek"), at = $("jq-at"), len = $("jq-len"), mute = $("jq-mute"), vol = $("jq-vol");
  const show = () => {
    play.innerHTML = a.paused ? JB_ICON.play : JB_ICON.pause; play.title = t(a.paused ? "video.play" : "video.pause"); play.setAttribute("aria-label", play.title);
    mute.innerHTML = JB.muted ? JB_ICON.off : JB_ICON.on; mute.title = t(JB.muted ? "video.sound.on" : "video.sound.off");
    vol.value = Math.round((JB.muted ? 0 : JB.vol) * 100);
    a.volume = JB.muted ? 0 : Math.min(1, JB.vol);
  };
  const time = () => { at.textContent = clock(a.currentTime); len.textContent = clock(a.duration); if (a.duration && !seek.matches(":active")) seek.value = Math.round(a.currentTime / a.duration * 1000); };
  a.onplay = a.onpause = a.onended = show; a.ontimeupdate = a.onloadedmetadata = time;
  play.onclick = () => { if (a.paused) { if (JB.playing) jbPause(); a.play().catch(() => {}); } else a.pause(); };
  seek.oninput = () => { if (a.duration) a.currentTime = seek.value / 1000 * a.duration; };
  mute.onclick = () => { JB.muted = !JB.muted; jbAudio(); show(); };
  vol.oninput = () => { JB.vol = vol.value / 100; JB.muted = false; jbAudio(); show(); };
  if (!same) {
    glQuizStop();
    a.dataset.id = x.id; GL.quizAudio = a;
    if (JB.playing) jbPause();
    a.play().catch(() => {});
  }
  show(); time();
}
function glQuiz(fresh) {
  const box = $("gl-grid");
  box.onwheel = box.onpointerdown = box.onpointermove = box.onpointerup = box.onpointercancel = box.ondblclick = null;
  box.style.backgroundImage = "";
  const Q = GL.quiz && GL.quiz.key === GL.key ? GL.quiz : null;
  if (Q && !Q.over) glQuizAsk(box, Q); else glQuizHome(box, Q);
  if (fresh) { box.scrollTop = 0; animateIn(box, 0); }
}
function glQuizHome(box, last) {
  const p = glPointsName();
  let o = {};
  try { o = JSON.parse(store("hub.gallery.quiz") || "{}") || {}; } catch (e) { o = {}; }
  const most = (type) => Math.floor(glQuizPool(type).length / GL_QUIZ_STEP) * GL_QUIZ_STEP;
  const pick = (type) => {
    const c = o[type] && typeof o[type] === "object" ? o[type] : {}, timer = Math.round(+c.timer || 0);
    return { n: Math.max(GL_QUIZ_STEP, Math.min(most(type), Math.round((+c.n || GL_QUIZ_STEP) / GL_QUIZ_STEP) * GL_QUIZ_STEP)),
             choices: GL_QUIZ_CHOICES[c.choices] ? +c.choices : 3, timer: timer >= GL_QUIZ_TIMER[0] && timer <= GL_QUIZ_TIMER[1] ? timer : 0,
             seconds: Math.max(GL_QUIZ_TIMER[0], Math.min(GL_QUIZ_TIMER[1], Math.round(+c.seconds || +c.timer || 15))) };
  };
  const card = (type) => {
    const head = `<h3>${esc(t("gl.quiz." + type))}</h3><p class="muted small">${esc(t("gl.quiz." + type + ".desc"))}</p>`, b = "quiz." + type;
    if (!glQuizOwned(type)) {                                 // (a module to buy: Sylfried, 2026-12-01)
      const price = GL.bonus.prices[b];
      return `<section class="panel glqcard locked">${head}<button type="button" class="btn btn-a glbuy" data-b="${esc(b)}">${glIcon(GL_LOCK_ICON, 16)}${esc(glBuyLabel(b))}</button></section>`;
    }
    const min = GL_QUIZ_MIN[type], have = glQuizPool(type).length, ok = have >= min, { n, choices, timer, seconds } = pick(type), short = PRD ? 0 : n - GL.bonus.left;
    const none = t("gl.quiz.none." + type, { n: min, have });
    const top = glQuizPoints(n, n, choices, timer);           // (all of them right: as hub/bonus.py counts it)
    return `<section class="panel glqcard">${head}
      ${ok ? `<div class="glqset"><span class="strong">${esc(t("gl.quiz.questions"))}</span><span class="glqn"><button type="button" class="btn icon small" data-t="${type}" data-n="-${GL_QUIZ_STEP}" aria-label="−${GL_QUIZ_STEP}"${n <= GL_QUIZ_STEP ? " disabled" : ""}>−</button><b>${n}</b><button type="button" class="btn icon small" data-t="${type}" data-n="${GL_QUIZ_STEP}" aria-label="+${GL_QUIZ_STEP}"${n >= most(type) ? " disabled" : ""}>+</button></span>
      <span class="strong">${esc(t("gl.quiz.choices"))}</span><div class="opts" role="radiogroup">${Object.keys(GL_QUIZ_CHOICES).map((k) =>
        `<button type="button" role="radio" class="opt" aria-checked="${+k === choices}" data-t="${type}" data-c="${k}">${k}</button>`).join("")}</div>
      <label class="strong glqtimer"><input type="checkbox" data-t="${type}" data-timer${timer ? " checked" : ""}> ${esc(t("gl.quiz.timer"))}</label><span class="glqsec"><input type="range" min="${GL_QUIZ_TIMER[0]}" max="${GL_QUIZ_TIMER[1]}" step="1" value="${seconds}" data-t="${type}" data-sec${timer ? "" : " disabled"} aria-label="${esc(t("gl.quiz.timer"))}"><b>${esc(t("gl.quiz.seconds", { n: seconds }))}</b></span></div>
      <p class="muted small">${esc(tx("gl.quiz.top", { points: top, p }))}</p>` : `<p class="muted small">${esc(none)}</p>`}
      <button type="button" class="btn btn-a" data-go="${type}"${!ok || short > 0 ? " disabled" : ""} title="${esc(!ok ? none : short > 0 ? t("bonus.short", { n: short, p, name: t("gl.quiz." + type) }) : "")}">${esc(tx("gl.quiz.start", { fee: n, p }))}</button>${PRD ? glQuizBest(type, last) : ""}</section>`;
  };
  const result = last && last.over ? `<section class="panel glqresult"><b>${esc(tx("gl.quiz.result", { good: last.good, n: last.qs.length, points: last.gained, p }))}</b>${
    last.good === last.qs.length ? `<span>${esc(tx("gl.quiz.perfect", { times: glTimes(GL_QUIZ_PERFECT) }))}</span>` : ""}</section>` : "";
  box.innerHTML = `<div class="glquiz">${result}<p class="muted">${esc(tx("gl.quiz.desc"))}</p>${glCarouselHtml(GL_QUIZ_TYPES.map(card), t("gl.quiz"))}
    <p class="muted small">${esc(tx("gl.quiz.rules", { gain: GL_QUIZ_GAIN, six: glTimes(GL_QUIZ_CHOICES[6]), nine: glTimes(GL_QUIZ_CHOICES[9]), times: glTimes(GL_QUIZ_PERFECT), p }))}</p>
    <p class="muted small">${esc(tx("gl.quiz.rules.timer", { slow: glTimes(glQuizTimed(GL_QUIZ_TIMER[1])), fast: glTimes(glQuizTimed(GL_QUIZ_TIMER[0])), min: GL_QUIZ_TIMER[0], max: GL_QUIZ_TIMER[1] }))}</p></div>`;
  // (the quizzes in a carousel, Sylfried, 2026-12-17: the one chosen in the middle, kept as a card's options change)
  glCarousel(box.querySelector(".glcar"), GL.quizAt && GL.quizAt.key === GL.key ? GL.quizAt.i : 0, (i) => { GL.quizAt = { key: GL.key, i }; });
  const keep = (type, c) => { o[type] = { ...pick(type), ...c }; store("hub.gallery.quiz", JSON.stringify(o)); glQuizHome(box, last); };
  box.querySelectorAll("[data-c]").forEach((b) => (b.onclick = () => keep(b.dataset.t, { choices: +b.dataset.c })));
  box.querySelectorAll("[data-n]").forEach((b) => (b.onclick = () => keep(b.dataset.t, { n: pick(b.dataset.t).n + +b.dataset.n })));
  box.querySelectorAll("[data-timer]").forEach((b) => (b.onchange = () => { const c = pick(b.dataset.t); keep(b.dataset.t, { timer: b.checked ? c.seconds : 0 }); }));
  box.querySelectorAll("[data-sec]").forEach((b) => {
    b.oninput = () => { b.nextElementSibling.textContent = t("gl.quiz.seconds", { n: +b.value }); };
    b.onchange = () => keep(b.dataset.t, { seconds: +b.value, timer: +b.value });
  });
  glShopBind(box);
  box.querySelectorAll("[data-go]").forEach((b) => (b.onclick = async () => {
    const type = b.dataset.go, { n, choices, timer } = pick(type), [platform, game] = GL.key.split("/");
    try { GL.bonus = await api("quiz_start", { platform, game, lang: LANG, questions: n, module: type }); glPoints(); } catch (e) { toast(e.message, true); return; }
    const qs = glQuizSet(type, n, choices);
    GL.quiz = { key: GL.key, type, choices, timer: timer || null, n, qs, i: 0, good: 0, picked: null, over: false, gained: 0 };
    glQuiz(true);
  }));
}
// (the published edition: a quiz's best scores, its ten best; the one just made marked)
function glQuizBest(type, last) {
  const best = ((GL.bonus && GL.bonus.quiz_scores) || {})[type] || [], mine = last && last.over && last.type === type ? last.at : null;
  const when = (at) => new Date(at * 1000).toLocaleDateString(LANG);
  return `<div class="glqbest"><span class="strong">${esc(t("gl.quiz.best"))}</span>${best.length ? `<ol>${best.map(([score, at, good, n]) =>
    `<li${at === mine ? ` class="mine"` : ""}><b>${score}</b><span class="muted small">${good}/${n} · ${esc(when(at))}</span></li>`).join("")}</ol>` : `<p class="muted small">${esc(t("gl.quiz.best.none"))}</p>`}</div>`;
}
function glQuizAsk(box, Q) {
  const q = Q.qs[Q.i], n = Q.qs.length, answered = Q.picked !== null, late = Q.picked === -1, words = q.type === "monsters" || q.type === "items";
  const wrongText = late ? "gl.quiz.late" : "gl.quiz.wrong";
  box.innerHTML = `<div class="glquiz"><div class="glqhead"><span class="strong">${esc(t("gl.quiz.question", { i: Q.i + 1, n }))}</span>${
      Q.timer ? `<span class="glqclock${answered ? " done" : ""}"><span class="glqbar"><span></span></span><b></b></span>` : ""}<span class="muted">${esc(t("gl.quiz.score", { good: Q.good }))}</span></div>
    ${words ? "" : `<div class="glqstage${q.type === "silhouette" ? "" : " sound"}">${q.type === "silhouette" ? `<canvas></canvas>` : ""}</div>`}
    <h3 class="glqprompt">${esc(t(q.prompt[0], q.prompt[1]))}</h3>
    <div class="glqopts n${q.options.length}">${q.options.map((o, i) => `<button type="button" class="btn glqopt${answered && q.right.includes(o) ? " right" : ""}${answered && Q.picked === i && !q.right.includes(o) ? " wrong" : ""}" data-i="${i}"${answered ? " disabled" : ""}><span class="glqk">${i + 1}</span>${esc(o)}</button>`).join("")}</div>
    <p class="glqfeed">${answered ? esc(q.right.includes(q.options[Q.picked]) ? t("gl.quiz.right") : t(wrongText, { answer: q.type === "silhouette" ? q.name : q.options.find((o) => q.right.includes(o)) || q.right[0] })) : ""}</p>
    ${answered ? `<div class="acts"><button type="button" class="btn btn-a glqnext">${esc(t(Q.i + 1 < n ? "gl.quiz.next" : "gl.quiz.results"))}</button></div>` : ""}</div>`;
  const cv = box.querySelector(".glqstage canvas");
  if (cv) {
    glDrawAt(cv, glSprite(q.x), 0, !answered, Math.min(5, 260 / q.x.frames[0].h));     // (HD: glDrawAt)
  }
  if (q.type === "sound") glQuizPlayer(box.querySelector(".glqstage"), q.x);
  box.querySelectorAll(".glqopt").forEach((b) => (b.onclick = () => glQuizAnswer(+b.dataset.i)));
  const next = box.querySelector(".glqnext");
  if (next) { next.onclick = glQuizNext; next.focus({ preventScroll: true }); }
  // the time left (a bar and its seconds); none left: the question missed
  const clock = box.querySelector(".glqclock");
  if (clock && !answered) {
    if (!Q.until || Q.untilOf !== Q.i) { Q.until = performance.now() + Q.timer * 1000; Q.untilOf = Q.i; }
    const bar = clock.querySelector(".glqbar span"), left = clock.querySelector("b"), me = Q.i;
    const tick = () => {
      if (GL.quiz !== Q || Q.i !== me || Q.picked !== null || !clock.isConnected) return;
      const ms = Math.max(0, Q.until - performance.now());
      bar.style.width = (ms / (Q.timer * 1000) * 100).toFixed(2) + "%"; left.textContent = t("gl.quiz.seconds", { n: Math.ceil(ms / 1000) });
      clock.classList.toggle("low", ms < 3000);
      if (!ms) { glQuizAnswer(-1); return; }
      requestAnimationFrame(tick);
    };
    tick();
  }
}
function glQuizAnswer(i) {
  const Q = GL.quiz;
  if (!Q || Q.over || Q.picked !== null) return;
  const q = Q.qs[Q.i];
  Q.picked = i;
  if (i >= 0 && q.right.includes(q.options[i])) Q.good++;
  glQuiz(false);
}
async function glQuizNext() {
  const Q = GL.quiz;
  if (!Q || Q.picked === null) return;
  glQuizStop();
  if (Q.i + 1 < Q.qs.length) { Q.i++; Q.picked = null; glQuiz(false); return; }
  const [platform, game] = Q.key.split("/");
  try {
    const r = await api("quiz_end", { platform, game, lang: LANG, questions: Q.n || Q.qs.length, good: Q.good, choices: Q.choices, timer: Q.timer, module: Q.type });
    Q.gained = r.gained; GL.bonus = r; glPoints();
    const mine = ((r.quiz_scores || {})[Q.type] || []).find((x) => x[0] === r.gained && x[2] === Q.good);     // (its place among the best)
    Q.at = mine ? mine[1] : null;
  }
  catch (e) { toast(e.message, true); }
  Q.over = true;
  glQuiz(true);
}
// the keys: 1 to 9 answer (the quiz's tab shown, nothing typed, no window over it)
window.addEventListener("keydown", (ev) => {
  if (GL.kind !== "quiz" || GL.peek || !GL.quiz || GL.quiz.over || APP.views[APP.current] !== APP.views.gallery || document.querySelector(".modal") || GL.room) return;
  const i = +ev.key - 1, q = GL.quiz.qs[GL.quiz.i];
  if (/^[1-9]$/.test(ev.key) && GL.quiz.picked === null && i < q.options.length) { ev.preventDefault(); glQuizAnswer(i); }
}, true);
// the battle's music, from its start (a new battle), in the jukebox's player
async function glFightMusic(id) {
  if (typeof JB === "undefined" || !id) return;
  try { await glMusicBuffer(id); } catch (e) { return; }
  const tr = GL.tracks && GL.tracks.list.find((x) => x.id === id);
  if (!tr || !GL.room || !GL.room.closed) return;
  GL.music = id; GL.musicWant = id;
  jbPlay(0, [tr], GL.key);
}
// --- the tiles' tab: a map editor as RPG Maker's (Sylfried, 2026-11-28). At the top left the blocks of the map's kind
// (the world, towns and castles, dungeons: its palette, its blocks), then the tools: pencil, rectangle, paint bucket,
// eraser (the block of an empty place: the world's water, a town's grass, a dungeon's dark), selection (copy, cut,
// paste, erase); undo, redo; the map (its size, a map of the game to start from, empty it); the grid; the zoom. The
// world's water drawn with its shores toward the land as the game draws them (DoWtrConv; hub/gallery.py: editor).
// Nothing saved: the map stays while the hub is open, lost when it closes. Left button: the tool; right button: takes
// the block under it; the wheel: zoom; the wheel's button or Space held: moves the map. Keys: 1-5 the tools,
// Ctrl+Z / Ctrl+Y, Ctrl+C / X / V, Delete, G the grid, + - 0 the zoom, Escape: no selection. ---
// a frame of a model as a canvas (its transparent pixels kept), made once
function glSpriteCv(m, fi) {
  m._cv = m._cv || {};
  if (!m._cv[fi]) { const c = document.createElement("canvas"); glDraw(c, m, fi); m._cv[fi] = c; }
  return m._cv[fi];
}
// --- a picture made in Bonus saved as an image (Sylfried, 2026-11-29: several formats; hub/gallery.py save_image):
// its format, its scale, saved in data/images ---
const GL_FORMATS = ["png", "jpg", "webp", "bmp", "gif", "tiff"];
// a small window under a button, at its right edge (the export's, the lights'), closed by a click outside it -> {pop, close}
function glPopover(anchor, cls, html, center) {         // (center: under the button's middle, else its right edge)
  document.querySelectorAll("." + cls).forEach((x) => x.remove());
  const pop = document.createElement("div");
  pop.className = cls + " panel"; pop.innerHTML = html;
  $("app").appendChild(pop);                                 // (in the app: its theme, its background)
  const r = anchor.getBoundingClientRect();
  const w = pop.offsetWidth, mid = r.left + (r.width - w) / 2;
  pop.style.left = (center && mid >= 8 && mid + w <= innerWidth - 8 ? mid : Math.max(8, Math.min(innerWidth - w - 8, r.right - w))) + "px"; pop.style.top = r.bottom + 8 + "px";
  const close = (ev) => { if (!ev || (!pop.contains(ev.target) && ev.target !== anchor)) { pop.remove(); document.removeEventListener("pointerdown", close, true); } };
  setTimeout(() => document.addEventListener("pointerdown", close, true));
  return { pop, close };
}
// (in the order of the usual drawing programs, Sylfried, 2026-12-01: select, eyedropper, pencil, eraser, paint bucket, shape;
// then the characters, beside their menu; the keys 1 to 7 in that order)
const GL_ED_TOOLS = [
  ["select", "M4 7V4h3M10 4h4M17 4h3v3M20 10v4M20 17v3h-3M14 20h-4M7 20H4v-3M4 14v-4"],
  // (the eyedropper, Sylfried, 2026-11-29: the block or the character under it taken, as the right button)
  ["pick", "M3 21l1-3 9-9M11 7l6 6M14.5 4.5a2.1 2.1 0 0 1 3 0l2 2a2.1 2.1 0 0 1 0 3L17 12l-5-5z"],
  ["pencil", "M4 20l1-4L16 5l3 3L8 19l-4 1zM14 7l3 3"],
  ["erase", "M15 4l5 5-10 10H6l-3-3zM9 10l5 5M11 20h9"],
  ["fill", "M4 11l7-7 7 7-7 7zM4 11h14M20 15s1.6 2.1 1.6 3.2a1.6 1.6 0 0 1-3.2 0c0-1.1 1.6-3.2 1.6-3.2z"],
  ["rect", "M4 6h16v12H4z"],
  ["npc", "M12 3.5a3 3 0 1 1 0 6 3 3 0 0 1 0-6zM5.5 21v-2.5A4.5 4.5 0 0 1 10 14h4a4.5 4.5 0 0 1 4.5 4.5V21"],
];
const GL_ED_ICONS = {
  undo: "M9 14L4 9l5-5M4 9h10a6 6 0 0 1 0 12h-3", redo: "M15 14l5-5-5-5M20 9H10a6 6 0 0 0 0 12h3",
  copy: "M8 8h12v12H8zM16 8V4H4v12h4", cut: "M6 3a3 3 0 1 1 0 6 3 3 0 0 1 0-6zM6 15a3 3 0 1 1 0 6 3 3 0 0 1 0-6zM20 4L8.1 15.9M14.5 14.5L20 20M8.1 8.1L12 12",
  paste: "M9 3h6v3H9zM9 4.5H6V21h12V4.5h-3", delete: "M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13",
  map: "M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5", grid: "M4 4h16v16H4zM4 9.3h16M4 14.7h16M9.3 4v16M14.7 4v16",
  export: "M12 3v12M7 10l5 5 5-5M4 17v3h16v-3", reset: "M4 12a8 8 0 1 0 2.4-5.7M4 4v4.5h4.5",
};
const GL_ED_MAX = 256;                                       // (the size of a map, in blocks, each way)
function glEd() {                                            // the map of the game being edited, kept while the hub is open
  const E = GL.data.maps.editor;
  GL.eds = GL.eds || {};
  if (!GL.eds[GL.key]) {
    const set = "world", w = 32, h = 20;
    GL.eds[GL.key] = { set, w, h, cells: new Uint8Array(w * h).fill(E.base[set]), block: E.sets[set][0], tool: "pencil", grid: true,
                       undo: [], redo: [], clip: null, sel: null, view: null, npcs: [], npc: "hero", dir: "down" };
  }
  // (the characters put on the map, Sylfried, 2026-11-29: each at rest as the game shows it, facing the way chosen)
  return GL.eds[GL.key];
}
const glEdModels = () => GL.data.models.filter((x) => x.kind === "characters");
// a kind of map's blocks in its palette, as pictures (ImageData for the map, canvases for the menu and the previews)
function glEdBlocks(set) {
  const M = GL.data.maps, k = GL.dataKey + "|" + set;
  GL.edBlocks = GL.edBlocks || {};
  if (!GL.edBlocks[k]) {
    const rgb = M.palettes[set].map(glRgb);
    const imgs = M.blocks.map((b) => { const raw = atob(b), img = new ImageData(16, 16); for (let i = 0; i < 256; i++) { const c = rgb[raw.charCodeAt(i)] || [0, 0, 0]; img.data[4 * i] = c[0]; img.data[4 * i + 1] = c[1]; img.data[4 * i + 2] = c[2]; img.data[4 * i + 3] = 255; } return img; });
    const cvs = imgs.map((img) => { const c = document.createElement("canvas"); c.width = c.height = 16; c.getContext("2d").putImageData(img, 0, 0); return c; });
    GL.edBlocks[k] = { imgs, cvs };
  }
  return GL.edBlocks[k];
}
const glEdName = (set, b) => { const m = GL.data.models.find((x) => x.kind === "tiles" && x.group === set && x.id === `tile.${set}.${b.toString(16).padStart(2, "0")}`); return m ? glName(m) : ""; };

function glEditor(fresh) {
  const box = $("gl-grid"), E = GL.data.maps.editor, M = GL.data.maps, ed = glEd();
  box.onwheel = box.onpointerdown = box.onpointermove = box.onpointerup = box.onpointercancel = box.ondblclick = null;
  box.style.backgroundImage = "";
  const icon = (d) => glIcon(d, 18);
  const tip = (k, keys) => esc(t("gl.ed." + k) + (keys ? ` (${keys})` : ""));
  const toolBtn = ([id, d], i) => `<button type="button" class="btn icon gledtool" data-tool="${id}" aria-pressed="${ed.tool === id}" title="${tip(id, i + 1)}" aria-label="${tip(id)}">${icon(d)}</button>`;
  const tools = GL_ED_TOOLS.filter((x) => x[0] !== "npc").map(toolBtn).join(""), npcTool = toolBtn(GL_ED_TOOLS.find((x) => x[0] === "npc"), GL_ED_TOOLS.findIndex((x) => x[0] === "npc"));
  const act = (id, keys) => `<button type="button" class="btn icon" data-act="${id}" title="${tip(id, keys)}" aria-label="${tip(id)}">${icon(GL_ED_ICONS[id])}</button>`;
  box.innerHTML = `<canvas class="gledcv"></canvas>
    <div class="gledbar">${glEdModes()}
      <div class="gledgrp" role="group">${tools}</div>
      <button type="button" class="btn gledpick" aria-haspopup="true" aria-expanded="false" title="${tip("tiles")}" aria-label="${tip("tiles")}"><canvas width="16" height="16"></canvas>
        <svg width="12" height="8" viewBox="0 0 12 8" aria-hidden="true"><path d="M1 1l5 5 5-5" fill="none" stroke="currentColor" stroke-width="2"/></svg></button>
      <div class="gledgrp" role="group">${npcTool}</div>
      <button type="button" class="btn gledpick gledpicknpc" aria-haspopup="true" aria-expanded="false" title="${tip("npcs")}" aria-label="${tip("npcs")}"><canvas width="16" height="16"></canvas>
        <svg width="12" height="8" viewBox="0 0 12 8" aria-hidden="true"><path d="M1 1l5 5 5-5" fill="none" stroke="currentColor" stroke-width="2"/></svg></button>
      <div class="gledgrp" role="group">${act("undo", "Ctrl+Z")}${act("redo", "Ctrl+Y")}</div>
      <div class="gledgrp" role="group">${act("copy", "Ctrl+C")}${act("cut", "Ctrl+X")}${act("paste", "Ctrl+V")}${act("delete")}</div>
      <div class="gledgrp" role="group"><button type="button" class="btn icon gledmapbtn" aria-haspopup="true" aria-expanded="false" title="${tip("map")}" aria-label="${tip("map")}">${icon(GL_ED_ICONS.map)}</button>
        <button type="button" class="btn icon gledgrid" aria-pressed="${ed.grid}" title="${tip("grid", "G")}" aria-label="${tip("grid")}">${icon(GL_ED_ICONS.grid)}</button>
        <button type="button" class="btn icon gledexport" title="${tip("export")}" aria-label="${tip("export")}">${icon(GL_ED_ICONS.export)}</button>
        <button type="button" class="btn icon gledreset" title="${tip("reset")}" aria-label="${tip("reset")}">${icon(GL_ED_ICONS.reset)}</button></div>
    </div>
    <div class="glzoom gledzoom" title="${esc(t("gl.zoom"))}"><svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" aria-hidden="true"><circle cx="10.5" cy="10.5" r="6.5"/><path d="m20 20-4.8-4.8"/></svg>
        <input type="range" min="0" max="1" step="0.001" value="0" aria-label="${esc(t("gl.zoom"))}"><button type="button" class="glzv" title="${esc(t("gl.zoom.reset"))}">100 %</button></div>
    <div class="gledpal panel" hidden></div><div class="gledpal gledpalnpc panel" hidden></div><div class="gledmap panel" hidden></div><div class="gledpos"></div>`;
  glEdModesBind(box);
  const cv = box.querySelector(".gledcv"), ctx = cv.getContext("2d"), pal = box.querySelector(".gledpal"), mapPop = box.querySelector(".gledmap");
  const pick = box.querySelector(".gledpick"), mapBtn = box.querySelector(".gledmapbtn"), pos = box.querySelector(".gledpos");
  const npcPick = box.querySelector(".gledpicknpc"), npcPal = box.querySelector(".gledpalnpc");
  ed.npcs = ed.npcs || [];
  const models = new Map(glEdModels().map((x) => [x.id, x]));
  const npcAt = (x, y) => ed.npcs.findIndex((n) => n.x === x && n.y === y);
  const npcFrame = (n, f) => glNpcFrame({ model: models.get(n.model), d: GL_DIRS[n.dir] ?? 2 }, f);
  const bar = box.querySelector(".glzoom input"), zv = box.querySelector(".glzv");
  let map = null, hover = null, drag = null, space = false;
  const zMin = 0.25, zMax = 8;
  // the map in a canvas of its own (a pixel a pixel of the game): drawn whole, or around the cells changed
  const wet = (b) => E.wet.includes(b);
  const shown = (x, y) => {
    const b = ed.cells[y * ed.w + x];
    if (ed.set !== "world" || b !== E.water[0]) return b;
    const dry = (xx, yy) => xx >= 0 && yy >= 0 && xx < ed.w && yy < ed.h && !wet(ed.cells[yy * ed.w + xx]);     // (beyond the map: water)
    return E.water[(dry(x, y - 1) ? 1 : 0) + (dry(x - 1, y) ? 2 : 0) + (dry(x + 1, y) ? 4 : 0) + (dry(x, y + 1) ? 8 : 0)];
  };
  const build = () => {
    map = document.createElement("canvas"); map.width = ed.w * 16; map.height = ed.h * 16;
    const g = map.getContext("2d"), imgs = glEdBlocks(ed.set).imgs;
    for (let y = 0; y < ed.h; y++) for (let x = 0; x < ed.w; x++) g.putImageData(imgs[shown(x, y)], x * 16, y * 16);
  };
  const touch = (x0, y0, x1, y1) => {
    const g = map.getContext("2d"), imgs = glEdBlocks(ed.set).imgs;
    for (let y = Math.max(0, y0 - 1); y <= Math.min(ed.h - 1, y1 + 1); y++) for (let x = Math.max(0, x0 - 1); x <= Math.min(ed.w - 1, x1 + 1); x++) g.putImageData(imgs[shown(x, y)], x * 16, y * 16);
  };
  // the sight: z screen pixels a pixel of the game, the map's top left at x, y (in the box)
  const size = () => [box.clientWidth, box.clientHeight];
  const fit = () => {
    const [vw, vh] = size(), top = 64, z = Math.max(zMin, Math.min(GL_MAP_Z * 2, (vw - 80) / (ed.w * 16), (vh - top - 50) / (ed.h * 16)));
    ed.view = { z, x: (vw - ed.w * 16 * z) / 2, y: top + (vh - top - ed.h * 16 * z) / 2 };
  };
  const cellAt = (ev) => {
    const r = box.getBoundingClientRect(), v = ed.view;
    return [Math.floor((ev.clientX - r.left - v.x) / v.z / 16), Math.floor((ev.clientY - r.top - v.y) / v.z / 16)];
  };
  const inside = ([x, y]) => x >= 0 && y >= 0 && x < ed.w && y < ed.h;
  const norm = (a, b) => [Math.min(a[0], b[0]), Math.min(a[1], b[1]), Math.max(a[0], b[0]), Math.max(a[1], b[1])];
  const clampRect = ([x0, y0, x1, y1]) => [Math.max(0, x0), Math.max(0, y0), Math.min(ed.w - 1, x1), Math.min(ed.h - 1, y1)];
  const draw = () => {
    const [vw, vh] = size(), dpr = devicePixelRatio || 1;
    if (cv.width !== Math.round(vw * dpr) || cv.height !== Math.round(vh * dpr)) { cv.width = Math.round(vw * dpr); cv.height = Math.round(vh * dpr); cv.style.width = vw + "px"; cv.style.height = vh + "px"; }
    const v = ed.view, z = v.z, S = 16 * z;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, vw, vh);
    ctx.imageSmoothingEnabled = false;
    ctx.fillStyle = "rgba(0, 0, 0, .35)"; ctx.fillRect(v.x + 6, v.y + 6, ed.w * S, ed.h * S);              // (its shadow)
    ctx.drawImage(map, v.x, v.y, ed.w * S, ed.h * S);
    if (ed.grid && S >= 8) {
      ctx.beginPath();
      for (let x = 1; x < ed.w; x++) { const p = Math.round(v.x + x * S) + .5; ctx.moveTo(p, v.y); ctx.lineTo(p, v.y + ed.h * S); }
      for (let y = 1; y < ed.h; y++) { const p = Math.round(v.y + y * S) + .5; ctx.moveTo(v.x, p); ctx.lineTo(v.x + ed.w * S, p); }
      ctx.strokeStyle = "rgba(0, 0, 0, .28)"; ctx.lineWidth = 1; ctx.stroke();
    }
    const f = Math.floor(performance.now() / 1000 * (GL.data.fps || 60));
    for (const n of ed.npcs) if (models.has(n.model) && inside([n.x, n.y])) ctx.drawImage(glSpriteCv(models.get(n.model), npcFrame(n, f)), v.x + n.x * S, v.y + n.y * S, S, S);
    ctx.strokeStyle = "rgba(255, 255, 255, .35)"; ctx.lineWidth = 1; ctx.strokeRect(Math.round(v.x) - .5, Math.round(v.y) - .5, Math.round(ed.w * S) + 1, Math.round(ed.h * S) + 1);
    const frame = ([x0, y0, x1, y1], dash) => {
      const a = [v.x + x0 * S, v.y + y0 * S, (x1 - x0 + 1) * S, (y1 - y0 + 1) * S];
      ctx.setLineDash(dash ? [6, 4] : []); ctx.lineWidth = 2;
      ctx.strokeStyle = "#000"; ctx.strokeRect(...a);
      ctx.setLineDash(dash ? [6, 4] : []); ctx.lineDashOffset = dash ? 5 : 0; ctx.strokeStyle = "#fff"; ctx.strokeRect(a[0] + (dash ? 0 : 1), a[1] + (dash ? 0 : 1), a[2] - (dash ? 0 : 2), a[3] - (dash ? 0 : 2));
      ctx.setLineDash([]); ctx.lineDashOffset = 0;
    };
    const stamp = (x0, y0, w, h, get) => {
      const cvs = glEdBlocks(ed.set).cvs;
      ctx.globalAlpha = .8;
      for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) if (inside([x0 + x, y0 + y])) ctx.drawImage(cvs[get(x, y)], v.x + (x0 + x) * S, v.y + (y0 + y) * S, S, S);
      ctx.globalAlpha = 1;
    };
    if (ed.sel) frame(ed.sel, true);
    if (ed.pasting && hover && ed.clip) {
      stamp(hover[0], hover[1], ed.clip.w, ed.clip.h, (x, y) => ed.clip.cells[y * ed.clip.w + x]);
      frame([hover[0], hover[1], hover[0] + ed.clip.w - 1, hover[1] + ed.clip.h - 1], true);
    } else if (drag && (drag.tool === "rect" || drag.tool === "select") && drag.to) {
      const r = clampRect(norm(drag.from, drag.to));
      if (drag.tool === "rect") stamp(r[0], r[1], r[2] - r[0] + 1, r[3] - r[1] + 1, () => ed.block);
      frame(r, drag.tool === "select");
    } else if (hover && inside(hover) && !drag && !space) frame([hover[0], hover[1], hover[0], hover[1]], false);
    // the zoom's bar and percentage
    bar.value = String((Math.log(z) - Math.log(zMin)) / (Math.log(zMax) - Math.log(zMin)));
    zv.textContent = Math.round(z / GL_MAP_Z * 100) + " %";
  };
  const status = () => {
    const who = hover && inside(hover) && npcAt(hover[0], hover[1]) >= 0 ? models.get(ed.npcs[npcAt(hover[0], hover[1])].model) : null;
    const at = hover && inside(hover) ? `${hover[0]}, ${hover[1]} · ${glEdName(ed.set, ed.cells[hover[1] * ed.w + hover[0]])}${who ? " · " + glName(who) : ""}` : "";
    pos.textContent = `${ed.w} × ${ed.h}${at ? "   ·   " + at : ""}`;
  };
  // undo and redo: the whole map before each change
  const snap = () => ({ set: ed.set, w: ed.w, h: ed.h, cells: ed.cells.slice(), npcs: ed.npcs.map((n) => ({ ...n })) });
  const keep = () => { ed.undo.push(snap()); if (ed.undo.length > 200) ed.undo.shift(); ed.redo = []; state(); };
  const restore = (from, to) => {
    const s = from.pop();
    if (!s) return;
    to.push(snap());
    const resized = s.w !== ed.w || s.h !== ed.h;
    Object.assign(ed, { set: s.set, w: s.w, h: s.h, cells: s.cells, npcs: s.npcs || [] });
    ed.sel = null; ed.pasting = false;
    if (!E.sets[ed.set].includes(ed.block)) ed.block = E.sets[ed.set][0];
    build(); if (resized) fit(); state(); swatch(); draw(); status();
  };
  const state = () => {
    box.querySelector('[data-act="undo"]').disabled = !ed.undo.length;
    box.querySelector('[data-act="redo"]').disabled = !ed.redo.length;
    box.querySelector('[data-act="copy"]').disabled = box.querySelector('[data-act="cut"]').disabled = box.querySelector('[data-act="delete"]').disabled = !ed.sel;
    box.querySelector('[data-act="paste"]').disabled = !ed.clip;
  };
  const put = (x, y, b) => { if (inside([x, y])) ed.cells[y * ed.w + x] = b; };
  const fillRect = ([x0, y0, x1, y1], b) => { for (let y = y0; y <= y1; y++) for (let x = x0; x <= x1; x++) put(x, y, b); touch(x0, y0, x1, y1); };
  const bucket = ([sx, sy], b) => {
    const from = ed.cells[sy * ed.w + sx];
    if (from === b) return false;
    const todo = [[sx, sy]];
    let x0 = sx, y0 = sy, x1 = sx, y1 = sy;
    while (todo.length) {
      const [x, y] = todo.pop();
      if (!inside([x, y]) || ed.cells[y * ed.w + x] !== from) continue;
      ed.cells[y * ed.w + x] = b;
      x0 = Math.min(x0, x); y0 = Math.min(y0, y); x1 = Math.max(x1, x); y1 = Math.max(y1, y);
      todo.push([x + 1, y], [x - 1, y], [x, y + 1], [x, y - 1]);
    }
    touch(x0, y0, x1, y1);
    return true;
  };
  const line = (a, b, each) => {                               // (the cells between two places of the pointer: no gap)
    let [x, y] = a; const [x1, y1] = b, dx = Math.abs(x1 - x), dy = -Math.abs(y1 - y), sx = x < x1 ? 1 : -1, sy = y < y1 ? 1 : -1;
    let err = dx + dy;
    for (;;) { each(x, y); if (x === x1 && y === y1) break; const e2 = 2 * err; if (e2 >= dy) { err += dy; x += sx; } if (e2 <= dx) { err += dx; y += sy; } }
  };
  // the selection: copy, cut, erase, paste (the copy follows the pointer; a click puts it)
  const copy = () => { if (!ed.sel) return; const [x0, y0, x1, y1] = ed.sel, w = x1 - x0 + 1, h = y1 - y0 + 1, cells = new Uint8Array(w * h); for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) cells[y * w + x] = ed.cells[(y0 + y) * ed.w + x0 + x]; ed.clip = { w, h, cells }; state(); };
  const erase = () => {
    if (!ed.sel) return;
    keep(); fillRect(ed.sel, E.base[ed.set]);
    const [x0, y0, x1, y1] = ed.sel;
    ed.npcs = ed.npcs.filter((n) => n.x < x0 || n.x > x1 || n.y < y0 || n.y > y1);
    draw(); status();
  };
  const cut = () => { if (!ed.sel) return; copy(); erase(); };
  const paste = () => { if (!ed.clip) return; ed.pasting = true; if (!hover && ed.sel) hover = [ed.sel[0], ed.sel[1]]; draw(); };
  const tool = (id) => { ed.tool = id; ed.pasting = false; box.querySelectorAll(".gledtool").forEach((b) => b.setAttribute("aria-pressed", b.dataset.tool === id)); draw(); };
  const acts = { undo: () => restore(ed.undo, ed.redo), redo: () => restore(ed.redo, ed.undo), copy, cut, paste, delete: erase };
  box.querySelectorAll(".gledtool").forEach((b) => (b.onclick = () => tool(b.dataset.tool)));
  box.querySelectorAll("[data-act]").forEach((b) => (b.onclick = () => acts[b.dataset.act]()));
  const grid = box.querySelector(".gledgrid");
  const toggleGrid = () => { ed.grid = !ed.grid; grid.setAttribute("aria-pressed", ed.grid); draw(); };
  grid.onclick = toggleGrid;
  // the blocks' menu (top left): the kinds of map, the blocks of the map's kind
  const swatch = () => { const g = pick.querySelector("canvas").getContext("2d"); g.putImageData(glEdBlocks(ed.set).imgs[ed.block], 0, 0); pick.title = `${t("gl.ed.tiles")} · ${glEdName(ed.set, ed.block)}`; };
  const pops = [[pal, pick], [npcPal, npcPick], [mapPop, mapBtn]];
  const shut = () => pops.forEach(([p, b]) => { p.hidden = true; b.setAttribute("aria-expanded", "false"); });
  const open = (p, b) => { const was = !p.hidden; shut(); if (was) return false; p.hidden = false; b.setAttribute("aria-expanded", "true"); const r = b.getBoundingClientRect(), o = box.getBoundingClientRect(); p.style.left = r.left - o.left + "px"; p.style.top = r.bottom - o.top + 8 + "px"; return true; };
  const palette = () => {
    const cvs = glEdBlocks(ed.set).cvs;
    pal.innerHTML = `<div class="gledsets" role="tablist" aria-label="${esc(t("gl.ed.kind"))}">${Object.keys(E.sets).map((k) => `<button type="button" class="stab" role="tab" data-set="${k}" aria-selected="${k === ed.set}">${esc(t("gl.group." + k))}</button>`).join("")}</div>
      <div class="gledblocks">${E.sets[ed.set].map((b) => {
        const own = glTileOwned(b), name = own ? glEdName(ed.set, b) : lockedName("tile." + b);
        return `<button type="button" class="gledblock${own ? "" : " locked"}" data-b="${b}" aria-pressed="${b === ed.block}" title="${esc(name)}" aria-label="${esc(name)}"><canvas width="16" height="16"></canvas></button>`;
      }).join("")}</div>`;
    pal.querySelectorAll(".gledblock").forEach((el) => {
      el.querySelector("canvas").getContext("2d").drawImage(cvs[+el.dataset.b], 0, 0);
      // (a block not shown in the game yet: bought here, 5 points; Sylfried, 2026-12-01)
      if (el.classList.contains("locked")) { el.onclick = () => glBuy("tile." + el.dataset.b, () => { ed.block = +el.dataset.b; }); return; }
      el.onclick = () => { ed.block = +el.dataset.b; if (ed.tool === "erase" || ed.tool === "select") tool("pencil"); swatch(); shut(); };
    });
    pal.querySelectorAll("[data-set]").forEach((el) => (el.onclick = () => {
      if (el.dataset.set === ed.set) return;
      keep(); ed.set = el.dataset.set;
      if (!E.sets[ed.set].includes(ed.block)) ed.block = E.sets[ed.set][0];
      build(); swatch(); palette(); draw(); status();
    }));
  };
  const lockedName = (b) => `${GL.bonus && GL.bonus.prices[b] ? `${GL.bonus.prices[b]} ${glPointsName()} ` : ""}???`;
  pick.onclick = () => { palette(); if (open(pal, pick)) (pal.querySelector('.gledblock[aria-pressed="true"]') || pal.querySelector(".gledblock")).focus(); };
  const npcSwatch = () => {
    const m = models.get(ed.npc) || glEdModels()[0];
    if (!m) return;
    const c = npcPick.querySelector("canvas").getContext("2d");
    c.clearRect(0, 0, 16, 16); c.drawImage(glSpriteCv(m, npcFrame({ model: m.id, dir: ed.dir }, 0)), 0, 0);
    npcPick.title = `${t("gl.ed.npcs")} · ${glName(m)}`;
  };
  const npcPalette = () => {
    const m = models.get(ed.npc), dirs = ["up", "right", "down", "left"];
    npcPal.innerHTML = `<div class="gledblocks">${glEdModels().map((x) => {
        const own = glCharOwned(x.id), name = own ? glName(x) : lockedName("char." + x.id);
        return `<button type="button" class="gledblock${own ? "" : " locked"}" data-m="${esc(x.id)}" aria-pressed="${x.id === ed.npc}" title="${esc(name)}" aria-label="${esc(name)}"><canvas width="16" height="16"></canvas></button>`;
      }).join("")}</div>
      <div class="gleddirs" role="group" aria-label="${esc(t("gl.ed.dir"))}">${dirs.map((d) => `<button type="button" class="btn small" data-d="${d}" aria-pressed="${d === ed.dir}"${m && !m.orients.includes(d) ? " disabled" : ""}>${esc(t("gl.ed.dir." + d))}</button>`).join("")}</div>`;
    npcPal.querySelectorAll("[data-m]").forEach((el) => {
      const x = models.get(el.dataset.m);
      // (each facing the way chosen, Sylfried, 2026-12-01; one that cannot: as it stands)
      const cv = el.querySelector("canvas");
      cv.getContext("2d").drawImage(glSpriteCv(x, x.orients.includes(ed.dir) ? npcFrame({ model: x.id, dir: ed.dir }, 0) : x.poses[x.front] ?? 0), 0, 0);
      if (el.classList.contains("locked")) { cv.insertAdjacentHTML("afterend", glSweep(glShapeUrl(cv, 2))); el.onclick = () => glBuy("char." + x.id, () => { ed.npc = x.id; ed.tool = "npc"; }); return; }
      el.onclick = () => { ed.npc = x.id; if (!x.orients.includes(ed.dir)) ed.dir = x.front; tool("npc"); npcSwatch(); npcPalette(); };
    });
    npcPal.querySelectorAll("[data-d]").forEach((el) => (el.onclick = () => { ed.dir = el.dataset.d; tool("npc"); npcSwatch(); npcPalette(); }));
  };
  npcPick.onclick = () => { npcPalette(); if (open(npcPal, npcPick)) (npcPal.querySelector('.gledblock[aria-pressed="true"]') || npcPal.querySelector(".gledblock")).focus(); };
  // the exports (Sylfried, 2026-12-01): the map alone (and its characters), everything (the game's screen with the message),
  // the message alone
  box.querySelector(".gledexport").onclick = (ev) => {
    const pics = glMsgPictures();
    glDesignerExport(ev.currentTarget, [{ id: "map", name: "map", render: glEdPicture }, { id: "all", name: "screen", render: pics.all }, { id: "message", name: "message", render: pics.message }]);
  };
  // the map's menu: its size, a map of the game to start from, empty it; nothing saved
  const mapMenu = () => {
    mapPop.innerHTML = `<div class="gledsize"><label class="field"><span class="lbl">${esc(t("gl.ed.width"))}</span><input type="number" min="1" max="${GL_ED_MAX}" value="${ed.w}" data-k="w"></label>
        <label class="field"><span class="lbl">${esc(t("gl.ed.height"))}</span><input type="number" min="1" max="${GL_ED_MAX}" value="${ed.h}" data-k="h"></label>
        <button type="button" class="btn small gledresize">${esc(t("gl.ed.resize"))}</button></div>
      <label class="field"><span class="lbl">${esc(t("gl.ed.load"))}</span><select class="sel gledload"><option value="">${esc(t("gl.ed.load.none"))}</option>${
        M.groups.map((g) => `<optgroup label="${esc(g.maps.some(glMapOwned) ? (g.place || t("gl.mapgroup." + g.id)) : "???")}">${g.maps.map((x) => `<option value="${esc(x.id)}">${esc(glMapOwned(x) ? glMapName(x) : lockedName("map." + x.number))}</option>`).join("")}</optgroup>`).join("")}</select></label>
      <button type="button" class="btn small gledclear">${esc(t("gl.ed.clear"))}</button>
      <div class="field gleddesigns"><span class="lbl">${esc(t("gl.ed.design"))}</span>
        <div class="row-wrap"><input type="text" class="gledname" maxlength="60" placeholder="${esc(t("gl.ed.design.name"))}" aria-label="${esc(t("gl.ed.design.name"))}"><button type="button" class="btn small gledsave">${esc(t("gl.ed.design.save"))}</button></div>
        <ul class="gleddlist"></ul></div>
      <p class="muted small">${esc(t("gl.ed.note"))}</p>`;
    const [iw, ih] = mapPop.querySelectorAll("input");
    const resize = () => {
      const w = Math.max(1, Math.min(GL_ED_MAX, Math.round(+iw.value) || ed.w)), h = Math.max(1, Math.min(GL_ED_MAX, Math.round(+ih.value) || ed.h));
      if (w === ed.w && h === ed.h) return;
      keep();
      const cells = new Uint8Array(w * h).fill(E.base[ed.set]);
      for (let y = 0; y < Math.min(h, ed.h); y++) for (let x = 0; x < Math.min(w, ed.w); x++) cells[y * w + x] = ed.cells[y * ed.w + x];
      Object.assign(ed, { w, h, cells, sel: null, pasting: false });
      build(); fit(); state(); draw(); status(); shut();
    };
    mapPop.querySelector(".gledresize").onclick = resize;
    [iw, ih].forEach((el) => (el.onkeydown = (ev) => { if (ev.key === "Enter") resize(); }));
    mapPop.querySelector(".gledload").onchange = (ev) => {
      const m = glMapOf(ev.target.value);
      if (!m) return;
      if (!glMapOwned(m)) { ev.target.value = ""; glBuy("map." + m.number); return; }      // (as in Maps, the same price)
      keep();
      const raw = atob(m.cells), cells = new Uint8Array(m.w * m.h);
      for (let i = 0; i < cells.length; i++) { const b = raw.charCodeAt(i); cells[i] = m.set === "world" && E.water.includes(b) ? E.water[0] : b; }    // (its shores: drawn)
      Object.assign(ed, { set: m.set, w: m.w, h: m.h, cells, sel: null, pasting: false,
        npcs: (m.npcs || []).filter((n) => !n.when && models.has(n.model)).map((n) => ({ model: n.model, x: n.x, y: n.y, dir: n.dir })) });
      if (!E.sets[ed.set].includes(ed.block)) ed.block = E.sets[ed.set][0];
      build(); fit(); state(); swatch(); draw(); status(); shut();
    };
    mapPop.querySelector(".gledclear").onclick = () => { keep(); ed.cells.fill(E.base[ed.set]); ed.npcs = []; ed.sel = null; build(); state(); draw(); status(); shut(); };
    // the scenes (Sylfried, 2026-11-29): the map saved under a name (the Messages tab shows them behind a message), one
    // loaded (undone with Ctrl+Z), one deleted (asked first)
    const [platform, game] = GL.key.split("/"), list = mapPop.querySelector(".gleddlist"), nameEl = mapPop.querySelector(".gledname");
    const b64 = (a) => { let out = ""; for (let i = 0; i < a.length; i += 0x8000) out += String.fromCharCode(...a.subarray(i, i + 0x8000)); return btoa(out); };
    const fill = (designs) => {
      const names = Object.keys(designs);
      list.innerHTML = names.length ? names.map((n) => `<li><button type="button" class="btn small ghost" data-load="${esc(n)}">${esc(n)}</button><button type="button" class="btn icon small ghost" data-del="${esc(n)}" title="${esc(t("gl.ed.design.delete", { name: n }))}" aria-label="${esc(t("gl.ed.design.delete", { name: n }))}">${glIcon(GL_ED_ICONS.delete, 14)}</button></li>`).join("")
        : `<li class="muted small">${esc(t("gl.ed.design.none"))}</li>`;
      list.querySelectorAll("[data-load]").forEach((b) => (b.onclick = () => {
        const D = designs[b.dataset.load];
        keep();
        Object.assign(ed, { set: D.set, w: D.w, h: D.h, cells: Uint8Array.from(atob(D.cells), (c) => c.charCodeAt(0)), npcs: (D.npcs || []).filter((n) => models.has(n.model)).map((n) => ({ ...n })), sel: null, pasting: false });
        if (!E.sets[ed.set].includes(ed.block)) ed.block = E.sets[ed.set][0];
        nameEl.value = b.dataset.load;
        build(); fit(); state(); swatch(); draw(); status(); shut();
      }));
      list.querySelectorAll("[data-del]").forEach((b) => (b.onclick = async () => {
        if (!confirm(t("gl.ed.design.confirm", { name: b.dataset.del }))) return;
        try { GL.designs = { key: GL.key, list: await api("design_delete", { platform, game, name: b.dataset.del }) }; fill(GL.designs.list); } catch (e) { toast(e.message, true); }
      }));
    };
    glDesigns().then(fill);
    mapPop.querySelector(".gledsave").onclick = async () => {
      const name = nameEl.value.trim();
      if (!name) { nameEl.focus(); return; }
      try {
        GL.designs = { key: GL.key, list: await api("design_save", { platform, game, name, scene: { set: ed.set, w: ed.w, h: ed.h, cells: b64(ed.cells), npcs: ed.npcs } }) };
        fill(GL.designs.list); toast(t("gl.ed.design.saved", { name }));
      } catch (e) { toast(e.message, true); }
    };
    nameEl.onkeydown = (ev) => { if (ev.key === "Enter") mapPop.querySelector(".gledsave").click(); ev.stopPropagation(); };
  };
  // everything as at first (Sylfried, 2026-11-29: asked first; undone with Ctrl+Z): the world's blocks, 32 x 20, empty, no character
  box.querySelector(".gledreset").onclick = () => {
    if (!confirm(t("gl.ed.reset.confirm"))) return;
    keep();
    Object.assign(ed, { set: "world", w: 32, h: 20, cells: new Uint8Array(32 * 20).fill(E.base.world), npcs: [], sel: null, pasting: false });
    if (!E.sets[ed.set].includes(ed.block)) ed.block = E.sets[ed.set][0];
    shut(); build(); fit(); state(); swatch(); draw(); status();
  };
  mapBtn.onclick = () => { mapMenu(); if (open(mapPop, mapBtn)) mapPop.querySelector("input").focus(); };
  // the zoom: the bar, the wheel toward the pointer, 100 % in the middle
  const zoomAt = (z, px, py) => { const v = ed.view; z = Math.max(zMin, Math.min(zMax, z)); ed.view = { z, x: px - (px - v.x) * z / v.z, y: py - (py - v.y) * z / v.z }; draw(); };
  bar.oninput = () => { const [vw, vh] = size(), lo = Math.log(zMin), hi = Math.log(zMax); zoomAt(Math.exp(lo + (hi - lo) * +bar.value), vw / 2, vh / 2); };
  zv.onclick = () => { const [vw, vh] = size(); zoomAt(GL_MAP_Z, vw / 2, vh / 2); };
  box.onwheel = (ev) => { if (ev.target !== cv) return; const r = box.getBoundingClientRect(); wheelView(ev, (k) => zoomAt(ed.view.z * k, ev.clientX - r.left, ev.clientY - r.top), (dx, dy) => { ed.view.x += dx; ed.view.y += dy; draw(); }); };
  // the pointer on the map
  cv.oncontextmenu = (ev) => ev.preventDefault();
  cv.onpointerdown = (ev) => {
    shut();
    const at = cellAt(ev);
    if (ev.button === 1 || (ev.button === 0 && space)) { drag = { pan: true, x: ev.clientX, y: ev.clientY }; cv.setPointerCapture(ev.pointerId); box.classList.add("moving"); ev.preventDefault(); return; }
    if (ev.button === 2 || (ev.button === 0 && ed.tool === "pick")) {      // (the block under it, as RPG Maker's right button; a character: it)
      const i = inside(at) ? npcAt(at[0], at[1]) : -1;
      // (only what is unlocked: Sylfried, 2026-12-01)
      if (i >= 0) { if (glCharOwned(ed.npcs[i].model)) { ed.npc = ed.npcs[i].model; ed.dir = ed.npcs[i].dir; npcSwatch(); tool("npc"); } return; }
      const b = inside(at) ? ed.cells[at[1] * ed.w + at[0]] : -1;
      if (E.sets[ed.set].includes(b) && glTileOwned(b)) { ed.block = b; swatch(); if (["erase", "select", "npc", "pick"].includes(ed.tool)) tool("pencil"); }
      return;
    }
    if (ev.button === 0 && ed.tool === "npc") {               // (a character put there, or the one there replaced)
      if (!inside(at)) return;
      keep();
      const i = npcAt(at[0], at[1]), n = { model: ed.npc, x: at[0], y: at[1], dir: ed.dir };
      if (i >= 0) ed.npcs[i] = n; else ed.npcs.push(n);
      draw(); status();
      return;
    }
    if (ev.button === 0 && ed.tool === "erase" && inside(at) && npcAt(at[0], at[1]) >= 0) { keep(); ed.npcs.splice(npcAt(at[0], at[1]), 1); draw(); status(); return; }
    if (ev.button !== 0) return;
    if (ed.pasting && ed.clip) {
      keep();
      const { w, h, cells } = ed.clip;
      for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) put(at[0] + x, at[1] + y, cells[y * w + x]);
      touch(at[0], at[1], at[0] + w - 1, at[1] + h - 1);
      ed.pasting = false; ed.sel = clampRect([at[0], at[1], at[0] + w - 1, at[1] + h - 1]);
      if (ed.sel[0] > ed.sel[2] || ed.sel[1] > ed.sel[3]) ed.sel = null;
      tool("select"); state(); status();
      return;
    }
    cv.setPointerCapture(ev.pointerId);
    const T = ed.tool;
    if (T === "fill") { if (inside(at) && ed.cells[at[1] * ed.w + at[0]] !== ed.block) { keep(); bucket(at, ed.block); draw(); status(); } return; }
    drag = { tool: T, from: at, to: at, last: at, kept: false };
    if (T === "pencil" || T === "erase") {
      const b = T === "erase" ? E.base[ed.set] : ed.block;
      if (inside(at)) { keep(); drag.kept = true; put(at[0], at[1], b); touch(at[0], at[1], at[0], at[1]); }
    }
    draw();
  };
  cv.onpointermove = (ev) => {
    if (drag && drag.pan) { ed.view.x += ev.clientX - drag.x; ed.view.y += ev.clientY - drag.y; drag.x = ev.clientX; drag.y = ev.clientY; draw(); return; }
    const at = cellAt(ev);
    const moved = !hover || hover[0] !== at[0] || hover[1] !== at[1];
    hover = at;
    if (drag && (drag.tool === "pencil" || drag.tool === "erase")) {
      const b = drag.tool === "erase" ? E.base[ed.set] : ed.block;
      line(drag.last, at, (x, y) => { if (!inside([x, y])) return; if (!drag.kept) { keep(); drag.kept = true; } put(x, y, b); touch(x, y, x, y); });
      drag.last = at;
    } else if (drag) drag.to = at;
    if (moved || drag) { draw(); status(); }
  };
  cv.onpointerup = cv.onpointercancel = (ev) => {
    const d = drag;
    drag = null; box.classList.remove("moving");
    if (!d || d.pan || ev.type === "pointercancel") { draw(); return; }
    if (d.tool === "rect") { const r = clampRect(norm(d.from, d.to)); if (r[0] <= r[2] && r[1] <= r[3]) { keep(); fillRect(r, ed.block); } }
    if (d.tool === "select") {
      const r = clampRect(norm(d.from, d.to));
      ed.sel = (d.from[0] === d.to[0] && d.from[1] === d.to[1] && ed.sel) || r[0] > r[2] || r[1] > r[3] ? null : r;      // (a click: no selection)
      state();
    }
    draw(); status();
  };
  cv.onpointerleave = () => { if (!drag) { hover = null; draw(); status(); } };
  // the keys (while the editor is shown and nothing is typed)
  GL.edKeys = (ev) => {
    if (ev.type === "keyup") { if (ev.key !== " ") return false; space = false; box.classList.remove("panning"); return true; }
    const k = ev.key.toLowerCase(), ctrl = ev.ctrlKey || ev.metaKey;
    if (ctrl && k === "z" && !ev.shiftKey) acts.undo();
    else if (ctrl && (k === "y" || (k === "z" && ev.shiftKey))) acts.redo();
    else if (ctrl && k === "c") copy();
    else if (ctrl && k === "x") cut();
    else if (ctrl && k === "v") paste();
    else if (ctrl) return false;
    else if ((ev.key === "Delete" || ev.key === "Backspace") && ed.sel) erase();
    else if (ev.key === "Escape" && (ed.pasting || ed.sel || !pal.hidden || !mapPop.hidden)) { if (!pal.hidden || !mapPop.hidden) shut(); else if (ed.pasting) ed.pasting = false; else { ed.sel = null; state(); } draw(); }
    else if (k >= "1" && k <= String(GL_ED_TOOLS.length) && k.length === 1) tool(GL_ED_TOOLS[+k - 1][0]);
    else if (k === "g") toggleGrid();
    else if (k === "+" || k === "=" || k === "-" || k === "0") { const [vw, vh] = size(); zoomAt(k === "0" ? GL_MAP_Z : ed.view.z * (k === "-" ? 1 / 1.2 : 1.2), vw / 2, vh / 2); }
    else if (ev.key === " ") { if (!ev.repeat) { space = true; box.classList.add("panning"); draw(); } }
    else return false;
    return true;
  };
  GL.edShut = (ev) => { if (!ev.target.closest || !ev.target.closest(".gledpal, .gledmap, .gledpick, .gledmapbtn, .glexport")) shut(); };
  if (!GL.edDoc) { GL.edDoc = true; document.addEventListener("pointerdown", (ev) => { if (GL.edShut && $("gl-grid") && $("gl-grid").classList.contains("gledit")) GL.edShut(ev); }); }
  if (GL.edResize) GL.edResize.disconnect();
  GL.edResize = new ResizeObserver(() => { if (cv.isConnected) draw(); else GL.edResize.disconnect(); });
  GL.edResize.observe(box);
  clearInterval(GL.edTimer);
  GL.edTimer = setInterval(() => { if (!cv.isConnected) { clearInterval(GL.edTimer); return; } if (ed.npcs.length && !drag) draw(); }, 16000 / (GL.data.fps || 60));
  build();
  if (!ed.view || fresh) fit();
  ed.pasting = false;
  swatch(); npcSwatch(); state(); draw(); status();
  if (fresh) animateIn(box, 0);
}

// --- Bonus's points (Sylfried, 2026-11-29; hub/bonus.py): the game's achievements give them, its bonuses cost them, all of
// the first paying for all of the second. Named after the game and its platform (2026-12-02, hub/bonus.py POINTS_NAMES):
// DW1N (Dragon Warrior, NES), DQ1F (Dragon Quest, Famicom), DQ4M (Dragon Quest IV, mobile). What playing opens stays free;
// the hub's "Unlock everything" opens the bonuses too. ---
const GL_BONUS_OF = { tiles: "designer", quiz: "quiz", maps: "maps", jukebox: "jukebox", monsters: "glossary" };
const glPointsName = () => (GL.bonus && GL.bonus.points_name) || "";
// a bonus's tab (unlocked: all of that tab open), the tabs that something unlocks
const GL_TAB_OF = { designer: "tiles", battles: "monsters", glossary: "monsters", jukebox: "jukebox", tile: "tiles", char: "tiles", maps: "maps", journal: "journal",
  map: "maps", enemy: "monsters", item: "items", drop: "monsters", music: "jukebox", sound: "jukebox", quiz: "quiz", ach: "achievements" };
// what is not open yet says it is to buy (Sylfried, 2026-11-29): its tooltip, then its price; an achievement and a
// journal's step "revealed" (2026-12-02)
const glBuyLabel = (b) => (PRD ? t(/^(enemy|item)\./.test(b) ? "bonus.unlock" : "bonus.unveil") : t(/^(ach|journal)\./.test(b) ? "bonus.reveal" : "bonus.buy", { price: GL.bonus.prices[b], p: glPointsName() }));
// its tag (Sylfried, 2026-12-07: what is to buy told apart at a glance from what is open): a lock and its price where what is
// open shows its own facts; greyed while the points left do not pay it
const glTag = (b) => (GL.bonus && GL.bonus.prices[b] ? `<span class="gltag${GL.bonus.left < GL.bonus.prices[b] ? " short" : ""}">${glIcon(GL_LOCK_ICON, 12)}${esc(GL.bonus.prices[b] + " " + glPointsName())}</span>` : "");
const glBuyHint = (b, what) => (GL.bonus && GL.bonus.prices[b] ? what + "\n" + glBuyLabel(b) : what);
const GL_UNLOCKS = ["achievements", "maps", "monsters", "jukebox", "tiles", "journal", "quiz"];
// (the published edition, his rule of 2026-12-17: the button of each tab says what it does, and undoes it; what is revealed one
// by one (an achievement, the journal's next step) kept with the tabs opened, hidden again with them)
const GL_PRD_UNLOCK = { achievements: ["bonus.unveil.all", "bonus.hide.all"], journal: ["bonus.unveil.all", "bonus.hide.all"], jukebox: ["bonus.unveil.all", "bonus.hide.all"],
  maps: ["unlock.free", "unlock.free.reset"] };
// (the glossary's button: its items' or its monsters', each its own; the published journal's: its step revealed by hand, Sylfried, 2026-12-17)
const glUnlockTab = () => (GL.kind === "monsters" && glGloss() === "items" ? "items" : GL.kind);
const glUnlockOn = () => (PRD && GL.kind === "journal" ? !glJourChain().next && glJourChain().shown.length > 0 : unlocked(GL.key, glUnlockTab()));     // (the journal: every step to do revealed)
// What is revealed by hand comes in (.glreveal), and goes out the same way backwards before it is hidden again (.glveil; Sylfried,
// 2026-12-17). GL.came, while a tab is drawn again: a key's beginning (what was revealed), "*" (everything revealed by hand) or the keys
// (data-v) of what was just hidden again; byHand: shown only because it was revealed by hand.
GL.came = null;
const glCame = (b, byHand) => { const c = GL.came; return !!c && (c instanceof Set ? c.has(b) : typeof c === "function" ? c(b, byHand) : b.startsWith(c)); };
async function glOut(els) {
  els = [...els];
  GL.came = new Set(els.map((e) => e.dataset.v).filter(Boolean));
  if (!els.length) return;
  els.forEach((e) => { e.classList.remove("glreveal"); e.classList.add("glveil"); });
  await new Promise((done) => setTimeout(done, 450));     // (.glveil's length)
}
// one thing revealed by hand hidden again: it goes out, comes back hidden; `rest`: what stays revealed when it was revealed with its whole tab
async function glHide(b, rest) {
  await glOut(document.querySelectorAll(`#gl-grid [data-v="${b}"]`));
  const all = { ...((APP.settings && APP.settings.unlocked) || {}) }, mine = new Set(all[GL.key] || []), tab = GL_TAB_OF[b.split(".")[0]];
  mine.delete(b);
  if (mine.delete(tab)) rest.filter((x) => x !== b).forEach((x) => mine.add(x));
  all[GL.key] = [...mine];
  await saveSettings({ unlocked: all });
  GL.came = new Set([b]); glTabs(); glCards(false); GL.came = null;
}
async function glVeil(tab) {
  const all = { ...((APP.settings && APP.settings.unlocked) || {}) };
  all[GL.key] = (all[GL.key] || []).filter((x) => x !== tab && GL_TAB_OF[x.split(".")[0]] !== tab);
  await saveSettings({ unlocked: all });
}
const glOwned = (b) => GL.peek === b || unlocked(GL.key, GL_TAB_OF[b.split(".")[0]]) || (PRD && unlocked(GL.key, b)) || !GL.bonus || !(b in GL.bonus.prices) || !!GL.bonus.bought[b] || (GL.bonus.free || []).includes(b);   // (no price: not for sale, open: DQ IV's tabs)
// (a map not explored, an achievement hidden: not named; once bought, named as it is shown: Sylfried, 2026-12-01)
function glBonusName(b, named) {
  const [kind, n] = b.split("."), D = GL.data || {};
  if (kind === "journal") return !n ? t("bonus.journal") : named ? glJourText(n) : t("bonus.journal.step");
  if (kind === "quiz" && n) return t("gl.quiz." + n);
  if (!named) return t("bonus." + (GL_FREE.has(kind) ? kind : b));     // (one of many: what it is, not which)
  const model = (kind === "enemy" || kind === "map") && (D.models || []).find((x) => x.kind === (kind === "map" ? "maps" : "monsters") && String(x.n) === n);   // (a map: DQ IV's)
  const map = kind === "map" && D.maps && glMapByNumber(+n);
  const track = (kind === "music" || kind === "sound") && GL.tracks && typeof jbBonus === "function" && GL.tracks.list.find((x) => jbBonus(x) === b);
  const ach = kind === "ach" && GL.bonus && GL.bonus.achievements.find((x) => x.id === n);
  const of = kind === "drop" && (D.models || []).find((x) => (x.kind === "monsters" || x.kind === "forms") && String(x.n) === n);    // (a monster's drop: its item)
  const item = GL.data && (kind === "item" ? glItemOf(+n) : of && of.drop && glItemOf(of.drop));
  return model ? glName(model) : map ? glMapName(map) : track ? jbName(track, GL.key) : ach ? ach.name : item && item.name ? item.name : glBonusName(b, false);
}
const GL_LOCK_ICON = "M7 10V7a5 5 0 0 1 10 0v3M5 10h14v11H5z";
// the points' icon (Sylfried, 2026-12-01: the game's own): its first monster, the slime, as the game draws it (DQ IV: the first
// frame of its battles); a star until the game is read
function glPointsIcon() {
  const ms = (GL.data && GL.data.models) || [], m = ms.find((x) => x.id === "monster.00") || ms.find((x) => x.kind === "monsters" && x.n === 0);
  if (m && m.atlas && !m._atlas) (m._asked ||= glAtlases({ models: [m] }).then(() => { glPoints(); if (GL.kind === "achievements") glCards(false); }));     // (its picture: drawn again with it)
  if (!m || (m.atlas && !m._atlas)) return glIcon(GL_STAR, 15);
  if (!m._icon) {
    const img = glImage({ ...m, at: null, _img: null }, 0), w = img.width;                                   // (without its battle's scenery)
    let [x0, y0, x1, y1] = [w, img.height, -1, -1];
    for (let i = 0; i < w * img.height; i++) if (img.data[4 * i + 3]) { const x = i % w, y = Math.floor(i / w); x0 = Math.min(x0, x); y0 = Math.min(y0, y); x1 = Math.max(x1, x); y1 = Math.max(y1, y); }
    const cv = document.createElement("canvas");
    cv.width = Math.max(1, x1 - x0 + 1); cv.height = Math.max(1, y1 - y0 + 1); cv.getContext("2d").putImageData(img, -x0, -y0);
    m._icon = cv.toDataURL();
  }
  return `<img class="glptsico ok${m.atlas ? " soft" : ""}" src="${m._icon}" alt="">`;     // (shown at once: no fade each time it is drawn again, 2026-12-18)
}
const GL_STAR = "M12 2.5l2.9 6 6.6.9-4.8 4.6 1.2 6.5L12 17.4 6.1 20.5l1.2-6.5L2.5 9.4l6.6-.9z";
function glPoints() {
  glSpDraw();
  const el = $("gl-points"), B = GL.bonus, g = GL.games && GL.games.find((x) => x.key === GL.key);
  if (!el) return;
  el.hidden = !B && !(g && g.ready);                        // (a game with points: always there, "…" while they are read)
  if (!B) { el.dataset.html = ""; el.innerHTML = `${glPointsIcon()}<b>…</b>`; el.title = ""; return; }
  const html = `${glPointsIcon()}<b>${B.left}</b> ${esc(glPointsName())}`;
  if (el.dataset.html !== html) { el.dataset.html = html; el.innerHTML = html; }     // (drawn again only when it changed: no flicker)
  el.title = tx("bonus.points.title", { earned: B.earned, spent: B.spent, p: glPointsName() });
  el.onclick = glHistory;
}
// The points' history (Sylfried, 2026-12-07: clicking them): what gave them and what they paid, when, the newest first
// (hub/bonus.py history; before it was kept: what each came to, undated)
async function glHistory() {
  const [platform, game] = GL.key.split("/"), p = glPointsName();
  let h;
  try { h = await api("bonus_history", { platform, game, lang: LANG }); } catch (e) { toast(e.message, true); return; }
  const when = (at) => (at == null ? t("hist.before") : new Date(at * 1000).toLocaleString(LANG, { dateStyle: "short", timeStyle: "short" }));
  const ach = (id) => ((GL.bonus && GL.bonus.achievements.find((a) => a.id === id)) || {}).name || id;
  const what = (e) => (e.kind === "ach" ? t("hist.ach", { name: ach(e.id) }) : e.kind === "buy" ? t("hist.buy", { name: glBonusName(e.id, true) }) : t("hist." + e.kind));
  const rows = h.entries.map((e) => `<tr><td class="muted small">${esc(when(e.at))}</td><td>${esc(what(e))}</td><td class="hpts${e.points < 0 ? " minus" : ""}">${e.points > 0 ? "+" : ""}${e.points}</td></tr>`).join("");
  modal(`<h2 class="t h2">${esc(t("hist.title"))}</h2><p class="muted">${esc(tx("hist.sum", { earned: h.earned, spent: h.spent, left: h.left, p }))}</p>
    ${rows ? `<div class="histbox"><table class="simple hist">${rows}</table></div>` : `<p class="muted">${esc(t("hist.none"))}</p>`}`, "wide");
}
// The game's whole progression back to zero (Sylfried, 2026-12-05: from Reset after the tabs, its explanation first): its
// achievements and points, what they bought, what playing unlocked, the tabs opened by hand, in the hub as in the game.
function glReset() {
  const B = GL.bonus, p = glPointsName(), g = GL.lib && GL.lib.platforms.flatMap((x) => x.games).find((x) => x.key === GL.key);
  if (!B) return;
  const items = ["ach", "points", "seen", "open"].map((k) => `<li>${esc(t("gl.reset." + k, { p, all: t("unlock.all") }))}</li>`).join("");
  const box = modal(`<h2 class="t h2">${esc(t("gl.ach.reset"))}</h2><p class="muted">${esc(g ? listTitle(g) + " · " + g.edition : "").replace(/ · $/, "")}</p>
    <p>${esc(t("gl.reset.what"))}</p><ul class="resetlist">${items}</ul>
    <p class="muted small">${esc(t("gl.reset.keep"))}</p><p class="resetwarn"><b>${esc(t("gl.reset.warn"))}</b></p>`, "ask reset");
  const close = box.querySelector("[data-close]"), ok = document.createElement("button");
  ok.type = "button"; ok.className = "btn btn-a danger"; ok.innerHTML = key("A") + esc(t("gl.reset"));
  close.innerHTML = key("B") + esc(t("cancel"));
  close.after(ok); close.focus(); ok.disabled = true; ok.classList.add("fillwait");
  setTimeout(() => { ok.disabled = false; ok.classList.remove("fillwait"); }, 3000);     // (Sylfried, 2026-12-07: confirmable after 3 seconds; 12-17: the button filling meanwhile)
  ok.onclick = async () => {
    box.remove();
    const [platform, game] = GL.key.split("/");
    try {
      GL.bonus = await api("bonus_reset", { platform, game, lang: LANG });
      [GL.seen, GL.viewed] = await Promise.all([api("progress_seen", { platform, game }), api("progress_viewed", { platform, game })]);
      if (JB.key === GL.key) { JB.seen = GL.seen; JB.viewed = GL.viewed; }
      const all = { ...((APP.settings && APP.settings.unlocked) || {}) };
      if (all[GL.key]) { delete all[GL.key]; await saveSettings({ unlocked: all }); }
      toast(t("gl.ach.reset.done"));
    } catch (e) { toast(e.message, true); return; }
    glTabs(); glCards(false);
  };
}
// (then: once bought, before the tab is drawn again; always asked first (Sylfried, 2026-12-02): what it is, the points
// now, its price, the points left, and whether playing opens it too: the GL_FREE kinds; in a small square window, his
// request the same evening)
const GL_FREE = new Set(["map", "enemy", "item", "drop", "music", "sound", "tile", "char", "ach"]);
function glAsk(b) {
  const B = GL.bonus, price = B.prices[b], p = glPointsName();
  return new Promise((done) => {
    const box = modal(`<h2 class="t h2">${esc(glBonusName(b))}</h2>
      <p>${esc(t("bonus.ask.points", { n: B.left, p }))}<br>${esc(t("bonus.ask.price", { price, p }))}<br><b>${esc(t("bonus.ask.left", { n: B.left - price, p }))}</b></p>
      ${GL_FREE.has(b.split(".")[0]) ? `<p class="muted small">${esc(t("bonus.ask.free"))}</p>` : ""}`, "ask");
    const close = box.querySelector("[data-close]"), ok = document.createElement("button");
    const answer = (yes) => { box.remove(); done(yes); };
    ok.type = "button"; ok.className = "btn btn-a"; ok.innerHTML = key("A") + esc(glBuyLabel(b));
    close.innerHTML = key("B") + esc(t("cancel"));
    close.after(ok); ok.focus();
    ok.onclick = () => answer(true); close.onclick = () => answer(false);
    box.onclick = (ev) => { if (ev.target === box) answer(false); };
  });
}
async function glBuy(b, then) {
  const B = GL.bonus, price = B.prices[b], name = glBonusName(b), p = glPointsName();
  if (PRD) {                                                 // (the published edition: nothing to buy, an achievement or a journal's step revealed at once)
    if (/^(ach|journal|enemy|item|music|sound)\./.test(b)) {
      await glOut(document.querySelectorAll(`#gl-grid [data-v="${b}"]`));     // (what changes goes out first, as when hidden again)
      await setUnlocked(GL.key, b, true); GL.came = new Set([b]); if (then) then(); glTabs(); glCards(false); GL.came = null;
    }
    return;
  }
  if (B.left < price) { toast(t("bonus.short", { n: price - B.left, p, name }), true); return; }
  if (!(await glAsk(b))) return;
  const [platform, game] = GL.key.split("/");
  try {
    GL.bonus = await api("bonus_buy", { platform, game, lang: LANG, bonus: b });
    if (b === "glossary") store("hub.gallery.glossary", "items");     // (bought: its items first)
    toast(t("bonus.bought", { name: glBonusName(b, true) }));
  } catch (e) { toast(e.message, true); return; }
  if (then) then();
  glTabs(); glCards(false);
}
// what a bonus not bought shows: its name, what it is, its price, the points left
function glShopCard(b) {
  const B = GL.bonus, price = B.prices[b], p = glPointsName(), can = B.left >= price;
  return `<div class="glshop panel"><div class="glshopicon">${glIcon(GL_LOCK_ICON, 30)}</div>
    <h3>${esc(glBonusName(b))}</h3><p class="muted">${esc(t("bonus." + b.split(".")[0] + ".desc"))}</p>
    <button type="button" class="btn btn-a glbuy" data-b="${esc(b)}"${can ? "" : " aria-disabled=\"true\""}>${esc(glBuyLabel(b))}</button>
    <p class="muted small">${esc(can ? t("bonus.left", { n: B.left, p }) : t("bonus.short", { n: price - B.left, p, name: glBonusName(b) }))}</p></div>`;
}
const glShopBar = (b, named = true, desc = "bonus." + b.split(".")[0] + ".desc") => `<div class="glshopbar${named ? "" : " inline"}">${glIcon(GL_LOCK_ICON, 16)}<span>${named ? esc(glBonusName(b)) + " · " : ""}${esc(t(desc))}</span><button type="button" class="btn small glbuy" data-b="${esc(b)}">${esc(glBuyLabel(b))}</button></div>`;
const glShopBind = (box) => box.querySelectorAll(".glbuy").forEach((x) => (x.onclick = (ev) => { ev.stopPropagation(); glBuy(x.dataset.b); }));

// The achievements (the port's, hub/bonus.py): done or not, their points, those counted as they go (every enemy, every
// item); the new ones marked until seen here; one obtained in an adventure where a cheat was used: dashed, no points,
// its points still to win; until the game is finished once, the name and text of those not obtained hidden, each one's
// to buy for half its points (Sylfried, 2026-11-29: hub/bonus.py "ach.<id>"). (The progression's reset: Reset after the tabs.)
const GL_TROPHY = `<svg width="20" height="20" viewBox="0 0 24 24" aria-hidden="true"><path class="cup" d="M7 4h10v5a5 5 0 0 1-10 0z"/><path class="frame" d="M7 4h10v5a5 5 0 0 1-10 0V4zM17 5h3v2a3 3 0 0 1-3 3M7 5H4v2a3 3 0 0 0 3 3M12 14v4M8 21h8M9 18h6" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>`;
function glAchievements(fresh) {
  const box = $("gl-grid"), B = GL.bonus, p = glPointsName();
  box.onwheel = box.onpointerdown = box.onpointermove = box.onpointerup = box.onpointercancel = box.ondblclick = null;
  box.style.backgroundImage = "";
  const viewed = new Set((GL.viewed && GL.viewed.achievements) || []);      // (no summary above: no limit to the points any more, Sylfried, 2026-11-29)
  const date = (s) => new Date(s * 1000).toLocaleDateString(LANG);
  const card = (a) => {
      const fresh_ = a.done && !viewed.has(a.id), bar = a.progress && !a.done ? `<span class="pbar"><i style="width:${(100 * a.progress[0] / a.progress[1]).toFixed(1)}%"></i></span><span class="muted small">${a.progress[0]}/${a.progress[1]}</span>` : "";
      // four looks (Sylfried, 2026-12-01): hidden (a lock, "???"), known not obtained (an empty trophy, greyed), obtained without
      // points (a cheat: the trophy half filled, dashed, "no points"), obtained (the trophy filled, in the accent)
      const b = "ach." + a.id, got = a.done || a.unearned, hidden = !got && !glOwned(b);
      const look = a.done ? "done" : a.unearned ? "free" : hidden ? "hid" : "todo";
      const byHand = PRD && look === "todo" && !(B.free || []).includes(b);     // (revealed in the hub: hidden again by its button, Sylfried, 2026-12-17)
      const click = PRD && (look === "hid" || byHand) ? ` data-click="${look === "hid" ? "show" : "hide"}" title="${esc(t(look === "hid" ? "bonus.unveil" : "bonus.hide"))}"` : "";     // (a click reveals it or hides it again, Sylfried, 2026-12-18)
      return `<li class="${look === "hid" ? "todo hid" : look}${fresh_ ? " fresh" : ""}${glCame(b, byHand) ? " glreveal" : ""}${byHand ? " glmanual" : ""}" data-v="${esc(b)}"${click}><span class="glachicon">${look === "hid" ? glIcon("M7 10V7a5 5 0 0 1 10 0v3M5 10h14v11H5z", 18) : GL_TROPHY}</span>
        <span class="glachtext">${hidden ? `<b${PRD ? "" : ` class="mystery"`}>${esc(PRD ? a.name : "???")}</b>${PRD ? `<span class="muted small mystery">???</span>` : `<span class="glachrow"><button type="button" class="btn small glbuy" data-b="${esc("ach." + a.id)}">${esc(glBuyLabel("ach." + a.id))}</button></span>`}` : `<b>${esc(a.name)}</b><span class="muted small">${esc(a.desc)}</span>`}${bar}</span>
        <span class="glachpts"><span class="n">${glPointsIcon()}${a.points} ${esc(p)}</span>${a.done ? `<span class="muted small">${esc(date(a.done))}</span>` : a.unearned ? `<span class="muted small">${esc(t("gl.ach.unearned"))}</span>` : ""}</span>${fresh_ ? newBadge() : ""}</li>`;
    };
  // by section (Sylfried, 2026-12-08: hub/bonus.py "section", the ports' SECTIONS), each with what is done of it
  const name = (s) => { const [k, n] = s.split("_"); return t("gl.ach.s." + k, { n }); };
  box.innerHTML = [...new Set(B.achievements.map((a) => a.section))].map((s) => {
    const all = B.achievements.filter((a) => a.section === s), shown = all.filter((a) => glShows(a.done || a.unearned));
    return shown.length ? `<section class="glachsec"><h3 class="glgroup">${esc(name(s))}<span class="jcount">${all.filter((a) => a.done).length}/${all.length}</span></h3><ol class="glach">${shown.map(card).join("")}</ol></section>` : "";
  }).join("");
  box.style.removeProperty("--achh");                       // (every card as tall as the tallest, revealed or not: Sylfried, 2026-12-17)
  box.style.setProperty("--achh", Math.max(0, ...[...box.querySelectorAll(".glach li")].map((li) => li.offsetHeight)) + "px");
  glShopBind(box);
  box.querySelectorAll(".glach li[data-click]").forEach((li) => (li.onclick = () => (li.dataset.click === "show" ? glBuy(li.dataset.v) : glHide(li.dataset.v, B.achievements.map((a) => "ach." + a.id)))));
  const unseen = B.achievements.filter((a) => a.done && !viewed.has(a.id)).map((a) => a.id);
  if (unseen.length) {                                       // (seen now: their mark stays until the tab is left)
    const [platform, game] = GL.key.split("/");
    api("progress_view", { platform, game, kind: "achievements", ids: unseen }).then((v) => { GL.viewed = v; glTabs(); }).catch(() => {});
  }
  if (fresh) animateIn(box, 0);
}

// a speedrun's time (the Play tab's best times: library.js): h:mm:ss.d
function glClock(sec) {
  const s = Math.max(0, sec), whole = Math.floor(s), h = Math.floor(whole / 3600), m = Math.floor(whole / 60) % 60, r = whole % 60;
  const two = (n) => String(n).padStart(2, "0");
  return `${h ? `${h}:${two(m)}` : m}:${two(r)}.${Math.floor(s * 10) % 10}`;
}

// The journal (Sylfried, 2026-12-07: the walkthrough becomes one; hub/bonus.py journal): an adventure's (the one played
// last, or the one chosen: its menu, kept in this browser), its next step (revealed for its price, bought again for each
// new step) and its history (bought once: the steps done, the newest first, when the port noted it); its texts
// gl.journal.<step> (done) and gl.journal.<step>.do (DQ IV's: gl.journal.dq4.*, 2026-12-08), the game's names in them (one not
// read, the game's files missing: "…"; DQ IV's items in lower case: a text begins with a capital).
// (the published journal, Sylfried, 2026-12-17: the steps still to do from the next one on, in order; those revealed by hand one after
// another (shown), and the one to reveal after them (next: its key))
function glJourChain(J) {
  J = J || (GL.jour && GL.jour.key === GL.key && GL.jour.data) || (GL.bonus && GL.bonus.journal);
  if (!J || !J.next) return { shown: [], next: null };
  const todo = J.steps.slice(J.steps.findIndex((s) => s.id === J.next)).filter((s) => !s.done && !s.passed), n = todo.findIndex((s) => !glOwned("journal." + s.id));
  return { shown: n < 0 ? todo : todo.slice(0, n), next: n < 0 ? null : "journal." + todo[n].id };
}
const glJourText = (k) => { const s = t(`${GL.bonus.journal_texts}.${k}`, GL.bonus.names).replace(/\{b\d{7}#\d+\}/g, "…"); return s[0].toUpperCase() + s.slice(1); };
async function glJournal(fresh) {
  const box = $("gl-grid"), key = GL.key, want = store("hub.gallery.journal." + key);
  const list = glLogs();
  let J = GL.bonus.journal;
  if (want && want !== J.adventure && list.some((a) => a.id === want)) {
    const [platform, game] = key.split("/");
    J = await api("bonus_journal", { platform, game, adventure: want }).catch((e) => { toast(e.message, true); return J; });
    if (GL.key !== key || GL.kind !== "journal") return;
  }
  const was = GL.jour && GL.jour.key === key ? GL.jour.data : null;
  GL.jour = J === GL.bonus.journal ? null : { key, data: J };
  if (JSON.stringify(was) !== JSON.stringify(GL.jour && GL.jour.data)) glTabs();
  box.onwheel = box.onpointerdown = box.onpointermove = box.onpointerup = box.onpointercancel = box.ondblclick = null;
  box.style.backgroundImage = "";
  const opt = (a) => `<option value="${esc(a.id)}"${a.id === J.adventure ? " selected" : ""}>${esc(glLogName(a))}</option>`;
  const menu = list.length > 1 || (list.length && !list.some((a) => a.id === J.adventure))
    ? `<select class="sel gljouradv" aria-label="${esc(t("gl.source"))}" title="${esc(t("gl.source"))}">${list.some((a) => a.id === J.adventure) ? "" : `<option selected disabled>…</option>`}${list.map(opt).join("")}</select>` : "";
  const adv = list.find((a) => a.id === J.adventure);
  const who = menu ? "" : !J.adventure ? t("gl.journal.none") : adv ? glLogName(adv) : "";
  const step = J.next && "journal." + J.next;
  const next = !J.next ? `<p>${esc(t("gl.journal.end"))}</p>`
    : glOwned(step) ? `<p class="glstep">${esc(glJourText(J.next + ".do"))}</p>`
    : glShopBar(step, false, "bonus.journal.step.desc");
  const done = J.steps.filter((s) => s.done).sort((a, b) => (b.at || 0) - (a.at || 0) || J.steps.indexOf(b) - J.steps.indexOf(a));     // (the newest first, the undated last)
  // (each step its number in the journal, and when it was done once the port noted it: Sylfried, 2026-12-17)
  const label = (s) => t("gl.journal.step", { n: J.steps.indexOf(s) + 1 }) + (s.at == null ? "" : " · " + new Date(s.at * 1000).toLocaleString(LANG, { dateStyle: "short", timeStyle: "short" }));
  const history = !glOwned("journal") ? glShopBar("journal", false)
    : done.length ? `<ol class="gljour">${done.map((s) => `<li><span class="muted small">${esc(label(s))}</span><span>${esc(glJourText(s.id))}</span></li>`).join("")}</ol>`
    : `<p class="muted">${esc(t("gl.journal.empty"))}</p>`;
  // (the published edition, Sylfried, 2026-12-17: one list, the newest at the top: the step to reveal after those revealed by hand (one
  // after another; the last one hidden again by its button), them, then the steps done, as the adventure goes)
  const C = glJourChain(J), last = C.shown[C.shown.length - 1], hid = C.next && J.steps.find((s) => "journal." + s.id === C.next);
  // (a click on the step to reveal reveals it, on the last one revealed hides it again: their tooltips say so, Sylfried, 2026-12-18)
  const steps = (hid ? [`<li class="glnext hid${glCame(C.next) || GL.came ? " glreveal" : ""}" data-v="${esc(C.next)}" data-click="show" title="${esc(t("bonus.unveil"))}"><span class="muted small">${esc(label(hid))}</span><span class="mystery">${GL_UNKNOWN}</span></li>`] : [])
    .concat(C.shown.slice().reverse().map((s) => { const b = "journal." + s.id; return `<li class="glnext glmanual${glCame(b, true) ? " glreveal" : ""}" data-v="${esc(b)}"${
      s === last ? ` data-click="hide" title="${esc(t("bonus.hide"))}"` : ""}><span class="muted small">${esc(label(s))}</span><span>${esc(glJourText(s.id + ".do"))}</span></li>`; }))
    .concat(done.map((s) => `<li><span class="muted small">${esc(label(s))}</span><span>${esc(glJourText(s.id))}</span></li>`));
  box.innerHTML = (menu || (who ? `<p class="muted small">${esc(who)}</p>` : "")) + (PRD
    ? (steps.length ? `<ol class="gljour glcards">${steps.join("")}</ol>` : `<p class="muted">${esc(t("gl.journal.empty"))}</p>`) + (J.next ? "" : `<p>${esc(t("gl.journal.end"))}</p>`)
    : `<section class="glsol"><h3>${esc(t("gl.journal.next"))}</h3>${next}</section><section class="glsol"><h3>${esc(t("gl.journal.history"))}</h3>${history}</section>`);
  glShopBind(box);
  box.querySelectorAll(".gljour li[data-click]").forEach((li) => (li.onclick = () => (li.dataset.click === "show" ? glBuy(li.dataset.v) : glHide(li.dataset.v, C.shown.map((s) => "journal." + s.id)))));
  const pick = box.querySelector(".gljouradv");
  if (pick) pick.onchange = () => { store("hub.gallery.journal." + key, pick.value); glJournal(false); };
  if (fresh) animateIn(box, 0);
}

// --- a message in the game's dialog window (Sylfried, 2026-11-29): written here, shown as the game shows its texts
// (its font, its window: 22 letters a line, 8 lines a window, the words not cut), page by page; played letter by letter
// at the game's speed with the beep of its texts; saved as an image (glDesignerExport). The window alone, or on the game's
// screen where the game puts its dialogs. Kept while the hub is open. ---
const GL_MSG = { cols: 22, rows: 8, win: [4, 18, 24, 10], screen: [32, 30], line: 1 };
// Dragon Quest (Famicom, Sylfried, 2026-11-29: its messages in Japanese): its window and its own letters (hub/gallery.py
// DQ_MESSAGE: 4 lines of 18, each under a row of marks), the kana as the game writes them: ゛ and ゜ above their letter, the
// katakana it lacks as hiragana (the small ones it lacks as large), the letters it has not left blank; its lines cut anywhere
// (no spaces between words)
const glMsgLayout = () => (GL.data && GL.data.maps && GL.data.maps.message) || GL_MSG;
const GL_KANA_SAME = { "＊": "*", "！": "!", "？": "?", "：": ":", "、": ",", "，": ",", "．": "。", "『": "「", "｢": "「", "　": " ", "‥": "…" };
function glKanaCells(text, font) {                          // -> [[letter, mark or null]]
  const out = [];
  for (let ch of text.normalize("NFC")) {
    ch = GL_KANA_SAME[ch] || ch;
    if ((ch === "゛" || ch === "゜") && out.length) { out[out.length - 1][1] = ch === "゛" ? "\u3099" : "\u309A"; continue; }
    if (font.letters[ch]) { out.push([ch, null]); continue; }                 // (ド: a letter of its own)
    const [base, mark] = [...ch.normalize("NFD")];
    let b = base;
    if (!font.letters[b] && b >= "ァ" && b <= "ヶ") b = String.fromCharCode(b.charCodeAt(0) - 0x60);
    if (!font.letters[b] && "ぁぃぅぇぉゎ".includes(b)) b = String.fromCharCode(b.charCodeAt(0) + 1);    // (the small ones it lacks: as large)
    if (!font.letters[b] && /[a-z]/.test(b)) b = b.toUpperCase();
    out.push([font.letters[b] ? b : " ", mark && font.marks[mark] ? mark : null]);
  }
  return out;
}
const glMsgLen = (line) => (Array.isArray(line) ? line.length : line.length);
function glMsgPages(text) {                                  // -> [[lines]], the words wrapped as the game wraps them
  const L = glMsgLayout(), lines = [];
  for (const para of text.replace(/\r/g, "").split("\n")) {
    if (L.font) {                                            // (Japanese: cut anywhere)
      const cells = glKanaCells(para, L.font);
      for (let i = 0; i < cells.length; i += L.cols) lines.push(cells.slice(i, i + L.cols));
      if (!cells.length) lines.push([]);
      continue;
    }
    let line = "";
    for (const word of para.split(/(\s+)/)) {
      if (!word) continue;
      if (/^\s+$/.test(word)) { if (line.length && line.length < L.cols) line += " "; continue; }
      let w = word;
      while (w.length > L.cols) { if (line.trim()) lines.push(line.trimEnd()); lines.push(w.slice(0, L.cols)); w = w.slice(L.cols); line = ""; }
      if ((line + w).length > L.cols) { lines.push(line.trimEnd()); line = w; } else line += w;
    }
    lines.push(line.trimEnd());
  }
  const pages = [];
  for (let i = 0; i < lines.length; i += L.rows) pages.push(lines.slice(i, i + L.rows));
  return pages.length ? pages : [[L.font ? [] : ""]];
}
// the game's screen behind the window (Sylfried, 2026-12-01: as the game shows it, 256 x 224, its window over the sprites):
// the Designer's map, a scene saved there or a map of the game (those unlocked), the view on the character (where the game
// draws the hero: the middle of the screen); the map's characters where the game starts them (a scene's where they were
// put); its chests and doors opened by a click; the character shown or not, his look and the way he faces chosen, moved by
// a click where he can walk (glMessages). -> {cv: the screen (256 x 240), at: [x, y] where the character is, w, h, cells,
// npcs} or null
const glDesignOf = (id) => (id && id.startsWith("design:") && GL.designs && GL.designs.key === GL.key ? GL.designs.list[id.slice(7)] : null);
const GL_MSG_EDITOR = "editor";
function glMsgScene(id) {
  const bytes = (b64) => Uint8Array.from(atob(b64), (c) => c.charCodeAt(0));
  if (id === GL_MSG_EDITOR) { const ed = glEd(); return { set: ed.set, w: ed.w, h: ed.h, cells: ed.cells.slice(), npcs: ed.npcs.map((n) => ({ ...n })), border: null }; }
  const D = glDesignOf(id);
  if (D) return { set: D.set, w: D.w, h: D.h, cells: bytes(D.cells), npcs: (D.npcs || []).map((n) => ({ ...n })), border: null };
  const m = id ? glMapOf(id) : null;
  if (!m) return null;
  return { set: m.set, w: m.w, h: m.h, cells: bytes(m.cells), npcs: (m.npcs || []).filter((n) => !n.when).map((n) => ({ model: n.model, x: n.x, y: n.y, dir: n.dir })),
           border: m.border, entry: m.entry, map: m };
}
// the blocks of the game's chests and doors (those its maps have there), opened by a click
function glMsgOpenable() {
  const M = GL.data.maps;
  if (!M._openable) {
    const chests = new Set(), doors = new Set();
    for (const m of M.groups.flatMap((g) => g.maps)) {
      const raw = atob(m.cells);
      for (const c of m.chests || []) chests.add(raw.charCodeAt(c.y * m.w + c.x));
      for (const c of m.doors || []) doors.add(raw.charCodeAt(c.y * m.w + c.x));
    }
    M._openable = new Set([...chests, ...doors].filter((b) => b !== M.opened));
  }
  return M._openable;
}
function glMsgBack(id, hero, opened) {
  const S0 = glMsgScene(id), L = glMsgLayout(), M = GL.data.maps, E = M.editor;
  if (!S0) return null;
  const { set, w, h, cells, npcs } = S0, imgs = glEdBlocks(set).imgs;
  for (const xy of opened || []) { const [x, y] = xy.split(",").map(Number); if (x < w && y < h) cells[y * w + x] = M.opened; }
  // (the world's water drawn with its shores toward the land, as the Designer draws it)
  const wet = (b) => E.wet.includes(b), dry = (x, y) => x >= 0 && y >= 0 && x < w && y < h && !wet(cells[y * w + x]);
  const block = (x, y) => {
    const b = cells[y * w + x];
    return set === "world" && b === E.water[0] ? E.water[(dry(x, y - 1) ? 1 : 0) + (dry(x - 1, y) ? 2 : 0) + (dry(x + 1, y) ? 4 : 0) + (dry(x, y + 1) ? 8 : 0)] : b;
  };
  const start = S0.entry || [w >> 1, h >> 1];
  const at = hero && hero.at && hero.at[0] < w && hero.at[1] < h ? hero.at : start, [x, y] = at;
  const cv = document.createElement("canvas"), g = cv.getContext("2d");
  cv.width = L.screen[0] * 8; cv.height = L.screen[1] * 8;
  const ox = 128 - x * 16, oy = 112 - y * 16;                 // (the hero's block at 128, 112: the game's)
  g.fillStyle = "#000"; g.fillRect(0, 0, cv.width, cv.height);
  for (let by = Math.floor(-oy / 16) - 1; by <= Math.ceil((cv.height - oy) / 16); by++) {
    for (let bx = Math.floor(-ox / 16) - 1; bx <= Math.ceil((cv.width - ox) / 16); bx++) {
      const inMap = bx >= 0 && by >= 0 && bx < w && by < h, b = inMap ? block(bx, by) : set === "world" ? E.water[0] : S0.border;
      if (b != null && b >= 0 && imgs[b]) g.putImageData(imgs[b], ox + bx * 16, oy + by * 16);
    }
  }
  const models = new Map(GL.data.models.map((m) => [m.id, m]));
  const put = (id_, nx, ny, d) => { const model = models.get(id_); if (model) g.drawImage(glSpriteCv(model, glNpcFrame({ model, d }, 0)), ox + nx * 16, oy + ny * 16); };
  const shown = !hero || hero.show !== false;
  for (const n of npcs) if (!(shown && n.x === x && n.y === y)) put(n.model, n.x, n.y, GL_DIRS[n.dir] ?? 2);
  if (shown) put((hero && hero.model) || "hero", x, y, GL_DIRS[(hero && hero.dir) || "down"] ?? 2);
  return { cv, at, w, h, cells, npcs };
}
// the scenes saved in the Designer (hub/gallery.py designs), read once a game
async function glDesigns(fresh) {
  if (fresh || !GL.designs || GL.designs.key !== GL.key) {
    const [platform, game] = GL.key.split("/");
    try { GL.designs = { key: GL.key, list: await api("designs", { platform, game }) }; } catch (e) { GL.designs = { key: GL.key, list: {} }; }
  }
  return GL.designs.list;
}
// a letter of Dragon Quest's font (8 x 8, its colours other than 0 in the window's white), drawn k pixels a pixel
function glGlyph(b64) {
  GL.glyphs = GL.glyphs || new Map();
  let cv = GL.glyphs.get(b64);
  if (!cv) {
    const px = Uint8Array.from(atob(b64), (c) => c.charCodeAt(0));
    cv = document.createElement("canvas"); cv.width = cv.height = 8;
    const g = cv.getContext("2d"), img = g.createImageData(8, 8);
    px.forEach((v, i) => { if (v) img.data.set([0xFC, 0xFC, 0xFC, 255], i * 4); });
    g.putImageData(img, 0, 0);
    GL.glyphs.set(b64, cv);
  }
  return cv;
}
// (the game's screen as a television showed it, Sylfried, 2026-12-01: its lines 8 to 231, as the port shows it)
const GL_MSG_CROP = 8;
function glMsgDraw(lines, screen, shown, k = 1, back = null) {   // -> a canvas, k pixels a pixel of the game (its letters drawn at that size: sharp)
  const L = glMsgLayout(), [c, r, w, h] = L.win, W = (screen ? L.screen[0] : w) * 8, H = screen ? L.screen[1] * 8 - 2 * GL_MSG_CROP : h * 8;
  const cv = document.createElement("canvas"), g = cv.getContext("2d");
  cv.width = W * k; cv.height = H * k;
  g.fillStyle = "#000"; g.fillRect(0, 0, cv.width, cv.height);
  if (screen && back) { g.imageSmoothingEnabled = false; g.drawImage(back, 0, -GL_MSG_CROP * k, back.width * k, back.height * k); g.fillStyle = "#000"; g.fillRect(c * 8 * k, (r * 8 - GL_MSG_CROP) * k, w * 8 * k, h * 8 * k); }
  const ox = screen ? c * 8 : 0, oy = screen ? r * 8 - GL_MSG_CROP : 0, ww = w * 8, hh = h * 8;
  const px = (x, y, pw, ph) => g.fillRect((ox + x) * k, (oy + y) * k, pw * k, ph * k);
  // the frame: a line of 2 pixels a pixel inside, its corners rounded (the game's border tiles)
  g.fillStyle = "#FCFCFC";
  px(3, 1, ww - 6, 2); px(3, hh - 3, ww - 6, 2); px(1, 3, 2, hh - 6); px(ww - 3, 3, 2, hh - 6);
  for (const [x, y] of [[2, 2], [ww - 3, 2], [2, hh - 3], [ww - 3, hh - 3]]) px(x, y, 1, 1);
  let left = shown == null ? Infinity : shown;
  if (L.font) {                                              // (Dragon Quest: its letters, a row of marks above each line)
    g.imageSmoothingEnabled = false;
    lines.forEach((line, i) => line.forEach(([ch, mark], j) => {
      if (left-- <= 0) return;
      const x = (ox + 8 + j * 8) * k, y = (oy + 8 * (L.line * (i + 1))) * k;
      g.drawImage(glGlyph(L.font.letters[ch]), x, y, 8 * k, 8 * k);
      if (mark) g.drawImage(glGlyph(L.font.marks[mark]), x, y - 8 * k, 8 * k, 8 * k);
    }));
    return cv;
  }
  g.font = `${8 * k}px "gf-nes"`; g.textBaseline = "top";
  lines.forEach((line, i) => {
    [...line].forEach((ch, j) => { if (left-- > 0) g.fillText(ch, (ox + 8 + j * 8) * k, (oy + 8 + i * 8) * k); });
  });
  return cv;
}
// the Designer's two parts (Sylfried, 2026-12-01: the messages one of them): the map, the message over it
const glEdMode = () => (GL.data && GL.data.maps && GL.data.maps.editor && glEd().mode) || "map";
const glEdModes = () => `<div class="opts gledmodes" role="radiogroup" aria-label="${esc(t("gl.tiles"))}">${["map", "message"].map((k) =>
  `<button type="button" role="radio" class="opt" data-mode="${k}" aria-checked="${glEdMode() === k}">${esc(t("gl.ed.mode." + k))}</button>`).join("")}</div>`;
function glEdModesBind(box) {
  box.querySelectorAll("[data-mode]").forEach((b) => (b.onclick = () => { if (glEdMode() === b.dataset.mode) return; glEd().mode = b.dataset.mode; glShow(); }));
}
// the Designer's characters (Sylfried, 2026-12-01): loaded once in the game, or bought (5 points each), all of them once the
// game is finished (hub/bonus.py: char.<model>); its blocks the same (tile.<block>)
const glCharOwned = (id) => glOwned("char." + id);
const glTileOwned = (b) => glOwned("tile." + b);
// the exports (Sylfried, 2026-12-01): everything (the game's screen, the message over it), the map alone, the message alone
function glDesignerExport(anchor, parts, folder) {         // (folder: every part saved, together in a folder of their own)
  const f = store("hub.bonus.format") || "png", sc = +(store("hub.bonus.scale") || 3), what = parts.find((x) => x.id === store("hub.designer.export")) || parts[0];
  const { pop, close } = glPopover(anchor, "glexport", `${parts.length > 1 && !folder ? `<label class="field"><span class="lbl">${esc(t("gl.ed.export.what"))}</span><select class="sel" data-k="w">${parts.map((x) => `<option value="${x.id}"${x === what ? " selected" : ""}>${esc(t("gl.ed.export." + x.id))}</option>`).join("")}</select></label>` : ""}
    <label class="field"><span class="lbl">${esc(t("bonus.format"))}</span><select class="sel" data-k="f">${GL_FORMATS.map((x) => `<option value="${x}"${x === f ? " selected" : ""}>${x.toUpperCase()}</option>`).join("")}</select></label>
    <label class="field"><span class="lbl">${esc(t("bonus.scale"))}</span><select class="sel" data-k="s">${[1, 2, 3, 4, 6, 8].map((x) => `<option value="${x}"${x === sc ? " selected" : ""}>×${x}</option>`).join("")}</select></label>
    <div class="row-wrap"><button type="button" class="btn btn-a small" data-k="go">${esc(t("bonus.save"))}</button><button type="button" class="btn small ghost" data-k="dir">${esc(t("bonus.folder"))}</button></div>`);
  pop.querySelector('[data-k="go"]').onclick = async () => {
    const w = pop.querySelector('[data-k="w"]'), part = (w && parts.find((x) => x.id === w.value)) || parts[0], fmt = pop.querySelector('[data-k="f"]').value, k = +pop.querySelector('[data-k="s"]').value;
    store("hub.bonus.format", fmt); store("hub.bonus.scale", k); if (w) store("hub.designer.export", part.id);
    close();
    try {
      let r2 = null;
      for (const x of folder ? parts : [part]) r2 = await api("save_image", { name: x.name, data: x.render(k).toDataURL("image/png"), fmt, ...(folder ? { folder } : {}) });
      toast(folder ? t("gl.res.saved", { n: parts.length, folder: r2.folder.split(/[\\/]/).pop() }) : t("bonus.saved", { file: r2.file.split(/[\\/]/).pop() }));
      GL.imagesDir = folder ? r2.folder.replace(/[\\/][^\\/]*$/, "") : r2.folder;
    } catch (e) { toast(e.message, true); }
  };
  pop.querySelector('[data-k="dir"]').onclick = () => { api("open_folder", { path: GL.imagesDir || (APP.system ? APP.system.data + "/images" : "data/images") }).catch((e) => toast(e.message, true)); };
}
// the message of the Designer (each game its own, kept while the hub is open) and what it shows
function glMsgState() {
  GL.msgs = GL.msgs || {};
  const S = (GL.msgs[GL.key] = GL.msgs[GL.key] || { text: "", screen: true, page: 0, back: GL_MSG_EDITOR });
  S.hero = S.hero || { show: true, model: "hero", dir: "down", at: null };
  S.opened = S.opened || { back: null, cells: [] };
  if (S.opened.back !== S.back) S.opened = { back: S.back, cells: [] };
  return S;
}
// the message's pictures: the window alone, the game's screen with it (its background as chosen)
function glMsgPictures() {
  const S = glMsgState(), pages = glMsgPages(S.text || t(glMsgLayout().font ? "gl.msg.sample.ja" : "gl.msg.placeholder"));
  const page = pages[Math.max(0, Math.min(pages.length - 1, S.page))];
  return {
    all: (k) => { const v = glMsgBack(S.back, S.hero, S.opened.cells); return glMsgDraw(page, true, null, k, v && v.cv); },
    message: (k) => glMsgDraw(page, false, null, k),
  };
}
function glMessages(fresh) {
  const box = $("gl-grid");
  box.onwheel = box.onpointerdown = box.onpointermove = box.onpointerup = box.onpointercancel = box.ondblclick = null;
  box.style.backgroundImage = "";
  const S = glMsgState(), p = glPointsName();
  const M = GL.data.maps, designs = (GL.designs && GL.designs.key === GL.key && GL.designs.list) || {}, chars = M.chars || [];
  if (!GL.designs || GL.designs.key !== GL.key) glDesigns().then(() => { if (GL.kind === "tiles" && box.querySelector(".glmsgtext")) glMessages(false); });
  if (S.back !== GL_MSG_EDITOR && !glDesignOf(S.back) && !(glMapOf(S.back) && glMapOwned(glMapOf(S.back)))) S.back = GL_MSG_EDITOR;
  const dirs = ["up", "right", "down", "left"], people = glEdModels();
  if (!glCharOwned(S.hero.model)) S.hero.model = "hero";
  const price = (b) => (GL.bonus && GL.bonus.prices[b] ? `${GL.bonus.prices[b]} ${p} ` : "");
  // (the backgrounds, Sylfried, 2026-12-01: the Designer's map, its scenes, the maps of the game unlocked in Maps; the others
  // to buy here as there, at the same price)
  box.innerHTML = `<div class="glmsgside">${glEdModes()}
      <label class="field"><span class="lbl">${esc(t("gl.msg.text"))}</span><textarea class="glmsgtext" rows="8" spellcheck="false" placeholder="${esc(t(glMsgLayout().font ? "gl.msg.placeholder.ja" : "gl.msg.placeholder"))}">${esc(S.text)}</textarea></label>
      ${chars.length ? `<div class="glmsgchars panel" role="group" aria-label="${esc(t("gl.msg.chars"))}">${chars.map((c) => `<button type="button" class="glmsgchar" data-c="${esc(c)}">${esc(c)}</button>`).join("")}</div>` : ""}
      <div class="opts" role="radiogroup" aria-label="${esc(t("gl.msg.frame"))}"><button type="button" role="radio" class="opt" data-s="0" aria-checked="${!S.screen}">${esc(t("gl.msg.window"))}</button><button type="button" role="radio" class="opt" data-s="1" aria-checked="${S.screen}">${esc(t("gl.msg.screen"))}</button></div>
      <div class="glmsgscreen"${S.screen ? "" : " hidden"}>
      <label class="field glmsgback"><span class="lbl">${esc(t("gl.msg.back"))}</span><select class="sel"><option value="${GL_MSG_EDITOR}"${S.back === GL_MSG_EDITOR ? " selected" : ""}>${esc(t("gl.msg.back.editor"))}</option>${
        Object.keys(designs).length ? `<optgroup label="${esc(t("gl.ed.design"))}">${Object.keys(designs).map((n) => `<option value="${esc("design:" + n)}"${"design:" + n === S.back ? " selected" : ""}>${esc(n)}</option>`).join("")}</optgroup>` : ""}${
        M.groups.map((g) => `<optgroup label="${esc(g.maps.some(glMapOwned) ? (g.place || t("gl.mapgroup." + g.id)) : "???")}">${g.maps.map((x) => `<option value="${esc(x.id)}"${x.id === S.back ? " selected" : ""}>${esc(glMapOwned(x) ? glMapName(x) : price("map." + x.number) + "???")}</option>`).join("")}</optgroup>`).join("")}</select></label>
      <div class="glmsghero"><label class="check"><input type="checkbox" class="glmsgshow"${S.hero.show ? " checked" : ""}><span>${esc(t("gl.msg.hero.show"))}</span></label>
        <label class="field"><span class="lbl">${esc(t("gl.msg.hero.skin"))}</span><select class="sel glmsgskin">${people.map((x) => `<option value="${esc(x.id)}"${x.id === S.hero.model ? " selected" : ""}>${esc(glCharOwned(x.id) ? glName(x) : price("char." + x.id) + "???")}</option>`).join("")}</select></label>
        <span class="lbl">${esc(t("gl.ed.dir"))}</span><div class="gleddirs" role="group" aria-label="${esc(t("gl.ed.dir"))}">${dirs.map((d) => `<button type="button" class="btn small" data-d="${d}" aria-pressed="${d === S.hero.dir}">${esc(t("gl.ed.dir." + d))}</button>`).join("")}</div>
        <p class="muted small">${esc(t("gl.msg.hero.move"))}</p></div></div>
      <div class="row-wrap"><button type="button" class="btn small glmsgplay">${glIcon("M7 4.5v15l12-7.5z", 16)}${esc(t("gl.msg.play"))}</button>
        <button type="button" class="btn small glmsgsave">${glIcon(GL_ED_ICONS.export, 16)}${esc(t("gl.ed.export"))}</button></div>
    </div>
    <div class="glmsgstage"><canvas class="glmsgcv"></canvas><div class="glmsgnav"><button type="button" class="btn icon small" data-p="-1" aria-label="${esc(t("gl.msg.prev"))}">${glIcon("M15 5l-7 7 7 7", 16)}</button><span class="muted small glmsgpage"></span><button type="button" class="btn icon small" data-p="1" aria-label="${esc(t("gl.msg.next"))}">${glIcon("M9 5l7 7-7 7", 16)}</button></div></div>`;
  glEdModesBind(box);
  const ta = box.querySelector(".glmsgtext"), cv = box.querySelector(".glmsgcv"), stage = box.querySelector(".glmsgstage"), pageEl = box.querySelector(".glmsgpage");
  let playing = 0, back = null, backId, view = null;
  const pages = () => glMsgPages(S.text || t(glMsgLayout().font ? "gl.msg.sample.ja" : "gl.msg.placeholder"));
  const heroKey = () => JSON.stringify([S.back, S.hero, S.opened.cells]);
  const behind = () => { if (backId !== heroKey()) { backId = heroKey(); view = glMsgBack(S.back, S.hero, S.opened.cells); back = view && view.cv; } return back; };
  const show = (shown) => {
    const P = pages();
    S.page = Math.max(0, Math.min(P.length - 1, S.page));
    const L = glMsgLayout(), [w, h] = S.screen ? [L.screen[0] * 8, L.screen[1] * 8 - 2 * GL_MSG_CROP] : [L.win[2] * 8, L.win[3] * 8];
    // (drawn at a whole scale, shown as large as the stage holds it)
    const f = Math.max(1, Math.min((stage.clientWidth - 40) / w, (stage.clientHeight - 70) / h)), k = Math.ceil(f);
    const img = glMsgDraw(P[S.page], S.screen, shown, k, behind());
    cv.width = img.width; cv.height = img.height;
    cv.style.width = Math.floor(w * f) + "px"; cv.style.height = Math.floor(h * f) + "px";
    cv.getContext("2d").drawImage(img, 0, 0);
    cv.classList.toggle("ghost", !S.text && !S.screen);          // (the game's screen never dimmed: Sylfried, 2026-12-01)
    cv.classList.toggle("pointing", S.screen);
    pageEl.textContent = t("gl.msg.page", { n: S.page + 1, total: P.length });
    box.querySelectorAll("[data-p]").forEach((b) => (b.disabled = (+b.dataset.p < 0 ? S.page <= 0 : S.page >= P.length - 1)));
  };
  ta.oninput = () => { S.text = ta.value; playing++; show(); };
  box.querySelectorAll("[data-s]").forEach((b) => (b.onclick = () => { S.screen = b.dataset.s === "1"; box.querySelectorAll("[data-s]").forEach((x) => x.setAttribute("aria-checked", x === b)); box.querySelector(".glmsgscreen").hidden = !S.screen; show(); }));
  const backSel = box.querySelector(".glmsgback select");
  backSel.onchange = () => {
    const x = glMapOf(backSel.value);
    if (x && !glMapOwned(x)) { const was = S.back; backSel.value = was; glBuy("map." + x.number, () => { S.back = x.id; S.hero.at = null; }); return; }
    S.back = backSel.value; S.hero.at = null; glMsgState(); show();
  };
  // the character: shown or not, his look (those unlocked; the others to buy), the way he faces; a click on the screen moves
  // him where he can walk, or opens (or closes again) a chest or a door there (Sylfried, 2026-12-01)
  box.querySelector(".glmsgshow").onchange = (ev) => { S.hero.show = ev.target.checked; show(); };
  const skin = box.querySelector(".glmsgskin");
  skin.onchange = () => {
    if (!glCharOwned(skin.value)) { const id = skin.value; skin.value = S.hero.model; glBuy("char." + id, () => { S.hero.model = id; }); return; }
    S.hero.model = skin.value; show();
  };
  box.querySelectorAll(".glmsghero [data-d]").forEach((b) => (b.onclick = () => { S.hero.dir = b.dataset.d; box.querySelectorAll(".glmsghero [data-d]").forEach((x) => x.setAttribute("aria-pressed", x === b)); show(); }));
  cv.onclick = (ev) => {
    if (!S.screen) return;
    behind();
    if (!view) return;
    const k = cv.width / (glMsgLayout().screen[0] * 8), r = cv.getBoundingClientRect(), gx = (ev.clientX - r.left) * cv.width / r.width / k, gy = (ev.clientY - r.top) * cv.height / r.height / k + GL_MSG_CROP;
    const x = view.at[0] + Math.floor((gx - 128) / 16), y = view.at[1] + Math.floor((gy - 112) / 16);
    if (x < 0 || y < 0 || x >= view.w || y >= view.h) return;
    const xy = x + "," + y, base = glMsgScene(S.back), was = base && base.cells[y * view.w + x];
    if (S.opened.cells.includes(xy)) { S.opened.cells = S.opened.cells.filter((c) => c !== xy); show(); return; }
    if (glMsgOpenable().has(was)) { S.opened.cells = [...S.opened.cells, xy]; glSound(GL.data.maps.talk); show(); return; }
    if (view.cells[y * view.w + x] >= GL_WALK_WALL || view.npcs.some((n) => n.x === x && n.y === y)) return;      // (where he cannot walk: not there)
    S.hero.at = [x, y]; show();
  };
  // the special letters (Sylfried, 2026-11-29; always there, 2026-12-08): those of the game's font, put where the text's cursor is
  const charsBox = box.querySelector(".glmsgchars");
  if (charsBox) charsBox.querySelectorAll(".glmsgchar").forEach((b) => (b.onclick = () => { ta.focus(); ta.setRangeText(b.dataset.c, ta.selectionStart, ta.selectionEnd, "end"); ta.oninput(); }));
  box.querySelectorAll("[data-p]").forEach((b) => (b.onclick = () => { S.page += +b.dataset.p; playing++; show(); }));
  // played as the game writes: a letter every 2 frames, its beep
  box.querySelector(".glmsgplay").onclick = async () => {
    const run = ++playing, lines = pages()[S.page], n = lines.reduce((a, l) => a + glMsgLen(l), 0);
    for (let i = 0; i <= n; i++) {
      if (run !== playing || !cv.isConnected) return;
      show(i);
      if (i < n && i % 2 === 0) glSound(GL.data.maps.talk);
      await glWait(2);
    }
  };
  const pics = glMsgPictures();
  box.querySelector(".glmsgsave").onclick = (ev) => glDesignerExport(ev.currentTarget, [
    { id: "all", name: "screen", render: pics.all }, { id: "map", name: "map", render: glEdPicture }, { id: "message", name: "message", render: pics.message }]);
  if (GL.msgResize) GL.msgResize.disconnect();
  GL.msgResize = new ResizeObserver(() => { if (cv.isConnected) show(); else GL.msgResize.disconnect(); });
  GL.msgResize.observe(stage);
  show();
  glGameFontReady().then(() => cv.isConnected && show());
  if (fresh) animateIn(box, 0);
}
// DQ IV's Designer: its messages (Sylfried, 2026-12-02: as Dragon Warrior's), in the game's message window (its frame: the
// game's MenuTexture, 12 units a corner from 8 pixels; 452 x 126 units; 4 lines, 24 units apart, the first baseline 35 units
// down: the dq456 port's ui_layout and message_font), alone or over a monster's battle (its scenery, the monster on it)
const GL4_WIN = { w: 452, h: 126, x: 12, base: 35, line: 24, lines: 4, width: 422 }, GL4_SCREEN = { w: 512, h: 384 };
function gl4MsgPages(text) {                                // -> [[lines]], the words wrapped at the window's width in the game's font
  const g = document.createElement("canvas").getContext("2d"), out = [];
  g.font = '24px "gf-dq4", sans-serif';
  for (const para of text.split("\n")) {
    let line = "";
    for (const word of para.split(" ")) {
      const next = line ? line + " " + word : word;
      if (line && g.measureText(next).width > GL4_WIN.width) { out.push(line); line = word; } else line = next;
    }
    out.push(line);
  }
  const pages = [];
  for (let i = 0; i < out.length; i += GL4_WIN.lines) pages.push(out.slice(i, i + GL4_WIN.lines));
  return pages.length ? pages : [[""]];
}
function gl4MsgDraw(lines, screen, shown, k, back) {         // -> a canvas, k pixels a unit
  const W = screen ? GL4_SCREEN : GL4_WIN, c = document.createElement("canvas"), g = c.getContext("2d");
  c.width = W.w * k; c.height = W.h * k;
  g.imageSmoothingEnabled = false;
  let ox = 0, oy = 0;
  if (screen) {
    g.fillStyle = "#000"; g.fillRect(0, 0, c.width, c.height);
    if (back) g.drawImage(back, 0, 0, c.width, c.height);
    ox = (GL4_SCREEN.w - GL4_WIN.w) / 2; oy = GL4_SCREEN.h - GL4_WIN.h - 8;
  }
  const F = GL.msg4Frame, X = [8, 16, 24, 32, 40], Y = [512, 520, 528, 536], dx = [0, 12, GL4_WIN.w - 12, GL4_WIN.w], dy = [0, 12, GL4_WIN.h - 12, GL4_WIN.h];
  const sx = [[X[0], X[1]], [X[1], X[2]], [X[3], X[4]]], sy = [[Y[0], Y[1]], [Y[1], Y[2]], [Y[2], Y[3]]];
  if (F) for (let j = 0; j < 3; j++) for (let i = 0; i < 3; i++)
    g.drawImage(F, sx[i][0], sy[j][0], 8, 8, (ox + dx[i]) * k, (oy + dy[j]) * k, (dx[i + 1] - dx[i]) * k, (dy[j + 1] - dy[j]) * k);
  g.font = `${24 * k}px "gf-dq4", sans-serif`; g.fillStyle = "#fff"; g.textBaseline = "alphabetic";
  let left = shown == null ? Infinity : shown;
  lines.forEach((l, n) => {
    const part = l.slice(0, Math.max(0, left)); left -= l.length;
    if (part) g.fillText(part, (ox + GL4_WIN.x) * k, (oy + GL4_WIN.base + n * GL4_WIN.line) * k);
  });
  return c;
}
function glMessages4(fresh) {
  const box = $("gl-grid");
  box.onwheel = box.onpointerdown = box.onpointermove = box.onpointerup = box.onpointercancel = box.ondblclick = null;
  box.style.backgroundImage = "";
  GL.msgs = GL.msgs || {};
  const S = (GL.msgs[GL.key] = GL.msgs[GL.key] || { text: "", screen: true, page: 0, back: "" });
  const met = GL.data.models.filter((m) => m.kind === "monsters" && glMet(m) && glBackdrop(m));
  if (!met.some((m) => m.id === S.back)) S.back = met.length ? met[0].id : "";
  if (!GL.msg4Frame) {                                       // (the game's window: its texture, loaded once)
    const img = new Image();
    img.onload = () => { GL.msg4Frame = img; if (GL.kind === "tiles" && box.querySelector(".glmsgtext")) glMessages4(false); };
    img.src = `/gallery/${GL.key}/res.MenuTexture.png`;
  }
  box.innerHTML = `<div class="glmsgside">
      <label class="field"><span class="lbl">${esc(t("gl.msg.text"))}</span><textarea class="glmsgtext" rows="8" spellcheck="false" placeholder="${esc(t("gl.msg.placeholder"))}">${esc(S.text)}</textarea></label>
      <div class="opts" role="radiogroup" aria-label="${esc(t("gl.msg.frame"))}"><button type="button" role="radio" class="opt" data-s="0" aria-checked="${!S.screen}">${esc(t("gl.msg.window"))}</button><button type="button" role="radio" class="opt" data-s="1" aria-checked="${S.screen}">${esc(t("gl.msg.screen"))}</button></div>
      <div class="glmsgscreen"${S.screen ? "" : " hidden"}>${met.length ? `<label class="field glmsgback"><span class="lbl">${esc(t("gl.msg.back"))}</span><select class="sel">${
        met.map((m) => `<option value="${esc(m.id)}"${m.id === S.back ? " selected" : ""}>${esc(glName(m))}</option>`).join("")}</select></label>` : `<p class="muted small">${esc(t("gl.unmet"))}</p>`}</div>
      <div class="row-wrap"><button type="button" class="btn small glmsgplay">${glIcon("M7 4.5v15l12-7.5z", 16)}${esc(t("gl.msg.play"))}</button>
        <button type="button" class="btn small glmsgsave">${glIcon(GL_ED_ICONS.export, 16)}${esc(t("gl.ed.export"))}</button></div>
    </div>
    <div class="glmsgstage"><canvas class="glmsgcv"></canvas><div class="glmsgnav"><button type="button" class="btn icon small" data-p="-1" aria-label="${esc(t("gl.msg.prev"))}">${glIcon("M15 5l-7 7 7 7", 16)}</button><span class="muted small glmsgpage"></span><button type="button" class="btn icon small" data-p="1" aria-label="${esc(t("gl.msg.next"))}">${glIcon("M9 5l7 7-7 7", 16)}</button></div></div>`;
  const ta = box.querySelector(".glmsgtext"), cv = box.querySelector(".glmsgcv"), stage = box.querySelector(".glmsgstage"), pageEl = box.querySelector(".glmsgpage");
  let playing = 0;
  const pages = () => gl4MsgPages(S.text || t("gl.msg.placeholder"));
  const behind = () => {                                     // (the monster on its battle's scenery)
    const m = met.find((x) => x.id === S.back);
    if (!m) return null;
    const img = glScaled(glImage(m, 0, false), 4), g = img.getContext("2d"), src = b4Src(m.battle, 2);
    const back = src ? b4Load(src) : null;
    if (back && back.img) { g.globalCompositeOperation = "destination-over"; g.drawImage(back.img, 0, 0, img.width, img.height); }
    else if (back) back.then((x) => { if (x && cv.isConnected) show(); });
    return img;
  };
  const picture = (k, screen, shown) => { const P = pages(); return gl4MsgDraw(P[Math.max(0, Math.min(P.length - 1, S.page))], screen, shown, k, screen ? behind() : null); };
  const show = (shown) => {
    const P = pages();
    S.page = Math.max(0, Math.min(P.length - 1, S.page));
    const W = S.screen ? GL4_SCREEN : GL4_WIN, f = Math.max(0.5, Math.min((stage.clientWidth - 40) / W.w, (stage.clientHeight - 70) / W.h)), k = Math.ceil(f);
    const img = picture(k, S.screen, shown);
    cv.width = img.width; cv.height = img.height;
    cv.style.width = Math.floor(W.w * f) + "px"; cv.style.height = Math.floor(W.h * f) + "px";
    cv.getContext("2d").drawImage(img, 0, 0);
    cv.classList.toggle("ghost", !S.text && !S.screen);
    pageEl.textContent = t("gl.msg.page", { n: S.page + 1, total: P.length });
    box.querySelectorAll("[data-p]").forEach((b) => (b.disabled = (+b.dataset.p < 0 ? S.page <= 0 : S.page >= P.length - 1)));
  };
  ta.oninput = () => { S.text = ta.value; playing++; show(); };
  box.querySelectorAll("[data-s]").forEach((b) => (b.onclick = () => { S.screen = b.dataset.s === "1"; box.querySelectorAll("[data-s]").forEach((x) => x.setAttribute("aria-checked", x === b)); box.querySelector(".glmsgscreen").hidden = !S.screen; show(); }));
  const backSel = box.querySelector(".glmsgback select");
  if (backSel) backSel.onchange = () => { S.back = backSel.value; show(); };
  box.querySelectorAll("[data-p]").forEach((b) => (b.onclick = () => { S.page += +b.dataset.p; playing++; show(); }));
  box.querySelector(".glmsgplay").onclick = async () => {    // (a letter a frame, as the game writes)
    const run = ++playing, n = pages()[S.page].reduce((a, l) => a + l.length, 0);
    for (let i = 0; i <= n; i++) {
      if (run !== playing || !cv.isConnected) return;
      show(i);
      await glWait(1);
    }
  };
  box.querySelector(".glmsgsave").onclick = (ev) => glDesignerExport(ev.currentTarget, [
    { id: "all", name: "screen", render: (k) => picture(k, true) }, { id: "message", name: "message", render: (k) => picture(k, false) }]);
  if (GL.msgResize) GL.msgResize.disconnect();
  GL.msgResize = new ResizeObserver(() => { if (cv.isConnected) show(); else GL.msgResize.disconnect(); });
  GL.msgResize.observe(stage);
  show();
  glGameFontReady().then(() => cv.isConnected && show());
  if (fresh) animateIn(box, 0);
}
// the Designer's map as an image: the map and its characters, k pixels a pixel
function glEdPicture(k) {
  const ed = glEd(), v = glMsgScene(GL_MSG_EDITOR), out = document.createElement("canvas"), g = out.getContext("2d"), E = GL.data.maps.editor, imgs = glEdBlocks(ed.set).cvs;
  const wet = (b) => E.wet.includes(b), dry = (x, y) => x >= 0 && y >= 0 && x < v.w && y < v.h && !wet(v.cells[y * v.w + x]);
  out.width = v.w * 16 * k; out.height = v.h * 16 * k;
  g.imageSmoothingEnabled = false;
  for (let y = 0; y < v.h; y++) for (let x = 0; x < v.w; x++) {
    let b = v.cells[y * v.w + x];
    if (v.set === "world" && b === E.water[0]) b = E.water[(dry(x, y - 1) ? 1 : 0) + (dry(x - 1, y) ? 2 : 0) + (dry(x + 1, y) ? 4 : 0) + (dry(x, y + 1) ? 8 : 0)];
    g.drawImage(imgs[b], x * 16 * k, y * 16 * k, 16 * k, 16 * k);
  }
  const models = new Map(glEdModels().map((x) => [x.id, x]));
  for (const n of v.npcs) if (models.has(n.model)) g.drawImage(glSpriteCv(models.get(n.model), glNpcFrame({ model: models.get(n.model), d: GL_DIRS[n.dir] ?? 2 }, 0)), n.x * 16 * k, n.y * 16 * k, 16 * k, 16 * k);
  return out;
}
// a map of the game unlocked: explored by any save, bought, or the game finished (hub/bonus.py)
const glMapOwned = (m) => !!m && (!GL.seen || glOwned("map." + m.number) || GL.seen.maps.includes(m.number));

// --- the hero on the maps (Sylfried, 2026-11-28; glMaps puts him on the map shown; 11-30: once the game is finished, walked,
// from before the king; until then, where the latest save has him, not walked): where he was on this map, else where he
// arrives, else the map's entrance, else the free place nearest the map's middle. Kept while the hub is open. ---
const GL_WALK_ICON = "M13 5.5a1.5 1.5 0 1 0 0-.01M10 21l2.5-6.5L15 17v4M8 12.5l2.5-3.5 4 1 2 3M12.5 14.5 11 10";
const GL_WALK_WALL = 0x0E;                                  // BLK_LRG_TILE: the hero walks on the blocks below it
GL.walk = { on: false, model: "hero", map: null, x: 0, y: 0, d: 2, held: null, once: false, act: null, shown: false };   // (shown: on his map)
function glOpenSpot(m, free) {
  const cx = Math.floor(m.w / 2), cy = Math.floor(m.h / 2);
  for (let r = 0; r < Math.max(m.w, m.h); r++)
    for (let y = cy - r; y <= cy + r; y++) for (let x = cx - r; x <= cx + r; x++) if (free(x, y)) return [x, y];
  return [cx, cy];
}
function glWalker(m, c) {
  const W = GL.walk;
  const model = GL.data.models.find((x) => x.id === W.model) || GL.data.models.find((x) => x.id === "hero");
  const free = (x, y) => x >= 0 && y >= 0 && x < m.w && y < m.h && c.cells().charCodeAt(y * m.w + x) < GL_WALK_WALL &&
    !c.npcs.some((n) => n.x === x && n.y === y && !n.el.hidden);
  // (where one arrives; else where it was on this map; else the map's entrance, Sylfried, 2026-11-29: hub/gallery.py entry)
  const [x, y] = c.at || (W.map === m.id ? [W.x, W.y] : m.entry || glOpenSpot(m, free));
  const el = document.createElement("div"), cv = document.createElement("canvas");
  el.className = "glnpc glme"; el.append(cv); c.plane.append(el);
  const me = { model, x, y, mx: 0, my: 0, d: W.d, moving: false, shown: "", pos: "", el, cv };
  const save = () => Object.assign(W, { map: m.id, x: me.x, y: me.y, d: me.d });
  save();
  c.inside(me.x, me.y);
  me.on = (tx, ty) => (me.x === tx && me.y === ty) || (me.moving && me.tx === tx && me.ty === ty);
  me.frame = () => {                                        // (a frame of the game: a pixel a frame, a block in 16)
    if (!me.moving) {
      if (W.held == null || c.fading()) return;
      me.d = W.held;
      if (W.once) W.held = null;
      const [dx, dy] = GL_MOVES[me.d], tx = me.x + dx, ty = me.y + dy;
      save();
      if (tx < 0 || ty < 0 || tx >= m.w || ty >= m.h) { c.leave(tx, ty); return; }
      if (c.door(tx, ty) || !free(tx, ty)) return;
      Object.assign(me, { moving: true, tx, ty, step: 0 });
    }
    me.step++;
    const [dx, dy] = GL_MOVES[me.d];
    me.mx = dx * me.step; me.my = dy * me.step;
    if (me.step === 16) {
      Object.assign(me, { moving: false, x: me.tx, y: me.ty, mx: 0, my: 0 });
      save(); c.inside(me.x, me.y); if (c.step) c.step(me.x, me.y); c.leave(me.x, me.y);
    }
  };
  me.follow = () => {                                       // (the sight: it in the middle)
    const v = GL.mapView || { z: GL_MAP_Z }, [vw, vh] = c.size();
    GL.mapView = { z: v.z, x: vw / 2 - v.z * (me.x * 16 + me.mx + 8), y: (vh + 40) / 2 - v.z * (me.y * 16 + me.my + 8) };
    c.show();
  };
  me.draw = (f) => {
    const fi = glNpcFrame(me, f), key = fi + ":" + c.dimmed(), pos = `translate(${me.x * 16 + me.mx}px, ${me.y * 16 + me.my}px)`;
    if (key !== me.shown) { me.shown = key; glDrawDim(cv, model, fi, c.dimmed()); }
    if (pos !== me.pos) { me.pos = pos; el.style.transform = pos; if (W.on) me.follow(); }
  };
  W.act = () => { const [dx, dy] = GL_MOVES[me.d]; c.act(me.x, me.y, me.x + dx, me.y + dy); };
  return me;
}
// its keys: the arrows or W A S D (Z Q S D on a French keyboard: the same keys), Space or Enter; the gamepad's
// directions and A (a block a press)
const glWalking = () => GL.walk.on && GL.kind === "maps" && !GL.peek && APP.views[APP.current] === APP.views.gallery && !GL.room &&
  !document.querySelector(".modal") && !["INPUT", "TEXTAREA", "SELECT"].includes(document.activeElement.tagName);
const GL_WALK_KEYS = { ArrowUp: 0, KeyW: 0, ArrowRight: 1, KeyD: 1, ArrowDown: 2, KeyS: 2, ArrowLeft: 3, KeyA: 3 };
window.addEventListener("keydown", (ev) => {
  if (!glWalking()) return;
  if (ev.code in GL_WALK_KEYS) { GL.walk.held = GL_WALK_KEYS[ev.code]; GL.walk.once = false; }
  else if (ev.key === " " || ev.key === "Enter") { if (!ev.repeat && GL.walk.act) GL.walk.act(); }
  else return;
  ev.preventDefault(); ev.stopPropagation();
}, true);
window.addEventListener("keyup", (ev) => { if (ev.code in GL_WALK_KEYS && GL.walk.held === GL_WALK_KEYS[ev.code]) GL.walk.held = null; }, true);
const glPadWalk = (d) => { if (!glWalking()) return false; GL.walk.held = d; GL.walk.once = true; return true; };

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
  else if (ev.key === " ") { ev.preventDefault(); ev.stopPropagation(); if (!ev.repeat) GL.room.play(); }   // (Space: its animations, as a click; Sylfried, 2026-11-27)
}, true);
window.addEventListener("keyup", (ev) => { if (GL.room && ev.key === " ") { ev.preventDefault(); ev.stopPropagation(); } }, true);   // (not the button in focus)
// the map editor's keys (the tiles' tab), unless something is typed or a window is over it
const glEdKey = (ev) => {
  const box = $("gl-grid"), typing = ["INPUT", "TEXTAREA", "SELECT"].includes(document.activeElement.tagName);
  if (GL.room || GL.peek || !GL.edKeys || !box || !box.classList.contains("gledit") || APP.views[APP.current] !== APP.views.gallery || typing || document.querySelector(".modal")) return;
  if (GL.edKeys(ev)) { ev.preventDefault(); ev.stopPropagation(); }
};
window.addEventListener("keydown", glEdKey, true);
window.addEventListener("keyup", glEdKey, true);
window.addEventListener("hashchange", () => glClose(true));

// A game opened: everything its tabs show read first (its sheet, its port's settings, its Bonus, what was played, its sounds),
// then the tabs and the tab shown at once, in one block (Sylfried, 2026-11-29); the loading animation until then.
async function glOpen(k) {
  const opened = APP.entered || k !== GL.key;               // (the library entered, another game: its tabs by default)
  GL.key = k; GL.platform = k.split("/")[0];
  if (k !== APP.settings.last_game) { APP.settings.last_game = k; api("set_settings", { last_game: k }).catch(() => {}); }   // (the hub opens on it again)
  if (opened) glDefault();
  GL.kind = GL.kinds[k] || GL.kind;
  const p = GL.lib.platforms.find((x) => x.id === GL.platform);         // (the sheet's game: library.js SHEET.selected)
  LIB.data = GL.lib; LIB.platform = GL.platform; LIB.focus[GL.platform] = Math.max(0, p.games.findIndex((x) => x.key === k));
  glFrame(); glHead(); sideAt(k);
  const seq = (GL.openSeq = (GL.openSeq || 0) + 1), current = () => seq === GL.openSeq && GL.key === k && $("gl-grid");
  const g = GL.games.find((x) => x.key === k), box = $("gl-grid"), ready = !!(g && g.ready);
  const key = k + "|" + LANG, loaded = GL.dataKey === key;
  const waiting = !loaded || !LIB.info[k];                  // (not all of it at hand: its tabs' and its tab's places, loading)
  const [platform, game] = k.split("/");
  const sheet = SHEET.prepare(k).catch(() => null);
  const ask = (name, args) => (ready ? api(name, { platform, game, ...args }).catch(() => null) : null);
  const tracks = ready && g.jukebox && (!GL.tracks || GL.tracks.key !== k || GL.tracks.lang !== LANG)
    ? api("jukebox_tracks", { platform, game, lang: LANG }).then((r) => ({ key: k, lang: LANG, list: r.tracks })).catch(() => null) : null;
  const models = ready && g.gallery && !loaded
    ? glModels(k).then(async (r) => { if (r && (r.maps || r.battle)) await glGameFontReady(); return r; }) : null;
  // (Sylfried, 2026-12-09: no menu drawn before all it shows is there, nothing rebuilt after; 2026-12-10: the page before stays meanwhile, the
  // loading's slime at the bottom right, app.js hold, route; its tabs' pictures read after it, glPreload)
  if (!loaded) {
    GL.data = { fps: 60, kinds: [], models: [], battle: null, maps: null };
    GL.dataKey = "";                                        // (back to the game before meanwhile: read again, its data are gone)
    if (GL.kind !== "play") { GL.want = GL.want || GL.kind; GL.kind = "play"; }
  }
  GL.pending = new Set();
  const [, seen, saves, viewed, points, tr, data] = await Promise.all([sheet, ask("progress_seen"), ask("progress_saves", { lang: LANG }), ask("progress_viewed"), ask("bonus_state", { lang: LANG }), tracks, models]);
  if (!current()) return;
  [GL.seen, GL.saves, GL.viewed, GL.bonus] = [seen, saves, viewed, points];      // (what was played: it may have been meanwhile)
  if (tr) GL.tracks = tr;
  if (data) { GL.data = data; GL.dataKey = key; } else if (!models) GL.dataKey = key;       // (not read: asked again the next time)
  if (!ready && !GL_SECTIONS.includes(GL.kind)) GL.kind = "play";        // (no Bonus: its sheet)
  const want = GL.want && glKinds().includes(GL.want) ? GL.want : null;
  if (want) { GL.want = null; GL.kind = want; GL.kinds[k] = want; }
  if (GL.kind !== "play" && LIB.info[k]) SHEET.head(SHEET.selected().g, LIB.info[k]);   // (the header's language and mode: the sheet's own on Play)
  glTabs();
  const drawn = glCards(true);
  Promise.resolve(drawn).finally(() => { if (current()) setTimeout(() => glPreload(k), 300); });
  return drawn;
}
// a game's models, read once (kept for when it is shown again: their pictures with them; read beforehand for the other games, glPreload)
function glModels(k) {
  const key = k + "|" + LANG, kept = (GL.kept = GL.kept || {}), [platform, game] = k.split("/");
  return (kept[key] = kept[key] || api("gallery_models", { platform, game, lang: LANG }).catch(() => { delete kept[key]; return null; }));
}
// A game's tabs read beforehand once its page shows (Sylfried, 2026-12-10: a tab opened all there at once): its pictures (the models',
// DQ IV's sceneries, its icons), its actions in the book; one after the other, after what the page asks for itself
async function glPreload(k) {
  const pics = [], d = GL.data;
  if (d.icons) pics.push(d.icons);
  for (const m of d.models) {
    if (m.atlas && !m._atlas) pics.push(m.atlas);
    if (m.battle && d.battle && d.battle.scenes && typeof b4Src === "function") pics.push(b4Src(m.battle, 2));     // (DQ IV's cards: each on its scenery by day)
  }
  for (let i = 0; i < pics.length; i += 6) {
    if (GL.key !== k) return;
    await Promise.all(pics.slice(i, i + 6).map((src) => picture(src)));
  }
  if (GL.key !== k) return;
  await glAtlases(d);
  for (const g of GL.games.filter((x) => x.ready && x.key !== k)) {        // (then the other games: shown at once when chosen)
    await new Promise((ok) => (window.requestIdleCallback ? requestIdleCallback(ok, { timeout: 3000 }) : setTimeout(ok, 500)));
    if (GL.key !== k) return;
    await Promise.all([g.gallery ? glModels(g.key) : null, gameInfo(g.key).catch(() => null)]);
  }
}

// --- what is played, followed at once (Sylfried, 2026-11-29: each new save, the hub changes): every 2 s while a game's Bonus
// is in sight, the mark of the port's files (hub/progress.py stamp); another one, what was seen, the saves and the points
// read again, the tabs' counts drawn again, and the tab shown when that changes it (not while something is open in it:
// a close-up, a battle, a rush, a message written, a quiz, the Designer) ---
const GL_FOLLOW = 2000;
async function glFollow() {
  const key = GL.key, g = key && GL.games && GL.games.find((x) => x.key === key);
  if (!g || !g.ready || APP.views[APP.current] !== APP.views.gallery || document.visibilityState !== "visible" || !GL.data) return;
  const [platform, game] = key.split("/");
  const mark = await api("progress_stamp", { platform, game }).catch(() => null);
  if (GL.key !== key || mark == null) return;
  const was = GL.stamp && GL.stamp.key === key ? GL.stamp.mark : null;
  GL.stamp = { key, mark };
  if (was == null || was === mark) return;
  const [seen, saves, viewed, points] = await Promise.all([api("progress_seen", { platform, game }), api("progress_saves", { platform, game, lang: LANG }),
    api("progress_viewed", { platform, game }), api("bonus_state", { platform, game, lang: LANG })].map((x) => x.catch(() => null)));
  if (GL.key !== key) return;
  const savesChanged = JSON.stringify(saves) !== JSON.stringify(GL.saves);
  [GL.seen, GL.saves, GL.viewed, GL.bonus] = [seen, saves, viewed, points];
  if (typeof JB !== "undefined" && JB.key === key) { JB.seen = seen; JB.viewed = viewed; }
  glTabs(); glPoints(); glSp();
  const open = GL.room || (GL.rush && !GL.rush.ended) || document.querySelector(".modal") || ["play", "quiz", "tiles", "jukebox"].includes(GL.kind);
  if (!open && (savesChanged || ["achievements", "journal", "monsters", "maps"].includes(GL.kind))) hold($("gl-grid"), () => glCards(false));     // (drawn again out of sight: app.js hold)
}
setInterval(() => { glFollow().catch(() => {}); }, GL_FOLLOW);

APP.views.gallery = {
  hints: () => [["LB", t("key.platform")], ["LT", t("key.section")]],
  pad: { LB: () => glPlatform(-1), RB: () => glPlatform(1), LT: () => glKind(-1), RT: () => glKind(1),
         B: () => { if (!GL.room) return false; if (!GL.room.key || !GL.room.key({ key: "Escape" })) glClose(); return true; },   // (B: as Escape in a close-up)
         up: () => glPadWalk(0) || glMove(-1), right: () => glPadWalk(1), down: () => glPadWalk(2) || glMove(1), left: () => glPadWalk(3),   // (a character walked, else the games)
         A: () => { if (!glWalking() || !GL.walk.act) return false; GL.walk.act(); return true; },
         Y: () => { const b = $("lang-btn"); if (!b || b.disabled || b.offsetParent === null) return false; b.click(); return true; },
         SELECT: () => { if (GL.kind !== "play" || !$("vid")) return false; SHEET.videoMode(LIB.vmode ? 0 : 1); return true; } },
  stick(x, y) { if (GL.kind === "play") SHEET.stick(x, y); },      // (the right stick turns the game's box)
  // a reload of the hub (app.js): its tab, its model in close-up as it was
  here: () => ({ kind: GL.kind, room: GL.room ? { id: GL.room.m.id, orient: GL.room.main.orient, zoom: GL.room.zoom, x: GL.room.pan[0] } : null, map: GL.kind === "maps" ? { id: GL.mapId, ...GL.mapView } : null }),
  resume(r) {
    const tab = r.kind && r.kind !== GL.kind && document.querySelector(`.jkinds [data-kind="${r.kind}"]`);
    if (tab) tab.click();
    if (r.map && GL.kind === "maps" && GL.data.maps4) { GL.mapId = r.map.id; m4Show(false); }
    else if (r.map && GL.kind === "maps" && GL.data.maps && glMapOf(r.map.id)) { GL.mapId = r.map.id; GL.mapView = { z: +r.map.z || 1, x: +r.map.x || 0, y: +r.map.y || 0 }; glShowMap(false); }
    const m = r.room && glList().find((x) => x.id === r.room.id);
    if (m) { glRoom(m); if (GL.room && GL.room.m === m) GL.room.set(r.room); }      // (a battle: from its start)
  },
  async show(args) {
    jbMini();
    if (!$("gl-grid") || !GL.lib) {                           // (entering the page: the files may have changed)
      let gallery, jukebox;
      [GL.lib, gallery, jukebox] = await Promise.all([api("library"), api("gallery"), api("jukebox")]);
      LIB.data = SIDE.lib = GL.lib; APP.settings = GL.lib.settings;
      JB.games = jukebox;
      // its games: those of the gallery and of the jukebox (Sylfried, 2026-11-29: the jukebox in Bonus)
      const by = new Map();
      for (const x of gallery) by.set(x.key, { ...x, gallery: true });
      for (const x of jukebox) { const o = by.get(x.key) || { ...x, ready: false }; by.set(x.key, { ...o, jukebox: true, ready: o.ready || x.ready }); }
      GL.games = [...by.values()];
    }
    if (APP.views[APP.current] !== this) return;
    const all = GL.lib.platforms.flatMap((p) => p.games.map((g) => g.key)), asked = args.length >= 2 ? args[0] + "/" + args[1] : null;
    // the hub opened: the game shown last (Sylfried, 2026-12-02; was the one played last), else the Famicom's first playable one
    const fc = GL.lib.platforms.find((p) => p.id === "famicom") || GL.lib.platforms[0];
    const first = fc.games.find((g) => g.status === "playable") || fc.games[0];
    const k = [asked, GL.key, APP.settings.last_game, first && first.key].find((x) => x && all.includes(x)) || all[0];
    if (args[2] === "messages") { GL.kinds[k] = "tiles"; GL.edWant = "message"; }   // (the messages: a part of the Designer since 2026-12-01)
    else if (["display", "sound", "controls"].includes(args[2])) { store("hub.game.settings", args[2]); GL.kinds[k] = "settings"; }   // (their tab since 2026-12-07)
    else if (args[2]) GL.kinds[k] = args[2] === "phone" ? "play" : args[2];
    await glOpen(k);
  },
};
APP.views.library = APP.views.bonus = APP.views.gallery;      // (the library and Bonus one page, Sylfried, 2026-11-29: #/library; #/bonus, #/gallery lead there)
