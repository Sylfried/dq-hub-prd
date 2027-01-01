// The quizzes.
"use strict";

// --- the quizzes: a set of 5, 10, 15... questions, on what was discovered alone (asked or offered). A question: {type, stage: {kind: what is shown over it, x, say: told with its answer}, prompt: its
// text, options, right: the options that are (a monster of the same shape, its palette another, right too), name: the answer in words, look: what it draws at random (glQuizLook)}. The monsters
// (glQuizBeasts) move as at rest on a scenery of their battles: their shape in black, a detail of them, their picture in big pixels that get smaller, or some side by side to compare, their names over
// them in the game's windows. Blind test: a music, jingle or sound effect, or the item that plays it (the fairy flute's, the silver harp's, the curse's). The spells by their animation (fights.js), the
// places by their map, the items, the party (allies.js); true or false: one of the questions in words with an answer; the mix: all of them.
// Its level, 1 to 3, changes how it is asked: half a shape, one shown a few seconds, a smaller detail, an extract of a music, how often a sound or an animation may be played again, how near the wrong
// answers are to the right one. Nothing plays before all of it is shown (q.start), then what the next one needs is read ahead.
// A set's score, its best ones kept: each right answer 5, more with more answers to choose from (2: x0.75, 3: as they are, 6: x1.25, 9: x1.5), by its level (x1, x1.5, x2), all of them right x1.5;
// timed (5 to 30 seconds a question): x1.25 to x2.5 (hub/bonus.py quiz_score: the same) ---
const GL_QUIZ_TYPES = ["mix", "silhouette", "zoom", "pixels", "duel", "sound", "cast", "place", "monsters", "items", "allies", "truth"], GL_QUIZ_STEP = 5, GL_QUIZ_MOST = 100, GL_QUIZ_GAIN = 5, GL_QUIZ_PERFECT = 150;
const GL_QUIZ_BEASTS = ["silhouette", "zoom", "pixels", "duel", "monsters"], GL_QUIZ_WORDS = ["monsters", "items", "allies"], GL_QUIZ_TWO = ["duel", "truth"];
const GL_QUIZ_MIN = { sound: 15, items: 10, cast: 10, place: 10 }, GL_QUIZ_LEAST = 15, GL_QUIZ_TIMER = [5, 30];
const GL_QUIZ_CHOICES = { 2: 75, 3: 100, 6: 125, 9: 150 }, GL_QUIZ_LEVELS = { 1: 100, 2: 150, 3: 200 };
// what a level changes, by level: the side of a detail (a share of the monster's), the blocks of a picture, one after another, and in how long (no timer), a shape's time, an extract's (seconds), how
// many times a sound or an animation plays, how near a place is seen (Dragon Warrior: a pixel's size)
const GL_QUIZ_PART = [0, 0.55, 0.36, 0.2], GL_QUIZ_BLOCKS = [[], [15, 11, 8, 6, 4, 3, 2, 1], [26, 20, 15, 11, 8, 6, 4, 3, 2, 1], [26, 22, 18, 15, 12, 10, 8]], GL_QUIZ_SHARP = [0, 8, 14, 14], GL_QUIZ_BRIEF = 5;
const GL_QUIZ_EXTRACT = [0, 0, 10, 4], GL_QUIZ_PLAYS = { sound: [0, Infinity, Infinity, 1], cast: [0, Infinity, 2, 1] }, GL_QUIZ_SPOT = [0, 1, 1.4, 2.8], GL_QUIZ_SPOT_NES = [0, 2, 3, 5];
const GL_QUIZ_SEEN = ["silhouette", "zoom", "pixels", "beast", "versus"], glQuizVary = (type) => (["silhouette", "zoom", "pixels", "sound", "cast", "place"].includes(type) ? type : "facts");
const glShuffle = (a) => { for (let i = a.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [a[i], a[j]] = [a[j], a[i]]; } return a; };
const glQuizTimed = (timer) => (timer ? 125 + 5 * (GL_QUIZ_TIMER[1] - timer) : 100);
const glQuizScore = (n, good, choices, timer, level) => { const p = Math.floor(GL_QUIZ_GAIN * good * GL_QUIZ_CHOICES[choices] * glQuizTimed(timer) * GL_QUIZ_LEVELS[level] / 10000); return Math.floor((good === n ? Math.floor(p * GL_QUIZ_PERFECT / 100) : p) / 100); };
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
  const who = (GL.data.allies || []).filter(alKnown), can = skAll().filter((s) => s.by && skKnown(s)), worn = GL.data.wearers ? GL.data.items.filter((i) => (i.wear || []).length && glItemKnown(i)) : [];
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
// a question: its right answer among others (none when too few of them), `all`: every one that is right; its stage, or what makes it of the options
function glQuizOne(stage, prompt, right, others, wrong, all = [right]) {
  const some = glPick([...new Set(others)].filter((x) => !all.includes(x)), wrong), options = glShuffle([right, ...some]);
  return some.length < wrong ? null : { stage: typeof stage === "function" ? stage(options) : stage, prompt, options, right: all, name: right };
}
// what may be offered beside the right answer, by how far each is from it: any (2), the farthest half (1), the nearest ones (3)
function glQuizFar(all, far, wrong, level) {
  const by = level === 2 ? all : all.toSorted((a, b) => far(a) - far(b)), few = Math.ceil(wrong * 1.5) + 1;
  return level === 2 ? all : level === 3 ? by.slice(0, few) : by.slice(-Math.max(few, Math.ceil(all.length / 2)));
}
const glQuizNumber = (stage, prompt, right, others, wrong, level, say = (v) => v.toLocaleString(LANG)) => glQuizOne(stage, prompt, say(right), glQuizFar([...new Set(others)].filter((v) => v !== right), (v) => Math.abs(v - right), wrong, level).map(say), wrong);
// the one that has the most of something among q and some others (one only): value(x), said once answered (say); shown side by side (stage(their x, what each is said to have))
function glQuizTop(q, pool, wrong, level, value, stage, prompt, say = (v) => v.toLocaleString(LANG)) {
  const its = value(q.x), all = its == null ? [] : glQuizFar(pool.filter((o) => o.name !== q.name && value(o.x) != null), (o) => Math.abs(value(o.x) - its), wrong, level);
  for (let tries = 0; tries < 20 && all.length >= wrong; tries++) {
    const some = glShuffle([q, ...glPick(all, wrong)]), top = Math.max(...some.map((o) => value(o.x))), best = some.filter((o) => value(o.x) === top);
    if (best.length === 1) return { stage: stage(some.map((o) => o.x), some.map((o) => say(value(o.x)))), prompt, options: some.map((o) => o.name), right: [best[0].name], name: best[0].name };
  }
  return null;
}
const glQuizMost = (stats = ["hp", "atk", "gold", "exp", ...(GL.data.battle.scenes ? ["def", "agi"] : [])]) => glPick(stats, 1)[0];
const glQuizVersus = (x, say) => ({ kind: "versus", x, say }), glQuizThings = (x, say) => ({ kind: "things", x: x.map((o) => ({ name: o.name, icon: o.icon })), say });      // (monsters, or things by their icon and their name)
const glQuizMember = (a) => ({ name: alName(a), icon: a.icon }), glQuizBeastOf = (name) => GL.data.models.find((m) => m.kind === "monsters" && glName(m) === name);
// the first of some ways of asking that finds enough to ask, in any order
const glQuizFirst = (ways) => { for (const way of glShuffle(ways)) { const one = way(); if (one) return one; } return null; };
const GL_QUIZ_ASK = {
  silhouette: (q, pool, wrong, level) => glQuizOf(q, pool, wrong, level, "silhouette", "gl.quiz.who"),
  zoom: (q, pool, wrong, level) => glQuizOf(q, pool, wrong, level, "zoom", "gl.quiz.ask.zoom"),
  pixels: (q, pool, wrong, level) => glQuizOf(q, pool, wrong, level, "pixels", "gl.quiz.who"),
  duel: (q, pool, wrong, level) => { const k = glQuizMost(); return glQuizTop(q, pool, 1, level, (m) => m.stats[k], glQuizVersus, ["gl.quiz.most." + k]); },
  sound(q, pool, wrong) {
    const items = glQuizItems(), own = items.of[q.x.id], same = pool.filter((o) => o.x.kind === q.x.kind).map((o) => o.name), stage = { kind: "sound", x: q.x };
    return (own && Math.random() < 0.5 && glQuizOne(stage, ["gl.quiz.item"], glPick(own, 1)[0], items.names, wrong, own)) || glQuizOne(stage, ["gl.quiz.what"], q.name, same.length > wrong ? same : pool.map((o) => o.name), wrong);
  },
  cast: (q, pool, wrong) => { const same = pool.filter((o) => o.x.sort === q.x.sort).map((o) => o.name); return glQuizOne({ kind: "cast", x: q.x }, ["gl.quiz.ask.cast"], q.name, same.length > wrong ? same : pool.map((o) => o.name), wrong, pool.filter((o) => o.x.shows === q.x.shows).map((o) => o.name)); },
  place: (q, pool, wrong) => glQuizOne({ kind: "place", x: q.x }, ["gl.quiz.ask.place"], q.name, pool.map((o) => o.name), wrong),
  // the monsters: what one casts (the others offered do not), which one has the most of something, where one is met, what it may drop, the experience it gives
  monsters(q, pool, wrong, level) {
    const B = GL.data.battle, m = q.x, stage = { kind: "beast", x: m }, drops = (GL.data.items || []).filter((i) => i.drop !== undefined || GL.data.models.some((x) => x.drop === i.n));
    return glQuizFirst([
      () => { const a = glPick(glAbilities(m), 1)[0]; return a && glQuizOne((all) => glQuizVersus(all.map(glQuizBeastOf)), a[4] < 0 ? ["gl.quiz.fire"] : ["gl.quiz.ability", { spell: B.texts.spell_names[a[4]] }], q.name, pool.filter((o) => !glAbilities(o.x).includes(a)).map((o) => o.name), wrong); },
      () => { const k = glQuizMost(); return glQuizTop(q, pool, wrong, level, (x) => x.stats[k], glQuizVersus, ["gl.quiz.most." + k]); },
      () => { const name = (z) => gpName(z), zones = gpZones().filter((z) => !z.line && gpKnown(z)), its = [...new Set(gpMet(m.forms && !m.looks ? m.forms : [m.n]).map((x) => x[0]).filter(gpKnown).map(name))]; return its.length && glQuizOne(stage, ["gl.quiz.ask.met"], its[0], zones.map(name), wrong, its); },
      () => { const i = m.drop && glDropKnown(m) && glItemOf(m.drop); return i && i.name && glQuizOne(stage, ["gl.quiz.ask.drop"], i.name, drops.map((x) => x.name).filter(Boolean), wrong); },
      () => glQuizNumber(stage, ["gl.quiz.ask.exp"], m.stats.exp, pool.map((o) => o.x.stats.exp), wrong, level),
    ]);
  },
  // the shops' items: where one is sold (towns explored that do not, offered), its price, the dearest, the strongest, the one described
  items(q, pool, wrong, level) {
    const G = GL.data.maps ? GL.data.maps.gold : t("gl.stat.gold"), towns = [...new Set(pool.flatMap((o) => [...o.x.towns]))], iconed = (o) => ({ name: o.name, icon: o.icon ?? ((GL.data.items || []).find((x) => x.name === o.name) || {}).icon }), i = (GL.data.items || []).find((x) => x.name === q.name);
    const stage = glQuizThings([iconed(q)]), things = (x, say) => glQuizThings(x.map(iconed), say), price = (v) => `${v.toLocaleString(LANG)} ${G}`;
    const known = (GL.data.items || []).filter((x) => x.name && glItemKnown(x) && !GL.data.items.some((y) => y !== x && y.name === x.name)).map((x) => ({ x, name: x.name })), more = !known.some((o) => o.x === i) ? null : i.atk ? "atk" : i.def ? "def" : null;
    return glQuizFirst([
      () => q.x.towns.size && glQuizOne(stage, ["gl.quiz.where", { item: q.name }], glPick([...q.x.towns], 1)[0], towns, wrong, [...q.x.towns]),
      () => glQuizNumber(stage, ["gl.quiz.price", { item: q.name }], q.x.price, [...glQuizShops(true).values()].map((o) => o.price), wrong, level, price),
      () => glQuizTop(q, pool, wrong, level, (x) => x.price, things, ["gl.quiz.ask.dear"], price),
      () => more && glQuizTop({ x: i, name: i.name }, known.filter((o) => (more === "atk" ? o.x.atk : o.x.kind === i.kind)), wrong, level, (x) => x[more], things, ["gl.quiz.ask." + more], (v) => "+" + v),
      () => i && i.desc && i.desc.length > 24 && glItemKnown(i) && known.filter((o) => o.x.desc === i.desc).length === 1 && glQuizOne({ kind: "things", x: [{ text: i.desc }] }, ["gl.quiz.ask.about"], i.name, known.map((o) => o.name), wrong),
    ]);
  },
  // the party: what one learns and when, who learns or wears something, what a spell costs, what a vocation asks for and teaches
  allies({ x: [what, x, s, at] }, pool, wrong, level) {
    const who = GL.data.allies.filter(alKnown), learns = (y) => alLearns(y).filter(([l]) => l <= alTop(y)).map(([, z]) => z), face = (a) => glQuizThings([glQuizMember(a)]), named_ = glQuizThings([x]), wearsIt = (a, i) => i.wear.some((k) => alOf(GL.data.wearers[k].n) === a);
    if (what === "learn") return glQuizNumber(face(x), ["gl.quiz.ask.learn", { who: alName(x), spell: s.name }], at, alLearns(x).map(([l]) => l).concat([-7, -5, -4, -3, -2, 2, 3, 4, 5, 6, 8].map((d) => at + d)).filter((l) => l > x.first && l <= x.last), wrong, level);
    if (what === "cost") return glQuizNumber(named_, ["gl.quiz.ask.cost", { spell: x.name }], x.mp, skAll().filter((y) => y.mp && y.mp < 255).map((y) => y.mp).concat([1, 2, 3, 4, 5, 6, 8, 10, 12, 15]), wrong, level);
    if (what === "who") { const all = who.filter((a) => learns(a).includes(x)).map(alName); return all.length ? glQuizOne((names) => glQuizThings(names.map((n) => glQuizMember(who.find((a) => alName(a) === n)))), ["gl.quiz.ask.who", { spell: x.name }], glPick(all, 1)[0], who.filter((a) => !(x.by || []).some(([n]) => alOf(n) === a)).map(alName), wrong, all) : null; }
    if (what === "wear") { const all = who.filter((a) => wearsIt(a, x)).map(alName); return all.length ? glQuizOne(named_, ["gl.quiz.ask.wear", { item: x.name }], glPick(all, 1)[0], who.map(alName), wrong, all) : null; }
    const jobs = alJobs().filter(alJobKnown), named = (j) => j.asks.map((n) => alJobs().find((y) => y.n === n).name).join(" + ");
    if (what === "wears") { const all = GL.data.items.filter((i) => (i.wear || []).length && glItemKnown(i) && i.name), mine = all.filter((i) => wearsIt(x, i)).map((i) => i.name); return mine.length ? glQuizOne(face(x), ["gl.quiz.ask.wears", { who: alName(x) }], glPick(mine, 1)[0], all.map((i) => i.name), wrong, mine) : null; }
    if (what === "teach") { const all = jobs.filter((j) => x.jobs.some(([n]) => n === j.n)).map((j) => j.name); return all.length ? glQuizOne(named_, ["gl.quiz.ask.teach", { spell: x.name }], glPick(all, 1)[0], jobs.map((j) => j.name), wrong, all) : null; }
    const first = jobs.filter((j) => !j.asks.length && !j.item).map((j) => j.name), pairs = first.flatMap((a, i) => first.slice(i + 1).map((b) => `${a} + ${b}`));
    return glQuizOne(named_, ["gl.quiz.ask.job", { job: x.name }], named(x), alJobs().filter((j) => j.asks.length && !j.any).map(named).concat(pairs), wrong);
  },
  // one of the questions in words, with an answer that is the right one or not
  truth(q, pool, wrong, level) {
    const one = GL_QUIZ_ASK[q.of](q, pool.filter((o) => o.of === q.of), 2, level);
    if (!one || /about$/.test(one.prompt[0]) || [].concat(one.stage.x).length > 1) return null;      // (those about what is offered itself)
    const right = Math.random() < 0.5, claim = one.options.find((o) => one.right.includes(o) === right), yes = t("gl.quiz.true"), no = t("gl.quiz.false");
    return { stage: { ...one.stage, claim: [t(one.prompt[0], one.prompt[1]), claim] }, prompt: ["gl.quiz.ask.truth"], options: [yes, no], right: [right ? yes : no], name: right ? yes : one.name };
  },
};
// one monster to name, those of the same shape right too
function glQuizOf(q, pool, wrong, level, kind, prompt) {
  const size = ({ frames: [f] }) => [f.w, f.h], [w, h] = size(q.x), far = (o) => { const [a, b] = size(o.x); return Math.abs(a - w) + Math.abs(b - h); };
  const picked = [q, ...glPick(glQuizFar(pool.filter((o) => o.name !== q.name), far, 3 * wrong, Math.max(2, level)), wrong)];      // (the hardest: among those of its size)
  return picked.length > wrong ? { stage: { kind, x: q.x }, prompt: [prompt], options: glShuffle(picked.map((o) => o.name)), right: picked.filter((o) => glShape(o.x) === glShape(q.x)).map((o) => o.name), name: q.name } : null;
}
function glQuizSet(type, n, choices, level) {
  const kinds = type === "mix" ? glQuizTypes().filter((k) => k !== "mix" && glQuizOpen(k)) : [type], qs = [], of = new Map(kinds.map((k) => [k, { all: glQuizPool(k), bag: [] }]));
  let turn = [];
  for (let tries = 0; qs.length < n && tries < 40 * n; tries++) {
    if (!turn.length) turn = glShuffle([...kinds]);
    const kind = turn.pop(), P = of.get(kind);
    if (!P.all.length) continue;
    if (!P.bag.length) P.bag = glShuffle([...P.all]);
    const one = GL_QUIZ_ASK[kind](P.bag.pop(), P.all, choices - 1, level);
    if (one) qs.push({ type: kind, ...one });
  }
  return qs;
}
function glQuizStop() { if (GL.quizAudio) { GL.quizAudio.pause(); GL.quizAudio = null; } }
// what a question draws at random, the same whenever it is drawn: its monsters' scenery and the time of the day, the half of a shape, whether it shows a moment only
function glQuizLook(q, level) {
  if (q.look) return q.look;
  const { kind, x } = q.stage, L = (q.look = {});
  if (!alNes() && [...GL_QUIZ_SEEN, "things"].includes(kind)) { const id = glPick(kind === "things" ? skScenes().map((o) => o.id) : [].concat(x).flatMap((m) => (m.scenes || []).map((o) => o.id)).filter((o) => glTimesOf(o).length), 1)[0]; L.map = id && glPick(glTimesOf(id), 1)[0][1]; }
  if (kind === "silhouette" && level > 1) { L.brief = level === 3 || Math.random() < 0.5; L.half = level === 3 || !L.brief ? glPick(["left", "right", "top", "bottom"], 1)[0] : null; }
  return L;
}
// The sound asked, played once it is shown (q.start): the whole of it, where it is on a bar that may be moved, or an extract of a music, drawn at random; again as often as its level lets. Never its
// name; its volume: the small player's (jukebox.js jbMini)
async function glQuizSound(el, q, Q) {
  const x = q.stage.x, L = glQuizLook(q, Q.level), a = new Audio(`/sound/${GL.key}/${x.id}`), free = Q.level === 1;
  let left = GL_QUIZ_PLAYS.sound[Q.level], from = 0, end = 0;
  a.preload = "auto";
  await new Promise((ok) => { a.oncanplaythrough = a.onerror = ok; setTimeout(ok, 15000); a.load(); });
  const most = GL_QUIZ_EXTRACT[Q.level], whole = a.duration || 0, cut = most && whole > most * 1.5;
  if (cut) from = L.from ??= Math.random() * (whole - most);
  end = cut ? from + most : whole;
  el.innerHTML = `<span class="glqbars" aria-hidden="true">${GL_QUIZ_BARS}</span><div class="glqplay"><button type="button" class="btn btn-a icon jplay"></button>${
    free ? `<input type="range" class="jseek" min="0" max="1000" value="0" aria-label="${esc(t("jb.progress"))}">` : `<span class="glqbar"><span style="width: 0"></span></span>`}<span class="muted small">${lasts(end - from)}</span></div>`;
  const play = el.querySelector(".jplay"), bar = el.querySelector(".glqplay").children[1];
  const show = () => {
    play.innerHTML = a.paused ? JB_ICON.play : JB_ICON.pause; play.title = t(a.paused ? "gl.quiz.replay" : "video.pause"); play.setAttribute("aria-label", play.title); play.disabled = left < 1 && (a.paused || !free);
    el.classList.toggle("playing", !a.paused);
  };
  const tick = () => {
    const at = Math.max(0, Math.min(1, (a.currentTime - from) / ((end - from) || 1)));
    if (free) { if (!bar.matches(":active")) bar.value = 1000 * at; } else bar.firstChild.style.width = 100 * at + "%";
    a.volume = JB.muted ? 0 : Math.min(1, JB.vol) * Math.max(0, Math.min(1, end < whole ? (end - a.currentTime) / 0.4 : 1));      // (an extract: its end faded)
    if (end < whole && a.currentTime >= end && !a.paused) a.pause();
    if (el.isConnected && !a.paused) requestAnimationFrame(tick);
  };
  a.onplay = () => { show(); tick(); }; a.onpause = a.onended = show;
  const go = () => {
    if (!a.paused) { a.pause(); return; }
    if (left < 1) return;
    left--;
    if (a.ended || a.currentTime < from || a.currentTime >= end - 0.05) a.currentTime = from;
    if (JB.playing) jbPause();
    a.play().catch(() => {});
  };
  play.onclick = go;
  if (free) bar.oninput = () => { a.currentTime = bar.value / 1000 * whole; };
  glQuizStop(); GL.quizAudio = a;
  show();
  q.start = go; q.uncover = () => { left = Infinity; show(); };
}
// (a question, the results: once wholly there, app.js hold; the time counted from then on)
const glQuizGo = (fresh) => hold($("gl-grid"), () => glQuiz(fresh));
function glQuiz(fresh) {
  const box = $("gl-grid");
  box.onwheel = box.onpointerdown = box.onpointermove = box.onpointerup = box.onpointercancel = box.ondblclick = null;
  box.style.backgroundImage = "";
  const Q = GL.quiz && GL.quiz.key === GL.key ? GL.quiz : null;
  if (Q && !Q.over) glQuizAsk(box, Q); else glQuizHome(box, Q);
  jbShow();                                                   // (the volume of what is heard)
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
// a detail of it: a square (`part` of its size) where it is the most drawn, among some drawn at random (x, y)
function glQuizDetail(cv, part = GL_QUIZ_PART[2]) {
  const W = cv.width, H = cv.height, px = cv.getContext("2d").getImageData(0, 0, W, H).data, [x0, y0, x1, y1] = glQuizBounds(cv), s = Math.max(8, Math.min(W, H, Math.round(part * Math.sqrt((x1 - x0) * (y1 - y0)))));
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
// a picture made of blocks of `size` pixels of it, each wholly there or not, on a canvas
function glQuizBlocks(to, cv, size) {
  const w = Math.max(1, Math.round(cv.width / size)), h = Math.max(1, Math.round(cv.height / size)), small = document.createElement("canvas"), g = to.getContext("2d");
  small.width = w; small.height = h;
  const c = small.getContext("2d", { willReadFrequently: true });
  c.imageSmoothingQuality = "high"; c.drawImage(cv, 0, 0, w, h);
  const img = c.getImageData(0, 0, w, h);
  for (let i = 3; i < img.data.length; i += 4) img.data[i] = img.data[i] > 90 ? 255 : 0;
  c.putImageData(img, 0, 0);
  g.imageSmoothingEnabled = false; g.clearRect(0, 0, to.width, to.height); g.drawImage(small, 0, 0, to.width, to.height);
}
const GL_QUIZ_BARS = [3, 5, 8, 4, 9, 6, 11, 7, 12, 5, 9, 4, 10, 6, 8, 12, 5, 7, 3].map((v, i) => `<i style="height: ${v * 7}px; --d: ${(i * 137) % 600}ms"></i>`).join("");
// a quiz's picture: some of what it asks about, among what was discovered
async function glQuizArt(art, type) {
  if (type === "sound") { art.innerHTML = `<span class="glqbars">${GL_QUIZ_BARS}</span>`; return; }
  if (type === "mix") { art.innerHTML = ["silhouette", "sound", "cast", "place", "items", "allies"].filter((k) => glQuizTypes().includes(k)).map((k) => glIcon(GL_QUIZ_ICONS[k], 52)).join(""); return; }
  if (type === "place" || type === "cast" || type === "truth") { art.innerHTML = glIcon(GL_QUIZ_ICONS[type], 96); return; }
  const icons = !GL.data.icons ? [] : type === "allies" ? glPick(GL.data.allies.filter(alKnown), 5).map((a) => glItemIcon(a.icon)) : type === "items" ? glPick(glQuizPool(type), 5).map((o) => ((GL.data.items || []).find((i) => i.name === o.name) || {}).icon).filter((x) => x != null).map((i) => glItemIcon(i)) : [];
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
  const types = glQuizTypes(), pools = new Map(types.map((k) => [k, glQuizPool(k).length])), most = (type) => Math.min(GL_QUIZ_MOST, Math.floor(pools.get(type) / GL_QUIZ_STEP) * GL_QUIZ_STEP), two = (type) => GL_QUIZ_TWO.includes(type);
  const plain = (type) => ({ key: GL.key, type, n: GL_QUIZ_STEP, choices: two(type) ? 2 : 3, level: 1, timer: 0, seconds: 15 });      // (a quiz chosen: as it comes; its options kept as long as it is the one chosen)
  let S = GL.quizAt && GL.quizAt.key === GL.key ? GL.quizAt : (GL.quizAt = plain(types[0]));
  const scores = (type) => ((GL.bonus && GL.bonus.quiz_scores) || {})[type] || [], name = (type) => esc(t("gl.quiz." + type));
  const under = (type) => esc(scores(type).length ? t("gl.quiz.best.one", { n: scores(type)[0][0] }) : t("gl.quiz.best.never"));
  const result = last && last.over ? `<section class="glqresult"><b>${esc(t("gl.quiz.result", { good: last.good, n: last.qs.length, points: last.gained }))}</b>${
    last.good === last.qs.length ? `<span>${esc(t("gl.quiz.perfect", { times: glTimes(GL_QUIZ_PERFECT) }))}</span>` : ""}</section>` : "";
  box.style.setProperty("--icons", GL.data.icons ? `url("${GL.data.icons}")` : "none");
  box.innerHTML = `<div class="glq"><div class="panel glqone"><div class="glqmain">${result}<section class="glqcard"></section></div>
    <div class="glqside"><section class="glqbest"></section><section class="glqrules"><h3 aria-level="2">${esc(t("gl.quiz.rules.t"))}</h3><p>${esc(t("gl.quiz.rules", { gain: GL_QUIZ_GAIN, two: glTimes(GL_QUIZ_CHOICES[2]), six: glTimes(GL_QUIZ_CHOICES[6]), nine: glTimes(GL_QUIZ_CHOICES[9]), times: glTimes(GL_QUIZ_PERFECT) }))}</p>
      <p>${esc(t("gl.quiz.rules.level", { normal: glTimes(GL_QUIZ_LEVELS[2]), hard: glTimes(GL_QUIZ_LEVELS[3]) }))}</p><p>${esc(t("gl.quiz.rules.timer", { slow: glTimes(glQuizTimed(GL_QUIZ_TIMER[1])), fast: glTimes(glQuizTimed(GL_QUIZ_TIMER[0])), min: GL_QUIZ_TIMER[0], max: GL_QUIZ_TIMER[1] }))}</p></section></div>
    </div><div class="panel glqts" role="radiogroup" aria-label="${esc(t("gl.quiz"))}">${types.map((type) => `<button type="button" role="radio" class="glqt" data-type="${type}"><span class="gsicon" aria-hidden="true">${glIcon(GL_QUIZ_ICONS[type], 20)}</span><span><b>${name(type)}</b><span class="muted small">${under(type)}</span></span></button>`).join("")}</div></div>`;
  const card = box.querySelector(".glqcard"), best = box.querySelector(".glqbest"), keep = (c, held) => { Object.assign(S, c); set(held); };
  // its options (drawn again as one changes: what held the keyboard keeps it), what a set would score at most, its start
  const set = (held) => {
    const { type, choices, level, timer, seconds } = S, at = card.querySelector(".glqset"), n = (S.n = Math.max(GL_QUIZ_STEP, Math.min(most(type), S.n)));
    at.innerHTML = `<span>${esc(t("gl.quiz.questions"))}</span><div class="glqn"><button type="button" class="btn icon small" data-n="-${GL_QUIZ_STEP}" aria-label="−${GL_QUIZ_STEP}"${n <= GL_QUIZ_STEP ? " disabled" : ""}>−</button><b>${n}</b><button type="button" class="btn icon small" data-n="${GL_QUIZ_STEP}" aria-label="+${GL_QUIZ_STEP}"${n >= most(type) ? " disabled" : ""}>+</button></div>
      <span>${esc(t("gl.quiz.choices"))}</span><div class="opts" role="radiogroup" aria-label="${esc(t("gl.quiz.choices"))}">${Object.keys(GL_QUIZ_CHOICES).filter((k) => (+k === 2) === two(type)).map((k) => `<button type="button" role="radio" class="opt" aria-checked="${two(type) || +k === choices}" data-c="${k}"${two(type) ? " disabled" : ""}>${k}</button>`).join("")}</div>
      <span>${esc(t("gl.quiz.level"))}</span><div class="glqlevel"><div class="opts" role="radiogroup" aria-label="${esc(t("gl.quiz.level"))}">${Object.keys(GL_QUIZ_LEVELS).map((k) => `<button type="button" role="radio" class="opt" aria-checked="${+k === level}" data-l="${k}">${esc(t("gl.quiz.level." + k))}</button>`).join("")}</div><span class="muted small">${esc(t(type === "mix" ? "gl.quiz.vary.mix" : `gl.quiz.vary.${glQuizVary(type)}.${level}`))}</span></div>
      <span>${esc(t("gl.quiz.timer"))}</span><div class="glqsec"><button type="button" role="switch" class="switch" aria-checked="${!!timer}" aria-label="${esc(t("gl.quiz.timer"))}" data-timer><span></span></button>${
        timer ? `<input type="range" min="${GL_QUIZ_TIMER[0]}" max="${GL_QUIZ_TIMER[1]}" step="1" value="${seconds}" data-sec aria-label="${esc(t("gl.quiz.timer"))}"><b>${esc(t("gl.quiz.seconds", { n: seconds }))}</b>` : ""}</div>
      <div class="glqgo"><span class="muted">${esc(t("gl.quiz.top", { points: glQuizScore(n, n, choices, timer, level) }))}</span><button type="button" class="btn btn-a" data-go>${esc(t("gl.quiz.start"))}</button></div>`;
    at.querySelectorAll("[data-c]").forEach((b) => (b.onclick = () => keep({ choices: +b.dataset.c }, `[data-c="${b.dataset.c}"]`)));
    at.querySelectorAll("[data-l]").forEach((b) => (b.onclick = () => keep({ level: +b.dataset.l }, `[data-l="${b.dataset.l}"]`)));
    at.querySelectorAll("[data-n]").forEach((b) => (b.onclick = () => keep({ n: n + +b.dataset.n }, `[data-n="${b.dataset.n}"]`)));
    at.querySelector("[data-timer]").onclick = () => keep({ timer: timer ? 0 : seconds }, "[data-timer]");
    const sec = at.querySelector("[data-sec]");
    if (sec) { sec.oninput = () => { sec.nextElementSibling.textContent = t("gl.quiz.seconds", { n: +sec.value }); }; sec.onchange = () => keep({ seconds: +sec.value, timer: +sec.value }, "[data-sec]"); }
    at.querySelectorAll(".opts").forEach((x) => arrowList(x, ".opt", (b) => b.click(), true));
    at.querySelector("[data-go]").onclick = () => { const got = glQuizBegin(S); if (got < n) keep({ n: got }, "[data-go]"); };
    const now = held && at.querySelector(held);
    if (now) (now.disabled ? at.querySelector("[data-n]:not(:disabled)") : now).focus();
  };
  const show = (type) => {
    if (type !== S.type) S = GL.quizAt = plain(type);
    box.querySelectorAll(".glqt").forEach((b) => b.setAttribute("aria-checked", b.dataset.type === type));
    const min = glQuizLeast(type), have = pools.get(type), none = GL_QUIZ_BEASTS.includes(type) ? "monsters" : ["sound", "items"].includes(type) ? type : "any";
    card.innerHTML = `<div class="glqart" aria-hidden="true"></div><h3 aria-level="2">${name(type)}</h3><p class="muted">${esc(t("gl.quiz." + type + ".desc"))}</p>${have < min ? `<p>${esc(t("gl.quiz.none." + none, { n: min, have }))}</p>` : `<div class="glqset"></div>`}`;
    waitFor(glQuizArt(card.firstElementChild, type));
    if (card.querySelector(".glqset")) set();
    best.innerHTML = glQuizBest(scores(type), last && last.over && last.type === type ? last.at : null);
  };
  if (!types.includes(S.type)) S = GL.quizAt = plain(types[0]);
  show(S.type);
  box.querySelectorAll(".glqt").forEach((b) => (b.onclick = () => smoothly(() => show(b.dataset.type))));
  arrowList(box.querySelector(".glqts"), ".glqt", (b) => b.click());
}
// a set of a quiz begun, as it is chosen; -> how many questions there are (fewer where so few of them can be asked with so many answers: none begun under a step)
function glQuizBegin({ type, n, choices, timer, level }) {
  const qs = glQuizSet(type, n, choices, level), got = Math.floor(qs.length / GL_QUIZ_STEP) * GL_QUIZ_STEP;
  glQuizStop();
  if (got) { GL.quiz = { key: GL.key, type, choices, timer: timer || null, level, n: got, qs: qs.slice(0, got), i: 0, good: 0, picked: null, over: false, gained: 0 }; glQuizGo(true); }
  return got || GL_QUIZ_STEP;
}
// (a quiz's ten best scores, the one just made marked)
function glQuizBest(best, mine) {
  const when = (at) => new Date(at * 1000).toLocaleDateString(LANG);
  return `<h3 aria-level="2">${esc(t("gl.quiz.best"))}</h3>${best.length ? `<ol>${best.map(([score, at, good, n, , , level], i) =>
    `<li${at === mine ? ` class="mine"` : ""}><span class="muted">${i + 1}</span><b>${score}</b><span class="muted small">${[`${good}/${n}`, level && t("gl.quiz.level." + level), when(at)].filter(Boolean).map(esc).join(" · ")}</span></li>`).join("")}</ol>` : `<p class="muted">${esc(t("gl.quiz.best.none"))}</p>`}`;
}
// The monsters of a question: men: [{cv: its canvas, k: its scale, mid, top: where its name goes, in the page's pixels}], moving as at rest on a scenery of their battles, as big as the game lets them be
// side by side (glFight); Dragon Warrior, Dragon Quest: each in its battle's window (a shape: outside, where it shows)
const glQuizLine = (all) => {                                // (few of them: apart, as far as their scenery is wide)
  const w = all.map((m) => GL.data.groups.widths[m.n] || 2 * glExtent(m)[0]), sum = w.reduce((a, b) => a + b, 0), gap = all.length > 1 ? Math.max(4, Math.min(70, (290 - sum) / (all.length - 1))) : 0;
  let x = -(sum + gap * (all.length - 1)) / 2;
  return all.map((m, i) => { const at = x + w[i] / 2; x += w[i] + gap; return [m, Math.round(at), -(m.air || 0)]; });
};
async function glQuizMen(place, all, map, dark) {
  if (!alNes()) {
    const line = glQuizLine(all), F = await glFight(place, line, map);
    return F ? F.men.map(({ cv }, i) => ({ cv, k: F.k, mid: F.at[0] + line[i][1] * F.k, top: F.at[1] + (line[i][2] - glExtent(all[i])[1] - 4) * F.k })) : [];
  }
  const B = GL.data.battle, scene = (m) => (dark && B.outside) || B[m.battle] || B.dungeon, one = all.length < 2, rows = all.length > 4 ? 2 : 1, cols = Math.ceil(all.length / rows), side = one || all.some((m) => m.frames[0].h > GP_FOE) ? scene(all[0]).w : GP_FOE;
  const k = glSnap(Math.min((place.clientWidth - 10) / cols - 10, place.clientHeight / rows - (one ? 0 : 60)) / side);
  place.classList.add("gpfoes", "glqfoes"); place.style.setProperty("--cols", cols);
  const men = all.map((m) => {
    const S = scene(m), off = (side - S.w) / 2, cell = document.createElement("span"), ground = document.createElement("canvas"), cv = document.createElement("canvas");
    ground.width = ground.height = side; ground.style.width = ground.style.height = side * k + "px";
    glPaintBattle(ground.getContext("2d"), S, { ...m, frames: [{ ...m.frames[0], px: "" }] }, off);
    glDraw(cv, glSprite(m), 0);
    Object.assign(cv.style, { position: "absolute", left: (m.at[0] + off) * k + "px", top: (m.at[1] + off) * k + "px", width: cv.width * k + "px", height: cv.height * k + "px" });
    cell.append(ground, cv); place.append(cell);
    return { cv, k, cell };
  });
  return men.map(({ cv, k, cell }) => ({ cv, k, mid: cell.offsetLeft + side * k / 2, top: cell.offsetTop - 4 }));
}
async function glQuizBeasts(el, q, Q) {
  const { kind, x, say } = q.stage, all = [].concat(x), L = glQuizLook(q, Q.level), place = el.appendChild(Object.assign(document.createElement("div"), { className: "gimonbox" }));
  const men = await glQuizMen(place, all, L.map, kind === "silhouette"), [{ cv, k } = {}] = men, shown = () => el.isConnected && Q.qs[Q.i] === q, told = () => Q.picked !== null;
  if (!men.length || !shown()) return;
  const names = (values) => ftPlates(place, men.map((m, i) => [esc(glName(all[i])) + (values ? `<small>${esc(values[i])}</small>` : ""), m.mid, m.top]), Math.max(1, Math.round(Math.min(k * 0.8, alNes() ? (all.length > 3 ? 1.4 : 2) : k) * (devicePixelRatio || 1))), true, shown);
  if (kind === "beast" || kind === "versus") {
    q.uncover = () => say && names(say);
    if (kind === "versus") place.onclick = (ev) => { const at = ev.clientX - place.getBoundingClientRect().left; glQuizAnswer(men.reduce((a, m, i) => (Math.abs(m.mid - at) < Math.abs(men[a].mid - at) ? i : a), 0)); };
    place.classList.toggle("ftclick", kind === "versus");
    return names();
  }
  // what hides it: the black of its shape, a half of it cut, shown a moment; a detail of it as it moves; the blocks of its picture, smaller and smaller
  const pic = glQuizBeast(all[0]), W = pic.width, H = pic.height, dpr = devicePixelRatio || 1, over = document.createElement("canvas"), g = over.getContext("2d");
  let clear = () => {};
  if (kind === "silhouette") {
    const [x0, y0, x1, y1] = glQuizBounds(pic), across = 100 * (x0 + x1) / 2 / W, down = 100 * (y0 + y1) / 2 / H, half = { left: [0, 100 - across, 0, 0], right: [0, 0, 0, across], top: [0, 0, 100 - down, 0], bottom: [down, 0, 0, 0] }[L.half];
    cv.classList.add("glqdark");
    if (half) cv.style.clipPath = `inset(${half.map((v) => v + "%").join(" ")})`;
    if (L.brief) q.start = () => setTimeout(() => { if (shown() && !told()) cv.classList.add("glqgone"); }, GL_QUIZ_BRIEF * 1000);
    clear = () => { cv.classList.remove("glqdark", "glqgone"); cv.style.clipPath = ""; };
  } else {
    const d = kind === "zoom" && (L.part ||= glQuizDetail(pic, GL_QUIZ_PART[Q.level])), sizes = GL_QUIZ_BLOCKS[Q.level], z = d && glSnap(0.72 * place.clientHeight / d.s), src = alNes() ? pic : document.createElement("canvas");
    cv.style.opacity = 0;
    if (src !== pic) { src.hidden = true; place.append(src); glRest(glPlayer(src, glSprite(all[0]))); }      // (the same moves, a pixel of the game a pixel of it)
    over.className = d ? "glqlens" : ""; over.style.position = "absolute"; over.width = d ? d.s : W; over.height = d ? d.s : H;
    const mid = (room) => Math.round((room - d.s * z) / 2 * dpr) / dpr + "px";
    Object.assign(over.style, d ? { left: mid(place.clientWidth), top: mid(place.clientHeight), width: d.s * z + "px", height: d.s * z + "px" } : { left: cv.style.left, top: cv.style.top, width: W * k + "px", height: H * k + "px" });
    if (d) place.append(over); else cv.after(over);
    let t0 = 0, n = 0, last = -1;
    const whole = (Q.timer || GL_QUIZ_SHARP[Q.level]) * 1000, frame = () => {
      if (!over.isConnected || told()) return;
      if (t0) n = Math.min(sizes.length - 1, Math.floor((performance.now() - t0) / whole * sizes.length));
      const now = performance.now() >> 5;                      // (30 times a second)
      if (now !== last) { last = now; if (d) { g.clearRect(0, 0, d.s, d.s); g.drawImage(src, -d.x, -d.y); } else glQuizBlocks(over, src, sizes[n]); }
      requestAnimationFrame(frame);
    };
    frame();
    q.start = () => { t0 = performance.now(); };
    clear = () => { over.remove(); if (src !== pic) src.remove(); cv.style.opacity = ""; };
  }
  q.uncover = () => { clear(); names(); };
}
// (what is drawn of a picture: its first and last column and row)
function glQuizBounds(cv) {
  const W = cv.width, H = cv.height, px = cv.getContext("2d").getImageData(0, 0, W, H).data;
  let x0 = W, y0 = H, x1 = 0, y1 = 0;
  for (let i = 3, n = 0; i < px.length; i += 4, n++) if (px[i] > 60) { const x = n % W, y = Math.floor(n / W); x0 = Math.min(x0, x); x1 = Math.max(x1, x + 1); y0 = Math.min(y0, y); y1 = Math.max(y1, y + 1); }
  return x1 ? [x0, y0, x1, y1] : [0, 0, W, H];
}
// things side by side before a scenery, each in a window of the game's: its picture in the menus, its name (or a text alone), once answered what it is said to have
async function glQuizCards(el, q, Q) {
  const { x, say } = q.stage, L = glQuizLook(q, Q.level), many = x.length > 5, d = devicePixelRatio || 1, s = Math.max(1, Math.round((many ? 1.5 : 2) * d)), [frame] = await Promise.all([picture(`/gallery/${GL.key}/window.png`), L.map && picture(glSceneUrl(L.map))]);
  if (!el.isConnected) return;
  el.style.cssText = `--s: ${s / d}px; --f: ${alNes() ? 8 : 13}; --icon: ${Math.round((many ? 2 : 4) * d) / d}; font-family: "${glFamily()}", sans-serif${L.map ? `; background-image: linear-gradient(rgba(8, 12, 20, .3), rgba(8, 12, 20, .3)), url("${glSceneUrl(L.map)}")` : ""}`;
  el.innerHTML = x.map((o) => `<span class="gwin${o.text ? " said" : ""}"><canvas></canvas>${o.icon != null ? glItemIcon(o.icon) : ""}<b>${esc(o.text || o.name)}</b></span>`).join("");
  const plates = [...el.children], paint = () => plates.forEach((p) => { const r = p.getBoundingClientRect(); glPlate(p.firstChild, frame, Math.round(r.width * d), Math.round(r.height * d), 8 * s); });
  paint();
  if (x.length > 1) plates.forEach((p, i) => { p.onclick = () => glQuizAnswer(i); p.classList.add("ftclick"); });
  q.uncover = () => { if (say) { plates.forEach((p, i) => p.insertAdjacentHTML("beforeend", `<small>${esc(say[i])}</small>`)); paint(); } };
}
// what is shown over a question; -> all of it there; q.start: what plays once it is shown, q.uncover: what its answer lets see
async function glQuizStage(el, q, Q) {
  const { kind, x, claim } = q.stage;
  q.start = q.uncover = null;
  el.className = "glqstage " + kind + (GL_QUIZ_SEEN.includes(kind) ? " fight" : "");
  if (claim) el.insertAdjacentHTML("afterend", `<p class="glqclaim"><span>${esc(claim[0])}</span><b>${esc(claim[1])}</b></p>`);
  if (kind === "things") return glQuizCards(el, q, Q);
  if (kind === "sound") return glQuizSound(el, q, Q);
  if (kind === "place") return GL.data.maps4 ? m4Live(el, x.id, 0, glQuizSpot, GL_QUIZ_SPOT[Q.level]) : glShopScene(el, { m: x.m, who: glQuizSpotOf(x.m), k: GL_QUIZ_SPOT_NES[Q.level] }, 0);
  if (kind !== "cast") return glQuizBeasts(el, q, Q);
  const map = ((skScenes()[0] && glTimesOf(skScenes()[0].id)[0]) || [])[1], place = el.appendChild(Object.assign(document.createElement("div"), { className: "gimonbox" }));
  let left = GL_QUIZ_PLAYS.cast[Q.level];
  const [view] = await Promise.all([ftRun(x.view + "-0"), skStage(place, map)]), run = view && view.acts && view.acts[0];
  if (!run || !el.isConnected) return;
  await Promise.all([...new Set(run.sounds.map((o) => o[1]))].map((n) => glFetchSound(ftSound(n))));
  place.insertAdjacentHTML("beforeend", `<button type="button" class="btn small glqreplay">${glIcon("M4 12a8 8 0 1 0 2.400-5.700M4 4v4.500h4.500", 16)}<span></span></button>`);
  const again = el.querySelector(".glqreplay"), show = () => { again.lastChild.textContent = t("gl.quiz.replay") + (left < Infinity ? ` (${left})` : ""); again.disabled = left < 1; };
  const play = async () => { if (left < 1 || !place.fight || !place.isConnected || place.ftend) return; left--; show(); await ftPlay(place, view, run); };
  again.onclick = play; q.start = play; q.uncover = () => { left = Infinity; show(); };
  show();
}
// what the next question needs, read while this one is thought about
function glQuizAhead(Q) {
  const q = Q.qs[Q.i + 1];
  if (!q) return;
  const { kind, x } = q.stage, L = glQuizLook(q, Q.level);
  if (GL_QUIZ_SEEN.includes(kind)) { glAtlases({ models: [].concat(x) }); if (L.map) m4Files(L.map).catch(() => {}); }
  else if (kind === "things") L.map && picture(glSceneUrl(L.map));
  else if (kind === "cast") ftView(x.view + "-0");
  else if (kind === "place" && GL.data.maps4) m4Files(x.id).catch(() => {});
}
// where a place is looked at from: someone in the middle of those who live there, else the ground in the middle of it
function glQuizSpot(S) {
  const [lo, hi] = S.head.box, there = (p) => p.x > lo[0] && p.x < hi[0] && p.z > lo[2] && p.z < hi[2], by = (S.stage.people || []).map((all) => (all || []).filter(there));      // (beside the map, those who wait for a scene: not there)
  const ch = by.findIndex((all) => all.length), middle = (f) => { const at = (k) => f.filter((v, i) => i % 3 === k).reduce((a, b) => a + b, 0) / (f.length / 3); return { x: at(0), y: at(1), z: at(2) }; };
  const all = ch >= 0 ? by[ch] : S.stage.floors.map(middle).filter(there), mid = (k) => all.reduce((n, p) => n + p[k], 0) / all.length, far = (p) => Math.hypot(p.x - mid("x"), p.z - mid("z"));
  const { x, y, z } = all.length ? all.reduce((a, b) => (far(b) < far(a) ? b : a)) : { x: (lo[0] + hi[0]) / 2, y: 0, z: (lo[2] + hi[2]) / 2 };
  return [Math.max(0, ch), { x, y, z, all: true }];
}
const glQuizSpotOf = (m) => { const all = m.npcs || [], x = m.w / 2, y = m.h / 2; return all.length ? all.reduce((a, b) => (Math.hypot(b.x - x, b.y - y) < Math.hypot(a.x - x, a.y - y) ? b : a)) : { x: Math.floor(x), y: Math.floor(y) }; };
function glQuizAsk(box, Q) {
  const q = Q.qs[Q.i], n = Q.qs.length;
  if (GL.data.icons) box.style.setProperty("--icons", `url("${GL.data.icons}")`);
  box.innerHTML = `<div class="glquiz"><div class="glqhead"><span class="strong">${esc(t("gl.quiz.question", { i: Q.i + 1, n }))}</span>${
      Q.timer ? `<span class="glqclock"><span class="glqbar"><span></span></span><b></b></span>` : ""}<span class="muted glqgood">${esc(t("gl.quiz.score", { good: Q.good }))}</span>
      <span class="glqout"><button type="button" class="btn small" data-again>${esc(t("gl.quiz.again"))}</button><button type="button" class="btn small" data-leave>${esc(t("gl.quiz.leave"))}</button></span></div>
    <div class="glqstage"></div>
    <h3 class="glqprompt" aria-level="2">${esc(t(q.prompt[0], q.prompt[1]))}</h3>
    <div class="glqopts n${q.options.length}">${q.options.map((o, i) => `<button type="button" class="btn glqopt" data-i="${i}"><span class="glqk">${i + 1}</span><span>${esc(o)}</span></button>`).join("")}</div>
    <p class="glqfeed" role="status"></p><div class="acts"><button type="button" class="btn glqskip">${esc(t("gl.quiz.skip"))}</button><button type="button" class="btn btn-a glqnext" hidden>${esc(t(Q.i + 1 < n ? "gl.quiz.next" : "gl.quiz.results"))}</button></div></div>`;
  const stage = box.querySelector(".glqstage"), mine = () => GL.quiz === Q && Q.qs[Q.i] === q && stage.isConnected, draw = () => { stage.replaceChildren(); return glQuizStage(stage, q, Q).then(() => { if (mine() && Q.picked !== null && q.uncover) q.uncover(); }); };
  // (what it plays, once all of it is shown; then what comes next is read)
  waitFor(draw()).then(async () => {
    while (box.classList.contains("holding")) await new Promise((ok) => setTimeout(ok, 30));
    if (mine() && Q.picked === null && q.start) q.start();
    if (mine()) glQuizAhead(Q);
  });
  if (q.stage.kind !== "sound") {
    let was = "";
    if (GL.skResize) GL.skResize.disconnect();
    GL.skResize = new ResizeObserver(([e]) => { const now = e.contentRect.width + "x" + e.contentRect.height; if (was && was !== now && mine()) draw(); was = now; });
    GL.skResize.observe(stage);
  }
  box.querySelectorAll(".glqopt").forEach((b) => (b.onclick = () => glQuizAnswer(+b.dataset.i)));
  box.querySelector(".glqnext").onclick = glQuizNext;
  box.querySelector(".glqskip").onclick = () => { if (Q.picked === null && !box.classList.contains("holding")) { Q.picked = -2; glQuizNext(); } };
  box.querySelector("[data-again]").onclick = () => glQuizBegin(Q);
  box.querySelector("[data-leave]").onclick = () => { glQuizStop(); GL.quiz = null; glQuizGo(true); };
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
// the question answered: which answers are right, the one picked, what was hidden
function glQuizTold(box, Q) {
  const q = Q.qs[Q.i], next = box.querySelector(".glqnext"), late = Q.picked === -1, good = q.right.includes(q.options[Q.picked]);
  box.querySelectorAll(".glqopt").forEach((b, i) => { b.disabled = true; b.classList.toggle("right", q.right.includes(q.options[i])); b.classList.toggle("wrong", i === Q.picked && !good); });
  box.querySelector(".glqfeed").textContent = good ? t("gl.quiz.right") : t(late ? "gl.quiz.late" : "gl.quiz.wrong", { answer: q.stage.claim ? q.right[0] + (q.name === q.right[0] ? "" : ` (${q.name})`) : q.name });
  box.querySelector(".glqgood").textContent = t("gl.quiz.score", { good: Q.good });
  if (box.querySelector(".glqclock")) box.querySelector(".glqclock").classList.add("done");
  if (q.uncover) q.uncover();
  box.querySelector(".glqskip").hidden = true;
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
    const r = await api("quiz_end", { platform, game, lang: LANG, questions: Q.n || Q.qs.length, good: Q.good, choices: Q.choices, timer: Q.timer, level: Q.level, module: Q.type });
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
