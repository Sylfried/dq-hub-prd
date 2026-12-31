// The Studio of Dragon Quest IV, V and VI (hub/titles.py; Dragon Warrior's and Dragon Quest's: studio.js): a language's title screen as the phone shows it, by its three
// parts, each in its card and on the screen: the subtitle (the phone's, the DS's, or drawn), the "Tap to Start" (the game's picture, written in the game's own letters and
// effects, or drawn) and the rights (written again). A part is moved, resized and turned on the screen or by its numbers. Each change is saved at once; the port shows it (an
// option of the Play tab, library.js), the patched files for a phone hold it. Drawn: the Studio's own tools (studio.js), smooth, over the screen itself.
"use strict";

const TI = { key: null, lang: null, data: null, part: "subtitle", imgs: {}, scene: null, dirty: new Set(), sending: null };
const TI_KEYS = ["mobile/dq4", "mobile/dq5", "mobile/dq6"], TI_PARTS = ["subtitle", "tap", "rights"];
const TI_W = 450, TI_H = 800;                                 // (the phone's screen)
const tiUrl = (name) => `/gallery/${TI.key}/${name}.png`;
const tiPicture = (name) => (TI.imgs[name] ||= picture(name.startsWith("data:") ? name : tiUrl(name)));
const tiNow = (part = TI.part) => TI.data.now[part];
const tiLook = (part) => ({ ...tiNow(part).style });
const tiCall = (name, more) => { const [platform, game] = TI.key.split("/"); return api(name, { platform, game, language: TI.lang, ...more }); };

async function tiShow(key) {
  const [platform, game] = key.split("/"), body = $("st-body"), here = () => APP.current === "studio" && ST.key === key && body.isConnected;
  try {
    const codes = (await api("studio_title", { platform, game })).languages, mine = (APP.settings.game_languages || {})[key];
    if (!here()) return;
    Object.assign(TI, { key, imgs: {}, dirty: new Set(), lang: [store("hub.studio.lang." + key), mine, LANG].find((c) => codes.includes(c)) || codes[0] });
    TI.data = await tiCall("studio_title");
  } catch (e) { if (here()) body.innerHTML = `<p class="muted stnone">${esc(t("st.files"))}</p>`; return; }          // (its files are not there)
  await tiReady();
  if (here()) tiPage();
}
const tiReady = () => Promise.all([tiPicture("res." + TI.data.logo.picture), ...TI_PARTS.filter((p) => tiNow(p)).map((p) => tiPicture(tiNow(p).png))].map((p) => p.catch(() => null)));
function tiPage() {
  const key = TI.key, body = $("st-body"), codes = TI.data.languages;
  ST.part = null;
  if (!tiNow()) TI.part = "tap";
  body.innerHTML = `<div class="stbar"><button type="button" class="btn dd langdd" id="ti-pick" aria-haspopup="listbox" title="${esc(t("language"))}"></button>
      <span class="muted small" id="ti-kept" role="status"></span>
      <span class="stbarend"><button type="button" class="btn" id="ti-own">${esc(t("ti.own"))}</button></span></div>
    <div class="stwork tiwork"><div class="tistage"><div class="tiphone" id="ti-phone"><canvas class="ticv" id="ti-cv" role="img" aria-label="${esc(t("st.title"))}"></canvas><i class="tiguide" id="ti-guide" hidden></i>
        <div class="tibox" id="ti-box" tabindex="0" role="group">${["nw", "n", "ne", "e", "se", "s", "sw", "w", "turn"].map((h) => `<i class="tih tih-${h}" data-h="${h}"></i>`).join("")}</div></div></div>
      <aside class="tiside" id="ti-side"></aside></div>`;
  $("ti-pick").onclick = () => dropdown($("ti-pick"), codes.map((c) => ({ value: c, label: langName(c), sub: TI.data.made[c] ? t("ti.changed") : "" })), TI.lang, async (c) => {
    await tiSync();
    TI.lang = c; store("hub.studio.lang." + key, c);
    const data = await tiCall("studio_title").catch((e) => { toast(e.message, true); return null; });
    if (!data || TI.lang !== c || !$("ti-side")) return;
    TI.data = data; await tiReady(); tiPage();
  });
  $("ti-pick").innerHTML = `<span class="strong">${esc(langName(TI.lang))}</span><span class="caret">▾</span>`;
  $("ti-own").onclick = async () => { TI.dirty.clear(); for (const p of TI_PARTS) if (tiNow(p) && !tiNow(p).own) TI.data = await tiCall("studio_title_save", { part: p, data: null }); await tiReady(); tiKept(); tiSide(); tiDraw(); };
  const box = $("ti-phone"), seen = new ResizeObserver(() => (box.isConnected ? tiDraw() : seen.disconnect()));
  tiSide(); tiHands(box);
  seen.observe(box);
  tiScene(box, () => APP.current === "studio" && ST.key === key && box.isConnected);
}
// the scene behind: the title's map, seen from the game's camera (no 3D here: the logo alone)
async function tiScene(box, here) {
  const run = (M4.run = M4.want = {}), { map, camera, tint } = TI.data.scene;
  if (TI.scene) { TI.scene.free(); TI.scene = null; }
  try {
    const S = await m4LoadMap(m4Gl(), map, TI.key);
    if (!here() || M4.run !== run) { S.free(); return; }
    TI.scene = S;
    TI.still = m4Still(S, camera, () => m4Room(box), { tint, objects: {}, exits: {}, people: [] });
    TI.still.show(box);
  } catch (e) { TI.still = null; /* (its place stays dark) */ }
}

