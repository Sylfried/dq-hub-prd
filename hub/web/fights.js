// A monster's battle as the game's own engine plays it (hub/gallery4.py dq4_view, recorded: 30 pictures a second): its actions, its effects, the camera's moves
// and the sounds with them, a boss's changes of form; played over the scenery of its sheet (glossary.js glFight), a pixel of the game a whole number of the screen's.
"use strict";

const FT = { kept: new Map() };
const FT_FPS = 30, FT_KEEP = 24;
const ftName = (a) => { const n = (GL.data.actions || {})[a]; return !n ? t("jb.sfx.k.special") : n.startsWith("k.") ? t("jb.sfx." + n) : n; };
// what a monster does, or its change into the form `to`: its pictures and its sounds ready; null without the engine
function ftView(n, to) {
  const id = [GL.key, n, to].join(), had = FT.kept.get(id);
  FT.kept.delete(id);
  const v = had || fetch(`/gallery/${GL.key}/view.${n}${to ? "." + to : ""}.json`).then((r) => (r.ok ? r.json() : null)).then(async (d) => {
    if (!d) return null;
    const all = [...new Set(d.cells.map((c) => c[0]))];
    d.img = new Map(await Promise.all(all.map(async (x) => [x, await picture(`/gallery/${GL.key}/res.m${String(x).padStart(3, "0")}.png`)])));
    [...new Set((d.acts || [d]).flatMap((a) => a.sounds.map((s) => s[1])))].forEach((s) => glFetchSound(ftSound(s)));
    return d;
  }).catch(() => null);
  FT.kept.set(id, v);
  for (const old of FT.kept.keys()) if (FT.kept.size > FT_KEEP) FT.kept.delete(old); else break;
  return v;
}
const ftSound = (n) => "SE" + String(n).padStart(4, "0");
// one of them played over the monster's place (place.fight: glFight's); -> played to its end; a click meanwhile, or another picture there, ends it
function ftPlay(place, view, run) {
  const F = place.fight, box = [place.clientWidth, place.clientHeight], cv = document.createElement("canvas"), g = cv.getContext("2d");
  const ox = Math.ceil(F.at[0] / F.k), oy = Math.ceil(F.at[1] / F.k);
  cv.className = "ftcv"; cv.width = ox + Math.ceil((box[0] - F.at[0]) / F.k); cv.height = oy + Math.ceil((box[1] - F.at[1]) / F.k);
  Object.assign(cv.style, { left: F.at[0] - ox * F.k + "px", top: F.at[1] - oy * F.k + "px", width: cv.width * F.k + "px", height: cv.height * F.k + "px" });
  place.append(cv); F.cv.style.visibility = "hidden";
  const sounds = [...run.sounds].sort((a, b) => a[0] - b[0]), t0 = performance.now();
  let shown = -1, moved_ = false;
  return new Promise((done) => {
    const end = (whole) => {
      cancelAnimationFrame(place.ftraf); place.ftraf = 0; place.ftend = null;
      cv.remove();
      if (F === place.fight) { F.cv.style.visibility = ""; if (moved_ && F.look) F.look(null); glRest(F.p); }
      done(whole);
    };
    place.ftend = () => end(false);
    const tick = (now) => {
      const i = Math.floor((now - t0) / 1000 * FT_FPS);
      if (F !== place.fight || !cv.isConnected) return end(false);
      while (sounds.length && sounds[0][0] <= i) glSound(ftSound(sounds.shift()[1]));
      if (i >= run.frames.length) return end(true);
      if (i !== shown) {
        shown = i;
        const [pieces, camera, fade] = run.frames[i];
        if (F.look && (camera || moved_)) { F.look(camera); moved_ = !!camera; }
        g.setTransform(1, 0, 0, 1, 0, 0); g.globalAlpha = 1; g.clearRect(0, 0, cv.width, cv.height); g.imageSmoothingEnabled = false;
        for (const [c, a, b, c2, d, e, f, alpha] of pieces) {
          const [m, x, y, w, h] = view.cells[c], img = view.img.get(m);
          if (!img) continue;
          g.setTransform(a, b, c2, d, e + ox, f + oy); g.globalAlpha = alpha / 255; g.drawImage(img, x, y, w, h, 0, 0, w, h);
        }
        if (fade) { g.setTransform(1, 0, 0, 1, 0, 0); g.globalAlpha = fade[3]; g.fillStyle = `rgb(${fade.slice(0, 3).map((v) => Math.round(v * 255)).join()})`; g.fillRect(0, 0, cv.width, cv.height); }
      }
      place.ftraf = requestAnimationFrame(tick);
    };
    place.ftraf = requestAnimationFrame(tick);
  });
}
// a sheet's actions: a button each, named as the game names them (two alike: numbered), the next one by a click on the monster
async function ftActs(place, bar, f, stances) {
  const want = (place.ftwant = {});
  bar.innerHTML = "";
  const views = (await Promise.all((stances || [f.n]).map((n) => ftView(n)))).filter(Boolean), runs = views.flatMap((v) => v.acts.map((run) => ({ v, run })));
  if (place.ftwant !== want || !bar.isConnected) return;
  const names = runs.map((x) => { const s = ftName(x.run.action); return s[0].toUpperCase() + s.slice(1); });
  bar.innerHTML = `<div class="slide">${runs.map((x, i) => {
    const same = names.filter((s) => s === names[i]).length > 1 ? names.slice(0, i + 1).filter((s) => s === names[i]).length : 0;
    return `<button type="button" class="btn small ftact" data-i="${i}">${glIcon("M7 5l12 7-12 7z", 13)}<span>${esc(names[i])}${same ? ` ${same}` : ""}</span></button>`;
  }).join("")}</div>`;
  slideRow(bar.firstChild);
  if (runs.length) arrowList(bar.firstChild, ".ftact", null, true);
  let next = 0;
  const play = async (i) => {
    if (place.ftend || place.ftbusy || !place.fight || !runs.length) return;
    next = (i + 1) % runs.length;
    const b = bar.querySelector(`[data-i="${i}"]`);
    b.classList.add("on");
    await ftPlay(place, runs[i].v, runs[i].run);
    b.classList.remove("on");
  };
  bar.querySelectorAll(".ftact").forEach((b) => (b.onclick = () => play(+b.dataset.i)));
  place.classList.toggle("ftclick", !!runs.length);
  place.title = runs.length ? t("gl.view.act") : "";
  place.onclick = () => (place.ftbusy ? place.ftend && place.ftend() : play(next));      // (a change of form under way: ended at once)
}
// a boss's change of form, as the game plays it -> once over (nothing without the engine)
async function ftChange(place, from, to) {
  place.ftbusy = true;
  if (place.ftend) place.ftend();
  const v = await busy(place, ftView(from, to));
  if (v && place.fight && place.isConnected) await ftPlay(place, v, v);
  place.ftbusy = false;
}
