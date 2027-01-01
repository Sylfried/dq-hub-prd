// The first page (#/library): the launcher, from which every game of the catalogue is chosen, and the player's played. The page where games are added (#/welcome), the first one of a new hub. The search over both (Ctrl + K).
"use strict";

const playIcon = lineIcon('<path d="M7 4.5v15l12-7.5z" fill="currentColor" stroke="none"/>', 16);
const pageTitle = (text, more = "") => `<div class="htop"><h1 class="t page-title" tabindex="-1">${esc(text)}</h1>${more}</div>`;
const playerGames = () => SIDE.lib.platforms.flatMap((p) => p.games.filter((g) => g.port && !twinOff(g.key)).map((g) => ({ ...g, plat: p }))).sort((a, b) => SIDE_MAIN.indexOf(a.series) - SIDE_MAIN.indexOf(b.series));
const platformName = (g) => (g.key in TWIN ? "NES · Famicom" : shortPlatform(g.plat)) + (g.edition ? " · " + g.edition : "");
// a game started from its card, in its language, from its title screen
async function playFrom(key) {
  const info = await gameInfo(key);
  await playGame(key, gameLanguage(key, info.languages.map((l) => l.code)));
}

// --- the launcher: a game chosen among those of a list (the player's, his favourites, a family, every one), in a wheel, a grid or a list, its picture behind, from where it is played and its parts opened ---
const HOME = { list: [], at: null, asked: 0, kept: {} };      // (kept: how each game played here stands, read before the page shows: nothing comes late)
const HOME_VIEWS = { wheel: '<path d="M8 5h8v14H8zM5 7.500v9M2.500 9.500v5M19 7.500v9M21.500 9.500v5"/>', grid: '<path d="M4 4h7v7H4zM13 4h7v7h-7zM4 13h7v7H4zM13 13h7v7h-7z"/>', list: '<path d="M4 6h9M4 10.500h9M4 15h9M4 19.500h9M16 6h4.500v13.500H16z"/>' };
const HOME_PICS = ["cover", "logo", "screen"];
const HOME_PARTS = ["journal", "achievements", "maps", "allies", "skills", "items", "monsters", "jukebox"];      // (the shortcuts of a game played here)
const HOME_FILTERS = { mine: (g) => g.port, fav: (g) => homeFavs().includes(g.key), main: (g) => SIDE_MAIN.includes(g.series), spin: (g) => !SIDE_MAIN.includes(g.series), all: () => true };
const homeFavs = () => APP.settings.favorites || [];
const homeView = () => (HOME_VIEWS[store("hub.home.view")] ? store("hub.home.view") : "wheel"), homePic = () => (HOME_PICS.includes(store("hub.home.pic")) ? store("hub.home.pic") : "cover"), homeIs = (key) => store("hub.home." + key) !== "0";
const homeFilter = () => (HOME_FILTERS[store("hub.home.filter")] ? store("hub.home.filter") : "mine");
const homeArt = (g, kind) => pic(LIB.info[g.key] || g, kind, "", (APP.settings.game_languages || {})[oneGame(g.key)]) || (kind === "logo" && TI_KEYS.includes(g.key) && g.status === "playable" ? `/gallery/${g.key}/title.logo.png` : "");      // (a phone's game has its own logo in its files)
const homeScreens = (g) => ((LIB.info[g.key] || {}).screens || g.screens || []).map((f) => art(g.key, "screens/" + f));
// what a card shows: a picture, or (a screen asked, none given) a moment of the game's first film
const homeFilm = (g) => (homePic() === "screen" && !homeScreens(g).length && ((LIB.info[g.key] || {}).videos || [])[0]) || "";
const homeLook = (g, more = "") => {
  const film = homeFilm(g), img = homeShown(g), cls = more && ` class="${more}"`;
  if (film) return `<video${cls} src="${art(g.key, "videos/" + film)}#t=20" muted playsinline preload="metadata" tabindex="-1" aria-hidden="true"></video>`;
  if (homePic() === "cover" && (!more || homeView() === "list")) return `<span class="${more || "lboxed"}" data-box="${g.key}"></span>`;
  return img ? `<img${cls} src="${img}" alt="" loading="lazy" decoding="async" draggable="false">` : more ? "" : `<span class="lbox"><span class="t mark">${esc(g.mark)}</span><span class="t">${esc(listTitle(g))}</span></span>`;
};
// the boxes of the cards, as on a game's sheet (library.js box3d): each once it is in sight
const homeSight = new IntersectionObserver((all) => all.filter((e) => e.isIntersecting).forEach(({ target }) => { homeSight.unobserve(target); homeBox(target).catch(() => {}); }));
async function homeBox(el) {
  const g = HOME.list.find((x) => x.key === el.dataset.box), gg = g && (LIB.info[g.key] || g), lang = g && (APP.settings.game_languages || {})[oneGame(g.key)], version = gg && mainVersion(gg);
  if (!g) return;
  const net = pic(gg, "net", version, lang), box = boxOf(g.plat, gg, gg.versions, version) || [130, 180, 14], [w, h, d] = box;
  await Promise.all([net && loadNet(net), homeArt(g, "cover") && picture(homeArt(g, "cover"))]);
  el.innerHTML = `<span class="stage">${box3d(gg, box, Math.min(el.clientHeight * (d ? .9 : 1) / (d ? Math.max(h, 150) : h), el.clientWidth * (d ? .94 : 1) / (w * (d ? .9 : 1) + d * .5)), version, false, gg.edge || g.plat.edge, gg.material || g.plat.material, lang)}</span>`;
}
const homeShown = (g) => (homePic() === "screen" && homeScreens(g)[0]) || (homePic() === "logo" && homeArt(g, "logo")) || homeArt(g, "cover") || homeArt(g, "icon") || "";

