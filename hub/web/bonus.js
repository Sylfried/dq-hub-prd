// The Bonus: points and purchases, what is revealed by hand, achievements, journal.
"use strict";

// --- Bonus's points (hub/bonus.py): the game's achievements give them, its bonuses cost them, all of
// the first paying for all of the second. Named after the game and its platform (hub/bonus.py POINTS_NAMES):
// DW1N (Dragon Warrior, NES), DQ1F (Dragon Quest, Famicom), DQ4M (Dragon Quest IV, mobile). What playing opens stays free;
// the hub's "Unlock everything" opens the bonuses too. ---
const GL_BONUS_OF = { tiles: "designer", quiz: "quiz", maps: "maps", jukebox: "jukebox", items: "glossary", shops: "glossary", monsters: "glossary", groups: "glossary" };
const glPointsName = () => (GL.bonus && GL.bonus.points_name) || "";
// a bonus's tab (unlocked: all of that tab open), the tabs that something unlocks
const GL_TAB_OF = { designer: "tiles", glossary: "monsters", jukebox: "jukebox", tile: "tiles", char: "tiles", maps: "maps", journal: "journal",
  map: "maps", enemy: "monsters", item: "items", shop: "shops", zone: "monsters", drop: "monsters", music: "jukebox", sound: "jukebox", quiz: "quiz", ach: "achievements" };
