// The Designer: the map editor, the messages in the game's window, their pictures saved.
"use strict";

// --- the tiles' tab: a map editor as RPG Maker's. At the top left the blocks of the map's kind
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
// --- a picture made in Bonus saved as an image (several formats; hub/gallery.py save_image):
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
// (in the order of the usual drawing programs: select, eyedropper, pencil, eraser, paint bucket, shape;
// then the characters, beside their menu; the keys 1 to 7 in that order)
const GL_ED_TOOLS = [
  ["select", "M4 7V4h3M10 4h4M17 4h3v3M20 10v4M20 17v3h-3M14 20h-4M7 20H4v-3M4 14v-4"],
  // (the eyedropper: the block or the character under it taken, as the right button)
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
  // (the characters put on the map: each at rest as the game shows it, facing the way chosen)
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
      // (a block not shown in the game yet: bought here, 5 points)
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
      // (each facing the way chosen; one that cannot: as it stands)
      const cv = el.querySelector("canvas");
      cv.getContext("2d").drawImage(glSpriteCv(x, x.orients.includes(ed.dir) ? npcFrame({ model: x.id, dir: ed.dir }, 0) : x.poses[x.front] ?? 0), 0, 0);
      if (el.classList.contains("locked")) { cv.insertAdjacentHTML("afterend", glSweep(glShapeUrl(cv, 2))); el.onclick = () => glBuy("char." + x.id, () => { ed.npc = x.id; ed.tool = "npc"; }); return; }
      el.onclick = () => { ed.npc = x.id; if (!x.orients.includes(ed.dir)) ed.dir = x.front; tool("npc"); npcSwatch(); npcPalette(); };
    });
    npcPal.querySelectorAll("[data-d]").forEach((el) => (el.onclick = () => { ed.dir = el.dataset.d; tool("npc"); npcSwatch(); npcPalette(); }));
  };
  npcPick.onclick = () => { npcPalette(); if (open(npcPal, npcPick)) (npcPal.querySelector('.gledblock[aria-pressed="true"]') || npcPal.querySelector(".gledblock")).focus(); };
  // the exports: the map alone (and its characters), everything (the game's screen with the message),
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
    // the scenes: the map saved under a name (the Messages tab shows them behind a message), one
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
  // everything as at first (asked first; undone with Ctrl+Z): the world's blocks, 32 x 20, empty, no character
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
      // (only what is unlocked)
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

// --- a message in the game's dialog window: written here, shown as the game shows its texts
// (its font, its window: 22 letters a line, 8 lines a window, the words not cut), page by page; played letter by letter
// at the game's speed with the beep of its texts; saved as an image (glDesignerExport). The window alone, or on the game's
// screen where the game puts its dialogs. Kept while the hub is open. ---
const GL_MSG = { cols: 22, rows: 8, win: [4, 18, 24, 10], screen: [32, 30], line: 1 };
// Dragon Quest (Famicom: its messages in Japanese): its window and its own letters (hub/gallery.py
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
// the game's screen behind the window (as the game shows it, 256 x 224, its window over the sprites):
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
// (the game's screen as a television showed it: its lines 8 to 231, as the port shows it)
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
// the Designer's two parts (the messages one of them): the map, the message over it
const glEdMode = () => (GL.data && GL.data.maps && GL.data.maps.editor && glEd().mode) || "map";
const glEdModes = () => `<div class="opts gledmodes" role="radiogroup" aria-label="${esc(t("gl.tiles"))}">${["map", "message"].map((k) =>
  `<button type="button" role="radio" class="opt" data-mode="${k}" aria-checked="${glEdMode() === k}">${esc(t("gl.ed.mode." + k))}</button>`).join("")}</div>`;
function glEdModesBind(box) {
  box.querySelectorAll("[data-mode]").forEach((b) => (b.onclick = () => { if (glEdMode() === b.dataset.mode) return; glEd().mode = b.dataset.mode; glShow(); }));
}
// the Designer's characters: loaded once in the game, or bought (5 points each), all of them once the
// game is finished (hub/bonus.py: char.<model>); its blocks the same (tile.<block>)
const glCharOwned = (id) => glOwned("char." + id);
const glTileOwned = (b) => glOwned("tile." + b);
// the exports: everything (the game's screen, the message over it), the map alone, the message alone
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
  // (the backgrounds: the Designer's map, its scenes, the maps of the game unlocked in Maps; the others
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
    cv.classList.toggle("ghost", !S.text && !S.screen);          // (the game's screen never dimmed)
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
  // him where he can walk, or opens (or closes again) a chest or a door there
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
  // the special letters (always there): those of the game's font, put where the text's cursor is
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
// DQ IV's Designer: its messages (as Dragon Warrior's), in the game's message window (its frame: the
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
    const img = glScaled(glImage(m, 0, false), 4), g = img.getContext("2d"), S4 = GL.data.battle.scenes[m.battle], map = S4 && (S4.times[2] || Object.values(S4.times)[0]), src = map && glSceneUrl(map);     // (by day)
    const back = src ? picture(src) : null;
    if (back && back.img) { g.globalCompositeOperation = "destination-over"; g.drawImage(back.img, 0, 0, img.width, img.height); }
    else if (back) back.then((x) => { if (x && cv.isConnected) show(); });
    return img;
  };
  const pageDrawn = (k, screen, shown) => { const P = pages(); return gl4MsgDraw(P[Math.max(0, Math.min(P.length - 1, S.page))], screen, shown, k, screen ? behind() : null); };
  const show = (shown) => {
    const P = pages();
    S.page = Math.max(0, Math.min(P.length - 1, S.page));
    const W = S.screen ? GL4_SCREEN : GL4_WIN, f = Math.max(0.5, Math.min((stage.clientWidth - 40) / W.w, (stage.clientHeight - 70) / W.h)), k = Math.ceil(f);
    const img = pageDrawn(k, S.screen, shown);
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
    { id: "all", name: "screen", render: (k) => pageDrawn(k, true) }, { id: "message", name: "message", render: (k) => pageDrawn(k, false) }]);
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

// the map editor's keys (the tiles' tab), unless something is typed or a window is over it
const glEdKey = (ev) => {
  const box = $("gl-grid"), typing = ["INPUT", "TEXTAREA", "SELECT"].includes(document.activeElement.tagName);
  if (GL.room || GL.peek || !GL.edKeys || !box || !box.classList.contains("gledit") || APP.views[APP.current] !== APP.views.gallery || typing || document.querySelector(".modal")) return;
  if (GL.edKeys(ev)) { ev.preventDefault(); ev.stopPropagation(); }
};
window.addEventListener("keydown", glEdKey, true);
window.addEventListener("keyup", glEdKey, true);
