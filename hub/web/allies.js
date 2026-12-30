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

// the skills and the weapons whose blow shows: {key: its bonus key, view: what the engine plays (fights.js ftView), name...}
const skAll = () => GL.data._skills || (GL.data._skills = (GL.data.skills || []).map((s) => ({ ...s, key: "skill." + s.n, view: "s" + s.n }))
  .concat((GL.data.arms || []).map((n) => ({ arm: glItemOf(n), n, key: "skill.w" + n, view: "w" + n, sort: "arm" })).filter((x) => x.arm).map((x) => ({ ...x, name: x.arm.name }))));
// (learnt: noted by the port, or by a member at the level it reached, or by a vocation mastered; a weapon: owned)
const skMine = (s) => !!GL.seen && (s.arm ? glItemMine(s.arm) : (GL.seen.skills || []).some((n) => n === s.n || n === s.out) || s.by.some(([who, level]) => alLevel(who) != null && alLevel(who) >= level) || s.jobs.some(([job]) => (GL.seen.jobs || []).includes(job)));
const skKnown = (s) => !GL.seen || skMine(s) || glOwned(s.key);
const SK_SORTS = ["attack", "heal", "aid", "away", "feat", "arm"];
const skHead = (text) => `<h3 class="alhead" aria-level="2">${esc(text)}</h3>`;
const alRange = ([a, b]) => (a === b ? a.toLocaleString(LANG) : `${a.toLocaleString(LANG)}-${b.toLocaleString(LANG)}`);
const alFacts = (all) => `<dl class="gifacts">${all.filter(Boolean).map(([k, v]) => `<div><dt>${esc(k)}</dt><dd>${v}</dd></div>`).join("")}</dl>`;
const alPart = (title, html) => (html ? `<section class="panel alpart"><h3 aria-level="2">${esc(title)}</h3>${html}</section>` : "");
// someone, by its icon in the menus and its name, to its sheet; not met yet: nothing of it told
const alChip = (n, more) => { const a = alOf(n); return a && (alKnown(a) ? `<button type="button" class="btn small alchip" data-ally="${a.n}">${glItemIcon(a.icon)}<span>${esc(alName(a))}</span><span class="muted">${esc(more)}</span></button>` : ""); };
const alUnmet = (n) => (n ? `<span class="muted">${n > 1 ? n + " × " : ""}${GL_UNKNOWN}</span>` : "");
const alLinks = (card) => {
  card.querySelectorAll("[data-ally]").forEach((b) => (b.onclick = () => { GL.ally = { key: GL.key, b: "ally." + b.dataset.ally }; glGo("allies"); }));
  card.querySelectorAll("[data-skill]").forEach((b) => (b.onclick = () => { GL.skill = { key: GL.key, b: b.dataset.skill }; glGo("skills"); }));
  card.querySelectorAll("[data-thing]").forEach((b) => (b.onclick = () => { GL.item = { key: GL.key, n: +b.dataset.thing }; glGo("items"); }));
};

// a scenery by day: the first one of the game's first monster, outside
const alScene = () => { const m = !alNes() && GL.data.models.find((x) => x.kind === "monsters" && x.battle); return m && (glTimesOf(m.battle)[0] || [])[1]; };

