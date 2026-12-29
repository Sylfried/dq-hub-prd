// The Tips tab: a list, the general tips by theme (hub/tips.py), then the minigames and the casino's games (hub/minigames.py), beside the one chosen: its tips, or where it is
// played (its place in the game, when its maps are read), its rules, what it pays and how often.
"use strict";

const MG_ICONS = {
  tip: "M9 18h6M10 21h4M12 3a6.500 6.500 0 0 0-4 11.600c.7.600 1 1.400 1 2.400h6c0-1 .300-1.800 1-2.400A6.500 6.500 0 0 0 12 3z",
  slots: "M4 5h13v14H4zM8.300 5v14M12.700 5v14M17 12h2.500V7M19.500 7a1.300 1.300 0 1 0 0-2.600 1.300 1.300 0 0 0 0 2.600z", poker: "M8 4h10a1.500 1.500 0 0 1 1.500 1.500v12M4.500 7.500h10a1.500 1.500 0 0 1 1.500 1.500v10a1.500 1.500 0 0 1-1.500 1.500h-10A1.500 1.500 0 0 1 3 19V9a1.500 1.500 0 0 1 1.500-1.500zM9.500 10.500l2.800 3.500-2.800 3.500-2.800-3.500z",
  arena: "M20 4 9.500 14.500M20 4l-1 4-8 8M4 4l10.500 10.500M4 4l1 4 8 8M6 12l6 6M18 12l-6 6M8.500 15.500 4 20M15.500 15.500 20 20", race: "M5 21V3M5 4h14l-3 4 3 4H5M8 4v8M11.500 4v8M15 4v8M5 8h11.500", tourney: "M8 4h8v5a4 4 0 0 1-8 0zM8 5H4.500a3.500 3.500 0 0 0 3.700 4.500M16 5h3.500a3.500 3.500 0 0 1-3.700 4.500M12 13v4M8.500 20h7M9.500 17h5",
  job: "M4 9l1.500-5h13L20 9M4 9v11.500h16V9M4 9a2.500 2.500 0 0 0 5 0 3 3 0 0 0 6 0 2.500 2.500 0 0 0 5 0M14.500 12.500 9 18M9 15.500l2.500 2.500", tnt: "M4 4h16v16H4zM8.500 8.500h.01M15.500 8.500h.01M12 12h.01M8.500 15.500h.01M15.500 15.500h.01", touch: "M12 4c2 2.700 7 5.500 7 10a4.500 4.500 0 0 1-4.500 4.500h-5A4.500 4.500 0 0 1 5 14c0-4.500 5-7.300 7-10zM9.500 13h.01M14.500 13h.01M10 15.500c1.300.8 2.700.8 4 0",
  tombola: "M12 4a7 7 0 1 0 0 14 7 7 0 0 0 0-14zM12 4v14M5 11h14M9 18l-2 3h10l-2-3M19 11h2.500", slimopolis: "M3 20h18M5 20V9M19 20V9M9.500 20v-7M14.500 20v-7M3.500 9h17L12 3.500z", contest: "M9 4 4 7l2 4 2-1v10h8V10l2 1 2-4-5-3a3 3 0 0 1-6 0z", curling: "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18zM12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8zM12 12h.01",
};
const MG_THEMES = {
  meet: "M12 21s-7-5.500-7-11a7 7 0 0 1 14 0c0 5.500-7 11-7 11zM12 7v4M12 13.500h.01", fight: "M20 4 9.500 14.500M20 4l-1 4-8 8M20 4l-4 1-8 8M6 12l6 6M8.500 15.500 4 20", grow: "M4 20h16M6 16l4-5 3 3 6-8M19 6h-4M19 6v4",
  travel: "M7 4c2 0 3 2 3 4.500S9 13 7 13s-3-2-3-4.500S5 4 7 4zM5 15.500h4a2 2 0 0 1-4 0zM17 8c2 0 3 2 3 4.500S19 17 17 17s-3-2-3-4.500S15 8 17 8zM15 19.500h4a2 2 0 0 1-4 0z",
  ally: "M12 4c2 2.700 7 5.500 7 10a4.500 4.500 0 0 1-4.500 5h-5A4.500 4.500 0 0 1 5 14c0-4.500 5-7.300 7-10zM10 13h.01M14 13h.01M10 16c1.300.800 2.700.800 4 0", job: "M9 7V5h6v2M4 7h16v12H4zM4 12h16M12 11v3",
  hero: "M12 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM5 21c0-4 3-7 7-7s7 3 7 7",
};
const mgHas = () => !!(GL.data && ((GL.data.tips || []).length || (GL.data.games || []).length));
const mgTip = (k, vars) => { const s = t("tip." + k, vars); return s[0].toUpperCase() + s.slice(1); };
// a place's name: DQ IV's maps' as their tab names them once explored, else the game's own
const mgPlace = (at) => (GL.data.maps4 ? (glPlaceSeen(at.map) ? m4Name(at.map) : GL_UNKNOWN) : at.name || GL_UNKNOWN);
const mgMonster = (n, name) => { const m = GL.data.models.find((x) => x.n === n && (x.kind === "monsters" || x.kind === "forms")); return !m || glMet(m) ? name || GL_UNKNOWN : GL_UNKNOWN; };      // (one not met yet: as in the bestiary)
const mgItem = (n, name) => { const i = GL.data.items && glItemOf(n); return i ? `<button type="button" class="mglink" data-n="${n}">${GL.data.icons ? glItemIcon(i.icon) : ""}<span>${esc(name || i.name)}</span></button>` : esc(name || GL_UNKNOWN); };
const mgNumber = (v) => v.toLocaleString(LANG);
function mgTable(head, rows, cls = "") {                      // (cells: HTML)
  return `<div class="mgwrap"><table class="mgtable ${cls}"><thead><tr>${head.map((h) => `<th scope="col">${esc(h)}</th>`).join("")}</tr></thead><tbody>${rows.map((r) => `<tr>${r.map((c) => `<td>${c}</td>`).join("")}</tr>`).join("")}</tbody></table></div>`;
}
const mgPart = (k, html) => (html ? `<section><h4 aria-level="3">${esc(t("mg.head." + k))}</h4>${html}</section>` : "");
const mgList = (keys, vars) => `<ul>${keys.flatMap((k) => t("mg." + k, vars).split("\n")).map((x) => `<li>${esc(x)}</li>`).join("")}</ul>`;
const mgEvery = (n) => esc(t("mg.col.every", { n: mgNumber(n) }));
// what a game has beside its rules: a table by thing
const MG_PARTS = {
  plates: (g) => mgPart("pays", g.plates.map((p) => `<img class="mgplate" src="/gallery/${GL.key}/plate.${p}.png" alt="" onload="this.style.width = this.naturalWidth * glSnap(Math.min(2, this.parentNode.clientWidth / this.naturalWidth)) + 'px'">`).join("")),
  machines: (g) => mgPart("machines", mgTable(["place", "token", "most", "back", "hit"].map((k) => t("mg.col." + k)), [...g.machines].sort((a, b) => b.back - a.back || a.cost - b.cost).map((m) =>
    [esc(mgPlace(g.at.find((x) => x.map === m.map) || m)) + (m.n > 1 ? ` <span class="muted">×${m.n}</span>` : ""), mgNumber(m.cost), mgNumber(m.most), `<b class="${m.back >= 100 ? "good" : ""}">${mgNumber(m.back)} %</b>`, mgEvery(m.hit)]), "num")),
  hands: (g) => mgPart("pays", mgTable([], g.hands.map(([name, pay]) => [esc(name), `<b>×${mgNumber(pay)}</b>`]), "num mghands")),
  fights: (g) => {
    const levels = [...new Set(g.fights.map((f) => f.lv))], range = (a, b) => (a === b ? mgNumber(a) : `${mgNumber(a)}-${mgNumber(b)}`);
    return mgPart("fights", levels.map((lv) => `<p class="small muted mgfrom">${esc(lv === "ch5" ? t("mg.from.ch5") : lv ? t("mg.from.lv", { n: lv }) : t("mg.from.0"))}</p><div class="mgfights">${
      g.fights.filter((f) => f.lv === lv).map((f) => `<dl>${f.m.map(([n, a, b, name]) => `<dt>${esc(mgMonster(n, name))}</dt><dd>${range(a, b)}</dd>`).join("")}</dl>`).join("")}</div>`).join(""));
  },
  foes: (g) => mgPart("fights", mgTable(["", ...["hp", "atk", "def"].map(glStatLabel), t("mg.col.does")], g.foes.map(([n, name, does]) => { const m = GL.data.models.find((x) => x.n === n), s = m && glMet(m) ? m.stats : {};
    return [esc(mgMonster(n, name)), ...["hp", "atk", "def"].map((k) => (s[k] != null ? mgNumber(s[k]) : GL_UNKNOWN)), m && glMet(m) ? esc([...new Set(does.map(ftName))].join(", ")) : GL_UNKNOWN]; }), "num mgdoes")),
  stock: (g) => mgPart("stock", mgTable(["item", "price", "pay", "seller", ""].map((k) => (k ? t("mg.col." + k) : "")), g.stock.map(([n, price, pay, first, sold, name]) => [mgItem(n, name), mgNumber(price), mgNumber(pay), esc(t("mg.one", { n: mgNumber(sold) })), first ? `<span class="muted">${esc(t("mg.stocked"))}</span>` : ""]), "num")),
  boards: (g) => mgPart("pays", mgTable([t("mg.col.place"), t("mg.col.rolls")], g.boards.map((b) => [esc(mgPlace(g.at.find((x) => x.map === b.map) || b)), mgNumber(b.rolls)]), "num")),
  draw: (g) => mgPart("prizes", mgTable([t("mg.col.prize"), t("mg.col.odds")], g.draw.map(([n, odds, name]) => [n ? mgItem(n, name) : `<span class="muted">${esc(t("mg.nothing"))}</span>`, mgEvery(odds)]), "num")),
  ranks: (g) => mgPart("prizes", mgTable(["rank", "fee", "prize", "foes"].map((k) => t("mg.col." + k)), g.ranks.map(([fee, n, name, teams], i) => [`<b>${"HGFEDCBA"[i]}</b>`, mgNumber(fee), mgItem(n, name),
    teams.map((team) => `<div>${esc(team.map(([m, many, who]) => mgMonster(m, who) + (many > 1 ? ` ×${many}` : "")).join(", "))}</div>`).join("")]), "mgranks")),
  levels: (g) => mgPart("prizes", mgTable(["level", "style", "who", "prize"].map((k) => t("mg.col." + k)), g.levels.map(([need, who, n, name], i) => [`<b>${i + 1}</b>`, mgNumber(need), esc(t("mg.who." + who)), mgItem(n, name)]), "")),
  sets: (g) => mgPart("sets", `<div class="mgsets">${[...new Set(g.sets.map((s) => s[0]))].map((bonus) => `<h5 aria-level="4">+${bonus}</h5><ul>${g.sets.filter((s) => s[0] === bonus).map((s) => `<li>${esc(s[1].map((x) => x[1] || GL_UNKNOWN).join(", "))}</li>`).join("")}</ul>`).join("")}</div>`),
  courses: (g) => mgPart("pays", mgTable([t("mg.col.course"), t("mg.col.score")], g.courses.map((need, i) => [`<b>${i + 1}</b>`, need ? esc(t("mg.points", { n: mgNumber(need) })) : "–"]), "num")),
};
function mgSheet(g) {
  const places = [...new Set(g.at.map(mgPlace))].filter((x) => x !== GL_UNKNOWN);
  return `${GL.data.maps4 && g.at.length ? `<div class="gsscene" aria-hidden="true"></div>` : ""}<div class="gshead${GL.data.maps4 && g.at.length ? "" : " flat"}"><span class="gsicon" aria-hidden="true">${glIcon(MG_ICONS[g.id], 18)}</span><div><h3 aria-level="2">${esc(t("mg." + g.id))}</h3><p class="muted">${esc(places.join(", ") || GL_UNKNOWN)}</p></div></div>
    <div class="mgbody"><div>${mgPart("rules", mgList(g.rules.map((k) => (k.startsWith("poker.") ? k : k + ".rules")), {}))}${mgPart("tips", mgList(g.tips.map((k) => k + ".tips"), { back: g.back != null ? mgNumber(g.back) : "" }))}</div><div>${
      Object.keys(MG_PARTS).filter((k) => g[k]).map((k) => MG_PARTS[k](g)).join("")}</div></div>`;
}
const mgAdvice = () => GL.data.tips.map((th) => `<section class="mgtheme"><h3 aria-level="2"><span class="gsicon" aria-hidden="true">${glIcon(MG_THEMES[th.id], 18)}</span>${esc(t("tip." + th.id))}</h3>
    <ul class="mgtips">${th.tips.map(([k, vars]) => `<li>${esc(mgTip(k, vars))}</li>`).join("")}</ul></section>`).join("");
