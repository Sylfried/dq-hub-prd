// The Groups tab (hub/encounters.py): every place where monsters come at random, the worlds' zones and the dungeons, then the fights of the story (z.line: its monsters, from
// left to right), in the order of the story, in two views (gpViews). The map: the zone chosen at the left (its group on the scenery of its battles as the bestiary shows one, where
// it is, its level, how many steps from a battle to the next, how often each monster and each group come), what it is chosen on at the right: each world seen from afar, its zones
// in the colour of their level, or the list of the dungeons, or that of the fights. The zones: a card each, its monsters on the scenery of its battles, how often each comes.
// In Dragon Warrior and Dragon Quest a battle is one monster: a group is one of them, no level, no time of the day.
"use strict";

const GP_LANDS = ["pl", "wd", "sd", "po", "mt", "se"], GP_LATE = 1;    // (the grounds, in this order; the groups under so many percent: shown on demand)
// the levels by their colour: from which one, the colour
const GP_LEVELS = [[1, "#7cc89a"], [6, "#b5d46f"], [13, "#f2c14e"], [21, "#ee9d6b"], [29, "#e8888c"]];
const gpTint = (z) => GP_LEVELS[Math.max(0, GP_LEVELS.findLastIndex(([from]) => z.level >= from))][1];
const gpZones = () => ((GL.data && GL.data.groups) || { zones: [] }).zones;
const gpPlaces = (z) => z.maps || z.near;
const gpOne = () => !GL.data.maps4;                          // (Dragon Warrior, Dragon Quest)
const gpAt = (id) => (gpOne() ? glMapSeen(glMapOf(id)) : glPlaceSeen(id));
const gpFoes_ = (z) => z._foes ||= [...new Set(z.line)].map((n) => GL.data.models.find((m) => m.n === gpCard(n) && m.kind === "monsters")).filter(Boolean);      // (a fight's monsters, each by its sheet)
const gpBoss = (z) => { const all = gpFoes_(z), bosses = all.filter((m) => m.boss || (GL.data.battle.bosses || []).includes(m.n)); return bosses.length ? bosses : null; };
const gpSeen = (z) => !GL.seen || (z.line ? (gpBoss(z) || gpFoes_(z)).every((m) => glSeenAs(m, "seen")) && (!!gpBoss(z) || !z.maps.length || z.maps.some(gpAt)) : gpPlaces(z).length ? gpPlaces(z).some(gpAt) : m4Explored("world" + z.world));
// (in the adventure followed: its place entered, a fight's bosses beaten)
const gpThere = (z) => (z.line ? (gpBoss(z) || gpFoes_(z)).every((m) => glBeaten(m)) : (gpPlaces(z).length ? gpPlaces(z) : ["world" + z.world]).some(glMapThere));
const gpMark = (z) => (gpKnown(z) && gpThere(z) ? glThere() : "");
const gpKnown = (z) => gpSeen(z) || glOwned("zone." + z.id);
// a zone's name: the place it is, or the two it is around (the first alone where a list has no room for both), named once explored (or the zone unlocked by hand)
function gpName(z, list) {
  if (z.line) {
    const name = (o) => (gpBoss(o) || gpFoes_(o)).map(glName).join(", "), same = gpZones().filter((o) => o.line && name(o) === name(z));
    return name(z) + (same.length > 1 ? ` (${same.indexOf(z) + 1})` : "");
  }
  if (gpOne()) return gpNameOne(z);
  const all = [...new Set(gpPlaces(z).map((id) => (glAll() || glPlaceSeen(id) || !gpSeen(z) ? (z.maps ? m4Place(id) : m4PlaceOn(id, z.world)) : GL_UNKNOWN)))].sort((a, b) => (a === GL_UNKNOWN) - (b === GL_UNKNOWN));
  if (!all.length) return m4Name("world" + z.world);
  if (!z.maps) return all.slice(0, list && all.slice(0, 2).join().length > 28 ? 1 : 2).join(", ");
  const same = gpZones().filter((o) => o.maps && !o.line && m4Group(o.maps[0]) === m4Group(z.maps[0]) && o.ch[0] === z.ch[0]);      // (a dungeon of several zones: numbered)
  return all[0] + (same.length > 1 ? ` (${same.indexOf(z) + 1})` : "");
}
// (Dragon Warrior's: a place's floors; around the same place, numbered)
function gpNameOne(z) {
  const maps = gpPlaces(z).map(glMapOf), near = (o) => glHidden(o.near.map((id) => (glAll() || gpAt(id) || !gpSeen(o) ? glPlaceName(glMapOf(id)) : GL_UNKNOWN))).join(", ");
  if (z.maps) return glMapName({ ...maps[0], n: [...new Set([maps[0].n, maps[maps.length - 1].n])].join("-") });
  const same = gpZones().filter((o) => o.near && near(o) === near(z));
  return near(z) + (same.length > 1 ? ` (${same.indexOf(z) + 1})` : "");
}
const gpChapters = (ch) => m4ChapterNames(ch);
const gpSea = (z) => !z.maps && Object.keys(z.walk).join() === "se";
// (the moment of the story a zone is first met in: DQ IV's worlds, its fifth chapter or those before; the first of the others' chapters, ages, parts)
const gpEra = (z) => (!z.ch.length || (z.world && !z.maps) ? "" : gpChapters(z.maps || !m4Four() ? z.ch.slice(0, 1) : z.ch[0] < 5 ? [1, 2, 3, 4] : [5, 6]));
const gpHead = (z) => [z.line ? t("gl.grp.story") : z.maps ? t("gl.grp.places") : gpSea(z) ? t("gl.grp.land.se") : gpOne() ? glMapName(glMapOf("world")) : m4Name("world" + z.world), gpEra(z)].filter(Boolean).join(" · ");
const gpSpot = (z) => (!z.maps.length ? "" : gpOne() ? glPlaceName(glMapOf(z.maps[0])).split(/ ?[:：]/)[0] : m4Group(z.maps[0]));      // (its place, whatever the floor)
const gpAtBoss = (z) => (z.line && gpBoss(z) ? `<span class="gplv boss">${esc(t("gl.grp.boss"))}</span>` : "");
// (where a fight of the story is, once explored)
const gpWhere = (z) => (gpOne() ? z.maps.map((id) => (glAll() || gpAt(id) ? glPlaceName(glMapOf(id)) : GL_UNKNOWN)) : z.maps.length ? [...new Set(z.maps.map((id) => (glAll() || glPlaceSeen(id) ? m4Place(id) : GL_UNKNOWN)))] : [m4Name("world0")]).join(", ");
const gpMonster = (n) => GL.data.models.find((m) => m.n === n && (m.kind === "monsters" || m.kind === "forms"));
const gpCard = (n) => { const D = GL.data; D._cards ||= new Map(D.models.filter((m) => m.kind === "monsters").reverse().flatMap((m) => [...(m.forms || []), m.n].map((x) => [x, m.n]))); return D._cards.get(n) ?? n; };      // (the one whose sheet it is on)
const gpWho = (n) => { const m = gpMonster(n); return m && glMet(m) ? glName(m) : GL_UNKNOWN; };
const gpPercent = (p) => { const v = p * 100; return `${(v >= 10 ? Math.round(v) : v >= 0.1 ? Math.round(v * 10) / 10 : "< 0.1").toLocaleString(LANG)} %`; };
const gpBy = (z, time) => z.by.a || z.by[time === 4 || (time === 3 && !m4Four()) ? "n" : "d"];      // (DQ V: from dusk on)

