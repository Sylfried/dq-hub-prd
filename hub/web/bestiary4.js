// DQ IV's Bestiary (Sylfried, 2026-12-09): its cards and its sheet in the game's own look (its windows, its buttons, its letters, the bar
// of its book of monsters). A monster stands on a scenery where it is met (hub/gallery.py _dq4_places: those only), at the time of
// day chosen (as the game has it: dawn's, the night's); its idle animation plays under the pointer in the list; "Action", as in the
// game's book, plays what it does, one after the other (hub/gallery.py _dq4_actions: its animation, its effect, its sound).
const B4 = { scene: {}, acts: {}, img: {}, form: {} };
const b4Time = () => Math.max(1, Math.min(4, +store("hub.gallery.b4time") || 2));
const b4SceneOf = (m) => (m.scenes || []).find((x) => x.id === B4.scene[m.id]) || (m.scenes || [])[0] || null;
// the time of day a scenery is shown at: the one chosen, else the day (one it lacks: the day's, 2026-12-09), and its picture
const b4TimeOf = (S, time = b4Time()) => (S.times[time] ? time : S.times[2] ? 2 : +Object.keys(S.times)[0]);
const b4Src = (id, time) => { const S = id && GL.data.battle.scenes[id]; return S ? S.times[b4TimeOf(S, time)] : null; };
// (its own name in the game: the battle fought there)
const b4Scenery = (m) => { const x = b4SceneOf(m), name = x && /scene\.(btl\w+)\.jpg/.exec(b4Src(x.id, b4Time()) || ""); return name ? name[1] : null; };
// (the one shown kept until the next one is loaded, then let go: Sylfried, 2026-12-09)
const b4Back = (el, src, then) => {
  el.dataset.want = src || "";
  if (!src) { el.style.backgroundImage = ""; if (then) then(); return; }
  waitFor(picture(src)).then(() => { if (el.dataset.want !== src) return; el.style.backgroundImage = `url("${src}")`; if (then) then(); });
};
const b4Load = (src) => picture(src);
// a look of the mimic: the member of the party it copies (hub/gallery.py DQ4_LOOKS, in DQ4_WEARERS' order: the hero, the heroine...)
const b4LookName = (k) => (GL.data.wearers[k] || {}).name || t(k ? "gl.map4.heroine" : "gl.map4.hero");
// a card of several forms (DQ IV's): the one shown (a boss's phase, the mimic's look; hub/gallery.py _dq4_phases)
// (a monster of two stances, not a boss that changes: one sheet, the actions of both, each by its own form; hub/gallery.py DQ4_CHANGES)
const b4ActionsOf = (m, f) => (!m.battles ? b4Actions(f) : Promise.all(m.forms.map((n) => GL.data.models.find((x) => x.n === n && (x.kind === "forms" || x === m))).filter(Boolean)
  .map((x) => b4Actions(x).then((l) => l.map((a) => ({ ...a, of: x }))))).then((ls) => ls.flat()));
const b4Form = (m) => (m.forms && GL.data.models.find((x) => x.n === B4.form[m.id] && (x.kind === "forms" || x === m))) || m;
// a boss's sheet: its fight's monsters (hub/gallery.py party: the boss first, then its allies), each with its "Action"; a boss's ally that is a boss too has no
// card of its own, its name with the boss's (ally_of; Sylfried, 2026-12-14: the sheet is what its battle shows)
const b4Party = (m) => [...new Set([m.n, ...(m.party || []).map((p) => p.n)])].map((n) => (n === m.n ? m : GL.data.models.find((x) => x.kind === "monsters" && x.n === n))).filter(Boolean);
const b4Title = (m, own = m) => new Intl.ListFormat(document.documentElement.lang || "en", { type: "conjunction" }).format([glName(own), ...b4Party(m).filter((x) => x.ally_of === m.n).map(glName)]);

// where a scenery is: the grounds of the worlds, the places (their names once explored)
function b4Where(m) {
  const names = (m.scenes || []).map((x) => {
    const land = /^btl_(..)(_dk)?$/.exec(x.id), maps = x.at.filter((id) => id && GL.data.maps4 && m4Group(id));
    const out = maps.length ? glHidden(maps.map((id) => (glPlaceSeen(id) ? m4Place(id) : GL_UNKNOWN))) : [];
    if (x.at.includes("") && land) out.unshift(t("gl.scene." + land[1]) + (land[2] ? ` (${t("gl.map4.nadiria")})` : ""));
    return out.join(", ") || GL_UNKNOWN;
  });
  return names.map((n, i) => (names.indexOf(n) === names.lastIndexOf(n) ? n : `${n} (${names.slice(0, i + 1).filter((x) => x === n).length})`));
}

