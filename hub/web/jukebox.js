// The jukebox (a tab of the library: #/library/<platform>/<game>/jukebox; gallery.js): the music and sounds of a game, read from the player's own files
// (hub/jukebox.py), by kind (music, jingles and fanfares, ambiences, sound effects), played as in the game: with their
// loop, at the volume the game gives them. The sound goes on from page to page: elsewhere, a mini player at the bottom
// right (a tab that opens); while it plays, the videos have no sound, and giving a video its sound pauses it.
"use strict";

const JB = { games: [], key: null, kind: "music", tracks: [], loading: 0, wait: false, rate: 1,
             ctx: null, master: null, own: null, src: null, fade: null, buf: null, cur: null, curKey: null, queue: [], started: 0, base: 0, playing: false,
             cache: new Map(), coming: new Map(), raf: 0, vol: +(store("hub.jukebox.volume") ?? 1), muted: false, miniOpen: false };
const KINDS = ["music", "jingles", "ambience", "effects"];
const CACHE_SECONDS = 600;                                 // decoded sounds kept (their total length), the last ones played
const PLAYERS = ["jb", "jbm"];                             // the page's player and the mini player: the same buttons (ids jb-..., jbm-...)

const jbIcon = (d, s) => `<svg width="${s || 20}" height="${s || 20}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${d}</svg>`;
const JB_SPEAKER = '<path d="M4 9h4l5-4v14l-5-4H4z"/>';
const JB_ICON = {
  play: jbIcon('<path d="M7 4.5v15l12-7.5z" fill="currentColor"/>'), pause: jbIcon('<path d="M8 5v14M16 5v14"/>'),
  prev: jbIcon('<path d="M6 5v14M18 5 9 12l9 7z" fill="currentColor"/>'), next: jbIcon('<path d="M18 5v14M6 5l9 7-9 7z" fill="currentColor"/>'),
  on: jbIcon(JB_SPEAKER + '<path d="M16.5 8.5a5 5 0 0 1 0 7M19 6a8.5 8.5 0 0 1 0 12"/>'), off: jbIcon(JB_SPEAKER + '<path d="M17 9l5 6M22 9l-5 6"/>'),
  loop: '<svg width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M11.5 2.5 13.5 4.5l-2 2"/><path d="M13.5 4.5H5a2.5 2.5 0 0 0-2.5 2.5v.5"/><path d="M4.5 13.5 2.5 11.5l2-2"/><path d="M2.5 11.5H11a2.5 2.5 0 0 0 2.5-2.5v-.5"/></svg>',
  stop: jbIcon('<rect x="6" y="6" width="12" height="12" rx="1" fill="currentColor"/>', 16), go: jbIcon('<path d="M14 4h6v6M20 4l-9 9M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5"/>', 16),
  up: jbIcon('<path d="M6 15l6-6 6 6"/>', 16), down: jbIcon('<path d="M6 9l6 6 6-6"/>', 16),
  mode_loop: jbIcon('<path d="m17 2 4 4-4 4"/><path d="M3 11v-1a4 4 0 0 1 4-4h14"/><path d="m7 22-4-4 4-4"/><path d="M21 13v1a4 4 0 0 1-4 4H3"/><path d="M11 10h1v4"/>'),
  mode_next: jbIcon('<path d="M3 6h13M3 12h9M3 18h9"/><path d="M16 13v8l6-4z" fill="currentColor"/>'),
  mode_stop: jbIcon('<path d="M3 12h13"/><path d="m11 7 5 5-5 5"/><path d="M20 5v14"/>'),
};
const EQ = '<span class="eq" aria-hidden="true"><i></i><i></i><i></i></span>';
// The sound chosen being read and decoded (a long piece can take a moment): a ring that turns, in
// the play buttons, its row and the mini player's tab (shown after a short delay: a sound already decoded does not blink).
const JB_SPIN = '<span class="jspin" aria-hidden="true"></span>';

