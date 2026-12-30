// The Bonus: what is hidden until it was met playing, shown by hand for nothing; the achievements, their points, the journal.
"use strict";

// the part of the game a thing is in, by its key's first word ("enemy.12")
const GL_TAB_OF = { maps: "maps", map: "maps", journal: "journal", ach: "achievements", item: "items", shop: "shops", enemy: "monsters", drop: "monsters", zone: "monsters", music: "jukebox", sound: "jukebox", ally: "allies", skill: "skills" };
// What is still hidden in a game: as it is played, or all of it shown (its settings, for the whole game; each part's own buttons, glEvery). Back to
// the first one, what was revealed by hand is hidden again, and the maps show a save again, not the free one. A part unlocked for good by
// its button (hub/bonus.py unlock) is as if the game had given it: nothing by hand in it, nothing to hide.
const GL_REVEAL = ["achievements", "journal", "maps", "jukebox", "allies", "skills", "items", "shops", "monsters"];
const glOfficial = (tab) => !!(GL.bonus && (GL.bonus.official || {})[tab]);
const glOpenTab = (tab) => unlocked(GL.key, tab) || glOfficial(tab);
// one thing (its key), met or not: its part shown whole by hand, for good or by the game itself (hub/bonus.py opened), or it alone by hand
const glGiven = (tab) => glOfficial(tab) || ((GL.bonus && GL.bonus.opened) || []).includes(tab);
const glOwned = (b) => { const tab = GL_TAB_OF[b.split(".")[0]]; return !GL.bonus || unlocked(GL.key, tab) || glGiven(tab) || unlocked(GL.key, b); };
const glRevealedAll = () => GL_REVEAL.every(glOpenTab);
async function glRevealAll(on) {
  await saveSettings({ unlocked: { ...((APP.settings && APP.settings.unlocked) || {}), [GL.key]: on ? GL_REVEAL : [] } });
  if (!on) glFirstSave();
  glTabs();
}
function glFirstSave() { if (GL.source !== "free") return; const first = glLogs()[0]; GL.source = first ? first.id : null; GL.walkKey = null; GL.opened = null; GL.mapId = null; GL.mapView = null; M4.key = null; }
// What each part holds: [its bonus key, whether the game gave it] (the groups with the monsters: unlocked with them)
const glTabOf = (kind) => (kind === "groups" ? "monsters" : kind);
const GL_THINGS = {
  achievements: () => GL.bonus.achievements.map((a) => ["ach." + a.id, !!(a.done || a.unearned)]),
  journal: () => glJourOf().steps.filter((s) => !s.done && !s.passed).map((s) => ["journal." + s.id, false]),
  maps: () => [["maps", glEndedIn()]],
  jukebox: () => glTracks().map((x) => [jbBonus(x), glPlayed(x)]),
  allies: () => (GL.data.allies || []).map((a) => ["ally." + a.n, alLevel(a.n) != null]).concat(alJobs().map((j) => ["ally.j" + j.n, alJobMine(j)])),
  skills: () => skAll().map((s) => [s.key, skMine(s)]),
  items: () => GL.data.items.map((i) => ["item." + i.n, glItemMine(i)]),
  shops: () => glShops().map((s) => ["shop." + s.id, s.seen]),
  monsters: () => GL.data.models.filter((m) => m.kind === "monsters").flatMap((m) => [["enemy." + m.n, glSeenAs(m, "seen")], ...(m.drop && GL.seen.drops ? [["drop." + m.n, GL.seen.drops.includes(m.n)]] : [])])
    .concat(gpZones().map((z) => ["zone." + z.id, gpSeen(z)])),
};
// of a part: {hidden: what of it is not shown yet (its keys), hand: some of it is shown by its buttons alone, left: some of it is not the game's own yet}
function glVeils(kind) {
  const tab = glTabOf(kind), things = GL.seen && GL.bonus && GL_THINGS[tab] && !glOfficial(tab) ? GL_THINGS[tab]() : [];
  const hidden = things.filter(([b, mine]) => !mine && !(b === "maps" ? unlocked(GL.key, b) : glOwned(b))).map(([b]) => b), hand = things.some(([b, mine]) => (b === "maps" ? !mine && unlocked(GL.key, b) : glByHand(tab, mine, b)));
  return { hidden: new Set(hidden), hand, left: hidden.length > 0 || hand || (tab === "achievements" && things.some(([, mine]) => !mine)) };
}
const glVeilButtons = (v) => (v.hidden.size ? `<button type="button" class="btn small" data-veil="show">${glIcon(GL_EYE_ICON, 15)}${esc(t("bonus.show.all"))}</button>` : "")
  + (v.hand ? `<button type="button" class="btn small" data-veil="hide">${glIcon(GL_NOEYE_ICON, 15)}${esc(t("bonus.hide.all"))}</button>` : "")
  + (v.left ? `<button type="button" class="btn small" data-veil="unlock">${glIcon(GL_OPEN_ICON, 15)}${esc(t("unlock.all"))}</button>` : "");