// --- the list ---
function b4Cards(fresh) {
  const box = $("gl-grid"), list = glList();
  box.innerHTML = glArena() + list.map((m, i) => (glMet(m)
    ? `<button type="button" class="glfcard b4card${glNew(m) ? " fresh" : ""}" data-i="${i}" aria-label="${esc(b4Title(m))}"><span class="b4pic"><canvas></canvas></span><span class="b4btn b4name">${esc(b4Title(m))}</span>${glNew(m) ? newBadge() : ""}</button>`
    : `<button type="button" class="glfcard b4card unmet" data-i="${i}" title="${esc(glBuyHint("enemy." + m.n, t("gl.unmet")))}" aria-label="${esc(t("gl.unmet"))}"><span class="b4pic"><canvas></canvas></span><span class="b4btn b4name"><span class="mystery">${GL_UNKNOWN}</span></span>${glTag("enemy." + m.n)}</button>`)).join("");
  glShopBind(box);
  glArenaDraw(box);
  const draw = (b) => {                                       // (a card drawn once in sight: the light sweeping over it until its scenery and its picture are there, 2026-12-09)
    const m = list[+b.dataset.i], cv = b.querySelector("canvas"), met = glMet(m), all = b4Party(m), ready = all.every((x) => !x.atlas || x._atlas), pic = b.querySelector(".b4pic");
    let left = 2;
    const one = () => { if (--left === 0) pic.classList.remove("sk"); };
    pic.classList.add("sk");
    if (ready) { glDraw(cv, m, 0, !met); one(); }
    else glAtlases({ models: all }).then(() => { if (cv.isConnected) { glDraw(cv, m, 0, !met); one(); } });
    b4Back(pic, PRD ? null : b4Src(m.battle, 2), one);     // (the published edition: the monster alone, no scenery)
    if (met || b.querySelector(".glsweep")) return;
    const url = (ready && m._sweep) || glShapeUrl(glImage(m, 0, "mask"), 1);
    if (ready) m._sweep = url;
    cv.insertAdjacentHTML("afterend", glSweep(url));
  };
  if (!PRD) setTimeout(() => b4LiveStart(), 1500);         // (its sheets' battles: the port ready before the first one)
  if (B4.sight) B4.sight.disconnect();
  B4.sight = new IntersectionObserver((seen) => seen.forEach((x) => { if (x.isIntersecting) { B4.sight.unobserve(x.target); draw(x.target); } }), { root: box, rootMargin: "400px" });
  box.querySelectorAll(".b4card").forEach((b) => {
    const m = list[+b.dataset.i];
    B4.sight.observe(b);
    if (!glMet(m)) { b.onclick = () => glBuy("enemy." + m.n); return; }
    if (!PRD) glHoverPlays(b, m);                           // (the published edition: its moves at rest in its sheet alone)
    b.onclick = () => glCardOpen(m, b);
  });
}