const clock = (s) => { s = Math.max(0, Math.floor(s || 0)); return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`; };
// A sound's title (hub texts music.<platform>.<game>.<n>, sfx... for the sound effects: the official one where there is
// one, in the hub's language; DQ IV-VI's other sound effects: named by the server from where the game plays them, with
// the game's own names), else "Music 12". Dragon Quest (Famicom): Dragon Warrior's titles (the same pieces, the same numbers).
const JB_SAME = { "famicom/dq1": "nes/dq1" };
// the jingles of DQ IV-VI (hub texts music.j.*), by what makes the engines play them (MenuSoundManager, cmn::CommonSoundManager setPlaySound)
const JB_JINGLES = { "mobile/dq4": { 39: "save", 40: "church", 41: "inn", 43: "cursed", 44: "win1", 45: "win2", 46: "win3" }, "mobile/dq5": { 36: "save", 37: "church", 38: "inn", 39: "win1", 40: "win2", 41: "win3", 45: "cursed" },
  "mobile/dq6": { 36: "save", 37: "church", 38: "inn", 39: "win1", 40: "win2", 41: "win3", 45: "cursed" } };
const jbOwnKey = (tr, k) => `${tr.id.startsWith("BGM") ? "music" : "sfx"}.${(JB_SAME[k] || k).replace("/", ".")}.${tr.n}`;      // (the hub text of its own: written by the edit mode, app.js data-own, where it has none yet)
const jbTitle = (tr, k) => TEXTS[jbOwnKey(tr, k)]
  || (tr.id.startsWith("BGM") && (JB_JINGLES[k] || {})[tr.n] ? t("music.j." + JB_JINGLES[k][tr.n]) : tr.title || "");
const jbName = (tr, k) => jbTitle(tr, k) || t("jb.n." + tr.kind, { n: tr.n });
const jbGame = (k) => JB.games.find((g) => g.key === (k || JB.key)) || {};

// --- playing: one sound at a time, in a buffer source (its loop as the file gives it) ---
function jbAudio() {
  if (!JB.ctx) {
    JB.ctx = new AudioContext();
    JB.master = JB.ctx.createGain(); JB.master.connect(JB.ctx.destination);
    JB.own = JB.ctx.createGain(); JB.own.connect(JB.master);
  }
  JB.master.gain.value = JB.muted ? 0 : JB.vol;
  if (JB.ctx.state === "suspended") JB.ctx.resume();
  return JB.ctx;
}

async function jbBuffer(k, tr) {
  const id = k + "|" + tr.id;
  if (JB.cache.has(id)) { const b = JB.cache.get(id); JB.cache.delete(id); JB.cache.set(id, b); return b; }
  if (!JB.coming.has(id)) JB.coming.set(id, jbFetch(k, tr, id).finally(() => JB.coming.delete(id)));      // (on its way: asked once)
  return JB.coming.get(id);
}
async function jbFetch(k, tr, id) {
  const r = await fetch(`/sound/${k}/${tr.id}`);
  if (!r.ok) throw new Error(await r.text());
  const buf = await jbAudio().decodeAudioData(await r.arrayBuffer());
  JB.cache.set(id, buf);
  let total = [...JB.cache.values()].reduce((a, b) => a + b.duration, 0);
  for (const [c, b] of JB.cache) { if (total <= CACHE_SECONDS || c === id) break; JB.cache.delete(c); total -= b.duration; }
  return buf;
}

// --- modes (as a music player's): loop (a piece's own loop again and again, as the game plays it),
// auto (the next sound of the list follows), stop (nothing more). Outside the loop mode, a piece with a loop plays it
// twice, then fades out. ---
const MODES = ["loop", "next", "stop"];
const LOOPS = 2, FADE = 5;                                         // (times through the loop; seconds of the fade, whatever the speed)
// The mode by the sound: a sound with its own loop loops by default (loop, auto, stop); a sound
// without one cannot loop and stops at its end by default (auto, stop). A mode chosen goes on for the sounds of the same
// sort until the hub is closed. The mode shown: the sound chosen's, else the first of the list shown's.
JB.modes = { looped: "loop", once: "stop" };
const jbSort = () => { const tr = JB.cur || jbList()[0]; return tr && tr.loop ? "looped" : "once"; };
const jbModes = () => (jbSort() === "looped" ? MODES : ["next", "stop"]);
Object.defineProperty(JB, "mode", { get: () => JB.modes[jbSort()] });

// The sound's own loop (as the game plays it): the part that repeats in the loop mode.
const jbOwnLoop = () => { const l = JB.cur && JB.cur.loop, d = JB.buf ? JB.buf.duration : 0; return l && Math.min(l[1], d) - l[0] > 0.05 ? [l[0], Math.min(l[1], d)] : null; };
const jbRegion = jbOwnLoop;                                        // (outside the loop mode too: it plays twice)
const jbLength = () => { const R = jbRegion(); return R ? R[1] : JB.buf ? JB.buf.duration : JB.cur ? JB.cur.seconds : 0; };   // (a loop: what is heard ends at its end)
// Outside the loop mode: where the fade starts and where the sound ends (seconds from its start, the loops unrolled).
function jbPlan() {
  if (JB.mode === "loop" || !JB.buf) return { fade: Infinity, end: Infinity };
  const L = jbOwnLoop();
  if (!L) return { fade: Infinity, end: JB.buf.duration };
  const fade = L[1] + (LOOPS - 1) * (L[1] - L[0]);
  return { fade, end: fade + FADE * JB.rate };
}
const jbU = () => (JB.playing ? JB.base + (JB.ctx.currentTime - JB.started) * JB.rate : JB.base);      // (the sound's seconds from its start, the loops unrolled)
function jbWrap(u) { const R = jbRegion(); return R && u >= R[1] ? R[0] + (u - R[0]) % (R[1] - R[0]) : Math.min(u, jbLength()); }
// Where the sound is (seconds): past the loop's end, back in the loop, as the game plays it.
const jbPos = () => (JB.cur && JB.buf ? jbWrap(jbU()) : 0);

function jbHalt() {
  if (JB.src) { JB.src.onended = null; try { JB.src.stop(); } catch (e) { /* not started */ } JB.src = null; }
  JB.playing = false;
}

function jbStart(u) {
  jbHalt();
  const ctx = jbAudio(), src = ctx.createBufferSource(), fade = ctx.createGain();
  src.buffer = JB.buf; src.playbackRate.value = JB.rate;
  src.connect(fade); fade.connect(JB.own);
  JB.own.gain.value = JB.cur.gain || 1;
  src.onended = () => { if (JB.src === src) jbEnded(); };
  JB.src = src; JB.fade = fade; JB.base = u; JB.started = ctx.currentTime; JB.playing = true;
  jbLoopSet();
  src.start(0, jbWrap(u));
  jbSchedule();
  jbTick();
}
function jbLoopSet() { const R = jbRegion(); JB.src.loop = !!R; if (R) { JB.src.loopStart = R[0]; JB.src.loopEnd = R[1]; } }
// The end the mode asks (its fade, its stop), from where the sound is (the sound's seconds: at the speed chosen, fewer or more).
function jbSchedule() {
  if (!JB.src) return;
  const now = JB.ctx.currentTime, u = jbU(), P = jbPlan(), g = JB.fade.gain, r = JB.rate;
  g.cancelScheduledValues(now);
  const level = u < P.fade ? 1 : Math.max(0, 1 - (u - P.fade) / (P.end - P.fade));
  g.setValueAtTime(level, now);
  if (P.end === Infinity) { if (level < 1) g.linearRampToValueAtTime(1, now + 0.3); JB.src.stop(now + 1e7); return; }
  if (P.fade < Infinity) { if (u < P.fade) g.setValueAtTime(1, now + (P.fade - u) / r); g.linearRampToValueAtTime(0, now + Math.max(0, P.end - u) / r); }
  JB.src.stop(now + Math.max(0, P.end - u) / r);
}

// --- the speed: x0.25 to x8, the pitch with it (as a tape's); until the hub is closed ---
const SPEEDS = [0.25, 0.5, 0.75, 1, 1.25, 1.5, 1.75, 2, 3, 4, 6, 8];
const jbSpeedText = (r) => "×" + new Intl.NumberFormat(LANG, { maximumFractionDigits: 2 }).format(r);
function jbRate(r) {
  if (!SPEEDS.includes(r) || r === JB.rate) return;
  if (JB.src) { JB.base = jbU(); JB.started = JB.ctx.currentTime; JB.src.playbackRate.value = r; }      // (counted again from where it is)
  JB.rate = r;
  if (JB.src) jbSchedule();
  jbShow();
}
const jbSpeedStep = (d) => jbRate(SPEEDS[Math.max(0, Math.min(SPEEDS.length - 1, SPEEDS.indexOf(JB.rate) + d))]);
function jbSpeedMenu(anchor) {
  dropdown(anchor, SPEEDS.map((r) => ({ value: r, label: jbSpeedText(r), sub: r === 1 ? t("jb.speed.normal") : "" })), JB.rate, jbRate);
}
// The sound's end: the next one of its list in the auto mode, else nothing more (back to its start).
function jbEnded() {
  JB.src = null; JB.playing = false; JB.base = 0;
  if (JB.wait) return;                                       // (another one is on its way)
  const i = JB.queue.indexOf(JB.cur);
  if (JB.mode === "next" && i >= 0 && i + 1 < JB.queue.length) return jbPlay(i + 1, JB.queue, JB.curKey);
  jbShow(); jbRows();
}

function jbMode() {
  const pos = jbPos();
  JB.base = pos; if (JB.playing) JB.started = JB.ctx.currentTime;  // (counted again from where it is)
  const list = jbModes();
  JB.modes[jbSort()] = list[(list.indexOf(JB.mode) + 1) % list.length];
  if (JB.src) { jbLoopSet(); jbSchedule(); }
  jbShow();
}

// The sound i of a list (the kind shown by default), from its game: the next and previous ones come from that list.
async function jbPlay(i, list = jbList(), k = JB.key) {
  const tr = list[i];
  if (!tr) return;
  if (k === JB.key && jbNew(tr)) {                                  // (heard in the hub now: no longer new)
    const [kind, n] = jbSeenId(tr);
    JB.viewed[kind].push(n);
    markViewed(k, kind, [n], JB.viewed);
    const row = document.querySelector(`#jb-list .jrow[data-id="${tr.id}"]`), of = row && row.closest(".jsec");
    if (row) { row.querySelectorAll(".newdot").forEach((x) => x.remove()); if (!of.querySelector(".jrow .newdot")) of.querySelectorAll(".newdot").forEach((x) => x.remove()); }
    if (typeof glTabs === "function" && GL.key === k && GL.data) glTabs();
  }
  // (read first: what plays goes on until it is there, then the record, the mark and the sound change together)
  const n = ++JB.loading;
  JB.cur = tr; JB.curKey = k; JB.queue = list; JB.wait = true;
  let buf = null, error = null;
  try { buf = await busy(null, jbBuffer(k, tr)); } catch (e) { error = e; }
  if (n !== JB.loading) return;                                    // (another sound asked meanwhile)
  jbHalt();
  JB.buf = buf; JB.base = 0; JB.wait = false;
  if (buf) jbStart(0); else { JB.cur = null; toast(t("jb.error", { e: error.message }), true); }
  jbShow(); jbRows();
}

