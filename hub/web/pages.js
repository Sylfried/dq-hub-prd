// The settings of the hub (#/settings/<section>): appearance (the language of the hub, the themes and the Custom one's
// settings, the help for the eyes
// and the hands there), controls, folders, pictures and videos (downloaded from the catalogue's links), programs, updates.
"use strict";

const openBtn = (path, label) => `<button type="button" class="btn small" data-open="${esc(path)}">${esc(label || t("open.folder"))}</button>`;
function bindOpen() { $("view").querySelectorAll("[data-open]").forEach((b) => (b.onclick = () => api("open_folder", { path: b.dataset.open }))); }
// A theme or an element of the look being applied (Sylfried, 2026-12-07): a small wheel on its choice (after .15 s, as the
// jukebox's: nothing when it is at once), on its new button once the page is drawn again, until the page shows the look
// with its fonts; `done(button)` ends it.
function lookWait(el) {
  const t0 = performance.now();
  const wheel = (b) => {
    if (!b) return;
    const ms = performance.now() - t0, w = document.createElement("span");
    w.className = "jspin lkspin"; w.setAttribute("aria-hidden", "true");
    w.style.animationDelay = `${-ms}ms, ${150 - ms}ms`;              // (the same turn and the same fade, not again from the start)
    b.classList.add("lkwait"); b.append(w);
  };
  wheel(el);
  return async (b) => {
    if (b && !b.querySelector(".lkspin")) wheel(b);
    const sheets = [...document.querySelectorAll("link[data-fonts]")].filter((l) => !l.sheet)
      .map((l) => new Promise((ok) => { l.addEventListener("load", ok, { once: true }); l.addEventListener("error", ok, { once: true }); }));
    await Promise.race([Promise.all(sheets), new Promise((ok) => setTimeout(ok, 3000))]);
    await uiFonts();
    await new Promise((ok) => requestAnimationFrame(() => requestAnimationFrame(ok)));
    const ms = performance.now() - t0;
    if (ms > 150 && ms < 600) await new Promise((ok) => setTimeout(ok, 600 - ms));   // (once shown, long enough to be seen)
    document.querySelectorAll(".lkspin").forEach((w) => { w.parentElement.classList.remove("lkwait"); w.remove(); });
  };
}

// The glyphs of each gamepad (as theme.css draws them), for the controls table.
const GLYPHS = {
  xbox: { A: "A", B: "B", X: "X", Y: "Y", LB: "LB", RB: "RB", LT: "LT", RT: "RT", START: "≡", SELECT: "⧉", RS: "RS" },
  ps: { A: "✕", B: "○", X: "□", Y: "△", LB: "L1", RB: "R1", LT: "L2", RT: "R2", START: "OPTIONS", SELECT: "CREATE", RS: "R3" },
  switch: { A: "A", B: "B", X: "X", Y: "Y", LB: "L", RB: "R", LT: "ZL", RT: "ZR", START: "+", SELECT: "−", RS: "RS" },
};