// what is not open yet says it is to buy: its tooltip, then its price; an achievement and a
// journal's step "revealed"
const glBuyLabel = (b) => (PRD ? t("bonus.unveil") : t(/^(ach|journal)\./.test(b) ? "bonus.reveal" : "bonus.buy", { price: GL.bonus.prices[b], p: glPointsName() }));
// its tag (what is to buy told apart at a glance from what is open): a lock and its price where what is
// open shows its own facts; greyed while the points left do not pay it
const glTag = (b) => (GL.bonus && GL.bonus.prices[b] ? `<span class="gltag${GL.bonus.left < GL.bonus.prices[b] ? " short" : ""}">${glIcon(GL_LOCK_ICON, 12)}${esc(GL.bonus.prices[b] + " " + glPointsName())}</span>` : "");
const glBuyHint = (b, what) => (GL.bonus && GL.bonus.prices[b] ? what + "\n" + glBuyLabel(b) : what);
// What is still hidden in a game: as it is played, or all of it shown (its settings, for the whole game; each part's own buttons, glEvery). Back to
// the first one, what was revealed by hand is hidden again, and the maps show a save again, not the free one. A part unlocked for good by
// its button (hub/bonus.py unlock) is as if the game had given it: nothing by hand in it, nothing to hide.
const GL_REVEAL = ["achievements", "journal", "maps", "jukebox", "items", "shops", "monsters", ...(PRD ? [] : ["tiles", "quiz"])];
const GL_FOR_GOOD = GL_REVEAL.slice(0, 7);
const glOfficial = (tab) => !!(GL.bonus && (GL.bonus.official || {})[tab]);
const glOpenTab = (tab) => unlocked(GL.key, tab) || glOfficial(tab);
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
// one thing revealed by hand hidden again: it goes out, comes back hidden; `rest`: what stays revealed when it was revealed with its whole tab
async function glHide(b, rest) {
  await glOut(document.querySelectorAll(`#gl-grid [data-v="${b}"]`));
  const all = { ...((APP.settings && APP.settings.unlocked) || {}) }, mine = new Set(all[GL.key] || []), tab = GL_TAB_OF[b.split(".")[0]];
  mine.delete(b);
  if (mine.delete(tab)) rest.filter((x) => x !== b).forEach((x) => mine.add(x));
  all[GL.key] = [...mine];
  await saveSettings({ unlocked: all });
  GL.came = new Set([b]); glTabs(); glCards(false); GL.came = null;
}
const glOwned = (b) => GL.peek === b || glOpenTab(GL_TAB_OF[b.split(".")[0]]) || unlocked(GL.key, b) || !GL.bonus || !(b in GL.bonus.prices) || !!GL.bonus.bought[b] || (GL.bonus.free || []).includes(b);   // (no price: not for sale, open: DQ IV's tabs)
// (a map not explored, an achievement hidden: not named; once bought, named as it is shown)
function glBonusName(b, named) {
  const [kind, n] = b.split("."), D = GL.data || {};
  if (kind === "journal") return !n ? t("bonus.journal") : named ? glJourText(n) : t("bonus.journal.step");
  if (kind === "quiz" && n) return t("gl.quiz." + n);
  if (!named) return t("bonus." + (GL_FREE.has(kind) ? kind : b));     // (one of many: what it is, not which)
  const model = (kind === "enemy" || kind === "map") && (D.models || []).find((x) => x.kind === (kind === "map" ? "maps" : "monsters") && String(x.n) === n);   // (a map: DQ IV's)
  const map = kind === "map" && D.maps && glMapByNumber(+n);
  const track = (kind === "music" || kind === "sound") && GL.tracks && typeof jbBonus === "function" && GL.tracks.list.find((x) => jbBonus(x) === b);
  const ach = kind === "ach" && GL.bonus && GL.bonus.achievements.find((x) => x.id === n);
  const of = kind === "drop" && (D.models || []).find((x) => (x.kind === "monsters" || x.kind === "forms") && String(x.n) === n);    // (a monster's drop: its item)
  const item = GL.data && (kind === "item" ? glItemOf(+n) : of && of.drop && glItemOf(of.drop));
  return model ? glName(model) : map ? glMapName(map) : track ? jbName(track, GL.key) : ach ? ach.name : item && item.name ? item.name : glBonusName(b, false);
}
const GL_LOCK_ICON = "M7 10V7a5 5 0 0 1 10 0v3M5 10h14v11H5z", GL_OPEN_ICON = "M7 10V7a5 5 0 0 1 9.6-2M5 10h14v11H5z";
const GL_NOEYE_ICON = "M10.6 5.1A10.5 10.5 0 0 1 12 5c6.4 0 10 7 10 7a18 18 0 0 1-3.2 4M6.5 6.6A17.5 17.5 0 0 0 2 12s3.6 7 10 7a10 10 0 0 0 5.3-1.5M9.9 9.9a3 3 0 0 0 4.2 4.2M3 3l18 18";
// the points' icon (the game's own): its first monster, the slime, as the game draws it (DQ IV: the first
// frame); a star until the game is read
function glPointsIcon() {
  const ms = (GL.data && GL.data.models) || [], m = ms.find((x) => x.id === "monster.00") || ms.find((x) => x.kind === "monsters" && x.n === 0);
  if (m && m.atlas && !m._atlas) (m._asked ||= glAtlases({ models: [m] }).then(() => { glPoints(); if (GL.kind === "achievements") glCards(false); }));     // (its picture: drawn again with it)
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
function glPoints() {
  if (PRD) return;                                          // (the published edition: no points)
  glSpDraw();
  const el = $("gl-points"), B = GL.bonus, g = GL.games && GL.games.find((x) => x.key === GL.key);
  if (!el) return;
  el.hidden = !B && !(g && g.ready);                        // (a game with points: always there, "…" while they are read)
  if (!B) { el.dataset.html = ""; el.innerHTML = `${glPointsIcon()}<b>…</b>`; el.title = ""; return; }
  const html = `${glPointsIcon()}<b>${B.left}</b> ${esc(glPointsName())}`;
  if (el.dataset.html !== html) { el.dataset.html = html; el.innerHTML = html; }     // (drawn again only when it changed: no flicker)
  el.title = tx("bonus.points.title", { earned: B.earned, spent: B.spent, p: glPointsName() });
  el.onclick = glHistory;
}
// The points' history (clicking them): what gave them and what they paid, when, the newest first
// (hub/bonus.py history; before it was kept: what each came to, undated)
async function glHistory() {
  const [platform, game] = GL.key.split("/"), p = glPointsName();
  let h;
  try { h = await api("bonus_history", { platform, game, lang: LANG }); } catch (e) { toast(e.message, true); return; }
  const when = (at) => (at == null ? t("hist.before") : new Date(at * 1000).toLocaleString(LANG, { dateStyle: "short", timeStyle: "short" }));
  const ach = (id) => ((GL.bonus && GL.bonus.achievements.find((a) => a.id === id)) || {}).name || id;
  const what = (e) => (e.kind === "ach" ? t("hist.ach", { name: ach(e.id) }) : e.kind === "buy" ? t("hist.buy", { name: glBonusName(e.id, true) }) : t("hist." + e.kind));
  const rows = h.entries.map((e) => `<tr><td class="muted small">${esc(when(e.at))}</td><td>${esc(what(e))}</td><td class="hpts${e.points < 0 ? " minus" : ""}">${e.points > 0 ? "+" : ""}${e.points}</td></tr>`).join("");
  modal(`<h2 class="t h2">${esc(t("hist.title"))}</h2><p class="muted">${esc(tx("hist.sum", { earned: h.earned, spent: h.spent, left: h.left, p }))}</p>
    ${rows ? `<div class="histbox"><table class="simple hist">${rows}</table></div>` : `<p class="muted">${esc(t("hist.none"))}</p>`}`, "wide");
}
// The game's whole progression back to zero (from Reset after the tabs, its explanation first): its
// achievements and points, what they bought, what playing unlocked, the tabs opened by hand, in the hub as in the game.
function glReset() {
  const B = GL.bonus, p = glPointsName(), g = GL.lib && GL.lib.platforms.flatMap((x) => x.games).find((x) => x.key === GL.key);
  if (!B) return;
  const items = (PRD ? ["ach", "seen", "shown"] : ["ach", "points", "seen", "open"]).map((k) => `<li>${esc(t("gl.reset." + k, { p, all: t("reveal.all") }))}</li>`).join("");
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
// (then: once bought, before the tab is drawn again; always asked first: what it is, the points
// now, its price, the points left, and whether playing opens it too: the GL_FREE kinds; in a small square window, his
// request the same evening)
const GL_FREE = new Set(["map", "enemy", "item", "shop", "zone", "drop", "music", "sound", "tile", "char", "ach"]);
function glAsk(b) {
  const B = GL.bonus, price = B.prices[b], p = glPointsName();
  return glSure(`<h2 class="t h2">${esc(glBonusName(b))}</h2>
      <p>${esc(t("bonus.ask.points", { n: B.left, p }))}<br>${esc(t("bonus.ask.price", { price, p }))}<br><b>${esc(t("bonus.ask.left", { n: B.left - price, p }))}</b></p>
      ${GL_FREE.has(b.split(".")[0]) ? `<p class="muted small">${esc(t("bonus.ask.free"))}</p>` : ""}`, glBuyLabel(b));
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
async function glBuy(b, then) {
  const B = GL.bonus, price = B.prices[b], name = glBonusName(b), p = glPointsName();
  if (PRD) {                                                 // (the published edition: nothing to buy, an achievement or a journal's step revealed at once)
    if (/^(ach|journal|enemy|item|shop|zone|music|sound)\./.test(b)) {
      await glOut(document.querySelectorAll(`#gl-grid [data-v="${b}"]`));     // (what changes goes out first, as when hidden again)
      await setUnlocked(GL.key, b, true); GL.came = new Set([b]); if (then) then(); glTabs(); glCards(false); GL.came = null;
    }
    return;
  }
  if (B.left < price) { toast(t("bonus.short", { n: price - B.left, p, name }), true); return; }
  if (!(await glAsk(b))) return;
  const [platform, game] = GL.key.split("/");
  try {
    GL.bonus = await api("bonus_buy", { platform, game, lang: LANG, bonus: b });
    toast(t("bonus.bought", { name: glBonusName(b, true) }));
  } catch (e) { toast(e.message, true); return; }
  if (then) then();
  glTabs(); glCards(false);
}
// what a bonus not bought shows: its name, what it is, its price, the points left
function glShopCard(b) {
  const B = GL.bonus, price = B.prices[b], p = glPointsName(), can = B.left >= price;
  return `<div class="glshop panel"><div class="glshopicon">${glIcon(GL_LOCK_ICON, 30)}</div>
    <h3>${esc(glBonusName(b))}</h3><p class="muted">${esc(t("bonus." + b.split(".")[0] + ".desc"))}</p>
    <button type="button" class="btn btn-a glbuy" data-b="${esc(b)}"${can ? "" : " aria-disabled=\"true\""}>${esc(glBuyLabel(b))}</button>
    <p class="muted small">${esc(can ? t("bonus.left", { n: B.left, p }) : t("bonus.short", { n: price - B.left, p, name: glBonusName(b) }))}</p></div>`;
}
const glShopBar = (b, named = true, desc = "bonus." + b.split(".")[0] + ".desc") => `<div class="glshopbar${named ? "" : " inline"}">${glIcon(GL_LOCK_ICON, 16)}<span>${named ? esc(glBonusName(b)) + " · " : ""}${esc(t(desc))}</span><button type="button" class="btn small glbuy" data-b="${esc(b)}">${esc(glBuyLabel(b))}</button></div>`;
const glShopBind = (box) => box.querySelectorAll(".glbuy").forEach((x) => (x.onclick = (ev) => { ev.stopPropagation(); glBuy(x.dataset.b); }));

// The achievements (the port's, hub/bonus.py): done or not, their points, those counted as they go (every enemy, every
// item); the new ones marked until seen here; one obtained in an adventure where a cheat was used: dashed, no points,
// its points still to win; until the game is finished once, the name and text of those not obtained hidden, each one's
// to buy for half its points (hub/bonus.py "ach.<id>"). (The progression's reset: Reset after the tabs.)
const GL_TROPHY = `<svg width="20" height="20" viewBox="0 0 24 24" aria-hidden="true"><path class="cup" d="M7 4h10v5a5 5 0 0 1-10 0z"/><path class="frame" d="M7 4h10v5a5 5 0 0 1-10 0V4zM17 5h3v2a3 3 0 0 1-3 3M7 5H4v2a3 3 0 0 0 3 3M12 14v4M8 21h8M9 18h6" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>`;
function glAchievements(fresh) {
  const box = $("gl-grid"), B = GL.bonus, p = glPointsName();
  box.onwheel = box.onpointerdown = box.onpointermove = box.onpointerup = box.onpointercancel = box.ondblclick = null;
  box.style.backgroundImage = "";
  const viewed = new Set((GL.viewed && GL.viewed.achievements) || []);      // (no summary above: no limit to the points any more)
  const date = (s) => new Date(s * 1000).toLocaleDateString(LANG);
  const card = (a) => {
      const fresh_ = a.done && !viewed.has(a.id), bar = a.progress && !a.done ? `<span class="pbar"><i style="width:${(100 * a.progress[0] / a.progress[1]).toFixed(1)}%"></i></span><span class="muted small">${a.progress[0]}/${a.progress[1]}</span>` : "";
      // four looks: hidden (a lock, "???"), known not obtained (an empty trophy, greyed), obtained without
      // points (a cheat: the trophy half filled, dashed, "no points"), obtained (the trophy filled, in the accent)
      const b = "ach." + a.id, got = a.done || a.unearned, hidden = !got && !glOwned(b);
      const look = a.done ? "done" : a.unearned ? "free" : hidden ? "hid" : "todo";
      const byHand = PRD && look === "todo" && !(B.free || []).includes(b);     // (revealed in the hub: hidden again by its button)
      const click = PRD && (look === "hid" || byHand) ? ` data-click="${look === "hid" ? "show" : "hide"}" title="${esc(t(look === "hid" ? "bonus.unveil" : "bonus.hide"))}"` : "";     // (a click reveals it or hides it again)
      return `<li class="${look === "hid" ? "todo hid" : look}${fresh_ ? " fresh" : ""}${glCame(b, byHand) ? " glreveal" : ""}${byHand ? " glmanual" : ""}" data-v="${esc(b)}"${click}>${click ? glPress(look === "hid", t(look === "hid" ? "bonus.unveil" : "bonus.hide"), a.name, true) : ""}<span class="glachicon">${look === "hid" ? glIcon("M7 10V7a5 5 0 0 1 10 0v3M5 10h14v11H5z", 18) : GL_TROPHY}</span>
        <span class="glachtext">${hidden ? `<b${PRD ? "" : ` class="mystery"`}>${esc(PRD ? a.name : "???")}</b>${PRD ? `<span class="muted small mystery">???</span>` : `<span class="glachrow"><button type="button" class="btn small glbuy" data-b="${esc("ach." + a.id)}">${esc(glBuyLabel("ach." + a.id))}</button></span>`}` : `<b>${esc(a.name)}</b><span class="muted small">${esc(a.desc)}</span>`}${bar}</span>
        <span class="glachpts">${PRD ? "" : `<span class="n">${glPointsIcon()}${a.points} ${esc(p)}</span>`}${a.done ? `<span class="muted small">${esc(date(a.done))}</span>` : a.unearned ? `<span class="muted small">${esc(tx("gl.ach.unearned"))}</span>` : ""}</span>${fresh_ ? newBadge() : ""}</li>`;
    };
  // by section (hub/bonus.py "section", the ports' SECTIONS), each with what is done of it
  const name = (s) => { const [k, n] = s.split("_"); return t("gl.ach.s." + k, { n }); };
  box.innerHTML = [...new Set(B.achievements.map((a) => a.section))].map((s) => {
    const all = B.achievements.filter((a) => a.section === s), shown = all.filter((a) => glShows(a.done || a.unearned));
    return shown.length ? `<section class="glachsec"><h3 class="glgroup" aria-level="2">${esc(name(s))}<span class="jcount">${all.filter((a) => a.done).length}/${all.length}</span></h3><ol class="glach">${shown.map(card).join("")}</ol></section>` : "";
  }).join("");
  box.style.removeProperty("--achh");                       // (every card as tall as the tallest, revealed or not)
  box.style.setProperty("--achh", Math.max(0, ...[...box.querySelectorAll(".glach li")].map((li) => li.offsetHeight)) + "px");
  glShopBind(box);
  box.querySelectorAll(".glach li[data-click]").forEach((li) => (li.onclick = () => (li.dataset.click === "show" ? glBuy(li.dataset.v) : glHide(li.dataset.v, B.achievements.map((a) => "ach." + a.id)))));
  const unseen = B.achievements.filter((a) => a.done && !viewed.has(a.id)).map((a) => a.id);
  if (unseen.length) {                                       // (seen now: their mark stays until the tab is left)
    const [platform, game] = GL.key.split("/");
    api("progress_view", { platform, game, kind: "achievements", ids: unseen }).then((v) => { GL.viewed = v; glTabs(); }).catch(() => {});
  }
  if (fresh) animateIn(box, 0);
}

// What a click on a card does (show it or hide it again), told in its corner by an eye and, where there is room, its word: a button over the
// whole card, for the keyboard, the gamepad and the screen readers too.
const glPress = (show, word, name, small) => `<button type="button" class="glpress" aria-label="${esc(word + " : " + name)}"><span class="glshow${small ? " alone" : ""}" aria-hidden="true">${glIcon(show ? GL_EYE_ICON : GL_NOEYE_ICON, 15)}${small ? "" : esc(word)}</span></button>`;

// a speedrun's time (the Play tab's best times: library.js): h:mm:ss.d
function glClock(sec) {
  const s = Math.max(0, sec), whole = Math.floor(s), h = Math.floor(whole / 3600), m = Math.floor(whole / 60) % 60, r = whole % 60;
  const two = (n) => String(n).padStart(2, "0");
  return `${h ? `${h}:${two(m)}` : m}:${two(r)}.${Math.floor(s * 10) % 10}`;
}

// The journal (the walkthrough becomes one; hub/bonus.py journal): an adventure's (the one played
// last, or the one chosen: its menu, kept in this browser), its next step (revealed for its price, bought again for each
// new step) and its history (bought once: the steps done, the newest first, when the port noted it); its texts
// gl.journal.<step> (done) and gl.journal.<step>.do (DQ IV's: gl.journal.dq4.*), the game's names in them (one not
// read, the game's files missing: "…"; DQ IV's items in lower case: a text begins with a capital).
// (the published journal: the steps still to do from the next one on, in order; those revealed by hand one after
// another (shown), and the one to reveal after them (next: its key))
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
  const step = J.next && "journal." + J.next;
  const next = !J.next ? `<p>${esc(t("gl.journal.end"))}</p>`
    : glOwned(step) ? `<p class="glstep">${esc(glJourText(J.next + ".do"))}</p>`
    : glShopBar(step, false, "bonus.journal.step.desc");
  const done = J.steps.filter((s) => s.done).sort((a, b) => (b.at || 0) - (a.at || 0) || J.steps.indexOf(b) - J.steps.indexOf(a));     // (the newest first, the undated last)
  // (each step its number in the journal, and when it was done once the port noted it)
  const label = (s) => t("gl.journal.step", { n: J.steps.indexOf(s) + 1 }) + (s.at == null ? "" : " · " + new Date(s.at * 1000).toLocaleString(LANG, { dateStyle: "short", timeStyle: "short" }));
  const history = !glOwned("journal") ? glShopBar("journal", false)
    : done.length ? `<ol class="gljour">${done.map((s) => `<li><span class="muted small">${esc(label(s))}</span><span>${esc(glJourText(s.id))}</span></li>`).join("")}</ol>`
    : `<p class="muted">${esc(t("gl.journal.empty"))}</p>`;
  // (the published edition: one list, the newest at the top: the step to reveal after those revealed by hand (one
  // after another; the last one hidden again by its button), them, then the steps done, as the adventure goes)
  const C = glJourChain(J), hand = !glOfficial("journal"), last = hand && C.shown[C.shown.length - 1], hid = C.next && J.steps.find((s) => "journal." + s.id === C.next);
  // (a click on the step to reveal reveals it, on the last one revealed hides it again: their tooltips say so)
  const steps = (hid ? [`<li class="glnext hid${glCame(C.next) || GL.came ? " glreveal" : ""}" data-v="${esc(C.next)}" data-click="show" title="${esc(t("bonus.unveil"))}">${glPress(true, t("bonus.unveil"), label(hid))}<span class="muted small">${esc(label(hid))}</span><span class="mystery">${GL_UNKNOWN}</span></li>`] : [])
    .concat(C.shown.slice().reverse().map((s) => { const b = "journal." + s.id; return `<li class="glnext${hand ? " glmanual" : ""}${glCame(b, true) ? " glreveal" : ""}" data-v="${esc(b)}"${
      s === last ? ` data-click="hide" title="${esc(t("bonus.hide"))}"` : ""}>${s === last ? glPress(false, t("bonus.hide"), label(s)) : ""}<span class="muted small">${esc(label(s))}</span><span>${esc(glJourText(s.id + ".do"))}</span></li>`; }))
    .concat(done.map((s) => `<li><span class="muted small">${esc(label(s))}</span><span>${esc(glJourText(s.id))}</span></li>`));
  $("gl-adv").innerHTML = menu || (who ? `<span class="muted small">${esc(who)}</span>` : "");
  box.innerHTML = PRD
    ? (steps.length ? `<ol class="gljour glcards">${steps.join("")}</ol>` : `<p class="muted">${esc(t("gl.journal.empty"))}</p>`) + (J.next ? "" : `<p>${esc(t("gl.journal.end"))}</p>`)
    : `<section class="glsol"><h3>${esc(t("gl.journal.next"))}</h3>${next}</section><section class="glsol"><h3>${esc(t("gl.journal.history"))}</h3>${history}</section>`;
  glShopBind(box);
  box.querySelectorAll(".gljour li[data-click]").forEach((li) => (li.onclick = () => (li.dataset.click === "show" ? glBuy(li.dataset.v) : glHide(li.dataset.v, C.shown.map((s) => "journal." + s.id)))));
  const pick = $("gl-adv").querySelector("select");
  if (pick) pick.onchange = () => { store("hub.gallery.journal." + key, pick.value); glJournal(false); };
  if (fresh) animateIn(box, 0);
}
