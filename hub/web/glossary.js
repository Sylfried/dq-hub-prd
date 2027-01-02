// A game's items (a table, a row unfolding into its sheet) and its monsters (the bestiary: its list on the left, the sheet of the one chosen beside it).
"use strict";

// --- the items: every item of the game by kind (hub/gallery.py ITEM_KINDS; no debug one), each shown once owned in the game, or by hand; its row unfolded: all that the game has of it ---
const GL_ITEM_KINDS = ["weapon", "armor", "shield", "helmet", "accessory", "tool", "key"];     // (the armours before the shields)
const GL_ITEM_STATS = ["atk", "def", "str", "agi", "wis", "luck", "style"];
const glHasItems = () => !!(GL.data && GL.data.items && GL.data.items.length);
const glItemKnown = (i) => !GL.seen || glItemMine(i) || glOwned("item." + i.n);     // (the items: a button of their own to unlock them)
// (shown only because it, or its tab, was shown by hand: not got in the game, nor given)
const glByHand = (tab, mine, b) => !glGiven(tab) && (unlocked(GL.key, tab) || unlocked(GL.key, b)) && !mine;
const glItemMine = (i) => !!GL.seen && (GL.seen.items || []).includes(i.n);
const glItemOf = (n) => (GL.data.items || []).find((i) => i.n === n);
// an item in all its states: itself, then what the smith makes of it (DQ VI: hub/gallery56.py items)
const glStates = (i) => { const all = [i]; while (all[all.length - 1].better) all.push(glItemOf(all[all.length - 1].better)); return all; };
const glBase = (i) => (i.of ? glBase(glItemOf(i.of)) : i);
const glItemStat = (k) => (GL.data.stats && GL.data.stats[k]) || glStatLabel(k);
// a cell of the game's icons (hub/gallery.py: 32 x 32 pixels, 32 a row), none in a game without any
const glItemIcon = (cell, more = "") => (GL.data.icons ? `<span class="giicon" style="--x:${cell % 32};--y:${cell >> 5}" ${more}></span>` : "");
// a place a shop is in, shown by its name once explored (DQ IV: any of its maps)
const glPlaceSeen = (id) => !GL.seen || glGiven("maps") || !m4Group(id) || m4Group(id).maps.some((m) => GL.seen.maps.includes(m.id));      // (none: a world itself)
const glHidden = (names) => [...new Set(names)].sort((a, b) => (a === GL_UNKNOWN) - (b === GL_UNKNOWN));      // (what is not known yet: last, once)
function glSoldAt(i) {                                      // (a place named once explored, or its shop unlocked)
  const nes = !!GL.data.maps, sells = (s) => !["prizes", "medals", "trade", "curse"].includes(s.kind) && s.lists.some((l) => (l.items || []).some((x) => (nes ? x.name === i.name : x.n === i.n)));
  return glHidden(glShops().filter(sells).map((s) => (glOpenTab("items") || glShopKnown(s) || (!nes && glPlaceSeen(s.map)) ? s.place : GL_UNKNOWN)));
}
// where a chest (DQ IV: a chest, a jar, a drawer) holds it, its place named once seen
function glFoundAt(i, how = "found") {                        // (how: found in a container, or given by the story)
  if (GL.data.maps4) return glHidden((i[how] || []).filter((id) => m4Group(id) || m4World(id) >= 0).map((id) => (glOpenTab("items") || glPlaceSeen(id) ? (m4Group(id) ? m4Place(id) : m4Name(id)) : GL_UNKNOWN)));
  const seen = (m) => glOpenTab("items") || glMapSeen(m);
  return GL.data.maps && how === "found" ? glHidden(GL.data.maps.groups.flatMap((g) => g.maps).filter((m) => (m.chests || []).some((c) => c.name === i.name)).map((m) => (seen(m) ? glMapName(m) : GL_UNKNOWN))) : [];
}
// (a question mark in the game's own letters, made big: the sheet of one not known yet)
const glItemQ = () => `<span class="giq" style='font-family:"${glFamily()}",serif' aria-hidden="true">?</span>`;
// A list, numbered, read from left to right, then down, on as many columns as there is room for (none for a thing alone), the sheet of the
// one chosen beside it; a click in the list brings its sheet. One not known: "???" in the list, its sheet a question mark and
// "???", a click on it unlocks it; one unlocked by hand: a button in its sheet's corner hides it again.
// rows: [{b: its bonus key, num, name: its name or null, icon: html, more: html after its name, known, there: its mark in the adventure followed (gallery.js glThere), hand, head: a heading before it}]; o: {tab, look: its sheet's class, sheet(r), at, ready(r): what its sheet shows, read first (null: it is all there), pick(r, card), most: the widest a column needs}
function glShelf(box, rows, o) {
  const card = (r) => `<article class="panel gisheet ${o.look || ""}${r.known ? "" : " unmet"}${r.hand ? " glmanual" : ""}${glCame(r.b, r.hand) ? " glreveal" : ""}" data-v="${esc(r.b)}">${
    r.known && !r.hand ? "" : glPress(!r.known, t(r.known ? "bonus.hide" : "bonus.unveil"), r.known ? r.name : r.num, r.known)}${o.sheet(r)}</article>`;
  box.classList.add("glshelves"); box.classList.toggle("alone", rows.length < 2); box.dataset.shelf = o.tab;
  box.innerHTML = `<div class="glsh"><aside class="glshelfl panel">${rows.map((r) => `${r.head || ""}<button type="button" class="glirow${r.known ? "" : " unmet"}${r.hand ? " glmanual" : ""}${glCame(r.b, r.hand) ? " glreveal" : ""}" data-v="${esc(r.b)}">
      <span class="ginum muted small">${r.num}</span><span class="giname">${r.icon || ""}${r.known ? `<span>${esc(r.name || GL_UNKNOWN)}</span>${r.more || ""}` : `<span class="mystery">${GL_UNKNOWN}</span>`}</span>${(r.known && r.there) || ""}</button>`).join("")}</aside><div class="glshelf"></div></div>`;
  const side = box.querySelector(".glshelfl"), list = [...side.querySelectorAll("button.glirow")], place = box.querySelector(".glshelf");
  side.classList.add("measured");                             // (as many columns as there is room for: as wide as the names known, but the few longest, cut short: app.js runName)
  const wide = list.map((x) => x.getBoundingClientRect().width), named = wide.filter((w, k) => rows[k].known).sort((a, b) => b - a), cell = Math.min(o.most || 1e4, Math.ceil(named[Math.floor(named.length * .04)] || Math.max(0, ...wide)) + 1);
  side.style.setProperty("--cell", cell + "px");
  side.classList.remove("measured");
  let at = -1;
  const go = (k, first, html = card(rows[k])) => {
    const scene = place.querySelector(".gimonbox");
    if (k === at) return;
    if (scene && scene.ftend) scene.ftend();                  // (what plays there ends: its sheet goes)
    list.forEach((x, j) => x.setAttribute("aria-pressed", j === k)); list[k].scrollIntoView({ block: "nearest" });
    const el = first ? ((place.innerHTML = html), place.firstElementChild) : swap(place, html);
    at = k;
    if (!el.querySelector("button, a")) el.tabIndex = 0;      // (its text alone: the keyboard scrolls it)
    o.pick(rows[k], el, (then) => onceReady(side, read(k), () => { at = -1; go(k); if (then) then(place.firstElementChild); }));
    const press = el.querySelector(".glpress"), r = rows[k];
    if (press) press.onclick = () => (r.known ? glHide(r.b) : glUnveil(r.b));
    setTimeout(async () => {                                // (those beside it, then all the others, the nearest first, read ahead: nothing to wait for then)
      for (const j of rows.map((_, j) => j).sort((a, b) => Math.abs(a - k) - Math.abs(b - k))) {
        if (k !== at || !place.isConnected || GL.data !== of) return;
        await read(j).catch(() => {});
        if (Math.abs(j - k) < 3 && o.near) await o.near(rows[j]);
        await new Promise((ok) => requestIdleCallback(ok, { timeout: 200 }));
      }
    }, 300);
  };
  const of = GL.data, read = (k, html = card(rows[k])) => Promise.all([o.ready && o.ready(rows[k]), picturesOf(html)]);
  list.forEach((x, k) => {
    x.onclick = () => { if (k !== at) { const html = card(rows[k]); onceReady(side, read(k, html), () => go(k, false, html)); } };
    x.onpointerenter = () => { clearTimeout(side.over); side.over = setTimeout(() => { if (k === at || !place.isConnected || GL.data !== of) return; read(k).catch(() => {}); if (o.near) o.near(rows[k]); }, 30); };      // (the one under the pointer too)
  });
  if (rows.length) go(Math.max(0, o.at), true);
  arrowList(side, "button.glirow", (x) => x.click(), "grid");
}
// what an item does; who wears it (their numbers in the game's list: GL.data.wearers); the monsters that drop it, one time in how many
const glFxText = ([k, ...of]) => { const [a, b, c, d] = of.map((v) => (Array.isArray(v) ? glList(v, k) : typeof v === "number" ? v.toLocaleString(LANG) : v)); return t("gl.ifx." + k, { a: k === "raise" ? glItemStat(of[0]) : k === "def" ? (of[0] > 0 ? "+" : "") + a : a || GL_UNKNOWN, b, c, d }); };
// when each effect counts, by its name (an item's: as it strikes, as its bearer is struck, as long as it is worn, at each step, used in a battle, used; what goes with the one before it: GL_FX_MORE)
const GL_FX = [["hit", /^(twice|part|group|all|fades|metal|dragons|undead|add\.|one|kill|wild|sleep|asleep|numb|poison|dizzy|drain|leech|recoil|cost)/, "M14 4h6v6L10 20l-2-2-3 3-2-2 3-3-2-2z"],
  ["guard", /^(magic|fires?|breath|less|more|ward|dodge|spikes|absorb|reflect|mirror|calm|charm|spells)/, "M12 3l8 3v6c0 5-3.500 8-8 9-4.500-1-8-4-8-9V6z"], ["walk", /^(walk|alone|floors)/, "M7 20l3-7-2-4 4-3 3 4 3 1M10 13l4 3 1 5M13 3.500v.01"],
  ["battle", /^use\./, "M4 4l12 12M20 4L8 16M4 16l4 4M20 16l-4 4"], ["use", /^(raise|heal|mp|iuse)/, "M8 13V5a1.500 1.500 0 013 0v6l5 1a3 3 0 013 3l-1 6H9l-5-6a1.500 1.500 0 012-2z"], ["worn", /./, "M4 7l5-3a3 3 0 006 0l5 3-2 5-2-1v10H8V11l-2 1z"]];
