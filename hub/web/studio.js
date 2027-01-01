// --- The Studio (a main tab between the Library and the Translator; hub/studio.py): a game's title
// screen redrawn from what the hub reads in the player's own files (hub/gallery.py models: its title screen and its
// animation, its logo, its graphics; the game's font), on as many frames as an animation needs. Dragon Warrior and Dragon
// Quest (Famicom); DQ IV, V and VI: titles.js.
// Tools: select (and move what is selected, cut, copy, paste), pencil, eraser, paint bucket, eyedropper, line, rectangle,
// text in the game's font, the game's elements (a part of one of its pictures, placed as a selection); the frames under
// the picture (added, copied, moved, removed, each its duration), the previous one seen through, played; undo and redo.
// A title screen for each language, as the translations' packs: the language chosen in the bar
// (those made, then another added); each one open stays as it is while the hub is open (ST.docs); saved, exported as
// pictures or animations. A drawing of DQ IV, V and VI (a part of their title screen: ST.part, its document `smooth`) has the same page, one frame, tools of its own: drawing.js. ---
const ST = { key: null, lang: null, data: null, list: [], docs: {}, tool: "pencil", color: "#FCFCFC", size: 1, filled: false, grid: true, onion: false, all: false, text: 1,
             clip: null, playing: null, wanted: null };
const ST_GAMES = ["nes/dq1", "famicom/dq1", "mobile/dq4", "mobile/dq5", "mobile/dq6"];
const ST_IN_GAME = ["nes/dq1", "mobile/dq4", "mobile/dq5", "mobile/dq6"];                                 // (the games whose port and exported ROM take it: hub/studio.py IN_GAME)
const ST_KEYS = { move: "V", select: "M", pencil: "B", erase: "E", fill: "G", pick: "I", line: "L", rect: "R", text: "T" };
const ST_ICONS = {
  move: "M5 3l14 7-6 2-3 6z", upload: "M12 15V3M7 8l5-5 5 5M4 15v5h16v-5",
  select: "M4 7V4h3M10 4h4M17 4h3v3M20 10v4M20 17v3h-3M14 20h-4M7 20H4v-3M4 14v-4",
  pencil: "M4 20l1-4L16 5l3 3L8 19l-4 1zM14 7l3 3", erase: "M15 4l5 5-10 10H6l-3-3zM9 10l5 5M11 20h9",
  fill: "M4 11l7-7 7 7-7 7zM4 11h14M20 15s1.6 2.1 1.6 3.2a1.6 1.6 0 0 1-3.2 0c0-1.1 1.6-3.2 1.6-3.2z",
  pick: "M3 21l1-3 9-9M11 7l6 6M14.5 4.5a2.1 2.1 0 0 1 3 0l2 2a2.1 2.1 0 0 1 0 3L17 12l-5-5z",
  line: "M5 19L19 5", rect: "M4 6h16v12H4z", oval: "M12 6c5 0 9 2.7 9 6s-4 6-9 6-9-2.7-9-6 4-6 9-6z", back: "M15 5l-7 7 7 7", text: "M5 5h14M12 5v14M9 19h6",
  add: "M12 5v14M5 12h14", left: "M15 5l-7 7 7 7", right: "M9 5l7 7-7 7", play: "M7 4l13 8-13 8z", stop: "M6 6h12v12H6z",
  onion: "M9 9h11v11H9zM4 4h11v11", merge: "M12 3v10M7 8l5 5 5-5M4 17l8 4 8-4", toLayer: "M3 9l9 5 9-5-9-5zM12 17v4M9 19l3 3 3-3", up: "M12 19V5M6 11l6-6 6 6", down: "M12 5v14M6 13l6 6 6-6",
  eye: "M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7S2 12 2 12zM12 9.2a2.8 2.8 0 1 0 0 5.6 2.8 2.8 0 0 0 0-5.6z",
  hidden: "M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7S2 12 2 12zM12 9.2a2.8 2.8 0 1 0 0 5.6 2.8 2.8 0 0 0 0-5.6zM4 4l16 16", all: "M12 3l9 5-9 5-9-5zM3 12l9 5 9-5M3 16l9 5 9-5", grid: "M4 4h16v16H4zM4 9.3h16M4 14.7h16M9.3 4v16M14.7 4v16", save: "M5 4h11l3 3v13H5zM8 4v5h7V4M8 20v-6h8v6",
};
const ST_UNDO = 60;
const stIcon = (d, n = 18) => glIcon(d, n);
const stTip = (k, keys) => esc(t(k) + (keys ? ` (${keys})` : ""));
const stId = () => ST.key + "|" + ST.lang + (ST.part ? "|" + ST.part : ""), stDoc = () => ST.docs[stId()];
const stSmooth = () => !!(stDoc() && stDoc().smooth);
const stFrame = () => { const D = stDoc(); return D && D.frames[D.at]; };
// the frames a change is made on (a title screen animated, its every frame changed at once): the one
// shown, or all of them
const stTargets = () => (ST.all ? stDoc().frames : [stFrame()]);
const stCanvas = (w, h) => { const c = document.createElement("canvas"); c.width = w; c.height = h; return c; };
function stCopy(src) { const c = stCanvas(src.width, src.height); c.getContext("2d").drawImage(src, 0, 0); return c; }
const stCtx = (cv) => { const g = cv.getContext("2d", { willReadFrequently: true }); g.imageSmoothingEnabled = stSmooth(); g.imageSmoothingQuality = "high"; return g; };
const stW = (it) => it.w || it.cv.width, stH = (it) => it.h || it.cv.height;      // (an element's size: its picture's, or its own in a smooth drawing)
// a frame: a drawing a layer (its cels; layers, D.layers from the bottom, D.layer the one drawn on),
// the elements added on a layer (a logo, a text: moved with the mouse until put in its drawing), its duration
const stCel = (f, id = stDoc().layer) => f.cels[id] || (f.cels[id] = stCanvas(stDoc().w, stDoc().h));
const stLayerOf = (id) => stDoc().layers.find((l) => l.id === id);
const stSeen = () => stDoc().layers.filter((l) => !l.hidden);
function stPaint(g, f, skip) {
  for (const l of stSeen()) {
    g.globalAlpha = (l.opacity ?? 100) / 100;                   // (a layer's opacity: its drawing and its elements)
    const cel = ST.stroke && l.id === stDoc().layer ? smLive(f) : f.cels[l.id];
    if (cel) g.drawImage(cel, 0, 0);
    for (const it of f.items) if (it.layer === l.id && it.id !== skip) g.drawImage(it.cv, it.x, it.y, stW(it), stH(it));
  }
  g.globalAlpha = 1;
}
function stFlat(f) { const D = stDoc(), c = stCanvas(D.w, D.h); stPaint(c.getContext("2d"), f); return c; }
const stCopyFrame = (f) => ({ cels: { ...f.cels }, ms: f.ms, items: f.items.map((it) => ({ ...it })) });
const stSnap = () => { const D = stDoc(); return { frames: D.frames.map(stCopyFrame), layers: D.layers.map((l) => ({ ...l })), layer: D.layer, at: D.at }; };
const stAnimated = () => { const T = ST.title, idle = T.anims.find((a) => a.id === T.idle); return !!(idle && idle.steps[0] && T.frames.length > 1); };
// a model's picture (hub/gallery.py: palette indices, or pieces of a texture) as a canvas
function stPicture(m, fi = 0) {
  const src = glImage(m, fi);
  if (!(src instanceof ImageData)) return stCopy(src);
  const c = stCanvas(src.width, src.height); c.getContext("2d").putImageData(src, 0, 0); return c;
}

APP.views.studio = {
  async show(args) {
    SIDE.only = new Set(ST_GAMES); SIDE.go = (k) => go("#/studio/" + k);
    const asked = args.length >= 2 ? args[0] + "/" + args[1] : null;
    const key = ST_GAMES.includes(asked) ? asked : ST_GAMES.includes(store("hub.studio.game")) ? store("hub.studio.game") : ST_GAMES[0];
    if (!SIDE.lib) SIDE.lib = await api("library").catch(() => null);
    if (APP.views[APP.current] !== this) return;
    store("hub.studio.game", key);
    if (SIDE.lib) whenShown(() => sideAt(key));
    $("view").innerHTML = `<div class="studio"><h1 class="sr">${esc(t("nav.studio"))}</h1>
      <header class="ghead"><div class="ghrow"><div role="tablist" class="hscroll" id="st-plats" aria-label="${esc(t("platforms"))}"></div><span class="stwhat">${esc(t("st.title"))}</span>${introButton()}</div></header>
      <div class="stbody" id="st-body"><div class="skel sk-cards"></div></div></div>`;
    const own = TI_KEYS.includes(key);
    intro(own ? "titles" : "studio");
    if (SIDE.lib) platTabs($("st-plats"), sideVersions(key).filter((e) => ST_GAMES.includes(e.key)), key, (k) => go("#/studio/" + k));
    ST.key = key; ST.part = null; stStop();
    if (own) { await tiShow(key); return; }
    const [platform, game] = key.split("/");
    let data = null, list = [];
    const e = SIDE.lib && sideVersions(key).find((x) => x.key === key);
    if (!e || e.provided) try { [data, list] = await Promise.all([api("gallery_models", { platform, game, lang: LANG }), api("studio_designs", { platform, game })]); } catch (e) { data = null; }
    if (APP.views[APP.current] !== this || ST.key !== key) return;
    if (!data) { $("st-body").innerHTML = `<p class="muted stnone">${esc(t("st.files"))}</p>`; return; }
    ST.data = data; ST.list = list;
    ST.els = data.models.filter((m) => m.kind === "resources" && m.group !== "palettes");
    ST.title = ST.els.find((m) => m.id === "title.title_screen");
    if (!ST.title) { $("st-body").innerHTML = `<p class="muted stnone">${esc(t("st.none"))}</p>`; return; }
    glGameFont();
    if (document.fonts) await document.fonts.load('32px "gf-nes"').catch(() => {});
    if (APP.views[APP.current] !== this || ST.key !== key) return;
    // (its language: the one shown last, else the first made, else the game's, else the hub's)
    const made = list.map((x) => x.language), was = store("hub.studio.lang." + key), mine = (APP.settings.game_languages || {})[oneGame(key)];
    await stLanguage(was || made[0] || mine || LANG);
  },
};
// a language shown: its title screen as it is open, else as it was saved, else the game's (not saved yet)
async function stLanguage(code) {
  ST.lang = code; store("hub.studio.lang." + ST.key, code);
  if (!stDoc()) {
    try { stOpen(ST.list.some((x) => x.language === code) ? await stLoad(code) : stNew(true)); } catch (e) { toast(e.message, true); stOpen(stNew(true)); }
  }
  ST.sel = null; ST.float = null; ST.view = null;
  stPage();
}

