// The spells cast out of a battle, on a map, as the games' engine plays them, 30 steps a second (read and measured in it: docs/research.md): Zoom, Evac, Tick-Tock; the others are only heard.
// On the Maps tab, a place chosen in the list is reached by them, by the games' rules (csTravel); on the Skills tab, each is seen where it is used (csShow).
const CS = {
  town: { up: 0.4, high: 20, next: 4, end: 50 },               // (the party rises one after another: units a step, how high, how many steps between two, when it gets dark)
  world: { up: 8, high: 600, next: 7, end: 74 },              // (pixels of the map)
  down: { from: 100, by: 6, next: 7 },                         // (pixels of the game, in a town too)
  bump: { high: 3.4, up: 9, hold: 40, by: 0.2, end: 58 },      // (a ceiling: its head, then back down)
  dark: 29, sound: { zoom: "SE0571", night: "SE0573", whistle: "SE0572", bump: "SE0332", spell: "SE0306" } };
// what each of these spells does here, by its number in the game: the others with a cost are heard, the abilities are silent
const CS_SPELLS = { "mobile/dq4": { 203: "zoom", 204: "evac", 208: "night", 216: "whistle" }, "mobile/dq5": { 129: "zoom", 130: "evac", 134: "night", 139: "whistle" }, "mobile/dq6": { 179: "zoom", 180: "evac", 191: "whistle" } };
const csSkip = () => noMotion() || !!M4.skip, csWait = (steps) => (csSkip() ? null : new Promise((r) => setTimeout(r, steps / 0.03)));

// who is drawn, moved by the flight under way: each goes where its leader was, then up; down again, one after another
function csAloft(list, world) {
  const c = M4.cast;
  if (!c || !list.length) return list;
  const me = list[0][1], W = world ? CS.world : CS.town, lift = (p, by) => (world ? { ...p, up: by } : { ...p, y: p.y + by });
  if (c.k === "down") return c.party.map((h, i) => [h, lift(me, Math.max(0, CS.down.from - CS.down.by * Math.max(0, c.t - CS.down.next * i)) * (world ? 1 : M4_PIXEL))]);
  if (c.k === "bump") return list.map(([h, p], i) => { const t = c.t - W.next * i, B = CS.bump; return [h, lift(p, Math.max(0, t < B.up ? B.high * t / B.up : t < B.hold ? B.high : B.high - B.by * (t - B.hold)))]; });
  return list.map(([h, p], i) => {
    const gone = c.t * W.up, dx = me.x - p.x, dz = world ? me.y - p.y : me.z - p.z, far = Math.hypot(dx, dz), k = far ? Math.min(1, gone / far) : 1, at = world ? { ...p, x: p.x + dx * k, y: p.y + dz * k } : { ...p, x: p.x + dx * k, y: p.y + (me.y - p.y) * k, z: p.z + dz * k };
    const by = Math.min(W.high, gone - Math.max(far, i * W.next * W.up));
    return [h, by > 0 ? lift(at, by) : at];
  });
}
const csFly = (k, party, end, t = 0) => new Promise((done) => (M4.cast = { k, party, end, t, done }));
function csTick(dt) {                                         // (each picture drawn: the flight goes on)
  const c = M4.cast;
  if (!c || c.over) return;
  c.t = csSkip() ? c.end : Math.min(c.end, c.t + dt * 30);
  if (c.t === c.end) { c.over = true; if (c.k !== "up") M4.cast = null; c.done(); }      // (gone up: out of sight until the next map)
}
async function csDark(box, on, steps = CS.dark) {
  let b = box.querySelector(".glblack");
  if (!b) { b = document.createElement("div"); b.className = "glblack"; b.hidden = true; box.append(b); }
  const was = b.hidden ? 0 : 1;
  b.hidden = false;
  if (!csSkip() && was !== +on) await b.animate([{ opacity: was }, { opacity: +on }], { duration: steps / 0.03, fill: "forwards" }).finished.catch(() => {});
  b.getAnimations().forEach((a) => a.cancel());
  b.hidden = !on;
}

