// The hub's page: one window, views chosen by the address (#/library/mobile/dq5, #/translation...), the settings
// of the hub (theme, language), gamepad and keyboard navigation. Everything else comes from the Python side
// (POST /api/<method>, hub/server.py). The texts come from the hub's language packs (translation/packs/hub/ui).
"use strict";

const $ = (id) => document.getElementById(id);
let LANG = "en-us", TEXTS = {};
const APP = { settings: {}, views: {}, current: null, args: [], languages: [] };
// the edition (hub/edition.py): "prd", the published one (no points shown, no Designer)
const PRD = window.EDITION === "prd";

// (the texts written on the pages, as they show with their values -> their keys: the edit mode finds the text clicked by
// what was written, not by words that other texts may share)
const SHOWN = new Map();
function t(key, vars) {
  let s = TEXTS[key] != null ? TEXTS[key] : key;
  if (vars) for (const [k, v] of Object.entries(vars)) s = s.split("{" + k + "}").join(v);
  // a game's thing a text names in its own words: {item.21|Magic Key}: the game's name when given (vars), else those words
  // (Dragon Quest (Famicom): the walkthrough's names in Japanese)
  if (s.includes("|")) s = s.replace(/\{([a-z_]+(?:\.\w+)+)\|([^{}]*)\}/g, (m, ref, words) => (vars && vars[ref] != null ? vars[ref] : words));
  if (TEXTS[key] != null) {
    const shown = s.replace(/\s+/g, " ").trim();
    if (shown) {
      let keys = SHOWN.get(shown);
      if (!keys) { if (SHOWN.size > 20000) SHOWN.clear(); SHOWN.set(shown, (keys = new Set())); }
      keys.delete(key); keys.add(key);                       // (the last written last)
    }
  }
  return s;
}

function esc(s) { return String(s == null ? "" : s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c])); }

function store(key, value) { try { if (value === undefined) return localStorage.getItem(key); localStorage.setItem(key, value); } catch (e) { return null; } }

// How far what loads is (loading): the files the page asked since nothing was on its way any more, those that came; its own scripts first
const LOADS = { all: 0, done: 0 };
function asked(p) {
  if (LOADS.done === LOADS.all && !document.querySelector(".hubload:not([hidden]), #hub-boot")) LOADS.all = LOADS.done = 0;
  LOADS.all++;
  const came = () => { LOADS.done++; loadsSaid(); };
  p.then(came, came); loadsSaid();
  return p;
}
const loadsSaid = () => document.querySelectorAll("#hub-boot, .hubload").forEach((x) => { if (!x.hidden && x.querySelector(".lstep")) loadStep(x, LOADS.all ? { part: LOADS.done / LOADS.all, files: [LOADS.done, LOADS.all] } : {}); });
const got = window.fetch.bind(window);
window.fetch = (url, how) => (/\/api\/(ping|pad_state|here|bye|job|job_status)$/.test(url) ? got(url, how) : asked(got(url, how)));      // (not what goes on by itself)
for (const s of document.scripts) if (s.src && s !== document.currentScript) asked(new Promise((ok) => { s.onload = s.onerror = ok; }));
// a loading's own part: how far it is (null: not known), what it is about, which step out of how many, how many of its files out of how many
function loadStep(el, { part = null, what = "", step, files }) {
  const [bar, name, count] = el.querySelector(".lstep").children;
  if (files && files[1]) part = files[0] / files[1];
  bar.classList.toggle("part", part != null); bar.style.setProperty("--part", 100 * (part || 0) + "%");
  name.textContent = what;
  count.textContent = [step && step[1] > 1 && t("launch.step", { n: step[0], all: step[1] }), part != null && `${Math.floor(100 * part)} %`,
    files && files[1] && (el.dataset.files || t("launch.files")).replace("{n}", files[0]).replace("{all}", files[1])].filter(Boolean).join(" · ");
}
const jobStep = (el, j) => loadStep(el, { part: j.fraction, what: (j.text || "").replace(/^@(.+?)…?$/, (_, k) => t(k.includes(".") ? k : "job." + k)).replace(/…$/, ""), step: j.step, files: j.files });      // (a task's)

async function api(name, args) {
  const r = await fetch("/api/" + name, { method: "POST", headers: { "X-Token": window.TOKEN, "Content-Type": "application/json" }, body: JSON.stringify(args || {}) });
  const d = await r.json();
  if (!d.ok) {
    const said = d.said || t("error.hub");                  // (an error the hub did not foresee: its details in the debugger alone)
    ERRORS.push([Date.now(), name + ": " + d.error]); toast(d.said ? t("job.error", { e: said }) : said, true); throw new Error(said);
  }
  return d.result;
}

let toastTimer = null;
function toast(text, bad) {
  const el = $("toast");
  el.textContent = text || ""; el.classList.toggle("bad", !!bad); el.classList.toggle("on", !!text);
  if (text) speak(text);
  clearTimeout(toastTimer);
  if (text) toastTimer = setTimeout(() => el.classList.remove("on"), bad ? 9000 : 4000);
}
const status = (text, bad) => toast(text, bad);
// A notice that stays (once per text): the hub updated while it runs, with a button that reloads it as Ctrl+R does.
function notice(k) {
  if (document.querySelector(`.notice[data-k="${k}"]`) || (APP.noticed = APP.noticed || new Set()).has(k)) return;
  APP.noticed.add(k);
  const el = document.createElement("div");
  el.className = "notice"; el.dataset.k = k; el.setAttribute("role", "status");
  el.innerHTML = `<span>${esc(t(k))}</span><button type="button" class="btn small">${esc(t("hub.restart.reload"))}</button>`;
  el.querySelector("button").onclick = hubReload;
  $("app").appendChild(el);
}

// --- the gamepad's buttons. Actions: A confirm, B back, X, Y, LB / RB, LT / RT, START, SELECT; each pad shows its own
// glyphs (CSS, by data-pad on #app: xbox, ps, switch). Without a gamepad, no button glyph is shown at all. ---
const key = (k) => `<span class="key" data-k="${k}" aria-hidden="true"></span>`;
// Standard mapping: 0 bottom, 1 right, 2 left, 3 top; the Nintendo pads confirm with A on the right.
const PAD_MAP = {
  xbox: { 0: "A", 1: "B", 2: "X", 3: "Y" },
  ps: { 0: "A", 1: "B", 2: "X", 3: "Y" },
  switch: { 1: "A", 0: "B", 3: "X", 2: "Y" },
};
const PAD_COMMON = { 4: "LB", 5: "RB", 6: "LT", 7: "RT", 8: "SELECT", 9: "START", 12: "up", 13: "down", 14: "left", 15: "right" };
function padType(gp) {
  const id = (gp && gp.id || "").toLowerCase();
  if (/054c|playstation|dualsense|dualshock|wireless controller/.test(id)) return "ps";
  if (/057e|nintendo|pro controller|joy-con/.test(id)) return "switch";
  return "xbox";
}
function browserPad() { return [...(navigator.getGamepads ? navigator.getGamepads() : [])].find(Boolean) || null; }
// the gamepad Windows reads (hub/library.py pad_state), when the page's own Gamepad API gives none
// (the gamepad did nothing in the hub's window); asked only while the hub's window has the focus and the hub sees a pad
function currentPad() { return browserPad() || (document.hasFocus() ? PAD.server : null); }
async function padPoll() {
  if (PAD.polling) return;
  if (!PAD.serverOn || browserPad() || !document.hasFocus()) { PAD.server = null; return; }
  PAD.polling = true;
  try {
    const r = await (await fetch("/api/pad_state", { method: "POST", headers: { "X-Token": window.TOKEN, "Content-Type": "application/json" }, body: "{}" })).json();
    PAD.server = r.ok && r.result ? { id: "xinput", buttons: r.result.buttons.map((pressed) => ({ pressed })), axes: r.result.axes } : null;
  } catch (e) { PAD.server = null; }
  PAD.polling = false;
}
function updatePad() {
  const gp = currentPad();
  if (gp) $("app").dataset.pad = padType(gp); else delete $("app").dataset.pad;
  refreshHints();
}

// --- long tasks (patch, downloads, phone): a window with their progress and messages; resolves with their result ---
function runJob(task, args, title, autoClose, inline) {
  const counted = task !== "play";                     // (a task closing the page would stop: the browser asks first; not a game's launch)
  if (counted) APP.busy = (APP.busy || 0) + 1;
  const done = () => { if (counted) APP.busy = Math.max(0, APP.busy - 1); };
  const job = new Promise(async (resolve, reject) => {
    const id = await api("job", { task, title: title || task, ...(args || {}) });
    if (inline) {                     // (no window: how far it is, to the caller)
      for (let since = 0; ;) {
        const j = await api("job_status", { id, since });
        since += j.lines.length; inline(j);
        if (j.state === "done") { resolve(j.result); return; }
        if (j.state !== "running") { reject(new Error(j.state === "cancelled" ? t("job.cancelled") : j.error)); return; }
        await new Promise((r) => setTimeout(r, 120));
      }
    }
    const box = document.createElement("div");
    box.className = "jobwin modal";
    box.innerHTML = `<div class="jobbox panel" role="dialog" aria-modal="true"><div class="t h2">${esc(title || task)}</div>
      ${loading()}<div class="joblog"></div>
      <div class="acts"><button type="button" class="btn" data-act="cancel">${key("B")}${esc(t("cancel"))}</button></div></div>`;
    $("app").appendChild(box);
    const log = box.querySelector(".joblog"), btn = box.querySelector("[data-act]");
    btn.focus();
    let since = 0, done = false;
    btn.onclick = () => { if (done) box.remove(); else api("job_cancel", { id }); };
    while (!done) {
      const j = await api("job_status", { id, since });
      since += j.lines.length;
      for (const line of j.lines) {
        if (line.level === "debug") continue;
        const div = document.createElement("div"); div.className = "jl " + line.level; div.textContent = line.text; log.appendChild(div);
      }
      log.scrollTop = log.scrollHeight;
      jobStep(box, j);
      if (j.state !== "running") {
        done = true;
        box.querySelector(".loading").remove();
        const div = document.createElement("div");
        div.className = "jl " + (j.state === "done" ? "ok" : "err");
        div.textContent = j.state === "done" ? t("job.done") : j.state === "cancelled" ? t("job.cancelled") : t("job.error", { e: j.error });
        log.appendChild(div); log.scrollTop = log.scrollHeight;
        btn.innerHTML = key("B") + esc(t("close")); btn.focus();
        if (j.state === "done") { if (autoClose) setTimeout(() => box.remove(), 1200); resolve(j.result); } else reject(new Error(j.error));
        return;
      }
      await new Promise((r) => setTimeout(r, 200));
    }
  });
  job.then(done, done);
  return job;
}

// What loads (the loading screens as DQ IV, V and VI's own): a slime of the games at rest (the one of this start of the
// hub, its window's: hub/server.py _slime), its words under it, their three dots coming one by one, then how far it is (loadStep)
const SLIME = { url: null };
fetch("/slime/now.png").then((r) => (r.ok ? r.blob() : null)).then((b) => { if (b) SLIME.url = URL.createObjectURL(b); }).catch(() => {});
const loading = (words) => `<div class="loading" role="status">${SLIME.url ? `<img src="${SLIME.url}" alt="">` : ""}<span>${esc((words || t("jb.loading")).replace(/[.…\s]+$/, ""))}<span class="dots" aria-hidden="true"></span></span><span class="lstep" aria-hidden="true"><span class="lbar"><i></i></span><span class="lwhat"></span><span class="lcount"></span></span></div>`;

