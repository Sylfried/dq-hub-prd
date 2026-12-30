// The quizzes.
"use strict";

// --- the quizzes: a set of 5, 10, 15... questions, on what was discovered alone (asked or offered). A question: {type, stage: {kind: what is shown over it, x}, prompt: its text, options, right:
// the options that are (a monster of the same shape, its palette another, right too), name: the answer in words}. The monsters: their shape in black, a detail of them, their picture in big pixels
// that get smaller, two of them one against the other, in words. Blind test: a music, jingle or sound effect, or the item that plays it (the fairy flute's, the silver harp's, the curse's).
// The spells by their animation (fights.js), the places by their map, the items, the party (allies.js); true or false: one of the questions in words with an answer; the mix: all of them.
// A set's score, its best ones kept: each right answer 5, more with more answers to choose from (2: x0.75, 3: as they are, 6: x1.25, 9: x1.5), all of them right x1.5;
// timed (5 to 30 seconds a question): x1.25 to x2.5 (hub/bonus.py quiz_score: the same) ---
const GL_QUIZ_TYPES = ["mix", "silhouette", "zoom", "pixels", "duel", "sound", "cast", "place", "monsters", "items", "allies", "truth"], GL_QUIZ_STEP = 5, GL_QUIZ_MOST = 100, GL_QUIZ_GAIN = 5, GL_QUIZ_PERFECT = 150;
const GL_QUIZ_BEASTS = ["silhouette", "zoom", "pixels", "duel", "monsters"], GL_QUIZ_WORDS = ["monsters", "items", "allies"], GL_QUIZ_TWO = ["duel", "truth"];
const GL_QUIZ_MIN = { sound: 15, items: 10, cast: 10, place: 10 }, GL_QUIZ_LEAST = 15, GL_QUIZ_TIMER = [5, 30];
const GL_QUIZ_CHOICES = { 2: 75, 3: 100, 6: 125, 9: 150 };
const glShuffle = (a) => { for (let i = a.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [a[i], a[j]] = [a[j], a[i]]; } return a; };
const glQuizTimed = (timer) => (timer ? 125 + 5 * (GL_QUIZ_TIMER[1] - timer) : 100);
const glQuizScore = (n, good, choices, timer) => { const p = Math.floor(GL_QUIZ_GAIN * good * GL_QUIZ_CHOICES[choices] * glQuizTimed(timer) / 100); return Math.floor((good === n ? Math.floor(p * GL_QUIZ_PERFECT / 100) : p) / 100); };
// what a monster of Dragon Warrior casts (EnSpell: its spells' kind in bits 6-7, breath or attack spells in bits 2-3), the
// hero's spell of the same name (the game's spell_names), the fire breath apart
const GL_ABILITIES = [["sleep", 0x30, 0xC0, 0x00, 2], ["stopspell", 0x30, 0xC0, 0x40, 4], ["heal", 0x30, 0xC0, 0x80, 0], ["healmore", 0x30, 0xC0, 0xC0, 8],
  ["hurt", 0x03, 0x0C, 0x00, 1], ["hurtmore", 0x03, 0x0C, 0x04, 9], ["fire", 0x03, 0x08, 0x08, -1]];
