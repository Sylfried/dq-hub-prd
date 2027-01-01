// The Studio's smooth drawings: a part of the title screen of DQ IV, V or VI (titles.js) drawn on the page of studio.js (its picture, its view, its layers, its elements, its undo), with what a
// picture of the phone needs: round brushes (their size, how soft their edge is, how much is seen through), shapes, a paint bucket that takes near colours, texts in the game's own letters with
// their edge and halo (drawn by the hub: hub/titles.py letters), elements resized by their corners, pictures of the player, the rest of the title screen behind.
"use strict";

const SM_KEYS = { move: "V", select: "M", pencil: "B", erase: "E", fill: "G", pick: "I", line: "L", rect: "R", oval: "O", text: "T" };
const SM = { size: 12, soft: 0, opacity: 100, near: 25, ...JSON.parse(store("hub.studio.brush") || "{}") };      // (the brush, as it was left)
const SM_UNIT = 3 / 4;                                        // (a text's picture is 4 pixels a unit of the phone's screen, the drawing 3)
const stSmoothNew = (w, h) => ({ smooth: true, w, h, frames: [{ cels: {}, ms: 100, items: [] }], layers: [{ id: 1 }], layer: 1, at: 0, undo: [], redo: [], dirty: false });
const stSmoothDoc = async (d) => ({ ...stSmoothNew(d.w, d.h), layers: d.layers, layer: d.layers[d.layers.length - 1].id, frames: await stFramesOf(d.frames, d.layers[0].id) });
// where a picture is not empty: {x, y, w, h}; null: nowhere
function stInked(cv) {
  const d = cv.getContext("2d", { willReadFrequently: true }).getImageData(0, 0, cv.width, cv.height).data;
  let x0 = cv.width, y0 = cv.height, x1 = -1, y1 = -1;
  for (let y = 0, i = 3; y < cv.height; y++) for (let x = 0; x < cv.width; x++, i += 4) if (d[i]) { if (x < x0) x0 = x; if (x > x1) x1 = x; if (y < y0) y0 = y; y1 = y; }
  return x1 < 0 ? null : { x: x0, y: y0, w: x1 - x0 + 1, h: y1 - y0 + 1 };
}
async function stWords(text, style) {                         // a text as the game writes its own -> its picture
  const got = await tiCall("studio_text", { language: undefined, text, style, part: "drawing" });
  ST.lacks = got.lacks;
  return stCopy(await picture(got.png));
}

// --- the bar: back to the title screen, a picture added, the drawing exported, removed, saved ---
function smHead(box, D) {
  box.innerHTML = `<button type="button" class="btn" id="sm-back">${stIcon(ST_ICONS.back, 16)}<span>${esc(t("st.title"))}</span></button>
    <span class="strong">${esc(t("ti." + ST.part))}</span><span class="muted small">${esc(langName(ST.lang))}</span>${D.dirty ? `<span class="stdirty" title="${esc(t("st.unsaved"))}" aria-label="${esc(t("st.unsaved"))}"></span>` : ""}
    <span class="stbarend"><button type="button" class="btn" id="sm-add">${stIcon(ST_ICONS.upload, 16)}<span>${esc(t("st.picture"))}</span></button>
    <button type="button" class="btn" id="st-export">${stIcon(GL_ED_ICONS.export, 16)}<span>${esc(t("gl.ed.export"))}</span></button>
    ${D.saved ? `<button type="button" class="btn icon" id="st-delete" title="${esc(t("ti.draw.delete"))}" aria-label="${esc(t("ti.draw.delete"))}">${stIcon(GL_ED_ICONS.delete, 16)}</button>` : ""}
    <button type="button" class="btn btn-a" id="st-save">${stIcon(ST_ICONS.save, 16)}<span>${esc(t("st.save.back"))}</span></button></span>`;
  const leave = async () => { delete ST.docs[stId()]; await D.back(); };
  $("sm-back").onclick = async () => { if (D.undo.length && D.dirty && !(await stAsk(t("st.discard"), t("st.discard.ok")))) return; await leave(); };
  $("sm-add").onclick = smAdd;
  $("st-export").onclick = (ev) => stExport(ev.currentTarget);
  $("st-save").onclick = async () => {
    stCommit();
    try { await busy($("st-save"), D.done(stDesign(D), stFlat(stFrame()))); } catch (e) { toast(e.message, true); return; }
    await leave();
  };
  if ($("st-delete")) $("st-delete").onclick = async () => {
    if (!(await stAsk(t("ti.draw.delete.ask"), t("ti.draw.delete")))) return;
    try { await D.remove(); } catch (e) { toast(e.message, true); return; }
    await leave();
  };
}
function smAdd() {                                            // a picture of the player, as an element as big as there is room for
  const inp = document.createElement("input");
  inp.type = "file"; inp.accept = "image/*";
  inp.onchange = async () => {
    if (!inp.files[0]) return;
    const url = URL.createObjectURL(inp.files[0]);
    try { smPut(stCopy(await picture(url))); } catch (e) { toast(t("st.picture.wrong"), true); } finally { URL.revokeObjectURL(url); }
  };
  inp.click();
}
function smPut(cv, w = cv.width, h = cv.height) {             // an element in the middle of the drawing
  const D = stDoc(), k = Math.min(1, D.w * 0.9 / w, D.h * 0.9 / h);
  stItem(cv, Math.round((D.w - w * k) / 2), Math.round((D.h - h * k) / 2), true);
  const it = stChosen();
  it.w = Math.max(1, Math.round(w * k)); it.h = Math.max(1, Math.round(h * k));
  stSelShow(); stDraw();
}