// --- where a part is: its box without its turn [left, top, width, height], from where it is by itself (home) and its place ---
function tiRect(part, place = tiNow(part).place) {
  const [x0, y0, x1, y1] = tiNow(part).home, [ax, ay] = TI.data.anchors[part], w = (x1 - x0) * place.kx, h = (y1 - y0) * place.ky;
  return [x0 + ax * (x1 - x0) + place.x - ax * w, y0 + ay * (y1 - y0) + place.y - ay * h, w, h];
}
function tiPlaced(part, [x, y, w, h], place) {               // the place that puts a part in this box
  const [x0, y0, x1, y1] = tiNow(part).home, [ax, ay] = TI.data.anchors[part], L = TI.data.limits, fit = (k, v) => Math.min(L[k][1], Math.max(L[k][0], Math.round(v * 1000) / 1000));
  return { ...place, kx: fit("kx", w / (x1 - x0)), ky: fit("ky", h / (y1 - y0)), x: fit("x", x + ax * w - x0 - ax * (x1 - x0)), y: fit("y", y + ay * h - y0 - ay * (y1 - y0)) };
}
function tiLogo(logo) {                                       // the logo put together on its own pixels (no line left between two pieces)
  const { size: [w, h], pieces, picture: name } = TI.data.logo;
  if (TI.logo && TI.logo.name === TI.key + name) return TI.logo.cv;
  const cv = stCanvas(w, h), g = cv.getContext("2d");
  for (const p of pieces) g.drawImage(logo, ...p);
  TI.logo = { name: TI.key + name, cv };
  return cv;
}
// the title screen without a part, or that part alone, on a canvas whose unit is k pixels
async function tiPaint(g, k, only = null, without = null) {
  const D = TI.data, got = (name) => tiPicture(name).catch(() => null), logo = await got("res." + D.logo.picture), pics = await Promise.all(TI_PARTS.map((p) => (tiNow(p) ? got(tiNow(p).png) : null)));
  return () => {
    g.save(); g.scale(k, k); g.imageSmoothingQuality = "high";
    if (logo && !only) { const [a, b, e, f] = D.logo.box; g.drawImage(tiLogo(logo), a, b, e - a, f - b); }
    TI_PARTS.forEach((p, i) => {
      if (!pics[i] || p === without || (only && p !== only)) return;
      const [x, y, w, h] = tiRect(p), { turn, opacity } = tiNow(p).place;
      g.save(); g.globalAlpha = opacity / 100; g.translate(x + w / 2, y + h / 2); g.rotate(turn * Math.PI / 180); g.drawImage(pics[i], -w / 2, -h / 2, w, h); g.restore();
    });
    g.restore();
  };
}
async function tiDraw() {
  const cv = $("ti-cv"), want = (TI.want = {});
  if (!cv) return;
  tiFrame();
  const k = cv.clientWidth * (devicePixelRatio || 1) / TI_W, draw = await tiPaint(cv.getContext("2d"), k);
  if (TI.want !== want || !cv.isConnected) return;
  cv.width = Math.round(TI_W * k); cv.height = Math.round(TI_H * k);
  draw(); tiFrame();
}
function tiFrame() {                                          // the frame of the part chosen, its handles
  const box = $("ti-box"), phone = $("ti-phone"), now = tiNow();
  if (!box) return;
  const k = phone.clientWidth / TI_W, [x, y, w, h] = tiRect(TI.part);
  box.style.cssText = `left:${x * k}px;top:${y * k}px;width:${w * k}px;height:${h * k}px;transform:rotate(${now.place.turn}deg)`;
  box.setAttribute("aria-label", t("ti." + TI.part));
}

