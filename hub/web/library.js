// The sheet of a game, the library's "Play" tab (Sylfried, 2026-11-29: the library and Bonus one page, gallery.js;
// #/library/<platform>/<game>[/<section>]): its box in 3D, its title and description, play with its game mode and language
// beside it (2026-12-05), export the patched game, extract the saves, its videos and pictures in a carousel under them; its
// sections (display and sound settings of the port, controls, files, phone) tabs of their own (2026-12-02). A game with several versions (the original Japanese
// one, the English one) shows the version of the language chosen.
"use strict";

const LIB = { data: null, platform: null, focus: {}, info: {}, turn: { rx: -8, ry: 28 }, zoom: 1, pan: [0, 0], zoomKey: null, shownKey: null, shownVersion: null,
  vmuted: true, frames: {} };                               // (the videos without their sound until it is asked: Sylfried, 2026-12-06)
const art = (key, file) => `/art/${key}/${encodeURIComponent(file)}`;
const VIDEO_VOLUME = 0.5;                                  // the videos' volume by default: half (Sylfried, 2026-11-27)
// line icons; the speaker (with its waves, or crossed out: the sound cut) of the videos and of the ports' volumes
const lineIcon = (d, n = 22) => `<svg viewBox="0 0 24 24" width="${n}" height="${n}" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${d}</svg>`;
const speakerIcon = (on, n = 22) => lineIcon('<path d="M4 9h4l5-4v14l-5-4H4z"/>' + (on ? '<path d="M16.5 8.5a5 5 0 0 1 0 7M19 6a8.5 8.5 0 0 1 0 12"/>' : '<path d="M17 9l5 6M22 9l-5 6"/>'), n);
const STATUS_DOT = { playable: "var(--accent)", files: "var(--muted)", source: "var(--text)", soon: "var(--line)" };

function shortPlatform(p) {
  return p.short || p.name;                                   // the catalogue's short name of the platform (tabs)
}

// --- the box in 3D: the real box of the version shown, else of its platform (games/catalog.json, millimetres), its six
// faces cut from the player's net picture (the box laid flat, docs in data/artwork), else its front from the box art;
// the mouse or the right stick turns it. Net layouts: "full" back | spine | front | side with the top above and the
// bottom below the front ((2w + 2d) x (h + 2d)); "sleeve" back | spine | front, as a case's sleeve (2w + d) x h. ---
const NET_FACES = {
  full: (w, h, d) => ({ size: [2 * w + 2 * d, h + 2 * d], back: [0, d], left: [w, d], front: [w + d, d], right: [2 * w + d, d], top: [w + d, 0], bottom: [w + d, d + h] }),
  sleeve: (w, h, d) => ({ size: [2 * w + d, h], back: [0, 0], left: [w, 0], front: [w + d, 0] }),
};
const netSizes = {};
function netLayout(url, w, h, d) {
  const size = netSizes[url];
  if (!size) return null;
  const r = Math.log(size[0] / size[1]);
  const fit = (k) => Math.abs(r - Math.log(NET_FACES[k](w, h, d).size[0] / NET_FACES[k](w, h, d).size[1]));
  return fit("full") <= fit("sleeve") ? "full" : "sleeve";
}
function loadNet(url) {
  if (netSizes[url]) return Promise.resolve();
  return new Promise((res) => { const im = new Image(); im.onload = () => { netSizes[url] = [im.naturalWidth, im.naturalHeight]; res(); }; im.onerror = res; im.src = url; });
}

// A picture of a game for the language shown: its own (cover.fr-fr: the box of its country), its version's (cover.ja),
// else the nearest language's (an Asian language: the Japanese one; another: the English one), else the game's (cover).
// A language's own pictures are named by its version when it is that version's first language (cover.ja), none when it
// is the main version's first one (cover).
const mainVersion = (g) => g.main_version || ((g.versions || []).find((v) => !v.original) || {}).id || "";
const ASIAN = /^(ja|ko|zh|th|vi|id|ms|tl|hi|bn)-/;
function picTags(g, version, lang) {
  const main = mainVersion(g), vs = g.versions || [];
  const own = (code) => {
    const v = vs.find((x) => x.languages.includes(code));
    if (v && v.languages[0] === code) return v.id === main || !v.id ? "" : "." + v.id;
    return "." + code;
  };
  const tags = [];
  if (lang) tags.push(own(lang));
  if (version && version !== main) tags.push("." + version);
  tags.push(own(lang && ASIAN.test(lang) ? "ja-jp" : "en-us"), "");
  return [...new Set(tags)];
}
// {url, rank}: the picture and how near the language it is (0: the language's own)
function picOf(g, kind, version, lang) {
  const tags = picTags(g, version, lang);
  for (let i = 0; i < tags.length; i++) { const a = g.artwork[kind + tags[i]]; if (a) return { url: art(g.key, a), rank: i }; }
  return { url: "", rank: 99 };
}
const pic = (g, kind, version, lang) => picOf(g, kind, version, lang).url;
// the language whose picture is used in place of the language's own: the one of the tag found
function nearestLang(g, version, lang, kind) {
  const tags = picTags(g, version, lang), tag = tags.find((x) => g.artwork[kind + x]);
  if (tag === undefined) return lang;
  if (tag.length > 3 && tag.includes("-")) return tag.slice(1);                         // .fr-fr: that language
  const v = (g.versions || []).find((x) => (tag ? "." + x.id === tag : x.id === mainVersion(g) || !x.id));
  return v ? v.languages[0] : lang;
}

// A close-up's movement: the element goes from where it was to where it is after change(), growing or shrinking
// (no movement when the animations are reduced); a shade fades out before it goes.
function zoomMove(el, change) {
  const a = el.getBoundingClientRect();
  change();
  const b = el.getBoundingClientRect();
  if ($("app").dataset.motion === "reduced" || !a.width || !b.width) return;
  const k = Math.min(a.width / b.width, a.height / b.height);
  const dx = a.left + a.width / 2 - (b.left + b.width / 2), dy = a.top + a.height / 2 - (b.top + b.height / 2);
  el.animate([{ transform: `translate(${dx}px, ${dy}px) scale(${k})` }, { transform: "none" }], { duration: 380, easing: "cubic-bezier(.22, .8, .24, 1)" });
}
function fadeOut(el) {
  if ($("app").dataset.motion === "reduced") { el.remove(); return; }
  el.style.pointerEvents = "none";
  el.animate([{ opacity: 1 }, { opacity: 0 }], { duration: 280, easing: "ease-out" }).onfinish = () => el.remove();
}

// The box of the version shown: its own (the Famicom's landscape boxes), else the game's, else the platform's.
const boxOf = (p, g, versions, version) => ((versions || []).find((v) => v.id === version) || {}).box || g.box || p.box;

// The colour of the faces a net leaves plain (top, bottom, sides): one plain colour, as the real boxes of the platform
// (the catalogue's edge: a case's plastic, a cardboard box's usual flaps); the text on it in black or white.
const inkOn = (hex) => { const n = parseInt(hex.slice(1), 16); return ((n >> 16) * 299 + ((n >> 8) & 255) * 587 + (n & 255) * 114) / 1000 > 140 ? "#111" : "#f2f2f2"; };

function box3d(g, box, scale, version, off, edge, material, lang) {
  const [w, h, d] = (box || [130, 180, 14]);
  const px = (v) => Math.round(v * scale) + "px";
  off = off ? " off" : "";
  const front = picOf(g, "cover", version, lang), cover = front.url;
  if (!d) {                                                         // a phone game: a flat tile
    const tile = cover || pic(g, "icon", version, lang);
    return `<div class="cube flat${off}" style="width:${px(w)}; height:${px(h)}"><div class="face front" style="width:${px(w)}; height:${px(h)}; ${tile ? `background-image:url('${tile}')` : ""}">${tile ? "" : `<span class="t mark">${esc(g.mark)}</span>`}</div></div>`;
  }
  const whole = picOf(g, "net", version, lang), net = whole.rank <= front.rank ? whole.url : "";   // (a nearer box art wins over a farther net)
  const layout = net && netLayout(net, w, h, d);
  const at = layout ? NET_FACES[layout](w, h, d) : null;
  const faces = { front: [w, h, `translateZ(${px(d / 2)})`], back: [w, h, `rotateY(180deg) translateZ(${px(d / 2)})`],
    left: [d, h, `rotateY(-90deg) translateZ(${px(w / 2)})`], right: [d, h, `rotateY(90deg) translateZ(${px(w / 2)})`],
    top: [w, d, `rotateX(90deg) translateZ(${px(h / 2)})`], bottom: [w, d, `rotateX(-90deg) translateZ(${px(h / 2)})`] };
  const inner = Object.entries(faces).map(([name, [fw, fh, tr]]) => {
    let bg = "", content = "";
    if (at && at[name]) bg = `background-image:url('${net}'); background-size:${px(at.size[0])} ${px(at.size[1])}; background-position:-${px(at[name][0])} -${px(at[name][1])};`;
    else if (name === "front" && cover) bg = `background-image:url('${cover}'); background-size:cover;`;
    else if (name === "front") content = `<span class="t mark">${esc(g.mark)}</span>`;
    if (!bg && edge && name !== "front" && name !== "back") bg = `background-color:${edge};`;           // the plain edges
    if (name === "left" && !bg.includes("url(")) content = `<span class="t spine"${edge ? ` style="color:${inkOn(edge)}"` : ""}>${esc(g.title)}</span>`;
    else if (name === "back" && !bg) content = `<span class="t mark small-mark">${esc(g.mark)}</span>`;
    return `<div class="face ${name}" style="width:${px(fw)}; height:${px(fh)}; margin:-${px(fh / 2)} 0 0 -${px(fw / 2)}; transform:${tr}; ${bg}">${content}</div>`;
  }).join("");
  return `<div class="cube${off}${material ? " " + material : ""}" style="width:${px(w)}; height:${px(h)}">${inner}</div>`;
}