// --- loadings: nothing shown before it is wholly there (its data, its pictures, no part of it still to
// come: .sk, aria-busy); what was on screen stays meanwhile (a copy of it over its place), the loading's slime and its words at the
// hub's bottom right, over everything, hiding nothing else ---
const HOLD = { n: 0, waits: null, after: null, timer: 0 };
function holdCorner(by) {
  HOLD.n = Math.max(0, HOLD.n + by);
  clearTimeout(HOLD.timer);
  let el = $("hub-load");
  if (!el) { el = document.createElement("div"); el.id = "hub-load"; el.className = "hubload"; el.hidden = true; $("app").append(el); }
  if (!HOLD.n) { el.hidden = true; return; }
  if (el.hidden) HOLD.timer = setTimeout(() => { el.innerHTML = loading(); el.hidden = false; loadsSaid(); }, 150);     // (what comes at once: no slime)
}
// what the drawing under way still waits for (a picture, a part's data): pushed by what draws it
function waitFor(p) {
  const w = Promise.resolve(p).then(() => {}, () => {});
  if (HOLD.waits) HOLD.waits.push(w);
  return p;
}
// something of the page that changes with what is being drawn (the menu's mark, a theme): once all of it is there, in the same change; nothing drawn: at once
function whenShown(change) { if (HOLD.after) HOLD.after.push(change); else change(); }
const PICS = new Map();                                     // (pictures read once: each the same object again, decoded)
function picture(src) {
  if (!PICS.has(src)) {
    const p = asked(new Promise((ok) => { const img = new Image(); img.onload = () => img.decode().then(() => ok(img), () => ok(img)); img.onerror = () => ok(null); img.src = src; }));
    p.then((img) => { p.done = true; p.img = img; });
    PICS.set(src, p);
  }
  return PICS.get(src);
}
// those a text of the page (html) shows, all read; null: they are
function picturesOf(html) {
  const all = [...html.matchAll(/(?:\ssrc=["']|url\(["']?)(\/[^"')]+)/g)].map(([, src]) => picture(src.replaceAll("&amp;", "&"))).filter((p) => !p.done);
  return all.length ? Promise.all(all) : null;
}
// what is still on its way in el: its pictures (its own <img>, those of its styles), its parts still to come
function holdLeft(el) {
  if (el.querySelector(".sk, .skel, [aria-busy=true]")) return true;
  if ([...el.querySelectorAll("img:not([loading=lazy])")].some((i) => !i.complete)) return true;
  let left = false;
  for (const x of [el, ...el.querySelectorAll('[style*="url("]')]) {
    for (const [, src] of (x.getAttribute("style") || "").matchAll(/url\(["']?([^"')]+)["']?\)/g)) {
      const p = !/^(data|blob):/.test(src) && picture(src);
      if (p && !p.done) { waitFor(p); left = true; }
    }
  }
  return left;
}
// (the settings: fewer animations)
const noMotion = () => $("app").dataset.motion === "reduced";
// a change of the page, what was there fading into what comes, what is the same in both still (the browser's own view transitions: style.css ::view-transition)
// (moves: the parts that go from one place to another meanwhile, named in style.css under [data-moves])
function smoothly(change, moves) {
  if (!document.startViewTransition || document.hidden || noMotion()) return change();
  const root = document.documentElement;
  if (moves) root.dataset.moves = moves;
  const v = document.startViewTransition(change), over = () => { if (moves) delete root.dataset.moves; };
  v.ready.catch(() => {}); v.finished.then(over, over);      // (cut short by the next one, or the window hidden since)
  return v.updateCallbackDone;
}
// what was just changed on the page is on the screen (a tab lit before what it shows is drawn)
const painted = () => new Promise((ok) => (document.hidden ? ok() : requestAnimationFrame(() => setTimeout(ok))));
// what box shows kept in sight while draw() makes it again, until all of it is there (30 s at most: then as it is)
async function hold(box, draw) {
  if (!box) return draw();
  const token = {}, mine = !box._hold;
  box._hold = token;
  if (mine && box.isConnected && box.childElementCount && (box.offsetParent || getComputedStyle(box).position === "fixed")) box._snap = holdSnap(box);
  box.classList.add("holding");
  holdCorner(1);
  const was = [HOLD.waits, HOLD.after], waits = (HOLD.waits = []), after = (HOLD.after = []);
  let r;
  try { r = draw(); } catch (e) { console.error(e); }
  const end = performance.now() + 30000;
  try {
    await Promise.resolve(r).catch((e) => console.error(e));
    for (;;) {
      await new Promise((ok) => requestAnimationFrame(() => setTimeout(ok, 30)));
      if (box._hold !== token) return r;                    // (another one asked since: that one shows)
      const n = waits.length;
      await Promise.race([Promise.all(waits), new Promise((ok) => setTimeout(ok, Math.max(0, end - performance.now())))]);
      if ((waits.length === n && !holdLeft(box)) || performance.now() > end) break;
    }
    await Promise.all([...box.querySelectorAll("img:not([loading=lazy])")].map((i) => i.decode().catch(() => {})));
  } finally {
    if (HOLD.waits === waits) [HOLD.waits, HOLD.after] = was;
    holdCorner(-1);
  }
  const shown = () => {
    if (box._hold !== token) return;
    box._hold = null;
    box.classList.remove("holding");
    if (box._snap) { box._snap.remove(); box._snap = null; }
    after.forEach((change) => change());
    const glides = box._glides; box._glides = null;
    if (glides) glides.forEach((sel, list) => glide(list, sel));
  };
  await (box._snap ? smoothly(shown) : shown());
  return r;
}
// a copy of what box shows, over it (its canvases' pictures, its videos' frames), nothing in it answering
function holdSnap(box) {
  const c = box.cloneNode(true), fixed = getComputedStyle(box).position === "fixed", r = box.getBoundingClientRect();
  c.removeAttribute("id"); c.querySelectorAll("[id]").forEach((e) => { e.classList.add("id-" + e.id); e.removeAttribute("id"); });      // (what an id styles, its class does here: style.css)
  const a = box.querySelectorAll("canvas"), b = c.querySelectorAll("canvas");
  if (typeof M4 !== "undefined" && M4.again && box.contains(M4.cv)) M4.again();      // (its picture is only there right after it is drawn)
  a.forEach((cv, i) => { try { b[i].width = cv.width; b[i].height = cv.height; b[i].getContext("2d").drawImage(cv, 0, 0); } catch (e) { /* (its picture not readable) */ } });
  const va = box.querySelectorAll("video");
  c.querySelectorAll("video").forEach((v, i) => {
    const cv = document.createElement("canvas"), o = va[i];
    cv.className = v.className; cv.style.cssText = v.style.cssText; cv.width = o.videoWidth || 1; cv.height = o.videoHeight || 1;
    try { cv.getContext("2d").drawImage(o, 0, 0); } catch (e) { /* (no frame yet) */ }
    v.replaceWith(cv);
  });
  c.classList.add("holdsnap"); c.classList.remove("holding"); c.inert = true; c.setAttribute("aria-hidden", "true");
  Object.assign(c.style, fixed ? { position: "fixed", left: r.left + "px", top: r.top + "px" } : { position: "absolute", left: box.offsetLeft + "px", top: box.offsetTop + "px" },
    { width: box.offsetWidth + "px", height: box.offsetHeight + "px", boxSizing: "border-box", margin: "0", zIndex: getComputedStyle(box).zIndex === "auto" ? 6 : getComputedStyle(box).zIndex, pointerEvents: "none" });
  box.after(c);
  c.scrollTop = box.scrollTop; c.scrollLeft = box.scrollLeft;
  return c;
}

// A window over the page (help, a choice): html inside, its buttons [data-close] close it; B closes it too.
function modal(html, cls) {
  const box = document.createElement("div");
  box.className = "modal" + (cls ? " " + cls : "");
  box.innerHTML = `<div class="modalbox panel" role="dialog" aria-modal="true">${html}<div class="acts end"><button type="button" class="btn" data-close data-act="close">${key("B")}${esc(t("close"))}</button></div></div>`;
  const title = box.querySelector("h2");
  if (title) { title.id = title.id || "modal-title"; box.firstChild.setAttribute("aria-labelledby", title.id); }
  $("app").appendChild(box);
  box.querySelectorAll("[data-close]").forEach((b) => (b.onclick = () => box.remove()));
  box.onclick = (ev) => { if (ev.target === box) box.remove(); };
  (box.querySelector("[data-first]") || box.querySelector("button")).focus();
  return box;
}

// What a tool does, a screen a step: shown by itself the first time the tool is opened, then by its "?" (introButton)
const INTROS = {
  studio: ['<path d="M12 3a9 9 0 1 0 0 18c1.4 0 2-.9 2-1.9 0-1.4-1-1.6-1-2.8 0-.9.7-1.3 1.6-1.3H17a4 4 0 0 0 4-4c0-4.6-4-8-9-8z"/><path d="M7.5 12h.01M9.5 7.5h.01M14.5 7.5h.01"/>', '<path d="M4 5h16v12H4zM9 21h6M12 17v4"/>',
    '<path d="M4 20l1-4L16 5l3 3L8 19zM14 7l3 3"/>', '<path d="M4 5h16v14H4zM4 9h16M4 15h16M9 5v4M15 5v4M9 15v4M15 15v4"/>', '<path d="M5 4h11l3 3v13H5zM8 4v5h7V4M8 20v-6h8v6"/>'],
  titles: ['<path d="M7 3h10v18H7zM10 18h4M9.5 7h5M10.5 10h3"/>', '<path d="M5 9V5h4M19 9V5h-4M5 15v4h4M19 15v4h-4M9 12h6M12 9v6"/>', '<path d="M4 20l1-4L16 5l3 3L8 19zM14 7l3 3"/>', '<path d="M7 4l13 8-13 8z"/>'],
  translation: ['<path d="M3 5h10M8 3v2M11 5c-1 4-4 7-7 8M5 8c1.5 3 4 4.5 6 5M12 21l4.5-10L21 21M13.5 18h6"/>', '<circle cx="11" cy="11" r="6.5"/><path d="M16 16l4.5 4.5"/>',
    '<path d="M4 20l1-4L16 5l3 3L8 19zM13 20h7"/>', '<path d="M12 3l8 3v6c0 4.5-3.5 7.5-8 9-4.5-1.5-8-4.5-8-9V6zM8.5 12l2.5 2.5 4.5-5"/>', '<path d="M12 15V4M7.5 8L12 3.5 16.5 8M5 14v6h14v-6"/>'],
};
const introButton = () => `<button type="button" class="btn icon" id="intro" title="${esc(t("intro"))}" aria-label="${esc(t("intro"))}"><b aria-hidden="true">?</b></button>`;
function intro(name) {
  $("intro").onclick = () => introShow(name);
  const seen = APP.settings.intros;
  if (!seen.includes(name)) { introShow(name); saveSettings({ intros: [...seen, name] }).catch(() => {}); }
}
function introShow(name) {
  const steps = INTROS[name], words = { save: t(name === "studio" ? "st.save" : "save.text"), restart: t("st.restart"), switch: t("play.studio"), play: t("gl.play"), export: t("gl.ed.export"), draw: t("ti.draw"), more: t("more"), guide: t("guide.title") };
  const box = modal(`<div class="introstep" aria-live="polite"></div><div class="acts end introacts"><span class="muted small"></span><button type="button" class="btn" data-go="-1">${esc(t("carousel.prev"))}</button><button type="button" class="btn btn-a" data-go="1" data-first></button></div>`, "introbox");
  const acts = box.querySelector(".introacts"), [prev, next] = acts.querySelectorAll("[data-go]"), last = box.querySelector("[data-close]").closest(".acts");
  acts.prepend(box.querySelector("[data-close]")); last.remove();
  box.firstChild.setAttribute("aria-label", t("intro"));
  const show = (i) => {
    const k = `intro.${name}.${i + 1}`;
    box.querySelector(".introstep").innerHTML = `<span class="introic">${lineIcon(steps[i], 56)}</span><h2 class="t h2">${esc(t(k))}</h2><p>${esc(t(k + ".d", words))}</p>`;
    acts.querySelector(".muted").textContent = t("count.of", { n: i + 1, all: steps.length });
    if (!i && document.activeElement === prev) next.focus();
    prev.disabled = !i; prev.onclick = () => show(i - 1);
    next.textContent = t(i + 1 < steps.length ? "carousel.next" : "intro.start"); next.onclick = () => (i + 1 < steps.length ? show(i + 1) : box.remove());
  };
  show(0);
}

// A window or a list closed goes out as it came in ("leaving", no longer "modal": nothing takes it for an open one)
document.addEventListener("DOMContentLoaded", () => new MutationObserver((all) => all.forEach(({ removedNodes, nextSibling }) => removedNodes.forEach((x) => {
  if (!x.classList || !x.classList.contains("modal") || noMotion()) return;
  x.classList.replace("modal", "leaving"); x.inert = true;
  x.querySelectorAll("[id]").forEach((e) => e.removeAttribute("id"));
  $("app").insertBefore(x, nextSibling && nextSibling.parentNode === $("app") ? nextSibling : null);
  x.addEventListener("animationend", (ev) => { if (ev.target === x) x.remove(); });
}))).observe($("app"), { childList: true }));