function jbToggle() {
  if (!JB.cur) return jbPlay(0);
  if (!JB.buf) return;
  if (JB.playing) { JB.base = jbU(); jbHalt(); }
  else jbStart(JB.base);
  jbShow(); jbRows();
}
// (a video given its sound: the music pauses, until it is played again)
function jbPause() { if (JB.playing) jbToggle(); }

function jbStop() {
  JB.loading++;
  jbHalt();
  JB.cur = null; JB.curKey = null; JB.buf = null; JB.base = 0; JB.wait = false;
  cancelAnimationFrame(JB.raf);
  jbShow(); jbRows();
}

function jbStep(d) {
  const list = JB.cur ? JB.queue : jbList(), i = JB.cur ? list.indexOf(JB.cur) : -1;
  if (list.length) jbPlay(i < 0 ? (d > 0 ? 0 : list.length - 1) : (i + d + list.length) % list.length, list, JB.cur ? JB.curKey : JB.key);
}

function jbTick() {
  cancelAnimationFrame(JB.raf);
  const loop = () => { jbProgress(); if (JB.playing) JB.raf = requestAnimationFrame(loop); };
  JB.raf = requestAnimationFrame(loop);
}

// --- the tab: the game's sounds by kind, all of them on one page, the record beside them, the player under them ---
const jbList = () => JB.tracks.filter((x) => x.kind === JB.kind && jbHeard(x));
// What was heard playing (hub/progress.py): the others, a row without a name and without a sound; all of them when the jukebox is shown whole.
const jbAll = () => !JB.seen || unlocked(JB.key, "jukebox") || (GL.key === JB.key && glOfficial("jukebox"));
const jbSeenId = (x) => (x.id.startsWith("BGM") ? ["musics", x.n] : ["sounds", x.n + seenSoundBase(JB.seen)]);
// (heard in the game, not played in the hub yet: new)
const jbNew = (x) => { const [k, n] = jbSeenId(x); return !!(JB.seen && JB.viewed && JB.seen[k].includes(n) && !JB.viewed[k].includes(n)); };
// (or shown by hand: its key, music.<n> or sound.<n>)
const jbBonus = (x) => (x.id.startsWith("BGM") ? "music." : "sound.") + x.n;
const jbPlayed = (x) => !!JB.seen && (x.id.startsWith("BGM") ? JB.seen.musics.includes(x.n) : JB.seen.sounds.includes(x.n + seenSoundBase(JB.seen)));
const jbHeard = (x) => jbAll() || jbPlayed(x) || (GL.key === JB.key && !!GL.bonus && glOwned(jbBonus(x)));
// (there only because the tab was unlocked by hand: it comes in, and goes out when hidden again; bonus.js glCame)
const jbByHand = (x) => !!JB.seen && GL.key === JB.key && glByHand("jukebox", jbPlayed(x), jbBonus(x));
const jbCame = (x) => (GL.key === JB.key && glCame(jbBonus(x), jbByHand(x)) ? " glreveal" : "");

// The buttons of a player (the page's: "jb"; the mini player's: "jbm"): previous, play or pause, next, where the sound
// is (under it, the intro and the loop), the mode, the sound on or off, the volume.
function jbControls(p) {
  return {
    buttons: `<button type="button" class="btn icon" id="${p}-prev" title="${esc(t("jb.prev"))}" aria-label="${esc(t("jb.prev"))}">${JB_ICON.prev}</button>
      <button type="button" class="btn btn-a icon jplay" id="${p}-play"${p === "jb" ? ' data-pad="X"' : ""}></button>
      <button type="button" class="btn icon" id="${p}-next" title="${esc(t("jb.next"))}" aria-label="${esc(t("jb.next"))}">${JB_ICON.next}</button>`,
    seek: `<div class="jseekrow"><span class="jtime muted small" id="${p}-at">0:00</span>
      <div class="jseekbox"><input type="range" class="jseek" id="${p}-seek" min="0" max="1000" value="0" aria-label="${esc(t("jb.progress"))}">
        <div class="jparts" aria-hidden="true"><span class="jintro" id="${p}-intro"><span class="jlm-tag">${esc(t("jb.intro"))}</span></span><span class="jloopmark" id="${p}-band"><span class="jlm-tag">${JB_ICON.loop}<span id="${p}-bandtext"></span></span></span></div></div>
      <span class="jtime muted small" id="${p}-len">0:00</span>
      <button type="button" class="btn ghost jspeed" id="${p}-speed"></button>
      <button type="button" class="btn icon ghost jmode" id="${p}-mode"></button></div>`,
    volume: `<div class="jvol"><button type="button" class="btn icon ghost" id="${p}-mute"></button>
      <input type="range" id="${p}-vol" min="0" max="100" aria-label="${esc(t("video.volume"))}" title="${esc(t("video.volume"))}"></div>`,
  };
}