// --- the effects of the whole screen: what it shows, taken once, then drawn by what the game does to it (Capture.Riremito, Capture.DarkLamp: the port's render/), black at the end ---
async function csEffect(box, kind, morning) {
  if (csSkip()) { await csDark(box, true); return; }
  M4.again();
  const W = M4.cv.width, H = M4.cv.height, copy = (w, h) => Object.assign(document.createElement("canvas"), { width: w, height: h }), snap = copy(W, H), blur = copy(W >> 1, H >> 1), cv = copy(W, H), g = cv.getContext("2d");
  snap.getContext("2d").drawImage(M4.cv, 0, 0);
  cv.className = "csfx"; g.drawImage(snap, 0, 0);
  box.insertBefore(cv, M4.cv.nextSibling);
  const draw = kind === "evac" ? csEvac : kind === "battle" ? csPieces(W, H) : csLamp(H, morning);
  await new Promise((done) => {
    const from = performance.now();
    let c = 0;
    const tick = (now) => {
      const n = Math.min(60, Math.floor((now - from) * 0.03) - 2);
      if (!box.isConnected || csSkip() || n >= 60) return done();
      if (n > c) {
        blur.getContext("2d").drawImage(cv, 0, 0, blur.width, blur.height);      // (the picture before this one stays behind it, blurred)
        c = n; g.setTransform(1, 0, 0, 1, 0, 0); g.globalAlpha = 1; g.filter = "none"; g.fillStyle = "#000"; g.fillRect(0, 0, W, H);
        draw(g, W, H, snap, blur, c);
      }
      requestAnimationFrame(tick);
    };
    requestAnimationFrame(tick);
  });
  await csDark(box, true, 0);
  cv.remove();
}
const csFading = (c) => (c < 30 ? 1 : Math.max(0, 1 - (c - 29) / 30));
// four copies of the screen seen through, going away on their diagonals as they turn
function csEvac(g, W, H, snap, blur, c) {
  g.filter = `brightness(${Math.min(0.9, 0.1 * c)})`; g.drawImage(blur, 0, 0, W, H);
  g.filter = `brightness(${csFading(c)})`; g.globalAlpha = Math.max(0.18, 0.9 - 0.08 * c);
  const turn = 0.11 * c * Math.PI / 180, a = Math.cos(turn), s = Math.sin(turn);
  for (let i = 0; i < 4; i++) {
    const u = 10 * (i + 1) * c * 0.00005, dx = (i < 2 ? 3 : -3) * u, dy = (i === 1 || i === 2 ? 1 : -1) * u;
    g.setTransform(a, -s * H / W, s * W / H, a, W / 2 * (1 + dx), H / 2 * (1 - dy));
    g.drawImage(snap, -W / 2, -H / 2);
  }
}
// the screen pinched then opened again around its middle, blue for the night, yellow for the morning
function csLamp(H, morning) {
  const X = 16, Y = 14;
  let bias = 1, move = -0.0152587890625, tint = morning ? 0 : 1, done = 0;
  const light = Array.from({ length: X + 1 }, () => 255);
  return (g, W, H_, snap, blur, c) => {
    for (; done < c; done++) {
      for (let x = 0; x <= X; x++) light[x] = Math.max(0, light[x] - (2 - Math.abs(x / 8 - 1)) ** 2 * tint);
      tint = Math.min(5, tint + 0.25);
      bias += move; if (bias < 0.6 || (move > 0 && bias > 1.2)) move = -move;
    }
    g.globalAlpha = Math.min(0.875, 0.0875 * c); g.drawImage(blur, 0, 0, W, H_);
    g.globalAlpha = Math.max(0.8125, 0.9125 - 0.01 * c); g.filter = `brightness(${csFading(c)})`;
    const lid = (x, y) => { const p = 1 - 2 * y / Y, k = Math.abs(x - 8); let a = Math.abs(p); if (k === 8) return p; if (k) { a -= 0.1; for (let i = 1; i < k; i++) a *= a; } return p * (1 - a) + a * bias * p; };      // (a row's height at a column: its edges stay)
    for (let x = 0; x < X; x++) for (let y = 0; y < Y; y++) {
      const top = (1 - (lid(x, y) + lid(x + 1, y)) / 2) / 2 * H_, low = (1 - (lid(x, y + 1) + lid(x + 1, y + 1)) / 2) / 2 * H_;
      g.drawImage(snap, x * W / X, y * H_ / Y, W / X, H_ / Y, Math.floor(x * W / X), Math.floor(top), Math.ceil(W / X) + 1, Math.max(1, Math.ceil(low) - Math.floor(top) + 1));
    }
    g.filter = "none"; g.globalAlpha = 1; g.globalCompositeOperation = "multiply";
    const veil = g.createLinearGradient(0, 0, W, 0);
    light.forEach((v, x) => veil.addColorStop(x / X, morning ? `rgb(255 255 ${v | 0})` : `rgb(${v | 0} ${v | 0} 255)`));
    g.fillStyle = veil; g.fillRect(0, 0, W, H_); g.globalCompositeOperation = "source-over";
  };
}