// A list to choose from under its button (a language, a file...): items [{value, label, sub}]; pick(value) once chosen.
// An item {add: true} is an action at the end of the list, always in sight (a language added).
// An item {head: "..."} names the part of the list that follows it.
// An item's icon: what shows before it.
// multi: several values at once (current: the list of those chosen); each click changes them, the list stays open.
function dropdown(anchor, items, current, pick, multi) {
  const box = document.createElement("div");
  box.className = "modal dropdown";
  const r = anchor.getBoundingClientRect();
  let chosen = multi ? [...(current || [])] : current;
  const on = (v) => (multi ? chosen.includes(v) : v === chosen);
  box.innerHTML = `<div class="menu panel${multi ? " multi" : ""}" role="listbox" ${multi ? 'aria-multiselectable="true"' : ""} style="left:${Math.round(r.left)}px; min-width:${Math.round(r.width)}px">${items.map((it) => it.head ? `<div class="mhead lbl" role="presentation">${esc(it.head)}</div>` :
    `<button type="button" role="option" class="mitem${it.add ? " madd" : ""}" data-v="${esc(it.value)}" aria-selected="${on(it.value)}">${multi ? '<span class="box"></span>' : ""}${it.icon || ""}<span class="strong">${esc(it.label)}</span>${it.sub ? `<span class="muted small ${it.subCls || ""}">${esc(it.sub)}</span>` : ""}</button>`).join("")}</div>
    <button type="button" data-act="close" hidden></button>`;
  $("app").appendChild(box);
  const menu = box.querySelector(".menu"), below = window.innerHeight - r.bottom;
  menu.style.top = (below > menu.offsetHeight + 12 || below > r.top ? r.bottom + 4 : Math.max(8, r.top - menu.offsetHeight - 4)) + "px";
  menu.style.left = Math.max(8, Math.min(r.left, window.innerWidth - menu.offsetWidth - 8)) + "px";
  const close = () => { box.remove(); anchor.focus(); };
  box.querySelector("[data-act]").onclick = close;
  box.onclick = (ev) => { if (ev.target === box) close(); };
  box.querySelectorAll("[data-v]").forEach((b) => (b.onclick = () => {
    const v = items.find((it) => String(it.value) === b.dataset.v).value;
    if (!multi) { close(); if (v !== current) pick(v); return; }
    chosen = chosen.includes(v) ? chosen.filter((x) => x !== v) : chosen.concat([v]);
    b.setAttribute("aria-selected", chosen.includes(v));
    pick(chosen);
  }));
  (box.querySelector("[aria-selected=true]") || box.querySelector("[data-v]")).focus();
  return box;
}

// A view zoomed and moved by the wheel: a mouse's wheel zooms; on a touchpad, a pinch zooms (the
// browser's Ctrl + wheel) and two fingers move the picture. zoom(k): the zoom times k; pan(dx, dy): moved, in pixels.
let WHEEL_PAD = 0;
function wheelView(ev, zoom, pan) {
  ev.preventDefault();
  const k = ev.deltaMode === 1 ? 40 : ev.deltaMode === 2 ? 800 : 1, dx = ev.deltaX * k, dy = ev.deltaY * k, now = performance.now();
  if (ev.ctrlKey) { zoom(Math.abs(dy) >= 50 ? (dy < 0 ? 1.2 : 1 / 1.2) : Math.exp(-dy / 80)); return; }    // (a pinch: small steps; Ctrl + a mouse's wheel: a notch)
  if (!ev.deltaMode && (dx || Math.abs(dy) < 40)) WHEEL_PAD = now + 250;     // (two fingers: small steps, sideways too; the rest of their stroke with them)
  if (pan && now < WHEEL_PAD) { WHEEL_PAD = now + 250; pan(-dx, -dy); } else if (dy) zoom(dy < 0 ? 1.2 : 1 / 1.2);
}

// --- movement: the marker that slides under the selected tab or beside the selected item, and the parts of a page
// that come in when they change. Settings: fewer animations (data-motion=reduced). ---
const MARKS = {};
function placeMarker(box, el, axis, instant) {
  const m = box && box.querySelector(":scope > .marker");
  if (!m) return;
  if (!el) { m.style.opacity = 0; return; }
  const id = box.id || box.className;
  const pos = axis === "x" ? { left: el.offsetLeft, top: el.offsetTop + el.offsetHeight - 3, width: el.offsetWidth, height: 3 }
                           : { left: el.offsetLeft, top: el.offsetTop, width: el.offsetWidth, height: el.offsetHeight };
  const apply = (q) => { m.style.left = q.left + "px"; m.style.top = q.top + "px"; m.style.width = q.width + "px"; m.style.height = q.height + "px"; m.style.opacity = 1; };
  const later = (f) => requestAnimationFrame(() => requestAnimationFrame(f));
  const fresh = !m.style.width;
  if (fresh && MARKS[id] && !instant) {                       // a new strip: from where the marker was before
    m.classList.add("still"); apply(MARKS[id]);
    later(() => { m.classList.remove("still"); apply(pos); });
  } else if (fresh || instant) {
    m.classList.add("still"); apply(pos); later(() => m.classList.remove("still"));
  } else apply(pos);
  MARKS[id] = pos;
}
// A part of the page drawn again over itself: what is the same stays (its focus, its place, its transitions go on), only what differs is changed
const nodeKey = (n) => n.nodeName + (n.dataset ? [n.id, n.dataset.id, n.dataset.of, n.dataset.kind, n.dataset.group, n.dataset.flag, n.dataset.set, n.getAttribute("role") === "switch" ? "" : n.dataset.value].join("|") : "");
function redraw(box, html) {
  const page = document.createElement("template");
  page.innerHTML = html;
  const patch = (a, b) => {
    const had = new Map();
    for (const n of a.childNodes) had.set(nodeKey(n), [...(had.get(nodeKey(n)) || []), n]);
    let at = a.firstChild;
    for (const n of [...b.childNodes]) {
      const o = (had.get(nodeKey(n)) || []).shift();
      if (!o) { a.insertBefore(n, at); continue; }
      if (o.nodeType !== 1) { if (o.data !== n.data) o.data = n.data; } else if (!o.isEqualNode(n)) {
        for (const { name } of [...o.attributes]) if (!n.hasAttribute(name) && name !== "data-arrows") o.removeAttribute(name);
        for (const { name, value } of n.attributes) if (o.getAttribute(name) !== value) o.setAttribute(name, value);
        if (o.nodeName === "INPUT" && o !== document.activeElement) o.value = n.value;
        patch(o, n);
      }
      if (o === at) at = at.nextSibling; else a.insertBefore(o, at);
    }
    for (const left of had.values()) left.forEach((n) => n.remove());
  };
  patch(box, page.content);
}
// a part that opens or closes in its place: its height, from one to the other
const roll = (el, from, to) => el.animate([[from, from && 1], [to, to && 1]].map(([h, o]) => ({ height: h + "px", opacity: o, overflow: "hidden" })), { duration: 220, easing: EASE });
const EASE = "cubic-bezier(.3, .7, .2, 1)";
// Another sheet in a place: the one that was there fades over it; what both have (data-stays: a scene and its scenery) goes on as it is, nothing of it blinks -> it
function swap(place, html) {
  const old = place.firstElementChild, size = old && { width: old.offsetWidth + "px", height: old.offsetHeight + "px", left: old.offsetLeft + "px", top: old.offsetTop - place.scrollTop + "px" }, y = old && old.scrollTop;
  const next = old && Object.assign(document.createElement("div"), { innerHTML: html }).firstElementChild, both = next ? [...old.querySelectorAll("[data-stays]")].map((x) => [x, next.querySelector(`[data-stays="${x.dataset.stays}"]`)]).filter(([, to]) => to) : [];
  if (both.length) {                                          // (the same sheet, all but what both have drawn again in it: nothing ever covers a scene that goes on)
    both.forEach(([x, to]) => to.replaceWith(x));
    for (const { name } of [...old.attributes]) if (!next.hasAttribute(name)) old.removeAttribute(name);
    for (const { name, value } of next.attributes) old.setAttribute(name, value);
    while (place.lastChild !== old) place.lastChild.remove();
    old.replaceChildren(...next.childNodes); place.scrollTop = old.scrollTop = 0;
    if (!noMotion()) for (const x of old.children) if (!both.some(([y]) => x === y)) x.animate([{ opacity: .2 }, { opacity: 1 }], { duration: 160, easing: "ease-out" });
    return old;
  }
  while (place.lastChild && place.lastChild !== old) place.lastChild.remove();
  place.insertAdjacentHTML("afterbegin", html);
  place.scrollTop = 0;
  const el = place.firstElementChild;
  if (!old) return el;
  const scene = !!M4.cv && M4.cv.isConnected && place.contains(M4.cv);
  if (scene) M4.again();
  if (noMotion()) { old.remove(); return el; }
  if (scene && old.contains(M4.cv)) {                         // (the scenery's only canvas goes on to the new one: its picture stays)
    const cv = Object.assign(document.createElement("canvas"), { className: M4.cv.className, width: M4.cv.width, height: M4.cv.height });
    cv.style.cssText = M4.cv.style.cssText;
    cv.getContext("2d").drawImage(M4.cv, 0, 0);
    M4.cv.replaceWith(cv);
  }
  old.inert = true; delete old.dataset.v; old.classList.add("going"); Object.assign(old.style, size); old.scrollTop = y;
  old.animate([{ opacity: 1 }, { opacity: 0 }], { duration: 180, easing: "ease-out", fill: "forwards" }).onfinish = () => old.remove();
  return el;
}
// A name cut short ("...") runs in its place, to its end and back, while it is the one chosen in its list (a text is never written smaller to fit)
function runName(box, el) {
  const R = box._run;
  if (R && R.el === el) return;
  if (R) R.all.forEach(([x, run]) => { run.cancel(); x.style.textOverflow = ""; });
  box._run = null;
  if (!el || !el.offsetWidth || noMotion()) return;
  const all = [...el.querySelectorAll("span, b")].filter((x) => !x.childElementCount && x.scrollWidth > x.clientWidth + 1 && getComputedStyle(x).textOverflow === "ellipsis").map((x) => {
    const far = x.scrollWidth - x.clientWidth + 2, time = 2400 + 50 * far;
    x.style.textOverflow = "clip";
    return [x, x.animate([0, 0, -far, -far, 0].map((v, i) => ({ textIndent: v + "px", offset: [0, 1000 / time, .55, .55 + 800 / time, 1][i] })), { duration: time, iterations: Infinity })];
  });
  if (all.length) box._run = { el, all };
}
// The mark of what is chosen in a list slides from the one chosen before to it (but where the things themselves come to the middle: data-turns): its own look, whatever the theme, drawn between the list and its texts
function glide(box, sel) {
  const held = box.closest(".holding");
  if (held) { (held._glides ||= new Map()).set(box, sel); return; }      // (out of sight: it slides with what comes, hold)
  const el = box.isConnected && box.querySelector(`${sel}:is([aria-pressed=true], [aria-selected=true], [aria-checked=true], [aria-current]:not([aria-current=false]))`), was = box._mark;
  runName(box, el);
  if (!el || !el.offsetWidth || box.dataset.turns) { box._mark = null; return; }
  const a = box.getBoundingClientRect(), r = el.getBoundingClientRect(), at = { x: r.left - a.left + box.scrollLeft - box.clientLeft, y: r.top - a.top + box.scrollTop - box.clientTop, w: r.width, h: r.height };
  if (box._gliding && Math.abs(box._mark.x - at.x) + Math.abs(box._mark.y - at.y) < 1) return;
  box._mark = { ...at, el, who: JSON.stringify(el.dataset) };
  if (box._gliding) box._gliding.finish();
  if (!was || was.who === box._mark.who || noMotion() || was.y + was.h < box.scrollTop || was.y > box.scrollTop + box.clientHeight) return;
  for (let p = el.parentElement; p !== box; p = p.parentElement) if (!/, 0\)$/.test(getComputedStyle(p).backgroundColor)) return;      // (in a panel of its own in the list: it would pass behind it)
  const { background, border, borderRadius, boxShadow } = getComputedStyle(el), g = document.createElement("i");
  g.className = "glide"; g.setAttribute("aria-hidden", "true");
  Object.assign(g.style, { left: at.x + "px", top: at.y + "px", width: at.w + "px", height: at.h + "px", background, border, borderRadius, boxShadow });
  box.append(g); box.classList.add("glides"); el.classList.add("glided");
  const from = { transform: `translate(${was.x - at.x}px, ${was.y - at.y}px)` }, to = { transform: "none" };
  if (Math.abs(was.w - at.w) + Math.abs(was.h - at.h) > 1) { Object.assign(from, { width: was.w + "px", height: was.h + "px" }); Object.assign(to, { width: at.w + "px", height: at.h + "px" }); }
  box._gliding = g.animate([from, to], { duration: 220, easing: EASE });
  box._gliding.onfinish = () => { box._gliding = null; g.remove(); el.classList.remove("glided"); box.classList.remove("glides"); };
}
// The wheel from one thing to the next (the workshop's cards): up, the one before; down, the one after. A notch of a
// mouse's wheel is one; a trackpad's stroke (its events close together, its glide included) one too.
// el.onwheel = wheelSteps((d) => ...): step(-1 or 1).
function wheelSteps(step) {
  let at = 0, acc = 0, done = false;
  return (ev) => {
    if (ev.ctrlKey) return;
    const k = ev.deltaMode === 1 ? 40 : ev.deltaMode === 2 ? 800 : 1;
    const d = (Math.abs(ev.deltaY) >= Math.abs(ev.deltaX) ? ev.deltaY : ev.deltaX) * k;
    if (!d) return;
    ev.preventDefault();
    const now = performance.now(), gap = now - at;
    at = now;
    if (gap > 180) { acc = 0; done = false; }                     // a new stroke
    if (Math.abs(d) >= 50 && gap > 25) { done = true; step(Math.sign(d)); return; }    // a notch
    if (done) return;
    acc += d;
    if (Math.abs(acc) >= 40) { done = true; step(Math.sign(acc)); }
  };
}
// The wheel on what the browser does not scroll by itself (a row sideways: across), d pixels further: a notch smoothly, added
// to the one before when that one is still on its way.
function wheelBy(el, d, notch, across) {
  const [at, size, seen] = across ? ["scrollLeft", "scrollWidth", "clientWidth"] : ["scrollTop", "scrollHeight", "clientHeight"], now = performance.now();
  const from = now - (el._wheeled || 0) < 300 ? el._wheelTo : el[at];
  el._wheeled = now; el._wheelTo = Math.max(0, Math.min(from + d, el[size] - el[seen]));
  el.scrollTo({ [across ? "left" : "top"]: el._wheelTo, behavior: notch && !noMotion() ? "smooth" : "auto" });
}
// A place waiting for what it needs (a card, a view): the light sweeping over it once it takes more than an instant.
function busy(el, promise) {                                // (what it waits for: the loading's slime at the bottom right, app.js hold)
  holdCorner(1);
  Promise.resolve(promise).then(() => holdCorner(-1), () => holdCorner(-1));
  return promise;
}
const atMost = (promise, ms) => Promise.race([promise, new Promise((ok) => setTimeout(ok, ms))]);      // (waited for, but no longer than that)
// A change in a place (a line chosen, its sheet, its picture) made once what it shows is all there (wait: null, it is): the last one asked alone
function onceReady(place, wait, change) {
  const mine = (place._next = {});
  return !wait ? change() : busy(place, wait.catch(() => {})).then(() => { if (place._next === mine && place.isConnected) change(); });
}
// the number the port notes a sound effect under: SE<n> + 0x7F (Dragon Warrior), its own number (DQ IV: hub/progress.py seen's sound_base)
const seenSoundBase = (s) => (s && typeof s.sound_base === "number" ? s.sound_base : 0x7F);
// (a text as it is looked for: without its accents nor its capitals)
const seekable = (x) => x.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase();
// One game on two machines, each with its own pictures, its own languages: Dragon Quest (Famicom), in Japanese, and Dragon Warrior (NES), in the others. Chosen by its language alone; what is known of one is known of the other (hub/progress.py TWIN).
const TWIN = { "famicom/dq1": "nes/dq1", "nes/dq1": "famicom/dq1" }, TWIN_KEY = "nes/dq1", TWIN_JP = "famicom/dq1";
const twinChosen = () => ((APP.settings.game_languages || {})[TWIN_KEY] || LANG) === "ja-jp" ? TWIN_JP : TWIN_KEY;
const twinHas = (key) => SIDE.lib.platforms.some((p) => p.games.some((g) => g.key === key && g.status === "playable"));
const twinOff = (key) => { const at = twinChosen(); return key in TWIN && key === (twinHas(at) || !twinHas(TWIN[at]) ? TWIN[at] : at); };      // (the other side of it: in no list; the one whose file is there first)
const oneGame = (key) => (key === TWIN_JP ? TWIN_KEY : key);       // (what is kept of both)
// what is shown by hand whatever was played: the hub's setting {game: [a part, or one thing's key]} (bonus.js GL_TAB_OF)
const BY_HAND = new WeakMap();                                // (each game's list, as a set)
const byHand = (game) => ((APP.settings && APP.settings.unlocked) || {})[oneGame(game)];
function unlocked(game, tab) {
  const all = byHand(game);
  if (all && !BY_HAND.has(all)) BY_HAND.set(all, new Set(all));
  return !!all && BY_HAND.get(all).has(tab);
}
const saveByHand = (game, list) => saveSettings({ unlocked: { ...((APP.settings && APP.settings.unlocked) || {}), [oneGame(game)]: list } });
async function setUnlocked(game, tab, on) {
  const tabs = new Set(byHand(game) || []);
  if (on) tabs.add(tab); else tabs.delete(tab);
  await saveByHand(game, [...tabs]);
}
// What is new to the player (unlocked in the game, not looked at yet in the hub; hub/progress.py):
// a mark that says so, until it is opened or played, or everything marked as discovered
const newDot = (on) => (on ? `<span class="newdot" title="${esc(t("bonus.new"))}"></span>` : "");      // (a tab's, chosen or not, while something in it is new)
async function markViewed(key, kind, ids, viewed) {
  const [platform, game] = key.split("/");
  try { Object.assign(viewed, await api("progress_view", { platform, game, kind, ids })); } catch (e) { /* (marked again next time) */ }
}
// Places still loading: a block per part of what is coming, at its place and size, a light sweeping across them (style.css .sk)
const skeleton = {
  block: () => `<div class="skel" aria-busy="true"><span class="sk"></span></div>`,
  detail: () => `<div class="skel" aria-busy="true"><span class="sk"></span><span class="sk line"></span></div>`,
  rows: (n = 9) => `<div class="skel" aria-busy="true">${'<span class="sk sk-row"></span>'.repeat(n)}</div>`,                   // (the jukebox's tracks)
};

