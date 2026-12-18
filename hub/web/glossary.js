// The glossary: a game's items and monsters, each with its list and its sheet.
"use strict";

// --- the glossary: the bestiary's tab, its items and its monsters (the bestiary), one or the other
// chosen in the tab's menu (14:49); every item of the game by kind (hub/gallery.py ITEM_KINDS; no debug one), each shown once owned in the game or bought
// (5 points: hub/bonus.py ITEM_PRICE), like the monsters; its icon, its name, what it raises worn, what a shop asks and gives for it;
// the kinds side by side; the one chosen: its sheet beside them, all that the game has of it ---
const GL_ITEM_KINDS = ["weapon", "armor", "shield", "helmet", "accessory", "tool", "key"];     // (the armours before the shields)
const GL_ITEM_STATS = ["atk", "def", "str", "agi", "wis", "luck"];
const glHasItems = () => !!(GL.data && GL.data.items && GL.data.items.length);
const glGloss = () => (glHasItems() && store("hub.gallery.glossary") !== "monsters" ? "items" : "monsters");
const glMerged = () => PRD && glHasItems() && !!GL.data.battle;          // (the published edition: items and monsters in one tab, glGlossary)
const glItemKnown = (i) => !GL.seen || glItemMine(i) || glOwned("item." + i.n);     // (the items: a button of their own to unlock them)
// (shown only because it, or its tab, was unlocked by hand: not got in the game, nor bought, nor given)
const glByHand = (tab, mine, b) => (unlocked(GL.key, tab) || unlocked(GL.key, b)) && !mine && !(GL.bonus && (GL.bonus.bought[b] || (GL.bonus.free || []).includes(b)));
const glItemMine = (i) => !!GL.seen && (GL.seen.items || []).includes(i.n);
const glItemOf = (n) => (GL.data.items || []).find((i) => i.n === n);
const glItemStat = (k) => (GL.data.stats && GL.data.stats[k]) || glStatLabel(k);
const glItemPrice = (i) => (i.price ? (i.price[0] === i.price[1] ? String(i.price[0]) : i.price.join("-")) : "--");
// a cell of the game's icons (hub/gallery.py: 32 x 32 pixels, 32 a row), none in a game without any
const glItemIcon = (cell, more = "") => (GL.data.icons ? `<span class="giicon" style="--x:${cell % 32};--y:${cell >> 5}" ${more}></span>` : "");
// a place a shop is in, shown by its name once explored (DQ IV: any of its maps)
const glAllMaps = () => !PRD && unlocked(GL.key, "maps");       // (the published edition's button: Libre alone, nothing of a journal)
const glPlaceSeen = (id) => !GL.seen || glAllMaps() || m4Group(id).maps.some((m) => GL.seen.maps.includes(m.id));
const glHidden = (names) => [...new Set(names)].sort((a, b) => (a === GL_UNKNOWN) - (b === GL_UNKNOWN));      // (what is not known yet: last, once)
function glSoldAt(i) {
  if (GL.data.maps4) return glHidden((i.sold || []).filter(m4Group).map((id) => (glPlaceSeen(id) ? m4Place(id) : GL_UNKNOWN)));
  const seen = (m) => !GL.seen || glAllMaps() || GL.seen.maps.includes(m.number);
  const sells = (n) => n.service && ["weapons", "tools", "keys", "fairy"].includes(n.service.kind) && (n.service.items || []).some((x) => x.name === i.name);
  return GL.data.maps ? glHidden(GL.data.maps.groups.flatMap((g) => g.maps).filter((m) => (m.npcs || []).some(sells)).map((m) => (seen(m) ? glMapName(m) : GL_UNKNOWN))) : [];
}
// where a chest (DQ IV: a chest, a jar, a drawer) holds it, its place named once seen
function glFoundAt(i) {
  if (GL.data.maps4) return glHidden((i.found || []).filter(m4Group).map((id) => (glPlaceSeen(id) ? m4Place(id) : GL_UNKNOWN)));
  const seen = (m) => !GL.seen || glAllMaps() || GL.seen.maps.includes(m.number);
  return GL.data.maps ? glHidden(GL.data.maps.groups.flatMap((g) => g.maps).filter((m) => (m.chests || []).some((c) => c.name === i.name)).map((m) => (seen(m) ? glMapName(m) : GL_UNKNOWN))) : [];
}
// (a question mark in the game's own letters, made big: the sheet of one not known yet)
const glItemQ = () => `<span class="giq" style="font-family:${GL.key === "mobile/dq4" ? '"gf-dq4"' : '"gf-nes"'},serif" aria-hidden="true">?</span>`;
function glItemUnknown() {
  const q = `<p class="mystery">${GL_UNKNOWN}</p>`, part = (k) => `<section><h4>${esc(t("gl.item." + k, { who: GL.data.wearers && GL.data.wearers[6] ? GL.data.wearers[6].name : "" }))}</h4>${q}</section>`;
  return `<div class="gihead">${glItemQ()}<h3>${GL_UNKNOWN}</h3></div>${q}${["fx", "wear", "price", "sold", "drop", "found"].map(part).join("")}`;
}
// The published edition's glossary (his rules): its list on the left, numbered (the items by kind), the sheet of the
// one chosen on the right, no carousel; a click in the list brings its sheet. One not known: "???" in the list, its sheet a question mark and
// "???", a click on it unlocks it; one unlocked by hand: a click on its sheet hides it again (their tooltips say which).
// rows: [{b: its bonus key, num, name: its name or null, icon: html, known, hand, head: a heading before it}]; o: {tab, sheet(r), at, pick(r, card)}
function glShelf(box, rows, o) {
  const tip = (r) => (!r.known ? ` title="${esc(t("bonus.unlock"))}"` : r.hand ? ` title="${esc(t("bonus.hide"))}"` : "");
  const card = (r) => `<article class="gisheet panel${r.known ? "" : " unmet"}${r.hand ? " glmanual" : ""}${r.known && !r.hand ? "" : " glclick"}${
    glCame(r.b, r.hand) ? " glreveal" : ""}" data-v="${esc(r.b)}"${tip(r)}></article>`;
  const fill = (r, el) => { if (!el.dataset.ready) { el.dataset.ready = 1; el.innerHTML = (r.known && !r.hand ? "" : glPress(t(r.known ? "bonus.hide" : "bonus.unlock") + " : " + (r.known ? r.name : r.num))) + (r.known ? o.sheet(r) : glItemUnknownOf(r)); } };
  const aside = `<aside class="glshelfl panel">${rows.map((r) => `${r.head || ""}<button type="button" class="glirow${r.known ? "" : " unmet"}${r.hand ? " glmanual" : ""}${glCame(r.b, r.hand) ? " glreveal" : ""}" data-v="${esc(r.b)}">
      <span class="ginum muted small">${r.num}</span><span class="giname">${r.icon || ""}${r.known ? `<span>${esc(r.name || GL_UNKNOWN)}</span>` : `<span class="mystery">${GL_UNKNOWN}</span>`}</span></button>`).join("")}</aside>`;
  box.classList.add("glshelves"); box.classList.toggle("even", o.tab === "items");      // (the items' sheet as wide as their list)
  let at = -1;
  const click = (ev, k) => {                                  // (the sheet shown: a click unlocks it, or hides it again)
    const r = rows[k];
    if (k !== at || ev.target.closest("button:not(.glpress)") || (r.known && !r.hand)) return;
    if (!r.known) glBuy(r.b); else glHide(r.b, rows.map((x) => x.b));
  };
  box.innerHTML = aside + `<div class="glshelf"></div>`;
  const list = [...box.querySelectorAll(".glshelfl button.glirow")], place = box.querySelector(".glshelf");
  const go = (k, first) => {
    at = k; list.forEach((x, j) => x.setAttribute("aria-pressed", j === k)); list[k].scrollIntoView({ block: "nearest" });
    place.innerHTML = card(rows[k]); const el = place.firstElementChild;
    fill(rows[k], el); o.pick(rows[k], el);
    if (!first) { el.classList.remove("glreveal"); void el.offsetWidth; el.classList.add("glreveal"); }
    el.onclick = (ev) => click(ev, k);
  };
  list.forEach((x, k) => (x.onclick = () => go(k)));
  if (rows.length) go(Math.max(0, o.at), true);
  arrowList(box.querySelector(".glshelfl"), "button.glirow", (x) => x.click());
}
const glItemUnknownOf = (r) => (r.b.startsWith("item.") ? glItemUnknown() : glBeastUnknown(r.num));
function glItemSheet(i) {
  const list = (a) => (a.length ? `<ul>${a.map((x) => `<li>${esc(x)}</li>`).join("")}</ul>` : ""), line = (a) => (a.length ? `<p>${esc(a.join(", "))}</p>` : ""), part = (k, html, vars) => (html ? `<section><h4>${esc(t("gl.item." + k, vars))}</h4>${html}</section>` : "");
  const does = GL_ITEM_STATS.filter((k) => i[k] != null).map((k) => `${glItemStat(k)} +${i[k]}`)
    .concat((i.fx || []).map(([k, a, b, c]) => t("gl.ifx." + k, { a: k === "raise" ? glItemStat(a) : a || GL_UNKNOWN, b, c })), i.use ? [t("gl.iuse." + i.use)] : []);
  const wear = (i.wear || []).map((k) => [GL.data.wearers[k], k]).map(([w, k]) => glItemIcon(w.icon, `role="img" title="${esc(w.name || t(k ? "gl.map4.heroine" : "gl.map4.hero"))}" aria-label="${esc(w.name || t(k ? "gl.map4.heroine" : "gl.map4.hero"))}"`)).join("");
  const n = (v) => v.toLocaleString(LANG), costs = [...(i.kind === "key" ? [] : [["buy", i.price ? i.price.filter((v, k, all) => all.indexOf(v) === k).map(n).join("-") : "--"], ["sell", i.sell ? n(i.sell) : "--"]]),
    ...(i.tokens ? [["casino", t("gl.item.tokens", { n: n(i.tokens) })]] : []), ...(i.medals ? [["medals", n(i.medals)]] : [])];
  const drops = glHidden(GL.data.models.filter((m) => m.kind === "monsters" && m.drop === i.n).map((m) => (glMet(m) && glDropKnown(m) ? glName(m) + (m.rate > 1 ? ` (1/${n(m.rate)})` : "") : GL_UNKNOWN)));
  return `<div class="gihead">${glItemIcon(i.icon)}<h3>${esc(i.name || GL_UNKNOWN)}</h3></div>${i.desc ? `<p>${esc(i.desc)}</p>` : ""}${
    part("fx", list(does))}${part("wear", wear && `<div class="giwear">${wear}</div>`)}${
    part("price", costs.length ? `<dl>${costs.map(([k, v]) => `<dt>${esc(t("gl.item." + k))}</dt><dd>${esc(v)}</dd>`).join("")}</dl>` : "")}${
    part("sold", line(glSoldAt(i)))}${part("drop", line(drops))}${part("found", line(glFoundAt(i)))}${(i.said || []).length ? part("said", `<p class="muted">${esc(i.said.join(" "))}</p>`, { who: GL.data.wearers[6].name }) : ""}`;
}
function glGlossary(fresh) {                                  // (the items on the left, the monsters on the right, each with its list and its button)
  const box = $("gl-grid");
  box.onwheel = box.onpointerdown = box.onpointermove = box.onpointerup = box.onpointercancel = box.ondblclick = null;
  box.style.backgroundImage = "";
  if (!box.querySelector("#gl-hitems")) box.innerHTML = `<div class="glhalf" id="gl-hitems"></div><div class="glhalf" id="gl-hbeasts"></div>`;
  glItems(false, $("gl-hitems")); glBeasts(false, $("gl-hbeasts"));
  if (fresh) animateIn(box, 0);
}
function glItems(fresh, box = $("gl-grid")) {
  const its = GL.data.items, top = box.scrollTop;
  box.onwheel = box.onpointerdown = box.onpointermove = box.onpointerup = box.onpointercancel = box.ondblclick = null;
  box.style.backgroundImage = "";
  box.style.setProperty("--icons", GL.data.icons ? `url("${GL.data.icons}")` : "none");
  const raises = (i) => GL_ITEM_STATS.filter((k) => i[k] != null).map((k) => `${["atk", "def"].includes(k) ? glStatLabel(k) : glItemStat(k)} +${i[k]}`).join(", ");
  const row = (i) => (glItemKnown(i) ? `<button type="button" class="glirow" data-n="${i.n}"><span class="giname">${glItemIcon(i.icon)}<span>${esc(i.name || GL_UNKNOWN)}${raises(i) ? ` <span class="muted small">${esc(raises(i))}</span>` : ""}</span></span>${i.kind === "key" ? "" : `<span class="giprice small">${esc(glItemPrice(i))}</span><span class="giprice small">${esc(i.sell || "--")}</span>`}</button>`
    : `<button type="button" class="glirow unmet" data-n="${i.n}" title="${esc(glBuyHint("item." + i.n, t("gl.item.unmet")))}"><span class="giname">${glItemIcon(i.icon)}<span class="mystery">${GL_UNKNOWN}</span></span>${glTag("item." + i.n)}</button>`);
  if (PRD) {                                                 // (by kind, by their number in the game: glShelf)
    const one = Math.min(...its.map((i) => i.n)) === 0 ? 1 : 0;      // (numbered from 1, whatever the game counts from)
    const rows = GL_ITEM_KINDS.flatMap((k) => {
      const all = its.filter((i) => i.kind === k).sort((a, b) => a.n - b.n);
      return all.map((i, j) => ({ b: "item." + i.n, num: i.n + one, name: i.name, icon: glItemIcon(i.icon), known: glItemKnown(i), hand: glItemKnown(i) && glByHand("items", glItemMine(i), "item." + i.n), i,
        head: j ? "" : `<h3 class="glirow" aria-level="2"><span>${esc(t("gl.ikind." + k))}<span class="jcount">${all.filter(glItemKnown).length}/${all.length}</span></span></h3>` }));
    });
    glShelf(box, rows, { tab: "items", sheet: (r) => glItemSheet(r.i), at: rows.findIndex((r) => GL.item && GL.item.key === GL.key && r.i.n === GL.item.n),
      pick: (r) => { GL.item = { key: GL.key, n: r.i.n }; } });
    if (fresh) animateIn(box, 0);
    return;
  }
  box.innerHTML = `<div class="glilists">` + GL_ITEM_KINDS.filter((k) => its.some((i) => i.kind === k)).map((k) => {
    const all = its.filter((i) => i.kind === k), head = `<span>${esc(t("gl.ikind." + k))}<span class="jcount">${all.filter(glItemKnown).length}/${all.length}</span></span>`;
    return `<section class="glisec panel"><h3 class="glirow" aria-level="2">${head}${k === "key" ? "" : ["buy", "sell"].map((x) => `<span class="giprice muted small">${esc(t("gl.item." + x))}</span>`).join("")}</h3>${all.map(row).join("")}</section>`;
  }).join("") + `</div><aside class="gisheet panel" aria-live="polite" hidden></aside>`;
  const sheet = box.querySelector(".gisheet"), rows = [...box.querySelectorAll("button.glirow:not(.unmet)")];
  const show = (b) => {
    GL.item = { key: GL.key, n: +b.dataset.n };
    rows.forEach((x) => x.setAttribute("aria-pressed", x === b));
    sheet.hidden = false; sheet.scrollTop = 0; sheet.innerHTML = glItemSheet(glItemOf(GL.item.n));
    sheet.classList.remove("glreveal"); void sheet.offsetWidth; sheet.classList.add("glreveal");
  };
  rows.forEach((b) => (b.onclick = () => show(b)));
  const was = rows.find((b) => GL.item && GL.item.key === GL.key && +b.dataset.n === GL.item.n) || rows[0];
  if (was) show(was);
  box.querySelectorAll(".glirow.unmet").forEach((b) => (b.onclick = () => glBuy("item." + b.dataset.n)));
  box.scrollTop = fresh ? 0 : top;
  if (fresh) animateIn(box, 0);
}