// a battle begins: the screen in pieces that fall, row after row, then get dark (Capture.BattleEffect: the port's render/battle_effect.py)
function csPieces(W, H) {
  const X = 32, Y = Math.round(X * H / W), all = Array.from({ length: X * Y }, (_, i) => ({ x: i % X, y: Math.floor(i / X), l: 0, r: 0, d: 0, o: 255 }));
  let lag = 0, light = 1, done = 0;
  return (g, W_, H_, snap, blur, c) => {
    for (; done < c; done++) {
      for (const p of all) {
        const late = !Math.floor(Math.random() * 3), at = late ? lag : done, other = late ? done : lag, row = p.y * 56 / Y, full = at > row, half = full ? 1 : .5;
        if (!full && other <= row) continue;
        const thin = Math.sin((at * 120 + 49152) / 65535) * .001 * half;
        p.l += thin - .001953125; p.r -= thin + .001953125; p.d -= (-.001953125 - (32 - row - p.x + at) * .0015625) * half; p.o = Math.max(0, p.o - 8);
      }
      if (done >= 20) lag++;
      if (done >= 28) light = Math.max(0, light - 2 / 56);
    }
    g.filter = light < 1 ? `brightness(${light})` : "none";
    for (const p of all) if (p.o) { g.globalAlpha = p.o / 255; const x = p.x * W / X, y = p.y * H / Y, w = W / X, h = H / Y; g.drawImage(snap, x, y, w, h, x + p.l * W / 2, y + p.d * H / 2, w + (p.r - p.l) * W / 2, h); }
    g.filter = "none"; g.globalAlpha = 1;
  };
}

// (a click in `box`, or Escape, skips what is played: M4.skip) -> what ends it
function csSkips(box) {
  const skip = (ev) => { if (ev.type === "pointerdown" ? box.contains(ev.target) : ev.key === "Escape") { M4.skip = true; ev.preventDefault(); ev.stopPropagation(); } }, on = ["pointerdown", "keydown"];
  M4.skip = false;
  on.forEach((k) => addEventListener(k, skip, true));
  return () => { on.forEach((k) => removeEventListener(k, skip, true)); M4.skip = false; };
}