// --- a creation: its frames (a canvas each, its duration), the one shown, its undo ---
function stNew(original) {
  const T = ST.title, fps = ST.data.fps || 60, w = T.frames[0].w, h = T.frames[0].h;
  const D = { saved: false, w, h, frames: [], layers: [{ id: 1 }], layer: 1, at: 0, undo: [], redo: [], dirty: false };
  if (original && stAnimated()) {                            // (its animation as the game plays it: a frame a step)
    const pics = T.frames.map((f, i) => stPicture(T, i)), step = T.anims.find((a) => a.id === T.idle).steps[0];
    step.frames.forEach((fi, i) => D.frames.push({ cels: { 1: stCopy(pics[fi]) }, ms: Math.max(17, Math.round(step.times[i] * 1000 / fps)), items: [] }));
  } else if (original) D.frames.push({ cels: { 1: stPicture(T, T.poses[T.front] ?? 0) }, ms: 100, items: [] });
  else { const c = stCanvas(w, h), g = c.getContext("2d"); g.fillStyle = "#000"; g.fillRect(0, 0, w, h); D.frames.push({ cels: { 1: c }, ms: 100, items: [] }); }
  return D;
}
function stOpen(D) { ST.docs[stId()] = D; ST.sel = null; ST.float = null; ST.view = null; }
async function stLoad(language) {
  const [platform, game] = ST.key.split("/"), d = await api("studio_load", { platform, game, language });
  const layers = d.layers && d.layers.length ? d.layers : [{ id: 1 }];
  return { saved: true, w: d.w, h: d.h, frames: await stFramesOf(d.frames, layers[0].id), layers, layer: layers[layers.length - 1].id, at: 0, undo: [], redo: [], dirty: false };
}
// frames as saved ([{cels: {layer: png}, ms, items: [{id, png, x, y, layer, text}]}]; before the layers: png, the one) made canvases
async function stFramesOf(list, first = 1) {
  const pic = (src) => new Promise((ok) => { const img = new Image(); img.onload = () => ok(stCopy(img)); img.onerror = () => ok(null); img.src = src; });
  const frames = await Promise.all(list.map(async (f) => {
    const cels = {};
    for (const [id, png] of Object.entries(f.cels || { [first]: f.png })) { const c = await pic(png); if (c) cels[id] = c; }
    const items = await Promise.all((f.items || []).map(async (it) => ({ id: it.id, x: it.x, y: it.y, layer: it.layer || first, cv: await pic(it.png), ...(it.w ? { w: it.w, h: it.h } : {}), ...(it.text ? { text: it.text } : {}) })));
    items.forEach((it) => (ST.ids = Math.max(ST.ids || 0, it.id)));
    return { cels, ms: f.ms, items: items.filter((it) => it.cv) };
  }));
  return frames;
}
// a window of app.js (modal), its button beside Close
function stModal(html, ok, cls) {
  const box = modal(html, cls), b = document.createElement("button");
  b.type = "button"; b.className = "btn btn-a"; b.textContent = ok;
  box.querySelector(".modalbox > .acts").prepend(b);
  return { box, ok: b };
}
function stAsk(text, label) {
  return new Promise((done) => {
    const { box, ok } = stModal(`<p>${esc(text)}</p>`, label);
    ok.focus();
    ok.onclick = () => { box.remove(); done(true); };
    box.querySelectorAll("[data-close]").forEach((b) => b.addEventListener("click", () => done(false)));
    box.addEventListener("click", (ev) => { if (ev.target === box) done(false); });
  });
}
const stDesign = (D) => ({ w: D.w, h: D.h, layers: D.layers,
  frames: D.frames.map((f) => ({ cels: Object.fromEntries(D.layers.filter((l) => f.cels[l.id]).map((l) => [l.id, f.cels[l.id].toDataURL("image/png")])), ms: f.ms,
    items: f.items.map((it) => ({ id: it.id, png: it.cv.toDataURL("image/png"), x: Math.round(it.x), y: Math.round(it.y), layer: it.layer, ...(it.w ? { w: it.w, h: it.h } : {}), ...(it.text ? { text: it.text } : {}) })) })) });
async function stSave(quiet) {
  const D = stDoc(), language = ST.lang;
  stCommit();
  const [platform, game] = ST.key.split("/");
  try {
    await busy($("st-save"), api("studio_save", { platform, game, language, design: stDesign(D) }));
    D.saved = true; D.dirty = false;
    ST.list = await api("studio_designs", { platform, game });
    if (!quiet) toast(t("st.saved", { lang: langName(language) }));
    stHead();
    if (ST_IN_GAME.includes(ST.key)) {                         // (what the console cannot show of it: said at once)
      const c = await api("studio_check", { platform, game, language }).catch(() => null);
      if (c && !c.ok) toast(t("st.game." + c.kind, c.values || {}), true);
    }
  } catch (e) { toast(e.message, true); }
}