// --- the sheet ---
// (d: the next one, the one before, 0 the same in another form)
function b4View(m, from, d) {
  if (d == null) delete B4.form[m.id];                      // (opened from the list: a boss at its first form)
  const old = d != null && GL.room, want = (GL.viewWant = {}), f = b4Form(m);
  // (shown once all of it is there, its actions and its battle in the game too; the list, or the sheet before, kept meanwhile: Sylfried, 2026-12-10, app.js hold)
  holdCorner(1);
  Promise.all([glGameFontReady(), Promise.all(b4Party(m).map((x) => b4ActionsOf(x, x === m ? f : x)))]).finally(() => holdCorner(-1)).then(([, list]) => {
    if (GL.viewWant !== want) return;
    const shade = old ? old.shade : document.createElement("div"), room = old ? old.room : document.createElement("section");
    if (!old) { shade.className = "boxshade holding"; shade.onclick = () => glClose(); room.className = "glfight glview b4view"; room.setAttribute("role", "dialog"); room.onclick = (ev) => { if (ev.target === room) glClose(); }; }
    hold(room, () => b4Build(m, from, d, old, f, list, shade, room)).then(() => {
      shade.classList.remove("holding");
      if (room._enter && GL.room && GL.room.room === room) room._enter();
      room._enter = null;
    });
  });
}
function b4Build(m, from, d, old, f, list, shade, room) {
  {
    const B = GL.data.battle;
    if (old && GL.room === old) { glDrop(old); old.closed(); GL.room = null; } else glClose(true);
    room.setAttribute("aria-label", b4Title(m));
    // (a boss's phase: its own name, stats and drop; the mimic's look: its own picture alone, Sylfried, 2026-12-09)
    const own = m.looks ? m : f, party = b4Party(m), was = old && old.room.querySelector(".b4pic").style.backgroundImage, live = b4LiveCan();
    const many = glList().filter(glMet).length > 1, scenes = PRD ? [] : m.scenes || [], where = b4Where(m), drop = glDropOf(own), buy = !PRD && own.drop && drop === GL_UNKNOWN && !glOwned("drop." + own.n);
    const line = (k, v) => `<dt>${esc(k)}</dt><dd>${esc(v)}</dd>`;
    const pick = (id, label, on) => `<div class="b4pick" data-pick="${id}" role="group" aria-label="${esc(label)}"><span class="b4lbl">${esc(label)}</span><div><button type="button" class="b4arrow" data-d="-1" aria-label="${esc(t("gl.prev"))}"${on ? "" : " disabled"}>${glItemIcon(258)}</button><output></output><button type="button" class="b4arrow" data-d="1" aria-label="${esc(t("gl.next"))}"${on ? "" : " disabled"}>${glItemIcon(259)}</button></div></div>`;
    room.innerHTML = `<div class="b4book" style="--icons:url('${GL.data.icons}')">
      <div class="b4win b4title">${esc(m.forms && !m.looks && !m.battles && own === m ? t("gl.phase.1", { name: b4Title(m) }) : b4Title(m, own))}</div>
      <div class="b4win b4stage"><div class="b4pic"><canvas id="gl-big"></canvas></div></div>
      <div class="b4side"><dl class="b4win b4stats">${glStats().map((k) => line(glStatLabel(k), glEnemyStat(own, k))).join("")}${buy
        ? `<dt>${esc(t("gl.stat.drop"))}</dt><dd><button type="button" class="b4btn b4buy" title="${esc(glBuyHint("drop." + own.n, t("gl.drop.unknown")))}">${GL_UNKNOWN}${glTag("drop." + own.n)}</button></dd>` : line(t("gl.stat.drop"), drop)}</dl>
        <div class="b4win b4picks">${scenes.length > 1 ? pick("scene", t("gl.view.bg"), true) : ""}${PRD ? "" : pick("time", t("gl.view.time"), true)}${m.looks ? pick("look", t("gl.view.look"), true) : ""}</div></div>
      <div class="b4win b4bar">${many ? `<button type="button" class="b4arrow prev" title="${esc(t("gl.prev"))}" aria-label="${esc(t("gl.prev"))}">${glItemIcon(258)}</button>` : ""}
        ${PRD ? "" : party.length > 1 ? `<div class="b4acts" role="group" aria-label="${esc(t("gl.view.action"))}"><span class="b4lbl">${esc(t("gl.view.action"))}</span>${party.map((x, i) => (list[i].length || live ? `<button type="button" class="b4btn b4action" data-i="${i}">${esc(glName(x === m ? own : x))}</button>` : "")).join("")}</div>`
          : list[0].length || live ? `<button type="button" class="b4btn b4action" data-i="0">${esc(t("gl.view.action"))}</button>` : ""}${live ? `<button type="button" class="b4btn b4music" aria-pressed="${b4Music()}">${esc(t("gl.view.music"))}</button>` : ""}${m.forms && !m.looks && !m.battles ? `<button type="button" class="b4btn b4phase">${esc(t("gl.view.phase"))}</button>` : ""}${!PRD && glOwned("battles") ? `<button type="button" class="b4btn b4fight" aria-haspopup="menu">${esc(t("gl.fight.start"))}</button>` : ""}
        ${many ? `<button type="button" class="b4arrow next" title="${esc(t("gl.next"))}" aria-label="${esc(t("gl.next"))}">${glItemIcon(259)}</button>` : ""}<button type="button" class="b4back" title="${esc(t("close"))}" aria-label="${esc(t("close"))}">${glItemIcon(235)}</button></div></div>`;
    if (!old) $("app").append(shade, room);
    const $$ = (q) => room.querySelector(q), cv = $$("#gl-big"), pic = $$(".b4pic"), p = glPlayer(cv, f), act = { i: [], raf: 0 };
    if (was) pic.style.backgroundImage = was;               // (the last one shown until the next one is loaded)
    // (the light sweeping over it until it is shown: the game's own when it can, else its picture, Sylfried, 2026-12-09)
    if (!(B4.keepLive && b4LiveOn())) pic.classList.add("sk");
    const shown = () => { if (!live) pic.classList.remove("sk"); };
    const pics = [f, ...party.filter((x) => x !== m)];
    if (pics.some((x) => x.atlas && !x._atlas)) glAtlases({ models: pics }).then(() => { if (cv.isConnected) { glRest(p); shown(); } });
    const forms = (m.forms || []).map((n) => GL.data.models.find((x) => x.n === n && (x.kind === "forms" || x === m))).filter(Boolean);
    forms.forEach(b4Actions);                               // (its other forms' actions read now: a change of form shown at once)
    const form = (by) => { B4.form[m.id] = forms[(forms.indexOf(f) + by + forms.length) % forms.length].n; b4View(m, null, 0); };
    const scene = () => {
      const x = PRD ? null : b4SceneOf(m), S = x && B.scenes[x.id], times = S ? Object.keys(S.times).length > 1 : false;
      b4Back(pic, x ? b4Src(x.id, b4Time()) : null, () => { if (pics.every((y) => !y.atlas || y._atlas)) shown(); });
      if ($$("[data-pick=scene]")) $$("[data-pick=scene] output").textContent = x ? where[scenes.indexOf(x)] : "--";
      if (S) $$("[data-pick=time] output").textContent = t("gl.map4.time." + b4TimeOf(S));
      if ($$("[data-pick=time]")) $$("[data-pick=time]").hidden = !times;     // (a scenery the same at any time: no choice, 2026-12-09)
      if (m.looks) $$("[data-pick=look] output").textContent = f === m ? glName(m) : b4LookName(f.n - forms[1].n);
      $$(".b4picks").hidden = !room.querySelector(".b4pick:not([hidden])");
    };
    room.querySelectorAll(".b4pick button").forEach((b) => (b.onclick = () => {
      const by = +b.dataset.d, kind = b.closest("[data-pick]").dataset.pick;
      if (kind === "look") { B4.focus = `[data-pick=look] [data-d="${by}"]`; return form(by); }
      if (kind === "time") { const S = B.scenes[b4SceneOf(m).id], ts = Object.keys(S.times).map(Number).sort(); store("hub.gallery.b4time", ts[(ts.indexOf(b4TimeOf(S)) + by + ts.length) % ts.length]); }
      else B4.scene[m.id] = scenes[(scenes.indexOf(b4SceneOf(m)) + by + scenes.length) % scenes.length].id;
      scene();
      if (live) b4LivePlan(m, f);
    }));
    scene();
    if (live) b4Live(m, f, pic);
    // (the next form: in the game, its own change of form when it has one; Sylfried, 2026-12-09)
    // (in the game: asked once the one before is over, the sheet following the game's form once its change is over)
    if ($$(".b4phase")) $$(".b4phase").onclick = () => {
      B4.focus = ".b4phase";
      if (!b4LiveOn()) return form(1);
      const from = forms.find((x) => x.n === B4V.asked) || f, next = forms[(forms.indexOf(from) + 1) % forms.length];
      B4V.asked = next.n; b4LivePost({ do: "phase", to: next.n });
    };
    if ($$(".b4music")) $$(".b4music").onclick = (ev) => { const on = !b4Music(); store("hub.gallery.b4music", on ? "1" : "0"); ev.currentTarget.setAttribute("aria-pressed", on); B4.focus = ".b4music"; b4LivePost({ do: "music", on }); };
    if ($$(".b4buy")) $$(".b4buy").onclick = () => glBuy("drop." + own.n, () => b4View(m, null, 0));
    glRest(p);
    // (its actions, as the game's book plays them: the next one once the last is over)
    const stop = () => { cancelAnimationFrame(act.raf); act.raf = 0; b4LiveLeave(); };
    // (one of the fight's others: its own, by its number in the battle, its stances with it)
    const play = (i = 0) => {
      const x = party[i], l = list[i];
      if (PRD) return;                                      // (the published edition: its moves at rest alone)
      if (b4LiveOn()) b4LivePost(x === m ? { do: "act" } : { do: "act", who: x.n, forms: x.battles ? x.forms : undefined });
      else if (!act.raf && l.length) { const k = act.i[i] || 0; act.i[i] = k + 1; const a = l[k % l.length]; b4Play(cv, a.of || (x === m ? f : x), p, a, act, glLine(f), x === m ? f : x); }
    };
    room.querySelectorAll(".b4action").forEach((b) => (b.onclick = () => play(+b.dataset.i)));
    const swap = (by) => glSwap(by);
    room.querySelectorAll(".b4bar .b4arrow").forEach((b) => (b.onclick = () => swap(b.classList.contains("next") ? 1 : -1)));
    $$(".b4back").onclick = () => glClose();
    const fight = (a) => { if (a) store("hub.gallery.fighter", a.id); glClose(); glPortBattles([m], { duel: true, scenery: b4Scenery(m) }).then((done) => { if (done && GL.kind === "monsters" && !GL.room) glView(m); }); };
    const who = () => {                                       // (the profiles, over the button)
      const was = $$(".b4who");
      if (was) { was.remove(); return; }
      const list = glFighters(), now = glFighterOf();
      if (list.length < 2) return fight(list[0] || null);
      const el = document.createElement("div");
      el.className = "b4win b4who"; el.setAttribute("role", "menu");
      el.innerHTML = list.map((a, i) => `<button type="button" class="b4btn" role="menuitem" data-i="${i}">${esc(glMapLog(a, list))}</button>`).join("");
      $$(".b4fight").after(el);
      el.querySelectorAll("button").forEach((b) => (b.onclick = () => fight(list[+b.dataset.i])));
      el.children[Math.max(0, list.indexOf(now && now.adventure))].focus();
    };
    if ($$(".b4fight")) $$(".b4fight").onclick = who;
    const keyed = (ev) => {
      const menu = $$(".b4who"), el = document.activeElement, mine = el && room.contains(el) && el.tagName === "BUTTON";
      if (ev.key === "Escape") { if (menu) { menu.remove(); $$(".b4fight").focus(); } else glClose(); return true; }
      if (menu && (ev.key === "ArrowUp" || ev.key === "ArrowDown")) { const all = [...menu.children]; all[(all.indexOf(el) + (ev.key === "ArrowDown" ? 1 : all.length - 1)) % all.length].focus(); return true; }
      if (!menu && (ev.key === "ArrowLeft" || ev.key === "ArrowRight") && !(mine && el.closest(".b4pick"))) { if (many) swap(ev.key === "ArrowRight" ? 1 : -1); return true; }
      if (ev.key === " " && !mine) { if (!ev.repeat && GL.room.play) GL.room.play(); return true; }
      return false;
    };
    GL.room = { m, room, shade, main: p, scale: 1, zoom: 1, pan: [0, 0], set: () => {}, play, key: keyed, closed: stop };
    room._enter = () => {                                     // (once shown: from its card, or from the side it came from)
      if (from && $("app").dataset.motion !== "reduced") {
        const a = from.getBoundingClientRect(), b = $$(".b4book").getBoundingClientRect();
        $$(".b4book").animate([{ transform: `translate(${a.left + a.width / 2 - b.left - b.width / 2}px, ${a.top + a.height / 2 - b.top - b.height / 2}px) scale(${Math.min(a.width / b.width, a.height / b.height)})` }, { transform: "none" }], { duration: 320, easing: "cubic-bezier(.22, .8, .24, 1)" });
      } else if (d && $("app").dataset.motion !== "reduced") pic.animate([{ opacity: 0, transform: `translateX(${d * 60}px)` }, { opacity: 1, transform: "none" }], { duration: 220, easing: "cubic-bezier(.22, .8, .24, 1)" });
      if (B4.focus && $$(B4.focus)) $$(B4.focus).focus({ preventScroll: true }); else if (!old) ($$(".b4action") || $$(".b4back")).focus({ preventScroll: true });
      B4.focus = null;
    };
    moved();
  }
}

