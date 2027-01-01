// The library (#/library[/<platform>/<game>[/<tab>]]: the library and Bonus one page, named the
// library; #/bonus and #/gallery lead there): the platforms, their games, and a game's tabs: Play (its sheet, library.js),
// then its Bonus, what is shown of it as it is met playing (hub/progress.py):
// the games' monsters, tiles (a map editor), maps (as a save shows them), title screens, graphics and palettes,
// read from the player's own files (hub/gallery.py), drawn as the game draws them (its pixels, its palettes, its frames
// and their durations).
// As the boxes in the library, a click shows a model in close-up, the button held turns it; the
// pointer on a model plays its animation at rest (idle: what it does when it does nothing; none for Dragon Warrior's
// monsters), the only one that loops; in close-up a click plays its other animations one after the other, each once,
// and the arrows go to the previous or next model; every model at the same scale. Dragon Warrior first.
"use strict";

const GL = { games: [], lib: null, key: null, platform: null, kind: "play", part: {},
             data: null, dataKey: "", players: new Set(), raf: 0, room: null };

// A model's name: the game's (in the hub's language), else a hub text by its kind; a boss's second form: the game's
// same name, its phase added.
const GL_NAMES = {
  titles: (m) => t("gl." + m.id),
  tiles: (m) => (m.block === "gwaelin" ? t("gl.char.gwaelin") : m.shores.length ? t("gl.block.water_shore", { sides: m.shores.map((x) => t("gl.side." + x)).join(", ") }) : t("gl.block." + m.block)),
  sheets: (m) => t("gl.sheet", { n: m.n }),
  palettes: (m) => t("gl." + m.id.replace("palette.", "pal.")),
};
// a map of DQ IV named (hub/gallery4.py dq4_map_label): its place (the game's name, else its kind and letter), its part, its
// level, its area
function gl4MapName(L) {
  if (!L) return "";
  if (L.text !== undefined) return (L.text ? t("gl.map4.of", { place: L.place, part: L.text }) : L.place) + (L.var ? ` (${L.var})` : "");      // (DQ V, VI: the game names each map)
  const stage = L.stage != null ? ` (${t("gl.map4.stage", { n: L.stage })})` : "", place = (L.place || t("gl.map4." + L.kind, { x: L.x })) + stage;
  const bits = [L.castle && t("gl.map4.palace"), L.home ? t("gl.map4.home", { name: L.home }) : (L.sold || []).length ? L.sold.map((k) => t("gl.svc." + k)).join(", ") : L.part && t("gl.map4." + L.part, { n: L.n || "" }).trim(), L.level && t("gl.map4." + (L.level === "floor" && L.ln === 1 ? "ground" : L.level), { n: L.level === "floor" ? L.ln - 1 + +t("gl.map4.first") : L.ln || "" }).trim()].filter(Boolean);
  const all = bits.join(", "), part = all.charAt(0).toUpperCase() + all.slice(1), area = L.var || L.chapter ? ` (${L.var || t("gl.map4.chapter", { n: L.chapter })})` : "";
  return (part ? t("gl.map4.of", { place, part }) : place) + area;
}
const glName = (m) => {                                     // (the resources: by their group)
  const by = GL_NAMES[m.kind === "resources" ? m.group : m.kind], n = m.name || (by ? by(m) : t("gl.char." + m.id));
  return m.phase ? t(TEXTS["gl.phase." + m.phase] != null ? "gl.phase." + m.phase : "gl.phase.n", { name: n, n: m.phase }) : n;
};