// --- the page: the creation's bar, the tools, the picture, the colours and the game's elements, the frames ---
function stPage() {
  const D = stDoc();
  if (!D.frames.length) D.frames.push({ cels: {}, ms: 100, items: [] });
  const smooth = stSmooth(), keys = Object.entries(smooth ? SM_KEYS : ST_KEYS), tip = (id) => (["move", "line", "text", "oval"].includes(id) ? "st." : "gl.ed.") + id;
  const tool = ([id, k]) => `<button type="button" class="btn icon sttool" data-tool="${id}" aria-pressed="${ST.tool === id}" title="${stTip(tip(id), k)}" aria-label="${stTip(tip(id))}">${stIcon(ST_ICONS[id])}</button>`;
  $("st-body").innerHTML = `<div class="stbar" id="st-head"></div>
    <div class="stwork">
      <div class="sttools" role="toolbar" aria-label="${esc(t("st.title"))}">${keys.map(tool).join("")}
        <span class="stsep"></span>
        <button type="button" class="btn icon" data-act="undo" title="${stTip("gl.ed.undo", "Ctrl+Z")}" aria-label="${stTip("gl.ed.undo")}">${stIcon(GL_ED_ICONS.undo)}</button>
        <button type="button" class="btn icon" data-act="redo" title="${stTip("gl.ed.redo", "Ctrl+Y")}" aria-label="${stTip("gl.ed.redo")}">${stIcon(GL_ED_ICONS.redo)}</button>
        <span class="stsep"></span>
        ${smooth ? `<button type="button" class="btn icon" data-act="behind" aria-pressed="${ST.behind !== false}" title="${stTip("st.behind")}" aria-label="${stTip("st.behind")}">${stIcon(ST_ICONS.eye)}</button>` : `<button type="button" class="btn icon" data-act="grid" aria-pressed="${ST.grid}" title="${stTip("gl.ed.grid")}" aria-label="${stTip("gl.ed.grid")}">${stIcon(ST_ICONS.grid)}</button>
        <button type="button" class="btn icon" data-act="onion" aria-pressed="${ST.onion}" title="${stTip("st.onion")}" aria-label="${stTip("st.onion")}">${stIcon(ST_ICONS.onion)}</button>
        <button type="button" class="btn icon" data-act="all" aria-pressed="${ST.all}" title="${stTip("st.all")}" aria-label="${stTip("st.all")}">${stIcon(ST_ICONS.all)}</button>`}</div>
      <div class="ststage" id="st-stage"><div class="stplane${smooth ? " smooth" : ""}" id="st-plane"><canvas id="st-view"></canvas><div class="stgrid" id="st-grid"></div><div class="stsel" id="st-sel" hidden></div><div class="sttsel" id="st-tsel" hidden></div><div class="stcaret" id="st-caret" hidden></div></div>
        <input type="text" class="inp sttextin" id="st-textin" hidden placeholder="${esc(t("st.text.ph"))}" aria-label="${esc(t("st.text"))}">
        <div class="glzoom stzoom"><svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" aria-hidden="true"><circle cx="10.5" cy="10.5" r="6.5"/><path d="m20 20-4.8-4.8"/></svg>
          <input type="range" min="0" max="1" step="0.001" aria-label="${esc(t("gl.zoom"))}"><button type="button" class="glzv" title="${esc(t("gl.zoom.reset"))}">100 %</button></div>
        <span class="stpos muted small" id="st-pos"></span></div>
      <aside class="stside" id="st-side"></aside>
    </div>
    ${smooth ? "" : `<div class="stframes" id="st-frames"></div>`}`;
  $("st-body").querySelectorAll("[data-tool]").forEach((b) => (b.onclick = () => stTool(b.dataset.tool)));
  $("st-body").querySelectorAll(".sttools [data-act]").forEach((b) => (b.onclick = () => stAct(b.dataset.act)));
  stHead(); stSide(); stFrames(); stStage();
}
function stHead() {
  const D = stDoc(), box = $("st-head");
  if (!box) return;
  if (D.smooth) { smHead(box, D); return; }
  box.innerHTML = `<button type="button" class="btn dd langdd" id="st-pick" aria-haspopup="listbox" title="${esc(t("language"))}"><span class="strong">${esc(langName(ST.lang))}</span>${D.dirty ? `<span class="stdirty" title="${esc(t("st.unsaved"))}" aria-label="${esc(t("st.unsaved"))}"></span>` : ""}<span class="caret">▾</span></button>
    <button type="button" class="btn dd" id="st-restart" aria-haspopup="listbox">${esc(t("st.restart"))}<span class="caret">▾</span></button>
    <span class="muted small">${D.w} × ${D.h}</span>
    <span class="stbarend"><button type="button" class="btn btn-a" id="st-save">${stIcon(ST_ICONS.save, 16)}<span>${esc(t("st.save"))}</span></button>
    <button type="button" class="btn" id="st-export">${stIcon(GL_ED_ICONS.export, 16)}<span>${esc(t("gl.ed.export"))}</span></button>
    <button type="button" class="btn" id="st-import" title="${esc(t(stAnimated() ? "st.import.gif" : "st.import.png", { w: D.w, h: D.h }) + (stConsole() ? " · " + t("st.import.colors") : ""))}">${stIcon(ST_ICONS.upload, 16)}<span>${esc(t("st.import"))}</span></button>
    ${D.saved ? `<button type="button" class="btn icon" id="st-delete" title="${esc(t("st.delete"))}" aria-label="${esc(t("st.delete"))}">${stIcon(GL_ED_ICONS.delete, 16)}</button>` : ""}</span>`;
  // the languages made (and the one shown, not saved yet); at the end of the list another one added: its title screen
  // the game's, saved at once
  $("st-pick").onclick = () => {
    const codes = [...new Set([...ST.list.map((x) => x.language), ST.lang])];
    dropdown($("st-pick"), codes.map((c) => { const x = ST.list.find((y) => y.language === c); return { value: c, label: langName(c), sub: x ? t("st.frames.n", { n: x.frames }) : t("st.notsaved") }; })
      .concat([{ value: "+", label: t("lang.add"), add: true }]), ST.lang, (c) => { if (c === "+") { stAddLanguage(); return; } stCommit(); stTextCommit(); stLanguage(c); });
  };
  const stAddLanguage = () => {
    const have = new Set(ST.list.map((x) => x.language)), list = (APP.allLanguages || []).filter((l) => !have.has(l.code));
    const box = modal(`<h2 class="t h2">${esc(t("lang.add"))}</h2><p class="muted small">${esc(t("st.lang.add.text"))}</p>
      <label class="field"><span class="lbl">${esc(t("search"))}</span><input type="search" id="st-lang-q" data-first></label>
      <div class="langlist">${list.map((l) => `<button type="button" class="opt lang-opt" data-code="${l.code}"><span class="strong">${esc(l.native)}</span><span class="muted small">${esc(l.name)} · ${esc(l.code)}</span></button>`).join("")}</div>`, "wide");
    box.querySelector("#st-lang-q").oninput = (ev) => { const q = ev.target.value.toLowerCase(); box.querySelectorAll(".lang-opt").forEach((b) => (b.hidden = q && !b.textContent.toLowerCase().includes(q))); };
    box.querySelectorAll(".lang-opt").forEach((b) => (b.onclick = async () => {
      box.remove(); stCommit(); stTextCommit();
      ST.lang = b.dataset.code; stOpen(stNew(true)); await stLanguage(b.dataset.code); await stSave(true);
      toast(t("lang.added", { lang: langName(b.dataset.code) }));
    }));
  };
  // (started again: from the game's title screen, or a blank page: a change as another, undone as one)
  $("st-restart").onclick = () => dropdown($("st-restart"), ["original", "blank"].map((v) => ({ value: v, label: t("st.new." + v) })), null, async (v) => {
    stStop(); stCommit(); stTextCommit(); stKeep("frames");
    const { frames, layers, layer } = stNew(v === "original");
    Object.assign(stDoc(), { frames, layers, layer, at: 0 }); ST.item = null;
    stDirty(); stPage();
  });
  $("st-save").onclick = () => stSave(false);
  $("st-import").onclick = () => stImport();
  $("st-export").onclick = (ev) => stExport(ev.currentTarget);
  if ($("st-delete")) $("st-delete").onclick = async () => {
    if (!(await stAsk(t("st.delete.ask", { lang: langName(ST.lang) }), t("st.delete")))) return;
    const [platform, game] = ST.key.split("/");
    try { ST.list = await api("studio_remove", { platform, game, language: ST.lang }); } catch (e) { toast(e.message, true); return; }
    stOpen(stNew(true)); stPage();
  };
}
// the side: the colours (the screen's, the console's, any other), the text's size, the game's elements
function stSide() {
  const box = $("st-side");
  if (!box) return;
  if (stSmooth()) { smSide(box); return; }
  const sw = (c) => `<button type="button" class="stsw${c.toLowerCase() === ST.color.toLowerCase() ? " on" : ""}" data-c="${c}" style="--c:${c}" title="${c}" aria-label="${c}"></button>`;
  const own = stColours(), nes = ST.data.maps ? [...new Set(ST.data.maps.fade.nes)] : [];
  // (the side in tabs, Drawing, Layers, Elements; their parts folded or not, as they were left)
  const tab = ST.sideTab = ST.sideTab || store("hub.studio.tab") || "draw", shut = new Set(JSON.parse(store("hub.studio.shut") || "[]"));
  const group = (id, label, body, n) => `<section class="stsec"><button type="button" class="stgrp glgroup" data-g="${id}" aria-expanded="${!shut.has(id)}"><span>${esc(label)}${n != null ? `<span class="jcount">${n}</span>` : ""}</span><span class="caret"></span></button>
      <div class="stgrpbody"${shut.has(id) ? " hidden" : ""}>${body}</div></section>`;
  const tabs = `<div class="sttabs" role="tablist" aria-label="${esc(t("st.title"))}">${[["draw", t("st.tab.draw")], ["layers", t("st.layers")], ["elements", t("st.elements")]]
    .map(([k, label]) => `<button type="button" class="stab" role="tab" data-tab="${k}" aria-selected="${k === tab}">${esc(label)}</button>`).join("")}</div>`;
  const groups = [...new Set(ST.els.map((m) => m.group))];
  box.innerHTML = tabs + (tab === "layers" ? `<section class="stsec" id="st-layers"></section>`
    : tab === "elements" ? groups.map((g) => group("el." + g, t("gl." + g), `<div class="stels">${ST.els.map((m, i) => (m.group === g ? `<button type="button" class="stel" data-i="${i}" title="${esc(glName(m))}"><canvas width="1" height="1"></canvas><span class="small">${esc(glName(m))}</span></button>` : "")).join("")}</div>`, ST.els.filter((m) => m.group === g).length)).join("")
    : group("colors", t("st.colors"), `
      <div class="stcur"><span class="stsw big" style="--c:${ST.color}"></span><label class="btn small"><input type="color" id="st-color" value="${ST.color.slice(0, 7)}"><span>${esc(t("st.color.other"))}</span></label></div>
      <p class="muted small">${esc(t("st.colors.title"))}</p><div class="stsws">${own.map(sw).join("")}</div>
      ${nes.length ? `<p class="muted small">${esc(t("st.colors.console"))}</p><div class="stsws">${nes.map(sw).join("")}</div>` : ""}`)
    + group("size", t("st.size"), `<div class="opts" role="radiogroup">${[1, 2, 4, 8].map((n) => `<button type="button" role="radio" class="opt" data-size="${n}" aria-checked="${ST.size === n}">${n}</button>`).join("")}</div>
      <label class="check"><input type="checkbox" id="st-filled"${ST.filled ? " checked" : ""}><span>${esc(t("st.filled"))}</span></label>`)
    + group("text", t("st.text.size"), `<div class="opts" role="radiogroup">${[1, 2, 3, 4].map((n) => `<button type="button" role="radio" class="opt" data-tsize="${n}" aria-checked="${ST.text === n}">×${n}</button>`).join("")}</div>`));
  box.querySelectorAll("[data-tab]").forEach((b) => (b.onclick = () => { ST.sideTab = b.dataset.tab; store("hub.studio.tab", ST.sideTab); stSide(); }));
  box.querySelectorAll(".stgrp").forEach((b) => (b.onclick = () => {
    const open = b.getAttribute("aria-expanded") !== "true", id = b.dataset.g;
    b.setAttribute("aria-expanded", open); b.nextElementSibling.hidden = !open;
    if (open) shut.delete(id); else shut.add(id);
    store("hub.studio.shut", JSON.stringify([...shut]));
  }));
  box.querySelectorAll(".stel").forEach((b) => {
    const m = ST.els[+b.dataset.i], cv = b.querySelector("canvas");
    const draw = () => {
      const pic = stPicture(m, m.poses[m.front] ?? 0), k = Math.min(1, 96 / pic.width, 64 / pic.height);
      cv.width = Math.max(1, Math.round(pic.width * k)); cv.height = Math.max(1, Math.round(pic.height * k));
      const g = cv.getContext("2d"); g.imageSmoothingEnabled = k >= 1; g.drawImage(pic, 0, 0, cv.width, cv.height);
    };
    b.onclick = () => stElement(m);
    draw();
  });
  box.querySelectorAll("[data-c]").forEach((b) => (b.onclick = () => stColor(b.dataset.c)));
  if ($("st-color")) $("st-color").oninput = (ev) => stColor(ev.target.value);
  box.querySelectorAll("[data-size]").forEach((b) => (b.onclick = () => { ST.size = +b.dataset.size; stSide(); }));
  box.querySelectorAll("[data-tsize]").forEach((b) => (b.onclick = () => { ST.text = +b.dataset.tsize; stSide(); stTextShow(); }));
  if ($("st-filled")) $("st-filled").onchange = (ev) => { ST.filled = ev.target.checked; };
  stLayers();
}
// the layers: the top one first; the one drawn on chosen, each shown or hidden, added above the one
// chosen, moved up or down, removed (its drawings and elements with it), renamed (a double click on its name)
function stLayers() {
  const D = stDoc(), box = $("st-layers");
  if (!box || !D) return;
  const i = D.layers.findIndex((l) => l.id === D.layer), L = D.layers[i], chosen = stChosen();
  const btn = (a, d, key, off) => `<button type="button" class="btn icon small" data-la="${a}" title="${esc(t(key))}" aria-label="${esc(t(key))}"${off ? " disabled" : ""}>${stIcon(d, 16)}</button>`;
  box.innerHTML = `<div class="stlays" role="listbox" aria-label="${esc(t("st.layers"))}">${[...D.layers].reverse().map((l) => `<div class="stlay" role="option" data-l="${l.id}" aria-selected="${l.id === D.layer}">
      <button type="button" class="btn icon small" data-eye="${l.id}" aria-pressed="${!l.hidden}" title="${esc(t("st.layer.show"))}" aria-label="${esc(t("st.layer.show"))}">${stIcon(l.hidden ? ST_ICONS.hidden : ST_ICONS.eye, 16)}</button>
      <span class="stlayname" title="${esc(t("st.layer.rename"))}">${esc(stLayerName(l))}</span></div>`).join("")}</div>
    <div class="stlaybar">${btn("add", ST_ICONS.add, "st.layer.add")}${btn("up", ST_ICONS.up, "st.layer.up", i === D.layers.length - 1)}${btn("down", ST_ICONS.down, "st.layer.down", i === 0)}${btn("merge", ST_ICONS.merge, "st.layer.merge", i === 0)}${btn("item", ST_ICONS.toLayer, "st.layer.item", !chosen || chosen.layer === D.layer)}${btn("delete", GL_ED_ICONS.delete, "st.layer.delete", D.layers.length < 2)}</div>
    <label class="stlayop"><span class="muted small">${esc(t("st.layer.opacity"))}</span><input type="range" min="0" max="100" step="1" value="${L.opacity ?? 100}" aria-label="${esc(t("st.layer.opacity"))}"><span class="small" id="st-op">${L.opacity ?? 100} %</span></label>`;
  const op = box.querySelector(".stlayop input");
  op.oninput = () => { if (!op.kept) { stKeep("frames"); op.kept = true; } L.opacity = +op.value; $("st-op").textContent = op.value + " %"; stDirty(); stDraw(); };
  op.onchange = () => { op.kept = false; stFramesThumb(); };
  box.querySelectorAll(".stlay").forEach((r) => {
    r.onclick = (ev) => { if (ev.target.closest("[data-eye], input") || +r.dataset.l === D.layer) return; stCommit(); stTextCommit(); D.layer = +r.dataset.l; stLayers(); stDraw(); };   // (the element chosen kept: put on this layer with its button)
    r.querySelector(".stlayname").ondblclick = (ev) => stLayerRename(+r.dataset.l, ev.currentTarget);
  });
  box.querySelectorAll("[data-eye]").forEach((b) => (b.onclick = () => stLayerAct("eye", +b.dataset.eye)));
  box.querySelectorAll("[data-la]").forEach((b) => (b.onclick = () => stLayerAct(b.dataset.la)));
}
const stLayerName = (l) => l.name || t("st.layer.n", { n: l.id });
function stLayerAct(a, id = stDoc().layer) {
  const D = stDoc(), i = D.layers.findIndex((l) => l.id === id), j = i + (a === "up" ? 1 : -1);
  if ((a === "up" || a === "down") && (j < 0 || j >= D.layers.length)) return;
  if ((a === "delete" && D.layers.length < 2) || (a === "merge" && i === 0)) return;
  if (a === "item") { stItemAct("layer"); stLayers(); return; }
  stCommit(); stTextCommit(); stKeep("frames");
  if (a === "eye") D.layers[i].hidden = !D.layers[i].hidden;
  else if (a === "add") { const n = Math.max(...D.layers.map((l) => l.id)) + 1; D.layers.splice(i + 1, 0, { id: n }); D.layer = n; }
  else if (a === "up" || a === "down") [D.layers[i], D.layers[j]] = [D.layers[j], D.layers[i]];
  else if (a === "merge") {                                 // (into the layer under it: its drawing, at its opacity; its elements now that layer's)
    const under = D.layers[i - 1], k = (D.layers[i].opacity ?? 100) / 100;
    for (const f of D.frames) {
      if (f.cels[id]) { const c = stCopy(stCel(f, under.id)), g = c.getContext("2d"); g.globalAlpha = k; g.drawImage(f.cels[id], 0, 0); f.cels[under.id] = c; delete f.cels[id]; }
      for (const it of f.items) if (it.layer === id) it.layer = under.id;
    }
    D.layers.splice(i, 1); D.layer = under.id;
  } else if (a === "delete") {
    D.layers.splice(i, 1);
    for (const f of D.frames) { delete f.cels[id]; f.items = f.items.filter((it) => it.layer !== id); }
    D.layer = D.layers[Math.max(0, i - 1)].id;
  }
  if (a === "delete") ST.item = null;
  stDirty(); stLayers(); stDraw(); stFrames();
}
function stLayerRename(id, span) {
  const l = stLayerOf(id), inp = document.createElement("input");
  inp.className = "inp small stlayin"; inp.value = stLayerName(l); inp.maxLength = 60; inp.setAttribute("aria-label", t("st.layer.rename"));
  span.replaceWith(inp); inp.focus(); inp.select();
  let done = false;
  const end = (keep) => {
    if (done) return;
    done = true;
    const v = inp.value.trim();
    if (keep && v && v !== stLayerName(l)) { stKeep("frames"); l.name = v; stDirty(); }
    stLayers();
  };
  inp.onkeydown = (ev) => { ev.stopPropagation(); if (ev.key === "Enter") end(true); else if (ev.key === "Escape") end(false); };
  inp.onblur = () => end(true);
}
function stColor(c) { ST.color = c; stSide(); stTextShow(); }
// the screen's own colours: its palette (NES), else its most used ones (a picture of the phone)
function stColours() {
  const T = ST.title;
  if (T.palettes && T.palettes[0] && !T.atlas) return [...new Set(T.palettes.flat().filter(Boolean))];
  if (ST.titleColours) return ST.titleColours;
  const pic = stPicture(T, 0), d = stCtx(pic).getImageData(0, 0, pic.width, pic.height).data, count = new Map();
  for (let i = 0; i < d.length; i += 16) {
    if (d[i + 3] < 128) continue;
    const c = "#" + [d[i], d[i + 1], d[i + 2]].map((v) => (v & 0xF0).toString(16).padStart(2, "0")).join("");
    count.set(c, (count.get(c) || 0) + 1);
  }
  return (ST.titleColours = [...count.entries()].sort((a, b) => b[1] - a[1]).slice(0, 24).map(([c]) => c));
}