// The published edition's bestiary: as the items, a list beside one enemy's sheet, one enemy at a time: its
// picture alone, its moves at rest, its stats and drop, its phases; no battle, no scenery, no music
const glSprite = (m) => ({ ...m, kind: "sprite", _img: null });       // (without its battle's scenery)
function glBox(m, dark) {                                   // -> [x0, y0, x1, y1] of its first frame's pixels, or null
  const { width: w, height: h, data: d } = glImage(glSprite(m), 0, dark);
  let x0 = w, y0 = h, x1 = -1, y1 = -1;
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) if (d[4 * (y * w + x) + 3]) { x0 = Math.min(x0, x); x1 = Math.max(x1, x); y0 = Math.min(y0, y); y1 = Math.max(y1, y); }
  return x1 < 0 ? null : [x0, y0, x1, y1];
}
// (a monster's size as the game draws it, its first picture's pieces, without loading its texture: [w, h])
function glExtent(m) {
  const f = m.frames[0];
  if (!f.parts) { const r = glBox(m); return r ? [r[2] - r[0] + 1, r[3] - r[1] + 1] : [1, 1]; }
  let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
  for (const [ci, , x, y, sx, sy, rot] of f.parts) {
    const [, , w, h, mx, my] = m.cells[ci], c = Math.cos(rot), s = Math.sin(rot);
    for (const [px, py] of [[-mx, -my], [w - mx, -my], [-mx, h - my], [w - mx, h - my]]) {
      const ax = px * sx, ay = py * sy, X = x + ax * c - ay * s, Y = y + ax * s + ay * c;
      x0 = Math.min(x0, X); x1 = Math.max(x1, X); y0 = Math.min(y0, Y); y1 = Math.max(y1, Y);
    }
  }
  return x1 > x0 ? [x1 - x0, y1 - y0] : [1, 1];
}
// (the monsters drawn at one scale, the biggest filling its frame: a slime smaller than the last boss)
function glBeastScale(w, h) {
  if (!GL.beastSize || GL.beastSize.key !== GL.key) {
    const all = GL.data.models.filter((m) => m.kind === "monsters" || m.kind === "forms").map(glExtent);
    GL.beastSize = { key: GL.key, w: Math.max(...all.map((x) => x[0])), h: Math.max(...all.map((x) => x[1])) };
  }
  return Math.min(w / GL.beastSize.w, h / GL.beastSize.h);
}
// A carousel (the quizzes): the card chosen in the middle, set apart from the others on each side,
// smaller, turned and dimmer; the arrows, the wheel, a click on a card or the slider move it, each step sliding there. Its cards
// are .glcslot in its .glctrack; `pick(i)` once a card is the one chosen.
function glCarousel(rail, at, pick) {
  const track = rail.querySelector(".glctrack"), slots = [...track.children], [prev, next] = rail.querySelectorAll(".glcnav"), bar = rail.querySelector(".glcbar");
  let i = Math.max(0, Math.min(slots.length - 1, at || 0)), wheel = 0;
  const place = (instant) => {
    slots.forEach((c, k) => { c.classList.toggle("on", k === i); c.style.setProperty("--d", Math.max(-3, Math.min(3, k - i))); c.firstElementChild.inert = k !== i; });
    const c = slots[i];
    if (!c) return;
    track.style.transition = instant ? "none" : "";
    track.style.transform = `translateX(${rail.clientWidth / 2 - (c.offsetLeft + c.offsetWidth / 2)}px)`;
    if (instant) void track.offsetWidth;
    track.style.transition = "";
    prev.disabled = i === 0; next.disabled = i === slots.length - 1;
    if (bar) { bar.value = i + 1; bar.nextElementSibling.textContent = `${i + 1}/${slots.length}`; }
  };
  const go = (k) => { k = Math.max(0, Math.min(slots.length - 1, k)); if (k === i) return; i = k; place(); pick(i, slots[i]); };
  prev.onclick = () => go(i - 1); next.onclick = () => go(i + 1);
  slots.forEach((c, k) => c.addEventListener("click", () => go(k)));
  if (bar) bar.oninput = () => go(+bar.value - 1);
  rail.onwheel = (ev) => {                                   // (the wheel: a card at a time, not a page)
    const own = ev.target.closest(".glcslot.on > *");
    if (ev.target.closest("input[type=range]") || (own && own.scrollHeight > own.clientHeight + 1 && !ev.deltaX)) return;     // (the card in front scrolls its own text)
    ev.preventDefault();
    if (performance.now() - wheel < 220) return;
    wheel = performance.now(); go(i + Math.sign(ev.deltaX || ev.deltaY));
  };
  new ResizeObserver(() => place(true)).observe(rail);
  place(true); pick(i, slots[i]);
  return { go, at: () => i };
}
const glCarouselHtml = (cards, label, bar) => `<div class="glcar" role="group" aria-label="${esc(label)}"><button type="button" class="btn icon glcnav prev" aria-label="${esc(t("gl.quiz.carousel.prev"))}">‹</button>
  <div class="glctrack">${cards.map((c) => `<div class="glcslot">${c}</div>`).join("")}</div><button type="button" class="btn icon glcnav next" aria-label="${esc(t("gl.quiz.carousel.next"))}">›</button>${
  bar ? `<div class="glcfoot"><input type="range" class="glcbar" min="1" max="${cards.length}" value="1" aria-label="${esc(label)}"><span class="muted small"></span></div>` : ""}</div>`;
