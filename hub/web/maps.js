// The maps of Dragon Warrior and Dragon Quest, as a save shows them or free, and the hero walking on them (DQ IV's: maps4.js).
"use strict";

// --- the maps: one map at a time over the whole section, chosen in a menu by group, at 100 %
// (2 pixels of the screen a pixel of the game) in the middle of the sight; the left button held moves it, the wheel
// zooms toward the pointer (and the bar; its percentage, a double click: 100 % again); beyond the map its border's
// block as in the game (no black; a dungeon's black, as in the dark), a block of the map always in sight; the places that lead elsewhere
// (hub/gallery.py: zones; their frames shown, those side by side to the same place one) open the map they lead to, in
// the middle of the sight the place where they lead; on the world only, under each entrance, the name of where it
// leads in the game's window and font. Each map drawn once (its blocks in the palette of its kind). ---
const glMapOne = ([w, h]) => glWhole(Math.min(w / 256, h / 240));      // the maps' 100 % in a sight w x h: the console's picture whole in it
// (GL.mapZoom: how near the maps are seen, 1: 100 %: the same from one to another)
const glMapNear = (room) => glWhole(glMapOne(room) * (GL.mapZoom || 1));
// the lands not explored: a colour of the theme; the maps (the Groups' too) drawn again when it changes (app.js applyTheme)
const glVeil = () => (GL.veil = getComputedStyle($("gl-grid")).getPropertyValue("--surface2").trim());
function glRetint() { const was = GL.veil; if (was && $("gl-grid") && ["maps", "groups"].includes(GL.kind) && GL.dataKey === GL.key + "|" + LANG && glVeil() !== was) glCards(false); }
function glMapCanvas(m, inside, clear) {
  const M = GL.data.maps;
  if (!GL.mapCache || GL.mapCache.key !== GL.dataKey) GL.mapCache = { key: GL.dataKey, imgs: {}, cvs: {} };
  const C = GL.mapCache;
  const fog = clear ? null : glFog(m), veil = fog && glVeil();      // (clear: under the magnifier)
  const key = m.id + "|" + (m.changes || []).filter((c) => glDone(c.when)).map((c) => c.when).join(",") + (inside ? "|in" : "") + "|" + glOpened(m).join(";") + (fog ? "|" + fog.key + veil : "");
  if (C.cvs[key]) return C.cvs[key];
  if (!C.imgs[m.set]) {
    const rgb = M.palettes[m.set].map((c) => (c ? [parseInt(c.slice(1, 3), 16), parseInt(c.slice(3, 5), 16), parseInt(c.slice(5, 7), 16)] : [0, 0, 0]));
    C.imgs[m.set] = M.blocks.map((b) => {
      const raw = atob(b), img = new ImageData(16, 16);
      for (let i = 0; i < 256; i++) { const c = rgb[raw.charCodeAt(i)]; img.data[4 * i] = c[0]; img.data[4 * i + 1] = c[1]; img.data[4 * i + 2] = c[2]; img.data[4 * i + 3] = 255; }
      return img;
    });
  }
  // the map and a block around it (the block beyond it; the world: its water's shores toward the land), at -16, -16;
  // a dungeon: black around it, as the game shows it in the dark
  const cv = document.createElement("canvas"), ctx = cv.getContext("2d"), cells = glCells(m, inside), img = C.imgs[m.set], dark = m.set === "dungeon" || inside;
  cv.width = (m.w + 2) * 16; cv.height = (m.h + 2) * 16; cv.className = "glmapcv";
  if (!dark) for (let y = 0; y < m.h + 2; y++) for (let x = 0; x < m.w + 2; x++) ctx.putImageData(img[m.border], x * 16, y * 16);
  if (m.ring) {
    m.ring.top.forEach((b, x) => ctx.putImageData(img[b], (x + 1) * 16, 0));
    m.ring.bottom.forEach((b, x) => ctx.putImageData(img[b], (x + 1) * 16, (m.h + 1) * 16));
    m.ring.left.forEach((b, y) => ctx.putImageData(img[b], 0, (y + 1) * 16));
    m.ring.right.forEach((b, y) => ctx.putImageData(img[b], (m.w + 1) * 16, (y + 1) * 16));
  }
  // (the overworld's lands not explored yet: their shape on the sea, as DQ IV's map in the game)
  if (fog) ctx.fillStyle = veil;
  for (let i = 0; i < cells.length; i++) {
    const b = cells.charCodeAt(i), x = i % m.w, y = Math.floor(i / m.w);
    if (fog && !fog.seen(x, y) && !M.editor.water.includes(b)) ctx.fillRect((x + 1) * 16, (y + 1) * 16, 16, 16);
    else ctx.putImageData(img[b], (x + 1) * 16, (y + 1) * 16);
  }
  // beyond: its block again and again (as the game shows it, no black)
  const tile = document.createElement("canvas");
  tile.width = tile.height = 16; tile.getContext("2d").putImageData(img[m.border], 0, 0);
  cv.dataset.beyond = dark ? "" : tile.toDataURL();
  return (C.cvs[key] = cv);
}
// --- the tab, the same for every game: at the left a panel (the adventure, the map, what Libre chooses, the places known and what is left to take there,
// the map's music: jukebox.js jbMini), beside it the stage where the map shows; both kept from one map to the next ---
const GL_SITE_ICONS = { town: "M4 11l8-7 8 7M6 10v10h12V10M10 20v-5h4v5", castle: "M4 21V8h3v3h3V6h4v5h3V8h3v13zM10 21v-5h4v5", cave: "M3 20c0-9 4-15 9-15s9 6 9 15zM9 20c0-4 1-6 3-6s3 2 3 6",
  tower: "M8 21V8l4-5 4 5v13zM6 21h12M12 11v3", place: "M12 21c4.500-4.500 7-8 7-11.500a7 7 0 1 0-14 0C5 13 7.500 16.500 12 21zM12 12a2.500 2.500 0 1 0 0-5 2.500 2.500 0 0 0 0 5z" };