function mgShow(fresh) {
  const box = $("gl-grid"), row = (b, name, icon, more) => ({ b, name, icon: `<span class="gsicon" aria-hidden="true">${glIcon(icon, 18)}</span>`, known: true, hand: false, ...more });
  const rows = [...((GL.data.tips || []).length ? [row("tip", t("gl.tips.general"), MG_ICONS.tip, {})] : []), ...["minigames", "casino"].flatMap((tab) => (GL.data.games || []).filter((g) => g.tab === tab).map((g, i) =>
    row("game." + g.id, t("mg." + g.id), MG_ICONS[g.id], { g, head: i ? "" : `<h3 class="glirow" aria-level="2"><span>${esc(t("gl.tips." + tab))}</span></h3>` })))].map((r, i) => ({ ...r, num: i + 1 }));
  box.onwheel = box.onpointerdown = box.onpointermove = box.onpointerup = box.onpointercancel = box.ondblclick = null;
  box.style.backgroundImage = "";
  box.style.setProperty("--icons", GL.data.icons ? `url("${GL.data.icons}")` : "none");
  glGameFont();
  glShelf(box, rows, { tab: "tips", sheet: (r) => (r.g ? mgSheet(r.g) : mgAdvice()), at: rows.findIndex((r) => GL.game && GL.game.key === GL.key && r.b === GL.game.b),
    pick: (r, card) => {
      GL.game = { key: GL.key, b: r.b };
      const scene = card.querySelector(".gsscene"), at = scene && (r.g.at.find((x) => glPlaceSeen(x.map)) || r.g.at[0]);
      if (scene) m4Scene(scene, at.map, at.ch[0], at);
      card.querySelectorAll(".mglink").forEach((b) => (b.onclick = () => { GL.item = { key: GL.key, n: +b.dataset.n }; glGo("items"); }));
    } });
  box.classList.add("mgs"); box.classList.toggle("alone", rows.length < 2);
  if (fresh) animateIn(box, 0);
}