// --- a place chosen in the Maps tab's list (Libre): out of a cave by Evac, then to a town by Zoom, from under the sky alone, landing before it; anywhere else on foot. A click or Escape goes there at once ---
const csPlace = (id) => { if (m4World(id) >= 0) return "world"; const g = m4Group(id), m = g && g.maps.find((x) => x.id === id), icon = g && m4Icon(g); return icon === "town" || icon === "castle" ? (m.label.part === "out" ? "town" : "inside") : "cave"; };
async function csTravel(to, at) {
  const box = glStage(), S = M4.shown, me = M4.me, on_foot = () => m4Go(to, at, M4_SOUND.exit);
  if (M4.going || M4.cast) return;
  if (!S || glFile() || noMotion() || !me || me.map !== S.id || me.ride || me.go || !m4Has(to) || !m4Explored(to)) return on_foot();
  const from = csPlace(S.id), goal = csPlace(to), same = from !== "world" && m4Group(S.id) === m4Group(to), leave = GL.data.maps4.outside[S.id], land = GL.data.maps4.outside[to], there = (o) => o && m4Explored("world" + o[0]);
  const evac = from === "cave" && !same && there(leave), zoom = (goal === "town" || goal === "inside") && !same && there(land) && (evac || from === "world" || from === "town");
  if (!evac && !zoom) return on_foot();
  const skips = csSkips(box);
  M4.going = true; M4.keys.clear();
  try {
    if (evac) {
      glSound(CS.sound.spell);
      await csEffect(box, "evac");
      M4.going = false; await m4Go("world" + leave[0], 0x7000 | leave[1], null, CS.dark);
      if (to === "world" + leave[0]) return;
      if (zoom) { M4.going = true; await csWait(CS.dark); }
    }
    if (zoom) {
      const party = m4Party(M4.shown), sky = csPlace(M4.shown.id) === "world", W = sky ? CS.world : CS.town, end = sky ? Math.min(W.end, Math.ceil((M4_WVIEW / M4.view.zoom / 2 + 40) / W.up)) : W.end;      // (a world: as far as the sight goes)
      glSound(CS.sound.zoom);
      m4Load("world" + land[0]).catch(() => {});               // (read meanwhile)
      M4.follow = false;
      await csFly("up", party, end + W.next * (party.length - 1));
      await csDark(box, true);
      const landed = csFly("down", party, Math.ceil(CS.down.from / CS.down.by) + CS.down.next * (party.length - 1), -6);
      M4.going = false; await m4Go("world" + land[0], 0x7000 | land[1], null, CS.dark);
      M4.going = true; await landed;
      await csWait(8);
    }
  } finally {
    skips();
    M4.cast = null; M4.going = false;
  }
  if (GL.kind === "maps" && M4.shown && M4.shown.id !== to) await on_foot();
}