// A part's own buttons (how): all of it shown, hidden again (what was shown by hand alone), or unlocked for good. What changes goes out, then comes in as it is now.
async function glEvery(kind, how) {
  const tab = glTabOf(kind), root = $("gl-grid"), key = GL.key, hidden = glVeils(kind).hidden;
  if (how === "unlock" && !(await glForGood(tab))) return;
  await glOut(root.querySelectorAll(how === "hide" ? ".glmanual[data-v]" : ":is(.hid, .unmet, .unheard)[data-v]"));
  if (GL.key !== key) return;
  if (how !== "unlock") {
    const all = (APP.settings && APP.settings.unlocked) || {}, rest = (all[key] || []).filter((x) => x !== tab && GL_TAB_OF[x.split(".")[0]] !== tab);
    await saveSettings({ unlocked: { ...all, [key]: how === "show" ? [...rest, tab] : rest } });
  }
  if (how !== "hide") GL.came = hidden;
  const back = tab === "maps" && how === "hide";
  if (back) glFirstSave();
  glTabs(); glCards(back); GL.came = null;
}
// A part unlocked for good (none: the whole game), asked first -> whether it was. What was shown of it by hand is the game's own now.
async function glForGood(tab) {
  const [platform, game] = GL.key.split("/"), names = GL.kind === "settings" || !tab ? [$("gl-title").textContent] : glKinds().filter((k) => glTabOf(k) === tab).map(glTabName);
  if (!(await glSure(`<h2 class="t h2">${esc(t("unlock.all"))}</h2><p>${esc(t("unlock.ask", { what: names.join(", ") }))}</p><p class="muted small">${esc(t("unlock.ask.reset", { reset: t("gl.ach.reset") }))}</p>`, t("unlock.all")))) return false;
  try { GL.bonus = await api("bonus_unlock", { platform, game, tab, lang: LANG }); } catch (e) { toast(e.message, true); return false; }
  const all = (APP.settings && APP.settings.unlocked) || {}, of = (x) => (GL_REVEAL.includes(x) ? x : GL_TAB_OF[x.split(".")[0]]);
  await saveSettings({ unlocked: { ...all, [GL.key]: (all[GL.key] || []).filter((x) => !glOfficial(of(x))) } });
  if (glOfficial("achievements")) await markViewed(GL.key, "achievements", GL.bonus.achievements.map((a) => a.id), GL.viewed);      // (none of them new)
  return true;
}
// What is revealed by hand comes in (.glreveal), and goes out the same way backwards before it is hidden again (.glveil;
// ). GL.came, while a tab is drawn again: a key's beginning (what was revealed), "*" (everything revealed by hand) or the keys
// (data-v) of what was just hidden again; byHand: shown only because it was revealed by hand.
GL.came = null;
const glCame = (b, byHand) => { const c = GL.came; return !!c && (c instanceof Set ? c.has(b) : typeof c === "function" ? c(b, byHand) : b.startsWith(c)); };
async function glOut(els) {
  els = [...els];
  GL.came = new Set(els.map((e) => e.dataset.v).filter(Boolean));
  if (!els.length) return;
  els.forEach((e) => { e.classList.remove("glreveal"); e.classList.add("glveil"); });
  await new Promise((done) => setTimeout(done, 450));     // (.glveil's length)
}
// one thing revealed by hand hidden again: it goes out, comes back hidden (revealed with its whole tab: the others of it stay revealed, one by one)
async function glHide(b) {
  await glOut(document.querySelectorAll(`#gl-grid [data-v="${b}"]`));
  const all = { ...((APP.settings && APP.settings.unlocked) || {}) }, mine = new Set(all[GL.key] || []), tab = GL_TAB_OF[b.split(".")[0]];
  mine.delete(b);
  if (mine.delete(tab)) GL_THINGS[tab]().forEach(([x, its]) => { if (x !== b && !its) mine.add(x); });
  all[GL.key] = [...mine];
  await saveSettings({ unlocked: all });
  GL.came = new Set([b]); glTabs(); glCards(false); GL.came = null;
}
const GL_LOCK_ICON = "M7 10V7a5 5 0 0 1 10 0v3M5 10h14v11H5z", GL_OPEN_ICON = "M7 10V7a5 5 0 0 1 9.6-2M5 10h14v11H5z";
const GL_NOEYE_ICON = "M10.6 5.1A10.5 10.5 0 0 1 12 5c6.4 0 10 7 10 7a18 18 0 0 1-3.2 4M6.5 6.6A17.5 17.5 0 0 0 2 12s3.6 7 10 7a10 10 0 0 0 5.3-1.5M9.9 9.9a3 3 0 0 0 4.2 4.2M3 3l18 18";
// the achievements' points, named after the game and its platform (hub/bonus.py POINTS_NAMES), shown in the development edition alone; their icon (the game's own): its Slime (GL_SLIME: its number, 0 elsewhere), as the game draws it
// (DQ IV, V, VI: the first frame); a star until the game is read
const GL_SLIME = { "mobile/dq5": 222, "mobile/dq6": 15 };
const glPointsName = () => (GL.bonus && GL.bonus.points_name) || "";
function glPointsIcon() {
  const ms = (GL.data && GL.data.models) || [], m = ms.find((x) => x.id === "monster.00") || ms.find((x) => x.kind === "monsters" && x.n === (GL_SLIME[GL.key] || 0));
  if (m && m.atlas && !m._atlas) (m._asked ||= glAtlases({ models: [m] }).then(() => { glScore(); if (GL.kind === "achievements") glCards(false); }));     // (its picture: drawn again with it)
  if (!m || (m.atlas && !m._atlas)) return glIcon(GL_STAR, 15);
  if (!m._icon) {
    const img = glImage({ ...m, at: null, _img: null }, 0), w = img.width;                                   // (without its scenery)
    let [x0, y0, x1, y1] = [w, img.height, -1, -1];
    for (let i = 0; i < w * img.height; i++) if (img.data[4 * i + 3]) { const x = i % w, y = Math.floor(i / w); x0 = Math.min(x0, x); y0 = Math.min(y0, y); x1 = Math.max(x1, x); y1 = Math.max(y1, y); }
    const cv = document.createElement("canvas");
    cv.width = Math.max(1, x1 - x0 + 1); cv.height = Math.max(1, y1 - y0 + 1); cv.getContext("2d").putImageData(img, -x0, -y0);
    m._icon = cv.toDataURL();
  }
  return `<img class="glptsico ok${m.atlas ? " soft" : ""}" src="${m._icon}" alt="">`;     // (shown at once: no fade each time it is drawn again)
}
const GL_STAR = "M12 2.5l2.9 6 6.6.9-4.8 4.6 1.2 6.5L12 17.4 6.1 20.5l1.2-6.5L2.5 9.4l6.6-.9z";
// the score of the game shown, under its version: how far the adventure that went the furthest is, its achievements, its points (every adventure's together)
function glScore() {
  if (!PRD) glSpDraw();
  const el = $("gl-score"), B = GL.bonus;
  if (!el) return;
  const pct = (a, b) => Math.floor(100 * a / b) + " %", J = B && B.furthest, A = B ? B.achievements : [], won = A.filter((a) => a.done).length, nice = (n) => n.toLocaleString(LANG);
  const one = (icon, name, value, title) => `<span title="${esc(title)}">${icon}<span class="muted">${esc(name)}</span> <b>${esc(value)}</b></span>`;
  el.hidden = !A.length;
  const html = !A.length ? "" : (J ? one(lineIcon(TILE_ICONS.journal), t("gl.score.story"), pct(...J), t("gl.score.story.title") + " : " + t("count.of", { n: J[0], all: J[1] })) : "") +
    one(lineIcon(TILE_ICONS.achievements), t("gl.achievements"), `${won}/${A.length} (${pct(won, A.length)})`, t("gl.achievements")) + one(glPointsIcon(), t("gl.score.points"), `${nice(B.earned)}/${nice(B.total)}`, glPointsName());
  if (el.dataset.html !== html) { el.dataset.html = html; el.innerHTML = html; }     // (drawn again only when it changed: no flicker)
}
// The game's whole progression back to zero (from Reset after the tabs, its explanation first): its
// achievements, what playing showed, what was shown by hand, in the hub as in the game.
function glReset() {
  const B = GL.bonus, g = GL.lib && GL.lib.platforms.flatMap((x) => x.games).find((x) => x.key === GL.key);
  if (!B) return;
  const items = ["ach", "seen", "shown"].map((k) => `<li>${esc(t("gl.reset." + k))}</li>`).join("");
  const box = modal(`<h2 class="t h2">${esc(t("gl.ach.reset"))}</h2><p class="muted">${esc(g ? listTitle(g) + " · " + g.edition : "").replace(/ · $/, "")}</p>
    <p>${esc(t("gl.reset.what"))}</p><ul class="resetlist">${items}</ul>
    <p class="muted small">${esc(t("gl.reset.keep"))}</p><p class="resetwarn"><b>${esc(t("gl.reset.warn"))}</b></p>`, "ask reset");
  const close = box.querySelector("[data-close]"), ok = document.createElement("button");
  ok.type = "button"; ok.className = "btn btn-a danger"; ok.innerHTML = key("A") + esc(t("gl.reset"));
  close.innerHTML = key("B") + esc(t("cancel"));
  close.after(ok); close.focus(); ok.disabled = true; ok.classList.add("fillwait");
  setTimeout(() => { ok.disabled = false; ok.classList.remove("fillwait"); }, 3000);     // (confirmable after 3 seconds; 12-17: the button filling meanwhile)
  ok.onclick = async () => {
    box.remove();
    const [platform, game] = GL.key.split("/");
    try {
      GL.bonus = await api("bonus_reset", { platform, game, lang: LANG });
      [GL.seen, GL.viewed] = await Promise.all([api("progress_seen", { platform, game }), api("progress_viewed", { platform, game })]);
      if (JB.key === GL.key) { JB.seen = GL.seen; JB.viewed = GL.viewed; }
      const all = { ...((APP.settings && APP.settings.unlocked) || {}) };
      if (all[GL.key]) { delete all[GL.key]; await saveSettings({ unlocked: all }); }
      toast(t("gl.ach.reset.done"));
    } catch (e) { toast(e.message, true); return; }
    glTabs(); glCards(false);
  };
}
// a question in a small window -> whether its answer is yes (the button named `yes`)
function glSure(html, yes) {
  return new Promise((done) => {
    const box = modal(html, "ask"), close = box.querySelector("[data-close]"), ok = document.createElement("button");
    const answer = (x) => { box.remove(); done(x); };
    ok.type = "button"; ok.className = "btn btn-a"; ok.innerHTML = key("A") + esc(yes);
    close.innerHTML = key("B") + esc(t("cancel"));
    close.after(ok); ok.focus();
    ok.onclick = () => answer(true); close.onclick = () => answer(false);
    box.onclick = (ev) => { if (ev.target === box) answer(false); };
  });
}
// one thing shown by hand: it goes out first, then comes in as it is
async function glUnveil(b) {
  await glOut(document.querySelectorAll(`#gl-grid [data-v="${b}"]`));
  await setUnlocked(GL.key, b, true); GL.came = new Set([b]); glTabs(); glCards(false); GL.came = null;
}
// The achievements (the port's, hub/bonus.py), a medal each, by section, beside the one chosen: its text, when it was obtained, its points, those counted as they go (every
// enemy, every item); the new ones marked until seen here. Four looks: obtained (gold), obtained in an adventure where a cheat was used (dashed, no points, its points still to
// win), known not obtained (an empty trophy), hidden (a lock: until the game is finished once, its text to show by hand).
const GL_TROPHY = `<svg viewBox="0 0 24 24" aria-hidden="true"><path class="cup" d="M7 4h10v5a5 5 0 0 1-10 0z"/><path d="M7 4h10v5a5 5 0 0 1-10 0V4zM17 5h3v2a3 3 0 0 1-3 3M7 5H4v2a3 3 0 0 0 3 3M12 14v4M8 21h8M9 18h6" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>`;
function glAchievements(fresh) {
  const box = $("gl-grid"), B = GL.bonus, all = B.achievements;
  box.onwheel = box.onpointerdown = box.onpointermove = box.onpointerup = box.onpointercancel = box.ondblclick = null;
  box.style.backgroundImage = "";
  const viewed = new Set((GL.viewed && GL.viewed.achievements) || []), key = (a) => "ach." + a.id;
  const look = (a) => (a.done ? "done" : a.unearned ? "free" : glOwned(key(a)) ? "todo" : "hid"), hand = (a) => look(a) === "todo" && glByHand("achievements", false, key(a));
  const icon = (a, big = 1) => { const n = all.indexOf(a);     // (its picture on the game's sheet: hub/medals.py)
    return `<span class="glmedi" aria-hidden="true" style="--big:${big}${B.medals && look(a) !== "hid" ? `;--col:${n % 16};--row:${n >> 4}" data-pic` : '"'}>${look(a) === "hid" ? glIcon(GL_LOCK_ICON, 24) : B.medals ? "" : GL_TROPHY}</span>`; };
  const medal = (a) => { const fresh_ = a.done && !viewed.has(a.id);
    return `<li><button type="button" class="glmed ${look(a)}${fresh_ ? " fresh" : ""}${hand(a) ? " glmanual" : ""}${glCame(key(a), hand(a)) ? " glreveal" : ""}" data-v="${esc(key(a))}" title="${esc(a.name)}">${icon(a)}<span class="glmedn">${esc(a.name)}</span>${newDot(fresh_)}</button></li>`; };
  const sheet = (a) => { const l = look(a), press = l === "hid" ? glPress(true, t("bonus.unveil"), a.name) : hand(a) ? glPress(false, t("bonus.hide"), a.name) : "", done = all.filter((x) => x.done).length;
    const when = a.done ? t("gl.ach.got", { date: new Date(a.done * 1000).toLocaleDateString(LANG, { dateStyle: "long" }) }) : a.unearned ? t("gl.ach.unearned") : "";
    return `<article class="glachone panel ${l}${press ? " glclick" : ""}${hand(a) ? " glmanual" : ""}" data-v="${esc(key(a))}">${press}${icon(a, 2)}<div><h3 aria-level="2">${esc(a.name)}</h3><p>${l === "hid" ? `<span class="mystery">${GL_UNKNOWN}</span>` : esc(a.desc)}</p>${
      when ? `<p class="muted small">${esc(when)}</p>` : ""}<p class="glachpts">${glPointsIcon()}${a.points} ${esc(glPointsName())}</p>${a.progress && !a.done ? glShare("", ...a.progress) : ""}</div>
      ${glShare(t("gl.achievements"), done, all.length)}<button type="button" class="btn icon ghost small glachshut" title="${esc(t("close"))}" aria-label="${esc(t("close"))}">✕</button></article>`; };
  // by section (hub/bonus.py "section", the ports' SECTIONS), each with what is done of it
  const head = (s) => { const [k, n] = s.split("_"); return t("gl.ach.s." + k, { n }); };
  box.innerHTML = `<div class="glachs" style="--s:${96 * Math.max(1, Math.round(0.8 * (devicePixelRatio || 1))) / (devicePixelRatio || 1)}px${B.medals ? `;--sheet:url('${B.medals}')` : ""}"><div class="glcol">${[...new Set(all.map((a) => a.section))].map((s) => {
    const of = all.filter((a) => a.section === s), shown = of.filter((a) => glShows(a.done || a.unearned)), done = of.filter((a) => a.done).length;
    return shown.length ? `<section class="glachsec panel"><h3 aria-level="2">${esc(head(s))}<span class="jcount">${done}/${of.length}</span>${glBar(done, of.length)}</h3><ul class="glmeds">${shown.map(medal).join("")}</ul></section>` : "";
  }).join("")}</div><div class="glachat"></div></div>`;
  const cols = box.querySelector(".glcol"), at = box.querySelector(".glachat"), medals = [...cols.querySelectorAll(".glmed")];
  const show = (a) => {
    const way = medals.findIndex((m) => m.dataset.v === key(a)) - medals.findIndex((m) => m.getAttribute("aria-pressed") === "true");
    GL.ach = { key: GL.key, id: a.id };
    medals.forEach((m) => m.setAttribute("aria-pressed", m.dataset.v === key(a)));
    const one = swap(at, sheet(a));
    one.onclick = (ev) => { if (ev.target.closest(".glachshut")) { at.innerHTML = ""; return; } if (look(a) === "hid") glUnveil(key(a)); else if (hand(a)) glHide(key(a)); };
  };
  medals.forEach((m) => (m.onclick = () => show(all.find((a) => key(a) === m.dataset.v))));
  const of = medals.map((m) => all.find((a) => key(a) === m.dataset.v)), kept = GL.ach && GL.ach.key === GL.key && of.find((a) => a.id === GL.ach.id);
  if (of.length) show(kept || of.reduce((x, a) => ((a.done || 0) > (x.done || 0) ? a : x)));      // (at first the last one obtained)
  arrowList(cols, ".glmed", (m) => m.click(), "grid");
  const unseen = all.filter((a) => a.done && !viewed.has(a.id)).map((a) => a.id);
  if (unseen.length) {                                       // (seen now: their mark stays until the tab is left)
    const [platform, game] = GL.key.split("/");
    api("progress_view", { platform, game, kind: "achievements", ids: unseen }).then((v) => { GL.viewed = v; glTabs(); }).catch(() => {});
  }
}
// how much of something is done: a bar, its words and its count above it
const glBar = (n, of) => `<i class="glbar" style="--w:${(100 * n / of).toFixed(1)}%"></i>`;
const glShare = (what, n, of) => `<div class="glshare"><span>${esc(what)}</span><span class="jcount">${n.toLocaleString(LANG)}/${of.toLocaleString(LANG)}</span>${glBar(n, of)}</div>`;

// What a click on a card does (show it or hide it again), told in its corner by an eye and its word: a button over the whole card, for the keyboard, the
// gamepad and the screen readers too; `small`: its corner alone, the eye without its word.
const glPress = (show, word, name, small) => `<button type="button" class="glpress${small ? " alone" : ""}" aria-label="${esc(word + " : " + name)}"${small ? ` title="${esc(word)}"` : ""}><span class="glshow" aria-hidden="true">${glIcon(show ? GL_EYE_ICON : GL_NOEYE_ICON, 15)}${small ? "" : esc(word)}</span></button>`;

// a speedrun's time (the Play tab's best times: library.js): h:mm:ss.d
function glClock(sec) {
  const s = Math.max(0, sec), whole = Math.floor(s), h = Math.floor(whole / 3600), m = Math.floor(whole / 60) % 60, r = whole % 60;
  const two = (n) => String(n).padStart(2, "0");
  return `${h ? `${h}:${two(m)}` : m}:${two(r)}.${Math.floor(s * 10) % 10}`;
}

// The journal (hub/bonus.py journal): an adventure's (the one played last, or the one chosen: its menu, kept in this browser), its steps on a line, the newest at the top,
// chapter by chapter, the chapters and how far each one is at its left; its texts gl.journal.<step> (done) and gl.journal.<step>.do (DQ IV's: gl.journal.dq4.*), the game's
// names in them (one not read, the game's files missing: "…"; DQ IV's items in lower case: a text begins with a capital).
// (the steps still to do from the next one on, in order: those revealed one after another (shown), and the one to reveal after them (next: its key))
const glJourOf = () => (GL.jour && GL.jour.key === GL.key && GL.jour.data) || (GL.bonus && GL.bonus.journal);      // (the adventure chosen's: glJournal)
function glJourChain(J = glJourOf()) {
  if (!J || !J.next) return { shown: [], next: null };
  const todo = J.steps.slice(J.steps.findIndex((s) => s.id === J.next)).filter((s) => !s.done && !s.passed), n = todo.findIndex((s) => !glOwned("journal." + s.id));
  return { shown: n < 0 ? todo : todo.slice(0, n), next: n < 0 ? null : "journal." + todo[n].id };
}
const glJourText = (k) => { const s = t(`${GL.bonus.journal_texts}.${k}`, GL.bonus.names).replace(/\{b\d{7}#\d+\}/g, "…"); return s[0].toUpperCase() + s.slice(1); };
async function glJournal(fresh) {
  const box = $("gl-grid"), key = GL.key, want = store("hub.gallery.journal." + key);
  const list = glLogs();
  let J = GL.bonus.journal;
  if (want && want !== J.adventure && list.some((a) => a.id === want)) {
    const [platform, game] = key.split("/");
    J = await api("bonus_journal", { platform, game, adventure: want }).catch((e) => { toast(e.message, true); return J; });
    if (GL.key !== key || GL.kind !== "journal") return;
  }
  const was = GL.jour && GL.jour.key === key ? GL.jour.data : null;
  GL.jour = J === GL.bonus.journal ? null : { key, data: J };
  if (JSON.stringify(was) !== JSON.stringify(GL.jour && GL.jour.data)) glTabs();
  box.onwheel = box.onpointerdown = box.onpointermove = box.onpointerup = box.onpointercancel = box.ondblclick = null;
  box.style.backgroundImage = "";
  const opt = (a) => `<option value="${esc(a.id)}"${a.id === J.adventure ? " selected" : ""}>${esc(glLogName(a))}</option>`;
  const menu = list.length > 1 || (list.length && !list.some((a) => a.id === J.adventure))
    ? `<select class="sel gljouradv" aria-label="${esc(t("gl.source"))}" title="${esc(t("gl.source"))}">${list.some((a) => a.id === J.adventure) ? "" : `<option selected disabled>…</option>`}${list.map(opt).join("")}</select>` : "";
  const adv = list.find((a) => a.id === J.adventure);
  const who = menu ? "" : !J.adventure ? t("gl.journal.none") : adv ? glLogName(adv) : "";
  $("gl-adv").innerHTML = menu || (who ? `<span class="muted small">${esc(who)}</span>` : "");
  // (each step its number in the journal, and when it was done once the port noted it; a click on the step to reveal reveals it; the last one revealed by hand: a button hides it again)
  const C = glJourChain(J), last = C.shown[C.shown.length - 1], of = (s) => "journal." + s.id;
  const label = (s) => t("gl.journal.step", { n: J.steps.indexOf(s) + 1 }) + (s.at == null ? "" : " · " + new Date(s.at * 1000).toLocaleString(LANG, { dateStyle: "short", timeStyle: "short" }));
  const next = (s) => (s.id === J.next ? `<span class="muted small">${esc(t("gl.journal.next"))}</span>` : "");
  const row = (s) => {
    const b = of(s), hand = glByHand("journal", false, b), hide = hand && s === last;
    return s.done ? `<li><span>${esc(glJourText(s.id))}</span><span class="muted small">${esc(label(s))}</span></li>`
      : b === C.next ? `<li class="glnext hid${glCame(b) || GL.came ? " glreveal" : ""}" data-v="${esc(b)}">${glPress(true, t("bonus.unveil"), label(s))}<span>${next(s)}<b>${esc(label(s))} · <span class="mystery">${GL_UNKNOWN}</span></b></span></li>`
      : `<li class="glnext${hand ? " glmanual" : ""}${glCame(b, true) ? " glreveal" : ""}" data-v="${esc(b)}">${hide ? glPress(false, t("bonus.hide"), label(s), true) : ""}<span>${next(s)}<b>${esc(glJourText(s.id + ".do"))}</b></span><span class="muted small">${esc(label(s))}</span></li>`;
  };
  const chapters = [...new Set(J.steps.map((s) => s.ch))], now = (J.steps.find((s) => s.id === J.next) || J.steps[J.steps.length - 1]).ch, count = (all) => [all.filter((s) => s.done).length, all.length], part = (c) => J.steps.filter((s) => s.ch === c);
  const section = (c) => {
    const all = part(c), rows = [...all.filter((s) => C.shown.includes(s) || of(s) === C.next).reverse(), ...all.filter((s) => s.done).sort((a, b) => (b.at || 0) - (a.at || 0) || all.indexOf(b) - all.indexOf(a))];      // (the newest first, the undated last)
    const left = rows.length ? 0 : all.filter((s) => !s.done && !s.passed).length;
    return `<section class="gljsec${left ? " todo" : ""}" data-ch="${c}">${c ? `<h3 aria-level="2"><span class="gljnum" aria-hidden="true">${c}</span>${esc(m4ChapterName(c))}<span class="jcount">${count(all).join("/")}</span></h3>` : ""}${
      rows.length ? `<ol class="gljour">${rows.map(row).join("")}</ol>` : left ? `<p class="muted">${glIcon(GL_LOCK_ICON, 16)}${esc(t("gl.journal.left", { n: left }))}</p>` : ""}</section>`;
  };
  box.innerHTML = `<div class="glj${chapters.length > 1 ? "" : " one"}">${chapters.length > 1 ? `<nav class="gljidx" aria-label="${esc(t("gl.journal"))}">${chapters.map((c) =>
    `<button type="button" data-ch="${c}"${c === now ? ' aria-current="true"' : ""}>${glShare(m4ChapterName(c), ...count(part(c)))}</button>`).join("")}</nav>` : ""}<div>${
    J.next ? "" : `<p>${esc(t("gl.journal.end"))}</p>`}<div class="glcol">${chapters.reverse().map(section).join("")}</div></div></div>`;
  box.querySelectorAll(".gljidx button").forEach((b) => (b.onclick = () => box.querySelector(`.gljsec[data-ch="${b.dataset.ch}"]`).scrollIntoView({ block: "start", behavior: noMotion() ? "auto" : "smooth" })));
  if (chapters.length > 1) arrowList(box.querySelector(".gljidx"), "button");
  box.querySelectorAll(".gljour .glpress").forEach((b) => { const v = b.closest("li").dataset.v; b.onclick = () => (v === C.next ? glUnveil(v) : glHide(v)); });
  const pick = $("gl-adv").querySelector("select");
  if (pick) pick.onchange = () => { store("hub.gallery.journal." + key, pick.value); glJournal(false); };
}