// --- the Skills tab ---
const skFoe = () => gpMonster(GL.data.dummy);
function skSheet(r) {
  const s = r.s, bits = [];
  if (!r.known) return glBeastParts([[r.num, GL_UNKNOWN, ["mp", "to"].map((k) => [k === "mp" ? t("gl.stat.mp") : t("gl.sk.to"), GL_UNKNOWN, 'class="mystery"'])]], glItemQ(), "");
  const scene = `<div class="gimonbox"></div><div class="ftacts"><div class="ftrow"><button type="button" class="btn small ftact skplay">${glIcon("M7 5l12 7-12 7z", 13)}<span>${esc(t("gl.sk.play"))}</span></button><span class="muted skno" hidden></span></div></div>`;
  if (s.arm) {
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
  return `<div class="panel gibs">${scene}</div><div class="gibside">${bits.join("")}</div>`;
}
function skShow(fresh) {
  const box = $("gl-grid"), foe = skFoe(), map = alScene();
  box.onwheel = box.onpointerdown = box.onpointermove = box.onpointerup = box.onpointercancel = box.ondblclick = null;
  box.style.backgroundImage = "";
  const all = skAll().toSorted((a, b) => SK_SORTS.indexOf(a.sort) - SK_SORTS.indexOf(b.sort)), rows = all.map((s, i) => ({ b: s.key, num: i + 1, name: s.name, icon: s.arm ? glItemIcon(s.arm.icon) : "", known: skKnown(s), hand: skKnown(s) && glByHand("skills", skMine(s), s.key), s,
    head: i && all[i - 1].sort === s.sort ? "" : skHead(t("gl.sk." + s.sort)) }));
  box.style.setProperty("--icons", GL.data.icons ? `url("${GL.data.icons}")` : "none");
  glShelf(box, rows, { tab: "skills", look: alNes() ? "gibeast nes" : "gibeast", most: 221, sheet: skSheet, at: rows.findIndex((r) => GL.skill && GL.skill.key === GL.key && r.b === GL.skill.b),
    pick: (r, card) => {
      GL.skill = { key: GL.key, b: r.b };
      alLinks(card);
      const place = card.querySelector(".gimonbox"), play = card.querySelector(".skplay"), no = card.querySelector(".skno");
      if (!r.known || !play || !foe) return;
      if (alNes()) {
        const size = () => skNes(place, foe, null), go = () => skNes(place, foe, r.s);
        play.hidden = !r.s.fight; no.hidden = !!r.s.fight; no.textContent = t("gl.sk.unused");
        if (r.s.fight) { play.onclick = place.onclick = go; place.classList.add("ftclick"); go(); } else size();
        return;
      }
      const draw = () => glFight(place, [[foe, 0, 0]], map, [foe]);
      let ready = draw(), was = "";
      const cast = async () => {
        if (place.ftend) return place.ftend();
        const v = await busy(place, ftView(r.s.view));
        await ready;
        if (!card.isConnected || !place.fight || place.ftend) return;
        const run = v && v.acts && v.acts[0], seen = run && run.frames.length > 2;
        play.hidden = !run; no.hidden = !!seen; no.textContent = t(!r.s.arm && !r.s.fight ? "gl.sk.unused" : "gl.sk.unseen");
        place.classList.toggle("ftclick", !!run);
        if (!run) return;
        play.classList.add("on"); await ftPlay(place, v, run); play.classList.remove("on");
      };
      play.onclick = place.onclick = cast;
      if (GL.skResize) GL.skResize.disconnect();              // (the window made larger or smaller: drawn again at its scale)
      GL.skResize = new ResizeObserver(([e]) => { const now = e.contentRect.width + "x" + e.contentRect.height; if (was && was !== now && card.isConnected) ready = draw(); was = now; });
      GL.skResize.observe(card);
      cast();
    } });
}

// Dragon Warrior's, Dragon Quest's: the battle's window whole; a spell flashes the screen eight times (BWScreenFlash: two frames as it is, three in greys), then the enemy blinks if it is hurt
function skNes(place, foe, s) {
  const B = GL.data.battle, sc = B[foe.battle] || B.dungeon, room = place.closest(".gisheet"), k = glSnap(Math.min(1100, room.clientWidth - 316, $("gl-grid").clientHeight - 92) / sc.w), run = (place.run = {});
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
  const tick = (now) => {
    if (place.run !== run || !cv.isConnected) return;
    while (steps.length && now >= until) { const [frames, does] = steps.shift(); does(); until += 1000 * frames / 60; }
    if (steps.length) requestAnimationFrame(tick);
  };
  requestAnimationFrame(tick);
}

// --- the Companions tab ---
// a member's face as the battles' windows show it (hub/allies.py FACES: a piece of the icons' sheet, as large in every game); its icon without one
const alFace = (a) => (!a.face ? glItemIcon(a.icon) : `<span class="alface" aria-hidden="true" style="--x:${a.face[0]};--y:${a.face[1]};--w:${a.face[2]};--k:${96 / a.face[2] * Math.max(1, Math.round(0.8 * (devicePixelRatio || 1))) / (devicePixelRatio || 1)}"></span>`);
// the hero of Dragon Warrior or Dragon Quest walking, every way it faces side by side
function alHero(place) {
  const m = GL.data.models.find((x) => x.id === glSkin()), k = glSnap(Math.min(9, place.clientWidth / (24 * m.orients.length))), still = noMotion();
  place.innerHTML = `<div class="alnes">${m.orients.map(() => "<canvas></canvas>").join("")}</div>`;
  const all = [...place.querySelectorAll("canvas")].map((cv, i) => ({ cv, kept: {}, frames: m.anims[0].steps.find((x) => x.orient === m.orients[i]).frames, shown: -1 }));
  const tick = (now) => {
    if (!all[0].cv.isConnected) return;
    for (const x of all) { const f = x.frames[still ? 0 : Math.floor(now / (1000 * 16 / 60)) % x.frames.length]; if (f !== x.shown) { x.shown = f; glDrawAt(x.cv, m, f, false, k, x.kept); x.cv.style.width = m.frames[f].w * k + "px"; x.cv.style.height = m.frames[f].h * k + "px"; } }
    if (!still) requestAnimationFrame(tick);
  };
  tick(performance.now());
}
// one walking in place, as on the maps, the four ways side by side, on the scenery of a battle
async function alWalk(place, a, map) {
  const s = m4Sheet(a.sheet), want = (place.want = {}), d = devicePixelRatio || 1;
  await s.ready;
  if (place.want !== want || !place.isConnected || !place.clientWidth) return;
  const W = place.clientWidth, H = place.clientHeight, k = s.img ? glSnap(Math.min(W / (5.5 * s.w), H / (2.1 * s.h))) : 1, at = [Math.round(W / 2 * d) / d, Math.round(H * .74 * d) / d], scene = map ? await m4Battle(place, map, glSnap(k / 2), at) : null;
  if (place.want !== want || !place.isConnected) return;
  if (scene) scene.show();
  place.querySelectorAll(".alwalk").forEach((x) => x.remove());
  if (!s.img) return;
  const cv = document.createElement("canvas"), gap = Math.round(s.w * .35), ways = s.rows === 8 ? [4, 2, 6, 0] : s.rows === 4 ? [2, 1, 3, 0] : [0], g = cv.getContext("2d");
  cv.className = "alwalk"; cv.width = ways.length * (s.w + gap) - gap; cv.height = s.h;
  Object.assign(cv.style, { width: cv.width * k + "px", height: cv.height * k + "px", left: Math.round((at[0] - cv.width * k / 2) * d) / d + "px", top: Math.round((at[1] - s.h * k) * d) / d + "px" });
  cv.setAttribute("role", "img"); cv.setAttribute("aria-label", alName(a));
  place.append(cv);
  const still = noMotion();
  let shown = -1;
  const tick = (now) => {
    if (!cv.isConnected) return;
    const step = still ? 0 : Math.floor(now / 180) % 4, f = s.n < 2 ? 0 : s.n === 2 ? step & 1 : [1, 0, 1, 2][step];
    if (f !== shown) {
      shown = f; g.clearRect(0, 0, cv.width, cv.height);
      ways.forEach((row, i) => { const n = row * s.n + f; g.drawImage(s.img, s.line ? n % s.line * s.dx : f * s.dx, s.line ? Math.floor(n / s.line) * s.dy : (row + 1) * s.dy - s.h, s.w, s.h, i * (s.w + gap), 0, s.w, s.h); });
    }
    if (!still) requestAnimationFrame(tick);
  };
  tick(performance.now());
}
// what it learns: [[the level, 0: as it joins, the skill]], those of a level not reached yet unknown
const alLearns = (a) => skAll().flatMap((s) => (s.by || []).filter(([n]) => alOf(n) === a).map(([, level]) => [level, s])).sort((x, y) => x[0] - y[0]);
function alSheet(r) {
  if (r.j) return alJobSheet(r);
  const a = r.a, m = a.monster && gpMonster(a.monster);
  if (!r.known) return glBeastParts([[r.num, GL_UNKNOWN, alStats().map((k) => [alStat(k), GL_UNKNOWN, 'class="mystery"'])]], glItemQ(), "");
  const top = alTop(a), grows = a.rows.length > 1, learns = alLearns(a), things = GL.data.items.filter((i) => (GL.data.wearers ? i.wear && i.wear.some((k) => alOf(GL.data.wearers[k].n) === a) : ["weapon", "armor", "shield"].includes(i.kind))), n = (v) => v.toLocaleString(LANG);
  const note = alNes() ? `<p class="muted">${esc(t("tip.dw.name"))}</p>` : "";
  const plate = `<div class="alplate" role="group" aria-label="${esc(t("gl.al.battle"))}">${alFace(a)}<span class="alwho">${esc(alName(a))}</span>${["hp", "mp"].map((k) => `<span>${esc(t("gl.stat." + k))} <b data-now="${k}"></b></span>`).join("")}${grows ? `<span>${esc(t("gl.al.level"))} <b data-now="level"></b></span>` : ""}</div>`;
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
  const join = a.joins ? `<p>${esc(t("gl.al.join.d", { a: a.joins[0], b: a.joins[1], c: a.joins[2] }))}</p>${a.names.length ? `<p class="muted">${esc(t("gl.al.names"))} : ${esc(a.names.join(", "))}</p>` : ""}` : "";
  return `<div class="alleft"><div class="panel gibs"><div class="gimonbox"></div>${plate}</div>${alPart(t("gl.al.wear"), wear)}</div><div class="gibside"><div class="panel gibf"><div class="gihead"><h3 aria-level="2">${esc(alName(a))}</h3><span class="ginum">${esc(t("gl.item.num"))} ${r.num}</span></div>${stats}</div>${
    alPart(t("gl.al.join"), join)}${alPart(t("gl.al.skills"), spells.length ? `<ul class="allearns">${spells.join("")}</ul>` : `<p class="muted">${esc(t("gl.al.none"))}</p>`)}${m && a.joins ? gpMetHtml([a.monster]) : ""}</div>`;
}
// a vocation (DQ VI): what it asks for, what it leaves of each statistic, what each of its ranks teaches
function alJobSheet(r) {
  const j = r.j, jobs = alJobs(), stats = ["hp", "wis", "str", "agi", "res", "mp", "style"];
  if (!r.known) return `<div class="panel gibf aljob"><div class="gihead"><h3 aria-level="2">${GL_UNKNOWN}</h3><span class="ginum">${esc(t("gl.item.num"))} ${r.num}</span></div>${glItemQ()}</div>`;
  const chip = (n) => { const x = jobs.find((y) => y.n === n); return alJobKnown(x) ? `<button type="button" class="btn small alchip" data-ally="j${n}"><span>${esc(x.name)}</span></button>` : alUnmet(1); };
  const leads = jobs.filter((x) => x.asks.includes(j.n)), thing = j.item && glItemOf(j.item), learns = (r_) => [...new Set([...r_[2], ...r_[3]])].map((n) => skAll().find((s) => !s.arm && (s.n === n || s.out === n))).filter((s, i, all) => s && all.indexOf(s) === i);
  return `<div class="panel gibf aljob"><div class="gihead"><h3 aria-level="2">${esc(j.name)}</h3><span class="ginum">${esc(t("gl.item.num"))} ${r.num}</span></div>
    ${j.asks.length ? `<h4 aria-level="3">${esc(t("gl.job.asks"))}</h4><div class="alchips">${j.asks.map(chip).join("")}</div>${j.any ? `<p class="muted">${esc(t("gl.job.any"))}</p>` : ""}` : ""}
    ${thing ? `<p>${esc(t("gl.job.item", { item: glItemKnown(thing) ? thing.name : GL_UNKNOWN }))}</p>` : ""}
    ${leads.length ? `<h4 aria-level="3">${esc(t("gl.job.leads"))}</h4><div class="alchips">${leads.map((x) => chip(x.n)).join("")}</div>` : ""}
    <h4 aria-level="3">${esc(t("gl.job.share"))}</h4>${alFacts(stats.map((k, i) => [glItemStat(k), `${(j.share[i] - 100 > 0 ? "+" : "") + (j.share[i] - 100).toLocaleString(LANG)} %`]))}
  </div><div class="panel gibf aljob"><h3 aria-level="2">${esc(t("gl.job.ranks"))}</h3><ol class="alranks">${j.ranks.map((r_, i) => `<li><span class="ginum">${i + 1}</span><span><b>${esc(r_[0] || "")}</b><span class="muted">${r_[1] ? esc(t("gl.job.won", { n: r_[1].toLocaleString(LANG) })) : ""}</span></span><span class="alchips">${
    learns(r_).map((s) => (skKnown(s) ? `<button type="button" class="btn small ghost" data-skill="${s.key}">${esc(s.name)}</button>` : alUnmet(1))).join("")}</span></li>`).join("")}</ol></div>`;
}
function alShow(fresh) {
  const box = $("gl-grid"), map = alScene();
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
      const a = r.a, place = card.querySelector(".gimonbox"), m = a.monster && gpMonster(a.monster), slide = card.querySelector("[type=range]"), top = alTop(a);
      const draw = () => (alNes() ? alHero(place) : m ? glFight(place, [[m, 0, 0]], m.battle ? (glTimesOf(m.battle)[0] || [])[1] : map, [m]) : alWalk(place, a, map));
      const now = () => {                                    // (the statistics of the level chosen)
        const level = slide ? +slide.value : a.rows[0][0], row = a.rows.find((x) => x[0] === level) || a.rows[0], told = level <= top || !slide;
        const values = { level: String(level), exp: row[1].toLocaleString(LANG), ...Object.fromEntries(alStats().map((k, i) => [k, row[i + 2].toLocaleString(LANG)])) };
        card.querySelectorAll("[data-now]").forEach((x) => (x.textContent = told || x.dataset.now === "level" ? values[x.dataset.now] : GL_UNKNOWN));
        card.querySelectorAll(".alcurve i").forEach((x) => { const all = a.rows.map((y) => y[+x.dataset.stat + 2]), most = Math.max(...all, 1); x.hidden = !told; x.style.left = `calc(12px + (100% - 24px) * ${(level - a.rows[0][0]) / (a.rows.length - 1)})`; x.style.setProperty("--up", all[level - a.rows[0][0]] / most); });
        if (slide) slide.setAttribute("aria-valuetext", t("gl.sk.level", { n: level }));
      };
      if (slide) slide.oninput = now;
      now(); draw();
      if (GL.skResize) GL.skResize.disconnect();
      let was = "";
      GL.skResize = new ResizeObserver(([e]) => { const size = e.contentRect.width + "x" + e.contentRect.height; if (was && was !== size && card.isConnected) draw(); was = size; });
      GL.skResize.observe(card);
    } });
}