APP.views.home = {
  async show() {
    [SIDE.lib] = await Promise.all([api("library"), PRD ? null : api("bonus_sp").then((sp) => { GL.sp = sp; }).catch(() => {})]);
    LIB.data = GL.lib = SIDE.lib; APP.settings = SIDE.lib.settings;
    const mine = playerGames().filter((g) => g.status === "playable");
    if (!mine.length) return APP.views.welcome.show([], true);
    await Promise.all(mine.map(async (g) => {
      const [platform, game] = g.key.split("/"), [, play, bonus] = await Promise.all([gameInfo(g.key), api("play_options", { platform, game }), api("bonus_state", { platform, game, lang: LANG })].map((p) => p.catch(() => null)));
      HOME.kept[g.key] = { play, bonus };
      await atMost(Promise.all([homeShown(g), homeArt(g, "logo"), homeScreens(g)[0]].filter(Boolean).map(picture)), 1500);
    }));
    if (APP.views[APP.current] !== this) return;
    HOME.at = store("hub.home.at") || (mine.find((g) => g.key === APP.settings.last_game) || mine[0]).key;
    if (HOME.ran !== APP.settings.last_game) { HOME.ran = APP.settings.last_game; if (HOME.ran) HOME.at = HOME.ran; }      // (back from a game: on it)
    $("view").innerHTML = `<div class="page launch" id="launch"><div class="lback" aria-hidden="true"></div>
      <header class="ltop">${pageTitle(t("nav.home"))}<div class="hfams" role="radiogroup" aria-label="${esc(t("home.filter"))}" id="l-filter"></div>
        <span class="lend"><select class="sel" id="l-platform" aria-label="${esc(t("key.platform"))}"></select><button type="button" class="btn" id="l-look" data-pad="SELECT" data-hint="${esc(t("home.view"))}" title="${esc(t("home.view"))}">${lineIcon('<path d="M4 7h10M18 7h2M4 17h2M10 17h10"/><circle cx="16" cy="7" r="2"/><circle cx="8" cy="17" r="2"/>', 16)}<span>${esc(t("home.view"))}</span></button><a class="btn" href="#/welcome">${esc(t("add.title"))}</a>${PRD ? "" : `<button type="button" class="glpoints glsp" id="gl-sp" hidden></button>`}</span></header>
      <div class="lstage" id="l-stage" role="listbox" aria-label="${esc(t("side.yours"))}"></div><section class="linfo" id="l-info" aria-live="polite"></section>
      <footer class="lkeys" aria-hidden="true"></footer></div>`;
    $("l-look").onclick = () => this.look();
    $("l-stage").onwheel = (ev) => { if (homeView() !== "wheel" || Math.abs(ev.deltaY) < 4 || performance.now() - HOME.asked < 90) return; ev.preventDefault(); HOME.asked = performance.now(); this.step(ev.deltaY > 0 ? 1 : -1); };
    if (!PRD) glSpDraw();
    this.filters(); this.fill();
  },
  filters() {
    const every = SIDE.lib.platforms.flatMap((p) => p.games.filter((g) => !twinOff(g.key)).map((g) => ({ ...g, plat: p }))), at = homeFilter(), plat = store("hub.home.platform") || "", on = every.filter((g) => !plat || g.plat.id === plat);
    $("l-filter").innerHTML = Object.entries(HOME_FILTERS).map(([id, has]) => `<button type="button" role="radio" class="opt" data-f="${id}" aria-checked="${id === at}">${esc(t({ mine: "side.yours", fav: "home.fav", main: "side.main", spin: "side.spinoff", all: "filter.all" }[id]))}<span class="jcount">${on.filter(has).length}</span></button>`).join("");
    $("l-filter").querySelectorAll("[data-f]").forEach((b) => (b.onclick = () => { store("hub.home.filter", b.dataset.f); this.filters(); this.fill(); }));
    arrowList($("l-filter"), ".opt", (x) => x.click(), true);
    $("l-platform").innerHTML = `<option value="">${esc(t("home.platforms"))}</option>` + SIDE.lib.platforms.filter((p) => p.games.length).map((p) => `<option value="${p.id}"${p.id === plat ? " selected" : ""}>${esc(p.name)}</option>`).join("");
    $("l-platform").onchange = (ev) => { store("hub.home.platform", ev.target.value); this.filters(); this.fill(); };
    const rank = (g) => (SIDE_MAIN.indexOf(g.series) + 1 || 99);
    HOME.list = on.filter(HOME_FILTERS[at]).sort((a, b) => rank(a) - rank(b) || (a.released || "9").localeCompare(b.released || "9"));
  },
  // the games of the list, as it is shown
  fill() {
    const box = $("launch"), stage = $("l-stage"), view = homeView();
    stage.dataset.turns = view === "wheel" ? 1 : ""; box.dataset.view = view; box.dataset.pic = homePic(); box.style.setProperty("--lsize", store("hub.home.size") || "1");
    if (!HOME.list.some((g) => g.key === HOME.at)) HOME.at = (HOME.list[0] || {}).key;
    stage.innerHTML = HOME.list.map((g) => {
      return `<button type="button" role="option" class="lcard${g.status === "playable" ? "" : " off"}" data-key="${g.key}" aria-selected="false" aria-label="${esc(listTitle(g))} (${esc(platformName(g))})"><span class="lpic">${homeLook(g)}</span><span class="lname"><span>${esc(listTitle(g))}</span><span class="muted small">${esc(platformName(g))}</span></span>${homeFavs().includes(g.key) ? `<span class="lstar" aria-hidden="true">★</span>` : ""}</button>`;
    }).join("") || `<p class="muted lnone">${esc(t(homeFilter() === "fav" ? "home.fav.none" : "home.none"))}</p>`;
    stage.querySelectorAll(".lcard").forEach((b) => {
      b.onclick = () => { if (b.dataset.key === HOME.at && view === "wheel") return this.open(); this.choose(b.dataset.key); };
      b.ondblclick = () => this.play();
    });
    homeSight.disconnect(); stage.querySelectorAll("[data-box]").forEach((x) => homeSight.observe(x));
    arrowList(stage, ".lcard", (x) => this.choose(x.dataset.key), view === "list" ? false : view === "grid" ? "grid" : true);
    const arrows = stage.onkeydown;
    stage.onkeydown = (ev) => {
      const act = { Enter: () => this.play(), f: () => this.fav(), F: () => this.fav(), i: () => this.open(), I: () => this.open() }[ev.key];
      if (act && !ev.ctrlKey && !ev.altKey && !ev.metaKey) { ev.preventDefault(); act(); } else arrows(ev);
    };
    $("launch").querySelector(".lkeys").innerHTML = [[view === "list" ? "↑ ↓" : "← →", "home.k.choose"], ["↵", "play"], ["I", "home.open"], ["F", "home.k.fav"], ["Ctrl K", "search"]].map(([k, l]) => `<span><kbd>${k}</kbd>${esc(t(l))}</span>`).join("");
    this.room();
    this.choose(HOME.at, true);
  },
  // as much room under the games as what is said of one of them ever takes: the others never move when another is chosen
  room() {
    const box = $("l-info");
    box.style.minHeight = "";
    if (homeView() === "wheel") box.style.minHeight = Math.max(...playerGames().filter((g) => HOME.kept[g.key]).map((g) => { this.info(g); return box.offsetHeight; }), 0) + "px";
    box.replaceChildren();
  },
  step(d) { const i = HOME.list.findIndex((g) => g.key === HOME.at), g = HOME.list[Math.max(0, Math.min(HOME.list.length - 1, i + d))]; if (g && g.key !== HOME.at) this.choose(g.key); return true; },
  choose(key, first) {
    const g = HOME.list.find((x) => x.key === key), stage = $("l-stage");
    HOME.at = key;
    if (!g) { $("l-info").innerHTML = ""; $("launch").querySelector(".lback").replaceChildren(); return; }
    store("hub.home.at", key);
    const at = HOME.list.indexOf(g);
    stage.querySelectorAll(".lcard").forEach((b, i) => {
      const o = i - at;
      b.setAttribute("aria-selected", !o); b.tabIndex = o ? -1 : 0;
      b.style.setProperty("--o", o); b.style.setProperty("--a", Math.min(4, Math.abs(o))); b.style.setProperty("--s", Math.sign(o));
      b.classList.toggle("far", Math.abs(o) > 5);
    });
    const now = stage.querySelector('[aria-selected="true"]');
    if (homeView() !== "wheel") now.scrollIntoView({ block: first ? "center" : "nearest" });
    if (stage.contains(document.activeElement)) now.focus({ preventScroll: true });
    this.back(g); this.info(g, !first);
    clearTimeout(HOME.timer);                                 // (what is known of a game not played here: once one stays on it)
    if (!HOME.kept[key]) HOME.timer = setTimeout(async () => { await gameInfo(key).catch(() => null); if (HOME.at === key && $("launch") && homeScreens(g).length) this.back(g); }, 160);
  },
  // what is behind: a picture of the game, then a film of it, silent
  async back(g) {
    const box = $("launch").querySelector(".lback"), shots = homeScreens(g), img = homeIs("back") ? shots[0] || homeArt(g, "cover") : "", film = homeIs("video") && !noMotion() && ((LIB.info[g.key] || {}).videos || [])[0];
    if (img && !(await picture(img)) || HOME.at !== g.key || !box.isConnected) return;
    const old = [...box.children], layer = document.createElement("div");
    layer.className = "llayer" + (shots.length ? "" : " soft");
    if (img) layer.style.backgroundImage = `url('${img}')`;
    box.append(layer);
    layer.animate([{ opacity: 0 }, { opacity: 1 }], { duration: noMotion() || !old.length ? 1 : 350 }).finished.then(() => old.forEach((x) => x.remove()), () => {});
    if (film && homeIs("back")) setTimeout(() => {
      if (HOME.at !== g.key || !layer.isConnected) return;
      const v = Object.assign(document.createElement("video"), { src: art(g.key, "videos/" + film), muted: true, loop: true, autoplay: true, playsInline: true });
      v.onplaying = () => v.classList.add("on");
      layer.append(v);
    }, 1200);
  },
  info(g, fades) {
    const box = $("l-info"), was = fades && !noMotion() && box.childElementCount ? box.cloneNode(true) : null, logo = homeArt(g, "logo"), fav = homeFavs().includes(g.key), played = g.status === "playable";
    $("l-info").innerHTML = `${homeLook(g, "lbig")}<div class="lmain"><h2 class="t">${logo && homePic() !== "logo" ? `<img src="${logo}" alt="${esc(listTitle(g))}">` : esc(listTitle(g))}</h2><p class="muted">${esc([platformName(g), g.released && released(g.released), !played && t(g.status === "files" ? "side.files" : "st." + g.status)].filter(Boolean).join(" · "))}</p>
        <div class="lplay">${played ? PLAY_BAR() : g.status === "files" ? `<a class="btn btn-a" href="#/welcome">${esc(t("add.files"))}</a>` : ""}</div>
        <div class="lacts"><a class="btn" href="#/library/${g.key}" data-pad="Y" data-hint="${esc(t("home.open"))}">${esc(t("home.open"))}</a><button type="button" class="btn" id="l-fav" aria-pressed="${fav}">${lineIcon(`<path d="M12 3.500l2.600 5.400 5.900.8-4.300 4.100 1 5.900L12 16.900l-5.200 2.800 1-5.900-4.300-4.100 5.900-.8z"${fav ? ' fill="currentColor"' : ""}/>`, 16)}<span>${esc(t(fav ? "home.fav.off" : "home.fav.on"))}</span></button></div></div>
      ${played ? `<div class="lside"><div class="hbars" id="l-bars"></div><nav class="lparts" aria-label="${esc(t("key.section"))}">${HOME_PARTS.map((k) => `<a class="lpart" href="#/library/${g.key}/${k}" title="${esc(t("gl." + k))}">${lineIcon(TILE_ICONS[k], 20)}<span>${esc(t("gl." + k))}</span></a>`).join("")}</nav></div>` : ""}`;
    $("l-fav").onclick = () => this.fav();
    box.querySelectorAll("[data-box]").forEach((x) => homeSight.observe(x));
    if (played) this.stands(g);
    refreshHints();
    if (!was) return;
    document.querySelectorAll(".linfo.going").forEach((x) => x.remove());      // (what was said fades over what is: what is the same in both does not move; its ids kept, its look goes by them, and the new ones come first)
    was.classList.add("going"); was.inert = true;
    Object.assign(was.style, { position: "absolute", left: box.offsetLeft + "px", top: box.offsetTop + "px", width: box.offsetWidth + "px", height: box.offsetHeight + "px", margin: 0 });
    box.after(was);
    was.animate([{ opacity: 1 }, { opacity: 0 }], { duration: 200, easing: "ease-out", fill: "forwards" }).onfinish = () => was.remove();
  },
  // how a game played here stands: what goes on from where, its journal, its achievements
  stands(g) {
    const { play, bonus } = HOME.kept[g.key] || {}, info = LIB.info[g.key];
    if (!info) return;
    LIB.play = { ...LIB.play, [g.key]: play };
    const code = gameLanguage(g.key, info.languages.map((l) => l.code)), J = bonus && bonus.journal, A = bonus ? bonus.achievements : [], count = (list) => list.filter((x) => x.done).length;
    const bar = (label, n, of) => (of ? `<div class="hbar"><span>${esc(label)}</span><span class="muted">${esc(t("count.of", { n, all: of }))}</span><i style="--w:${100 * n / of}%"></i></div>` : "");
    $("l-bars").innerHTML = (J ? bar(t("gl.journal"), count(J.steps), J.steps.length) : "") + bar(t("gl.achievements"), count(A), A.length);
    SHEET.buttons(g, info, code);
    $("langrow").hidden = !info.port; SHEET.language(info, code); SHEET.playOptions(info);
  },
  play() { const b = $("main"); if (b && !b.disabled && b.offsetParent) b.click(); else this.open(); return true; },
  open() { if (HOME.at) go("#/library/" + HOME.at); return true; },
  async fav() {
    const key = HOME.at, now = homeFavs();
    if (!key) return;
    await saveSettings({ favorites: now.includes(key) ? now.filter((k) => k !== key) : [...now, key] });
    this.filters(); this.fill();
  },
  // how the games are shown
  look() {
    const btn = $("l-look");
    if (document.querySelector(".lookpop")) { document.querySelectorAll(".lookpop").forEach((x) => x.remove()); return; }
    const row = (label, name, list, at) => `<div class="lrow"><span id="lk-${name}">${esc(label)}</span><span class="seg" role="radiogroup" aria-labelledby="lk-${name}">${list.map(([v, l, icon]) => `<button type="button" role="radio" data-name="${name}" data-v="${v}" aria-checked="${String(v) === String(at)}">${icon ? lineIcon(icon, 16) : ""}${esc(l)}</button>`).join("")}</span></div>`;
    const toggle = (label, name) => `<div class="lrow"><span>${esc(label)}</span><button type="button" role="switch" class="switch" data-name="${name}" aria-checked="${homeIs(name)}" aria-label="${esc(label)}"><span></span></button></div>`;
    const { pop } = glPopover(btn, "lookpop", row(t("home.layout"), "view", Object.entries(HOME_VIEWS).map(([k, icon]) => [k, t("home.view." + k), icon]), homeView()) + row(t("home.pic"), "pic", HOME_PICS.map((k) => [k, t("home.pic." + k)]), homePic()) +
      row(t("home.size"), "size", [["0.8", t("home.size.s")], ["1", t("home.size.m")], ["1.25", t("home.size.l")]], store("hub.home.size") || "1") + toggle(t("home.back"), "back") + toggle(t("home.video"), "video"));
    pop.querySelectorAll("[data-v]").forEach((b) => (b.onclick = () => { store("hub.home." + b.dataset.name, b.dataset.v); b.parentElement.querySelectorAll("button").forEach((x) => x.setAttribute("aria-checked", x === b)); this.fill(); }));
    pop.querySelectorAll(".switch").forEach((b) => (b.onclick = () => { const on = !homeIs(b.dataset.name); store("hub.home." + b.dataset.name, on ? "1" : "0"); b.setAttribute("aria-checked", on); this.fill(); }));
    pop.querySelectorAll(".seg").forEach((s) => arrowList(s, "button", (x) => x.click(), true));
  },
  pad: Object.fromEntries([["left", -1], ["right", 1]].map(([k, d]) => [k, () => homeView() === "wheel" && APP.views.home.step(d)]).concat([["A", () => { const e = document.activeElement; return e && e !== document.body && !e.closest(".lcard") ? false : APP.views.home.play(); }],
    ["LB", () => APP.views.home.turn(-1)], ["RB", () => APP.views.home.turn(1)]])),
  turn(d) { const all = [...$("l-filter").querySelectorAll("[data-f]")], to = all[(all.findIndex((b) => b.getAttribute("aria-checked") === "true") + d + all.length) % all.length]; to.click(); return true; },
  hints: () => [["A", t("play")], ["LB", t("home.filter")]],
};