const GL_SITE_HEADS = { town: "gl.site.towns", castle: "gl.site.towns", cave: "gl.site.caves", tower: "gl.site.caves", place: "gl.site.others" }, GL_TAKES = ["chest", "jar", "drawer", "ground", "other"], GL_CHEST = 12, GL_BRICK = 4;      // (Dragon Warrior's chest: its block)
function glStage() {
  if (!$("gl-stage")) $("gl-grid").innerHTML = `<aside class="panel mpside" id="gl-side" aria-label="${esc(t("gl.maps.go"))}"><div class="mptop"></div>
    <input type="search" class="inp" placeholder="${esc(t("gl.site.find"))}" aria-label="${esc(t("gl.site.find"))}" hidden><div class="mplist"></div><section class="mphold"></section></aside><div class="panel mpstage" id="gl-stage"></div>`;
  return $("gl-stage");
}
// what several places hold together: {a kind of container: [those taken, all of them]}
const glHold = (all) => Object.fromEntries(GL_TAKES.map((k) => [k, all.reduce(([a, b], h) => (h[k] ? [a + h[k][0], b + h[k][1]] : [a, b]), [0, 0])]).filter(([, n]) => n[1]));
// menus: [[its name (none: several menus, unnamed), its menu]]; sites: the places known, in the story's order ({id, name, icon, to: its map, have: what it holds: glHold}); here: the one shown;
// at: {name, have} of what is shown; go(a map): shown
function glMapSide({ menus, sites, here, at, go }) {
  const side = $("gl-side"), [top, find, list, hold] = side.children, free = !glFile(), was = document.activeElement;
  const again = side.contains(was) && was !== find && !GL.walk.on && (was.dataset.k ? `[data-k="${was.dataset.k}"]` : "." + was.classList[1]);
  const count = ([got, all]) => (free ? all : got + "/" + all), sum = (have) => Object.values(have).reduce(([a, b], n) => [a + n[0], b + n[1]], [0, 0]);
  top.innerHTML = menus.filter(([, menu]) => menu).map(([name, menu]) => (name ? `<label class="mpsel"><span class="muted">${esc(name)}</span>${menu}</label>` : `<div class="mpfree">${menu}</div>`)).join("");
  find.hidden = !sites.length;
  const row = (s) => { const n = sum(s.have); return `<button type="button" data-k="${esc(s.id)}"${s.id === here ? ' aria-current="true"' : ""}><i>${glIcon(GL_SITE_ICONS[s.icon], 17)}</i><span>${esc(s.name)}</span>${n[1] ? `<span class="jcount">${count(n)}</span>` : ""}</button>`; };
  const head = (s) => (s.icon === "cave" && !GL.data.maps4 ? "gl.mapgroup.caves" : GL_SITE_HEADS[s.icon]), heads = ["gl.site.towns", "gl.site.caves", "gl.mapgroup.caves", "gl.site.others"], y = list.scrollTop, moved = list.dataset.here !== here;
  list.innerHTML = heads.map((h) => { const of = sites.filter((s) => head(s) === h); return of.length ? `<section><h3 aria-level="2">${esc(t(h))}</h3>${of.map(row).join("")}</section>` : ""; }).join("") + `<p class="muted" hidden>${esc(t("find.none"))}</p>`;
  list.dataset.here = here;
  const rows = [...list.querySelectorAll("button")], sift = () => {
    const q = seekable(find.value.trim());
    rows.forEach((b) => (b.hidden = !seekable(b.children[1].textContent).includes(q)));
    list.querySelectorAll("section").forEach((x) => (x.hidden = !x.querySelector("button:not([hidden])")));
    list.lastElementChild.hidden = !rows.length || rows.some((b) => !b.hidden);
  };
  rows.forEach((b) => (b.onclick = () => go(sites.find((s) => s.id === b.dataset.k).to)));
  find.oninput = sift; sift();
  find.onkeydown = (ev) => { const b = ev.key === "Enter" && rows.find((x) => !x.hidden); if (b) b.click(); };
  if (rows.length) arrowList(list, "button:not([hidden])");
  list.scrollTop = y;
  const on = list.querySelector("[aria-current]");            // (another place shown: its row in sight)
  if (on && moved && (on.offsetTop < y || on.offsetTop + on.offsetHeight > y + list.clientHeight)) list.scrollTop = on.offsetTop - list.clientHeight / 2;
  const kinds = at ? Object.entries(at.have) : [];
  hold.hidden = !kinds.length;
  hold.innerHTML = at ? `<h3 aria-level="2">${esc(at.name)}</h3><ul>${kinds.map(([k, n]) => `<li${free || n[0] < n[1] ? "" : ' class="taken"'}><i>${k === "other" ? glIcon("M5 12h.01M12 12h.01M19 12h.01", 24) : GL.data.maps4 ? `<img src="/gallery/${GL.key}/m4.take.${k}.png" alt="">` : ""}</i><span>${esc(t(k === "other" ? "side.fam.others" : "gl.take." + k))}</span><span class="jcount">${count(n)}</span></li>`).join("")}</ul>` : "";
  if (!GL.data.maps4) hold.querySelectorAll("li > i").forEach((i) => i.append(glAlone(GL_CHEST)));
  const focus = again && side.querySelector(again);
  if (focus) focus.focus({ preventScroll: true });
}
// a block that stands on the floor of a dungeon, by itself: without the floor's pixels around it
function glAlone(block) {
  const { cvs } = glEdBlocks("dungeon"), cv = document.createElement("canvas"), g = cv.getContext("2d"), n = (cv.width = cv.height = cvs[block].width), of = (c) => new Uint32Array(c.getContext("2d").getImageData(0, 0, n, n).data.buffer);
  const px = of(cvs[block]), floor = of(cvs[GL_BRICK]), todo = Array.from({ length: n }, (_, i) => [i, i * n, (n - 1) * n + i, i * n + n - 1]).flat();
  while (todo.length) {
    const i = todo.pop();
    if (!px[i] || px[i] !== floor[i]) continue;
    px[i] = 0;
    todo.push(...[i % n && i - 1, (i + 1) % n && i + 1, i - n, i + n].filter((k) => k > 0 && k < px.length));
  }
  g.putImageData(new ImageData(new Uint8ClampedArray(px.buffer), n), 0, 0);
  return cv;
}
// over the map: closer or farther (100 %: back to it), the magnifier (lens), back where it opens, then what the map adds (more)
const GL_HOME_ICON = "M12 3v4M12 17v4M3 12h4M17 12h4M12 8.500a3.500 3.500 0 1 0 0 7 3.500 3.500 0 0 0 0-7z";
function glMapBar(lens, more) {
  const zoom = (d, icon, name) => `<button type="button" class="btn icon ghost" data-z="${d}" title="${esc(t(name))}" aria-label="${esc(t(name))}">${glIcon(icon, 16)}</button>`;
  return `<div class="mpbar">${zoom(-1, "M5 12h14", "gl.zoom.out")}<button type="button" class="glzv" title="${esc(t("gl.zoom.whole"))}">100 %</button>${zoom(1, "M5 12h14M12 5v14", "gl.zoom.in")}<i></i>${lens ? glLensButton() : ""}
    <button type="button" class="btn small ghost mphome" title="${esc(t("gl.zoom.reset"))}">${glIcon(GL_HOME_ICON, 17)}<span>${esc(t("gl.map.home"))}</span></button><button type="button" class="btn small ghost mpwhole">${glIcon("M4 9V4h5M15 4h5v5M20 15v5h-5M9 20H4v-5", 17)}<span>${esc(t("gl.map.whole"))}</span></button>${more}</div>`;
}
// what its colours say, a journal's: what is left to take there, what is taken, the lands still to explore ("left", "taken", "veil")
const glMapKey = (kinds) => (kinds.length ? `<div class="mpkey">${kinds.map((k) => `<span><i class="mpdot ${k}"></i>${esc(t("gl.key." + k))}</span>`).join("")}</div>` : "");
// the next zoom, closer (d 1) or farther (-1): a quarter of it, a pixel of the game a whole number of the screen's (one: how many of the page it takes at a zoom of 1)
const glZoomStep = (z, d, one = 1) => { const k = one * (devicePixelRatio || 1), n = Math.round(z * k); return d < 0 ? (n > 1 ? Math.min(n - 1, Math.round(n / 1.25)) / k : z / 1.25) : n < 1 ? Math.min(1 / k, z * 1.25) : Math.max(n + 1, Math.round(n * 1.25)) / k; };
// --- the maps, shown as a file has them or free. A file
// (the menu: an adventure, its latest save): its events, the maps its adventure explored, the doors and chests it opened for
// good, its chests' and shops' contents (its randomizer's), its hero where and as it is; nothing changed for good by hand (no
// trigger; a door or a chest opened by a click until one leaves the map). Libre: every map, the game's contents as its code has them, the events reached once (any
// adventure, deleted or not) made by hand, everything as at first again on another map; the hero walked there (free), in the
// look chosen. The hero always as the game puts him on a passage taken. ---
const glEndedIn = () => !GL.bonus || !GL.seen || GL.bonus.finished || glOfficial("maps") || (GL.seen.story || []).includes("dragonlord");
const glEnded = () => glEndedIn() || unlocked(GL.key, "maps");
const glMapByNumber = (n) => GL.data.maps.groups.flatMap((g) => g.maps).find((x) => x.number === n);
const glReached = () => new Set((GL.seen && GL.seen.story) || []);
// the file shown: an adventure's id, or "free" (its menu; by default the latest save's adventure, Libre without one)
// (Libre: open once the Dragonlord is defeated; until then an adventure's)
function glFile() {
  const adventure = GL.source === "free" && glEnded() ? null : glLogs().find((a) => a.id === GL.source) || glLog();     // (a journal while there is one: Libre opened changes nothing)
  return adventure ? { adventure, save: glLatestOf(adventure) } : null;
}
// (an adventure's log, its game mode named when it is not the enhanced game's: each mode its saves; its hero's
// name alone: the adventure logs only, an automatic save shown as the log it comes from, hub/progress.py _dq456_shown)
const glLogName = (a) => (a.hero || t("gl.fight.log", { n: a.log })) + (a.mode && a.mode !== "enhanced" ? ` (${playModeName(a.mode)})` : "");     // (its hero's name)
const glLogs = () => (GL.saves ? GL.saves.adventures.filter((a) => a.saves.length && a.log) : []);
function glFileMenu() {
  const list = glLogs(), f = glFile();
  const opt = (v, text, on) => `<option value="${esc(v)}"${on ? " selected" : ""}>${esc(text)}</option>`;
  if (!list.length && !glEnded()) return "";
  return `<select class="sel glsave">${glEnded() ? opt("free", t("gl.source.free"), !f) : ""}${
    list.map((a) => opt(a.id, glLogName(a), f && f.adventure.id === a.id)).join("")}</select>`;
}
// the events: a file's as its save has them; Libre's made by hand, kept on its map only
GL.story = new Set();
GL.freeStory = { map: null, ids: new Set() };
const glDone = (id) => GL.story.has(id);
const glNow = (x) => (!x.when || glDone(x.when)) && (!x.unless || !glDone(x.unless));
function glStory(id, on) {
  const F = GL.freeStory;
  if (id && on) F.ids.add(id); else if (id) F.ids.delete(id); else F.ids.clear();
  if (!glFile()) GL.story = new Set(F.ids);
}
// the doors and chests opened on a map: those opened by a click, until one leaves it (as in the game);
// a file's adventure's too, for good (where the map has one)
function glOpened(m) {
  const own = GL.opened && GL.opened.map === m.id ? [...GL.opened.cells] : [], f = glFile();
  if (!f) return own;
  const there = new Set([...(m.chests || []), ...(m.doors || [])].map((c) => c.x + "," + c.y)), E = f.adventure.explored || {};
  const game = [...(E.chests || []), ...(E.doors || [])].filter((c) => c[0] === m.number).map((c) => c[1] + "," + c[2]).filter((xy) => there.has(xy));
  return [...new Set([...game, ...own])];
}
// the hero's look in Libre (four, chosen over the walk's button)
const GL_SKINS = ["hero", "hero_weapon", "hero_shield", "hero_both"];
const glSkin = () => (GL_SKINS.includes(store("hub.gallery.skin")) ? store("hub.gallery.skin") : "hero_both");
// the state shown (each time the maps are drawn): its events and its hero (GL.walk)
function glGameState(m) {
  const W = GL.walk, M = GL.data.maps, f = glFile();
  if (f) {
    const st = f.save.state, map = glMapByNumber(st.map), key = ["file", GL.key, f.adventure.id, f.save.id, f.save.time].join("|");
    GL.story = new Set(f.adventure.story || st.story || []);     // (its saves' and its record's: the most advanced)
    if (GL.walkKey !== key) {                                // (the save's hero, again whenever another save is shown)
      GL.walkKey = key;
      Object.assign(W, { on: false, held: null, shown: !!map, model: st.look, map: map ? map.id : null, x: st.x, y: st.y, d: GL_DIRS[st.dir] ?? 2 });
    }
    W.on = false;
    GL.stateKey = key;
  } else {
    if (m && GL.freeStory.map !== m.id) GL.freeStory = { map: m.id, ids: new Set() };      // (another map: as at first)
    GL.story = new Set(GL.freeStory.ids);
    const key = "free|" + GL.key;
    if (GL.walkKey !== key) {                                // (at first: before the king)
      GL.walkKey = key;
      const s = M.start;
      Object.assign(W, { on: false, held: null, shown: true, map: s.map, x: s.x, y: s.y, d: GL_DIRS[s.dir] ?? 2 });
    }
    W.model = glSkin();
    GL.stateKey = key;
  }
}
// what was changed by hand (a button brings it back as at first)
const glChanged = (m) => (!glFile() && GL.freeStory.ids.size > 0) || (!!GL.opened && GL.opened.map === m.id && GL.opened.cells.size > 0);
// the overworld discovered: where a file's hero walked, 5 blocks around him, its other lands grey; the
// Dragonlord defeated: a file's that did it, and Libre's (open since), shown whole, every map too
const glWon = (f) => !f || (f.adventure.story || f.save.state.story || []).includes("dragonlord");
function glFog(m) {
  const f = glFile();
  if (m.number !== 1 || !GL.seen || glWon(f)) return null;
  const src = (f.adventure.explored || {}).world || "";
  if (!GL.fog || GL.fog.src !== src) {
    const raw = atob(src), bits = new Uint8Array(raw.length);
    let hash = 0;
    for (let i = 0; i < raw.length; i++) { bits[i] = raw.charCodeAt(i); hash = (hash * 31 + bits[i]) | 0; }
    GL.fog = { src, bits, key: raw.length + ":" + hash };
  }
  const { bits, key } = GL.fog;
  return { key, seen: (x, y) => { const n = y * m.w + x; return x >= 0 && y >= 0 && x < m.w && y < m.h && !!(bits[n >> 3] & (0x80 >> (n & 7))); } };
}
// a map unlocked: one a file's adventure explored (its hero's map too), or all of them (glWon)
function glExplored(m) {
  const f = glFile();
  return !m || !GL.seen || glWon(f) || ((f.adventure.explored || {}).maps || []).includes(m.number) || (!f.adventure.explored.since && glMapByNumber(f.save.state.map) === m);
}
// the maps' menu: every map, "???" (its group's name too) until unlocked
const GL_TANTEGEL = 0x04;                                    // MAP_TANTCSTL_GF: the castle the world map is centred on
function glMapMenu(m) {
  const M = GL.data.maps;
  return `<select class="sel glmsel">${m ? "" : `<option value="" selected hidden>${esc(t("gl.maps.go"))}</option>`}${
    M.groups.map((g) => `<optgroup label="${esc(g.maps.some(glExplored) ? (g.place || t("gl.mapgroup." + g.id)) : "???")}">${g.maps.map((x) => `<option value="${esc(x.id)}"${m && x.id === m.id ? " selected" : ""}${glExplored(x) ? "" : " disabled"}>${esc(glExplored(x) ? glMapName(x) : "???")}</option>`).join("")}</optgroup>`).join("")}</select>`;
}
// the places of these maps a file explored (Libre: all of them), the chests it took there (a place: the maps whose names begin alike)
function glSites() {
  const f = glFile(), took = new Set(((f && (f.adventure.explored || {}).chests) || []).map(String)), by = new Map();
  for (const g of GL.data.maps.groups.slice(1)) for (const m of g.maps) { const id = m.name.split("_")[0]; if (!by.has(id)) by.set(id, { id, of: g.id, maps: [] }); by.get(id).maps.push(m); }
  return [...by.values()].filter((s) => s.maps.some(glExplored)).map(({ id, of, maps }) => {
    const chests = maps.flatMap((m) => (m.chests || []).map((c) => took.has([m.number, c.x, c.y].join())));
    return { id, name: glPlaceName(maps[0]), icon: of === "caves" ? "cave" : of === "towns" || id === "brecconary" ? "town" : "castle", to: maps.find(glExplored).id, have: glHold([{ chest: [chests.filter(Boolean).length, chests.length] }]) };
  });
}
function glMapsSide(m) {
  const sites = m ? glSites() : [], here = m && m.name.split("_")[0], on = sites.find((s) => s.id === here), Z = GL.data.maps.zones, go = (id) => GL.mapGo([...(m && Z[m.id]) || [], ...Object.values(Z).flat()].find((h) => h.to[0] === id) || { to: [id] });      // (as by the way that leads there, from here first)
  glMapSide({ menus: [[t("gl.site.adventure"), glFileMenu()], [t("mg.col.place"), glMapMenu(m)]], sites, here, go, at: on || (m && { name: glMapName(m), have: glHold(sites.map((s) => s.have)) }) });
  const side = $("gl-side"), sel = side.querySelector(".glmsel"), file = side.querySelector(".glsave");
  sel.onchange = () => go(sel.value);
  if (file) file.onchange = () => {                          // (the world, whole in the sight)
    glSource(file.value);
    GL.mapId = GL.data.maps.groups[0].maps[0].id;
    GL.mapWhole = true; GL.mapView = null; glShowMap(true);
  };
}
// nothing explored yet: the menus alone, and what to do
function glMapsNone(box) {
  box.onwheel = box.onpointerdown = box.onpointermove = box.onpointerup = box.onpointercancel = box.ondblclick = null;
  box.style.backgroundImage = "";
  glMusic(null);
  box.innerHTML = `<p class="glmnone muted">${esc(t("gl.maps.none.play"))}</p>`;
  glMapsSide(null);
}
// walking the hero: Libre only, free (a journal: no button); over its button, his four looks to
// choose, one of them walks
const glWalkButton = () => (glFile() ? "" : `<button type="button" class="btn icon ghost glwalkbtn" aria-pressed="${!!GL.walk.on}" title="${esc(t("gl.walk"))}" aria-label="${esc(t("gl.walk"))}">${glIcon(GL_WALK_ICON, 18)}</button>`);
// (open while the pointer is over the button or the looks, closed a moment after it leaves them; a look chosen: the hero
// walks in it; small, centred under the button)
function glSkinHover(btn) {
  if (GL.skins && GL.skins.btn === btn) { clearTimeout(GL.skins.t); return; }
  glSkinShut();
  const models = GL_SKINS.map((id) => GL.data.models.find((x) => x.id === id)).filter(Boolean);
  const { pop, close } = glPopover(btn, "glskins", models.map((x) => `<button type="button" class="btn ghost glskin${x.id === glSkin() ? " on" : ""}" data-id="${esc(x.id)}" title="${esc(glName(x))}" aria-label="${esc(glName(x))}"><canvas></canvas></button>`).join(""), true);
  GL.skins = { btn, close, t: 0 };
  pop.querySelectorAll(".glskin").forEach((b) => {
    const model = models.find((x) => x.id === b.dataset.id), cv = b.querySelector("canvas");
    glDraw(cv, model, glNpcFrame({ model, d: 2 }, 0));
    b.onclick = () => { glSkinShut(); store("hub.gallery.skin", model.id); GL.walk.on = true; GL.walk.held = null; glMaps(false); };
  });
}
function glSkinShut() { if (!GL.skins) return; clearTimeout(GL.skins.t); GL.skins.close(); GL.skins = null; }
document.addEventListener("pointerover", (ev) => {
  const S = GL.skins;
  if (!S) return;
  if (!S.btn.isConnected) { glSkinShut(); return; }
  clearTimeout(S.t);
  if (!(S.btn.contains(ev.target) || (ev.target.closest && ev.target.closest(".glskins")))) S.t = setTimeout(glSkinShut, 300);
});
// a map's things revealed: the button on, a click on a chest shows what is in it, on a character what it offers (a shop, an inn...); off, nothing told
const GL_EYE_ICON = "M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7S2 12 2 12zM12 9a3 3 0 1 1 0 6 3 3 0 0 1 0-6z";
const GL_RV = { taken: glIcon("M5 12.5l4.5 4.5L19 7.5", 10), unknown: "?", left: "" };      // (a container's mark in a journal)
const glRevealOn = () => store("hub.gallery.reveal") === "1";
// The magnifier: on, a round glass over the pointer shows a journal's lands not explored yet, their places as the game draws them (no
// frame, no name: those already discovered alone); move(x, y): where it is in the box's pixels, or null (gone: the pointer out, the glass off)
const GL_LENS = 90, GL_LENS_ICON = "M10.5 4a6.5 6.5 0 1 1 0 13 6.5 6.5 0 0 1 0-13zM20 20l-4.8-4.8";
const glLensOn = () => store("hub.gallery.lens") === "1";
const glLensButton = () => `<button type="button" class="btn small ghost gllensbtn" aria-pressed="${glLensOn()}" title="${esc(t("gl.lens"))}">${glIcon(GL_LENS_ICON, 17)}<span>${esc(t("gl.lens.name"))}</span></button>`;
function glLens(box, move) {
  const ring = document.createElement("div"), btn = box.querySelector(".gllensbtn");
  ring.className = "gllens"; ring.hidden = true; box.append(ring);
  const off = () => { ring.hidden = true; move(null); };
  const on = (ev) => {
    if (!ring.isConnected) return;
    if (!glLensOn() || ev.target.closest(".mpbar, .mpkey, .glpop")) return off();
    const r = box.getBoundingClientRect(), x = ev.clientX - r.left, y = ev.clientY - r.top;
    ring.hidden = false; ring.style.transform = `translate(${x - GL_LENS}px, ${y - GL_LENS}px)`; move(x, y);
  };
  for (const [k, f] of [["pointermove", on], ["pointerleave", off]]) { if (box["_" + k]) box.removeEventListener(k, box["_" + k]); box["_" + k] = f; box.addEventListener(k, f); }
  if (btn) btn.onclick = () => { store("hub.gallery.lens", glLensOn() ? "0" : "1"); btn.setAttribute("aria-pressed", glLensOn()); btn.blur(); off(); };
}
const glLatestOf = (a) => a.saves.reduce((best, v) => ((v.time || 0) > (best.time || 0) ? v : best), a.saves[0]);
const glRevealButton = () => `<button type="button" class="btn icon ghost glrevealbtn" aria-pressed="${glRevealOn()}" title="${esc(t("gl.reveal"))}" aria-label="${esc(t("gl.reveal"))}">${glIcon(GL_EYE_ICON, 18)}</button>`;
function glCells(m, inside) {                               // (inside: true / false, the view under roofs; else as the game reads it)
  const cells = atob(m.cells).split(""), cover = m.cover ? atob(m.cover) : null, R = GL.data.maps.roof;
  for (const c of m.changes || []) if (glDone(c.when)) cells[c.y * m.w + c.x] = String.fromCharCode(c.block);
  for (const xy of glOpened(m)) { const [x, y] = xy.split(",").map(Number); cells[y * m.w + x] = String.fromCharCode(GL.data.maps.opened); }
  // (under a roof: from outside the roofs, from inside the rest black; hub/gallery.py)
  if (cover && R && inside !== undefined) for (let i = 0; i < cells.length; i++) {
    const under = cover.charCodeAt(i) === 1;
    if (!inside && under) cells[i] = String.fromCharCode(R.outside);
    else if (inside && !under) cells[i] = String.fromCharCode(R.inside);
  }
  return cells.join("");
}
// a frame of a character, its sprite palettes darkened as the game fades them (their colour - $10 a step; below: black)
function glDimColour(code, step) { const F = GL.data.maps.fade; return code === null ? null : F.nes[code - 16 * step < 0 ? 0x0F : code - 16 * step]; }
function glDrawDim(cv, m, fi, step) {
  if (!step) return glDraw(cv, m, fi);
  const F = GL.data.maps.fade, f = m.frames[fi], raw = atob(f.px), img = new ImageData(f.w, f.h);
  const rgb = F.sprites.map((c) => { const x = glDimColour(c, step); return x && [parseInt(x.slice(1, 3), 16), parseInt(x.slice(3, 5), 16), parseInt(x.slice(5, 7), 16)]; });
  for (let i = 0; i < raw.length; i++) { const c = rgb[raw.charCodeAt(i)]; if (c) { img.data[4 * i] = c[0]; img.data[4 * i + 1] = c[1]; img.data[4 * i + 2] = c[2]; img.data[4 * i + 3] = 255; } }
  if (cv.width !== f.w || cv.height !== f.h) { cv.width = f.w; cv.height = f.h; }
  cv.getContext("2d").putImageData(img, 0, 0);
}
// a map's blocks, their palette darkened by a step of the fade (made once a kind of map and step)
function glDimBlocks(set, step) {
  const C = GL.mapCache, M = GL.data.maps, k = set + step;
  C.dim = C.dim || {};
  if (!C.dim[k]) {
    const rgb = M.fade.codes[set].map((c) => { const x = glDimColour(c, step); return [parseInt(x.slice(1, 3), 16), parseInt(x.slice(3, 5), 16), parseInt(x.slice(5, 7), 16)]; });
    C.dim[k] = M.blocks.map((b) => { const raw = atob(b), img = new ImageData(16, 16); for (let i = 0; i < 256; i++) { const c = rgb[raw.charCodeAt(i)]; img.data[4 * i] = c[0]; img.data[4 * i + 1] = c[1]; img.data[4 * i + 2] = c[2]; img.data[4 * i + 3] = 255; } return img; });
  }
  return C.dim[k];
}
const glWait = (frames) => new Promise((ok) => setTimeout(ok, frames * 1000 / ((GL.data && GL.data.fps) || 60)));
// the bridge's water (palette 0, colour 3 of the blocks, the map's and around it) in its own canvas, to flash it
function glMapMask(m, index) {
  const M = GL.data.maps, cells = glCells(m), cv = document.createElement("canvas"), ctx = cv.getContext("2d");
  const masks = M.blocks.map((b) => { const raw = atob(b), img = new ImageData(16, 16); for (let i = 0; i < 256; i++) if (raw.charCodeAt(i) === index) img.data[4 * i + 3] = 255; return img; });
  cv.width = (m.w + 2) * 16; cv.height = (m.h + 2) * 16; cv.className = "glmapcv";
  if (m.ring) {
    m.ring.top.forEach((b, x) => ctx.putImageData(masks[b], (x + 1) * 16, 0));
    m.ring.bottom.forEach((b, x) => ctx.putImageData(masks[b], (x + 1) * 16, (m.h + 1) * 16));
    m.ring.left.forEach((b, y) => ctx.putImageData(masks[b], 0, (y + 1) * 16));
    m.ring.right.forEach((b, y) => ctx.putImageData(masks[b], (m.w + 1) * 16, (y + 1) * 16));
  }
  for (let i = 0; i < cells.length; i++) ctx.putImageData(masks[cells.charCodeAt(i)], (i % m.w + 1) * 16, (Math.floor(i / m.w) + 1) * 16);
  return cv;
}
// a map's name; Dragon Quest's places its own texts name: their name (m.place, Japanese), their part in the hub's words
// (the game's things in the game's language, the hub's in the hub's)
const GL_PARTS = { tantegel_throne: "throne", tantegel_cellar: "cellar", garin_grave: "floor" };
const glMapName = (m) => (m.place ? (GL_PARTS[m.name] ? t("gl.mappart." + GL_PARTS[m.name], { place: m.place, n: m.n }) : m.place)
  : t("gl.map." + m.name, { n: m.n }));
