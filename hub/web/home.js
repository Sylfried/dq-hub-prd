// The library's first page (#/library): the last game played, one click from going on; the player's games; the others of the catalogue, by
// family. The page where games are added (#/welcome), the first one of a new hub. The search over both (Ctrl + K).
"use strict";

const playIcon = lineIcon('<path d="M7 4.5v15l12-7.5z" fill="currentColor" stroke="none"/>', 16);
const pageTitle = (text, more = "") => `<div class="htop"><h1 class="t page-title" tabindex="-1">${esc(text)}</h1>${more}</div>`;
const playerGames = () => SIDE.lib.platforms.flatMap((p) => p.games.filter((g) => g.port).map((g) => ({ ...g, plat: p }))).sort((a, b) => SIDE_MAIN.indexOf(a.series) - SIDE_MAIN.indexOf(b.series));
const platformName = (g) => shortPlatform(g.plat) + (g.edition ? " · " + g.edition : "");
// a game started from its card, in its language, from its title screen
async function playFrom(btn, key) {
  const info = await gameInfo(key);
  await playGame(key, gameLanguage(key, info.languages.map((l) => l.code)), btn);
}

APP.views.home = {
  async show() {
    [SIDE.lib] = await Promise.all([api("library"), PRD ? null : api("bonus_sp").then((sp) => { GL.sp = sp; }).catch(() => {})]);
    LIB.data = GL.lib = SIDE.lib; APP.settings = SIDE.lib.settings;
    const all = playerGames(), mine = all.filter((g) => g.status === "playable"), missing = all.filter((g) => g.status !== "playable");
    if (!mine.length) return APP.views.welcome.show([], true);
    const last = mine.find((g) => g.key === APP.settings.last_game) || mine[0], [platform, game] = last.key.split("/");
    const [play, bonus] = await Promise.all([api("play_options", { platform, game }).catch(() => null), api("bonus_state", { platform, game, lang: LANG }).catch(() => null), ...mine.map((g) => gameInfo(g.key).catch(() => null))]);
    if (APP.views[APP.current] !== this) return;
    LIB.play = { ...LIB.play, [last.key]: play };
    const pct = (n, of) => Math.floor(100 * n / of), bar = (label, n, of, shown) => (of ? `<div class="hbar"><span>${esc(label)}</span><span class="muted">${esc(shown)}</span><i style="--w:${100 * n / of}%"></i></div>` : "");
    const J = bonus && bonus.journal, A = bonus ? bonus.achievements : [], done = J ? J.steps.filter((s) => s.done).length : 0, won = A.filter((a) => a.done).length;
    const lang = (g) => { const info = LIB.info[g.key]; return info ? langName(gameLanguage(g.key, info.languages.map((l) => l.code))) : ""; };
    const cover = (g) => { const code = (APP.settings.game_languages || {})[g.key], img = pic(g, "cover", "", code) || pic(g, "icon", "", code); return `<span class="hcover"${img ? ` style="background-image:url('${img}')"` : ""}>${img ? "" : `<span class="t mark">${esc(g.mark)}</span>`}</span>`; };
    // (a game the hub plays once its files are there: in its place among the others, its button the page that adds them)
    const card = (g) => `<article class="panel hcard${g.status === "playable" ? "" : " off"}"><a class="hlink" href="#/library/${g.key}">${cover(g)}<span class="strong">${esc(listTitle(g))}</span></a>
      <span class="muted small">${esc([platformName(g), g.status === "playable" ? lang(g) : t("side.files")].filter(Boolean).join(" · "))}</span>
      ${g.status === "playable" ? `<button type="button" class="btn small" data-play="${g.key}">${playIcon}${esc(t("play"))}</button>` : `<a class="btn small" href="#/welcome">${esc(t("add.files"))}</a>`}</article>`;
    $("view").innerHTML = `<div class="page home">${pageTitle(t("nav.library"), PRD ? "" : `<button type="button" class="glpoints glsp" id="gl-sp" hidden></button>`)}
      <section class="panel hlast">${cover(last)}<div class="hlastt"><span class="muted small">${esc(t("home.last"))}</span><h2 class="t">${esc(listTitle(last))}</h2>
        <span class="muted">${esc(platformName(last))}</span>${PLAY_BAR()}</div>
        <div class="hbars">${J ? bar(t("gl.journal"), done, J.steps.length, pct(done, J.steps.length) + " %") : ""}${bar(t("gl.achievements"), won, A.length, t("count.of", { n: won, all: A.length }))}<a class="btn" href="#/library/${last.key}">${esc(t("home.open"))}</a></div></section>
      <section>${`<div class="htop"><h2 class="t">${esc(t("side.yours"))}</h2><a class="btn" href="#/welcome">${esc(t("add.title"))}</a></div>`}<div class="hcards">${[...mine, ...missing].map(card).join("")}</div></section>
      <section id="home-soon"></section></div>`;
    $("view").querySelectorAll("[data-play]").forEach((b) => (b.onclick = () => playFrom(b, b.dataset.play)));
    const info = LIB.info[last.key], code = info && gameLanguage(last.key, info.languages.map((l) => l.code));
    SHEET.buttons(last, info, code);
    if (info) { $("langrow").hidden = !info.port; SHEET.language(info, code); await SHEET.playOptions(info); }
    if (!PRD) glSpDraw();
    this.soon(store("hub.home.platform") || "");
  },
  // the games to come: every game on every platform, one platform at a time or all of them
  soon(at) {
    const plats = SIDE.lib.platforms.map((p) => ({ p, games: p.games.filter((g) => !g.port).map((g) => ({ ...g, plat: p })) })).filter((x) => x.games.length), box = $("home-soon");
    if (!plats.some((x) => x.p.id === at)) at = "";
    const opt = (id, label, n, title = label) => `<button type="button" role="radio" class="opt" data-f="${id}" aria-checked="${id === at}" title="${esc(title)}">${esc(label)}<span class="jcount">${n}</span></button>`;
    const card = (g) => { const img = tilePic(g); return `<a class="hsmall" href="#/library/${g.key}"><span class="stile"${img ? ` style="background-image:url('${img}')"` : ""}>${img ? "" : esc(g.mark)}</span><span><span>${esc(listTitle(g))}</span><span class="muted small">${esc([listTitle(g).includes(g.edition) ? "" : g.edition, (g.released || "").slice(0, 4)].filter(Boolean).join(" · "))}</span></span></a>`; };
    box.innerHTML = `<div class="htop"><h2 class="t">${esc(t("home.soon"))}</h2></div>
      <div class="hfams" role="radiogroup" aria-label="${esc(t("key.platform"))}">${opt("", t("filter.all"), plats.reduce((n, x) => n + x.games.length, 0))}${plats.map((x) => opt(x.p.id, shortPlatform(x.p), x.games.length, x.p.name)).join("")}</div>
      ${plats.filter((x) => !at || x.p.id === at).map((x) => `<h3 class="hplat">${esc(x.p.name)}</h3><div class="hsoon">${x.games.sort((a, b) => (a.released || "9").localeCompare(b.released || "9")).map(card).join("")}</div>`).join("")}`;
    box.querySelectorAll("[data-f]").forEach((b) => (b.onclick = () => { store("hub.home.platform", b.dataset.f); this.soon(b.dataset.f); box.querySelector(`[data-f="${b.dataset.f}"]`).focus(); }));
  },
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
      if (!r) return;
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
    ...all("allies", (GL.data.allies || []).filter(alKnown).map((a) => [alName(a), { b: "ally." + a.n }]).concat(alJobs().filter(alJobKnown).map((j) => [j.name, { b: "ally.j" + j.n }])), at("ally")),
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
