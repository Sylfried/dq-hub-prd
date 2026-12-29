// The quizzes.
"use strict";

// --- the quizzes: a set of 5, 10, 15... questions, at most as many as what was discovered (only what is known is asked or offered). Silhouettes: a monster drawn black on its
// battle's background, its name among several (a monster of the same shape, its palette another, right too). Blind test: a music, jingle or sound effect played, its
// name; an item's music (the fairy flute's, the silver harp's, the curse's: the cursed belt's and the death necklace's), sometimes the item (the game's spells
// all sound the same: no spell asked). In words: the monsters (what they cast, which one has the most HP, attack, gold, experience), the shops' items (their
// price, where they are sold: the towns explored).
// A set's score, its best ones kept: each right answer 5, more with more answers to choose from (3: as they are, 6: x1.25, 9: x1.5), all of them right x1.5;
// timed (5 to 30 seconds a question): x1.25 to x2.5 (hub/bonus.py quiz_score: the same) ---
const GL_QUIZ_TYPES = ["silhouette", "sound", "monsters", "items"], GL_QUIZ_STEP = 5, GL_QUIZ_GAIN = 5, GL_QUIZ_PERFECT = 150;
const GL_QUIZ_MIN = { silhouette: 15, sound: 15, monsters: 15, items: 10 }, GL_QUIZ_TIMER = [5, 30];
const GL_QUIZ_CHOICES = { 3: 100, 6: 125, 9: 150 };
const glShuffle = (a) => { for (let i = a.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [a[i], a[j]] = [a[j], a[i]]; } return a; };
const glQuizTimed = (timer) => (timer ? 125 + 5 * (GL_QUIZ_TIMER[1] - timer) : 100);
const glQuizScore = (n, good, choices, timer) => { const p = Math.floor(GL_QUIZ_GAIN * good * GL_QUIZ_CHOICES[choices] * glQuizTimed(timer) / 100); return Math.floor((good === n ? Math.floor(p * GL_QUIZ_PERFECT / 100) : p) / 100); };
// what a monster casts (EnSpell: its spells' kind in bits 6-7, breath or attack spells in bits 2-3), the
// hero's spell of the same name (the game's spell_names), the fire breath apart
const GL_ABILITIES = [["sleep", 0x30, 0xC0, 0x00, 2], ["stopspell", 0x30, 0xC0, 0x40, 4], ["heal", 0x30, 0xC0, 0x80, 0], ["healmore", 0x30, 0xC0, 0xC0, 8],
  ["hurt", 0x03, 0x0C, 0x00, 1], ["hurtmore", 0x03, 0x0C, 0x04, 9], ["fire", 0x03, 0x08, 0x08, -1]];