// where a monster comes at random (its numbers), the most often first: [[a zone, its share of the battles there, the time of the day it is for, 0 at any]]
function gpMet(numbers) {
  const share = (groups) => (groups || []).reduce((s, [p, group]) => s + (group.some((x) => numbers.includes(x[0])) ? p : 0), 0);
  return gpZones().filter((z) => !z.line).map((z) => { const d = share(gpBy(z, 2)), n = share(gpBy(z, 4)); return [z, Math.max(d, n), Math.abs(d - n) < 0.05 ? 0 : d > n ? 2 : 4]; }).filter((x) => x[1] > 0.001).sort((a, b) => b[1] - a[1]);
}
const gpMetHtml = (numbers) => { const all = gpMet(numbers).slice(0, 6), told = gpZones().filter((z) => z.line && z.line.some((n) => numbers.includes(n))).filter((z, i, those) => those.findIndex((x) => gpWhere(x) === gpWhere(z) && `${x.ch}` === `${z.ch}`) === i); return all.length + told.length ? `<section class="gpmet"><h3 aria-level="2">${esc(t("gl.grp.met"))}</h3><ul class="gprows">${told.map((z) =>
  `<li><button type="button" class="gprow gptold" data-z="${esc(z.id)}"><span>${esc(gpWhere(z))} <em class="muted small">${esc([t("gl.grp.told"), gpChapters(z.ch)].filter(Boolean).join(" · "))}</em></span></button></li>`).join("")}${all.map(([z, p, time]) =>
  `<li>${gpRow(esc(gpKnown(z) ? gpName(z) : GL_UNKNOWN) + (time ? ` <em class="muted small">${esc(t("gl.map4.time." + time))}</em>` : ""), p, `data-z="${esc(z.id)}"`)}</li>`).join("")}</ul></section>` : ""; };