// Games added: their files dropped on the page, or looked for in a folder, each recognised (hub/library.py add_files); in a new hub, its
// language and the player's comfort beside them.
APP.views.welcome = {
  async show(args, first) {
    SIDE.lib = await api("library"); APP.settings = SIDE.lib.settings;
    const list = playerGames(), infos = await Promise.all(list.map((g) => gameInfo(g.key, true).catch(() => null)));
    if (!["home", "welcome"].includes(APP.current)) return;
    first = first || !list.some((g) => g.status === "playable");
    const state = (g, info) => {
      const mobile = g.key.startsWith("mobile/"), found = info ? info.files.flatMap((f) => f.found) : [], missing = info && mobile ? info.files.flatMap((f) => f.missing) : [];
      return { needs: t(mobile ? "add.needs.apk" : "add.needs.rom"), ok: g.status === "playable", text: g.status === "playable" ? t(mobile && !info.rom ? "add.ready.nods" : "add.ready") : found.length ? t("add.part", { names: missing.join(", ") }) : t("add.missing") };
    };
    const own = lookValues(APP.settings, ""), seg = (key, list, at) => `<span class="seg" role="radiogroup" aria-label="${esc(t(key))}">${list.map(([v, l]) => `<button type="button" role="radio" data-set="${key}" data-v="${v}" aria-checked="${v === at}">${esc(l)}</button>`).join("")}</span>`;
    const cur = APP.languages.find((l) => l.code === LANG) || APP.languages[0];
    $("view").innerHTML = `<div class="page welcome${first ? " first" : ""}">${pageTitle(t(first ? "welcome.title" : "add.title"))}${first ? `<p class="muted">${esc(t("welcome.text"))}</p>` : ""}
      <div class="wgrid"><section class="panel gcard"><h2 class="t">${esc(t("side.yours"))}</h2>
        <div class="wdrop" id="w-drop">${lineIcon('<path d="M12 4v11M7 10.5l5 5 5-5M5 20h14"/>', 30)}<span><b>${esc(t("add.drop"))}</b><span class="muted small">${esc(t("add.drop.d"))}</span></span>
          <span class="rowend"><button type="button" class="btn small" id="w-files" data-first>${esc(t("add.choose"))}</button><button type="button" class="btn small" id="w-folder">${esc(t("add.folder"))}</button></span></div>
        <input type="file" id="w-input" multiple accept=".apk,.nes,.nds,.zip" hidden>
        <div class="wlist">${list.map((g, i) => { const s = state(g, infos[i]), img = tilePic(g);
          return `<a class="wgame" href="#/library/${g.key}${s.ok ? "" : "/settings"}"><span class="stile"${img ? ` style="background-image:url('${img}')"` : ""}>${img ? "" : esc(g.mark)}</span><span class="wname"><span class="strong">${esc(listTitle(g))} (${esc(platformName(g))})</span><span class="muted small">${esc(s.needs)}</span></span><span class="wstate${s.ok ? " ok" : ""}">${s.ok ? lineIcon('<path d="M5 12.5l4.5 4.5L19 7.5"/>', 16) : ""}${esc(s.text)}</span></a>`; }).join("")}</div></section>
        ${first ? `<div class="wside"><section class="panel gcard"><h2 class="t">${esc(t("set.language"))}</h2><button type="button" class="btn dd langdd" id="w-lang" aria-haspopup="listbox"><span class="sr">${esc(t("set.language"))}</span><span class="strong">${esc(cur.name)}</span><span class="caret">▾</span></button></section>
        <section class="panel gcard"><h2 class="t">${esc(t("welcome.comfort"))}</h2>${settingLine(t("mode"), "", seg("mode", [["clair", t("light")], ["sombre", t("dark")], ["systeme", t("look.mode.system")]], own.mode))}${
          settingLine(t("text.size"), "", seg("scale", [["m", "100 %"], ["l", "115 %"], ["xl", "130 %"]], APP.settings.scale))}${
          settingLine(t("a11y.contrast"), t("a11y.contrast.d"), `<button type="button" role="switch" class="switch" id="w-contrast" aria-checked="${!!APP.settings.contrast}" aria-label="${esc(t("a11y.contrast"))}"><span></span></button>`)}</section></div>` : ""}</div>
      <div class="acts end"><a class="btn${list.some((g) => g.status === "playable") ? " btn-a" : ""}" href="#/library" ${list.some((g) => g.status === "playable") ? "" : "hidden"}>${esc(t("welcome.open"))}</a></div></div>`;
    sideRender();
    this.bind(first);
  },
  bind(first) {
    const again = () => { LIB.info = {}; GL.lib = null; GL.dataKey = ""; GL.kept = {}; return this.show([], first); };
    const done = async (r) => {                              // (what was found, then the list again)
      if (!r || (r.added.length && await gameAdded(r.refused))) return;
      if (r.added.length) toast(t("imported", { names: r.added.map((x) => x.name).join(", ") })); else toast(r.refused.length ? t("refused", { why: r.refused.join(" · ") }) : t("add.none"), true);
      await again();
    };
    const add = async (args) => { try { await done(await runJob("add_files", args, t("add.title"), true)); } catch (e) { /* in the task's window */ } };
    const upload = async (files) => {
      files = files.filter((f) => /\.(apk|nes|nds|zip)$/i.test(f.name));
      if (!files.length) { toast(t("add.none"), true); return; }
      const box = $("w-drop"), text = box.querySelector("b"), was = text.textContent;
      box.inert = true; APP.busy = (APP.busy || 0) + 1;
      try {
        for (const [i, f] of files.entries()) {
          text.textContent = t("add.copy", { n: i + 1, all: files.length, name: f.name });
          const r = await fetch("/api/drop?name=" + encodeURIComponent(f.name), { method: "POST", headers: { "X-Token": window.TOKEN }, body: f });
          if (!r.ok) throw new Error(f.name);
        }
      } catch (e) { toast(t("refused", { why: e.message }), true); return; } finally { APP.busy--; box.inert = false; text.textContent = was; }
      await add({});
    };
    $("w-files").onclick = () => $("w-input").click();
    $("w-input").onchange = () => upload([...$("w-input").files]);
    $("w-folder").onclick = async () => { const dir = await api("choose_folder", { title: t("add.folder") }); if (dir) await add({ paths: [dir] }); };
    const page = $("view").querySelector(".welcome"), drop = $("w-drop");
    page.ondragover = (ev) => { ev.preventDefault(); drop.classList.add("over"); };
    page.ondragleave = (ev) => { if (!page.contains(ev.relatedTarget)) drop.classList.remove("over"); };
    page.ondrop = async (ev) => {
      ev.preventDefault(); drop.classList.remove("over");
      const entries = [...ev.dataTransfer.items].map((x) => x.webkitGetAsEntry && x.webkitGetAsEntry()).filter(Boolean);
      upload(entries.length ? (await Promise.all(entries.map(filesOf))).flat() : [...ev.dataTransfer.files]);
    };
    if (!first) return;
    $("w-lang").onclick = () => dropdown($("w-lang"), APP.languages.map((l) => ({ value: l.code, label: l.name, sub: l.code === "en-us" ? "" : (l.percent || 0) + " %" })), LANG, async (c) => { await saveSettings({ language: c }); await setLanguage(c); await this.show([], true); $("w-lang").focus(); });
    $("view").querySelectorAll("[data-set]").forEach((b) => (b.onclick = async () => {
      const own = { ...lookValues(APP.settings, ""), [b.dataset.set]: b.dataset.v };
      await saveSettings(b.dataset.set === "mode" ? { ...own, theme: "defaut", custom: own } : { [b.dataset.set]: b.dataset.v });
      b.parentElement.querySelectorAll("button").forEach((x) => x.setAttribute("aria-checked", x === b));
    }));
    $("w-contrast").onclick = async () => { const on = !APP.settings.contrast; await saveSettings({ contrast: on }); $("w-contrast").setAttribute("aria-checked", on); };
  },
};
// the files of what was dropped: a file, or all those of a folder
async function filesOf(entry) {
  if (entry.isFile) return [await new Promise((ok, no) => entry.file(ok, no))];
  const reader = entry.createReader(), all = [];
  for (;;) {                                                 // (a hundred at a time)
    const some = await new Promise((ok, no) => reader.readEntries(ok, no));
    if (!some.length) return (await Promise.all(all.map(filesOf))).flat();
    all.push(...some);
  }
}