const glAbilities = (m) => GL_ABILITIES.filter(([, on, mask, v]) => (m.ai & on) && (m.ai & mask) === v);
// the shops' items of the towns explored (or all), each with its price and the towns that sell it
function glQuizShops(all = glOpenTab("shops")) {
  const M = GL.data.maps, out = new Map();
  if (GL.data.shops) for (const o of GL.data.shops) out.set(o.name, { name: o.name, price: o.price, towns: new Set((GL.data.maps4 ? o.sold : []).filter((id) => m4Group(id) && (all || glPlaceSeen(id))).map(m4Place)) });     // (DQ IV's)
  if (!M) return out;
  for (const m of M.groups.flatMap((g) => g.maps)) {
    if (!all && !(GL.seen && GL.seen.maps.includes(m.number))) continue;
    for (const n of m.npcs || []) {
      const v = n.service;
      if (!v || !["weapons", "tools", "fairy"].includes(v.kind)) continue;          // (the keys: each town its price)
      for (const x of v.items || []) {
        const o = out.get(x.name) || { name: x.name, price: x.price, towns: new Set() };
        o.towns.add(glMapName(m)); out.set(x.name, o);
      }
    }
  }
  return out;
}
const glTimes = (pct) => (pct / 100).toLocaleString(LANG);             // (x1.25: as the language writes it)
const glPick = (a, n) => glShuffle([...a]).slice(0, n);
function glShape(m) {                                       // (its first frame's shape: what is drawn, whatever its colours)
  if (m.shape != null) return "a" + m.shape;                // (DQ IV: its animation's pieces)
  if (!m._shape) {
    const f = m.frames[0], pal = m.palettes[f.pal], raw = atob(f.px);
    let k = f.w + "x" + f.h + ":";
    for (let i = 0; i < raw.length; i++) k += pal[raw.charCodeAt(i)] ? "1" : "0";
    m._shape = k;
  }
  return m._shape;
}
const glQuizTypes = () => GL_QUIZ_TYPES.filter((k) => (k === "cast" ? (GL.data.skills || []).some((s) => s.shows) : k === "allies" ? (GL.data.allies || []).length : k === "place" ? GL.data.maps4 || GL.data.maps : true));
const glQuizLeast = (k) => GL_QUIZ_MIN[k] || GL_QUIZ_LEAST, glQuizOpen = (k) => glQuizPool(k).length >= glQuizLeast(k);
// what a quiz asks about: [{x, name}], one of each name (`of`: the quiz it is of, those that are of several)
function glQuizPool(type) {
  if (type === "mix" || type === "truth") return (type === "mix" ? glQuizTypes().filter((k) => !["mix", "truth"].includes(k)) : GL_QUIZ_WORDS).flatMap((k) => { const some = glQuizPool(k); return some.length < glQuizLeast(k) ? [] : some.map((o) => ({ ...o, of: k })); });
  const names = new Set(), out = [];
  const add = (x, name) => { if (name && !names.has(name)) { names.add(name); out.push({ x, name }); } };
  if (GL_QUIZ_BEASTS.includes(type)) { if (GL.data.battle) GL.data.models.filter((m) => m.kind === "monsters" && glMet(m)).forEach((m) => add(m, glName(m))); }
  else if (type === "items") glQuizShops().forEach((o) => add(o, o.name));
  else if (type === "cast") skAll().filter((s) => s.shows && skKnown(s)).forEach((s) => add(s, s.name));
  else if (type === "allies") glQuizFacts().forEach((x, i) => add(x, String(i)));
  else if (type === "place") {
    const open = glOpenTab("maps");                         // (Libre open: every place)
    if (GL.data.maps4) for (const g of GL.data.maps4.groups) { const seen = g.maps.filter((m) => m4Named(m.id) && (open || !GL.seen || glGiven("maps") || GL.seen.maps.includes(m.id))), m = seen.find((x) => x.label && x.label.part === "out") || seen[0]; if (m) add({ id: m.id }, m4Place(m.id)); }
    else for (const m of GL.data.maps.groups.slice(1).flatMap((g) => g.maps)) if (!GL_PARTS[m.name] && !m.name.startsWith("charlock_") && (open || glMapSeen(m))) add({ m }, glPlaceName(m));      // (all but the world, one a place)
  } else if (GL.tracks && GL.tracks.key === GL.key) GL.tracks.list.filter(glHeard).forEach((x) => add(x, jbName(x, GL.key)));
  return out;
}
// what is known of the party that can be asked: [what, who or what it is about...]
function glQuizFacts() {
  const who = (GL.data.allies || []).filter(alKnown), can = skAll().filter((s) => !s.arm && skKnown(s)), worn = GL.data.wearers ? GL.data.items.filter((i) => (i.wear || []).length && glItemKnown(i)) : [];
  return [...who.flatMap((a) => alLearns(a).filter(([level]) => level > a.first && level <= alTop(a)).map(([level, s]) => ["learn", a, s, level])),
    ...(who.length > 3 ? can.filter((s) => s.by.length).map((s) => ["who", s]) : []), ...can.filter((s) => s.mp && s.mp < 255).map((s) => ["cost", s]), ...can.filter((s) => s.jobs.length).map((s) => ["teach", s]),
    ...(who.length > 3 ? worn.map((i) => ["wear", i]) : []), ...(worn.length > 20 ? who.map((a) => ["wears", a]) : []), ...alJobs().filter((j) => j.asks.length && !j.any && alJobKnown(j)).map((j) => ["job", j])];
}
// an item's music: the items that play it (their names: the battle's inventory)
function glQuizItems() {
  const B = GL.data.battle;
  if (!B || !B.musics) return { of: {}, names: [] };
  const name = (k) => B.texts.items[B.items.indexOf(k)].filter(Boolean).join(" ");
  const of = { [B.musics.flute]: ["flute"], [B.musics.harp]: ["harp"], [B.musics.cursed]: ["belt", "necklace"] };
  for (const id in of) of[id] = of[id].map(name);
  return { of, names: [...new Set(B.items.map(name))] };
}
// a question: its right answer among others (none when too few of them), `all`: every one that is right
const glQuizOne = (stage, prompt, right, others, wrong, all = [right], pics = null) => { const some = glPick([...new Set(others)].filter((x) => !all.includes(x)), wrong); return some.length < wrong ? null : { stage, prompt, options: glShuffle([right, ...some]), right: all, name: right, pics }; };
const glQuizNumber = (stage, prompt, right, others, wrong, say = (v) => v.toLocaleString(LANG)) => glQuizOne(stage, prompt, say(right), others.filter((v) => v !== right).map(say), wrong);
// the one that has the most of something among q and some others (one only): value(x), its name
function glQuizTop(q, pool, wrong, value, stage, prompt, pics) {
  const all = pool.filter((o) => o.name !== q.name && value(o.x) != null);
  for (let tries = 0; tries < 20 && value(q.x) != null && all.length >= wrong; tries++) {
    const some = glShuffle([q, ...glPick(all, wrong)]), top = Math.max(...some.map((o) => value(o.x))), best = some.filter((o) => value(o.x) === top);
    if (best.length === 1) return { stage: stage(some), prompt, options: some.map((o) => o.name), right: [best[0].name], name: best[0].name, pics };
  }
  return null;
}
const glQuizMost = (stats = ["hp", "atk", "gold", "exp", ...(GL.data.battle.scenes ? ["def", "agi"] : [])]) => glPick(stats, 1)[0];
const glNone = () => ({ kind: "none" });
// the first of some ways of asking that finds enough to ask, in any order
const glQuizFirst = (ways) => { for (const way of glShuffle(ways)) { const one = way(); if (one) return one; } return null; };
const GL_QUIZ_ASK = {
  silhouette: (q, pool, wrong) => glQuizOf(q, pool, wrong, "silhouette", "gl.quiz.who"),
  zoom: (q, pool, wrong) => glQuizOf(q, pool, wrong, "zoom", "gl.quiz.ask.zoom"),
  pixels: (q, pool, wrong) => glQuizOf(q, pool, wrong, "pixels", "gl.quiz.who"),
  duel: (q, pool) => { const k = glQuizMost(); return glQuizTop(q, pool, 1, (m) => m.stats[k], (some) => ({ kind: "duel", x: some.map((o) => o.x) }), ["gl.quiz.most." + k]); },
  sound(q, pool, wrong) {
    const items = glQuizItems(), own = items.of[q.x.id], same = pool.filter((o) => o.x.kind === q.x.kind).map((o) => o.name), stage = { kind: "sound", x: q.x };
    return (own && Math.random() < 0.5 && glQuizOne(stage, ["gl.quiz.item"], glPick(own, 1)[0], items.names, wrong, own, "item")) || glQuizOne(stage, ["gl.quiz.what"], q.name, same.length > wrong ? same : pool.map((o) => o.name), wrong);
  },
  cast: (q, pool, wrong) => { const same = pool.filter((o) => o.x.sort === q.x.sort).map((o) => o.name); return glQuizOne({ kind: "cast", x: q.x }, ["gl.quiz.ask.cast"], q.name, same.length > wrong ? same : pool.map((o) => o.name), wrong, pool.filter((o) => o.x.shows === q.x.shows).map((o) => o.name)); },
  place: (q, pool, wrong) => glQuizOne({ kind: "place", x: q.x }, ["gl.quiz.ask.place"], q.name, pool.map((o) => o.name), wrong),
  // the monsters: what one casts (the others offered do not), which one has the most of something, where one is met, what it may drop, the experience it gives
  monsters(q, pool, wrong) {
    const B = GL.data.battle, m = q.x, stage = { kind: "beast", x: m }, drops = (GL.data.items || []).filter((i) => i.drop !== undefined || GL.data.models.some((x) => x.drop === i.n));
    return glQuizFirst([
      () => { const a = glPick(glAbilities(m), 1)[0]; return a && glQuizOne(glNone(), a[4] < 0 ? ["gl.quiz.fire"] : ["gl.quiz.ability", { spell: B.texts.spell_names[a[4]] }], q.name, pool.filter((o) => !glAbilities(o.x).includes(a)).map((o) => o.name), wrong, undefined, "beast"); },
      () => { const k = glQuizMost(); return glQuizTop(q, pool, wrong, (x) => x.stats[k], glNone, ["gl.quiz.most." + k], "beast"); },
      () => { const name = (z) => gpName(z), zones = gpZones().filter((z) => !z.line && gpKnown(z)), its = [...new Set(gpMet(m.forms && !m.looks ? m.forms : [m.n]).map((x) => x[0]).filter(gpKnown).map(name))]; return its.length && glQuizOne(stage, ["gl.quiz.ask.met"], its[0], zones.map(name), wrong, its); },
      () => { const i = m.drop && glDropKnown(m) && glItemOf(m.drop); return i && i.name && glQuizOne(stage, ["gl.quiz.ask.drop"], i.name, drops.map((x) => x.name).filter(Boolean), wrong, undefined, "item"); },
      () => glQuizNumber(stage, ["gl.quiz.ask.exp"], m.stats.exp, pool.map((o) => o.x.stats.exp), wrong),
    ]);
  },
  // the shops' items: where one is sold (towns explored that do not, offered), its price, the dearest, the strongest, the one described
  items(q, pool, wrong) {
    const G = GL.data.maps ? GL.data.maps.gold : t("gl.stat.gold"), towns = [...new Set(pool.flatMap((o) => [...o.x.towns]))], i = (GL.data.items || []).find((x) => x.name === q.name), stage = { kind: "item", x: { pic: i && glItemIcon(i.icon), name: q.name } };
    const known = (GL.data.items || []).filter((x) => x.name && glItemKnown(x) && !GL.data.items.some((y) => y !== x && y.name === x.name)).map((x) => ({ x, name: x.name })), more = !known.some((o) => o.x === i) ? null : i.atk ? "atk" : i.def ? "def" : null;
    return glQuizFirst([
      () => q.x.towns.size && glQuizOne(stage, ["gl.quiz.where", { item: q.name }], glPick([...q.x.towns], 1)[0], towns, wrong, [...q.x.towns]),
      () => glQuizNumber(stage, ["gl.quiz.price", { item: q.name }], q.x.price, [...glQuizShops(true).values()].map((o) => o.price), wrong, (v) => `${v} ${G}`),
      () => glQuizTop(q, pool, wrong, (x) => x.price, glNone, ["gl.quiz.ask.dear"], "item"),
      () => more && glQuizTop({ x: i, name: i.name }, known.filter((o) => (more === "atk" ? o.x.atk : o.x.kind === i.kind)), wrong, (x) => x[more], glNone, ["gl.quiz.ask." + more], "item"),
      () => i && i.desc && i.desc.length > 24 && glItemKnown(i) && known.filter((o) => o.x.desc === i.desc).length === 1 && glQuizOne({ kind: "text", x: i.desc }, ["gl.quiz.ask.about"], i.name, known.map((o) => o.name), wrong, undefined, "item"),
    ]);
  },
  // the party: what one learns and when, who learns or wears something, what a spell costs, what a vocation asks for and teaches
  allies({ x: [what, x, s, level] }, pool, wrong) {
    const who = GL.data.allies.filter(alKnown), learns = (y) => alLearns(y).filter(([l]) => l <= alTop(y)).map(([, z]) => z), face = (a) => ({ kind: "item", x: { pic: alFace(a), name: alName(a) } }), wearsIt = (a, i) => i.wear.some((k) => alOf(GL.data.wearers[k].n) === a);
    if (what === "learn") return glQuizNumber(face(x), ["gl.quiz.ask.learn", { who: alName(x), spell: s.name }], level, alLearns(x).map(([l]) => l).concat([-7, -5, -4, -3, -2, 2, 3, 4, 5, 6, 8].map((d) => level + d)).filter((l) => l > x.first && l <= x.last), wrong);
    if (what === "cost") return glQuizNumber(glNone(), ["gl.quiz.ask.cost", { spell: x.name }], x.mp, skAll().filter((y) => y.mp && y.mp < 255).map((y) => y.mp).concat([1, 2, 3, 4, 5, 6, 8, 10, 12, 15]), wrong);
    if (what === "who") { const all = who.filter((a) => learns(a).includes(x)).map(alName); return all.length ? glQuizOne(glNone(), ["gl.quiz.ask.who", { spell: x.name }], glPick(all, 1)[0], who.filter((a) => !(x.by || []).some(([n]) => alOf(n) === a)).map(alName), wrong, all, "ally") : null; }
    if (what === "wear") { const all = who.filter((a) => wearsIt(a, x)).map(alName); return all.length ? glQuizOne({ kind: "item", x: { pic: glItemIcon(x.icon), name: x.name } }, ["gl.quiz.ask.wear", { item: x.name }], glPick(all, 1)[0], who.map(alName), wrong, all, "ally") : null; }
    const jobs = alJobs().filter(alJobKnown), named = (j) => j.asks.map((n) => alJobs().find((y) => y.n === n).name).join(" + ");
    if (what === "wears") { const all = GL.data.items.filter((i) => (i.wear || []).length && glItemKnown(i) && i.name), mine = all.filter((i) => wearsIt(x, i)).map((i) => i.name); return mine.length ? glQuizOne(face(x), ["gl.quiz.ask.wears", { who: alName(x) }], glPick(mine, 1)[0], all.map((i) => i.name), wrong, mine, "item") : null; }
    if (what === "teach") { const all = jobs.filter((j) => x.jobs.some(([n]) => n === j.n)).map((j) => j.name); return all.length ? glQuizOne(glNone(), ["gl.quiz.ask.teach", { spell: x.name }], glPick(all, 1)[0], jobs.map((j) => j.name), wrong, all) : null; }
    const first = jobs.filter((j) => !j.asks.length && !j.item).map((j) => j.name), pairs = first.flatMap((a, i) => first.slice(i + 1).map((b) => `${a} + ${b}`));
    return glQuizOne(glNone(), ["gl.quiz.ask.job", { job: x.name }], named(x), alJobs().filter((j) => j.asks.length && !j.any).map(named).concat(pairs), wrong);
  },
  // one of the questions in words, with an answer that is the right one or not
  truth(q, pool) {
    const one = GL_QUIZ_ASK[q.of](q, pool.filter((o) => o.of === q.of), 2);
    if (!one || /\.(most\..+|dear|atk|def|about)$/.test(one.prompt[0])) return null;      // (those that ask to compare what is offered)
    const right = Math.random() < 0.5, claim = one.options.find((o) => one.right.includes(o) === right), yes = t("gl.quiz.true"), no = t("gl.quiz.false");
    return { stage: { ...one.stage, claim: [t(one.prompt[0], one.prompt[1]), claim] }, prompt: ["gl.quiz.ask.truth"], options: [yes, no], right: [right ? yes : no], name: right ? yes : one.name };
  },
};
// one monster to name, those of the same shape right too
function glQuizOf(q, pool, wrong, kind, prompt) {
  const picked = [q, ...glPick(pool.filter((o) => o.name !== q.name), wrong)];
  return picked.length > wrong ? { stage: { kind, x: q.x }, prompt: [prompt], options: glShuffle(picked.map((o) => o.name)), right: picked.filter((o) => glShape(o.x) === glShape(q.x)).map((o) => o.name), name: q.name } : null;
}
function glQuizSet(type, n, choices) {
  const kinds = type === "mix" ? glQuizTypes().filter((k) => k !== "mix" && glQuizOpen(k)) : [type], qs = [], of = new Map(kinds.map((k) => [k, { all: glQuizPool(k), bag: [] }]));
  let turn = [];
  for (let tries = 0; qs.length < n && tries < 40 * n; tries++) {
    if (!turn.length) turn = glShuffle([...kinds]);
    const kind = turn.pop(), P = of.get(kind);
    if (!P.all.length) continue;
    if (!P.bag.length) P.bag = glShuffle([...P.all]);
    const one = GL_QUIZ_ASK[kind](P.bag.pop(), P.all, choices - 1);
    if (one) qs.push({ type: kind, ...one });
  }
  return qs;
}
function glQuizStop() { if (GL.quizAudio) { GL.quizAudio.pause(); GL.quizAudio = null; } }
// the sound asked, in the jukebox's player: play or pause, where it is, the volume (the jukebox's);
// never its name
function glQuizPlayer(stage, x) {
  stage.innerHTML = `<div class="jplayer glqplayer"><div class="jctl"><button type="button" class="btn btn-a icon jplay" id="jq-play"></button></div>
    <div class="jnow"><div class="jseekrow"><span class="jtime muted small" id="jq-at">0:00</span><div class="jseekbox"><input type="range" class="jseek" id="jq-seek" min="0" max="1000" value="0" aria-label="${esc(t("jb.progress"))}"></div><span class="jtime muted small" id="jq-len">0:00</span></div></div>
    <div class="jvol"><button type="button" class="btn icon ghost" id="jq-mute"></button><input type="range" id="jq-vol" min="0" max="100" aria-label="${esc(t("video.volume"))}" title="${esc(t("video.volume"))}"></div></div>`;
  const same = GL.quizAudio && GL.quizAudio.dataset.id === x.id, a = same ? GL.quizAudio : new Audio(`/sound/${GL.key}/${x.id}`);
  const play = $("jq-play"), seek = $("jq-seek"), at = $("jq-at"), len = $("jq-len"), mute = $("jq-mute"), vol = $("jq-vol");
  const show = () => {
    play.innerHTML = a.paused ? JB_ICON.play : JB_ICON.pause; play.title = t(a.paused ? "video.play" : "video.pause"); play.setAttribute("aria-label", play.title);
    mute.innerHTML = JB.muted ? JB_ICON.off : JB_ICON.on; mute.title = t(JB.muted ? "video.sound.on" : "video.sound.off");
    vol.value = Math.round((JB.muted ? 0 : JB.vol) * 100);
    a.volume = JB.muted ? 0 : Math.min(1, JB.vol);
  };
  const time = () => { at.textContent = clock(a.currentTime); len.textContent = clock(a.duration); if (a.duration && !seek.matches(":active")) seek.value = Math.round(a.currentTime / a.duration * 1000); };
  a.onplay = a.onpause = a.onended = show; a.ontimeupdate = a.onloadedmetadata = time;
  play.onclick = () => { if (a.paused) { if (JB.playing) jbPause(); a.play().catch(() => {}); } else a.pause(); };
  seek.oninput = () => { if (a.duration) a.currentTime = seek.value / 1000 * a.duration; };
  mute.onclick = () => { JB.muted = !JB.muted; jbAudio(); show(); };
  vol.oninput = () => { JB.vol = vol.value / 100; JB.muted = false; jbAudio(); show(); };
  if (!same) {
    glQuizStop();
    a.dataset.id = x.id; GL.quizAudio = a;
    if (JB.playing) jbPause();
    a.play().catch(() => {});
  }
  show(); time();
}
// (a question, the results: once wholly there, app.js hold; the time counted from then on)
const glQuizGo = (fresh) => hold($("gl-grid"), () => glQuiz(fresh));
function glQuiz(fresh) {
  const box = $("gl-grid");
  box.onwheel = box.onpointerdown = box.onpointermove = box.onpointerup = box.onpointercancel = box.ondblclick = null;
  box.style.backgroundImage = "";
  const Q = GL.quiz && GL.quiz.key === GL.key ? GL.quiz : null;
  if (Q && !Q.over) glQuizAsk(box, Q); else glQuizHome(box, Q);
  if (fresh) box.scrollTop = 0;
}
// The quizzes' page: their list, the one chosen (what it asks about, its options), then its best scores and how a set is scored
const GL_QUIZ_ICONS = { mix: "M4 4h7v7H4zM13 4h7v7h-7zM4 13h7v7H4zM16.500 13v7M13 16.500h7", silhouette: GL_EYE_ICON, zoom: "M11 4a7 7 0 1 0 0 14a7 7 0 0 0 0-14zM16.200 16.200L21 21M11 8v6M8 11h6", pixels: "M4 4h16v16H4zM4 12h16M12 4v16M4 8h8M16 12v8",
  duel: "M4 4l9 9M4 9V4h5M20 4l-9 9M20 9V4h-5M7 14l3 3M17 14l-3 3M5 19l3-3M19 19l-3-3", sound: "M4 9h4l5-4v14l-5-4H4zM16.500 8.500a5 5 0 0 1 0 7M19 6a8.500 8.500 0 0 1 0 12", cast: "M5 19L16 8M14 4l1 2 2 1-2 1-1 2-1-2-2-1 2-1zM20 11l.6 1.400 1.400.6-1.400.6-.6 1.400-.6-1.400-1.400-.6 1.400-.6z",
  place: "M12 21s7-6.500 7-12a7 7 0 1 0-14 0c0 5.500 7 12 7 12zM12 6.500a2.500 2.500 0 1 0 0 5a2.500 2.500 0 0 0 0-5z", monsters: "M8 3h11v18H8a3 3 0 0 1-3-3V6a3 3 0 0 1 3-3zM5 18a3 3 0 0 1 3-3h11M10 7.500h5", items: GL_SHOPS.family,
  allies: "M9 5a3.500 3.500 0 1 0 0 7a3.500 3.500 0 0 0 0-7zM3 20a6 6 0 0 1 12 0M16 5.500a3.500 3.500 0 0 1 0 6.500M18 14.500a6 6 0 0 1 3 5.500", truth: "M3 12l4 4L14 8M15 15l6 6M21 15l-6 6" };
