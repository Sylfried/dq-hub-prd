// The Companions tab: who joins the party, how each one grows, what it learns and wears; the Vocations tab (DQ VI); the Skills tab: every spell, ability and weapon, played on a dummy as the game's
// engine shows it (fights.js). Both known as the game gives them (hub/allies.py, hub/progress.py seen).
"use strict";

const alNes = () => !!GL.data.battle && !GL.data.battle.scenes;      // (Dragon Warrior, Dragon Quest: a battle's window of the console, no icon, no scenery in 3D)
const alStats = () => GL.data.grows || ["str", "agi", "res", "wis", GL.data.stats.style ? "style" : "luck", "hp", "mp"];      // (a level's row, after its number and its experience)
const alOf = (n) => (GL.data.allies || []).find((a) => a.n === (m4Four() && n === 2 ? 1 : n));
const alHero = (a) => a.n === 1 || (m4Four() && a.n === 2), alKind = (a) => a.name || t(m4Four() ? "gl.map4.hero" : "gl.char.hero");
// (the hero has the name of the adventure followed, even before he joins: DQ IV's first chapters)
const alName = (a) => { const own = alHero(a) && (glLog() || {}).hero, name = own ? own[0].toUpperCase() + own.slice(1) : alKind(a); return a.young ? t("gl.al.young", { name }) : name; };
// what it is in the adventure followed (gallery.js glStand): all of it, the furthest first (several monsters of a kind); its name there
const alMine = (a) => { const S = glStand(); return S ? (m4Four() && a.n === 1 ? [1, 2] : [a.n]).flatMap((n) => S.members[n] || []).sort((x, y) => y.level - x.level) : []; };
const alCalled = (a) => { const [me] = alMine(a), name = me && me.name; return name ? name[0].toUpperCase() + name.slice(1) : alName(a); };
// the highest level it reached in the party (DQ IV's hero: one or the other), none if it never joined; the last one once unlocked for good
const alLevel = (n) => { if (glOfficial("allies")) return (alOf(n) || {}).last ?? null; const M = (GL.seen && GL.seen.members) || {}, all = (m4Four() && n < 3 ? [1, 2] : [n]).filter((k) => k in M).map((k) => M[k]); return all.length ? Math.max(...all) : null; };
const alStat = (k) => glItemStat(k).replace(/\s*[:：]\s*$/, "");      // (as the game names it)
const alKnown = (a) => !GL.seen || alLevel(a.n) != null || glOwned("ally." + a.n);
// how far its growth is known: as far as it went, all of it once shown by hand or given
const alTop = (a) => (!GL.seen || glOwned("ally." + a.n) ? a.last : Math.min(a.last, Math.max(a.first, alLevel(a.n) || 0)));
// (the level it learns something at, once reached: from the start, what it has as it joins)
const alAt = (a, level) => (level > a.first ? t("gl.sk.level", { n: level <= alTop(a) ? level : "??" }) : t("gl.sk.start"));
// the vocations (DQ VI): the first ones once someone has one, the others once those they ask for are mastered
const alJobs = () => GL.data.jobs || [], alJobMine = (j) => { const got = (GL.seen && GL.seen.jobs) || []; return got.includes(j.n) || ((GL.seen && GL.seen.had) || []).includes(j.n) || (j.asks.length ? j.asks[j.any ? "some" : "every"]((n) => got.includes(n)) : !j.item && got.includes(0)); };
const alJobThere = (j) => GL.data.allies.some((a) => ((((alTrack(a.n) || [])[1] || [])[j.n - 1]) || [0])[0] > 0);      // (in the adventure followed)
const alJobKnown = (j) => !GL.seen || alJobMine(j) || glOwned("ally.j" + j.n);

// the skills, bare hands, the weapons, the other items used in a battle: {key: its bonus key, view: what the engine plays (fights.js ftView), name..., arm: the item, hard: it may hit critically, use: it does something used in a battle}
const skAll = () => GL.data._skills || (GL.data._skills = (GL.data.skills || []).map((s) => ({ ...s, key: "skill." + s.n, view: "s" + s.n }))
  .concat((GL.data.arms || []).map(([n, hard, use]) => ({ arm: n ? glItemOf(n) : null, n, hard, use, key: "skill.w" + n, view: "w" + n, sort: "arm" })).filter((x) => !x.n || (x.arm && !x.arm.of)).map((x) => ({ ...x, name: x.arm ? x.arm.name : t("gl.sk.fists") })))
  .concat((GL.data.things || []).map((n) => ({ arm: glItemOf(n), n, use: 1, key: "skill.u" + n, view: "u" + n, sort: "thing" })).filter((x) => x.arm && !x.arm.of).map((x) => ({ ...x, name: x.arm.name }))));
const skBare = (s) => s.sort === "arm" && !s.arm;
// (learnt: noted by the port, or by a member at the level it reached, or by a vocation mastered; a weapon: owned; bare hands: as soon as someone is there)
const skMine = (s) => !!GL.seen && (skBare(s) ? GL.data.allies.some((a) => alLevel(a.n) != null) : s.arm ? glStates(s.arm).some(glItemMine) : (GL.seen.skills || []).some((n) => n === s.n || n === s.out) || s.by.some(([who, level]) => alLevel(who) != null && alLevel(who) >= level) || s.jobs.some(([job]) => (GL.seen.jobs || []).includes(job)));
const skKnown = (s) => !GL.seen || skMine(s) || glOwned(s.key);
// who knows it in the adventure followed (a weapon: who has it; Dragon Warrior: by its level), bare hands nobody's
const skWho = (s) => GL.data.allies.filter((a) => !skBare(s) && alMine(a).some((m) => (s.arm ? glStates(s.arm).some((i) => m.has.includes(i.n)) : m.knows.some((n) => n === s.n || n === s.out) || (alNes() && s.by.some(([, level]) => level <= m.level)))));
const SK_SORTS = ["attack", "heal", "aid", "away", "feat", "arm", "thing"];
// what may be played of it: {the name of a view without whom it is aimed at: its button's text}
const skDoes = (s) => (s.sort === "arm" ? [["w", "blow"], ["c", "critical", s.hard], ["u", "use", s.use]].filter(([, , has = true]) => has).map(([how, name]) => [how + s.n, name]) : s.sort === "thing" ? [[s.view, "use"]] : s.fight ? [[s.view, "play"]] : []);
const skHead = (text) => `<h3 class="alhead" aria-level="2">${esc(text)}</h3>`;
const alRange = ([a, b]) => (a === b ? a.toLocaleString(LANG) : `${a.toLocaleString(LANG)}-${b.toLocaleString(LANG)}`);
const alFacts = (all, more = "") => `<dl class="gifacts ${more}">${all.filter(Boolean).map(([k, v]) => `<div><dt>${esc(k)}</dt><dd>${v}</dd></div>`).join("")}</dl>`;
const alPart = (title, html) => (html ? `<section class="alpart"><h3 aria-level="2">${esc(title)}</h3>${html}</section>` : "");
// someone, by its icon in the menus and its name, to its sheet; not met yet: nothing of it told
const alChip = (n, more, mark = "") => { const a = alOf(n); return a && (alKnown(a) ? `<button type="button" class="btn small alchip" data-ally="${a.n}">${alHead(a)}<span>${esc(alName(a))}</span>${more ? `<span class="muted">${esc(more)}</span>` : ""}${mark}</button>` : ""); };
const alUnmet = (n) => (n ? `<span class="muted">${n > 1 ? n + " × " : ""}${GL_UNKNOWN}</span>` : "");
const alLinks = (card) => {
  card.querySelectorAll("[data-ally]").forEach((b) => (b.onclick = () => { GL.ally = { key: GL.key, b: "ally." + b.dataset.ally }; glGo(b.dataset.ally[0] === "j" ? "jobs" : "allies"); }));
  card.querySelectorAll("[data-skill]").forEach((b) => (b.onclick = () => { GL.skill = { key: GL.key, b: b.dataset.skill }; glGo("skills"); }));
  card.querySelectorAll("[data-thing]").forEach((b) => (b.onclick = () => { GL.item = { key: GL.key, n: +b.dataset.thing }; glGo("items"); }));
};