// --- the frames: a thumbnail each, its duration; added, copied, moved, removed; played ---
function stFrames() {
  const D = stDoc(), box = $("st-frames");
  if (!box) return;
  const act = (id, d, key, off) => `<button type="button" class="btn icon small" data-f="${id}" title="${esc(t(key))}" aria-label="${esc(t(key))}"${off ? " disabled" : ""}>${stIcon(d, 16)}</button>`;
  box.innerHTML = `<div class="stfbar"><span class="glgroup">${esc(t("st.frames"))}</span>
      ${act("play", ST.playing ? ST_ICONS.stop : ST_ICONS.play, ST.playing ? "st.stop" : "st.play", D.frames.length < 2)}
      ${act("add", ST_ICONS.add, "st.frame.add")}${act("copy", GL_ED_ICONS.copy, "st.frame.copy")}
      ${act("left", ST_ICONS.left, "st.frame.left", D.at === 0)}${act("right", ST_ICONS.right, "st.frame.right", D.at === D.frames.length - 1)}
      ${act("delete", GL_ED_ICONS.delete, "st.frame.delete", D.frames.length < 2)}
      <label class="stms"><span class="muted small">${esc(t("st.frame.ms"))}</span><input type="number" class="inp small" id="st-ms" min="1" max="60000" value="${D.frames[D.at].ms}"></label></div>
    <div class="stfl" role="listbox" aria-label="${esc(t("st.frames"))}">${D.frames.map((f, i) => `<button type="button" role="option" class="stf" data-i="${i}" aria-selected="${i === D.at}"><canvas></canvas><span class="small">${i + 1} · ${f.ms} ms</span></button>`).join("")}</div>`;
  box.querySelectorAll(".stf").forEach((b) => {
    const f = D.frames[+b.dataset.i], cv = b.querySelector("canvas"), k = 54 / D.h;
    cv.width = Math.round(D.w * k); cv.height = 54;
    const g = cv.getContext("2d"); g.imageSmoothingEnabled = false; g.drawImage(stFlat(f), 0, 0, cv.width, cv.height);
    b.onclick = () => { stStop(); stCommit(); D.at = +b.dataset.i; stFrames(); stDraw(); };
  });
  const on = box.querySelector(".stf[aria-selected=true]");
  if (on) on.scrollIntoView({ block: "nearest", inline: "nearest" });
  box.querySelectorAll("[data-f]").forEach((b) => (b.onclick = () => stFrameAct(b.dataset.f)));
  $("st-ms").onchange = (ev) => { const v = Math.max(1, Math.min(60000, Math.round(+ev.target.value || 100))); stKeep("frames"); D.frames[D.at].ms = v; stDirty(); stFrames(); };
}
function stFrameAct(a) {
  const D = stDoc();
  if (a === "play") { if (ST.playing) stStop(); else stPlay(); return; }
  stStop(); stCommit(); stKeep("frames");
  if (a === "add") { D.frames.splice(D.at + 1, 0, { cels: {}, ms: D.frames[D.at].ms, items: [] }); D.at++; }
  else if (a === "copy") { const f = D.frames[D.at]; D.frames.splice(D.at + 1, 0, { cels: Object.fromEntries(Object.entries(f.cels).map(([k, c]) => [k, stCopy(c)])), ms: f.ms, items: f.items.map((it) => ({ ...it })) }); D.at++; }
  else if (a === "left" && D.at > 0) { [D.frames[D.at - 1], D.frames[D.at]] = [D.frames[D.at], D.frames[D.at - 1]]; D.at--; }
  else if (a === "right" && D.at < D.frames.length - 1) { [D.frames[D.at + 1], D.frames[D.at]] = [D.frames[D.at], D.frames[D.at + 1]]; D.at++; }
  else if (a === "delete" && D.frames.length > 1) { D.frames.splice(D.at, 1); D.at = Math.min(D.at, D.frames.length - 1); }
  stDirty(); stFrames(); stDraw();
}
function stPlay() {
  const D = stDoc();
  stCommit();
  let i = D.at;
  const next = () => { ST.playing = setTimeout(() => { i = (i + 1) % D.frames.length; stDraw(i); next(); }, D.frames[i].ms); };
  ST.playing = true; stFrames(); next();
}
function stStop() { if (!ST.playing) return; clearTimeout(ST.playing); ST.playing = null; if ($("st-frames")) { stFrames(); stDraw(); } }

// --- undo: a layer's pixels in a frame, or the frames themselves (their list, durations, layers and elements) ---
function stKeep(kind) {
  const D = stDoc();
  D.undo.push(kind === "frames" ? stSnap() : { px: stTargets().map((f) => ({ c: stCel(f), cv: stCopy(stCel(f)) })), at: D.at });
  if (D.undo.length > ST_UNDO) D.undo.shift();
  D.redo = [];
}
function stBack(from, to) {
  const D = stDoc(), u = from.pop();
  if (!u) return;
  if (u.frames) {                                            // (the frames, their layers and elements as they were)
    to.push(stSnap());
    D.frames = u.frames.map(stCopyFrame); D.layers = u.layers.map((l) => ({ ...l })); D.layer = u.layer; D.at = Math.min(u.at, D.frames.length - 1);
    stLayers();
  }
  else {                                                     // (a drawing's canvas: changed in place, or replaced when an element is put in it)
    to.push({ px: u.px.map(({ c }) => ({ c, cv: stCopy(c) })), at: D.at });
    for (const { c, cv } of u.px) { const g = stCtx(c); g.clearRect(0, 0, D.w, D.h); g.drawImage(cv, 0, 0); }
    const i = D.frames.findIndex((f) => Object.values(f.cels).includes(u.px[0].c)); if (i >= 0 && u.px.length === 1) D.at = i;
  }
  stDirty(); stFrames(); stDraw();
}
function stDirty() { const D = stDoc(); if (!D.dirty) { D.dirty = true; stHead(); } }

