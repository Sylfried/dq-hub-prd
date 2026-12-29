// A game's items and its monsters (the bestiary): a tab each, its list on the left, the sheet of the one chosen on the right.
"use strict";

// --- the items: every item of the game by kind (hub/gallery.py ITEM_KINDS; no debug one), each shown once owned in the game or bought
// (5 points: hub/bonus.py ITEM_PRICE), like the monsters; its sheet: all that the game has of it ---
const GL_ITEM_KINDS = ["weapon", "armor", "shield", "helmet", "accessory", "tool", "key"];     // (the armours before the shields)
const GL_ITEM_STATS = ["atk", "def", "str", "agi", "wis", "luck"];
const glHasItems = () => !!(GL.data && GL.data.items && GL.data.items.length);
const glItemKnown = (i) => !GL.seen || glItemMine(i) || glOwned("item." + i.n);     // (the items: a button of their own to unlock them)
// (shown only because it, or its tab, was unlocked by hand: not got in the game, nor bought, nor given)
const glByHand = (tab, mine, b) => !glOfficial(tab) && (unlocked(GL.key, tab) || unlocked(GL.key, b)) && !mine && !(GL.bonus && (GL.bonus.bought[b] || (GL.bonus.free || []).includes(b)));
const glItemMine = (i) => !!GL.seen && (GL.seen.items || []).includes(i.n);
const glItemOf = (n) => (GL.data.items || []).find((i) => i.n === n);
const glItemStat = (k) => (GL.data.stats && GL.data.stats[k]) || glStatLabel(k);
// a cell of the game's icons (hub/gallery.py: 32 x 32 pixels, 32 a row), none in a game without any
const glItemIcon = (cell, more = "") => (GL.data.icons ? `<span class="giicon" style="--x:${cell % 32};--y:${cell >> 5}" ${more}></span>` : "");
// a place a shop is in, shown by its name once explored (DQ IV: any of its maps)
const glAllMaps = () => !PRD && unlocked(GL.key, "maps");       // (the published edition's button: Libre alone, nothing of a journal)
const glPlaceSeen = (id) => !GL.seen || glAllMaps() || glOfficial("maps") || m4Group(id).maps.some((m) => GL.seen.maps.includes(m.id));
const glHidden = (names) => [...new Set(names)].sort((a, b) => (a === GL_UNKNOWN) - (b === GL_UNKNOWN));      // (what is not known yet: last, once)
function glSoldAt(i) {                                      // (a place named once explored, or its shop unlocked)
  const nes = !!GL.data.maps, sells = (s) => !["prizes", "medals", "trade", "curse"].includes(s.kind) && s.lists.some((l) => (l.items || []).some((x) => (nes ? x.name === i.name : x.n === i.n)));
  return glHidden(glShops().filter(sells).map((s) => (glOpenTab("items") || glShopKnown(s) || (!nes && glPlaceSeen(s.map)) ? s.place : GL_UNKNOWN)));
}
// where a chest (DQ IV: a chest, a jar, a drawer) holds it, its place named once seen
function glFoundAt(i) {
  if (GL.data.maps4) return glHidden((i.found || []).filter(m4Group).map((id) => (glOpenTab("items") || glPlaceSeen(id) ? m4Place(id) : GL_UNKNOWN)));
  const seen = (m) => !GL.seen || glOpenTab("items") || glAllMaps() || glOfficial("maps") || GL.seen.maps.includes(m.number);
  return GL.data.maps ? glHidden(GL.data.maps.groups.flatMap((g) => g.maps).filter((m) => (m.chests || []).some((c) => c.name === i.name)).map((m) => (seen(m) ? glMapName(m) : GL_UNKNOWN))) : [];
}
// (a question mark in the game's own letters, made big: the sheet of one not known yet)
const glItemQ = () => `<span class="giq" style='font-family:"${glFamily()}",serif' aria-hidden="true">?</span>`;
function glItemUnknown() {
  const q = `<p class="mystery">${GL_UNKNOWN}</p>`, part = (k) => `<section><h4>${esc(t("gl.item." + k, { who: GL.data.wearers && GL.data.wearers[6] ? GL.data.wearers[6].name : "" }))}</h4>${q}</section>`;
  return `<div class="gihead">${glItemQ()}<h3>${GL_UNKNOWN}</h3></div>${q}${["fx", "wear", "price", "sold", "drop", "found"].map(part).join("")}`;
}
// A list on the left, numbered, on two columns read from left to right, then down (the items by kind), the sheet of the
// one chosen on the right; a click in the list brings its sheet. One not known: "???" in the list, its sheet a question mark and
// "???", a click on it unlocks it; one unlocked by hand: a click on its sheet hides it again (their tooltips say which).
// rows: [{b: its bonus key, num, name: its name or null, icon: html, more: html after its name, known, hand, head: a heading before it}]; o: {tab, sheet(r), at, pick(r, card, again: its sheet drawn again), most: the widest a column needs;
// a row that holds several things: on(r), the one its sheet shows ({b, known, hand, name, num}; the sheet also says what is not known of it), all: every key}
function glShelf(box, rows, o) {
  const on = o.on || ((r) => r);
  const tip = (r) => (!r.known ? ` title="${esc(glBuyLabel(r.b))}"` : r.hand ? ` title="${esc(t("bonus.hide"))}"` : "");
  const card = (r) => ((r = on(r)), `<article class="gisheet panel${r.known ? "" : " unmet"}${r.hand ? " glmanual" : ""}${r.known && !r.hand ? "" : " glclick"}${
    glCame(r.b, r.hand) ? " glreveal" : ""}" data-v="${esc(r.b)}"${tip(r)}></article>`);
  const fill = (r, el) => { if (!el.dataset.ready) { const x = on(r); el.dataset.ready = 1; el.innerHTML = (x.known && !x.hand ? "" : glPress(!x.known, x.known ? t("bonus.hide") : glBuyLabel(x.b), x.known ? x.name : x.num)) + (x.known || o.on ? o.sheet(r) : glItemUnknownOf(r)); } };
  const aside = `<aside class="glshelfl panel">${rows.map((r) => `${r.head || ""}<button type="button" class="glirow${r.known ? "" : " unmet"}${r.hand ? " glmanual" : ""}${glCame(r.b, r.hand) ? " glreveal" : ""}" data-v="${esc(r.b)}">
      <span class="ginum muted small">${r.num}</span><span class="giname">${r.icon || ""}${r.known ? `<span>${esc(r.name || GL_UNKNOWN)}</span>${r.more || ""}` : `<span class="mystery">${GL_UNKNOWN}</span>`}</span></button>`).join("")}</aside>`;
  box.classList.add("glshelves"); box.dataset.shelf = o.tab;
  let at = -1;
  const click = (ev, k) => {                                  // (the sheet shown: a click unlocks it, or hides it again)
    const r = on(rows[k]);
    if (k !== at || ev.target.closest("button:not(.glpress), .ftclick") || (r.known && !r.hand)) return;
    if (!r.known) glBuy(r.b); else glHide(r.b, o.all || rows.map((x) => x.b));
  };
  box.innerHTML = aside + `<div class="glshelf"></div>`;
  const list = [...box.querySelectorAll(".glshelfl button.glirow")], place = box.querySelector(".glshelf"), side = box.firstElementChild;
  side.classList.add("measured");                             // (as many columns as there is room for: as wide as the names known, but the few longest, written smaller where they do not fit)
  const wide = list.map((x) => x.getBoundingClientRect().width), named = wide.filter((w, k) => rows[k].known).sort((a, b) => b - a), cell = Math.min(o.most || 1e4, Math.ceil(named[Math.floor(named.length * .04)] || Math.max(0, ...wide)) + 1);
  const small = list.flatMap((x, k) => { const n = wide[k] > cell && x.querySelector(".giname > span:not(.gsicon, .giicon, .gssigns, .small)"); return n ? [[n, wide[k], n.getBoundingClientRect().width]] : []; });
  side.style.setProperty("--cell", cell + "px");
  side.classList.remove("measured");
  const room = small.length ? list[0].getBoundingClientRect().width : 0;
  small.forEach(([n, all, w]) => (n.style.fontSize = Math.min(100, Math.floor(Math.max(.8, 1 - (all - room) / w) * 1000) / 10) + "%"));
  const go = (k, first) => {
    at = k; list.forEach((x, j) => x.setAttribute("aria-pressed", j === k)); list[k].scrollIntoView({ block: "nearest" });
    place.innerHTML = card(rows[k]); const el = place.firstElementChild;
    fill(rows[k], el); o.pick(rows[k], el, () => go(k));
    if (!first) { el.classList.remove("glreveal"); void el.offsetWidth; el.classList.add("glreveal"); }
    el.onclick = (ev) => click(ev, k);
    return el;
  };
  list.forEach((x, k) => (x.onclick = () => go(k)));
  if (rows.length) go(Math.max(0, o.at), true);
  arrowList(box.querySelector(".glshelfl"), "button.glirow", (x) => x.click(), "grid");
}
const glItemUnknownOf = (r) => (r.b.startsWith("item.") ? glItemUnknown() : /^(shop|zone)\./.test(r.b) ? glShopUnknown() : glBeastUnknown(r.num));
function glItemSheet(i) {
  const list = (a) => (a.length ? `<ul>${a.map((x) => `<li>${esc(x)}</li>`).join("")}</ul>` : ""), line = (a) => (a.length ? `<p>${esc(a.join(", "))}</p>` : ""), part = (k, html, vars) => (html ? `<section><h4>${esc(t("gl.item." + k, vars))}</h4>${html}</section>` : "");
  const does = GL_ITEM_STATS.filter((k) => i[k] != null).map((k) => `${glItemStat(k)} +${i[k]}`)
    .concat((i.fx || []).map(([k, a, b, c]) => t("gl.ifx." + k, { a: k === "raise" ? glItemStat(a) : a || GL_UNKNOWN, b, c })), i.use ? [t("gl.iuse." + i.use)] : []);
  const wear = (i.wear || []).map((k) => [GL.data.wearers[k], k]).map(([w, k]) => glItemIcon(w.icon, `role="img" title="${esc(w.name || t(k ? "gl.map4.heroine" : "gl.map4.hero"))}" aria-label="${esc(w.name || t(k ? "gl.map4.heroine" : "gl.map4.hero"))}"`)).join("");
  const n = (v) => v.toLocaleString(LANG), costs = [...(i.kind === "key" ? [] : [["buy", i.price ? i.price.filter((v, k, all) => all.indexOf(v) === k).map(n).join("-") : "--"], ["sell", i.sell ? n(i.sell) : "--"]]),
    ...(i.tokens ? [["casino", t("gl.item.tokens", { n: n(i.tokens) })]] : []), ...(i.medals ? [["medals", n(i.medals)]] : [])];
  const drops = glHidden(GL.data.models.filter((m) => m.kind === "monsters" && m.drop === i.n).map((m) => (glOpenTab("items") || (glMet(m) && glDropKnown(m)) ? glName(m) + (m.rate > 1 ? ` (1/${n(m.rate)})` : "") : GL_UNKNOWN)));
  return `<div class="gihead">${glItemIcon(i.icon)}<h3>${esc(i.name || GL_UNKNOWN)}</h3></div>${i.desc ? `<p>${esc(i.desc)}</p>` : ""}${
    part("fx", list(does))}${part("wear", wear && `<div class="giwear">${wear}</div>`)}${
    part("price", costs.length ? `<dl>${costs.map(([k, v]) => `<dt>${esc(t("gl.item." + k))}</dt><dd>${esc(v)}</dd>`).join("")}</dl>` : "")}${
    part("sold", line(glSoldAt(i)))}${part("drop", line(drops))}${part("found", line(glFoundAt(i)))}${(i.said || []).length ? part("said", `<p class="muted">${esc(i.said.join(" "))}</p>`, { who: GL.data.wearers[6].name }) : ""}`;
}
function glItems(fresh) {
  const its = GL.data.items, box = $("gl-grid");
  box.onwheel = box.onpointerdown = box.onpointermove = box.onpointerup = box.onpointercancel = box.ondblclick = null;
  box.style.backgroundImage = "";
  box.style.setProperty("--icons", GL.data.icons ? `url("${GL.data.icons}")` : "none");
  // (by kind, by their number in the game: glShelf)
  const one = Math.min(...its.map((i) => i.n)) === 0 ? 1 : 0;      // (numbered from 1, whatever the game counts from)
  const rows = GL_ITEM_KINDS.flatMap((k) => {
    const all = its.filter((i) => i.kind === k).sort((a, b) => a.n - b.n);
    return all.map((i, j) => ({ b: "item." + i.n, num: i.n + one, name: i.name, icon: glItemIcon(i.icon), known: glItemKnown(i), hand: glItemKnown(i) && glByHand("items", glItemMine(i), "item." + i.n), i,
      head: j ? "" : `<h3 class="glirow" aria-level="2"><span>${esc(t("gl.ikind." + k))}<span class="jcount">${all.filter(glItemKnown).length}/${all.length}</span></span></h3>` }));
  });
  glShelf(box, rows, { tab: "items", sheet: (r) => glItemSheet(r.i), at: rows.findIndex((r) => GL.item && GL.item.key === GL.key && r.i.n === GL.item.n),
    pick: (r) => { GL.item = { key: GL.key, n: r.i.n }; } });
  if (fresh) animateIn(box, 0);
}

