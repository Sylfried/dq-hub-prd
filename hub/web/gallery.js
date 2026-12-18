// The library (#/library[/<platform>/<game>[/<tab>]]: the library and Bonus one page, named the
// library; #/bonus and #/gallery lead there): the platforms, their games, and a game's tabs: Play (its sheet, library.js),
// then its Bonus. Bonus: a part of bonuses unlocked by playing (hub/progress.py):
// the games' monsters (a battle), tiles (a map editor), maps (as a save shows them), title screens, graphics and palettes,
// read from the player's own files (hub/gallery.py), drawn as the game draws them (its pixels, its palettes, its frames
// and their durations).
// As the boxes in the library, a click shows a model in close-up, the button held turns it; the
// pointer on a model plays its animation at rest (idle: what it does when it does nothing; none for Dragon Warrior's
// monsters), the only one that loops; in close-up a click plays its other animations one after the other, each once,
// and the arrows go to the previous or next model; every model at the same scale. Dragon Warrior first.
"use strict";

const GL = { games: [], lib: null, key: null, platform: null, kind: "play", part: {},
             data: null, dataKey: "", players: new Set(), raf: 0, room: null };
const GL_SCALE = 3;                                         // pixels of the screen a pixel of the game, in the list (every tab)
const GL_TURN = ["down", "right", "up", "left"];            // a model turned with the pointer: to its right, step by step
const GL_STEP = 48;                                         // pixels the pointer moves for a quarter turn
const GL_ZOOM = 6;                                          // the close-up's largest zoom
const GL_FEET = 34;                                         // pixels from the models' feet down to the bar of the animations (the floor's top, its edge)
const GL_BOX = 64;                                          // pixels of the game a card holds: a larger model smaller in its card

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