// --- the page: a game's header (its title, its version), its three tabs (GL_GROUPS), then the parts of the one shown, each at its own address ---
function glFrame() {
  if ($("gl-grid")) return;
  $("view").innerHTML = `<div class="page gpage">
    <header class="ghead"><div class="ghrow"><span class="stile" id="gl-icon" aria-hidden="true"></span><h1 class="t" id="gl-title" tabindex="-1"></h1>
      <span class="ghver">${key("LB")}<button type="button" class="btn dd" id="gl-version" aria-haspopup="listbox"></button>${key("RB")}</span><button type="button" class="btn dd" id="gl-lang" aria-haspopup="listbox" hidden></button>${PRD ? "" : `<button type="button" class="glpoints glsp" id="gl-sp" hidden></button>`}</div></header>
    <section class="jside">
      <div class="stabs-row jkinds">${key("LT")}<div class="stabs-in" role="tablist" id="gl-groups" aria-label="${esc(t("key.section"))}"></div>${key("RT")}<span class="glscore" id="gl-score" hidden></span></div>
      <div class="gbody"><nav class="gparts" id="gl-kinds" hidden></nav><div class="gpart">
        <div class="gsub" id="gl-sub" hidden><h2 class="t gpartt" id="gl-part"></h2><span class="muted strong" id="gl-count"></span><span class="gsubctl"><span id="gl-adv"></span><span class="gsubctl" id="gl-ctl"></span></span></div>
        <div class="glgrid" id="gl-grid"></div></div></div>
    </section></div>`;
}
// The header: the game as the menu names it, and its version (a list of those it has, those the hub cannot play yet too)
function glHead() {
  const all = sideVersions(GL.key), g = all.find((e) => e.key === GL.key);
  if (!g) return;
  const name = (e) => (e.key in TWIN ? "NES · Famicom" : e.plat.name) + (e.edition ? " · " + e.edition : ""), b = $("gl-version");
  $("gl-title").textContent = listTitle(g);
  sideTile($("gl-icon"), g);
  b.disabled = all.length < 2;
  b.innerHTML = `<span class="muted">${esc(t("version"))}</span><span class="strong">${esc(name(g))}</span><span class="caret">▾</span>`;
  b.onclick = () => dropdown(b, all.map((e) => ({ value: e.key, label: name(e), sub: e.status === "playable" ? "" : t(e.status === "files" ? "side.files" : "st." + e.status) })), GL.key, (k) => go("#/library/" + k));
  glLang();
  if (!PRD) glSp();
}
// The language of a game on two machines, in its header: the Japanese one is the Famicom's (TWIN)
async function glLang() {
  const key = GL.key, b = $("gl-lang");
  b.hidden = !(key in TWIN);
  if (b.hidden) return;
  const info = await gameInfo(key), all = langsOf(info), at = gameLanguage(key, info.languages.map((l) => l.code));
  if (GL.key !== key || !b.isConnected) return;
  b.innerHTML = `<span class="muted">${esc(t("language"))}</span><span class="strong">${esc(langName(at))}</span><span class="caret">▾</span>`;
  b.onclick = () => dropdown(b, all.map((l) => ({ value: l.code, label: langName(l.code) })), at, async (c) => { if (await chooseLanguage(key, c)) return; glLang(); if (GL.kind === "play") route(); });
}
// The SP (success points): every game's achievements' points together, at the top right of the library (the development edition alone); a click: each platform's games, their points of those to win (hub/bonus.py sp);
// their icon the points' of the game shown (glPointsIcon, drawn again with them: glPoints)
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
// A game's tabs and what each one holds: an address each, #/library/<platform>/<game>/<part> (Play: none)
const GL_SECTIONS = { adventure: ["journal", "achievements", "tips"], guide: ["maps", "allies", "jobs", "skills"], collection: ["items", "shops", "monsters", "groups"], extras: ["jukebox", "quiz", "tiles"] };      // (the Follow tab's, at the left of the part shown)
const GL_GROUPS = { play: ["play"], follow: Object.values(GL_SECTIONS).flat(), settings: ["settings"] };
const glGroupOf = (k) => Object.keys(GL_GROUPS).find((g) => GL_GROUPS[g].includes(k));
const glTabName = (k) => t("gl." + k);
function glKinds() {
  const g = GL.games.find((x) => x.key === GL.key) || {}, have = new Set([...GL.data.kinds, "play", "settings"]);
  if (g.jukebox && g.ready) have.add("jukebox");
  if (glHasItems()) have.add("items");
  if (glHasShops()) have.add("shops");
  if (mgHas()) have.add("tips");
  if (gpZones().length) have.add("groups");
  if ((GL.data.allies || []).length) { have.add("allies"); have.add("skills"); if (alJobs().length) have.add("jobs"); }
  if (GL.bonus) { if (GL.bonus.achievements.length) have.add("achievements"); if (GL.bonus.journal) have.add("journal"); }    // (hub/bonus.py)
  if (GL.bonus && g.gallery) have.add("quiz");              // (its quizzes: the monsters, the sounds)
  if (PRD) have.delete("tiles");                            // (the published edition: no Designer)
  return Object.values(GL_GROUPS).flat().filter((k) => have.has(k));
}
// how much of each part is done, seen or heard: {part: [that, of how many]}
function glCounts() {
  const tracks = glTracks(), counts = {};
  if (GL.bonus) {
    counts.achievements = [GL.bonus.achievements.filter((a) => a.done).length, GL.bonus.achievements.length];
    const J = glJourOf();
    if (J) counts.journal = [J.steps.filter((s) => s.done).length, J.steps.length];
  }
  const items = glHasItems() ? GL.data.items : [], beasts = glBeastList();
  if (items.length) counts.items = [items.filter(glItemKnown).length, items.length];
  if (glHasShops()) { const all = glShops(); counts.shops = [all.filter(glShopKnown).length, all.length]; }
  if (beasts.length) counts.monsters = [beasts.filter(glMet).length, beasts.length];
  if (gpZones().length) counts.groups = [gpZones().filter(gpKnown).length, gpZones().length];
  if ((GL.data.allies || []).length) { counts.allies = [GL.data.allies.filter(alKnown).length, GL.data.allies.length]; if (alJobs().length) counts.jobs = [alJobs().filter(alJobKnown).length, alJobs().length]; counts.skills = [skAll().filter(skKnown).length, skAll().length]; }
  if (tracks.length) counts.jukebox = [tracks.filter(glHeard).length, tracks.length];
  const places = glPlaces();
  if (places.length) { const all = !GL.seen || unlocked(GL.key, "maps") || glGiven("maps"); counts.maps = [places.filter((ids) => all || ids.some((id) => GL.seen.maps.includes(id))).length, places.length]; }
  return counts;
}
// the places of the game's maps: the maps of each, as what was seen of them is noted
function glPlaces() {
  if (GL.data.maps4) return GL.data.maps4.groups.map((g) => g.maps.map((m) => m.id));
  return GL.data.maps ? [...Map.groupBy(GL.data.maps.groups.flatMap((g) => g.maps), (m) => m.name.split("_")[0]).values()].map((all) => all.map((m) => m.number)) : [];
}
// how far the whole of it is: the average of its parts, each as much as another
function glOverall(counts, have) {
  const all = have.filter((k) => counts[k] && counts[k][1]).map((k) => counts[k][0] / counts[k][1]);
  return all.length ? Math.floor(100 * all.reduce((a, b) => a + b, 0) / all.length + 1e-9) : null;
}
// the game's musics and sounds, once read; one of them heard in the game, or open in the jukebox
const glTracks = () => (JB.key === GL.key && JB.tracks.length ? JB.tracks : GL.tracks && GL.tracks.key === GL.key ? GL.tracks.list : []);
const glPlayed = (x) => !!GL.seen && (x.id.startsWith("BGM") ? GL.seen.musics.includes(x.n) : GL.seen.sounds.includes(x.n + seenSoundBase(GL.seen)));
const glHeard = (x) => !GL.seen || glPlayed(x) || glOwned(jbBonus(x));
function glTabs() {
  const groups = $("gl-groups"), box = $("gl-kinds"), have = glKinds(), counts = glCounts(), news = glNews();
  if (!groups) return;
  if (!have.includes(GL.kind)) GL.kind = have[0];
  const at = glGroupOf(GL.kind), parts = GL_GROUPS[at].filter((k) => have.includes(k));
  redraw(groups, Object.keys(GL_GROUPS).filter((g) => GL_GROUPS[g].some((k) => have.includes(k))).map((g) =>
    `<button type="button" class="stab" role="tab" data-group="${g}" aria-selected="${g === at}" aria-controls="gl-grid">${esc(t("gl.tab." + g))}${newDot(GL_GROUPS[g].some((k) => have.includes(k) && news[k]))}</button>`).join(""));
  $("gl-sub").hidden = box.hidden = parts.length < 2;
  $("gl-part").textContent = parts.length < 2 ? "" : glTabName(GL.kind);
  $("gl-count").textContent = counts[GL.kind] ? t("count.of", { n: counts[GL.kind][0], all: counts[GL.kind][1] }) : "";
  box.setAttribute("aria-label", t("gl.tab." + at));
  const row = (k) => `<button type="button" data-kind="${k}"${k === GL.kind ? ' aria-current="page"' : ""} title="${esc(glTabName(k))}">${lineIcon(TILE_ICONS[k])}<span class="gpn"><span>${esc(glTabName(k))}</span>${counts[k] ? `<span class="jcount">${counts[k].join("/")}</span>` : ""}</span>${newDot(news[k])}${
    counts[k] ? `<i class="gpmeter" aria-hidden="true"><i style="width:${counts[k][0] ? Math.max(2, 100 * counts[k][0] / counts[k][1]) : 0}%"></i></i>` : ""}</button>`;
  const whole = glOverall(counts, parts);
  redraw(box, parts.length < 2 ? "" : (whole == null ? "" : `<p class="glwhole" title="${esc(t("gl.whole.title"))}"><span>${esc(t("gl.whole"))}</span><b>${whole} %</b><i class="gpmeter" aria-hidden="true"><i style="width:${whole}%"></i></i></p>`) + Object.entries(GL_SECTIONS).map(([s, all]) => { const of = all.filter((k) => parts.includes(k)); return of.length ? `<h3 aria-level="2">${esc(t("gl.sec." + s))}</h3>${of.map(row).join("")}` : ""; }).join(""));
  groups.querySelectorAll("[data-group]").forEach((b) => (b.onclick = () => glGo(GL_GROUPS[b.dataset.group].includes(GL.part[b.dataset.group]) && have.includes(GL.part[b.dataset.group]) ? GL.part[b.dataset.group] : GL_GROUPS[b.dataset.group].find((k) => have.includes(k)))));
  box.querySelectorAll("[data-kind]").forEach((b) => (b.onclick = () => glGo(b.dataset.kind)));
  arrowList(groups, ".stab", (b) => b.click(), true); arrowList(box, "[data-kind]", (b) => b.click(), true);
  glControls();
  glAdventure();
  glScore();
}
// --- the adventure followed: the one whose own state the parts tell beside what is known of the game (its party, its bag, what it beat, where it went): one for all of them and for the maps (which
// have Libre too: maps.js glFile), kept in this browser; the last one played by default ---
const glLog = () => { const all = glLogs(), of = (id) => all.find((a) => a.id === id); return of(store("hub.gallery.journal." + GL.key)) || of(((GL.saves || {}).latest || [])[0]) || all[0] || null; };
function glSource(id) {                                     // (one chosen, or Libre)
  if (id === "free") {                                        // (DQ IV, V, VI: at the end of its story, its world whole in the sight)
    GL.source = id;
    if (GL.data.maps4) { store(m4Kept("chapter"), m4Chapters().at(-1)); store(m4Kept("step"), ""); M4.free = null; }
  } else { store("hub.gallery.journal." + GL.key, id); if (GL.kind === "maps" || GL.source !== "free") GL.source = null; }
  Object.assign(GL, { walkKey: null, opened: null, mapId: null }); M4.key = null;
}
// how it stands (hub/progress.py standing): asked once, again when it is saved; the parts that tell it wait for it (glCards)
const glStandKey = (log) => (log ? [GL.key, LANG, log.id, glLatestOf(log).time].join("|") : "");
const glStand = () => (GL.stand && GL.stand.key === glStandKey(glLog()) ? GL.stand.data : null);
function glStandAsk() {
  const log = glLog(), key = glStandKey(log), [platform, game] = GL.key.split("/");
  if (!log || (GL.stand && GL.stand.key === key)) return log ? GL.stand.wait : null;
  const S = GL.stand = { key, data: null };
  return (S.wait = api("progress_standing", { platform, game, adventure: log.id, lang: LANG }).catch(() => null).then((data) => Object.assign(S, { data, wait: null })));
}
// what of each part it has by itself
const glMapThere = (id) => { const was = GL.source; GL.source = null; try { return !!glLog() && (GL.data.maps4 ? m4Explored(id) : glExplored(glMapOf(id))); } finally { GL.source = was; } };
const glHave = (i) => { const S = glStand(); return S ? (S.bag[i.n] || 0) + Object.values(S.members).flat().reduce((n, m) => n + m.has.filter((x) => x === i.n).length, 0) : 0; };
const glBeaten = (m, at = 0) => { const S = glStand(); return S && S.book ? Math.max(...glFoes(m).flatMap((f) => f.forms || [f.n]).map((n) => (S.book[n] || [0, 0])[at])) : 0; };
const GL_THERE = {
  allies: () => GL.data.allies.filter((a) => alMine(a).length), jobs: () => alJobs().filter(alJobThere), skills: () => skAll().filter((s) => skWho(s).length), items: () => GL.data.items.filter(glHave),
  shops: () => glShops().filter(glShopThere), monsters: () => (glStand().book ? glBeastList().filter((m) => glBeaten(m)) : null), groups: () => gpZones().filter(gpThere),
};
// (told in a list: its mark, or a number of it, and what it says)
const glThere = (text = "", says = "") => `<span class="glthere" title="${esc(says || t("gl.here"))}">${text ? esc(text) : glIcon("M5 12.500l4.500 4.500L19 7.500", 15)}<span class="sr">${esc(says || t("gl.here"))}</span></span>`;
function glAdventure() {
  const box = $("gl-adv"), list = glLogs(), log = glLog(), J = GL.kind === "journal";
  if (!log || !(J || GL_THERE[GL.kind])) { box.innerHTML = J ? `<span class="muted small">${esc(t("gl.journal.none"))}</span>` : ""; return; }
  const own = !J && glStand() && GL_THERE[GL.kind](), all = glCounts()[GL.kind];
  const said = `<span class="muted">${esc(t("gl.site.adventure"))}</span><span class="strong">${esc(glLogName(log))}</span>${own && all ? `<span class="jcount" title="${esc(t("gl.here"))}">${own.length}/${all[1]}</span>` : ""}`;
  box.innerHTML = list.length < 2 ? `<span class="gladv">${said}</span>` : `<button type="button" class="btn small dd" id="gl-log" aria-haspopup="listbox">${said}<span class="caret">▾</span></button>`;
  if (list.length < 2) return;
  const when = (a) => new Date(glLatestOf(a).time * 1000).toLocaleString(LANG, { dateStyle: "short", timeStyle: "short" });
  $("gl-log").onclick = () => dropdown($("gl-log"), list.map((a) => ({ value: a.id, label: glLogName(a), sub: when(a) })), log.id, (id) => { glSource(id); hold($("view"), () => { glTabs(); return glCards(false); }); });
}
// What the part shown lets choose, at the right of its tabs: what is shown of it, all of it shown, hidden again or unlocked for good (bonus.js glEvery)
function glControls() {
  const box = $("gl-ctl"), kind = GL.kind, filter = GL.seen && GL_FILTERED.includes(kind), news = glFresh()[kind] || {}, fresh = Object.values(news).some((x) => x.length);
  box.innerHTML = (kind === "groups" ? gpViews() : "") + (fresh ? `<button type="button" class="btn small ghost" id="gl-allseen">${esc(t("bonus.seen.all"))}</button>` : "") + (filter ? `<button type="button" class="btn small dd" id="gl-filter" aria-haspopup="listbox"><span class="muted">${esc(t("gl.filter"))}</span><span class="strong">${esc(t("gl.filter." + glFilter()))}</span><span class="caret">▾</span></button>` : "") + glVeilButtons(glVeils(kind));
  box.querySelectorAll("[data-veil]").forEach((b) => (b.onclick = () => glEvery(kind, b.dataset.veil)));
  box.querySelectorAll("[data-view]").forEach((b) => (b.onclick = () => gpTurn(b.dataset.view)));
  if (box.querySelector(".gpviews")) arrowList(box.querySelector(".gpviews"), "button", (b) => b.click(), true);
  if (filter) $("gl-filter").onclick = () => dropdown($("gl-filter"), ["all", "on", "off"].map((v) => ({ value: v, label: t("gl.filter." + v) })), glFilter(), (v) => {
    store("hub.gallery.filter", v); glTabs(); glCards(false); if (GL.kind === "jukebox") jbRows(true);
  });
  if (fresh) $("gl-allseen").onclick = async () => {        // (everything new in this part looked at)
    for (const [k, ids] of Object.entries(news)) { GL.viewed[k].push(...ids); await markViewed(GL.key, k, ids, GL.viewed); }
    if (JB.key === GL.key) JB.viewed = GL.viewed;
    glTabs(); if (GL.kind === "jukebox") jbRows(true); else glCards(false);
  };
}
// Another part of the game shown: its address in the history (Back, Forward: tab() of the view), the game's data kept
function glGo(kind, push = true) {
  const hash = "#/library/" + GL.key + (kind === "play" ? "" : "/" + kind);
  if (push && location.hash !== hash) history.pushState(null, "", hash);
  APP.args = hash.slice(10).split("/");
  if (kind === GL.kind) return;
  GL.kind = GL.part[glGroupOf(kind)] = kind;
  moved();
  return painted().then(() => (GL.kind !== kind ? null : hold($("view"), () => { glTabs(); glDefault(); return glCards(true); })));      // (its tab lit with what it shows, once all of it is there)
}
// LT / RT: the part before or after, through the three tabs
function glKind(d) {
  const have = glKinds(), to = have[have.indexOf(GL.kind) + d];
  if (to) glGo(to);
  return true;
}
// Each tab opened at its place by default (at each opening; Bonus entered, a game, a tab): the maps
// on the hero's map at their zoom and place by default, the walk stopped; the walkthrough's
// chapters hidden; the jukebox on its first kind; the lists at their top (glCards(true)). What the
// player made stays (a message written, a map of the Designer: its view fitted again).
function glDefault() {
  GL.mapId = GL.mapWant || null; GL.mapLook = GL.lookWant || null; GL.mapWant = GL.lookWant = GL.mapView = null;      // (the place asked from another tab: the search's, a shop's)
  if (GL.walk) { GL.walk.on = false; GL.walk.held = null; }
  for (const m of Object.values(GL.msgs || {})) m.page = 0;
  if (GL.eds && GL.eds[GL.key]) GL.eds[GL.key].view = null;
  GL.items = null;                                          // (its first kind, none unfolded, but one asked from another tab: GL.item)
}