const GL_FX_MORE = /^(often|share|breaks)$/;
const glItemStats = (i) => GL_ITEM_STATS.filter((k) => i[k] != null).map((k) => `${glItemStat(k)} ${i[k] < 0 ? "" : "+"}${i[k]}`);
// its effects, those that count at the same time together: [[when (GL_FX's row), its effects]]
function glItemFx(i) {
  const by = new Map(GL_FX.map((x) => [x, []])); let now = GL_FX[3];
  for (const x of [...(i.fx || []), ...(i.use ? [["iuse", i.use]] : [])]) { if (!GL_FX_MORE.test(x[0])) now = GL_FX.find(([, which]) => which.test(x[0])); by.get(now).push(x); }
  return [...by].filter(([, all]) => all.length);
}
const glFxSays = (x) => (x[0] === "iuse" ? t("gl.iuse." + x[1]) : glFxText(x));
const glItemDoes = (i) => glItemStats(i).concat(glItemFx(i).flatMap(([, all]) => all.map(glFxSays)));
const glBold = (text) => text.split(/([+\-−]?\d+(?:[.,/]\d+)*(?:[ \u00a0\u202f]?%)?)/).map((x, i) => (i % 2 ? `<b>${esc(x)}</b>` : esc(x))).join("");      // (the numbers of a sentence stand out)
// how often it works, or how much of its damage goes through, by the enemy's resistance, from none to the most (two: the least and the most); what it is to resist, when the sheets name it
const glRates = (how, values, family) => `<div class="fxrate"><p>${esc(t("gl.rate." + how))}<span class="muted">${esc(family ? t("gl.rate.to", { a: family }) : t("gl.rate.by"))}</span></p><dl>${values.map((v, k) =>
  `<div style="--v: ${Math.min(100, v)}%"><dt>${esc(t("gl.rate." + (values.length > 2 ? k : 3 * k)))}</dt><dd>${esc(t("gl.odds.pct", { n: v.toLocaleString(LANG) }))}</dd></div>`).join("")}</dl></div>`;