// --- on the screen: a part chosen, moved, resized (a corner: its proportions kept, Shift: freely; a side: that way alone), turned; the arrows: a unit, ten with Shift ---
function tiHands(phone) {
  const box = $("ti-box"), guide = $("ti-guide");
  let drag = null;
  const at = (ev) => { const r = phone.getBoundingClientRect(), k = TI_W / r.width; return [(ev.clientX - r.left) * k, (ev.clientY - r.top) * k]; };
  const inside = (part, [px, py], more = 4) => {
    const [x, y, w, h] = tiRect(part), a = -tiNow(part).place.turn * Math.PI / 180, dx = px - x - w / 2, dy = py - y - h / 2, u = dx * Math.cos(a) - dy * Math.sin(a), v = dx * Math.sin(a) + dy * Math.cos(a);
    return Math.abs(u) <= w / 2 + more && Math.abs(v) <= h / 2 + more;
  };
  phone.onpointerdown = (ev) => {
    if (ev.button) return;
    const p = at(ev), h = ev.target.dataset && ev.target.dataset.h;
    if (!h) {
      const hit = [TI.part, "tap", "subtitle", "rights"].find((x) => tiNow(x) && inside(x, p));
      if (!hit) return;
      if (hit !== TI.part) tiChoose(hit, true);
    }
    ev.preventDefault(); box.focus({ preventScroll: true }); phone.setPointerCapture(ev.pointerId);
    drag = { h, p, rect: tiRect(TI.part), place: { ...tiNow().place } };
    phone.classList.add("moving");
  };
  phone.onpointermove = (ev) => {
    if (!drag) { phone.style.cursor = !(ev.target.dataset || {}).h && TI_PARTS.some((x) => tiNow(x) && inside(x, at(ev))) ? "move" : ""; return; }
    const p = at(ev), [x, y, w, h] = drag.rect, a = drag.place.turn * Math.PI / 180, cos = Math.cos(a), sin = Math.sin(a), cx = x + w / 2, cy = y + h / 2;
    if (!drag.h) {
      let nx = x + p[0] - drag.p[0];
      const ny = y + p[1] - drag.p[1], middle = !ev.altKey && Math.abs(nx + w / 2 - TI_W / 2) < 4;
      if (middle) nx = (TI_W - w) / 2;                        // (held in the middle of the screen; Alt: not)
      guide.hidden = !middle;
      tiMoved(tiPlaced(TI.part, [nx, ny, w, h], drag.place));
      return;
    }
    if (drag.h === "turn") {
      let turn = Math.atan2(p[0] - cx, cy - p[1]) * 180 / Math.PI;
      turn = ev.shiftKey ? Math.round(turn / 15) * 15 : Math.abs(turn) < 2 ? 0 : Math.round(turn * 10) / 10;
      tiMoved({ ...drag.place, turn });
      return;
    }
    const hx = drag.h.includes("e") ? 1 : drag.h.includes("w") ? -1 : 0, hy = drag.h.includes("s") ? 1 : drag.h.includes("n") ? -1 : 0;
    const fx = cx - (hx * w / 2 * cos - hy * h / 2 * sin), fy = cy - (hx * w / 2 * sin + hy * h / 2 * cos);      // (the handle in front: it stays where it is)
    const dx = p[0] - fx, dy = p[1] - fy;
    let nw = hx ? Math.max(4, hx * (dx * cos + dy * sin)) : w, nh = hy ? Math.max(2, hy * (dy * cos - dx * sin)) : h;
    if (hx && hy && !ev.shiftKey) { const k = Math.max(nw / w, nh / h); nw = w * k; nh = h * k; }
    const mx = fx + hx * nw / 2 * cos - hy * nh / 2 * sin, my = fy + hx * nw / 2 * sin + hy * nh / 2 * cos;
    tiMoved(tiPlaced(TI.part, [mx - nw / 2, my - nh / 2, nw, nh], drag.place));
  };
  phone.onpointerup = phone.onpointercancel = () => { if (!drag) return; drag = null; guide.hidden = true; phone.classList.remove("moving"); };
  box.onkeydown = (ev) => {
    const n = ev.shiftKey ? 10 : 1, d = { ArrowLeft: [-n, 0], ArrowRight: [n, 0], ArrowUp: [0, -n], ArrowDown: [0, n] }[ev.key], P = tiNow().place;
    if (!d) return;
    ev.preventDefault(); ev.stopPropagation();
    tiMoved({ ...P, x: P.x + d[0], y: P.y + d[1] });
  };
}
function tiMoved(place) { tiChange(TI.part, { place }, 250); tiNumbers(); }
function tiChoose(part, show) {
  TI.part = part;
  document.querySelectorAll("#ti-side [data-part]").forEach((c) => { c.classList.toggle("on", c.dataset.part === part); if (show && c.dataset.part === part) c.scrollIntoView({ block: "nearest", behavior: noMotion() ? "auto" : "smooth" }); });
  tiFrame();
}

