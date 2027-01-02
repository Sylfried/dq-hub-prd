// The battles of the bestiary, the skills and the groups: one picture, the game's whole one, its scenery (maps4.js m4Battle), its monsters at rest, and what they do as the game's own engine plays it
// (hub/gallery4.py dq4_view, recorded: 30 pictures a second): their actions, their effects, the camera's moves and the sounds with them, a boss's changes of form.
"use strict";

const FT = { kept: new Map() };
const FT_FPS = 30, FT_BEGINS = 33, FT_KEEP = 400, FT_HEARD = 2000;            // (ms the sounds of an action are waited for at most)
const ftName = (a) => { const n = (GL.data.actions || {})[a]; return !n ? t("jb.sfx.k.special") : n.startsWith("k.") ? t("jb.sfx." + n) : n; };
// what a monster does (its number, or b<row>.<which of them> in a fight of the story), or its change into the form `to`: its pictures ready, its sounds on their way (heard); null without the engine
function ftView(n, to) {
  const id = [GL.key, n, to].join(), had = FT.kept.get(id);
  FT.kept.delete(id);
  const v = had || fetch(`/gallery/${GL.key}/view.${n}${to ? "." + to : ""}.json`).then((r) => (r.ok ? r.json() : null)).then(async (d) => {
    if (!d) return null;
    const all = [...new Set(d.cells.map((c) => c[0]))];
    (d.solids || []).forEach((s) => (s.data = Uint8Array.from(atob(s.picture), (c) => c.charCodeAt(0))));      // (the effects' 3D models: ports/dq456/core/battle_view.py)
    d.img = new Map(await Promise.all(all.map(async (x) => [x, await picture(`/gallery/${GL.key}/res.m${String(x).padStart(3, "0")}.png`)])));
    d.cells.forEach((c) => { const pic = d.img.get(c[0]); if (pic) { c[1] -= pic.width * Math.floor(c[1] / pic.width); c[2] -= pic.height * Math.floor(c[2] / pic.height); } });      // (a texture goes on beyond its edges: Psaro's other colours)
    d.heard = atMost(Promise.all([...new Set([...(d.acts || [d]), ...(d.scene ? [d.scene] : [])].flatMap((a) => a.sounds.map((s) => Math.abs(s[1]))))].map((s) => glFetchSound(ftSound(s)))), FT_HEARD);
    await ftWords(d).catch(() => {});
    return d;
  }).catch(() => null);
  FT.kept.set(id, v);
  for (const old of FT.kept.keys()) if (FT.kept.size > FT_KEEP) FT.kept.delete(old); else break;
  return v;
}
// what the game's window says meanwhile (a view's `said`: [[a frame, ...]], [a frame] alone: it closes): its texts, in the language the game shows, read once a game, again for a view recorded since; the
// party's first who has what is shown is who does it, the party's by their names in the adventure followed as it is said (ftSay; FT_HERO, their number after it; "$": where a name may be cut: hub/gallery4.py NOBODY)
// (the monster the party's are tried on is a dummy: the game's own words, as it names it)
const ftDummy = (text) => text && text.replace(new RegExp(GL.data.dummy_as.map((x) => x.replace(/[.*+?^${}()|[\]\\]/g, "\\$&").replace(/\s+/g, "\\s*")).join("|"), "gi"), (x) => (x[0] === x[0].toUpperCase() ? t("gl.sk.dummy") : t("gl.sk.dummy").toLowerCase()));
const FT_HERO = /\u00a4(\d*)/g, ftTexts = (again) => { const k = GL.key + LANG; if (again || FT.said !== k) { FT.said = k; FT.texts = fetch(`/gallery/${GL.key}/said.${LANG}.json`).then((r) => (r.ok ? r.json() : {})).catch(() => ({})); } return FT.texts; };
async function ftWords(view) {
  if (!(view.acts || []).some((a) => (a.said || []).length)) return;
  const told = (await ftTexts())[view.name] || (await ftTexts(true))[view.name] || [], all = /^[swcu]/.test(view.name) ? told.map((a) => a.map(ftDummy)) : told;
  view.acts.forEach((a, i) => { let n = 0; a.words = (a.said || []).map(([at, ...what]) => { if (!what.length) return [at, null]; const [m, ...ends] = ((a.numbers || [])[n] || [])[0] || []; return [at, ((all[i] || [])[n++] || "").replaceAll("$", ""), ends.length ? [what[1][m][3], ...ends] : null]; }); });
}
// what is said this time: a number drawn among those the game may say there (the one recorded, the least, the most: a view's `numbers`)
const ftDrawn = (words) => words.map(([at, text, roll]) => [at, text && roll ? text.replace(new RegExp(`(?<![\\d\u00a4])${roll[0]}(?!\\d)`), roll[1] + Math.floor(Math.random() * (roll[2] - roll[1] + 1))) : text]);
// An action as each message waits for its click: nothing stops in the middle of a move. What an effect still shows as the next thing is said (the game does not wait for it) is seen to its end before that
// wait, what that thing does (the one that is hit, its sound) left for after the click. one: the monster that acts (-1 - which of them), none for the party
function ftHeld({ frames: F, sounds, words, ...run }, one = null) {
  const busy = (f) => f[0].some((p) => p[0] >= 0) || f[1] || f[2] || !!(f[3] && f[3].length), ends = [], out = { ...run, frames: [], sounds: [], words: [] };
  const at_rest = new Map(F[0][0].filter((p) => p[0] < 0).map((p) => [p[0], p])), last = new Map();      // (last: the last frame each of them is on: one that is gone stays so)
  F.forEach((f, j) => f[0].forEach((p) => { if (p[0] < 0) last.set(p[0], j); }));
  const all = (j, have, blinks) => [...[...at_rest].filter(([m]) => !have.some((p) => p[0] === m) && (m === one || (!blinks && last.get(m) >= j))).map(([, p]) => p), ...have];      // (blinks: one that is hit does; have none: all of them at rest)
  const bare = (j, blinks) => [all(j, F[j][0].filter((p) => p[0] < 0).map((p) => (F[j][1] && at_rest.has(p[0]) ? [...at_rest.get(p[0]).slice(0, 4), p[4]] : p)), blinks), null, null];      // (without the effect: seen from where the camera rests)
  const alone = (j, end) => { const have = F[j][0].map((p) => (p[0] < 0 && at_rest.has(p[0]) ? [...p.slice(0, 4), at_rest.get(p[0])[4]] : p)), more = all(end, have); return [more, F[j][1], F[j][2], ...(F[j][3] ? [F[j][3], F[j][4] + more.length - have.length] : [])]; };
  let open = false;
  for (const [n, text] of words) { if (open) ends.push(n); open = !!text; }
  const told = ([n, what]) => (what >= 400 && what < 407) || (ends.includes(n) && !sounds.some(([k, x]) => x === what && k < n));      // (the sound of a blow, or what is heard as it is said)
  let cut = 0, from = 0, left = [...words];                   // (cut: the frames whose effect was seen already)
  const go = (to) => {
    const shift = out.frames.length - from;
    for (const s of sounds) if (s[0] >= from && s[0] < to && (s[0] >= cut || told(s))) out.sounds.push([s[0] + shift, s[1]]);
    for (; left.length && left[0][0] < to; left.shift()) out.words.push([left[0][0] + shift, ...left[0].slice(1)]);
    for (let j = from; j < Math.min(to, F.length); j++) out.frames.push(j < cut ? bare(j, true) : F[j]);
    from = to;
  };
  for (const end of ends) {
    if (end >= F.length) break;
    go(end);
    if (end > cut && busy(F[end - 1])) {
      for (let j = end; j < F.length && busy(F[j]); j++) {
        for (const s of sounds) if (s[0] === j && !told(s)) out.sounds.push([out.frames.length, s[1]]);
        out.frames.push(alone(j, end)); cut = j + 1;
      }
      out.frames.push([all(end, []), null, null]);      // (one that goes away as it is said is still there: it goes after the click)
    }
  }
  go(Infinity);
  if (busy(out.frames.at(-1))) out.frames.push([all(F.length - 1, []), null, null]);
  return out;
}
// the game's message window over a battle's picture, its shape the game's (the port's ui_layout), its letters as high as those of the names over the monsters (ftNames); closed without a text
const FT_WIN = { w: 452, h: 111, foot: 14, letter: 24 };
function ftSay(place, text) {
  const { k, W, H } = place.fight || ftWhole(place), old = place.querySelector(".ftsaid");
  if (!text) { if (old) old.remove(); return; }
  const u = k * .8 * 13 / FT_WIN.letter, d = devicePixelRatio || 1, el = old || Object.assign(document.createElement("div"), { className: "ftsaid", innerHTML: "<canvas></canvas><p></p>" });
  if (!old) {
    el.setAttribute("role", "status"); el.style.cssText = `--u: ${u}px; font-family: "${glFamily()}", serif`;
    Object.assign(el.style, { left: Math.round((W - FT_WIN.w * u) / 2) + "px", top: Math.round(H - (FT_WIN.foot + FT_WIN.h) * u) + "px", width: FT_WIN.w * u + "px", height: FT_WIN.h * u + "px" });
    place.append(el);
    const w = Math.round(FT_WIN.w * u * d), h = Math.round(FT_WIN.h * u * d), frame = picture(`/gallery/${GL.key}/window.png`), draw = (x) => glPlate(el.firstChild, x, w, h, Math.round(12 * u * d));
    if (frame.img) draw(frame.img); else frame.then(draw);
  }
  el.lastChild.textContent = text.replace(FT_HERO, (_, n) => { const a = alOf(+n || 1); return a ? alCalled({ ...a, young: false }) : GL_UNKNOWN; });
}
// The messages go on by themselves, a click passing the one shown, or each waits for its click (the button beside the actions: ftHand), as the player likes, kept in this browser; a picture nothing is
// clicked on (the quiz) never waits
const FT_READ = 1300, ftByHand = (place) => store("hub.gallery.words") === "click" && place.classList.contains("ftclick");      // (ms: how long the last one stays)
function ftHand(acts) {
  if (acts.parentNode.querySelector(".fthand")) return;      // (kept from one sheet to the next)
  const b = Object.assign(document.createElement("button"), { type: "button", className: "btn small fthand", title: t("gl.view.byhand.d"), textContent: t("gl.view.byhand") }), now = () => b.setAttribute("aria-pressed", store("hub.gallery.words") === "click");
  b.onclick = () => { store("hub.gallery.words", store("hub.gallery.words") === "click" ? "" : "click"); now(); };
  now(); acts.parentNode.querySelector(".csmode, .gibgtime, .cswhere").before(b);
}
// until what is shown is passed: by a click (place.ftpass), else after ms; hand: by the click alone
function ftPass(place, ms = FT_READ, hand = ftByHand(place)) {
  return new Promise((done) => {
    const over = () => { clearTimeout(late); place.ftpass = null; place.classList.remove("ftwaits"); done(); }, late = hand ? 0 : setTimeout(over, ms);
    place.ftpass = over; place.classList.toggle("ftwaits", hand);
  });
}
const ftRun = (n, to) => ftView(n, to).then((v) => v && v.heard.then(() => v));      // (to play it: its sounds too)
const ftSound = (n) => "SE" + String(n).padStart(4, "0");
// The size of a battle's picture: the game's whole one (B.w x B.h of its pixels), each of them a whole number of the screen's, as big as its room lets it be once what goes beside and under it has its
// own (--beside, --under: style.css); told to the page (--fw, --fh: its place is exactly as large)
function ftWhole(place) {
  const B = GL.data.battle, d = devicePixelRatio || 1, room = ftRoom(place), css = getComputedStyle(room), px = (name) => parseFloat(css.getPropertyValue(name)) || 0;
  const k = Math.max(1, Math.floor(Math.min((room.clientWidth - px("--beside")) * d / B.w, (room.clientHeight - px("--under")) * d / B.h))) / d, W = B.w * k, H = B.h * k;
  room.style.setProperty("--fw", W + "px"); room.style.setProperty("--fh", H + "px");
  return { k, W, H, at: B.feet.map((v) => v * k) };
}
const ftRoom = (place) => place.closest(".glshelf, .gpsheet, .glqstage");
// drawn again (draw) once its room is larger or smaller
function ftSized(place, draw) {
  let was = "";
  if (GL.ftSized) GL.ftSized.disconnect();
  GL.ftSized = new ResizeObserver(([e]) => { const now = e.contentRect.width + "x" + e.contentRect.height; if (was && was !== now && place.isConnected) draw(); was = now; });
  GL.ftSized.observe(ftRoom(place));
}
// Monsters on a scenery (men: glLineUp's), as the game shows them, once all is there. What is already shown stays as it is: the scenery goes on when the monsters alone change, the monsters when the
// scenery alone does. -> place.fight: {k, W, H, at: where they stand, men: [{m, p: its moves at rest, cv, x, y}], box, look(a camera of the game's)}
// what it shows, read first (moves: its actions too; not recorded yet, they come after: ftMoves); null: it is all there
const ftReady = (men, map, moves) => (moves || men.some(([m]) => m.atlas && !m._atlas) || (map && !M4.maps.has(map)) ? Promise.all([glAtlases({ models: men.map(([m]) => m) }), map && m4Load(map), moves && atMost(moves, FT_HEARD)]) : null);
async function glFight(place, men, map) {
  const B = GL.data.battle, d = devicePixelRatio || 1, want = (place.want = {}), front = map && (B.scenes[map] || {}).front, { k, W, H, at } = ftWhole(place);
  const was = place.fight && place.contains(place.fight.box) ? place.fight : null, sized = !!was && [was.k, was.W, was.H, was.at].join() === [k, W, H, at].join(), who = men.map(([m, x, y]) => [m.kind, m.n, x, y]).join();
  const same = sized && was.map === map && (!map || (was.scene && was.scene.shown())), stay = sized && was.who === who;
  const [scene] = await Promise.all([same ? was.scene : map ? m4Battle(map, k, at, W, H) : null, stay ? null : glAtlases({ models: men.map(([m]) => m) })]);
  if (place.want !== want || !place.isConnected) return;
  if (!stay && place.ftend) place.ftend();
  const F = stay ? was : { k, W, H, at, who, camera: null, box: sized ? was.box : document.createElement("div"), stage: document.createElement("div") };
  if (!stay) {
    F.stage.className = "ftstage"; F.box.className = "ftbox"; Object.assign(F.box.style, { width: W + "px", height: H + "px" });
    F.men = men.map(([m, x, y]) => {
      const cv = document.createElement("canvas"), p = glPlayer(cv, glSprite(m)), px = [at[0] + x * k, at[1] + y * k].map((v) => Math.round(v * d));      // (its feet, on the screen's own pixels)
      p.k = k; glPose(p);
      Object.assign(cv.style, { left: px[0] / d + (m.at[0] - m.feet[0]) * k + "px", top: px[1] / d + (m.at[1] - m.feet[1]) * k + "px" });
      F.stage.append(cv);
      return { m, p, cv, x, y, px };
    });
  }
  F.map = map; F.scene = scene;
  if (!sized) { place.querySelectorAll(":scope > :is(.ftbox, .giq)").forEach((x) => x.remove()); place.append(F.box); }
  F.high = () => { F.stage.style.height = front && scene ? scene.row(front.at, F.camera) + "px" : ""; };      // (what of the scenery is nearer than they are, before them)
  F.look = (camera) => { F.camera = camera; if (F.scene) F.scene.look(camera); F.high(); };
  if (!same) { if (scene) { scene.show(F.box); if (F.camera) scene.look(F.camera); } else F.box.querySelectorAll(".m4cv").forEach((x) => x.remove()); }
  F.high();
  if (!stay) {
    place.querySelectorAll(".ftstage, .ftnames").forEach((x) => x.remove()); F.box.append(F.stage);
    ftRest(F.men);
  }
  if (F.box.querySelector(".glblack:not([hidden])")) csDark(F.box, false, FT_BEGINS);      // (a battle after a scene: out of the dark)
  return (place.fight = F);
}
// (monsters at rest, all from the same moment: two alike move together)
function ftRest(men) { const now = performance.now(); men.forEach(({ p }) => { p.off = false; glRest(p); if (p.anim) p.t0 = now; }); }
// a piece of a frame recorded on its way from where it was in the one before (a: 0 to 1), as glRest's (models.js gfBetween): the monsters' own alone (own: their pictures), not an effect's
function ftBetween(view, own, p, q, a) {
  const far = p.length - 3, dot = (i, j) => p[i] * q[i] + p[j] * q[j], along = (i, j) => dot(i, j) >= 0.5 * Math.hypot(p[i], p[j]) * Math.hypot(q[i], q[j]);
  if (!q || p[0] !== q[0] || Math.abs(p[far] - q[far]) > 40 || Math.abs(p[far + 1] - q[far + 1]) > 40 || (p[0] >= 0 && !(own.has(view.cells[p[0]][0]) && along(1, 2) && along(3, 4)))) return p;
  return p.map((v, k) => (k ? q[k] + (v - q[k]) * a : v));
}
// one of the actions of a view played by the monster `who` of the place, the others at rest (each drawn at the moment of its own moves: none jumps as it begins or ends), seen from where the camera goes;
// -> played to its end; what leads elsewhere meanwhile (place.ftend: another picture there, the page left) ends it at once, its sounds with it. kept: its last picture stays, until the next monsters
async function ftPlay(place, view, run, who = 0, kept = false) {
  if (!run.frames.length) return ftHear(place, run);
  if (ftByHand(place) && (run.words || []).length) run = ftHeld(run, run.of === undefined ? null : -1 - (view.troop ? who : 0));
  const F = place.fight, d = devicePixelRatio || 1, K = F.k * d, W = Math.round(F.W * d), H = Math.round(F.H * d), cv = document.createElement("canvas"), g = cv.getContext("2d");
  const troop = view.troop, one = troop ? 0 : who, [X, Y] = F.men[one].px.map((v, j) => v - (troop ? troop[0][j + 1] * K : 0));      // (where what was recorded has its middle: the feet of the one that acts, or of its fight's first)
  const sounds = [...run.sounds].sort((a, b) => a[0] - b[0]), musics = [...(run.musics || [])], words = ftDrawn(run.words || []), heard = new Set(), last = run.frames.length + (words.length && words.at(-1)[1] ? FT_READ * FT_FPS / 1000 : 0), alike = F.men.filter(({ m }) => m.n === F.men[who].m.n).length > 1;
  cv.className = "ftcv"; Object.assign(cv.style, { left: 0, top: 0, width: F.W + "px", height: F.H + "px" });
  const own = new Set(F.men.map(({ m }) => +(/m(\d+)\.png/.exec(m.atlas) || [])[1])), rest = GL.data.battle.camera;
  const paint = (i, a = 1) => {
    const [now, seen, fade, solids = [], under = now.length] = run.frames[i], [before, from] = i && a < 1 ? run.frames[i - 1] : [now, seen];
    const pieces = before === now ? now : now.map((p, j) => ftBetween(view, own, p, before[j], a)), camera = before === now || !(seen || from) ? seen : (seen || rest).map((v, j) => { const w = (from || rest)[j]; return w + (v - w) * a; });
    const list = [], deep = () => solids.forEach(([n, color, placed, xy]) => gfSolid(list, view.solids[n], color, placed, xy, K, X, Y));
    if (camera || F.camera) F.look(camera);
    pieces.forEach(([c, ...v], at) => {
      if (at === under) deep();
      if (c < 0) {                                            // (one of them as at rest: v: how much larger, its feet, its opacity)
        const { m, p, px } = F.men[troop ? -1 - c : who], [big, x, y, alpha] = v, foot = [X + x * K, Y + y * K], near = big !== 1 ? foot : foot.every((f, j) => Math.abs(f - px[j]) < K) ? px : foot.map(Math.round);
        gfModel(list, m._atlas ? m : p.m, p.shown >= 0 ? p.shown : p.m.poses[p.orient] ?? 0, K * big, near[0] + (m.at[0] - m.feet[0]) * K * big, near[1] + (m.at[1] - m.feet[1]) * K * big, alpha / 255, p.was, p.way);
        return;
      }
      const [n, ...cell] = view.cells[c], tex = view.img.get(n), [a, b, c2, e, x, y, alpha] = v;
      if (tex) gfPiece(list, tex, cell, a * K, b * K, c2 * K, e * K, X + x * K, Y + y * K, alpha / 255);
    });
    if (under >= pieces.length) deep();
    gfShow(cv, W, H, list);
    if (fade) { g.globalAlpha = fade[3]; g.fillStyle = `rgb(${fade.slice(0, 3).map((v) => Math.round(v * 255)).join()})`; g.fillRect(0, 0, W, H); g.globalAlpha = 1; }
  };
  F.men.forEach(({ p }) => (p.off = true));
  paint(0);
  F.stage.append(cv); F.stage.classList.add("playing");
  let t0 = performance.now(), said = null, passed = true;
  return new Promise((done) => {
    const due = () => (words.length ? words[0][0] : last), frame = (now) => Math.max(0, now - t0) / 1000 * FT_FPS, from = (now, at) => (t0 = now - at * 1000 / FT_FPS);      // (when what is said changes)
    const pass = () => {                                      // (on to what is said next: what is heard until then is not)
      const now = performance.now();
      passed = true;
      if (said && frame(now) < due()) { from(now, due()); while (sounds.length && sounds[0][0] < due()) sounds.shift(); }
    };
    place.ftpass = pass;
    const end = (whole) => {
      cancelAnimationFrame(place.ftraf); place.ftraf = 0; place.ftend = place.ftpass = null; place.classList.remove("ftwaits");
      if (!whole) heard.forEach((x) => x.stop());
      else if (kept) return done(whole);
      ftSay(place);
      if (F.camera) F.look(null);
      if (alike) F.men.forEach(({ p }) => { p.off = false; glPaint(p, Math.max(0, p.shown)); });
      else { F.men.forEach(({ p }, i) => { p.off = false; if (i !== who) glPaint(p, Math.max(0, p.shown)); }); glRest(F.men[who].p); glPaint(F.men[who].p, F.men[who].p.step ? F.men[who].p.step.frames[0] : 0); }      // (its moves at rest from their start, as the game does after an action)
      cv.remove(); F.stage.classList.remove("playing");
      done(whole);
    };
    place.ftend = () => end(false);
    const tick = (now) => {
      if (F !== place.fight || !cv.isConnected) return end(false);
      const waits = said && !passed && ftByHand(place) && frame(now) >= due();
      if (waits) from(now, due() - 1e-3);
      place.classList.toggle("ftwaits", !!waits);
      const at = frame(now), i = Math.floor(at);               // (a frame's time may be a little before t0)
      while (sounds.length && sounds[0][0] <= i) glSound(ftSound(sounds.shift()[1]), heard);
      while (musics.length && musics[0][0] <= i) glMusic("BGM" + String(musics.shift()[1]).padStart(2, "0"));
      if (i >= last) return end(true);
      while (words.length && words[0][0] <= i) { said = words.shift()[1]; passed = false; ftSay(place, said); }
      if (i < run.frames.length) paint(i, at - i); else paint(run.frames.length - 1);      // (what is said last still there: they go on moving at rest)
      place.ftraf = requestAnimationFrame(tick);
    };
    place.ftraf = requestAnimationFrame(tick);
  });
}
// an action nothing of which is seen: its sounds and its words alone, those there going on as they are
async function ftHear(place, run) {
  const all = [...run.sounds.map(([n, what]) => [n, false, what]), ...ftDrawn(run.words || []).map(([n, what]) => [n, true, what])].sort((a, b) => a[0] - b[0] || b[1] - a[1]), heard = new Set();
  let over = false, said = null, at = all.length ? all[0][0] : 0;
  place.ftend = () => { over = true; if (place.ftpass) place.ftpass(); };
  for (const [n, word, what] of all) {
    const ms = (n - at) * 1000 / FT_FPS, hand = word && said && ftByHand(place);
    if (ms > 0 || hand) await ftPass(place, ms, hand);
    if (over) break;
    at = n;
    if (word) ftSay(place, (said = what)); else glSound(ftSound(what), heard);
  }
  if (!over) await (said ? ftPass(place) : ftPass(place, 500, false));
  place.ftend = null; ftSay(place);
  if (over) heard.forEach((x) => x.stop());
  return !over;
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
// Which of the monsters of a place (men: glLineUp's) a click is on: the one whose middle is the nearest
function ftWhich(place, men, ev) {
  const F = place.fight, box = F && F.box.getBoundingClientRect();
  if (!F) return -1;
  const px = (ev.clientX - box.left - F.at[0]) / F.k, py = (ev.clientY - box.top - F.at[1]) / F.k;
  return men.map(([m, x, y], i) => [Math.hypot(x - px, y - glExtent(m)[1] / 2 - py), i]).sort((a, c) => a[0] - c[0])[0][1];
}
// What the monsters of a sheet do, by a button each ("Action" for one alone), or a click on it: its next action, one after another; none while one plays. row: the fight of the story they are met in
// together, none: one alone (stances: the numbers it plays the actions of)
const ftKinds = (men) => [...Map.groupBy(men.keys(), (i) => men[i][0].n).values()].sort((a, b) => !!men[b[0]][0].boss - !!men[a[0]][0].boss || a[0] - b[0]);
const ftOf = (men, i, row) => (row == null ? men[i][0].n : `b${row}.${i}`);
const ftMoves = async (men, row, stances) => (await Promise.all(ftKinds(men).map(async (at, k) => (await Promise.all(row == null && stances ? stances.map((n) => ftView(n)) : [ftView(ftOf(men, at[0], row))])).flatMap((v, w) => (v ? v.acts.map((run, i) => ({ k, w, i, name: run.state ? t("gl.view." + run.state) : ftName(run.action) })) : []))))).flat();
// (those alike told apart by a letter, as in the game)
const ftCalled = (men, i) => { const alike = men.filter(([m]) => m.n === men[i][0].n); return glName(men[i][0]) + (alike.length > 1 ? " " + String.fromCharCode(65 + alike.indexOf(men[i])) : ""); };
async function ftActs(place, bar, men, row, stances) {
  const want = (place.ftwant = {}), kinds = ftKinds(men), moves = ftMoves(men, row, stances);
  waitFor(atMost(moves, FT_HEARD));
  place.onclick = null; place.title = ""; place.classList.remove("ftclick");
  const all = await moves;
  if (place.ftwant !== want || !bar.isConnected) return;
  const own = men.map((_, i) => all.filter((x) => kinds[x.k].includes(i))), next = men.map(() => 0);
  redraw(bar, own.map((x, i) => (x.length ? `<button type="button" class="btn ftact" data-i="${i}">${glIcon("M7 5l12 7-12 7z", 15)}<span>${esc(men.length > 1 ? ftCalled(men, i) : t("gl.view.act.button"))}</span></button>` : "")).join(""));
  ftHand(bar);
  if (!all.length) return;
  const buttons = new Map([...bar.querySelectorAll("[data-i]")].map((b) => [+b.dataset.i, b])), say = (i) => { const { name } = own[i][next[i]]; buttons.get(i).title = name[0].toUpperCase() + name.slice(1); };
  const play = async (i) => {
    const b = buttons.get(i);
    if (place.ftpass) return place.ftpass();
    if (!b || place.ftend || place.ftbusy || !place.fight || bar.querySelector(".on")) return;
    const { w, i: at } = own[i][next[i]];
    b.classList.add("on");
    const v = await ftRun(row == null && stances ? stances[w] : ftOf(men, i, row));
    if (v && b.isConnected && place.fight && !place.ftend) await ftPlay(place, v, v.acts[at], i);
    b.classList.remove("on"); next[i] = (next[i] + 1) % own[i].length;
    say(i);
  };
  buttons.forEach((b, i) => { say(i); b.onclick = () => play(i); });
  place.classList.add("ftclick"); place.title = t("gl.view.act");
  place.onclick = (ev) => play(ftWhich(place, men, ev));
}
// (all of such a scene read: its map, who is there, its musics)
const ftToldReady = (s) => Promise.all([m4Load(s.map), ...[...new Set([...s.moment.people.map((p) => p.h), ...s.shapes.map(([m]) => "m" + String(m).padStart(3, "0"))])].map((h) => m4Sheet(h).ready), ...(glMusicOn() ? s.musics.filter(([, n]) => n !== null).map(([, n]) => glMusicBuffer("BGM" + String(n).padStart(2, "0"))) : [])].map((p) => Promise.resolve(p).catch(() => null)));
// What a boss's change of form is told by between two battles (hub/gallery4.py TOLD): the map it is played on, seen from where its camera goes, nobody's words; then the next battle begins, black until
// it is drawn (glFight). A click or Escape: at its end
async function ftTold(place, s) {
  const F = place.fight, box = F.box, d = s.moment, people = d.people.map((p) => m4One(p, null)), black = () => csDark(box, true, 0), heard = new Map();
  const [[S]] = await Promise.all([ftToldReady(s), black()]);
  if (!S || F !== place.fight || !place.isConnected) return;
  const shapes = s.shapes.map(([m, flat, pieces]) => ({ m, flat: !!flat, loop: [[1, pieces]] })), still = m4Still(S, s.views[0].slice(0, 16), () => [F.W, F.H], d, people), skips = csSkips(box), veil = box.querySelector(".glblack");
  let over = false;
  d.shows = []; F.stage.hidden = true; place.ftend = () => (over = true);
  still.show(box);
  const sounds = [...s.sounds], musics = [...s.musics], t0 = performance.now(), here = () => !over && F === place.fight && box.isConnected && still.shown();
  await new Promise((done) => {
    const tick = (now) => {
      const at = Math.max(0, now - t0) / 1000 * FT_FPS, i = Math.floor(at);
      if (!here() || csSkip() || i >= s.frames.length) return done();
      const [v, dark, shown] = s.frames[i], next = s.views[(s.frames[i + 1] || s.frames[i])[0]], seen = s.views[v].map((x, j) => x + (next[j] - x) * (at - i));
      d.shows = shown.map(([n, ...to]) => ({ ...shapes[n], at: to }));
      still.look(seen.slice(0, 16), seen[16]);
      veil.hidden = !dark; veil.style.opacity = dark;
      while (sounds.length && sounds[0][0] <= i) { const n = sounds.shift()[1], id = Math.abs(n); if (n > 0) glSound(ftSound(n), heard.set(id, new Set()).get(id)); else (heard.get(id) || []).forEach((x) => x.stop()); }
      while (musics.length && musics[0][0] <= i) { const n = musics.shift()[1]; if (n === null) glHush(); else glMusic("BGM" + String(n).padStart(2, "0")); }
      requestAnimationFrame(tick);
    };
    tick(t0);
  });
  veil.style.opacity = "";
  for (const [, set] of heard) set.forEach((x) => { try { x.stop(); } catch (e) { /* (over already) */ } });
  if (here()) await (csSkip() ? black() : csEffect(box, "battle"));
  skips(); place.ftend = null; F.stage.hidden = false;
}
// a boss's change of form, as the game plays it -> it, once over, its last picture still there (nothing without the engine)
async function ftChange(place, from, to) {
  const F = place.fight;
  place.ftbusy = true;
  const v = await busy(place, ftRun(from, to));
  if (v && F && F === place.fight && place.isConnected && await ftPlay(place, v, v, 0, true) && v.scene) await ftTold(place, v.scene);
  place.ftbusy = false;
  return v;
}