// how often each monster of a zone comes: [[its number, its share of the battles]], the most often first
function gpShare(z, time) {
  const share = new Map();
  for (const [p, group] of gpBy(z, time)) for (const n of new Set(group.map((x) => x[0]))) share.set(n, (share.get(n) || 0) + p);
  return [...share].sort((a, b) => b[1] - a[1]);
}
const gpDot = () => { const d = devicePixelRatio || 1; return Math.max(1, Math.round(d)) / d; };      // (a pixel of the game at its smallest, a whole number of the screen's: how many of the page's)
// the map of a zone's battles (z.scenes) on a ground, at a time of the day
const gpSceneAt = (z, land, time) => { const id = z.scenes[land] || Object.values(z.scenes)[0], times = id ? glTimesOf(id) : []; return (times.find(([n]) => n === time) || times[0] || [])[1]; };
// every group a zone may send, a line each (men: [[a monster, how many]]); those of the same monsters together where the game draws them first, then how many of each comes (DQ IV): [{p: how often
// they come, kinds, lines: [{key, p, share: of theirs, men}]}]
const gpLines = (z, time) => gpBy(z, time).map(([p, kinds, ways = [[1, kinds.map((x) => x[1])]]]) => ({ p, kinds, lines: ways.map(([share, many]) => {
  const men = kinds.map(([n], i) => [n, many[i]]).filter((x) => x[1]);
  return { key: men.join(), p: p * share, share, men };
}) }));
// monsters on the scenery of their battles, as the bestiary shows a fight (glFight); one never met: its shadow
async function gpTroop(place, men, map) {
  const all = men.map(gpMonster).filter(Boolean), fight = await glFight(place, glLineUp(all), map);
  if (fight) fight.men.forEach(({ cv }, i) => cv.classList.toggle("gpdark", !glMet(all[i])));
}
// a monster on a scenery, its feet at x, y, k pixels of the page a pixel of the game -> its player
function gpStand(place, m, k, x, y) {
  const cv = document.createElement("canvas"), p = glPlayer(cv, glSprite(m));
  p.k = k; glPose(p);
  Object.assign(cv.style, { left: x + (m.at[0] - m.feet[0]) * k + "px", top: y + (m.at[1] - m.feet[1]) * k + "px" });
  cv.classList.toggle("gpdark", !glMet(m));
  place.append(cv);
  return p;
}
const gpShade = (m) => (glMet(m) ? m : { ...m, palettes: m.palettes.map((c) => c.map((x) => x && "#000000")) });      // (one never met: its shadow)
// (Dragon Warrior, Dragon Quest: one of them, its battle's window whole)
function gpRoom(place, scene) {
  const room = place.closest(".gpsheet"), k = glSnap(Math.min((room.clientWidth - 240) / scene.w, (room.clientHeight - 300) / scene.h));
  place.style.width = scene.w * k + "px"; place.style.height = scene.h * k + "px"; room.style.setProperty("--fh", scene.h * k + "px");
}
function gpFoe(place, m, z) {
  const B = GL.data.battle, scene = B[(z.line && m.battle) || z.scenes[""]] || B.dungeon, cv = document.createElement("canvas");
  cv.width = scene.w; cv.height = scene.h; cv.style.width = cv.style.height = "100%";
  gpRoom(place, scene);
  glPaintBattle(cv.getContext("2d"), scene, gpShade(m));
  place.replaceChildren(cv);
}
// (the monsters of a zone side by side, each as its battle shows it, on its card)
const GP_FOE = 68;                                           // (the middle of a battle's window: none is wider)
function gpFoes(place, z, k, more = () => "") {
  const B = GL.data.battle, scene = B[z.scenes[""]];
  place.classList.add("gpfoes");
  place.replaceChildren(...gpShare(z).map(([n, p]) => {
    const m = gpMonster(n), at = document.createElement("span"), cv = document.createElement("canvas");
    cv.width = cv.height = GP_FOE;
    cv.style.width = cv.style.height = GP_FOE * k + "px";
    glPaintBattle(cv.getContext("2d"), scene, gpShade(m), (GP_FOE - scene.w) / 2);
    at.innerHTML = more(p); at.prepend(cv);
    return at;
  }));
}
// The sheet of a zone: its battles, then how often each monster and each group come
function gpSheet(z) {
  const lands = GP_LANDS.filter((l) => l in z.walk), one = gpOne() || !!z.line, said = [z.line ? gpWhere(z) : one ? "" : t("gl.grp.level", { n: z.level }), gpChapters(z.ch)].filter(Boolean).join(" · ");
  return `<div class="gpup"><div class="gimonbox" data-stays="groups"></div><div class="gpin"><h3 aria-level="2">${esc(gpName(z))}${gpMark(z)}</h3><p class="muted">${esc(said)}</p>${z.line ? "" : `<p class="muted gpstep"></p>`}<h4 aria-level="3">${esc(t("gl.grp.in"))}</h4><ul class="gprows gpmen"></ul>${one ? "" : `<h4 aria-level="3">${esc(t("gl.grp.who"))}</h4><ul class="gprows gpshare"></ul>`}</div></div>
    ${gpOne() && !lands.length && !gpForms(z) ? "" : `<div class="gpbar">${gpForms(z) ? '<button type="button" class="btn small glform"></button>' : ""}${gpOne() ? "" : gpTimes()}${lands.length ? `<div class="seg gplands" role="radiogroup" aria-label="${esc(t("gl.grp.ground"))}">${lands.map((l) =>
      `<button type="button" role="radio" data-land="${l}">${esc(t("gl.grp.land." + l))}</button>`).join("")}</div>` : ""}</div>`}
    ${z.line ? "" : `<section class="gpbody"><h4 aria-level="3">${esc(t("gl.groups"))}<span class="jcount"></span><span class="muted gpways">${esc(t("gl.grp.ways"))}</span></h4><ul class="gprows gplist"></ul></section>`}`;
}
const gpTimes = () => `<div class="seg" role="radiogroup" aria-label="${esc(t("gl.map4.time"))}">${[2, 3, 4].map((n) => `<button type="button" role="radio" data-time="${n}">${esc(t("gl.map4.time." + n))}</button>`).join("")}</div>`;
const gpRow = (what, p, more = "") => `<${more ? "button type=\"button\"" : "span"} class="gprow" ${more}><span>${what}</span><i class="gpline"><b style="width:${100 * p}%"></b></i><span class="gppc">${gpPercent(p)}</span></${more ? "button" : "span"}>`;
const gpMen = (men) => men.map(([n, many]) => `<span class="gpwho">${esc(gpWho(n))}${gpOne() ? "" : `<em>×${many}</em>`}</span>`).join("");
// a fight of the story whose boss changes its form: [its numbers, from the one it is met in on], else null
function gpForms(z) {
  const all = z.line && z.line.map((n) => { const forms = glFormsOf(gpMonster(gpCard(n)) || {}).map((m) => m.n); return forms.slice(Math.max(0, forms.indexOf(n))); }).find((x) => x.length > 1);
  return all || null;
}
// what its sheet shows, read first (hub/web/fights.js ftReady): a group (men) of it, the first one by default, on its scenery
function gpReady(z, men) {
  if (gpOne() || !gpKnown(z)) return null;
  const S = GL.zone, lands = GP_LANDS.filter((l) => l in z.walk), all = z.line || (men || gpLines(z, S.time)[0].lines[0].men).flatMap(([n, many]) => Array(many).fill(n));
  return ftReady(glLineUp(all.map(gpMonster).filter(Boolean)), gpSceneAt(z, lands.includes(S.land) ? S.land : lands[0], S.time));
}
function gpBind(z, card) {
  const place = card.querySelector(".gimonbox"), list = card.querySelector(".gplist"), S = GL.zone, lands = GP_LANDS.filter((l) => l in z.walk);
  const forms = gpForms(z), turn = card.querySelector(".glform"), open = (n) => { GL.beast = { key: GL.key, n: gpCard(n) }; glGo("monsters"); };
  let on = null, every = false, form = 0;                     // (the group shown: the same at another time of the day, if it comes then too)
  const men = () => (z.line || on.men.flatMap(([n, many]) => Array(many).fill(n))).map((n) => (forms && n === forms[0] ? forms[form] : n)), foe = (n) => gpWho(n) !== GL_UNKNOWN;
  // (the group on its scenery, then who is in it, by name: a click on one of them, there or here, to its sheet)
  const troop = () => {
    const all = men(), list = card.querySelector(".gpmen");
    if (gpOne()) gpFoe(place, gpMonster(all[0]), z); else gpTroop(place, all, gpSceneAt(z, S.land, S.time));
    list.innerHTML = [...Map.groupBy(all, (n) => n)].map(([n, some]) => { const more = `<span>${esc(gpWho(n))}</span>${some.length > 1 ? `<span class="gppc">×${some.length}</span>` : ""}`; return `<li>${foe(n) ? `<button type="button" class="gprow gptold" data-n="${n}" title="${esc(t("gl.grp.beast"))}">${more}</button>` : `<span class="gprow gptold mystery">${more}</span>`}</li>`; }).join("");
    list.querySelectorAll("[data-n]").forEach((b) => (b.onclick = () => open(+b.dataset.n)));
    const at = (ev) => (gpOne() ? all[0] : all[Math.max(0, ftWhich(place, glLineUp(all.map(gpMonster).filter(Boolean)), ev))]);
    place.classList.toggle("ftclick", all.some(foe)); place.title = all.some(foe) ? t("gl.grp.beast") : "";
    place.onclick = (ev) => { const n = at(ev); if (foe(n)) open(n); };
    if (turn) turn.textContent = t(form < forms.length - 1 ? "gl.form.next" : "gl.form.first");
  };
  if (turn) turn.onclick = async () => {                      // (its next form, changed into as in the game where it is played)
    if (place.ftbusy || place.ftend) return;
    if (!gpOne() && form < forms.length - 1) await ftChange(place, forms[form], forms[form + 1]);
    if (!card.isConnected) return;
    form = (form + 1) % forms.length; troop();
  };
  const rows = () => {
    const all = gpLines(z, S.time), lines = all.flatMap((g) => g.lines), share = card.querySelector(".gpshare");
    if (share) {
      share.innerHTML = gpShare(z, S.time).map(([n, p]) => `<li>${gpRow(esc(gpWho(n)), p, foe(n) ? `data-n="${n}" title="${esc(t("gl.grp.beast"))}"` : "")}</li>`).join("");
      share.querySelectorAll("[data-n]").forEach((b) => (b.onclick = () => open(+b.dataset.n)));
    }
    if (!list) return;
    on = (on && (lines.find((x) => x.key === on.key) || (all.find((g) => g.kinds.map((k) => k[0]).join() === on.men.map((k) => k[0]).join()) || { lines: [] }).lines[0])) || lines[0];
    const seen = (g, x, i) => every || x === on || (x.p * 100 >= GP_LATE || !i) && (g.p * 100 >= GP_LATE || all.indexOf(g) < 3), left = lines.length - all.reduce((sum, g) => sum + g.lines.filter((x, i) => seen(g, x, i)).length, 0);
    if (left === 1) { every = true; return rows(); }        // (one more line rather than a button for it)
    const row = (x, p) => `<li>${gpRow(gpMen(x.men), p, `data-g="${x.key}" aria-pressed="${x === on}"`)}</li>`;
    list.innerHTML = all.map((g) => { const kept = g.lines.filter((x, i) => seen(g, x, i)); return !kept.length ? "" : g.lines.length < 2 ? row(g.lines[0], g.p)
      : `<li class="gpsame">${gpRow(g.kinds.map(([n]) => `<span class="gpwho">${esc(gpWho(n))}</span>`).join(""), g.p)}<ul class="gprows">${kept.map((x) => row(x, x.share)).join("")}</ul></li>`; }).join("")
      + (left ? `<li><button type="button" class="btn small gpmore">${esc(t("gl.grp.more", { n: left }))}</button></li>` : "");
    card.querySelector(".gpbody .jcount").textContent = lines.length;
    card.querySelector(".gpways").hidden = lines.length === all.length;
    const buttons = [...list.querySelectorAll("[data-g]")];
    buttons.forEach((b) => (b.onclick = () => { const one = lines.find((x) => x.key === b.dataset.g); onceReady(place, gpReady(z, one.men), () => { on = one; buttons.forEach((x) => x.setAttribute("aria-pressed", x === b)); troop(); }); }));
    const more = list.querySelector(".gpmore");
    if (more) more.onclick = () => { every = true; rows(); (list.querySelector("[aria-pressed=true]") || list).focus(); };
  };
  const bar = () => {
    const scene = z.scenes[S.land] || Object.values(z.scenes)[0], looks = new Set((!gpOne() && scene ? glTimesOf(scene) : []).map(([n]) => n)), can = (n) => n === 2 || looks.has(n) || (n === 4 && !z.by.a);
    if (!can(S.time)) S.time = 2;
    card.querySelectorAll("[data-time]").forEach((b) => { const n = +b.dataset.time; b.setAttribute("aria-checked", n === S.time); b.disabled = !can(n); b.title = can(n) ? "" : t("gl.view.time.none"); });
    card.querySelectorAll("[data-land]").forEach((b) => b.setAttribute("aria-checked", b.dataset.land === S.land));
    if (!z.line) card.querySelector(".gpstep").textContent = t("gl.grp.steps", { n: z.walk[z.maps ? "" : S.land] });
  };
  if (!lands.includes(S.land)) S.land = lands[0];
  const redo = () => { bar(); rows(); troop(); };
  card.querySelectorAll("[data-time]").forEach((b) => (b.onclick = () => { S.time = +b.dataset.time; onceReady(place, gpReady(z, on && on.men), redo); }));
  card.querySelectorAll("[data-land]").forEach((b) => (b.onclick = () => { S.land = b.dataset.land; onceReady(place, gpReady(z, on && on.men), redo); }));
  if (!gpOne()) arrowList(card.querySelector(".gpbar .seg"), "button:not(:disabled)", (x) => x.click(), true);
  if (lands.length) arrowList(card.querySelector(".gplands"), "button", (x) => x.click(), true);
  redo();
  ftSized(place, troop);
}