// --- a spell on the Skills tab: who casts it, where it is used (a town, a cave, a world: `where`, 0 to 2), what the game says and sounds of it there (its view "f<it>-<where>": hub/gallery4.py dq4_out) ---
const csKind = (s) => (CS_SPELLS[GL.key] || {})[s.n];
const CS_FIRST = { zoom: 0, evac: 1, night: 2, whistle: 1 };   // (where it is seen at first: where it does something; the others: where the one before was)
const csSheetOf = (s) => (alOf(((s.by || [])[0] || [1])[0]) || GL.data.allies[0]).sheet;
// the open ground nearest to a map's way in: away from its walls, its ways out and its people (none: the best there is)
function csGround(S, from, people) {
  const quiet = { ...S, acts: [] }, outs = S.stage.exits.map((e) => (e.flat ? { x: e.mid[0], z: e.mid[2] } : m4Before(S, e))), far = (list, p) => Math.min(...list.map((o) => Math.hypot(o.x - p.x, o.z - p.z)), 9);
  const step = .35, key = (p) => `${Math.round(p.x / step)},${Math.round(p.z / step)}`, seen = new Set([key(from)]), line = [{ ...from }], walls = (p) => Math.min(2, ...S.walls(p.x, p.z).filter((w) => m4Tall(w, p.y)).map((w) => m4Touch(w, p.x, p.z)[2]));
  let best = from, most = -1;
  for (let i = 0; i < line.length && i < 1200; i++) {
    const p = line[i], good = Math.min(walls(p), far(outs, p) / 3, far(people, p) / 2, (Math.hypot(from.x, from.z) - Math.hypot(p.x, p.z)) / 3);      // (towards the middle of the map: past its edges the ground goes on, nothing drawn)
    if (good > most) { most = good; best = p; }
    if (good >= 1) break;
    for (const [dx, dz] of [[step, 0], [-step, 0], [0, step], [0, -step]]) { const q = { ...p }; m4Walk(quiet, q, dx, dz); if (!seen.has(key(q))) { seen.add(key(q)); line.push(q); } }
  }
  return { ...best, a: 0 };
}
// a place ready to be drawn: a map, or a world before the place `at` of it; set(moment): as it is then
async function csScene(box, id, at, sheet) {
  const S = await m4Load(id), world = S.world >= 0, set = (moment) => { if (world) m4WorldReset(S, moment); else m4Reset(S, moment); S.of = M4.shown = null; };      // (the Maps tab draws its own again)
  set(null);
  const all = world ? [] : (S.stage.people[1] || []).filter((p) => !p.when.length), me = { ...(world ? m4Below(S, S.w.places.find((p) => p.id === at)) : csGround(S, m4Arrival(S, null), all)), a: 0 };
  const people = all.filter((p) => Math.hypot(p.x - me.x, p.z - me.z) > 1).map((p) => m4One({ h: p.h, x: p.x, y: p.y, z: p.z, a: p.d / 4 }, null));
  const size = () => m4Room(box), V = { at: { x: me.x, y: world ? me.y - 12 : me.y + 0.5, z: me.z }, tilt: M4_TILT }, zoom = world ? glWhole(2) * M4_WVIEW / size()[1] : m4Whole(2, size()[1]);
  return { id, at, world, set, P: m4Painter(S, V, { zoom, yaw: 0 }, size, { people, line: () => csAloft([[sheet, me]], world), lit: () => true, near: () => null }) };
}
async function csShow(box, where, sheet) {
  const want = (M4.want = {}), run = (M4.run = {}), here = () => M4.want === want && box.isConnected, { out: [town, cave], maps4 } = GL.data;
  const sky = maps4.outside[where === 1 ? cave : town];
  let all;
  try { m4Gl(); await m4Worlds(); await m4Sheet(sheet).ready; all = [await csScene(box, where === 2 ? "world" + sky[0] : [town, cave][where], sky[1], sheet)]; if (where !== 2) all.push(await csScene(box, "world" + sky[0], sky[1], sheet)); } catch (e) { return null; }
  if (!here()) return null;
  M4.cast = null; M4.skip = false;
  let now = all[0], last = performance.now(), night = false;
  M4.again = () => now.P.draw(performance.now(), 0);        // (of the two, the one shown)
  box.prepend(M4.cv);
  const tick = (at) => {
    if (M4.run !== run || !M4.cv.isConnected) return;
    const dt = Math.min(0.1, (at - last) / 1000);
    last = at;
    csTick(dt); now.P.look(); now.P.draw(noMotion() ? 0 : at, noMotion() ? 0 : dt);
    requestAnimationFrame(tick);
  };
  tick(last);
  return async (s) => {                                       // (played: from there back to the same place)
    const kind = csKind(s), ok = () => M4.run === run && box.isConnected, view = await ftView(`f${s.n}-${where}`), act = view && view.acts[0], words = act ? act.words.map(([, text]) => text) : [], does = words.length < 2;
    const back = async () => { await csWait(36); await csDark(box, true); if (ok()) now = all[0]; await csDark(box, false); };
    (act ? act.sounds : []).forEach(([, n]) => glSound(ftSound(n)));
    for (const text of words) if (ok()) { ftSay(box, text); await ftPass(box); }
    ftSay(box, null);
    if (!ok() || !does) return;
    if (kind === "zoom") {
      glSound(CS.sound.zoom);
      if (where === 1) { setTimeout(() => ok() && glSound(CS.sound.bump), CS.bump.up / 0.03); await csFly("bump", [sheet], CS.bump.end); return; }
      await csFly("up", [sheet], (now.world ? CS.world : CS.town).end); await csDark(box, true);
      if (!ok()) return;
      now = all.at(-1);
      const landed = csFly("down", [sheet], Math.ceil(CS.down.from / CS.down.by), -6);
      await Promise.all([csDark(box, false), landed]);
      if (now !== all[0]) await back();
    } else if (kind === "evac") {
      await csEffect(box, kind);
      if (!ok()) return;
      now = all[1]; await csDark(box, false); await back();
    } else if (kind === "night") {
      const told = night ? null : m4Told({ map: now.id, at: now.world ? 0x7000 | now.at : null, step: m4Step(), time: 4 }).catch(() => null);
      glSound(CS.sound.night);
      await csEffect(box, kind, night);
      const m = await told;
      night = !night;
      if (ok()) now.set(night && m ? { ...m, people: [] } : null);
      await csDark(box, false);
    } else if (kind === "whistle") { await csEffect(box, "battle"); await csWait(20); await csDark(box, false); }      // (a battle begins)
  };
}
// its sheet's picture (place), its button, where it is seen: kept from one spell to the next
const csHtml = () => `<div class="gibs" data-stays="casts"><div class="gimonbox"></div><div class="gibun"><div class="ftacts"></div><div class="opts cswhere" role="radiogroup" aria-label="${esc(t("gl.view.bg"))}"></div></div></div>`;
function csSheet(place, card, s) {
  const acts = card.querySelector(".ftacts"), bar = card.querySelector(".cswhere"), sheet = csSheetOf(s);
  [0, 1, 2].forEach((n) => ftView(`f${s.n}-${n}`));
  const show = (where) => {
    ftWhole(place);
    if (!place.cs || place.cs.where !== where || place.cs.sheet !== sheet || !place.contains(M4.cv)) { place.cs = { where, sheet }; place.cs.play = csShow(place, where, sheet); }
    bar.querySelectorAll(".opt").forEach((o) => o.setAttribute("aria-checked", +o.dataset.at === where));
  };
  if (!bar.childElementCount) { bar.innerHTML = [0, 1, 2].map((n) => `<button type="button" role="radio" class="opt" data-at="${n}">${esc(t(n === 2 ? "gl.map4.world" : "gl.sk.at." + n))}</button>`).join(""); arrowList(bar, ".opt", (x) => x.click(), true); }
  if (!acts.childElementCount) acts.innerHTML = `<button type="button" class="btn ftact">${glIcon("M7 5l12 7-12 7z", 15)}<span>${esc(t("gl.sk.play"))}</span></button>`;
  if (acts.childElementCount < 2) ftHand(acts);
  const b = acts.firstChild, cast = async () => {
    if (place.ftpass) return place.ftpass();
    if (b.classList.contains("on") || place.cs.busy) return;
    b.classList.add("on"); place.cs.busy = true;
    const now = place.cs, play = await now.play;
    if (play) await play(s);
    now.busy = false; b.classList.remove("on");
  };
  b.onclick = place.onclick = cast;
  place.classList.add("ftclick"); place.title = t("gl.sk.play");
  bar.querySelectorAll(".opt").forEach((o) => (o.onclick = () => { if (!place.cs.busy) show(+o.dataset.at); }));
  show(CS_FIRST[csKind(s)] ?? (place.cs ? place.cs.where : 0));
  ftSized(place, () => show(place.cs.where));
}

