// A game's shops, the special ones too, place by place in the order of the story: one known once its place was explored (or unlocked by hand); a
// place's sheet: its shops to choose from, then the one chosen where it is in the game itself (its keeper at its counter), its sign, its goods on
// their shelf, their price on a tag.
"use strict";

const GL_SHOPS = {                                           // (what each kind sells: its sign)
  arms: "M20 4 9.5 14.5M20 4l-1 4-8 8M20 4l-4 1-8 8M6 12l6 6M8.5 15.5 4 20", armour: "M12 3l7 2.500v5.500c0 4.6-3 8-7 10-4-2-7-5.4-7-10V5.500z",
  tools: "M10 3h4M11 3v5.500L6.2 17a2.7 2.7 0 0 0 2.4 4h6.800a2.7 2.7 0 0 0 2.4-4L13 8.500V3M8 15h8", keys: "M8 11a4 4 0 1 0 0 8 4 4 0 0 0 0-8zM11 12l8-8M15.5 7.500l3 3M18 5l2 2",
  fairy: "M12 3c3.5 4.5 6 7.5 6 11a6 6 0 0 1-12 0c0-3.5 2.5-6.5 6-11z", inn: "M3 19V6M3 15h18v4M21 15v-2a3 3 0 0 0-3-3h-7v5M7 12.500a1.8 1.8 0 1 0 0-3.6 1.8 1.8 0 0 0 0 3.600z",
  save: "M12 2v6M9.5 4.500h5M6 21v-9l6-4 6 4v9zM10 21v-4a2 2 0 0 1 4 0v4", mp: "M12 3l2 6.500L20.5 12 14 14.5 12 21l-2-6.500L3.5 12 10 9.500z", curse: "M12 3a8 8 0 0 0-5 14v3h10v-3a8 8 0 0 0-5-14zM9 11.500h.01M15 11.500h.01M11 16h2",
  trade: "M4 8h13M13.5 4.5 17 8l-3.5 3.500M20 16H7M10.5 12.5 7 16l3.5 3.5", coins: "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18zM12 8l3.5 4-3.5 4-3.5-4z",
  prizes: "M4 11h16v10H4zM3 7h18v4H3zM12 7v14M12 7C10.5 3 6 3 7 6c.4 1 2.5 1 5 1zM12 7c1.5-4 6-4 5-1-.4 1-2.5 1-5 1z", medals: "M12 9a6 6 0 1 0 0 12 6 6 0 0 0 0-12zM8.5 9.5 5 3h4l3 5 3-5h4l-3.5 6.5",
  bank: "M3 9l9-5 9 5v2H3zM5.5 11v7M10 11v7M14 11v7M18.5 11v7M3 20.500h18", family: "M4 9l1.5-5h13L20 9M4 9v11.500h16V9M4 9a2.5 2.5 0 0 0 5 0 3 3 0 0 0 6 0 2.5 2.5 0 0 0 5 0M9 20.500V15h6v5.5",
  general: "M4 9h16l-1.500 11h-13zM8 9l3-6M16 9l-3-6M9 13v4M12 13v4M15 13v4", keeper: "M7.500 11a1.8 2.3 0 1 0 0-4.6 1.8 2.3 0 0 0 0 4.600zM16.5 11a1.8 2.3 0 1 0 0-4.6 1.8 2.3 0 0 0 0 4.600zM12 8a1.6 2.2 0 1 0 0-4.4A1.6 2.200 0 0 0 12 8zM12 11.500c-3 0-5 3.2-5 5.700 0 2 1.6 2.800 2.900 2.300 1.400-.5 2.800-.5 4.200 0 1.300.5 2.900-.3 2.900-2.300 0-2.500-2-5.700-5-5.700z",
  party: "M9 11a3 3 0 1 0 0-6 3 3 0 0 0 0 6zM3 20c0-3.500 2.5-6 6-6s6 2.500 6 6M16 11a2.5 2.5 0 1 0-1-4.800M17 14c2.500.5 4 2.700 4 5.500", naming: "M4 4h8l8 8-8 8-8-8zM8 8h.01", smith: "M4 6h9l3 3h4v3h-7l-2-2H4zM9 10v11M6 21h6",
  abbey: "M12 3l2.600 5.500 6 .8-4.400 4.100 1.100 5.900-5.300-2.900-5.300 2.900 1.100-5.900L3.400 9.300l6-.8z", foxes: "M4 4l4 3h8l4-3-1 9-7 8-7-8zM9 12h.01M15 12h.01", buyer: "M12 4v16M7 20h10M5 7h14M5 7l-3 6a3 3 0 0 0 6 0zM19 7l-3 6a3 3 0 0 0 6 0z",
};
GL_SHOPS.weapons = GL_SHOPS.arms;
// (a place's: in this order)
const GL_SHOP_ORDER = ["arms", "weapons", "armour", "tools", "general", "keys", "fairy", "inn", "save", "mp", "curse", "trade", "coins", "prizes", "medals", "bank", "family", "foxes", "buyer", "smith", "keeper", "party", "abbey", "naming"];
const glHasShops = () => !!(GL.data && (GL.data.maps4 ? GL.data.maps4.shops.length : GL.data.maps));
// every shop: {id, kind, place: its name, seen: whether its place was explored, lists: [{items: [{name, price, n}], price, ch: its chapters}], and where it is}
function glShops() {
  if (GL.data.maps4) return GL.data.maps4.shops.map((s) => ({ ...s, place: m4Place(s.map), whole: m4Name(s.map), seen: !GL.seen || GL.seen.maps.includes(s.map),
    lists: s.lists.map((l) => ({ ...l, items: (l.items || []).map(([n, price]) => ({ n, price, name: (glItemOf(n) || {}).name || GL_UNKNOWN })) })) }));
  let id = 0;
  return GL.data.maps.groups.flatMap((g) => g.maps).flatMap((m) => (m.npcs || []).filter((n) => n.service).map((n) => ({ id: String(id++), kind: n.service.kind, place: glMapName(m), whole: glMapName(m), seen: !GL.seen || GL.seen.maps.includes(m.number),
    m, who: n, svc: n.service, lists: [{ items: n.service.items || [], price: n.service.price }] })));
}
const glShopKnown = (s) => s.seen || glOwned("shop." + s.id);
const glShopHand = (s) => glShopKnown(s) && glByHand("shops", !!GL.seen && s.seen, "shop." + s.id);
const GL_DW_STORY = [5, 4, 8, 9, 7, 11, 13, 10, 14];         // (Dragon Warrior's maps with a shop, as its journal goes to them)
// their places, in the order of the story (the game's own steps: hub/maps4.py _story; a place from the first chapter it has a shop in on): {name, known, hand, shops, at: the one shown, ch, step, head: its chapter's name}
function glShopPlaces() {
  const by = new Map();
  for (const s of glShops()) { const of = s.m || m4Group(s.map); if (!by.has(of)) by.set(of, []); by.get(of).push(s); }
  return [...by].map(([of, shops]) => {
    const seen = shops.some((s) => (s.m ? s.seen : glPlaceSeen(s.map))), open = shops.filter(glShopKnown), from = Math.min(...shops.flatMap((s) => s.lists.flatMap((l) => l.ch || 0)));
    const [ch, step] = Object.entries(of.story || {}).map(([c, n]) => [+c, n]).sort((a, b) => a[1] - b[1]).find(([c]) => c >= from) || [from, GL_DW_STORY.indexOf(of.number)];
    shops.sort((a, b) => GL_SHOP_ORDER.indexOf(a.kind) - GL_SHOP_ORDER.indexOf(b.kind) || (a.lists[0].ch || [0])[0] - (b.lists[0].ch || [0])[0] || a.whole.localeCompare(b.whole, LANG, { numeric: true }));
    const kept = shops.findIndex((s) => GL.shop && GL.shop.key === GL.key && GL.shop.id === s.id);
    return { name: shops[0].place, known: seen || open.length > 0, hand: !seen && open.length > 0 && open.every(glShopHand), shops, at: kept >= 0 ? kept : Math.max(0, shops.findIndex(glShopKnown)), kept: kept >= 0,
      ch, step, head: of.story ? m4ChapterName(m4Four() ? Math.min(ch, 5) : ch) : "" };
  }).sort((a, b) => a.ch - b.ch || a.step - b.step);
}
// where a shop is in its place; what a place's are called: two of a kind told apart by where they are, else numbered
const glShopPart = (s) => (s.m ? "" : s.whole.replace(m4All().find((m) => m.id === s.map).label.place || s.place, "").replace(/^[\s:\uff1a]+/, "").replace(/^(\(\d+\))\s*[:\uff1a]\s*/, "$1 "));
function glShopNames(shops) {
  const twice = (list, i) => list[i] !== GL_UNKNOWN && list.some((x, j) => j !== i && x === list[i]), kinds = shops.map((s) => (glShopKnown(s) ? glSvcTitle(s) : GL_UNKNOWN));
  const at = kinds.map((n, i) => (twice(kinds, i) && glShopPart(shops[i]) ? `${n} · ${glShopPart(shops[i])}` : n));
  return at.map((n, i) => (twice(at, i) ? `${n} (${at.slice(0, i + 1).filter((x) => x === n).length})` : n));
}
const glShopIcon = (kind) => `<span class="gsicon" aria-hidden="true">${glIcon(GL_SHOPS[kind], 18)}</span>`;
// a price as this kind of shop asks it: gold, the casino's coins, mini medals
function glShopPrice(kind, v) {
  const n = v.toLocaleString(LANG);
  return kind === "prizes" ? t("gl.item.tokens", { n }) : kind === "medals" ? t("gl.shop.medals", { n }) : `${n} ${GL.data.maps ? GL.data.maps.gold : t("gl.stat.gold")}`;
}
// what is said of a shop beside its goods
function glShopNotes(s) {
  const nes = !GL.data.maps4;
  return ({ weapons: ["gl.svc.weapons.back"], tools: nes ? ["gl.svc.tools.sell"] : [], keys: ["gl.svc.keys.max"], inn: ["gl.svc.inn.rest"], save: nes ? ["gl.svc.save.1", "gl.svc.save.2"] : ["gl.svc.save.1", "gl.svc.save.2", "gl.shop.church"], mp: ["gl.svc.mp.1"], curse: ["gl.svc.curse.1"],
    bank: ["gl.shop.bank"], medals: ["gl.shop.medals.d"], family: ["gl.shop.family"], foxes: ["gl.shop.foxes"], buyer: ["gl.shop.buyer"], smith: ["gl.shop.smith"], keeper: ["gl.shop.keeper"], party: ["gl.shop.party"], abbey: ["gl.shop.abbey"], naming: ["gl.shop.naming"] }[s.kind] || []).map((k) => t(k, { n: s.svc && s.svc.max }));
}
function glShopGoods(s, l) {
  const good = (x, price) => { const i = x.n != null ? glItemOf(x.n) : (GL.data.items || []).find((o) => o.name === x.name);
    return `<button type="button" class="gsgood"${i ? ` data-n="${i.n}" title="${esc(t("gl.shop.item"))}"` : " disabled"}>${i && GL.data.icons ? glItemIcon(i.icon) : ""}<span class="gsname">${esc(x.name)}</span>${price != null ? `<span class="gstag">${esc(price)}</span>` : ""}</button>`; };
  const shelf = (list, head) => (list && list.length ? `${head ? `<h4>${esc(t("gl.svc.trade." + head))}</h4>` : ""}<div class="gsshelf${GL.data.icons ? "" : " bare"}">${list.map((x) => good(x, x.price != null ? glShopPrice(s.kind, x.price) : null)).join("")}</div>` : "");
  if (s.kind === "trade") return shelf(s.svc.give, "give") + shelf(s.svc.take, "take") + shelf(s.svc.need, "need");
  const one = (k) => `<div class="gsshelf bare"><span class="gsgood"><span class="gsname">${esc(t(k))}</span><span class="gstag">${esc(glShopPrice("", l.price))}</span></span></div>`;
  return s.kind === "inn" ? one("gl.svc.inn.night") : s.kind === "coins" ? one("gl.shop.coin") : shelf(l.items);
}
function glShopSheet(p) {
  if (!p.known) return glShopUnknown();
  const names = glShopNames(p.shops), s = p.shops[p.at];
  return `<h3 class="gsplace">${esc(p.name)}</h3>${p.shops.length > 1 ? `<div class="opts gspick" role="radiogroup" aria-label="${esc(t("gl.shops"))}">${p.shops.map((x, i) =>
    `<button type="button" role="radio" class="opt" aria-checked="${i === p.at}" data-i="${i}">${glShopKnown(x) ? glIcon(GL_SHOPS[x.kind], 16) : ""}${esc(names[i])}</button>`).join("")}</div>` : ""}<div class="gsone">${glShopKnown(s) ? glShopOne(s) : glShopUnknown()}</div>`;
}
function glShopOne(s, at = 0) {
  const l = s.lists[Math.min(at, s.lists.length - 1)], where = glShopPart(s), when = (x) => { const c = x.ch.filter((n) => n < 6); return m4ChapterNames(c.length ? c : [5]); };
  return `<div class="gsscene" aria-hidden="true"></div><div class="gshead">${glShopIcon(s.kind)}<div><h4>${esc(glSvcTitle(s))}</h4>${where ? `<p class="muted">${esc(where)}</p>` : ""}</div></div>${
    s.lists[0].ch ? s.lists.length > 1 ? `<div class="opts gswhen" role="radiogroup" aria-label="${esc(t("gl.map4.chapters"))}">${s.lists.map((x, i) => `<button type="button" role="radio" class="opt" aria-checked="${x === l}" data-l="${i}">${esc(when(x))}</button>`).join("")}</div>` : `<p class="muted small gswhen">${esc(when(l))}</p>` : ""}
    <section>${glShopGoods(s, l)}</section>${glShopNotes(s).map((x) => `<p class="small gsnote">${esc(x)}</p>`).join("")}`;
}
const glShopUnknown = () => `<div class="gsscene">${glItemQ()}</div><div class="gshead"><div><h3>${GL_UNKNOWN}</h3></div></div>`;
// its place as the game shows it, its keeper in the middle: DQ IV's in 3D (maps4.js), Dragon Warrior's by its blocks
function glShopScene(box, s, at) {
  if (GL.data.maps4) { m4Scene(box, s.map, s.lists[at || 0].ch[0], s); return; }
  const m = s.m, W = Math.min(15, m.w), H = Math.min(8, m.h), x0 = Math.max(0, Math.min(m.w - W, s.who.x - (W >> 1))), y0 = Math.max(0, Math.min(m.h - H, s.who.y - 3));
  const cv = document.createElement("canvas"), g = cv.getContext("2d"), one = document.createElement("canvas"), map = glMapCanvas(m, undefined, true), models = new Map(GL.data.models.filter((x) => x.kind === "characters").map((x) => [x.id, x]));
  const d = devicePixelRatio || 1, bw = box.clientWidth, bh = box.clientHeight, k = Math.ceil(Math.max(bw / W, bh / H) / 16 * d - 1e-6) / d;      // (over the whole place, a pixel of the game a whole number of the screen's)
  cv.width = W * 16; cv.height = H * 16; box.append(cv);
  Object.assign(cv.style, { width: cv.width * k + "px", height: cv.height * k + "px", left: Math.round((bw - cv.width * k) / 2 * d) / d + "px", top: Math.round((bh - cv.height * k) / 2 * d) / d + "px" });
  const draw = () => {
    if (!cv.isConnected) return;
    g.drawImage(map, (x0 + 1) * 16, (y0 + 1) * 16, W * 16, H * 16, 0, 0, W * 16, H * 16);
    for (const n of m.npcs) {
      const model = models.get(n.model);
      if (!model || n.x < x0 || n.y < y0 || n.x >= x0 + W || n.y >= y0 + H) continue;
      glDraw(one, model, glNpcFrame({ model, d: GL_DIRS[n.dir] }, performance.now() / 1000 * 60));
      g.drawImage(one, (n.x - x0) * 16, (n.y - y0) * 16);
    }
    setTimeout(draw, 1000 / 60 * 16);
  };
  requestAnimationFrame(draw);
}
function glShopList(fresh) {
  const box = $("gl-grid"), places = glShopPlaces();
  box.onwheel = box.onpointerdown = box.onpointermove = box.onpointerup = box.onpointercancel = box.ondblclick = null;
  box.style.backgroundImage = "";
  box.style.setProperty("--icons", GL.data.icons ? `url("${GL.data.icons}")` : "none");
  glGameFont();
  const key = (s) => "shop." + s.id, count = (list) => `<span class="jcount">${list.filter((p) => p.known).length}/${list.length}</span>`;
  const rows = places.map((p, i) => {
    const open = p.shops.filter(glShopKnown), first = p.head && (!i || places[i - 1].head !== p.head);
    // (its key: that of the shop it is known by alone, or that a click unlocks)
    return { ...p, num: i + 1, b: !p.known ? key(p.shops[p.at]) : p.hand && open.length === 1 ? key(open[0]) : "", more: `<span class="gssigns" aria-hidden="true">${[...new Set(open.map((s) => s.kind))].map((k) => glIcon(GL_SHOPS[k], 15)).join("")}</span>`,
      head: first ? `<h3 class="glirow" aria-level="2"><span>${esc(p.head)}${count(places.filter((x) => x.head === p.head))}</span></h3>` : "" };
  });
  const bind = (card, s, at) => {
    glShopScene(card.querySelector(".gsscene"), s, at);
    card.querySelectorAll(".gsgood[data-n]").forEach((b) => (b.onclick = () => { GL.item = { key: GL.key, n: +b.dataset.n }; glGo("items"); }));
    card.querySelectorAll(".gswhen [data-l]").forEach((b) => (b.onclick = () => {
      const i = +b.dataset.l;
      card.querySelector(".gsone").innerHTML = glShopOne(s, i);
      bind(card, s, i); card.querySelector(`.gswhen [data-l="${i}"]`).focus();
    }));
  };
  glShelf(box, rows, { tab: "shops", most: 460, sheet: glShopSheet, at: rows.findIndex((r) => r.kept), all: places.flatMap((p) => p.shops.map(key)),
    on: (r) => { const s = r.shops[r.at]; return { b: key(s), known: glShopKnown(s), hand: glShopHand(s), name: glSvcTitle(s), num: r.num }; },
    pick: (r, card, again) => {
      const s = r.shops[r.at], pick = card.querySelector(".gspick");
      GL.shop = { key: GL.key, id: s.id };
      if (glShopKnown(s)) bind(card, s, 0);
      if (pick) arrowList(pick, "button", (b) => b.click(), true);
      card.querySelectorAll(".gspick button").forEach((b) => (b.onclick = () => { r.at = +b.dataset.i; again().querySelector(".gspick [aria-checked=true]").focus(); }));
    } });
  if (fresh) animateIn(box, 0);
}