// --- the picture: its view (zoom, place), what is drawn over it (the previous frame seen through, what is selected and
// lifted, the shape or text being drawn) ---
function stStage() {
  const D = stDoc(), stage = $("st-stage"), cv = $("st-view"), plane = $("st-plane"), bar = stage.querySelector(".stzoom input"), zv = stage.querySelector(".glzv");
  cv.width = D.w; cv.height = D.h;
  const zMin = () => Math.min(1, (stage.clientWidth - 40) / D.w, (stage.clientHeight - 40) / D.h) / 2, zMax = 16;
  const fit = () => {                                        // (the whole picture in sight; the NES's at a whole zoom)
    const room = Math.min((stage.clientWidth - 40) / D.w, (stage.clientHeight - 40) / D.h), z = Math.max(zMin(), D.smooth ? Math.min(2, room) : room >= 1 ? glSnap(room) : Math.min(1, room));
    ST.view = { z, x: (stage.clientWidth - D.w * z) / 2, y: (stage.clientHeight - D.h * z) / 2 };
  };
  if (!ST.view) fit();
  const toBar = (z) => Math.log(z / zMin()) / Math.log(zMax / zMin()), fromBar = (v) => zMin() * Math.pow(zMax / zMin(), v);
  ST.place = () => {
    const V = ST.view;
    plane.style.transform = `translate(${V.x}px, ${V.y}px) scale(${V.z})`; plane.style.width = D.w + "px"; plane.style.height = D.h + "px";
    plane.style.setProperty("--z", V.z);
    bar.value = toBar(V.z); zv.textContent = Math.round(V.z * 100) + " %";
    const g = $("st-grid"), n = 8;                             // (a tile of the NES)
    g.hidden = !ST.grid || D.smooth || V.z * n < 6; g.style.backgroundSize = `${n}px ${n}px`;
    stSelShow(); stTextPlace();
  };
  const zoomed = (z, px, py) => { const V = ST.view, k = z / V.z; V.x = px - (px - V.x) * k; V.y = py - (py - V.y) * k; V.z = z; ST.place(); };
  let resting = 0, began = 0;                                // (the zoom left alone: pixel perfect, models.js glSettled)
  const zoomAt = (z, px, py) => {
    if (!resting) began = ST.view.z;
    clearTimeout(resting); zoomed(Math.max(zMin(), Math.min(zMax, z)), px, py);
    resting = setTimeout(() => { resting = 0; if (cv.isConnected && ST.view && !D.smooth) zoomed(Math.max(zMin(), Math.min(zMax, glSettled(ST.view.z, began))), px, py); }, 180);
  };
  bar.oninput = () => zoomAt(fromBar(+bar.value), stage.clientWidth / 2, stage.clientHeight / 2);
  zv.onclick = () => { ST.view = null; fit(); ST.place(); };
  stage.onwheel = (ev) => { const r = stage.getBoundingClientRect(); wheelView(ev, (k) => zoomAt(glWheeled(ST.view.z, k), ev.clientX - r.left, ev.clientY - r.top), (dx, dy) => { ST.view.x += dx; ST.view.y += dy; ST.place(); }); };
  const at = (ev) => { const r = cv.getBoundingClientRect(), p = [(ev.clientX - r.left) / ST.view.z, (ev.clientY - r.top) / ST.view.z]; return D.smooth && !["select", "pick", "fill"].includes(ST.tool) ? p : p.map(Math.floor); };
  if (D.smooth) smBehind(plane, cv);
  let drag = null;
  stage.onpointerdown = (ev) => {
    if (ev.target.closest(".stzoom, .sttextin") || ST.playing) return;
    if (ev.target.dataset.h && !ev.button) { stage.setPointerCapture(ev.pointerId); drag = { size: smSizing(ev.target.dataset.h, at(ev)) }; return; }
    stage.setPointerCapture(ev.pointerId);
    if (ev.button === 1 || ev.button === 2 || ST.space) { ev.preventDefault(); drag = { pan: true, x: ev.clientX, y: ev.clientY }; stage.classList.add("panning"); return; }
    if (ev.button !== 0) return;
    drag = { p: at(ev) };
    stDown(drag.p, ev);
  };
  stage.onpointermove = (ev) => {
    const p = at(ev);
    $("st-pos").textContent = p[0] >= 0 && p[1] >= 0 && p[0] < D.w && p[1] < D.h ? `${Math.floor(p[0])}, ${Math.floor(p[1])}` : "";
    if (D.smooth) smCursor(p);
    if (!drag) { if (ST.tool === "text" || ST.tool === "move" || ST.float) stage.style.cursor = (ST.float && stInFloat(p)) || (ST.tool === "move" && stHit(p)) ? "move" : ""; return; }
    if (drag.size) { drag.size(p, ev.shiftKey); return; }
    if (drag.pan) { ST.view.x += ev.clientX - drag.x; ST.view.y += ev.clientY - drag.y; drag.x = ev.clientX; drag.y = ev.clientY; ST.place(); return; }
    stMove(drag.p, p, ev);
  };
  stage.onpointerup = stage.onpointercancel = (ev) => {
    if (drag && drag.size) drag.size(null); else if (drag && !drag.pan) stUp(drag.p, at(ev), ev);
    drag = null; stage.classList.remove("panning");
  };
  stage.oncontextmenu = (ev) => ev.preventDefault();
  stage.ondblclick = (ev) => {
    if (ST.tool === "text" && stTextIndex(at(ev), true) != null) { $("st-textin").select(); stCaret(); return; }     // (the whole text selected)
    const it = ST.tool === "move" && stTextAt(at(ev));
    if (it && D.smooth) { smWords(true); return; }
    if (it) { stTool("text"); stTextStart(null, it); }
  };
  stage.onmousedown = (ev) => { if (!ev.target.closest(".stzoom, .sttextin")) ev.preventDefault(); };      // (the text's field keeps its focus)
  new ResizeObserver(() => { if (cv.isConnected && ST.view) ST.place(); }).observe(stage);
  ST.place(); stDraw();
}
function stDraw(only) {
  const D = stDoc(), cv = $("st-view");
  if (!cv) return;
  const g = stCtx(cv), F = only != null ? D.frames[only] : stFrame();
  g.clearRect(0, 0, D.w, D.h);
  if (ST.onion && only == null && D.at > 0) { g.globalAlpha = 0.35; g.drawImage(stFlat(D.frames[D.at - 1]), 0, 0); g.globalAlpha = 1; }
  stPaint(g, F, ST.textEdit);                                // (a text edited: its field's picture in its place)
  if (only != null) return;
  if (ST.float) g.drawImage(ST.float.cv, ST.float.x, ST.float.y);
  if (ST.shape) ST.shape(g);
  if (ST.textPic) g.drawImage(ST.textPic, ST.textAt[0], ST.textAt[1]);
  stSelShow(); stCaret();
}
const stInFloat = ([x, y]) => { const F = ST.float; return F && x >= F.x && y >= F.y && x < F.x + F.cv.width && y < F.y + F.cv.height; };
const stIn = (it, [x, y]) => x >= it.x && y >= it.y && x < it.x + stW(it) && y < it.y + stH(it);
const stChosen = () => (ST.tool === "move" && ST.item != null && stFrame() ? stFrame().items.find((it) => it.id === ST.item) : null);
// the element under the mouse: the one chosen anywhere on its picture, else the one on top seen there (not its transparent pixels)
const stItemsSeen = () => { const f = stFrame(); return stSeen().flatMap((l) => f.items.filter((it) => it.layer === l.id)); };   // (from the bottom)
function stHit(p) {
  const its = stItemsSeen(), chosen = stChosen();
  if (chosen && stIn(chosen, p)) return chosen;
  for (let i = its.length - 1; i >= 0; i--) if (stIn(its[i], p) && (its[i].text || stSmooth() || stCtx(its[i].cv).getImageData(p[0] - its[i].x, p[1] - its[i].y, 1, 1).data[3])) return its[i];   // (a text: anywhere in its box)
  return null;
}
const stTextAt = (p) => stItemsSeen().reverse().find((it) => it.text && stIn(it, p)) || null;    // (a text: anywhere in its box, between its letters too)
// an element moved (in every frame where it is, with "all the frames"), taken out, or put in the drawing
function stItemAct(a, dx = 0, dy = 0) {
  const D = stDoc(), id = ST.item, frames = (ST.all ? D.frames : [stFrame()]).filter((f) => f.items.some((it) => it.id === id));
  if (!frames.length) return;
  if (a !== "drag") stKeep("frames");
  for (const f of frames) {
    const it = f.items.find((x) => x.id === id);
    if (a === "move" || a === "drag") { it.x += dx; it.y += dy; continue; }
    if (a === "layer") { it.layer = D.layer; f.items = f.items.filter((x) => x !== it).concat([it]); continue; }     // (on top of its new layer)
    if (a === "merge") { const c = stCopy(stCel(f, it.layer)); stCtx(c).drawImage(it.cv, it.x, it.y, stW(it), stH(it)); f.cels[it.layer] = c; }   // (a new canvas: the undo keeps the old one)
    f.items = f.items.filter((x) => x !== it);
  }
  if (a === "remove" || a === "merge") ST.item = null;
  stDirty(); stDraw(); if (a !== "drag") stFramesThumb();
}
function stItem(c, x, y, chosen, text) {                     // (a game's element, a text (its words, colour, size): added on the frame, or all of them)
  stCommit(); stKeep("frames");
  const id = ST.ids = (ST.ids || 0) + 1;
  const layer = stDoc().layer;
  stTargets().forEach((f) => f.items.push(text ? { id, cv: c, x, y, layer, text } : { id, cv: c, x, y, layer }));
  if (chosen) { stTool("move"); ST.item = id; }
  stDirty(); stDraw(); stFramesThumb();
}
function stSelShow() {
  const lb = document.querySelector('#st-layers [data-la="item"]');            // (its button: an element chosen, on another layer)
  if (lb) { const c = stChosen(); lb.disabled = !c || c.layer === stDoc().layer; }
  const el = $("st-sel"), it = stChosen(), S = ST.float ? { x: ST.float.x, y: ST.float.y, w: ST.float.cv.width, h: ST.float.cv.height } : it ? { x: it.x, y: it.y, w: stW(it), h: stH(it) } : ST.sel;
  if (!el) return;
  el.hidden = !S || !S.w || !S.h;
  if (stSmooth()) smHandles(el, !!it && !ST.float);
  if (S) el.style.cssText = `left:${S.x}px;top:${S.y}px;width:${S.w}px;height:${S.h}px`;
}

