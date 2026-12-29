// The Studio of Dragon Quest IV, V and VI (hub/titles.py; Dragon Warrior's and Dragon Quest's: studio.js): a language's title screen as the phone shows it,
// its "Tap to Start" written again in the game's own letters, its subtitle taken among those of the player's files. Each change is saved at once; the
// port shows it (an option of the Play tab, library.js), the patched files for a phone hold it.
"use strict";

const TI = { key: null, lang: null, data: null, pics: {}, scene: null };
const TI_KEYS = ["mobile/dq4", "mobile/dq5", "mobile/dq6"];
const TI_W = 450, TI_H = 800, TI_TAP = [113.5, 607.3, 223, 41.5], TI_COPY = [0, 755, 450, 40];      // (the phone's screen, where it shows the text and its rights)
const tiMade = () => TI.data.made[TI.lang] || {};
const tiOwn = () => (TI.data.languages.find((l) => l.code === TI.lang) || {}).own;      // (the subtitle the language has by itself; null: it cannot change)
const tiUrl = (name) => `/gallery/${TI.key}/${name}.png`;
const tiPicture = (name) => (TI.pics[name] ||= picture(tiUrl(name)));

async function tiShow(key) {
  const [platform, game] = key.split("/"), body = $("st-body"), here = () => APP.current === "studio" && ST.key === key && body.isConnected;
  let data = null;
  try { data = await api("studio_title", { platform, game }); } catch (e) { /* (its files are not there) */ }
  if (!here()) return;
  if (!data || !data.languages.length) { body.innerHTML = `<p class="muted stnone">${esc(t("st.files"))}</p>`; return; }
  if (TI.key !== key) TI.pics = {};
  Object.assign(TI, { key, data });
  const codes = data.languages.map((l) => l.code), mine = (APP.settings.game_languages || {})[key];
  TI.lang = [store("hub.studio.lang." + key), mine, LANG].find((c) => codes.includes(c)) || codes[0];
  if (!TI.font || TI.font.key !== key) {                      // (the game's own font; another system one for the letters it lacks)
    const face = new FontFace("ti-" + game, `url(/gallery/${key}/title.font.otf)`);
    TI.font = { key, name: face.family, ready: face.load().then((f) => document.fonts.add(f)).catch(() => {}) };
  }
  await Promise.all([TI.font.ready, tiLogo(), tiPicture("res.taptostart"), tiPicture(`res.Retro${game[2]}_copyright`)].map((p) => p.catch(() => null)));
  if (!here()) return;
  body.innerHTML = `<div class="stbar"><button type="button" class="btn dd langdd" id="ti-pick" aria-haspopup="listbox" title="${esc(t("language"))}"></button>
      <span class="muted small" id="ti-kept" role="status"></span>
      <span class="stbarend"><button type="button" class="btn" id="ti-own">${esc(t("ti.own"))}</button></span></div>
    <div class="stwork tiwork"><div class="tistage"><div class="tiphone"><canvas class="ticv" id="ti-cv" role="img" aria-label="${esc(t("st.title"))}"></canvas></div></div>
      <aside class="tiside" id="ti-side"></aside></div>`;
  $("ti-pick").onclick = () => dropdown($("ti-pick"), codes.map((c) => ({ value: c, label: langName(c), sub: data.made[c] ? t("ti.changed") : "" })), TI.lang, (c) => { TI.lang = c; store("hub.studio.lang." + key, c); $("ti-kept").textContent = ""; tiSide(); tiDraw(); });
  $("ti-own").onclick = () => { clearTimeout(TI.wait); $("ti-text").value = ""; tiSave(null, null); };
  const box = body.querySelector(".tiphone"), seen = new ResizeObserver(() => (box.isConnected ? tiDraw() : seen.disconnect()));
  tiSide();
  seen.observe(box);
  tiScene(box, here);
}
// the scene behind: the title's map, seen from the game's camera (no 3D here: the logo alone)
async function tiScene(box, here) {
  const run = (M4.run = M4.want = {}), { map, camera, tint } = TI.data.scene;
  if (TI.scene) { TI.scene.free(); TI.scene = null; }
  try {
    const S = await m4LoadMap(m4Gl(), map, TI.key);
    if (!here() || M4.run !== run) { S.free(); return; }
    TI.scene = S;
    m4Still(box, S, camera, run, { tint, objects: {}, exits: {}, people: [] }).show();
  } catch (e) { /* (its place stays dark) */ }
}
const tiLogo = () => tiPicture("res.m8901");
// the text drawn as the game's: white, a dark edge, a light halo; the picture twice as big as shown, its letters as tall as the original's while it fits
function tiText(text) {
  const c = document.createElement("canvas"), g = c.getContext("2d");
  c.width = 656; c.height = 122;
  let size = 104;
  const font = () => (g.font = `${size}px "${TI.font.name}", system-ui, sans-serif`);
  for (font(); size > 20 && g.measureText(text).width > c.width - 28; font()) size -= 2;
  g.textAlign = "center"; g.lineJoin = "round";
  const m = g.measureText("Tg"), y = (c.height + m.actualBoundingBoxAscent - m.actualBoundingBoxDescent) / 2, edge = Math.max(9, 12 * size / 104);
  const line = (w, colour) => { g.lineWidth = w; g.strokeStyle = colour; g.strokeText(text, c.width / 2, y); };
  g.shadowColor = "#fff"; g.shadowBlur = 8; line(edge, "#3c3c3c"); g.shadowBlur = 0;
  line(edge, "#3c3c3c"); line(edge / 3, "#fff");
  g.fillStyle = "#fff"; g.fillText(text, c.width / 2, y);
  return c;
}
async function tiDraw() {
  const cv = $("ti-cv"), want = (TI.want = {}), D = TI.data, made = tiMade(), sub = made.subtitle || tiOwn(), got = (p) => p.catch(() => null);
  if (!cv) return;
  const [logo, title, tap, rights] = await Promise.all([got(tiLogo()), sub ? got(tiPicture("title." + sub)) : null,
    made.tap ? tiText(made.tap) : got(tiPicture(TI.lang === "fr-fr" ? "title.tap.fr-fr" : "res.taptostart")), got(tiPicture(`res.Retro${TI.key.slice(-1)}_copyright`))]);
  if (TI.want !== want || !cv.isConnected) return;
  const k = cv.clientWidth * (devicePixelRatio || 1) / TI_W, g = cv.getContext("2d");
  cv.width = Math.round(TI_W * k); cv.height = Math.round(TI_H * k);
  g.scale(k, k); g.imageSmoothingQuality = "high";
  if (logo && title) {                                        // (a language with a logo of its own: the text alone)
    const c = document.createElement("canvas"), l = c.getContext("2d"), [x0, y0, x1, y1] = D.box;
    c.width = logo.naturalWidth; c.height = logo.naturalHeight;
    l.drawImage(logo, 0, 0); l.clearRect(x0, y0, x1 - x0, y1 - y0); l.drawImage(title, x0, y0);
    for (const [u0, v0, u1, v1, a, b, e, f] of D.scene.pieces) g.drawImage(c, u0 * c.width, v0 * c.height, (u1 - u0) * c.width, (v1 - v0) * c.height, a, b, e - a, f - b);
  }
  if (tap) g.drawImage(tap, ...TI_TAP);
  if (rights) g.drawImage(rights, ...TI_COPY);
}
function tiSide() {
  const made = tiMade(), own = tiOwn(), names = (s) => s.languages.map(langName).join(", ");
  $("ti-pick").innerHTML = `<span class="strong">${esc(langName(TI.lang))}</span><span class="caret">▾</span>`;
  $("ti-side").innerHTML = `<section class="stsec"><label class="field"><span class="lbl">${esc(t("ti.text"))}</span>
      <input type="text" class="inp" id="ti-text" maxlength="60" value="${esc(made.tap || "")}" placeholder="${TI.lang === "fr-fr" ? "Touchez l'écran" : "Tap to Start"}"></label>
      <p class="muted small">${esc(t("ti.text.d"))}</p></section>
    <section class="stsec"><h2 class="lbl" id="ti-sub">${esc(t("ti.subtitle"))}</h2>${own ? `<div class="tisubs" role="radiogroup" aria-labelledby="ti-sub">${TI.data.subtitles.map((s) =>
      `<button type="button" class="tisub" role="radio" data-id="${s.id}" aria-checked="false"><img src="${tiUrl("title." + s.id)}" alt="" loading="lazy"><span class="tiname">${esc(names(s))}</span><span class="muted small">${esc(t(s.id.startsWith("ds.") ? "ti.from.ds" : "ti.from.mobile"))}</span></button>`).join("")}</div>`
      : `<p class="muted small">${esc(t("ti.subtitle.none"))}</p>`}</section>`;
  tiMark();
  const inp = $("ti-text");
  inp.oninput = () => {                                       // (saved once the typing rests, for the game and the language it was typed in)
    const text = inp.value.trim(), at = [TI.key, TI.lang], { subtitle } = tiMade();
    TI.data.made[TI.lang] = { subtitle, tap: text };
    tiMark(); tiDraw();
    clearTimeout(TI.wait); TI.wait = setTimeout(() => tiSave(text, subtitle, ...at), 600);
  };
  const subs = $("ti-side").querySelector(".tisubs");
  if (!subs) return;
  arrowList(subs, "[role=radio]", null, "grid");
  subs.querySelectorAll("[data-id]").forEach((b) => (b.onclick = () => { clearTimeout(TI.wait); tiSave(tiMade().tap, b.dataset.id === own ? null : b.dataset.id); }));
}
// what is chosen, marked
function tiMark() {
  const made = tiMade(), at = made.subtitle || tiOwn();
  $("ti-own").disabled = !made.tap && !made.subtitle;
  $("ti-side").querySelectorAll("[data-id]").forEach((b) => b.setAttribute("aria-checked", b.dataset.id === at));
}
async function tiSave(text, subtitle, key = TI.key, language = TI.lang) {
  const [platform, game] = key.split("/");
  let made;
  try { made = await api("studio_title_save", { platform, game, language, text: text || null, png: text ? tiText(text).toDataURL() : null, subtitle: subtitle || null }); }
  catch (e) { toast(e.message, true); return; }
  if (key !== TI.key || !$("ti-kept")) return;
  const typed = tiMade();
  TI.data.made = made;
  if (language !== TI.lang) return;
  const inp = $("ti-text");
  if (document.activeElement === inp && inp.value.trim() !== (text || "")) made[language] = typed;      // (more typed meanwhile: saved in its turn)
  $("ti-kept").textContent = t("ti.kept");
  tiMark(); tiDraw();
}
