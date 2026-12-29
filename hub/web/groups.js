// The Groups tab (hub/encounters.py): every place where monsters come at random, the worlds' zones and the dungeons, beside the one chosen: where it is, its level, how many
// steps from a battle to the next, how often each monster comes, each group and its chance, shown on the scenery of its battles as the game lines it up. In Dragon Warrior
// and Dragon Quest a battle is one monster: the zone's side by side, no group, no level, no time of the day.
"use strict";

const GP_LANDS = ["pl", "wd", "sd", "po", "mt", "se"], GP_LATE = 1;    // (the grounds, in this order; the groups under so many percent: shown on demand)
const GP_ICON = "M12 4c1.500 2 4.500 3.800 4.500 7a4.500 4.500 0 0 1-9 0c0-3.200 3-5 4.500-7zM5 14c-1.500.8-2.500 2.300-2.500 4a3 3 0 0 0 3 3h13a3 3 0 0 0 3-3c0-1.700-1-3.200-2.500-4";
const gpZones = () => ((GL.data && GL.data.groups) || { zones: [] }).zones;
const gpPlaces = (z) => z.maps || z.near;
const gpOne = () => !GL.data.maps4;                          // (Dragon Warrior, Dragon Quest)
const gpAt = (id) => (gpOne() ? glAllMaps() || glOfficial("maps") || glMapOwned(glMapOf(id)) : glPlaceSeen(id));
const gpSeen = (z) => !GL.seen || (gpPlaces(z).length ? gpPlaces(z).some(gpAt) : m4Explored("world" + z.world));
const gpKnown = (z) => gpSeen(z) || glOwned("zone." + z.id);
// a zone's name: the place it is, or the two it is around (the first alone where a list has no room for both), named once explored (or the zone unlocked by hand)
function gpName(z, list) {
  if (gpOne()) return gpNameOne(z);
  const all = [...new Set(gpPlaces(z).map((id) => (glAll() || glPlaceSeen(id) || !gpSeen(z) ? (z.maps ? m4Place(id) : m4PlaceOn(id, z.world)) : GL_UNKNOWN)))].sort((a, b) => (a === GL_UNKNOWN) - (b === GL_UNKNOWN));
  if (!all.length) return m4Name("world" + z.world);
  if (!z.maps) return all.slice(0, list && all.slice(0, 2).join().length > 28 ? 1 : 2).join(", ");
  const same = gpZones().filter((o) => o.maps && m4Group(o.maps[0]) === m4Group(z.maps[0]) && o.ch[0] === z.ch[0]);      // (a dungeon of several zones: numbered)
  return all[0] + (same.length > 1 ? ` (${same.indexOf(z) + 1})` : "");
}
// (Dragon Warrior's: a place's floors; around the same place, numbered)
function gpNameOne(z) {
  const maps = gpPlaces(z).map(glMapOf), near = (o) => glHidden(o.near.map((id) => (glAll() || gpAt(id) || !gpSeen(o) ? glPlaceName(glMapOf(id)) : GL_UNKNOWN))).join(", ");
  if (z.maps) return glMapName({ ...maps[0], n: [...new Set([maps[0].n, maps[maps.length - 1].n])].join("-") });
  const same = gpZones().filter((o) => o.near && near(o) === near(z));
  return near(z) + (same.length > 1 ? ` (${same.indexOf(z) + 1})` : "");
}
const gpChapters = (ch) => m4ChapterNames(ch.filter((n) => n < 6));
const gpSea = (z) => !z.maps && Object.keys(z.walk).join() === "se";
const gpHead = (z) => [z.maps ? t("gl.grp.places") : gpSea(z) ? t("gl.grp.land.se") : gpOne() ? glMapName(glMapOf("world")) : m4Name("world" + z.world), z.world ? "" : gpChapters(z.maps ? z.ch.slice(0, 1) : z.ch)].filter(Boolean).join(" · ");
const gpMonster = (n) => GL.data.models.find((m) => m.n === n && (m.kind === "monsters" || m.kind === "forms"));
const gpCard = (n) => (GL.data.models.find((m) => m.kind === "monsters" && (m.n === n || (m.forms || []).includes(n))) || { n }).n;      // (the one whose sheet it is on)
const gpWho = (n) => { const m = gpMonster(n); return m && glMet(m) ? glName(m) : GL_UNKNOWN; };
const gpPercent = (p) => { const v = p * 100; return `${(v >= 10 ? Math.round(v) : v >= 0.1 ? Math.round(v * 10) / 10 : "< 0.1").toLocaleString(LANG)} %`; };
const gpBy = (z, time) => z.by.a || z.by[time === 4 || (time === 3 && !m4Four()) ? "n" : "d"];      // (DQ V: from dusk on)
// (the scenery of a ground)
const gpScene = (z, land) => z.scenes[land] || Object.values(z.scenes)[0];