function jbBind(p) {
  $(p + "-prev").onclick = () => jbStep(-1);
  $(p + "-next").onclick = () => jbStep(1);
  $(p + "-play").onclick = () => (p === "jbm" && jbOffers() ? glMusicPlay() : jbToggle());
  $(p + "-mode").onclick = jbMode;
  $(p + "-speed").onclick = () => jbSpeedMenu($(p + "-speed"));
  $(p + "-mute").onclick = () => { JB.muted = !JB.muted; jbAudio(); jbShow(); };
  $(p + "-vol").oninput = () => { JB.vol = $(p + "-vol").value / 100; JB.muted = false; store("hub.jukebox.volume", JB.vol); jbAudio(); jbShow(); };
  $(p + "-seek").oninput = () => {
    if (!JB.buf) return;
    const at = $(p + "-seek").value / 1000 * jbLength();
    if (JB.playing) jbStart(at); else { JB.base = at; jbProgress(); }
  };
}

// The jukebox in its place (gallery.js)
const jbOnPage = () => !!document.getElementById("jb-list");
function jbMount(box, k) {
  const c = jbControls("jb");
  box.innerHTML = `<div class="jbody"><div class="jlist" id="jb-list"></div>
    <div class="jvinyl" id="jb-vinyl" aria-hidden="true"><div class="jdeck"><div class="jdiscw" title="${esc(t("jb.scratch"))}"><div class="jdisc"><div class="jlabel"></div></div></div>${JB_ARM_SVG}</div><div class="jvtitle strong"></div><div class="jvsub muted small"></div></div></div>
    <div class="jplayer" id="jb-player">
      <div class="jctl">${c.buttons}</div>
      <div class="jnow"><div class="jnames"><span class="strong" id="jb-title"></span></div>${c.seek}</div>
      ${c.volume}
    </div>`;
  jbBind("jb");
  jbScratch(box.querySelector(".jdiscw"));
  jbMini();
  return jbLoad(k);
}

// The record scratched with the mouse, as a DJ's: held, it stops; the point held follows the pointer, the record as
// far as the hand goes (near its middle: as the hand moves along it), the sound with it, forwards or backwards at the speed of the hand (a
// turn: the record's turn while it plays), in short pieces of the sound; let go, it turns and plays on from there.
const JB_TURN = 2.2;                                                  // (seconds of sound a turn: .jdisc's turn, style.css jspin)
function jbScratch(wrap) {
  const disc = wrap.querySelector(".jdisc");
  let held = null;
  const at = (ev) => { const r = wrap.getBoundingClientRect(); return [ev.clientX - r.left - r.width / 2, ev.clientY - r.top - r.height / 2, r.width / 2]; };
  const shown = () => { const m = new DOMMatrix(getComputedStyle(disc).transform); return Math.atan2(m.b, m.a); };     // (where the record is now)
  wrap.onpointerdown = (ev) => {
    if (!JB.buf || ev.button) return;
    ev.preventDefault(); wrap.setPointerCapture(ev.pointerId);
    if (JB.playing) { JB.base = jbU(); jbHalt(); }
    if (!JB.rev || JB.rev.from !== JB.buf) {                          // (the sound backwards, made once a sound)
      const b = JB.buf, r = jbAudio().createBuffer(b.numberOfChannels, b.length, b.sampleRate);
      for (let c = 0; c < b.numberOfChannels; c++) r.getChannelData(c).set(b.getChannelData(c).slice().reverse());
      JB.rev = { from: b, buf: r };
    }
    held = { p: at(ev), turn: shown(), t: performance.now() };
    disc.style.transition = "none"; disc.style.animation = "none"; disc.style.transform = `rotate(${held.turn}rad)`;     // (held: right under the hand, no delay)
  };
  wrap.onpointermove = (ev) => {
    if (!held) return;
    const p = at(ev), [x0, y0] = held.p, now = performance.now(), dt = Math.max(1, now - held.t) / 1000;
    const r0 = Math.max(Math.hypot(x0, y0), p[2] * 0.3);       // (the turn the hand gives: its move across the radius where it holds)
    const d = ((p[0] - x0) * -y0 + (p[1] - y0) * x0) / (r0 * Math.max(Math.hypot(x0, y0), 1e-6));
    held.p = p; held.t = now; held.turn += d;
    disc.style.transform = `rotate(${held.turn}rad)`;
    const was = JB.base, to = Math.max(0, Math.min(jbLength(), was + (d / (2 * Math.PI)) * JB_TURN)), speed = Math.abs(to - was) / dt;
    JB.base = to;
    if (speed < 0.05) return;
    const ctx = jbAudio(), src = ctx.createBufferSource(), g = ctx.createGain(), back = to < was, len = JB.buf.duration;
    src.buffer = back ? JB.rev.buf : JB.buf; src.playbackRate.value = Math.min(4, speed);
    g.gain.setValueAtTime(0, ctx.currentTime); g.gain.linearRampToValueAtTime(1, ctx.currentTime + 0.005); g.gain.linearRampToValueAtTime(0, ctx.currentTime + dt);
    src.connect(g); g.connect(JB.own);
    src.start(0, Math.max(0, Math.min(len - 0.001, back ? len - jbWrap(was) : jbWrap(was))), Math.abs(to - was) + 0.01);
    jbShow();
  };
  wrap.onpointerup = wrap.onpointercancel = () => {
    if (!held) return;
    const turn = held.turn;
    held = null;
    disc.style.transform = ""; disc.style.animation = ""; disc.style.transition = "";
    disc.style.animationDelay = `${-(((turn / (2 * Math.PI)) % 1 + 1) % 1) * JB_TURN}s`;     // (it turns on from where the hand left it)
    jbStart(JB.base); jbShow();                                // (let go: it turns and plays again)
  };
}