// a place's name on the world map: a cave's without its floor
const GL_PLACES = ["mountain_cave", "garin_grave", "erdrick_cave"];
const glPlaceName = (m) => (GL_PLACES.includes(m.name) ? m.place || t("gl.place." + m.name) : glMapName(m));
const glMapOf = (id) => GL.data.maps.groups.flatMap((g) => g.maps).find((m) => m.id === id);
// a sound effect, at once (decoded beforehand: an <audio> starts late), at the jukebox's volume -> its end; at once without sound (heard: those under way, to be stopped)
async function glSound(id, heard) {
  if (!id || JB.muted || !JB.vol) return;
  const buf = await glFetchSound(id);
  if (!buf) return;
  const ctx = jbAudio(), src = ctx.createBufferSource();
  src.buffer = buf; src.connect(JB.master);
  if (heard) heard.add(src);
  await new Promise((ok) => { src.onended = ok; src.start(); });
}
// someone's words: their sound (id()) again and again while he is held down, as the letters come in a window of words
const GL_TALK = 80;
function glTalks(el, id) {
  el.onpointerdown = (ev) => {
    if (ev.button) return;
    glSound(id);
    const beep = setInterval(() => (el.isConnected ? glSound(id) : clearInterval(beep)), GL_TALK);
    for (const k of ["pointerup", "pointercancel", "blur"]) addEventListener(k, () => clearInterval(beep), { once: true });
  };
}
// a jingle of the game: the map's music paused meanwhile, then on again (as the game does); done once it has ended
async function glJingle(id) {
  const ours = JB.playing && glMusicMine();
  if (ours) jbPause();
  await glSound(id);
  if (ours && JB.cur && JB.cur.id === GL.music && !JB.playing) jbToggle();
}
function glGameFont() {                                     // the games' fonts, for their windows (/gamefont: translation/gamefont.py)
  if ($("gl-font")) return;
  const st = document.createElement("style");
  // (Dragon Quest's kana: its own ROM's letters, ゛ ゜ above them, in the same family: translation/gamefont.py "famicom")
  st.id = "gl-font"; st.textContent = `@font-face { font-family: "gf-nes"; src: url("/gamefont/nes/dq1/nes.ttf") format("truetype"); font-display: block; }
    @font-face { font-family: "gf-nes"; src: url("/gamefont/famicom/dq1/famicom.ttf") format("truetype"); unicode-range: U+3000-30FF; font-display: block; }
    ${["dq4", "dq5", "dq6"].map((g) => `@font-face { font-family: "gf-${g}"; src: url("/gamefont/mobile/${g}/message.ttf") format("truetype"); font-display: block; }`).join("\n    ")}`;
  document.head.appendChild(st);
}
const glFamily = () => "gf-" + (GL.platform === "mobile" ? GL.key.split("/")[1] : "nes");
// its texts shown only once it has loaded (a missing font answers at once; at most 8 s)
function glGameFontReady() {
  glGameFont();
  if (!document.fonts) return Promise.resolve();
  return Promise.race([document.fonts.load(`8px "${glFamily()}"`, GL.key === "famicom/dq1" ? "Hあ" : undefined).catch(() => {}), new Promise((ok) => setTimeout(ok, 8000))]);
}
// What a part proposes: a map's music, a battle's, in the one player (jukebox.js jbMini): it takes the place of what plays there and goes on from one place to the next that has the same; paused, or nothing
// chosen: named, to play (glMusicPlay). A part that proposes none leaves what plays alone. GL.musicWant: what is proposed; GL.music: the one played for it.
const glMusicOn = () => JB.playing || JB.wait || (!JB.cur && store("hub.player.on") === "1");
const glMusicMine = () => !!JB.cur && JB.curKey === GL.key && JB.cur.id === GL.music;
const glMusicTracks = async (key = GL.key) => {
  const [platform, game] = key.split("/");
  if (!GL.tracks || GL.tracks.key !== key) GL.tracks = { key, lang: LANG, list: (await api("jukebox_tracks", { platform, game, lang: LANG })).tracks };
  if (!JB.games.length) JB.games = await api("jukebox");      // (the player names the game)
};
const glMapTrackName = () => {
  const tr = GL.musicWant && GL.tracks && GL.tracks.key === GL.key && GL.tracks.list.find((x) => x.id === GL.musicWant);
  return tr ? jbName(tr, GL.key) : t("nav.jukebox");
};
const glMusics = (id) => GL.tracks.list.filter((x) => x.kind === "music" && (x.id === id || !GL.seen || GL.seen.musics.includes(x.n) || unlocked(GL.key, "jukebox") || glOwned("music." + x.n)));      // (those known, `id` too)
// the player's button, nothing chosen: what is proposed, else the game's first music known
function glMusicPlay() {
  store("hub.player.on", "1");
  const first = glMusics()[0];
  if (GL.musicWant || first) glMusicGo(GL.musicWant || first.id);
}
async function glMusicGo(id) {
  const key = GL.key;
  try { await glMusicTracks(key); } catch (e) { return; }
  const all = glMusics(id), i = all.findIndex((x) => x.id === id);
  if (i < 0 || GL.key !== key || (GL.musicWant && GL.musicWant !== id)) return;
  GL.music = id;
  jbPlay(i, all, key);
}
function glMusic(id) {
  if (typeof JB === "undefined") return;
  GL.musicWant = id;
  if (!id) return jbShow();
  if (JB.cur && JB.curKey === GL.key && JB.cur.id === id) { GL.music = id; return jbShow(); }
  if (glMusicOn()) return glMusicGo(id);
  if (JB.cur) jbStop(); else jbShow();
  glMusicTracks().then(() => { if (GL.musicWant === id) jbShow(); }, () => {});
}
// (the game stops its music there: a castle that takes off, a scene)
function glHush() { GL.musicWant = null; if (glMusicMine()) { jbStop(); store("hub.player.on", "1"); } }