// --- the menu on the left: every main game (a game: its versions on every platform, the catalogue's games of one series), then the spin-offs
// by family; each shown as on the platform chosen for it (its picture, its title: Dragon Warrior on the NES), with its state. The same in the translator, the Studio and
// the jukebox, each game with its state there (SIDE.can: those it has; SIDE.go: what a click does): one still to come opens its page that waits (toolWait). The groups and the
// families open and close; another game shown closes those it is not in and opens its own. ---
const SIDE = { lib: null, pick: {}, open: new Set(["main"]), can: null, at: null, go: null };
const STATUS_DOT = { playable: "var(--accent)", ready: "var(--accent)", files: "var(--muted)", source: "var(--text)", soon: "var(--line)" };
const SIDE_MAIN = ["dq1", "dq2", "dq1-2", "dq3", "dq25", "dq4", "dq5", "dq6", "dq7", "dq8", "dq9", "dq10", "dq11"];
const SIDE_FAMILIES = [["monsters", /^dqm/], ["heroes", /^heroes/], ["builders", /^builders/], ["dungeon", /^(torneko|yangus)/],
  ["slime", /slime/], ["itadaki", /^(itadaki|fortune)/], ["others", /./]];
try { SIDE.pick = JSON.parse(store("hub.side.pick") || "{}") || {}; } catch (e) { SIDE.pick = {}; }
// what a game is in the part shown: in the library, as it is; in a tool, there, without its files or to come
const sideState = (e) => (!SIDE.can ? e.status : !SIDE.can.has(e.key) ? "soon" : e.status === "files" ? "files" : "ready");
// (a game on two machines: one of them in the library; in a tool, those it has)
const sideHides = (key) => (SIDE.can && key in TWIN ? SIDE.can.has(TWIN[key]) && !SIDE.can.has(key) : twinOff(key));
// the catalogue's games by series, each with its versions in the order of the platforms
function sideSeries() {
  const by = new Map();
  for (const p of SIDE.lib.platforms) for (const g of p.games) {
    if (sideHides(g.key)) continue;
    if (!by.has(g.series)) by.set(g.series, { id: g.series, entries: [] });
    by.get(g.series).entries.push({ ...g, plat: p, status: sideState(g) });
  }
  return by;
}
// the versions of the game a key is one of (the platforms of the page's header)
const sideVersions = (key) => ([...sideSeries().values()].find((s) => s.entries.some((e) => e.key === key)) || { entries: [] }).entries;
// the version shown for a game: the one open, else the one chosen last, else its first playable one, else the first one that would be with its files, else its first one
const sideEntry = (s) => s.entries.find((e) => e.key === SIDE.at) || s.entries.find((e) => e.key === SIDE.pick[s.id]) || s.entries.find((e) => TWIN[e.key] && TWIN[e.key] === SIDE.pick[s.id]) || s.entries.find((e) => ["playable", "ready"].includes(e.status)) || s.entries.find((e) => e.status === "files") || s.entries[0];
// the groups of the menu a game is in: "main", or "spin" and its family
const sideFamily = (id) => SIDE_FAMILIES.find(([, re]) => re.test(id))[0];
const sideGroups = (e) => (SIDE_MAIN.includes(e.series) ? ["main"] : ["spin", sideFamily(e.series)]);
function sideAt(key) {
  const e = key && SIDE.lib && SIDE.lib.platforms.flatMap((p) => p.games).find((g) => g.key === key);
  if (e && key !== SIDE.at) SIDE.open = new Set(sideGroups(e));
  SIDE.at = key;
  if (e && SIDE.pick[e.series] !== key) { SIDE.pick[e.series] = key; store("hub.side.pick", JSON.stringify(SIDE.pick)); }
  sideRender();
  applyTheme(APP.settings);                                  // (the game's own theme, when the player follows it)
}
// a game's small picture: its icon, else its box art, else its number
function tilePic(e) { const code = (APP.settings.game_languages || {})[oneGame(e.key)]; return pic(e, "icon", "", code) || pic(e, "cover", "", code); }
function sideTile(el, e) { const img = tilePic(e); el.style.backgroundImage = img ? `url('${img}')` : ""; el.textContent = img ? "" : e.mark; }
function sideRender(pressed) {      // (pressed: a head was, its list rolls open or closed)
  const box = $("side-games");
  if (!box || !SIDE.lib) return;
  const here = ["library", "translation", "studio", "jukebox"].includes(APP.current);
  const all = sideSeries(), first = (s) => s.entries.map((e) => e.released || "9").sort()[0], isOpen = (id) => SIDE.open.has(id);
  const item = (s) => {
    const e = sideEntry(s), img = tilePic(e), on = here && s.entries.some((x) => x.key === SIDE.at);
    return `<button type="button" class="sitem sgame${on ? " on" : ""}${["playable", "ready"].includes(e.status) ? "" : " off"}" data-id="${esc(s.id)}" title="${esc(listTitle(e))}"${on ? ' aria-current="page"' : ""}><span class="stile"${img ? ` style="background-image:url('${img}')"` : ""}>${img ? "" : esc(e.mark)}</span>
      <span class="stext"><span class="sname">${esc(listTitle(e))}</span><span class="sstate"><span class="dot" style="background:${STATUS_DOT[e.status]}"></span>${esc(t(e.status === "files" ? "side.files" : "st." + e.status))}</span></span></button>`;
  };
  const family = ([f]) => {
    const list = [...all.values()].filter((s) => !SIDE_MAIN.includes(s.id) && sideFamily(s.id) === f), name = t("side.fam." + f), open = SIDE.open.has(f);
    return !list.length ? "" : `<button type="button" class="sitem sfam" data-id="${f}" aria-expanded="${open}" title="${esc(name)}"><span class="stile">${esc(name.charAt(0))}</span>
      <span class="stext"><span class="sname">${esc(name)}</span><span class="sstate">${list.length}</span></span><span class="caret">▾</span></button>${open ? `<div class="sfamlist" data-of="${f}">${list.sort((a, b) => first(a).localeCompare(first(b))).map(item).join("")}</div>` : ""}`;
  };
  const group = (id, label, body) => (body ? `<h2 class="sgrph"><button type="button" class="sitem slbl sgrp" data-id="${id}" aria-expanded="${isOpen(id)}"><span>${esc(label)}</span><span class="caret">▾</span></button></h2>${isOpen(id) ? `<div class="sgrpl" data-of="${id}">${body}</div>` : ""}` : "");
  const had = pressed && !noMotion() && new Map([...box.querySelectorAll("[data-of]")].map((e) => [e.dataset.of, [e, e.offsetHeight]]));
  redraw(box, group("main", t("side.main"), SIDE_MAIN.filter((id) => all.has(id)).map((id) => item(all.get(id))).join("")) + group("spin", t("side.spinoff"), SIDE_FAMILIES.map(family).join("")));
  box.querySelectorAll(".sgame").forEach((b) => (b.onclick = () => { const k = sideEntry(all.get(b.dataset.id)).key; if (SIDE.go) SIDE.go(k); else go("#/library/" + k); }));
  box.querySelectorAll(".sgrp, .sfam").forEach((b) => (b.onclick = () => {
    const id = b.dataset.id;
    if (!SIDE.open.delete(id)) SIDE.open.add(id);
    sideRender(true);
  }));
  arrowList(box, ".sitem");
  if (!had) return;
  for (const e of box.querySelectorAll("[data-of]")) if (!had.delete(e.dataset.of)) roll(e, 0, e.offsetHeight).onfinish = () => box.querySelector(`[data-id="${e.dataset.of}"]`)?.scrollIntoView({ block: "start", behavior: "smooth" });      // (opened: then in sight)
  for (const [id, [e, height]] of had) {                     // (closed)
    const head = box.querySelector(`[data-id="${id}"]`);
    if (!head) continue;
    e.inert = true; (head.closest("h2") || head).after(e);
    roll(e, height, 0).onfinish = () => e.remove();
  }
}
// the menu's game before or after the one shown (the translator's LT / RT)
function sideStep(d) {
  const list = [...document.querySelectorAll("#side-games .sgame")], to = list[list.findIndex((b) => b.classList.contains("on")) + d];
  if (to) to.click();
  return true;
}
// Day or night from the menu: the look's mode, as chosen in Appearance (the look the player's own then):
// each click the next one, the PC's too
async function modeSwitch() {
  const b = $("mode-switch"), own = lookValues(APP.settings, ""), order = ["clair", "sombre", "systeme"];   // (Appearance's order)
  own.mode = order[(order.indexOf(own.mode) + 1) % order.length];
  const done = lookWait(b);
  try {
    await saveSettings({ ...own, theme: "defaut", custom: own });
    if (APP.current === "settings") route();                     // (Appearance: the mode chosen)
  } finally { done(b); }
}
// The header of a game's page, the same in the library and in the tools: the game as the menu names it, what it is in (a tool), then its version (a list of those it has, each with
// its state) and its language, what the part adds after them
const gameHead = (what = "", more = "") => `<header class="ghead"><div class="ghrow"><span class="stile" id="gl-icon" aria-hidden="true"></span><h1 class="t" id="gl-title" tabindex="-1"></h1>${what ? `<span class="stwhat">${esc(what)}</span>` : ""}
      <span class="ghver">${key("LB")}<button type="button" class="btn dd" id="gl-version" aria-haspopup="listbox"></button>${key("RB")}</span><button type="button" class="btn dd" id="gl-lang" aria-haspopup="listbox" hidden></button>${more}</div></header>`;