// The tonearm: at rest beside the record, on its edge as the sound begins, towards its label as it goes on, brought back where the
// sound is when it loops or is moved. (In the record's radius: from its pivot to the record's middle, its length, its needle's circles.)
const JB_ARM = { from: 1.464, long: 1.4, edge: .97, label: .5, down: 59.95, rest: 2, move: 450 };
const JB_ARM_SVG = `<svg class="jarm" viewBox="0 0 271 222"><circle cx="237.7" cy="37.7" r="19" class="b"/><circle cx="237.7" cy="37.7" r="13" class="m"/>
  <g class="jarmg"><rect x="230.7" y="8" width="14" height="17" rx="3" class="b"/><path d="M237.7 20V152" class="t"/><path d="M233 150h9.4l1.2 24q0 5-5.9 5t-5.9-5z" class="h"/><circle cx="237.7" cy="37.7" r="6" class="b"/></g></svg>`;
const jbArmTurn = (at) => {                                  // (at: 0 on the edge, 1 by the label; degrees from straight down)
  const { from, long, edge, label, down } = JB_ARM, r = edge - (edge - label) * at;
  return down - Math.acos((from * from + long * long - r * r) / (2 * from * long)) * 180 / Math.PI;
};
function jbArm() {
  const arm = document.querySelector("#jb-vinyl .jarmg");
  if (!arm || (JB.playing && performance.now() < JB.armed)) return;      // (on its way back: exactly there once arrived)
  const len = jbLength(), at = JB.playing || JB.base > 0 ? jbWrap(jbU()) / len : null, turn = (x) => (x == null || !len ? JB_ARM.rest : jbArmTurn(Math.min(1, x)));
  const far = Math.abs(turn(at) - (JB.arm ?? JB_ARM.rest)) > 2, to = far && JB.playing ? at + JB_ARM.move / 1000 * JB.rate / len : at;     // (to where the sound will be then)
  JB.arm = turn(to); JB.armed = far ? performance.now() + JB_ARM.move : 0;
  arm.style.transition = far ? `transform ${JB_ARM.move}ms ease-in-out` : "none";
  arm.style.transform = `rotate(${JB.arm.toFixed(3)}deg)`;
}

// The list: a block a kind, its sounds on as many columns as there is room for: its number, its name (the official title, else "Music 12"; "???" until heard
// or shown by hand), its length.
function jbRows(fresh) {
  const box = $("jb-list");
  if (!box || !JB.tracks.length) return;
  const on = JB.cur && JB.curKey === JB.key ? JB.cur.id : "";
  if (fresh || box.dataset.key !== JB.key) {
    box.dataset.key = JB.key;
    const own = GL.key === JB.key;
    const row = (x) => {
      const b = jbBonus(x), hand = jbByHand(x), name = esc(jbName(x, JB.key));
      if (!jbHeard(x)) return `<button type="button" class="jrow unheard${jbCame(x)}" data-v="${b}" title="${esc(t("bonus.unveil"))}"><span class="jn">${x.n}</span><span class="jname mystery">${GL_UNKNOWN}</span><span class="jeye">${glIcon(GL_EYE_ICON, 15)}</span></button>`;
      return `<div class="jcell" data-v="${b}"><button type="button" class="jrow${hand ? " glmanual" : ""}${jbCame(x)}" data-id="${x.id}" data-v="${b}" title="${hand ? esc(t("jb.hide")) : name}"><span class="jn">${x.n}</span><span class="jname" data-own="${jbOwnKey(x, JB.key)}">${name}${newDot(jbNew(x))}</span><span class="jd">${
        clock(x.loop ? x.loop[1] : x.seconds)}</span></button>${hand ? `<button type="button" class="btn icon ghost small jhide" data-b="${b}" title="${esc(t("bonus.hide"))}" aria-label="${esc(t("bonus.hide"))} : ${name}">${glIcon(GL_NOEYE_ICON, 15)}</button>` : ""}</div>`;
    };
    box.innerHTML = KINDS.map((k) => {
      const all = JB.tracks.filter((x) => x.kind === k), heard = all.filter(jbHeard).length, shown = all.filter((x) => !own || glShows(jbHeard(x)));
      return shown.length ? `<section class="panel jsec"><h3 aria-level="2">${esc(t("jb." + k))}<span class="jcount">${heard}/${all.length}</span>${newDot(all.some(jbNew))}</h3><div class="jcols">${shown.map(row).join("")}</div></section>` : "";
    }).join("") || `<p class="muted">${esc(t("find.none"))}</p>`;
    // (the next and the previous: those heard of its kind)
    const play = (id) => { const x = JB.tracks.find((y) => y.id === id); JB.kind = x.kind; jbPlay(jbList().indexOf(x)); };
    box.querySelectorAll(".jrow:not(.unheard)").forEach((b) => (b.onclick = () => (JB.cur && JB.curKey === JB.key && b.dataset.id === JB.cur.id && JB.buf ? jbToggle() : play(b.dataset.id))));
    box.querySelectorAll(".jrow.unheard").forEach((b) => (b.onclick = () => { if (own && GL.bonus) glUnveil(b.dataset.v); }));
    box.querySelectorAll(".jrow.glmanual").forEach((b) => (b.oncontextmenu = (ev) => { ev.preventDefault(); glHide(b.dataset.v); }));      // (one shown by hand: its button, or a right click, hides it again)
    box.querySelectorAll(".jhide").forEach((b) => (b.onclick = () => glHide(b.dataset.b)));
    box.dataset.on = "";
    arrowList(box, ".jrow", null, "grid");
  }
  box.querySelectorAll(".jrow:not(.unheard)").forEach((b) => {
    const me = b.dataset.id === on;
    b.classList.toggle("on", me);
    if (me) b.setAttribute("aria-current", "true"); else b.removeAttribute("aria-current");
  });
  // the list follows the sound chosen (previous, next, the auto mode)
  const row = on && on !== box.dataset.on && box.querySelector(`.jrow[data-id="${on}"]`);
  if (row) row.scrollIntoView({ block: box.dataset.on ? "nearest" : "center", behavior: box.dataset.on && !noMotion() ? "smooth" : "auto" });
  box.dataset.on = on;
}