// The published edition's bestiary: a list of its monsters' names beside the sheet of the one chosen: its name, its
// picture at the scale of every monster, playing its moves at rest, its stats and its drop (shown once got from it in the game, or revealed by a
// click on its "???"); a monster of the game's changes of form (Psaro, Aamon): a button for its next form, back to the first after the last.
// One not met: "???", its sheet a question mark and "???", a button to unlock it (hidden again by another).
const glFormsOf = (m) => (m.forms && !m.looks && !m.battles ? m.forms : [m.n]).map((n) => GL.data.models.find((x) => x.n === n && (x.kind === "forms" || x === m))).filter(Boolean);
function glBeastPic(cv, f, frame) {                         // (every monster at one scale, its feet on the bottom edge, as in the games)
  const go = () => {
    const r = cv.isConnected && glBox(f), W = frame.clientWidth, H = frame.clientHeight;
    if (!r || !W) return;
    const k = glSnap(glBeastScale(W * 0.9, H * 0.94));
    const p = glPlayer(cv, glSprite(f));
    p.k = k; glPose(p);
    Object.assign(cv.style, { left: Math.round(W / 2 - (r[0] + r[2] + 1) / 2 * k) + "px", top: H - (r[3] + 1) * k + "px" });
    glRest(p);
  };
  if (f.atlas && !f._atlas) glAtlases({ models: [f] }).then(go); else go();
}
function glBeastSheet(m, form, num) {
  const forms = glFormsOf(m), f = forms[form % forms.length] || m, B = GL.data.battle;
  const bgs = !B.scenes && m.scenes && m.scenes.length > 1 ? m.scenes : [];      // (Dragon Warrior: met outside and in the dungeons, its background chosen)
  const drop = !m.drop ? "--" : glDropKnown(m) ? esc(glDropOf(m)) : `<button type="button" class="btn small gldrop" data-d="${m.n}">${GL_UNKNOWN}</button>`;
  const more = (forms.length > 1 ? `<button type="button" class="btn small glform">${esc(t("gl.form.next"))}</button>` : "") + (bgs.length ? `<div class="opts glbgs" role="radiogroup" aria-label="${esc(t("gl.view.bg"))}" title="${esc(t("gl.view.bg"))}">${
    bgs.map((k) => `<button type="button" role="radio" class="opt" aria-checked="${k === m.battle}" data-bg="${k}">${esc(t("gl.view.bg." + k))}</button>`).join("")}</div>` : "");
  return `<div class="gihead"><span class="ginum">${num}</span><h3>${esc(glName(f))}</h3></div><div class="gimon"><div class="gimonbox"><canvas></canvas></div></div>
    <section><dl>${glStats().map((k) => `<dt>${esc(glStatLabel(k))}</dt><dd>${esc(glEnemyStat(f, k))}</dd>`).join("")}<dt>${esc(t("gl.stat.drop"))}</dt><dd>${drop}</dd></dl></section>
    ${more ? `<section class="giacts">${more}</section>` : ""}`;
}
const glBeastUnknown = (num) => `<div class="gihead"><span class="ginum">${num}</span><h3>${GL_UNKNOWN}</h3></div><div class="gimon"><div class="gimonbox">${glItemQ()}</div></div>
  <section><dl>${glStats().concat("drop").map((k) => `<dt>${esc(k === "drop" ? t("gl.stat.drop") : glStatLabel(k))}</dt><dd class="mystery">${GL_UNKNOWN}</dd>`).join("")}</dl></section>`;