APP.views.settings = {
  sections: ["appearance", "controls", "folders", "media", "programs", "updates"],
  async show(args) {
    this.section = this.sections.includes(args[0]) ? args[0] : "appearance";
    APP.system = APP.system || await api("system");
    if (this.section === "media") this.md = await api("media");
    if (APP.views[APP.current] !== this) return;              // (another page was opened meanwhile: it stays)
    this.render();
  },
  render() {
    const s = APP.settings, sec = this.section;
    // (its sections as tabs in its header, 2026-12-02, as the library's and the translator's)
    const nav = this.sections.map((x) => `<a href="#/settings/${x}" class="stab" role="tab" aria-selected="${x === sec}">${esc(t("set." + x))}</a>`).join("");
    const opt = (group, value, label, on, extra) => `<button type="button" role="radio" class="opt" aria-checked="${on}" data-set="${group}" data-value="${value}">${extra || ""}${esc(label)}</button>`;
    let m = "";
    if (sec === "appearance") {
      // the language of the hub: a list, as the games' (how far each is translated, in the list; English: the original one)
      const cur = APP.languages.find((l) => l.code === LANG) || APP.languages[0];
      m += `<section class="sblock"><h2 class="lbl">${esc(t("set.language"))}</h2><div class="row-wrap langpick">
        <button type="button" class="btn dd langdd" id="hub-lang"><span class="strong">${esc(cur.name)}</span>${pctTag(cur.code === "en-us" ? 100 : cur.percent || 0)}<span class="caret">▾</span></button></div></section>`;
      // the themes first (Sylfried, 2026-12-05), each shown as it is (a preview is a small .dq of it); a theme chooses every
      // element under them at once, each of them then changed as the player likes (2026-12-07: "Custom", the player's own).
      // The elements (his review of 2026-12-07): grouped by what they change, their choices on the left, one preview on the
      // right, the look with the choice under the pointer (or in focus); a click applies it.
      const row = (label, html) => `<div class="lkrow"><span class="strong">${esc(label)}</span>${html}</div>`;
      const mine = lookValues(s, ""), attrs = (look) => Object.entries(look).map(([k, v]) => (v ? ` data-${k}="${v === true ? 1 : esc(v)}"` : "")).join("");
      const with_ = (over) => attrs(lookOf({ ...mine, ...over }, ""));
      const seg = (group, list) => `<span class="seg" role="radiogroup">${list.map(([v, label]) => `<button type="button" role="radio" aria-pressed="${s[group] === v}" aria-checked="${s[group] === v}" data-set="${group}" data-value="${v}">${esc(label)}</button>`).join("")}</span>`;
      const swatch = (group, id, label, cls, over) => `<button type="button" role="radio" class="swatchbtn" aria-checked="${s[group] === id}" data-set="${group}" data-value="${id}" title="${esc(label)}" aria-label="${esc(label)}"${
        group === "ground" && s[group] === id && s.invert === "on" ? " data-inverted" : ""}><span class="dq swatch${cls}"${with_({ ...over, [group]: id })}></span></button>`;
      // a background's or a colour's name as it shows in the mode chosen (his review: no "Black" for a white background)
      const shownName = (prefix, id) => { const k = `${prefix}${id}.${shownMode(mine.mode)}`; return t(k) !== k ? t(k) : t(prefix + id); };
      const swatches = (group, prefix, cls = "", over = {}) => `<div class="swatches" role="radiogroup">${LOOKS.options[group].map((id) => swatch(group, id, shownName(prefix, id), cls, { anim: "aucune", invert: "off", ...over })).join("")}</div>`;
      const chips = (group, prefix) => `<div class="lkchips" role="radiogroup">${LOOKS.options[group].map((id) => `<button type="button" role="radio" class="opt lkchip" aria-checked="${s[group] === id}" data-set="${group}" data-value="${id}">${esc(t(prefix + id))}</button>`).join("")}</div>`;
      const fontName = (kind, id) => (kind === "fonts" && id === "lisible" ? t("f.lisible.n") : kind === "titles" && id === "texte" ? t("title.texte") : LOOKS[kind][id][0]);
      const fontOpts = (group, kind) => `<div class="lkchips" role="radiogroup">${LOOKS.options[group].map((id) => `<button type="button" role="radio" class="opt lkchip font-opt" aria-checked="${s[group] === id}" data-set="${group}" data-value="${id}"${
        kind === "fonts" && t("f." + id) !== "f." + id ? ` title="${esc(t("f." + id))}"` : ""}><span style="font-family:${esc(LOOKS[kind][id][1])}">${esc(fontName(kind, id))}</span></button>`).join("")}</div>`;
      const onOff = (group, label) => `<button type="button" role="switch" class="switch" aria-checked="${s[group] === "on"}" data-set="${group}" data-value="${s[group] === "on" ? "off" : "on"}" aria-label="${esc(label)}"><span></span></button>`;
      [...Object.values(LOOKS.fonts), ...Object.values(LOOKS.titles)].forEach((f) => fontLink(f[2]));
      const thName = (id) => (id === "defaut" ? t("th.none") : id === "fenetres-classiques" ? t("th.dw") : t("th." + id));
      const thDesc = (id) => (id === "defaut" ? t("th.none.d") : id === "fenetres-classiques" ? t("th.dw.d") : t("th." + id + ".d"));
      m += `<section class="sblock"><h2 class="lbl">${esc(t("th.group.windows"))}</h2><div class="themes" role="radiogroup" aria-label="${esc(t("th.group.windows"))}">` +
        THEMES.map((id) => `<button type="button" role="radio" class="theme-card" aria-checked="${s.theme === id}" data-set="theme" data-value="${id}">
          <span class="dq thprev"${attrs(lookOf(lookValues(s, id), id))} aria-hidden="true"><span class="panel thpanel"><span class="t">${esc(t("nav.library"))}</span><span class="cur">▶</span><span class="btn btn-a small">${esc(t("play"))}</span></span></span>
          <span class="strong">${esc(thName(id))}</span><span class="muted small">${esc(thDesc(id))}</span></button>`).join("") +
        `</div><label class="check"><input type="checkbox" id="follow" ${s.follow_game ? "checked" : ""}><span>${esc(t("follow"))}</span></label>
        <div class="acts"><button type="button" class="btn small" id="look-reset">${esc(t("look.reset"))}</button></div></section>`;
      const group = (label, rows) => `<section class="lkgroup"><h2 class="lbl">${esc(label)}</h2>${rows}</section>`;
      // the preview: a small hub with every part the look changes
      const preview = `<div class="dq lkpv" id="lkpv"${with_({})} aria-hidden="true">
        <div class="pvside"><span class="pvlogo"></span>
          ${["nav.library", "nav.studio", "nav.translation", "nav.settings"].map((k, i) => `<span class="pvnav${i ? "" : " on"}">${esc(t(k))}</span>`).join("")}</div>
        <div class="pvmain">
          <span class="t pvtitle">${esc(t("nav.library"))}</span>
          <div class="pvtabs"><span class="stab" aria-selected="true">${esc(t("play"))}</span><span class="stab">${esc(t("gl.achievements"))}</span><span class="stab">${esc(t("gl.glossary"))}</span></div>
          <div class="panel pvwin">
            <span class="t pvwt">Dragon Quest</span>
            <p class="pvtext">${esc(t("look.sample"))}</p>
            <div class="pvlist"><span class="opt" aria-checked="true"><span class="cur">▶</span>${esc(t("play"))}</span><span class="opt"><span class="cur pvoff">▶</span>${esc(t("nav.settings"))}</span></div>
            <div class="pvbtns"><span class="btn btn-a">${esc(t("play"))}</span><span class="btn">${esc(t("close"))}</span></div>
          </div>
        </div></div>`;
      m += `<div class="lkgrid"><div class="lkopts" id="lkopts">` +
        group(t("look.colours"), row(t("mode"), seg("mode", [["clair", t("light")], ["sombre", t("dark")], ["systeme", t("look.mode.system")]]))
          + row(t("ground"), swatches("ground", "gr.", " gr", { pattern: "aucun" })) + row(t("colour"), swatches("accent", "ac.", " acc")))
        + group(t("look.screen"), row(t("look.pattern"), swatches("pattern", "pat.", " pat")) + row(t("look.anim"), chips("anim", "anim.")))
        + group(t("look.windows"), row(t("look.frame"), chips("frame", "fr.")) + row(t("look.corners"), chips("corners", "co."))
          + row(t("look.lines"), chips("lines", "li.")) + row(t("look.shadow"), onOff("shadow", t("look.shadow"))))
        + group(t("look.controls"), row(t("look.button"), chips("button", "bt.")) + row(t("look.select"), chips("select", "sel."))
          + row(t("look.cursor"), onOff("cursor", t("look.cursor"))))
        + group(t("look.fonts"), row(t("font"), fontOpts("font", "fonts")) + row(t("look.title"), fontOpts("title", "titles"))
          + row(t("look.case"), seg("case", [["normale", t("case.normale")], ["capitales", t("case.capitales")]]))
          + row(t("look.ui"), seg("ui", [["texte", t("ui.texte")], ["titres", t("look.title")]])))
        + `</div><div class="lkside">${preview}</div></div>`;
      // the help for the eyes and the hands (his request: high contrast, a mode for the visually impaired with Windows' dictation)
      // (his request, 2026-12-07: less height) side by side, each its name, what it does under it, its control on the right
      const item = (label, html, desc) => `<div class="a11yitem"><span class="srowl"><span class="strong">${esc(label)}</span>${desc ? `<span class="muted small">${esc(desc)}</span>` : ""}</span>${html}</div>`;
      const flag = (k, label, desc) => item(label, `<button type="button" role="switch" class="switch" aria-checked="${!!s[k]}" data-flag="${k}" aria-label="${esc(label)}"><span></span></button>`, desc);
      m += `<section class="sblock"><h2 class="lbl">${esc(t("set.access"))}</h2><div class="a11ygrid">
        ${item(t("text.size"), seg("scale", [["m", "100 %"], ["l", "115 %"], ["xl", "130 %"]]))}
        ${flag("contrast", t("a11y.contrast"), t("a11y.contrast.d"))}${flag("reduce_motion", t("anim.reduce"))}${flag("focus_ring", t("a11y.focus"), t("a11y.focus.d"))}
        ${flag("box_fixed", t("box.fixed"))}${flag("achievement_cards", t("ach.cards"), t("ach.cards.d"))}${flag("speak", t("a11y.speak"), t("a11y.speak.d"))}
        ${APP.system.os === "win32" ? flag("dictation", t("a11y.dictation"), t("a11y.dictation.d")) + item(t("a11y.narrator"), `<button type="button" class="btn small" id="narrator">${esc(t("a11y.narrator.start"))}</button>`, t("a11y.narrator.d")) : ""}</div></section>`;
    } else if (sec === "controls") {
      const rows = [["ctl.confirm", "A", t("keys.enter")], ["ctl.back", "B", t("keys.escape")], ["ctl.second", "X", ""], ["ctl.third", "Y", ""], ["ctl.platform", "LB", t("keys.pages")],
                    ["ctl.game", "LT", ""], ["ctl.saves", "START", ""], ["ctl.select", "SELECT", ""], ["ctl.box", "RS", ""], ["ctl.move", "", t("keys.arrows")], ["ctl.save", "", "Ctrl + " + t("keys.enter")],
                    ["ctl.undo", "", "Ctrl + Z / Ctrl + Y"], ["edit.toggle", "", "F4"], ["debug.title", "", "F1"], ["ctl.jukebox", "X", "K / " + t("keys.space")],
                    ["ctl.media.seek10", "", "J / L"], ["ctl.media.seek5", "", "← / →"], ["ctl.media.volume", "", "↓ / ↑"], ["ctl.media.mute", "", "M"], ["ctl.media.restart", "", "R"],
                    ["ctl.media.step", "", `${t("keys.shift")} + P / ${t("keys.shift")} + N`], ["ctl.media.speed", "", "< / >"], ["ctl.media.jump", "", `0–9, ${t("keys.home")} / ${t("keys.end")}`]];
      const g = (type, k) => k === "LB" ? `<span class="glyph">${GLYPHS[type].LB}</span><span class="glyph">${GLYPHS[type].RB}</span>` : k === "LT" ? `<span class="glyph">${GLYPHS[type].LT}</span><span class="glyph">${GLYPHS[type].RT}</span>` : k ? `<span class="glyph">${GLYPHS[type][k]}</span>` : "";
      m += `<p class="muted intro">${esc(t("ctl.intro"))}</p><table class="simple keys"><thead><tr><th>${esc(t("ctl.action"))}</th><th>Xbox</th><th>PlayStation</th><th>Switch</th><th>${esc(t("ctl.keys"))}</th></tr></thead><tbody>` +
        rows.map(([a, k, kb]) => `<tr><td>${esc(t(a))}</td><td>${g("xbox", k) || (a === "ctl.move" ? esc(t("keys.stick")) : "")}</td><td>${g("ps", k) || (a === "ctl.move" ? esc(t("keys.stick")) : "")}</td><td>${g("switch", k) || (a === "ctl.move" ? esc(t("keys.stick")) : "")}</td><td>${esc(kb)}</td></tr>`).join("") + `</tbody></table>`;
    } else if (sec === "folders") {
      const d = APP.system.data, j = (x) => d + (d.includes("\\") ? "\\" : "/") + x;      // (the system's own separator: C:\...\data\games)
      m += `<table class="simple">` + [["folders.data", d], ["folders.games", j("games")], ["folders.saves", j("saves")], ["folders.artwork", j("artwork")], ["folders.exports", j("exports")],
        ["folders.packs", j("language-packs")], ["folders.programs", j("programs")]]
        .map(([k, p]) => `<tr><td class="strong">${esc(t(k))}</td><td class="muted small">${esc(p)}</td><td>${openBtn(p)}</td></tr>`).join("") + `</table>`;
    } else if (sec === "media") {
      m += this.mediaHtml();
    } else if (sec === "programs") {
      const y = APP.system;
      m += `<table class="simple"><tr><td class="strong">${esc(t("prog.python"))}</td><td>${esc(y.python)}</td></tr>
        <tr><td class="strong">${esc(t("prog.window"))}</td><td>${esc(y.window ? t("prog.ok") : t("prog.window.no"))}</td></tr>
        <tr><td class="strong">${esc(t("prog.webview2"))}</td><td>${esc(y.webview2 || t("prog.missing"))}</td></tr></table>
        <h2 class="lbl section">${esc(t("prog.phone.title"))}</h2><div id="progs" class="muted small">${esc(t("phone.reading"))}</div>`;
    } else if (sec === "updates") {
      m += `<p class="strong">${esc(t("upd.version", { v: APP.system.version }))}</p><p class="muted">${esc(t("upd.text"))}</p>`;
    }
    const again = this.shown === sec && document.querySelector("#view .settings");
    const scroll = again ? document.querySelector("#view .smain").scrollTop : 0;
    const first = !document.querySelector("#view .settings");
    $("view").innerHTML = `<div class="page settings"><header class="ghead"><div class="ghtop"><h1 class="t page-title">${esc(t("nav.settings"))}</h1></div>
      <nav class="stabs-in snavs" role="tablist" data-t-label="nav.settings"><span class="marker"></span>${nav}</nav></header><div class="smain">${m}</div></div>`;
    placeMarker(document.querySelector(".snavs"), document.querySelector(".snavs .stab[aria-selected=true]"), "x", first);
    if (again) document.querySelector("#view .smain").scrollTop = scroll;
    else if (!first) animateIn(document.querySelector("#view .smain"), Math.sign(this.sections.indexOf(sec) - this.sections.indexOf(this.shown)) || 0);
    this.shown = sec;
    bindOpen();
    $("view").querySelectorAll("[data-set]").forEach((b) => (b.onclick = async () => {
      const k = b.dataset.set;
      let v = b.dataset.value;
      const find = () => document.querySelector(`[data-set="${k}"][data-value="${v}"], [data-set="${k}"][role=switch]`);
      let done = null;
      try {
        if (k === "ground" && APP.settings.ground === v) {
          const sw = b.querySelector(".swatch"), on = APP.settings.invert === "on";
          if (sw.animate) await sw.animate([{ transform: `rotate(${on ? 180 : 0}deg)` }, { transform: `rotate(${on ? 360 : 180}deg)` }], { duration: 450, easing: "ease-in-out", fill: "forwards" }).finished.catch(() => {});   // (held at its end until the page is drawn again)
          done = lookWait(b);
          const own = { ...lookValues(APP.settings, ""), invert: on ? "off" : "on" };
          await saveSettings({ ...own, theme: "defaut", custom: own }); this.render(); return;
        }
        // a theme: each element as it chooses (Custom: the player's own); an element: the player's own look from now on
        if (k === "theme" || LOOKS.elements.includes(k)) done = lookWait(b);
        if (k === "theme") await saveSettings({ theme: v, ...lookValues(APP.settings, v) });
        else if (LOOKS.elements.includes(k)) {             // (another background: its colours in their own order)
          const own = { ...lookValues(APP.settings, ""), [k]: v, ...(k === "ground" ? { invert: "off" } : {}) };
          await saveSettings({ ...own, theme: "defaut", custom: own });
        }
        else await saveSettings({ [k]: v });
        this.render();
        const again = find(); if (again) again.focus({ preventScroll: true });
      } finally { if (done) done(find()); }
    }));
    if ($("follow")) $("follow").onchange = async () => { await saveSettings({ follow_game: $("follow").checked }); };
    const pv = $("lkpv");
    if (pv) {
      const base = lookOf(lookValues(APP.settings, ""), "");
      const show = (k, v) => {                               // (the look with this choice)
        setLook(pv, k ? lookOf({ ...lookValues(APP.settings, ""), [k]: v }, "") : base);
        if (k === "font" || k === "title") themeFonts({ font: k === "font" ? v : base.font, title: k === "title" ? v : base.title });
      };
      $("lkopts").querySelectorAll("[data-set]").forEach((b) => {
        b.onmouseenter = b.onfocus = () => show(b.dataset.set, b.dataset.value);
      });
      $("lkopts").onmouseleave = () => show(null);
      $("lkopts").addEventListener("focusout", (ev) => { if (!$("lkopts").contains(ev.relatedTarget)) show(null); });
    }
    // every element of the look back to the hub's default one, Custom too (Sylfried, 2026-12-07), once the player agrees
    if ($("look-reset")) $("look-reset").onclick = () => {
      const box = modal(`<h2 class="t h2">${esc(t("look.reset"))}</h2><p>${esc(t("look.reset.ask"))}</p>`, "ask");
      const close = box.querySelector("[data-close]"), ok = document.createElement("button");
      ok.type = "button"; ok.className = "btn btn-a"; ok.innerHTML = key("A") + esc(t("look.reset.do"));
      close.innerHTML = key("B") + esc(t("cancel"));
      close.after(ok); ok.focus();
      ok.onclick = async () => {
        box.remove();
        const done = lookWait($("look-reset"));
        try {
          await saveSettings({ ...LOOKS.presets.defaut, theme: "defaut", custom: { ...LOOKS.presets.defaut } });
          this.render();
        } finally { done($("look-reset")); }
      };
    };
    $("view").querySelectorAll("[data-flag]").forEach((b) => (b.onclick = async () => {
      await saveSettings({ [b.dataset.flag]: b.getAttribute("aria-checked") !== "true" });
      this.render();
      const again = document.querySelector(`[data-flag="${b.dataset.flag}"]`); if (again) again.focus();
    }));
    if ($("narrator")) $("narrator").onclick = () => api("windows_assist", { what: "narrator" });
    if ($("hub-lang")) $("hub-lang").onclick = () => dropdown($("hub-lang"),
      APP.languages.map((l) => { const p = l.code === "en-us" ? 100 : l.percent || 0; return { value: l.code, label: l.name, sub: p + " %", subCls: pctCls(p) }; }), LANG,
      async (code) => { await saveSettings({ language: code }); await setLanguage(code); this.render(); $("hub-lang").focus(); });
    if ($("progs")) this.programs();
    if (sec === "media") this.mediaBind();
  },
  // Pictures and videos (Sylfried, 2026-12-03): the catalogue's links downloaded for everything, a platform, a group of
  // games, a game, a part of every game (all the logos) or one part of one game; the hub's files deleted, the player's
  // never touched; "Refresh" reads the folders again (files put there by hand).
  mf: { platform: "", group: "", part: "" },
  mediaParts: ["net", "cover", "logo", "icon", "videos", "screens"],
  partName: (x) => (x === "videos" ? t("media.videos") : x === "screens" ? t("media.screens") : t("art." + x)),
  mediaGroup: (series) => (SIDE_MAIN.includes(series) ? "main" : SIDE_FAMILIES.find(([, re]) => re.test(series))[0]),
  // the rows and columns the filters keep: [{p, games}], the game parts shown, the platforms' logos shown
  mediaScope() {
    const f = this.mf, cols = f.part === "plogo" ? [] : f.part ? [f.part] : this.mediaParts;
    const rows = this.md.platforms.filter((p) => !f.platform || p.id === f.platform)
      .map((p) => ({ p, games: f.part === "plogo" ? [] : p.games.filter((g) => !f.group || this.mediaGroup(g.series) === f.group) }))
      .filter((r) => r.games.length || (!f.group && (!f.part || f.part === "plogo")));
    return { rows, cols, plogo: !f.group && (!f.part || f.part === "plogo") };
  },
  // [[key, part], cell] of a choice: everything kept (no argument), a platform's row, a game's row, a column, one cell
  mediaItems(sel) {
    const { rows, cols, plogo } = this.mediaScope(), out = [];
    const want = (row, platRow, col, cell) => !sel || sel.row === row || sel.row === platRow || sel.col === col || (!!cell && sel.cell === cell);
    for (const { p, games } of rows) {
      if (plogo && want("platforms/" + p.id, "p:" + p.id, "plogo")) out.push([["platforms/" + p.id, "logo"], p.logo]);
      for (const g of games) for (const c of cols) if (want(g.key, "p:" + p.id, c, g.key + "|" + c)) out.push([[g.key, c], g.parts[c]]);
    }
    return out;
  },
  mediaSum: (list) => list.reduce((s, [, c]) => ({ offer: s.offer + c.offer, hub: s.hub + c.hub, yours: s.yours + c.yours, missing: s.missing + c.missing }), { offer: 0, hub: 0, yours: 0, missing: 0 }),
  mediaCell(c) {
    const n = (k, glyph) => (c[k] ? glyph + (c[k] > 1 ? c[k] : "") : "");
    return { text: [n("hub", "✓"), n("yours", "●"), n("missing", "↓")].filter(Boolean).join(" ") || "—", title: t("media.cell", c) };
  },
  mediaHtml() {
    if (!this.md) return "";
    const f = this.mf, { rows, cols, plogo } = this.mediaScope(), sum = this.mediaSum(this.mediaItems());
    const name = { platform: f.platform ? this.md.platforms.find((p) => p.id === f.platform).name : t("filter.all"),
      group: !f.group ? t("filter.all") : f.group === "main" ? t("side.main") : t("side.fam." + f.group),
      part: !f.part ? t("filter.all") : f.part === "plogo" ? t("media.plogos") : this.partName(f.part) };
    const dd = (k, label) => `<button type="button" class="btn dd" data-mf="${k}"><span class="muted small">${esc(label)}</span><span class="strong">${esc(name[k])}</span><span class="caret">▾</span></button>`;
    const cell = (sel, c) => { const x = this.mediaCell(c); return `<button type="button" class="mcell" data-sel='${esc(JSON.stringify(sel))}' title="${esc(x.title)}" aria-label="${esc(x.title)}">${esc(x.text)}</button>`; };
    const head = (c) => this.partName(c);
    const srcName = (id) => (id === "hub" ? t("media.source.hub") : this.md.accounts.find((a) => a.id === id).name);
    const partNames = (parts) => parts.map((x) => this.partName(x)).join(", ");
    const row = (label, html, desc) => `<div class="srow"><span class="srowl"><span class="strong">${esc(label)}</span>${desc ? `<span class="muted small">${esc(desc)}</span>` : ""}</span>${html}</div>`;
    let h = `<section class="sblock"><h2 class="lbl">${esc(t("media.sources"))}</h2>
      ${row(t("media.source"), `<button type="button" class="btn dd" id="m-source"><span class="strong">${esc(srcName(this.md.source))}</span><span class="caret">▾</span></button>`, t("media.source.d"))}
      ${row(t("media.fallback"), `<button type="button" role="switch" class="switch" id="m-fallback" aria-checked="${!!this.md.fallback}" aria-label="${esc(t("media.fallback"))}"><span></span></button>`)}
      <h2 class="lbl">${esc(t("media.accounts"))}</h2><p class="muted small">${esc(t("media.secure"))}</p>` +
      this.md.accounts.map((a) => row(a.name, `<span class="acts"><span class="${a.ready ? "" : "muted "}small">${esc(t(a.ready ? "media.ready" : "media.notready"))}</span>
        <button type="button" class="btn small" data-acc="${a.id}">${esc(t(a.ready ? "media.edit" : "media.connect"))}</button>
        ${a.ready ? `<button type="button" class="btn small" data-acc-test="${a.id}">${esc(t("media.test"))}</button><button type="button" class="btn small" data-acc-forget="${a.id}">${esc(t("media.forget"))}</button>` : ""}</span>`,
        t("media.gives", { parts: partNames(a.parts) }) + " " + t("media.note." + a.id))).join("") +
      (this.md.ffmpeg ? "" : row(t("media.ffmpeg"), `<button type="button" class="btn small" id="m-ffmpeg">${esc(t("media.ffmpeg.get"))}</button>`, t("media.ffmpeg.d"))) +
      (this.md.unshown ? row(t("media.unshown", { n: this.md.unshown }), `<button type="button" class="btn small" id="m-convert">${esc(t("media.convert"))}</button>`, t("media.unshown.d")) : "") +
      `</section><section class="sblock"><h2 class="lbl">${esc(t("media.files"))}</h2><p class="muted intro">${esc(t("media.intro"))}</p>
      <div class="row-wrap mfilters">${dd("platform", t("key.platform"))}${dd("group", t("media.group"))}${dd("part", t("media.part"))}
        <span class="acts"><button type="button" class="btn btn-a" id="m-get">${esc(t("media.get"))}</button><button type="button" class="btn" id="m-del">${esc(t("art.delete"))}</button>
        <button type="button" class="btn" id="m-refresh">${esc(t("refresh"))}</button></span></div>
      <p class="muted small">${esc(t("media.sum", sum))}${sum.offer ? "" : " " + esc(t("media.none"))}</p>
      <table class="simple mtable"><thead><tr><th>${esc(t("media.game"))}</th>${plogo ? `<th><button type="button" class="mhead" data-sel='{"col":"plogo"}'>${esc(t("media.plogo"))}</button></th>` : ""}${
        cols.map((c) => `<th><button type="button" class="mhead" data-sel='{"col":"${c}"}'>${esc(head(c))}</button></th>`).join("")}</tr></thead><tbody>`;
    for (const { p, games } of rows) {
      h += `<tr class="mplat"><th><button type="button" class="mhead strong" data-sel='${esc(JSON.stringify({ row: "p:" + p.id }))}'>${esc(p.name)}</button></th>${plogo ? `<td>${cell({ row: "platforms/" + p.id }, p.logo)}</td>` : ""}${cols.map(() => "<td></td>").join("")}</tr>`;
      for (const g of games) h += `<tr><th><button type="button" class="mhead" data-sel='${esc(JSON.stringify({ row: g.key }))}'>${esc(g.title)}${g.edition ? ` <span class="muted small">${esc(g.edition)}</span>` : ""}</button></th>${plogo ? "<td></td>" : ""}${
        cols.map((c) => `<td>${cell({ cell: g.key + "|" + c }, g.parts[c])}</td>`).join("")}</tr>`;
    }
    return h + `</tbody></table></section>`;
  },
  mediaBind() {
    const fams = [...new Set(this.md.platforms.flatMap((p) => p.games.map((g) => this.mediaGroup(g.series))))];
    const lists = {
      platform: [{ value: "", label: t("filter.all") }, ...this.md.platforms.map((p) => ({ value: p.id, label: p.name }))],
      group: [{ value: "", label: t("filter.all") }, ...["main", ...SIDE_FAMILIES.map(([x]) => x)].filter((x) => fams.includes(x)).map((x) => ({ value: x, label: x === "main" ? t("side.main") : t("side.fam." + x) }))],
      part: [{ value: "", label: t("filter.all") }, ...this.mediaParts.map((x) => ({ value: x, label: this.partName(x) })), { value: "plogo", label: t("media.plogos") }],
    };
    $("view").querySelectorAll("[data-mf]").forEach((b) => (b.onclick = () => dropdown(b, lists[b.dataset.mf], this.mf[b.dataset.mf], (v) => {
      this.mf[b.dataset.mf] = v; this.render(); const again = document.querySelector(`[data-mf="${b.dataset.mf}"]`); if (again) again.focus();
    })));
    $("view").querySelectorAll("[data-sel]").forEach((b) => (b.onclick = () => this.mediaMenu(b, JSON.parse(b.dataset.sel))));
    $("m-get").onclick = () => this.mediaRun("get", this.mediaItems());
    $("m-del").onclick = () => this.mediaRun("del", this.mediaItems());
    $("m-refresh").onclick = () => busy($("m-refresh"), this.mediaReload());
    $("m-source").onclick = () => dropdown($("m-source"), [{ value: "hub", label: t("media.source.hub") }, ...this.md.accounts.map((a) => ({ value: a.id, label: a.name, sub: a.ready ? "" : t("media.notready") }))],
      this.md.source, async (v) => { await saveSettings({ media_source: v }); await this.mediaReload(); $("m-source").focus(); });
    $("m-fallback").onclick = async () => { await saveSettings({ media_fallback: !this.md.fallback }); await this.mediaReload(); $("m-fallback").focus(); };
    $("view").querySelectorAll("[data-acc]").forEach((b) => (b.onclick = () => this.mediaAccount(this.md.accounts.find((a) => a.id === b.dataset.acc))));
    $("view").querySelectorAll("[data-acc-test]").forEach((b) => (b.onclick = () => busy(b, (async () => {
      const r = await api("media_test", { id: b.dataset.accTest });
      toast(r.ok ? t("media.test.ok") + (r.message ? " (" + r.message + ")" : "") : t("media.test.bad", { e: r.message }), !r.ok);
    })())));
    $("view").querySelectorAll("[data-acc-forget]").forEach((b) => (b.onclick = async () => {
      const a = this.md.accounts.find((x) => x.id === b.dataset.accForget);
      if (!confirm(t("media.forget.confirm", { name: a.name }))) return;
      await api("media_forget", { id: a.id }); await this.mediaReload();
    }));
    if ($("m-ffmpeg")) $("m-ffmpeg").onclick = async () => { try { await runJob("ffmpeg", {}, "ffmpeg"); } catch (e) { /* shown in the task window */ } await this.mediaReload(); };
    if ($("m-convert")) $("m-convert").onclick = async () => { try { await runJob("media_convert", {}, t("media.convert")); } catch (e) { /* shown in the task window */ } await this.mediaReload(); };
  },
  // a scraper's account: its fields (a secret saved shows only that it is; left empty, it stays), where to get them
  mediaAccount(a) {
    const box = modal(`<div class="t h2">${esc(a.name)}</div><p class="muted small">${esc(t("media.note." + a.id))} ${esc(t("media.secure"))}</p>
      <form class="stack" id="acc-form" autocomplete="off">${a.fields.map((f) => `<label class="field-row"><span>${esc(t("media.f." + f.key))}</span>
        <input name="${f.key}" type="${f.secret ? "password" : "text"}" value="${esc(f.value)}" placeholder="${f.secret && f.set ? esc(t("media.saved")) : ""}" autocomplete="off" spellcheck="false"></label>`).join("")}</form>
      <div class="acts"><button type="button" class="btn btn-a" id="acc-save" data-first>${esc(t("media.save"))}</button><button type="button" class="btn" id="acc-site">${esc(t("media.site"))}</button></div>`);
    box.querySelector("#acc-site").onclick = () => api("media_site", { id: a.id });
    box.querySelector("#acc-save").onclick = async () => {
      const values = Object.fromEntries([...box.querySelectorAll("input")].map((i) => [i.name, i.value]));
      await api("media_account", { id: a.id, values });
      box.remove();
      await this.mediaReload();
      toast(t("media.saved.ok"));
    };
  },
  // what can be done with a choice, in a list under it
  mediaMenu(anchor, sel) {
    const list = this.mediaItems(sel), s = this.mediaSum(list), items = [];
    if (s.missing) items.push({ value: "get", label: t("media.get"), sub: String(s.missing) });
    if (s.hub) items.push({ value: "again", label: t("media.again"), sub: String(s.hub) }, { value: "del", label: t("art.delete"), sub: String(s.hub) });
    if (!items.length) { toast(t("media.nothing")); return; }
    dropdown(anchor, items, null, (v) => this.mediaRun(v, list));
  },
  async mediaRun(what, list) {
    const s = this.mediaSum(list), items = list.map(([x]) => x);
    if (what === "del") {
      if (!s.hub) { toast(t("media.nothing")); return; }
      if (!confirm(t("media.del.confirm", { n: s.hub }))) return;
      toast(t("media.deleted", { n: await api("media_delete", { items }) }));
    } else {
      if (!(what === "again" ? s.hub : s.missing)) { toast(t("media.nothing")); return; }
      try { await runJob("media_download", { items, again: what === "again" }, t("set.media")); } catch (e) { /* shown in the task window */ }
    }
    await this.mediaReload();
  },
  async mediaReload() {
    [this.md, SIDE.lib] = await Promise.all([api("media"), api("library")]);
    GL.lib = null;                                              // (the library's pictures read again when it opens)
    if (APP.views[APP.current] === this && this.section === "media") this.render();
  },
  async programs() {
    const p = await api("programs");
    if (!$("progs")) return;
    const row = (name, ok, where) => `<tr><td class="strong">${esc(name)}</td><td class="${ok ? "" : "bad"}">${esc(ok ? t("prog.ok") : t("prog.missing"))}</td><td class="muted small">${esc(where || "")}</td></tr>`;
    let h = `<table class="simple">${p.phone.map((x) => row(x.name, x.ok, x.where)).join("")}${row(t("prog.title"), p.title, "")}${row(t("prog.ffmpeg"), !!p.ffmpeg, p.ffmpeg)}</table><div class="acts">`;
    if (p.phone.some((x) => !x.ok)) h += `<button type="button" class="btn btn-a" data-job="programs">${esc(t("phone.download"))}</button>`;
    if (!p.title) h += `<button type="button" class="btn" data-job="title_modules">${esc(t("prog.title.install"))}</button>`;
    if (!p.ffmpeg) h += `<button type="button" class="btn" data-job="ffmpeg">${esc(t("media.ffmpeg.get"))}</button>`;
    h += `</div><p class="muted small">${esc(t("prog.phone"))}</p>`;
    $("progs").className = "stack"; $("progs").innerHTML = h;
    $("progs").querySelectorAll("[data-job]").forEach((b) => (b.onclick = async () => {
      try { await runJob(b.dataset.job, {}, b.textContent); } catch (e) { /* shown in the task window */ }
      this.programs();
    }));
  }
};