// --- the page: a game's header (its title, its version), its four tabs (GL_GROUPS), then the parts of the one shown, each at its own address ---
function glFrame() {
  if ($("gl-grid")) return;
  $("view").innerHTML = `<div class="page gpage">
    <header class="ghead"><div class="ghrow"><span class="stile" id="gl-icon" aria-hidden="true"></span><h1 class="t" id="gl-title" tabindex="-1"></h1>
      <span class="ghver">${key("LB")}<button type="button" class="btn dd" id="gl-version" aria-haspopup="listbox"></button>${key("RB")}</span>${PRD ? "" : `<button type="button" class="glpoints glsp" id="gl-sp" hidden></button>`}</div></header>
    <section class="jside">
      <div class="stabs-row jkinds">${key("LT")}<div class="stabs-in" role="tablist" id="gl-groups" aria-label="${esc(t("key.section"))}"></div>${key("RT")}${PRD ? "" : `<button type="button" class="glpoints" id="gl-points" hidden></button>`}</div>
      <div class="gsub" id="gl-sub" hidden><div class="seg" role="tablist" id="gl-kinds"></div><span class="gsubctl"><span id="gl-adv"></span><span class="gsubctl" id="gl-ctl"></span></span></div>
      <div class="glgrid" id="gl-grid"></div><div class="gllock" id="gl-lock" hidden></div>
    </section></div>`;
}
// A tab's button: everything in it open, or as it was again. What changes goes out, then comes in as it is now.
async function glToggleAll(tab, on, root) {
  await glOut(root.querySelectorAll(on ? ".glmanual" : ".hid[data-v], .unmet[data-v], .unheard[data-v]"));
  await setUnlocked(GL.key, tab, !on);
  glTabs(); glCards(false); GL.came = null;
}
// The header: the game as the menu names it, and its version (a list of those it has, those the hub cannot play yet too)
function glHead() {
  const all = sideVersions(GL.key), g = all.find((e) => e.key === GL.key);
  if (!g) return;
  const name = (e) => e.plat.name + (e.edition ? " · " + e.edition : ""), b = $("gl-version");
  $("gl-title").textContent = listTitle(g);
  sideTile($("gl-icon"), g);
  b.disabled = all.length < 2;
  b.innerHTML = `<span class="muted">${esc(t("version"))}</span><span class="strong">${esc(name(g))}</span><span class="caret">▾</span>`;
  b.onclick = () => dropdown(b, all.map((e) => ({ value: e.key, label: name(e), sub: e.status === "playable" ? "" : t(e.status === "files" ? "side.files" : "st." + e.status) })), GL.key, (k) => go("#/library/" + k));
  if (!PRD) glSp();
}
// The SP (success points): every game's achievements' points together (not the rushes' nor the
// quizzes'), at the top right of the library; a click: each platform's games, their points of those to win (hub/bonus.py sp);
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
const GL_GROUPS = { play: ["play"], adventure: ["journal", "maps", "achievements"], bonus: ["monsters", "jukebox", "quiz", "tiles"], settings: ["settings"] };
const glGroupOf = (k) => Object.keys(GL_GROUPS).find((g) => GL_GROUPS[g].includes(k));
const glTabName = (k) => t(k === "monsters" && glHasItems() ? "gl.glossary" : "gl." + k);     // (the bestiary and the items: the glossary)
function glKinds() {
  const g = GL.games.find((x) => x.key === GL.key) || {}, have = new Set([...GL.data.kinds, "play", "settings"]);
  if (g.jukebox && g.ready) have.add("jukebox");
  if (GL.bonus) { if (GL.bonus.achievements.length) have.add("achievements"); if (GL.bonus.journal) have.add("journal"); }    // (a game with points: hub/bonus.py)
  if (GL.bonus && g.gallery) have.add("quiz");              // (its quizzes: the monsters, the sounds)
  if (PRD) have.delete("tiles");                            // (the published edition: no Designer)
  return Object.values(GL_GROUPS).flat().filter((k) => have.has(k));
}
// how much of each part is done, seen or heard: {part: [that, of how many]}
function glCounts() {
  const tracks = JB.key === GL.key && JB.tracks.length ? JB.tracks : GL.tracks && GL.tracks.key === GL.key ? GL.tracks.list : null, counts = {};
  if (GL.bonus) {
    counts.achievements = [GL.bonus.achievements.filter((a) => a.done).length, GL.bonus.achievements.length];
    const J = GL.jour && GL.jour.key === GL.key ? GL.jour.data : GL.bonus.journal;     // (the adventure chosen's: glJournal)
    if (J) counts.journal = [J.steps.filter((s) => s.done).length, J.steps.length];
  }
  const items = glHasItems() ? GL.data.items : [], beasts = GL.data.models.filter((m) => m.kind === "monsters");
  if (items.length || beasts.length) counts.monsters = [beasts.filter(glMet).length + items.filter(glItemKnown).length, beasts.length + items.length];
  if (tracks) counts.jukebox = [tracks.filter((x) => !GL.seen || unlocked(GL.key, "jukebox") || (x.id.startsWith("BGM") ? GL.seen.musics.includes(x.n) : GL.seen.sounds.includes(x.n + seenSoundBase(GL.seen))) || glOwned(jbBonus(x))).length, tracks.length];
  return counts;
}
function glTabs() {
  const groups = $("gl-groups"), box = $("gl-kinds"), have = glKinds(), counts = glCounts(), news = glNews();
  if (!groups) return;
  if (!have.includes(GL.kind)) GL.kind = have[0];
  const at = glGroupOf(GL.kind), parts = GL_GROUPS[at].filter((k) => have.includes(k));
  const focused = [groups, box].find((b) => b.contains(document.activeElement));
  const dot = (on) => (on ? `<span class="newdot" title="${esc(t("bonus.new"))}"></span>` : "");
  groups.innerHTML = Object.keys(GL_GROUPS).filter((g) => GL_GROUPS[g].some((k) => have.includes(k))).map((g) =>
    `<button type="button" class="stab" role="tab" data-group="${g}" aria-selected="${g === at}" aria-controls="gl-grid">${esc(t("gl.tab." + g))}${dot(g !== at && GL_GROUPS[g].some((k) => news[k]))}</button>`).join("");
  $("gl-sub").hidden = parts.length < 2;
  box.setAttribute("aria-label", t("gl.tab." + at));
  box.innerHTML = parts.length < 2 ? "" : parts.map((k) => `<button type="button" role="tab" data-kind="${k}" aria-selected="${k === GL.kind}" aria-controls="gl-grid">${esc(glTabName(k))}${
    counts[k] ? `<span class="jcount">${counts[k].join("/")}</span>` : ""}${dot(k !== GL.kind && news[k])}</button>`).join("");
  groups.querySelectorAll("[data-group]").forEach((b) => (b.onclick = () => glGo(GL_GROUPS[b.dataset.group].includes(GL.part[b.dataset.group]) && have.includes(GL.part[b.dataset.group]) ? GL.part[b.dataset.group] : GL_GROUPS[b.dataset.group].find((k) => have.includes(k)))));
  box.querySelectorAll("[data-kind]").forEach((b) => (b.onclick = () => glGo(b.dataset.kind)));
  arrowList(groups, ".stab", (b) => b.click(), true); arrowList(box, "[data-kind]", (b) => b.click(), true);
  if (focused) { const b = focused.querySelector("[aria-selected=true]"); if (b) b.focus(); }
  glControls();
  glPoints();
}
// What the part shown lets choose, at the right of its tabs: what is shown of it, the glossary's items or monsters; what the hub
// opens at once (the published edition: a choice of the game's settings, SHEET.reveal)
function glControls() {
  const box = $("gl-ctl"), kind = GL.kind, open = !glLocked(kind);
  const filter = open && GL.seen && GL_FILTERED.includes(kind), parts = open && kind === "monsters" && glHasItems() && !glMerged();
  const all = !PRD && (GL.seen || GL.bonus) && GL_UNLOCKS.includes(kind), on = all && glUnlockOn();
  box.innerHTML = (parts ? `<span class="seg" role="radiogroup" aria-label="${esc(t("gl.glossary"))}">${["items", "monsters"].map((v) => `<button type="button" role="radio" data-part="${v}" aria-checked="${glGloss() === v}">${esc(t("gl." + v))}</button>`).join("")}</span>` : "")
    + (filter ? `<button type="button" class="btn small dd" id="gl-filter" aria-haspopup="listbox"><span class="muted">${esc(t("gl.filter"))}</span><span class="strong">${esc(t("gl.filter." + glFilter()))}</span><span class="caret">▾</span></button>` : "")
    + (all ? `<button type="button" class="btn small" id="gl-all" aria-pressed="${on}">${esc(t(on ? "unlock.reset" : "unlock.all"))}</button>` : "");
  box.querySelectorAll("[data-part]").forEach((b) => (b.onclick = () => { store("hub.gallery.glossary", b.dataset.part); glDefault(); glTabs(); glShow(); }));
  if (filter) $("gl-filter").onclick = () => dropdown($("gl-filter"), ["all", "on", "off"].map((v) => ({ value: v, label: t("gl.filter." + v) })), glFilter(), (v) => {
    store("hub.gallery.filter", v); glTabs(); glCards(false); if (GL.kind === "jukebox") jbRows(true);
  });
  if (all) $("gl-all").onclick = () => { if (GL.data) glToggleAll(glUnlockTab(), glUnlockOn(), $("gl-grid")); };
}
// Another part of the game shown: its address in the history (Back, Forward: tab() of the view), the game's data kept
function glGo(kind, push = true) {
  const hash = "#/library/" + GL.key + (kind === "play" ? "" : "/" + kind);
  if (push && location.hash !== hash) history.pushState(null, "", hash);
  APP.args = hash.slice(10).split("/");
  if (kind === GL.kind) return;
  GL.kind = GL.part[glGroupOf(kind)] = kind;
  glDefault(); glTabs(); moved();
  return glShow();
}
// LT / RT: the part before or after, through the four tabs
function glKind(d) {
  const have = glKinds(), to = have[have.indexOf(GL.kind) + d];
  if (to) glGo(to);
  return true;
}
// Each tab opened at its place by default (at each opening; Bonus entered, a game, a tab): the maps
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
// Every model at the same scale, in every tab; a card holds a model of up to 64 pixels of the
// game: a larger one (Dragon Warrior's true Dragonlord) smaller in its card, at its true size in close-up. Whole
// screens and sheets (fit: none holds in a card) at the game's size; models in groups (the tiles by kind of map) under
// their group's name.
const glList = () => GL.data.models.filter((m) => m.kind === GL.kind && (!m.ally_of || PRD) && (!GL_FILTERED.includes(m.kind) || glShows(glMet(m))));      // (a boss's ally that is a boss too: on its boss's sheet, bestiary4.js b4Party)
// the filter of what is unlocked: all, unlocked alone, locked alone; the musics and sounds, the
// achievements (the maps no more)
const GL_FILTERED = ["jukebox", "achievements"];      // (the glossary: its menu chooses its part)
const glFilter = () => (["on", "off"].includes(store("hub.gallery.filter")) ? store("hub.gallery.filter") : "all");
const glShows = (on) => glFilter() === "all" || (glFilter() === "on") === !!on;
// --- what the player has seen (the gallery, a part of bonuses unlocked by playing; hub/progress.py):
// the enemies met; all of them when its tab is unlocked (unlocked()), or when nothing is known of the game. The maps work as
// before, whatever was played (his request, the same night): only what a save changes on them follows it. The tiles'
// editor and the battles: to buy (hub/bonus.py TABS). ---
const glAll = () => unlocked(GL.key, "monsters") || !GL.seen;
// (a card of several forms, DQ IV's: met as one of them is)
const glSeenAs = (m, k) => (m.forms || [m.n]).some((n) => GL[k].enemies.includes(n));
const glMet = (m) => glAll() || m.kind !== "monsters" || glSeenAs(m, "seen") || glOwned("enemy." + m.n);   // (or bought)
// new: met in the game, not opened in the hub yet; the musics and sounds: heard, not played here
const glNew = (m) => !!(m.kind === "monsters" && GL.seen && GL.viewed && glSeenAs(m, "seen") && !glSeenAs(m, "viewed"));
function glNews() {
  const S = GL.seen, V = GL.viewed;
  if (!S || !V) return {};
  const fresh = (k) => S[k].filter((n) => !V[k].includes(n)).length;
  return { monsters: fresh("enemies"), jukebox: fresh("musics") + fresh("sounds"), achievements: fresh("achievements") };
}
const GL_UNKNOWN = "???";
// The Play tab: the game's sheet (library.js), the library's data its own. (Its own name: as glPlay, the animations' player,
// it took that one's place, and no model moved any more.)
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
// The game's settings (library.js SHEET.settings)
async function glSection(fresh) {
  const box = $("gl-grid"), k = GL.key, kind = GL.kind;
  box.onwheel = box.onpointerdown = box.onpointermove = box.onpointerup = box.onpointercancel = box.ondblclick = null;
  box.style.backgroundImage = "";
  box.innerHTML = skAt(k + "|" + kind, box.clientWidth) || `<div class="stab-body" id="stab"></div>`;   // (its places, while its game is read)
  const info = await gameInfo(k).catch(() => null);
  if (!info || GL.key !== k || GL.kind !== kind) return;
  if (!$("stab")) box.innerHTML = `<div class="stab-body" id="stab"></div>`;
  await SHEET.settings(info, $("stab"));
  if (fresh) animateIn($("stab"), 0);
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
  const k = GL.key, kind = GL.kind, grid = $("gl-grid"), held = grid && grid.contains(document.activeElement) && document.activeElement.closest("[data-v]");
  clearTimeout(GL.skTimer);                                 // (its parts' places, once drawn: its loading next time, app.js skKeep)
  if (kind !== "play") GL.skTimer = setTimeout(() => { if (GL.key === k && GL.kind === kind) skKeep($("gl-grid"), k + "|" + kind, kind); }, 1500);
  let drawn;
  try { drawn = glCardsIn(fresh); } catch (e) {
    console.error(e);
    const box = $("gl-grid");
    if (box) { box.className = "glgrid"; box.innerHTML = `<p class="muted glerr">${esc(String((e && e.message) || e))}</p>`; }
  }
  setTimeout(jbMini);                                       // (the maps: always there; elsewhere: as the sound is)
  if (held) Promise.resolve(drawn).then(() => {             // (what was chosen with the keyboard keeps its focus, or the next one to reveal takes it)
    const again = grid.querySelector(`[data-v="${held.dataset.v}"] .glpress, button[data-v="${held.dataset.v}"]`) || grid.querySelector(".glpress");
    if (again && !grid.contains(document.activeElement)) again.focus({ preventScroll: true });
  });
  return drawn;
}
// a tab still to buy: its content drawn behind, blurred, nothing in it answering (GL.peek: its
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
  // (another tab: nothing of the Play tab's sheet left in it: the sheet squeezed in the Resources tab)
  if (GL.kind !== "play") { if (LIB.big) SHEET.closeUp(false); stopVideo(); if (box.querySelector("#sheet")) box.innerHTML = ""; }
  if (GL.kind !== "quiz") glQuizStop();
  if (GL.kind !== "journal") $("gl-adv").innerHTML = "";     // (the journal's adventure: glJournal)
  if (GL.kind === "play") { box.className = "glgrid glplay"; jbMini(); return glPlayTab(fresh); }
  if (GL.kind === "settings") { box.className = "glgrid glsection"; jbMini(); return glSection(fresh); }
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
    list[ids[0]].group ? `<h3 class="glgroup" aria-level="2">${esc(glGroupName(list[ids[0]].group))}</h3>` : ""}${ids.map((i) => `<button type="button" class="glcard" data-i="${i}" data-g="${g}" title="${esc(glName(list[i]))}">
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

// A game opened: everything its tabs show read first (its sheet, its port's settings, its Bonus, what was played, its sounds),
// then the tabs and the tab shown at once, in one block; the loading animation until then.
async function glOpen(k, want = "play") {
  const opened = APP.entered || k !== GL.key;               // (the library entered, another game: its tabs by default)
  if (k !== GL.key) GL.part = {};
  GL.key = k; GL.platform = k.split("/")[0];
  if (opened) glDefault();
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
  Promise.resolve(drawn).finally(() => { if (current()) setTimeout(() => glPreload(k), 300); });
  return drawn;
}
// a game's models, read once (kept for when it is shown again: their pictures with them; read beforehand for the other games, glPreload)
function glModels(k) {
  const key = k + "|" + LANG, kept = (GL.kept = GL.kept || {}), [platform, game] = k.split("/");
  return (kept[key] = kept[key] || api("gallery_models", { platform, game, lang: LANG }).catch(() => { delete kept[key]; return null; }));
}
// A game's tabs read beforehand once its page shows (a tab opened all there at once): its pictures (the models',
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

// --- what is played, followed at once (each new save, the hub changes): every 2 s while a game's Bonus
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
  glTabs(); if (!PRD) glSp();
  if (GL.kind === "play" && LIB.info[key]) SHEET.playOptions(LIB.info[key], true);     // (a new save: where Continue goes on from)
  const open = GL.room || (GL.rush && !GL.rush.ended) || document.querySelector(".modal") || ["play", "quiz", "tiles", "jukebox"].includes(GL.kind);
  if (!open && (savesChanged || ["achievements", "journal", "monsters", "maps"].includes(GL.kind))) hold($("gl-grid"), () => glCards(false));     // (drawn again out of sight: app.js hold)
}
setInterval(() => { glFollow().catch(() => {}); }, GL_FOLLOW);

APP.views.gallery = {
  hints: () => [["LB", t("key.platform")], ["LT", t("key.section")]],
  pad: { LB: () => glPlatform(-1), RB: () => glPlatform(1), LT: () => glKind(-1), RT: () => glKind(1),
         B: () => { if (!GL.room) return false; if (!GL.room.key || !GL.room.key({ key: "Escape" })) glClose(); return true; },   // (B: as Escape in a close-up)
         up: () => glPadWalk(0), right: () => glPadWalk(1), down: () => glPadWalk(2), left: () => glPadWalk(3),   // (a character walked, else the focus)
         A: () => { if (!glWalking() || !GL.walk.act) return false; GL.walk.act(); return true; },
         Y: () => { const b = $("lang-btn"); if (!b || b.disabled || b.offsetParent === null) return false; b.click(); return true; },
         SELECT: () => { if (GL.kind !== "play" || !$("vid")) return false; SHEET.videoMode(LIB.vmode ? 0 : 1); return true; } },
  stick(x, y) { if (GL.kind === "play") SHEET.stick(x, y); },      // (the right stick turns the game's box)
  // a reload of the hub (app.js): its tab, its model in close-up as it was
  here: () => ({ room: GL.room ? { id: GL.room.m.id, orient: GL.room.main.orient, zoom: GL.room.zoom, x: GL.room.pan[0] } : null, map: GL.kind === "maps" ? { id: GL.mapId, ...GL.mapView } : null }),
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
    await glOpen(k, glPart(args[2]));
  },
};
// (the parts' former addresses)
const glPart = (x) => ({ messages: "tiles", display: "settings", sound: "settings", controls: "settings", files: "settings", phone: "settings" })[x] || x || "play";
APP.views.library = APP.views.bonus = APP.views.gallery;      // (the library and Bonus one page: #/library; #/bonus, #/gallery lead there)