// the filter of what is unlocked: all, unlocked alone, locked alone; the musics and sounds, the
// achievements (the maps no more)
const GL_FILTERED = ["jukebox", "achievements"];
const glFilter = () => (["on", "off"].includes(store("hub.gallery.filter")) ? store("hub.gallery.filter") : "all");
const glShows = (on) => glFilter() === "all" || (glFilter() === "on") === !!on;
// --- what the player has seen (hub/progress.py): the enemies met; all of them when the bestiary is shown whole, or when nothing is known of the game ---
const glAll = () => glOpenTab("monsters") || !GL.seen;
// (a card of several forms, DQ IV's: met as one of them is)
const glSeenAs = (m, k) => glFoes(m).flatMap((f) => f.forms || [f.n]).some((n) => GL[k].enemies.includes(n));
const glMet = (m) => glAll() || m.kind !== "monsters" || glSeenAs(m, "seen") || glOwned("enemy." + glFoes(m)[0].n);
// the bosses met together in a fight of the story (hub/encounters.py story): one sheet of the bestiary, the first one's -> {foes: they, fights: their fights}, by the monster
function glTeams() {
  if (!GL.data._teams) {
    const cards = GL.data.models.filter((m) => m.kind === "monsters"), teams = (GL.data._teams = new Map());
    for (const z of gpZones().filter((x) => x.line)) {
      const foes = [...new Set(z.line.map((n) => cards.find((m) => m.n === n || (m.forms || []).includes(n))))].filter((m) => m && m.boss), had = [...new Set(foes.map((m) => teams.get(m)).filter(Boolean))];
      const all = new Set([...had.flatMap((x) => x.foes), ...foes]), team = { foes: cards.filter((m) => all.has(m)), fights: [...had.flatMap((x) => x.fights), z] };
      team.foes.forEach((m) => teams.set(m, team));
    }
  }
  return GL.data._teams;
}
const glFoes = (m) => (glTeams().get(m) || { foes: [m] }).foes;
const glBeastList = () => GL.data.models.filter((m) => m.kind === "monsters" && glFoes(m)[0] === m);
// new: met in the game, not opened in the hub yet; the musics and sounds: heard, not played here
const glNew = (m) => !!(m.kind === "monsters" && GL.seen && GL.viewed && glSeenAs(m, "seen") && !glSeenAs(m, "viewed"));
const GL_NEWS = { monsters: ["enemies"], jukebox: ["musics", "sounds"], achievements: ["achievements"] };      // (each part's kinds, hub/progress.py VIEWED_KINDS)
function glFresh() {                                        // {part: {kind: [what is new of it]}}
  const S = GL.seen, V = GL.viewed;
  return S && V ? Object.fromEntries(Object.entries(GL_NEWS).map(([part, kinds]) => [part, Object.fromEntries(kinds.map((k) => [k, S[k].filter((n) => !V[k].includes(n))]))])) : {};
}
const glNews = () => Object.fromEntries(Object.entries(glFresh()).map(([part, kinds]) => [part, Object.values(kinds).reduce((n, x) => n + x.length, 0)]));
const GL_UNKNOWN = "???";
// The Play tab: the game's sheet (library.js), the library's data its own. (Its own name: as glPlay, the animations' player,
// it took that one's place, and no model moved any more.)
function glPlayTab() {
  const box = $("gl-grid");
  if (GL.kind !== "play" || !box.classList.contains("glplay")) return;
  if (box.dataset.sheet === GL.key && $("sheet")) return;  // (drawn while the game loaded: kept as it is, nothing moves)
  box.dataset.sheet = GL.key;
  box.onwheel = box.onpointerdown = box.onpointermove = box.onpointerup = box.onpointercancel = box.ondblclick = null;
  box.style.backgroundImage = "";
  box.innerHTML = `<section class="sheet" id="sheet"></section>`;
  return SHEET.sheet();
}
// The game's settings (library.js SHEET.settings)
async function glSection() {
  const box = $("gl-grid"), k = GL.key, kind = GL.kind;
  box.onwheel = box.onpointerdown = box.onpointermove = box.onpointerup = box.onpointercancel = box.ondblclick = null;
  box.style.backgroundImage = "";
  box.innerHTML = `<div class="stab-body" id="stab"></div>`;
  const info = await gameInfo(k).catch(() => null);
  if (!info || GL.key !== k || GL.kind !== kind) return;
  await SHEET.settings(info, $("stab"));
}
// Everything again after the game's files changed (its sheet, its state in the list, its Bonus).
async function glRefresh() {
  GL.lib = null; GL.dataKey = ""; GL.kept = {}; LIB.info = {}; APP.entered = false;
  await APP.views.gallery.show([...GL.key.split("/"), GL.kind]);
}
// a tab opened: the one shown stays until all of it is there (app.js hold)
const glShow = () => hold($("gl-grid"), () => glCards(true));
// a tab drawn; an error meanwhile (the Play tab's sheet left in the Resources tab): the tab emptied and
// the error told, nothing of the tab before left in it
function glCards(fresh) {
  const wait = GL_THERE[GL.kind] && glStandAsk();
  if (wait) { const [k, kind] = [GL.key, GL.kind]; return wait.then(() => (GL.key === k && GL.kind === kind && $("gl-grid") ? (glAdventure(), glCards(fresh)) : null)); }
  const k = GL.key, kind = GL.kind, grid = $("gl-grid"), held = grid && grid.contains(document.activeElement) && document.activeElement.closest("[data-v]"), pressed = held && document.activeElement.matches(".glpress");
  let drawn;
  try { drawn = glCardsDraw(fresh); } catch (e) {
    console.error(e);
    const box = $("gl-grid");
    if (box) { box.className = "glgrid"; box.innerHTML = `<p class="muted glerr">${esc(String((e && e.message) || e))}</p>`; }
  }
  setTimeout(jbShow);                                       // (the maps: always there; elsewhere: as the sound is)
  if (held) Promise.resolve(drawn).then(() => {             // (what was chosen with the keyboard keeps its focus, or the next one to reveal takes it)
    const v = `[data-v="${held.dataset.v}"]`, again = (pressed && grid.querySelector(v + " .glpress")) || grid.querySelector(`${v} .glpress, button${v}`) || grid.querySelector(".glpress");
    if (again && !grid.contains(document.activeElement)) again.focus({ preventScroll: true });
  });
  return drawn;
}
function glCardsDraw(fresh) {
  const box = $("gl-grid");
  if (GL.edWant && GL.kind === "tiles" && GL.data.maps && GL.data.maps.editor) { glEd().mode = GL.edWant; GL.edWant = null; }
  box.classList.toggle("glplay", GL.kind === "play");
  // (another tab: nothing of the Play tab's sheet left in it: the sheet squeezed in the Resources tab)
  if (GL.kind !== "play") { if (LIB.big) SHEET.closeUp(false); stopVideo(); if (box.querySelector("#sheet")) box.innerHTML = ""; }
  if (GL.kind !== "quiz") glQuizStop();
  if (!["maps", "monsters"].includes(GL.kind)) glMusic(null);
  if (GL.kind === "play") { box.className = "glgrid glplay"; jbShow(); return glPlayTab(); }
  if (GL.kind === "settings") { box.className = "glgrid glsection"; jbShow(); return glSection(); }
  box.classList.remove("glsection");                         // (a section left for another tab: its block layout undid the tab's grid)
  box.classList.toggle("glmaps", GL.kind === "maps" && !!(GL.data.maps || GL.data.maps4));
  box.classList.remove("glshelves", "mgs", "alone");                         // (a list and its sheet: glShelf)
  box.classList.toggle("glitems", GL.kind === "items"); box.classList.toggle("glstores", GL.kind === "shops"); box.classList.toggle("glzones", GL.kind === "groups");
  box.classList.toggle("gledit", GL.kind === "tiles" && !!(GL.data.maps && GL.data.maps.editor) && glEdMode() !== "message");
  box.classList.toggle("gljuke", GL.kind === "jukebox");
  box.classList.toggle("glquizzes", GL.kind === "quiz");
  const message = GL.kind === "tiles" && !!GL.data.maps && glEdMode() === "message";
  box.classList.toggle("glmsgs", message);
  box.classList.toggle("glbonus", ["achievements", "journal"].includes(GL.kind));
  if (GL.kind === "jukebox") { box.onwheel = box.onpointerdown = box.onpointermove = box.onpointerup = box.onpointercancel = box.ondblclick = null; box.style.backgroundImage = ""; return jbMount(box, GL.key); }
  if (box.querySelector("#jb-list")) box.innerHTML = "";
  jbShow();                                                  // (the jukebox left: its mini player)
  if (GL.kind === "achievements") { return glAchievements(fresh); }
  if (GL.kind === "journal") { return glJournal(fresh); }
  if (GL.kind === "quiz") { return glQuiz(fresh); }
  if (GL.kind === "tiles" && GL.data.messages4) { box.classList.add("glmsgs"); return glMessages4(fresh); }
  if (GL.kind === "items") { return glItems(fresh); }
  if (GL.kind === "shops") { return glShopList(fresh); }
  if (GL.kind === "tips") { return mgShow(fresh); }
  if (GL.kind === "groups") { return gpShow(fresh); }
  if (["allies", "jobs"].includes(GL.kind)) { return alShow(fresh); }
  if (GL.kind === "skills") { return skShow(fresh); }
  if (GL.kind === "monsters" && GL.data.battle) { return glBeasts(fresh); }
  if (message) { return glMessages(fresh); }
  if (GL.kind === "tiles" && GL.data.maps && GL.data.maps.editor) { return glEditor(fresh); }
  if (GL.kind === "maps" && GL.data.maps4) { return m4Show(fresh); }
  if (GL.kind === "maps" && GL.data.maps) { return glShowMap(fresh); }
}