// --- the sheet's monster in the game itself (Sylfried, 2026-12-09: a 3D space, the camera's moves, its effects and sounds, its changes of
// form as the game plays them): its battle alone in the port (hub/games.py battles, a plan "view": window/rush_window.py), never fought,
// from the fights' adventure log; shown over the sheet's own picture once there, the same size (the sheet's own without a log) ---
const B4V = { address: null, starting: null, on: false, cv: null, st: {}, fresh: false, took: false, quit: 0, plan: null };
const b4LiveCan = () => !PRD && !!(glFighterOf() && GL.data.battle.scenes && GL.key === "mobile/dq4");     // (the published edition: the sheet's own picture alone)
const b4LivePost = (d) => (B4V.address ? fetch(B4V.address + "do", { method: "POST", body: JSON.stringify(d) }).catch(() => {}) : null);
const b4LiveOn = () => !!(B4V.address && B4V.cv && B4V.cv.isConnected && B4V.fresh && B4V.st.state === "view");
const b4Size = () => { const w = Math.min(innerWidth * 0.96, innerHeight * 0.92 * 16 / 9) * devicePixelRatio, W = [960, 1280].find((x) => x >= w) || 1600; return [W, W * 9 / 16]; };
const b4Music = () => store("hub.gallery.b4music") === "1";          // (the battle's own music, as the game plays it there: the sheet's button)
function b4LivePlan(m, f) {
  B4V.plan = { view: true, duel: true, music: b4Music(), fights: [{ monster: f.n, row: m.row, scenery: m.battle, chosen: b4Scenery(m), forms: m.battles ? m.forms : undefined }] };
  B4V.fresh = B4V.took = false;                             // (its pictures: once the port has taken it)
  // (another battle on a sheet already showing one: its last picture kept, the slime in the corner until the new one shows, as everywhere: app.js holdCorner)
  if (B4V.cv && !B4V.cv.hidden && B4V.on) b4Wait(true); else if (B4V.cv) B4V.cv.hidden = true;
  b4LivePost({ do: "plan", plan: B4V.plan });
  return B4V.plan;
}
function b4Live(m, f, pic) {
  clearTimeout(B4V.quit);
  B4V.m = m;
  if (B4.keepLive && B4V.cv) { B4.keepLive = false; pic.append(B4V.cv); return; }       // (a change of form: the same battle)
  B4V.asked = f.n;
  B4.keepLive = false;
  const cv = (B4V.cv = document.createElement("canvas"));
  cv.className = "b4live"; cv.hidden = true; pic.append(cv);
  const plan = b4LivePlan(m, f);
  if (B4V.address) { if (!B4V.on) b4LiveWatch(); return; }
  b4LiveStart(plan);
}
// the port started for the sheets (plan: a sheet's battle; none: ready for the next one, as soon as the bestiary shows, Sylfried, 2026-12-10)
function b4LiveStart(plan) {
  if (B4V.address || B4V.starting || !b4LiveCan()) return;
  const pick = glFighterOf(), info = LIB.info[GL.key], code = info ? gameLanguage(GL.key, info.languages.map((l) => l.code)) : "en-us";
  B4V.starting = runJob("battles", { game: GL.key, code, slot: pick.adventure.log, saves: pick.adventure.mode, plan: plan || { view: true, duel: true, fights: [] }, size: b4Size() }, t("gl.rush"), true, true, true)
    .then((r) => { B4V.address = r.address; if (B4V.plan && B4V.plan !== plan) b4LivePost({ do: "plan", plan: B4V.plan }); if (B4V.cv) b4LiveWatch(); else if (plan) b4LivePost({ do: "quit" }); }, () => b4LiveGone())
    .finally(() => (B4V.starting = null));
}
// (kept while the bestiary shows: the port closes after 90 s without the page)
setInterval(() => { if (B4V.address && !B4V.on && GL.kind === "monsters" && document.visibilityState === "visible") fetch(B4V.address + "input", { method: "POST", body: "[]" }).catch(() => (B4V.address = null)); }, 30000);
// (the sheet closed: its battle left, unless another sheet comes at once; a battle of the hub: left to it)
const b4Wait = (on) => { if (!B4V.wait !== !on) holdCorner(on ? 1 : -1); B4V.wait = on; };
function b4LiveGone() { b4Wait(false); const cv = B4V.cv; if (cv) { cv.hidden = true; if (cv.parentNode) cv.parentNode.classList.remove("sk"); } }
function b4LiveLeave() { B4V.quit = setTimeout(() => { b4Wait(false); B4V.on = false; B4V.cv = null; b4LivePost({ do: "quit" }); }, 300); }
function b4LiveStop() { b4Wait(false); clearTimeout(B4V.quit); B4V.on = false; B4V.cv = null; }
async function b4LiveWatch() {
  B4V.on = true;
  b4LiveFocus();
  let after = 0, states = -1;
  while (B4V.on && B4V.address) {
    try {
      const r = await fetch(`${B4V.address}frame?after=${after}&state=${states}`), st = JSON.parse(r.headers.get("X-State"));
      after = +r.headers.get("X-Frame"); states = +r.headers.get("X-States");
      const blob = await r.blob(), cv = B4V.cv;
      B4V.st = st;
      if (st.state !== "view") B4V.fresh = true;            // (the plan taken: its battle comes)
      if (st.state === "loading") B4V.took = true;
      if (!cv || !B4V.on) continue;
      if (b4LiveOn() && blob.size) {
        const img = await createImageBitmap(blob);
        if (cv.width !== img.width || cv.height !== img.height) { cv.width = img.width; cv.height = img.height; }
        cv.getContext("2d").drawImage(img, 0, 0); img.close(); cv.hidden = false; b4Wait(false);
        if (cv.parentNode) cv.parentNode.classList.remove("sk");
      } else if (!b4LiveOn() && !B4V.wait) { cv.hidden = true; if (cv.parentNode) cv.parentNode.classList.toggle("sk", !(B4V.took && st.state === "over")); }     // (its battle not made: the sheet's own picture)
      const m = B4V.m, f = m && GL.room && GL.room.m === m && b4Form(m);          // (its change of form over: the sheet's its new form's)
      if (f && st.state === "view" && st.monster !== f.n && (m.forms || []).includes(st.monster) && !m.looks && !m.battles) {
        B4.form[m.id] = st.monster; B4.keepLive = true; b4View(m, null, 0);
      }
    } catch (e) { B4V.address = null; B4V.on = false; b4LiveGone(); return; }        // (the port closed: the sheet's own picture)
  }
}
addEventListener("pagehide", () => { if (B4V.address) navigator.sendBeacon(B4V.address + "do", JSON.stringify({ do: "quit" })); });
// (its sounds heard while the hub has the focus, as its battles')
const b4LiveFocus = () => { if (B4V.address && B4V.on) fetch(B4V.address + "input", { method: "POST", body: JSON.stringify([["focus", document.hasFocus()]]) }).catch(() => {}); };
addEventListener("focus", b4LiveFocus); addEventListener("blur", b4LiveFocus);