// What lives on a map, as at the start of the game (hub/gallery.py): its characters stepping in
// place as the game draws them (the two frames of their walk every 16 frames, all together; a guard on duty never), the
// moving ones moving as the game moves them (NPC movement: 2 of them at a time, 16 frames each, in turn: every 80
// frames one turns a way at random and, if it can, walks one block there in 16 frames: not off the map, not onto
// another one, not onto a block from $0D on, not from under a roof to outside or back); those who offer a service: a
// click shows their card (what they do, sell and at what price), the one shown stops, the others beep as a message
// written; the chests: a click, what is in
// it and the game's sound (not opened; a chest with nothing to take: no sound, as in the game); the doors: a click, the
// sound of one opening (not opened).
const GL_DIRS = { up: 0, right: 1, down: 2, left: 3 }, GL_MOVES = [[0, -1], [1, 0], [0, 1], [-1, 0]];
const GL_NPC_WALL = 0x0D;                                   // BLK_FFIELD: NPCs walk on the blocks below it
function glNpcs(m, plane) {
  const models = new Map(GL.data.models.filter((x) => x.kind === "characters").map((x) => [x.id, x]));
  return (m.npcs || []).map((n) => {
    const model = models.get(n.model);
    if (!model) return null;
    const el = document.createElement("button"), cv = document.createElement("canvas");
    el.className = "glnpc" + (n.service ? " svc" : "");
    el.type = "button";
    if (n.service) { el.title = glSvcTitle(n.service); el.setAttribute("aria-label", `${t("gl.char." + n.model)} : ${glSvcTitle(n.service)}`); }
    else el.setAttribute("aria-label", t("gl.char." + n.model));
    el.append(cv); plane.append(el);
    return { ...n, model, el, cv, d: GL_DIRS[n.dir], mx: 0, my: 0, moving: false, shown: "" };
  }).filter(Boolean);
}
function glNpcFrame(n, f) {
  const orient = n.model.orients.includes(GL_DIRECTIONS[n.d]) ? GL_DIRECTIONS[n.d] : n.model.front;
  const walk = n.model.anims[0] && n.model.anims[0].steps.find((s) => s.orient === orient);
  return walk ? walk.frames[Math.floor(f / 16) % walk.frames.length] : n.model.poses[orient];
}
const GL_DIRECTIONS = ["up", "right", "down", "left"];
// a service's card: the game's names and prices, the hub's words (gl.svc.*)
const glSvcTitle = (s) => t("gl.svc." + s.kind);
function glSvcCard(s, G) {
  const rows = (items, price) => `<table class="glprices">${items.map((x) => `<tr><td>${esc(x.name)}</td>${price ? `<td>${esc(price(x))}</td>` : ""}</tr>`).join("")}</table>`;
  const cost = (x) => `${x.price} ${G}`, note = (k, a) => `<p>${esc(t(k, a))}</p>`;
  const body = {
    weapons: () => rows(s.items, cost) + note("gl.svc.weapons.back"),
    tools: () => rows(s.items, cost) + note("gl.svc.tools.sell"),
    keys: () => rows(s.items, cost) + note("gl.svc.keys.max", { n: s.max }),
    fairy: () => rows(s.items, cost),
    inn: () => rows([{ name: t("gl.svc.inn.night"), price: s.price }], cost) + note("gl.svc.inn.rest"),
    save: () => note("gl.svc.save.1") + note("gl.svc.save.2"),
    mp: () => note("gl.svc.mp.1"),
    curse: () => rows(s.items) + note("gl.svc.curse.1"),
    love: () => `<p class="glpsub">${esc(t("gl.svc.trade.give"))}</p>` + rows(s.give) + note("gl.svc.love.1") + note("gl.svc.love.2"),
    trade: () => [["give", s.give], ["take", s.take], ["need", s.need]].filter(([, v]) => v && v.length).map(([k, v]) => `<p class="glpsub">${esc(t("gl.svc.trade." + k))}</p>` + rows(v)).join(""),
  }[s.kind];
  return `<p class="glptitle">${esc(glSvcTitle(s))}</p>${body ? body() : ""}`;
}
function glChestText(c, G) {
  const gold = (g) => (g[0] === g[1] ? `${g[0]} ${G}` : `${g[0]}–${g[1]} ${G}`);
  if (c.chance) return t("gl.chest.chance", { item: c.name, n: c.chance, gold: gold(c.gold) });
  return c.name || (c.gold ? gold(c.gold) : t("gl.chest.nothing"));
}