// A game opened: everything its tabs show read first (its sheet, its port's settings, its Bonus, what was played, its sounds),
// then the tabs and the tab shown at once, in one block; the loading animation until then.
async function glOpen(k, want = "play") {
  const opened = APP.entered || k !== GL.key;               // (the library entered, another game: its tabs by default)
  if (k !== GL.key) { GL.part = {}; m4Forget(); }
  GL.key = k; GL.platform = k.split("/")[0];
  if (opened) glDefault();
  const p = GL.lib.platforms.find((x) => x.id === GL.platform);         // (the sheet's game: library.js SHEET.selected)
  LIB.data = GL.lib; LIB.platform = GL.platform; LIB.focus[GL.platform] = Math.max(0, p.games.findIndex((x) => x.key === k));
  glFrame(); glHead(); whenShown(() => { if (GL.key === k) sideAt(k); });
  const seq = (GL.openSeq = (GL.openSeq || 0) + 1), current = () => seq === GL.openSeq && GL.key === k && $("gl-grid");
  const g = GL.games.find((x) => x.key === k), ready = !!(g && g.ready);
  const key = k + "|" + LANG, loaded = GL.dataKey === key;
  const [platform, game] = k.split("/");
  const sheet = SHEET.prepare(k).catch(() => null);
  const ask = (name, args) => (ready ? api(name, { platform, game, ...args }).catch(() => null) : null);
  const tracks = ready && g.jukebox && (!GL.tracks || GL.tracks.key !== k || GL.tracks.lang !== LANG)
    ? api("jukebox_tracks", { platform, game, lang: LANG }).then((r) => ({ key: k, lang: LANG, list: r.tracks })).catch(() => null) : null;
  const models = ready && g.gallery && !loaded
    ? glModels(k).then(async (r) => { if (r && (r.maps || r.battle)) await glGameFontReady(); return r; }) : null;
  // (no menu drawn before all it shows is there, nothing rebuilt after: the page before stays meanwhile, the
  // loading's slime at the bottom right, app.js hold, route; its tabs' pictures read after it, glPreload)
  if (!loaded) {
    GL.data = { fps: 60, kinds: [], models: [], battle: null, maps: null };
    GL.dataKey = "";                                        // (back to the game before meanwhile: read again, its data are gone)
  }
  const [, seen, saves, viewed, points, tr, data] = await Promise.all([sheet, ask("progress_seen"), ask("progress_saves", { lang: LANG }), ask("progress_viewed"), ask("bonus_state", { lang: LANG }), tracks, models]);
  if (!current()) return;
  [GL.seen, GL.saves, GL.viewed, GL.bonus] = [seen, saves, viewed, points];      // (what was played: it may have been meanwhile)
  if (tr) GL.tracks = tr;
  if (data) { GL.data = data; GL.dataKey = key; } else if (!models) GL.dataKey = key;       // (not read: asked again the next time)
  GL.kind = glKinds().includes(want) ? want : "play";
  GL.part[glGroupOf(GL.kind)] = GL.kind;
  glTabs();
  const drawn = glCards(true);
  Promise.resolve(drawn).finally(() => { if (current()) { glStandAsk(); setTimeout(() => glPreload(k), 300); } });
  return drawn;
}
// a game's models, read once (kept for when it is shown again: their pictures with them; read beforehand for the other games, glPreload)
function glModels(k) {
  const key = k + "|" + LANG, kept = (GL.kept = GL.kept || {}), [platform, game] = k.split("/");
  return (kept[key] = kept[key] || api("gallery_models", { platform, game, lang: LANG }).catch(() => { delete kept[key]; return null; }));
}
// A game's tabs read beforehand once its page shows (a tab opened all there at once): its pictures (the models',
// its icons, its battles' sceneries); one after the other, after what the page asks for itself
async function glPreload(k) {
  const pics = [], d = GL.data;
  if (d.icons) pics.push(d.icons);
  for (const m of d.models) {
    if (m.atlas && !m._atlas) pics.push(m.atlas);
  }
  for (let i = 0; i < pics.length; i += 6) {
    if (GL.key !== k) return;
    await Promise.all(pics.slice(i, i + 6).map((src) => picture(src)));
  }
  if (GL.key !== k) return;
  await glAtlases(d);
  for (const map of Object.keys((d.battle && d.battle.scenes) || {}).flatMap(glTimesOf).map(([, id]) => id)) {
    if (GL.key !== k) return;
    await Promise.all([m4Files(map).catch(() => {}), picture(glSceneUrl(map, true))]);
  }
  for (const g of GL.games.filter((x) => x.ready && x.key !== k)) {        // (then the other games: shown at once when chosen)
    await new Promise((ok) => (window.requestIdleCallback ? requestIdleCallback(ok, { timeout: 3000 }) : setTimeout(ok, 500)));
    if (GL.key !== k) return;
    await Promise.all([g.gallery ? glModels(g.key) : null, gameInfo(g.key).catch(() => null)]);
  }
}