// --- an enemy's stats and drop, and its battle's window (Dragon Warrior, Dragon Quest) ---
const GL_STATS = ["hp", "atk", "def", "gold", "exp"];
const glStats = () => (GL.data.battle.exact ? ["hp", "mp", "atk", "def", "agi", "gold", "exp"] : GL_STATS);     // (DQ IV: its MP and agility too)
// the item it may drop: "--" none (Dragon Warrior's never drop one), "???" one not known yet (the glossary)
// (DQ IV's: shown once it dropped in the game, or bought: glDropKnown)
const glDropOf = (m) => { const i = m.drop && glItemOf(m.drop); return !i ? "--" : glDropKnown(m) ? i.name || GL_UNKNOWN : GL_UNKNOWN; };
const glDropKnown = (m) => glAll() || !GL.seen || !GL.seen.drops || GL.seen.drops.includes(m.n) || glOwned("drop." + m.n);
const glStatLabel = (k) => GL.data.battle.texts[k] || t("gl.stat." + k);
// an enemy's stat as its window shows it: the game's, never changing in the battle; one the game draws
// at each battle, its lowest and highest ("3-4"): its HP (a quarter of them at most taken off; not the Dragonlord's true
// form), its gold (192 to 255 / 256 of it)
function glEnemyStat(m, k) {
  const v = m.stats[k];
  if (GL.data.battle.exact) return String(v);              // (DQ IV: as its table has them)
  const range = (lo, hi) => (lo === hi ? String(hi) : `${lo}-${hi}`);
  if (k === "hp" && m.phase !== 2) return range(v - (((v * 255) >> 8) >> 2), v);
  if (k === "gold") return range((v * 192) >> 8, (v * 255) >> 8);
  return String(v);
}
// the battle's window drawn: its background (CmbtBGPlcmntTbl's order), then the enemy
function glPaintBattle(ctx, scene, m, off = 0) {               // (off: from there, a part of it)
  const B = GL.data.battle, BW = scene.w, BH = scene.h, raw = atob(scene.px), brgb = scene.palette.map((c) => glRgb(c)), img = new ImageData(BW, BH);
  for (const [bx, by] of B.order) {
    for (let y = by * 8; y < by * 8 + 16; y++) for (let x = bx * 8; x < bx * 8 + 16; x++) {
      const i = y * BW + x, c = brgb[raw.charCodeAt(i)];
      img.data[4 * i] = c[0]; img.data[4 * i + 1] = c[1]; img.data[4 * i + 2] = c[2];
    }
  }
  for (let i = 3; i < img.data.length; i += 4) img.data[i] = 255;
  const f = m.frames[0], rgb = m.palettes[f.pal].map((c) => c && glRgb(c)), px = atob(f.px), [ox, oy] = m.at;
  for (let i = 0; i < px.length; i++) {
    const c = rgb[px.charCodeAt(i)], x = ox + (i % f.w), y = oy + Math.floor(i / f.w);
    if (c && x >= 0 && y >= 0 && x < BW && y < BH) { const j = 4 * (y * BW + x); img.data[j] = c[0]; img.data[j + 1] = c[1]; img.data[j + 2] = c[2]; }
  }
  ctx.putImageData(img, off, off);
}