const glFxList = (all, family) => `<ul>${all.filter(([k]) => !/^(often|share)$/.test(k)).map((x) => `<li>${glBold(glFxSays(x))}</li>`).join("")}</ul>${all.filter(([k]) => /^(often|share)$/.test(k)).map(([k, v]) => glRates(k, v, family)).join("")}`;
// several things in a sentence: spells and breaths, or percents ("100, 85, 40 or 0")
const glList = (all, k) => new Intl.ListFormat(LANG, { type: k === "often" || k === "share" ? "disjunction" : "conjunction" }).format(all.map((x) => (x[0] === "@" ? t("gl.kind." + x.slice(1)) : typeof x === "number" ? x.toLocaleString(LANG) : x)));
const glWearer = (k) => GL.data.wearers[k].name || t(!m4Four() ? "gl.char.hero" : k ? "gl.map4.heroine" : "gl.map4.hero");
// (those of the party who joined it already: the others are not told; DQ IV's hero, one or the other)
const glAllyKnown = (n) => !GL.seen || !GL.seen.members || alLevel(n) != null || glOwned("ally." + n);
const glWorn = (i) => (i.wear || []).filter((k) => glAllyKnown(GL.data.wearers[k].n));
const glDroppers = (i) => glHidden(GL.data.models.filter((m) => m.kind === "monsters" && m.drop === i.n).map((m) => (glOpenTab("items") || (glMet(m) && glDropKnown(m)) ? glName(m) + (m.rate > 1 ? ` (1/${m.rate.toLocaleString(LANG)})` : "") : GL_UNKNOWN)));
const glItemCost = (i) => (i.price ? [...new Set(i.price)] : []);      // (the least and the most it is sold for)
// (its effects, told apart by when they count)
const glFxParts = (i) => glItemFx(i).map(([[k, , d], all]) => `<div class="fxg" data-fx="${k}"><h5 aria-level="4">${glIcon(d, 15)}${esc(t("gl.fx." + k))}</h5>${glFxList(all)}</div>`).join("");
// The table's columns, those the game has something for: {its heading, what it is sorted by (one without: last), its cell}; the party's first ten in the order of the game, those who wear it lit, then how many more
const GI_WHO = 10;
function glItemCols(num) {
  const n = (v) => v.toLocaleString(LANG), line = (all) => `<span title="${esc(all.join(", "))}">${esc(all.join(", "))}</span>`, who = GL.data.wearers;
  return Object.entries({
    n: { head: t("gl.item.num"), by: num, cell: num },
    icon: GL.data.icons && { cell: (i) => glItemIcon(i.icon) },
    name: { head: t("field.4"), by: (i) => i.name || "" },
    have: glStand() && { head: t("gl.here.have"), by: (i) => glHave(i) || null, cell: (i) => (glHave(i) ? glThere(n(glHave(i))) : "") },
    fx: { head: t("gl.item.fx"), by: (i) => GL_ITEM_STATS.map((k) => i[k]).find((v) => v != null), cell: (i) => { const plain = (x) => x.replace(/[.。]$/, ""), all = glItemFx(i), stats = glItemStats(i).join(" · ");
      return `<span class="gifx" title="${esc([stats, ...all.map(([[k], x]) => `${t("gl.fx." + k)} : ${x.map(glFxSays).map(plain).join(", ")}`)].filter(Boolean).join("\n"))}"><span>${esc(stats)}</span>${all.map(([[k, , d], x]) => `<span class="fxk" data-fx="${k}">${glIcon(d, 14)}<span class="sr">${esc(t("gl.fx." + k))} : </span></span>${esc(x.map(glFxSays).map(plain).join(" · "))}`).join("")}</span>`; } },
    buy: { head: t("gl.item.buy"), by: (i) => glItemCost(i)[0], cell: (i) => glItemCost(i).map(n).join("-") },
    sell: { head: t("gl.item.sell"), by: (i) => i.sell || null, cell: (i) => (i.sell ? n(i.sell) : "") },
    wear: who && { head: t("gl.item.wear"), cell: (i) => { const on = glWorn(i), more = on.filter((k) => k >= GI_WHO).length;
      return on.length ? `<span class="giwear">${who.slice(0, GI_WHO).map((w, k) => (!glAllyKnown(w.n) ? "" : on.includes(k) ? glItemIcon(w.icon, `role="img" title="${esc(glWearer(k))}" aria-label="${esc(glWearer(k))}"`) : glItemIcon(w.icon, 'data-off aria-hidden="true"'))).join("")}${more ? `<b>+${more}</b>` : ""}</span>` : ""; } },
    sold: glHasShops() && { head: t("gl.item.sold"), cell: (i) => line(glSoldAt(i)) },
    drop: GL.data.models.some((m) => m.drop) && { head: t("gl.item.drop"), cell: (i) => line(glDroppers(i)) },
    found: { head: t("gl.item.found"), cell: (i) => line([...new Set([...glFoundAt(i), ...glFoundAt(i, "given")])]) },
  }).filter(([, c]) => c);
}
// (from one of its states to the next, the plain one after the last)
const glStateButton = (i) => { const all = glStates(glBase(i)), next = all[(all.indexOf(i) + 1) % all.length], says = next.of ? t("gl.item.better", { stars: "✨".repeat(next.stars), price: next.forge.toLocaleString(LANG) }) : t("gl.item.plain");
  return all.length < 2 ? "" : `<button type="button" class="gistate" aria-pressed="${!!i.of}" title="${esc(says)}" aria-label="${esc(says)}">${glIcon("M12 3l1.900 5.600L19.500 10.500l-5.600 1.900L12 18l-1.900-5.600L4.500 10.500l5.600-1.900zM19 3v4M17 5h4M5 17v4M3 19h4", 16)}</button>`; };