// --- the two views ---
const gpView = () => (store("hub.gallery.grpview") === "cards" ? "cards" : "map");
const gpViews = () => `<div class="seg gpviews" role="radiogroup" aria-label="${esc(t("gl.grp.view"))}">${["map", "cards"].map((v) => `<button type="button" role="radio" data-view="${v}" aria-checked="${v === gpView()}">${esc(t("gl.grp.view." + v))}</button>`).join("")}</div>`;
const gpFirst = () => (gpZones().find(gpKnown) || gpZones()[0]).id;      // (the zone shown at first)
function gpTurn(view) { store("hub.gallery.grpview", view); GL.zone.turned = GL.zone.id !== gpFirst(); glControls(); return glShow(); }
const gpKey = (z) => "zone." + z.id;
const gpHand = (z) => gpKnown(z) && glByHand("monsters", !!GL.seen && gpSeen(z), gpKey(z));
const gpLegend = () => (gpOne() ? "" : `<div class="gplegend"><span>${esc(t("gl.grp.scale"))}</span>${GP_LEVELS.map(([a, c], i) => `<span><i style="background:${c}"></i>${esc(GP_LEVELS[i + 1] ? t("gl.grp.scale.to", { a, b: GP_LEVELS[i + 1][0] - 1 }) : t("gl.grp.scale.over", { a }))}</span>`).join("")}</div>`);
const gpPill = (z) => `<span class="gplv" style="--tint:${gpTint(z)}">${esc(t("gl.grp.lv", { n: z.level }))}</span>`;
function gpShow(fresh) {
  const box = $("gl-grid");
  box.onwheel = box.onpointerdown = box.onpointermove = box.onpointerup = box.onpointercancel = box.ondblclick = null;
  box.style.backgroundImage = "";
  glGameFont();
  if (!GL.zone || GL.zone.key !== GL.key) GL.zone = { key: GL.key, time: 2 };
  if (!gpZones().some((z) => z.id === GL.zone.id)) GL.zone.id = gpFirst();
  box.classList.toggle("gpcards", gpView() === "cards");
  if (gpView() === "cards") gpCards(box, fresh); else gpMap(box);
}

