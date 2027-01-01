// A game's shops, the special ones too, place by place in the order of the story, all those of a place side by side: each one where it is in the game itself (its keeper at
// its counter), its goods and their prices; known once its place was explored (or unlocked by hand). The places' index at their right.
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
  love: "M12 20C5 15 3.500 11.500 3.500 8.800A4.300 4.300 0 0 1 12 7.500a4.300 4.300 0 0 1 8.500 1.300C20.500 11.500 19 15 12 20z", museum: "M3 9l9-5 9 5v1.500H3zM8 20.500c0-5 1.500-7 4-7s4 2 4 7M5 20.500h14M12 13.500v-1",
  jobhelp: "M5 4h10a3 3 0 0 1 3 3v13H8a3 3 0 0 1-3-3zM5 17a3 3 0 0 1 3-3h10M11.500 7v3M11.500 11.500h.01", mastery: "M4 20V11M9.500 20V7M15 20v-6M20.500 20V4M3 20.500h18",
  abbey: "M12 3l2.600 5.500 6 .8-4.400 4.100 1.100 5.900-5.300-2.900-5.300 2.900 1.100-5.900L3.400 9.300l6-.8z", foxes: "M4 4l4 3h8l4-3-1 9-7 8-7-8zM9 12h.01M15 12h.01", buyer: "M12 4v16M7 20h10M5 7h14M5 7l-3 6a3 3 0 0 0 6 0zM19 7l-3 6a3 3 0 0 0 6 0z",
};
Object.assign(GL_SHOPS, { weapons: GL_SHOPS.arms, tombola: MG_ICONS.tombola });
// (a place's: in this order)
const GL_SHOP_ORDER = ["arms", "weapons", "armour", "tools", "general", "keys", "fairy", "inn", "save", "mp", "curse", "trade", "love", "coins", "prizes", "tombola", "medals", "bank", "family", "foxes", "buyer", "museum", "smith", "keeper", "party", "abbey", "mastery", "jobhelp", "naming"];
const glHasShops = () => !!(GL.data && (GL.data.maps4 ? GL.data.maps4.shops.length : GL.data.maps));
// every shop: {id, kind, place: its name, seen: whether its place was explored, lists: [{items: [{name, price, n}], price, ch: its chapters}], and where it is}
function glShops() {
  if (GL.data.maps4) return GL.data.maps4.shops.map((s) => ({ ...s, place: m4Place(s.map), whole: m4Name(s.map), seen: !GL.seen || GL.seen.maps.includes(s.map),
    lists: s.lists.map((l) => ({ ...l, items: (l.items || []).map(([n, price]) => ({ n, price, name: (glItemOf(n) || {}).name || GL_UNKNOWN })) })) }));
  let id = 0;
  return GL.data.maps.groups.flatMap((g) => g.maps).flatMap((m) => (m.npcs || []).filter((n) => n.service).map((n) => ({ id: n.service.kind === "love" ? "love" : String(id++), kind: n.service.kind, place: glMapName(m), whole: glMapName(m), seen: !GL.seen || GL.seen.maps.includes(m.number),
    m, who: n, svc: n.service, lists: [{ items: n.service.items || [], price: n.service.price }] })));
}
const glShopKnown = (s) => s.seen || glOwned("shop." + s.id);
const glShopThere = (s) => glMapThere(s.m ? s.m.id : s.map);      // (its place seen by the adventure followed)
const glShopHand = (s) => glShopKnown(s) && glByHand("shops", !!GL.seen && s.seen, "shop." + s.id);
const GL_DW_STORY = [5, 4, 8, 9, 7, 11, 13, 10, 14];         // (Dragon Warrior's maps with a shop, as its journal goes to them)
// their places, in the order of the story (the game's own steps: hub/maps4.py _story; a place from the first chapter it has a shop in on): {name, known, shops, open: how many of them are known, ch, step, head: its chapter's name}
function glShopPlaces() {
  const by = new Map();
  for (const s of glShops()) { const of = s.m || m4Group(s.map); if (!by.has(of)) by.set(of, []); by.get(of).push(s); }
  return [...by].map(([of, shops]) => {
    const seen = shops.some((s) => (s.m ? s.seen : glPlaceSeen(s.map))), open = shops.filter(glShopKnown), from = Math.min(...shops.flatMap((s) => s.lists.flatMap((l) => l.ch || 0)));
    const [ch, step] = Object.entries(of.story || {}).map(([c, n]) => [+c, n]).sort((a, b) => a[1] - b[1]).find(([c]) => c >= from) || [from, GL_DW_STORY.indexOf(of.number)];
    shops.sort((a, b) => GL_SHOP_ORDER.indexOf(a.kind) - GL_SHOP_ORDER.indexOf(b.kind) || (a.lists[0].ch || [0])[0] - (b.lists[0].ch || [0])[0] || a.whole.localeCompare(b.whole, LANG, { numeric: true }));
    return { name: shops[0].place, known: seen || open.length > 0, shops, open: open.length, ch, step, head: of.story ? m4ChapterName(m4Four() ? Math.min(ch, 5) : ch) : "" };
  }).sort((a, b) => a.ch - b.ch || a.step - b.step);
}
// where a shop is in its place; what a place's are called: two of a kind told apart by where they are, else numbered
const glShopPart = (s) => {                                   // (without the letter that tells the maps of one name apart, its chapter: said beside it)
  if (s.m) return "";
  const L = m4All().find((m) => m.id === s.map).label, [, step, part] = gl4MapName({ ...L, var: "", chapter: 0 }).replace(L.place || s.place, "").match(/^\s*(?:\(([^)]*)\))?[\s:\uff1a]*(.*)$/);
  return [step && step.charAt(0).toUpperCase() + step.slice(1), part].filter(Boolean).join(" · ");
};
function glShopNames(shops) {
  const twice = (list, i) => list[i] !== GL_UNKNOWN && list.some((x, j) => j !== i && x === list[i]), kinds = shops.map((s) => (glShopKnown(s) ? glSvcTitle(s) : GL_UNKNOWN));
  const at = kinds.map((n, i) => {                            // (a part called as what is sold there: once)
    const bits = twice(kinds, i) ? glShopPart(shops[i]).split(" · ").filter(Boolean) : [], own = bits.find((x) => x === n || x.startsWith(n + ","));
    return [own || n, ...bits.filter((x) => x !== own)].join(" · ");
  });
  return at.map((n, i) => (twice(at, i) ? `${n} (${at.slice(0, i + 1).filter((x) => x === n).length})` : n));
}
// a price as this kind of shop asks it: gold, the casino's coins, mini medals
function glShopPrice(kind, v) {
  const n = v.toLocaleString(LANG);
  return kind === "prizes" ? t("gl.item.tokens", { n }) : kind === "medals" ? t("gl.shop.medals", { n }) : `${n} ${GL.data.maps ? GL.data.maps.gold : t("gl.stat.gold")}`;
}
// what is said of a shop beside its goods
function glShopNotes(s) {
  const nes = !GL.data.maps4;
  return ({ weapons: ["gl.svc.weapons.back"], tools: nes ? ["gl.svc.tools.sell"] : [], keys: ["gl.svc.keys.max"], inn: ["gl.svc.inn.rest"], save: nes ? ["gl.svc.save.1", "gl.svc.save.2"] : ["gl.svc.save.1", "gl.svc.save.2", "gl.shop.church"], mp: ["gl.svc.mp.1"], curse: ["gl.svc.curse.1"],
    bank: ["gl.shop.bank"], medals: ["gl.shop.medals.d"], family: ["gl.shop.family"], foxes: ["gl.shop.foxes"], buyer: ["gl.shop.buyer"], smith: ["gl.shop.smith"], keeper: ["gl.shop.keeper"], party: ["gl.shop.party"], abbey: ["gl.shop.abbey"], naming: ["gl.shop.naming"], love: ["gl.svc.love.1", "gl.svc.love.2"],
    ...Object.fromEntries(["tombola", "museum", "mastery", "jobhelp"].map((k) => [k, ["gl.shop." + k]])) }[s.kind] || []).map((k) => t(k, { n: s.svc && s.svc.max }));
}
function glShopGoods(s, l) {
  const good = (x, price) => { const i = x.n != null ? glItemOf(x.n) : (GL.data.items || []).find((o) => o.name === x.name);
    return `<button type="button" class="gsgood"${i ? ` data-n="${i.n}" title="${esc(t("gl.shop.item"))}"` : " disabled"}>${i && GL.data.icons ? glItemIcon(i.icon) : ""}<span>${esc(x.name)}</span>${price != null ? `<b class="gsprice">${esc(price)}</b>` : ""}</button>`; };
  const list = (all, head) => (all && all.length ? (head ? `<h5 aria-level="4">${esc(t("gl.svc.trade." + head))}</h5>` : "") + all.map((x) => good(x, x.price != null ? glShopPrice(s.kind, x.price) : null)).join("") : "");
  if (s.kind === "trade" || s.kind === "love") return list(s.svc.give, "give") + list(s.svc.take, "take") + list(s.svc.need, "need");
  const one = (k) => `<div class="gsgood"><span>${esc(t(k))}</span><b class="gsprice">${esc(glShopPrice("", l.price))}</b></div>`;
  return s.kind === "inn" ? one("gl.svc.inn.night") : s.kind === "coins" ? one("gl.shop.coin") : list(l.items);
}
// Where a shop shows on the map (its adventure's id, or "free"; none: nowhere yet): the adventure chosen there if it went there, else the first one that did, else Libre
function glShopFrom(s) {
  const was = GL.source, now = glFile(), on = () => (s.m ? glExplored(s.m) : m4Explored(s.map));
  const from = [now ? now.adventure.id : "free", ...glLogs().map((a) => a.id), "free"].find((id) => { GL.source = id; const f = glFile(); return (f ? f.adventure.id : glEnded() && "free") === id && on(); });
  GL.source = was;
  return from;
}
function glShopGo(s, l) {
  const from = glShopFrom(s);
  if (from !== (GL.source || null)) Object.assign(GL, { source: from, walkKey: null, opened: null });
  if (s.m) Object.assign(GL, { mapWant: s.m.id, lookWant: { x: s.who.x, y: s.who.y } });
  else { m4ChapterFor(s.map, l.ch || undefined); Object.assign(GL, { mapWant: s.map, lookWant: { x: s.x, y: s.y, z: s.z } }); }
  return glGo("maps");
}
// a shop: its sign and what it is called (a click: on the map), when it sells (its chapters: a list each), its goods, what is said of it
function glShopOne(s, name, at = 0) {
  const l = s.lists[at], where = glShopPart(s), when = (x) => { const c = x.ch.filter((n) => n < 6); return m4ChapterNames(c.length ? c : [5]); };
  const several = s.lists.length > 1, said = [...where.split(" · ").filter((x) => !name.includes(x)), l.ch && !several ? when(l) : ""].filter(Boolean).join(" · ");
  return `<h4 aria-level="3">${glIcon(GL_SHOPS[s.kind], 18)}${glShopFrom(s) ? `<button type="button" class="gsgo" title="${esc(t("gl.shop.map"))}">${esc(name)}</button>` : `<span>${esc(name)}</span>`}</h4>${said ? `<p class="muted small">${esc(said)}</p>` : ""}${
    several ? `<div class="opts gswhen" role="radiogroup" aria-label="${esc(t("gl.map4.chapters"))}">${s.lists.map((x, i) => `<button type="button" role="radio" class="opt" aria-checked="${x === l}" data-l="${i}">${esc(when(x))}</button>`).join("")}</div>` : ""}
    ${glShopGoods(s, l)}${glShopNotes(s).map((x) => `<p class="muted small gsnote">${esc(x)}</p>`).join("")}`;
}
// its place as the game shows it, its keeper in the middle: DQ IV's in 3D (maps4.js), Dragon Warrior's by its blocks
function glShopScene(box, s, at) {
  if (GL.data.maps4) return m4Live(box, s.map, s.lists[at].ch[0], s);
  const d = devicePixelRatio || 1, bw = box.clientWidth, bh = box.clientHeight, few = s.k && ((side) => Math.ceil(side / 16 / s.k * d));       // (s.k: that many pixels of the screen one of the game, as much of the place as there is room for)
  const m = s.m, W = Math.min(few ? few(bw) : 15, m.w), H = Math.min(few ? few(bh) : 8, m.h), x0 = Math.max(0, Math.min(m.w - W, s.who.x - (W >> 1))), y0 = Math.max(0, Math.min(m.h - H, s.who.y - (H >> 1) + 1));
  const cv = document.createElement("canvas"), g = cv.getContext("2d"), one = document.createElement("canvas"), map = glMapCanvas(m, undefined, true), models = new Map(GL.data.models.filter((x) => x.kind === "characters").map((x) => [x.id, x]));
  const k = s.k ? s.k / d : Math.ceil(Math.max(bw / W, bh / H) / 16 * d - 1e-6) / d;      // (over the whole place, a pixel of the game a whole number of the screen's)
  cv.width = W * 16; cv.height = H * 16; box.append(cv);
  const mid = (room, side, at) => Math.round((side * 16 * k < room ? (room - side * 16 * k) / 2 : Math.min(0, Math.max(room - side * 16 * k, room / 2 - (at + 0.5) * 16 * k))) * d) / d + "px";      // (its keeper in the middle, but at the map's edge)
  Object.assign(cv.style, { width: cv.width * k + "px", height: cv.height * k + "px", left: mid(bw, W, s.who.x - x0), top: mid(bh, H, s.who.y - y0) });
  const draw = () => {
    if (!cv.isConnected) return;
    g.drawImage(map, (x0 + 1) * 16, (y0 + 1) * 16, W * 16, H * 16, 0, 0, W * 16, H * 16);
    for (const n of s.cast || m.npcs) {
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
  const box = $("gl-grid"), places = glShopPlaces(), key = (s) => "shop." + s.id, by = new Map(places.flatMap((p) => { const names = glShopNames(p.shops); return p.shops.map((s, i) => [key(s), [s, names[i]]]); }));
  box.onwheel = box.onpointerdown = box.onpointermove = box.onpointerup = box.onpointercancel = box.ondblclick = null;
  box.style.backgroundImage = "";
  box.style.setProperty("--icons", GL.data.icons ? `url("${GL.data.icons}")` : "none");
  glGameFont();
  const shop = (s) => {
    const b = key(s), known = glShopKnown(s), hand = glShopHand(s), name = by.get(b)[1], came = glCame(b, hand) ? " glreveal" : "";
    return known ? `<article class="panel gsb${hand ? " glmanual" : ""}${came}" data-v="${b}">${hand ? glPress(false, t("bonus.hide"), name, true) : ""}<div class="gsscene" aria-hidden="true"></div><div class="gsone">${glShopOne(s, name)}</div></article>`
      : `<article class="panel gsb unmet glclick${came}" data-v="${b}">${glPress(true, t("bonus.unveil"), GL_UNKNOWN)}<div class="gsscene">${glItemQ()}</div><div class="gsone"><h4 class="mystery" aria-level="3">${GL_UNKNOWN}</h4></div></article>`;
  };
  const name = (p) => (p.known ? p.name : GL_UNKNOWN), heads = [...new Set(places.map((p) => p.head))], under = (h) => places.filter((p) => p.head === h);
  box.innerHTML = `<div class="gss"><nav class="panel gsidx" aria-label="${esc(t("mg.col.place"))}">${heads.map((h) => (h ? `<h3 aria-level="2">${esc(h)}</h3>` : "") + under(h).map((p) =>
      `<button type="button" data-p="${places.indexOf(p)}"><span${p.known ? "" : ' class="mystery"'}>${esc(name(p))}</span>${p.known && p.shops.some(glShopThere) ? glThere() : ""}<span class="jcount">${p.open}/${p.shops.length}</span></button>`).join("")).join("")}</nav>
    <div><label class="gsto"><span class="muted">${esc(t("mg.col.place"))}</span><select class="sel">${heads.map((h) => { const all = under(h).map((p) => `<option value="${places.indexOf(p)}">${esc(name(p))}</option>`).join(""); return h ? `<optgroup label="${esc(h)}">${all}</optgroup>` : all; }).join("")}</select></label>
    <div class="gsall">${places.map((p, i) => `<section class="gsp" data-p="${i}"><h3 aria-level="2"${p.known ? "" : ' class="mystery"'}>${esc(name(p))}${p.known && p.shops.some(glShopThere) ? glThere() : ""}<span class="muted small">${esc([p.head, p.open + "/" + p.shops.length].filter(Boolean).join(" · "))}</span></h3><div class="gsbs">${p.shops.map(shop).join("")}</div></section>`).join("")}</div></div></div>`;
  const index = [...box.querySelectorAll(".gsidx button")], parts = [...box.querySelectorAll(".gsp")], pick = box.querySelector(".gsto select"), nav = box.querySelector(".gsidx");
  const mark = (i) => {
    index.forEach((x, k) => (k === i ? x.setAttribute("aria-current", "true") : x.removeAttribute("aria-current"))); pick.value = i;
    if (index[i].offsetTop < nav.scrollTop || index[i].offsetTop + index[i].offsetHeight > nav.scrollTop + nav.clientHeight) nav.scrollTop = index[i].offsetTop - nav.clientHeight / 2;
  };
  const go = (i) => { mark(i); parts[i].scrollIntoView({ block: "start", behavior: noMotion() ? "auto" : "smooth" }); };
  index.forEach((b) => (b.onclick = () => go(+b.dataset.p)));
  pick.onchange = () => go(+pick.value);
  if (index.length) arrowList(nav, "button");
  const seen = () => {                                        // (the place at the top of the sight lit in the index)
    const line = box.getBoundingClientRect().top + 60, i = Math.max(0, parts.findLastIndex((x) => x.getBoundingClientRect().top <= line));
    if (!index[i].hasAttribute("aria-current")) mark(i);
  };
  box.onscroll = () => { if (parts[0] && parts[0].isConnected) requestAnimationFrame(seen); else box.onscroll = null; };
  if (parts.length) seen();
  const chosen = (el) => +(el.querySelector('.gswhen [aria-checked="true"]') || { dataset: { l: 0 } }).dataset.l;
  const goods = (el) => {
    const [s, called] = by.get(el.dataset.v), map = el.querySelector(".gsgo");
    if (map) map.onclick = () => glShopGo(s, s.lists[chosen(el)]);
    el.querySelectorAll(".gsgood[data-n]").forEach((b) => (b.onclick = () => { GL.item = { key: GL.key, n: +b.dataset.n }; glGo("items"); }));
    el.querySelectorAll(".gswhen [data-l]").forEach((b) => (b.onclick = () => {
      const at = +b.dataset.l;
      el.querySelector(".gsone").innerHTML = glShopOne(s, called, at);
      glShopScene(el.querySelector(".gsscene"), s, at); goods(el); el.querySelector(`.gswhen [data-l="${at}"]`).focus();
    }));
    if (el.querySelector(".gswhen button")) arrowList(el.querySelector(".gswhen"), "button", (b) => b.click(), true);
  };
  box.querySelectorAll(".gsb").forEach((el) => {
    const unmet = el.classList.contains("unmet");
    if (!unmet) goods(el);
    const press = el.querySelector(".glpress");
    if (press) press.onclick = () => (unmet ? glUnveil(el.dataset.v) : glHide(el.dataset.v));
  });
  glNear(box, box.querySelectorAll(".gsb:not(.unmet)"), (el) => glShopScene(el.querySelector(".gsscene"), by.get(el.dataset.v)[0], chosen(el)), GL.data.maps4 && ((el) => m4Rest(el.querySelector(".gsscene"))));
  if (fresh) box.scrollTop = 0;
}