// The pictures of a long page's cards (make), each as it comes near the sight, the nearest first, again each time it comes back when `left` is told of those that leave it; the tab shown
// once those in sight are there (app.js hold)
function glNear(box, cards, make, left) {
  const todo = new Set(), work = async () => {
    for (work.on = true; todo.size && [...todo][0].isConnected;) {
      const r = box.getBoundingClientRect(), far = (el) => { const e = el.getBoundingClientRect(); return Math.abs(e.top + e.height / 2 - r.top - r.height / 2); };
      const el = [...todo].reduce((x, y) => (far(y) < far(x) ? y : x));
      todo.delete(el); if (!left) near.unobserve(el);
      await make(el);
    }
    work.on = false;
  };
  const near = new IntersectionObserver((all) => { all.forEach((e) => { todo[e.isIntersecting ? "add" : "delete"](e.target); if (left && !e.isIntersecting) left(e.target); }); if (!work.on) waitFor(work()); }, { root: box, rootMargin: "300px 0px" });
  cards.forEach((el) => near.observe(el));
}

// --- what is played, followed at once (each new save, the hub changes): every 2 s while a game's Bonus
// is in sight, the mark of the port's files (hub/progress.py stamp); another one, what was seen, the saves and the points
// read again, the tabs' counts drawn again, and the tab shown when that changes it (not while something is open in it:
// a close-up, a message written, a quiz, the Designer) ---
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
  if (typeof JB !== "undefined" && JB.key === key) Object.assign(JB, { seen, viewed, bonus: points });
  glTabs(); if (!PRD) glSp();
  if (GL.kind === "play" && LIB.info[key]) SHEET.playOptions(LIB.info[key], true);     // (a new save: where Continue goes on from)
  const open = document.querySelector(".modal") || ["play", "quiz", "tiles", "jukebox"].includes(GL.kind);
  if (!open && (savesChanged || ["achievements", "journal", "items", "monsters", "maps"].includes(GL.kind))) hold($("gl-grid"), () => glCards(false));     // (drawn again out of sight: app.js hold)
}
setInterval(() => { glFollow().catch(() => {}); }, GL_FOLLOW);