// --- the tools ---
function stTool(id) {
  stCommit(); stTextCommit();
  if (id !== "select") ST.sel = null;
  if (id !== "move") ST.item = null;
  ST.tool = id;
  document.querySelectorAll("#st-body .sttool").forEach((b) => b.setAttribute("aria-pressed", b.dataset.tool === id));
  $("st-stage").dataset.tool = id;
  if (stSmooth()) stSide();
  stSelShow(); stDraw();
}
function stPlot(g, x, y) { const n = ST.size, o = Math.floor((n - 1) / 2); g.fillRect(x - o, y - o, n, n); }
function stLine(g, [x0, y0], [x1, y1], erase) {          // (Bresenham: every pixel between, none twice)
  const dx = Math.abs(x1 - x0), dy = -Math.abs(y1 - y0), sx = x0 < x1 ? 1 : -1, sy = y0 < y1 ? 1 : -1;
  let err = dx + dy;
  for (;;) {
    if (erase) { const n = ST.size, o = Math.floor((n - 1) / 2); g.clearRect(x0 - o, y0 - o, n, n); } else stPlot(g, x0, y0);
    if (x0 === x1 && y0 === y1) break;
    const e2 = 2 * err;
    if (e2 >= dy) { err += dy; x0 += sx; }
    if (e2 <= dx) { err += dx; y0 += sy; }
  }
}
function stRect(g, [x0, y0], [x1, y1]) {
  const x = Math.min(x0, x1), y = Math.min(y0, y1), w = Math.abs(x1 - x0) + 1, h = Math.abs(y1 - y0) + 1, n = ST.size;
  if (ST.filled) { g.fillRect(x, y, w, h); return; }
  g.fillRect(x, y, w, Math.min(n, h)); g.fillRect(x, y + h - Math.min(n, h), w, Math.min(n, h)); g.fillRect(x, y, Math.min(n, w), h); g.fillRect(x + w - Math.min(n, w), y, Math.min(n, w), h);
}
const stEach = (fn) => stTargets().forEach((f) => { const g = stCtx(stCel(f)); g.fillStyle = ST.color; fn(g, f); });
function stDown(p, ev) {
  const D = stDoc(), F = stFrame(), g = stCtx(stCel(F));
  if (D.smooth && smDown(p, ev)) return;
  g.fillStyle = ST.color;
  ST.last = p;
  if (ST.tool === "pencil" || ST.tool === "erase") { stKeep(); stEach((c) => stLine(c, p, p, ST.tool === "erase")); stDirty(); stDraw(); }
  else if (ST.tool === "fill") { stKeep(); stEach((c, f) => stFlood(stCel(f), p)); stDirty(); stDraw(); stFramesThumb(); }
  else if (ST.tool === "pick") { const d = stCtx(stFlat(F)).getImageData(p[0], p[1], 1, 1).data; if (d[3]) stColor("#" + [d[0], d[1], d[2]].map((v) => v.toString(16).padStart(2, "0")).join("").toUpperCase()); }
  else if (ST.tool === "text") {                             // (in the text typed: the caret there, a drag selects; elsewhere another text)
    const i = stTextIndex(p, true), inp = $("st-textin");
    if (i == null) { stTextStart(p, stTextAt(p)); return; }
    ST.textFrom = i; inp.setSelectionRange(i, i); inp.focus(); stCaret();
  }
  else if (ST.tool === "move") { const it = stHit(p), other = ST.item !== (it ? it.id : null); ST.item = it ? it.id : null; ST.moving = it && { at: p, kept: false }; if (D.smooth && other) stSide(); stSelShow(); }
  else if (ST.tool === "select") {
    if (ST.float && stInFloat(p)) { ST.moving = { dx: p[0] - ST.float.x, dy: p[1] - ST.float.y }; return; }
    if (ST.sel && !ST.float && p[0] >= ST.sel.x && p[1] >= ST.sel.y && p[0] < ST.sel.x + ST.sel.w && p[1] < ST.sel.y + ST.sel.h) {
      stLift(true); ST.moving = { dx: p[0] - ST.float.x, dy: p[1] - ST.float.y }; return;
    }
    stCommit(); ST.sel = { x: p[0], y: p[1], w: 0, h: 0 }; ST.selFrom = p; stSelShow();
  }
  void D; void ev;
}
function stMove(p0, p, ev) {
  if (stSmooth() && smMove(p0, p, ev)) return;
  const F = stFrame(), g = stCtx(stCel(F));
  g.fillStyle = ST.color;
  if (ST.tool === "pencil" || ST.tool === "erase") { const q = ST.last; stEach((c) => stLine(c, q, p, ST.tool === "erase")); ST.last = p; stDraw(); }
  else if (ST.tool === "line" || ST.tool === "rect") {
    let q = p;
    if (ev.shiftKey && ST.tool === "line") { const dx = p[0] - p0[0], dy = p[1] - p0[1]; q = Math.abs(dx) > 2 * Math.abs(dy) ? [p[0], p0[1]] : Math.abs(dy) > 2 * Math.abs(dx) ? [p0[0], p[1]] : [p0[0] + Math.sign(dx) * Math.max(Math.abs(dx), Math.abs(dy)), p0[1] + Math.sign(dy) * Math.max(Math.abs(dx), Math.abs(dy))]; }
    ST.shapeTo = q;
    ST.shape = (c) => { c.fillStyle = ST.color; if (ST.tool === "line") stLine(c, p0, q); else stRect(c, p0, q); };
    stDraw();
  } else if (ST.tool === "text" && ST.textFrom != null) {
    const i = stTextIndex(p), a = ST.textFrom;
    $("st-textin").setSelectionRange(Math.min(a, i), Math.max(a, i), i < a ? "backward" : "forward"); stCaret();
  } else if (ST.tool === "move" && ST.moving) {
    const dx = p[0] - ST.moving.at[0], dy = p[1] - ST.moving.at[1];
    if (!dx && !dy) return;
    if (!ST.moving.kept) { stKeep("frames"); ST.moving.kept = true; }
    ST.moving.at = p; stItemAct("drag", dx, dy);
  } else if (ST.tool === "select") {
    if (ST.moving && ST.float) { ST.float.x = p[0] - ST.moving.dx; ST.float.y = p[1] - ST.moving.dy; stSelShow(); stDraw(); return; }
    if (ST.selFrom) { const [x0, y0] = ST.selFrom, D = stDoc(), cx = (v, m) => Math.max(0, Math.min(m, v)); const xa = cx(Math.min(x0, p[0]), D.w), ya = cx(Math.min(y0, p[1]), D.h), xb = cx(Math.max(x0, p[0]) + 1, D.w), yb = cx(Math.max(y0, p[1]) + 1, D.h); ST.sel = { x: xa, y: ya, w: xb - xa, h: yb - ya }; stSelShow(); }
  }
}
function stUp(p0, p) {
  if (stSmooth() && smUp()) return;
  const F = stFrame(), g = stCtx(stCel(F));
  g.fillStyle = ST.color;
  if (ST.tool === "line" || ST.tool === "rect") {
    stKeep();
    const q = ST.shapeTo || p;
    stEach((c) => { if (ST.tool === "line") stLine(c, p0, q); else stRect(c, p0, q); });
    ST.shape = null; ST.shapeTo = null; stDirty(); stDraw();
  }
  if (ST.tool === "pencil" || ST.tool === "erase") stFramesThumb();
  void g;
  if (ST.tool === "move") { if (ST.moving && ST.moving.kept) stFramesThumb(); ST.moving = null; }
  ST.textFrom = null;
  if (ST.tool === "select") { ST.moving = null; ST.selFrom = null; if (ST.sel && (!ST.sel.w || !ST.sel.h)) ST.sel = null; stSelShow(); }
}
function stFramesThumb() {
  const D = stDoc();
  for (const [i, f] of D.frames.entries()) {
    const b = (ST.all || i === D.at) && document.querySelector(`#st-frames .stf[data-i="${i}"] canvas`);
    if (!b) continue;
    const g = b.getContext("2d"); g.imageSmoothingEnabled = false; g.clearRect(0, 0, b.width, b.height); g.drawImage(stFlat(f), 0, 0, b.width, b.height);
  }
}
function stFlood(cv, [x, y]) {                              // (the same colour around, exactly; 4 neighbours)
  const D = stDoc(), g = stCtx(cv), img = g.getImageData(0, 0, D.w, D.h), d = new Uint32Array(img.data.buffer);
  if (x < 0 || y < 0 || x >= D.w || y >= D.h) return;
  const c = ST.color, want = (255 << 24) | (parseInt(c.slice(5, 7), 16) << 16) | (parseInt(c.slice(3, 5), 16) << 8) | parseInt(c.slice(1, 3), 16);
  const from = d[y * D.w + x];
  if (from === (want >>> 0) || from === want) return;
  const stack = [y * D.w + x];
  while (stack.length) {
    const i = stack.pop();
    if (d[i] !== from) continue;
    d[i] = want;
    const px = i % D.w;
    if (px > 0) stack.push(i - 1);
    if (px < D.w - 1) stack.push(i + 1);
    if (i >= D.w) stack.push(i - D.w);
    if (i < D.w * (D.h - 1)) stack.push(i + D.w);
  }
  g.putImageData(img, 0, 0);
}
// what is selected lifted (cut: its place emptied) into a picture of its own, moved over the frame until it is put down
function stLift(cut) {
  const S = ST.sel;
  if (!S || !S.w || !S.h) return;
  const per = new Map(stTargets().map((f) => { const c = stCanvas(S.w, S.h); c.getContext("2d").drawImage(stCel(f), S.x, S.y, S.w, S.h, 0, 0, S.w, S.h); return [f, c]; }));
  if (cut) { stKeep(); stEach((g) => g.clearRect(S.x, S.y, S.w, S.h)); stDirty(); }
  ST.float = { cv: per.get(stFrame()), per, x: S.x, y: S.y, kept: cut }; ST.sel = null;     // (kept: the frames before it are in the undo already)
}
function stCommit() {
  const L = ST.float;
  if (!L) return;
  if (!L.kept) stKeep();
  for (const f of L.per ? L.per.keys() : stTargets()) stCtx(stCel(f)).drawImage(L.per ? L.per.get(f) : L.cv, L.x, L.y);
  ST.sel = { x: Math.max(0, L.x), y: Math.max(0, L.y), w: L.cv.width, h: L.cv.height };
  ST.float = null; stDirty(); stDraw(); stSelShow(); stFramesThumb();
}
function stPaste(c, x, y) {
  stCommit(); stTool("select");
  ST.float = { cv: stCopy(c), x, y }; ST.sel = null;
  stSelShow(); stDraw();
}
// a text in the game's letters, at the place clicked: typed on the picture itself (a field out of sight takes the keys; a
// caret and the part selected drawn over the text), put down with Enter (Escape: dropped). A text put down is changed again: clicked with the text tool, or
// double-clicked with the move tool; its words, colour and size back in the field
function stTextStart(p, it) {
  stTextCommit();
  if (it) { ST.textEdit = it.id; ST.color = it.text.color; ST.text = it.text.size; stSide(); }
  ST.textAt = it ? [it.x, it.y] : p;
  const inp = $("st-textin");
  inp.hidden = false; inp.value = it ? it.text.value : ""; stTextPlace(); setTimeout(() => { inp.focus(); inp.select(); });     // (after the click: its focus not taken back)
  inp.oninput = stTextShow;
  inp.onkeydown = (ev) => {
    ev.stopPropagation();
    if (ev.key === "Enter") { ev.preventDefault(); stTextCommit(); }
    else if (ev.key === "Escape") { ev.preventDefault(); stTextCancel(); }
    else requestAnimationFrame(stCaret);                     // (the caret moved by the arrows, Home, End...)
  };
  inp.onselect = stCaret;
  stTextShow();
}
function stTextPlace() {
  const inp = $("st-textin");
  if (!inp || inp.hidden || !ST.textAt) return;
  const V = ST.view;
  inp.style.left = V.x + ST.textAt[0] * V.z + "px"; inp.style.top = V.y + (ST.textAt[1] + stTextHeight()) * V.z + 6 + "px";
}
const stTextHeight = () => 8 * ST.text;
const stTextFont = () => `${stTextHeight()}px "gf-nes"`;      // (its letters 8 pixels high; Dragon Quest's kana in it)
function stTextWidth(text) { const m = stCanvas(1, 1).getContext("2d"); m.font = stTextFont(); return m.measureText(text).width; }
// the caret and the part selected, over the text typed (in the picture's pixels: they zoom with it)
function stCaret() {
  const inp = $("st-textin"), c = $("st-caret"), sel = $("st-tsel");
  if (!c) return;
  const on = !!(inp && !inp.hidden && ST.textAt);
  c.hidden = sel.hidden = !on;
  if (!on) return;
  const a = inp.selectionStart ?? inp.value.length, b = inp.selectionEnd ?? a, at = inp.selectionDirection === "backward" ? a : b;
  const [x, y] = ST.textAt, h = stTextHeight(), w = (n) => stTextWidth(inp.value.slice(0, n)), css = `left:${x + w(at)}px;top:${y}px;height:${h}px`;
  if (c.style.cssText !== css) { c.style.cssText = css; c.classList.remove("blink"); void c.offsetWidth; c.classList.add("blink"); }   // (moved: seen at once)
  sel.hidden = a === b;
  if (a !== b) sel.style.cssText = `left:${x + w(a)}px;top:${y}px;width:${w(b) - w(a)}px;height:${h}px`;
}
// the letter nearest a point of the text typed (a click, a drag in it); null outside it
function stTextIndex(p, inside) {
  const inp = $("st-textin");
  if (!inp || inp.hidden || !ST.textAt) return null;
  const [x, y] = ST.textAt, d = p[0] - x;
  if (inside && (d < 0 || d > stTextWidth(inp.value) + 2 || p[1] < y || p[1] >= y + stTextHeight())) return null;
  let best = 0;
  for (let i = 1; i <= inp.value.length; i++) if (Math.abs(stTextWidth(inp.value.slice(0, i)) - d) < Math.abs(stTextWidth(inp.value.slice(0, best)) - d)) best = i;
  return best;
}
function stTextPicture(text) {
  if (!text) return null;
  const size = stTextHeight(), m = stCanvas(1, 1).getContext("2d");
  m.font = stTextFont();
  const w = Math.ceil(m.measureText(text).width) + 2, c = stCanvas(Math.max(1, w), size + Math.ceil(size / 4)), g = c.getContext("2d");
  g.font = m.font; g.textBaseline = "top"; g.fillStyle = ST.color; g.fillText(text, 0, 0);
  const img = g.getImageData(0, 0, c.width, c.height), d = img.data;      // (the NES's letters: whole pixels, no softened edge)
  for (let i = 3; i < d.length; i += 4) d[i] = d[i] >= 128 ? 255 : 0;
  g.putImageData(img, 0, 0);
  return c;
}
function stTextShow() {
  const inp = $("st-textin");
  ST.textPic = inp && !inp.hidden ? stTextPicture(inp.value) : null;
  stTextPlace(); stDraw();
}
function stTextCommit() {
  const inp = $("st-textin");
  if (!inp || inp.hidden) return;
  const pic = stTextPicture(inp.value), text = { value: inp.value, color: ST.color, size: ST.text }, id = ST.textEdit;
  inp.hidden = true; ST.textPic = null; ST.textEdit = null;
  if (id == null) { if (pic) stItem(pic, ST.textAt[0], ST.textAt[1], false, text); else stDraw(); return; }
  stKeep("frames");                                          // (the text changed where it is: this frame, or all of them; emptied: taken out)
  for (const f of ST.all ? stDoc().frames : [stFrame()]) f.items = f.items.flatMap((it) => (it.id !== id ? [it] : pic ? [{ ...it, cv: pic, text }] : []));
  stDirty(); stDraw(); stFramesThumb();
}
function stTextCancel() { const inp = $("st-textin"); if (inp) inp.hidden = true; ST.textPic = null; ST.textEdit = null; stDraw(); }