// The bestiary: as the items, a list beside one enemy's sheet, one enemy at a time: its
// picture alone, its moves at rest, its stats and drop, its phases
const glSprite = (m) => ({ ...m, kind: "sprite", _img: null });       // (without its battle's scenery)
// (a monster's room as the game draws it, its first picture's pieces, without loading its texture: how far it reaches
// each side of the point it stands on, over it and under it)
function glExtent(m) {
  let side = 1, up = 1, down = 0;
  for (const [ci, , x, y, sx, sy, rot] of m.frames[0].parts) {
    const [, , w, h, mx, my] = m.cells[ci], c = Math.cos(rot), s = Math.sin(rot), ox = x + m.at[0] - m.feet[0], oy = y + m.at[1] - m.feet[1];
    for (const [px, py] of [[-mx, -my], [w - mx, -my], [-mx, h - my], [w - mx, h - my]]) {
      const X = ox + px * sx * c - py * sy * s, Y = oy + px * sx * s + py * sy * c;
      side = Math.max(side, Math.abs(X)); up = Math.max(up, -Y); down = Math.max(down, Y);
    }
  }
  return [side, up, down];
}
// (the room of the biggest monsters: every one drawn at their scale, a slime smaller than the last boss; the two that go beyond it, in all their forms,
// at a smaller one of their own: DQ V's and VI's made all the others tiny)
function glBeastRoom(forms) {
  if (!GL.beastSize || GL.beastSize.key !== GL.key) {
    const all = GL.data.models.filter((m) => m.kind === "monsters" || m.kind === "forms").map(glExtent);
    GL.beastSize = { key: GL.key, room: [0, 1, 2].map((k) => all.map((x) => x[k]).sort((a, b) => b - a)[Math.min(2, all.length - 1)]) };
  }
  return GL.beastSize.room.map((v, k) => Math.max(v, ...forms.map((f) => glExtent(f)[k])));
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
// The bestiary: a list of its monsters' names beside the sheet of the one chosen: its name, its picture on the scenery of its battles,
// playing its moves at rest, the sceneries it is met on (each a real one: its places, their times of the day), its stats and its drop
// (shown once got from it in the game, or revealed by a click on its "???"); a monster of the game's changes of form (Psaro, Aamon): a button
// for its next form, back to the first after the last.
// One not met: "???", its sheet a question mark and "???", a button to unlock it (hidden again by another).
const glFormsOf = (m) => (m.forms && !m.looks && !m.stances ? m.forms : [m.n]).map((n) => GL.data.models.find((x) => x.n === n && (x.kind === "forms" || x === m))).filter(Boolean);
const glSceneUrl = (name, small) => `/gallery/${GL.key}/scene.${name}${small ? ".small" : ""}.jpg`;
// a scenery's times of the day that look different: [[the time, its map]]
function glTimesOf(id) {
  const S = GL.data.battle.scenes[id], seen = new Set();
  return S ? [2, 3, 4, 1].filter((n) => S.times[n] && !seen.has(S.times[n]) && seen.add(S.times[n])).map((n) => [n, S.times[n]]) : [];
}
// A monster on a scenery, both as the game shows them (every monster and scenery at one scale, a pixel of the game a whole
// number of the screen's; each form of a boss at its own place, from the same point), once both are there
async function glFight(place, f, map, forms) {
  const W = place.clientWidth, H = place.clientHeight, d = devicePixelRatio || 1, whole = (v) => Math.round(v * d) / d;
  if (!W) return;
  const want = (place.want = {}), [side, up, down] = glBeastRoom(forms), k = glSnap(0.82 * Math.min(W / 2 / side, H / (up + down))), at = [whole(W / 2), whole((H + (up - down) * k) / 2)];
  const [scene] = await Promise.all([map ? m4Battle(place, map, k, at) : null, glAtlases({ models: [f] })]);
  if (place.want !== want || !place.isConnected) return;
  const cv = document.createElement("canvas"), p = glPlayer(cv, glSprite(f));
  p.k = k; glPose(p);
  Object.assign(cv.style, { left: at[0] + (f.at[0] - f.feet[0]) * k + "px", top: at[1] + (f.at[1] - f.feet[1]) * k + "px" });
  if (scene) scene.show(); else place.querySelectorAll(".m4cv").forEach((x) => x.remove());
  place.querySelectorAll("canvas:not(.m4cv)").forEach((x) => x.remove()); place.append(cv);
  place.fight = { k, at, cv, p, look: scene && scene.look };  // (what it does is played there: fights.js)
  glRest(p);
}
// where it is met: a small picture a place, the times of the day beside them (those at which the scenery shown looks the same: greyed)
function glSceneBar(m, id, time) {
  const all = (m.scenes || []).filter((x) => glTimesOf(x.id).length), has = new Set(glTimesOf(id).map(([n]) => n)), map = (x) => (glTimesOf(x.id).find(([n]) => n === time) || glTimesOf(x.id)[0])[1];
  const names = (x) => glHidden(x.at.map((a) => (!a ? t("gl.map4.world") : !m4Group(a) ? "" : glAll() || glPlaceSeen(a) ? m4Place(a) : GL_UNKNOWN)).filter(Boolean)).join(", ");
  return (all.length < 2 ? "" : `<div class="gibgrow slide" role="radiogroup" aria-label="${esc(t("gl.view.bg"))}">${all.map((x) =>
    `<button type="button" role="radio" class="gibg" aria-checked="${x.id === id}" aria-pressed="${x.id === id}" data-bg="${x.id}" title="${esc(names(x))}" aria-label="${esc(names(x))}"><img src="${glSceneUrl(map(x), true)}" alt="" draggable="false"></button>`).join("")}</div>`)
    + `<div class="seg gibgtime" role="radiogroup" aria-label="${esc(t("gl.map4.time"))}">${[2, 3, 4].map((n) =>
      `<button type="button" role="radio" aria-checked="${n === time}" aria-pressed="${n === time}" data-time="${n}"${has.has(n) ? "" : ` disabled title="${esc(t("gl.view.time.none"))}"`}>${esc(t("gl.map4.time." + n))}</button>`).join("")}</div>`;
}
function glBeastSheet(m, form, num) {
  const forms = glFormsOf(m), f = forms[form % forms.length] || m, B = GL.data.battle;
  const bgs = !B.scenes && m.scenes && m.scenes.length > 1 ? m.scenes : [];      // (Dragon Warrior: met outside and in the dungeons, its background chosen)
  const drop = !m.drop ? "--" : glDropKnown(m) ? esc(glDropOf(m)) : `<button type="button" class="btn small gldrop" data-d="${m.n}">${GL_UNKNOWN}</button>`;
  const more = (forms.length > 1 ? `<button type="button" class="btn small glform">${esc(t("gl.form.next"))}</button>` : "") + (bgs.length ? `<div class="opts glbgs" role="radiogroup" aria-label="${esc(t("gl.view.bg"))}" title="${esc(t("gl.view.bg"))}">${
    bgs.map((k) => `<button type="button" role="radio" class="opt" aria-checked="${k === m.battle}" data-bg="${k}">${esc(t("gl.view.bg." + k))}</button>`).join("")}</div>` : "");
  return `<div class="gihead"><span class="ginum">${num}</span><h3>${esc(glName(f))}</h3></div><div class="gimon glbdon"><div class="gimonbox"></div></div>${B.scenes ? `<div class="gibgs"></div><div class="ftacts" role="group" aria-label="${esc(t("gl.view.action"))}"></div>` : ""}
    <section><dl>${glStats().map((k) => `<dt>${esc(glStatLabel(k))}</dt><dd>${esc(glEnemyStat(f, k))}</dd>`).join("")}<dt>${esc(t("gl.stat.drop"))}</dt><dd>${drop}</dd>${m.joins ? `<dt>${esc(t("gl.stat.joins"))}</dt><dd title="${esc(t("gl.stat.joins.d"))}">${m.joins.map((n) => "1/" + n).join(" · ")}</dd>` : ""}</dl></section>${gpMetHtml(m.looks || m.stances ? m.forms : [m.n])}
    ${more ? `<section class="giacts">${more}</section>` : ""}`;
}
const glBeastUnknown = (num) => `<div class="gihead"><span class="ginum">${num}</span><h3>${GL_UNKNOWN}</h3></div><div class="gimon"><div class="gimonbox">${glItemQ()}</div></div>
  <section><dl>${glStats().concat("drop").map((k) => `<dt>${esc(k === "drop" ? t("gl.stat.drop") : glStatLabel(k))}</dt><dd class="mystery">${GL_UNKNOWN}</dd>`).join("")}</dl></section>`;
function glBeasts(fresh) {
  const list = GL.data.models.filter((m) => m.kind === "monsters"), box = $("gl-grid");
  box.onwheel = box.onpointerdown = box.onpointermove = box.onpointerup = box.onpointercancel = box.ondblclick = null;
  box.style.backgroundImage = "";
  glGameFont();
  const forms = new Map(), bgs = new Map(), B = GL.data.battle;     // (the form each sheet shows, Dragon Warrior's background)
  const rows = list.map((m, i) => ({ b: "enemy." + m.n, num: i + 1, name: glName(m), known: glMet(m), hand: glMet(m) && glByHand("monsters", glSeenAs(m, "seen"), "enemy." + m.n), m,
    head: i ? "" : `<h3 class="glirow" aria-level="2"><span>${esc(t("gl.monsters"))}<span class="jcount">${list.filter(glMet).length}/${list.length}</span></span></h3>` }));
  const draw = (r, card) => {
    const m = r.m, all = glFormsOf(m), form = forms.get(m.n) || 0, f = all[form % all.length] || m, place = card.querySelector(".gimonbox"), chosen = bgs.get(m.n);
    if (B.scenes) {
      const own = (m.scenes || []).filter((x) => glTimesOf(x.id).length), id = chosen || (own[0] && own[0].id), times = id ? glTimesOf(id) : [], [time, map] = times.find(([n]) => n === GL.beastTime) || times[0] || [];
      const bar = card.querySelector(".gibgs");
      bar.innerHTML = id ? glSceneBar(m, id, time) : ""; bar.hidden = !bar.innerHTML;
      arrowList(bar.querySelector(".gibgrow") || bar, ".gibg", (x) => x.click(), true);
      if (bar.querySelector(".slide")) slideRow(bar.querySelector(".slide"));
      if (id) arrowList(bar.querySelector(".gibgtime"), "button:not(:disabled)", (x) => x.click(), true);
      const again = (sel) => { draw(r, card); const x = card.querySelector(sel); if (x) { x.focus(); x.scrollIntoView({ block: "nearest", inline: "nearest" }); } };
      bar.querySelectorAll(".gibg").forEach((x) => (x.onclick = () => { bgs.set(m.n, x.dataset.bg); again(`.gibg[data-bg="${x.dataset.bg}"]`); }));
      bar.querySelectorAll("[data-time]").forEach((x) => (x.onclick = () => { GL.beastTime = +x.dataset.time; again(`[data-time="${x.dataset.time}"]`); }));
      glFight(place, f, map, all);
      if (card.ftof !== f.n) { card.ftof = f.n; ftActs(place, card.querySelector(".ftacts"), f, m.stances ? m.forms : null); }
      if (form % all.length < all.length - 1) ftView(f.n, all[form % all.length + 1].n);      // (its change of form, ready)
      return;
    }
    // (Dragon Warrior, Dragon Quest: on its battle's background, as the game shows it, over the whole sheet, a pixel of the game a whole number of the screen's)
    place.innerHTML = "<canvas></canvas>";
    const cv = place.firstChild, kinds = m.scenes || ["dungeon"], sc = B[kinds.includes(chosen) ? chosen : m.battle || kinds[0]] || B.dungeon, d = devicePixelRatio || 1;
    cv.width = sc.w; cv.height = sc.h; cv.className = "hd glbd";
    glPaintBattle(cv.getContext("2d"), sc, f);
    const W = place.clientWidth, H = place.clientHeight, over = Math.ceil(W * d / sc.w) / d, k = H / over >= sc.h * 0.75 ? over : glSnap(Math.min(W / sc.w, H / sc.h));
    Object.assign(cv.style, { width: sc.w * k + "px", height: sc.h * k + "px", left: Math.round((W - sc.w * k) / 2 * d) / d + "px" });
  };
  glShelf(box, rows, { tab: "monsters", sheet: (r) => glBeastSheet(r.m, 0, r.num), at: rows.findIndex((r) => GL.beast && GL.beast.key === GL.key && r.m.n === GL.beast.n),
    pick: (r, card) => {
      forms.delete(r.m.n); bgs.delete(r.m.n);                // (its sheet made again: its first form, its own background)
      if (r.known) draw(r, card);
      if (glNew(r.m)) { GL.viewed.enemies.push(r.m.n); markViewed(GL.key, "enemies", [r.m.n], GL.viewed); glTabs(); }     // (its sheet seen: no longer new)
      GL.beast = { key: GL.key, n: r.m.n };
      card.querySelectorAll(".gpmet [data-z]").forEach((b) => (b.onclick = () => { GL.zone = { key: GL.key, time: 2, ...GL.zone, id: b.dataset.z }; glGo("groups"); }));
      const f = card.querySelector(".glform");
      if (f) f.onclick = async () => {                       // (its next form, changed into as in the game, back to the first after the last)
        const all = glFormsOf(r.m), at = (forms.get(r.m.n) || 0) % all.length, place = card.querySelector(".gimonbox");
        if (place.ftbusy) { if (place.ftend) place.ftend(); return; }
        if (at < all.length - 1 && B.scenes) await ftChange(place, all[at].n, all[at + 1].n);
        if (!card.isConnected) return;
        forms.set(r.m.n, at + 1);
        const g = all[(at + 1) % all.length] || r.m;
        card.querySelector(".gihead h3").textContent = glName(g);
        card.querySelectorAll("dd:not(:last-child)").forEach((dd, k) => (dd.textContent = glEnemyStat(g, glStats()[k])));
        draw(r, card);
      };
      card.querySelectorAll(".glbgs .opt").forEach((o) => (o.onclick = () => {
        bgs.set(r.m.n, o.dataset.bg);
        card.querySelectorAll(".glbgs .opt").forEach((x) => x.setAttribute("aria-checked", x === o));
        draw(r, card);
      }));
      if (GL.beastResize) GL.beastResize.disconnect();        // (the window made larger or smaller: drawn again at its scale)
      let was = "";
      GL.beastResize = new ResizeObserver(([e]) => { const now = e.contentRect.width + "x" + e.contentRect.height; if (was && was !== now && card.isConnected) draw(r, card); was = now; });
      if (r.known) GL.beastResize.observe(card.querySelector(".gimonbox"));
      const d = card.querySelector(".gldrop");
      if (d) d.onclick = async () => {
        if (!PRD) { glBuy("drop." + d.dataset.d); return; }
        await setUnlocked(GL.key, "drop." + d.dataset.d, true);
        const dd = d.parentNode; dd.classList.add("glreveal"); dd.textContent = glDropOf(r.m);
      };
    } });
  if (fresh) animateIn(box, 0);
}
