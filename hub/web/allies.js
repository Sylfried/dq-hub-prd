// The Companions tab: who joins the party, how each one grows, what it learns and wears, DQ VI's vocations; the Skills tab: every spell, ability and weapon, played on a dummy as the game's
// engine shows it (fights.js). Both known as the game gives them (hub/allies.py, hub/progress.py seen).
"use strict";

const alNes = () => !!GL.data.battle && !GL.data.battle.scenes;      // (Dragon Warrior, Dragon Quest: a battle's window of the console, no icon, no scenery in 3D)
const alStats = () => GL.data.grows || ["str", "agi", "res", "wis", GL.data.stats.style ? "style" : "luck", "hp", "mp"];      // (a level's row, after its number and its experience)
const alOf = (n) => (GL.data.allies || []).find((a) => a.n === (m4Four() && n === 2 ? 1 : n));
const alName = (a) => { const name = a.name || t(m4Four() ? "gl.map4.hero" : "gl.char.hero"); return a.young ? t("gl.al.young", { name }) : name; };
// the highest level it reached in the party (DQ IV's hero: one or the other), none if it never joined
const alLevel = (n) => { const M = (GL.seen && GL.seen.members) || {}, all = (m4Four() && n < 3 ? [1, 2] : [n]).filter((k) => k in M).map((k) => M[k]); return all.length ? Math.max(...all) : null; };
const alStat = (k) => glItemStat(k).replace(/\s*[:：]\s*$/, "");      // (as the game names it)
const alKnown = (a) => !GL.seen || alLevel(a.n) != null || glOwned("ally." + a.n);
// how far its growth is known: as far as it went, all of it once shown by hand or given
const alTop = (a) => (!GL.seen || glOwned("ally." + a.n) ? a.last : Math.min(a.last, Math.max(a.first, alLevel(a.n) || 0)));
// (the level it learns something at, once reached: from the start, what it has as it joins)
const alAt = (a, level) => (level > a.first ? t("gl.sk.level", { n: level <= alTop(a) ? level : "??" }) : t("gl.sk.start"));
// the vocations (DQ VI): the first ones once someone has one, the others once those they ask for are mastered
const alJobs = () => GL.data.jobs || [], alJobMine = (j) => { const got = (GL.seen && GL.seen.jobs) || []; return got.includes(j.n) || (j.asks.length ? j.asks[j.any ? "some" : "every"]((n) => got.includes(n)) : !j.item && got.includes(0)); };
const alJobKnown = (j) => !GL.seen || alJobMine(j) || glOwned("ally.j" + j.n);

// the skills, bare hands and the weapons whose blow shows: {key: its bonus key, view: what the engine plays (fights.js ftView), name..., a weapon's: hard: it may hit critically, use: its use in a battle shows}
const skAll = () => GL.data._skills || (GL.data._skills = (GL.data.skills || []).map((s) => ({ ...s, key: "skill." + s.n, view: "s" + s.n }))
  .concat((GL.data.arms || []).map(([n, hard, use]) => ({ arm: n ? glItemOf(n) : null, n, hard, use, key: "skill.w" + n, view: "w" + n, sort: "arm" })).filter((x) => x.arm || !x.n).map((x) => ({ ...x, name: x.arm ? x.arm.name : t("gl.sk.fists") }))));
const skBare = (s) => s.sort === "arm" && !s.arm;
// (learnt: noted by the port, or by a member at the level it reached, or by a vocation mastered; a weapon: owned; bare hands: always)
const skMine = (s) => !!GL.seen && (skBare(s) ? true : s.arm ? glItemMine(s.arm) : (GL.seen.skills || []).some((n) => n === s.n || n === s.out) || s.by.some(([who, level]) => alLevel(who) != null && alLevel(who) >= level) || s.jobs.some(([job]) => (GL.seen.jobs || []).includes(job)));
const skKnown = (s) => !GL.seen || skMine(s) || glOwned(s.key);
const SK_SORTS = ["attack", "heal", "aid", "away", "feat", "arm"];
const skHead = (text) => `<h3 class="alhead" aria-level="2">${esc(text)}</h3>`;
const alRange = ([a, b]) => (a === b ? a.toLocaleString(LANG) : `${a.toLocaleString(LANG)}-${b.toLocaleString(LANG)}`);
const alFacts = (all, more = "") => `<dl class="gifacts ${more}">${all.filter(Boolean).map(([k, v]) => `<div><dt>${esc(k)}</dt><dd>${v}</dd></div>`).join("")}</dl>`;
const alPart = (title, html) => (html ? `<section class="panel alpart"><h3 aria-level="2">${esc(title)}</h3>${html}</section>` : "");
// someone, by its icon in the menus and its name, to its sheet; not met yet: nothing of it told
const alChip = (n, more) => { const a = alOf(n); return a && (alKnown(a) ? `<button type="button" class="btn small alchip" data-ally="${a.n}">${glItemIcon(a.icon)}<span>${esc(alName(a))}</span><span class="muted">${esc(more)}</span></button>` : ""); };
const alUnmet = (n) => (n ? `<span class="muted">${n > 1 ? n + " × " : ""}${GL_UNKNOWN}</span>` : "");
const alLinks = (card) => {
  card.querySelectorAll("[data-ally]").forEach((b) => (b.onclick = () => { GL.ally = { key: GL.key, b: "ally." + b.dataset.ally }; glGo("allies"); }));
  card.querySelectorAll("[data-skill]").forEach((b) => (b.onclick = () => { GL.skill = { key: GL.key, b: b.dataset.skill }; glGo("skills"); }));
  card.querySelectorAll("[data-thing]").forEach((b) => (b.onclick = () => { GL.item = { key: GL.key, n: +b.dataset.thing }; glGo("items"); }));
};