// the rainbow bridge's flash: the water's colour through the game's colours, a few frames each (the game's pace)
function glFlash(m, plane, f) {
  const mask = glMapMask(m, f.index), cv = document.createElement("canvas"), ctx = cv.getContext("2d"), fps = (GL.data && GL.data.fps) || 60;
  cv.width = mask.width; cv.height = mask.height; cv.className = "glmapcv";
  plane.querySelector(".glmapcv").after(cv);
  return new Promise((ok) => {
    const t0 = performance.now();
    let shown = -1;
    const step = (now) => {
      const i = Math.floor((now - t0) / 1000 * fps / f.frames);
      if (i >= f.colours.length || !cv.isConnected) { cv.remove(); return ok(); }
      if (i !== shown) {
        shown = i;
        ctx.globalCompositeOperation = "copy"; ctx.drawImage(mask, 0, 0);
        ctx.globalCompositeOperation = "source-in"; ctx.fillStyle = f.colours[i]; ctx.fillRect(0, 0, cv.width, cv.height);
      }
      requestAnimationFrame(step);
    };
    requestAnimationFrame(step);
  });
}

// What a map needs before it shows: the game's font, the sounds of its places, chests, doors, characters and events, its music; those the server
// makes the first time (several seconds each) are waited for a moment only: the map never stays black for them, they are heard as they come.
GL.sfx = {}; GL.prepped = new Set();
function glFetchSound(id) {
  const k = GL.key + "|" + id;
  if (!GL.sfx[k]) GL.sfx[k] = fetch(`/sound/${GL.key}/${id}`).then((r) => (r.ok ? r.arrayBuffer() : null)).then((b) => b && jbAudio().decodeAudioData(b)).catch(() => null);
  return GL.sfx[k];
}
async function glMusicBuffer(id) {
  if (typeof JB === "undefined") return;
  const key = GL.key, [platform, game] = key.split("/");
  if (!GL.tracks || GL.tracks.key !== key) GL.tracks = { key, lang: LANG, list: (await api("jukebox_tracks", { platform, game, lang: LANG })).tracks };
  const tr = GL.tracks.list.find((x) => x.id === id);
  if (tr) await jbBuffer(key, tr);
}
function glPrep(m) {
  const M = GL.data.maps, k = GL.key + "|" + m.id;
  if (GL.prepped.has(k)) return Promise.resolve();
  const ids = new Set([M.talk, ...(M.zones[m.id] || []).map((z) => z.sound), ...(m.chests || []).map((c) => c.sound), ...(m.doors || []).map((d) => d.sound),
                       ...(M.triggers || []).filter((x) => x.map === m.id).map((x) => x.sound)].filter(Boolean));
  const heard = Promise.all([...[...ids].map(glFetchSound), m.music && glMusicOn() ? glMusicBuffer(m.music).catch(() => {}) : null]);
  return Promise.all([glGameFontReady(), atMost(heard, 300)]).then(() => GL.prepped.add(k));
}
// the map shown once ready (the one asked last); the first time, the page's placeholder meanwhile
async function glShowMap(fresh, at, from) {
  const box = glStage(), M = GL.data.maps, m = glMapOf(GL.mapId) || M.groups[0].maps[0], ask = (GL.mapAsk = {});
  if (!box.querySelector(".glplane")) { box.innerHTML = skeleton.block(); box.onwheel = box.onpointerdown = null; }
  await busy(box, glPrep(m));
  if (GL.mapAsk !== ask || GL.kind !== "maps" || !box.isConnected) return;
  glMaps(fresh, at, from);
}