// --- Dragon Warrior's, Dragon Quest's, as their program plays them (DoCastSpell, CheckMP, the battle's: docs/research.md): the console's screen whole, its messages under: the map around the hero, or a battle alone, as large;
// in a town, a cave (dark around the hero) or on the world ---
const NS = { at: [["brecconary", [7, 15]], ["mountain_cave1", [2, 7]], ["world", [46, 41]]], out: [29, 57], home: [42, 43], rows: 4, letter: 2, read: 80, sound: { cast: "SE18", hit: "SE08", light: "SE19", wing: "SE02", out: "SE03" } };
const nsRoll = ([a, b]) => a + Math.floor(Math.random() * (b - a + 1));
// what it does there -> [how it ends, the message said after the cast's, if any] (GL.data.battle.texts.said: hub/gallery.py DW_BATTLE_TEXTS); "never": refused before it is cast
function nsDoes(n, fight, where) {
  if (fight) return [3, 5, 6, 7].includes(n) ? ["never", "never"] : n === 1 || n === 9 ? ["hit", "hurt"] : n === 2 ? ["", "asleep"] : n === 4 ? ["", "stopped"] : ["", ""];
  const does = { 0: "heal", 8: "heal", 7: "repel", 3: where === 1 && "light", 5: where === 1 && "out", 6: where !== 1 && "home" }[n];
  return does ? [does, ""] : ["", "none"];
}
function nsScene(place, foe) {
  const B = GL.data.battle, L = glMsgLayout(), d = devicePixelRatio || 1, S = { fight: true, where: 2, run: null, lines: [], light: 0 }, cv = document.createElement("canvas"), g = cv.getContext("2d");
  let back, k = 1;
  const wide = () => (S.fight ? 2 * B.outside.w : L.screen[0] * 8);      // (a battle's picture: two pixels of the screen's a pixel)
  const draw = (shown, behind = back) => {
    if (S.fight) {
      g.imageSmoothingEnabled = false; g.drawImage(behind, 0, 0, cv.width, cv.height);
      if (S.lines.length) {                                    // (its window on four lines alone: the enemy stays in sight)
        const m = glMsgDraw(S.lines, false, shown, k), x = (cv.width - m.width) >> 1, edge = 8 * k, high = edge + 8 * NS.rows * k, y = cv.height - high - 2 * edge;
        g.drawImage(m, 0, 0, m.width, high, x, y, m.width, high); g.drawImage(m, 0, m.height - edge, m.width, edge, x, y + high, m.width, edge);
      }
    } else if (S.lines.length) g.drawImage(glMsgDraw(S.lines, true, shown, k, behind), 0, 0);
    else { g.imageSmoothingEnabled = false; g.drawImage(behind, 0, -GL_MSG_CROP * k, behind.width * k, behind.height * k); }
  };
  // the screen behind the messages: a battle (pal: the enemy's colours, 1 as it is hurt), else the map around the hero, black beyond what lights a cave
  const behind = (pal = 0) => {
    if (S.fight) { const sc = B[S.where === 1 ? "dungeon" : "outside"], b = Object.assign(document.createElement("canvas"), { width: sc.w, height: sc.h }); glPaintBattle(b.getContext("2d"), sc, { ...foe, frames: [{ ...foe.frames[0], pal }] }); return b; }
    const c = glMsgBack(S.map, { at: S.at, dir: "down" }).cv, x = c.getContext("2d"), r = 16 * S.light;
    if (S.map === NS.at[1][0]) { const lit = x.getImageData(128 - r, 112 - r, 16 + 2 * r, 16 + 2 * r); x.fillStyle = "#000"; x.fillRect(0, 0, c.width, c.height); x.putImageData(lit, 128 - r, 112 - r); }
    return c;
  };
  const grey = () => {
    const c = Object.assign(document.createElement("canvas"), { width: back.width, height: back.height }), x = c.getContext("2d"), mono = new Map(Object.entries(GL.data.mono).map(([a, b]) => [glRgb(a).join(), glRgb(b)])), img = back.getContext("2d").getImageData(0, 0, c.width, c.height);
    for (let i = 0; i < img.data.length; i += 4) img.data.set(mono.get(`${img.data[i]},${img.data[i + 1]},${img.data[i + 2]}`) || [0, 0, 0], i);
    x.putImageData(img, 0, 0);
    return c;
  };
  S.reset = () => { [S.map, S.at] = NS.at[S.where]; S.light = 0; S.lines = []; back = behind(); S.size(); };
  S.set = (fight, where) => { S.run = null; S.fight = fight; S.where = where; S.reset(); };
  S.size = () => {
    const room = place.closest(".gisheet"), w = wide(), h = L.screen[1] * 8 - 2 * GL_MSG_CROP, near = glSnap(Math.min((room.clientWidth - 270) / w, ($("gl-grid").clientHeight - 142) / h));
    k = Math.max(1, Math.round(near * d)); cv.width = w * k; cv.height = h * k;
    place.style.width = cv.style.width = w * near + "px"; place.style.height = cv.style.height = h * near + "px";
    if (back) draw();
  };
  S.play = async (s) => {
    const run = (S.run = {}), ok = () => S.run === run && cv.isConnected, wait = (n) => (noMotion() ? null : new Promise((r) => setTimeout(r, n * 1000 / 60))), [does, then] = nsDoes(s.n, S.fight, S.where), said = B.texts.said;
    const amount = nsRoll(s.hits), values = { blank: "", hero: L.font && alCalled(alOf(1)) === alKind(alOf(1)) ? "ゆうしゃ" : alCalled(alOf(1)), spell: s.name, enemy: foe.name, amount, points: amount === 1 ? " Point" : " Points" };
    const say = async (key) => {
      const more = glMsgPages(said[key].replace(/\{(\w+)\}/g, (all, x) => values[x] ?? "")).flat(), count = (lines) => lines.reduce((n, l) => n + l.length, 0);
      S.lines = [...S.lines, ...more].slice(S.fight ? -NS.rows / (L.line || 1) : -L.rows);
      for (let n = count(S.lines) - count(more); n < count(S.lines) && ok() && !noMotion(); n++) { draw(n); await wait(NS.letter); }
      if (ok()) draw();
    };
    const go = async (at, sound) => { await csDark(place, true, 16); glSound(sound); if (!ok()) return; [S.map, S.at] = ["world", at]; S.lines = []; back = behind(); draw(); await wait(20); await csDark(place, false, 16); await wait(NS.read); };
    await say(does === "never" ? "never" : "cast");
    if (ok() && ftByHand(place) && (does !== "never" && (does || then))) await ftPass(place);
    if (ok() && does !== "never") {
      glSound(NS.sound.cast);
      const dull = grey();                                     // (BWScreenFlash: eight times two frames as it is, three in greys)
      for (let i = 0; i < 8 && ok() && !noMotion(); i++) { draw(null); await wait(2); if (ok()) draw(null, dull); await wait(3); }
      if (ok()) { draw(); await wait(20); }
      if (ok() && does === "hit") { glSound(NS.sound.hit); for (let i = 0; i < 10 && ok(); i++) { back = behind((i + 1) % 2); draw(); await wait(i % 2 ? 2 : 3); } }
      for (; does === "light" && S.light < 3 && ok(); await wait(20)) { S.light++; glSound(NS.sound.light); back = behind(); draw(); }
      if (ok() && does === "out") await go(NS.out, NS.sound.out);
      if (ok() && does === "home") await go(NS.home, NS.sound.wing);
      if (ok() && then) await say(then);
    }
    if (ok()) await ftPass(place, NS.read * 1000 / 60);
    if (ok()) { S.run = null; S.reset(); }
  };
  place.replaceChildren(cv);
  S.size();
  return S;
}
function csNesSheet(place, card, s, foe) {
  const acts = card.querySelector(".ftacts"), bar = card.querySelector(".cswhere"), S = (place.ns ||= nsScene(place, foe)), works = (fight, where) => !["never", "none"].includes(nsDoes(s.n, fight, where)[1]);
  const show = (fight, where) => { if (!S.map || fight !== S.fight || where !== S.where) S.set(fight, where); card.querySelectorAll(".cswhere .opt").forEach((o) => o.setAttribute("aria-checked", o.dataset.at ? +o.dataset.at === S.where : !!+o.dataset.fight === S.fight)); };
  if (!bar.childElementCount) {
    const one = (attr, n, text) => `<button type="button" role="radio" class="opt" data-${attr}="${n}">${esc(text)}</button>`;
    bar.insertAdjacentHTML("beforebegin", `<div class="opts cswhere" role="radiogroup" aria-label="${esc(t("dw.at.battle"))}">${one("fight", 1, t("dw.at.battle"))}${one("fight", 0, t("gl.sk.away"))}</div>`);
    bar.innerHTML = [0, 1, 2].map((n) => one("at", n, t(n === 2 ? "gl.map4.world" : "gl.sk.at." + n))).join("");
    acts.innerHTML = `<button type="button" class="btn ftact">${glIcon("M7 5l12 7-12 7z", 15)}<span>${esc(t("gl.sk.play"))}</span></button>`;
    ftHand(acts);
    card.querySelectorAll(".cswhere").forEach((x) => arrowList(x, ".opt", (o) => o.click(), true));
  }
  card.querySelectorAll(".cswhere .opt").forEach((o) => (o.onclick = () => { if (!S.run) show(...(o.dataset.at ? [S.fight && o.dataset.at !== "0", +o.dataset.at] : [o.dataset.fight === "1", o.dataset.fight === "1" && !S.where ? 2 : S.where])); }));      // (no battle in a town)
  const b = acts.firstChild, cast = async () => { if (place.ftpass) return place.ftpass(); if (S.run) return; b.classList.add("on"); await S.play(s); b.classList.remove("on"); };
  b.onclick = place.onclick = cast;
  place.classList.add("ftclick"); place.title = t("gl.sk.play");
  show(...[[S.fight, S.where], [true, 2], [false, 1], [false, 0]].find((x) => works(...x)));
  ftSized(place, S.size);
}