// The players: the sound chosen (its name, its game), play or pause, where it is, the volume; the videos follow.
function jbShow() {
  const tr = JB.cur, sub = (tr && jbGame(JB.curKey).title) || "";        // (the mini player's: its game)
  const R = jbRegion(), own = jbOwnLoop(), len = jbLength(), m = JB.mode;
  if (tr) store("hub.player.on", JB.playing || JB.wait ? "1" : "0");       // (whether what a part proposes plays by itself: maps.js glMusicOn)
  jbMini();
  for (const p of PLAYERS) {
    if (!$(p + "-play")) continue;
    const mapOff = p === "jbm" && jbOffers();                  // (none chosen: what the part shown proposes, to play)
    $(p + "-title").textContent = tr ? jbName(tr, JB.curKey) : mapOff ? glMapTrackName() : t("jb.pick");
    if (tr) $(p + "-title").dataset.own = jbOwnKey(tr, JB.curKey); else delete $(p + "-title").dataset.own;
    if (p === "jbm") $(p + "-sub").textContent = mapOff ? jbSub() : sub;
    const pp = $(p + "-play");
    pp.innerHTML = JB.wait ? JB_SPIN : JB.playing ? JB_ICON.pause : JB_ICON.play;
    pp.title = t(JB.wait ? "jb.loading" : JB.playing ? "video.pause" : "video.play"); pp.setAttribute("aria-label", pp.title); pp.dataset.hint = pp.title;
    pp.setAttribute("aria-busy", JB.wait ? "true" : "false");
    pp.disabled = !tr && !JB.tracks.length && !mapOff;
    $(p + "-seek").disabled = !JB.buf;
    $(p + "-mute").innerHTML = JB.muted ? JB_ICON.off : JB_ICON.on;
    $(p + "-mute").title = t(JB.muted ? "video.sound.on" : "video.sound.off"); $(p + "-mute").setAttribute("aria-label", $(p + "-mute").title);
    $(p + "-vol").value = Math.round((JB.muted ? 0 : JB.vol) * 100);
    // under the bar: the intro (when there is room for its name), the part that repeats, bracketed and named
    const band = $(p + "-band"), intro = $(p + "-intro");
    band.hidden = !R;
    if (R) {
      band.style.left = (R[0] / len * 100) + "%"; band.style.width = ((R[1] - R[0]) / len * 100) + "%";
      band.title = !own ? t("jb.mode.loop") : m === "loop" ? t("jb.loop") : t("jb.loop.n", { n: LOOPS });
    }
    intro.style.width = R ? (R[0] / len * 100) + "%" : "0";
    intro.hidden = !R || R[0] / len * $(p + "-seek").offsetWidth < 44;
    $(p + "-len").textContent = clock(len);
    const sb = $(p + "-speed");
    sb.textContent = jbSpeedText(JB.rate); sb.classList.toggle("on", JB.rate !== 1);
    sb.title = t("jb.speed") + " : " + jbSpeedText(JB.rate); sb.setAttribute("aria-label", sb.title);
    const mb = $(p + "-mode");
    mb.innerHTML = JB_ICON["mode_" + m]; mb.title = t("jb.mode." + m); mb.setAttribute("aria-label", mb.title);
  }
  jbVinyl();
  jbProgress();
  if (typeof LIB !== "undefined" && LIB.videoSound) LIB.videoSound();      // (music playing: the videos without sound)
}
// The jukebox's viewer: a record turning while the sound plays, the game's logo on its label (its title without one)
function jbLogo(k) {
  const lib = (typeof GL !== "undefined" && GL.lib) || (typeof LIB !== "undefined" && LIB.data) || (typeof SIDE !== "undefined" && SIDE.lib) || null;
  const g = lib && lib.platforms && lib.platforms.flatMap((x) => x.games).find((x) => x.key === k);
  try { return (g && typeof pic === "function" && (pic(g, "logo", null, LANG) || pic(g, "icon", null, LANG))) || ""; } catch (e) { return ""; }
}
function jbVinyl() {
  const v = $("jb-vinyl");
  if (!v) return;
  const k = (JB.cur && JB.curKey) || JB.key, logo = jbLogo(k), label = v.querySelector(".jlabel");
  if (label.dataset.k !== k) {
    label.dataset.k = k;
    label.innerHTML = logo ? `<img src="${esc(logo)}" alt="">` : esc(jbGame(k).title || "");
  }
  v.classList.toggle("on", !!JB.playing);
  v.querySelector(".jvtitle").textContent = JB.cur ? jbName(JB.cur, JB.curKey) : t("jb.pick");
  v.querySelector(".jvsub").textContent = jbGame(k).title || "";
}

function jbProgress() {
  const len = jbLength(), p = jbPos(), own = jbOwnLoop(), u = jbU(), P = jbPlan();
  // the loop's name: which time through it, outside the loop mode, then the fade
  const pass = own && u >= own[0] ? 1 + Math.floor((u - own[0]) / (own[1] - own[0])) : 1;
  const name = !own || JB.mode === "loop" ? t("jb.loop.mark") : u >= P.fade ? t("jb.loop.fade") : t("jb.loop.pass", { i: Math.min(pass, LOOPS), n: LOOPS });
  for (const id of PLAYERS) {
    const seek = $(id + "-seek");
    if (!seek) continue;
    if (!seek.matches(":active")) seek.value = len ? Math.round(p / len * 1000) : 0;
    $(id + "-at").textContent = clock(p);
    if ($(id + "-bandtext").textContent !== name) $(id + "-bandtext").textContent = name;
  }
  jbArm();
}