// --- its actions ---
const b4Actions = (m) => (B4.acts[m.n] = B4.acts[m.n] || fetch(`/gallery/${GL.key}/anim.${m.n}.json`).then((r) => (r.ok ? r.json() : [])).catch(() => []));
function b4Parts(g, img, cells, parts, x0, y0, k = 1) {
  for (const [ci, fl, x, y, sx, sy, rot, a] of parts) {
    const [u, v, w, h, mx, my] = cells[ci];
    g.setTransform(1, 0, 0, 1, x0 + x * k, y0 + y * k); g.rotate(rot); g.scale(sx * k * (fl & 0x10 ? -1 : 1), sy * k * (fl & 0x20 ? -1 : 1));
    g.globalAlpha = a; g.globalCompositeOperation = fl & 0x40 ? "lighter" : "source-over";
    g.drawImage(img, u, v, w, h, -mx, -my, w, h);
  }
  g.setTransform(1, 0, 0, 1, 0, 0); g.globalAlpha = 1; g.globalCompositeOperation = "source-over";
}
// (a boss's fight, line: glLine; who: the one of it acting, at its place, the others at rest)
async function b4Play(cv, m, p, a, act, line, who) {
  act.raf = -1;
  const fx = a.fx && { ...a.fx, img: await b4Load(a.fx.atlas) }, img = m._atlas || await b4Load(m.atlas);
  if (act.raf !== -1 || !img || !cv.isConnected) { act.raf = 0; return; }
  GL.players.delete(p);
  if (a.sound) glSound("SE" + String(a.sound).padStart(4, "0"));
  const g = cv.getContext("2d"), idle = glIdle(m).steps[0].frames, fps = GL.data.fps, t0 = performance.now(), me = line ? line.findIndex(([x]) => x === who) : -1;
  const dx = me < 0 ? 0 : line[me][1], feet = [m.feet[0] + dx, m.feet[1]], others = (now) => (line || []).forEach(([x, d], i) => { if (i !== me) g.drawImage(glCanvas(x, glIdleAt(x, now)), d, 0); });
  g.imageSmoothingEnabled = false;
  const tick = (now) => {
    const f = Math.floor((now - t0) / 1000 * fps), e = fx ? f - fx.wait : -1, over = f >= a.frames.length && (!fx || !fx.img || e >= fx.frames.length);
    if (!cv.isConnected || over) { act.raf = 0; if (cv.isConnected) glRest(p); return; }
    g.clearRect(0, 0, cv.width, cv.height);
    others(now);
    if (f < a.frames.length) b4Parts(g, img, a.cells, a.frames[f], feet[0], feet[1]);
    else { const fr = m.frames[idle[(f - a.frames.length) % idle.length]]; b4Parts(g, img, m.cells, fr.parts, m.at[0] + dx, m.at[1]); }
    if (fx && fx.img && e >= 0 && e < fx.frames.length) b4Parts(g, fx.img, fx.cells, fx.frames[e], feet[0] + fx.at[0], feet[1] + fx.at[1], fx.scale || 1);
    act.raf = requestAnimationFrame(tick);
  };
  act.raf = requestAnimationFrame(tick);
}