// --- the side: the text chosen, the colour, the brush; the layers (studio.js); the pictures to use ---
const smChosen = () => { const it = ST.item != null && stFrame().items.find((x) => x.id === ST.item); return it || null; };
function smSide(box) {
  const tab = ST.sideTab = ST.sideTab || store("hub.studio.tab") || "draw", it = smChosen(), text = it && it.text;
  const slide = (k, min, max, unit) => `<label class="field"><span class="lbl smval">${esc(t("st.brush." + k))}<output>${SM[k]}${unit}</output></span><input type="range" data-b="${k}" min="${min}" max="${max}" step="1" value="${SM[k]}"></label>`;
  const S = text && text.style, colour = (k) => `<label class="btn small ticol"><input type="color" data-s="${k}" value="${S[k]}" aria-label="${esc(t("ti." + k))}"><i class="stsw" style="--c:${S[k]}"></i><span>${esc(t("ti." + k))}</span></label>`;
  const width = (k, max) => `<input type="range" data-s="${k}" min="0" max="${max}" step="0.1" value="${S[k]}" aria-label="${esc(t("ti." + k))}">`;
  const sw = (c) => `<button type="button" class="stsw${c.toLowerCase() === ST.color.toLowerCase() ? " on" : ""}" data-c="${c}" style="--c:${c}" title="${c}" aria-label="${c}"></button>`;
  const acts = it ? `<section class="stsec smacts"><button type="button" class="btn small" id="sm-merge">${esc(t("st.item.merge"))}</button><button type="button" class="btn small ghost" id="sm-remove">${esc(t("st.item.remove"))}</button></section>` : "";
  const words = text ? `<section class="stsec"><h2 class="lbl">${esc(t("st.text"))}</h2><textarea class="inp" id="sm-text" rows="2" maxlength="500" aria-label="${esc(t("st.text"))}">${esc(text.value)}</textarea><p class="small tilacks" id="sm-lacks" role="status"></p>
      <label class="field"><span class="lbl">${esc(t("ti.font"))}</span><select class="sel" data-s="font">${TI_FONTS.map((f) => `<option value="${f}"${S.font === f ? " selected" : ""}>${esc(t("ti.font." + f))}</option>`).join("")}</select></label>
      <label class="field"><span class="lbl">${esc(t("ti.size"))}</span><input type="range" data-s="size" min="6" max="90" step="0.5" value="${S.size}"></label>
      <span class="tieffect">${colour("color")}${S.relief === undefined ? "" : `<label class="tirelief"><span class="small">${esc(t("ti.relief"))}</span>${width("relief", 100)}</label>`}</span>${["edge", "glow"].map((k) => `<span class="tieffect">${colour(k)}${S.relief === undefined ? "" : colour(k + "_mid")}${width(k + "_w", k === "edge" ? 8 : 10)}</span>`).join("")}</section>` : "";
  const draw = `${words}${acts}<section class="stsec"><h2 class="lbl">${esc(t("st.colors"))}</h2><div class="stcur"><span class="stsw big" style="--c:${ST.color}"></span><label class="btn small"><input type="color" id="st-color" value="${ST.color.slice(0, 7)}"><span>${esc(t("st.color.other"))}</span></label></div>
      <div class="stsws">${smColours().map(sw).join("")}</div></section>
    <section class="stsec"><h2 class="lbl">${esc(t("st.brush"))}</h2>${slide("size", 1, 120, " px")}${slide("soft", 0, 100, " %")}${slide("opacity", 1, 100, " %")}${ST.tool === "fill" ? slide("near", 0, 100, " %") : ""}
      ${["rect", "oval"].includes(ST.tool) ? `<label class="check"><input type="checkbox" id="st-filled"${ST.filled ? " checked" : ""}><span>${esc(t("st.filled.shape"))}</span></label>` : ""}</section>`;
  box.innerHTML = `<div class="sttabs" role="tablist" aria-label="${esc(t("st.title"))}">${[["draw", t("st.tab.draw")], ["layers", t("st.layers")], ["elements", t("st.elements")]]
    .map(([k, label]) => `<button type="button" class="stab" role="tab" data-tab="${k}" aria-selected="${k === tab}">${esc(label)}</button>`).join("")}</div>`
    + (tab === "layers" ? `<section class="stsec" id="st-layers"></section>` : tab === "elements" ? `<section class="stsec"><p class="muted small">${esc(t("st.elements.d"))}</p><div class="tisubs smels">${TI.data.subtitles.map((s) =>
      `<button type="button" class="tisub" data-el="${s.id}"><img src="${tiUrl("title." + s.id)}" alt="" loading="lazy"><span class="tiname">${esc(s.languages.map(langName).join(", "))}</span><span class="muted small">${esc(t(s.id.startsWith("ds.") ? "ti.from.ds" : "ti.from.mobile"))}</span></button>`).join("")}</div></section>` : draw);
  box.querySelectorAll("[data-tab]").forEach((b) => (b.onclick = () => { ST.sideTab = b.dataset.tab; store("hub.studio.tab", ST.sideTab); stSide(); }));
  box.querySelectorAll("[data-c]").forEach((b) => (b.onclick = () => smColour(b.dataset.c)));
  if ($("st-color")) $("st-color").oninput = (ev) => { ST.color = ev.target.value.toUpperCase(); box.querySelector(".stsw.big").style.setProperty("--c", ST.color); };
  if ($("st-filled")) $("st-filled").onchange = (ev) => { ST.filled = ev.target.checked; };
  box.querySelectorAll("[data-b]").forEach((i) => (i.oninput = () => { SM[i.dataset.b] = +i.value; i.parentNode.querySelector("output").textContent = i.value + (i.dataset.b === "size" ? " px" : " %"); store("hub.studio.brush", JSON.stringify({ size: SM.size, soft: SM.soft, opacity: SM.opacity, near: SM.near })); }));
  box.querySelectorAll("[data-el]").forEach((b) => (b.onclick = async () => { const s = TI.data.subtitles.find((x) => x.id === b.dataset.el), k = 3, cv = stCopy(await tiPicture("title." + s.id)); smPut(cv, s.size[0] * k, s.size[1] * k); }));
  for (const [id, a] of [["sm-merge", "merge"], ["sm-remove", "remove"]]) if ($(id)) $(id).onclick = () => { stItemAct(a); stSide(); };
  if (words && tab === "draw") {
    $("sm-text").oninput = () => smRewrite({ value: $("sm-text").value });
    box.querySelectorAll("[data-s]").forEach((i) => (i.oninput = () => {
      const v = i.type === "range" ? +i.value : i.type === "color" ? i.value.toUpperCase() : i.value;
      if (i.type === "color") i.parentNode.querySelector(".stsw").style.setProperty("--c", v);
      smRewrite({ style: { ...smChosen().text.style, [i.dataset.s]: v } });
    }));
  }
  stLayers();
}
function smColour(c) { ST.color = c; stSide(); }
function smColours() {                                        // the title screen's: its letters', its edges', then those the most seen in its subtitle and logo
  if (ST.smColours && ST.smColours.key === ST.key) return ST.smColours.list;
  const L = TI.data.looks.tap, list = [L.color, L.edge, "#000000"], count = new Map();
  for (const p of Object.values(TI.imgs)) p.then((im) => {
    const k = Math.min(1, 160 / im.width), c = stCanvas(Math.max(1, Math.round(im.width * k)), Math.max(1, Math.round(im.height * k))), g = c.getContext("2d");
    g.drawImage(im, 0, 0, c.width, c.height);
    const d = g.getImageData(0, 0, c.width, c.height).data;
    for (let i = 0; i < d.length; i += 4) if (d[i + 3] > 200) { const x = "#" + [d[i], d[i + 1], d[i + 2]].map((v) => (v & 0xE0 | v >> 3 & 0x1C).toString(16).padStart(2, "0")).join("").toUpperCase(); count.set(x, (count.get(x) || 0) + 1); }
  }).catch(() => {});
  ST.smColours = { key: ST.key, list };
  setTimeout(() => { list.push(...[...count.entries()].sort((a, b) => b[1] - a[1]).map(([c]) => c).filter((c) => !list.includes(c)).slice(0, 33)); if (stSmooth() && ST.sideTab === "draw" && !(document.activeElement || {}).closest?.("#st-side")) stSide(); }, 400);
  return list;
}

