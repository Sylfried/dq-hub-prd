// The battles: one alone, an enemy shown, the rushes.
"use strict";

// --- an enemy fought (the whole battle: the hero of the save
// chosen, the enemy fights back; a battle alone gives no points, a rush its own). The game's screen in its windows
// only, nothing around, in the middle of the screen: the battle's window first (the background of where it is met, a
// 2 x 2 block a frame from the middle outward, CmbtBGPlcmntTbl, then the enemy; the battle's music from its start:
// MSC_ENTR_FGHT, the true form's MSC_END_BOSS), then the dialog window (DialogDat) and its messages, then the hero's
// status window (PopupDat: his name, level, HP, MP, G, E) and the command window (CmdCmbtDat); the enemy's stats: the
// viewer's only (glView). The hero: the chosen save's (glFighter: hub/progress.py saves), HP and MP full, else the game's
// start. The commands and their outcomes are the game's (hub/gallery.py: its tables; the names of
// the community disassembly): FIGHT (SFX_ATTACK; an excellent move once in 32, never against the Dragonlord;
// PlyrCalcHitDmg; it dodges below its dodge out of 64, not asleep; else the red flashes, SFX_ENMY_HIT, its HP lost),
// SPELL (the spells he knows, their MP; those of the field refused; SFX_SPELL and the screen in greys 8 times; HURT
// and HURTMORE, SLEEP and STOPSPELL fail below its resistance out of 16; HEAL and HEALMORE), ITEM (those he holds
// that do something in a battle: the herb, the dragon's scale, the fairy flute that puts the golem to sleep, the
// fighter's ring, the cursed belt and the death necklace, the silver harp; their music, then the battle's again), RUN
// (SFX_RUN; TryRun). Then the enemy's turn (StartEnemyTurn: it may wake, run away, cast its spells, breathe fire,
// attack: EnCalcHitDmg; the hero shaken, his HP lost). Victory: the game's message, the victory music; death: the death
// music; the enemy fled: nothing. Over, a key
// or a click closes it. Its messages: the game's texts (the hub's language: the game's language pack), a letter every
// 2 frames (the normal speed), each message on a new line, 22 letters a line, 8 lines, scrolling a line at a time.
// Keys: the arrows move the cursor, Enter or Space (or a click) chooses (SFX_MENU_BTN), Escape closes a window, else
// the battle;
// Its files and font loaded first.
const GL_FIGHT = {                                          // the game's screen, in tiles (8 pixels)
  top: 2, bottom: 28, battle: [10, 8], dialog: [4, 18, 24, 10], command: [12, 2, 16, 6], spells: [18, 4, 12], items: [18, 6, 12],
  stats: [10, 4],                                           // (the status window's right edge and top: PopupDat's)
  cols: 22, rows: 8, speed: 2, flash: [2, 3, 8],            // (the dialog's letters a line, lines; frames a letter; BWScreenFlash)
  bosses: 38,                                               // (EN_DRAGONLORD1 and 2: no excellent move)
};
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
// The screen's part shown, the same for every enemy: from the hero's status window (its frame, his name; a label, its
// value: 2 digits of level, 3 of HP and MP, 5 of gold, experience or the rush's points) to the spells' and items' windows
// (the enemy's stats: the viewer's, glView)
function glFightBox(hero) {
  const B = GL.data.battle, T = B.texts, F = GL_FIGHT, len = (x) => [...x].length;
  const heroW = Math.max(6, ...[[glStatLabel("lv"), 2], [glStatLabel("hp"), 3], [glStatLabel("mp"), 3], [glStatLabel("gold"), 5], [glStatLabel("exp"), 5],
                                [glPointsName(), 5]].map(([k, n]) => len(k) + 1 + n)) + 2;
  const spells = Math.max(F.spells[2], ...T.spell_names.map((n) => len(n) + 3));
  const items = Math.max(F.items[2], ...T.items.map(([a, b]) => Math.max(len(a) + 3, len(b) + 4)));
  const w = Math.max(heroW, Math.min(len(hero || ""), 8) + 4);
  return { left: F.stats[0] - w, right: Math.max(F.dialog[0] + F.dialog[2], F.spells[0] + spells, F.items[0] + items), hero: w, spells, items };
}
// --- the hero of the battles and the rushes: the chosen save's (the Battles tab's menu: an adventure,
// its latest save; at first the latest save), his HP and MP full; no save: the game's start. An adventure where a cheat was
// used: its rushes give no points (the port's rule; hub/bonus.py rush_end) ---
const glLatestOf = (a) => a.saves.reduce((best, v) => ((v.time || 0) > (best.time || 0) ? v : best), a.saves[0]);
// (its hero the most advanced of its saves and savestates: his experience the highest, else the latest)
const glAheadOf = (a) => a.saves.reduce((best, v) => ((v.hero ? v.hero.exp : -1) > (best.hero ? best.hero.exp : -1) ? v : best), glLatestOf(a));
function glFighterOf() {
  const S = GL.saves, list = glLogs(), want = store("hub.gallery.fighter");
  const a = list.find((x) => x.id === want) || (S && S.latest && list.find((x) => x.id === S.latest[0])) || list[0];
  return a ? { adventure: a, save: glAheadOf(a) } : null;
}
function glFighter() {
  const pick = glFighterOf();
  return { name: (pick && pick.adventure.hero) || t("gl.char.hero"), id: pick ? pick.adventure.id : null, cheated: !!(pick && pick.adventure.cheated),
           hero: (pick && pick.save.hero) || null };
}
// the profiles to fight with: the adventures saved
const glFighters = glLogs;
// over the bestiary (one block in the middle): the rush, between some of the monsters met; the battles to buy, until bought
function glArena() {
  if (PRD) return "";                                       // (the published edition: no battles, no rushes)
  const own = glOwned("battles");
  return `<section class="glarena"><div class="glarside" aria-hidden="true"></div>
    <div class="glarmid"><h3 class="t">${glIcon(own ? "M13 2 4 14h7l-1 8 9-12h-7z" : GL_LOCK_ICON, 20)}${esc(own ? t("gl.rush") : glBonusName("battles"))}</h3><p class="muted">${esc(t(own ? "gl.rush.desc" : "bonus.battles.desc"))}</p>
      ${own ? `<button type="button" class="btn btn-a glrushgo">${esc(t("gl.rush.open"))}</button>` : `<button type="button" class="btn btn-a glbuy" data-b="battles">${esc(glBuyLabel("battles"))}</button>`}</div>
    <div class="glarside r" aria-hidden="true"></div></section>`;
}
function glArenaDraw(box) {
  const go = box.querySelector(".glrushgo"), [left, right] = box.querySelectorAll(".glarside");
  if (!left) return;
  if (go) go.onclick = glRushSetup;
  const pool = glRushPool("full").filter((m) => !m.atlas || m._atlas), n = Math.min(6, pool.length);
  [...Array(n).keys()].map((i) => pool[Math.round(i * (pool.length - 1) / Math.max(1, n - 1))]).forEach((m, i) => {     // (from the first met to the last)
    const cv = document.createElement("canvas");
    cv.className = m.atlas ? "" : "px";
    glDraw(cv, { ...m, kind: "sprite", _img: null }, 0);     // (without its battle's scenery)
    if (!m.atlas) cv.style.height = cv.height * 2 + "px";
    if (i % 2) right.prepend(cv); else left.append(cv);
  });
}
// the battle's window drawn: its background (its first `blocks` blocks, CmbtBGPlcmntTbl's order; all of them by default), the
// enemy (its frame `fi`) when `shown`, its colours through `tone`
function glPaintBattle(ctx, scene, m, { blocks = Infinity, shown = true, fi = 0, tone = (c) => c } = {}) {
  const B = GL.data.battle, BW = scene.w, BH = scene.h, raw = atob(scene.px), brgb = scene.palette.map((c) => glRgb(tone(c))), img = new ImageData(BW, BH);
  for (let k = 0; k < blocks && k < B.order.length; k++) {
    const [bx, by] = B.order[k];
    for (let y = by * 8; y < by * 8 + 16; y++) for (let x = bx * 8; x < bx * 8 + 16; x++) {
      const i = y * BW + x, c = brgb[raw.charCodeAt(i)];
      img.data[4 * i] = c[0]; img.data[4 * i + 1] = c[1]; img.data[4 * i + 2] = c[2];
    }
  }
  for (let i = 3; i < img.data.length; i += 4) img.data[i] = 255;
  if (shown) {
    const f = m.frames[fi], rgb = m.palettes[f.pal].map((c) => c && glRgb(tone(c))), px = atob(f.px), [ox, oy] = m.at;
    for (let i = 0; i < px.length; i++) {
      const c = rgb[px.charCodeAt(i)], x = ox + (i % f.w), y = oy + Math.floor(i / f.w);
      if (c && x >= 0 && y >= 0 && x < BW && y < BH) { const j = 4 * (y * BW + x); img.data[j] = c[0]; img.data[j + 1] = c[1]; img.data[j + 2] = c[2]; }
    }
  }
  ctx.putImageData(img, 0, 0);
}
// --- an enemy shown: its battle's window (the background of where it is met,
// another chosen here only; the true form: its own), windows of the game with its name and its stats ("3-4": those the
// game draws at each battle, glEnemyStat); the previous or next one with the arrows; between its stats and its drop, "Fight"
// (the game's arrow; a click or Enter: the profiles in a window, the one chosen fights it; the battle
// over, its sheet again) ---
function glView(m, from, d) {
  if (GL.data.battle.scenes) return b4View(m, from, d);
  const B = GL.data.battle, F = GL_FIGHT, len = (x) => [...x].length, old = d && GL.room;
  if (!d) GL.viewBg = null;                                  // (opened from the list: where it is met)
  const want = (GL.viewWant = {});
  busy(from || $("gl-grid"), glGameFontReady()).then(() => {
    if (GL.viewWant !== want) return;
    if (old && GL.room === old) { glDrop(old); GL.room = null; } else glClose(true);
    const monsters = GL.data.models.filter((x) => x.kind === "monsters" && x.stats);     // (their values' room: the same for all)
    const STATS = glStats(), values = Math.max(3, ...monsters.flatMap((x) => STATS.map((k) => len(glEnemyStat(x, k)))));
    const fights = !PRD && glOwned("battles"), FIGHT = t("gl.fight.start");
    const W2 = Math.max(Math.max(...STATS.map((k) => len(glStatLabel(k)))) + 3 + values, fights ? len(FIGHT) + 3 : 0), NW = len(glName(m)) + 2, SH = 2 * STATS.length + 1;
    const DROPW = len(t("gl.stat.drop")) + 4 + Math.max(...monsters.map((x) => len(glDropOf(x))));     // (its drop: a window under both)
    const kinds = PRD ? ["dungeon"] : m.only ? [m.only] : m.scenes || ["outside", "dungeon"], bg = kinds.includes(GL.viewBg) ? GL.viewBg : m.only || m.battle || "dungeon";
    const scene = B[bg], BW = scene.w / 8, BH = scene.h / 8, W = Math.max(BW + 1 + W2, NW, DROPW), DY = 5 + Math.max(BH, SH + (fights ? 4 : 0)), H = DY + 3;
    const s = Math.max(1, Math.floor(Math.min((innerWidth - 200) / (W * 8), (innerHeight - 160) / (H * 8))));
    const shade = old ? old.shade : document.createElement("div"), room = old ? old.room : document.createElement("section");
    if (!old) { shade.className = "boxshade"; shade.onclick = () => glClose(); room.className = "glfight glview"; room.setAttribute("role", "dialog"); room.onclick = (ev) => { if (ev.target === room) glClose(); }; }
    room.setAttribute("aria-label", glName(m));
    const many = glList().filter(glMet).length > 1, nes = GL.data.maps ? GL.data.maps.fade.nes : ["#000000"];
    const opt = (k) => `<button type="button" role="radio" class="opt" aria-checked="${k === bg}" data-bg="${k}">${esc(t("gl.view.bg." + k))}</button>`;
    room.innerHTML = `<div class="glscreen" style="--s:${s};--w:${W};--h:${H}${GL.data.maps ? `;--white:${nes[0x30]};--black:${nes[0x0F]};--grey:${nes[0x00]}` : ""}"><canvas id="gl-big"></canvas></div>
      ${kinds.length > 1 ? `<div class="glviewbar"><span class="muted small">${esc(t("gl.view.bg"))}</span><div class="opts" role="radiogroup" aria-label="${esc(t("gl.view.bg"))}">${kinds.map(opt).join("")}</div></div>` : ""}
      ${many ? `<button type="button" class="glnav prev" title="${esc(t("gl.prev"))}" aria-label="${esc(t("gl.prev"))}">${glIcon("M15 5l-7 7 7 7")}</button>
        <button type="button" class="glnav next" title="${esc(t("gl.next"))}" aria-label="${esc(t("gl.next"))}">${glIcon("M9 5l7 7-7 7")}</button>` : ""}`;
    if (!old) $("app").append(shade, room);
    const screen = room.querySelector(".glscreen"), cv = room.querySelector("#gl-big");
    cv.width = scene.w; cv.height = scene.h;
    cv.style.cssText = `--x:0;--y:${4 + (DY - 5 - BH) / 2};--w:${BW};--h:${BH}`;
    glPaintBattle(cv.getContext("2d"), scene, m, { blocks: PRD ? 0 : Infinity });     // (the published edition: the monster alone)
    // (its name in a window of its own over both, its stats' window as narrow as the stats)
    const nameWin = glWin("glvname", 0, 0, W, 3), win = glWin("glfstats", BW + 1, 4, W2, SH), dropWin = glWin("glvdrop", 0, DY, W, 3), drop = glDropOf(m);
    nameWin.innerHTML += glTxt(Math.floor((W - len(glName(m))) / 2), 1, glName(m));
    win.innerHTML += STATS.map((k, i) => { const v = glEnemyStat(m, k); return glTxt(1, 1 + 2 * i, glStatLabel(k)) + glTxt(W2 - 1 - len(v), 1 + 2 * i, v); }).join("");
    dropWin.innerHTML += glTxt(1, 1, t("gl.stat.drop")) + glTxt(W - 1 - len(drop), 1, drop);
    screen.append(nameWin, win, dropWin);
    // (the windows to choose in: Fight, then the profiles; the one open last answers)
    const menus = [], open = (el, choose) => {
      const mn = { el, items: [...el.querySelectorAll(".ntbtn")], sel: 0 };
      const mark = () => mn.items.forEach((b, i) => b.classList.toggle("on", i === mn.sel));
      mn.to = (i) => { mn.sel = i; mark(); };
      mn.pick = () => { if (menus[menus.length - 1] !== mn) return; if (B.sounds) glSound(B.sounds.menu); choose(mn.sel); };
      mn.items.forEach((b, i) => { b.onclick = (ev) => { ev.stopPropagation(); mn.to(i); mn.pick(); }; b.onpointerenter = b.onfocus = () => mn.to(i); });
      menus.push(mn); screen.append(el); mark();
      mn.items[0].focus({ preventScroll: true });
    };
    const fight = (a) => {
      if (a) store("hub.gallery.fighter", a.id);
      glClose();
      glFight(m);
    };
    const profiles = () => {
      const list = glFighters(), names = list.map((a) => glLogName(a)), now = glFighterOf();
      if (!list.length) return fight(null);
      const w = Math.max(W2, Math.max(...names.map(len)) + 3), h = 2 * list.length + 1, el = glWin("glvwho", BW + 1 + W2 - w, Math.max(0, FY - h), w, h);      // (over Fight)
      el.setAttribute("role", "menu");
      el.innerHTML += names.map((n, i) => glOption(1, 1 + 2 * i, n)).join("");
      open(el, (i) => fight(list[i]));
      menus[menus.length - 1].to(Math.max(0, list.indexOf(now && now.adventure)));
    };
    const FY = (SH + DY + 1) / 2;                             // (Fight: between its stats and its drop)
    if (fights) {
      const el = glWin("glvfight", BW + 1, FY, W2, 3);
      el.innerHTML += glOption(1, 1, FIGHT);
      open(el, profiles);
    }
    const key = (ev) => {
      const mn = menus[menus.length - 1], el = document.activeElement;
      if (ev.key === "Escape") { if (menus.length > 1) menus.pop().el.remove(); else glClose(); return true; }
      if (menus.length > 1 && (ev.key === "ArrowUp" || ev.key === "ArrowDown")) { mn.to((mn.sel + (ev.key === "ArrowDown" ? 1 : mn.items.length - 1)) % mn.items.length); return true; }
      if (menus.length < 2 && (ev.key === "ArrowLeft" || ev.key === "ArrowRight")) { glSwap(ev.key === "ArrowRight" ? 1 : -1); return true; }
      if (mn && (ev.key === "Enter" || ev.key === " ") && !(el && el.closest(".glnav, .glviewbar"))) { if (!ev.repeat) mn.pick(); return true; }
      return false;
    };
    room.querySelectorAll(".glnav").forEach((b) => (b.onclick = () => glSwap(b.classList.contains("next") ? 1 : -1)));
    room.querySelectorAll(".opt").forEach((b) => (b.onclick = () => { GL.viewBg = b.dataset.bg; glView(m, null, 1); }));
    GL.room = { m, room, shade, main: { orient: m.front }, scale: s, zoom: 1, pan: [0, 0], set: () => {}, play: () => {}, key };
    if (from && $("app").dataset.motion !== "reduced") {
      const a = from.getBoundingClientRect(), b = screen.getBoundingClientRect();
      screen.animate([{ transform: `translate(${a.left + a.width / 2 - b.left - b.width / 2}px, ${a.top + a.height / 2 - b.top - b.height / 2}px) scale(${Math.min(a.width / b.width, a.height / b.height)})` },
                      { transform: "none" }], { duration: 380, easing: "cubic-bezier(.22, .8, .24, 1)" });
    }
    moved();
  });
}
// a text of the game with what it names: the hero (his name, else the hub's name for him), the enemy, its article
// ({a_enemy}: the language's article, capital at a sentence's start; the ROM's English: "A" + "n" before a vowel), a
// spell, an item, an amount
function glFill(text, m, what, more = {}) {
  const name = m.name || glName(m), at = text.indexOf("{a_enemy}");
  if (at >= 0) {
    const before = text.slice(0, at), plain = before.replace(/\{[a-z_]+\}|\s/g, "");
    let art = m.article || "";
    const a = /[A-Za-z]$/.test(before) ? (art === "an" ? "n" : "") + " " + name
      : (art = !plain || /[.!?‘]$/.test(plain) ? art.charAt(0).toUpperCase() + art.slice(1) : art) ? art + " " + name : name;
    text = before + a + text.slice(at + 9);
  }
  return text.replace(/\{hero\}/g, more.hero || t("gl.char.hero")).replace(/\{enemy\}/g, name).replace(/\{(spell|item)\}/g, what || "")
    .replace(/\{amount\}/g, more.amount ?? "").replace(/\{blank\}/g, " ").replace(/\{[a-z_]+\}/g, "");
}
// the windows: a black box, its frame a line of 2 pixels a pixel inside (the game's border tiles), its texts on the tiles
function glWin(cls, x, y, w, h, title, at = 4) {
  const el = document.createElement("div");
  el.className = "nw " + cls;
  el.style.cssText = `--x:${x};--y:${y};--w:${w};--h:${h}`;
  if (title) el.innerHTML = `<span class="nt nttl" style="--c:${at};--r:0">${esc(title)}</span>`;
  return el;
}
const glTxt = (c, r, text, cls = "") => `<span class="nt ${cls}" style="--c:${c};--r:${r}">${esc(text)}</span>`;
const glOption = (c, r, text, more = "") => `<button type="button" class="nt ntbtn" style="--c:${c};--r:${r}" role="menuitem"><span class="ntcur">▶</span>${esc(text)}</button>${more}`;