// --- its battles (Sylfried, 2026-12-09: in the hub's page): the game itself, run without a window by its port (hub/games.py
// battles; the port's window/hub_stream.py). It draws, the page shows; the page's keys and mouse go to it (the gamepad: it reads it
// itself); it plays its sounds. A rush's questions are the page's. -> true once over, false when the page moved on. ---
const B4_KEYS = { ArrowUp: "UP", ArrowDown: "DOWN", ArrowLeft: "LEFT", ArrowRight: "RIGHT", Enter: "RETURN", " ": "SPACE", Escape: "ESCAPE", Backspace: "BACKSPACE", Tab: "TAB", Shift: "LSHIFT" };
const b4Key = (ev) => (ev.ctrlKey || ev.altKey || ev.metaKey ? null : B4_KEYS[ev.key] || (/^[a-z]$/i.test(ev.key) ? ev.key.toUpperCase() : null));
function b4Battle(m, plan, from) {
  if (typeof JB !== "undefined" && JB.playing) jbPause();
  b4LiveStop();
  glClose(true);
  const shade = document.createElement("div"), room = document.createElement("section"), rush = !plan.duel;
  shade.className = "boxshade";
  room.className = "glfight b4battle"; room.setAttribute("role", "dialog"); room.setAttribute("aria-label", rush ? t("gl.rush") : glName(m));
  room.innerHTML = `<div class="b4screen"><canvas tabindex="0"></canvas><div class="b4hud b4win" hidden></div><div class="b4wait">${loading()}</div></div>
    <button type="button" class="glnav b4quit" title="${esc(t(rush ? "gl.rush4.give_up" : "close"))}" aria-label="${esc(t(rush ? "gl.rush4.give_up" : "close"))}">${glIcon("M6 6l12 12M18 6L6 18")}</button>`;
  $("app").append(shade, room);
  const $$ = (q) => room.querySelector(q), cv = $$("canvas"), wait = $$(".b4wait"), hud = $$(".b4hud"), p = glPointsName(), B = { on: true, address: null, state: null, queue: [], sending: false, held: new Set() };
  return new Promise((over) => {
    const post = (path, data) => (B.address ? fetch(B.address + path, { method: "POST", body: JSON.stringify(data) }).catch(() => {}) : Promise.resolve());
    const send = async (...ev) => {
      const last = B.queue[B.queue.length - 1];
      if (last && last[0] === "mouse" && ev[0] === "mouse") B.queue.pop();
      B.queue.push(ev);
      if (B.sending) return;
      B.sending = true;
      while (B.queue.length) await post("input", B.queue.splice(0));
      B.sending = false;
    };
    const playing = () => B.state === "fight" && !document.querySelector(".modal");
    // a question: its answers, the last one Escape's
    const ask = (text, answers) => new Promise((ok) => {
      const el = document.createElement("div");
      el.className = "modal b4ask";
      el.innerHTML = `<div class="b4win" role="alertdialog" aria-modal="true"><p>${esc(text).replace(/\n/g, "<br>")}</p><div>${answers.map((a, i) => `<button type="button" class="b4btn" data-i="${i}"${i === answers.length - 1 ? " data-act" : ""}>${esc(a)}</button>`).join("")}</div></div>`;
      room.append(el);
      const all = [...el.querySelectorAll("button")];
      all.forEach((b) => { b.disabled = true; b.onclick = () => { el.remove(); cv.focus(); ok(+b.dataset.i); }; });
      setTimeout(() => { all.forEach((b) => (b.disabled = false)); all[0].focus(); }, 600);      // (not answered by the key that turned the last message)
    });
    const told = async (st) => {                              // (what the port says: where the battles are)
      const was = B.state;
      B.state = st.state; B.st = st;
      hud.hidden = !rush || !["fight", "between"].includes(st.state);
      if (rush && st.done !== undefined) hud.textContent = `${t("gl.rush4.at", { n: Math.min(st.done + 1, st.total || Infinity), total: st.total || "∞" })}  ${st.won} ${p}`;
      if (was === st.state) return;
      if (st.state === "ask") post("do", { do: (await ask(t("gl.fight.rush.step", { kept: st.won, p }), [t("gl.rush4.go_on"), t("gl.rush4.stop")])) ? "stop" : "go_on" });
      else if (st.state === "heal") post("do", { do: "heal", yes: !(await ask(hud.textContent, [t("gl.rush4.heal", { n: st.price, p }), t("gl.rush4.no_heal")])) });
      else if (st.state === "over") {
        B.on = false;
        const left = GL.bonus && GL.bonus.left;
        await glFollow().catch(() => {});
        if (rush && st.outcome) await ask(st.cheated ? t("gl.rush.cheated", { p }) : t("gl.fight.rush.result", { kept: st.gained, p }), [t("close")]);
        else if (st.dead && GL.bonus && left > GL.bonus.left) toast(t("gl.duel.lost4", { n: left - GL.bonus.left, p }));
        if (GL.room && GL.room.room === room) glClose();
      }
    };
    const watch = async () => {
      const ctx = cv.getContext("2d");
      let after = 0, states = -1, base = 0;
      while (B.on) {
        try {
          const r = await fetch(`${B.address}frame?after=${after}&state=${states}`), st = JSON.parse(r.headers.get("X-State"));
          after = +r.headers.get("X-Frame"); states = +r.headers.get("X-States");
          const blob = await r.blob();
          if (!B.on) return;
          if (st.state === "loading") base = after;
          else if (blob.size) {
            const img = await createImageBitmap(blob);
            if (cv.width !== img.width || cv.height !== img.height) { cv.width = img.width; cv.height = img.height; }
            ctx.drawImage(img, 0, 0); img.close();
          }
          wait.hidden = st.state !== "loading" && after > base;
          told(st);
        } catch (e) {                                         // (the port closed)
          if (B.on) { B.on = false; toast(t("job.error", { e: e.message }), true); if (GL.room && GL.room.room === room) glClose(); }
          return;
        }
      }
    };
    const down = (ev) => {
      if (document.querySelector(".modal") || ev.key === "F5") return false;
      const k = b4Key(ev);
      if (B.state !== "fight") { if (ev.key === "Escape") quit(); return !!k; }
      if (!k) return false;
      if (!ev.repeat) { B.held.add(k); send("key", k, true); }
      return true;
    };
    const up = (ev) => { const k = b4Key(ev) || B4_KEYS[ev.key]; if (B.held.delete(k)) { send("key", k, false); ev.preventDefault(); ev.stopPropagation(); } };
    const focus = () => send("focus", true);
    const blur = () => { for (const k of B.held) send("key", k, false); B.held.clear(); send("focus", false); };
    const mouse = (ev) => { const r = cv.getBoundingClientRect(); send("mouse", (ev.clientX - r.left) / r.width, (ev.clientY - r.top) / r.height); };
    const button = (ev) => (ev.button === 2 ? "right" : "left");
    cv.onpointermove = (ev) => { if (playing()) mouse(ev); };
    cv.onpointerdown = (ev) => { if (!playing()) return; cv.setPointerCapture(ev.pointerId); mouse(ev); send("button", button(ev), true); };
    cv.onpointerup = (ev) => { mouse(ev); send("button", button(ev), false); };
    cv.oncontextmenu = (ev) => ev.preventDefault();
    cv.onwheel = (ev) => { if (playing()) send("wheel", -Math.sign(ev.deltaY)); };
    const quit = async () => {                                // (a rush: asked first)
      if (rush && B.st && B.st.done !== undefined && B.on) { if (document.querySelector(".modal") || await ask(t("gl.fight.rush.stop", { kept: B.st.kept, p }), [t("gl.rush4.give_up"), t("gl.rush4.go_on")])) return; post("do", { do: "quit" }); return; }
      glClose();
    };
    $$(".b4quit").onclick = quit;
    const gone = () => { if (B.address) navigator.sendBeacon(B.address + "do", JSON.stringify({ do: "quit" })); };     // (the page closed or reloaded)
    window.addEventListener("pagehide", gone); window.addEventListener("keyup", up, true); window.addEventListener("focus", focus); window.addEventListener("blur", blur);
    GL.room = { m, room, shade, main: {}, scale: 1, zoom: 1, pan: [0, 0], set: () => {}, play: () => {}, key: down, stream: () => ["fight", "between"].includes(B.state),
                closed: (now) => {
                  if (B.on) post("do", { do: "quit" });
                  B.on = false;
                  window.removeEventListener("pagehide", gone); window.removeEventListener("keyup", up, true); window.removeEventListener("focus", focus); window.removeEventListener("blur", blur);
                  over(!now);
                } };
    cv.focus();
    runJob("battles", { ...from, plan, size: b4Size() }, t("gl.rush"), true, true, true).then((r) => {
      B.address = r.address;
      if (!B.on) { post("do", { do: "quit" }); return; }       // (closed meanwhile)
      send("focus", document.hasFocus());
      watch();
    }, (e) => { if (!B.on) return; B.on = false; toast(e.message, true); if (GL.room && GL.room.room === room) glClose(); });
  });
}