// --- the texts: written at the side, drawn again by the hub (one at a time, the last one always), as big as they were made ---
function smRewrite(change) {
  const it = smChosen();
  if (!it || !it.text) return;
  if (!it.kept) { stKeep("frames"); const now = smChosen(); now.kept = true; }      // (one step of the undo for a text changed at one go)
  const now = smChosen();
  now.text = { ...now.text, ...change };
  stDirty();
  ST.rewrite = now.id;
  if (!ST.writing) smWrite();
}
async function smWrite() {
  while (ST.rewrite != null) {
    const id = ST.rewrite, it = stFrame().items.find((x) => x.id === id), want = it && it.text;
    ST.rewrite = null;
    if (!want) break;
    ST.writing = true;
    try {
      const cv = await stWords(want.value.trim() ? want.value : " ", want.style), kx = stW(it) / it.cv.width, ky = stH(it) / it.cv.height, cx = it.x + stW(it) / 2, cy = it.y + stH(it) / 2;
      Object.assign(it, { cv, w: Math.max(1, Math.round(cv.width * kx)), h: Math.max(1, Math.round(cv.height * ky)) });
      it.x = cx - it.w / 2; it.y = cy - it.h / 2;
      if ($("sm-lacks")) $("sm-lacks").textContent = ST.lacks ? t("ti.lacks", { list: [...ST.lacks].join(" ") }) : "";
      stDraw();
    } catch (e) { toast(e.message, true); } finally { ST.writing = false; }
  }
}
function smWords(all) { ST.sideTab = "draw"; stSide(); const f = $("sm-text"); if (f) { f.focus(); if (all) f.select(); } }
async function smNewText(p) {
  const text = t("st.text"), style = { ...TI.data.looks[ST.part] }, cv = await stWords(text, style), w = Math.round(cv.width * SM_UNIT), h = Math.round(cv.height * SM_UNIT);
  stItem(cv, Math.round(p[0] - w / 2), Math.round(p[1] - h / 2), true, { value: text, style });
  Object.assign(smChosen(), { w, h });
  stDraw(); smWords(true);
}