// --- the map: a world, its zones (a chapter's), or the dungeons, at the left; the one chosen at the right ---
// a world seen from afar, a pixel a tile (its tile's mean colour in the game's own picture): {w, h, px, sea(a tile)}
async function gpFar(n) {
  if (!gpOne()) {
    const w = (await m4Worlds())[n], rgb = atob(w.tints), px = new Uint8ClampedArray(4 * w.tiles.length).fill(255);
    w.tiles.forEach((tile, i) => { for (let k = 0; k < 3; k++) px[4 * i + k] = rgb.charCodeAt(3 * (tile & 0xFFF) + k); });
    return { w: w.w, h: w.h, px, sea: (i) => !!(w.kinds[i] & 4) || (w.kinds[i] & 9) === 8 };      // (a coast not walked on: the sea's)
  }
  const m = glMapOf("world"), cv = document.createElement("canvas"), g = cv.getContext("2d"), cells = atob(m.cells);
  cv.width = m.w; cv.height = m.h;
  g.imageSmoothingQuality = "high";
  g.drawImage(glMapCanvas(m, undefined, true), 16, 16, 16 * m.w, 16 * m.h, 0, 0, m.w, m.h);
  return { w: m.w, h: m.h, px: g.getImageData(0, 0, m.w, m.h).data, sea: (i) => { const c = cells.charCodeAt(i); return c === 15 || c > 23; } };      // (its water, with its shores)
}
// where a zone's name stands on its world: the square with the most of it around, the middle of its tiles there
function gpMiddle(squares, count) {
  const many = (x, y) => (count.get(x + 100 * y) || [0])[0], around = ([x, y]) => [-1, 0, 1].reduce((s, dy) => s + [-1, 0, 1].reduce((r, dx) => r + many(x + dx, y + dy) * (dx || dy ? 1 : 2), 0), 0);
  const [x, y] = squares.reduce((a, b) => (around(b) > around(a) ? b : a)), [n, sx, sy] = count.get(x + 100 * y);
  return [sx / n + 0.5, sy / n + 0.5];
}
async function gpWorld(stage, world, table, choose) {
  const side = GL.data.groups.side || 16, d = devicePixelRatio || 1, zones = gpZones().filter((z) => !z.maps && z.world === world), css = getComputedStyle(stage), far = await gpFar(world).catch(() => null);
  if (!far || !stage.isConnected) return;
  const whole = zones.find((z) => !Object.keys(z.squares).length), here = zones.filter((z) => z === whole || z.squares[table]), known = new Map(here.map((z) => [z, gpKnown(z)])), every = here.every((z) => known.get(z));
  const land = new Map(), sea = new Map(), sq = (x, y) => Math.floor(x / side) + 100 * Math.floor(y / side);
  for (const z of here) for (const [x, y] of z.squares[table] || []) (gpSea(z) ? sea : land).set(x + 100 * y, z);
  // each tile's zone, how many tiles a zone has in each square (and where), the squares not known yet: their lands covered
  const at = new Array(far.w * far.h), count = new Map(here.map((z) => [z, new Map()])), dark = new Set();
  for (let i = 0; i < at.length; i++) {
    const x = i % far.w, y = Math.floor(i / far.w), q = sq(x, y), z = (at[i] = whole || (far.sea(i) ? sea : land).get(q) || null);
    if (!every && !far.sea(i) && !known.get(z)) dark.add(q);
    if (!z || (whole && far.sea(i))) continue;
    const c = count.get(z), n = c.get(q) || c.set(q, [0, 0, 0]).get(q);
    n[0]++; n[1] += x; n[2] += y;
  }
  const small = document.createElement("canvas"), g = small.getContext("2d"), accent = css.getPropertyValue("--accent"), veil = glVeil();
  small.width = far.w; small.height = far.h;
  g.putImageData(new ImageData(far.px, far.w), 0, 0);
  const paint = (i) => (dark.has(sq(i % far.w, Math.floor(i / far.w))) ? [veil, 1] : at[i] && known.get(at[i]) ? [gpOne() ? accent : gpTint(at[i]), gpOne() || far.sea(i) ? 0.34 : 0.52] : ["#000", 0.42]);
  for (let y = 0; y < far.h; y++) for (let x = 0, from = 0, was = null; x <= far.w; x++) {      // (the tiles alike of a row at once)
    const p = x < far.w ? paint(y * far.w + x) : null;
    if (was && (!p || p[0] !== was[0] || p[1] !== was[1])) { g.globalAlpha = was[1]; g.fillStyle = was[0]; g.fillRect(from, y, x - from, 1); from = x; }
    was = p;
  }
  // at a whole number of the screen's pixels a tile, as big as there is room for; its zones' edges, the one chosen outlined
  const W = stage.clientWidth, k = Math.max(1, Math.floor(Math.min(W, Math.max(stage.clientHeight, Math.min(W, 400))) * d / Math.max(far.w, far.h)));
  const make = () => Object.assign(document.createElement("canvas"), { width: far.w * k, height: far.h * k }), cv = make(), over = make(), mark = make(), v = cv.getContext("2d");
  v.imageSmoothingEnabled = false; v.drawImage(small, 0, 0, cv.width, cv.height);
  const most = Math.ceil(far.w / side), last = Math.ceil(far.h / side), thin = Math.max(1, Math.round(d));
  const edges = (c, wide, apart) => {                        // (between two squares told apart, the world's own edge kept inside its picture)
    const s = side * k, keep = (p, end) => Math.max(0, Math.min(end - wide, Math.min(p, end) - wide / 2));
    for (let y = 0; y <= last; y++) for (let x = 0; x <= most; x++) {
      if (y < last && apart(x, y, x - 1, y)) c.fillRect(keep(x * s, cv.width), y * s - wide / 2, wide, s + wide);
      if (x < most && apart(x, y, x, y - 1)) c.fillRect(x * s - wide / 2, keep(y * s, cv.height), s + wide, wide);
    }
  };
  const out = (x, y) => x < 0 || y < 0 || x >= most || y >= last, zone = (x, y) => (out(x, y) ? null : land.get(x + 100 * y) || sea.get(x + 100 * y) || whole || null);
  v.fillStyle = "rgba(255, 255, 255, .6)"; edges(v, thin, (x, y, a, b) => out(x, y) !== out(a, b) || zone(x, y) !== zone(a, b));
  // a zone outlined on a layer, its own tiles covered (as the theme covers the one chosen: theme.css --zone; the one under the pointer: a light veil)
  const masks = new Map(), mask = (z) => {
    if (!masks.has(z)) {
      const own = Object.assign(document.createElement("canvas"), { width: far.w, height: far.h }), c = own.getContext("2d"), px = c.createImageData(far.w, far.h);
      at.forEach((x, i) => { if (x === z && !(whole && far.sea(i))) px.data[4 * i + 3] = 255; });
      c.putImageData(px, 0, 0);
      masks.set(z, `url(${own.toDataURL()})`);
    }
    return masks.get(z);
  };
  const holder = document.createElement("div"), light = (layer, z, wides) => {
    const c = layer.getContext("2d"), squares = z && new Set((z.squares[table] || []).map(([x, y]) => x + 100 * y)), has = (x, y) => !out(x, y) && (z === whole || squares.has(x + 100 * y));
    c.clearRect(0, 0, layer.width, layer.height);
    holder.querySelectorAll(".gpfill." + layer.className).forEach((x) => { x.hidden = !z; if (z) x.style.setProperty("--own", mask(z)); });
    if (z) for (const [colour, wide] of wides) { c.fillStyle = colour; edges(c, wide * thin, (x, y, a, b) => has(x, y) !== has(a, b)); }
  };
  mark.className = "mark"; over.className = "over";
  holder.className = "gpworld"; holder.style.width = cv.width / d + "px"; holder.style.height = cv.height / d + "px"; holder.style.setProperty("--sq", side * k / d + "px");
  const label = here.map((z) => [z, gpMiddle([...count.get(z).keys()].map((q) => [q % 100, Math.floor(q / 100)]), count.get(z))]).sort((a, b) => a[1][1] - b[1][1]);
  holder.innerHTML = label.map(([z, [x, y]]) => `<button type="button" class="gpz${known.get(z) ? "" : " unmet"}" data-z="${esc(z.id)}" style="left:${100 * x / far.w}%; top:${100 * y / far.h}%; --tint:${gpOne() ? "var(--accent)" : gpTint(z)}" aria-label="${
    esc(known.get(z) ? [gpName(z), gpOne() ? "" : t("gl.grp.level", { n: z.level })].filter(Boolean).join(", ") : t("bonus.unveil") + " : " + GL_UNKNOWN)}">${known.get(z) ? (gpOne() ? "" : z.level) : "?"}</button>`).join("");
  holder.insertAdjacentHTML("afterbegin", ["rest mark", "mark", "over"].map((c) => `<i class="gpfill ${c}" hidden></i>`).join(""));
  holder.prepend(cv); holder.querySelector(".over").after(mark, over);
  stage.style.background = `rgb(${g.getImageData(0, 0, 1, 1).data.slice(0, 3).join()})`;      // (its sea goes on around it)
  stage.replaceChildren(holder);
  const of = (id) => here.find((x) => x.id === id), pick = (id) => {
    holder.querySelectorAll(".gpz").forEach((b) => b.setAttribute("aria-pressed", b.dataset.z === id));
    light(mark, of(id), [["#fff", 7], ["#101828", 3]]);
  };
  const under = (ev) => { const r = cv.getBoundingClientRect(), x = Math.floor((ev.clientX - r.left) / r.width * far.w), y = Math.floor((ev.clientY - r.top) / r.height * far.h); return x < 0 || y < 0 || x >= far.w || y >= far.h ? null : at[y * far.w + x] || zone(Math.floor(x / side), Math.floor(y / side)); };
  const pointed = (ev) => { const b = ev.target.closest(".gpz"); return b ? of(b.dataset.z) : under(ev); };
  let at_ = null;
  const point = (z) => { if (z === at_) return; at_ = z; light(over, z, [["#101828", 5], ["#fff", 2]]); holder.style.cursor = z ? "pointer" : ""; holder.title = z ? (known.get(z) ? gpName(z) : GL_UNKNOWN) : ""; };
  holder.onclick = (ev) => { const z = pointed(ev); if (z) choose(z); };
  holder.onpointermove = (ev) => point(pointed(ev));
  holder.onpointerleave = () => point(null);
  arrowList(holder, ".gpz", (b) => b.click(), "grid");
  return pick;
}
function gpMap(box) {
  const S = GL.zone, zones = gpZones(), of = (id) => zones.find((z) => z.id === id), worlds = [...new Set(zones.filter((z) => !z.maps).map((z) => z.world))], met = (n) => !n || zones.some((z) => z.world === n && gpKnown(z));
  const z0 = of(S.id), on = (z) => (z.line ? "told" : z.maps ? "maps" : z.world), listed = (w) => w === "maps" || w === "told", tables = (w) => [...new Set(zones.filter((z) => !z.maps && z.world === w).flatMap((z) => Object.keys(z.squares)))].sort();
  S.world = on(z0);
  if (!z0.maps && !(S.table in z0.squares)) S.table = Object.keys(z0.squares)[0];
  box.innerHTML = `<div class="gpm"><div class="panel gppick"><div class="gphead"><div class="seg gpworlds" role="radiogroup" aria-label="${esc(t("mg.col.place"))}">${[...worlds, "maps", ...(zones.some((z) => z.line) ? ["told"] : [])].map((w) =>
      `<button type="button" role="radio" data-w="${w}">${esc(w === "maps" ? t("gl.grp.dungeons") : w === "told" ? t("gl.grp.story") : !met(w) ? GL_UNKNOWN : gpOne() ? glMapName(glMapOf("world")) : m4Name("world" + w))}</button>`).join("")}</div>
    <button type="button" class="btn small dd gptable" aria-haspopup="listbox" title="${esc(t("gl.map4.chapters"))}"></button></div><div class="gpstage"></div>${gpLegend()}</div><div class="gpsheet"></div></div>`;
  const stage = box.querySelector(".gpstage"), shown = box.querySelector(".gpsheet"), table = box.querySelector(".gptable"), chapter = (n) => gpChapters(GL.data.groups.tables[n]);
  let pick = () => {};
  const sheet = (first) => {
    const z = of(S.id), b = gpKey(z), known = gpKnown(z), hand = gpHand(z), came = glCame(b, hand) ? " glreveal" : "", html = `<article class="panel gps${known ? "" : " unmet"}${hand ? " glmanual" : ""}${came}" data-v="${esc(b)}">${known && !hand ? "" : glPress(!known, t(known ? "bonus.hide" : "bonus.unveil"), known ? gpName(z) : GL_UNKNOWN, known)}${
      known ? gpSheet(z) : `<div class="gpup"><div class="gimonbox">${glItemQ()}</div><div class="gpin"><h3 aria-level="2" class="mystery">${GL_UNKNOWN}</h3></div></div>`}</article>`;
    const card = first ? ((shown.innerHTML = html), shown.firstElementChild) : swap(shown, html), press = card.querySelector(".glpress");
    if (press) press.onclick = () => (known ? glHide(b) : glUnveil(b));
    if (known) gpBind(z, card); else if (gpOne()) gpRoom(card.querySelector(".gimonbox"), GL.data.battle.dungeon); else ftWhole(card.querySelector(".gimonbox"));
  };
  const choose = (z) => onceReady(shown, gpReady(z), () => { S.was = of(S.id); S.id = z.id; pick(z.id); sheet(); });
  const draw = async () => {
    const w = S.world, w0 = (S.drawn = {});
    box.querySelectorAll("[data-w]").forEach((b) => b.setAttribute("aria-checked", b.dataset.w === String(w)));
    table.hidden = listed(w) || tables(w).length < 2;
    if (!table.hidden) table.innerHTML = `<span class="strong">${esc(chapter(S.table))}</span><span class="caret">▾</span>`;
    stage.classList.toggle("gplaces", listed(w));
    if (stage.nextElementSibling) stage.nextElementSibling.hidden = w === "told";      // (no level for the story's fights)
    if (!listed(w)) {
      const p = await waitFor(gpWorld(stage, w, S.table, choose));
      if (S.drawn === w0 && p) { pick = p; pick(S.id); }
      return;
    }
    stage.style.background = "";
    // (a chapter after another, in each the zones or the fights of a place together, on lines of their own)
    const heads = Map.groupBy(zones.filter((z) => on(z) === w), (z) => (z.ch.length ? gpChapters([z.ch[0]]) : ""));
    stage.innerHTML = [...heads].map(([h, all]) => `<section>${h ? `<h3 aria-level="2">${esc(h)}<span class="jcount">${all.filter(gpKnown).length}/${all.length}</span></h3>` : ""}${[...Map.groupBy(all, gpSpot).values()].map((own) =>
      `${w === "told" ? `<h4 class="muted small" aria-level="3">${esc(gpWhere(own[0]))}</h4>` : ""}<div class="gpds">${own.map((z) =>
        `<button type="button" class="gpd${gpKnown(z) ? "" : " unmet"}${gpHand(z) ? " glmanual" : ""}" data-z="${esc(z.id)}"><span>${gpKnown(z) ? esc(gpName(z)) : `<span class="mystery">${GL_UNKNOWN}</span>`}</span>${gpMark(z)}${gpKnown(z) ? (z.line ? gpAtBoss(z) : gpOne() ? "" : gpPill(z)) : ""}</button>`).join("")}</div>`).join("")}</section>`).join("");
    pick = (id) => stage.querySelectorAll(".gpd").forEach((b) => b.setAttribute("aria-pressed", b.dataset.z === id));
    pick(S.id);
    stage.querySelectorAll(".gpd").forEach((b) => (b.onclick = () => choose(of(b.dataset.z))));
    arrowList(stage, ".gpd", (b) => b.click(), "grid");
    const held = stage.querySelector(".gpd[aria-pressed=true]");
    if (held) held.scrollIntoView({ block: "nearest" });
  };
  // (another world, another chapter: its first zone known, but the one chosen where it is there too)
  const turn = (world, asked = S.table) => {
    const tab = listed(world) || tables(world).includes(asked) ? asked : tables(world).pop();
    const here = zones.filter((z) => on(z) === world && (listed(world) || !Object.keys(z.squares).length || z.squares[tab])), next = here.some((z) => z.id === S.id) ? null : here.find(gpKnown) || here[0];
    onceReady(shown, Promise.all([next && gpReady(next), gpOne() ? null : m4Worlds()]), () => { S.world = world; S.table = tab; if (next) { S.id = next.id; sheet(); } draw(); });
  };
  box.querySelectorAll("[data-w]").forEach((b) => (b.onclick = () => turn(listed(b.dataset.w) ? b.dataset.w : +b.dataset.w)));
  arrowList(box.querySelector(".gpworlds"), "button", (b) => b.click(), true);
  table.onclick = () => dropdown(table, tables(S.world).map((n) => ({ value: n, label: chapter(n) })), S.table, (n) => turn(S.world, n));
  sheet(true);
  let was = "";
  new ResizeObserver(([e], me) => { const now = e.contentRect.width + "x" + Math.round(e.contentRect.height); if (!stage.isConnected) me.disconnect(); else if (was && was !== now && !listed(S.world)) draw(); was = now; }).observe(box.querySelector(".gppick"));
  return draw();
}