// --- the game's elements: one of its pictures (a frame of it), the part to take chosen on it, its background made
// transparent or not; put on the picture as an element to move ---
function stElement(m) {
  const frames = m.frames.length, { box, ok } = stModal(`<h3>${esc(glName(m))}</h3><p class="muted small">${esc(t("st.el.pick"))}</p>
    ${frames > 1 ? `<div class="stelnav"><button type="button" class="btn icon small" data-d="-1" aria-label="${esc(t("gl.prev"))}">${stIcon(ST_ICONS.left, 16)}</button><span class="small" id="st-eln"></span><button type="button" class="btn icon small" data-d="1" aria-label="${esc(t("gl.next"))}">${stIcon(ST_ICONS.right, 16)}</button></div>` : ""}
    <div class="stelpick"><canvas></canvas><div class="stsel"></div></div>
    <label class="check"><input type="checkbox" id="st-elclear"${store("hub.studio.clear") === "1" ? " checked" : ""}><span>${esc(t("st.el.clear"))}</span></label>`, t("st.el.use"), "stelbox");
  const cv = box.querySelector("canvas"), sel = box.querySelector(".stsel");
  let fi = m.poses[m.front] ?? 0, pic = null, k = 1, S = null, from = null;
  const draw = () => {
    pic = stPicture(m, fi);
    const mb = box.querySelector(".modalbox");
    cv.style.width = cv.style.height = "0px";               // (the window without the picture: the picture takes the rest, nothing scrolls)
    k = Math.max(0.125, Math.min(4, Math.floor(Math.min((mb.clientWidth - 48) / pic.width, (innerHeight * 0.84 - mb.offsetHeight) / pic.height) * 8) / 8 || 0.125));
    cv.width = pic.width; cv.height = pic.height; cv.style.width = pic.width * k + "px"; cv.style.height = pic.height * k + "px";
    cv.getContext("2d").drawImage(pic, 0, 0);
    S = S || { x: 0, y: 0, w: pic.width, h: pic.height };
    sel.style.cssText = `left:${S.x * k}px;top:${S.y * k}px;width:${S.w * k}px;height:${S.h * k}px`;
    if ($("st-eln")) $("st-eln").textContent = t("st.el.frame", { n: fi + 1, total: frames });
  };
  const at = (ev) => { const r = cv.getBoundingClientRect(); return [Math.max(0, Math.min(pic.width, Math.round((ev.clientX - r.left) / k))), Math.max(0, Math.min(pic.height, Math.round((ev.clientY - r.top) / k)))]; };
  cv.onpointerdown = (ev) => { cv.setPointerCapture(ev.pointerId); from = at(ev); };
  cv.onpointermove = (ev) => {
    if (!from) return;
    const p = at(ev); S = { x: Math.min(from[0], p[0]), y: Math.min(from[1], p[1]), w: Math.abs(p[0] - from[0]), h: Math.abs(p[1] - from[1]) };
    sel.style.cssText = `left:${S.x * k}px;top:${S.y * k}px;width:${S.w * k}px;height:${S.h * k}px`;
  };
  cv.onpointerup = () => { from = null; if (!S.w || !S.h) { S = null; draw(); } };
  box.querySelectorAll("[data-d]").forEach((b) => (b.onclick = () => { fi = (fi + +b.dataset.d + frames) % frames; draw(); }));
  ok.onclick = () => {
    const clear = box.querySelector("#st-elclear").checked, c = stCanvas(S.w, S.h), g = stCtx(c);
    store("hub.studio.clear", clear ? "1" : "0");
    g.drawImage(pic, S.x, S.y, S.w, S.h, 0, 0, S.w, S.h);
    if (clear) {                                             // (the colour of its top left corner: transparent everywhere)
      const img = g.getImageData(0, 0, S.w, S.h), d = new Uint32Array(img.data.buffer), bg = d[0];
      for (let i = 0; i < d.length; i++) if (d[i] === bg) d[i] = 0;
      g.putImageData(img, 0, 0);
    }
    box.remove();
    const D = stDoc(), same = pic.width === D.w && pic.height === D.h;      // (a picture of the same size: its part where it was)
    stItem(c, same ? S.x : Math.round((D.w - S.w) / 2), same ? S.y : Math.round((D.h - S.h) / 2), true);
  };
  draw();
}