// How far a language is translated, in a language list: 100 % in its own colour.
const pctCls = (p) => (p == null ? "" : p >= 100 ? "pct done" : "pct");
const pctTag = (p) => (p == null ? "" : `<span class="${pctCls(p)}">${p} %</span>`);

async function gameInfo(key, fresh) {
  if (fresh || !LIB.info[key]) LIB.info[key] = await api("game", { platform: key.split("/")[0], game: key.split("/")[1] });
  return LIB.info[key];
}

// (the game set up and launched: a ring on its button until its window shows, Sylfried, 2026-12-02; no window over the page)
async function playGame(key, language, btn) {
  const v = $("vid"); if (v) v.pause();
  const ring = btn && document.createElement("span");
  if (btn) { ring.className = "jspin"; ring.setAttribute("aria-hidden", "true"); btn.append(ring); btn.disabled = true; btn.setAttribute("aria-busy", "true"); }
  try {
    await runJob("play", { game: key, code: language }, t("play.in", { lang: inSentence(langName(language)) }), true, true, !!btn);
    APP.settings = await api("settings");
    toast(t("launched"));
  } catch (e) {
    if (!btn) throw e;
    toast(e.message, true);
  } finally {
    if (btn) { ring.remove(); btn.disabled = false; btn.removeAttribute("aria-busy"); }
  }
}

async function provideFiles(g, version) {
  const [platform, game] = g.key.split("/");
  const r = await api("import_files", { platform, game, version, title: t("provide") });
  if (r.imported.length) toast(t("imported", { names: r.imported.join(", ") }));
  if (r.refused.length) toast(t("refused", { why: r.refused.join(" · ") }), true);
  return r.imported.length > 0;
}

// The Famicom's games are played in their own language only (Sylfried, 2026-11-29: no room in them for other letters): no
// language to choose, no patch.
const ONE_LANGUAGE = new Set(["famicom"]);

// The version of a game that a language plays: the version that has it, else the main one (the patch goes on it).
function versionOf(info, code) {
  const L = info.languages.find((l) => l.code === code);
  return info.versions.find((v) => v.id === (L ? L.version : info.main_version)) || info.versions[0];
}

// The main button of a game for a language: play it, give the file of its version, or nothing yet.
function mainAction(g, info, code) {
  if (!info) return !g.importable || (g.provided && !g.port) ? { label: t("soon"), disabled: true } : !g.provided ? { label: t("provide"), act: "provide" } : { label: t("play"), act: "play" };
  const v = versionOf(info, code), L = info.languages.find((l) => l.code === code) || {};
  const main = info.versions.find((x) => x.id === info.main_version) || v;
  const needs = L.kind === "version" ? v : main;              // a translation plays on the main version
  if (!info.importable || !info.port) return { label: t("soon"), disabled: true };
  if (!needs.provided) return { label: t("provide"), act: "provide", version: needs.id };
  if (!needs.port) return { label: t("soon"), disabled: true };
  return { label: t("play"), act: "play" };
}

// The sections of a game's sheet, in order: [id, label] of those it has.
function sheetTabs(g) {
  const tabs = [];
  if (g.port) tabs.push(["settings", t("nav.settings")]);      // (display, sound and controls in one tab, as the hub's settings: 2026-12-07)
  tabs.push(["files", t("manage")]);
  return tabs;
}

// A port's setting as a row of its sheet (a slider, a list; a volume's mute button beside it, Sylfried, 2026-11-30), and its
// changes written into the port's file
function settingRow(it) {
  let ctl;
  const pick = (v) => JSON.stringify(v) === JSON.stringify(it.value);
  if (it.kind === "toggle") {                                  // (as the hub's switches)
    ctl = `<button type="button" role="switch" class="switch" aria-checked="${pick(it.values[1])}" data-toggle="${esc(it.key)}" aria-label="${esc(it.label)}"><span></span></button>`;
  } else if (it.kind === "choice" && it.values.length <= 3) {   // (a few: side by side, as the hub's; more: a list)
    ctl = `<span class="seg" role="radiogroup" aria-label="${esc(it.label)}">${it.values.map((v, i) => `<button type="button" role="radio" aria-checked="${pick(v)}" aria-pressed="${pick(v)}" data-choice="${esc(it.key)}" data-value='${esc(JSON.stringify(v))}'>${esc(it.names[i])}</button>`).join("")}</span>`;
  } else if (it.kind === "slider") {
    const scale = it.values[1] <= 2 ? 100 : 1, pct = scale === 100 || it.values[1] === 100;      // (a percentage: 0 to 1, or 0 to 100)
    ctl = `<span class="slider"><input type="range" min="${it.values[0] * scale}" max="${it.values[1] * scale}" step="${scale === 100 ? 5 : 1}" value="${it.value * scale}" data-set="${esc(it.key)}" data-scale="${scale}" data-pct="${pct ? 1 : ""}"><span class="muted small">${Math.round(it.value * scale)}${pct ? " %" : ""}</span></span>`;
  } else {                                                    // (a list, as the hub's lists)
    const i = Math.max(0, it.values.findIndex(pick));
    ctl = `<button type="button" class="btn dd" data-list="${esc(it.key)}" aria-haspopup="listbox" aria-label="${esc(it.label)}"><span class="strong">${esc(it.names[i])}</span><span class="caret">▾</span></button>`;
  }
  const mute = it.mute ? `<button type="button" class="btn small ghost pmute" data-mute="${esc(it.mute.key)}" aria-pressed="${!it.mute.on}" title="${esc(t(it.mute.on ? "video.sound.off" : "video.sound.on"))}">${speakerIcon(it.mute.on, 18)}</button>` : "";
  return `<div class="srow pset${it.mute && !it.mute.on ? " muted-row" : ""}"><span class="srowl"><span class="strong">${esc(it.label)}</span></span><span class="pctl">${ctl}${mute}</span></div>`;
}
function bindSettings(box, g, items) {
  box.querySelectorAll("[data-mute]").forEach((b) => (b.onclick = async () => {
    const it = items.find((x) => x.mute && x.mute.key === b.dataset.mute), on = !it.mute.on;
    try { await api("set_port_setting", { game: g.key, key: it.mute.key, value: on }); } catch (e) { toast(e.message, true); return; }
    it.mute.on = on;
    b.setAttribute("aria-pressed", !on); b.title = t(on ? "video.sound.off" : "video.sound.on"); b.innerHTML = speakerIcon(on, 18);
    b.closest(".pset").classList.toggle("muted-row", !on);
    toast(t("saved"));
  }));
  const save = async (key, value) => {
    try { await api("set_port_setting", { game: g.key, key, value }); } catch (e) { toast(e.message, true); return false; }
    for (const it of items) if (it.key === key) it.value = value;                         // (kept as changed)
    toast(t("saved"));
    return true;
  };
  box.querySelectorAll("[data-toggle]").forEach((b) => (b.onclick = async () => {
    const it = items.find((x) => x.key === b.dataset.toggle), on = b.getAttribute("aria-checked") !== "true";
    if (await save(it.key, it.values[on ? 1 : 0])) b.setAttribute("aria-checked", on);
  }));
  box.querySelectorAll("[data-choice]").forEach((b) => (b.onclick = async () => {
    if (!(await save(b.dataset.choice, JSON.parse(b.dataset.value)))) return;
    b.parentElement.querySelectorAll("button").forEach((x) => { const on = x === b; x.setAttribute("aria-checked", on); x.setAttribute("aria-pressed", on); });
  }));
  box.querySelectorAll("[data-list]").forEach((b) => (b.onclick = () => {
    const it = items.find((x) => x.key === b.dataset.list);
    dropdown(b, it.values.map((v, i) => ({ value: JSON.stringify(v), label: it.names[i] })), JSON.stringify(it.value), async (v) => {
      if (await save(it.key, JSON.parse(v))) b.querySelector(".strong").textContent = it.names[it.values.findIndex((x) => JSON.stringify(x) === v)];
      b.focus();
    });
  }));
  box.querySelectorAll("[data-set]").forEach((el) => (el.onchange = async () => {
    const value = el.type === "range" ? +el.value / +el.dataset.scale : JSON.parse(el.value);
    try { await api("set_port_setting", { game: g.key, key: el.dataset.set, value }); } catch (e) { toast(e.message, true); return; }
    for (const it of items) if (it.key === el.dataset.set) it.value = value;             // (kept as changed)
    if (el.type === "range") el.nextElementSibling.textContent = Math.round(+el.value) + (el.dataset.pct ? " %" : "");
    toast(t("saved"));
  }));
}
// A key pressed in the page -> its name for the ports (pyglet's: letters as the keyboard's layout gives them, A to Z; the
// digits, the numeric keypad, the other keys by their place)
const PYGLET_CODES = { Space: "SPACE", Backspace: "BACKSPACE", Enter: "RETURN", NumpadEnter: "ENTER", Tab: "TAB", ShiftLeft: "LSHIFT", ShiftRight: "RSHIFT",
  ControlLeft: "LCTRL", ControlRight: "RCTRL", AltLeft: "LALT", AltRight: "RALT", ArrowUp: "UP", ArrowDown: "DOWN", ArrowLeft: "LEFT", ArrowRight: "RIGHT",
  Delete: "DELETE", Insert: "INSERT", Home: "HOME", End: "END", PageUp: "PAGEUP", PageDown: "PAGEDOWN", CapsLock: "CAPSLOCK",
  NumpadAdd: "NUM_ADD", NumpadSubtract: "NUM_SUBTRACT", NumpadMultiply: "NUM_MULTIPLY", NumpadDivide: "NUM_DIVIDE", NumpadDecimal: "NUM_DECIMAL" };