// --- a change: shown at once, saved as it rests (one at a time, the last state always sent), then told as the hub drew it (a text's picture) ---
function tiChange(part, change, rest = 0) {
  const now = tiNow(part);
  Object.assign(now, change, { own: false });
  now.seq = (now.seq || 0) + 1;
  TI.dirty.add(part); tiDraw(); tiMark();
  clearTimeout(TI.wait); TI.wait = setTimeout(tiSync, rest);
}
async function tiSync() {
  clearTimeout(TI.wait);
  if (TI.sending) { await TI.sending; if (!TI.dirty.size) return; }
  TI.sending = (async () => {
    while (TI.dirty.size) {
      const part = [...TI.dirty][0], now = tiNow(part), { seq, id, text, style, place } = now, lang = TI.lang, key = TI.key;
      TI.dirty.delete(part);
      if (id === "text" && !text.trim()) continue;            // (nothing written yet)
      let data;
      try { data = await tiCall("studio_title_save", { part, data: { id, place, ...(id === "text" ? { text, style } : {}) } }); } catch (e) { toast(e.message, true); return; }
      if (TI.lang !== lang || TI.key !== key) return;
      const got = data.now[part];
      await tiPicture(got.png).catch(() => null);
      TI.data.made = data.made; TI.data.drawings = data.drawings;
      if (now.seq === seq) Object.assign(now, got);
      else if (id === now.id) Object.assign(now, { png: got.png, home: got.home, lacks: got.lacks });      // (changed again meanwhile: its picture all the same, the rest is sent in its turn)
      tiKept(); tiDraw(); tiMark();
    }
  })();
  try { await TI.sending; } finally { TI.sending = null; }
}
const tiKept = () => { const k = $("ti-kept"); if (k) k.textContent = t("ti.kept"); };
async function tiOwn(part) {                                  // (a part as the language has it by itself)
  TI.dirty.delete(part); if (TI.sending) await TI.sending;
  TI.data = await tiCall("studio_title_save", { part, data: null });
  await tiReady(); tiKept(); tiSide(); tiDraw();
}