// The player, one everywhere (2027-01-01, his rule): in a game's sheet always, whatever its tab (the jukebox's own place has its own), on the other pages while a sound is chosen. A tab that opens; held, it
// is moved anywhere around the sheet (never over its header nor the menu), kept there. What a part proposes (a map's music, a battle's: maps.js glMusic) takes the place of what plays; nothing chosen: what it proposes, named.
const jbSheet = () => typeof GL !== "undefined" && APP.views[APP.current] === APP.views.gallery && !!GL.tracks && GL.tracks.key === GL.key && !!$("gl-grid");
const jbOffers = () => !JB.cur && jbSheet();
const JB_AT = { x: "right", y: "bottom", dx: 24, dy: 14 };     // (from the corner nearest to it, so that it opens towards the middle)
const jbAt = () => { try { return { ...JB_AT, ...JSON.parse(store("hub.player.at")) }; } catch (e) { return JB_AT; } };
// where it may go: the sheet under its header, the window's foot aside (the gamepad's buttons)
function jbArea() {
  const r = $("view").getBoundingClientRect(), grid = jbSheet() && $("gl-grid").getBoundingClientRect(), pad = $("app").dataset.pad ? 45 : 0;
  return { left: Math.max(0, r.left), top: grid ? Math.min(grid.top, innerHeight / 2) : Math.max(0, r.top), right: Math.min(innerWidth, r.right), bottom: innerHeight - pad };
}
function jbPut(m, at = jbSheet() ? jbAt() : JB_AT) {
  const A = jbArea(), w = m.offsetWidth, h = m.offsetHeight, most = (v, room) => Math.max(0, Math.min(v, room));
  const dx = most(at.dx, A.right - A.left - w), dy = most(at.dy, A.bottom - A.top - h);
  Object.assign(m.style, { left: at.x === "left" ? A.left + dx + "px" : "auto", right: at.x === "left" ? "auto" : innerWidth - A.right + dx + "px", top: at.y === "top" ? A.top + dy + "px" : "auto", bottom: at.y === "top" ? "auto" : innerHeight - A.bottom + dy + "px" });
  document.documentElement.style.setProperty("--jroom", at.x === "right" && at.y === "bottom" && at.dy < 60 && !m.hidden ? m.firstChild.offsetHeight + at.dy + 10 + "px" : "0px");      // (at its first place: the lists under it end above it)
}
function jbMoves(m) {
  const put = (x, y) => {                                     // (its corner on the page)
    const A = jbArea(), w = m.offsetWidth, h = m.offsetHeight, left = x - A.left, top = y - A.top, right = A.right - x - w, bottom = A.bottom - y - h;
    const at = { x: left < right ? "left" : "right", y: top < bottom ? "top" : "bottom", dx: Math.max(0, Math.round(Math.min(left, right))), dy: Math.max(0, Math.round(Math.min(top, bottom))) };
    store("hub.player.at", JSON.stringify(at)); jbPut(m, at);
  };
  m.onpointerdown = (ev) => {
    if (ev.button || ev.target.closest("input, a, .jmbox button")) return;
    const r = m.getBoundingClientRect(), dx = ev.clientX - r.left, dy = ev.clientY - r.top, all = new AbortController(), on = (k, fn) => addEventListener(k, fn, { signal: all.signal });
    on("dragstart", (e) => e.preventDefault());               // (the browser's own drag, of what was under it: it would take the pointer)
    on("pointermove", (e) => {
      if (!m.classList.contains("moving") && Math.hypot(e.clientX - ev.clientX, e.clientY - ev.clientY) < 5) return;
      if (!m.classList.contains("moving")) { m.classList.add("moving"); m.setPointerCapture(ev.pointerId); }
      put(e.clientX - dx, e.clientY - dy);
    });
    const end = () => {                                       // (moved: not pressed)
      all.abort();
      if (!m.classList.contains("moving")) return;
      m.classList.remove("moving");
      const no = (e) => { e.stopPropagation(); e.preventDefault(); };
      addEventListener("click", no, true); setTimeout(() => removeEventListener("click", no, true));
    };
    on("pointerup", end); on("pointercancel", end);
  };
  m.onkeydown = (ev) => {                                     // (Shift and the arrows: moved by the keyboard)
    const d = ev.shiftKey && { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[ev.key], r = d && m.getBoundingClientRect();
    if (!d || ev.target.matches("input")) return;
    ev.preventDefault(); ev.stopPropagation(); put(r.left + 40 * d[0], r.top + 40 * d[1]);
  };
}
addEventListener("resize", () => { const m = $("jb-mini"); if (m && !m.hidden) jbPut(m); });
function jbMini() {
  let m = $("jb-mini");
  const off = jbOffers(), show = (!!JB.cur || off) && !jbOnPage();
  if (!m && show) {
    const c = jbControls("jbm");
    m = document.createElement("div");
    m.className = "jmini"; m.id = "jb-mini";
    m.innerHTML = `<div class="jmtab"><button type="button" class="btn icon ghost small jmtabplay" id="jbm-tabplay"></button><button type="button" class="jmtabopen" id="jbm-tab" title="${esc(t("jb.mini.open"))}"><span class="jmtabnames"><span class="jmtabname" id="jbm-tabname"></span><span class="jmtabsub muted small" id="jbm-tabsub"></span></span>${EQ}${JB_SPIN}${JB_ICON.up}</button></div>
      <section class="jmbox panel" aria-label="${esc(t("nav.jukebox"))}">
        <div class="jmhead">${EQ}<div class="jmnames"><span class="strong" id="jbm-title"></span><span class="muted small" id="jbm-sub"></span></div>
          <a class="btn icon ghost small" id="jbm-go" title="${esc(t("jb.goto"))}" aria-label="${esc(t("jb.goto"))}">${JB_ICON.go}</a>
          <button type="button" class="btn icon ghost small" id="jbm-stop" title="${esc(t("jb.stop"))}" aria-label="${esc(t("jb.stop"))}">${JB_ICON.stop}</button>
          <button type="button" class="btn icon ghost small" id="jbm-fold" title="${esc(t("jb.mini.close"))}" aria-label="${esc(t("jb.mini.close"))}">${JB_ICON.down}</button></div>
        ${c.seek}
        <div class="jmctl"><div class="jctl">${c.buttons}</div>${c.volume}</div>
      </section>`;
    $("app").appendChild(m);
    jbBind("jbm"); jbMoves(m);
    $("jbm-tab").onclick = () => { JB.miniOpen = true; jbShow(); $("jbm-play").focus(); };
    $("jbm-tabplay").onclick = () => $("jbm-play").click();
    $("jbm-fold").onclick = () => { JB.miniOpen = false; jbMini(); $("jbm-tab").focus(); };
    $("jbm-stop").onclick = () => { store("hub.player.on", "0"); jbStop(); };
    return jbShow();                                               // (its buttons as the sound is: jbShow comes back here)
  }
  if (!m) return;
  m.hidden = !show;
  m.classList.toggle("open", JB.miniOpen);
  m.classList.toggle("playing", JB.playing); m.classList.toggle("loading", JB.wait);
  jbPut(m);
  if (!show) return;
  const tp = $("jbm-tabplay");
  $("jbm-tabname").textContent = off ? glMapTrackName() : jbName(JB.cur, JB.curKey);
  $("jbm-tabsub").textContent = jbSub();
  tp.innerHTML = JB.playing ? JB_ICON.pause : JB_ICON.play;
  tp.title = t(JB.playing ? "video.pause" : "video.play"); tp.setAttribute("aria-label", tp.title);
  $("jbm-go").href = "#/library/" + (off ? GL.key : JB.curKey) + "/jukebox";
}
// (under its name: what it is there for, a map's, a battle's; else its game)
const jbSub = () => (typeof GL !== "undefined" && GL.musicWant && (!JB.cur || (JB.curKey === GL.key && JB.cur.id === GL.musicWant)) ? t(GL.kind === "monsters" ? "gl.view.music" : "gl.music") : jbGame(JB.cur ? JB.curKey : GL.key).title || "");

async function jbLoad(k) {
  if (k !== JB.key || JB.tracksLang !== LANG) { JB.key = k; JB.tracks = []; }      // (the titles are in the hub's language)
  JB.kind = JB.cur && JB.curKey === k ? JB.cur.kind : "music";
  jbShow();
  const g = JB.games.find((x) => x.key === k), box = $("jb-list");
  if (!g || !g.ready) {
    box.dataset.key = "";
    box.innerHTML = `<div class="jempty"><p class="muted">${esc(t(g ? "jb.missing" : "jb.none"))}</p>${g ? `<a class="btn" href="#/library/${esc(k)}">${esc(t("jb.sheet"))}</a>` : ""}</div>`;
    return;
  }
  const lib = typeof GL !== "undefined" && GL.key === k && GL.dataKey === k + "|" + LANG;               // (read when the game opened in the library: at once)
  const seen = lib ? Promise.resolve(GL.seen) : api("progress_seen", { platform: g.platform, game: g.game }).catch(() => null);   // (the game may have been played meanwhile)
  const viewed = lib ? Promise.resolve(GL.viewed) : api("progress_viewed", { platform: g.platform, game: g.game }).catch(() => null);
  if (!JB.tracks.length && typeof GL !== "undefined" && GL.tracks && GL.tracks.key === k && GL.tracks.lang === LANG) { JB.tracks = GL.tracks.list; JB.tracksLang = LANG; }   // (read when its Bonus opened)
  if (!JB.tracks.length) {
    box.dataset.key = "";
    box.innerHTML = skeleton.rows();
    try {
      const r = await api("jukebox_tracks", { platform: g.platform, game: g.game, lang: LANG });
      if (JB.key !== k) return;
      JB.tracks = r.tracks; JB.tracksLang = LANG;
    } catch (e) { box.innerHTML = ""; return; }
  }
  [JB.seen, JB.viewed] = await Promise.all([seen, viewed]);
  if (JB.key !== k || !$("jb-list")) return;
  if (typeof glTabs === "function" && GL.key === k && GL.data) glTabs();      // (Bonus's tab: its count)
  box.dataset.key = "";
  jbRows(true); jbShow();
}

// The former page of the jukebox: its tab in Bonus.
APP.views.jukebox = {
  show(args) { location.replace("#/library/" + (args.length >= 2 ? `${args[0]}/${args[1]}/` : JB.curKey ? JB.curKey + "/" : "") + "jukebox"); },
};

// The mini player follows the pages.
window.addEventListener("hashchange", () => setTimeout(jbMini));       // (once the page has changed)

// --- the keyboard, as YouTube's, for the sound or video in sight: the sheet's video in the library,
// else the jukebox's sound. K (Space on the jukebox's page or in a player): play / pause; J / L: 10 s back / on; M: sound
// off / on; R: again from the start, playing; Shift+P / Shift+N: previous / next; < / >: slower / faster (the jukebox); 0-9: at 0 %-90 %; Home / End: start / end; in a player (its buttons
// focused): ← / → 5 s back / on, ↑ / ↓ the volume. Not while typing, in a window over the page, nor in the translation. ---
function jbMedia() {
  const v = APP.current === "library" && $("vid");
  if (v) {
    const box = $("media"), click = (sel) => { const b = box.querySelector(sel); if (b) b.click(); };
    const at = (x) => { if (v.duration) v.currentTime = Math.max(0, Math.min(v.duration - 0.05, x)); };
    return {
      toggle: () => click(".vplay"), seek: (d) => at(v.currentTime + d), to: (f) => at(f * v.duration), mute: () => click(".vmute"),
      restart: () => { at(0); if (v.paused) click(".vplay"); },
      step: (d) => LIB.videoStep && LIB.videoStep(d),
      volume: (d) => { LIB.vvol = Math.max(0, Math.min(1, Math.round((v.volume + d) * 20) / 20)); LIB.vmuted = false; jbPause(); LIB.videoSound(); },
      shown: () => { const f = box.querySelector(".vframe"); if (!f) return; f.classList.add("keys"); clearTimeout(jbMedia.timer); jbMedia.timer = setTimeout(() => f.classList.remove("keys"), 1500); },
    };
  }
  if (!JB.cur && !jbOnPage()) return null;
  const at = (x) => { if (!JB.buf) return; x = Math.max(0, Math.min(jbLength() - 0.05, x)); if (JB.playing) jbStart(x); else { JB.base = x; jbProgress(); } };
  return {
    toggle: jbToggle, seek: (d) => at(jbPos() + d), to: (f) => at(f * jbLength()), step: jbStep, speed: jbSpeedStep,
    restart: () => { if (JB.buf) { jbStart(0); jbShow(); jbRows(); } },     // (again and again: back to the start each time)
    mute: () => { JB.muted = !JB.muted; jbAudio(); jbShow(); },
    volume: (d) => { JB.vol = Math.max(0, Math.min(1, Math.round((JB.vol + d) * 20) / 20)); JB.muted = false; store("hub.jukebox.volume", JB.vol); jbAudio(); jbShow(); },
  };
}
document.addEventListener("keydown", (ev) => {
  if (ev.ctrlKey || ev.altKey || ev.metaKey || APP.current === "translation" || document.querySelector(".modal")) return;
  const el = document.activeElement, tag = el ? el.tagName : "";
  if (tag === "TEXTAREA" || tag === "SELECT" || (tag === "INPUT" && el.type !== "range") || (el && el.isContentEditable)) return;
  const m = jbMedia();
  if (!m) return;
  const k = ev.key, low = k.length === 1 ? k.toLowerCase() : k, inPlayer = !!(el && el.closest && el.closest("#jb-player, .jmbox, .vframe"));
  const act = low === "k" || (k === " " && (jbOnPage() || inPlayer)) ? () => m.toggle()
    : low === "j" ? () => m.seek(-10) : low === "l" ? () => m.seek(10) : low === "m" ? () => m.mute() : low === "r" ? () => m.restart()
    : ev.shiftKey && low === "n" ? () => m.step(1) : ev.shiftKey && low === "p" ? () => m.step(-1)
    : (k === "<" || k === ">") && m.speed ? () => m.speed(k === ">" ? 1 : -1)
    : /^[0-9]$/.test(k) ? () => m.to(+k / 10) : k === "Home" ? () => m.to(0) : k === "End" ? () => m.to(1)
    : inPlayer && (k === "ArrowLeft" || k === "ArrowRight") ? () => m.seek(k === "ArrowRight" ? 5 : -5)
    : inPlayer && (k === "ArrowUp" || k === "ArrowDown") ? () => m.volume(k === "ArrowUp" ? 0.05 : -0.05) : null;
  if (!act) return;
  ev.preventDefault(); ev.stopPropagation();
  act();
  if (m.shown) m.shown();
}, true);