// --- an element resized: its corners keep its proportions (Shift: not), its sides stretch it; a text is then written at that size ---
function smHandles(el, on) {
  if (!!el.firstChild === on) return;
  el.innerHTML = on ? ["nw", "n", "ne", "e", "se", "s", "sw", "w"].map((h) => `<i class="tih tih-${h}" data-h="${h}"></i>`).join("") : "";
}
function smSizing(h, from) {
  stKeep("frames");
  const it = smChosen(), { x, y } = it, w = stW(it), hh = stH(it), hx = h.includes("e") ? 1 : h.includes("w") ? -1 : 0, hy = h.includes("s") ? 1 : h.includes("n") ? -1 : 0;
  return (p, free) => {
    if (!p) {                                                 // (let go: a text is written again at its new size, as sharp as it can be)
      const k = stH(it) / hh;
      if (it.text && k !== 1 && Math.abs(stW(it) / w - k) < 0.02) smResized(it, k, w / it.cv.width, hh / it.cv.height); else stSide();
      return;
    }
    let nw = Math.max(2, w + hx * (p[0] - from[0])), nh = Math.max(2, hh + hy * (p[1] - from[1]));
    if (hx && hy && !free) { const k = Math.max(nw / w, nh / hh); nw = w * k; nh = hh * k; }
    Object.assign(it, { w: Math.round(nw), h: Math.round(nh), x: hx < 0 ? x + w - Math.round(nw) : x, y: hy < 0 ? y + hh - Math.round(nh) : y });
    stDirty(); stDraw();
  };
}
async function smResized(it, k, kx, ky) {                     // (k: how much; kx, ky: how a pixel of its picture was shown)
  const size = Math.min(200, Math.max(4, Math.round(it.text.style.size * k * 100) / 100)), more = k * it.text.style.size / size, cx = it.x + stW(it) / 2, cy = it.y + stH(it) / 2;
  it.text = { ...it.text, style: { ...it.text.style, size } };
  const cv = await stWords(it.text.value, it.text.style).catch(() => null);
  if (!cv) return;
  Object.assign(it, { cv, w: Math.round(cv.width * kx * more), h: Math.round(cv.height * ky * more) });
  it.x = cx - it.w / 2; it.y = cy - it.h / 2;
  stSide(); stSelShow(); stDraw();
}