// an item's row unfolded: its icon three times bigger, all that the game has of it
function glItemSheet(i, num, hand) {
  const n = (v) => v.toLocaleString(LANG), list = (a) => (a.length ? `<ul>${a.map((x) => `<li>${esc(x)}</li>`).join("")}</ul>` : ""), part = (k, html, vars) => (html ? `<section><h4 aria-level="3">${esc(t("gl.item." + k, vars))}</h4>${html}</section>` : "");
  const on = glWorn(i), wear = (i.wear || []).length && !on.length ? `<span class="mystery">${GL_UNKNOWN}</span>` : on.map((k) => `<span>${glItemIcon(GL.data.wearers[k].icon, `title="${esc(glWearer(k))}"`)}${on.length > GI_WHO ? "" : esc(glWearer(k))}</span>`).join(""), cost = glItemCost(i);
  const costs = [...(i.forge ? [["forge", n(i.forge)]] : []), ...(i.kind === "key" ? [] : [["buy", cost.length ? cost.map(n).join("-") : "--"], ["sell", i.sell ? n(i.sell) : "--"]]),
    ...(i.tokens ? [["casino", t("gl.item.tokens", { n: n(i.tokens) })]] : []), ...(i.medals ? [["medals", n(i.medals)]] : [])];
  return `<div class="gicard"><span class="ginum">${num}</span>${glItemIcon(i.icon)}<div><h3 aria-level="2"><button type="button" class="gibtn" aria-expanded="true">${esc(i.name || GL_UNKNOWN)}</button>${glStateButton(i)}</h3>${i.desc ? `<p>${esc(i.desc)}</p>` : ""}<div class="giparts">${
    part("fx", list(glItemStats(i)) + glFxParts(i))}${part("wear", wear && `<div class="giwho">${wear}</div>`)}${
    part("price", costs.length ? `<dl>${costs.map(([k, v]) => `<dt>${esc(t(k === "forge" ? "gl.svc.smith" : "gl.item." + k))}</dt><dd>${esc(v)}</dd>`).join("")}</dl>` : "")}${
    part("sold", list(glSoldAt(i)))}${part("drop", list(glDroppers(i)))}${part("found", list(glFoundAt(i)))}${part("given", list(glFoundAt(i, "given")))}${(i.said || []).length ? part("said", `<p class="muted">${esc(i.said.join(" "))}</p>`, { who: GL.data.wearers[6].name }) : ""}</div></div>${
    hand ? `<button type="button" class="btn small gihide">${glIcon(GL_NOEYE_ICON, 15)}${esc(t("bonus.hide"))}</button>` : ""}</div>`;
}
// The items: a kind at a time (or those a name is looked for in), sorted by a column; one the smith works on, once, in the state chosen by its button (S.as: {its plain state: the one shown}); a click on a row unfolds it, another one folds it again; on one not known yet, unlocks it.
// GL.items: what the tab shows (open: the row unfolded), as new each time one comes to it (glDefault); GL.item: the one asked from another tab: its kind shown, its row unfolded
function glItems(fresh) {
  const box = $("gl-grid"), S = GL.items && GL.items.key === GL.key ? GL.items : (GL.items = { key: GL.key, sort: "n", down: false, find: "", open: null, as: {} });
  const things = GL.data.items, its = () => things.filter((i) => !i.of).map((i) => (S.as[i.n] ? glItemOf(S.as[i.n]) : i));
  box.onwheel = box.onpointerdown = box.onpointermove = box.onpointerup = box.onpointercancel = box.ondblclick = null;
  box.style.backgroundImage = "";
  box.style.setProperty("--icons", GL.data.icons ? `url("${GL.data.icons}")` : "none");
  const one = Math.min(...things.map((i) => i.n)) === 0 ? 1 : 0, num = (i) => i.n + one;      // (numbered from 1, whatever the game counts from)
  const kinds = GL_ITEM_KINDS.filter((k) => things.some((i) => i.kind === k)), every = glItemCols(num);
  const b = (i) => "item." + i.n, hand = (i) => glItemKnown(i) && glByHand("items", glItemMine(i), b(i));
  if (GL.item && GL.item.key === GL.key) { const i = glItemOf(GL.item.n); Object.assign(S, { kind: i.kind, find: "", open: i.n }); S.as[glBase(i).n] = i.n; }
  GL.item = null;
  if (!kinds.includes(S.kind)) S.kind = kinds[0];
  const top = (box.querySelector(".gitabs") || {}).scrollTop || 0, room = () => [780, 1500, 3000].filter((w) => box.clientWidth > w).length;      // (a narrow window: fewer columns, the rest in the row unfolded; a very wide one: two tables)
  let size = room(), cols = [];
  const inner = (i) => (i.n === S.open && glItemKnown(i) ? `<td colspan="${cols.length}">${glItemSheet(i, num(i), hand(i))}</td>`
    : cols.map(([k, c]) => `<td data-c="${k}">${k === "name" ? `<button type="button" class="gibtn"${glItemKnown(i) ? ' aria-expanded="false"' : ` title="${esc(t("bonus.unveil"))}"`}>${glItemKnown(i) ? esc(i.name || GL_UNKNOWN) : `<span class="mystery">${GL_UNKNOWN}</span>`}</button>${
      hand(i) || !glItemKnown(i) ? glIcon(GL_EYE_ICON, 15) : ""}${glStateButton(i)}` : glItemKnown(i) || k === "n" || k === "icon" ? c.cell(i) : ""}</td>`).join(""));
  const row = (i) => `<tr class="girow${glItemKnown(i) ? "" : " unmet"}${hand(i) ? " glmanual" : ""}${i.n === S.open && glItemKnown(i) ? " open" : ""}${glCame(b(i), hand(i)) ? " glreveal" : ""}" data-v="${b(i)}">${inner(i)}</tr>`;
  const draw = () => {
    const find = seekable(S.find.trim()), by = every.find(([k]) => k === S.sort)[1].by, last = (v) => v == null || v === "", place = box.querySelector(".gitabs");
    cols = every.filter(([k]) => size >= ({ wear: 1, sold: 2, drop: 2, found: 2 }[k] || 0));
    const all = its().filter((i) => (find ? glItemKnown(i) && seekable(i.name || "").includes(find) : i.kind === S.kind)).sort((x, y) => {
      const p = S.sort === "n" || glItemKnown(x) ? by(x) : null, q = S.sort === "n" || glItemKnown(y) ? by(y) : null;
      return last(p) - last(q) || (typeof p === "string" ? p.localeCompare(q, LANG) : p - q) * (S.down ? -1 : 1) || x.n - y.n;
    });
    const half = size > 2 && all.length > 24 ? Math.ceil(all.length / 2) : all.length;
    box.querySelectorAll(".gibar .opt").forEach((x) => x.setAttribute("aria-checked", !find && x.dataset.k === S.kind));
    place.innerHTML = !all.length ? `<p class="muted">${esc(t("find.none"))}</p>` : [all.slice(0, half), all.slice(half)].filter((x) => x.length).map((some) => `<div><table class="panel gitab"><thead><tr>${cols.map(([k, c]) =>
      `<th scope="col" data-c="${k}"${k === S.sort ? ` aria-sort="${S.down ? "descending" : "ascending"}"` : ""}>${c.by ? `<button type="button" data-sort="${k}">${esc(c.head)}${glIcon(k !== S.sort ? "M8 9l4-4 4 4M8 15l4 4 4-4" : S.down ? "M6 9l6 6 6-6" : "M6 15l6-6 6 6", 14)}</button>` : c.head ? esc(c.head) : `<span class="sr">${esc(t("art.icon"))}</span>`}</th>`).join("")}</tr></thead><tbody>${some.map(row).join("")}</tbody></table></div>`).join("");
    place.querySelectorAll("[data-sort]").forEach((x) => (x.onclick = () => {
      Object.assign(S, { sort: x.dataset.sort, down: S.sort === x.dataset.sort && !S.down }); draw(); place.querySelector(`[data-sort="${S.sort}"]`).focus();
    }));
    place.querySelectorAll(".girow").forEach((tr) => (tr.onclick = (ev) => click(tr, ev)));
    arrowList(place, ".gibtn");
  };
  const calm = () => noMotion();
  const fold = (tr, open) => {
    const i = things.find((x) => b(x) === tr.dataset.v);
    if (open) S.open = i.n; else if (S.open === i.n) S.open = null;
    tr.classList.toggle("open", open); tr.innerHTML = inner(i);
  };
  const turn = (tr) => {                                     // (its next state, where it is)
    const was = things.find((x) => b(x) === tr.dataset.v), all = glStates(glBase(was)), i = all[(all.indexOf(was) + 1) % all.length], open = tr.classList.contains("open") && glItemKnown(i), stays = document.activeElement.closest(".gistate"), at = document.createElement("tbody");
    S.as[all[0].n] = i.n;
    if (S.open === was.n) S.open = i.n;
    at.innerHTML = row(i);
    const next = at.firstChild;
    next.classList.remove("glreveal"); next.onclick = tr.onclick && ((e) => click(next, e));
    tr.replaceWith(next);
    if (stays) next.querySelector(".gistate").focus({ preventScroll: true });
    if (!calm()) next.querySelectorAll(open ? ".giicon, h3, .giparts" : "td > *").forEach((x) => x.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 220 }));
  };
  const click = (tr, ev) => {
    if (ev.target.closest(".gistate")) return turn(tr);
    if (tr.classList.contains("unmet")) return glUnveil(tr.dataset.v);
    if (ev.target.closest(".gihide")) return glHide(tr.dataset.v);
    const open = !tr.classList.contains("open"), place = box.querySelector(".gitabs"), y = tr.getBoundingClientRect().top;
    if (!open && String(getSelection())) return;              // (its texts can be selected)
    const going = [open && box.querySelector(".girow.open"), tr].filter(Boolean).map((r) => [r, r.offsetHeight]);
    going.forEach(([r]) => fold(r, r === tr && open));
    tr.querySelector(".gibtn").focus({ preventScroll: true });      // (the keyboard goes on from it)
    const stay = () => (place.scrollTop += tr.getBoundingClientRect().top - y);      // (the row clicked stays under the pointer, whatever folds above it)
    stay();
    if (calm()) { if (open) tr.scrollIntoView({ block: "nearest" }); return; }
    const how = { duration: 300, easing: "cubic-bezier(.3, .7, .2, 1)" };      // (one closes as the other opens, their contents coming in with them)
    const moves = going.flatMap(([r, from]) => {
      const card = r.querySelector(".gicard"), to = r.offsetHeight, icon = card && card.querySelector(".giicon"), some = card ? card.querySelectorAll("p, .giparts, .gihide") : r.querySelectorAll("td > *");
      return [...(card ? [card] : r.cells)].map((x) => x.animate([{ height: from + "px" }, { height: to + "px" }], how)).concat([...some].map((x) => x.animate([{ opacity: 0 }, { opacity: 0, offset: .25 }, { opacity: 1 }], how)),
        icon ? [icon.animate([{ transform: "scale(.34)" }, { transform: "none" }], how)] : []);
    });
    const follow = () => { stay(); if (moves.some((m) => m.playState === "running")) requestAnimationFrame(follow); else if (open && tr.isConnected) tr.scrollIntoView({ block: "nearest", behavior: "smooth" }); };
    requestAnimationFrame(follow);
  };
  box.innerHTML = `<div class="gibar"><div class="slide glchips" role="radiogroup" aria-label="${esc(t("gl.items"))}">${kinds.map((k) => { const all = things.filter((i) => i.kind === k);
    return `<button type="button" role="radio" class="opt" data-k="${k}">${esc(t("gl.ikind." + k))}<span class="jcount">${all.filter(glItemKnown).length}/${all.length}</span></button>`; }).join("")}</div>
    <input type="search" class="inp" value="${esc(S.find)}" placeholder="${esc(t("gl.item.find"))}" aria-label="${esc(t("gl.item.find"))}"></div><div class="gitabs"></div>`;
  box.querySelectorAll(".gibar .opt").forEach((x) => (x.onclick = () => {
    const place = box.querySelector(".gitabs"), way = Math.sign(kinds.indexOf(x.dataset.k) - (S.find ? -1 : kinds.indexOf(S.kind)));
    S.kind = x.dataset.k; S.find = box.querySelector(".gibar input").value = ""; draw(); place.scrollTop = 0;
    if (way && !calm()) place.animate([{ opacity: 0, transform: `translateX(${24 * way}px)` }, { opacity: 1, transform: "none" }], { duration: 220, easing: "cubic-bezier(.3, .7, .2, 1)" });
  }));
  slideRow(box.querySelector(".glchips"));
  arrowList(box.querySelector(".glchips"), ".opt", (x) => x.click(), true);
  box.querySelector(".gibar input").oninput = (ev) => { S.find = ev.target.value; draw(); };
  draw();
  const open = box.querySelector(".girow.open");
  box.querySelector(".gitabs").scrollTop = top;
  if (fresh && open) { const a = open.getBoundingClientRect(), b = open.closest(".gitabs").getBoundingClientRect(); open.closest(".gitabs").scrollTop += a.top + a.height / 2 - b.top - b.height / 2; }      // (the table alone: the page stays)
  const bar = box.querySelector(".gibar");
  new ResizeObserver((_, me) => { if (!bar.isConnected) me.disconnect(); else if (size !== room()) { size = room(); draw(); } }).observe(box);
}