// --- the search: the games, the hub's pages, the parts of the game shown and what the player knows of it ---
// (its monsters, items, places...: each opened on its own part, the one found chosen)
function findThings() {
  const show = (kind) => (GL.kind === kind ? glShow() : glGo(kind)), all = (kind, list, set) => list.map(([label, what]) => ({ label, sub: glTabName(kind), run: () => { set(what); return show(kind); } }));
  const at = (name) => (what) => { GL[name] = { key: GL.key, ...what }; }, B = GL.bonus;
  return [
    ...all("monsters", glBeastList().filter(glMet).flatMap((m) => glFoes(m).map((x) => [glName(x), { n: m.n }])), at("beast")),
    ...all("items", (GL.data.items || []).filter(glItemKnown).map((i) => [i.name, { n: i.n }]), at("item")),
    ...(GL.data.maps4 || GL.data.maps ? all("maps", (GL.data.maps4 ? m4Sites() : glSites()).map((s) => [s.name, s.to]), (to) => { GL.mapWant = to; }) : []),
    ...all("allies", (GL.data.allies || []).filter(alKnown).map((a) => [alName(a), { b: "ally." + a.n }]), at("ally")),
    ...all("jobs", alJobs().filter(alJobKnown).map((j) => [j.name, { b: "ally.j" + j.n }]), at("ally")),
    ...all("skills", skAll().filter(skKnown).map((s) => [s.name, { b: s.key }]), at("skill")),
    ...all("achievements", B ? B.achievements.filter((a) => a.done || glOwned("ach." + a.id)).map((a) => [a.name, { id: a.id }]) : [], at("ach")),
    ...glTracks().filter(glHeard).map((x) => ({ label: jbName(x, GL.key), sub: glTabName("jukebox"), run: async () => { await show("jukebox"); const tr = JB.tracks.find((y) => y.id === x.id); JB.kind = tr.kind; jbPlay(jbList().indexOf(tr)); } })),
  ].filter((x) => x.label);
}
function findOpen() {
  if (document.querySelector(".modal.find")) return;
  document.querySelectorAll(".modal").forEach((m) => m.remove());
  const games = [...sideSeriesOf(SIDE.lib).values()].flatMap((s) => s.entries);
  const shown = APP.views[APP.current] === APP.views.gallery && GL.data && GL.key;
  const items = [
    ...(shown ? glKinds().filter((k) => k !== "play").map((k) => ({ label: k === "settings" ? t("gl.tab.settings") : glTabName(k), sub: $("gl-title").textContent, hash: `#/library/${GL.key}/${k}` })) : []),
    ...games.map((g) => ({ label: listTitle(g), sub: g.plat.name + (g.edition ? " · " + g.edition : "") + (g.status === "playable" ? "" : " · " + t(g.status === "files" ? "side.files" : "st." + g.status)), hash: "#/library/" + g.key, mine: g.status === "playable", tile: g, more: g.title + " " + (g.subtitle || "") })),
    ...["library", "studio", "translation"].map((k) => ({ label: t("nav." + k), sub: "", hash: "#/" + k, mine: true })), { label: t("add.title"), sub: "", hash: "#/welcome", mine: true },
    ...APP.views.settings.sections.map((k) => ({ label: t("set." + k), sub: t("nav.settings"), hash: "#/settings/" + k })),
    ...APP.views.settings.finds.map(([k, sec]) => ({ label: t(k), sub: t("nav.settings") + " · " + t("set." + sec), hash: "#/settings/" + sec })),
    ...(shown ? findThings() : []),
  ];
  const box = modal(`<h2 class="t h2" id="find-t">${esc(t("search"))}</h2><input type="search" class="inp" id="find-q" data-first role="combobox" aria-labelledby="find-t" aria-expanded="true" aria-controls="find-list" aria-autocomplete="list" autocomplete="off" placeholder="${esc(t("find.hint"))}">
    <div class="findlist" id="find-list" role="listbox" aria-labelledby="find-t"></div>`, "find");
  const q = $("find-q"), list = $("find-list");
  let at = 0, found = [];
  const open = (x, key) => { box.remove(); if (x.run) x.run(); else if (key) go(x.hash); };      // (a click on a page's: its link's)
  const mark = () => { [...list.children].forEach((e, i) => { e.setAttribute("aria-selected", i === at); if (i === at) e.scrollIntoView({ block: "nearest" }); }); if (found.length) q.setAttribute("aria-activedescendant", "find-" + at); else q.removeAttribute("aria-activedescendant"); };
  const draw = () => {
    const words = seekable(q.value).split(/\s+/).filter(Boolean);
    const first = (x) => !seekable(x.label).startsWith(words[0]);
    found = (words.length ? items.filter((x) => words.every((w) => seekable(`${x.label} ${x.sub} ${x.more || ""}`).includes(w))).sort((a, b) => first(a) - first(b)) : items.filter((x) => x.mine)).slice(0, 40);
    at = 0;
    list.innerHTML = found.map((x, i) => { const img = x.tile && tilePic(x.tile); return `<a role="option" tabindex="-1" id="find-${i}" class="hsmall" href="${x.hash || "#"}">${x.tile ? `<span class="stile"${img ? ` style="background-image:url('${img}')"` : ""}>${img ? "" : esc(x.tile.mark)}</span>` : ""}<span><span class="strong">${esc(x.label)}</span>${x.sub ? `<span class="muted small">${esc(x.sub)}</span>` : ""}</span></a>`; }).join("")
      || `<p class="muted" role="status">${esc(t("find.none"))}</p>`;
    list.querySelectorAll("a").forEach((a, i) => (a.onclick = (ev) => { if (found[i].run) ev.preventDefault(); open(found[i]); }));
    mark();
  };
  q.oninput = draw;
  q.onkeydown = (ev) => {
    const d = { ArrowDown: 1, ArrowUp: -1 }[ev.key];
    if (d && found.length) { ev.preventDefault(); at = (at + d + found.length) % found.length; mark(); }
    else if (ev.key === "Enter" && found[at]) { ev.preventDefault(); open(found[at], true); }
  };
  draw();
}
window.addEventListener("keydown", (ev) => {
  if ((ev.ctrlKey || ev.metaKey) && !ev.altKey && !ev.shiftKey && ev.key.toLowerCase() === "k") { ev.preventDefault(); ev.stopPropagation(); findOpen(); }
}, true);