function gameHeadSet(at, pick) {
  const all = sideVersions(at), g = all.find((e) => e.key === at);
  if (!g) return;
  const name = (e) => (!SIDE.can && e.key in TWIN ? "NES · Famicom" : e.plat.name) + (e.edition ? " · " + e.edition : ""), b = $("gl-version");
  $("gl-title").textContent = listTitle(g);
  sideTile($("gl-icon"), g);
  b.disabled = all.length < 2;
  b.innerHTML = `<span class="muted">${esc(t("version"))}</span><span class="strong">${esc(name(g))}</span><span class="caret">▾</span>`;
  b.onclick = () => dropdown(b, all.map((e) => ({ value: e.key, label: name(e), sub: ["playable", "ready"].includes(e.status) ? "" : t(e.status === "files" ? "side.files" : "st." + e.status) })), at, pick);
}
// LB / RB: the version before or after the one shown, in a tool
function toolVersion(d) {
  const all = sideVersions(SIDE.at), to = all[all.findIndex((e) => e.key === SIDE.at) + d];
  if (to) SIDE.go(to.key);
  return true;
}
// a tool's keys on a pad: the version, the menu's game
const TOOL_KEYS = { hints: () => [["LB", t("key.platform")], ["LT", t("key.game")]], pad: { LB: () => toolVersion(-1), RB: () => toolVersion(1), LT: () => sideStep(-1), RT: () => sideStep(1) } };
function gameHeadLang(label, more, pick) {
  const b = $("gl-lang");
  b.hidden = false; b.onclick = () => pick(b);
  b.innerHTML = `<span class="muted">${esc(t("language"))}</span><span class="strong">${esc(label)}</span>${more}<span class="caret">▾</span>`;
}
// A tool's page of a game it has not (or whose files are not there): what the tool looks like, in shapes, behind the game and why
const WAITS = {
  jukebox: () => Array.from({ length: 24 }, (_, i) => `<rect x="${100 + i % 3 * 220}" y="${70 + Math.floor(i / 3) * 62}" width="${[150, 190, 120, 170, 140][i * 7 % 5]}" height="16" rx="8"/>`).join("") + '<circle cx="940" cy="290" r="160"/><circle cx="940" cy="290" r="50" class="hole"/><circle cx="940" cy="290" r="10"/><path d="M1076 120h20l-8 250h-16z"/><rect x="0" y="600" width="1200" height="100"/><circle cx="130" cy="650" r="26" class="hole"/><rect x="190" y="644" width="890" height="12" rx="6" class="hole"/>',
  studio: () => Array.from({ length: 9 }, (_, i) => `<rect x="100" y="${30 + i * 56}" width="36" height="36" rx="6"/>`).join("") + '<rect x="220" y="40" width="600" height="430" rx="6"/><path d="M320 210h400v22H320zM380 250h280v14H380zM430 380h180v16H430z" class="hole"/><path d="M520 90l16 34 37 5-27 26 7 37-33-18-33 18 7-37-27-26 37-5z" class="hole"/>' + Array.from({ length: 8 }, (_, i) => `<rect x="900" y="${40 + i * 52}" width="${i % 3 ? 200 : 120}" height="${i % 3 ? 32 : 14}" rx="6"/>`).join("") + Array.from({ length: 11 }, (_, i) => `<rect x="${20 + i * 108}" y="570" width="96" height="90" rx="6"/>`).join(""),
  translation: () => Array.from({ length: 6 }, (_, i) => `<rect x="${100 + i * 118}" y="40" width="98" height="26" rx="13"/>`).join("") + '<rect x="100" y="120" width="400" height="330" rx="12"/><rect x="530" y="120" width="210" height="330" rx="12"/><path d="M140 210h320v76H140zM140 330h320v76H140zM570 210h130v76H570zM570 330h130v76H570z" class="hole"/><rect x="780" y="40" width="330" height="620" rx="12"/><path d="M806 110h278v50H806zM806 210h278v100H806zM964 334h120v36H964zM806 420h90v32h-90zM910 420h60v32h-60zM984 420h80v32h-80z" class="hole"/>',
};
const toolWaits = (at) => sideVersions(at).find((e) => e.key === at).status !== "ready";
function toolWait(box, tool, at) {
  const g = sideVersions(at).find((e) => e.key === at), files = g.status === "files";
  box.innerHTML = `<div class="twait"><svg class="twdrawn" viewBox="0 0 1200 700" preserveAspectRatio="xMidYMid slice" aria-hidden="true">${WAITS[tool]()}</svg>
    <section class="twcard panel">${SLIME.url ? `<img class="twslime" src="${SLIME.url}" alt="">` : ""}<span class="stile" aria-hidden="true"></span><h2 class="t">${esc(listTitle(g))}</h2><p class="muted small">${esc([g.plat.name + (g.edition ? " · " + g.edition : ""), g.released && released(g.released)].filter(Boolean).join(" · "))}</p>
      <p class="strong">${esc(t(files ? "side.files" : "soon"))}</p><p class="muted">${esc(t(files ? "st.files" : "not.yet"))}</p><div class="acts">${files ? `<a class="btn btn-a" href="#/library/${g.key}/settings">${esc(t("add.files"))}</a>` : ""}<a class="btn" href="#/library/${g.key}">${esc(t("home.open"))}</a></div></section></div>`;
  sideTile(box.querySelector(".twcard .stile"), g);
}

// --- settings: the look (theme.css, themes.json: every element of every theme a choice of its own, a
// theme only a choice of each of them at once), the help for the eyes, the language ---
let LOOKS = { elements: [], options: {}, fonts: {}, titles: {}, presets: {} };      // (themes.json, read at the start)
let THEMES = [];
// The theme of the game shown (its catalogue's, else its platform's), when the player follows it: the library's, a tool's
function gameThemeOf() {
  const key = ["library", "translation", "studio", "jukebox"].includes(APP.current) ? SIDE.at : null;
  const e = key && SIDE.lib && SIDE.lib.platforms.flatMap((p) => p.games).find((g) => g.key === key);
  return e && LOOKS.presets[e.theme] ? e.theme : null;
}
// A look's elements: a theme's, the player's own (Custom), or the settings'; its attributes on an element (the hub, a preview)
function lookValues(s, theme) {
  const src = theme === "defaut" && s.custom && Object.keys(s.custom).length ? s.custom : LOOKS.presets[theme] && theme !== "defaut" ? LOOKS.presets[theme] : s;
  return Object.fromEntries(LOOKS.elements.map((k) => [k, src[k] !== undefined ? src[k] : LOOKS.presets.defaut[k]]));   // (an element added since)
}
// the mode shown: the one chosen, the PC's when it follows it ("systeme": the page's prefers-color-scheme)
const DARK_PC = window.matchMedia ? window.matchMedia("(prefers-color-scheme: dark)") : null;
function shownMode(mode) { return mode === "systeme" ? (DARK_PC && DARK_PC.matches ? "sombre" : "clair") : mode; }
function lookOf(values, theme) {
  const mode = shownMode(values.mode);
  return { theme: theme || "", ...values, mode, light: mode === "clair", pcmode: values.mode === "systeme" };
}
function setLook(el, look) {
  for (const [k, v] of Object.entries(look)) if (v && v !== true) el.dataset[k] = v; else if (v === true) el.dataset[k] = "1"; else delete el.dataset[k];
}
function applyTheme(s) {
  const a = $("app"), values = lookValues(s, ""), help = { scale: s.scale, contrast: s.contrast ? "high" : "", focus: s.focus_ring ? "strong" : "" };
  setLook(a, lookOf(values, s.theme));
  Object.assign(a.dataset, { ...help, motion: s.reduce_motion ? "reduced" : "full" });
  // the game's own theme, when the player follows it: its page alone, the menu on the left in the player's
  const g = s.follow_game ? gameThemeOf() : null, main = document.querySelector(".mainc");
  if (main) {
    main.classList.toggle("dq", !!g);
    setLook(main, g ? { ...lookOf(LOOKS.presets[g], g), ...help } : Object.fromEntries(["theme", ...LOOKS.elements, "light", "pcmode", "scale", "contrast", "focus"].map((k) => [k, ""])));
  }
  const ms = $("mode-switch");                                   // (its name: the mode chosen)
  if (ms) { ms.dataset.tTitle = values.mode === "systeme" ? "look.mode.system" : values.mode === "sombre" ? "dark" : "light"; ms.title = t(ms.dataset.tTitle); ms.setAttribute("aria-label", ms.title); }
  if (APP.languages) document.fonts.ready.then(langWidth);      // (the font chosen: the longest name again)
  glRetint();
  screenLook();
}
// The theme shown, kept for the hub's own screens while it starts or reloads (hub/__main__.py's window, before the page;):
// its colours and font as the page computes them, once its transitions are over
let lookTimer = 0;
function screenLook() {
  clearTimeout(lookTimer);
  lookTimer = setTimeout(() => {
    const cs = getComputedStyle($("app")), probe = $("app").appendChild(Object.assign(document.createElement("i"), { hidden: true }));
    probe.style.color = "var(--accent)";
    const accent = getComputedStyle(probe).color;
    probe.remove();
    const pat = $("app").dataset.anim && $("app").dataset.anim !== "aucune" ? getComputedStyle($("app"), "::before") : cs;   // (a moving pattern: on its own layer)
    const d = $("app").dataset, attrs = Object.fromEntries(["theme", ...LOOKS.elements, "light", "pcmode"].filter((k) => d[k]).map((k) => [k, d[k]]));
    const look = { bg: cs.backgroundColor, page: pat.backgroundImage, size: pat.backgroundSize, text: cs.color, accent, font: cs.fontFamily, attrs };
    const was = JSON.stringify((APP.settings && APP.settings.screen) || {});
    if (JSON.stringify(look) !== was) api("set_screen_look", { look }).then((kept) => { APP.settings.screen = kept; }).catch(() => {});
  }, 1000);
}
// What is chosen with the keyboard or the gamepad read aloud (the setting "speak"), in the hub's language; a notice too.
function speak(text) {
  if (!APP.settings.speak || !text || !window.speechSynthesis) return;
  speechSynthesis.cancel();
  const u = new SpeechSynthesisUtterance(String(text).slice(0, 300));
  u.lang = LANG;
  speechSynthesis.speak(u);
}
document.addEventListener("focusin", (ev) => {
  const el = ev.target;
  if (!APP.settings.speak || !el || !el.getAttribute) return;
  const label = el.getAttribute("aria-label") || (el.labels && el.labels[0] && el.labels[0].innerText) || el.innerText || el.getAttribute("title") || el.getAttribute("placeholder") || el.value;
  const on = el.getAttribute("aria-pressed") === "true" || el.getAttribute("aria-checked") === "true" || el.getAttribute("aria-selected") === "true" || el.checked;
  speak((label || "").replace(/\s+/g, " ").trim() + (on ? " · " + t("a11y.on") : ""));
});
// Windows' voice typing in a text field (the setting "dictation"): a microphone beside the field chosen; a click starts it
// (Win+H, hub/library.py windows_assist), the field keeping its focus.
document.addEventListener("focusin", (ev) => {
  const el = ev.target, mic = $("dictate");
  const field = APP.settings.dictation && el.matches && el.matches("textarea, input[type=text], input[type=search], input:not([type])");
  if (!field) { if (mic && el !== mic) mic.hidden = true; return; }
  const r = el.getBoundingClientRect();
  mic.hidden = false; mic.style.left = Math.min(innerWidth - 48, r.right + 6) + "px"; mic.style.top = Math.max(4, r.top + r.height / 2 - 20) + "px";
  mic.onpointerdown = (e) => e.preventDefault();            // (the field keeps its focus: the voice types there)
  mic.onclick = () => { el.focus(); api("windows_assist", { what: "dictation" }).catch(() => {}); };
});