// --- the zones, a card each: their monsters on the scenery of their battles, those that come the most often first, how often each comes ---
async function gpLine(place, z, time) {
  const k = gpDot(), share = gpShare(z, time), pc = (p) => `<b class="gpp">${gpPercent(p)}</b>`;
  if (gpOne()) { gpFoes(place, z, k, pc); return; }
  const map = gpSceneAt(z, GP_LANDS.find((l) => l in z.walk), time), W = place.clientWidth, H = place.clientHeight, widths = GL.data.groups.widths, shown = [];
  let used = 0;
  for (const [n, p] of z.line ? z.line.map((x) => [x, 0]) : share) {
    const wide = Math.max(widths[n] * k, 42) + 4;
    if (used + wide > W - 8) break;
    shown.push([gpMonster(n), p, wide]); used += wide;
  }
  await Promise.all([glAtlases({ models: shown.map((x) => x[0]) }), map && picture(glSceneUrl(map, true))]);
  if (!place.isConnected) return;
  place.innerHTML = (map ? `<img src="${glSceneUrl(map, true)}" alt="" draggable="false">` : "") + (!z.line && shown.length < share.length ? `<b class="gpp gpplus">+${share.length - shown.length}</b>` : "");
  let x = Math.round((W - used) / 2);
  for (const [m, p, wide] of shown) {
    const mid = Math.round((x + wide / 2) / k) * k;
    gpStand(place, m, k, mid, H - 26 * k);
    if (!z.line) { place.insertAdjacentHTML("beforeend", pc(p)); place.lastElementChild.style.left = mid + "px"; }
    x += wide;
  }
}
function gpCards(box, fresh) {
  const S = GL.zone, zones = gpZones(), by = new Map(zones.map((z) => [gpKey(z), z])), level = !gpOne() && store("hub.gallery.grpsort") === "level";
  const card = (z) => {
    const b = gpKey(z), known = gpKnown(z), hand = gpHand(z), came = glCame(b, hand) ? " glreveal" : "", share = known ? gpShare(z, S.time) : [];
    return known ? `<article class="panel gpc${hand ? " glmanual" : ""}${came}" data-v="${esc(b)}">${hand ? glPress(false, t("bonus.hide"), gpName(z), true) : ""}<button type="button" class="gpcb"><span class="gppic"></span>${z.line ? gpAtBoss(z) : gpOne() ? "" : gpPill(z)}<span class="gpct"><b>${esc(gpName(z, true))}${gpMark(z)}</b><span class="muted small">${
      esc(z.line ? gpWhere(z) : glHidden(share.map(([n]) => gpWho(n))).join(", "))}</span></span></button></article>`
      : `<article class="panel gpc unmet${came}" data-v="${esc(b)}">${glPress(true, t("bonus.unveil"), GL_UNKNOWN)}<span class="gppic">${glItemQ()}</span><span class="gpct"><b class="mystery">${GL_UNKNOWN}</b></span></article>`;
  };
  // (in the order of the story: a chapter's worlds, its dungeons, its fights; or by level, the fights, that have none, after)
  const part = (z) => (z.maps || !m4Four() ? z.ch[0] || 0 : z.ch[0] < 5 ? 1 : 5);
  const heads = level ? new Map([["", [...zones].sort((a, b) => gpKnown(b) - gpKnown(a) || !!a.line - !!b.line || (gpKnown(a) && !a.line ? a.level - b.level : 0))]])
    : Map.groupBy(gpOne() ? zones : [...zones].sort((a, b) => part(a) - part(b) || !!a.maps - !!b.maps || !!a.line - !!b.line || (a.maps ? 0 : a.world - b.world || gpSea(a) - gpSea(b) || a.level - b.level)), gpHead);
  box.innerHTML = (gpOne() ? "" : `<div class="gpcbar">${gpTimes()}<button type="button" class="btn small dd" aria-haspopup="listbox"><span class="muted">${esc(t("gl.grp.sort"))}</span><span class="strong">${esc(t("gl.grp.sort." + (level ? "level" : "place")))}</span><span class="caret">▾</span></button>${gpLegend()}</div>`)
    + [...heads].map(([h, all]) => `<section>${h ? `<h3 aria-level="2">${esc(h)}<span class="jcount">${all.filter(gpKnown).length}/${all.length}</span></h3>` : ""}<div class="gpcs">${all.map(card).join("")}</div></section>`).join("");
  const redo = (sel) => { const y = box.scrollTop; gpCards(box); box.scrollTop = y; box.querySelector(sel).focus(); };
  box.querySelectorAll("[data-time]").forEach((b) => { b.setAttribute("aria-checked", +b.dataset.time === S.time); b.onclick = () => { S.time = +b.dataset.time; redo(`[data-time="${S.time}"]`); }; });
  if (!gpOne()) arrowList(box.querySelector(".gpcbar .seg"), "button", (x) => x.click(), true);
  const sort = box.querySelector(".gpcbar .dd");
  if (sort) sort.onclick = () => dropdown(sort, ["place", "level"].map((v) => ({ value: v, label: t("gl.grp.sort." + v) })), level ? "level" : "place", (v) => { store("hub.gallery.grpsort", v); redo(".gpcbar .dd"); });
  box.querySelectorAll(".gpc").forEach((el) => {
    const b = el.dataset.v, press = el.querySelector(".glpress"), open = el.querySelector(".gpcb");
    if (press) press.onclick = () => (el.classList.contains("unmet") ? glUnveil(b) : glHide(b));
    if (open) open.onclick = () => { S.id = by.get(b).id; gpTurn("map"); };
  });
  arrowList(box, ".gpc :is(.gpcb, .glpress:not(.alone))", null, "grid");
  glNear(box, box.querySelectorAll(".gpc:not(.unmet)"), (el) => gpLine(el.querySelector(".gppic"), by.get(el.dataset.v), S.time));
  if (!fresh) return;
  box.scrollTop = 0;
  if (S.turned) box.querySelector(`[data-v="${CSS.escape("zone." + S.id)}"]`).scrollIntoView({ block: "center" });      // (come from the map: the one chosen there)
  S.turned = false;
}