// what is under the pointer lit in its own shape, in gold (the game's towns are white): what its blocks show but their background (the colour most of their edges have), or all of them when there is none
function glShaped(b, map, { x, y, w = 1, h = 1 }) {
  b.onpointerleave = () => b.querySelectorAll(".glshape").forEach((e) => e.remove());
  b.onpointerenter = () => {
    const from = map(), cv = Object.assign(document.createElement("canvas"), { className: "glshape", width: 16 * w, height: 16 * h }), g = cv.getContext("2d");
    if (!from) return;
    b.onpointerleave();
    g.drawImage(from, -16 * (x + 1), -16 * (y + 1));
    const all = g.getImageData(0, 0, cv.width, cv.height), px = new Uint32Array(all.data.buffer), many = new Map();
    px.forEach((c, i) => { const a = i % cv.width, r = Math.floor(i / cv.width); if (!a || !r || a === cv.width - 1 || r === cv.height - 1) many.set(c, (many.get(c) || 0) + 1); });
    const [back] = [...many].sort((p, q) => q[1] - p[1])[0], on = px.map((c) => (c === back ? 0 : 0x7352D0FF)), lit = on.filter((c) => c).length;
    px.set(lit > px.length / 8 ? on : on.fill(0x4052D0FF)); g.putImageData(all, 0, 0);
    b.prepend(cv);
  };
}
function glMaps(fresh, at, from) {
  const box = glStage(), M = GL.data.maps, all = M.groups.flatMap((g) => g.maps), W = GL.walk;
  if (!glFile() && !glEnded()) { glMapsNone(box); return; }       // (no adventure, Libre not open yet)
  glGameState();
  if (!GL.mapId && !glFile() && !W.shown) GL.mapWhole = true;  // (Libre, at first: the world, whole in the sight)
  let m = glMapOf(GL.mapId) || (W.shown && glMapOf(W.map)) || all[0];                  // (by default: the hero's map)
  if (!glExplored(m)) m = (W.shown && glMapOf(W.map) && glExplored(glMapOf(W.map)) ? glMapOf(W.map) : all.find(glExplored));
  if (!m) { glMapsNone(box); return; }
  glGameState(m);
  const world = m.id === all[0].id, fog = glFog(m);
  GL.mapId = m.id;
  // the doors and chests opened by a click (as they were again on another map); the triggers in Libre only, those reached
  // once; one that follows another one is there before it too: Gwaelin brought back to the king,
  // rescued on the way. A file: its chests and shops as its randomizer made them.
  const file = glFile(), R = (file && file.adventure.randomized) || {}, randomChest = (c) => R.chests && R.chests[`${m.number},${c.x},${c.y}`];
  // (a journal: nothing opened by a click, its characters silent (their sprites animated: his request
  // of 13 h 44); only what can be revealed answers, its beep and its window)
  const hots = (M.zones[m.id] || []).filter(glNow), doors = file ? [] : m.doors || [];
  const chests = (m.chests || []).map((c) => (randomChest(c) ? { x: c.x, y: c.y, sound: c.sound, ...randomChest(c) } : c));
  const svcOf = (v) => (v && v.shop != null && R.shops && R.shops[v.shop] ? { ...v, items: R.shops[v.shop] } : v);
  const reached = glReached();
  const takenOf = new Set(((file ? (file.adventure.explored || {}).chests : GL.seen && GL.seen.chests) || []).filter((c) => c[0] === m.number).map((c) => c[1] + "," + c[2]));
  const taken = (c) => takenOf.has(c.x + "," + c.y);             // (a chest the game opened: its content known)
  const trigs = file ? [] : (M.triggers || []).filter((x) => x.map === m.id && !glDone(x.id) && reached.has(x.id));
  // arrived by a place of another map: the frame of the one that leads back there, nearest where one arrives (on it or
  // beside it), in another colour
  const dist = (h) => Math.max(h.x - at[0], 0, at[0] - h.x - h.w + 1) + Math.max(h.y - at[1], 0, at[1] - h.y - h.h + 1);
  const back = at && from ? hots.filter((h) => h.to[0] === from).sort((a, b) => dist(a) - dist(b))[0] : null;
  box.innerHTML = `<div class="glplane"></div><div class="glmlabels">${hots.map((h, i) => {
      const name = (world ? glPlaceName : glMapName)(glMapOf(h.to[0]));
      return `<button type="button" class="glhot${h.ring ? " ring" : ""}${h === back ? " here" : ""}" data-i="${i}" title="${esc(name)}" aria-label="${esc(name)}">${world ? `<span class="win w-nes glmtag">${esc(name)}</span>` : ""}</button>`;
    }).join("")}${chests.map((c, i) => `<button type="button" class="glchest" data-i="${i}" aria-label="${esc(t("gl.block.chest"))}"><span class="glrv" aria-hidden="true"></span></button>`).join("")}${doors.map((c, i) => `<button type="button" class="glchest gldoor" data-i="${i}" aria-label="${esc(t("gl.block.door"))}"></button>`).join("")}${trigs.map((x, i) => `<button type="button" class="gltrig" data-i="${i}" title="${esc(t("gl.trig." + x.id))}" aria-label="${esc(t("gl.trig." + x.id))}"></button>`).join("")}<div class="win w-nes glpop" hidden></div></div><div class="glblack" hidden></div>
    ${glMapBar(!!fog, glWalkButton() + glRevealButton() + `<button type="button" class="btn small ghost glreset"${glChanged(m) ? "" : " hidden"}>${esc(t("gl.map.reset"))}</button>`)}${glMapKey(!file ? [] : fog ? ["veil"] : chests.length ? ["left", "taken"] : [])}`;
  glMapsSide(m);
  const plane = box.querySelector(".glplane"), reset = box.querySelector(".glreset");
  const zv = box.querySelector(".glzv"), spots = [...box.querySelectorAll(".glhot")], labels = box.querySelector(".glmlabels");
  const chestEls = [...box.querySelectorAll(".glchest:not(.gldoor)")], doorEls = [...box.querySelectorAll(".gldoor")], trigEls = [...box.querySelectorAll(".gltrig")], pop = box.querySelector(".glpop");
  if (!GL.opened || GL.opened.map !== m.id) GL.opened = { map: m.id, cells: new Set() };     // (another map: all closed again)
  let opened = new Set(glOpened(m));
  const isOpen = (x, y) => opened.has(x + "," + y);
  const cover = m.cover ? atob(m.cover) : null, under = (x, y) => !!cover && x >= 0 && y >= 0 && x < m.w && y < m.h && cover.charCodeAt(y * m.w + x) === 1;
  const spot = at || (GL.mapLook && [GL.mapLook.x, GL.mapLook.y]);                            // (where one arrives; a shop asked from its tab)
  if (fresh || GL.insideOf !== m.id) GL.mapInside = !!(spot && under(spot[0], spot[1]));      // (under a roof: inside)
  GL.insideOf = m.id;
  const npcs = glNpcs({ ...m, npcs: (m.npcs || []).filter(glNow) }, plane);
  // (the same map drawn again: walking or not, a trigger... its characters where they were)
  const before = GL.mapNpcs && GL.mapNpcs.map === m.id && GL.mapNpcs.key === GL.stateKey ? GL.mapNpcs.npcs : [];
  for (const n of npcs) {
    const o = before.find((v) => v.slot === n.slot && v.model === n.model);
    if (o) Object.assign(n, { x: o.x, y: o.y, mx: o.mx, my: o.my, d: o.d, moving: o.moving });
  }
  GL.mapNpcs = { map: m.id, key: GL.stateKey, npcs };
  glMusic(m.music);
  // the map as seen from where one is: outside the roofs, or inside them (a click on a roof: in; outside them: out); what
  // is on the other side hidden, as the game does
  let me = null;
  let cv = null;
  let lens = null;
  const paint = () => {
    const next = glMapCanvas(m, !!GL.mapInside);
    if (cv !== next) { if (cv) cv.replaceWith(next); else plane.prepend(next); cv = next; }
    if (lens) {                                               // (under the magnifier: the same map, its clouds gone)
      const c = glMapCanvas(m, !!GL.mapInside, true);
      lens.width = c.width; lens.height = c.height; lens.getContext("2d").drawImage(c, 0, 0); cv.after(lens);
    }
    box.style.backgroundImage = cv.dataset.beyond ? `url(${cv.dataset.beyond})` : "";
    const seen = (x, y) => !cover || under(x, y) === GL.mapInside;
    const lit = (h) => !fog || h.ring || [...Array(h.w * h.h).keys()].some((k) => fog.seen(h.x + k % h.w, h.y + Math.floor(k / h.w)));
    spots.forEach((s, i) => (s.hidden = (!hots[i].ring && !seen(hots[i].x, hots[i].y)) || !glExplored(glMapOf(hots[i].to[0])) || !lit(hots[i])));
    [[chestEls, chests], [doorEls, doors], [trigEls, trigs]].forEach(([els, list]) => els.forEach((s, i) => (s.hidden = !seen(list[i].x, list[i].y) ||
      (list !== trigs && isOpen(list[i].x, list[i].y) && !(list === chests && file && taken(list[i]))))));     // (a journal: the chests the game opened too, always)
    npcs.forEach((n) => (n.el.hidden = !seen(n.x, n.y)));
  };
  paint();
  if (fog) glLens(box, (x, y) => {
    if (x == null) { if (lens) { lens.remove(); lens = null; } return; }
    if (!lens) { lens = document.createElement("canvas"); lens.className = "glmapcv gllenscv"; paint(); }
    const v = GL.mapView;
    lens.style.clipPath = `circle(${GL_LENS / v.z}px at ${(x - v.x) / v.z + 16}px ${(y - v.y) / v.z + 16}px)`;
  });
  const size = () => [box.clientWidth, box.clientHeight];
  // the view: a point of the map at x + z * its place; the zoom from the whole map in sight (or 25 %) to 400 %
  const mw = m.w * 16, mh = m.h * 16;
  const fitZ = () => { const [vw, vh] = size(); return Math.min((vw - 40) / mw, (vh - 40) / mh); };
  const one = () => glMapOne(size()), zMin = () => Math.min(one() / 4, fitZ()), kept = (z) => Math.max(zMin(), Math.min(one() * 4, z));
  const show = () => {
    const v = GL.mapView, [vw, vh] = size(), cx = vw / 2, cy = vh / 2;
    // (no further than the game goes: its sight follows the hero, so its middle stays on a block of
    // the map; beyond the edges what the game shows there)
    v.x = Math.min(cx - 8 * v.z, Math.max(cx - v.z * (mw - 8), v.x)); v.y = Math.min(cy - 8 * v.z, Math.max(cy - v.z * (mh - 8), v.y));
    const d = devicePixelRatio || 1, x = Math.round(v.x * d) / d, y = Math.round(v.y * d) / d;       // (on the screen's own pixels)
    plane.style.transform = `translate(${x}px, ${y}px) scale(${v.z})`;
    box.style.backgroundPosition = `${x}px ${y}px`; box.style.backgroundSize = `${16 * v.z}px`;
    zv.textContent = Math.round(v.z / one() * 100) + " %";
    labels.style.setProperty("--tagfs", Math.max(10, Math.min(16, 8 + 8 * v.z)) + "px");      // (the names smaller when the map is far)
    spots.forEach((s, i) => {
      const h = hots[i];
      if (h.ring) {                       // (the edges: all the outside of the map; its hole the map)
        const [vw, vh] = size();
        s.style.transform = "none"; s.style.width = vw + "px"; s.style.height = vh + "px";
        s.style.setProperty("--x0", v.x + "px"); s.style.setProperty("--y0", v.y + "px");
        s.style.setProperty("--x1", v.x + v.z * m.w * 16 + "px"); s.style.setProperty("--y1", v.y + v.z * m.h * 16 + "px");
        return;
      }
      s.style.transform = `translate(${v.x + v.z * h.x * 16}px, ${v.y + v.z * h.y * 16}px)`;
      s.style.width = 16 * h.w * v.z + "px"; s.style.height = 16 * h.h * v.z + "px"; s.style.setProperty("--b", 16 * v.z + "px");
    });
    [[chestEls, chests], [doorEls, doors], [trigEls, trigs]].forEach(([els, list]) => els.forEach((s, i) => {
      s.style.transform = `translate(${v.x + v.z * list[i].x * 16}px, ${v.y + v.z * list[i].y * 16}px)`;
      s.style.width = s.style.height = 16 * v.z + "px";
    }));
    place();
    moved();
  };
  // the card or the chest's content: over what it tells of (below it near the top), in the sight
  let open = null;
  const place = () => {
    if (!open) return;
    const v = GL.mapView, [vw] = size(), [ax, ay] = open.at();
    const w = pop.offsetWidth, h = pop.offsetHeight, sx = v.x + v.z * ax, top = v.y + v.z * ay;
    const below = top - h - 8 < 64, y = below ? top + 16 * v.z + 8 : top - h - 8;
    pop.style.transform = `translate(${Math.round(Math.max(8, Math.min(vw - w - 8, sx - w / 2)))}px, ${Math.round(y)}px)`;
  };
  const close = () => { if (!open) return; if (open.npc) open.npc.held = false; open = null; pop.hidden = true; };
  const show_ = (html, o) => { open = o; pop.innerHTML = html; pop.hidden = false; place(); };
  const tell = (o, html) => { if (glRevealOn()) show_(html, o); };
  npcs.forEach((n) => {
    if (!n.service) {                                         // (the others: the beep of their message; a journal: nothing)
      if (file) n.el.classList.add("inert"); else { glTalks(n.el, M.talk); n.el.onclick = (ev) => { close(); if (!ev.detail) glSound(M.talk); }; }
      return;
    }
    glTalks(n.el, M.talk);                                    // (what it offers: revealed, else its beep only)
    n.el.onclick = (ev) => {
      if (!ev.detail) glSound(M.talk);                        // (by the keyboard)
      if (open && open.npc === n) return close();
      close();
      if (!glRevealOn()) return;
      n.held = true;
      tell({ npc: n, at: () => [n.x * 16 + n.mx + 8, n.y * 16 + n.my] }, glSvcCard(svcOf(n.service), M.gold));
    };
  });
  chestEls.forEach((s, i) => (s.onclick = () => {
    const c = chests[i];
    if (open && open.chest === c) return close();
    close();
    if (file) glSound(M.talk);                                // (a journal: its beep, nothing opened; Libre: opened, its sound)
    else if (c.sound) { glSound(c.sound); open_(c); }
    tell({ chest: c, at: () => [c.x * 16 + 8, c.y * 16] }, `<p>${esc(glChestText(c, M.gold))}</p>`);
  }));
  // on each chest of a journal, whether the game opened it; with Reveal, those that would tell: "?"; without it, nothing in a journal answers but what changes the map
  const marks = () => {
    const on = glRevealOn();
    box.classList.toggle("gljournal", !!file); box.classList.toggle("glrevealing", on);
    chestEls.forEach((el) => el.classList.toggle("inert", !!file && !on));
    npcs.forEach((n) => n.service && n.el.classList.toggle("inert", !!file && !on));
    chestEls.forEach((el, i) => {
      const st = taken(chests[i]) ? "taken" : on ? "unknown" : "left";
      el.title = file ? t("gl.rv." + st) : "";
      if (el.dataset.rv === st) return;
      el.dataset.rv = st;
      el.firstChild.innerHTML = GL_RV[st];
    });
    paint();
  };
  // a door: its sound, opened (a floor); a chest with something in it: its sound, what it holds, taken (a floor)
  const open_ = (x) => { GL.opened.cells.add(x.x + "," + x.y); opened = new Set(glOpened(m)); paint(); cells = glCells(m); reset.hidden = !glChanged(m); };      // (the characters walk there then)
  doorEls.forEach((s, i) => (s.onclick = () => { close(); glSound(doors[i].sound); open_(doors[i]); }));
  // a trigger: its sound (a jingle: the music paused meanwhile), its effect (the bridge: the water flashing meanwhile),
  // then the map as it leaves it; a button of the bar brings every map back as at the start
  trigEls.forEach((s, i) => (s.onclick = async () => {
    const x = trigs[i];
    close(); s.disabled = true; s.classList.add("on");
    const flash = x.flash ? glFlash(m, plane, x.flash) : Promise.resolve();
    await Promise.all([glJingle(x.sound), flash]);
    for (let y = x; y; y = y.after && (M.triggers || []).find((z) => z.id === y.after)) glStory(y.id, true);
    if (GL.mapId === m.id && plane.isConnected) glMaps(false);
  }));
  reset.onclick = () => { if (!file) glStory(null, false); GL.opened = { map: m.id, cells: new Set() }; glMaps(false); };
  box.onkeydown = (ev) => { if (ev.key === "Escape" && open) { close(); ev.stopPropagation(); ev.preventDefault(); } };
  // the game's frames (60.1 a second): the characters' steps, the moving ones' walk (hidden, the page waits)
  const fps = GL.data.fps || 60, run = (GL.mapRun = {}), sim = { f: 0, t0: performance.now(), group: 0 };
  let cells = glCells(m);
  const frame = (f) => {
    for (const n of npcs) {
      if (!n.mobile || n.slot >> 1 !== sim.group) continue;
      if (f % 16 === 1) {                                       // (its turn: a way at random; the block there free?)
        if (n.held) { n.moving = false; continue; }
        n.d = Math.floor(Math.random() * 4);
        const [dx, dy] = GL_MOVES[n.d], x = n.x + dx, y = n.y + dy;
        n.moving = x >= 0 && y >= 0 && x < m.w && y < m.h && cells.charCodeAt(y * m.w + x) < GL_NPC_WALL &&
          under(x, y) === under(n.x, n.y) && !npcs.some((o) => o.x === x && o.y === y) && !(me && me.on(x, y));
      }
      if (!n.moving) continue;                                  // (a pixel a frame; its block as the game counts it)
      if (n.d === 0) { n.my = (n.my + 15) & 15; if (n.my === 15) n.y--; }
      else if (n.d === 2) { n.my = (n.my + 1) & 15; if (!n.my) n.y++; }
      else if (n.d === 1) { n.mx = (n.mx + 1) & 15; if (!n.mx) n.x++; }
      else { n.mx = (n.mx + 15) & 15; if (n.mx === 15) n.x--; }
    }
    if (f % 16 === 0) sim.group = (sim.group + 1) % 5;
    if (me) me.frame();
  };
  const tick = (now) => {
    if (GL.mapRun !== run) return;
    if (!plane.isConnected) { GL.mapRun = null; glMusic(null); return; }   // (the maps left: their music stops)
    let to = Math.floor((now - sim.t0) / 1000 * fps);
    if (to - sim.f > 240) { sim.t0 += (to - sim.f - 1) * 1000 / fps; to = sim.f + 1; }
    while (sim.f < to) frame(++sim.f);
    for (const n of npcs) {
      const fi = glNpcFrame(n, sim.f), pos = `translate(${n.x * 16 + n.mx}px, ${n.y * 16 + n.my}px)`, key = fi + ":" + dimmed;
      if (key !== n.shown) { n.shown = key; glDrawDim(n.cv, n.model, fi, dimmed); }
      if (pos !== n.pos) { n.pos = pos; n.el.style.transform = pos; if (open && open.npc === n) place(); }
    }
    if (me) me.draw(sim.f);
    requestAnimationFrame(tick);
  };
  let anim = 0, aim = 0;                                    // (aim: the zoom it goes to)
  const go = (to, smooth) => {                              // (the zoom by its ratio and the middle together, in .45 s)
    cancelAnimationFrame(anim); aim = to.z; GL.mapWhole = false;
    if (!smooth || noMotion()) { GL.mapView = to; show(); return; }
    const [vw, vh] = size(), from = GL.mapView, t0 = performance.now();
    const mid = (v) => [(vw / 2 - v.x) / v.z, (vh / 2 - v.y) / v.z], a = mid(from), b = mid(to);
    const step = (now) => {
      const k = Math.min(1, (now - t0) / 450), e = 1 - Math.pow(1 - k, 3);
      const z = from.z * Math.pow(to.z / from.z, e), cx = a[0] + (b[0] - a[0]) * e, cy = a[1] + (b[1] - a[1]) * e;
      GL.mapView = { z, x: vw / 2 - z * cx, y: vh / 2 - z * cy };
      show();
      if (k < 1) anim = requestAnimationFrame(step); else { GL.mapView = to; show(); }
    };
    anim = requestAnimationFrame(step);
  };
  // a place of the map (in pixels of the game) in the middle of the sight; by default the hero,
  // on his map; the world map: Tantegel; else the map's middle
  const homeAt = () => {
    if (me) return [me.x * 16 + 8, me.y * 16 + 8];
    const castle = world && hots.find((h) => (glMapOf(h.to[0]) || {}).number === GL_TANTEGEL);
    return castle ? [(castle.x + castle.w / 2) * 16, (castle.y + castle.h / 2) * 16] : [mw / 2, mh / 2];
  };
  const home = (smooth, px, py) => { if (px == null) [px, py] = homeAt(); const [vw, vh] = size(), z = kept(glMapNear([vw, vh])); go({ z, x: vw / 2 - z * px, y: vh / 2 - z * py }, smooth); };
  const zoomed = (z, px, py) => { const v = GL.mapView; return { z, x: px - (px - v.x) * z / v.z, y: py - (py - v.y) * z / v.z }; };
  let still = 0, began = 0;                                 // (the zoom left alone: pixel perfect, glSettled)
  const zoomAt = (k, px, py) => {                           // (k times closer, toward a point: a wheel's notch smoothly, a pinch under the fingers)
    const from = aim || GL.mapView.z, near = (z) => { GL.mapZoom = z / one(); return z; };
    if (!still) began = from;
    clearTimeout(still); still = 0;
    if (glNotch(k)) { go(zoomed(near(kept(glWheeled(from, k))), px, py), true); return; }
    cancelAnimationFrame(anim);
    GL.mapView = zoomed(aim = near(kept(from * k)), px, py); show();
    still = setTimeout(() => { still = 0; if (plane.isConnected) go(zoomed(near(kept(glSettled(aim, began))), px, py), true); }, 180);
  };
  GL.mapPlace = (v) => { aim = 0; GL.mapView = { z: +v.z || 1, x: +v.x || 0, y: +v.y || 0 }; show(); };
  const zoomTo = (z) => { const [vw, vh] = size(); clearTimeout(still); still = 0; GL.mapZoom = kept(z) / one(); go(zoomed(kept(z), vw / 2, vh / 2), true); };      // (from the middle of the sight)
  box.querySelectorAll("[data-z]").forEach((b) => (b.onclick = () => zoomTo(glZoomStep(aim || GL.mapView.z, +b.dataset.z))));
  zv.onclick = () => zoomTo(one());
  box.querySelector(".mphome").onclick = () => { GL.mapZoom = 1; home(true); };
  box.querySelector(".mpwhole").onclick = () => { const [vw, vh] = size(), z = fitZ(); GL.mapZoom = z / one(); go({ z, x: (vw - z * mw) / 2, y: (vh - z * mh) / 2 }, true); };
  // a change of maps as the game fades: every 4 frames the map, its characters and what is beyond
  // it darker by a step ($10 off each colour), to black; the next one back the same way; the frames, names and cards
  // hidden meanwhile
  let fading = false, dimmed = 0, dimCv = null;
  const reduced = () => noMotion();
  const black = box.querySelector(".glblack");
  const dim = (step) => {
    dimmed = step >= 4 ? 0 : step;
    black.hidden = step < 4;
    box.classList.toggle("fading", step > 0);
    if (dimCv) { dimCv.remove(); dimCv = null; }
    if (fog) {                                                // (the overworld with its clouds: darker as a whole)
      cv.style.filter = step && step < 4 ? `brightness(${(4 - step) / 4})` : "";
      if (!step) paint();
      return;
    }
    if (!step) { paint(); return; }
    if (step >= 4) return;
    const v = GL.mapView, [vw, vh] = size(), imgs = glDimBlocks(m.set, step), cells = glCells(m, GL.mapInside), dark = m.set === "dungeon" || GL.mapInside;
    const x0 = Math.max(-1, Math.floor(-v.x / v.z / 16)), y0 = Math.max(-1, Math.floor(-v.y / v.z / 16));
    const x1 = Math.min(m.w, Math.ceil((vw - v.x) / v.z / 16)), y1 = Math.min(m.h, Math.ceil((vh - v.y) / v.z / 16));
    dimCv = document.createElement("canvas"); dimCv.className = "glmapcv gldim";
    dimCv.width = (x1 - x0 + 1) * 16; dimCv.height = (y1 - y0 + 1) * 16;
    dimCv.style.left = x0 * 16 + "px"; dimCv.style.top = y0 * 16 + "px";
    const ctx = dimCv.getContext("2d");
    for (let y = y0; y <= y1; y++) for (let x = x0; x <= x1; x++) {
      let b = x >= 0 && y >= 0 && x < m.w && y < m.h ? cells.charCodeAt(y * m.w + x) : dark ? -1 : m.border;
      if (m.ring && (x < 0 || y < 0 || x >= m.w || y >= m.h) && !(x < 0 && y < 0) && !(x >= m.w && y < 0) && !(x < 0 && y >= m.h) && !(x >= m.w && y >= m.h))
        b = y < 0 ? m.ring.top[x] : y >= m.h ? m.ring.bottom[x] : x < 0 ? m.ring.left[y] : m.ring.right[y];
      if (b >= 0) ctx.putImageData(imgs[b], (x - x0) * 16, (y - y0) * 16);
    }
    cv.after(dimCv);
    if (!dark) {                                                  // (beyond: its block darker too)
      const tile = document.createElement("canvas");
      tile.width = tile.height = 16; tile.getContext("2d").putImageData(imgs[m.border], 0, 0);
      box.style.backgroundImage = `url(${tile.toDataURL()})`;
    }
  };
  const fade = async (steps) => {
    if (reduced()) return;
    fading = true; close();
    for (const s of steps) { await glWait(M.fade.frames); if (!plane.isConnected) return; dim(s / 16); }
    fading = false;
  };
  // under a roof (the four towns that have some): a click on a roof goes in, a click elsewhere out
  const roofAt = (ev) => {
    if (!cover) return null;
    const r = box.getBoundingClientRect(), v = GL.mapView;
    const x = Math.floor((ev.clientX - r.left - v.x) / v.z / 16), y = Math.floor((ev.clientY - r.top - v.y) / v.z / 16);
    return under(x, y) !== GL.mapInside ? [x, y] : null;
  };
  const goIn = (ev) => { if (fading || !roofAt(ev)) return false; GL.mapInside = !GL.mapInside; paint(); return true; };
  // a place that leads elsewhere: the files of the map it leads to, then its sound (the game's, as the jukebox plays it, at its volume), that map,
  // the place where it leads in the middle of the sight
  // (the hero there, facing as the game makes him face; hub/gallery.py zones)
  const leave = async ({ to, sound, d }) => {
    if (fading) return;
    fading = true;
    await busy(box, glPrep(glMapOf(to[0])));
    fading = false;
    if (GL.mapId !== m.id || !plane.isConnected) return;
    if (sound) glSound(sound);
    GL.mapLook = null;
    await fade(M.fade.out);
    if (GL.mapId !== m.id || !plane.isConnected) return;
    // (a journal's hero stays where its save has him; Libre's goes there)
    if (!file && to[1] != null) Object.assign(W, { shown: true, held: null, map: to[0], x: to[1], y: to[2], d: d ?? 2 });
    GL.mapId = to[0]; GL.mapView = null; GL.fadeIn = !reduced();
    glMaps(true, to[1] != null ? [to[1], to[2]] : null, m.id);
  };
  GL.mapGo = leave;                                         // (the list of the places at its left too)
  spots.forEach((s, i) => (s.onclick = () => leave(hots[i])));
  [[spots, hots], [chestEls, chests], [doorEls, doors]].forEach(([els, of]) => els.forEach((b, i) => of[i].ring || glShaped(b, () => plane.querySelector(".glmapcv"), of[i])));
  box.onwheel = (ev) => {
    if (ev.target.closest(".mpbar, .mpkey")) return;
    const r = box.getBoundingClientRect();
    wheelView(ev, (k) => zoomAt(k, ev.clientX - r.left, ev.clientY - r.top), (dx, dy) => { cancelAnimationFrame(anim); GL.mapView.x += dx; GL.mapView.y += dy; show(); });
  };
  let drag = null;
  const own = ".mpbar, .mpkey, .glhot:not(.ring), .glchest, .gltrig, .glnpc, .glpop";
  box.onmousedown = (ev) => { if (ev.button === 1) { ev.preventDefault(); if (me) { GL.mapZoom = 1; home(true); } else zoomTo(one()); } };      // (the wheel pressed: back to the hero, at 100 %)
  box.onpointerdown = (ev) => { if (ev.button !== 0 || ev.target.closest(own)) return; cancelAnimationFrame(anim); drag = { x: ev.clientX, y: ev.clientY, far: 0, on: ev.target }; box.setPointerCapture(ev.pointerId); box.classList.add("moving"); };
  box.onpointermove = (ev) => { if (!drag) return; GL.mapView.x += ev.clientX - drag.x; GL.mapView.y += ev.clientY - drag.y; drag.far += Math.abs(ev.clientX - drag.x) + Math.abs(ev.clientY - drag.y); drag.x = ev.clientX; drag.y = ev.clientY; show(); };
  box.onpointerup = box.onpointercancel = (ev) => {
    if (drag && drag.far < 4 && ev.type === "pointerup") { const ring = drag.on.closest && drag.on.closest(".glhot.ring"); close(); if (ring) ring.click(); else goIn(ev); }
    drag = null; box.classList.remove("moving");
  };
  box.onpointerover = box.onmousemove = (ev) => { if (!drag && cover) box.classList.toggle("roof", !ev.target.closest(own) && !!roofAt(ev)); };
  box.ondblclick = (ev) => { if (!ev.target.closest(own)) home(true); };
  // --- a character walked on the maps: the arrows (or the gamepad) move it a block in 16 frames
  // as the game moves the hero, where the hero can walk (the blocks below BLK_LRG_TILE, $0E; no one there); a door in
  // front of it opens, a place that leads elsewhere or the edge takes it there, a roof: under it, inside; Space or
  // Enter: talk to the one in front of it, open a chest under or in front of it, a trigger there; the sight follows it ---
  me = W.on || (W.shown && W.map === m.id) ? glWalker(m, { at: W.on ? at : null, cells: () => cells, npcs, plane, size, show, fading: () => fading, dimmed: () => dimmed, inside: (x, y) => {
    if (!cover || under(x, y) === GL.mapInside) return;
    GL.mapInside = !GL.mapInside; paint();
  }, door: (x, y) => { const i = doors.findIndex((o) => o.x === x && o.y === y && !isOpen(x, y)); if (i < 0) return false; doorEls[i].click(); return true; },
  step: (x, y) => {                                           // (a chest walked onto is taken, its content not told)
    const c = chests.find((o) => o.x === x && o.y === y && !isOpen(x, y));
    if (!c || !c.sound) return;
    close(); glSound(c.sound); open_(c);
  },
  leave: (x, y) => {
    const i = hots.findIndex((h) => (h.ring ? x < 0 || y < 0 || x >= m.w || y >= m.h : x >= h.x && y >= h.y && x < h.x + h.w && y < h.y + h.h));
    if (i < 0 || spots[i].hidden) return false;
    spots[i].click(); return true;
  }, act: (x, y, fx, fy) => {
    const n = npcs.find((o) => o.x === fx && o.y === fy && !o.el.hidden);
    if (n) { n.el.click(); return; }
    for (const [els, list] of [[chestEls, chests], [trigEls, trigs]]) {
      const i = list.findIndex((c) => (c.x === x && c.y === y) || (c.x === fx && c.y === fy));
      if (i >= 0 && !els[i].hidden && !els[i].disabled) { els[i].click(); return; }
    }
  } }) : null;
  // (Libre: walking; over the button, the hero's four looks)
  const walkBtn = box.querySelector(".glwalkbtn");
  if (walkBtn) {
    walkBtn.onclick = () => { W.on = !W.on; W.held = null; glMaps(false); };
    walkBtn.onpointerenter = () => glSkinHover(walkBtn);
  }
  const rv = box.querySelector(".glrevealbtn");
  rv.onclick = () => { store("hub.gallery.reveal", glRevealOn() ? "0" : "1"); rv.setAttribute("aria-pressed", glRevealOn()); marks(); };
  marks();
  if (me && W.on) me.follow();
  else if (GL.mapWhole && world) { const [vw, vh] = size(), z = fitZ(); go({ z, x: (vw - z * mw) / 2, y: (vh - z * mh) / 2 }); }
  else if (spot) home(false, spot[0] * 16 + 8, spot[1] * 16 + 8);
  else if (fresh || !GL.mapView) home(false);
  else show();
  tick(performance.now());                                     // (its characters drawn at once)
  if (GL.fadeIn) { GL.fadeIn = false; dim(4); fade(M.fade.in); }
}