APP.views.gallery = {
  hints: () => [["LB", t("key.platform")], ["LT", t("key.section")]],
  pad: { LB: () => glPlatform(-1), RB: () => glPlatform(1), LT: () => glKind(-1), RT: () => glKind(1),
         up: () => glPadWalk(0), right: () => glPadWalk(1), down: () => glPadWalk(2), left: () => glPadWalk(3),   // (a character walked, else the focus)
         A: () => { if (!glWalking() || !GL.walk.act) return false; GL.walk.act(); return true; },
         Y: () => { const b = $("lang-btn"); if (!b || b.disabled || b.offsetParent === null) return false; b.click(); return true; },
         SELECT: () => { if (GL.kind !== "play" || !$("vid")) return false; SHEET.videoMode(LIB.vmode ? 0 : 1); return true; } },
  stick(x, y) { if (GL.kind === "play") SHEET.stick(x, y); },      // (the right stick turns the game's box)
  // a reload of the hub (app.js): its tab, its map as it was
  here: () => ({ map: GL.kind === "maps" ? { id: GL.mapId, ...GL.mapView } : null }),
  // another part of the game shown (Back, Forward, a link): nothing read again
  tab(args) {
    if (args.slice(0, 2).join("/") !== GL.key || !$("gl-grid") || GL.dataKey !== GL.key + "|" + LANG || !GL.data) return false;
    const want = glPart(args[2]);
    glGo(glKinds().includes(want) ? want : "play", false);
    return true;
  },
  resume(r) {
    if (r.map && GL.kind === "maps" && GL.data.maps4) { GL.mapId = r.map.id; m4Show(false); }
    else if (r.map && GL.kind === "maps" && GL.data.maps && glMapOf(r.map.id)) { GL.mapId = r.map.id; GL.mapView = { z: +r.map.z || 1, x: +r.map.x || 0, y: +r.map.y || 0 }; glShowMap(false); }
  },
  async show(args) {
    jbShow();
    if (!$("gl-grid") || !GL.lib) {                           // (entering the page: the files may have changed)
      let gallery, jukebox;
      [GL.lib, gallery, jukebox] = await Promise.all([api("library"), api("gallery"), api("jukebox")]);
      LIB.data = SIDE.lib = GL.lib; APP.settings = GL.lib.settings;
      JB.games = jukebox;
      // its games: those of the gallery and of the jukebox (the jukebox in Bonus)
      const by = new Map();
      for (const x of gallery) by.set(x.key, { ...x, gallery: true });
      for (const x of jukebox) { const o = by.get(x.key) || { ...x, ready: false }; by.set(x.key, { ...o, jukebox: true, ready: o.ready || x.ready }); }
      GL.games = [...by.values()];
    }
    if (APP.views[APP.current] !== this) return;
    const k = args.slice(0, 2).join("/");
    if (!GL.lib.platforms.some((p) => p.games.some((g) => g.key === k))) { location.replace("#/library"); return; }
    if (args[2] === "messages") GL.edWant = "message";      // (the messages: a part of the Designer)
    if (k in TWIN && k !== twinChosen()) await saveSettings({ game_languages: { ...(APP.settings.game_languages || {}), [TWIN_KEY]: k === TWIN_JP ? "ja-jp" : LANG === "ja-jp" ? "en-us" : LANG } });      // (an address of its own: its language with it)
    await glOpen(k, glPart(args[2]));
  },
};
// (the parts' former addresses)
const glPart = (x) => ({ messages: "tiles", display: "settings", sound: "settings", controls: "settings", files: "settings", phone: "settings" })[x] || x || "play";
APP.views.library = APP.views.bonus = APP.views.gallery;      // (the library and Bonus one page: #/library; #/bonus, #/gallery lead there)