async function glFight(m, from, d, rush) {                 // (rush: battles in a row, glRushStart)
  const B = GL.data.battle, F = GL_FIGHT, S = B.sounds, T = B.texts, want = (GL.fightWant = {});
  const fightMusic = m.phase === 2 ? B.boss : B.musics.fight;
  const ready = Promise.race([Promise.all([glGameFontReady(), ...Object.values(S).map(glFetchSound), ...Object.values(B.musics).map(glFetchSound),
                                           glMusicBuffer(m.phase === 2 ? B.boss : B.music).catch(() => {})]),
                              new Promise((ok) => setTimeout(ok, 15000))]);
  await busy(d && GL.room ? GL.room.room.querySelector(".glscreen") : from || $("gl-grid"), ready);       // (its card, or the battle shown)
  if (GL.fightWant !== want) return;
  const old = d && GL.room;
  if (old) { glDrop(old); GL.room = null; } else glClose(true);
  const fighter = rush ? rush.fighter : glFighter(), heroName = fighter.name;
  const box = glFightBox(heroName);
  const shade = old ? old.shade : document.createElement("div"), room = old ? old.room : document.createElement("section");
  if (!old) { shade.className = "boxshade"; shade.onclick = () => glClose(); room.className = "glfight"; room.setAttribute("role", "dialog"); room.onclick = (ev) => { if (ev.target === room) glClose(); }; }
  room.setAttribute("aria-label", glName(m));
  const W = box.right - box.left, SH = F.bottom - F.top;
  const s = Math.max(1, Math.floor(Math.min((innerWidth - 200) / (W * 8), (innerHeight - 40) / (SH * 8))));
  const nes = GL.data.maps.fade.nes;
  room.innerHTML = `<div class="glscreen" style="--s:${s};--w:${W};--h:${SH};--white:${nes[0x30]};--black:${nes[0x0F]};--grey:${nes[0x00]}"><canvas id="gl-big"></canvas></div>`;
  if (!old) $("app").append(shade, room);
  const screen = room.querySelector(".glscreen"), cv = room.querySelector("#gl-big"), ctx = cv.getContext("2d");
  const place = (el, x, y) => { el.style.setProperty("--x", x - box.left); el.style.setProperty("--y", y - F.top); screen.append(el); return el; };
  // the battle's window: its background block by block, the enemy, its red flashes, the screen in greys
  const scene = B[m.battle || "dungeon"], BW = scene.w, BH = scene.h;
  cv.width = BW; cv.height = BH;
  cv.style.cssText = `--x:${F.battle[0] - box.left};--y:${F.battle[1] - F.top};--w:${BW / 8};--h:${BH / 8}`;
  const grey = new Map(nes.map((c, i) => [c, nes[i & 0x30]]));
  let blocks = 0, seen = false, fi = 0, greys = false;
  const draw = () => glPaintBattle(ctx, scene, m, { blocks, shown: seen, fi, tone: (c) => (greys ? grey.get(c) || c : c) });
  // the battle's course: its steps one after the other, at the game's pace; stopped when it closes or another starts
  const run = {};
  const alive = () => GL.room && GL.room.run === run && room.isConnected;
  const frames = (n) => glWait(n).then(() => { if (!alive()) throw run; });
  const appear = async () => {
    for (blocks = 1; blocks <= B.order.length; blocks++) { draw(); await frames(1); }
    seen = true; draw();
  };
  const hit = async () => {
    const steps = (m.anims.find((a) => a.id === "hit") || { steps: [] }).steps[0];
    glSound(S.hit);
    if (steps) for (let i = 0; i < steps.frames.length; i++) { fi = steps.frames[i]; draw(); await frames(steps.times[i]); }
    fi = 0; draw();
  };
  const flash = async () => {                               // (BWScreenFlash: 2 frames in colour, 3 in greys, 8 times)
    const [on, off, n] = F.flash;
    for (let i = 0; i < n; i++) {
      await frames(on); greys = true; screen.classList.add("grey"); draw();
      await frames(off); greys = false; screen.classList.remove("grey"); draw();
    }
  };
  // a music of an item (the flute's, the harp's, the curse's): the battle's paused, then its own again from the start
  const tune = async (id) => {
    if (typeof JB !== "undefined" && JB.playing && JB.cur && JB.cur.id === GL.music) jbPause();
    await glSound(id);
    if (!alive()) return;
    glFightMusic(fightMusic);
  };
  // the dialog window: its 8 lines, a letter every 2 frames, each message on a new line, the words that would pass the
  // 22nd letter on the next line, the lines scrolling up a line at a time
  let dialog = null, lines = [""];
  const show = () => dialog.querySelectorAll(".nt").forEach((el, i) => (el.textContent = lines[i] || ""));
  const newline = () => { lines.push(""); if (lines.length > F.rows) lines.shift(); show(); };
  const say = async (text) => {
    if (!dialog) {
      dialog = place(glWin("gldialog", 0, 0, F.dialog[2], F.dialog[3]), F.dialog[0], F.dialog[1]);
      dialog.innerHTML += Array.from({ length: F.rows }, (_, r) => glTxt(1, r + 1, "")).join("");
    }
    if (lines[lines.length - 1]) newline();
    for (const part of text.split(/(\n| )/)) {
      if (part === "\n") { if (lines[lines.length - 1]) newline(); continue; }
      if (part === "") continue;
      const line = () => lines[lines.length - 1];
      if (part === " ") { if (!line()) continue; }                 // (a blank at a line's start: none, as the game)
      else if (line() && [...line()].length + [...part].length > F.cols) { newline(); }
      for (const ch of part) { lines[lines.length - 1] += ch; show(); await frames(F.speed); }
    }
  };
  // the hero of the save chosen (glFighter), else the game's start; his HP and MP full, his items as he
  // holds them, kept for this battle only
  const H = { level: 1, strength: 4, agility: 4, max_hp: 15, max_mp: 0, attack: 4, defense: 2, equipment: 0, herbs: 0, mods: 0, spells: 0,
              gold: 0, exp: 0, items: [], ...(fighter.hero || {}) };
  Object.assign(H, { hp: H.max_hp, mp: H.max_mp, asleep: false, stopped: false, name: heroName, items: [...H.items] });
  // (a rush: his HP, MP, herbs and items as the last battle left them, unless healed: at each battle, or at each step;
  // An option chosen before it, fewer points)
  const healed = rush && (rush.heal === "each" || (rush.heal === "five" && rush.done % GL_RUSH_STEP === 0));
  if (rush && rush.hero && !healed) Object.assign(H, rush.hero, { asleep: false, stopped: false, items: [...rush.hero.items] });
  const keep = () => { if (rush) rush.hero = { ...H, items: [...H.items] }; };
  const tell = (text, what, amount) => say(glFill(text, m, what, { hero: H.name, amount }));
  // the hero's window (PopupDat: his name, level, HP, MP, gold, experience; in a rush, its points so far instead of his gold
  // and experience: what its shares are taken from) and the command window, after the first messages
  const HERO_ROWS = rush ? [["lv", "level"], ["hp", "hp"], ["mp", "mp"], ["points", "points"]] : [["lv", "level"], ["hp", "hp"], ["mp", "mp"], ["gold", "gold"], ["exp", "exp"]];
  H.points = rush ? glRushPoints(rush.done, rush) : 0;
  let heroEl = null;
  const status = () => {
    const w = box.hero, el = heroEl || (heroEl = place(glWin("glfhero", 0, 0, w, 2 * HERO_ROWS.length + 2, [...H.name].slice(0, w - 4).join(""), 2), F.stats[0] - w, F.stats[1]));
    el.querySelectorAll(".nt:not(.nttl)").forEach((x) => x.remove());
    el.innerHTML += HERO_ROWS.map(([k, v], i) => glTxt(1, 2 + 2 * i, k === "points" ? glPointsName() : glStatLabel(k)) + glTxt(w - 1 - String(H[v]).length, 2 + 2 * i, String(H[v]))).join("");
  };
  // the windows to choose in: the commands, the spells, the items; the one open last answers the keys
  let menus = [];
  const menu = () => menus[menus.length - 1];
  const open = (el, choose) => {
    el.setAttribute("role", "menu");
    const mn = { el, items: [...el.querySelectorAll("button")], sel: 0, choose };
    menus.push(mn);
    mn.items.forEach((b, i) => {
      b.onclick = (ev) => { ev.stopPropagation(); if (menu() === mn) { mn.sel = i; pick(); } };
      b.onpointerenter = b.onfocus = () => { if (menu() === mn) { mn.sel = i; mark(); } };
    });
    mark(); mn.items[0].focus({ preventScroll: true });
  };
  const mark = () => menus.forEach((mn) => mn.items.forEach((b, i) => b.classList.toggle("on", i === mn.sel)));
  const shut = () => { menus.forEach((mn) => mn.el.remove()); menus = []; };
  const back = () => { const mn = menus.pop(); if (mn) mn.el.remove(); if (menu()) { mark(); menu().items[menu().sel].focus({ preventScroll: true }); } };
  const pick = () => { const mn = menu(); if (!mn) return; glSound(S.menu); mn.choose(mn.sel); };
  // a choice made: what it does, then whose turn it is ("enemy", "player", or nothing: the battle is over)
  const go = (f) => { shut(); f().then(flow).catch(() => {}); };
  const flow = async (next) => { while (next && alive()) next = next === "enemy" ? await enemyTurn() : await playerTurn(); };
  const cmds = [["fight", 0, 0], ["spell", 1, 0], ["run", 0, 1], ["item", 1, 1]];
  const command = () => {
    const el = glWin("glfcmd", 0, 0, F.command[2], F.command[3], T.command);
    el.innerHTML += cmds.map(([k, c, r]) => glOption(1 + 8 * c, 2 + 2 * r, T[k])).join("");
    place(el, F.command[0], F.command[1]);
    open(el, (i) => {
      const k = cmds[i][0];
      if (k === "spell") { if (known.length) spells(); else go(async () => { await tell(T.no_spell); return "player"; }); }
      else if (k === "item") { if (held().length) items(); else go(async () => { await tell(T.nothing); return "player"; }); }
      else if (k === "fight") go(fight);
      else go(rush ? quitRush : flee);                         // (a rush: RUN stops it)
    });
  };
  const known = T.spell_names.map((n, i) => i).filter((i) => H.spells & (1 << i));      // (SpellFlags, then ModsnSpells' 2 bits)
  const spells = () => {
    const el = glWin("glfspells", 0, 0, box.spells, 2 * known.length + 2, T.spells);
    el.innerHTML += known.map((i, r) => glOption(1, 2 + 2 * r, T.spell_names[i])).join("");
    place(el, F.spells[0], F.spells[1]);
    open(el, (r) => go(() => cast(known[r])));
  };
  const held = () => B.items.map((k, i) => [k, i]).filter(([k]) => (k === "herb" ? H.herbs > 0 : H.items.includes(B.bag[k])));
  const items = () => {
    const list = held(), el = glWin("glfitems", 0, 0, box.items, 2 * list.length + 2);
    el.innerHTML += list.map(([, i], r) => glOption(1, 1 + 2 * r, T.items[i][0], T.items[i][1] ? glTxt(3, 2 + 2 * r, T.items[i][1]) : "")).join("");
    place(el, F.items[0], F.items[1]);
    open(el, (r) => { const [k, i] = list[r]; go(() => use(k, T.items[i].filter(Boolean).join(" "))); });
  };
  // the game's rules (hub/gallery.py: its tables; the community disassembly's names): its random numbers, the damage
  // (PlyrCalcHitDmg, EnCalcHitDmg, NormalAttack), who acts first (CalcWhoIsNext), running away (TryRun, CheckEnRun)
  const R = m.resist || {}, roll = (n) => Math.floor(Math.random() * n), ai = m.ai || 0, base = m.stats.hp, boss2 = m.phase === 2;
  let enHp = boss2 ? base : base - (((base * roll(256)) >> 8) >> 2), enAsleep = false, enStopped = false, over = false;
  const fails = (resist) => roll(16) < (resist || 0);
  const normal = (a) => ((((roll(256) * (a + 1)) >> 8) + a) >> 2);
  const heroHit = () => { const a = H.attack - (m.stats.def >> 1); return a < 2 ? roll(2) : normal(a); };
  const enemyHit = () => {
    const att = m.stats.atk, a = att - (H.defense >> 1), half = (att >> 1) + 1;
    return a < half ? Math.floor((((roll(256) * half) >> 8) + 2) / 3) : normal(a);
  };
  const heroFirst = () => roll(256) * H.agility >= roll(64) * m.stats.def;
  const armour = () => H.equipment & B.armor.mask;
  const music = (id) => { if (typeof JB !== "undefined" && JB.playing && JB.cur && JB.cur.id === GL.music) jbPause(); return glSound(id); };
  const end = async () => { over = true; shut(); };
  const enemyRuns = async () => {                            // (CheckEnRun: the hero twice as strong, once in 4)
    if (H.strength >> 1 < m.stats.atk || roll(4)) return false;
    glSound(S.run); await tell(T.runs_away); await end();
    if (rush) await rushAfter();                             // (a rush: the battle passed)
    return true;
  };
  const shake = async () => {                                // (the hero hit: the screen shaken 2 pixels, 8 times)
    for (let i = 8; i > 0; i--) { screen.style.translate = i & 1 ? `0 ${2 * s}px` : `${2 * s}px 0`; await frames(2); screen.style.translate = ""; await frames(1); }
  };
  const heroHurt = async (dmg) => {                         // (PlayerHit)
    glSound(S.hurt);
    H.hp = Math.max(0, H.hp - dmg);
    await shake();
    await tell(T.hp_lost, "", dmg); status();
    if (H.hp) return "player";
    await music(B.musics.death); await tell(T.dead); await end();
    if (rush) await rushEnd("out");                          // (the hero dead: the rush over, half of what its last step secured)
    else await glDuelLost();                                 // (alone: 10 points lost)
    return null;
  };
  const enemyHurt = async (dmg) => {                        // (PlyrHitEn, UpdateEnHP)
    await hit();
    await tell(T.damage, "", dmg);
    enHp -= dmg;
    if (enHp > 0) return "enemy";
    return won();
  };
  const won = async () => {                                  // (EnemyDefeated: its message; no experience nor gold;
    enHp = 0; seen = false; draw();                          // a battle alone: no points either; a rush: its points told after, rushAfter)
    await music(B.musics.victory);
    await tell(T.won);
    await end();
    if (rush) await rushAfter();
    return null;
  };
  // the hero's turn (StartPlayerTurn): asleep, he wakes once in 2
  const playerTurn = async () => {
    if (H.asleep) {
      if (roll(2)) { H.asleep = false; await tell(T.wakes); }
      else { await tell(T.still_asleep); return "enemy"; }
    }
    await tell(T.what); command(); return null;
  };
  const fight = async () => {                                // (PlyrFight)
    glSound(S.attack);
    await tell(T.attacks);
    let dmg;
    if (m.n < F.bosses && roll(32) === 0) { glSound(S.excellent); await tell(T.excellent); dmg = H.attack - ((roll(256) * (H.attack >> 1)) >> 8); }
    else dmg = heroHit();
    if (!dmg) { glSound(S.missed); await tell(T.failed); return "enemy"; }
    if (!enAsleep && R.dodge && roll(64) < R.dodge) { glSound(S.missed); await tell(T.dodge); return "enemy"; }
    return enemyHurt(dmg);
  };
  const cast = async (i) => {                                // (SPL_*: HEAL, HURT, SLEEP, RADIANT, STOPSPELL, OUTSIDE, RETURN, REPEL, HEALMORE, HURTMORE)
    if ([3, 5, 6, 7].includes(i)) { await tell(T.not_here); return "player"; }
    if (H.mp < B.costs[i]) { await tell(T.low_mp); return "player"; }
    H.mp -= B.costs[i]; status();
    await tell(T.chant, T.spell_names[i]);
    const sound = glSound(S.spell);
    await flash(); await sound;
    if (!alive()) return null;
    if (H.stopped) { await tell(T.blocked); return "enemy"; }
    if (i === 0 || i === 8) { H.hp = Math.min(H.max_hp, H.hp + (i === 0 ? 10 + roll(8) : 85 + roll(16))); status(); return "enemy"; }
    if (i === 1 || i === 9) { if (fails(R.hurt)) { await tell(T.fails); return "enemy"; } return enemyHurt(i === 1 ? 5 + roll(8) : 58 + roll(8)); }
    if (i === 2) { if (fails(R.sleep)) { await tell(T.fails); return "enemy"; } await tell(T.asleep); enAsleep = true; await tell(T.asleep_still); return "player"; }
    if (fails(R.stopspell)) { await tell(T.fails); return "enemy"; }
    await tell(T.stopped); enStopped = true; return "enemy";
  };
  const use = async (k, name) => {                           // (ChkCmbtItemUsed)
    const worn = B.worn[k] && H.mods & B.worn[k];
    if (B.worn[k]) H.mods |= B.worn[k];
    if (k === "herb") { H.herbs--; await tell(T.herb); H.hp = Math.min(H.max_hp, H.hp + 23 + roll(8)); status(); }
    else if (k === "scale") { await tell(worn ? T.scale_again : T.scale); if (!worn) H.defense += 2; }
    else if (k === "ring") await tell(worn ? T.ring_again : T.ring);
    else if (k === "belt" || k === "necklace") { await tell(worn ? T.cursed_again : T.cursed, name); await tune(B.musics.cursed); }
    else if (k === "flute") {
      await tell(T.flute); await tune(B.musics.flute);
      if (m.n === B.golem) { await tell(T.golem); enAsleep = true; await tell(T.asleep_still); return "player"; }
      await tell(T.no_effect);
    } else if (k === "harp") { await tell(T.harp); await tune(B.musics.harp); await tell(T.happy); }
    return "enemy";
  };
  const flee = async () => {                                 // (PlyrRun, TryRun)
    glSound(S.run);
    await tell(T.flee);
    const r = m.n >= 0x23 ? roll(256) : m.n >= 0x1E ? roll(128) : m.n >= 0x14 ? roll(64) + roll(32) : roll(64);
    if (!enAsleep && roll(256) * H.agility < r * m.stats.def) { await tell(T.run_blocked); return "enemy"; }
    await frames(40);
    glClose();
    return null;
  };
  // --- a rush: its questions in the game's windows, a YES / NO window as the game's: RUN asks
  // whether to give it up (half of what its last step secured); every 5 battles, a step: whether to go on (stopped: all of
  // it); between two steps, the next battle; its end, what it gives ---
  const hub = (text, v) => text.replace(/\{(\w+)\}/g, (all, k) => (k in v ? v[k] : all));
  const ask = () => new Promise((ok) => {
    const el = glWin("glfyesno", 0, 0, Math.max(...[T.yes, T.no].map((x) => [...x].length)) + 3, 5);
    el.innerHTML += glOption(1, 1, T.yes) + glOption(1, 3, T.no);
    place(el, F.command[0], F.command[1]);
    open(el, (i) => { shut(); ok(i === 0); });
  });
  const rushEnd = async (outcome) => {
    const gained = await glRushEnd(outcome);
    await say(rush.cheated ? T.cheated.replace("{points}", glPointsName()) : hub(T.rush_result, { kept: gained, p: glPointsName() }));
  };
  const quitRush = async () => {
    await say(hub(T.rush_stop, { kept: glRushKept(rush.done, "out", rush), p: glPointsName() }));
    if (await ask()) { await end(); await rushEnd("out"); return null; }
    return "player";
  };
  const rushAfter = async () => {
    keep();
    const before = glRushPoints(rush.done, rush);
    glRushDone();
    const gain = glRushPoints(rush.done, rush) - before;
    H.points = before + gain; status();
    if (T.points && !rush.cheated) await say(T.points.replace("{n}", gain).replace("{points}", glPointsName()));
    if (rush.done >= rush.total) return rushEnd("end");
    const step = rush.done % GL_RUSH_STEP === 0, price = glRushHeal(rush.done);
    if (step) {
      await say(hub(T.rush_step, { kept: glRushPoints(rush.done, rush), p: glPointsName() }));
      if (!(await ask())) return rushEnd("stop");
    }
    if (rush.heal === "choice" && (H.hp < H.max_hp || H.mp < H.max_mp) && GL.bonus.left >= price) {
      await say(hub(T.rush_heal, { n: price, p: glPointsName() }));
      if (await ask()) {
        const [platform, game] = GL.key.split("/");
        try { GL.bonus = await api("rush_heal", { platform, game, lang: LANG, done: rush.done }); H.hp = H.max_hp; H.mp = H.max_mp; keep(); status(); glPoints(); glSound(S.spell); await frames(30); }
        catch (e) { toast(e.message, true); }
      }
    } else if (!step) await frames(90);
    glRushNext(true);
  };
  // the enemy's turn (StartEnemyTurn): asleep, it wakes once in 3; it may run away; then a spell of its upper kind
  // (SLEEP, STOPSPELL, HEAL or HEALMORE when its HP are a quarter or less), else of its lower kind (HURT, HURTMORE, fire,
  // the true form's fire), else it attacks (EnSpell: the kinds and their odds)
  const enemyChants = async (spell) => {
    await tell(T.en_chants); await tell(T.en_spell, T.spell_names[spell]);
    const sound = glSound(S.spell);
    await flash(); await sound;
    if (enStopped) { await tell(T.blocked); return false; }
    return true;
  };
  const lessened = (dmg, magicToo) => (armour() === B.armor.erdrick || (magicToo && armour() === B.armor.magic) ? Math.floor(dmg / 3) * 2 : dmg);
  const enemyTurn = async () => {
    if (enAsleep) {
      let r;
      do r = roll(4); while (!r);
      if (r !== 1) { await tell(T.asleep_still); return "player"; }
      enAsleep = false; await tell(T.woke);
    }
    if (await enemyRuns()) return null;
    if ((roll(256) & 0x30) < (ai & 0x30)) {
      const kind = ai & 0xC0, low = enHp <= base >> 2;
      if (kind === 0x00 && !H.asleep) {
        if (!(await enemyChants(2))) return "player";
        H.asleep = true; await tell(T.sleep); await tell(T.still_asleep); return "enemy";
      }
      if (kind === 0x40 && !H.stopped) {
        if (!(await enemyChants(4))) return "player";
        if (armour() !== B.armor.erdrick && roll(2)) { H.stopped = true; await tell(T.hero_blocked); } else await tell(T.fails);
        return "player";
      }
      if ((kind === 0x80 || kind === 0xC0) && low) {
        if (!(await enemyChants(kind === 0x80 ? 0 : 8))) return "player";
        enHp = Math.min(base, enHp + (kind === 0x80 ? 20 + roll(8) : 85 + roll(16)));
        await tell(T.recovered); return "player";
      }
    }
    if ((roll(256) & 0x03) < (ai & 0x03)) {
      const kind = ai & 0x0C;
      if (kind === 0x00 || kind === 0x04) {
        if (!(await enemyChants(kind ? 9 : 1))) return "player";
        return heroHurt(lessened(kind ? 30 + roll(16) : 3 + roll(8), true));
      }
      glSound(S.fire); await tell(T.fire);
      return heroHurt(lessened(kind === 0x08 ? 16 + roll(8) : 65 + roll(8), false));
    }
    glSound(S.prepare);
    await tell(T.en_attacks);
    const dmg = enemyHit();
    if (!dmg) { glSound(S.missed2); await tell(T.en_missed); return "player"; }
    return heroHurt(dmg);
  };
  const done = () => over && !menu() && (!rush || rush.ended);       // (over, nothing asked: a key or a click closes it)
  screen.onclick = () => { if (done()) glClose(); };
  const key = (ev) => {
    if (done() && (ev.key === " " || ev.key === "Enter")) { glClose(); return true; }
    if (ev.key === "Escape") {
      if (menus.length > 1) back();
      else if (!rush || rush.ended) glClose();
      else if (menu() && menu().el.classList.contains("glfcmd")) go(quitRush);       // (a rush: Escape as RUN)
      return true;
    }
    const mn = menu();
    if (!mn) return ev.key.startsWith("Arrow") || ev.key === " " || ev.key === "Enter";
    const at = mn.items.map((b) => [+b.style.getPropertyValue("--c"), +b.style.getPropertyValue("--r")]), [c, r] = at[mn.sel];
    const dirs = { ArrowUp: [0, -1], ArrowDown: [0, 1], ArrowLeft: [-1, 0], ArrowRight: [1, 0] };
    if (dirs[ev.key]) {
      const [dx, dy] = dirs[ev.key], next = at.findIndex(([x, y]) => (dx ? Math.sign(x - c) === dx && y === r : Math.sign(y - r) === dy && x === c));
      if (next >= 0) { mn.sel = next; mark(); mn.items[next].focus({ preventScroll: true }); }
      return true;
    }
    if ((ev.key === " " || ev.key === "Enter") && !ev.repeat) { pick(); return true; }
    return false;
  };
  GL.room = { m, room, shade, run, main: { orient: m.front }, scale: s, zoom: 1, pan: [0, 0], set: () => {}, key, closed: (now) => { glMusic(null); if (!rush && !now) glView(m); },     // (a battle alone: its enemy's sheet again)
              rush, over: () => over, quit: () => { if (!menu() || !menu().el.classList.contains("glfcmd")) return false; go(quitRush); return true; } };
  glFightMusic(m.phase === 2 ? B.boss : B.music);
  draw();
  (async () => {                                             // (InitFight: it appears; who acts first)
    await appear();
    await frames(8);
    await tell(boss2 ? T.reveal : T.near);
    status();
    if (await enemyRuns()) return;
    if (heroFirst()) return flow("player");
    await tell(T.first);
    return flow("enemy");
  })().catch(() => {});
  moved();
}
// --- the rush (his rules of the evening): the Monster Rush (every monster met or bought, once), the
// Boss Rush (the game's fixed fights: hub/gallery.py DW_BOSSES), the Full Rush (both); in the list's order or shuffled at its
// start; normal (each once) or endless (shuffled, again and again; free, open once the game is finished). As "Who wants to
// be a millionaire": the battle at position k gives 5 x k points; every 5 battles a step secures them and asks whether to go
// on (stopped there: all of them); at its end, all of them; between two steps no stop; the hero dead or the rush given up
// (RUN): half of what the last step secured. The hero healed at each battle (half the points), at each step (three
// quarters), never, or as the player chooses (asked between two battles, 5 points at first, 5 more every 5
// battles): all of them. Its entry (his prices, the same evening): a point a monster, 5 a boss among those it
// fights; in a shuffled order, its entry and its points half as much again. An enemy that runs away: the battle passed. hub/bonus.py (rush_points,
// rush_kept) counts the same. ---
const GL_RUSH_KINDS = ["monsters", "bosses", "full"], GL_RUSH_LENGTHS = ["normal", "endless"], GL_RUSH_HEALS = ["none", "five", "each", "choice"];
const GL_RUSH_STEP = 5, GL_RUSH_GAIN = 5, GL_RUSH_PCT = { none: 100, five: 75, each: 50, choice: 100 };
const glRushHeal = (done) => 5 * (1 + Math.floor(done / GL_RUSH_STEP));     // (hub/bonus.py rush_heal)
const GL_RUSH_FEE = { monster: 1, boss: 5, random: 1.5 };
// (R: the rush or its settings: its healing, its order; shuffled: x1.5)
const glRushPoints = (done, R) => Math.floor(Math.floor(GL_RUSH_GAIN * done * (done + 1) / 2) * GL_RUSH_PCT[R.heal] * (R.order === "random" ? GL_RUSH_FEE.random * 100 : 100) / 10000);
const glRushKept = (done, outcome, R) => (outcome === "out" ? Math.floor(glRushPoints(Math.floor(done / GL_RUSH_STEP) * GL_RUSH_STEP, R) / 2) : glRushPoints(done, R));
function glRushPool(kind) {
  const boss = new Set(GL.data.battle.bosses || []);
  return GL.data.models.filter((m) => m.kind === "monsters" && glMet(m) && (kind === "full" || (kind === "bosses") === boss.has(m.n)));
}
// the endless one: open once the game is finished (or the tab unlocked whatever was played)
const glRushEndless = () => !GL.bonus || GL.bonus.finished || unlocked(GL.key, "monsters");
// the most it can give (every battle won; endless: none to tell) and its entry (none for a hero who cheated, nor endless)
function glRushPlan(c) {
  const pool = glRushPool(c.kind), most = c.length === "normal" ? glRushPoints(pool.length, c) : 0;
  const cheated = glFighter().cheated, boss = new Set(GL.data.battle.bosses || []);
  const base = pool.reduce((a, m) => a + (boss.has(m.n) ? GL_RUSH_FEE.boss : GL_RUSH_FEE.monster), 0);
  return { pool, most, fee: cheated || c.length !== "normal" ? 0 : Math.round(base * (c.order === "random" ? GL_RUSH_FEE.random : 1)) };
}
function glRushSetup() {
  let o = {};
  try { o = JSON.parse(store("hub.gallery.rush") || "{}") || {}; } catch (e) { o = {}; }
  const c = { kind: GL_RUSH_KINDS.includes(o.kind) ? o.kind : o.kind === "mixed" ? "full" : "monsters", order: o.order === "random" ? "random" : "list",
              length: GL_RUSH_LENGTHS.includes(o.length) ? o.length : "normal", heal: GL_RUSH_HEALS.includes(o.heal) ? o.heal : "none", group: o.group === "one" ? "one" : "normal" };
  const opt = (group, v, label, on, off) => `<button type="button" role="radio" class="opt" aria-checked="${on}" data-g="${group}" data-v="${v}"${off ? " disabled" : ""}>${esc(label)}</button>`;
  const box = modal(`<h2 class="t h2">${esc(t("gl.rush"))}</h2><p class="muted small">${esc(t("gl.rush.desc"))}</p><div class="rushset"></div>
    <p class="muted small">${esc(t("gl.rush.rules", { p: glPointsName() }))}</p><p class="rushcost"></p>`, "rush");
  box.querySelector(".acts").insertAdjacentHTML("afterbegin", `<button type="button" class="btn btn-a" id="rush-go" data-first></button>`);
  const set = box.querySelector(".rushset"), goBtn = box.querySelector("#rush-go"), cost = box.querySelector(".rushcost"), p = glPointsName();
  const draw = () => {
    if (c.length === "endless" && !glRushEndless()) c.length = "normal";
    if (c.length === "endless") c.order = "random";                  // (endless: shuffled)
    const n = (k) => glRushPool(k).length;
    const list = glFighters(), now = glFighterOf();
    set.innerHTML = (list.length ? `<span class="strong">${esc(t("gl.fight.hero"))}</span><select class="sel" id="rush-who" aria-label="${esc(t("gl.fight.hero"))}">${list.map((a) => `<option value="${esc(a.id)}"${a === now.adventure ? " selected" : ""}>${esc(glLogName(a))}</option>`).join("")}</select>` : "") +
      `<span class="strong">${esc(t("gl.rush.kind"))}</span><div class="opts" role="radiogroup">${GL_RUSH_KINDS.map((k) => opt("kind", k, `${t("gl.rush.kind." + k)} (${n(k)})`, c.kind === k, !n(k))).join("")}</div>
      ${GL.data.battle.scenes ? `<span class="strong">${esc(t("gl.rush.group"))}</span><div class="opts" role="radiogroup">${["one", "normal"].map((k) => opt("group", k, t("gl.rush.group." + k), c.group === k)).join("")}</div>` : ""}
      <span class="strong">${esc(t("gl.rush.order"))}</span><div class="opts" role="radiogroup">${opt("order", "list", t("gl.rush.order.list"), c.order === "list", c.length === "endless")}${opt("order", "random", t("gl.rush.order.random"), c.order === "random")}</div>
      <span class="strong">${esc(t("gl.rush.length"))}</span><div class="opts" role="radiogroup">${opt("length", "normal", t("gl.rush.length.normal"), c.length === "normal")}${
        glRushEndless() ? opt("length", "endless", t("gl.rush.length.endless"), c.length === "endless") : opt("length", "endless", t("gl.rush.length.endless.locked"), false, true)}</div>
      <span class="strong">${esc(t("gl.rush.heal"))}</span><div class="opts" role="radiogroup">${GL_RUSH_HEALS.map((k) => opt("heal", k, t("gl.rush.heal." + k, { share: GL_RUSH_PCT[k] }), c.heal === k)).join("")}</div>`;
    set.querySelectorAll(".opt").forEach((b) => (b.onclick = () => { c[b.dataset.g] = b.dataset.v; draw(); }));
    if ($("rush-who")) $("rush-who").onchange = (ev) => { store("hub.gallery.fighter", ev.target.value); draw(); };
    const plan = glRushPlan(c), short = plan.fee - GL.bonus.left;
    cost.hidden = c.length === "endless";                            // (endless: free, no price)
    cost.textContent = t(plan.fee ? "gl.rush.cost" : "gl.rush.cost.free", { fee: plan.fee, most: plan.most, p });
    goBtn.textContent = plan.fee ? t("gl.rush.start", { fee: plan.fee, p }) : t("gl.rush.start.free");
    goBtn.disabled = !plan.pool.length || short > 0;
    goBtn.title = !plan.pool.length ? t("gl.rush.none") : short > 0 ? t("bonus.short", { n: short, p, name: t("gl.rush") }) : "";
  };
  draw();
  goBtn.onclick = async () => {
    const plan = glRushPlan(c), [platform, game] = GL.key.split("/");
    store("hub.gallery.rush", JSON.stringify(c)); box.remove();
    if (plan.fee) { try { GL.bonus = await api("rush_start", { platform, game, lang: LANG, fee: plan.fee }); glPoints(); } catch (e) { toast(e.message, true); return; } }
    glRushStart(c);
  };
}
function glRushStart(c) {
  const pool = glRushPool(c.kind);
  if (!pool.length) { toast(t("gl.rush.none"), true); return; }
  if (GL.data.battle.scenes) {                               // (DQ IV: its port fights them, in the order drawn here)
    // (the enemies: "1 enemy" alone, bosses too; "Normal" a group of the game's with it, a boss's own fight)
    glPortBattles(c.order === "random" ? glShuffle([...pool]) : [...pool], { heal: c.heal, random: c.order === "random", endless: c.length === "endless", points: GL.bonus.left, groups: c.group !== "one" });
    return;
  }
  const fighter = glFighter();                               // (the hero of the save chosen, for the whole rush)
  GL.rush = { ...c, pool, queue: [], total: c.length === "endless" ? Infinity : pool.length, done: 0, state: "fight", ended: false, gained: 0, hero: null,
              fighter, cheated: fighter.cheated };
  glRushNext(false);
}
// DQ IV's battles (as Dragon Warrior's: in the hub's page): its port fights them from the
// adventure log chosen, a monster alone on its scenery or a boss's own fight, one after the other (bestiary4.js b4Battle);
// its points (a rush's) and its losses (a battle alone's) noted by it, the hub follows them (glFollow)
async function glPortBattles(ms, opts) {
  const pick = glFighterOf(), info = LIB.info[GL.key];
  if (!pick) { toast(t("gl.fight.hero.none4"), true); return false; }
  const code = info ? gameLanguage(GL.key, info.languages.map((l) => l.code)) : "en-us", { scenery, ...more } = opts;
  const plan = { fights: ms.map((m) => ({ monster: m.n, row: m.row, scenery: m.battle, chosen: scenery || null })), heal: "none", random: false, endless: false, duel: false, ...more };
  return b4Battle(ms[0], plan, { game: GL.key, code, slot: pick.adventure.log, saves: pick.adventure.mode });
}
function glRushNext(again) {
  const R = GL.rush;
  if (!R.queue.length) R.queue = R.order === "random" ? glShuffle([...R.pool]) : [...R.pool];
  R.state = "fight";
  glFight(R.queue.shift(), again ? null : $("gl-grid"), again ? 1 : 0, R);
}
const glShuffle = (a) => { for (let i = a.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [a[i], a[j]] = [a[j], a[i]]; } return a; };
// a battle of the rush passed (won, or the enemy ran away)
function glRushDone() {
  const R = GL.rush;
  if (!R || R.ended || R.state !== "fight") return;
  R.done++; R.state = "between";
}
// the hero dead in a battle alone: 10 points lost, at most those left (hub/bonus.py duel_lost)
async function glDuelLost() {
  if (!GL.bonus) return;
  const [platform, game] = GL.key.split("/");
  try { const r = await api("duel_lost", { platform, game, lang: LANG }); GL.bonus = r; glPoints(); if (r.lost) toast(t("gl.duel.lost", { n: r.lost, p: glPointsName() })); }
  catch (e) { toast(e.message, true); }
}
// the rush's room closed before its end (a click outside it while nothing can be asked, another page): given up
function glRushStop() { glRushEnd("out", true); }
async function glRushEnd(outcome, closing) {
  const R = GL.rush;
  if (!R || R.ended) return 0;
  R.ended = true; R.state = "over";
  const [platform, game] = GL.key.split("/");
  try { const r = await api("rush_end", { platform, game, lang: LANG, done: R.done, outcome, heal: R.heal, random: R.order === "random", adventure: R.fighter.id }); R.gained = r.gained; GL.bonus = r; glPoints(); }
  catch (e) { toast(e.message, true); }
  if (closing && R.done) toast(R.cheated ? t("gl.rush.cheated", { p: glPointsName() }) : t("gl.rush.result", { points: R.gained, p: glPointsName() }));
  return R.gained;
}

// the battle's music, from its start (a new battle), in the jukebox's player
async function glFightMusic(id) {
  if (typeof JB === "undefined" || !id) return;
  try { await glMusicBuffer(id); } catch (e) { return; }
  const tr = GL.tracks && GL.tracks.list.find((x) => x.id === id);
  if (!tr || !GL.room || !GL.room.closed) return;
  GL.music = id; GL.musicWant = id;
  jbPlay(0, [tr], GL.key);
}