const PYGLET_CHARS = { ",": "COMMA", ".": "PERIOD", ";": "SEMICOLON", ":": "COLON", "!": "EXCLAMATION", "-": "MINUS", "+": "PLUS", "=": "EQUAL", "/": "SLASH",
  "\\": "BACKSLASH", "*": "ASTERISK", "'": "APOSTROPHE", "[": "BRACKETLEFT", "]": "BRACKETRIGHT", "`": "GRAVE", "<": "LESS", ">": "GREATER", "?": "QUESTION", "$": "DOLLAR" };
function pygletKey(ev) {
  if (PYGLET_CODES[ev.code]) return PYGLET_CODES[ev.code];
  let m = /^Digit(\d)$/.exec(ev.code);
  if (m) return "_" + m[1];
  m = /^Numpad(\d)$/.exec(ev.code);
  if (m) return "NUM_" + m[1];
  m = /^F(\d{1,2})$/.exec(ev.code);
  if (m) return ev.code;
  if (/^[a-z]$/i.test(ev.key)) return ev.key.toUpperCase();
  return PYGLET_CHARS[ev.key] || null;
}

// The title of a game in the list: the version of the language chosen for it, when it is one of its versions.
function listTitle(x) {
  const code = (APP.settings.game_languages || {})[x.key];
  const v = (x.versions || []).find((v) => v.languages.includes(code));
  return v ? v.title : x.title;
}

window.addEventListener("keydown", (ev) => {                           // a close-up first: Escape, the arrows of a video
  const video = LIB.vmode && document.querySelector("#media.big"), box = LIB.big && document.querySelector("#boxarea.big");
  if (ev.key === "Escape" && (video || box)) { ev.preventDefault(); ev.stopPropagation(); if (video) SHEET.videoMode(0); else SHEET.closeUp(false); }
  else if (video && (ev.key === "ArrowLeft" || ev.key === "ArrowRight")) { ev.preventDefault(); ev.stopPropagation(); LIB.videoStep(ev.key === "ArrowRight" ? 1 : -1); }
}, true);
window.addEventListener("resize", () => SHEET.fitVideo && SHEET.fitVideo());
window.addEventListener("hashchange", () => { if (LIB.big) SHEET.closeUp(false); stopVideo(); });   // (another page: no close-up left over it, no video)
// A picture of a video for its thumbnail (a fifth of the way in, at most 30 s), read once per video and page.
function videoFrame(url) {
  return (LIB.frames[url] ||= new Promise((done) => {
    const v = document.createElement("video");
    v.muted = true; v.preload = "metadata";
    v.onloadedmetadata = () => { v.currentTime = Math.min((v.duration || 0) * 0.2, 30); };
    v.onseeked = () => {
      const c = document.createElement("canvas");
      c.width = 224; c.height = Math.round(224 * v.videoHeight / v.videoWidth) || 126;
      c.getContext("2d").drawImage(v, 0, 0, c.width, c.height);
      done(c.toDataURL("image/jpeg", 0.75));
      v.removeAttribute("src"); v.load();
    };
    v.onerror = () => done(null);
    v.src = url;
  }));
}
// The video of the sheet shown and no other (Sylfried, 2026-11-27): the one of a sheet that went is stopped for good.
function stopVideo() {
  clearTimeout(LIB.slideTimer);
  const v = LIB.video;
  LIB.video = null;
  if (!v) return;
  v.onended = v.onplay = v.onpause = null;
  v.pause(); v.removeAttribute("src"); v.load();
}