// The hub's language: the one chosen, else the one of the system when the hub has it (same language, then same
// family), else English.
function hubLanguage(chosen) {
  const codes = APP.languages.map((l) => l.code);
  if (chosen && codes.includes(chosen)) return chosen;
  for (const nav of navigator.languages || [navigator.language || "en"]) {
    const n = nav.toLowerCase();
    const hit = codes.find((c) => c === n) || codes.find((c) => c.slice(0, 2) === n.slice(0, 2) && (n.slice(0, 2) !== "zh" || (/tw|hk|hant/.test(n) ? c === "zh-tw" : c === "zh-cn")));
    if (hit) return hit;
  }
  return "en-us";
}

async function setLanguage(code) {
  LANG = hubLanguage(code);
  TEXTS = await api("ui_texts", { code: LANG });
  document.documentElement.lang = LANG.slice(0, 2);
  const dir = (APP.allLanguages.find((l) => l.code === LANG) || {}).dir;
  document.documentElement.dir = dir === "rtl" ? "rtl" : "ltr";
  localise(document);
  sideRender();
  langWidth();
}
// The language lists' buttons as wide as the longest name of the hub's own languages (with a percent): nothing moves from
// one language to another, nothing overflows.
function langWidth() {
  const b = document.createElement("span");
  b.className = "btn dd langdd"; b.style.cssText = "position:absolute;visibility:hidden;width:auto";
  b.innerHTML = `<span class="strong"></span><span class="pct">100 %</span><span class="caret">▾</span>`;
  $("app").appendChild(b);
  let w = 0;
  for (const l of APP.languages || []) { b.firstChild.textContent = langName(l.code); w = Math.max(w, b.offsetWidth); }
  b.remove();
  if (w) $("app").style.setProperty("--langw", Math.ceil(w) + 2 + "px");
}

function localise(root) {
  root.querySelectorAll("[data-t]").forEach((e) => (e.textContent = t(e.dataset.t)));
  root.querySelectorAll("[data-t-title]").forEach((e) => { e.title = t(e.dataset.tTitle); e.setAttribute("aria-label", e.title); });
  root.querySelectorAll("[data-t-label]").forEach((e) => e.setAttribute("aria-label", t(e.dataset.tLabel)));
}

async function saveSettings(changes) {
  APP.settings = await api("set_settings", changes);
  applyTheme(APP.settings);
  return APP.settings;
}

// The language a game starts in (its menus' too): the one chosen on its sheet, else the hub's language when the game has
// it, else English, else Japanese, else its first language.
function gameLanguage(key, codes) {
  const saved = (APP.settings.game_languages || {})[oneGame(key)];
  if (codes.includes(saved)) return saved;
  if (codes.includes(LANG)) return LANG;
  const same = codes.find((c) => c.slice(0, 2) === LANG.slice(0, 2));
  if (same) return same;
  return ["en-us", "ja-jp"].find((c) => codes.includes(c)) || codes[0];
}

// A language's name inside a sentence: lower case where the language writes it so ("Jouer en français").
const inSentence = (name) => (["fr-fr", "es-es", "it-it"].includes(LANG) ? name.charAt(0).toLowerCase() + name.slice(1) : name);
function langName(code) { const l = (APP.allLanguages || []).find((x) => x.code === code); return l ? l.native : code; }
// A date "1989-08" or "2014-08-07" in the hub's language.
function released(ymd) {
  if (!ymd) return "";
  const [y, m, d] = ymd.split("-").map(Number);
  const how = d ? { year: "numeric", month: "long", day: "numeric" } : m ? { year: "numeric", month: "long" } : { year: "numeric" };
  try { return new Intl.DateTimeFormat(LANG, how).format(new Date(y, (m || 1) - 1, d || 1)); } catch (e) { return ymd; }
}

// --- the footer: the buttons of the gamepad for what can be done now (the visible [data-pad] elements of the page) ---
const HINT_ORDER = ["A", "X", "Y", "START", "SELECT", "LB", "LT", "B"];
function refreshHints() {
  const el = $("hints");
  if (!$("app").dataset.pad) { el.innerHTML = ""; return; }
  const modalBox = document.querySelector(".modal");
  const scope = modalBox || $("view");
  const seen = new Map();
  scope.querySelectorAll("[data-pad]").forEach((b) => {
    const k = b.dataset.pad;
    if (seen.has(k) || b.disabled || b.offsetParent === null) return;
    seen.set(k, b.dataset.hint || b.innerText.trim());
  });
  if (!modalBox) {
    const v = APP.views[APP.current];
    for (const [k, label] of (v && v.hints ? v.hints() : [])) if (!seen.has(k)) seen.set(k, label);
    if (!seen.has("B") && APP.current !== "home") seen.set("B", t("key.back"));
  } else if (!seen.has("B")) seen.set("B", t("close"));
  const items = [...seen.entries()].sort((a, b) => HINT_ORDER.indexOf(a[0]) - HINT_ORDER.indexOf(b[0]));
  el.innerHTML = items.map(([k, label]) => `<span>${k === "LB" ? key("LB") + key("RB") : k === "LT" ? key("LT") + key("RT") : key(k)}${esc(label)}</span>`).join("") +
    `<span class="right">${key("up")}${esc(t("key.move"))}</span>`;
}
let hintTimer = null;