// --- the Skills tab ---
const skFoe = () => gpMonster(GL.data.dummy);
// the sceneries of the game's battles, in the order of its bestiary: [{key, id, at: the maps they are seen in}], for glSceneBar
const skScenes = () => (GL.data._sceneries ||= [...Map.groupBy(GL.data.models.filter((m) => m.kind === "monsters").flatMap((m) => m.scenes || []), (x) => x.id)].map(([id, all]) => ({ key: id, id, at: [...new Set(all.flatMap((x) => x.at))] })).filter((x) => glTimesOf(x.id).length));
// two groups of two dummies on a scenery's map, their names over them as in a battle
async function skStage(place, map) {
  const foe = skFoe(), men = glLineUp([foe, foe, foe, foe]), up = glExtent(foe)[1];
  await glFight(place, men, map, [foe]);
  ftNames(place, [0, 2].map((i) => [glName(foe), 2, (men[i][1] + men[i + 1][1]) / 2, up]));
}
function skSheet(r) {
  const s = r.s, bits = [];
  if (!r.known) return glBeastParts([[r.num, GL_UNKNOWN, ["mp", "to"].map((k) => [k === "mp" ? t("gl.stat.mp") : t("gl.sk.to"), GL_UNKNOWN, 'class="mystery"'])]], glItemQ(), "");
  if (skBare(s)) bits.push(`<div class="panel gibf"><div class="gihead"><h3 aria-level="2">${esc(s.name)}</h3><span class="ginum">${esc(t("gl.item.num"))} ${r.num}</span></div></div>`);
  else if (s.arm) {
    const who = [...new Set((s.arm.wear || []).map((k) => alOf(GL.data.wearers[k].n)).filter(Boolean))], on = who.filter(alKnown);
    bits.push(`<div class="panel gibf"><div class="gihead">${glItemIcon(s.arm.icon)}<h3 aria-level="2">${esc(s.name)}</h3><span class="ginum">${esc(t("gl.item.num"))} ${r.num}</span></div>${s.arm.desc ? `<p>${esc(s.arm.desc)}</p>` : ""}${
      alFacts([s.arm.atk != null && [glItemStat("atk"), "+" + s.arm.atk]])}<p><button type="button" class="btn small" data-thing="${s.arm.n}">${esc(t("gl.items"))}</button></p></div>`,
      alPart(t("gl.item.wear"), `<div class="alchips">${on.map((a) => alChip(a.n, "")).join("")}${alUnmet(who.length - on.length)}</div>`));
  } else {
    const many = (x, one, unknown) => { const known = x.map(one).filter(Boolean); return x.length ? `<div class="alchips">${known.join("")}${unknown(x.length - known.length)}</div>` : ""; };
    const to = !s.to ? "--" : t("gl.sk.to." + (s.to === 1 ? 1 : `${s.to}${Math.min(s.to === 2 ? 2 : 3, Math.max(1, s.many))}`));
    bits.push(`<div class="panel gibf"><div class="gihead"><h3 aria-level="2">${esc(s.name)}</h3><span class="ginum">${esc(t("gl.item.num"))} ${r.num}</span></div>${s.about ? `<p>${esc(s.about)}</p>` : ""}${
      alFacts([[t("gl.stat.mp"), s.mp === 255 ? esc(t("gl.sk.all")) : s.mp], [t("gl.sk.to"), esc(to)], s.to > 2 && s.hits[1] && [t("gl.sk.hits"), alRange(s.hits)], s.to < 3 && s.cures[1] && [t("gl.sk.cures"), s.cures[1] > 900 ? esc(t("gl.sk.all")) : alRange(s.cures)]])}${
      s.odds.map(([k, v]) => `<p class="muted">${esc(t("gl.ifx." + k, { a: Array.isArray(v) ? glList(v, k) : v }))}</p>`).join("")}</div>`,
      alPart(t("gl.sk.by"), many(s.by, ([n, level]) => alChip(n, alAt(alOf(n), level)), alUnmet)),
      alPart(t("gl.al.jobs"), many(s.jobs, ([n, rank]) => { const j = alJobs().find((x) => x.n === n); return alJobKnown(j) && `<button type="button" class="btn small alchip" data-ally="j${n}"><span>${esc(j.name)}</span><span class="muted">${esc(t("gl.sk.rank", { n: rank }))}</span></button>`; }, alUnmet)));
  }
  return `<div class="panel gibs" data-stays="skills"><div class="gimonbox"></div><div class="gibun"><div class="gibgs"></div></div><div class="ftacts"></div></div><div class="gibside">${bits.join("")}</div>`;
}
function skShow(fresh) {
  const box = $("gl-grid"), foe = skFoe();
  box.onwheel = box.onpointerdown = box.onpointermove = box.onpointerup = box.onpointercancel = box.ondblclick = null;
  box.style.backgroundImage = "";
  glGameFont();
  const all = skAll().toSorted((a, b) => SK_SORTS.indexOf(a.sort) - SK_SORTS.indexOf(b.sort)), rows = all.map((s, i) => ({ b: s.key, num: i + 1, name: s.name, icon: s.arm ? glItemIcon(s.arm.icon) : "", known: skKnown(s), hand: skKnown(s) && glByHand("skills", skMine(s), s.key), s,
    head: i && all[i - 1].sort === s.sort ? "" : skHead(t("gl.sk." + s.sort)) }));
  box.style.setProperty("--icons", GL.data.icons ? `url("${GL.data.icons}")` : "none");
  glShelf(box, rows, { tab: "skills", look: alNes() ? "gibeast nes" : "gibeast", most: 221, sheet: skSheet, at: rows.findIndex((r) => GL.skill && GL.skill.key === GL.key && r.b === GL.skill.b),
    pick: (r, card) => {
      GL.skill = { key: GL.key, b: r.b };
      alLinks(card);
      const place = card.querySelector(".gimonbox"), acts = card.querySelector(".ftacts"), s = r.s;
      if (!r.known || !acts || !foe) return;
      if (!place.set) { place.set = true; (alNes() ? skNesSet : skSet)(place, card.querySelector(".gibgs")); }      // (its dummies stay from one skill to the next)
      const does = s.sort === "arm" ? [["w", "blow"], ["c", "critical", s.hard], ["u", "use", s.use]].filter(([, , has = true]) => has).map(([how, name]) => [how + s.n, name]) : s.fight && s.acts ? [[s.view, "play"]] : [];
      const no = s.sort === "arm" || s.acts > 1 ? "" : t(s.fight ? "gl.sk.unseen" : "gl.sk.unused");
      acts.innerHTML = `<div class="ftrow">${does.map(([view, name]) => `<button type="button" class="btn small ftact" data-view="${view}">${glIcon("M7 5l12 7-12 7z", 13)}<span>${esc(t("gl.sk." + name))}</span></button>`).join("")}${no ? `<span class="muted">${esc(no)}</span>` : ""}</div>`;
      const all = [...acts.querySelectorAll(".ftact")], cast = async (b) => {
        const on = b.classList.contains("on");
        if (place.ftend) place.ftend();
        if (on) return;
        b.classList.add("on");
        if (alNes()) await skNes(place, foe, s);
        else {
          const v = await busy(place, ftView(b.dataset.view));
          await place.ready;
          if (v && b.isConnected && place.fight && !place.ftend) await ftPlay(place, v, v.acts[0]);
        }
        b.classList.remove("on");
      };
      all.forEach((b) => (b.onclick = () => cast(b)));
      place.onclick = all.length ? () => cast(all.find((b) => b.classList.contains("on")) || all[0]) : null;
      place.classList.toggle("ftclick", !!all.length); place.title = all.length ? t("gl.sk.play") : "";
      if (all.length && !alNes()) setTimeout(() => all[0].isConnected && ftView(all[0].dataset.view), 250);      // (ready before it is asked)
    } });
}
// The dummies' scenery, its choice, the time of the day: kept from one skill to the next, drawn again at the window's scale
function skSet(place, bar) {
  const draw = () => {
    const all = skScenes(), id = GL.skScene && GL.skScene.key === GL.key && GL.skScene.id, now = all.find((x) => x.id === id) || all[0], times = now ? glTimesOf(now.id) : [], [time, map] = times.find(([n]) => n === GL.beastTime) || times[0] || [];
    const at = all.map((x) => ({ ...x, names: glPlaceNames(x.at) })), again = (sel) => { draw(); const x = bar.querySelector(sel); if (x) { x.focus(); x.scrollIntoView({ block: "nearest", inline: "nearest" }); } };
    bar.innerHTML = now ? glSceneBar(at, at.find((x) => x.id === now.id), time) : "";
    arrowList(bar.querySelector(".gibgrow") || bar, ".gibg", (x) => x.click(), true);
    if (bar.querySelector(".slide")) slideRow(bar.querySelector(".slide"));
    if (now) arrowList(bar.querySelector(".gibgtime"), "button:not(:disabled)", (x) => x.click(), true);
    bar.querySelectorAll(".gibg").forEach((x) => (x.onclick = () => { GL.skScene = { key: GL.key, id: x.dataset.bg }; again(`.gibg[data-bg="${x.dataset.bg}"]`); }));
    bar.querySelectorAll("[data-time]").forEach((x) => (x.onclick = () => { GL.beastTime = +x.dataset.time; again(`[data-time="${x.dataset.time}"]`); }));
    if (place.ftend) place.ftend();
    place.ready = skStage(place, map);
  };
  draw();
  let was = "";
  if (GL.skResize) GL.skResize.disconnect();
  GL.skResize = new ResizeObserver(([e]) => { const now = e.contentRect.width + "x" + e.contentRect.height; if (was && was !== now && place.isConnected) draw(); was = now; });
  GL.skResize.observe(place);
}
// (Dragon Warrior's, Dragon Quest's: outside or in a dungeon)
function skNesSet(place, bar) {
  const all = ["outside", "dungeon"].filter((k) => GL.data.battle[k]), now = () => (all.includes(GL.skScene && GL.skScene.id) ? GL.skScene.id : skFoe().battle || all[0]);
  bar.innerHTML = all.length < 2 ? "" : `<div class="opts" role="radiogroup" aria-label="${esc(t("gl.view.bg"))}">${all.map((k) => `<button type="button" role="radio" class="opt" aria-checked="${k === now()}" data-bg="${k}">${esc(t("gl.view.bg." + k))}</button>`).join("")}</div>`;
  const opts = [...bar.querySelectorAll(".opt")];
  opts.forEach((o) => (o.onclick = () => { GL.skScene = { key: GL.key, id: o.dataset.bg }; opts.forEach((x) => x.setAttribute("aria-checked", x === o)); skNes(place, skFoe(), null); }));
  if (opts.length) arrowList(bar.firstElementChild, ".opt", (x) => x.click(), true);
  skNes(place, skFoe(), null);
}