// a map explored by any save (the game finished: all of them)
const glMapSeen = (m) => !!m && (!GL.seen || glGiven("maps") || GL.seen.maps.includes(m.number));

// --- the hero on the maps (glMaps puts him on the map shown; 11-30: once the game is finished, walked,
// from before the king; until then, where the latest save has him, not walked): where he was on this map, else where he
// arrives, else the map's entrance, else the free place nearest the map's middle. Kept while the hub is open. ---
const GL_WALK_ICON = "M13 5.5a1.5 1.5 0 1 0 0-.01M10 21l2.5-6.5L15 17v4M8 12.5l2.5-3.5 4 1 2 3M12.5 14.5 11 10";
const GL_WALK_WALL = 0x0E;                                  // BLK_LRG_TILE: the hero walks on the blocks below it
GL.walk = { on: false, model: "hero", map: null, x: 0, y: 0, d: 2, held: null, once: false, act: null, shown: false };   // (shown: on his map)
function glOpenSpot(m, free) {
  const cx = Math.floor(m.w / 2), cy = Math.floor(m.h / 2);
  for (let r = 0; r < Math.max(m.w, m.h); r++)
    for (let y = cy - r; y <= cy + r; y++) for (let x = cx - r; x <= cx + r; x++) if (free(x, y)) return [x, y];
  return [cx, cy];
}
function glWalker(m, c) {
  const W = GL.walk;
  const model = GL.data.models.find((x) => x.id === W.model) || GL.data.models.find((x) => x.id === "hero");
  const free = (x, y) => x >= 0 && y >= 0 && x < m.w && y < m.h && c.cells().charCodeAt(y * m.w + x) < GL_WALK_WALL &&
    !c.npcs.some((n) => n.x === x && n.y === y && !n.el.hidden);
  // (where one arrives; else where it was on this map; else the map's entrance: hub/gallery.py entry)
  const [x, y] = c.at || (W.map === m.id ? [W.x, W.y] : m.entry || glOpenSpot(m, free));
  const el = document.createElement("div"), cv = document.createElement("canvas");
  el.className = "glnpc glme"; el.append(cv); c.plane.append(el);
  const me = { model, x, y, mx: 0, my: 0, d: W.d, moving: false, shown: "", pos: "", el, cv };
  const save = () => Object.assign(W, { map: m.id, x: me.x, y: me.y, d: me.d });
  save();
  c.inside(me.x, me.y);
  me.on = (tx, ty) => (me.x === tx && me.y === ty) || (me.moving && me.tx === tx && me.ty === ty);
  me.frame = () => {                                        // (a frame of the game: a pixel a frame, a block in 16)
    if (!me.moving) {
      if (W.held == null || c.fading()) return;
      me.d = W.held;
      if (W.once) W.held = null;
      const [dx, dy] = GL_MOVES[me.d], tx = me.x + dx, ty = me.y + dy;
      save();
      if (tx < 0 || ty < 0 || tx >= m.w || ty >= m.h) { c.leave(tx, ty); return; }
      if (c.door(tx, ty) || !free(tx, ty)) return;
      Object.assign(me, { moving: true, tx, ty, step: 0 });
    }
    me.step++;
    const [dx, dy] = GL_MOVES[me.d];
    me.mx = dx * me.step; me.my = dy * me.step;
    if (me.step === 16) {
      Object.assign(me, { moving: false, x: me.tx, y: me.ty, mx: 0, my: 0 });
      save(); c.inside(me.x, me.y); if (c.step) c.step(me.x, me.y); c.leave(me.x, me.y);
    }
  };
  me.follow = () => {                                       // (the sight: it in the middle)
    const v = GL.mapView || { z: glMapNear(c.size()) }, [vw, vh] = c.size();
    GL.mapView = { z: v.z, x: vw / 2 - v.z * (me.x * 16 + me.mx + 8), y: vh / 2 - v.z * (me.y * 16 + me.my + 8) };
    c.show();
  };
  me.draw = (f) => {
    const fi = glNpcFrame(me, f), key = fi + ":" + c.dimmed(), pos = `translate(${me.x * 16 + me.mx}px, ${me.y * 16 + me.my}px)`;
    if (key !== me.shown) { me.shown = key; glDrawDim(cv, model, fi, c.dimmed()); }
    if (pos !== me.pos) { me.pos = pos; el.style.transform = pos; if (W.on) me.follow(); }
  };
  W.act = () => { const [dx, dy] = GL_MOVES[me.d]; c.act(me.x, me.y, me.x + dx, me.y + dy); };
  return me;
}
// its keys: the arrows or W A S D (Z Q S D on a French keyboard: the same keys), Space or Enter; the gamepad's
// directions and A (a block a press)
const glWalking = () => GL.walk.on && GL.kind === "maps" && APP.views[APP.current] === APP.views.gallery &&
  !document.querySelector(".modal") && !["INPUT", "TEXTAREA", "SELECT"].includes(document.activeElement.tagName);
const GL_WALK_KEYS = { ArrowUp: 0, KeyW: 0, ArrowRight: 1, KeyD: 1, ArrowDown: 2, KeyS: 2, ArrowLeft: 3, KeyA: 3 };
window.addEventListener("keydown", (ev) => {
  if (!glWalking()) return;
  if (ev.code in GL_WALK_KEYS) { GL.walk.held = GL_WALK_KEYS[ev.code]; GL.walk.once = false; }
  else if (ev.key === " " || ev.key === "Enter") { if (!ev.repeat && GL.walk.act) GL.walk.act(); }
  else return;
  ev.preventDefault(); ev.stopPropagation();
}, true);
window.addEventListener("keyup", (ev) => { if (ev.code in GL_WALK_KEYS && GL.walk.held === GL_WALK_KEYS[ev.code]) GL.walk.held = null; }, true);
const glPadWalk = (d) => { if (!glWalking()) return false; GL.walk.held = d; GL.walk.once = true; return true; };