// --- the cards ---
const TI_NUMBERS = [["kx", "ti.width", 100, "%"], ["ky", "ti.height", 100, "%"], ["x", "ti.x", 1, ""], ["y", "ti.y", 1, ""], ["turn", "ti.turn", 1, "°"], ["opacity", "st.layer.opacity", 1, "%"]];
function tiSide() {
  const D = TI.data, side = $("ti-side"), names = (s) => s.languages.map(langName).join(", "), of = (where) => D.subtitles.filter((s) => s.id.startsWith(where + "."));
  if (!side) return;
  const card = (part, inner, draws) => `<section class="ticard" data-part="${part}" aria-labelledby="ti-h-${part}"><header class="tihead"><h2 class="lbl" id="ti-h-${part}">${esc(t("ti." + part))}</h2><span class="tag" data-changed hidden>${esc(t("ti.changed"))}</span>
      <span class="stbarend">${draws ? `<button type="button" class="btn small" data-draw>${stIcon(ST_ICONS.pencil, 15)}<span></span></button>` : ""}<button type="button" class="btn small ghost" data-back>${esc(t("ti.back"))}</button></span></header>
      ${inner}<div class="tinums">${TI_NUMBERS.map(([k, label, , unit]) => `<label class="tinum"><span class="muted small">${esc(t(label))}${unit ? ` (${unit})` : ""}</span><input type="number" class="inp" data-n="${k}" step="1"></label>`).join("")}
      <label class="check tikeep"><input type="checkbox" data-keep${store("hub.studio.keep") === "0" ? "" : " checked"}><span>${esc(t("ti.keep"))}</span></label></div></section>`;
  const tile = (id, src, name, tags) => `<button type="button" class="tisub" role="radio" data-id="${id}" aria-checked="false"><img src="${src}" alt="" loading="lazy"><span class="tiname">${esc(name)}</span>${tags.map((x) => `<span class="tag">${esc(t(x))}</span>`).join("")}</button>`;
  const group = (label, tiles) => (tiles.length ? `<h3 class="muted small tigroup" aria-level="3">${esc(label)}</h3><div class="tisubs" role="radiogroup" aria-label="${esc(label)}">${tiles.join("")}</div>` : "");
  const drawn = (part) => (D.drawings[part] ? group(t("ti.drawings"), [tile("drawn", D.drawings[part], t("ti.drawn"), [])]) : "");
  const modes = (part, all) => `<div class="opts timodes" role="radiogroup" aria-label="${esc(t("ti." + part))}">${all.map((id) => `<button type="button" role="radio" class="opt" data-id="${id}">${esc(t("ti.mode." + id))}</button>`).join("")}</div>`;
  const colour = (k) => `<label class="btn small ticol" title="${esc(t("ti." + k))}"><input type="color" data-s="${k}" aria-label="${esc(t("ti." + k))}"><i class="stsw" data-w="${k}"></i><span>${esc(t("ti." + k))}</span></label>`;
  const width = (k, max) => `<input type="range" data-s="${k}" min="0" max="${max}" step="0.1" aria-label="${esc(t("ti." + k))}" title="${esc(t("ti." + k))}">`;
  const look = `<div class="tilook"><label class="field"><span class="lbl">${esc(t("ti.size"))}</span><input type="range" data-s="size" step="0.1" aria-label="${esc(t("ti.size"))}"></label>
      <label class="field"><span class="lbl">${esc(t("ti.font"))}</span><select class="sel" data-s="font">${["title", "message", "menu"].map((f) => `<option value="${f}">${esc(t("ti.font." + f))}</option>`).join("")}</select></label>
      <span class="tieffect">${colour("color")}</span><span class="tieffect">${colour("edge")}${width("edge_w", 8)}</span><span class="tieffect">${colour("glow")}${width("glow_w", 10)}</span></div><p class="small tilacks" role="status"></p>`;
  side.innerHTML = (tiNow("subtitle") ? card("subtitle", group(t("ti.group.mobile"), of("mobile").map((s) => tile(s.id, tiUrl("title." + s.id), names(s), s.id === "mobile.en" ? ["ti.original"] : [])))
        + group(t("ti.group.ds"), of("ds").map((s) => tile(s.id, tiUrl("title." + s.id), names(s), []))) + drawn("subtitle"), true)
      : `<section class="ticard"><h2 class="lbl">${esc(t("ti.subtitle"))}</h2><p class="muted small">${esc(t("ti.subtitle.none"))}</p></section>`)
    + card("tap", `${modes("tap", ["own", "text", ...(D.drawings.tap ? ["drawn"] : [])])}<div class="tiwritten"><input type="text" class="inp" data-text maxlength="60" aria-label="${esc(t("ti.tap"))}">${look}</div>`, true)
    + card("rights", `<p class="muted small">${esc(t("ti.rights.d"))}</p><h3 class="muted small" aria-level="3">${esc(t("ti.english"))}</h3><p class="tisource" lang="en">${esc(D.texts.rights)}</p>
      <label class="field"><span class="muted small">${esc(langName(TI.lang))}</span><textarea class="inp" data-text rows="3" maxlength="400"></textarea></label>${look}`);
  side.querySelectorAll("[data-part]").forEach((c) => {
    const part = c.dataset.part, now = () => tiNow(part), q = (s) => c.querySelector(s), all = (s) => c.querySelectorAll(s);
    c.onpointerdown = c.onfocusin = () => { if (TI.part !== part) tiChoose(part); };
    q("[data-back]").onclick = () => tiOwn(part).catch((e) => toast(e.message, true));
    if (q("[data-draw]")) q("[data-draw]").onclick = () => tiTool(part);
    all("[data-id]").forEach((b) => (b.onclick = () => {
      const id = b.dataset.id;
      if (id === now().id) return;
      const place = id === "drawn" || now().id === "drawn" ? { x: 0, y: 0, kx: 1, ky: 1, turn: 0, opacity: 100 } : now().place;      // (a drawing is where it was drawn)
      tiChange(part, { id, place, text: now().text || D.texts[part] }); tiNumbers();
    }));
    all(".tisubs, .timodes").forEach((l) => arrowList(l, "[role=radio]", null, l.classList.contains("timodes") ? undefined : "grid"));
    const words = q("[data-text]");
    if (words) words.oninput = () => tiChange(part, { id: "text", text: words.value }, words.value.trim() ? 0 : 1e6);
    all("[data-s]").forEach((i) => (i.oninput = () => tiChange(part, { id: "text", style: { ...now().style, [i.dataset.s]: i.type === "range" ? +i.value : i.type === "color" ? i.value.toUpperCase() : i.value } })));
    q("[data-keep]").onchange = (ev) => { store("hub.studio.keep", ev.target.checked ? "1" : "0"); side.querySelectorAll("[data-keep]").forEach((x) => (x.checked = ev.target.checked)); };
    all("[data-n]").forEach((i) => (i.oninput = () => {
      const k = i.dataset.n, of_ = TI_NUMBERS.find((n) => n[0] === k)[2], v = parseFloat(i.value) / of_, L = D.limits[k], P = now().place;
      if (!Number.isFinite(v)) return;
      const place = { ...P, [k]: Math.min(L[1], Math.max(L[0], v)) };
      if ((k === "kx" || k === "ky") && q("[data-keep]").checked) { const o = k === "kx" ? "ky" : "kx"; place[o] = Math.min(L[1], Math.max(L[0], P[o] * place[k] / P[k])); }
      tiChange(part, { place }, 250); tiNumbers(i);
    }));
  });
  tiMark(); tiNumbers(); tiChoose(TI.part);
}
// what is chosen, written, changed: told by the cards
function tiMark() {
  const side = $("ti-side");
  if (!side) return;
  $("ti-own").disabled = !TI_PARTS.some((p) => tiNow(p) && !tiNow(p).own);
  side.querySelectorAll("[data-part]").forEach((c) => {
    const part = c.dataset.part, now = tiNow(part), q = (s) => c.querySelector(s), S = now.style;
    c.querySelectorAll("[data-id]").forEach((b) => b.setAttribute("aria-checked", b.dataset.id === now.id));
    q("[data-changed]").hidden = now.own; q("[data-back]").disabled = now.own;
    if (q("[data-draw] span")) q("[data-draw] span").textContent = t(TI.data.drawings[part] ? "ti.draw.again" : "ti.draw");
    const words = q("[data-text]");
    if (!words) return;
    if (document.activeElement !== words) words.value = now.text || "";
    if (q(".tiwritten")) q(".tiwritten").hidden = now.id !== "text";
    c.querySelectorAll("[data-s]").forEach((i) => {
      const k = i.dataset.s;
      if (k === "size") { const own = TI.data.looks[part].size; i.min = Math.round(own * 5) / 10; i.max = Math.round(own * 25) / 10; }
      if (document.activeElement !== i || i.type !== "range") i.value = S[k];
    });
    c.querySelectorAll("[data-w]").forEach((i) => i.style.setProperty("--c", S[i.dataset.w]));
    q(".tilacks").textContent = now.id === "text" && now.lacks ? t("ti.lacks", { list: [...now.lacks].join(" ") }) : "";
  });
}
function tiNumbers(except) {
  document.querySelectorAll("#ti-side [data-part]").forEach((c) => {
    const P = tiNow(c.dataset.part).place;
    c.querySelectorAll("[data-n]").forEach((i) => { const of_ = TI_NUMBERS.find((n) => n[0] === i.dataset.n)[2]; if (i !== except && i !== document.activeElement) i.value = Math.round(P[i.dataset.n] * of_ * 10) / 10; });
  });
}