// where a monster comes at random (its numbers), the most often first: [[a zone, its share of the battles there, the time of the day it is for, 0 at any]]
function gpMet(numbers) {
  const share = (groups) => (groups || []).reduce((s, [p, group]) => s + (group.some((x) => numbers.includes(x[0])) ? p : 0), 0);
  return gpZones().map((z) => { const d = share(gpBy(z, 2)), n = share(gpBy(z, 4)); return [z, Math.max(d, n), Math.abs(d - n) < 0.05 ? 0 : d > n ? 2 : 4]; }).filter((x) => x[1] > 0.001).sort((a, b) => b[1] - a[1]);
}
const gpMetHtml = (numbers) => { const all = gpMet(numbers).slice(0, 6); return all.length ? `<section class="gpmet"><h4>${esc(t("gl.grp.met"))}</h4><ul class="gprows">${all.map(([z, p, time]) =>
  `<li>${gpRow(esc(gpKnown(z) ? gpName(z) : GL_UNKNOWN) + (time ? ` <em class="muted small">${esc(t("gl.map4.time." + time))}</em>` : ""), p, all[0][1], `data-z="${esc(z.id)}"`)}</li>`).join("")}</ul></section>` : ""; };
// A group on the scenery of its battles as the game lines it up (BattleMonsterDraw2::setup: side by side, each in the middle of its own room), as many of each as the game
// may draw; one never met: its shadow
async function gpTroop(place, group, map) {
  const W = place.clientWidth, H = place.clientHeight, d = devicePixelRatio || 1, whole = (v) => Math.round(v * d) / d;
  if (!W) return;
  const want = (place.want = {}), B = GL.data.battle, k = glSnap(Math.min(W / (B.w + 4), H / 150)), at = [whole(W / 2), whole(H * 0.84)], widths = GL.data.groups.widths;
  const all = group.flatMap(([n, a, b]) => Array(a + Math.floor(Math.random() * (b - a + 1))).fill(gpMonster(n))).filter(Boolean), room = (list) => list.reduce((s, m) => s + widths[m.n], 0);
  while (all.length > group.length && room(all) > 255) all.splice(all.findIndex((m, i) => all.indexOf(m) !== i), 1);
  const [scene] = await Promise.all([map ? m4Battle(place, map, k, at) : null, glAtlases({ models: [...new Set(all)] })]);
  if (place.want !== want || !place.isConnected) return;
  if (scene) scene.show(); else place.querySelectorAll(".m4cv").forEach((x) => x.remove());
  place.querySelectorAll("canvas:not(.m4cv)").forEach((x) => x.remove());
  let x = -room(all) / 2;
  for (const m of all) {
    const cv = document.createElement("canvas"), p = glPlayer(cv, glSprite(m)), mid = Math.round(x + widths[m.n] / 2);
    p.k = k; glPose(p);
    Object.assign(cv.style, { left: at[0] + (mid + m.at[0] - m.feet[0]) * k + "px", top: at[1] + (m.at[1] - m.feet[1]) * k + "px" });
    cv.classList.toggle("gpdark", !glMet(m));
    place.append(cv); glRest(p);
    x += widths[m.n];
  }
}
// (Dragon Warrior, Dragon Quest: the monsters of a zone side by side, each as its battle shows it; one never met: its shadow)
function gpFoes(place, z) {
  const B = GL.data.battle, scene = B[z.scenes[""]], all = gpBy(z).map(([, [[n]]]) => gpMonster(n)), gap = 10, side = 68, off = (side - scene.w) / 2;     // (the middle of its battle: none is wider)
  const k = glSnap(Math.min((place.clientWidth - gap * (all.length + 1)) / all.length, place.clientHeight - 2 * gap) / side);
  place.innerHTML = "";
  place.classList.add("gpfoes");
  for (const m of all) {
    const cv = document.createElement("canvas");
    cv.width = cv.height = side;
    cv.style.width = cv.style.height = side * k + "px";
    glPaintBattle(cv.getContext("2d"), scene, glMet(m) ? m : { ...m, palettes: m.palettes.map((p) => p.map((c) => c && "#000000")) }, off);
    place.append(cv);
  }
}
function gpWorldOne(cv, z) {
  const m = glMapOf("world"), g = cv.getContext("2d"), side = GL.data.groups.side, d = devicePixelRatio || 1;
  cv.width = m.w; cv.height = m.h;
  Object.assign(cv.style, { width: 2 * m.w / d + "px", height: 2 * m.h / d + "px" });
  g.imageSmoothingQuality = "high";                          // (a tile: its mean colour)
  g.drawImage(glMapCanvas(m, undefined, true), 16, 16, 16 * m.w, 16 * m.h, 0, 0, m.w, m.h);
  g.fillStyle = "rgba(0, 0, 0, .68)";
  for (let y = 0; y * side < m.h; y++) for (let x = 0; x * side < m.w; x++) if (!z.squares.some(([a, b]) => a === x && b === y)) g.fillRect(x * side, y * side, side, side);
}
// The world seen from afar, a pixel a tile (its tile's mean colour in the game's own picture), the zone's squares lit
async function gpWorld(cv, z) {
  if (gpOne()) { gpWorldOne(cv, z); return; }
  await m4Worlds();
  const w = M4.worlds[z.world], g = cv.getContext("2d"), rgb = atob(w.tints);
  cv.width = w.w; cv.height = w.h;
  Object.assign(cv.style, { width: w.w / (devicePixelRatio || 1) + "px", height: w.h / (devicePixelRatio || 1) + "px" });
  const im = g.createImageData(w.w, w.h), inside = new Set(z.squares.map(([x, y]) => x + "," + y));
  for (let i = 0; i < w.tiles.length; i++) {
    const lit = !z.squares.length || inside.has(((i % w.w) >> 4) + "," + ((i / w.w | 0) >> 4)) ? 1 : 0.32;
    for (let k = 0; k < 3; k++) im.data[4 * i + k] = rgb.charCodeAt(3 * (w.tiles[i] & 0xFFF) + k) * lit;
    im.data[4 * i + 3] = 255;
  }
  g.putImageData(im, 0, 0);
}
function gpSheet(z) {
  const lands = GP_LANDS.filter((l) => l in z.walk), chapters = gpChapters(z.ch), one = gpOne();
  return `<div class="gsscene gpscene"><div class="gimonbox"${one ? "" : ` title="${esc(t("gl.grp.again"))}"`}></div></div>
    <div class="gptop">${z.maps ? "" : `<canvas class="gpworld" aria-hidden="true"></canvas>`}
    <div class="gshead"><span class="gsicon" aria-hidden="true">${glIcon(GP_ICON, 18)}</span><div><h3>${esc(gpName(z))}</h3><p class="muted">${esc([one ? "" : t("gl.grp.level", { n: z.level }), chapters].filter(Boolean).join(" · "))}</p></div></div>
    <div class="gpbar">${one ? "" : `<div class="seg" role="radiogroup" aria-label="${esc(t("gl.map4.time"))}">${[2, 3, 4].map((n) => `<button type="button" role="radio" data-time="${n}">${esc(t("gl.map4.time." + n))}</button>`).join("")}</div>`}${
      z.maps ? `<p class="gpstep">${esc(t("gl.grp.steps", { n: z.walk[""] }))}</p>` : `<div class="opts gplands" role="radiogroup" aria-label="${esc(t("gl.grp.ground"))}">${lands.map((l) =>
        `<button type="button" role="radio" class="opt" data-land="${l}">${esc(t("gl.grp.land." + l))}</button>`).join("")}</div><p class="gpstep"></p>`}</div></div>
    <div class="gpwrap"><div class="gpbody${one ? " one" : ""}"><section><h4>${esc(t("gl.grp.who"))}</h4><ul class="gprows gpshare"></ul></section>${one ? "" : `<section><h4>${esc(t("gl.groups"))}<span class="jcount"></span></h4><ul class="gprows gplist"></ul></section>`}</div></div>`;
}
const gpRow = (what, p, most, more = "") => `<${more ? "button type=\"button\"" : "span"} class="gprow" ${more}><span>${what}</span><i class="gpline"><b style="width:${Math.max(1.5, 100 * p / most)}%"></b></i><span class="gppc">${gpPercent(p)}</span></${more ? "button" : "span"}>`;
function gpBind(z, card) {
  const place = card.querySelector(".gimonbox"), list = card.querySelector(".gplist"), S = GL.zone, lands = GP_LANDS.filter((l) => l in z.walk);
  let at = 0, every = false;
  const groups = () => gpBy(z, S.time), scene = () => { const id = gpScene(z, S.land), times = id ? glTimesOf(id) : []; return (times.find(([n]) => n === S.time) || times[0] || [])[1]; };
  const troop = () => (gpOne() ? gpFoes(place, z) : gpTroop(place, groups()[at][1], scene()));
  const rows = () => {
    const all = groups(), kept = all.filter(([p], i) => every || i < 3 || p * 100 >= GP_LATE), share = new Map();
    for (const [p, group] of all) for (const n of new Set(group.map((x) => x[0]))) share.set(n, (share.get(n) || 0) + p);
    const met = [...share].sort((a, b) => b[1] - a[1]);
    card.querySelector(".gpshare").innerHTML = met.map(([n, p]) => `<li>${gpRow(esc(gpWho(n)), p, met[0][1], gpWho(n) === GL_UNKNOWN ? "" : `data-n="${n}" title="${esc(t("gl.grp.beast"))}"`)}</li>`).join("");
    card.querySelectorAll(".gpshare [data-n]").forEach((b) => (b.onclick = () => { GL.beast = { key: GL.key, n: gpCard(+b.dataset.n) }; glGo("monsters"); }));
    if (!list) return;
    list.innerHTML = kept.map(([p, group], i) => `<li>${gpRow(group.map(([n, a, b]) => `<span class="gpwho">${esc(gpWho(n))}<em>×${a === b ? a : `${a}-${b}`}</em></span>`).join(""), p, all[0][0], `data-g="${i}" aria-pressed="${i === at}"`)}</li>`).join("")
      + (kept.length < all.length ? `<li><button type="button" class="btn small gpmore">${esc(t("gl.grp.more", { n: all.length - kept.length }))}</button></li>` : "");
    card.querySelector(".gpbody .jcount").textContent = all.length;
    list.querySelectorAll("[data-g]").forEach((b) => (b.onclick = () => { at = +b.dataset.g; list.querySelectorAll("[data-g]").forEach((x) => x.setAttribute("aria-pressed", x === b)); troop(); }));
    const more = list.querySelector(".gpmore");
    if (more) more.onclick = () => { every = true; rows(); list.querySelectorAll("[data-g]")[kept.length].focus(); };
  };
  const bar = () => {
    const looks = new Set((!gpOne() && gpScene(z, S.land) ? glTimesOf(gpScene(z, S.land)) : []).map(([n]) => n)), can = (n) => n === 2 || looks.has(n) || (n === 4 && !z.by.a);
    if (!can(S.time)) S.time = 2;
    card.querySelectorAll("[data-time]").forEach((b) => { const n = +b.dataset.time; b.setAttribute("aria-checked", n === S.time); b.disabled = !can(n); b.title = can(n) ? "" : t("gl.view.time.none"); });
    card.querySelectorAll("[data-land]").forEach((b) => b.setAttribute("aria-checked", b.dataset.land === S.land));
    if (!z.maps) card.querySelector(".gpstep").textContent = t("gl.grp.steps", { n: z.walk[S.land] });
  };
  if (!lands.includes(S.land)) S.land = lands[0];
  const redo = (sel) => { bar(); at = Math.min(at, groups().length - 1); rows(); troop(); if (sel) card.querySelector(sel).focus(); };
  card.querySelectorAll("[data-time]").forEach((b) => (b.onclick = () => { S.time = +b.dataset.time; at = 0; redo(); }));
  card.querySelectorAll("[data-land]").forEach((b) => (b.onclick = () => { S.land = b.dataset.land; redo(); }));
  if (!gpOne()) arrowList(card.querySelector(".gpbar .seg"), "button:not(:disabled)", (x) => x.click(), true);
  if (lands.length) arrowList(card.querySelector(".gplands"), "button", (x) => x.click(), true);
  if (!gpOne()) place.onclick = troop;                        // (the same group, drawn again)
  redo();
  const world = card.querySelector(".gpworld");
  if (world) gpWorld(world, z).catch(() => world.remove());
}
function gpShow(fresh) {
  const box = $("gl-grid"), zones = gpZones();
  box.onwheel = box.onpointerdown = box.onpointermove = box.onpointerup = box.onpointercancel = box.ondblclick = null;
  box.style.backgroundImage = "";
  glGameFont();
  if (!GL.zone || GL.zone.key !== GL.key) GL.zone = { key: GL.key, time: 2 };
  const heads = new Map();
  for (const z of zones) { const h = gpHead(z); if (!heads.has(h)) heads.set(h, []); heads.get(h).push(z); }
  let num = 0;
  const rows = [...heads].flatMap(([head, list]) => list.map((z, i) => ({ b: "zone." + z.id, num: ++num, name: gpName(z, true), icon: "", known: gpKnown(z), hand: gpKnown(z) && glByHand("monsters", !!GL.seen && gpSeen(z), "zone." + z.id), z, more: gpOne() ? "" : `<span class="gplevel muted small">${esc(t("gl.grp.lv", { n: z.level }))}</span>`,
    head: i ? "" : `<h3 class="glirow" aria-level="2"><span>${esc(head)}<span class="jcount">${list.filter(gpKnown).length}/${list.length}</span></span></h3>` })));
  glShelf(box, rows, { tab: "groups", most: 300, sheet: (r) => gpSheet(r.z), at: rows.findIndex((r) => r.z.id === GL.zone.id), pick: (r, card) => { GL.zone.id = r.z.id; if (r.known) gpBind(r.z, card); } });
  if (fresh) animateIn(box, 0);
}