// --- a picture of the player imported: only the format of the game's title screen (an animated GIF when it is animated,
// else a PNG), its size, and on the NES its console's colours; its frames in place of the
// creation's (undone as the rest) ---
const stConsole = () => (ST.data.maps ? ST.data.maps.fade.nes : null);
function stForeign(frames, allowed) {                        // (the colours of the frames not allowed, transparent pixels left out)
  const ok = new Set(allowed.map((c) => c.toLowerCase())), out = new Set();
  for (const f of frames) {
    const cv = f.cels[1], d = stCtx(cv).getImageData(0, 0, cv.width, cv.height).data;
    for (let i = 0; i < d.length; i += 4) {
      if (!d[i + 3]) continue;
      const c = "#" + [d[i], d[i + 1], d[i + 2]].map((v) => v.toString(16).padStart(2, "0")).join("");
      if (!ok.has(c)) out.add(c);
    }
  }
  return [...out];
}
function stImport() {
  const D = stDoc(), gif = stAnimated(), inp = document.createElement("input");
  inp.type = "file"; inp.accept = gif ? ".gif,image/gif" : ".png,image/png";
  inp.onchange = () => {
    const file = inp.files[0], read = new FileReader();
    if (!file) return;
    read.onload = async () => {
      try {
        const r = await busy($("st-import"), api("studio_import", { data: read.result, w: D.w, h: D.h, animated: gif }));
        if (r.wrong) { toast(t(gif ? "st.import.wrong.gif" : "st.import.wrong.png", { w: D.w, h: D.h }), true); return; }
        const frames = await stFramesOf(r.frames), foreign = stConsole() ? stForeign(frames, stConsole()) : [];
        if (foreign.length) { toast(t("st.import.wrong.colors", { list: foreign.slice(0, 5).join(", ") + (foreign.length > 5 ? ", …" : "") }), true); return; }
        if (!(await stAsk(t("st.import.ask"), t("st.import.replace")))) return;      // (the whole creation replaced: asked first)
        stStop(); stCommit(); stTextCommit(); stKeep("frames");
        D.frames = frames; D.layers = [{ id: 1 }]; D.layer = 1; D.at = 0; ST.item = null;     // (the creation replaced: one layer)
        stDirty(); stLayers(); stFrames(); stDraw();
      } catch (e) { toast(e.message, true); }
    };
    read.readAsDataURL(file);
  };
  inp.click();
}

// --- the creation exported: the frame shown, every frame (a folder), the animation (GIF, WebP) ---
function stExport(anchor) {
  const D = stDoc(), what = store("hub.studio.export") || "frame", f = store("hub.bonus.format") || "png", sc = +(store("hub.bonus.scale") || 2);
  stCommit();
  const kinds = D.smooth ? ["frame"] : ["frame", "frames", "gif", "webp"];
  const { pop, close } = glPopover(anchor, "glexport", `<label class="field"><span class="lbl">${esc(t("gl.ed.export.what"))}</span><select class="sel" data-k="w">${kinds.map((x) => `<option value="${x}"${x === what ? " selected" : ""}>${esc(t("st.export." + x))}</option>`).join("")}</select></label>
    <label class="field stfmt"><span class="lbl">${esc(t("bonus.format"))}</span><select class="sel" data-k="f">${GL_FORMATS.map((x) => `<option value="${x}"${x === f ? " selected" : ""}>${x.toUpperCase()}</option>`).join("")}</select></label>
    <label class="field"><span class="lbl">${esc(t("bonus.scale"))}</span><select class="sel" data-k="s">${[1, 2, 3, 4, 6, 8].map((x) => `<option value="${x}"${x === sc ? " selected" : ""}>×${x}</option>`).join("")}</select></label>
    <div class="row-wrap"><button type="button" class="btn btn-a small" data-k="go">${esc(t("bonus.save"))}</button><button type="button" class="btn small ghost" data-k="dir">${esc(t("bonus.folder"))}</button></div>`);
  const w = pop.querySelector('[data-k="w"]'), fmt = pop.querySelector(".stfmt");
  const still = () => (fmt.hidden = !["frame", "frames"].includes(w.value));
  w.onchange = still; still();
  pop.querySelector('[data-k="go"]').onclick = async () => {
    const kind = w.value, ff = pop.querySelector('[data-k="f"]').value, k = +pop.querySelector('[data-k="s"]').value, name = stFileName();
    store("hub.studio.export", kind); store("hub.bonus.format", ff); store("hub.bonus.scale", k);
    close();
    try {
      let r = null;
      if (kind === "frame") r = await api("save_image", { name, data: glScaled(stFlat(stFrame()), k).toDataURL("image/png"), fmt: ff });
      else if (kind === "frames") for (const [i, x] of D.frames.entries()) r = await api("save_image", { name: `${name} ${String(i + 1).padStart(3, "0")}`, data: glScaled(stFlat(x), k).toDataURL("image/png"), fmt: ff, folder: name });
      else r = await api("studio_export", { name, frames: D.frames.map((x) => ({ png: stFlat(x).toDataURL("image/png"), ms: x.ms })), fmt: kind, scale: k });
      toast(kind === "frames" ? t("gl.res.saved", { n: D.frames.length, folder: r.folder.split(/[\\/]/).pop() }) : t("bonus.saved", { file: r.file.split(/[\\/]/).pop() }));
      ST.imagesDir = kind === "frames" ? r.folder.replace(/[\\/][^\\/]*$/, "") : r.folder;
    } catch (e) { toast(e.message, true); }
  };
  pop.querySelector('[data-k="dir"]').onclick = () => { api("open_folder", { path: ST.imagesDir || (APP.system ? APP.system.data + "/images" : "data/images") }).catch((e) => toast(e.message, true)); };
}
function stFileName() {
  if (ST.part) return [ST.key.replace("/", " "), t("ti." + ST.part), ST.lang].join(" ");
  const p = ((SIDE.lib && SIDE.lib.platforms) || []).find((x) => x.games.some((g) => g.key === ST.key)), g = p && p.games.find((x) => x.key === ST.key);
  return [g ? g.title : ST.key, p ? p.name : "", t("st.title"), ST.lang].filter(Boolean).join(" ");
}

// --- the keys: the tools' letters, undo and redo, copy, cut, paste, delete, Enter (put down; an element chosen: put in
// the drawing), Escape, the arrows (what is selected moved: 1 pixel, 8 with Shift), Space held (the picture moved with the mouse) ---
function stAct(a) {
  const D = stDoc();
  if (a === "behind") { ST.behind = ST.behind === false; document.querySelector('#st-body [data-act="behind"]').setAttribute("aria-pressed", ST.behind); $("st-behind").hidden = !ST.behind; }
  else if (a === "undo") { stCommit(); stBack(D.undo, D.redo); }
  else if (a === "redo") { stCommit(); stBack(D.redo, D.undo); }
  else if (a === "grid") { ST.grid = !ST.grid; document.querySelector('#st-body [data-act="grid"]').setAttribute("aria-pressed", ST.grid); ST.place(); }
  else if (a === "onion") { ST.onion = !ST.onion; document.querySelector('#st-body [data-act="onion"]').setAttribute("aria-pressed", ST.onion); stDraw(); }
  else if (a === "all") { stCommit(); ST.all = !ST.all; document.querySelector('#st-body [data-act="all"]').setAttribute("aria-pressed", ST.all); }
}
window.addEventListener("keydown", (ev) => {
  if (APP.current !== "studio" || !stDoc() || !$("st-view") || document.querySelector(".modal") || ["INPUT", "TEXTAREA", "SELECT"].includes(document.activeElement.tagName)) return;
  const ctrl = ev.ctrlKey || ev.metaKey, k = ev.key.toLowerCase(), F = stFrame(), D = stDoc();
  let done = true;
  if (ctrl && k === "z") stAct(ev.shiftKey ? "redo" : "undo");
  else if (ctrl && k === "y") stAct("redo");
  else if (ctrl && (k === "c" || k === "x")) {
    const S = ST.float ? null : ST.sel;
    if (ST.float) ST.clip = stCopy(ST.float.cv);
    else if (S && S.w && S.h) { const c = stCanvas(S.w, S.h); c.getContext("2d").drawImage(stCel(F), S.x, S.y, S.w, S.h, 0, 0, S.w, S.h); ST.clip = c; }
    if (k === "x") { if (ST.float) { ST.float = null; stDirty(); } else if (S) { stKeep(); stEach((g) => g.clearRect(S.x, S.y, S.w, S.h)); stDirty(); } ST.sel = null; stSelShow(); stDraw(); stFramesThumb(); }
  } else if (ctrl && k === "v") { if (ST.clip) stPaste(ST.clip, ST.sel ? ST.sel.x : 0, ST.sel ? ST.sel.y : 0); }
  else if (ctrl && k === "a") { stCommit(); stTool("select"); ST.sel = { x: 0, y: 0, w: D.w, h: D.h }; stSelShow(); }
  else if (ctrl) done = false;
  else if (stChosen() && ["delete", "backspace", "enter"].includes(k)) stItemAct(k === "enter" ? "merge" : "remove");
  else if (stChosen() && k === "escape") { ST.item = null; stSelShow(); }
  else if (stChosen() && k.startsWith("arrow")) { const n = ev.shiftKey ? 8 : 1; stItemAct("move", k === "arrowleft" ? -n : k === "arrowright" ? n : 0, k === "arrowup" ? -n : k === "arrowdown" ? n : 0); }
  else if (k === "delete" || k === "backspace") {
    if (ST.float) { ST.float = null; stDirty(); }
    else if (ST.sel) { const S = ST.sel; stKeep(); stEach((g) => g.clearRect(S.x, S.y, S.w, S.h)); stDirty(); }
    ST.sel = null; stSelShow(); stDraw(); stFramesThumb();
  } else if (k === "enter") stCommit();
  else if (k === "escape") { stCommit(); ST.sel = null; stSelShow(); }
  else if (k.startsWith("arrow") && (ST.float || ST.sel)) {
    const n = ev.shiftKey ? 8 : 1, dx = k === "arrowleft" ? -n : k === "arrowright" ? n : 0, dy = k === "arrowup" ? -n : k === "arrowdown" ? n : 0;
    if (!ST.float) stLift(true);
    ST.float.x += dx; ST.float.y += dy; stSelShow(); stDraw();
  } else if (k === " ") { ST.space = true; $("st-stage").classList.add("pan"); }
  else {
    const tool = Object.entries(D.smooth ? SM_KEYS : ST_KEYS).find(([, key]) => key.toLowerCase() === k);
    if (tool) stTool(tool[0]); else done = false;
  }
  if (done) { ev.preventDefault(); ev.stopPropagation(); }
}, true);
window.addEventListener("keyup", (ev) => { if (ev.key === " " && ST.space) { ST.space = false; const s = $("st-stage"); if (s) s.classList.remove("pan"); } }, true);