// --- an enemy's stats and drop, and its battle's window (Dragon Warrior, Dragon Quest) ---
const GL_STATS = ["hp", "atk", "def", "gold", "exp"];
const glStats = () => (GL.data.battle.exact ? ["hp", "mp", "atk", "def", "agi", "gold", "exp"] : GL_STATS);     // (DQ IV: its MP and agility too)
// the item it may drop: "--" none (Dragon Warrior's never drop one), "???" one not known yet (the glossary)
// (DQ IV's: shown once it dropped in the game, or by hand: glDropKnown)
const glDropOf = (m) => { const i = m.drop && glItemOf(m.drop); return !i ? "--" : glDropKnown(m) ? i.name || GL_UNKNOWN : GL_UNKNOWN; };
const glDropKnown = (m) => glAll() || !GL.seen || !GL.seen.drops || GL.seen.drops.includes(m.n) || glOwned("drop." + m.n);
const glStatLabel = (k) => (/^(gold|exp)$/.test(k) ? t("gl.beast." + k) : GL.data.battle.texts[k] || t("gl.stat." + k));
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
// The bestiary: a list of its monsters' names beside the sheet of the one chosen: its name, its picture on the scenery of its battles, playing its moves at rest and what it does (fights.js), the
// sceneries it is met on (each a real one: its places, their times of the day), the music of the battle, its stats and its drop (shown once got from it in the game, or revealed by a click on its
// "???"); a monster of the game's changes of form (Psaro, Aamon): a button for its next form, back to the first after the last. A boss: those of its fight, lined up as the game lines them up, the bosses
// met together on one sheet (gallery.js glTeams).
// One not met: "???", its sheet a question mark and "???", a button to unlock it (hidden again by another).
const glFormsOf = (m) => (m.forms && !m.looks && !m.stances ? m.forms : [m.n]).map((n) => GL.data.models.find((x) => x.n === n && (x.kind === "forms" || x === m))).filter(Boolean);
const glSceneUrl = (name, small) => `/gallery/${GL.key}/scene.${name}${small ? ".small" : ""}.jpg`;
// a scenery's times of the day that look different: [[the time, its map]]
function glTimesOf(id) {
  const S = GL.data.battle.scenes[id], seen = new Set();
  return S ? [2, 3, 4, 1].filter((n) => S.times[n] && !seen.has(S.times[n]) && seen.add(S.times[n])).map((n) => [n, S.times[n]]) : [];
}
// the music of a battle: a boss's last forms' (from the one it begins at), its row's, else the ordinary one
function glBattleMusic(forms, at, battle) {
  const of = GL.data.battle.music, last = forms.slice(0, at + 1).findLast((f) => of[f.n]);
  return "BGM" + String((last && of[last.n]) || (battle && battle.music) || of[0]).padStart(2, "0");
}
// A battle's picture (fights.js), then what is played there beside the time of the day, then its sceneries in a grid: the same from one sheet to the next (stays), what they say changed by glSceneBar
const glBattleHtml = (stays) => `<div class="gibs" data-stays="${stays}"><div class="gimonbox"></div><div class="gibun"><div class="ftacts"></div><button type="button" class="btn small glform" hidden></button>
  <div class="seg gibgtime" role="radiogroup" aria-label="${esc(t("gl.map4.time"))}">${[2, 3, 4].map((n) => `<button type="button" role="radio" data-time="${n}">${esc(t("gl.map4.time." + n))}</button>`).join("")}</div></div>
  <div class="gibgrow" role="radiogroup" aria-label="${esc(t("gl.view.bg"))}"></div></div>`;
