// A monster's battle as the game's own engine plays it (hub/gallery4.py dq4_view, recorded: 30 pictures a second): its actions, its effects, the camera's moves
// and the sounds with them, a boss's changes of form; played over the scenery of its sheet (glossary.js glFight), a pixel of the game a whole number of the screen's.
"use strict";

const FT = { kept: new Map() };
const FT_FPS = 30, FT_KEEP = 24;
const ftName = (a) => { const n = (GL.data.actions || {})[a]; return !n ? t("jb.sfx.k.special") : n.startsWith("k.") ? t("jb.sfx." + n) : n; };
// what a monster does (its number, or b<row>.<which of them> in a fight of the story), or its change into the form `to`: its pictures and its sounds ready; null without the engine
function ftView(n, to) {
  const id = [GL.key, n, to].join(), had = FT.kept.get(id);
  FT.kept.delete(id);
  const v = had || fetch(`/gallery/${GL.key}/view.${n}${to ? "." + to : ""}.json`).then((r) => (r.ok ? r.json() : null)).then(async (d) => {
    if (!d) return null;
    const all = [...new Set(d.cells.map((c) => c[0]))];
    (d.solids || []).forEach((s) => (s.data = Uint8Array.from(atob(s.picture), (c) => c.charCodeAt(0))));      // (the effects' 3D models: ports/dq456/core/battle_view.py)
    d.img = new Map(await Promise.all(all.map(async (x) => [x, await picture(`/gallery/${GL.key}/res.m${String(x).padStart(3, "0")}.png`)])));
    [...new Set((d.acts || [d]).flatMap((a) => a.sounds.map((s) => s[1])))].forEach((s) => glFetchSound(ftSound(s)));
    return d;
  }).catch(() => null);
  FT.kept.set(id, v);
  for (const old of FT.kept.keys()) if (FT.kept.size > FT_KEEP) FT.kept.delete(old); else break;
  return v;
}
const ftSound = (n) => "SE" + String(n).padStart(4, "0");
// the pictures of an action that go at some time from one side of the game's screen to the other, not faded towards their sides (a glow on the ground, a wave, a tint: the place is wider than that
// screen, their sides would show): {cell: 1, as much wider as the place is; 2, of one colour and as high as the screen: the whole place}
function ftWide(view, run) {
  if (run.wide) return run.wide;
  const half = GL.data.battle.w / 2 - 6, out = (run.wide = new Map());
  for (const [pieces] of run.frames) for (const [c, a, b, c2, d, e] of pieces) {
    const [n, u, v, w, h] = view.cells[c], xs = [e, e + a * w, e + c2 * h, e + a * w + c2 * h], pic = view.img.get(n);
    if (out.has(c) || !pic || Math.min(...xs) > -half || Math.max(...xs) < half) continue;
    const { data, width } = glTexels(pic), at = (x, y) => 4 * ((v + y) * width + u + x), side = (x) => { let sum = 0; for (let y = 0; y < h; y++) sum += data[at(x, y) + 3]; return sum / h; };
    let plain = Math.abs(b) * w + Math.abs(d) * h > 150;
    for (let y = 0; y < h && plain; y++) for (let x = 0; x < w && plain; x++) plain = [0, 1, 2, 3].every((j) => data[at(x, y) + j] === data[at(0, 0) + j]);
    out.set(c, plain ? 2 : +(side(1) > 24 && side(w - 2) > 24));
  }
  return out;
}
// one of them played by the monster `who` of the place (place.fight: glFight's), the others at rest beside it, seen from where the camera goes; -> played to its end; a click meanwhile, or another picture there, ends it
function ftPlay(place, view, run, who = 0) {
  const F = place.fight, box = [place.clientWidth, place.clientHeight], cv = document.createElement("canvas"), g = cv.getContext("2d"), alone = !view.troop;
  const ox = Math.ceil(F.at[0] / F.k), oy = Math.ceil(F.at[1] / F.k), x0 = ox + (alone ? F.men[who].x : 0);
  const hide = (all) => F.men.forEach((m, i) => (m.cv.style.visibility = all || view.all || i === who ? "hidden" : ""));      // (view.all: its pictures hold all of them)
  cv.className = "ftcv"; cv.width = ox + Math.ceil((box[0] - F.at[0]) / F.k); cv.height = oy + Math.ceil((box[1] - F.at[1]) / F.k);
  Object.assign(cv.style, { left: F.at[0] - ox * F.k + "px", top: F.at[1] - oy * F.k + "px", width: cv.width * F.k + "px", height: cv.height * F.k + "px" });
  F.stage.append(cv); hide();
  const img = new ImageData(cv.width, cv.height), wide = ftWide(view, run), more = Math.max(1, Math.max(F.at[0], box[0] - F.at[0]) / F.k / (GL.data.battle.w / 2));
  const sounds = [...run.sounds].sort((a, b) => a[0] - b[0]), t0 = performance.now();
  let shown = -1, moved_ = false;
  return new Promise((done) => {
    const end = (whole) => {
      cancelAnimationFrame(place.ftraf); place.ftraf = 0; place.ftend = null;
      cv.remove();
      if (F === place.fight) { F.men.forEach((m) => (m.cv.style.visibility = "")); if (moved_) F.look(null); glRest(F.men[who].p); }
      done(whole);
    };
    place.ftend = () => end(false);
    const tick = (now) => {
      const i = Math.max(0, Math.floor((now - t0) / 1000 * FT_FPS));      // (a frame's time may be a little before t0)
      if (F !== place.fight || !cv.isConnected) return end(false);
      while (sounds.length && sounds[0][0] <= i) glSound(ftSound(sounds.shift()[1]));
      if (i >= run.frames.length) return end(true);
      if (i !== shown) {
        shown = i;
        const [pieces, camera, fade, solids = [], under] = run.frames[i];
        if (camera || moved_) { F.look(camera); moved_ = !!camera; hide(moved_ && !alone); }
        img.data.fill(0); img.rim = [];
        const deep = () => solids.forEach(([n, color, placed, xy]) => glSolid(img, view.solids[n], color, placed, xy, x0, oy));
        pieces.forEach(([c, a, b, c2, d, e, f, alpha], at) => {
          const [n, ...cell] = view.cells[c], tex = view.img.get(n), as = wide.get(c), s = as ? more : 1;
          if (at === under) deep();
          if (!tex) return;
          if (as === 2) glPiece(img, glTexels(tex), cell, cv.width / cell[2], 0, 0, cv.height / cell[3], 0, 0, alpha / 255);
          else glPiece(img, glTexels(tex), cell, a * s, b, c2 * s, d, e * s + x0, f + oy, alpha / 255);
        });
        if (!(under < pieces.length)) deep();
        g.putImageData(glJoined(img), 0, 0);
        if (fade) { g.globalAlpha = fade[3]; g.fillStyle = `rgb(${fade.slice(0, 3).map((v) => Math.round(v * 255)).join()})`; g.fillRect(0, 0, cv.width, cv.height); }
      }
      place.ftraf = requestAnimationFrame(tick);
    };
    place.ftraf = requestAnimationFrame(tick);
  });
}
// The names of the monsters of a battle over them, in windows of the game's as while it asks what to do (all: [[a name, how many of them (none: not said), the middle of their group, how high they
// reach], from left to right], in the game's pixels); a window's pixel: 0.8 of a monster's (Dragon Warrior, Dragon Quest: as big), a whole number of the screen's; they never cover each other
async function ftNames(place, all) {
  const F = place.fight, foot = F && F.at[1] - (Math.max(...all.map((o) => o[3])) + 4) * F.k;
  if (F) await ftPlates(place, all.map(([name, many, mid]) => [esc(name) + (many ? `<small>×${many}</small>` : ""), F.at[0] + mid * F.k, foot]), Math.max(1, Math.round(F.k * (devicePixelRatio || 1) * .8)), false, () => F === place.fight);
}
// Windows of the game's over a picture: all: [[what it says, its middle, its foot, in the page's pixels]], from left to right; s: how many of the screen's pixels one of theirs takes; those that
// would cover each other: side by side, or (up) one above the other; still: the picture is the one they are for
async function ftPlates(place, all, s, up, still = () => true) {
  const frame = await picture(`/gallery/${GL.key}/window.png`), d = devicePixelRatio || 1, r = place.getBoundingClientRect(), on = (v, from) => Math.round((from + v) * d) / d - from;      // (on the screen's own pixels: its tiles meet without a line between them)
  if (!place.isConnected || !still()) return;
  place.querySelectorAll(".ftnames").forEach((x) => x.remove());
  const box = Object.assign(document.createElement("div"), { className: "ftnames" });
  box.style.cssText = `--s: ${s / d}px; --f: ${alNes() ? 8 : 13}; font-family: "${glFamily()}", sans-serif`;      // (--f: how many of them a letter is high)
  box.innerHTML = all.map(([html]) => `<span class="gwin"><canvas></canvas>${html}</span>`).join("");
  place.append(box);
  const els = [...box.children], W = place.clientWidth, w = els.map((x) => Math.ceil(x.getBoundingClientRect().width * d) / d), h = els.map((x) => x.offsetHeight), gap = 2.5 * s / d;
  const at = all.map(([, mid], i) => mid - w[i] / 2), top = all.map(([, , foot], i) => foot - h[i]);
  if (up) at.forEach((x, i) => {
    at[i] = Math.max(gap, Math.min(W - gap - w[i], x));
    for (let j = 0; j < i; j++) if (at[i] < at[j] + w[j] && at[j] < at[i] + w[i] && top[i] < top[j] + h[j] && top[j] < top[i] + h[i]) { top[i] = top[j] - h[i]; j = -1; }
  });
  else {
    for (let i = 1; i < at.length; i++) at[i] = Math.max(at[i], at[i - 1] + w[i - 1] + gap);
    const last = at.length - 1, off = all.reduce((sum, [, mid], i) => sum + at[i] + w[i] / 2 - mid, 0) / at.length, moved = Math.max(-at[0] + gap, Math.min(W - gap - at[last] - w[last], -off));
    at.forEach((x, i) => (at[i] = x + moved));
  }
  els.forEach((x, i) => Object.assign(x.style, { width: w[i] + "px", left: on(at[i], r.left) + "px", top: on(Math.max(gap, top[i]), r.top) + "px" }));
  els.forEach((x, i) => glPlate(x.firstChild, frame, Math.round(w[i] * d), Math.round(x.getBoundingClientRect().height * d), 8 * s));
}
// a frame of the game's windows (3 x 3 tiles of 8 pixels) painted whole, w x h of the screen's pixels, its tiles k of them wide
function glPlate(cv, frame, w, h, k) {
  const g = cv.getContext("2d"), X = [0, k, w - k, w], Y = [0, k, h - k, h];
  cv.width = w; cv.height = h; g.imageSmoothingEnabled = false;
  for (let i = 0; i < 9; i++) { const x = i % 3, y = Math.floor(i / 3); g.drawImage(frame, 8 * x, 8 * y, 8, 8, X[x], Y[y], X[x + 1] - X[x], Y[y + 1] - Y[y]); }
}
// What the monsters of a sheet do: a row a kind of them (men: glFight's troop), a button an action, named as the game names it (two alike: numbered); a click on one of them plays its next one.
// row: the fight of the story they are met in together, none: one alone (stances: the numbers it plays the actions of)
async function ftActs(place, bar, men, row, stances) {
  const want = (place.ftwant = {}), kinds = [...Map.groupBy(men.keys(), (i) => men[i][0].n).values()].sort((a, b) => !!men[b[0]][0].boss - !!men[a[0]][0].boss || a[0] - b[0]);
  bar.innerHTML = "";
  const view = (i) => ftView(row == null ? men[i][0].n : `b${row}.${i}`);
  const all = await Promise.all(kinds.map(async (at) => (await Promise.all(row == null && stances ? stances.map((n) => ftView(n)) : [view(at[0])])).flatMap((v, w) => (v ? v.acts.map((run, i) => ({ w, i, run })) : []))));
  if (place.ftwant !== want || !bar.isConnected) return;
  bar.innerHTML = kinds.map((at, k) => {
    const names = all[k].map((x) => { const s = ftName(x.run.action); return s[0].toUpperCase() + s.slice(1); });
    return !names.length ? "" : `<div class="ftrow">${kinds.length > 1 ? `<span class="ftwho">${esc(glName(men[at[0]][0]))}</span>` : ""}<div class="slide">${names.map((name, i) => {
      const same = names.filter((s) => s === name).length > 1 ? names.slice(0, i + 1).filter((s) => s === name).length : 0;
      return `<button type="button" class="btn small ftact" data-k="${k}" data-i="${i}">${glIcon("M7 5l12 7-12 7z", 13)}<span>${esc(name)}${same ? ` ${same}` : ""}</span></button>`;
    }).join("")}</div></div>`;
  }).join("");
  bar.querySelectorAll(".slide").forEach((s) => { slideRow(s); arrowList(s, ".ftact", null, true); });
  const next = kinds.map(() => 0), turn = kinds.map(() => 0);      // (each kind's next action; which of several alike plays it: each in its turn)
  const play = async (k, i, who = kinds[k][turn[k]++ % kinds[k].length]) => {
    if (place.ftend || place.ftbusy || !place.fight || !all[k].length) return;
    next[k] = (i + 1) % all[k].length;
    const { w, i: at } = all[k][i], b = bar.querySelector(`[data-k="${k}"][data-i="${i}"]`), v = await (row == null && stances ? ftView(stances[w]) : view(who));
    if (!v || place.ftend || !b.isConnected) return;
    b.classList.add("on");
    await ftPlay(place, v, v.acts[at], who);
    b.classList.remove("on");
  };
  bar.querySelectorAll(".ftact").forEach((b) => (b.onclick = () => play(+b.dataset.k, +b.dataset.i)));
  place.classList.toggle("ftclick", all.some((x) => x.length));
  place.title = all.some((x) => x.length) ? t("gl.view.act") : "";
  place.onclick = (ev) => {
    if (place.ftbusy) { if (place.ftend) place.ftend(); return; }      // (a change of form under way: ended at once)
    const F = place.fight, box = place.getBoundingClientRect();
    if (!F) return;
    const px = (ev.clientX - box.left - F.at[0]) / F.k, py = (ev.clientY - box.top - F.at[1]) / F.k;
    const who = men.map(([m, x, y], i) => [Math.hypot(x - px, y - glExtent(m)[1] / 2 - py), i]).sort((a, b) => a[0] - b[0])[0][1], k = kinds.findIndex((at) => at.includes(who));      // (the one whose middle is the nearest)
    play(k, next[k], who);
  };
}
// a boss's change of form, as the game plays it -> it, once over (nothing without the engine)
async function ftChange(place, from, to) {
  place.ftbusy = true;
  if (place.ftend) place.ftend();
  const v = await busy(place, ftView(from, to));
  if (v && place.fight && place.isConnected) await ftPlay(place, v, v);
  place.ftbusy = false;
  return v;
}