// --- the brush, the shapes ---
const smEach = (c) => { c.lineCap = c.lineJoin = "round"; c.lineWidth = Math.max(0.5, SM.size * (1 - SM.soft / 220)); c.strokeStyle = c.fillStyle = ST.color; };
function smTrace(g) {                                         // the stroke being drawn, on a context: its path at once (no darker where it crosses itself)
  const S = ST.stroke, [a, b] = [S.pts[0], S.pts[S.pts.length - 1]], blur = SM.soft / 100 * SM.size / 4;
  g.save(); smEach(g);
  g.globalAlpha = SM.opacity / 100;
  if (blur > 0.2) g.filter = `blur(${blur}px)`;
  if (S.kind === "erase") g.globalCompositeOperation = "destination-out";
  g.beginPath();
  if (S.kind === "rect") g.rect(Math.min(a[0], b[0]), Math.min(a[1], b[1]), Math.abs(b[0] - a[0]), Math.abs(b[1] - a[1]));
  else if (S.kind === "oval") g.ellipse((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, Math.abs(b[0] - a[0]) / 2, Math.abs(b[1] - a[1]) / 2, 0, 0, 2 * Math.PI);
  else {
    g.moveTo(...a);
    if (S.pts.length < 3) g.lineTo(b[0] + 0.01, b[1]);
    else { for (let i = 1; i < S.pts.length - 1; i++) { const p = S.pts[i], q = S.pts[i + 1]; g.quadraticCurveTo(p[0], p[1], (p[0] + q[0]) / 2, (p[1] + q[1]) / 2); } g.lineTo(...b); }
  }
  if (ST.filled && ["rect", "oval"].includes(S.kind)) g.fill(); else g.stroke();
  g.restore();
}
function smLive(f) { const c = stCopy(stCel(f)); smTrace(c.getContext("2d")); return c; }      // (the layer drawn on with the stroke being drawn)
function smDown(p, ev) {
  const kind = { pencil: "pencil", erase: "erase", line: "line", rect: "rect", oval: "oval" }[ST.tool];
  if (["erase", "fill"].includes(ST.tool)) {                  // (what is taken out of an element: it is put in the drawing first)
    const it = stFrame().items.filter((x) => x.layer === stDoc().layer && stIn(x, p)).pop();
    if (it) { ST.item = it.id; stItemAct("merge"); }
  } else if (kind && stFrame().items.some((x) => x.layer === stDoc().layer)) stLayerAct("add");      // (over the elements: on a layer of its own, above theirs)
  if (kind) { ST.stroke = { kind, pts: [p, p] }; stDraw(); return true; }
  if (ST.tool === "fill") { stKeep(); smFill(stCel(stFrame()), p); stDirty(); stDraw(); return true; }
  if (ST.tool === "pick") {                                   // (what is seen there: the drawing, else the screen behind)
    const c = stCopy(stDoc().behind), g = c.getContext("2d"); g.drawImage(stFlat(stFrame()), 0, 0);
    const d = g.getImageData(p[0], p[1], 1, 1).data;
    if (d[3]) smColour("#" + [d[0], d[1], d[2]].map((v) => v.toString(16).padStart(2, "0")).join("").toUpperCase());
    return true;
  }
  if (ST.tool === "text") {
    const it = stTextAt(p);
    if (it) { stTool("move"); ST.item = it.id; stSelShow(); smWords(true); } else smNewText(p).catch((e) => toast(e.message, true));
    return true;
  }
  void ev;
  return false;
}
function smMove(p0, p, ev) {
  const S = ST.stroke;
  if (!S) return ["fill", "pick", "text"].includes(ST.tool);
  if (S.kind === "pencil" || S.kind === "erase") { const q = S.pts[S.pts.length - 1]; if (Math.hypot(p[0] - q[0], p[1] - q[1]) < 1) return true; S.pts.push(p); }
  else {
    let q = p;
    if (ev.shiftKey) {                                        // (a square, a circle, a straight line)
      const dx = p[0] - p0[0], dy = p[1] - p0[1], n = Math.max(Math.abs(dx), Math.abs(dy));
      q = S.kind !== "line" ? [p0[0] + Math.sign(dx) * n, p0[1] + Math.sign(dy) * n] : Math.abs(dx) > 2 * Math.abs(dy) ? [p[0], p0[1]] : Math.abs(dy) > 2 * Math.abs(dx) ? [p0[0], p[1]] : [p0[0] + Math.sign(dx) * n, p0[1] + Math.sign(dy) * n];
    }
    S.pts = [p0, q];
  }
  stDraw();
  return true;
}
function smUp() {
  if (!ST.stroke) return ["fill", "pick", "text"].includes(ST.tool);
  stKeep(); smTrace(stCel(stFrame()).getContext("2d"));
  ST.stroke = null; stDirty(); stDraw();
  return true;
}
function smFill(cv, [x, y]) {                                 // the colours near the one there, one pixel further: nothing left at the edge of a smooth line
  const { width: w, height: h } = cv, g = cv.getContext("2d"), img = g.getImageData(0, 0, w, h), d = img.data;
  if (x < 0 || y < 0 || x >= w || y >= h) return;
  const at = (y * w + x) * 4, from = [d[at], d[at + 1], d[at + 2], d[at + 3]], most = SM.near * 2.55, seen = new Uint8Array(w * h), stack = [y * w + x];
  const near = (i) => { i *= 4; return from[3] < 8 && d[i + 3] < 8 ? true : Math.max(Math.abs(d[i] - from[0]), Math.abs(d[i + 1] - from[1]), Math.abs(d[i + 2] - from[2]), Math.abs(d[i + 3] - from[3])) <= most; };
  while (stack.length) {
    const i = stack.pop(), px = i % w;
    if (seen[i] || !near(i)) continue;
    seen[i] = 1;
    if (px > 0) stack.push(i - 1);
    if (px < w - 1) stack.push(i + 1);
    if (i >= w) stack.push(i - w);
    if (i < w * (h - 1)) stack.push(i + w);
  }
  const c = [1, 3, 5].map((i) => parseInt(ST.color.slice(i, i + 2), 16)), k = SM.opacity / 100;
  for (let i = 0; i < seen.length; i++) {
    const px = i % w, edge = !seen[i] && ((px > 0 && seen[i - 1]) || (px < w - 1 && seen[i + 1]) || seen[i - w] || seen[i + w]);
    if (!seen[i] && !edge) continue;
    const j = i * 4, a = d[j + 3] / 255;
    if (edge) {                                               // (under what is already there)
      const b = a + k * (1 - a);
      if (b) for (let n = 0; n < 3; n++) d[j + n] = (d[j + n] * a + c[n] * k * (1 - a)) / b;
      d[j + 3] = b * 255;
    } else {
      const b = k + a * (1 - k);
      for (let n = 0; n < 3; n++) d[j + n] = (c[n] * k + d[j + n] * a * (1 - k)) / b;
      d[j + 3] = b * 255;
    }
  }
  g.putImageData(img, 0, 0);
}

// --- behind the drawing: the title screen without the part; the brush's round under the pointer ---
function smBehind(plane, cv) {
  const D = stDoc(), c = stCopy(D.behind), ring = document.createElement("i");
  c.id = "st-behind"; c.className = "stbehind"; c.hidden = ST.behind === false;
  plane.insertBefore(c, cv);
  ring.id = "sm-ring"; ring.className = "smring"; ring.hidden = true;
  plane.append(ring);
  plane.parentNode.onpointerleave = () => (ring.hidden = true);
}
function smCursor([x, y]) {
  const ring = $("sm-ring"), on = ["pencil", "erase", "line", "rect", "oval"].includes(ST.tool);
  if (!ring) return;
  ring.hidden = !on;
  if (on) ring.style.cssText = `left:${x - SM.size / 2}px;top:${y - SM.size / 2}px;width:${SM.size}px;height:${SM.size}px`;
}