const glAbilities = (m) => GL_ABILITIES.filter(([, on, mask, v]) => (m.ai & on) && (m.ai & mask) === v);
// the shops' items of the towns explored (or all), each with its price and the towns that sell it
function glQuizShops(all) {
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
function glQuizPool(type) {                                 // (each with its name, one of each name)
  const names = new Set(), out = [];
  const add = (x, name) => { if (name && !names.has(name)) { names.add(name); out.push({ x, name }); } };
  if (type === "silhouette" || type === "monsters") { if (GL.data.battle) GL.data.models.filter((m) => m.kind === "monsters" && glMet(m)).forEach((m) => add(m, glName(m))); }
  else if (type === "items") glQuizShops().forEach((o) => add(o, o.name));
  else if (GL.tracks && GL.tracks.key === GL.key) GL.tracks.list.filter(glHeard).forEach((x) => add(x, jbName(x, GL.key)));
  return out;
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
// a question in words on the monsters: what one casts (the others offered do not), else which has the most of a stat (one only)
function glQuizMonster(q, pool, wrong) {
  const B = GL.data.battle, have = glAbilities(q.x);
  if (have.length && Math.random() < 0.6) {
    const a = glPick(have, 1)[0], without = pool.filter((o) => !glAbilities(o.x).includes(a));
    if (without.length >= wrong) {
      const prompt = a[4] < 0 ? ["gl.quiz.fire", {}] : ["gl.quiz.ability", { spell: B.texts.spell_names[a[4]] }];
      return { type: "monsters", x: q.x, name: q.name, prompt, options: glShuffle([q, ...glPick(without, wrong)].map((o) => o.name)), right: [q.name] };
    }
  }
  for (let tries = 0; tries < 20; tries++) {
    const stat = glPick(["hp", "atk", "gold", "exp"], 1)[0], picked = [q, ...glPick(pool.filter((o) => o !== q), wrong)];
    const top = Math.max(...picked.map((o) => o.x.stats[stat])), best = picked.filter((o) => o.x.stats[stat] === top);
    if (best.length === 1) return { type: "monsters", x: q.x, name: best[0].name, prompt: ["gl.quiz.most." + stat, {}], options: glShuffle(picked.map((o) => o.name)), right: [best[0].name] };
  }
  return null;
}
// a question in words on the shops: where an item is sold (towns explored that do not, offered), else its price
function glQuizShop(q, pool, wrong) {
  const G = GL.data.maps ? GL.data.maps.gold : t("gl.stat.gold"), towns = [...new Set(pool.flatMap((o) => [...o.x.towns]))], not = towns.filter((x) => !q.x.towns.has(x));
  if (q.x.towns.size && not.length >= wrong && Math.random() < 0.5) {
    const right = glPick([...q.x.towns], 1)[0];
    return { type: "items", name: q.name, prompt: ["gl.quiz.where", { item: q.name }], options: glShuffle([right, ...glPick(not, wrong)]), right: [...q.x.towns] };
  }
  const prices = [...new Set([...glQuizShops(true).values()].map((o) => o.price))].filter((v) => v !== q.x.price);
  if (prices.length < wrong) return null;
  const cost = (v) => `${v} ${G}`;
  return { type: "items", name: q.name, prompt: ["gl.quiz.price", { item: q.name }], options: glShuffle([q.x.price, ...glPick(prices, wrong)].map(cost)), right: [cost(q.x.price)] };
}
function glQuizSet(type, n, choices) {
  const pool = glQuizPool(type), items = glQuizItems(), qs = [], wrong = choices - 1;
  let bag = [];
  for (let i = 0, tries = 0; i < n && tries < 20 * n; tries++) {
    if (!bag.length) bag = glShuffle([...pool]);
    const q = bag.shift(), others = pool.filter((o) => o.name !== q.name);
    if (type === "monsters" || type === "items") {
      const one = type === "monsters" ? glQuizMonster(q, pool, wrong) : glQuizShop(q, pool, wrong);
      if (one) { qs.push(one); i++; }
      continue;
    }
    i++;
    const own = type === "sound" && items.of[q.x.id];
    if (own && items.names.filter((nm) => !own.includes(nm)).length >= wrong && Math.random() < 0.5) {
      const right = glPick(own, 1)[0];
      qs.push({ type, x: q.x, name: q.name, prompt: ["gl.quiz.item", {}], options: glShuffle([right, ...glPick(items.names.filter((nm) => !own.includes(nm)), wrong)]), right: own });
      continue;
    }
    const same = others.filter((o) => type !== "sound" || o.x.kind === q.x.kind), from = same.length >= wrong ? same : others;
    const picked = [q, ...glPick(from, wrong)];
    const right = type === "silhouette" ? picked.filter((o) => glShape(o.x) === glShape(q.x)).map((o) => o.name) : [q.name];
    qs.push({ type, x: q.x, name: q.name, prompt: [type === "silhouette" ? "gl.quiz.who" : "gl.quiz.what", {}], options: glShuffle(picked.map((o) => o.name)), right });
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
function glQuiz(fresh) {
  const box = $("gl-grid");
  box.onwheel = box.onpointerdown = box.onpointermove = box.onpointerup = box.onpointercancel = box.ondblclick = null;
  box.style.backgroundImage = "";
  const Q = GL.quiz && GL.quiz.key === GL.key ? GL.quiz : null;
  if (Q && !Q.over) glQuizAsk(box, Q); else glQuizHome(box, Q);
  if (fresh) { box.scrollTop = 0; animateIn(box, 0); }
}
// The quizzes' page: their list, the one chosen (what it asks about, its options), then its best scores and how a set is scored
const GL_QUIZ_ICONS = { silhouette: GL_EYE_ICON, sound: "M4 9h4l5-4v14l-5-4H4zM16.500 8.500a5 5 0 0 1 0 7M19 6a8.500 8.500 0 0 1 0 12", monsters: "M8 3h11v18H8a3 3 0 0 1-3-3V6a3 3 0 0 1 3-3zM5 18a3 3 0 0 1 3-3h11M10 7.500h5", items: GL_SHOPS.family };
// a quiz's picture: some of what it asks about, among what was discovered
async function glQuizArt(art, type) {
  if (type === "sound") { art.innerHTML = `<span class="glqbars">${[3, 5, 8, 4, 9, 6, 11, 7, 12, 5, 9, 4, 10, 6, 8, 12, 5, 7, 3].map((v) => `<i style="height:${v * 7}px"></i>`).join("")}</span>`; return; }
  const known = glQuizPool(type), some = glPick(known, 3).map((o) => o.x);
  if (type === "items") {
    const icons = GL.data.icons ? glPick(known, 5).map((o) => (GL.data.items || []).find((i) => i.name === o.name)).filter(Boolean) : [];
    art.innerHTML = icons.map((i) => glItemIcon(i.icon)).join("") || ["arms", "armour", "tools"].map((k) => glIcon(GL_SHOPS[k], 64)).join("");
    return;
  }
  if (some.length < 3) { art.innerHTML = glItemQ().repeat(3); return; }
  await glAtlases({ models: some });
  if (!art.isConnected) return;
  const k = glSnap(Math.min(4, 112 / Math.max(...some.map((m) => m.frames[0].h))));
  art.replaceChildren(...some.map((m) => {
    const cv = document.createElement("canvas");
    glDrawAt(cv, glSprite(m), 0, false, k);
    if (type === "silhouette") { const g = cv.getContext("2d"); g.globalCompositeOperation = "source-in"; g.fillStyle = getComputedStyle(art).color; g.fillRect(0, 0, cv.width, cv.height); }
    return cv;
  }));
}
function glQuizHome(box, last) {
  const S = GL.quizAt && GL.quizAt.key === GL.key ? GL.quizAt : (GL.quizAt = { key: GL.key, type: GL_QUIZ_TYPES[0] });
  let o = {};
  try { o = JSON.parse(store("hub.gallery.quiz") || "{}") || {}; } catch (e) { o = {}; }
  const most = (type) => Math.floor(glQuizPool(type).length / GL_QUIZ_STEP) * GL_QUIZ_STEP;
  const pick = (type) => {
    const c = o[type] && typeof o[type] === "object" ? o[type] : {}, timer = Math.round(+c.timer || 0);
    return { n: Math.max(GL_QUIZ_STEP, Math.min(most(type), Math.round((+c.n || GL_QUIZ_STEP) / GL_QUIZ_STEP) * GL_QUIZ_STEP)),
             choices: GL_QUIZ_CHOICES[c.choices] ? +c.choices : 3, timer: timer >= GL_QUIZ_TIMER[0] && timer <= GL_QUIZ_TIMER[1] ? timer : 0,
             seconds: Math.max(GL_QUIZ_TIMER[0], Math.min(GL_QUIZ_TIMER[1], Math.round(+c.seconds || +c.timer || 15))) };
  };
  const scores = (type) => ((GL.bonus && GL.bonus.quiz_scores) || {})[type] || [], name = (type) => esc(t("gl.quiz." + type));
  const under = (type) => esc(scores(type).length ? t("gl.quiz.best.one", { n: scores(type)[0][0] }) : t("gl.quiz.best.never"));
  const result = last && last.over ? `<section class="panel glqresult"><b>${esc(t("gl.quiz.result", { good: last.good, n: last.qs.length, points: last.gained }))}</b>${
    last.good === last.qs.length ? `<span>${esc(t("gl.quiz.perfect", { times: glTimes(GL_QUIZ_PERFECT) }))}</span>` : ""}</section>` : "";
  box.style.setProperty("--icons", GL.data.icons ? `url("${GL.data.icons}")` : "none");
  box.innerHTML = `<div class="glq"><div class="glqts" role="radiogroup" aria-label="${esc(t("gl.quiz"))}">${GL_QUIZ_TYPES.map((type) => `<button type="button" role="radio" class="panel glqt" data-type="${type}"><span class="gsicon" aria-hidden="true">${glIcon(GL_QUIZ_ICONS[type], 20)}</span><span><b>${name(type)}</b><span class="muted small">${under(type)}</span></span></button>`).join("")}</div>
    <div class="glqmain">${result}<section class="panel glqcard"></section></div>
    <div class="glqside"><section class="panel glqbest"></section><section class="panel glqrules"><h3 aria-level="2">${esc(t("gl.quiz.rules.t"))}</h3><p>${esc(t("gl.quiz.rules", { gain: GL_QUIZ_GAIN, six: glTimes(GL_QUIZ_CHOICES[6]), nine: glTimes(GL_QUIZ_CHOICES[9]), times: glTimes(GL_QUIZ_PERFECT) }))}</p>
      <p>${esc(t("gl.quiz.rules.timer", { slow: glTimes(glQuizTimed(GL_QUIZ_TIMER[1])), fast: glTimes(glQuizTimed(GL_QUIZ_TIMER[0])), min: GL_QUIZ_TIMER[0], max: GL_QUIZ_TIMER[1] }))}</p></section></div></div>`;
  const card = box.querySelector(".glqcard"), best = box.querySelector(".glqbest"), keep = (c, held) => { o[S.type] = { ...pick(S.type), ...c }; store("hub.gallery.quiz", JSON.stringify(o)); set(held); };
  // its options (drawn again as one changes: what held the keyboard keeps it), what a set would score at most, its start
  const set = (held) => {
    const type = S.type, at = card.querySelector(".glqset"), { n, choices, timer, seconds } = pick(type);
    at.innerHTML = `<span>${esc(t("gl.quiz.questions"))}</span><div class="glqn"><button type="button" class="btn icon small" data-n="-${GL_QUIZ_STEP}" aria-label="−${GL_QUIZ_STEP}"${n <= GL_QUIZ_STEP ? " disabled" : ""}>−</button><b>${n}</b><button type="button" class="btn icon small" data-n="${GL_QUIZ_STEP}" aria-label="+${GL_QUIZ_STEP}"${n >= most(type) ? " disabled" : ""}>+</button></div>
      <span>${esc(t("gl.quiz.choices"))}</span><div class="opts" role="radiogroup" aria-label="${esc(t("gl.quiz.choices"))}">${Object.keys(GL_QUIZ_CHOICES).map((k) => `<button type="button" role="radio" class="opt" aria-checked="${+k === choices}" data-c="${k}">${k}</button>`).join("")}</div>
      <span>${esc(t("gl.quiz.timer"))}</span><div class="glqsec"><button type="button" role="switch" class="switch" aria-checked="${!!timer}" aria-label="${esc(t("gl.quiz.timer"))}" data-timer><span></span></button>${
        timer ? `<input type="range" min="${GL_QUIZ_TIMER[0]}" max="${GL_QUIZ_TIMER[1]}" step="1" value="${seconds}" data-sec aria-label="${esc(t("gl.quiz.timer"))}"><b>${esc(t("gl.quiz.seconds", { n: seconds }))}</b>` : ""}</div>
      <div class="glqgo"><span class="muted">${esc(t("gl.quiz.top", { points: glQuizScore(n, n, choices, timer) }))}</span><button type="button" class="btn btn-a" data-go>${esc(t("gl.quiz.start"))}</button></div>`;
    at.querySelectorAll("[data-c]").forEach((b) => (b.onclick = () => keep({ choices: +b.dataset.c }, `[data-c="${b.dataset.c}"]`)));
    at.querySelectorAll("[data-n]").forEach((b) => (b.onclick = () => keep({ n: pick(type).n + +b.dataset.n }, `[data-n="${b.dataset.n}"]`)));
    at.querySelector("[data-timer]").onclick = () => { const c = pick(type); keep({ timer: c.timer ? 0 : c.seconds }, "[data-timer]"); };
    const sec = at.querySelector("[data-sec]");
    if (sec) { sec.oninput = () => { sec.nextElementSibling.textContent = t("gl.quiz.seconds", { n: +sec.value }); }; sec.onchange = () => keep({ seconds: +sec.value, timer: +sec.value }, "[data-sec]"); }
    arrowList(at.querySelector(".opts"), ".opt", (b) => b.click(), true);
    at.querySelector("[data-go]").onclick = () => {
      GL.quiz = { key: GL.key, type, choices, timer: timer || null, n, qs: glQuizSet(type, n, choices), i: 0, good: 0, picked: null, over: false, gained: 0 };
      glQuiz(true);
    };
    const now = held && at.querySelector(held);
    if (now) (now.disabled ? at.querySelector("[data-n]:not(:disabled)") : now).focus();
  };
  const show = (type) => {
    S.type = type;
    box.querySelectorAll(".glqt").forEach((b) => b.setAttribute("aria-checked", b.dataset.type === type));
    const min = GL_QUIZ_MIN[type], have = glQuizPool(type).length;
    card.innerHTML = `<div class="glqart" aria-hidden="true"></div><h3 aria-level="2">${name(type)}</h3><p class="muted">${esc(t("gl.quiz." + type + ".desc"))}</p>${have < min ? `<p>${esc(t("gl.quiz.none." + type, { n: min, have }))}</p>` : `<div class="glqset"></div>`}`;
    waitFor(glQuizArt(card.firstElementChild, type));
    if (card.querySelector(".glqset")) set();
    best.innerHTML = glQuizBest(scores(type), last && last.over && last.type === type ? last.at : null);
  };
  show(S.type);
  box.querySelectorAll(".glqt").forEach((b) => (b.onclick = () => show(b.dataset.type)));
  arrowList(box.querySelector(".glqts"), ".glqt", (b) => b.click());
}
// (a quiz's ten best scores, the one just made marked)
function glQuizBest(best, mine) {
  const when = (at) => new Date(at * 1000).toLocaleDateString(LANG);
  return `<h3 aria-level="2">${esc(t("gl.quiz.best"))}</h3>${best.length ? `<ol>${best.map(([score, at, good, n], i) =>
    `<li${at === mine ? ` class="mine"` : ""}><span class="muted">${i + 1}</span><b>${score}</b><span class="muted small">${good}/${n} · ${esc(when(at))}</span></li>`).join("")}</ol>` : `<p class="muted">${esc(t("gl.quiz.best.none"))}</p>`}`;
}
function glQuizAsk(box, Q) {
  const q = Q.qs[Q.i], n = Q.qs.length, answered = Q.picked !== null, late = Q.picked === -1, words = q.type === "monsters" || q.type === "items";
  const wrongText = late ? "gl.quiz.late" : "gl.quiz.wrong";
  box.innerHTML = `<div class="glquiz"><div class="glqhead"><span class="strong">${esc(t("gl.quiz.question", { i: Q.i + 1, n }))}</span>${
      Q.timer ? `<span class="glqclock${answered ? " done" : ""}"><span class="glqbar"><span></span></span><b></b></span>` : ""}<span class="muted">${esc(t("gl.quiz.score", { good: Q.good }))}</span></div>
    ${words ? "" : `<div class="glqstage${q.type === "silhouette" ? "" : " sound"}">${q.type === "silhouette" ? `<canvas></canvas>` : ""}</div>`}
    <h3 class="glqprompt" aria-level="2">${esc(t(q.prompt[0], q.prompt[1]))}</h3>
    <div class="glqopts n${q.options.length}">${q.options.map((o, i) => `<button type="button" class="btn glqopt${answered && q.right.includes(o) ? " right" : ""}${answered && Q.picked === i && !q.right.includes(o) ? " wrong" : ""}" data-i="${i}"${answered ? " disabled" : ""}><span class="glqk">${i + 1}</span>${esc(o)}</button>`).join("")}</div>
    <p class="glqfeed">${answered ? esc(q.right.includes(q.options[Q.picked]) ? t("gl.quiz.right") : t(wrongText, { answer: q.type === "silhouette" ? q.name : q.options.find((o) => q.right.includes(o)) || q.right[0] })) : ""}</p>
    ${answered ? `<div class="acts"><button type="button" class="btn btn-a glqnext">${esc(t(Q.i + 1 < n ? "gl.quiz.next" : "gl.quiz.results"))}</button></div>` : ""}</div>`;
  const cv = box.querySelector(".glqstage canvas");
  if (cv) {
    glDrawAt(cv, glSprite(q.x), 0, !answered, Math.min(5, 260 / q.x.frames[0].h));     // (HD: glDrawAt)
  }
  if (q.type === "sound") glQuizPlayer(box.querySelector(".glqstage"), q.x);
  box.querySelectorAll(".glqopt").forEach((b) => (b.onclick = () => glQuizAnswer(+b.dataset.i)));
  const next = box.querySelector(".glqnext");
  if (next) { next.onclick = glQuizNext; next.focus({ preventScroll: true }); }
  // the time left (a bar and its seconds); none left: the question missed
  const clock = box.querySelector(".glqclock");
  if (clock && !answered) {
    if (!Q.until || Q.untilOf !== Q.i) { Q.until = performance.now() + Q.timer * 1000; Q.untilOf = Q.i; }
    const bar = clock.querySelector(".glqbar span"), left = clock.querySelector("b"), me = Q.i;
    const tick = () => {
      if (GL.quiz !== Q || Q.i !== me || Q.picked !== null || !clock.isConnected) return;
      const ms = Math.max(0, Q.until - performance.now());
      bar.style.width = (ms / (Q.timer * 1000) * 100).toFixed(2) + "%"; left.textContent = t("gl.quiz.seconds", { n: Math.ceil(ms / 1000) });
      clock.classList.toggle("low", ms < 3000);
      if (!ms) { glQuizAnswer(-1); return; }
      requestAnimationFrame(tick);
    };
    tick();
  }
}
function glQuizAnswer(i) {
  const Q = GL.quiz;
  if (!Q || Q.over || Q.picked !== null) return;
  const q = Q.qs[Q.i];
  Q.picked = i;
  if (i >= 0 && q.right.includes(q.options[i])) Q.good++;
  glQuiz(false);
}
async function glQuizNext() {
  const Q = GL.quiz;
  if (!Q || Q.picked === null) return;
  glQuizStop();
  if (Q.i + 1 < Q.qs.length) { Q.i++; Q.picked = null; glQuiz(false); return; }
  const [platform, game] = Q.key.split("/");
  try {
    const r = await api("quiz_end", { platform, game, lang: LANG, questions: Q.n || Q.qs.length, good: Q.good, choices: Q.choices, timer: Q.timer, module: Q.type });
    Q.gained = r.gained; GL.bonus = r;
    const mine = ((r.quiz_scores || {})[Q.type] || []).find((x) => x[0] === r.gained && x[2] === Q.good);     // (its place among the best)
    Q.at = mine ? mine[1] : null;
  }
  catch (e) { toast(e.message, true); }
  Q.over = true;
  glQuiz(true);
}
// the keys: 1 to 9 answer (the quiz's tab shown, nothing typed, no window over it)
window.addEventListener("keydown", (ev) => {
  if (GL.kind !== "quiz" || !GL.quiz || GL.quiz.over || APP.views[APP.current] !== APP.views.gallery || document.querySelector(".modal")) return;
  const i = +ev.key - 1, q = GL.quiz.qs[GL.quiz.i];
  if (/^[1-9]$/.test(ev.key) && GL.quiz.picked === null && i < q.options.length) { ev.preventDefault(); glQuizAnswer(i); }
}, true);