const SHEET = {
  // The right stick turns the box (unless the boxes are frozen).
  stick(x, y) {
    if (APP.settings.box_fixed) return;
    LIB.turn.ry += x * 4; LIB.turn.rx = Math.max(-70, Math.min(70, LIB.turn.rx - y * 3));
    this.turnBox();
  },
  // What the sheet shows read before it shows (Sylfried, 2026-11-29: in one block): the game's state, its box's net
  // picture, its port's settings.
  async prepare(key) {
    const info = await gameInfo(key);
    const code = gameLanguage(info.key, info.languages.map((l) => l.code)), net = pic(info, "net", versionOf(info, code).id, code);
    await Promise.all([net ? loadNet(net) : null, info.port ? this.portData(info).catch(() => null) : null]);
    return info;
  },
  portData(g) {                                            // (read once a game and language; changed here, kept so)
    LIB.ports = LIB.ports || {};
    const k = g.key + "|" + LANG;
    if (!LIB.ports[k]) LIB.ports[k] = api("port_settings", { game: g.key, language: LANG }).catch((e) => { delete LIB.ports[k]; throw e; });
    return LIB.ports[k];
  },
  // The game shown: the library's (gallery.js glPlay sets LIB.platform and LIB.focus).
  selected() {
    const p = LIB.data.platforms.find((x) => x.id === LIB.platform) || LIB.data.platforms[0];
    const fi = Math.max(0, Math.min(LIB.focus[p.id] || 0, p.games.length - 1));
    return { p, fi, g: { ...p.games[fi], platform_id: p.id } };
  },
  // The sheet: its frame at once (always the same places), then the game's own state.
  sheet(animate, dir) {
    const { g } = this.selected();
    if (LIB.big) this.closeUp(false);
    stopVideo();
    // the sheet (Sylfried, 2026-12-03; 2026-12-05): the box on the left; its title, details, description, then Play with its
    // game mode and language joined to it, the other actions under them; its videos and pictures in a carousel below
    $("sheet").innerHTML = `<div class="sheet-hero" id="hero">
        <div class="boxarea sk-empty" id="boxarea"></div>
        <div class="sheet-head">
          <div class="titlebox" id="titlebox"></div>
          <div class="playopts" id="playopts"${g.port ? "" : " hidden"}>${g.port ? `<div class="playfacts">${'<span><span class="sk sk-word">&nbsp;</span></span>'.repeat(3)}</div>` : ""}</div>
          <div class="about sk-wait" id="about"></div>
          <div class="playbar" role="group" aria-label="${esc(t("play"))}">
            <button type="button" class="btn btn-a" id="main" data-pad="A" disabled><span class="cur">▶</span>${key("A")}<span id="main-l">${esc(t("play"))}</span></button>
            <div id="gl-mode" class="playsel"${g.port ? "" : " hidden"}>${g.port ? '<span class="btn dd skdd skmode"><span class="sk sk-word">&nbsp;</span></span>' : ""}</div><div class="langrow playsel" id="langrow"><span class="btn dd skdd sklang"><span class="sk sk-word">&nbsp;</span></span></div>
          </div>
          <div class="acts mainrow">
            ${ONE_LANGUAGE.has(g.platform_id) ? "" : `<button type="button" class="btn small" id="export" data-pad="X" disabled>${key("X")}<span id="export-l">${esc(t(g.platform_id === "mobile" ? "export.apks" : "rom.patch"))}</span></button>`}
            <button type="button" class="btn small" id="saves-out" data-pad="START" ${g.port ? "" : "disabled"}>${key("START")}<span>${esc(t("saves.extract"))}</span></button>
          </div>
        </div>
      </div>
      <section class="carousel" id="carousel" aria-label="${esc(t("media.carousel"))}"><div class="media sk-wait${store("hub.media." + g.key) === "1" ? "" : " none"}" id="media"></div><div class="cthumbs" id="cthumbs"></div></section>`;
    if (animate) animateIn($("sheet"), dir || 0);
    $("sheet").classList.add("loading");                     // (until the game's own state is there)
    LIB.shownKey = null;
    this.head(g, LIB.info[g.key] || null);
    this.fill(g.key);
  },
  // What depends on the language chosen: the version shown (title, release, box), the language list, the buttons (the
  // language and the game mode beside Play, 2026-12-05).
  head(g, info) {
    const { p } = this.selected();
    const code = info ? gameLanguage(info.key, info.languages.map((l) => l.code)) : null;
    const v = info ? versionOf(info, code) : { id: "", title: g.title, subtitle: g.subtitle, released: g.released, region: g.region };
    const about = TEXTS["about." + ((info && info.description) || g.id)] ? t("about." + ((info && info.description) || g.id)) : "";
    const logo = pic(info || g, "logo", v.id, code), art0 = pic(info || g, "cover", v.id, code) || pic(info || g, "icon", v.id, code);
    // the title (or logo) with its subtitle, then the platform, release and region just under it
    const meta = [p.name, released(v.released) + (v.region ? " · " + t("region." + v.region) : "")].filter(Boolean).join(" · ");
    if ($("titlebox")) $("titlebox").innerHTML = `<div class="tline">${logo ? `<img class="logo" src="${logo}" alt="${esc(v.title)}">` : `<h1 class="t sheet-title">${esc(v.title)}</h1>`}${v.subtitle ? `<span class="muted big-sub">${esc(v.subtitle)}</span>` : ""}</div>` +
      `<div class="muted meta">${esc(meta)}</div>`;
    if ($("langrow") && info) $("langrow").hidden = false;   // (every game: its own language alone, greyed; its place there meanwhile)
    if (info) { this.playOptions(info); this.language(info, code); }
    if (!$("hero")) return;                                   // (another tab than Play: no sheet)
    $("hero").style.setProperty("--hero", art0 ? `url('${art0}')` : "none");
    const facts = [];
    if (info && info.reference_for) facts.push(t("line.source", { platform: "Mobile" }));
    if (info && !info.port && info.status !== "source") facts.push(t("not.supported"));
    $("about").innerHTML = (about ? `<p>${esc(about)}</p>` : "") + `<div class="muted small">${facts.map((f) => `<div>${esc(f)}</div>`).join("")}</div>`;
    if (v.id !== LIB.shownVersion || g.key !== LIB.shownKey || code !== LIB.shownLang) { LIB.shownVersion = v.id; LIB.shownKey = g.key; LIB.shownLang = code; this.drawBox(g, p, v.id, info, code); }
    const m = mainAction(g, info, code);
    $("main").disabled = !!m.disabled || !info; $("main-l").textContent = m.label;
    $("main").onclick = async () => {
      if (m.act === "provide") { if (await provideFiles(info, m.version)) this.refresh(info); return; }
      await playGame(info.key, code, $("main"));
    };
    if (!info) return;
    // export the patched game: the APK files of a phone game (a folder chosen by the player), Dragon Warrior's patched ROM
    const L = info.languages.find((l) => l.code === code) || {};
    const ex = $("export");
    if (!ex) { /* (a game in its own language only) */ } else if (info.platform === "mobile") {   // (the APK files and the phone, in a window: apks)
      ex.disabled = !(L.kind === "patch" && info.provided && info.rom) && !(info.port && info.translation);
      ex.title = L.kind === "patch" ? t("export.apk", { lang: inSentence(langName(code)) }) : t("export.apk.original");
      ex.onclick = () => this.apks(info, code);
    } else if (info.rom_patch) {
      // Dragon Warrior: the player's ROM with the texts of a language pack, where the player chooses, in the ROM's own format
      const name = info.rom_patch[code];
      ex.disabled = !name;
      ex.title = L.kind === "port" ? t("export.rom.lang", { lang: inSentence(langName(code)) }) : t("export.apk.original");
      ex.onclick = async () => {
        const dest = await api("choose_save", { title: t("rom.patch"), name });
        if (!dest) return;
        try { const r = await runJob("rom_patch", { game: info.key, code, dest }, t("rom.patch")); toast(t("exported", { where: r.file })); } catch (e) { /* in the task window */ }
      };
    } else { ex.disabled = true; ex.title = t("export.rom"); }
    $("saves-out").onclick = async () => {               // (the game mode played's, Sylfried, 2026-12-07: hub/library.py save_files)
      const o = info.port ? await api("play_options", { platform: info.platform, game: info.id }).catch(() => null) : null;
      const r = await api("export_saves", { platform: info.platform, game: info.id, title: t("saves.extract"), mode: o ? o.key : null,
        name: `${v.title} - ${t("saves")}${o ? ` (${playModeName(o.key)})` : ""}.zip` });
      if (r) toast(t("exported", { where: r.file }));
    };
  },
  // The Play tab's choices of a game the port plays (Sylfried, 2026-12-01; hub/progress.py play_options): the game mode
  // (enhanced: everything the port adds, its Speedrun challenge timing an adventure; normal: the game as on the console, or the phone),
  // the speedrun option (2026-12-07: of either mode, each new adventure timed, its time always shown at the game's top left; each
  // mode, timed or not, its own saves), the best time of each mode ("--": none yet), the time the game ran in all.
  // The game mode (a list beside Play, 2026-12-05); the options and the best times (in the sheet).
  async playOptions(info) {
    const seg = $("gl-mode");
    if (!seg) return;
    const [platform, game] = info.key.split("/");
    const seq = (LIB.playSeq = (LIB.playSeq || 0) + 1);                            // (only the last one asked draws: two at once doubled the Studio's switch)
    const o = await api("play_options", { platform, game }).catch(() => null);
    if (!$("gl-mode") || GL.key !== info.key || seq !== LIB.playSeq) return;
    seg.hidden = !o;
    if ($("playopts")) $("playopts").hidden = !o;
    if (!o) { seg.innerHTML = ""; return; }
    const time = (sec) => (sec == null ? "--" : glClock(sec));
    const hours = (sec) => { const m = Math.floor((sec || 0) / 60); return `${Math.floor(m / 60)} h ${String(m % 60).padStart(2, "0")}`; };
    const desc = (m) => t("play.mode." + m + ".desc" + (m !== "normal" ? "" : info.key.startsWith("mobile/") ? "_phone" : info.key.startsWith("famicom/") ? "_famicom" : ""));   // (a phone's or the Famicom's normal game)
    seg.innerHTML = `<button type="button" class="btn dd" id="mode-btn" aria-haspopup="listbox" aria-label="${esc(t("play.mode"))}" title="${esc(desc(o.mode))}"><span class="two"><span class="cap">${esc(t("play.mode"))}</span><span class="strong">${esc(t("play.mode." + o.mode))}</span></span><span class="caret">▾</span></button>`;
    const sw = (on, label, title) => `<div class="playswitch" title="${esc(title)}"><button type="button" role="switch" class="switch" aria-checked="${on}" aria-label="${esc(label)}"><span></span></button><span>${esc(label)}</span></div>`;
    // (DQ V and VI: no speedrun yet; only the enhanced game, timed or not, counts for the Bonus: always said, 2026-12-07)
    const best = (m) => `<span>${esc(t("play.best", { mode: t("play.mode." + m) }))} <b>${esc(time(o.best[m]))}</b></span>`;
    const runs = o.runs.filter((r) => r.moments.length);
    if ($("playopts")) $("playopts").innerHTML = `<div class="playfacts">${o.timed ? best("enhanced") + best("normal") : ""}
        <span>${esc(t("play.time"))} <b>${esc(o.played == null ? "--" : hours(o.played))}</b></span></div>
        <div class="small playbonus${o.mode === "normal" ? "" : " muted"}">${esc(t("play.bonus", { mode: t("play.mode.enhanced") }))}</div>${o.timed ? sw(o.speedrun, t("play.mode.speedrun"), t("play.mode.speedrun.desc")) : ""}${runs.length ? `<button type="button" class="btn small" id="play-moments">${esc(t("play.moments"))}</button>` : ""}`;
    if ($("play-moments")) $("play-moments").onclick = () => playMoments(runs);
    const set = async (key, value) => {
      try { await api("set_port_setting", { game: info.key, key, value }); } catch (e) { toast(e.message, true); }
      if (LIB.ports) for (const k of Object.keys(LIB.ports)) if (k.startsWith(info.key + "|")) delete LIB.ports[k];
      this.playOptions(info);
    };
    $("mode-btn").onclick = () => dropdown($("mode-btn"), ["enhanced", "normal"].map((m) => ({ value: m, label: t("play.mode." + m), sub: desc(m) })), o.mode, (m) => {
      $("mode-btn").querySelector(".strong").textContent = t("play.mode." + m);     // (the button changed at once, the setting written meanwhile)
      set("play.mode", m);
    });
    const speed = $("playopts") && $("playopts").querySelector(".playswitch .switch");
    if (speed) speed.onclick = () => { speed.setAttribute("aria-checked", !o.speedrun); set("play.speedrun", !o.speedrun); };
    // The Studio's title screen in the game (Sylfried, 2026-12-07: as the translations, an option for each game mode; the port
    // and the exported ROM take it): shown when the game's language has one
    if (ST_IN_GAME.includes(info.key)) {
      const code = gameLanguage(info.key, info.languages.map((l) => l.code));
      const made = await api("studio_designs", { platform, game }).catch(() => []);
      if (!$("playopts") || GL.key !== info.key || seq !== LIB.playSeq || !made.some((d) => d.language === code)) return;
      const all = APP.settings.studio_titles || {}, mine = all[info.key] || {}, on = mine[o.key] !== false;     // (each mode, timed or not, its own)
      $("playopts").insertAdjacentHTML("beforeend", sw(on, t("play.studio"), t("play.studio.desc", { mode: playModeName(o.key) })));
      $("playopts").lastElementChild.querySelector(".switch").onclick = async (ev) => {
        const b = ev.currentTarget, v = b.getAttribute("aria-checked") !== "true";
        b.setAttribute("aria-checked", v);
        await saveSettings({ studio_titles: { ...all, [info.key]: { ...mine, [o.key]: v } } });
      };
    }
  },
  async drawBox(g, p, version, info, lang) {
    const area = $("boxarea");
    if (!area) return;
    if (LIB.big && !area.classList.contains("big")) LIB.big = false;                  // (a new sheet)
    const seq = (LIB.drawSeq = (LIB.drawSeq || 0) + 1);                               // (only the last one asked draws)
    const gg = info || g, net = pic(gg, "net", version, lang);
    if (net) await loadNet(net);
    if (seq !== LIB.drawSeq) return;
    const box = boxOf(p, gg, gg.versions, version), [w, h, d] = box || [130, 180, 14];
    const edge = (info || g).edge || p.edge, material = (info || g).material || p.material;
    LIB.boxArgs = [g, p, version, info, lang];
    if (!$("boxarea") || this.selected().g.key !== g.key) return;
    const r = { width: area.clientWidth, height: area.clientHeight };                    // (its size, whatever its movement)
    // (drawn again when its room changes size: measured before the page was laid out, the box came out at its smallest)
    LIB.boxSize = r.width + "x" + r.height;
    if (!area.watched) {
      area.watched = new ResizeObserver(() => {
        if (!area.isConnected) { area.watched.disconnect(); return; }
        if (LIB.boxArgs && area.clientWidth + "x" + area.clientHeight !== LIB.boxSize) this.drawBox(...LIB.boxArgs);
      });
      area.watched.observe(area);
    }
    const m = Math.max(40, r.height * 0.14);                                          // room for the perspective
    const scale = Math.max(0.5, Math.min((r.height - m) / Math.max(h, 150), (r.width - m) / (Math.max(w, 150) + d * 0.6)));
    const off = info ? !versionOf(info, gameLanguage(info.key, info.languages.map((l) => l.code))).provided || !info.port : !g.provided || !g.port;
    area.innerHTML = `<div class="stage">${box3d(gg, box, scale, version, off, edge, material, lang)}</div>`;
    area.classList.toggle("fixed", !!APP.settings.box_fixed || !d);
    area.title = APP.settings.box_fixed || !d ? "" : t("box.turn");
    if (APP.settings.box_fixed) LIB.turn = { rx: -8, ry: 28 };
    if (LIB.zoomKey !== g.key) { LIB.zoom = 1; LIB.pan = [0, 0]; LIB.zoomKey = g.key; if (LIB.big) this.closeUp(false); }  // another game: seen whole again
    this.turnBox();
    // In the box's own room (nothing else moves, nothing takes the focus): the wheel on the box zooms toward the pointer
    // (elsewhere in its room, the page scrolls; in close-up, anywhere: Sylfried, 2026-11-27), the left
    // button held turns the box, the wheel's button held moves it; a double click brings it back whole and from the front,
    // smoothly (.boxarea.settle; a click of the wheel no more: Sylfried, 2026-12-07); a click shows it in close-up, another
    // one as before.
    const turns = d && !APP.settings.box_fixed, room = () => { const r = area.getBoundingClientRect(); return [r, [r.width, r.height]]; };
    const keep = (pan, z) => pan.map((t, i) => Math.max(-z * room()[1][i] / 2, Math.min(z * room()[1][i] / 2, t)));
    area.onwheel = (ev) => {
      if (!LIB.big && !(ev.target.closest && ev.target.closest(".cube"))) return;
      wheelView(ev, (k) => {
        const [r] = room(), z0 = LIB.zoom, z = Math.max(1, Math.min(4, z0 * k));
        const at = [ev.clientX - r.left - r.width / 2, ev.clientY - r.top - r.height / 2];
        LIB.pan = keep(LIB.pan.map((t, i) => at[i] - (at[i] - t) * z / z0), z);
        LIB.zoom = z; this.turnBox();
      }, (dx, dy) => { LIB.pan = keep([LIB.pan[0] + dx, LIB.pan[1] + dy], LIB.zoom); this.turnBox(); });
    };
    const again = () => {
      area.classList.add("settle"); clearTimeout(LIB.settling); LIB.settling = setTimeout(() => area.classList.remove("settle"), 700);
      if (turns) LIB.turn = { rx: -8, ry: 28 + 360 * Math.round((LIB.turn.ry - 28) / 360) };   // the shortest way back
      LIB.zoom = 1; LIB.pan = [0, 0]; this.turnBox();
    };
    area.onmousedown = (ev) => { if (ev.button === 1) ev.preventDefault(); };   // (no autoscroll)
    area.ondblclick = null;
    let drag = null;
    area.onpointerdown = (ev) => {
      if (ev.button !== 0 && ev.button !== 1) return;
      drag = { x: ev.clientX, y: ev.clientY, move: ev.button === 1, moved: false }; area.setPointerCapture(ev.pointerId);
    };
    area.onpointermove = (ev) => {
      if (!drag) return;
      const dx = ev.clientX - drag.x, dy = ev.clientY - drag.y;
      if (!drag.moved && Math.hypot(dx, dy) < 4) return;                                // a click, so far
      if (!drag.move && !turns) return;
      if (!drag.moved) { drag.moved = true; area.classList.remove("settle"); area.classList.toggle("moving", drag.move); }
      if (drag.move) LIB.pan = keep([LIB.pan[0] + dx, LIB.pan[1] + dy], LIB.zoom);
      else { LIB.turn.ry += dx * 0.5; LIB.turn.rx = Math.max(-70, Math.min(70, LIB.turn.rx - dy * 0.4)); }
      drag.x = ev.clientX; drag.y = ev.clientY; this.turnBox();
    };
    area.onpointerup = (ev) => {
      if (drag && !drag.moved && ev.button === 0) {                              // one click: close-up; two: whole again
        if (LIB.clicked) { clearTimeout(LIB.clicked); LIB.clicked = null; again(); }
        else LIB.clicked = setTimeout(() => { LIB.clicked = null; this.closeUp(!LIB.big); }, 250);
      }
      drag = null; area.classList.remove("moving");
    };
    area.onpointercancel = () => { drag = null; area.classList.remove("moving"); };
  },
  // The box in close-up: over everything (moved out of the page, its place kept), the page dimmed behind (a click there
  // or Escape closes it), drawn again at that size; the same moves as in the sheet. Its room shows nothing of its own,
  // in the sheet as in close-up: only the box.
  closeUp(on) {
    const area = $("boxarea");
    if (!area || on === !!LIB.big) return;
    LIB.big = on; LIB.zoom = 1; LIB.pan = [0, 0];
    zoomMove(area, () => {
      if (on) {
        area.insertAdjacentHTML("beforebegin", `<div class="boxspace" style="width:${area.offsetWidth}px; height:${area.offsetHeight}px"></div>`);
        $("app").insertAdjacentHTML("beforeend", `<div class="boxshade"></div>`);
        $("app").lastElementChild.onclick = () => this.closeUp(false);
        $("app").appendChild(area);
      } else {
        const space = document.querySelector(".boxspace");
        if (space) space.replaceWith(area); else area.remove();                       // (the page went on)
        document.querySelectorAll(".boxshade:not(.vshade)").forEach(fadeOut);
      }
      area.classList.toggle("big", on);
    });
    if (LIB.boxArgs && area.isConnected) this.drawBox(...LIB.boxArgs);
  },
  turnBox() {
    const c = document.querySelector("#boxarea .cube:not(.flat)"), st = document.querySelector("#boxarea .stage");
    if (c) { c.style.transform = `rotateX(${LIB.turn.rx}deg) rotateY(${LIB.turn.ry}deg)`; c.style.setProperty("--sheen", `${(((LIB.turn.ry % 360) + 360) % 360) / 3.6}%`); }
    if (st) st.style.transform = LIB.zoom > 1 || LIB.pan[0] || LIB.pan[1] ? `translate(${LIB.pan[0]}px, ${LIB.pan[1]}px) scale(${LIB.zoom})` : "";
  },
  // The game's state: its versions, languages, video and sections.
  async fill(key) {
    let info;
    try { info = await gameInfo(key); } finally { if (this.selected().g.key === key && $("sheet")) $("sheet").classList.remove("loading"); }
    if (this.selected().g.key !== key || !$("sheet")) return;
    this.head(this.selected().g, info);
    this.video(info);
    setTimeout(layoutKeep, 1500);                           // (its parts' sizes once all there: its places loading next time)
  },
  // The language the game will start in (a list of the languages in their own names) and how far its translation
  // is, or that it is the game's own language.
  // The game's language (2026-12-03): a list, each with how far it is translated (a version of the game: whole), its
  // button as wide as the longest language name (app.js langWidth); alone, greyed.
  language(info, code) {
    const box = $("langrow");
    if (!box) return;
    const L = info.languages.find((l) => l.code === code) || info.languages[0];
    const pc = (l) => (l.kind === "version" ? 100 : l.percent);
    box.innerHTML = `<button type="button" class="btn dd langdd" id="lang-btn" data-pad="Y" data-hint="${esc(t("language"))}" aria-label="${esc(t("game.language"))}" ${info.languages.length < 2 ? "disabled" : ""}>${key("Y")}<span class="two"><span class="cap">${esc(t("game.language"))}</span><span class="tline"><span class="strong">${esc(langName(L.code))}</span>${pctTag(pc(L))}</span></span><span class="caret">▾</span></button>`;
    $("lang-btn").onclick = () => dropdown($("lang-btn"), info.languages.map((l) => ({ value: l.code, label: langName(l.code), sub: pc(l) == null ? "" : pc(l) + " %", subCls: pctCls(pc(l)) })), L.code,
      async (c) => {
        await saveSettings({ game_languages: { ...(APP.settings.game_languages || {}), [info.key]: c } });
        this.head(this.selected().g, info);
        sideRender();                                          // (the menu's title: the version of the language chosen)
        $("lang-btn").focus();
      });
  },
  // The game's videos and pictures in a carousel under its hero (Sylfried, 2026-12-05): its videos
  // (data/artwork/<platform>/<game>/videos), from one taken at random, then its pictures (screens), each in turn, their
  // thumbnails under them (a click shows one); a picture stays 6 s, a video until its end. A video with its sound (one volume
  // and one sound for every video; its volume in a small upright bar over the sound's button: Sylfried, 2026-11-29), its
  // progress bar; the arrows and the button that enlarges it over the page (its frame at its own size; the arrow keys go
  // from one to another); closing it (the cross, the dimmed page, Escape) brings it back as it was, sound and volume too.
  // A click on a video pauses it or plays it again (and stops the turning); paused or muted, the videos of the other
  // games and pages stay so (Sylfried, 2026-11-27).
  video(info) {
    const box = $("media"), strip = $("cthumbs");
    stopVideo(); clearTimeout(LIB.slideTimer);
    if (!box) return;
    if (LIB.vmode) this.videoMode(0);
    const vids = (info.videos || []).map((f) => ({ kind: "video", file: "videos/" + f })), pics = (info.screens || []).map((f) => ({ kind: "picture", file: "screens/" + f }));
    const slides = [...vids, ...pics];
    store("hub.media." + info.key, slides.length ? "1" : "0");   // (its panel's size while the sheet loads next time)
    if (!slides.length) {
      if (strip) strip.innerHTML = "";
      box.innerHTML = `<div class="novideo"><span class="muted small">${esc(t("carousel.none"))}</span><span class="acts"><button type="button" class="btn small" id="add-video">${esc(t("video.add"))}</button><button type="button" class="btn small" id="add-screens">${esc(t("screens.add"))}</button></span></div>`;
      $("add-video").onclick = () => this.addVideos(info);
      $("add-screens").onclick = () => this.addScreens(info);
      return;
    }
    const icon = lineIcon, ICON = { on: speakerIcon(true), off: speakerIcon(false), pause: icon('<path d="M8 5v14M16 5v14"/>'), play: icon('<path d="M7 4.5v15l12-7.5z" fill="currentColor"/>') };
    box.innerHTML = `<div class="vframe"><video id="vid" playsinline preload="auto"></video><img class="cpic" alt="" hidden>` + (slides.length > 1
      ? `<button type="button" class="vnav prev" title="${esc(t("carousel.prev"))}">${icon('<path d="M15 5l-7 7 7 7"/>')}</button>
         <button type="button" class="vnav next" title="${esc(t("carousel.next"))}">${icon('<path d="M9 5l7 7-7 7"/>')}</button>` : "") +
      `<button type="button" class="vbtn vclose" title="${esc(t("close"))}">${icon('<path d="M6 6l12 12M18 6L6 18"/>')}</button>
      <div class="vbar"><button type="button" class="vbtn vplay"></button><span class="vsound"><button type="button" class="vbtn vmute"></button><span class="vvolbox"><input type="range" class="vvol" min="0" max="100" value="50" aria-label="${esc(t("video.volume"))}" title="${esc(t("video.volume"))}"></span></span>
        <span class="vcount small"></span><input type="range" class="vseek" min="0" max="1000" value="0" aria-label="${esc(t("video.progress"))}">
        <button type="button" class="vbtn venlarge" title="${esc(t("video.enlarge"))}">${icon('<path d="M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5"/>')}</button></div></div>`;
    if (strip) strip.innerHTML = slides.length < 2 ? "" : slides.map((x, i) => `<button type="button" class="cthumb${x.kind === "video" ? " isvideo" : ""}" data-i="${i}" title="${esc(t(x.kind === "video" ? "carousel.video" : "carousel.picture", { n: i + 1 }))}" aria-label="${esc(t(x.kind === "video" ? "carousel.video" : "carousel.picture", { n: i + 1 }))}">${
      x.kind === "picture" ? `<img src="${art(info.key, x.file)}" alt="" loading="lazy">` : `<span class="cplay">${ICON.play}</span>`}</button>`).join("");
    if (strip) strip.querySelectorAll(".cthumb.isvideo").forEach((b) => videoFrame(art(info.key, slides[+b.dataset.i].file)).then((src) => {
      if (src && b.isConnected) b.insertAdjacentHTML("afterbegin", `<img src="${src}" alt="">`);     // (a picture of the video under its play sign)
    }));
    const v = $("vid"), img = box.querySelector(".cpic"), frame = box.querySelector(".vframe"), seek = box.querySelector(".vseek"), vol = box.querySelector(".vvol"), mute = box.querySelector(".vmute"), pp = box.querySelector(".vplay");
    let cur = vids.length ? Math.floor(Math.random() * vids.length) : 0;
    LIB.video = v;
    const state = () => { pp.innerHTML = v.paused ? ICON.play : ICON.pause; pp.title = t(v.paused ? "video.play" : "video.pause"); };
    v.onplay = v.onpause = state; state();
    const toggle = () => { LIB.vpaused = !v.paused; if (v.paused) play(); else v.pause(); };     // (paused by the player: stays so)
    pp.onclick = v.onclick = toggle;
    box.querySelector(".vbar").onclick = (ev) => { if (ev.target.classList.contains("vbar")) toggle(); };
    // one sound and one volume for every video (full by default), shown by the buttons
    // (the jukebox's music playing: the videos have no sound; giving one its sound pauses the music)
    const sound = () => {
      v.volume = LIB.vvol ?? VIDEO_VOLUME; v.muted = !!LIB.vmuted || JB.playing; vol.value = Math.round(v.volume * 100);
      mute.innerHTML = v.muted ? ICON.off : ICON.on; mute.title = t(v.muted ? "video.sound.on" : "video.sound.off");
    };
    // (only the video of the sheet shown, and not while the player keeps it paused; without a click yet, the browser lets
    // it play muted only)
    const play = () => { if (LIB.video === v && !LIB.vpaused) v.play().catch((e) => { if (e.name !== "NotAllowedError" || LIB.video !== v) return; v.muted = true; mute.innerHTML = ICON.off; v.play().catch(() => {}); }); };
    const show = (i) => {
      clearTimeout(LIB.slideTimer);
      cur = (i + slides.length) % slides.length;
      const x = slides[cur], picture = x.kind === "picture";
      frame.classList.toggle("ispicture", picture);
      box.querySelector(".vcount").textContent = `${cur + 1} / ${slides.length}`;
      if (strip) strip.querySelectorAll(".cthumb").forEach((b) => { const on = +b.dataset.i === cur; b.classList.toggle("on", on); if (on) b.setAttribute("aria-current", "true"); else b.removeAttribute("aria-current"); });
      const thumb = strip && strip.querySelector(".cthumb.on");                     // (the strip alone scrolls: the sheet stays at its top)
      if (thumb) { const a = strip.getBoundingClientRect(), b = thumb.getBoundingClientRect(); strip.scrollBy({ left: b.left - a.left - (a.width - b.width) / 2, behavior: "smooth" }); }
      if (picture) {
        v.pause(); v.removeAttribute("src"); v.load(); v.hidden = true;
        img.hidden = false; img.onload = () => this.fitVideo(); img.src = art(info.key, x.file);
        const tick = () => { if (LIB.video !== v) return; if (LIB.vmode) LIB.slideTimer = setTimeout(tick, 6000); else show(cur + 1); };   // (enlarged: it waits)
        if (slides.length > 1 && !LIB.vpaused) LIB.slideTimer = setTimeout(tick, 6000);
        return;
      }
      img.hidden = true; v.hidden = false;
      v.src = art(info.key, x.file); seek.value = 0;
      sound(); play();
    };
    v.onended = () => { if (LIB.video === v) show(cur + 1); };
    v.onloadedmetadata = () => this.fitVideo();
    box.querySelectorAll(".vnav").forEach((b) => (b.onclick = () => show(cur + (b.classList.contains("next") ? 1 : -1))));
    if (strip) strip.querySelectorAll(".cthumb").forEach((b) => (b.onclick = () => show(+b.dataset.i)));
    mute.onclick = () => { const on = v.muted; if (on) jbPause(); LIB.vmuted = !on; sound(); if (v.paused && !LIB.vpaused) play(); };
    vol.oninput = () => { LIB.vvol = vol.value / 100; LIB.vmuted = false; jbPause(); sound(); };
    v.ontimeupdate = () => { if (!seek.matches(":active") && v.duration) seek.value = Math.round(v.currentTime / v.duration * 1000); };
    seek.oninput = () => { if (v.duration) v.currentTime = seek.value / 1000 * v.duration; };
    box.querySelector(".venlarge").onclick = () => this.videoMode(1);
    box.querySelector(".vclose").onclick = () => this.videoMode(0);
    box.onclick = (ev) => { if (ev.target === box && LIB.vmode) this.videoMode(0); };      // around the enlarged video
    img.onclick = () => this.videoMode(LIB.vmode ? 0 : 1);
    LIB.videoStep = (d) => show(cur + d);
    LIB.videoSound = sound;
    show(cur);
  },
  // The video's frame at the video's own proportions: in its place in the sheet, or as large as the page allows.
  fitVideo() {
    const box = $("media"), fr = box && box.querySelector(".vframe"), v = $("vid"), img = box && box.querySelector(".cpic");
    const el = fr && fr.classList.contains("ispicture") ? img : v, w = el && (el.videoWidth || el.naturalWidth), h = el && (el.videoHeight || el.naturalHeight);
    if (!fr || !w) return;
    const r = LIB.vmode ? { width: innerWidth * 0.88, height: innerHeight * 0.84 } : box.getBoundingClientRect();
    const k = Math.min(r.width / w, r.height / h);
    fr.style.width = Math.floor(w * k) + "px"; fr.style.height = Math.floor(h * k) + "px";
  },
  // The video enlarged (1) over the page, its place kept and the page dimmed, or back in the sheet (0), as it was.
  videoMode(m) {
    const box = $("media"), fr = box && box.querySelector(".vframe");
    m = fr ? m : 0;
    if (!box || m === (LIB.vmode || 0)) { LIB.vmode = m; return; }
    LIB.vmode = m;
    if (m) LIB.vkept = [LIB.vvol, LIB.vmuted];                                                  // closed: the sound and volume as before
    else if (LIB.vkept) [LIB.vvol, LIB.vmuted] = LIB.vkept;
    zoomMove(fr, () => {
      if (m) {
        box.insertAdjacentHTML("beforebegin", `<div class="mediaspace" style="width:${box.offsetWidth}px; height:${box.offsetHeight}px"></div><div class="boxshade vshade"></div>`);
        box.previousElementSibling.onclick = () => this.videoMode(0);
      } else document.querySelectorAll(".mediaspace, .vshade").forEach((x) => (x.classList.contains("vshade") ? fadeOut(x) : x.remove()));
      box.classList.toggle("big", !!m);
      this.fitVideo();
    });
    if (LIB.videoSound) LIB.videoSound();
  },
  async addVideos(info) {
    const r = await api("import_videos", { platform: info.platform, game: info.id, title: t("video.add") });
    if (r) { LIB.info[info.key] = { ...info, videos: r }; this.video(LIB.info[info.key]); }
  },
  async addScreens(info) {
    const r = await api("import_screens", { platform: info.platform, game: info.id, title: t("screens.add") });
    if (r) { LIB.info[info.key] = { ...info, screens: r }; this.video(LIB.info[info.key]); }
  },
  // The game's settings (Sylfried, 2026-12-07: one tab, as the hub's settings): its sections as tabs (display, sound,
  // controls: the port's pages), each in blocks of rows as the hub's; the section shown kept in this browser.
  tab_settings(g, box) {
    const secs = ["display", "sound", "controls"], kept = store("hub.game.settings");
    const show = (sec, first) => {
      store("hub.game.settings", sec);
      box.querySelectorAll(".gsnav .stab").forEach((b) => b.setAttribute("aria-selected", b.dataset.sec === sec));
      placeMarker(box.querySelector(".gsnav"), box.querySelector(".gsnav .stab[aria-selected=true]"), "x", first);
      const main = box.querySelector(".gsmain");
      return hold(main, () => {                             // (the section before shown until this one is all there, app.js hold, 2026-12-10)
        main.innerHTML = "";
        return sec === "controls" ? this.portControls(g, main) : this.portSettings(g, main, sec === "display" ? 0 : 1);
      });
    };
    box.innerHTML = `<div class="page settings gsettings"><nav class="stabs-in snavs gsnav" role="tablist" aria-label="${esc(t("nav.settings"))}"><span class="marker"></span>${
      secs.map((x) => `<button type="button" class="stab" role="tab" data-sec="${x}" aria-selected="false">${esc(t("tab." + x))}</button>`).join("")}</nav><div class="smain gsmain"></div></div>`;
    box.querySelectorAll(".gsnav .stab").forEach((b) => (b.onclick = () => show(b.dataset.sec)));
    return show(secs.includes(kept) ? kept : "display", true);
  },
  async portSettings(g, main, n) {
    const st = await this.portData(g);
    if (!main.isConnected) return;
    const items = st.sections[n] ? st.sections[n].items : [];
    main.innerHTML = `<section class="sblock">${items.map(settingRow).join("")}</section>`;
    bindSettings(main, g, items);
    skKeep(main, g.key + "|settings." + (n ? "sound" : "display"), "settings");
  },
  // The port's keys (Sylfried, 2026-11-30: changed from here too), as its Controls page: a key's button waits for the key
  // pressed (Escape: nothing changed), its cross takes it off; a key leaves the action that had it, as in the port.
  async portControls(g, box) {
    let c;
    try { c = await api("port_controls", { game: g.key, language: LANG }); } catch (e) { box.innerHTML = `<p class="muted">${esc(e.message)}</p>`; return; }
    const draw = () => {
      const cb = box;
      if (!cb.isConnected) return;
      const keyBtn = (a, i, k) => `<span class="pkey${k ? "" : " free"}"><button type="button" class="btn small" data-a="${esc(a.id)}" data-i="${i}"${k ? "" : ` title="${esc(t("ctl.port.add"))}"`}>${k ? esc(c.names[k] || k) : "+"}</button>${k ? `<button type="button" class="pkeyx" data-a="${esc(a.id)}" data-i="${i}" title="${esc(t("ctl.port.remove"))}" aria-label="${esc(t("ctl.port.remove"))}">×</button>` : ""}</span>`;
      const row = (a) => {
        const shown = a.keys.filter(Boolean).length, free = a.keys.indexOf(null);
        const slots = c.slots === 2 ? a.keys.map((k, i) => keyBtn(a, i, k)) : [...a.keys.filter(Boolean).map((k) => keyBtn(a, a.keys.indexOf(k), k)), ...(shown < c.slots ? [keyBtn(a, free, null)] : [])];
        return `<div class="srow keyrow"><span class="srowl"><span class="strong">${esc(a.label)}</span></span><span class="pkeys">${slots.join("")}</span></div>`;
      };
      cb.innerHTML = c.sections.map((s) => `<section class="sblock"><h2 class="lbl">${esc(s.label)}</h2>` + s.actions.map(row).join("") + s.speeds.map(settingRow).join("") + `</section>`).join("")
        + `<div class="acts"><button type="button" class="btn small ghost" id="ctl-reset">${esc(c.labels.reset)}</button></div>`;
      bindSettings(cb, g, c.sections.flatMap((s) => s.speeds));
      skKeep(cb, g.key + "|settings.controls", "settings");
      const set = async (a, i, key) => {
        try { c = await api("set_port_key", { game: g.key, action: a, slot: +i, key, language: LANG }); draw(); toast(t("saved")); }
        catch (e) { toast(e.message, true); }
      };
      cb.querySelectorAll(".pkey > .btn").forEach((b) => (b.onclick = () => {
        const label = c.sections.flatMap((s) => s.actions).find((x) => x.id === b.dataset.a).label;
        b.textContent = c.labels.press.replace("%s", label); b.classList.add("waiting");
        const done = (ev) => {
          ev.preventDefault(); ev.stopImmediatePropagation();
          window.removeEventListener("keydown", done, true);
          if (ev.key === "Escape") { draw(); return; }
          const name = pygletKey(ev);
          if (name) set(b.dataset.a, b.dataset.i, name); else draw();
        };
        window.addEventListener("keydown", done, true);
      }));
      cb.querySelectorAll(".pkeyx").forEach((b) => (b.onclick = () => set(b.dataset.a, b.dataset.i, null)));
      $("ctl-reset").onclick = async () => { try { c = await api("reset_port_keys", { game: g.key, language: LANG }); draw(); toast(t("saved")); } catch (e) { toast(e.message, true); } };
    };
    draw();
  },
  // A phone game's APK files and its phone (Sylfried, 2026-12-07: the Play tab's "Export the APKs" opens them, in a window
  // for now): the patched APK files written into a folder; the phone's state, the game installed on it; the adventure logs
  // between the phone and the PC.
  apks(info, code) {
    const L = info.languages.find((l) => l.code === code) || {}, can = L.kind === "patch" && info.provided && info.rom;
    const box = modal(`<h2 class="t h2">${esc(t("export.apks"))}</h2>
      <section class="sblock"><div class="srow"><span class="srowl"><span class="strong">${esc(can ? t("export.apk", { lang: inSentence(langName(code)) }) : t("export.apk.original"))}</span></span>
        <button type="button" class="btn" id="apk-export"${can ? "" : " disabled"}>${esc(t("export.apks"))}</button></div></section>
      ${info.port && info.translation ? `<section class="sblock"><h2 class="lbl">${esc(t("phone.title"))}</h2><div id="phone-box" class="muted small">${esc(t("phone.reading"))}</div><div id="saves-box"></div></section>` : ""}`, "wide");
    box.querySelector("#apk-export").onclick = async () => {
      const dest = await api("choose_folder", { title: t("export.apks") });
      if (!dest) return;
      try { const r = await runJob("patch", { game: info.key, code, dest }, t("export.apks")); toast(t("exported", { where: r.folder })); } catch (e) { /* in the task window */ }
    };
    if ($("phone-box")) { this.phone(info); this.phoneSaves(info); }
  },
  // The game's files, version by version (a ROM, a disc image, the APK files), its pictures, its folders (videos, files).
  tab_files(g, box) {
    const mobile = g.platform === "mobile";
    const code = gameLanguage(g.key, g.languages.map((l) => l.code)), shown = versionOf(g, code);
    let h = "";
    for (const f of g.files) {
      const label = f.version && g.versions.length > 1 ? `${f.title} · ${t("region." + f.region)}${f.original ? " · " + t("version.original") : ""}` : "";
      h += `<div class="lbl">${esc(t("kind." + f.kind))}${label ? " · " + esc(label) : ""}</div>`;
      if (mobile) h += f.found.concat(f.missing).map((n) => `<div class="fline"><span class="dot" style="background:${f.found.includes(n) ? "var(--accent)" : "var(--line)"}"></span><span class="strong">${esc(n)}</span><span class="muted small">${esc(t(f.found.includes(n) ? "files.found" : "files.missing"))}</span></div>`).join("");
      else h += `<div class="fline"><span class="dot" style="background:${f.found.length ? "var(--accent)" : "var(--line)"}"></span><span class="strong">${esc(f.found.join(", ") || t("files.missing"))}</span><span class="muted small">${esc(f.extensions.join(" "))}</span></div>`;
      h += `<div class="acts">${g.importable ? `<button type="button" class="btn small" data-import="${esc(f.version)}">${esc(t("import"))}</button>` : ""}
        ${mobile && g.translation ? `<button type="button" class="btn small" id="extract">${esc(t("phone.get.apks"))}</button>` : ""}</div>`;
    }
    if (mobile && g.translation) h += `<div class="lbl sep">${esc(t("kind.rom"))} · ${esc(t("ds.rom"))}</div><div class="fline"><span class="dot" style="background:${g.rom ? "var(--accent)" : "var(--line)"}"></span><span class="strong">${esc(t("ds.rom.role"))}</span><span class="muted small">${esc(g.rom ? t("files.found") : t("files.missing"))}</span></div>`;
    const tag = picTags(g, shown.id, code)[0];                                         // the pictures of the language shown
    const bx = shown.box || g.box || [], kinds = bx.length && !bx[2] ? ["cover", "logo", "icon"] : ["net", "cover", "logo", "icon"];
    h += `<div class="lbl sep">${esc(t("pictures"))}${tag ? " · " + esc(tag === "." + shown.id ? shown.title : langName(code)) : ""}</div><div class="arts">` +
      kinds.map((k) => {
        // the picture used: the language's own, else the nearest one's (shown faded, with whose it is)
        const own = g.artwork[k + tag], used = own ? art(g.key, own) : pic(g, k, shown.id, code);
        const from = own || !used ? "" : langName(nearestLang(g, shown.id, code, k));
        return `<div class="art"><button type="button" class="art-slot${from ? " inherited" : ""}" data-art="${k + tag}">${used ? `<img src="${used}${used.includes("?") ? "&" : "?"}${Date.now()}" alt="">` : ""}<span class="small">${esc(t("art." + k))}${from ? `<br><span class="muted">${esc(from)}</span>` : ""}</span></button>` +
        (own ? `<button type="button" class="btn small ghost" data-art-delete="${k + tag}">${esc(t("art.delete"))}</button>` : "") + `</div>`;
      }).join("") +
      `</div><div class="muted small">${esc(t(bx.length && !bx[2] ? "art.help.tile" : "art.help", { w: bx[0], h: bx[1], d: bx[2] }))}</div>
      <div class="acts"><button type="button" class="btn small" id="art-refresh">${esc(t("refresh"))}</button><button type="button" class="btn small" data-open="${esc(g.art_folder || "")}">${esc(t("open.folder"))}</button></div>
      <div class="lbl sep">${esc(t("folders"))}</div>
      <div class="acts"><button type="button" class="btn small" data-open="${esc(g.video_folder || "")}">${esc(t("videos.folder"))}</button><button type="button" class="btn small" data-open="${esc(g.screen_folder || "")}">${esc(t("screens.folder"))}</button><button type="button" class="btn small" data-open="${esc(g.folder || "")}">${esc(t("game.folders"))}</button></div>`;
    box.innerHTML = h;
    this.bindCommon(g, box);
    const on = (id, f) => { const x = $(id); if (x) x.onclick = f; };
    box.querySelectorAll("[data-import]").forEach((b) => (b.onclick = async () => { if (await provideFiles(g, b.dataset.import)) this.refresh(g); }));
    on("extract", async () => { try { await runJob("get_apks", { n: +g.id.slice(2) }, t("phone.get.apks")); } catch (e) { return; } this.refresh(g); });
    const pictures = (r) => {                                            // (the sheet, its box and the library's tile show them at once)
      g.artwork = r;
      const brief = LIB.data.platforms.find((x) => x.id === g.platform).games.find((x) => x.id === g.id);
      brief.artwork = r;
      LIB.shownKey = null;
      glRefresh();
    };
    box.querySelectorAll("[data-art]").forEach((b) => (b.onclick = async () => {
      const r = await api("import_artwork", { platform: g.platform, game: g.id, kind: b.dataset.art, title: t("art." + b.dataset.art.split(".")[0]) });
      if (r) pictures(r);
    }));
    box.querySelectorAll("[data-art-delete]").forEach((b) => (b.onclick = async () => {
      if (!confirm(t("art.delete.confirm", { name: t("art." + b.dataset.artDelete.split(".")[0]) }))) return;
      pictures(await api("delete_artwork", { platform: g.platform, game: g.id, kind: b.dataset.artDelete }));
    }));
    on("art-refresh", () => this.refresh(g));                            // (pictures and videos put in its folder by hand)
  },
  bindCommon(g, box) { box.querySelectorAll("[data-open]").forEach((b) => (b.onclick = () => api("open_folder", { path: b.dataset.open || g.folder }))); },
  // After a change of the game's files: everything again (its state may have changed).
  async refresh(g) {
    delete LIB.info[g.key];
    LIB.shownKey = null;
    await glRefresh();
  },
  async phone(g) {
    const n = +g.id.slice(2), box = $("phone-box"), lang = gameLanguage(g.key, g.languages.map((l) => l.code));
    const st = await api("phone_status", { n });
    if (!$("phone-box")) return;
    const missing = st.programs.filter((p) => !p.ok);
    let h = `<div class="phone-state">`;
    h += `<div>${esc(t("phone.programs"))} : ${missing.length ? esc(t("phone.missing", { names: missing.map((p) => p.name).join(", ") })) : esc(t("phone.ready"))}</div>`;
    if (!missing.length || st.phone) {
      h += `<div>${esc(t("phone.device"))} : ${esc(st.phone || (st.error === "adb" ? t("phone.err.adb") : st.code != null ? t("phone.err." + st.code) : st.error || ""))}</div>`;
      if (st.game) h += `<div>${esc(t("phone.game"))} : ${esc(!st.game.installed ? t("phone.not.installed") : (st.game.version ? "v" + st.game.version + " · " : "") + (st.game.patched ? t("phone.patched") : st.game.patched === false ? t("phone.original.game") : "?"))}</div>`;
    }
    h += `</div><div class="acts">`;
    if (missing.length) h += `<button type="button" class="btn btn-a" data-job="programs">${esc(t("phone.download"))}</button>`;
    if (st.game && st.game.installed && !st.game.patched) h += `<button type="button" class="btn" data-job="get_apks">${esc(t("phone.get.apks"))}</button>`;
    if (st.phone && lang !== "en-us") h += `<button type="button" class="btn btn-a" data-job="install">${esc(t("phone.install", { lang: inSentence(langName(lang)) }))}</button>`;
    h += `<button type="button" class="btn ghost" id="phone-refresh">${esc(t("refresh"))}</button></div>`;
    box.className = "stack"; box.innerHTML = h;
    $("phone-refresh").onclick = () => { box.innerHTML = esc(t("phone.reading")); this.phone(g); };
    box.querySelectorAll("[data-job]").forEach((b) => (b.onclick = async () => {
      const task = b.dataset.job;
      if (task === "install" && !confirm(t("phone.install.confirm"))) return;
      const args = { programs: {}, get_apks: { n }, install: { n, code: lang } }[task];
      try {
        await runJob(task, args, b.textContent);
        if (task === "install") alert(t("phone.install.done"));
      } catch (e) { /* shown in the task window */ }
      if ($("phone-box")) { this.phone(g); this.phoneSaves(g); }
    }));
  },
  // The adventure logs between the phone and the PC port: backups of the phone's logs, and transfers both ways.
  async phoneSaves(g) {
    const n = +g.id.slice(2), box = $("saves-box");
    const list = await api("phone_backups", { n });
    if (!$("saves-box")) return;
    let h = `<div class="lbl sep">${esc(t("saves.phone"))}</div>`;
    h += list.length ? `<table class="simple">${list.map((b) => `<tr><td class="strong">${esc(b.date)}</td><td class="muted small">${esc([b.device, b.reason].filter(Boolean).join(" · "))}</td>
        <td class="acts"><button type="button" class="btn small" data-job="phone_to_pc" data-name="${esc(b.name)}">${esc(t("saves.to.pc"))}</button><button type="button" class="btn small" data-job="restore_saves" data-name="${esc(b.name)}">${esc(t("saves.to.phone"))}</button></td></tr>`).join("")}</table>`
      : `<p class="muted small">${esc(t("saves.phone.none"))}</p>`;
    h += `<div class="acts"><button type="button" class="btn small" data-job="backup_saves">${esc(t("phone.backup"))}</button><button type="button" class="btn small" data-job="pc_to_phone">${esc(t("saves.pc.to.phone"))}</button></div>`;
    box.className = "stack"; box.innerHTML = h;
    box.querySelectorAll("[data-job]").forEach((b) => (b.onclick = async () => {
      const task = b.dataset.job, args = { n };
      if (b.dataset.name) args.name = b.dataset.name;
      if (["phone_to_pc", "pc_to_phone", "restore_saves"].includes(task) && !confirm(t("confirm." + task))) return;
      try { await runJob(task, args, b.textContent); } catch (e) { /* shown in the task window */ }
      if ($("saves-box")) this.phoneSaves(g);
    }));
  }
};