// its sceneries (at: [{key, id: a scenery, names: its places}], now: the one shown), each as it looks then, the times at which the one shown looks the same greyed; pick(a scenery, a time)
const glThumb = (x, time) => glSceneUrl((glTimesOf(x.id).find(([n]) => n === time) || glTimesOf(x.id)[0])[1], true);
// a battle's scenery (map) among those of its bar (own) at a time of the day, those who stand on it, their actions (moves): read first
const glSceneReady = ({ men = [], map, own, time }, moves) => Promise.all([ftReady(men, map, moves), ...(own.length > 1 ? own.map((x) => picture(glThumb(x, time))) : [])]);
function glSceneBar(gibs, at, now, time, pick) {
  const grid = gibs.querySelector(".gibgrow"), times = gibs.querySelector(".gibgtime"), has = new Set(now ? glTimesOf(now.id).map(([n]) => n) : []), of = JSON.stringify(at.map((x) => [x.key, x.names, x.shut, x.hand]));
  times.hidden = !now; grid.hidden = at.length < 2;
  if (now) for (const b of times.children) { const n = +b.dataset.time; b.setAttribute("aria-checked", n === time); b.disabled = !has.has(n); b.title = has.has(n) ? "" : t("gl.view.time.none"); b.onclick = () => pick(now, n); }
  // (v: what shows one that was not come across yet, shut, or hides it again, shown by hand: the Skills tab's)
  if (grid.of !== of) { grid.of = of; grid.innerHTML = at.length < 2 ? "" : at.map(({ names, v, shut, hand }) => `<span class="gibw${shut ? " unmet" : hand ? " glmanual" : ""}${v && glCame(v, hand) ? " glreveal" : ""}"${v ? ` data-v="${v}"` : ""}><button type="button" role="radio" class="gibg" title="${esc(shut ? t("bonus.unveil") : names)}" aria-label="${esc(shut ? `${GL_UNKNOWN} : ${t("bonus.unveil")}` : names)}">${shut ? glItemQ() : '<img alt="" decoding="sync" draggable="false">'}</button>${hand ? glPress(false, t("bonus.hide"), names, true) : ""}</span>`).join(""); }
  grid.querySelectorAll(".gibg").forEach((b, i) => {
    if (at[i].shut) { b.setAttribute("aria-checked", false); b.onclick = () => glUnveil(at[i].v); return; }
    if (at[i].hand) b.nextElementSibling.onclick = () => glHide(at[i].v);
    const src = glThumb(at[i], time);
    if (b.firstChild.getAttribute("src") !== src) b.firstChild.src = src;
    b.setAttribute("aria-checked", at[i] === now); b.onclick = () => pick(at[i], time);
  });
  arrowList(times, "button:not(:disabled)", (x) => x.click(), true);
  if (at.length > 1) arrowList(grid, ".gibg", (x) => x.click(), "grid");
}
// The battles a sheet shows: a boss's fights of the story (those of the form shown, where it has its own), those met in them side by side, then where it is met otherwise -> [{key, id: the scenery, names: its places, line: who, from left to right, row, music}]
const glPlaceNames = (at) => glHidden(at.map((a) => (!a ? t("gl.map4.world") : !m4Group(a) ? "" : glAll() || glPlaceSeen(a) ? m4Place(a) : GL_UNKNOWN)).filter(Boolean)).join(", ");
function glBattles(m, f) {
  const fights = (glTeams().get(m) || { fights: [] }).fights, own = fights.filter((z) => z.line.includes(f.n)), names = glPlaceNames;
  const told = (own.length ? own : fights).flatMap((z) => Object.values(z.scenes).map((id) => ({ key: z.id + id, id, names: names(z.maps.length ? z.maps : [""]), line: z.line, row: z.line.length > 1 ? z.row : null, music: z.music })));
  return [...told, ...(m.scenes || []).filter((x) => !told.some((o) => o.id === x.id)).map((x) => ({ key: x.id, id: x.id, names: names(x.at), line: [f.n], row: null }))].filter((x) => glTimesOf(x.id).length);
}
// who stands where in a battle, side by side as the game lines them up (BattleMonsterDraw2::setup: each in the middle of its own room, those that fly apart, above): [[a monster, its place: x, y]]
function glLineUp(men) {
  const wide = (m) => (men.length > 1 && GL.data.groups.widths[m.n]) || 0, from = [false, true].map((air) => -men.reduce((s, m) => s + (!!m.air === air ? wide(m) : 0), 0) / 2);
  return men.map((m) => { const at = from[+!!m.air] + wide(m) / 2; from[+!!m.air] += wide(m); return [m, at, -(m.air || 0)]; });
}
// those of its sheet who stand there with one of its forms (Mortamor's hands: with the last one alone)
function glFoesOf(m, f) {
  const all = glFoes(m), fights = (glTeams().get(m) || { fights: [] }).fights.filter((z) => z.line.includes(f.n));
  return fights.length ? all.filter((x) => x === m || fights.some((z) => z.line.some((n) => (x.forms || [x.n]).includes(n)))) : all;
}
// The sheet: the monsters on their scenery (what it is met on, its next form, then what each does under it), the figures of each boss and where it is met beside it
function glBeastSheet(m, num) {
  const B = GL.data.battle, bgs = !B.scenes && m.scenes && m.scenes.length > 1 ? m.scenes : [], foes = glFoes(m);      // (Dragon Warrior: met outside and in the dungeons, its background chosen)
  const drop = (x) => (!x.drop ? "--" : glDropKnown(x) ? esc(glDropOf(x)) : `<button type="button" class="btn small gldrop" data-d="${x.n}">${GL_UNKNOWN}</button>`);
  const top = (bgs.length ? `<div class="opts glbgs" role="radiogroup" aria-label="${esc(t("gl.view.bg"))}">${
    bgs.map((k) => `<button type="button" role="radio" class="opt" aria-checked="${k === m.battle}" data-bg="${k}">${esc(t("gl.view.bg." + k))}</button>`).join("")}</div>` : "") + (glFormsOf(m).length > 1 ? `<button type="button" class="btn glform"></button>` : "");
  const S = glStand(), of = (x, i) => Math.max(...(x.forms || [x.n]).map((n) => ((S.book || {})[n] || [0, 0])[i])).toLocaleString(LANG);      // (in the adventure followed)
  const facts = (x) => [...glStats().map((k) => [glStatLabel(k), esc(glEnemyStat(x, k)), `data-stat="${k}"`]), [t("gl.stat.drop"), drop(x), ""], ...(S && S.book ? ["beaten", "got"].map((k, i) => [t("gl.here." + k), of(x, i), `title="${esc(t("gl.here"))}"`]) : []), ...(x.joins ? [[t("gl.stat.joins"), x.joins.map((n) => "1/" + n).join(" · "), `title="${esc(t("gl.stat.joins.d"))}"`]] : [])];
  const beside = [...new Set((glTeams().get(m) || { fights: [] }).fights.flatMap((z) => z.line))].map((n) => gpCard(n)).filter((n) => !foes.some((x) => x.n === n));
  return glBeastParts(foes.map((x) => [x === m ? num : "", glName(x), facts(x), glResists(x), x.n]), B.scenes ? glBattleHtml("battle") : glPictureHtml("", top),
    (beside.length ? `<section class="gibwith"><h3 aria-level="2">${esc(t("gl.view.with"))}</h3><div>${[...new Set(beside)].map((n) => `<button type="button" class="btn small" data-n="${n}">${esc(glName(gpMonster(n)))}</button>`).join("")}</div></section>` : "")
    + gpMetHtml(foes.flatMap((x) => (x.looks || x.stances ? x.forms : [x.n]))));
}
// what goes through of each spell against it, by its resistance (hub/odds.py): the damage of those that hurt, how often the others work
function glResists(m) {
  const all = GL.data.families, n = (v) => (v ? t("gl.odds.pct", { n: v.toLocaleString(LANG) }) : t("gl.odds.none"));
  if (!all || !m.resist) return "";
  return `<div class="gires">${["share", "often"].map((how) => {
    const by = Map.groupBy(all.map((f, i) => [f.name, f[how] && f[how][m.resist[i]]]).filter(([, v]) => v != null), ([, v]) => v);
    return !by.size ? "" : `<h4 aria-level="3">${esc(t("gl.odds." + how))}</h4><dl>${[...by].sort((a, b) => b[0] - a[0]).map(([v, some]) => `<div><dt>${esc(n(v))}</dt><dd>${esc(some.map(([name]) => name).join(", "))}</dd></div>`).join("")}</dl>`;
  }).join("")}</div>`;
}
const glPictureHtml = (what, under = "") => `<div class="gibs"><div class="gimonbox"${what ? "" : ' data-stays="scene"'}>${what}</div>${under && `<div class="gibun">${under}</div>`}</div>`;      // (Dragon Warrior's, one not known's)
const glBeastParts = (cards, picture, more = "") => `${picture}
  <div class="gibside">${cards.map(([num, name, facts, after = "", n = ""]) => `<div class="gibf" data-foe="${n}"><div class="gihead"><h3 aria-level="2">${esc(name)}</h3>${num ? `<span class="ginum">${esc(t("gl.item.num"))} ${num}</span>` : ""}</div><dl class="gifacts">${
    facts.map(([k, v, attrs]) => `<div><dt>${esc(k)}</dt><dd ${attrs}>${v}</dd></div>`).join("")}</dl>${after}</div>`).join("")}${more}</div>`;