function glBeasts(fresh, box = $("gl-grid")) {
  const list = glList();
  box.onwheel = box.onpointerdown = box.onpointermove = box.onpointerup = box.onpointercancel = box.ondblclick = null;
  box.style.backgroundImage = "";
  glGameFont();
  const forms = new Map(), bgs = new Map(), B = GL.data.battle;     // (the form each sheet shows, Dragon Warrior's background)
  const rows = list.map((m, i) => ({ b: "enemy." + m.n, num: i + 1, name: glName(m), known: glMet(m), hand: glMet(m) && glByHand("monsters", glSeenAs(m, "seen"), "enemy." + m.n), m,
    head: i ? "" : `<h3 class="glirow" aria-level="2"><span>${esc(t("gl.monsters"))}<span class="jcount">${list.filter(glMet).length}/${list.length}</span></span></h3>` }));
  const draw = (r, card) => {
    const m = r.m, all = glFormsOf(m), form = forms.get(m.n) || 0, f = all[form % all.length] || m, place = card.querySelector(".gimonbox");
    place.innerHTML = "<canvas></canvas>";
    const cv = place.firstChild;
    if (B.scenes) { glBeastPic(cv, f, place); return; }
    // (Dragon Warrior, Dragon Quest: on its battle's background, as the game shows it, at the largest whole scale it holds)
    const kinds = m.scenes || ["dungeon"], sc = B[kinds.includes(bgs.get(m.n)) ? bgs.get(m.n) : m.battle || kinds[0]] || B.dungeon;
    cv.width = sc.w; cv.height = sc.h; cv.className = "hd glbd";
    glPaintBattle(cv.getContext("2d"), sc, f);
    card.querySelector(".gimon").classList.add("glbdon");   // (the battle as wide as the sheet, edge to edge)
    const fit = () => { const k = Math.min(place.clientWidth / sc.w, place.clientHeight / sc.h); cv.style.width = sc.w * k + "px"; cv.style.height = sc.h * k + "px"; };
    if (place.clientWidth) fit(); else requestAnimationFrame(fit);
  };
  glShelf(box, rows, { tab: "monsters", sheet: (r) => glBeastSheet(r.m, 0, r.num), at: rows.findIndex((r) => GL.beast && GL.beast.key === GL.key && r.m.n === GL.beast.n),
    pick: (r, card) => {
      forms.delete(r.m.n); bgs.delete(r.m.n);                // (its sheet made again: its first form, its own background)
      if (r.known) draw(r, card);
      GL.beast = { key: GL.key, n: r.m.n };
      const f = card.querySelector(".glform");
      if (f) f.onclick = () => {                             // (its next form, back to the first after the last)
        forms.set(r.m.n, (forms.get(r.m.n) || 0) + 1);
        const all = glFormsOf(r.m), g = all[forms.get(r.m.n) % all.length] || r.m;
        card.querySelector(".gihead h3").textContent = glName(g);
        card.querySelectorAll("dd:not(:last-child)").forEach((dd, k) => (dd.textContent = glEnemyStat(g, glStats()[k])));
        draw(r, card);
      };
      card.querySelectorAll(".glbgs .opt").forEach((o) => (o.onclick = () => {
        bgs.set(r.m.n, o.dataset.bg);
        card.querySelectorAll(".glbgs .opt").forEach((x) => x.setAttribute("aria-checked", x === o));
        draw(r, card);
      }));
      const d = card.querySelector(".gldrop");
      if (d) d.onclick = async () => {
        await setUnlocked(GL.key, "drop." + d.dataset.d, true);
        const dd = d.parentNode; dd.classList.add("glreveal"); dd.textContent = glDropOf(r.m);
      };
    } });
  if (fresh) animateIn(box, 0);
}