// a monster's first picture at the game's own pixels, or its shape alone in the text's colour
function glQuizBeast(m, shape) {
  const cv = document.createElement("canvas"), g = cv.getContext("2d");
  glDraw(cv, glSprite(m), 0);
  if (shape) { g.globalCompositeOperation = "source-in"; g.fillStyle = getComputedStyle($("gl-grid")).color; g.fillRect(0, 0, cv.width, cv.height); }
  return cv;
}
// a detail of it: a square of `side` pixels where it is the most drawn, among some drawn at random (x, y)
function glQuizDetail(cv, side = 22) {
  const W = cv.width, H = cv.height, px = cv.getContext("2d").getImageData(0, 0, W, H).data, s = Math.min(side, W, H);
  let best = null;
  for (let i = 0; i < 24; i++) {
    const x = Math.floor(Math.random() * (W - s + 1)), y = Math.floor(Math.random() * (H - s + 1)), seen = new Set();
    let full = 0;
    for (let b = y; b < y + s; b++) for (let a = x; a < x + s; a++) { const o = 4 * (b * W + a); if (px[o + 3] > 200) { full++; seen.add(px[o] >> 4 << 8 | px[o + 1] >> 4 << 4 | px[o + 2] >> 4); } }
    const worth = full / (s * s) + Math.min(seen.size, 12) / 24;      // (full of it, several colours)
    if (!best || worth > best.worth) best = { x, y, s, worth };
  }
  return best;
}
// a picture made of blocks of `size` pixels of it, on a canvas `k` times as big
function glQuizBlocks(to, cv, size) {
  const w = Math.max(1, Math.round(cv.width / size)), h = Math.max(1, Math.round(cv.height / size)), small = document.createElement("canvas"), g = to.getContext("2d");
  small.width = w; small.height = h;
  const c = small.getContext("2d");
  c.imageSmoothingQuality = "high"; c.drawImage(cv, 0, 0, w, h);
  g.imageSmoothingEnabled = false; g.clearRect(0, 0, to.width, to.height); g.drawImage(small, 0, 0, to.width, to.height);
}
// a quiz's picture: some of what it asks about, among what was discovered
async function glQuizArt(art, type) {
  if (type === "sound") { art.innerHTML = `<span class="glqbars">${[3, 5, 8, 4, 9, 6, 11, 7, 12, 5, 9, 4, 10, 6, 8, 12, 5, 7, 3].map((v) => `<i style="height:${v * 7}px"></i>`).join("")}</span>`; return; }
  if (type === "mix") { art.innerHTML = ["silhouette", "sound", "cast", "place", "items", "allies"].filter((k) => glQuizTypes().includes(k)).map((k) => glIcon(GL_QUIZ_ICONS[k], 52)).join(""); return; }
  if (type === "place" || type === "cast" || type === "truth") { art.innerHTML = glIcon(GL_QUIZ_ICONS[type], 96); return; }
  const icons = !GL.data.icons ? [] : type === "allies" ? glPick(GL.data.allies.filter(alKnown), 5).map(alFace) : type === "items" ? glPick(glQuizPool(type), 5).map((o) => ((GL.data.items || []).find((i) => i.name === o.name) || {}).icon).filter((x) => x != null).map((i) => glItemIcon(i)) : [];
  if (type === "items" || type === "allies") { art.innerHTML = icons.join("") || (type === "allies" ? [GL_QUIZ_ICONS.allies] : ["arms", "armour", "tools"].map((k) => GL_SHOPS[k])).map((d) => glIcon(d, 64)).join(""); return; }
  const some = glPick(glQuizPool(type), type === "duel" ? 2 : 3).map((o) => o.x);
  if (some.length < 2) { art.innerHTML = glItemQ().repeat(3); return; }
  await glAtlases({ models: some });
  if (!art.isConnected) return;
  art.replaceChildren(...some.map((m) => {
    const cv = glQuizBeast(m, type === "silhouette"), d = type === "zoom" && glQuizDetail(cv), k = glSnap(Math.min(5, 112 / (d ? d.s : cv.height))), to = document.createElement("canvas"), g = to.getContext("2d");
    to.width = d ? d.s : cv.width; to.height = d ? d.s : cv.height;
    if (type === "pixels") glQuizBlocks(to, cv, 7); else g.drawImage(cv, d ? -d.x : 0, d ? -d.y : 0);
    Object.assign(to.style, { width: to.width * k + "px", height: to.height * k + "px" });
    return to;
  }));
}
function glQuizHome(box, last) {
  const S = GL.quizAt && GL.quizAt.key === GL.key ? GL.quizAt : (GL.quizAt = { key: GL.key, type: GL_QUIZ_TYPES[0] }), types = glQuizTypes(), pools = new Map(types.map((k) => [k, glQuizPool(k).length]));
  let o = {};
  try { o = JSON.parse(store("hub.gallery.quiz") || "{}") || {}; } catch (e) { o = {}; }
  const most = (type) => Math.min(GL_QUIZ_MOST, Math.floor(pools.get(type) / GL_QUIZ_STEP) * GL_QUIZ_STEP), two = (type) => GL_QUIZ_TWO.includes(type);
  const pick = (type) => {
    const c = o[type] && typeof o[type] === "object" ? o[type] : {}, timer = Math.round(+c.timer || 0);
    return { n: Math.max(GL_QUIZ_STEP, Math.min(most(type), Math.round((+c.n || GL_QUIZ_STEP) / GL_QUIZ_STEP) * GL_QUIZ_STEP)),
             choices: two(type) ? 2 : GL_QUIZ_CHOICES[c.choices] && +c.choices > 2 ? +c.choices : 3, timer: timer >= GL_QUIZ_TIMER[0] && timer <= GL_QUIZ_TIMER[1] ? timer : 0,
             seconds: Math.max(GL_QUIZ_TIMER[0], Math.min(GL_QUIZ_TIMER[1], Math.round(+c.seconds || +c.timer || 15))) };
  };
  const scores = (type) => ((GL.bonus && GL.bonus.quiz_scores) || {})[type] || [], name = (type) => esc(t("gl.quiz." + type));
  const under = (type) => esc(scores(type).length ? t("gl.quiz.best.one", { n: scores(type)[0][0] }) : t("gl.quiz.best.never"));
  const result = last && last.over ? `<section class="panel glqresult"><b>${esc(t("gl.quiz.result", { good: last.good, n: last.qs.length, points: last.gained }))}</b>${
    last.good === last.qs.length ? `<span>${esc(t("gl.quiz.perfect", { times: glTimes(GL_QUIZ_PERFECT) }))}</span>` : ""}</section>` : "";
  box.style.setProperty("--icons", GL.data.icons ? `url("${GL.data.icons}")` : "none");
  box.innerHTML = `<div class="glq"><div class="glqts" role="radiogroup" aria-label="${esc(t("gl.quiz"))}">${types.map((type) => `<button type="button" role="radio" class="panel glqt" data-type="${type}"><span class="gsicon" aria-hidden="true">${glIcon(GL_QUIZ_ICONS[type], 20)}</span><span><b>${name(type)}</b><span class="muted small">${under(type)}</span></span></button>`).join("")}</div>
    <div class="glqmain">${result}<section class="panel glqcard"></section></div>
    <div class="glqside"><section class="panel glqbest"></section><section class="panel glqrules"><h3 aria-level="2">${esc(t("gl.quiz.rules.t"))}</h3><p>${esc(t("gl.quiz.rules", { gain: GL_QUIZ_GAIN, two: glTimes(GL_QUIZ_CHOICES[2]), six: glTimes(GL_QUIZ_CHOICES[6]), nine: glTimes(GL_QUIZ_CHOICES[9]), times: glTimes(GL_QUIZ_PERFECT) }))}</p>
      <p>${esc(t("gl.quiz.rules.timer", { slow: glTimes(glQuizTimed(GL_QUIZ_TIMER[1])), fast: glTimes(glQuizTimed(GL_QUIZ_TIMER[0])), min: GL_QUIZ_TIMER[0], max: GL_QUIZ_TIMER[1] }))}</p></section></div></div>`;
  const card = box.querySelector(".glqcard"), best = box.querySelector(".glqbest"), keep = (c, held) => { o[S.type] = { ...pick(S.type), ...c }; store("hub.gallery.quiz", JSON.stringify(o)); set(held); };
  // its options (drawn again as one changes: what held the keyboard keeps it), what a set would score at most, its start
  const set = (held) => {
    const type = S.type, at = card.querySelector(".glqset"), { n, choices, timer, seconds } = pick(type);
    at.innerHTML = `<span>${esc(t("gl.quiz.questions"))}</span><div class="glqn"><button type="button" class="btn icon small" data-n="-${GL_QUIZ_STEP}" aria-label="−${GL_QUIZ_STEP}"${n <= GL_QUIZ_STEP ? " disabled" : ""}>−</button><b>${n}</b><button type="button" class="btn icon small" data-n="${GL_QUIZ_STEP}" aria-label="+${GL_QUIZ_STEP}"${n >= most(type) ? " disabled" : ""}>+</button></div>
      ${two(type) ? "" : `<span>${esc(t("gl.quiz.choices"))}</span><div class="opts" role="radiogroup" aria-label="${esc(t("gl.quiz.choices"))}">${Object.keys(GL_QUIZ_CHOICES).filter((k) => k > 2).map((k) => `<button type="button" role="radio" class="opt" aria-checked="${+k === choices}" data-c="${k}">${k}</button>`).join("")}</div>`}
      <span>${esc(t("gl.quiz.timer"))}</span><div class="glqsec"><button type="button" role="switch" class="switch" aria-checked="${!!timer}" aria-label="${esc(t("gl.quiz.timer"))}" data-timer><span></span></button>${
        timer ? `<input type="range" min="${GL_QUIZ_TIMER[0]}" max="${GL_QUIZ_TIMER[1]}" step="1" value="${seconds}" data-sec aria-label="${esc(t("gl.quiz.timer"))}"><b>${esc(t("gl.quiz.seconds", { n: seconds }))}</b>` : ""}</div>
      <div class="glqgo"><span class="muted">${esc(t("gl.quiz.top", { points: glQuizScore(n, n, choices, timer) }))}</span><button type="button" class="btn btn-a" data-go>${esc(t("gl.quiz.start"))}</button></div>`;
    at.querySelectorAll("[data-c]").forEach((b) => (b.onclick = () => keep({ choices: +b.dataset.c }, `[data-c="${b.dataset.c}"]`)));
    at.querySelectorAll("[data-n]").forEach((b) => (b.onclick = () => keep({ n: pick(type).n + +b.dataset.n }, `[data-n="${b.dataset.n}"]`)));
    at.querySelector("[data-timer]").onclick = () => { const c = pick(type); keep({ timer: c.timer ? 0 : c.seconds }, "[data-timer]"); };
    const sec = at.querySelector("[data-sec]");
    if (sec) { sec.oninput = () => { sec.nextElementSibling.textContent = t("gl.quiz.seconds", { n: +sec.value }); }; sec.onchange = () => keep({ seconds: +sec.value, timer: +sec.value }, "[data-sec]"); }
    if (at.querySelector(".opts")) arrowList(at.querySelector(".opts"), ".opt", (b) => b.click(), true);
    at.querySelector("[data-go]").onclick = () => {
      const qs = glQuizSet(type, n, choices);
      if (qs.length < n) { keep({ n: Math.max(GL_QUIZ_STEP, Math.floor(qs.length / GL_QUIZ_STEP) * GL_QUIZ_STEP) }, "[data-go]"); if (qs.length < GL_QUIZ_STEP) return; return at.querySelector("[data-go]").click(); }      // (too few of them can be asked with so many answers)
      GL.quiz = { key: GL.key, type, choices, timer: timer || null, n, qs, i: 0, good: 0, picked: null, over: false, gained: 0 };
      glQuizGo(true);
    };
    const now = held && at.querySelector(held);
    if (now) (now.disabled ? at.querySelector("[data-n]:not(:disabled)") : now).focus();
  };
  const show = (type) => {
    S.type = type;
    box.querySelectorAll(".glqt").forEach((b) => b.setAttribute("aria-checked", b.dataset.type === type));
    const min = glQuizLeast(type), have = pools.get(type), none = GL_QUIZ_BEASTS.includes(type) ? "monsters" : ["sound", "items"].includes(type) ? type : "any";
    card.innerHTML = `<div class="glqart" aria-hidden="true"></div><h3 aria-level="2">${name(type)}</h3><p class="muted">${esc(t("gl.quiz." + type + ".desc"))}</p>${have < min ? `<p>${esc(t("gl.quiz.none." + none, { n: min, have }))}</p>` : `<div class="glqset"></div>`}`;
    waitFor(glQuizArt(card.firstElementChild, type));
    if (card.querySelector(".glqset")) set();
    best.innerHTML = glQuizBest(scores(type), last && last.over && last.type === type ? last.at : null);
  };
  show(S.type);
  box.querySelectorAll(".glqt").forEach((b) => (b.onclick = () => smoothly(() => show(b.dataset.type))));
  arrowList(box.querySelector(".glqts"), ".glqt", (b) => b.click());
}
// (a quiz's ten best scores, the one just made marked)
function glQuizBest(best, mine) {
  const when = (at) => new Date(at * 1000).toLocaleDateString(LANG);
  return `<h3 aria-level="2">${esc(t("gl.quiz.best"))}</h3>${best.length ? `<ol>${best.map(([score, at, good, n], i) =>
    `<li${at === mine ? ` class="mine"` : ""}><span class="muted">${i + 1}</span><b>${score}</b><span class="muted small">${good}/${n} · ${esc(when(at))}</span></li>`).join("")}</ol>` : `<p class="muted">${esc(t("gl.quiz.best.none"))}</p>`}`;
}
// the pictures beside the answers (q.pics): the monsters at one scale, the items' and the party's icons
async function glQuizPics(box, q) {
  const at = [...box.querySelectorAll(".glqopt")], of = q.options.map((o) => (q.pics === "beast" ? GL.data.models.find((m) => m.kind === "monsters" && glName(m) === o) : q.pics === "ally" ? GL.data.allies.find((a) => alName(a) === o) : (GL.data.items || []).find((i) => i.name === o)));
  if (q.pics === "beast") await glAtlases({ models: of });
  else if (!GL.data.icons) return;
  if (!at[0].isConnected) return;
  const cvs = q.pics === "beast" ? of.map((m) => glQuizBeast(m)) : [], most = at.length > 3 ? 64 : 112, k = glSnap(Math.min(3, most / Math.max(...cvs.map((c) => Math.max(c.height, c.width * 0.8)))));
  at.forEach((b, i) => {
    const pic = document.createElement("span");
    pic.className = "glqpic";
    if (cvs[i]) { Object.assign(cvs[i].style, { width: cvs[i].width * k + "px", height: cvs[i].height * k + "px" }); pic.append(cvs[i]); }
    else if (of[i] && of[i].icon != null) pic.innerHTML = q.pics === "ally" ? alFace(of[i]) : glItemIcon(of[i].icon);
    b.querySelector(".glqk").after(pic);
  });
}
// what is shown over a question (the answer known: its monsters whole, in their colours)
async function glQuizStage(el, q, Q) {
  const { kind, x, claim } = q.stage, told = () => Q.picked !== null && Q.qs[Q.i] === q;
  el.className = "glqstage " + kind;
  if (claim) el.insertAdjacentHTML("afterend", `<p class="glqclaim"><span>${esc(claim[0])}</span><b>${esc(claim[1])}</b></p>`);
  if (kind === "none") { el.remove(); return; }
  if (kind === "text") { el.innerHTML = `<p>${esc(x)}</p>`; return; }
  if (kind === "item") { if (!x.pic || !GL.data.icons) el.remove(); else el.innerHTML = `${x.pic}<b>${esc(x.name)}</b>`; return; }
  if (kind === "sound") return glQuizPlayer(el, x);
  if (kind === "place") return GL.data.maps4 ? m4Live(el, x.id, 0, glQuizSpot, 1.4) : glShopScene(el, { m: x.m, who: glQuizSpotOf(x.m), k: 3 }, 0);
  if (kind === "cast") {
    const foe = skFoe(), map = alScene(), place = el.appendChild(Object.assign(document.createElement("div"), { className: "gimonbox ftclick", title: t("gl.sk.play") })), view = ftView(x.view);
    await glFight(place, [[foe, 0, 0]], map, [foe]);
    const play = async () => { const v = await view; if (v && v.acts && place.fight && place.isConnected && !place.ftend) await ftPlay(place, v, v.acts[0]); };
    place.onclick = play;
    return play();
  }
  // the monsters
  const all = [].concat(x);
  await glAtlases({ models: all });
  if (!el.isConnected || Q.qs[Q.i] !== q) return;
  const from = all.map((m) => glQuizBeast(m)), wide = el.clientWidth - 80, high = el.clientHeight - (["beast", "duel"].includes(kind) ? 72 : 36), d = kind === "zoom" && (q.detail = q.detail || glQuizDetail(from[0]));
  const k = glSnap(Math.min(6, high / Math.max(...from.map((c) => c.height)), wide / all.length / Math.max(...from.map((c) => c.width))));
  el.replaceChildren(...from.map((cv, i) => {
    const part = d && !told(), to = document.createElement("canvas"), z = part ? glSnap(high / d.s) : k, box = document.createElement("figure"), g = to.getContext("2d");
    to.width = part ? d.s : cv.width; to.height = part ? d.s : cv.height;
    Object.assign(to.style, { width: to.width * z + "px", height: to.height * z + "px" });
    const pixels = kind === "pixels" && !told(), sizes = [26, 20, 15, 11, 8, 6, 4, 3, 2, 1];
    if (pixels) glQuizBlocks(to, cv, sizes[0]); else g.drawImage(kind === "silhouette" && !told() ? glQuizBeast(all[i], true) : cv, part ? -d.x : 0, part ? -d.y : 0);
    box.append(to);
    if (kind === "beast" || kind === "duel") box.insertAdjacentHTML("beforeend", `<figcaption>${esc(glName(all[i]))}</figcaption>`);
    if (pixels) {                                            // (its blocks smaller and smaller, as sharp as it is at the end of the time given, or of twelve seconds)
      let t0 = performance.now();
      const whole = (Q.timer || 12) * 1000, tick = () => {
        if (!to.isConnected || told()) return;
        if (to.closest(".holding")) t0 = performance.now();
        const n = Math.min(sizes.length - 1, Math.floor((performance.now() - t0) / whole * sizes.length));
        if (to.dataset.n !== String(n)) { to.dataset.n = n; glQuizBlocks(to, cv, sizes[n]); }
        if (n < sizes.length - 1) requestAnimationFrame(tick);
      };
      requestAnimationFrame(tick);
    }
    return box;
  }));
  if (kind === "duel") el.querySelectorAll("figure").forEach((f, i) => { f.onclick = () => { const at = q.options.indexOf(glName(all[i])); if (at >= 0) glQuizAnswer(at); }; });
}
// where a place is looked at from: someone in the middle of those who live there, or its way out
function glQuizSpot(S) {
  const by = S.stage.people || [], ch = by.findIndex((p) => p && p.length), all = ch < 0 ? [] : by[ch], mid = (k) => all.reduce((n, p) => n + p[k], 0) / all.length, far = (p) => Math.hypot(p.x - mid("x"), p.z - mid("z"));
  const [x, y, z] = all.length ? ((p) => [p.x, p.y, p.z])(all.reduce((a, b) => (far(b) < far(a) ? b : a))) : ((S.stage.exits[0] || {}).p || [[0, 0, 0]])[0];
  return [Math.max(0, ch), { x, y, z, all: true }];
}
const glQuizSpotOf = (m) => { const all = m.npcs || [], x = m.w / 2, y = m.h / 2; return all.length ? all.reduce((a, b) => (Math.hypot(b.x - x, b.y - y) < Math.hypot(a.x - x, a.y - y) ? b : a)) : { x: Math.floor(x), y: Math.floor(y) }; };
function glQuizAsk(box, Q) {
  const q = Q.qs[Q.i], n = Q.qs.length;
  if (GL.data.icons) box.style.setProperty("--icons", `url("${GL.data.icons}")`);
  box.innerHTML = `<div class="glquiz"><div class="glqhead"><span class="strong">${esc(t("gl.quiz.question", { i: Q.i + 1, n }))}</span>${
      Q.timer ? `<span class="glqclock"><span class="glqbar"><span></span></span><b></b></span>` : ""}<span class="muted glqgood">${esc(t("gl.quiz.score", { good: Q.good }))}</span></div>
    <div class="glqstage"></div>
    <h3 class="glqprompt" aria-level="2">${esc(t(q.prompt[0], q.prompt[1]))}</h3>
    <div class="glqopts n${q.options.length}">${q.options.map((o, i) => `<button type="button" class="btn glqopt" data-i="${i}"><span class="glqk">${i + 1}</span><span>${esc(o)}</span></button>`).join("")}</div>
    <p class="glqfeed" role="status"></p><div class="acts"><button type="button" class="btn btn-a glqnext" hidden>${esc(t(Q.i + 1 < n ? "gl.quiz.next" : "gl.quiz.results"))}</button></div></div>`;
  waitFor(Promise.all([glQuizStage(box.querySelector(".glqstage"), q, Q), q.pics && glQuizPics(box, q)]));
  box.querySelectorAll(".glqopt").forEach((b) => (b.onclick = () => glQuizAnswer(+b.dataset.i)));
  box.querySelector(".glqnext").onclick = glQuizNext;
  arrowList(box.querySelector(".glqopts"), ".glqopt", null, true);
  if (Q.picked !== null) return glQuizTold(box, Q);
  // the time left (a bar and its seconds); none left: the question missed
  const clock = box.querySelector(".glqclock");
  if (!clock) return;
  const bar = clock.querySelector(".glqbar span"), left = clock.querySelector("b"), me = Q.i;
  const tick = () => {
    if (GL.quiz !== Q || Q.i !== me || Q.picked !== null || !clock.isConnected) return;
    if (box.classList.contains("holding")) { requestAnimationFrame(tick); return; }
    if (Q.untilOf !== me) { Q.until = performance.now() + Q.timer * 1000; Q.untilOf = me; }
    const ms = Math.max(0, Q.until - performance.now());
    bar.style.width = (ms / (Q.timer * 1000) * 100).toFixed(2) + "%"; left.textContent = t("gl.quiz.seconds", { n: Math.ceil(ms / 1000) });
    clock.classList.toggle("low", ms < 3000);
    if (!ms) { glQuizAnswer(-1); return; }
    requestAnimationFrame(tick);
  };
  tick();
}
// the question answered: which answers are right, the one picked, its monster whole
function glQuizTold(box, Q) {
  const q = Q.qs[Q.i], stage = box.querySelector(".glqstage"), next = box.querySelector(".glqnext"), late = Q.picked === -1, good = q.right.includes(q.options[Q.picked]);
  box.querySelectorAll(".glqopt").forEach((b, i) => { b.disabled = true; b.classList.toggle("right", q.right.includes(q.options[i])); b.classList.toggle("wrong", i === Q.picked && !good); });
  box.querySelector(".glqfeed").textContent = good ? t("gl.quiz.right") : t(late ? "gl.quiz.late" : "gl.quiz.wrong", { answer: q.stage.claim ? q.right[0] + (q.name === q.right[0] ? "" : ` (${q.name})`) : q.name });
  box.querySelector(".glqgood").textContent = t("gl.quiz.score", { good: Q.good });
  if (box.querySelector(".glqclock")) box.querySelector(".glqclock").classList.add("done");
  if (stage && ["silhouette", "zoom", "pixels"].includes(q.stage.kind)) waitFor(glQuizStage(stage, q, Q));
  next.hidden = false; next.focus({ preventScroll: true });
}
function glQuizAnswer(i) {
  const Q = GL.quiz;
  if (!Q || Q.over || Q.picked !== null || $("gl-grid").classList.contains("holding")) return;      // (nor before it is shown)
  const q = Q.qs[Q.i];
  Q.picked = i;
  if (i >= 0 && q.right.includes(q.options[i])) Q.good++;
  glQuizTold($("gl-grid"), Q);
}
async function glQuizNext() {
  const Q = GL.quiz;
  if (!Q || Q.picked === null) return;
  glQuizStop();
  if (Q.i + 1 < Q.qs.length) { Q.i++; Q.picked = null; glQuizGo(); return; }
  const [platform, game] = Q.key.split("/");
  try {
    const r = await api("quiz_end", { platform, game, lang: LANG, questions: Q.n || Q.qs.length, good: Q.good, choices: Q.choices, timer: Q.timer, module: Q.type });
    Q.gained = r.gained; GL.bonus = r;
    const mine = ((r.quiz_scores || {})[Q.type] || []).find((x) => x[0] === r.gained && x[2] === Q.good);     // (its place among the best)
    Q.at = mine ? mine[1] : null;
  }
  catch (e) { toast(e.message, true); }
  Q.over = true;
  glQuizGo(true);
}
// the keys: 1 to 9 answer (the quiz's tab shown, nothing typed, no window over it)
window.addEventListener("keydown", (ev) => {
  if (GL.kind !== "quiz" || !GL.quiz || GL.quiz.over || APP.views[APP.current] !== APP.views.gallery || document.querySelector(".modal")) return;
  const i = +ev.key - 1, q = GL.quiz.qs[GL.quiz.i];
  if (/^[1-9]$/.test(ev.key) && GL.quiz.picked === null && i < q.options.length) { ev.preventDefault(); glQuizAnswer(i); }
}, true);