// Dragon Warrior's, Dragon Quest's: the battle's window whole; a spell flashes the screen eight times (BWScreenFlash: two frames as it is, three in greys), then the enemy blinks if it is hurt
async function skNes(place, foe, s) {
  const B = GL.data.battle, sc = B[GL.skScene && GL.skScene.id] || B[foe.battle] || B.dungeon, room = place.closest(".gisheet"), k = glSnap(Math.min(1100, room.clientWidth - 316, $("gl-grid").clientHeight - 92) / sc.w), run = (place.run = {});
  place.style.width = place.style.height = sc.w * k + "px";
  const cv = document.createElement("canvas"), g = cv.getContext("2d");
  cv.width = sc.w; cv.height = sc.h; cv.style.width = cv.style.height = "100%";
  const draw = (pal) => glPaintBattle(g, sc, { ...foe, frames: [{ ...foe.frames[0], pal }] });
  draw(0); place.replaceChildren(cv);
  if (!s) return;
  const plain = g.getImageData(0, 0, sc.w, sc.h), grey = new ImageData(sc.w, sc.h), mono = new Map(Object.entries(GL.data.mono).map(([a, b]) => [glRgb(a).join(), glRgb(b)]));
  for (let i = 0; i < plain.data.length; i += 4) { const c = mono.get([...plain.data.subarray(i, i + 3)].join()) || [0, 0, 0]; grey.data.set([...c, 255], i); }
  const steps = noMotion() ? [] : Array.from({ length: 8 }, () => [[2, () => g.putImageData(plain, 0, 0)], [3, () => g.putImageData(grey, 0, 0)]]).flat();
  steps.push([20, () => g.putImageData(plain, 0, 0)]);
  if (s.hits[1]) { steps.push([0, () => glSound("SE08")]); for (let i = 0; i < 5; i++) steps.push([3, () => draw(0)], [2, () => draw(1)]); steps.push([1, () => draw(0)]); }
  glSound("SE18");
  let until = performance.now();
  return new Promise((done) => {
    place.ftend = () => { place.ftend = null; if (place.run === run) { place.run = null; draw(0); } done(); };
    const tick = (now) => {
      if (place.run !== run || !cv.isConnected) return place.ftend ? place.ftend() : done();
      while (steps.length && now >= until) { const [frames, does] = steps.shift(); does(); until += 1000 * frames / 60; }
      if (steps.length) requestAnimationFrame(tick); else place.ftend();
    };
    requestAnimationFrame(tick);
  });
}