// A new language for a game (or the hub): chosen in the project's language list; the ones the game's font cannot show
// are marked. then(code) once the pack exists.
async function addLanguage(game, scripts, then) {
  const projects = await api("projects");
  const have = new Set(((projects.find((p) => p.game === game) || {}).languages || []).map((l) => l.code).concat(["en-us"]));     // (English: the source)
  const ok = (l) => !scripts || !scripts.length || scripts.includes("*") || scripts.includes(l.script);
  const list = APP.allLanguages.filter((l) => !have.has(l.code));
  const box = modal(`<h2 class="t h2">${esc(t("lang.add"))}</h2><p class="muted small">${esc(t("lang.add.text"))}</p>
    <label class="field"><span class="lbl">${esc(t("search"))}</span><input type="search" id="lang-q" data-first></label>
    <div class="langlist" id="lang-list">${list.map((l) => `<button type="button" class="opt lang-opt" data-code="${l.code}" ${ok(l) ? "" : 'data-off="1"'}>
      <span class="strong">${esc(l.native)}</span><span class="muted small">${esc(l.name)} · ${esc(l.code)}${ok(l) ? "" : " · " + esc(t("lang.script.missing"))}</span></button>`).join("")}</div>`, "wide");
  box.querySelector("#lang-q").oninput = (ev) => {
    const q = ev.target.value.toLowerCase();
    box.querySelectorAll(".lang-opt").forEach((b) => (b.hidden = q && !b.textContent.toLowerCase().includes(q)));
  };
  box.querySelectorAll(".lang-opt").forEach((b) => (b.onclick = async () => {
    if (b.dataset.off && !confirm(t("lang.script.confirm"))) return;
    await api("add_language", { game, code: b.dataset.code });
    box.remove();
    toast(t("lang.added", { lang: langName(b.dataset.code) }));
    then(b.dataset.code);
  }));
}
// The key moments of the timed adventures (Sylfried, 2026-12-08): the time of each since the start, and since the one before;
// the newest adventure first, the others in a list.
function playMoments(runs) {
  const box = modal(`<h2 class="t h2">${esc(t("play.moments"))}</h2><p></p><div></div>`);
  const name = (r) => [r.hero, r.started && new Date(r.started.replace(" ", "T")).toLocaleString(LANG, { dateStyle: "short", timeStyle: "short" }), t("play.mode." + r.mode), r.end == null ? "" : glClock(r.end)].filter(Boolean).join(" · ");
  const show = (r) => {
    const all = [...r.moments];
    if (r.end != null && r.end > all[all.length - 1].time) all.push({ name: t("play.moments.end"), time: r.end });   // (the end after the last moment)
    box.querySelector("p").innerHTML = runs.length > 1 ? `<button type="button" class="btn small dd">${esc(name(r))}<span class="caret">▾</span></button>` : `<span class="muted small">${esc(name(r))}</span>`;
    box.querySelector("p + div").innerHTML = `<table class="simple moments"><thead><tr><th>${esc(t("play.moments.moment"))}</th><th>${esc(t("play.moments.time"))}</th><th>${esc(t("play.moments.since"))}</th></tr></thead>
      <tbody>${all.map((m, n) => `<tr><td>${esc(m.name)}</td><td>${esc(glClock(m.time))}</td><td>${esc("+" + glClock(m.time - (n ? all[n - 1].time : 0)))}</td></tr>`).join("")}</tbody></table>`;
    const list = box.querySelector("p button");
    if (list) list.onclick = () => dropdown(list, runs.map((x) => ({ value: x.id, label: name(x) })), r.id, (id) => show(runs.find((x) => x.id === id)));
  };
  show(runs[0]);
}
// A game mode's name (hub/progress.py MODES: "normal_speedrun"...): "Jeu normal, Mode speedrun"
function playModeName(key) {
  const [mode, timed] = key.split("_");
  return t("play.mode." + mode) + (timed ? ", " + t("play.mode.speedrun") : "");
}