// --- views ---
const hashParts = () => location.hash.replace(/^#\/?/, "").split("/").filter(Boolean).map(decodeURIComponent);
// the view of an address: a game's page takes its two names, #/library alone is the first page
const viewOf = (parts) => { const v = APP.views[parts[0]]; return !v || (v === APP.views.gallery && parts.length < 3) ? "home" : v === APP.views.gallery ? "library" : parts[0]; };
function route() {
  const parts = hashParts(), name = viewOf(parts);
  const nav = ["home", "welcome"].includes(name) ? "library" : name === "library" ? "" : name, v = APP.views[name];
  if (APP.current !== name) { SIDE.can = null; SIDE.go = null; }        // (a tool's own games and clicks: its own)
  APP.current = name; APP.args = parts.slice(1);
  $("app").dataset.view = name;
  document.querySelectorAll(".modal").forEach((m) => m.remove());
  const changed = APP.shown !== name, first = APP.shown === undefined;
  APP.shown = name; APP.entered = changed;                       // (a page entered, not shown again: its places by default)
  // (another page: the one shown stays until it is all there, then the menu, the theme and the page change together, app.js hold)
  const lit = () => {
    document.querySelectorAll(".side .nav[data-nav]").forEach((a) => { if (a.dataset.nav === nav) a.setAttribute("aria-current", "page"); else a.removeAttribute("aria-current"); });
    applyTheme(APP.settings);
    sideRender(); jbShow();                                   // (as the view wants it: the translator's games; the player's what the page proposes)
  };
  const show = () => hold($("view"), () => { if (changed && !first) $("view").innerHTML = ""; whenShown(lit); return v.show(APP.args); });
  const turn = (APP.turn = (APP.turn || 0) + 1), showing = first ? show() : painted().then(() => (turn === APP.turn ? show() : null));
  Promise.resolve(showing).then(() => {                       // (a reload: what the view kept, once it is shown)
    const h1 = $("view").querySelector("h1"), at = document.activeElement;
    if (!first && h1 && APP.current === name && (at === document.body || at.closest(".side"))) { h1.tabIndex = -1; h1.focus({ preventScroll: true }); }     // (the page asked: the keyboard goes on from its title)
    const r = APP.resume;
    if (r && r.name === name && APP.views[APP.current] === v) { APP.resume = null; if (v.resume) v.resume(r); }
    moved();
  }).catch(() => {});
  return showing;
}

function go(hash) { if (location.hash === hash) route(); else location.hash = hash; }

// --- the hub reloaded (Ctrl+R in its console or its page): the page tells the hub where it is (its page, the
// hub's choices kept in the browser, what its view keeps: here(); with every ping, and when it moves), the hub started
// again gives it back once (resume). A page in the browser that loses the hub reloads itself when it finds it again. ---
function here() {
  const kept = {};
  try { for (let i = 0; i < localStorage.length; i++) { const k = localStorage.key(i); if (k.startsWith("hub.")) kept[k] = localStorage.getItem(k); } } catch (e) { /* (no storage) */ }
  const v = APP.views[APP.current];
  return { hash: location.hash, store: kept, view: v && v.here ? { name: APP.current, ...v.here() } : null };
}
let hereTimer = 0;
function moved() { clearTimeout(hereTimer); hereTimer = setTimeout(() => fetch("/api/here", { method: "POST", headers: { "X-Token": window.TOKEN, "Content-Type": "application/json" }, body: JSON.stringify(here()) }).catch(() => {}), 250); }
// Ctrl+R (or F5) in the page: the hub reloaded as from its console; without python -m hub, the page alone
document.addEventListener("keydown", (ev) => {
  if (!((ev.ctrlKey && !ev.altKey && ev.key.toLowerCase() === "r") || ev.key === "F5")) return;
  ev.preventDefault(); ev.stopPropagation();
  hubReload();
}, true);
function hubReload() {
  fetch("/api/hub_reload", { method: "POST", headers: { "X-Token": window.TOKEN, "Content-Type": "application/json" }, body: JSON.stringify(here()) })
    .then((r) => r.json()).then((r) => { if (!r || !r.ok || !r.result) { APP.busy = 0; location.reload(); } else hubScreen("launch.reloading"); }).catch(() => { APP.busy = 0; location.reload(); });
}
// A game's files added (refused: those that were not): the hub opens again by its loading screen, which prepares it (hub/install.py wanted); false: another task runs, at the next start then
async function gameAdded(refused) {
  if (APP.busy) return false;
  if (refused.length) { toast(t("refused", { why: refused.join(" · ") }), true); await new Promise((r) => setTimeout(r, 4000)); }      // (read before the page goes)
  hubReload();
  return true;
}
// (reloaded only once the hub is another one, started again: a ping lost while it was busy reloaded the page again and again)
function findHub(again) {
  fetch("/", { cache: "no-store" }).then((r) => (r.ok ? r.text() : Promise.reject())).then((page) => {
    if (!page.includes(`window.TOKEN = "${window.TOKEN}"`)) { APP.busy = 0; location.reload(); } else again();
  }).catch(() => setTimeout(() => findHub(again), 1000));
}
// The hub reloading, a game being launched: a screen of its own over the page, as its window
// shows while it starts (hub/__main__.py)
function hubScreen(key, words) {
  let el = $("hub-screen");
  if (!el) { el = document.createElement("div"); el.id = "hub-screen"; el.className = "hubscreen"; $("app").appendChild(el); }   // (in the theme's colours)
  el.innerHTML = (APP.bands || "") + loading(t(key, words));      // (its bands of covers, as the first one's)
}
// The page closed (its tab, its window): the hub told, and it closes a few seconds later unless a page comes back (a reload
// pings at once: the hub without a console closes cleanly with its page). A task running: asked first.
window.addEventListener("pagehide", () => { try { navigator.sendBeacon("/api/bye?t=" + encodeURIComponent(window.TOKEN)); } catch (e) { /* (nothing to tell) */ } });
window.addEventListener("beforeunload", (ev) => { if (APP.busy > 0) { ev.preventDefault(); ev.returnValue = ""; } });

// --- gamepad and keyboard: move between the elements, A / Enter confirms, B / Escape goes back ---
function focusables(scope) {
  return [...(scope || $("app")).querySelectorAll("button:not([disabled]), a[href], input, select, textarea, [tabindex='0']:not([role=region])")]
    .filter((e) => e.offsetParent !== null);
}

function moveFocus(dx, dy) {
  const modalBox = document.querySelector(".modal");
  const els = focusables(modalBox || undefined);
  if (!els.length) return;
  const cur = els.includes(document.activeElement) ? document.activeElement : null;
  if (!cur) { (document.querySelector("#view [data-first]") || els.find((e) => e.closest("#view")) || els[0]).focus(); return; }
  const r = cur.getBoundingClientRect(), cx = r.left + r.width / 2, cy = r.top + r.height / 2;
  let best = null, bd = Infinity;
  for (const e of els) {
    if (e === cur) continue;
    const q = e.getBoundingClientRect(), x = q.left + q.width / 2 - cx, y = q.top + q.height / 2 - cy;
    if (dx && (Math.sign(x) !== dx || Math.abs(x) < 4)) continue;
    if (dy && (Math.sign(y) !== dy || Math.abs(y) < 4)) continue;
    const d = (dx ? Math.abs(x) : Math.abs(y)) + 2.5 * (dx ? Math.abs(y) : Math.abs(x));
    if (d < bd) { bd = d; best = e; }
  }
  if (best) { best.focus(); best.scrollIntoView({ block: "nearest", inline: "nearest" }); }
}

// A line that scrolls sideways (.slide): the wheel over it, an arrow at the end where it goes on (the keyboard has its own: arrowList).
function slideRow(row) {
  const box = document.createElement("div");
  box.className = "slbox"; row.replaceWith(box); box.append(row);
  box.insertAdjacentHTML("beforeend", ["‹", "›"].map((c) => `<button type="button" class="slmore" tabindex="-1" aria-hidden="true">${c}</button>`).join(""));
  const more = [...box.querySelectorAll(".slmore")];
  more.forEach((b, i) => (b.onclick = () => row.scrollBy({ left: (i ? .8 : -.8) * row.clientWidth, behavior: "smooth" })));
  const ends = () => [row.scrollLeft > 1, row.scrollLeft + row.clientWidth < row.scrollWidth - 1].forEach((on, i) => { more[i].hidden = !on; row.style.setProperty(i ? "--r" : "--l", on ? "44px" : "0px"); });
  row.addEventListener("wheel", (ev) => { if (ev.deltaX || row.scrollWidth <= row.clientWidth) return; ev.preventDefault(); row.scrollLeft += ev.deltaY; }, { passive: false });
  row.addEventListener("scroll", ends);
  new ResizeObserver(ends).observe(row);
}

// A long list, a row of tabs (across: true) or a grid read from left to right, then down (across: "grid"), is one stop of the Tab key: the arrows,
// Home and End move in it (pick: what the one reached does, if anything).
function arrowList(box, sel, pick, across) {
  const rows = () => [...box.querySelectorAll(sel)], stop = (row) => rows().forEach((b) => (b.tabIndex = b === row ? 0 : -1));
  stop(box.querySelector(`${sel}:is([aria-pressed=true], [aria-selected=true], [aria-checked=true], [aria-current])`) || box.querySelector(sel));
  if (!box.dataset.arrows) {
    box.dataset.arrows = 1;
    box.addEventListener("focusin", (ev) => { const row = ev.target.closest(sel); if (row) stop(row); });
    const look = () => { if (!box._looks) box._looks = requestAnimationFrame(() => { box._looks = 0; glide(box, sel); }); };
    new MutationObserver(look).observe(box, { subtree: true, childList: true, attributes: true, attributeFilter: ["aria-pressed", "aria-selected", "aria-checked", "aria-current"] });
    look();
  }
  box.onkeydown = (ev) => {
    const list = rows(), i = list.indexOf(document.activeElement), line = { ArrowDown: 1, ArrowUp: -1 }[ev.key];
    let to = { [across ? "ArrowRight" : "ArrowDown"]: i + 1, [across ? "ArrowLeft" : "ArrowUp"]: i - 1, Home: 0, End: list.length - 1 }[ev.key];
    if (across === "grid" && line && i >= 0) {                      // (the row under or above: the one nearest to this one)
      const at = list.map((b) => b.getBoundingClientRect()), far = (k) => (at[k].top - at[i].top) * line;
      to = list.map((b, k) => k).filter((k) => far(k) > 1).sort((a, b) => far(a) - far(b) || Math.abs(at[a].left - at[i].left) - Math.abs(at[b].left - at[i].left))[0] ?? i;
    }
    if (i < 0 || to == null) return;
    ev.preventDefault(); ev.stopPropagation();
    const row = list[Math.max(0, Math.min(list.length - 1, to))];
    row.focus(); row.scrollIntoView({ block: "nearest" });
    if (pick) pick(row);
  };
}

function padAction(k) {
  const modalBox = document.querySelector(".modal");
  if (modalBox) {                                                   // a window over the page: only its own buttons
    const dirs = { up: [0, -1], down: [0, 1], left: [-1, 0], right: [1, 0] };
    if (dirs[k]) return moveFocus(...dirs[k]);
    if (k === "B") { const b = modalBox.querySelector("[data-act]"); if (b) b.click(); return; }
    if (k === "A") { const e = document.activeElement; if (e && modalBox.contains(e)) e.click(); return; }
    const el = modalBox.querySelector(`[data-pad="${k}"]`); if (el) el.click();
    return;
  }
  const v = APP.views[APP.current];
  if (v && v.pad && v.pad[k] && v.pad[k]() !== false) return;
  const dirs = { up: [0, -1], down: [0, 1], left: [-1, 0], right: [1, 0] };
  if (dirs[k]) return moveFocus(...dirs[k]);
  const el = [...document.querySelectorAll(`#view [data-pad="${k}"]`)].find((e) => !e.disabled && e.offsetParent !== null);
  if (el) { el.click(); return; }
  if (k === "A") { const e = document.activeElement; if (e && e !== document.body) e.click(); return; }
  if (k === "B" && APP.current !== "home") history.back();
}

const PAD = { prev: [], last: 0, type: null, server: null, serverOn: false, polling: false };
setInterval(padPoll, 50);
function padLoop(time) {
  const gp = currentPad();
  const type = gp ? padType(gp) : null;
  if (type !== PAD.type) { PAD.type = type; updatePad(); }
  if (gp) {
    const b = gp.buttons.map((x) => x.pressed), ax = gp.axes || [];
    const v = APP.views[APP.current];                                // the right stick: the view's own use (the library turns the box)
    if (v && v.stick && !document.querySelector(".modal") && (Math.abs(ax[2] || 0) > 0.2 || Math.abs(ax[3] || 0) > 0.2)) v.stick(ax[2] || 0, ax[3] || 0);
    b[12] = b[12] || ax[1] < -0.6; b[13] = b[13] || ax[1] > 0.6; b[14] = b[14] || ax[0] < -0.6; b[15] = b[15] || ax[0] > 0.6;
    const names = { ...PAD_COMMON, ...PAD_MAP[type] };
    b.forEach((p, i) => {
      const repeat = p && i >= 12 && time - PAD.last > 220;             // a direction held moves again
      if (names[i] && p && (!PAD.prev[i] || repeat)) { PAD.last = time; padAction(names[i]); }
    });
    PAD.prev = b;
  }
  // (each frame only while a gamepad drives the page in front; else 4 times a second, nothing running
  // for nothing behind a game)
  if (gp && document.hasFocus()) requestAnimationFrame(padLoop); else setTimeout(() => requestAnimationFrame(padLoop), 250);
}
// The page behind another window (a game, often): its endless animations paused (style.css [data-idle])
window.addEventListener("blur", () => { $("app").dataset.idle = "1"; });
window.addEventListener("focus", () => { delete $("app").dataset.idle; });

document.addEventListener("keydown", (ev) => {
  const typing = ["INPUT", "TEXTAREA", "SELECT"].includes(document.activeElement.tagName);
  if (ev.key === "Escape" && document.querySelector(".modal")) { ev.preventDefault(); padAction("B"); return; }
  const radio = ev.target.closest && ev.target.closest("[role=radiogroup]"), step = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[ev.key];
  if (radio && step) {                                       // (the choices of a group: the arrows go from one to the other)
    const all = [...radio.querySelectorAll("[role=radio]:not([disabled])")], i = all.indexOf(ev.target);
    if (i >= 0) { ev.preventDefault(); all[(i + step + all.length) % all.length].focus(); return; }
  }
  if (typing || (APP.current === "translation" && !document.querySelector(".modal"))) return;
  const keys = { Escape: "B", Backspace: "B", PageUp: "LB", PageDown: "RB" };      // (the arrows no longer move in the hub, Tab does)
  if (keys[ev.key]) { ev.preventDefault(); padAction(keys[ev.key]); }
});
window.addEventListener("gamepadconnected", updatePad);
window.addEventListener("gamepaddisconnected", updatePad);

// the markers follow their item when the window changes size or the fonts arrive
function replaceMarkers() {
  document.querySelectorAll(".marker").forEach((m) => {
    const box = m.parentElement, sel = box.querySelector(":scope > [aria-current=page], :scope > [aria-selected=true]");
    placeMarker(box, sel, "x", true);
  });
}
window.addEventListener("resize", () => { document.documentElement.style.setProperty("--dpr", devicePixelRatio); clearTimeout(APP.resizeTimer); APP.resizeTimer = setTimeout(replaceMarkers, 80); });
if (document.fonts) document.fonts.ready.then(replaceMarkers);
window.addEventListener("hashchange", () => {                // (another part of the page shown: its view's tab(), nothing read again)
  const parts = hashParts(), v = APP.views[parts[0]];
  if (v && viewOf(parts) === APP.current && v.tab && v.tab(parts.slice(1))) { document.querySelectorAll(".modal").forEach((m) => m.remove()); return; }
  route();
});
// --- nothing shown half drawn: the page once its fonts are there (at most 3 s: offline, the
// system's), a picture once loaded (an <img>; a picture of the hub's in a background: none until then) ---
function uiFonts() {
  if (!document.fonts) return Promise.resolve();
  const cs = getComputedStyle($("app")), families = [cs.getPropertyValue("--font"), cs.getPropertyValue("--title")];
  const jobs = families.flatMap((f) => ["400", "600", "700"].map((w) => document.fonts.load(`${w} 16px ${f}`).catch(() => {})));
  return atMost(Promise.all(jobs), 3000);
}
const LOADED = new Set();                                    // (the backgrounds' pictures loaded)
function pictures(el) {
  if (el.tagName === "IMG") { if (!el.complete) el.classList.add("coming"); return; }
  el.querySelectorAll("img").forEach((im) => { if (!im.complete) im.classList.add("coming"); });
  for (const b of [el, ...el.querySelectorAll("[style*='background-image']")]) {
    const url = ((b.getAttribute("style") || "").match(/background-image:\s*url\(['"]?(\/[^'")]+)/) || [])[1];
    if (!url || LOADED.has(url)) continue;
    b.classList.add("bgwait");
    const im = new Image();
    im.onload = im.onerror = () => { LOADED.add(url); document.querySelectorAll(".bgwait").forEach((x) => { if ((x.getAttribute("style") || "").includes(url)) x.classList.remove("bgwait"); }); };
    im.src = url;
  }
}
for (const now of ["load", "error"]) document.addEventListener(now, ({ target: im }) => {
  if (im.tagName !== "IMG") return;
  im.classList.remove("coming");
  if ((im.getAttribute("src") || "").startsWith("/gallery/")) picture(im.getAttribute("src"));      // (kept: shown again at once, never asked again)
}, true);

// --- the texts changed where they show: the edit mode, switched on and off by F4
//. On, a click on a text does nothing else: it opens that text (the texts whose words are under the
// pointer: when several have them, which one): the hub's (its pack in the hub's language, translation/packs/hub/ui/
// <code>.json; English: the source), the game's on its pages (its names in Bonus: its pack, through the workshop, the
// port's file too) or its port's (its settings' labels, its achievements: the port's language file). The change is
// saved at once and shows everywhere. Off, the hub is as usual. ---
const EDIT = { on: false, hover: null, more: {} };
// The game of the page (its sheet, its Bonus), whose texts and port's texts may show there.
function editGame() {
  if (["library", "bonus", "gallery"].includes(APP.current) && typeof GL !== "undefined" && GL.key) return GL.key;
  return APP.args.length >= 2 ? APP.args[0] + "/" + APP.args[1] : null;
}
async function editMore() {
  const game = editGame(), k = game + "|" + LANG;
  if (!game) return { game: {}, port: {} };
  if (!EDIT.more[k]) {
    const [platform, name] = game.split("/");
    EDIT.more[k] = await api("edit_texts", { platform, game: name, lang: LANG }).catch(() => ({ game: {}, port: {} }));
  }
  return EDIT.more[k];
}
function editMode(on) {                                     // (F4: no button, no notice; the text under the pointer outlined)
  EDIT.on = on;
  $("app").classList.toggle("editing", on);
  if (EDIT.hover) { EDIT.hover.classList.remove("edithover"); EDIT.hover = null; }
}
const editOwn = (el) => el && el.closest && el.closest(".editbox");
// The text under the pointer: the words of a text node (the pointer on its own letters), else an element's tooltip, label
// or placeholder.
function textAt(x, y) {
  const r = document.caretRangeFromPoint ? document.caretRangeFromPoint(x, y) : null;
  const node = r && r.startContainer;
  const el = document.elementFromPoint(x, y);
  if (node && node.nodeType === 3 && node.textContent.trim() && node.parentElement && el && el.contains(node.parentElement)) {
    const range = document.createRange();
    range.selectNodeContents(node);
    if ([...range.getClientRects()].some((b) => x >= b.left - 2 && x <= b.right + 2 && y >= b.top - 2 && y <= b.bottom + 2)) return { text: node.textContent.trim(), el: node.parentElement };
  }
  if (!el) return null;
  const own = [...el.childNodes].filter((n) => n.nodeType === 3).map((n) => n.textContent).join("").trim();
  const text = own || el.getAttribute("title") || el.getAttribute("aria-label") || el.getAttribute("placeholder") || el.innerText?.trim();
  return text ? { text, el } : null;
}
// The texts that show `text` ([{source, key, text}]): first those the page wrote so (SHOWN), then the same words, the same
// with its {values} or %s (the longest words first: a text of values only matches anything), or a part of it.
function editKeys(text, more) {
  const norm = (s) => String(s).replace(/\s+/g, " ").trim();
  const want = norm(text), written = [], exact = [], shaped = [], part = [];
  for (const k of [...(SHOWN.get(want) || [])].reverse()) written.push({ source: "hub", key: k, text: TEXTS[k] });
  const sources = [["hub", TEXTS], ["game", more.game || {}], ["port", more.port || {}]];
  for (const [source, texts] of sources) for (const [k, v] of Object.entries(texts)) {
    const s = norm(v), entry = { source, key: k, text: v };
    if (!s || (source === "hub" && written.some((e) => e.key === k))) continue;
    if (s === want) exact.push(entry);
    else if (/\{[^}]+\}|%[sd]/.test(s)) {
      const words = s.split(/\{[^}]+\}|%[sd]/), plain = words.join("").replace(/[\s:·.,()«»"'-]/g, "");
      const re = new RegExp("^" + words.map((x) => x.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")).join("(.+?)") + "$");
      if (plain.length >= 3 && re.test(want)) shaped.push({ ...entry, weight: plain.length });
    } else if (s.length >= 4 && want.includes(s)) part.push(entry);
  }
  shaped.sort((a, b) => b.weight - a.weight);
  part.sort((a, b) => b.text.length - a.text.length);
  return [...written, ...exact, ...shaped, ...part].slice(0, 8);
}
async function editText(found) {
  const more = await editMore(), own = found.el.closest("[data-own]");      // (data-own: the key of this thing alone, its name made from others' or from the game's)
  const keys = own ? [{ source: "hub", key: own.dataset.own, text: found.text }] : editKeys(found.text, more);
  if (!keys.length) { toast(t("edit.none"), true); return; }
  const name = (APP.languages.find((l) => l.code === LANG) || {}).name || LANG;
  const box = document.createElement("div");
  box.className = "modal";
  box.innerHTML = `<div class="modalbox panel editbox" role="dialog" aria-modal="true"><h2>${esc(t("edit.title"))}</h2>
    ${keys.length > 1 ? `<div class="editkeys" role="radiogroup" aria-label="${esc(t("edit.which"))}"><span class="muted small">${esc(t("edit.which"))}</span>${keys.map((e, i) =>
      `<label class="editkey"><input type="radio" name="editkey" value="${i}"${i ? "" : " checked"}><span class="strong">${esc(e.text)}</span><span class="muted small">${esc(t("edit.src." + e.source))} · ${esc(e.key)}</span></label>`).join("")}</div>` :
      `<span class="muted small">${esc(t("edit.src." + keys[0].source))} · ${esc(keys[0].key)}</span>`}
    <textarea class="input edittext" rows="3" data-first></textarea>
    <span class="muted small">${esc(t("edit.where", { language: name }))}</span>
    <div class="acts end"><button type="button" class="btn" data-act="close">${key("B")}${esc(t("cancel"))}</button><button type="button" class="btn btn-a" data-act="save">${esc(t("edit.save"))}</button></div></div>`;
  $("app").appendChild(box);
  const area = box.querySelector("textarea");
  const chosen = () => keys[+((box.querySelector("input[name=editkey]:checked") || {}).value || 0)];
  area.value = chosen().text;
  box.querySelectorAll("input[name=editkey]").forEach((r) => (r.onchange = () => { area.value = chosen().text; area.focus(); }));
  const close = () => box.remove();
  box.querySelector("[data-act=close]").onclick = close;
  box.onclick = (ev) => { if (ev.target === box) close(); };
  box.querySelector("[data-act=save]").onclick = async () => {
    const e = chosen(), text = area.value;
    if (text === e.text) { close(); return; }
    await api("edit_text", { source: e.source, game: editGame(), language: LANG, key: e.key, text });
    if (e.source === "hub") TEXTS[e.key] = text;
    else { EDIT.more = {}; if (typeof GL !== "undefined") GL.dataKey = null; }           // (the game's names and the port's texts read again)
    close();
    localise(document);
    const v = APP.views[APP.current];
    Promise.resolve(v.show(APP.args)).catch(() => {});             // (the page again, with the new text)
    if (EDIT.on) editMode(true);
    toast(t("edit.saved"));
  };
  area.focus(); area.select();
}
for (const type of ["pointerdown", "mousedown", "mouseup", "click", "dblclick", "contextmenu"]) {
  document.addEventListener(type, (ev) => {
    if (!EDIT.on || editOwn(ev.target) || document.querySelector(".editbox")) return;
    ev.preventDefault(); ev.stopPropagation();
    if (type === "click") { const found = textAt(ev.clientX, ev.clientY); if (found) editText(found); else toast(t("edit.none"), true); }
  }, true);
}
document.addEventListener("mousemove", (ev) => {
  if (!EDIT.on || document.querySelector(".editbox")) return;
  const found = editOwn(ev.target) ? null : textAt(ev.clientX, ev.clientY);
  const el = found && found.el;
  if (el === EDIT.hover) return;
  if (EDIT.hover) EDIT.hover.classList.remove("edithover");
  EDIT.hover = el || null;
  if (el) el.classList.add("edithover");
});
document.addEventListener("keydown", (ev) => {
  if (ev.key === "F4" && !ev.altKey) { ev.preventDefault(); editMode(!EDIT.on); }      // (Alt + F4 closes the window)
  else if (ev.key === "F1") { ev.preventDefault(); debugPanel(); }
  else if (ev.key === "Escape" && EDIT.on && !document.querySelector(".editbox, .modal")) editMode(false);
});
// The hub's debugger (F1; the ports' F1 shows their information): where the hub is and how, its look,
// the errors met since the page opened, the developer tools (its window's: WebView2's; the browser's: F12), its logs, all of it
// copied to send.
const ERRORS = [];
window.addEventListener("error", (ev) => ERRORS.push([Date.now(), String(ev.message || ev.error)]));
window.addEventListener("unhandledrejection", (ev) => ERRORS.push([Date.now(), String((ev.reason && ev.reason.message) || ev.reason)]));
async function debugPanel() {
  const old = document.querySelector(".modal.debug");
  if (old) { old.remove(); return; }
  APP.system = APP.system || await api("system").catch(() => null);
  const d = $("app").dataset, y = APP.system || {};
  const rows = [["upd.version", `${y.version || ""} · Python ${y.python || ""}`], ["debug.mode", window.MODE || "app"], ["debug.address", location.origin],
    ["debug.page", location.hash || "#/"], ["set.language", LANG], ["debug.look", ["theme", ...LOOKS.elements].map((k) => d[k]).filter(Boolean).join(" · ")],
    ["debug.window", `${innerWidth} × ${innerHeight} · ${devicePixelRatio}x`]];
  const report = rows.map(([k, v]) => `${t(k).replace(/ ?\{v\}/, "")}: ${v}`).join("\n") + "\n\n" + (ERRORS.slice(-30).map(([at, e]) => new Date(at).toLocaleTimeString(LANG) + " " + e).join("\n") || t("debug.noerrors"));
  const box = modal(`<h2 class="t h2">${esc(t("debug.title"))}</h2><table class="simple">${rows.map(([k, v]) => `<tr><td class="strong">${esc(t(k).replace(/ ?\{v\}/, ""))}</td><td class="muted small">${esc(v)}</td></tr>`).join("")}</table>
    <h3 class="lbl">${esc(t("debug.errors"))}</h3><pre class="debugerr">${esc(ERRORS.slice(-30).map(([at, e]) => new Date(at).toLocaleTimeString(LANG) + "  " + e).join("\n") || t("debug.noerrors"))}</pre>
    <div class="acts"><button type="button" class="btn small" id="dbg-tools">${esc(t("debug.devtools"))}</button><button type="button" class="btn small" id="dbg-log">${esc(t("debug.log"))}</button>
    <button type="button" class="btn small" id="dbg-copy">${esc(t("debug.copy"))}</button></div>`, "wide debug");
  box.querySelector("#dbg-tools").onclick = async () => { if (!(await api("devtools").catch(() => false))) toast(t("debug.f12")); };
  box.querySelector("#dbg-log").onclick = () => api("open_folder", { path: y.data + "/logs" }).catch(() => {});
  box.querySelector("#dbg-copy").onclick = async () => { try { await navigator.clipboard.writeText(report); toast(t("debug.copied")); } catch (e) { toast(e.message, true); } };
}

window.addEventListener("DOMContentLoaded", async () => {
  new MutationObserver((list) => { for (const m of list) for (const n of m.addedNodes) if (n.nodeType === 1) pictures(n); })
    .observe($("app"), { childList: true, subtree: true });
  [APP.settings, APP.languages, APP.allLanguages, SIDE.lib, LOOKS] = await Promise.all([api("settings"), api("ui_languages"), api("languages"), api("library"),
    fetch("/themes.json").then((r) => r.json())]);
  THEMES = Object.keys(LOOKS.presets);
  applyTheme(APP.settings);
  await Promise.all([setLanguage(APP.settings.language), uiFonts()]);
  $("find-open").onclick = findOpen;
  $("mode-switch").onclick = modeSwitch;
  if (DARK_PC) DARK_PC.addEventListener("change", () => {      // (the PC's mode changed: followed at once, Appearance too)
    if (lookValues(APP.settings, "").mode !== "systeme") return;
    applyTheme(APP.settings);
    if (APP.current === "settings") route();
  });
  new MutationObserver(() => { clearTimeout(hintTimer); hintTimer = setTimeout(refreshHints, 60); }).observe($("app"), { childList: true, subtree: true, attributes: true, attributeFilter: ["disabled"] });
  const back = await api("resume");                          // (after a reload: where the page was)
  if (back) { for (const [k, v] of Object.entries(back.store || {})) store(k, v); APP.resume = back.view; }
  route().catch(() => {}).finally(() => { const b = $("hub-boot"); if (b) { APP.bands = (b.querySelector(".bands") || {}).outerHTML || ""; b.remove(); } });     // (the hub's first page all there: its screen gone)
  $("app").classList.remove("booting");
  let lost = false;                                         // (the hub reloaded or closed: its page waits for it)
  const ping = () => fetch("/api/ping", { method: "POST", headers: { "X-Token": window.TOKEN, "Content-Type": "application/json" }, body: JSON.stringify(here()) })
    .then((r) => r.json()).then((d) => { if (d.ok && d.result && d.result.stale) notice("hub.restart"); if (d.ok && d.result && d.result.goto) go(d.result.goto); PAD.serverOn = !!(d.ok && d.result && d.result.pad);
      const playing = !!(d.ok && d.result && d.result.playing); if (APP.playing && !playing && APP.current === "home") route(); APP.playing = playing; })       // (a game closed: the last game, its progress)
    .catch(() => { if (!lost) { lost = true; findHub(() => { lost = false; }); } });
  ping(); setInterval(ping, 3000);
  window.addEventListener("focus", ping);                   // (back in front, as a port's achievement card brings it: where it asked at once)
  requestAnimationFrame(padLoop);
});