// --- the Companions tab ---
// the looks the maps give one: [[its name, its sheet (Dragon Warrior, Dragon Quest: its model), its icon in the menus, its face in the battles' windows]] (hub/allies.py LOOKS), the one chosen
const alLooks = (a) => (alNes() ? GL_SKINS.map((id) => [glName(GL.data.models.find((x) => x.id === id)), id]) : a.looks.map(([name, ...more]) => [name && name.startsWith("gl.") ? t(name) : name, ...more]));
const alLook = (a) => { const all = alLooks(a); return (alNes() ? all.find((x) => x[1] === glSkin()) : all[(GL.alLook || {})[GL.key + a.n]]) || all[0]; };
// where they are shown: [[its name, a map, x, z (a world: y), how high its ground is]] (hub/allies.py PLACES), the one chosen
const AL_NES = [["gl.view.bg.outside", "world", 39, 44], ["gl.at.town", "brecconary", 10, 14], ["gl.map4.palace", "tantegel", 11, 8], ["gl.block.cave", "garin_grave1", 9, 14]];
const alPlaces = () => (alNes() ? AL_NES : GL.data.places), alPlace = () => alPlaces()[(GL.alPlace || {})[GL.key]] || alPlaces()[0];
// one's icon in the menus, or its face as the battles' windows show it, finer: a click changes it (none: its icon, still)
const alFine = () => store("hub.gallery.face") === "fine";
function alFace([, sheet, icon, face]) {
  if (!icon) return `<span class="alface" data-look="${sheet}"></span>`;
  const fine = face && alFine(), look = fine ? `<i style="--x:${face[0]};--y:${face[1]};--w:${face[2]};--k:${96 / face[2] * Math.max(1, Math.round(0.8 * (devicePixelRatio || 1))) / (devicePixelRatio || 1)}"></i>` : glItemIcon(icon);
  return face ? `<button type="button" class="alface" aria-pressed="${!!fine}" title="${esc(t("gl.al.fine"))}" aria-label="${esc(t("gl.al.fine"))}">${look}</button>` : `<span class="alface">${look}</span>`;
}
// a look facing us, a pixel of the game `z` of the page's or so
async function alFront(cv, sheet, z) {
  const k = glSnap(z);
  if (alNes()) { const m = GL.data.models.find((x) => x.id === sheet), f = m.anims[0].steps.find((x) => x.orient === m.front).frames[0]; glDrawAt(cv, m, f, false, k, {}); cv.style.width = m.frames[f].w * k + "px"; cv.style.height = m.frames[f].h * k + "px"; return; }
  const s = m4Sheet(sheet);
  await s.ready;
  if (!s.img) return;
  const row = s.rows === 8 ? 4 : s.rows === 4 ? 2 : 0;
  cv.width = s.w; cv.height = s.h; cv.style.width = s.w * k + "px"; cv.style.height = s.h * k + "px";
  cv.getContext("2d").drawImage(s.img, 0, (row + 1) * s.dy - s.h, s.w, s.h, 0, 0, s.w, s.h);
}
// one walking in place, the four ways side by side, at a place of the maps (alPlaces), every one at one scale
async function alWalk(place, sheet, [, id, x, z, y = 0]) {
  const at = [0, 0.25, 0.75, 0.5];                              // (facing us, its two sides, its back: a turn's quarters)
  if (alNes()) {
    const k = Math.max(1, Math.round(2.5 * (devicePixelRatio || 1)));
    place.replaceChildren();
    return glShopScene(place, { k, m: glMapOf(id), who: { x, y: z }, cast: ["down", "left", "right", "up"].map((d, i) => ({ model: sheet, x: x - 3 + 2 * i, y: z, dir: d })) }, 0);
  }
  const want = (M4.want = {}), run = (M4.run = {}), here = () => M4.want === want && place.isConnected, size = () => m4Room(place), s = m4Sheet(sheet);
  glMusic(null);                                              // (the maps' own, left)
  let S;
  try { m4Gl(); await m4Worlds(); S = await m4Load(id); await s.ready; } catch (e) { return; }
  if (!here() || !s.img) return;
  const [W, H] = size(), px = glSnap(Math.min(2.5, W / 260, H / 80)), ways = s.rows > 1 ? at : [0], gap = Math.min(1.4 * s.w, W / px / ways.length), cast = ways.map((a, i) => [(i - (ways.length - 1) / 2) * gap, a]);
  m4Play(place, S.world >= 0 ? m4Painter(S, { at: { x, y: z - s.h / 2 } }, { zoom: px * M4_WVIEW / H, yaw: 0 }, size, { people: [], lit: () => true, line: () => cast.map(([dx, a]) => [sheet, { x: x + dx, y: z, a }]) })
    : m4Spot(S, -1, { x, y, z, cast: cast.map(([dx, a]) => [sheet, x + dx * M4_PIXEL, y, z, a * 4]) }, m4Whole(px, H), size), run);
}
// what it learns: [[the level, 0: as it joins, the skill]], those of a level not reached yet unknown
const alLearns = (a) => skAll().flatMap((s) => (s.by || []).filter(([n]) => alOf(n) === a).map(([, level]) => [level, s])).sort((x, y) => x[0] - y[0]);
function alSheet(r) {
  if (r.j) return alJobSheet(r);
  const a = r.a, m = a.monster && gpMonster(a.monster);
  if (!r.known) return glBeastParts([[r.num, GL_UNKNOWN, alStats().map((k) => [alStat(k), GL_UNKNOWN, 'class="mystery"'])]], glItemQ(), "");
  const top = alTop(a), grows = a.rows.length > 1, learns = alLearns(a), things = GL.data.items.filter((i) => (GL.data.wearers ? i.wear && i.wear.some((k) => alOf(GL.data.wearers[k].n) === a) : ["weapon", "armor", "shield"].includes(i.kind))), n = (v) => v.toLocaleString(LANG);
  const note = alNes() ? `<p class="muted">${esc(t("tip.dw.name"))}</p>` : "";
  const plate = `<div class="alplate" role="group" aria-label="${esc(t("gl.al.battle"))}"><span class="alat">${alFace(alLook(a))}</span><span class="alwho">${esc(alName(a))}</span>${["hp", "mp"].map((k) => `<span>${esc(t("gl.stat." + k))} <b data-now="${k}"></b></span>`).join("")}${grows ? `<span>${esc(t("gl.al.level"))} <b data-now="level"></b></span>` : ""}</div>`;
  const curves = grows ? alStats().map((k, i) => {
    const all = a.rows.map((x) => x[i + 2]), most = Math.max(...all, 1), at = (j) => [100 * j / (all.length - 1), 33 - 30 * all[j] / most], known = a.rows.filter((x) => x[0] <= top).length, line = all.slice(0, known).map((_, j) => at(j).map((v) => v.toFixed(2)).join()).join(" L");
    return `<div class="alcurve"><span>${esc(alStat(k))}</span><b data-now="${k}"></b><svg viewBox="0 0 100 35" preserveAspectRatio="none" aria-hidden="true">${known > 1 ? `<path class="area" d="M0,35 L${line} L${at(known - 1)[0].toFixed(2)},35 Z"/><path class="line" d="M${line}"/>` : ""}</svg><i data-stat="${i}" aria-hidden="true"></i></div>`;
  }).join("") : "";
  const stats = grows ? `<label class="allevel"><span>${esc(t("gl.al.level"))}</span><input type="range" min="${a.rows[0][0]}" max="${a.last}" value="${Math.max(a.first, alLevel(a.n) || a.first)}" step="1"><b data-now="level"></b></label><div class="alcurves">${curves}</div>
      <p class="muted">${esc(t("gl.al.exp"))} : <b data-now="exp"></b></p>${top < a.last ? `<p class="muted">${esc(t("gl.al.upto", { n: top }))}</p>` : ""}${note}`
    : `${alFacts(alStats().map((k, i) => [alStat(k), n(a.rows[0][i + 2])]))}<p class="muted">${esc(t("gl.al.guest"))}</p>`;
  const spells = learns.map(([level, s]) => (level <= Math.max(top, a.first) ? `<li><span class="muted">${esc(alAt(a, level))}</span><button type="button" class="btn small ghost" data-skill="${s.key}">${esc(s.name)}</button></li>` : `<li><span class="mystery">${GL_UNKNOWN}</span></li>`));
  const known = things.filter(glItemKnown), kinds = GL_ITEM_KINDS.filter((k) => things.some((i) => i.kind === k));
  const wear = kinds.map((k) => { const some = known.filter((i) => i.kind === k), all = things.filter((i) => i.kind === k).length; return `<div class="alwear"><h4 aria-level="3">${esc(t("gl.ikind." + k))} <span class="jcount">${some.length}/${all}</span></h4><div>${some.map((i) =>
    `<button type="button" data-thing="${i.n}" title="${esc(i.name)}" aria-label="${esc(i.name)}">${glItemIcon(i.icon) || esc(i.name)}</button>`).join("")}</div></div>`; }).join("");
  const join = a.joins ? alFacts(a.joins.map((x, i) => [t("gl.al.join." + (i + 1)), "1/" + x]), "three") + (a.names.length ? `<p class="muted">${esc(t("gl.al.names"))} : ${esc(a.names.join(", "))}</p>` : "") : "";
  const looks = alLooks(a), one = alLook(a), at = alPlace(), radios = (cls, name, all) => `<div class="${cls}" role="radiogroup" aria-label="${esc(name)}">${all.map(([html, on, more = ""], i) => `<button type="button" role="radio" aria-checked="${on}" data-i="${i}" ${more}>${html}</button>`).join("")}</div>`;
  const bar = `<div class="albar">${radios("opts", t("gl.view.bg"), alPlaces().map((p) => [esc(t(p[0])), p === at, 'class="opt"']))}${looks.length > 1 ? radios("allooks", t("gl.al.look"), looks.map((x) => ["<canvas></canvas>", x[1] === one[1], `title="${esc(x[0])}" aria-label="${esc(x[0])}"`])) : ""}</div>`;
  return `<div class="alleft"><div class="panel gibs"><div class="gimonbox alstage" role="img" aria-label="${esc(alName(a))}"></div>${bar}${plate}</div>${alPart(t("gl.al.wear"), wear)}</div><div class="gibside"><div class="panel gibf"><div class="gihead"><h3 aria-level="2">${esc(alName(a))}</h3><span class="ginum">${esc(t("gl.item.num"))} ${r.num}</span></div>${stats}</div>${
    alPart(t("gl.al.jobs"), alJobs().length ? '<div class="aljob2"></div>' : "")}${alPart(t("gl.al.join"), join)}${alPart(t("gl.al.skills"), spells.length ? `<ul class="allearns">${spells.join("")}</ul>` : `<p class="muted">${esc(t("gl.al.none"))}</p>`)}${m && a.joins ? gpMetHtml([a.monster]) : ""}</div>`;
}
// the adventure whose vocations are followed: the one chosen on the maps, else the last one played; [the vocation one has, [[its rank, the battles won in it], of each]] there (hub/maps56.py jobs), or null
const alLog = () => { const all = glLogs(); return all.find((x) => x.id === GL.source) || all.find((x) => x.id === (GL.saves.latest || [])[0]) || all[0]; };
const alTrack = (n) => { const log = alLog(), state = log && (glLatestOf(log) || {}).state; return (state && state.jobs && state.jobs[n]) || null; };
// what a vocation leaves of each statistic (the order of its shares), as the engine counts it: cut short, up to a limit (HaveJob::getEffect...)
const AL_SHARES = ["hp", "wis", "str", "agi", "res", "mp", "style"], alShare = (j, k) => j.share[AL_SHARES.indexOf(k)], alWith = (j, k, v) => Math.min(k === "hp" || k === "mp" ? 999 : 500, Math.trunc(v * alShare(j, k) / 100));
const alPercent = (v) => (v - 100 > 0 ? "+" : "") + (v - 100).toLocaleString(LANG) + " %";
// what a vocation leaves of each statistic: a ring for all of it, its own shape over it
function alRadar(j) {
  const stats = alStats(), R = 78, most = Math.max(150, ...j.share), point = (i, v) => { const w = Math.PI * 2 * i / stats.length; return [130 + Math.sin(w) * v, 104 - Math.cos(w) * v]; };
  const ring = (cls, v) => `<polygon class="${cls}" points="${stats.map((k, i) => point(i, R * v(k) / most).map((x) => x.toFixed(1)).join()).join(" ")}"/>`;
  return `<svg class="alradar" viewBox="0 0 260 214" aria-hidden="true">${[50, 150].map((v) => ring("rim", () => v)).join("")}${stats.map((_, i) => `<line x1="130" y1="104" x2="${point(i, R)[0].toFixed(1)}" y2="${point(i, R)[1].toFixed(1)}"/>`).join("")}${ring("base", () => 100)}${ring("with", (k) => alShare(j, k))}${
    stats.map((k, i) => { const [x, y] = point(i, R + 13); return `<text x="${x.toFixed(1)}" y="${(y + 4).toFixed(1)}" text-anchor="${Math.abs(x - 130) < 8 ? "middle" : x > 130 ? "start" : "end"}">${esc(alStat(k))}</text>`; }).join("")}</svg><p class="alkey" aria-hidden="true"><span class="base">${esc(t("gl.job.without"))}</span><span class="with">${esc(t("gl.job.with"))}</span></p>`;
}
// one's vocations (DQ VI): how far it is in each, and what the one chosen does to its statistics at the level shown (values: those of the level, by name)
function alJobPart(a, values) {
  const mine = alTrack(a.n), all = alJobs(), known = all.filter(alJobKnown), logs = glLogs(), log = alLog();
  const j = known.find((x) => x.n === GL.alJob) || known.find((x) => mine && x.n === mine[0]) || known[0];
  const at = (x) => (mine ? mine[1][x.n - 1] : [0, 0]), pips = (n) => `<span class="alpips" aria-hidden="true">${Array.from({ length: 8 }, (_, i) => `<i${i < n ? ' class="on"' : ""}></i>`).join("")}</span>`;
  const say = ([rank]) => (rank > 7 ? t("gl.job.done") : rank ? t("gl.sk.rank", { n: rank }) : t("gl.job.never"));
  const rows = all.map((x) => (alJobKnown(x) ? `<button type="button" data-job="${x.n}" aria-pressed="${x === j}"><span>${esc(x.name)}${mine && mine[0] === x.n ? ` <em>${esc(t("gl.job.now"))}</em>` : ""}</span>${mine ? pips(at(x)[0]) : ""}<span class="${mine ? "sr" : "muted"}">${mine ? esc(say(at(x))) : ""}</span></button>` : `<span class="mystery">${GL_UNKNOWN}</span>`)).join("");
  if (!j) return `<div class="aljl">${rows}</div>`;
  const [rank, won] = at(j);
  const stats = alStats(), told = !!values, n = (v) => v.toLocaleString(LANG);
  const effect = stats.map((k) => { const p = alShare(j, k), way = p > 100 ? "up" : p < 100 ? "down" : ""; return `<div class="${way}"><dt>${esc(alStat(k))}</dt><dd>${told ? (p === 100 ? "" : `<span class="muted">${n(values[k])}</span> `) + `<b>${n(alWith(j, k, values[k]))}</b> ` : ""}<i>${p === 100 ? "=" : alPercent(p)}</i></dd></div>`; }).join("");
  return `${logs.length > 1 ? `<label class="aljlog"><span class="muted">${esc(t("gl.site.adventure"))}</span><select class="sel">${logs.map((x) => `<option value="${esc(x.id)}"${x === log ? " selected" : ""}>${esc(glLogName(x))}</option>`).join("")}</select></label>` : ""}
    <div class="aljobs2"><div class="aljl">${rows}</div><div class="aljfx"><h4 aria-level="3">${esc(j.name)}</h4>${mine ? `<p class="muted">${esc([rank ? (j.ranks[rank - 1] || [])[0] : "", say([rank]), rank && rank < 8 ? t("gl.job.next", { n: n(Math.max(0, j.ranks[rank][1] - won)) }) : ""].filter(Boolean).join(" · "))}</p>` : ""}
      ${alRadar(j)}<dl>${effect}</dl><p><button type="button" class="btn small" data-ally="j${j.n}">${esc(t("gl.job.ranks"))}</button></p></div></div>`;
}
// a vocation (DQ VI): what it asks for, what it leaves of each statistic, what each of its ranks teaches
function alJobSheet(r) {
  const j = r.j, jobs = alJobs();
  if (!r.known) return `<div class="panel gibf aljob"><div class="gihead"><h3 aria-level="2">${GL_UNKNOWN}</h3><span class="ginum">${esc(t("gl.item.num"))} ${r.num}</span></div>${glItemQ()}</div>`;
  const chip = (n) => { const x = jobs.find((y) => y.n === n); return alJobKnown(x) ? `<button type="button" class="btn small alchip" data-ally="j${n}"><span>${esc(x.name)}</span></button>` : alUnmet(1); };
  const who = GL.data.allies.map((a) => { const [rank] = ((alTrack(a.n) || [])[1] || [])[j.n - 1] || [0]; return rank && alKnown(a) ? alChip(a.n, rank > 7 ? t("gl.job.done") : t("gl.sk.rank", { n: rank })) : ""; }).filter(Boolean);
  const leads = jobs.filter((x) => x.asks.includes(j.n)), thing = j.item && glItemOf(j.item), learns = (r_) => [...new Set([...r_[2], ...r_[3]])].map((n) => skAll().find((s) => !s.arm && (s.n === n || s.out === n))).filter((s, i, all) => s && all.indexOf(s) === i);
  return `<div class="panel gibf aljob"><div class="gihead"><h3 aria-level="2">${esc(j.name)}</h3><span class="ginum">${esc(t("gl.item.num"))} ${r.num}</span></div>
    ${j.asks.length ? `<h4 aria-level="3">${esc(t("gl.job.asks"))}</h4><div class="alchips">${j.asks.map(chip).join("")}</div>${j.any ? `<p class="muted">${esc(t("gl.job.any"))}</p>` : ""}` : ""}
    ${thing ? `<p>${esc(t("gl.job.item", { item: glItemKnown(thing) ? thing.name : GL_UNKNOWN }))}</p>` : ""}
    ${leads.length ? `<h4 aria-level="3">${esc(t("gl.job.leads"))}</h4><div class="alchips">${leads.map((x) => chip(x.n)).join("")}</div>` : ""}
    <h4 aria-level="3">${esc(t("gl.job.share"))}</h4>${alRadar(j)}${alFacts(AL_SHARES.map((k) => [glItemStat(k), alPercent(alShare(j, k))]))}${who.length ? `<h4 aria-level="3">${esc(t("gl.job.who"))}</h4><div class="alchips">${who.join("")}</div>` : ""}
  </div><div class="panel gibf aljob"><h3 aria-level="2">${esc(t("gl.job.ranks"))}</h3><ol class="alranks">${j.ranks.map((r_, i) => `<li><span class="ginum">${i + 1}</span><span><b>${esc(r_[0] || "")}</b><span class="muted">${r_[1] ? esc(t("gl.job.won", { n: r_[1].toLocaleString(LANG) })) : ""}</span></span><span class="alchips">${
    learns(r_).map((s) => (skKnown(s) ? `<button type="button" class="btn small ghost" data-skill="${s.key}">${esc(s.name)}</button>` : alUnmet(1))).join("")}</span></li>`).join("")}</ol></div>`;
}
function alShow(fresh) {
  const box = $("gl-grid");
  box.onwheel = box.onpointerdown = box.onpointermove = box.onpointerup = box.onpointercancel = box.ondblclick = null;
  box.style.backgroundImage = "";
  box.style.setProperty("--icons", GL.data.icons ? `url("${GL.data.icons}")` : "none");
  const all = GL.data.allies, sort = (a) => (a.joins ? "gl.al.monsters" : "gl.allies");
  const rows = all.map((a, i) => ({ b: "ally." + a.n, num: i + 1, name: alName(a), icon: alKnown(a) ? glItemIcon(a.icon) : "", known: alKnown(a), hand: alKnown(a) && glByHand("allies", alLevel(a.n) != null, "ally." + a.n), a, head: i && sort(all[i - 1]) === sort(a) ? "" : skHead(t(sort(a))) }))
    .concat(alJobs().map((j, i) => ({ b: "ally.j" + j.n, num: all.length + i + 1, name: j.name, known: alJobKnown(j), hand: alJobKnown(j) && glByHand("allies", alJobMine(j), "ally.j" + j.n), j, head: i ? "" : skHead(t("gl.al.jobs")) })));
  glShelf(box, rows, { tab: "allies", look: "gibeast", most: 221, sheet: alSheet, at: rows.findIndex((r) => GL.ally && GL.ally.key === GL.key && r.b === GL.ally.b),
    pick: (r, card) => {
      GL.ally = { key: GL.key, b: r.b };
      alLinks(card);
      card.querySelectorAll(".gpmet [data-z]").forEach((b) => (b.onclick = () => { GL.zone = { key: GL.key, time: 2, ...GL.zone, id: b.dataset.z }; glGo("groups"); }));
      if (!r.known || r.j) return;
      const a = r.a, place = card.querySelector(".gimonbox"), slide = card.querySelector("[type=range]"), top = alTop(a), at = card.querySelector(".alat");
      const draw = () => alWalk(place, alLook(a)[1], alPlace());
      const face = () => {
        const cv = at.querySelector("[data-look]"), b = at.querySelector("button");
        if (cv) alFront(cv.appendChild(document.createElement("canvas")), cv.dataset.look, 4.8);
        if (b) b.onclick = () => { store("hub.gallery.face", alFine() ? "icon" : "fine"); at.innerHTML = alFace(alLook(a)); face(); at.querySelector("button").focus(); };
      };
      const choose = (list, does) => { const all = list ? [...list.children] : []; all.forEach((b, i) => (b.onclick = () => { all.forEach((x) => x.setAttribute("aria-checked", x === b)); does(i); draw(); })); if (all.length) arrowList(list, "button", (b) => b.click(), true); };
      choose(card.querySelector(".albar .opts"), (i) => { (GL.alPlace ||= {})[GL.key] = i; });
      choose(card.querySelector(".allooks"), (i) => { if (alNes()) store("hub.gallery.skin", alLooks(a)[i][1]); else (GL.alLook ||= {})[GL.key + a.n] = i; at.innerHTML = alFace(alLook(a)); face(); });
      card.querySelectorAll(".allooks canvas").forEach((cv, i) => alFront(cv, alLooks(a)[i][1], 1.6));
      face();
      const now = () => {                                    // (the statistics of the level chosen)
        const level = slide ? +slide.value : a.rows[0][0], row = a.rows.find((x) => x[0] === level) || a.rows[0], told = level <= top || !slide;
        const values = { level: String(level), exp: row[1].toLocaleString(LANG), ...Object.fromEntries(alStats().map((k, i) => [k, row[i + 2].toLocaleString(LANG)])) };
        card.querySelectorAll("[data-now]").forEach((x) => (x.textContent = told || x.dataset.now === "level" ? values[x.dataset.now] : GL_UNKNOWN));
        card.querySelectorAll(".alcurve i").forEach((x) => { const all = a.rows.map((y) => y[+x.dataset.stat + 2]), most = Math.max(...all, 1); x.hidden = !told; x.style.left = `calc(12px + (100% - 24px) * ${(level - a.rows[0][0]) / (a.rows.length - 1)})`; x.style.setProperty("--up", all[level - a.rows[0][0]] / most); });
        if (slide) slide.setAttribute("aria-valuetext", t("gl.sk.level", { n: level }));
        works(told ? Object.fromEntries(alStats().map((k, i) => [k, row[i + 2]])) : null);
      };
      const works = (values) => {                            // (its vocations, DQ VI)
        const box = card.querySelector(".aljob2"), list = box && box.querySelector(".aljl"), y = list ? list.scrollTop : 0, was = box && box.contains(document.activeElement) && document.activeElement.dataset.job;
        if (!box) return;
        box.innerHTML = alJobPart(a, values);
        const next = box.querySelector(".aljl"), log = box.querySelector("select");
        alLinks(box); next.scrollTop = y;
        next.querySelectorAll("[data-job]").forEach((b) => (b.onclick = () => { GL.alJob = +b.dataset.job; works(values); }));
        arrowList(next, "[data-job]", (b) => b.click());
        if (log) log.onchange = () => { GL.source = log.value; works(values); };
        if (was) { const b = next.querySelector(`[data-job="${GL.alJob}"]`); if (b) b.focus({ preventScroll: true }); }
      };
      if (slide) slide.oninput = now;
      now(); draw();
      if (GL.skResize) GL.skResize.disconnect();
      let was = "";
      GL.skResize = new ResizeObserver(([e]) => { const size = e.contentRect.width + "x" + e.contentRect.height; if (was && was !== size && card.isConnected) draw(); was = size; });
      GL.skResize.observe(card);
    } });
}