// --- the Skills tab ---
const skFoe = () => gpMonster(GL.data.dummy);
// the sceneries of the game's battles, in the order of its bestiary: [{key, id, at: the maps they are seen in}], for glSceneBar
const skScenes = () => (GL.data._sceneries ||= [...Map.groupBy((alNes() ? [] : GL.data.models).filter((m) => m.kind === "monsters").flatMap((m) => m.scenes || []), (x) => x.id)].map(([id, all]) => ({ key: id, id, at: [...new Set(all.flatMap((x) => x.at))] })).filter((x) => glTimesOf(x.id).length));
// one is had once a battle was seen on it, whatever the time of the day (the port notes each map it shows); the first one always
const skSeen = (x) => !GL.seen || x === skScenes()[0] || glTimesOf(x.id).some(([, map]) => GL.seen.maps.includes(map));
// two groups of two dummies on a scenery's map, their names over them as in a battle; what is already there stays
async function skStage(place, map) {
  const foe = skFoe(), men = glLineUp([foe, foe, foe, foe]), up = glExtent(foe)[1], F = await glFight(place, men, map);
  if (F && F !== place.named) { place.named = F; ftNames(place, [0, 2].map((i) => [t("gl.sk.dummies"), 2, (men[i][1] + men[i + 1][1]) / 2, up])); }
}
// what is played: on the dummy `i`, one at random when none is asked for, with what the game draws too, as often as it does: one of the outcomes (picks), what comes with it (adds: each once in so many)
async function skRoll(view, i = Math.floor(4 * Math.random())) {
  const v = await ftView(`${view}-${i}`);
  if (!v) return null;
  const adds = v.adds.reduce((bits, n, k) => (Math.random() * n < 1 ? bits | 1 << k : bits), 0);
  return v.picks ? ftView(`${view}-${i}-p${Math.floor(v.picks * Math.random())}`) : adds ? ftView(`${view}-${i}-a${adds}`) : v;
}
function skSheet(r) {
  const s = r.s, bits = [];
  if (!r.known) return glBeastParts([[r.num, GL_UNKNOWN, ["mp", "to"].map((k) => [k === "mp" ? t("gl.stat.mp") : t("gl.sk.to"), GL_UNKNOWN, 'class="mystery"'])]], glPictureHtml(glItemQ()));
  if (skBare(s)) bits.push(`<div class="gibf"><div class="gihead"><h3 aria-level="2">${esc(s.name)}</h3><span class="ginum">${esc(t("gl.item.num"))} ${r.num}</span></div></div>`);
  else if (s.arm) {
    const who = [...new Set((s.arm.wear || []).map((k) => alOf(GL.data.wearers[k].n)).filter(Boolean))], on = who.filter(alKnown);
    bits.push(`<div class="gibf"><div class="gihead">${glItemIcon(s.arm.icon)}<h3 aria-level="2">${esc(s.name)}</h3><span class="ginum">${esc(t("gl.item.num"))} ${r.num}</span></div>${s.arm.desc ? `<p>${esc(s.arm.desc)}</p>` : ""}${
      alFacts([s.arm.atk != null && [glItemStat("atk"), "+" + s.arm.atk]])}${glFxParts(s.arm)}<p><button type="button" class="btn small" data-thing="${s.arm.n}">${esc(t("gl.items"))}</button></p></div>`,
      alPart(t("gl.item.wear"), `<div class="alchips rows">${on.map((a) => alChip(a.n, "")).join("")}${alUnmet(who.length - on.length)}</div>`));
  } else {
    const many = (x, one, unknown) => { const known = x.map(one).filter(Boolean); return x.length ? `<div class="alchips rows">${known.join("")}${unknown(x.length - known.length)}</div>` : ""; };
    const to = !s.to ? "--" : t("gl.sk.to." + (s.to === 1 ? 1 : `${s.to}${Math.min(s.to === 2 ? 2 : 3, Math.max(1, s.many))}`));
    bits.push(`<div class="gibf"><div class="gihead"><h3 aria-level="2">${esc(s.name)}</h3><span class="ginum">${esc(t("gl.item.num"))} ${r.num}</span></div>${s.about ? `<p>${esc(s.about)}</p>` : ""}${
      alFacts([[t("gl.stat.mp"), s.mp === 255 ? esc(t("gl.sk.all")) : s.mp], [t("gl.sk.to"), esc(to)], s.to > 2 && s.hits[1] && [t(s.drains ? "gl.sk.drains" : "gl.sk.hits"), alRange(s.hits)], s.to < 3 && s.cures[1] && [t("gl.sk.cures"), s.cures[1] > 900 ? esc(t("gl.sk.all")) : alRange(s.cures)],
        s.turns != null && [t("gl.sk.lasts"), s.turns ? esc(t(s.turns[1] > 1 ? "gl.sk.turns" : "gl.sk.turn", { n: alRange(s.turns) })) : esc(t("gl.sk.whole"))]])}${
      s.fx.length || s.odds.length ? `<div class="fxg">${glFxList([...s.fx, ...s.odds], s.family != null && (GL.data.families[s.family] || {}).name)}</div>` : ""}</div>`,
      alPart(t("gl.sk.by"), many(s.by, ([n, level]) => alChip(n, alAt(alOf(n), level)), alUnmet)),
      alPart(t("gl.al.jobs"), many(s.jobs, ([n, rank]) => { const j = alJobs().find((x) => x.n === n); return alJobKnown(j) && `<button type="button" class="btn small alchip" data-ally="j${n}"><span>${esc(j.name)}</span><span class="muted">${esc(t("gl.sk.rank", { n: rank }))}</span></button>`; }, alUnmet)));
  }
  const own = skWho(s);
  if (own.length) bits.push(alPart(t("gl.here"), `<div class="alchips rows">${own.map((a) => alChip(a.n, "")).join("")}</div>`));
  return `${alNes() || csAway(s) ? csHtml() : glBattleHtml("skills")}<div class="gibside">${bits.join("")}</div>`;
}
const skThere = (s) => `${t("gl.here")} : ${skWho(s).map(alCalled).join(", ")}`;
function skShow(fresh) {
  const box = $("gl-grid"), foe = skFoe();
  box.onwheel = box.onpointerdown = box.onpointermove = box.onpointerup = box.onpointercancel = box.ondblclick = null;
  box.style.backgroundImage = "";
  glGameFont();
  const all = skAll().toSorted((a, b) => SK_SORTS.indexOf(a.sort) - SK_SORTS.indexOf(b.sort)), rows = all.map((s, i) => ({ b: s.key, num: i + 1, name: s.name, icon: s.arm ? glItemIcon(s.arm.icon) : "", known: skKnown(s), there: skWho(s).length ? glThere("", skThere(s)) : "", hand: skKnown(s) && glByHand("skills", skMine(s), s.key), s,
    head: i && all[i - 1].sort === s.sort ? "" : skHead(t("gl.sk." + s.sort)) }));
  box.style.setProperty("--icons", GL.data.icons ? `url("${GL.data.icons}")` : "none");
  glShelf(box, rows, { tab: "skills", look: alNes() ? "gibeast nes" : "gibeast", most: 221, sheet: skSheet, ready: (r) => r.known && !alNes() && (csAway(r.s) ? csReady(r.s) : skNow().ready()),
    near: (r) => r.known && !alNes() && Promise.all([...(r.s.field ? [0, 1, 2].map((n) => `f${r.s.n}-${n}`) : []), ...skDoes(r.s).flatMap(([view]) => [0, 1, 2, 3].map((i) => `${view}-${i}`))].map((x) => ftView(x))), at: rows.findIndex((r) => GL.skill && GL.skill.key === GL.key && r.b === GL.skill.b),
    pick: (r, card, again) => {
      GL.skill = { key: GL.key, b: r.b };
      alLinks(card);
      const place = card.querySelector(".gimonbox"), acts = card.querySelector(".ftacts"), s = r.s;
      if (!r.known) { if (alNes()) nsSize(place); else ftWhole(place); }
      if (!r.known || !acts || !foe) return;
      if (alNes()) return csNesSheet(place, card, s, foe);
      csMode(card, s.fight && s.field, csAway(s), (keys) => again((next) => keys && next.querySelector(".csmode [aria-checked=true]").focus()));
      if (csAway(s)) return csSheet(place, card, s);
      skSet(place, card.querySelector(".gibs"));      // (its dummies stay from one skill to the next)
      const does = skDoes(s);
      const no = s.fight === 0 ? t("gl.sk.unused") : "";
      redraw(acts, does.map(([view, name]) => `<button type="button" class="btn ftact" data-view="${view}">${glIcon("M7 5l12 7-12 7z", 15)}<span>${esc(t("gl.sk." + name))}</span></button>`).join("") + (no && `<span class="muted">${esc(no)}</span>`));
      const all = [...acts.children].filter((b) => b.dataset.view), next = new Map(), ahead = (b) => next.set(b, skRoll(b.dataset.view)), cast = async (b, i) => {
        if (place.ftpass) return place.ftpass();
        if (place.ftend || all.some((x) => x.classList.contains("on"))) return;
        b.classList.add("on");
        const rolled = i != null || !next.has(b) ? skRoll(b.dataset.view, i) : next.get(b), [v] = await busy(place, Promise.all([rolled.then((v) => v && v.heard.then(() => v)), place.ready]));
        next.delete(b);
        if (v && b.isConnected && place.fight && !place.ftend) await ftPlay(place, v, v.acts[0]);
        if (b.isConnected) ahead(b);
        b.classList.remove("on");
      };
      ftHand(acts);
      all.forEach((b) => (b.onclick = () => cast(b)));
      place.onclick = all.length ? (ev) => cast(all[0], ftWhich(place, glLineUp([foe, foe, foe, foe]), ev)) : null;
      place.classList.toggle("ftclick", !!all.length); place.title = all.length ? t("gl.sk.play") : "";
      if (all.length) setTimeout(() => all[0].isConnected && all.forEach(ahead), 250);      // (ready before it is asked)
    } });
}
// The dummies' scenery, its choice, the time of the day: kept from one skill to the next, drawn again at the window's scale
function skNow() {
  const foe = skFoe(), all = skScenes().filter((x) => skSeen(x) || glOwned("scene." + x.id)), now = all.find((x) => GL.skScene && GL.skScene.key === GL.key && x.id === GL.skScene.id) || all[0], [time, map] = now ? glTimesOf(now.id).find(([n]) => n === GL.beastTime) || glTimesOf(now.id)[0] : [];
  return { all, now, time, map, ready: (to = { map, time }) => glSceneReady({ men: [[foe]], own: all, ...to }) };
}
function skSet(place, gibs) {
  const draw = () => {
    const { now, time, map, ready } = skNow(), own = skScenes().map((x) => { const v = "scene." + x.id, mine = skSeen(x); return { ...x, v, names: glPlaceNames(x.at), shut: !mine && !glOwned(v), hand: glByHand("skills", mine, v) }; });
    glSceneBar(gibs, own, now && own.find((x) => x.id === now.id), time, (x, n) => { GL.skScene = { key: GL.key, id: x.id }; GL.beastTime = n; const at = glTimesOf(x.id); onceReady(place, ready({ map: (at.find(([k]) => k === n) || at[0])[1], time: n }), draw); });
    place.ready = skStage(place, map);
  };
  draw();
  ftSized(place, draw);
}
// --- the Companions tab ---
// one's head: a face as the battles' windows show it (hub/gallery.py head), as the game draws it or in its pixels; Dragon Warrior's, Dragon Quest's hero: his sprite's
const alFine = () => store("hub.gallery.face") !== "pixels";
const alFace = (face, how = "pixels") => `/gallery/${GL.key}/face.${face.join(".")}.${how}.png`;
const alHead = (a) => (a.face ? `<img class="alhd" src="${alFace((alMine(a)[0] || a).face || a.face)}" style="--w:48" alt="">` : "");
function alPortrait(a) {
  const face = (alMine(a)[0] || a).face || a.face;
  if (!face) return '<span class="alface"><canvas></canvas></span>';
  return `<button type="button" class="alface" aria-pressed="${alFine()}" title="${esc(t("gl.al.fine"))}" aria-label="${esc(t("gl.al.fine"))}">${["pixels", "fine"].map((how) => `<img class="${how}" src="${alFace(face, how)}" style="--w:48" alt="">`).join("")}</button>`;
}
// (the console's hero: facing us, his head alone)
function alNesHead(cv) {
  const m = GL.data.models.find((x) => x.id === glSkin()), f = m.anims[0].steps.find((x) => x.orient === m.front).frames[0], k = glSnap(9);
  glDrawAt(cv, m, f, false, k, {});
  Object.assign(cv.style, { width: m.frames[f].w * k + "px", height: m.frames[f].h * k + "px", marginLeft: -2 * k + "px" });
  Object.assign(cv.parentNode.style, { width: 12 * k + "px", height: 11 * k + "px" });
}
// what it learns: [[the level, 0: as it joins, the skill]], those of a level not reached yet unknown
const alLearns = (a) => skAll().flatMap((s) => (s.by || []).filter(([n]) => alOf(n) === a).map(([, level]) => [level, s])).sort((x, y) => x[0] - y[0]);
// what it may master in all (DQ VI: what every vocation teaches too), what it has of it in the adventure followed (none followed: null)
const alMay = (a) => skAll().filter((s) => s.by && (s.jobs.length || s.by.some(([n]) => alOf(n) === a)));
const alHas = (a, s) => { const mine = alMine(a); return glOfficial("allies") || (mine.length ? mine.some((m) => m.knows.some((n) => n === s.n || n === s.out) || (alNes() && s.by.some(([, level]) => level <= m.level))) : null); };
const alTick = (on) => (on == null ? "" : on ? `<span class="alhas">${glIcon("M5 12.500l4.500 4.500L19 7.500", 14)}<span class="sr">${esc(t("gl.al.has"))}</span></span>` : '<span class="alhas"></span>');
function alSheet(r) {
  const a = r.a, m = a.monster && gpMonster(a.monster);
  if (!r.known) return glBeastParts([[r.num, GL_UNKNOWN, alStats().map((k) => [alStat(k), GL_UNKNOWN, 'class="mystery"'])]], glPictureHtml(glItemQ()));
  const top = alTop(a), grows = a.rows.length > 1, learns = alLearns(a), n = (v) => v.toLocaleString(LANG);
  const note = alNes() ? `<p class="muted">${esc(t("tip.dw.name"))}</p>` : "", [me, ...twins] = alMine(a), named = alCalled(a), kind = m ? glName(m) : alHero(a) ? alKind(a) : alName(a);
  // (its name, what it is, how it stands: as the adventure followed has it, else as it joins)
  const plate = `<div class="alplate"><span class="alat">${alPortrait(a)}</span><div class="alwho"><h3 aria-level="2">${esc(named)}</h3><span>${esc([named !== kind ? kind : "", me && me.waits ? t("gl.al.waits") : !me && glStand() ? t("gl.al.absent") : ""].filter(Boolean).join(" · ") || `${t("gl.item.num")} ${r.num}`)}</span></div><dl>${
    [[t("gl.al.level"), '<b data-now="level"></b>'], ...["hp", "mp"].map((k, i) => [t("gl.stat." + k), `${me ? `<span class="alnow"><b>${n(me.now[i])}</b> / </span>` : ""}<b data-now="${k}"></b>`])].map(([k, v]) => `<div><dt>${esc(k)}</dt><dd>${v}</dd></div>`).join("")}</dl></div>${
    twins.length ? `<p class="muted">${esc(t("gl.al.twins"))} : ${esc(twins.map((x) => `${x.name} (${t("gl.sk.level", { n: x.level })})`).join(", "))}</p>` : ""}`;
  // (the level: as far as it is in the adventure followed, else as far as it is known; one who gains none: the same line, still; then how near the chart is seen)
  const last = Math.max(a.first, me ? me.level : top), bars = `<div class="albars"><label class="allevel"><span>${esc(t("gl.al.level"))}</span><input type="range" min="${a.rows[0][0]}" max="${last}" value="${me ? last : Math.max(a.first, alLevel(a.n) || 0)}" step="1"${last > a.rows[0][0] ? "" : " disabled"}><b data-now="level"></b></label><label class="alscale"><span>${
    esc(t("gl.al.scale"))}</span><input type="range" min="0" max="${AL_NEAR}" value="${GL.alNear ?? AL_NEAR}" step="1"><b></b></label></div>`;
  const graph = `${bars}<div class="algraph"></div>`, curves = grows ? `<div class="alcurves" role="group" aria-label="${esc(t("gl.al.curve"))}">${alStats().map((k, i) => alCurve(a, k, i, top)).join("")}</div>
      <p class="muted">${esc(t("gl.al.exp"))} : <b data-now="exp"></b></p>${top < a.last ? `<p class="muted">${esc(t("gl.al.upto", { n: top }))}</p>` : ""}${note}` : `<p class="muted">${esc(t("gl.al.guest"))}</p>`;
  const spells = learns.map(([at, s]) => (at <= Math.max(top, a.first) ? `<li><span class="muted">${esc(alAt(a, at))}</span><button type="button" class="btn small ghost" data-skill="${s.key}">${esc(s.name)}</button>${alTick(alHas(a, s))}</li>` : `<li><span class="mystery">${GL_UNKNOWN}</span></li>`));
  const may = alJobs().length ? alMay(a) : [], got = (x) => alHas(a, x), list = (x) => (skKnown(x) ? `<button type="button" class="btn small ghost" data-skill="${x.key}"><span>${esc(x.name)}</span>${alTick(got(x))}</button>` : alUnmet(1));
  const all = may.length ? SK_SORTS.map((sort) => [sort, may.filter((s) => s.sort === sort)]).filter(([, x]) => x.length).map(([sort, x]) => `<h4 aria-level="3">${esc(t("gl.sk." + sort))} <span class="jcount">${x.filter(got).length}/${x.length}</span></h4><div class="almay">${x.map(list).join("")}</div>`).join("") : "";
  // (what the smith works on: once, as it is before)
  const things = alThings(a), known = things.filter((i) => !i.of && glStates(i).some(glItemKnown)), kinds = GL_ITEM_KINDS.filter((k) => things.some((i) => i.kind === k));
  const wear = kinds.map((k) => { const some = known.filter((i) => i.kind === k), many = things.filter((i) => i.kind === k && !i.of).length; return `<div class="alwear"><h4 aria-level="3">${esc(t("gl.ikind." + k))} <span class="jcount">${some.length}/${many}</span></h4><div>${some.map((i) =>
    { const on = me && glStates(i).some((x) => me.worn.includes(x.n)), name = i.name + (on ? ` (${t("gl.al.worn")})` : ""); return `<button type="button" data-thing="${i.n}"${on ? ' class="on"' : ""} title="${esc(name)}" aria-label="${esc(name)}">${glItemIcon(i.icon) || esc(i.name)}</button>`; }).join("")}</div></div>`; }).join("");
  const join = a.joins ? alFacts(a.joins.map((x, i) => [t("gl.al.join." + (i + 1)), "1/" + x]), "three") + (a.names.length ? `<p class="muted">${esc(t("gl.al.names"))} : ${esc(a.names.join(", "))}</p>` : "") : "";
  return `<div class="alleft"><section class="alpart">${plate}${graph}</section><section class="alpart">${curves}</section></div><div class="gibside">${
    a.guest || !things.length ? "" : '<section class="alpart algear"></section>'}${alPart(t("gl.al.skills"), spells.length ? `<ul class="allearns">${spells.join("")}</ul>` : `<p class="muted">${esc(t("gl.al.none"))}</p>`)}${
    all ? alPart(`${t("gl.al.may")} (${t("count.of", { n: may.filter(got).length, all: may.length })})`, all) : ""}${alPart(t("gl.al.wear"), wear)}${alPart(t("gl.al.join"), join)}${m && a.joins ? gpMetHtml([a.monster]) : ""}</div>`;
}
// --- the equipment aimed at: what one could wear best of all, by itself (its weapon's attack, the others' defence, then what else they give; nothing cursed), or chosen by hand: first as it was, then
// kept in the hub's settings (gear: {a game: {a companion: {a kind: an item}}}) ---
const AL_SLOTS = ["weapon", "armor", "shield", "helmet", "accessory"];
const alThings = (a) => GL.data.items.filter((i) => (GL.data.wearers ? i.wear && i.wear.some((k) => alOf(GL.data.wearers[k].n) === a) : ["weapon", "armor", "shield"].includes(i.kind)));
const alWorth = (i) => { const all = GL_ITEM_STATS.reduce((sum, k) => sum + (i[k] || 0), 0); return [(i.fx || []).some(([k]) => k === "curse") ? 0 : 1, i.kind === "weapon" ? i.atk || 0 : i.kind === "accessory" ? all : i.def || 0, all, (i.fx || []).length]; };
function alBest(a) {
  const better = (x, y) => { const p = alWorth(x), q = alWorth(y), k = p.findIndex((v, i) => v !== q[i]); return k >= 0 && p[k] > q[k]; };
  return Object.fromEntries(AL_SLOTS.map((kind) => [kind, alThings(a).filter((i) => i.kind === kind).reduce((best, i) => (!best || better(i, best) ? i : best), null)]).filter(([, i]) => i).map(([kind, i]) => [kind, i.n]));
}
const alGearOf = (a) => ((APP.settings.gear || {})[GL.key] || {})[a.n];
function alGearKeep(a, gear) {
  const all = { ...(APP.settings.gear || {}) }, mine = { ...(all[GL.key] || {}) };
  if (gear) mine[a.n] = gear; else delete mine[a.n];
  return saveSettings({ gear: { ...all, [GL.key]: mine } });
}
// its part (box)
function alGear(box, a) {
  const own = alGearOf(a), gear = own || alBest(a), things = alThings(a), [me] = alMine(a), slots = AL_SLOTS.filter((k) => things.some((i) => i.kind === k)), on = slots.map((k) => glItemOf(gear[k])).filter(Boolean);
  const known = (i) => glItemKnown(i), stands = (i) => (me && me.worn.includes(i.n) ? t("gl.al.worn") : glHave(i) ? t("gl.here.have") : "");
  const cell = (k) => {
    const i = glItemOf(gear[k]), says = i && known(i) ? stands(i) : "", inside = !i ? "<span>--</span>" : known(i) ? `${glItemIcon(i.icon)}<span>${esc(i.name)}</span><span class="muted">${esc(glItemDoes(i).slice(0, 1).join(""))}</span>` : `<span class="mystery">${GL_UNKNOWN}</span>`;
    return `<div class="algslot"><dt>${esc(t("gl.ikind." + k))}</dt><dd><button type="button" class="btn small${own ? " dd" : ""}" data-slot="${k}"${own ? ' aria-haspopup="listbox"' : i ? ` data-of="${i.n}"` : " disabled"}>${inside}${says ? `<span class="alhas" title="${esc(says)}">${glIcon("M5 12.500l4.500 4.500L19 7.500", 14)}<span class="sr">${esc(says)}</span></span>` : ""}${own ? '<span class="caret">▾</span>' : ""}</button></dd></div>`;
  };
  const owned = on.filter((i) => known(i) && stands(i)).length;
  box.innerHTML = `<h3 aria-level="2">${esc(t("gl.gear"))}</h3><div class="algbar"><div class="seg" role="radiogroup" aria-label="${esc(t("gl.gear"))}">${["auto", "own"].map((v) => `<button type="button" role="radio" data-gear="${v}" aria-checked="${(v === "own") === !!own}">${esc(t("gl.gear." + v))}</button>`).join("")}</div>${
    me ? `<span class="muted">${esc(t("gl.gear.have"))} : <b>${owned}/${on.length}</b></span>` : ""}</div><dl class="algear_">${slots.map(cell).join("")}</dl>`;
  const again = (sel) => { alGear(box, a); const b = box.querySelector(sel); if (b) b.focus({ preventScroll: true }); };
  box.querySelectorAll("[data-gear]").forEach((b) => (b.onclick = async () => { await alGearKeep(a, b.dataset.gear === "own" ? gear : null); again(`[data-gear="${b.dataset.gear}"]`); }));
  arrowList(box.querySelector(".seg"), "button", (b) => b.click(), true);
  box.querySelectorAll("[data-slot]").forEach((b) => (b.onclick = () => {
    const k = b.dataset.slot;
    if (!own) { const i = glItemOf(+b.dataset.of); if (!known(i)) return glUnveil("item." + i.n); GL.item = { key: GL.key, n: i.n }; return glGo("items"); }
    const list = things.filter((i) => i.kind === k).sort((x, y) => alWorth(y)[1] - alWorth(x)[1]);
    dropdown(b, [{ value: 0, label: "--" }, ...list.map((i) => ({ value: i.n, label: known(i) ? i.name : GL_UNKNOWN, icon: known(i) ? glItemIcon(i.icon) : "", sub: known(i) ? glItemDoes(i).slice(0, 1).join("") : "" }))], gear[k] || 0, async (n) => { const next = { ...gear }; if (n) next[k] = n; else delete next[k]; await alGearKeep(a, next); again(`[data-slot="${k}"]`); }).style.setProperty("--icons", GL.data.icons ? `url("${GL.data.icons}")` : "none");
  }));
}
// how a statistic grows, a card: its value at the level chosen, its curve as far as it is known; pressed, larger, with its levels and its values to read
function alCurve(a, k, i, top) {
  const all = a.rows.map((x) => x[i + 2]), most = Math.max(...all, 1), at = (j) => [100 * j / (all.length - 1), 100 - 100 * all[j] / most], known = a.rows.filter((x) => x[0] <= top).length, first = a.rows[0][0];
  const line = all.slice(0, known).map((_, j) => at(j).map((v) => v.toFixed(2)).join()).join(" L"), step = [1, 2, 5, 10, 20, 50, 100, 200, 500].find((s) => most / s <= 5), levels = [first, ...[20, 40, 60, 80].filter((l) => l < a.last && l > first), a.last];
  const values = Array.from({ length: Math.floor(most / step) }, (_, j) => (j + 1) * step);
  return `<button type="button" class="alcurve" data-stat="${i}" aria-pressed="false"><span>${esc(alStat(k))}</span><b data-now="${k}"></b><span class="alplot" aria-hidden="true"><svg viewBox="0 0 100 100" preserveAspectRatio="none">${
    values.map((v) => `<path class="rule" d="M0,${100 - 100 * v / most} H100"/>`).join("")}${known > 1 ? `<path class="area" d="M0,100 L${line} L${at(known - 1)[0].toFixed(2)},100 Z"/><path class="line" d="M${line}"/>` : ""}</svg>${
    values.map((v) => `<em class="y" style="bottom:${100 * v / most}%">${v.toLocaleString(LANG)}</em>`).join("")}${levels.map((l) => `<em class="x" style="left:${100 * (l - first) / (a.last - first)}%">${l}</em>`).join("")}<i></i></span></button>`;
}
// one's vocations in the adventure followed: [the vocation one has, [[its rank, the battles won in it], of each]] there (hub/maps56.py jobs), or null; unlocked for good: all mastered
const alTrack = (n) => { const log = glLog(), state = log && (glLatestOf(log) || {}).state, mine = state && state.jobs && state.jobs[n]; return !mine ? null : glOfficial("allies") ? [mine[0], mine[1].map((x) => [8, x[1]])] : mine; };
// what a vocation leaves of each statistic (the order of its shares), as the engine counts it: cut short, up to a limit (HaveJob::getEffect...)
const AL_SHARES = ["hp", "wis", "str", "agi", "res", "mp", "style"], alShare = (j, k) => j.share[AL_SHARES.indexOf(k)], alWith = (j, k, v) => Math.min(k === "hp" || k === "mp" ? 999 : 500, Math.trunc(v * alShare(j, k) / 100));
const alPercent = (v) => (v - 100 > 0 ? "+" : "") + (v - 100).toLocaleString(LANG) + " %";
// the most the engine lets each statistic be (BaseStatus::addStrength...: 255 in DQ IV and V, 500 in DQ VI; HP and MP 999; Dragon Warrior, Dragon Quest: a byte), the attack and the defence: that and the best of each kind of equipment
const alMost = (k) => (alNes() ? 255 : AL_FROM[k] ? alMost(AL_FROM[k]) + AL_SLOTS.reduce((n, kind) => n + Math.max(0, ...GL.data.items.filter((i) => i.kind === kind).map((i) => i[k] || 0)), 0) : k === "hp" || k === "mp" ? 999 : GL.key === "mobile/dq6" ? 500 : 255);
// how near the chart is seen: what its edge is of that most, in percent, a notch of its bar after another (the last one: all of it)
const AL_NEAR = 30, alNear = () => +(2 * 50 ** ((GL.alNear ?? AL_NEAR) / AL_NEAR)).toPrecision(2);
// A shape by statistic: rings: [[its class, v(a statistic): from 0 to 1]], says(a statistic): what is written under its name
function alShape(stats, rims, shapes, says) {
  const R = 118, point = (i, v) => { const w = Math.PI * 2 * i / stats.length; return [210 + Math.sin(w) * v, 156 - Math.cos(w) * v]; };
  const ring = (cls, v) => `<polygon class="${cls}" points="${stats.map((k, i) => point(i, R * v(k)).map((x) => x.toFixed(1)).join()).join(" ")}"/>`;
  return `<svg class="alradar" viewBox="0 0 420 316" aria-hidden="true">${rims.map((v) => ring("rim", () => v)).join("")}${stats.map((_, i) => `<line x1="210" y1="156" x2="${point(i, R)[0].toFixed(1)}" y2="${point(i, R)[1].toFixed(1)}"/>`).join("")}${shapes.map(([cls, v]) => ring(cls, v)).join("")}${
    stats.map((k, i) => { const [x, y] = point(i, R + 16), at = `x="${x.toFixed(1)}" text-anchor="${Math.abs(x - 210) < 8 ? "middle" : x > 210 ? "start" : "end"}"`, top = y < 60 ? y - 12 : y > 250 ? y + 8 : y - 3; return `<text ${at} y="${top.toFixed(1)}">${esc(alStat(k))}</text><text class="v" ${at} y="${(top + 15).toFixed(1)}">${says(k)}</text>`; }).join("")}</svg>`;
}
// what a vocation leaves of each statistic: a ring for all of it, its own shape over it, out of the most one leaves of any
function alRadar(j) {
  const most = Math.max(...alJobs().flatMap((x) => x.share));
  return alShape(alStats(), [50 / most, 150 / most, 1], [["base", () => 100 / most], ["with", (k) => alShare(j, k) / most]], (k) => esc(alPercent(alShare(j, k))))
    + `<p class="alkey" aria-hidden="true"><span class="base">${esc(t("gl.job.without"))}</span><span class="with">${esc(t("gl.job.with"))}</span><span class="edge">${esc(t("gl.al.edge"))}</span></p>`;
}
// the vocations by grade, as the game speaks of them: those one starts with, the advanced ones (two or three mastered first), the legendary one, those a scroll alone teaches
const AL_GRADES = ["base", "advanced", "legend", "secret"], alGrade = (j) => (j.item ? "secret" : j.any ? "legend" : j.asks.length ? "advanced" : "base");
const alByGrade = () => alJobs().toSorted((x, y) => AL_GRADES.indexOf(alGrade(x)) - AL_GRADES.indexOf(alGrade(y)) || x.n - y.n);
// how far one is in a vocation: the game's own stars, one a rank reached (its message font has them, empty ones too)
const alStars = (n) => `<span class="alstars" style='font-family:"${glFamily()}"' aria-hidden="true">${"★".repeat(n)}<i>${"☆".repeat(8 - n)}</i></span>`;
// what the equipment worn gives (me: one of the adventure followed) to each statistic, to the attack and the defence; as the game's own sheet counts it (hub/progress.py standing, shown: one's vocation taken
// off it), one who waits by what its items say
const AL_OWN = () => ["str", "agi", "res", "wis", alStats().includes("style") ? "style" : "luck", "hp", "mp"], AL_FROM = { atk: "str", def: "res" }, alBy = (list) => Object.fromEntries(AL_OWN().map((k, i) => [k, list[i]]));
function alWorn(me) {
  if (me.shown) {
    const own = alBy(me.stats), j = me.job && alJobs().find((x) => x.n === me.job), bare = (k) => (j ? alWith(j, k, own[k]) : own[k]);
    return { ...Object.fromEntries(AL_OWN().slice(0, 5).map((k, i) => [k, me.shown[i] - bare(k)])), atk: me.shown[5] - bare("str"), def: me.shown[6] - bare("res") };
  }
  const sum = (k) => me.worn.map(glItemOf).reduce((n, i) => n + ((i && i[k]) || 0), 0);
  return { ...Object.fromEntries(AL_OWN().slice(0, 5).map((k) => [k, sum(k)])), atk: sum("atk") + sum("str"), def: sum("def") };
}
// One's statistics at the level shown (values: by name, the game's own for it): what it has by itself (at the level it is in the adventure followed, me: its real ones, the seeds it ate taken off), then
// what is counted with it, at any level (GL.alOff: left out): the seeds it ate, the vocation chosen (DQ VI; GL.alJob: 0 none), what it wears, put together as the engine does. The shape: by itself, dotted, then all of it, each
// out of the most the game lets it be, whatever is shown; the table: each part
const alAxes = () => (alNes() ? ["str", "atk", "agi", "def", "hp", "mp"] : ["str", "atk", "agi", "res", "def", ...AL_OWN().slice(3)]);
function alRow(k, own, seeds, job, gear) {
  const s = alNes() && k === "def" ? "agi" : AL_FROM[k] || k, of = (v) => (alNes() && k === "def" ? Math.floor(v / 2) : v), base = own[s], ate = base + (seeds[s] || 0), left = job ? alWith(job, s, ate) : ate;      // (the console's defence: half one's agility)
  return { base: of(base), seeds: of(ate) - of(base), job: of(left) - of(ate), gear: gear[k] || 0, total: Math.min(alMost(k), of(left) + (gear[k] || 0)) };
}
function alGraph(box, a, values, me, level) {
  const mine = alTrack(a.n), jobs = alByGrade().filter(alJobKnown), j = GL.alJob === 0 ? null : jobs.find((x) => x.n === GL.alJob) || jobs.find((x) => mine && x.n === mine[0]) || null, n = (v) => v.toLocaleString(LANG);
  const at = (x) => (mine ? mine[1][x.n - 1] : [0, 0]), off = (GL.alOff ||= new Set()), [rank, won] = j ? at(j) : [0, 0], axes = alAxes(), parts = [...(alNes() ? [] : ["seeds"]), ...(alJobs().length ? ["job"] : []), "gear"];
  const real = !!(me && me.stats && (!level || me.level === level)), ate = me && me.seeds ? alBy(me.seeds) : {}, own = real ? Object.fromEntries(AL_OWN().map((k, i) => [k, me.stats[i] - (ate[k] || 0)])) : values;
  const rows = Object.fromEntries(axes.map((k) => [k, alRow(k, own, off.has("seeds") ? {} : ate, j, me && !off.has("gear") ? alWorn(me) : {})]));
  const near = alNear(), share = (what) => (k) => Math.min(1, 100 * Math.max(0, rows[k][what]) / alMost(k) / near);
  const part = (v) => `<td>${v ? (v > 0 ? "+" : "−") + n(Math.abs(v)) : '<span class="muted">–</span>'}</td>`, since = ate.str != null && !off.has("seeds") ? (glStand() || {}).seeds_since : 0;
  const count = (k) => `<label class="check"><input type="checkbox" data-count="${k}"${off.has(k) || !me ? "" : " checked"}${me ? "" : " disabled"}><span>${esc(t("gl.al." + k))}</span></label>`;
  box.innerHTML = `<div class="alcounts"><span class="muted">${esc(t("gl.al.count"))}</span><div role="group" aria-label="${esc(t("gl.al.count"))}">${parts.filter((k) => k !== "job").map(count).join("")}</div>${
    jobs.length ? `<span class="muted">${esc(t("gl.al.job"))}</span><div><button type="button" class="btn dd" aria-haspopup="listbox"><span class="strong">${esc(j ? j.name : t("gl.job.without"))}</span>${j && mine ? alStars(rank) : ""}<span class="caret">▾</span></button>${
      j ? `<button type="button" class="btn small ghost" data-ally="j${j.n}">${esc(t("gl.al.sheet"))}</button>` : ""}</div><p class="muted">${
      j && mine ? esc([rank ? (j.ranks[rank - 1] || [])[0] : "", rank > 7 ? t("gl.job.done") : rank ? t("gl.sk.rank", { n: rank }) : t("gl.job.never"), rank && rank < 8 ? t("gl.job.next", { n: n(Math.max(0, j.ranks[rank][1] - won)) }) : ""].filter(Boolean).join(" · ")) : "&nbsp;"}</p>` : ""}</div>
    ${alShape(axes, [.25, .5, .75, 1], [["base", share("base")], ["with", share("total")]], (k) => n(rows[k].total))}
    <p class="alkey"><span class="base">${esc(t("gl.al.base"))}</span><span class="with">${esc(t("gl.al.total"))}</span><span class="edge">${esc(near < 100 ? t("gl.al.edge.near", { n: `${n(near)} %` }) : t("gl.al.edge"))}</span></p>
    <table class="altable"><thead><tr><td></td><th scope="col">${esc(t("gl.al.base"))}</th>${parts.map((k) => `<th scope="col">${esc(t("gl.al." + k))}</th>`).join("")}<th scope="col">${esc(t("gl.al.total"))}</th><th scope="col">${esc(t("gl.al.max"))}</th></tr></thead><tbody>${axes.map((k) =>
      `<tr><th scope="row">${esc(alStat(k))}</th><td>${n(rows[k].base)}</td>${parts.map((x) => part(rows[k][x])).join("")}<td><b>${n(rows[k].total)}</b></td><td class="muted">${n(alMost(k))}</td></tr>`).join("")}</tbody></table>
    ${level && !alNes() ? `<p class="muted">${esc(t(real ? "gl.al.note.real" : "gl.al.note.plan", { n: level }))}${since == null || since > 60 ? " " + esc(t("gl.al.seeds.since")) : ""}</p>` : ""}`;
  const again = (sel) => { alGraph(box, a, values, me, level); const b = box.querySelector(sel); if (b) b.focus({ preventScroll: true }); };
  box.querySelectorAll("[data-count]").forEach((b) => (b.onchange = () => { if (b.checked) off.delete(b.dataset.count); else off.add(b.dataset.count); again(`[data-count="${b.dataset.count}"]`); }));
  const b = box.querySelector(".dd");
  if (!b) return;
  alLinks(box);
  const items = [{ value: 0, label: t("gl.job.without") }, ...jobs.flatMap((x, i) => [...(i && alGrade(jobs[i - 1]) === alGrade(x) ? [] : [{ head: t("gl.job." + alGrade(x)) }]), { value: x.n, label: x.name, sub: mine ? "★".repeat(at(x)[0]) + "☆".repeat(8 - at(x)[0]) : "", subCls: "alstar" }])];
  b.onclick = () => dropdown(b, items, j ? j.n : 0, (v) => { GL.alJob = v; again(".dd"); });
}
// a vocation (DQ VI): what it leaves of each statistic (first: at one place for all), what it asks for, what each of its ranks teaches
function alJobSheet(r) {
  const j = r.j, jobs = alJobs();
  if (!r.known) return glBeastParts([[r.num, GL_UNKNOWN, []]], glPictureHtml(glItemQ()));
  const chip = (n) => { const x = jobs.find((y) => y.n === n); return alJobKnown(x) ? `<button type="button" class="btn small alchip" data-ally="j${n}"><span>${esc(x.name)}</span></button>` : alUnmet(1); };
  const who = GL.data.allies.map((a) => { const [rank] = ((alTrack(a.n) || [])[1] || [])[j.n - 1] || [0]; return rank && alKnown(a) ? alChip(a.n, "", alStars(rank) + `<span class="sr">${esc(rank > 7 ? t("gl.job.done") : t("gl.sk.rank", { n: rank }))}</span>`) : ""; }).filter(Boolean);
  const leads = jobs.filter((x) => x.asks.includes(j.n)), thing = j.item && glItemOf(j.item), learns = (r_) => [...new Set([...r_[2], ...r_[3]])].map((n) => skAll().find((s) => !s.arm && (s.n === n || s.out === n))).filter((s, i, all) => s && all.indexOf(s) === i);
  return `<div class="alpart aljob"><div class="gihead"><h3 aria-level="2">${esc(j.name)}</h3><span class="ginum">${esc(t("gl.item.num"))} ${r.num}</span></div>
    <h4 aria-level="3">${esc(t("gl.job.share"))}</h4>${alRadar(j)}
    ${j.asks.length ? `<h4 aria-level="3">${esc(t("gl.job.asks"))}</h4><div class="alchips">${j.asks.map(chip).join("")}</div>${j.any ? `<p class="muted">${esc(t("gl.job.any"))}</p>` : ""}` : ""}
    ${thing ? `<p>${esc(t("gl.job.item", { item: glItemKnown(thing) ? thing.name : GL_UNKNOWN }))}</p>` : ""}
    ${leads.length ? `<h4 aria-level="3">${esc(t("gl.job.leads"))}</h4><div class="alchips">${leads.map((x) => chip(x.n)).join("")}</div>` : ""}
    ${who.length ? `<h4 aria-level="3">${esc(t("gl.job.who"))}</h4><div class="alchips two">${who.join("")}</div>` : ""}
  </div><div class="alpart aljob"><h3 aria-level="2">${esc(t("gl.job.ranks"))}</h3><ol class="alranks">${j.ranks.map((r_, i) => `<li><span class="ginum">${i + 1}</span><span><b>${esc(r_[0] || "")}</b><span class="muted">${r_[1] ? esc(t("gl.job.won", { n: r_[1].toLocaleString(LANG) })) : ""}</span></span><span class="alchips">${
    learns(r_).map((s) => (skKnown(s) ? `<button type="button" class="btn small ghost" data-skill="${s.key}">${esc(s.name)}</button>` : alUnmet(1))).join("")}</span></li>`).join("")}</ol></div>`;
}
const alThere = (a) => { const [me] = alMine(a); return !me ? "" : me.level ? glThere(String(me.level), `${t("gl.here")} : ${t("gl.sk.level", { n: me.level })}`) : glThere(); };
function alShow(fresh) {
  const box = $("gl-grid");
  box.onwheel = box.onpointerdown = box.onpointermove = box.onpointerup = box.onpointercancel = box.ondblclick = null;
  box.style.backgroundImage = "";
  box.style.setProperty("--icons", GL.data.icons ? `url("${GL.data.icons}")` : "none");
  const jobs = GL.kind === "jobs", all = jobs ? [] : GL.data.allies, sort = (a) => (a.joins ? "gl.al.monsters" : "gl.allies");
  const rows = all.map((a, i) => ({ b: "ally." + a.n, num: i + 1, name: a.joins ? alName(a) : alCalled(a), icon: alKnown(a) ? alHead(a) : "", known: alKnown(a), there: alThere(a), hand: alKnown(a) && glByHand("allies", alLevel(a.n) != null, "ally." + a.n), a, head: i && sort(all[i - 1]) === sort(a) ? "" : skHead(t(sort(a))) }))
    .concat((jobs ? alByGrade() : []).map((j, i, jobs) => ({ b: "ally.j" + j.n, num: all.length + i + 1, name: j.name, known: alJobKnown(j), hand: alJobKnown(j) && glByHand("allies", alJobMine(j), "ally.j" + j.n), j, head: i && alGrade(jobs[i - 1]) === alGrade(j) ? "" : skHead(t("gl.job." + alGrade(j))) })));
  glShelf(box, rows, { tab: jobs ? "jobs" : "allies", look: "gibeast", most: 221, sheet: (r) => (r.j ? alJobSheet(r) : alSheet(r)), at: rows.findIndex((r) => GL.ally && GL.ally.key === GL.key && r.b === GL.ally.b),
    ready: (r) => { const face = r.known && r.a && ((alMine(r.a)[0] || r.a).face || r.a.face), all = face ? ["pixels", "fine"].map((how) => picture(alFace(face, how))) : []; return all.every((p) => p.done) ? null : Promise.all(all); },
    pick: (r, card) => {
      GL.ally = { key: GL.key, b: r.b };
      alLinks(card);
      card.querySelectorAll(".gpmet [data-z]").forEach((b) => (b.onclick = () => { GL.zone = { key: GL.key, time: 2, ...GL.zone, id: b.dataset.z }; glGo("groups"); }));
      if (!r.known || r.j) return;
      const a = r.a, [me] = alMine(a), slide = card.querySelector(".allevel input:enabled"), near = card.querySelector(".alscale input"), graph = card.querySelector(".algraph"), head = card.querySelector(".alat canvas"), face = card.querySelector("button.alface"), plots = [...card.querySelectorAll(".alcurve")];
      if (head) alNesHead(head);
      if (face) face.onclick = () => { store("hub.gallery.face", alFine() ? "pixels" : "fine"); face.setAttribute("aria-pressed", alFine()); };
      // (a curve pressed: larger, at the top; along it, the level follows the pointer)
      plots.forEach((b) => (b.onclick = () => smoothly(() => { GL.alStat = b.getAttribute("aria-pressed") === "true" ? null : b.dataset.stat; plots.forEach((x) => x.setAttribute("aria-pressed", x.dataset.stat === GL.alStat)); })));
      plots.forEach((b) => (b.onpointermove = (ev) => {
        const p = b.querySelector(".alplot").getBoundingClientRect(), from = a.rows[0][0], level = Math.min(slide ? slide.max : from, Math.round(from + (a.last - from) * Math.min(1, Math.max(0, (ev.clientX - p.left) / p.width))));
        if (b.getAttribute("aria-pressed") === "true" && slide && level !== +slide.value) { slide.value = level; now(); }
      }));
      plots.forEach((x) => x.setAttribute("aria-pressed", x.dataset.stat === GL.alStat));
      if (plots.length) arrowList(card.querySelector(".alcurves"), ".alcurve", null, "grid");
      const now = () => {                                    // (the statistics of the level chosen)
        const level = slide ? +slide.value : a.rows[0][0], row = a.rows.find((x) => x[0] === level) || a.rows[0];
        const real = me && me.stats && me.level === level ? me.stats : row.slice(2);      // (its own, the seeds it ate counted, at the level it is)
        card.querySelectorAll(".alnow").forEach((x) => (x.hidden = !!slide && me.level !== level));      // (what is left of them, at the level it is alone)
        const values = { level: level ? String(level) : "–", exp: row[1].toLocaleString(LANG), ...Object.fromEntries(alStats().map((k, i) => [k, real[i].toLocaleString(LANG)])) };
        card.querySelectorAll("[data-now]").forEach((x) => (x.textContent = values[x.dataset.now]));
        plots.forEach((x) => { const all = a.rows.map((y) => y[+x.dataset.stat + 2]), most = Math.max(...all, 1), dot = x.querySelector("i"); dot.style.left = 100 * (level - a.rows[0][0]) / (a.rows.length - 1) + "%"; dot.style.bottom = 100 * row[+x.dataset.stat + 2] / most + "%"; });
        const shown = near.nextElementSibling.textContent = `${alNear().toLocaleString(LANG)} %`;
        near.setAttribute("aria-valuetext", shown);
        if (slide) slide.setAttribute("aria-valuetext", t("gl.sk.level", { n: level }));
        const gear = card.querySelector(".algear");
        alGraph(graph, a, Object.fromEntries(alStats().map((k, i) => [k, row[i + 2]])), me, slide && level);
        if (gear) alGear(gear, a);
      };
      if (slide) slide.oninput = now;
      // (nearer, by its bar or the wheel over the chart; two fingers on a touchpad: as far as they go)
      let rest = 0;
      const turn = (by) => { rest += by; const whole = Math.round(rest); if (!whole) return; rest -= whole; near.value = +near.value - whole; near.oninput(); };
      near.oninput = () => { GL.alNear = +near.value; now(); };
      graph.addEventListener("wheel", (ev) => { if (ev.target.closest(".alradar")) wheelView(ev, (k) => turn(Math.log(k) / Math.log(1.2)), (_, dy) => turn(dy / 40)); }, { passive: false });
      now();
    } });
}