// --- a part drawn: the Studio's tools (studio.js) on a picture as large as the screen around it, the rest of the title screen behind; it starts from what the part shows (a text: still a text) ---
async function tiTool(part) {
  await tiSync();
  const D = TI.data, now = tiNow(part), [uw, uh, k] = D.drawing, [hx0, hy0, hx1, hy1] = now.home, P = now.place;
  const kept = D.drawings[part] ? await tiCall("studio_title_design", { part }) : null, mine = now.id === "drawn" && kept;
  // (the middle of the tool's picture on the screen, its scale: a drawing's own; else around the part as it is by itself)
  const off = mine ? D.offs[part] : [0, 0], at = mine ? { x: (hx0 + hx1) / 2 + P.x - off[0] * P.kx, y: (hy0 + hy1) / 2 + P.y - off[1] * P.ky, kx: P.kx, ky: P.ky } : { x: D.middles[part][0], y: D.middles[part][1], kx: 1, ky: 1 };
  const behind = stCanvas(uw * k, uh * k), g = behind.getContext("2d"), draw = await tiPaint(g, 1, null, part);
  g.save(); g.scale(k / at.kx, k / at.ky); g.translate(uw * at.kx / 2 - at.x, uh * at.ky / 2 - at.y);
  if (TI.still && M4.cv.isConnected) { TI.still.look(D.scene.camera); g.drawImage(M4.cv, 0, 0, TI_W, TI_H); }
  draw(); g.restore();
  ST.lang = TI.lang; ST.part = part;
  let doc;
  if (kept) doc = await stSmoothDoc(kept);
  else {
    doc = stSmoothNew(uw * k, uh * k);
    const [x, y, w, h] = tiRect(part), text = now.id === "text" ? now.text : now.id === "own" ? D.texts[part] : null, style = { ...now.style, size: now.style.size * P.ky };
    const px = (v) => Math.round(v * k), pic = text ? await stWords(text, style) : null;
    const it = pic ? { cv: pic, w: Math.round(pic.width * SM_UNIT), h: Math.round(pic.height * SM_UNIT), text: { value: text, style } } : { cv: stCopy(await tiPicture(now.png)), w: px(w), h: px(h) };
    doc.frames[0].items.push({ id: (ST.ids = (ST.ids || 0) + 1), layer: 1, x: px(x + w / 2 - at.x + uw / 2) - Math.round(it.w / 2), y: px(y + h / 2 - at.y + uh / 2) - Math.round(it.h / 2), ...it });
  }
  Object.assign(doc, { behind, saved: !!kept, dirty: !kept, done: async (design, flat) => {      // (saved: what is drawn alone, where it is)
    const c = stInked(flat) || { x: 0, y: 0, w: 1, h: 1 }, cut = stCanvas(c.w, c.h);
    cut.getContext("2d").drawImage(flat, -c.x, -c.y);
    const o = [(c.x + c.w / 2) / k - uw / 2, (c.y + c.h / 2) / k - uh / 2], [mx, my] = D.middles[part];
    TI.data = await tiCall("studio_title_draw", { part, drawing: { png: cut.toDataURL("image/png"), size: [c.w / k, c.h / k], off: o, design },
      place: { kx: at.kx, ky: at.ky, x: at.x + o[0] * at.kx - mx - o[0], y: at.y + o[1] * at.ky - my - o[1], turn: mine ? P.turn : 0, opacity: mine ? P.opacity : 100 } });
  }, back: async () => { ST.part = null; TI.part = part; await tiReady(); tiPage(); }, remove: async () => { TI.data = await tiCall("studio_title_draw", { part, drawing: null }); } });
  stOpen(doc);
  Object.assign(ST, { tool: "move", item: doc.frames[0].items.length ? doc.frames[0].items[0].id : null });
  stPage();
}