// The enemies: each on its battle's window, the game's dialog window over its bottom with its name
// only, nothing around; 4 a row, at the largest whole scale they hold.
function glFightCards(fresh) {
  const box = $("gl-grid"), list = glList(), B = GL.data.battle;
  box.onwheel = box.onpointerdown = box.onpointermove = box.onpointerup = box.onpointercancel = box.ondblclick = null;
  box.style.backgroundImage = "";
  box.classList.toggle("b4grid", !!B.scenes);
  if (B.scenes) { b4Cards(fresh); if (fresh) { box.scrollTop = 0; animateIn(box, 0); } return; }
  const s = Math.max(1, Math.floor((box.clientWidth - 36 - 3 * 40) / 4 / (B.outside || B).w));
  box.style.setProperty("--s", s);
  // (one not met yet: its shape only, black, no name)
  box.innerHTML = glArena() + list.map((m, i) => glMet(m) ? `<button type="button" class="glfcard${glNew(m) ? " fresh" : ""}" data-i="${i}" aria-label="${esc(glName(m))}"><canvas></canvas><span class="glfname">${esc(glName(m))}</span>${glNew(m) ? newBadge() : ""}</button>`
    : `<button type="button" class="glfcard unmet" data-i="${i}" title="${esc(glBuyHint("enemy." + m.n, t("gl.unmet")))}" aria-label="${esc(t("gl.unmet"))}"><span class="glshape"><canvas></canvas></span><span class="glfname"><span class="mystery">${GL_UNKNOWN}</span></span>${glTag("enemy." + m.n)}</button>`).join("");
  glShopBind(box);
  glArenaDraw(box);
  box.querySelectorAll(".glfcard").forEach((b) => {
    const m = list[+b.dataset.i], cv = b.querySelector("canvas"), met = glMet(m);
    glDraw(cv, m, 0, !met);
    cv.style.width = cv.width * s + "px"; cv.style.height = cv.height * s + "px";
    if (!met) {
      const ready = !m.atlas || m._atlas, url = (ready && (m._sweep ||= {})[s]) || glShapeUrl(glImage(m, 0, "mask"), s);
      if (ready) m._sweep[s] = url;
      cv.insertAdjacentHTML("afterend", glSweep(url));
      b.onclick = () => glBuy("enemy." + m.n);              // (not met: its price on it, asked first)
    }
    else { glHoverPlays(b, m); b.onclick = () => glCardOpen(m, b); }
  });
  if (fresh) { box.scrollTop = 0; animateIn(box, 0); }
}
function glCardOpen(m, b) {
  if (glNew(m)) {                                           // (opened: no longer new)
    GL.viewed.enemies.push(m.n);
    markViewed(GL.key, "enemies", [m.n], GL.viewed);
    b.classList.remove("fresh"); const nb = b.querySelector(".newb"); if (nb) nb.remove();
    glTabs();
  }
  glRoom(m, b);
}