const glBeastUnknown = (num) => glBeastParts([[num, GL_UNKNOWN, glStats().concat("drop").map((k) => [k === "drop" ? t("gl.stat.drop") : glStatLabel(k), GL_UNKNOWN, 'class="mystery"'])]], glPictureHtml(glItemQ()));
function glBeasts(fresh) {
  const list = glBeastList(), box = $("gl-grid");
  box.onwheel = box.onpointerdown = box.onpointermove = box.onpointerup = box.onpointercancel = box.ondblclick = null;
  box.style.backgroundImage = "";
  glGameFont();
  const forms = new Map(), bgs = new Map(), B = GL.data.battle;     // (the form each sheet shows, Dragon Warrior's background)
  const rows = list.map((m, i) => ({ b: "enemy." + m.n, num: i + 1, name: glFoesOf(m, m).map(glName).join(", "), known: glMet(m), there: glBeaten(m) ? glThere(glBeaten(m).toLocaleString(LANG), `${t("gl.here")} : ${t("gl.here.beaten")} ${glBeaten(m).toLocaleString(LANG)}`) : "", hand: glMet(m) && glByHand("monsters", glSeenAs(m, "seen"), "enemy." + m.n), m }));
  // the battle its sheet shows: the form chosen, those met with it, its scenery at the time of the day chosen
  const battle = (m, form = forms.get(m.n) || 0, chosen = bgs.get(m.n)) => {
    const all = glFormsOf(m), f = all[form % all.length] || m, own = glBattles(m, f), now = own.find((x) => x.key === chosen) || own[0], times = now ? glTimesOf(now.id) : [], [time, map] = times.find(([n]) => n === GL.beastTime) || times[0] || [];
    return { all, f, own, now, time, map, men: glLineUp((now ? now.line : [f.n]).map((n) => ((m.forms || [m.n]).includes(n) ? f : gpMonster(n)))) };
  };
  const draw = (r, card) => {
    const m = r.m, all = glFormsOf(m), form = forms.get(m.n) || 0, f = all[form % all.length] || m, place = card.querySelector(".gimonbox"), chosen = bgs.get(m.n), next = card.querySelector(".glform");
    const there = glFoesOf(m, f).map((x) => x.n);
    card.querySelectorAll("[data-foe]").forEach((x) => (x.hidden = !!x.dataset.foe && !there.includes(+x.dataset.foe)));
    if (next) { next.hidden = all.length < 2; next.textContent = t((form + 1) % all.length ? "gl.form.next" : "gl.form.first"); }
    if (!B.scenes) {                                          // (Dragon Warrior, Dragon Quest: its battle's window whole, as big as the page allows, a pixel of the game a whole number of the screen's)
      const kinds = m.scenes || ["dungeon"], sc = B[kinds.includes(chosen) ? chosen : m.battle || kinds[0]] || B.dungeon, k = glSnap(Math.min(1100, card.clientWidth - 316, box.clientHeight - 92) / sc.w), cv = document.createElement("canvas");
      place.style.width = place.style.height = sc.w * k + "px";
      if (!r.known) return glMusic(null);
      cv.width = sc.w; cv.height = sc.h;
      cv.style.width = cv.style.height = "100%";
      glPaintBattle(cv.getContext("2d"), sc, f);
      place.replaceChildren(cv);
      card.music = () => glBattleMusic(all, form % all.length);
      glMusic(card.music());
      return;
    }
    if (!r.known) { ftWhole(place); return glMusic(null); }
    const { own, now, time, map, men } = battle(m), gibs = card.querySelector(".gibs"), who = f.n + "|" + (now && now.row);
    glSceneBar(gibs, own, now, time, (x, n) => { bgs.set(m.n, x.key); GL.beastTime = n; const b = battle(m); onceReady(place, glSceneReady(b), () => draw(r, card)); });
    if (place.ftof !== who) { place.ftof = who; ftActs(place, gibs.querySelector(".ftacts"), men, now && now.row, m.stances ? m.forms : null); }
    glFight(place, men, map);
    card.music = () => glBattleMusic(all, form % all.length, now);
    glMusic(card.music());
    if (form % all.length < all.length - 1) {                 // (its change into the next one, then that one, ready)
      const b = battle(m, form + 1);
      ftView(f.n, b.f.n).then((v) => v && v.scene && ftToldReady(v.scene));
      glSceneReady(b, ftMoves(b.men, b.now && b.now.row, m.stances ? m.forms : null)).catch(() => {});
    }
  };
  glShelf(box, rows, { tab: "monsters", look: B.scenes ? "gibeast" : "gibeast nes", most: 221, sheet: (r) => (r.known ? glBeastSheet(r.m, r.num) : glBeastUnknown(r.num)), at: rows.findIndex((r) => GL.beast && GL.beast.key === GL.key && r.m.n === GL.beast.n),
    ready: (r) => { if (!r.known || !B.scenes) return null; const b = battle(r.m, 0, null); return glSceneReady(b, ftMoves(b.men, b.now && b.now.row, r.m.stances ? r.m.forms : null)); },
    pick: (r, card) => {
      forms.delete(r.m.n); bgs.delete(r.m.n);                // (its sheet made again: its first form, its own background)
      draw(r, card);
      if (glNew(r.m)) { const all = glFoes(r.m).map((m) => m.n); GL.viewed.enemies.push(...all); markViewed(GL.key, "enemies", all, GL.viewed); glTabs(); }     // (its sheet seen: no longer new)
      GL.beast = { key: GL.key, n: r.m.n };
      card.querySelectorAll(".gpmet [data-z]").forEach((b) => (b.onclick = () => { GL.zone = { key: GL.key, time: 2, ...GL.zone, id: b.dataset.z }; glGo("groups"); }));
      card.querySelectorAll(".gibwith [data-n]").forEach((b) => (b.onclick = () => { const at = rows.findIndex((x) => x.m.n === +b.dataset.n); if (at >= 0) box.querySelectorAll(".glshelfl .glirow")[at].click(); }));
      const f = card.querySelector(".glform");
      if (f) f.onclick = async () => {                       // (its next form, changed into as in the game, back to the first after the last)
        const all = glFormsOf(r.m), at = (forms.get(r.m.n) || 0) % all.length, place = card.querySelector(".gimonbox");
        if (place.ftbusy || place.ftend) return;
        if (at < all.length - 1 && B.scenes) await ftChange(place, all[at].n, all[at + 1].n);
        if (!card.isConnected || !card.contains(place) || GL.beast.n !== r.m.n) return;
        forms.set(r.m.n, at + 1);
        const g = all[(at + 1) % all.length] || r.m;
        const own = card.querySelector(`[data-foe="${r.m.n}"]`);
        own.querySelector("h3").textContent = glName(g);
        own.querySelectorAll("[data-stat]").forEach((dd) => (dd.textContent = glEnemyStat(g, dd.dataset.stat)));
        own.querySelectorAll(".gires").forEach((x) => (x.outerHTML = glResists(g)));
        draw(r, card);
      };
      card.querySelectorAll(".glbgs .opt").forEach((o) => (o.onclick = () => {
        bgs.set(r.m.n, o.dataset.bg);
        card.querySelectorAll(".glbgs .opt").forEach((x) => x.setAttribute("aria-checked", x === o));
        draw(r, card);
      }));
      ftSized(card.querySelector(".gimonbox"), () => draw(r, card));
      for (const d of card.querySelectorAll(".gldrop")) d.onclick = async () => {
        await setUnlocked(GL.key, "drop." + d.dataset.d, true);
        const dd = d.parentNode; dd.classList.add("glreveal"); dd.textContent = glDropOf(glFoes(r.m).find((m) => m.n === +d.dataset.d));
      };
    } });
}
