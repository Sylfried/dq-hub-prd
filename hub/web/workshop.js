// The translation workshop (#/translation[/<platform>/<game>/<language>]): a game chosen in the menu on the left, its
// platform in the header, a language in a list; the texts of one file (its tab), filtered and searched, side by side in a viewer (a card
// each, the one in the middle edited beside it), without the codes the game always has (they come back on saving); the
// whole translation to Excel and back.
"use strict";

const S = { projects: [], platform: null, game: null, language: null, summary: null, rows: [], selected: null, detail: null,
            filters: { file: "", search: "", english: [], alike_en: [], alike: [], translation: [], checks: [] }, lastInput: null,
            findText: "", findAt: [], findKeys: [], findFiles: [], findAll: false, findPos: -1, values: null, vals: {}, groups: [], target: null, ctxOpen: new Set(), push: 0,
            tabs: {}, files: {}, drafts: {} };     // (where each tab was, each game's tab, what was typed and not saved: in memory only, gone when the hub is closed)
// Where each tab (a game, a language, a file) was left: its text and where its card was scrolled;
// each game's tab; what was typed in a text and not saved. Kept while the hub is open, never on disk.
const tabKey = () => `${S.game}|${S.language}|${S.filters.file}`;
const draftKey = (key) => `${S.game}|${S.language}|${key}`;
const PAGE = 500;                                         // texts asked at a time (the next ones when scrolled to)
const FIELD_LABELS = { 0: "field.0", 1: "field.1", 2: "field.2", 3: "field.3", 4: "field.4", 5: "field.5", 6: "field.6", 7: "field.7", 8: "field.8", 9: "field.9" };
const fieldName = (n) => (FIELD_LABELS[n] ? t(FIELD_LABELS[n]) : t("field.n", { n }));

// The codes that frame a text of DQ IV-VI (@1 label @, the fields of a name, end of message, mark of some labels):
// never shown, only what lies between them (pack.TAGS).
const TAGS = /(?:\r?\n@c\d+@|@c\d+@|@[0-9ab]?|[\ufffd\xfe])+/g;

// The game's raw text, readable: speaker, names, variants, bubbles, pauses, line breaks as tags (noWho: without the
// speaker); the codes left out, the fields of a name apart.
function fmt(raw, noWho, names, lang) {        // names: {code: token} of the row; lang: the language of the text (codeWord)
  let s = esc(raw);
  s = s.replace(/^@a(.*?)@b/, (m, n) => (n && !noWho ? `<span class="chip who">${nameText(n, names, lang)}</span> ` : ""));
  s = s.replace(/\r?\n@c\d+@$/, "");
  s = s.replace(/^(?:\s*(?:%3|%0(?!%a)))+/, "").replace(/%4\s*$/, "").replace(/%4(\r?\n㈡\r?\n)%3/g, "$1");   // (%3 … %4: a narration)
  s = s.replace(TAGS, "\u0001").replace(/^\u0001+|\u0001+$/g, "").replace(/\u0001+/g, '<span class="fsep">·</span>');
  s = s.replace(/(%0)?(%a\d+)/g, (m, big, c) => `<span class="chip">${esc(nameWord(c, big, names, lang))}</span>`);
  s = s.replace(/%0/g, "");                             // (a capital mark before no name)
  s = s.replace(/%[A-Z]\d*%X/g, '<span class="chip v">⟨</span>').replace(/%Y/g, '<span class="chip v">|</span>').replace(/%Z/g, '<span class="chip v">⟩</span>');
  s = s.replace(/㈡/g, `<span class="chip b">${esc(t("chip.bubble"))}</span>`).replace(/㈢/g, `<span class="chip p">${esc(t("chip.pause"))}</span>`);
  s = s.replace(/\{([a-z_]+)\}/g, '<span class="chip">$1</span>');
  return s.replace(/\r?\n/g, "<br>");
}

// What a code is called in the language of the text that holds it (lang: "en", "fr" the translation's, none: the hub's): hero, the name 2, Dragon Warrior's
// enemy... (sources.words).
function codeWord(code, lang) {
  const [w, n] = code.split(" "), of = lang && S.summary && S.summary.words[lang === "en" ? "en" : "own"], said = of ? of[w] : t("chip." + w);
  return (!said || said === "chip." + w ? w : said) + (n ? " " + n : "");
}
const codeSaid = (s, lang) => s.replace(/\{([a-z_]+)\}/g, (m, w) => `{${codeWord(w, lang)}}`);      // (Dragon Warrior's codes in a text)
// A name as the editor writes it ({hero}, {Name 2}...: the token the server gave for its code, else "name").
function nameWord(code, big, names, lang) {
  const w = codeWord(((names || {})[code] || "{name}").slice(1, -1), lang);
  return big ? (w[0].toUpperCase() !== w[0] ? w[0].toUpperCase() + w.slice(1) : "^" + w) : w;
}
const nameText = (s, names, lang) => s.replace(/(%0)?(%a\d+)/g, (m, big, c) => nameWord(c, big, names, lang));

// What a text says, without its speaker and codes, to compare two versions; the pieces of a text in parts (the fields
// of a name...) apart, as \u0001 (diff draws it as the other columns' dot).
const plain = (s, names) => (s || "").replace(/^@a[^@]*@b/, "").replace(/^(?:\s*(?:%3|%0(?!%a)))+|%4\s*$/g, "").replace(/%4(\r?\n㈡\r?\n)%3/g, "$1").replace(TAGS, " \u0001 ").replace(/%[A-Z]\d*%X/g, " ⟨ ").replace(/%Y/g, " | ").replace(/%Z/g, " ⟩ ")
  .replace(/(%0)?(%a\d+)/g, (m, big, c) => "{" + nameWord(c, big, names) + "}").replace(/%0/g, "").replace(/[ \t]+/g, " ").trim()
  .replace(/^(?:\u0001\s*)+|(?:\s*\u0001)+$/g, "").replace(/\u0001(?:\s*\u0001)+/g, "\u0001");   // (variants as ⟨ | ⟩, a name as {its word})
const same = (a, b) => plain(a).replace(/\s+/g, " ") === plain(b).replace(/\s+/g, " ");      // line breaks do not count

// Words of b that a lacks (<ins>) and of a that b lacks (<del>): what changed between two texts.
function diff(a, b) {          // word by word: the words added underlined, those removed struck, each after the spaces it has in its text; \f, where a window ends, as it is in b (Japanese, Chinese: letter by letter)
  const letters = /[\u3040-\u30ff\u4e00-\u9fff]/.test(a + b), sep = letters ? "" : " ";
  const tok = (v) => (letters ? [...(v || "")].map((c) => ["", c]) : [...(v || "").matchAll(/([ \t\u00a0]*)([\n\f]|[^ \t\u00a0\n\f]+)/g)].map(([, gap, w]) => [gap, w]));
  const x = tok(a), y = tok(b);
  if (x.length * y.length > 250000) return esc(b);
  const L = Array.from({ length: x.length + 1 }, () => new Int16Array(y.length + 1));
  for (let i = x.length - 1; i >= 0; i--) for (let j = y.length - 1; j >= 0; j--)
    L[i][j] = x[i][1] === y[j][1] ? L[i + 1][j + 1] + 1 : Math.max(L[i + 1][j], L[i][j + 1]);
  const parts = [];
  let i = 0, j = 0;
  while (i < x.length || j < y.length) {
    if (i < x.length && j < y.length && x[i][1] === y[j][1]) { parts.push(["=", ...y[j]]); i++; j++; }
    else if (j < y.length && (i >= x.length || L[i][j + 1] >= L[i + 1][j])) { parts.push(["+", ...y[j]]); j++; }
    else { if (!/[\n\f]/.test(x[i][1])) parts.push(["-", ...x[i]]); i++; }
  }
  let out = "", start = true, run = null, words = [];          // the words of a kind that follow each other: one mark
  const flush = () => {
    if (!run) return;
    const gap = words[0][0], text = esc(words.map(([g, w], n) => (n ? g : "") + w).join(""));
    if (run === "-") out += start ? `<del>${text}${sep}</del>` : `<del>${gap || sep}${text}</del>`;        // (with its space: where the words removed are left out, nothing stays of them)
    else { out += gap + (run === "=" ? text : `<ins>${text}</ins>`); start = false; }
    run = null; words = [];
  };
  for (const [k, gap, w] of parts) {
    if (w === "\n" || w === "\f") { flush(); out += w === "\n" ? "<br>" : w; start = true; continue; }
    if (w === "\u0001") {                                        // (between two pieces: the dot, never marked)
      if (k !== "-") { flush(); out += (start ? "" : gap) + '<span class="fsep">·</span>'; start = false; }
      continue;
    }
    if (k !== run) flush();
    run = k; words.push([gap, w]);
  }
  flush();
  return out;
}

const checkText = (c) => {
  const v = c.code === "fields" ? { fields: c.values.fields.replace(/@(\d)/g, (m, n) => fieldName(n)).replace(/ (?=\S)/g, " ") } : c.values && c.values.codes ? { ...c.values, codes: codeSaid(c.values.codes, "fr") } : c.values || {}, x = t("chk." + c.code, v);
  return x === "chk." + c.code ? c.message : x;
};
const level = (r) => r.checks.some((c) => c.level === "problem") ? "bad" : r.checks.some((c) => c.level === "potential") ? "warn" : "";

// --- projects: the games chosen in the menu on the left (app.js: the hub's own texts no more here, the
// edit mode changes them where they show: every game of every platform, those not translatable yet saying so),
// their platforms in the header ---
async function loadProjects(game, language) {
  S.projects = (await api("projects")).filter((p) => p.platform !== "hub");
  if (APP.current !== "translation") return;
  SIDE.can = new Set(S.projects.map((p) => p.game)); SIDE.go = (g) => openGame(g);     // (the menu: the games it translates)
  const last = (store("hub.project") || "").split("|"), to = [game, last[0], ...SIDE.can].find((k) => k && sideVersions(k).length);
  if (to) openGame(to, to === game ? language : to === last[0] ? last[1] : null);
}

// The header (app.js gameHead): its language (how far each is translated, in the list) and Add at the end of the list.
function renderTabs() {
  const p = S.projects.find((x) => x.game === S.game && !toolWaits(x.game)) || {};
  const L = (p.languages || []).find((l) => l.code === S.language);
  gameHeadSet(S.game, (g) => openGame(g));
  for (const id of ["gl-lang", "more", "guide", "intro"]) $(id).hidden = !p.game;      // (a game not translatable yet, or without its files: nothing to add nor share)
  Object.assign($("gl-lang").dataset, { pad: "Y", hint: t("language") });
  // its languages, and at the end of the list another one added
  // (the translations, then the languages the game was published in, to correct: how many texts were)
  const far = (l) => (l.original ? t(l.corrections ? "lang.fixes" : "lang.original", { n: l.corrections }) : l.percent + " %"), all = p.languages || [];
  const part = (of, head) => (of.length ? [{ head: t(head) }, ...of.map((l) => ({ value: l.code, label: l.name, sub: far(l), subCls: l.original ? "" : pctCls(l.percent) }))] : []);
  if (p.game) gameHeadLang(L ? L.name : "—", L ? (L.original ? `<span class="muted">${esc(far(L))}</span>` : pctTag(L.percent)) : "", (b) => dropdown(b, [...part(all.filter((l) => !l.original), "lang.translations"), ...part(all.filter((l) => l.original), "lang.originals"),
    ...(p.scripts.length ? [{ value: "+", label: t("lang.add"), add: true }] : [])], S.language,
    (c) => (c === "+" ? addLanguage(S.game, p.scripts, (code) => loadProjects(S.game, code)) : openGame(S.game, c))));
  whenShown(() => sideAt(S.game));
}

async function openGame(game, language) {
  const p = S.projects.find((x) => x.game === game);
  S.game = game;
  renderTabs();
  const waits = toolWaits(game);                             // (a game the hub does not translate yet, or whose files are not there)
  $("w-wait").hidden = !waits; $("w-all").hidden = waits;
  if (waits) { deckEmpty(); $("editside").innerHTML = ""; return toolWait($("w-wait"), "translation", game); }      // (what was loading there: nothing more to wait for)
  intro("translation");
  if (!p.languages.length) {
    $("toolbar").hidden = $("ftabs").hidden = true;
    deckMessage(`<div class="empty"><p>${esc(t("no.language"))}</p><button type="button" class="btn btn-a" id="add-first">${esc(t("lang.add"))}</button></div>`);
    $("add-first").onclick = () => addLanguage(game, p.scripts, async (code) => { await loadProjects(game, code); });
    return;
  }
  const has_ = (c, of) => c && of.some((l) => l.code === c), own = p.languages.filter((l) => !l.original);      // (without one asked: a translation first)
  S.language = [language, store("hub.lang." + game)].find((c) => has_(c, p.languages)) || [LANG, "fr-fr"].find((c) => has_(c, own)) || p.languages[0].code;
  store("hub.lang." + game, S.language);
  renderTabs();
  if (!p.ready) {
    $("toolbar").hidden = $("ftabs").hidden = true;
    deckMessage(`<div class="empty"><p>${esc(t("not.ready"))}</p><button type="button" class="btn btn-a" id="read">${esc(t("read.files"))}</button></div>`);
    $("read").onclick = async () => { status(t("reading")); await api("read_files", { game }); status(""); p.ready = true; openGame(game, S.language); };
    return;
  }
  $("toolbar").hidden = $("ftabs").hidden = false;
  store("hub.project", game + "|" + S.language);
  if (!S.summary || S.summary.game !== game || S.summary.language !== S.language) {   // another game or language: its places are loading
    $("f-file").innerHTML = ""; $("f-filters").innerHTML = "";
    S.summary = null; deckLoading();
  }
  status(t("reading"));
  fontsReady();                                              // (asked first: the texts wait for them)
  // everything the page shows read first (in one block, the loading animation until then): the
  // summary, the values, the checks' counts (a few seconds the first time: the hub reads them at its start), the texts
  const lang = S.language, [sm, values, checks, facets] = await Promise.all([api("summary", { game, language: lang }),
    api("values", { game, language: lang }).catch(() => ({})), api("check_counts", { game, language: lang }).catch(() => null),
    api("facets", { game, language: lang, ...S.filters }).catch(() => null)]);
  if (!$("strip") || S.game !== game || S.language !== lang) return;   // (the page or the game changed meanwhile)
  if (checks) sm.checks = checks;
  S.summary = sm; S.facets = facets;
  const files = fileTabs(), has = (id) => id && files.some((f) => f.id === id), left = S.files[`${game}|${S.language}`];
  const keep = has(left) ? left : has(S.filters.file) ? S.filters.file : (files[0] || {}).id || "";
  S.filters = { ...S.filters, file: keep };
  S.selected = null; S.vals = {}; S.values = values;
  await loadRows();
  status("");
  if (!$("strip") || S.summary !== sm) return;
  renderFilters();
  countChecks();
}

// The checks of every text take a few seconds the first time: counted aside, the filter shows them when they come.
async function countChecks() {
  const sm = S.summary;
  if (sm.checks) return;
  const c = await api("check_counts", { game: sm.game, language: sm.language }).catch(() => null);
  if (c && S.summary === sm && $("f-filters")) { sm.checks = c; await facetsRead(); renderFilters(); }
}
// What the filters keep, every file together: only the files holding texts they keep, each with
// how many; beside each value of a filter, how many texts it would keep with the other filters as they are. A filter
// changed: the file shown stays if it still holds texts, else the first that does.
const fileTabs = () => (S.facets ? S.facets.files : S.summary.files);
async function facetsRead() {
  const sm = S.summary, seq = (S.facetsSeq = (S.facetsSeq || 0) + 1);
  const r = await api("facets", { game: S.game, language: S.language, ...S.filters }).catch(() => null);
  if (S.summary === sm && seq === S.facetsSeq) S.facets = r;       // (filters changed meanwhile: theirs)
}
async function refilter() {
  await facetsRead();
  const files = fileTabs(), f = S.filters;
  if (!files.some((x) => x.id === f.file)) f.file = (files[0] || {}).id || "";
  renderFilters();
  loadRows();
}

// The filters: one list, a part per kind of filter (several values at once: it stays open, its counts
// and the texts follow each choice), beside the search: english (DQ IV-VI: how the
// English stands against the DS's), alike_en, alike (how much alike the mobile's text and the DS's are, in English then in the language: BANDS), translation (done, to do, nothing to do), checks (problems, notes); then the file,
// the whole width under them (a tab each, scrolled sideways by the wheel or a trackpad; the arrows to the one before or
// after). The filters work together; the values of one, any of
// them; its button shows the values chosen.
const BANDS = [[100, 100], [90, 99], [75, 89], [50, 74], [25, 49], [0, 24]];      // (translation/workshop.py)
const bands = () => BANDS.map(([a, z]) => [String(a), a === z ? `${a} %` : t("filter.band", { a, z })]);
const FILTERS = {
  english: (sm) => sm.english.map((e) => [e, t("eng." + e)]), alike_en: (sm) => (sm.english.length ? bands() : []), alike: (sm) => (sm.official ? bands() : []),
  translation: (sm) => sm.translation.map((s) => [s, t("tr." + s)]),
  checks: () => [["problem", t("problems")], ["potential", t("problems.potential")], ["note", t("state.note")]],
};
function renderFilters() { morph([...$("fbar").children], filtersDraw); undoButtons(); }
function filtersDraw() {
  const sm = S.summary, f = S.filters, F = S.facets, files = fileTabs();
  const counts = {};
  if (F) Object.keys(FILTERS).filter((k) => k !== "checks").forEach((k) => Object.entries(F[k] || {}).forEach(([v, n]) => (counts[k + ":" + v] = n)));
  else sm.table.forEach((r) => ["english", "translation"].forEach((k) => { counts[k + ":" + r[k]] = (counts[k + ":" + r[k]] || 0) + r.count; }));
  const list = $("f-file"), at = files.findIndex((x) => x.id === f.file);
  list.innerHTML = files.map((x) => `<button type="button" role="tab" class="ftab${x.id === f.file ? " on" : ""}" aria-selected="${x.id === f.file}" data-file="${esc(x.id)}">` +
    `<span class="fid">${esc(x.id)}</span>${x.label ? `<span>${esc(ctxWord(x.label))}</span>` : ""}<span class="fn">${x.count.toLocaleString(LANG)}</span></button>`).join("");   // (the port's own texts)
  const pick = (id) => { if (!id || id === f.file) return; f.file = id; renderFilters(); loadRows(); };
  list.querySelectorAll("[data-file]").forEach((b) => (b.onclick = () => pick(b.dataset.file)));
  const shown = tabKey() + files.length, on = list.dataset.shown !== shown && list.querySelector(".on");      // (the tab chosen in sight, once: the wheel takes the row where one likes)
  list.dataset.shown = shown;
  if (on) { const a = on.offsetLeft, z = a + on.offsetWidth, to = a < list.scrollLeft ? a - 40 : z > list.scrollLeft + list.clientWidth ? z - list.clientWidth + 40 : null;
    if (to != null) list.scrollTo({ left: to, behavior: noMotion() ? "auto" : "smooth" }); }
  $("file-prev").disabled = at <= 0; $("file-next").disabled = at < 0 || at >= files.length - 1;
  $("file-prev").onclick = () => pick((files[at - 1] || {}).id);
  $("file-next").onclick = () => pick((files[at + 1] || {}).id);
  list.parentElement.onwheel = (ev) => {                    // (the tabs scroll, none chosen: a notch, about a tab)
    if (ev.ctrlKey) return;
    ev.preventDefault();
    const d = (Math.abs(ev.deltaX) > Math.abs(ev.deltaY) ? ev.deltaX : ev.deltaY) * (ev.deltaMode === 1 ? 40 : ev.deltaMode === 2 ? 800 : 1), notch = Math.abs(d) >= 50;
    wheelBy(list, notch ? 2 * d : d, notch, true);
  };
  const count = (kind, value) => kind === "checks" ? (F && F.checks ? F.checks[value] : F ? null : sm.checks ? sm.checks[value] : null) : counts[kind + ":" + value] || 0;   // (the checks: "…" until counted)
  for (const kind of Object.keys(FILTERS)) f[kind] = (f[kind] || []).filter((v) => FILTERS[kind](sm).some(([x]) => x === v));      // (what this language, this game has: the others' let go)
  const of = { alike_en: t("filter.english") + " ", alike: sm.language_name + " " };      // (a likeness chosen: said with its language on the button)
  const items = Object.keys(FILTERS).filter((kind) => FILTERS[kind](sm).length).flatMap((kind) => [{ head: t("filter." + (kind === "translation" && sm.original ? "fixes" : kind), { lang: sm.language_name }) },
    ...FILTERS[kind](sm).map(([value, label]) => ({ value: kind + ":" + value, label, said: (of[kind] || "") + label, sub: count(kind, value) == null ? "…" : count(kind, value).toLocaleString(LANG) }))]);
  const on_ = Object.keys(FILTERS).flatMap((kind) => (f[kind] || []).map((v) => kind + ":" + v)), chosen = items.filter((x) => on_.includes(x.value)).map((x) => x.said);
  const btn = $("f-filters");
  btn.classList.toggle("on", chosen.length > 0);
  btn.innerHTML = `<span class="fk">${esc(t("filter.title"))}</span><span class="fv">${esc(chosen.length ? chosen.join(", ") : t("filter.all"))}</span><span class="caret">▾</span>`;
  btn.title = chosen.join(", ");
  btn.onclick = () => (S.filterMenu = dropdown(btn, items, on_, (vs) => {
    for (const kind of Object.keys(FILTERS)) f[kind] = vs.filter((v) => v.startsWith(kind + ":")).map((v) => v.slice(kind.length + 1));
    refilter();
  }, true));
  if (S.filterMenu && S.filterMenu.isConnected) items.forEach((x) => { const el = !x.head && S.filterMenu.querySelector(`[data-v="${CSS.escape(x.value)}"] .muted`); if (el) el.textContent = x.sub; });
}

// The texts the filters keep, a page at a time: the next page comes when the viewer gets near its end.
async function loadRows(more, upTo, want) {    // upTo: as many rows as that (find); want: that text (else the one the tab was left on)
  if (!more && !S.holding && document.querySelector(".wmain")) {      // (the texts before shown until these are all there, app.js hold)
    S.holding = true;
    try { return await hold(document.querySelector(".wmain"), () => loadRows(more, upTo, want)); } finally { S.holding = false; }
  }
  if (more && (S.loading || S.rows.length >= S.count)) return;
  const seq = more ? S.seq : (S.seq = (S.seq || 0) + 1);       // a page asked for older filters is dropped
  const memo = S.tabs[tabKey()], keep = want || (memo && memo.selected) || S.selected;
  S.files[`${S.game}|${S.language}`] = S.filters.file;
  S.loading = true;
  if (!more) deckLoading();
  const r = await api("rows", { game: S.game, language: S.language, ...S.filters, offset: more ? S.rows.length : 0, limit: Math.max(PAGE, (upTo || 0) - (more ? S.rows.length : 0)) });
  if (!more) await fontsReady();                  // (the texts in their game's fonts from the start: never drawn twice)
  if (seq !== S.seq) return;
  S.loading = false;
  if (!$("strip")) return;
  gameLook();
  S.count = r.count;
  S.rows = more ? S.rows.concat(r.rows) : r.rows;
  S.groups = textGroups(S.rows);
  if (more) { renderDeck(); return; }
  S.entering = true;                                  // (the cards come in)
  if (S.findText) runFind(false);                     // (other filters: the places change)
  if (S.rows.length) select(S.rows.some((x) => x.key === keep) ? keep : S.rows[0].key);
  else deckMessage(`<p class="muted">${esc(t("deck.none"))}</p>`);
}

// Where a text shows: what (a file's kind, a shop...), then one line per detail (who speaks, each character and place).
// (in texts of the hub, told by their keys: {@win.Equip}, {@dw.at.row|row=2|column=5}, translation/workshop.py hub_words)
const ctxTitle = (x, r) => { const s = ctxWord(x || "", r); return s.charAt(0).toUpperCase() + s.slice(1); };
const ctxWord = (x, r) => (x.includes("{@") ? x.replace(/\{@([\w.]+)((?:\|\w+=[^|}]*)*)\}/g, (m, k, v) => t(k, Object.fromEntries(v.split("|").slice(1).map((p) => p.split("="))))) : nameText(x, r.names));
// Each text in the window of its game, in its font (style.css .win; the fonts: gameFonts).
const isNes = (game) => /^(nes|famicom)\//.test(game ?? S.game ?? ""), isKana = () => S.game === TWIN_JP;      // (Dragon Warrior and Dragon Quest; the Famicom's)
const gameFont = (k) => (k === "nes" ? "gf-nes" : `gf-${k}-${S.game.replace("/", "-")}`);
function gameFonts() {
  const own = foreign() ? [S.language] : [], kinds = S.game.startsWith("mobile/") ? ["message", "menu", ...own] : isKana() ? ["famicom"] : isNes() ? ["nes"] : [], id = "gamefonts-" + S.game + own;
  if (isKana()) glGameFont();                                // (Dragon Warrior's English beside it)
  if (kinds.length && !$(id)) document.head.appendChild(Object.assign(document.createElement("style"), { id,
    textContent: kinds.map((k) => `@font-face { font-family: "${gameFont(k)}"; src: url("/gamefont/${S.game}/${k}.ttf") format("truetype"); font-display: block; }`).join("\n") }));
  return kinds;
}
function gameLook() {                       // the windows from now on those of the game asked (its texts are there: until then, the game before keeps its own)
  const st = document.documentElement.style;
  for (const k of gameFonts()) st.setProperty("--gf-" + (k === S.language ? "own" : k), `"${gameFont(k)}"`);
  st.setProperty("--gwin", `url("/gallery/${S.game}/window.png")`);
}
function fontsReady() {                     // the game's fonts loaded (a missing one answers at once; at most 30 s)
  const kinds = gameFonts();
  if (!document.fonts || !kinds.length) return Promise.resolve();
  return Promise.race([Promise.all(kinds.map((k) => document.fonts.load(`20px "${gameFont(k)}"`))).catch(() => null), new Promise((ok) => setTimeout(ok, 30000))]);
}
// What the game shows of a text, in the window of the place where it shows (style.css .win; its size: the row's zone, in
// the game's units): no code nor mark (a name as its word, the first of variants, a label's line breaks), each bubble
// a window, the speaker on top.
const DW_SHOWN = { wait: "▼", pause: "", blank: "\u00a0", indent: "", empty: "", copy: "", end_sub: "", nop: "" };
const KEY_WORDS = [], KEY_CHAR = new Map(), KEY_RE = /[\u{F0000}-\u{FFFFD}]/gu;   // a key the game fills (a name, an item, a number): one character of its own while the text is compared,
const keyMark = (w) => {                                                       // shown as its word on a lighter ground (style.css .dkey)
  if (!KEY_CHAR.has(w)) { KEY_CHAR.set(w, String.fromCodePoint(0xF0000 + KEY_WORDS.length)); KEY_WORDS.push(w); }
  return KEY_CHAR.get(w);
};
const keysHtml = (h) => h.replace(KEY_RE, (c) => `<span class="dkey">${esc(KEY_WORDS[c.codePointAt(0) - 0xF0000])}</span>`);
// A space before a French sign, or after «: never the end of a line (Dragon Warrior: ports/dw translation.py GLUED; the ports' own texts).
const glued = (s, space = "\u00a0") => s.replace(/ (?=[!?:;»])|(?<=«) /g, space);
// The DS cuts its lines for its own screen: put together again where a sentence goes on, as the phone (and the patch) cut them.
const dsFlow = (s) => s.replace(/[ \t]*\n(?:[ \t]*\n)+/g, "\n").replace(/([^\n.!?:;…"”’»)\]*♪♫㈡-])[ \t]*\n(?=[^\s㈡])/g, "$1 ");
function gameText(raw, r, lang, ds) {        // lang: the language of its window ("en", or the translation's): the values chosen for its keys; ds: a text of the DS
  let s = (raw || "").replace(/\r/g, ""), who = "";
  if (S.summary.method !== "official-alignment") {
    const val = (w) => { const k = DW_KINDS[w]; return k ? valueOf({ id: k, kind: k }, lang, 0, w.startsWith("a_")) : null; };
    const many = stateOf({ id: "number", kind: "number" }, "number") === 1 ? "" : "s", point = { s: many, points: " Point" + many, amount_points: `${keyMark(val("amount") ?? codeWord("amount", lang))} Point${many}` };
    s = s.replace(/\{([a-z_]+)\}/g, (m, w) => point[w] != null ? point[w] : DW_SHOWN[w] != null ? DW_SHOWN[w] : val(w) != null ? keyMark(val(w)) : /^[0-9a-f]{2}$/.test(w) ? "" : keyMark(codeWord(w, lang)));
    return { who: "", pages: [glued(s)] };
  }
  if (r.file === "port") s = glued(s, " \u2060");       // (its own space, narrower than the font's no-break one)
  s = s.replace(/^@a(.*?)@b/, (m, n) => { who = foreign(lang) ? "" : n; return ""; }).replace(/\r?\n@c\d+@$/, "").replace(/^[\ufffd\xfe]+/, "");
  if (/^(?:@0[A-Z])?@[0-9]/.test(s)) {                      // a label, the fields of a name: what a list shows
    const f = {};
    for (const m of s.matchAll(/@(\d)([^@]*)/g)) f[m[1]] = m[2];
    s = f["4"] ?? f["1"] ?? Object.values(f).find((v) => v.trim()) ?? "";
  }
  if (r.file.startsWith("b1")) s = (!ds && (r.zone || {}).whole ? s.replace(/[;\n]/g, "") : s.replace(/[ \t]*\n?[ \t]*;/g, "\n")).replace(/\$/g, "\u00ad");      // (a menu's line break, left out where the game writes the name on one line; $: where a word may be cut, seen only there)
  const word = (c, big) => {
    const v = varOf(r, c), x = v ? valueOf(v, lang, codeOf(c).form) : null, w = x != null ? x : nameWord(c, false, r.names, lang);
    return keyMark(big && w ? w[0].toUpperCase() + w.slice(1) : w);
  };
  s = s.replace(/^(?:\s*(?:%3|%0(?!%a)))+/, "").replace(/%4\s*$/, "").replace(/%4(\s*㈡\s*)%3/g, "$1")
    .replace(/[\s\S]*/, (x) => pickVariants(x, r, lang))                // (the side of each variant that its value shows)
    .replace(/(%0)?(%a\d+)/g, (m, big, c) => word(c, big)).replace(/%0/g, "").replace(/㈢/g, "").replace(TAGS, "");
  if (ds && r.file.startsWith("b0")) s = dsFlow(s);
  if (foreign(lang)) s = s.replace(/\t/g, "\u2003");            // (a tab of the game: 15 units, translation/gamefont.py)
  return { who: nameText(who, r.names, lang).replace(/%0/g, ""), pages: s.split(/[ \t]*\n?㈡\n?[ \t]*/) };
}
const winClass = () => S.summary.method === "official-alignment" ? "w-dq" : isNes() ? "w-nes" : "";
// A text of the DS, or one whose place in the game is not known, never goes past its window: it is as wide as it needs. The translation does, where it is wider than its room (.over).
function winHtml(r, raw, base, mine, lang, ds) {      // base: the text it is compared with (marks); mine: the translation; lang: "en" or the translation's; ds: a text of the DS
  const cls = winClass();
  if (!raw) return "";
  if (!cls) return base != null ? diff(plain(base, r.names), plain(raw, r.names)) : fmt(raw, false, r.names, lang);
  const z = r.zone || {}, g = gameText(raw, r, lang, ds), free = ds || z.kind === "label" || z.kind === "port";
  const menu = cls === "w-dq" && inMenu(r) ? " w-menu" : "";
  const kana = isKana() && lang !== "en";                    // (Dragon Quest breaks no line by itself)
  const fixed = !ds && (["label", "button", "cell", "desc"].includes(z.kind) || (cls === "w-nes" && (kana || !["dialog", "port"].includes(z.kind))));
  const look = !menu ? "" : z.kind === "button" ? " w-plate w-in" : " w-in";   // (the menus: a button on its plate, else a window)
  const side = menu ? z.align : null;      // (where its text starts in the room: from the left, in the middle, up to the right)
  const m = r.measure || {};
  const over = mine && (m.over || r.checks.some((c) => c.code === "too_long"));
  const wide = z.width ? `calc(${menu || cls !== "w-dq" ? z.width : z.width - .5} * var(--u) + ${side === 1 ? 0 : menu && !["port", "label"].includes(z.kind) ? 1 : 2} * var(--pad))` : "";
  const size = (z.kind === "narration" ? "text-align:center;" : "") + (z.kind === "label" ? `width:max-content;padding-right:var(--pad);${wide && `min-width:${wide};`}` : !wide ? "" : z.kind === "port" ? `width:fit-content;max-width:${wide};` : `width:${wide};${free ? "min-width:min-content;" : ""}`)
    + (z.lines ? `${ds || z.kind === "desc" ? "min-" : ""}height:calc(${z.lines} * var(--lh) + 2 * var(--pad));` : "") + (side != null ? `align-items:${["flex-start", "center", "flex-end"][side]};padding-${["right", "inline", "left"][side]}:0;` : "");
  if (!g.pages.some((p) => p.trim())) return "";                     // (an empty text: no window)
  const box = (html, plate) => `<div class="win ${cls}${foreign(lang) ? " w-own" : ""}${kana ? " w-kana" : ""}${menu}${look}${plate && g.who ? " w-named" : ""}${fixed ? (soft ? " fixed soft" : " fixed") : ""}${z.lines && !ds ? " full" : ""}${z.kind === "port" ? " w-port" : ""}${over ? " over" : ""}" style="${size}">${plate && g.who ? `<div class="plate">${esc(g.who)}</div>` : ""}${menu ? `<span>${html}</span>` : html}</div>`;      // (a menu's window lines up what it holds: its text is one thing)
  const soft = g.pages.some((p) => p.includes("\u00ad"));
  const pages = base == null ? g.pages.map((p) => keysHtml(esc(p).replace(/\n/g, "<br>")))
    : (r.file === "port" ? String : glued)(keysHtml(diff(gameText(base, r, lang, base === r.official || base === r.official_en).pages.join("\f"), g.pages.join("\f")))).split("\f");
  return `<div class="pages">${pages.map((p, i) => box(p, i === 0)).join("")}</div>`;
}

// --- the viewer: the texts side by side, a card each (deckStrip below) ---
// The keys a text's previews can fill with a value the translator picks: Dragon
// Warrior's codes (the hero's name, a number, an item, an enemy, a spell); DQ IV-VI's names (the hero's name, a number,
// a name from the game's lists: characters, monsters, items, spells, places, the likeliest first).
const DW_KINDS = { hero: "hero", item: "item", a_item: "item", enemy: "enemy", a_enemy: "enemy", spell: "spell", amount: "number", amount_points: "number", points: "number" };
const NAME_KINDS = ["character", "monster", "item", "spell", "place"];
function nameGuess(code, src) {             // what a name of DQ IV-VI likely is, from its English around it
  const i = (src || "").indexOf(code), before = i < 0 ? "" : src.slice(Math.max(0, i - 40), i).replace(/%0$/, ""), after = i < 0 ? "" : src.slice(i + code.length, i + code.length + 30);
  if (/(casts?|cast the spell|tries to cast|learns a new ability:)\s*$/i.test(before)) return "spell";
  if (/^\s*(appears?|draws? near|shows? up|flees|comes? out on top)/i.test(after) || /130$/.test(code)) return "monster";
  if (/(receives?|obtains?|uses?|takes?|sells?|buys?|price of|equipped with|throws|draws|finds?|holding|exchanges)\s*(the |a |an )?$/i.test(before) || /^\s*(can be equipped|is cursed|emits)/i.test(after)) return "item";
  return "character";
}
// A name code of DQ IV-VI: %a + its form (2 digits: 0 the name, 1 its plural, 2 with the definite article, 3 the plural
// with it, 4 with the indefinite article, 5 the plural with it) + its place (the game's slot; the variants name it too).
const codeOf = (c) => { const d = c.slice(2); return { form: +d.slice(0, 2), slot: d.slice(2) }; };
const VALUE_WORDS = ["hero", "leader", "group", "name", "number"];      // (in the order of the editor's keyboard)
// The texts of a card (the DS's English aside), the translation as it is typed.
const textsOf = (r) => [r.source, (S.detail && S.detail.key === r.key ? S.detail.live : null) ?? r.text, r.official].join("\n");
function rowVars(r) {                       // [{id, kind, word, label, guess, slots, goes, shown}]: a value of its texts, with its places (who leads has two), the letters of the variants that can go by it, whether a text says it
  if (S.summary.method === "official-alignment") {
    const by = new Map(), texts = textsOf(r);
    Object.entries(r.names || {}).forEach(([code, token]) => {
      const { slot } = codeOf(code), [w, n] = token.slice(1, -1).split(" "), word = /name/.test(w) ? "name" : w;      // (its plain name, whatever the form)
      const party = VALUE_WORDS.indexOf(word) < 3, id = party ? word : "slot:" + slot, kind = { hero: "hero", number: "number", group: "number" }[word] || "name";
      if (!party && !texts.includes(slot)) return;
      if (!by.has(id)) by.set(id, { id, kind, word, label: `{${codeWord(word + (n && !party ? " " + n : ""), "fr")}}`, guess: word === "leader" ? "character" : kind === "name" ? nameGuess(code, r.source) : null, slots: [], goes: "", shown: false });
      const v = by.get(id);
      if (v.slots.includes(slot)) return;
      v.slots.push(slot); v.goes += r.goes_by[slot] || ""; v.shown = v.shown || new RegExp("%a\\d\\d" + slot).test(texts);
    });
    return [...by.values()].sort((a, b) => VALUE_WORDS.indexOf(a.word) - VALUE_WORDS.indexOf(b.word));
  }
  if (!isNes()) return [];
  const seen = new Set(), out = [];
  for (const [, w] of textsOf(r).matchAll(/\{([a-z_]+)\}/g)) {
    const kind = DW_KINDS[w];
    if (kind && !seen.has(kind)) { seen.add(kind); out.push({ id: kind, kind, word: kind, label: `{${codeWord(kind === "number" ? "amount" : kind, "fr")}}`, guess: kind, slots: kind === "number" ? [""] : [], goes: kind === "number" && !isKana() ? "H" : "", shown: true }); }
  }
  return out;
}
const entryOf = (x) => { const [kind, i] = String(x || "").split(":"); return (((S.values || {})[kind]) || [])[+i] || null; };
const joinArt = (a, n) => (!a ? n : /[\s'’]$/.test(a) ? a + n : a + " " + n);
function nameAt(e, lang, form) {            // a name in the language of its window, at the form its code asks for
  if (typeof e.en === "string") return lang === "en" ? e.en : e.fr;               // (Dragon Warrior)
  const f = (lang === "en" ? e.en : e.fr) || {}, name = f["4"] || f["1"] || "", plural = f["7"] || name;
  return [name, plural, joinArt(f["2"], name), joinArt(f["5"], plural), joinArt(f["3"], name), joinArt(f["6"], plural)][form] ?? name;
}
const nameOf = (e, lang) => nameAt(e, lang, 0);
function valueOf(v, lang, form, article) {  // the value chosen for a key in its window's language; null: none chosen
  const x = (S.vals || {})[v.id];
  if (x == null || x === "") return null;
  if (v.kind === "hero" || v.kind === "number") return String(x);
  const e = entryOf(x);
  if (!e) return null;
  const n = nameAt(e, lang, form || 0);
  return article && e.art ? joinArt(e.art[lang === "en" ? 0 : 1], n) : n;      // (Dragon Warrior's {a_enemy})
}
const varOf = (r, code) => { const { slot } = codeOf(code); return rowVars(r).find((v) => v.slots.includes(slot)); };
// What a variant %L<place>%X…%Y…%Z goes by, by its letter (the engine's: translation/workshop.py CONDITIONS): the gender and the number, one of several, then what is true or not. O: who leads; S and
// the letters without a word: their code.
const FACETS = { gender: "ABCQ", number: "HIMD", vowel: "GF", ends_s: "KJ", bare: "E", self: "N", feminine: "R", sisters: "L" };
const facetOf = (c) => Object.keys(FACETS).find((k) => FACETS[k].includes(c[0])) || (c[0] === "O" ? "leads" : c);
// The value a variant goes by: that of its place; the party for who is in it (and for whether who leads is alone), who leads it for its name.
const goesBy = (v, c) => (c[0] === "O" ? v.word === "leader" : "RL".includes(c[0]) || /^D0?1[12]0$/.test(c) ? v.word === "group" : v.slots.includes(c.slice(1)));
// What a value is: as its buttons say, else as the name or the number chosen for it is, else a man, one, a name with its article that begins with no vowel; the hero leads.
function stateOf(v, what, lang = "fr") {
  const vals = S.vals || {}, own = vals[v.id + "/" + what], x = vals[v.id];
  if (own != null) return own;
  const e = v.kind === "name" ? entryOf(x) : null, f = e && ((lang === "en" ? e.en : e.fr) || {}), said = e ? nameOf(e, lang) : v.kind === "hero" ? x || "" : "";
  switch (what) {
    case "gender": return (f && f["0"]) || "M";
    case "number": return v.kind !== "number" ? (f && f["8"] === "Y" ? 2 : 1) : x == null || x === "" ? (isNes() ? 2 : 1) : +x;
    case "vowel": return f ? f["9"] === "Y" : /^[aeiou]/i.test(said);
    case "ends_s": return /s$/i.test(said);
    case "bare": return !!f && !f["2"];
    case "leads": return "960";
    default: return !FACETS[what];
  }
}
function variantFirst(c, r, lang) {         // whether the game shows its first side
  const now = stateOf(rowVars(r).find((v) => goesBy(v, c)) || {}, facetOf(c), lang), gender = { A: "M", Q: "M", B: "F", C: "N" }[c[0]];
  if (gender) return now === gender;
  if (FACETS.number.includes(c[0])) return c[0] === "M" ? now !== 1 : c[0] === "I" ? now <= 1 : now === 1;
  return c[0] === "O" ? now === c.slice(-3) : now;
}
const VARIANT = /%([A-Z]\d*)%X((?:(?!%[A-Z]\d*%X)[\s\S])*?)(?:%Y((?:(?!%[A-Z]\d*%X)[\s\S])*?))?%Z/g;
function pickVariants(s, r, lang) { let was; do { was = s; s = s.replace(VARIANT, (m, c, x, y) => (variantFirst(c, r, lang) ? x : y || "")); } while (s !== was); return s; }
// The values of the card in the middle, a line each: what its texts say of it to choose (a name, a number), then a button for each side of a variant the game can show there, greyed when none of the
// card's texts has one.
function valsHtml(r) {
  const vs = rowVars(r), texts = (r.official_en || "") + textsOf(r);
  if (!vs.length) return "";
  const asked = isNes() ? (/\{(s|points|amount_points)\}/.test(texts) ? ["H"] : []) : [...new Set([...texts.matchAll(/%([A-Z]\d+)%X/g)].map((m) => m[1]))];
  return `<span class="lbl">${esc(t("vals"))}</span>` + vs.map((v, i) => {
    const cur = (S.vals || {})[v.id] ?? "", e = v.kind === "hero" || v.kind === "number" ? null : entryOf(cur);
    const ctl = !v.shown ? "" : v.kind === "hero" ? `<input type="text" data-val="${i}" maxlength="12" value="${esc(cur)}" placeholder="${esc(codeWord("hero", "fr"))}" aria-label="${esc(v.label)}">`
      : v.kind === "number" ? `<input type="number" data-val="${i}" min="0" value="${esc(cur)}" placeholder="0" aria-label="${esc(v.label)}">`
      : `<button type="button" class="vbtn" data-pick="${i}">${e ? `<span>${esc(nameOf(e, "en"))}</span><span class="arrow">→</span><span class="fr">${esc(nameOf(e, "fr"))}</span>` : `<span class="muted">${esc(t("val.none"))}</span>`}<span class="caret">▾</span></button>`;
    return `<div class="val" role="group" aria-label="${esc(v.label)}"><span class="k">${esc(v.label)}</span><div class="vset">${ctl}${sidesHtml(v, i, asked.filter((c) => goesBy(v, c)))}</div></div>`;
  }).join("");
}
function sidesHtml(v, i, asked) {           // asked: what the variants of the card's texts go by for this value
  const takes = v.goes + asked.map((c) => c[0]).join(""), has = (letters) => asked.some((c) => letters.includes(c[0])), now = (what) => stateOf(v, what);
  const side = (what, to, text, on, can, tip, one) => `<button type="button" ${one ? 'role="radio" aria-checked' : "aria-pressed"}="${can && on}" data-side="${i}/${what}/${to}"${can ? "" : " disabled"} title="${esc(!can ? t("val.off") : tip ? t("cond." + tip) : "")}"><span>${esc(text)}</span></button>`;
  const of = (label, sides) => `<div class="seg" role="radiogroup" aria-label="${esc(label)}">${sides.join("")}</div>`, single = (...a) => `<div class="seg">${side(...a)}</div>`;
  let h = "";
  if (/[ABCQ]/.test(takes)) h += of(t("val.gender"), [["M", "masculine", "ABCQ"], ["F", "feminine", "ABQ"], ...(takes.includes("C") ? [["N", "neuter", "C"]] : [])].map(([to, w, by]) => side("gender", to, t("chip." + w), now("gender") === to, has(by), w, true)));
  if (/[HIMD]/.test(takes)) h += of(t("chip.number"), [[1, t("val.one"), v.kind === "number" && "one"], [2, t("chip.plural"), v.kind === "name" && "plural"]].map(([to, text, tip]) => side("number", to, text, (now("number") === 1) === (to === 1), has("HIMD"), tip, true)));
  for (const w of Object.keys(FACETS).slice(2)) if ([...FACETS[w]].some((L) => takes.includes(L))) h += single(w, "", t("chip." + w), now(w), has(FACETS[w]), w === "feminine" ? "women" : w);
  if (takes.includes("O")) for (const n of [...new Set(["960", ...asked.filter((c) => c[0] === "O").map((c) => c.slice(-3))])])      // (the hero, then those the texts name)
    h += single("leads", n, n === "960" ? t("chip.hero") : (n < 970 && S.summary.words.own["O" + n[2]]) || "O0" + n, now("leads") === n, asked.some((c) => c.endsWith(n)), n < 970 && "leads");
  return h + asked.filter((c) => facetOf(c) === c).map((c) => single(c, "", c, now(c), true)).join("");
}
function pressSide(r, i, what, to) {        // a button pressed: every window shows that side
  const v = rowVars(r)[i], now = stateOf(v, what);
  if (what === "number" && v.kind === "number") { if ((now === 1) !== (to === "1")) S.vals[v.id] = to; }
  else S.vals[v.id + "/" + what] = what === "gender" ? to : what === "number" ? +to : what === "leads" ? (now === to ? "" : to) : !now;
  refreshCells();
}
function underAnchor(menu, anchor) {        // (a list under what opens it, over it when there is more room there)
  const a = anchor.getBoundingClientRect(), below = window.innerHeight - a.bottom, under = below > 320 || below > a.top;
  menu.style.maxHeight = `min(60vh, ${Math.floor((under ? below : a.top) - 12)}px)`;
  menu.style.top = (under ? a.bottom + 4 : a.top - menu.offsetHeight - 4) + "px";
  menu.style.left = Math.max(8, Math.min(a.left, window.innerWidth - menu.offsetWidth - 8)) + "px";
}
// The list of a key's values: the likeliest kind first, a search on top, the English on the left, this language on the right.
function pickValue(anchor, v, done) {
  const kinds = v.kind === "name" ? [v.guess, ...NAME_KINDS.filter((k) => k !== v.guess)] : [v.kind];
  const cur = String((S.vals || {})[v.id] ?? "");
  const box = document.createElement("div");
  box.className = "modal dropdown";
  const rows = (q) => kinds.map((k) => {
    const items = ((S.values || {})[k] || []).map((e, j) => [e, j]).filter(([e]) => !q || fold(nameOf(e, "en") + " " + nameOf(e, "fr")).includes(q));
    return items.length ? `<div class="vgroup">${esc(t("val." + k))}</div>` + items.map(([e, j]) => `<button type="button" role="option" class="mitem vrow" data-v="${k}:${j}" aria-selected="${cur === k + ":" + j}"><span>${esc(nameOf(e, "en"))}</span><span class="fr">${esc(nameOf(e, "fr"))}</span></button>`).join("") : "";
  }).join("");
  box.innerHTML = `<div class="menu panel vmenu" role="listbox"><input type="search" class="vsearch" placeholder="${esc(t("search"))}" aria-label="${esc(t("search"))}">
    <button type="button" role="option" class="mitem vrow" data-v="" aria-selected="${!cur}"><span class="muted">${esc(t("val.none"))}</span></button><div class="vlist">${rows("")}</div></div><button type="button" data-act="close" hidden></button>`;
  $("app").appendChild(box);
  underAnchor(box.querySelector(".menu"), anchor);
  const close = () => { box.remove(); anchor.focus(); };
  const bind = () => box.querySelectorAll("[data-v]").forEach((b) => (b.onclick = () => { close(); done(b.dataset.v); }));
  box.querySelector("[data-act]").onclick = close;
  box.onclick = (ev) => { if (ev.target === box) close(); };
  const find = box.querySelector(".vsearch");
  find.oninput = () => { box.querySelector(".vlist").innerHTML = rows(fold(find.value.trim())); bind(); };
  bind();
  find.focus();
  const on = box.querySelector(".vlist [aria-selected=true]"); if (on) on.scrollIntoView({ block: "center" });
}
async function loadValues() {
  const g = S.game, l = S.language;
  S.vals = {}; try { localStorage.removeItem("hub.vals." + g); } catch (e) { /* (the values of before 2026-11-27) */ }
  const v = await api("values", { game: g, language: l }).catch(() => ({}));
  if (S.game !== g || S.language !== l) return;
  S.values = v;
  renderDeck("content");
}

// The windows of a text in its card: DQ IV-VI its four versions, a language's two side by side (DS, mobile), the English
// above; Dragon Warrior the English above the translation; the windows whose text changes from the one beside it
// outlined (the mobile's English against the DS's, the translation against the official text).
// A text of the DS that the mobile no longer has (gone): its two versions, nothing to translate.
// What is typed and not saved yet: the translation's window marks it against the text saved (the
// words added on a yellow ground, those removed struck), "Not saved" beside its title, until it is saved.
const gone = (r) => r.english === "removed" && !r.translation;
// A language the game was published in (S.summary.original): its text beside its correction, under them what they are read against (the DS's English for the mobile's, the mobile's English for
// the other languages). foreign: one of DQ IV-VI's that the game writes in another font than the English's, who speaks said in the text itself (its speaker field: a note of the makers, never shown).
const isOriginal = () => !!(S.summary && S.summary.original), foreign = (lang = "fr") => isOriginal() && lang !== "en" && S.language !== "en-us" && S.game.startsWith("mobile/");
const yourText = () => t(isOriginal() ? "your.fix" : "your.text");
function cardCells(r, live) {
  const aligned = S.summary.method === "official-alignment", L = S.summary.language_name;
  const mine = live ?? r.given ?? r.text, typed = live != null && live !== (r.given ?? r.text ?? "");
  const cell = (cap, html, cls, alike) => `<div class="cell${cls || ""}"><div class="cap">${esc(cap)}${alike != null && alike < 100 ? `<span class="alike" title="${esc(t("col.alike", { n: alike }))}">${alike} %</span>` : ""}${/unsaved/.test(cls || "") ? `<span class="unsaved-tag">${esc(t("unsaved"))}</span>` : ""}</div>${html}</div>`;
  const yours = (base, ring) => typed ? cell(yourText(), winHtml(r, mine, r.text || "", true, "fr"), " mine unsaved", (S.detail.measure || {}).alike)
    : cell(yourText(), winHtml(r, mine, base, true, "fr"), " mine" + (ring ? " ring" : ""), r.alike);
  if (isOriginal()) {
    const ds = r.reference == null, ref = (aligned || r.reference) && winHtml(r, ds ? r.official_en : r.reference, null, false, "en", ds), ring = !same(r.source, mine);
    if (gone(r)) return `<div class="cells aligned alone" style="--u:${cellUnit(r)}px">${cell(t("col.en_official"), ref, " muted")}</div>`;
    const two = cell(t("col.original"), winHtml(r, r.source, null, false, "fr"), " muted") + yours(ring ? r.source : null, ring);
    return aligned ? `<div class="cells aligned" style="--u:${cellUnit(r)}px">${two}${ref ? cell(t(ds ? "col.en_official" : "col.en_source"), ref, " muted", ds ? r.alike_en : null) : ""}</div>` : `<div class="cells dw" style="--u:${8 * nesPixel()}px">${two}${ref ? cell(t("col.dw"), ref, " muted") : ""}</div>`;
  }
  if (aligned) {
    const changed = r.plain_en && !same(r.plain_en, r.plain_source);
    const marked = r.official && (live != null ? !same(r.official, mine) : (r.origin === "own" || r.taken) && !same(r.official, r.text));
    const ds = [winHtml(r, r.official_en, null, false, "en", true), winHtml(r, r.official, null, false, "fr", true)], none = !ds[0] && !ds[1];      // (a text the DS does not have: the phone's two alone)
    if (gone(r)) return `<div class="cells aligned alone" style="--u:${cellUnit(r)}px">${cell(t("col.en_official"), ds[0], " muted")}${cell(t("col.official", { lang: L }), ds[1], " muted")}</div>`;
    return `<div class="cells aligned${none ? " alone" : ""}" style="--u:${cellUnit(r)}px">` + (none ? "" : cell(t("col.en_official"), ds[0], " muted")) +
      cell(t(r.file === "port" ? "col.source" : "col.en_source"), winHtml(r, r.source, changed ? r.official_en : null, false, "en"), changed ? " ring" : "", r.alike_en) +
      (none ? "" : cell(t("col.official", { lang: L }), ds[1], " muted")) +
      yours(marked ? r.official : null, marked) + `</div>`;
  }
  const dw = isNes();                                        // (the English above the translation)
  return `<div class="cells${dw ? " dw" : " plain"}"${dw ? ` style="--u:${8 * nesPixel()}px"` : ""}>` + cell(t("col.source"), winHtml(r, r.source, null, false, "en")) + yours(null, false) + `</div>`;
}
// The strip: every text of the file side by side, a card each (only those near the view are drawn), the one in the
// middle the text in the editor, the others dimmed (a click on one brings it there); it slides to the next or previous
// one with the arrows, ← →, the gamepad, a swipe of a trackpad's two fingers or the wheel with Shift,
// the wheel alone too (away from the card in the middle, up the one before, down the one
// after; on it, its own text scrolls). The texts that go together share a bracket above their cards (textGroups).
const CARD_GAP = 24, GROUP_TOP = 30;
const isAligned = (game) => (S.summary && !game ? S.summary.method === "official-alignment" : (game ?? S.game ?? "").startsWith("mobile/"));
const cardUnit = () => { const w = ($("strip") || {}).clientWidth || 1216; return Math.min(.95, Math.max(.55, (w - 360) / 940)); };   // (DQ IV-VI: as big as the room lets, its neighbours in sight)
// A unit of the game in a card, in pixels: a menu's small places larger than the messages, as long as two of them stand side by side.
const inMenu = (r) => !r.file.startsWith("b0") || (r.zone || {}).kind === "desc";       // (DQ IV-VI: what the menus' font writes, the descriptions too)
const cellUnit = (r) => { const u = cardUnit(), w = (r.zone || {}).width; return !inMenu(r) || !w ? u : Math.max(u, Math.min(1.3, (cardWidth() - 130) / 2 / (w + 16))); };
const cardWidth = (game) => (isAligned(game) ? Math.round(940 * cardUnit() + 130) : isNes(game) ? Math.round(240 * nesPixel() + 90) : 620);     // (as wide as its windows: Dragon Warrior's longest, 30 letters)
const nesPixel = () => { const d = window.devicePixelRatio || 1; return Math.max(1, Math.round(2 * d)) / d; };          // (a pixel of the NES in the page's: a whole number of the screen's, near two)
const keyNum = (k) => { const m = String(k).match(/(\d+)$/); return m ? +m[1] : NaN; };
// The groups, from the texts' IDs: Dragon Warrior a name in parts (item.04.1 and .2, enemy.01.1, .2 and its article), a
// window's labels (window.status.NN), a place's texts that follow each other (dialog.01.06 to .10, the inn); DQ IV-VI a
// named speaker's texts that follow each other (a gap of one text at most), a narration right after one of them with
// them. A group as long as the whole list says nothing: none.
function textGroups(rows) {                 // [{from, to, label}]
  const aligned = isAligned(), out = [];
  const title = (r, ...rows) => (rows.map((row) => (r.where || []).find((g) => g.row === row)).find(Boolean) || {}).title || "";
  let cur = null;
  const close = () => { if (cur && cur.to > cur.from && !(cur.from === 0 && cur.to >= S.count - 1)) out.push(cur); cur = null; };
  rows.forEach((r, i) => {
    const p = rows[i - 1], gap = p && p.file === r.file ? keyNum(r.key) - keyNum(p.key) : NaN;
    if (aligned) {
      const who = title(r, "who");
      if (cur && ((who === cur.who && gap >= 1 && gap <= 2) || (who === "{@who.narration}" && gap === 1))) { cur.to = i; return; }
      close();
      if (who && !who.startsWith("{@")) cur = { from: i, to: i, who, label: ctxWord(who, r) };
      return;
    }
    const part = r.key.match(/^((?:item|item_b|enemy)\.\d+)\.(\d|article)$/), win = r.key.match(/^(window\.[a-z_0-9]+)\.\d+$/), id = part ? part[1] : win ? win[1] : null;
    if (id) {
      if (!cur || cur.id !== id) { close(); cur = { id, from: i, to: i, en: [], fr: [], label: win ? ctxTitle(title(r, "where"), r) : "" }; }
      cur.to = i;
      if (part && part[2] !== "article") { if (r.source) cur.en.push(r.source); if (r.translation !== "to do" && unEmpty(r.text).trim()) cur.fr.push(unEmpty(r.text).trim()); }
      const whole = (ps) => ps.reduce((a, x) => (a.endsWith("-") ? a.slice(0, -1) + x : a ? a + " " + x : x), "");   // (as the port: a first part ending with "-", one word)
      if (part) cur.label = whole(cur.en) + (cur.fr.length ? " → " + whole(cur.fr) : "");      // (the name whole: its parts in one)
      return;
    }
    const what = title(r, "when", "what", "where");
    if (cur && !cur.id && what && what === cur.title && gap === 1) { cur.to = i; return; }
    close();
    cur = { from: i, to: i, title: what, label: ctxTitle(what, r) };
  });
  close();
  return out;
}
function geometry() {
  const strip = $("strip"), w = cardWidth(), pitch = w + CARD_GAP, pad = Math.max(16, (strip.clientWidth - w) / 2);
  return { strip, w, pitch, pad, left: (i) => pad + i * pitch, at: (i) => pad + i * pitch + w / 2 - strip.clientWidth / 2 };
}
const cardsShown = () => [...(($("lane") || {}).children || [])].filter((c) => c.dataset && c.dataset.i != null);
// Every change of size or place glides: what is drawn again is measured before and after, then
// grows, shrinks or moves from the one to the other; what comes new fades in (none with "reduce motion").
const MORPH_CARD = ".ctop, .ctx, .cg, .vals, .cellsbox, .cell, .win";      // (not the part that scrolls: it would lose its place)
function morph(roots, update, sel) {
  roots = (Array.isArray(roots) ? roots : [roots]).filter((x) => x && x.isConnected);
  if (!roots.length || noMotion()) { update(); return; }
  const parts = (root) => {                 // root and the parts that count, keyed by their kind and place (".win" 3: the third window)
    const n = {}, out = new Map([["", root]]);
    if (sel) root.querySelectorAll(sel).forEach((el) => { const c = el.classList[0]; n[c] = (n[c] || 0) + 1; out.set(c + n[c], el); });
    return out;
  };
  const rect = (el) => { const b = el.getBoundingClientRect(); return { x: b.left, y: b.top, w: b.width, h: b.height }; };
  const before = roots.map((root) => new Map([...parts(root)].map(([k, el]) => [k, rect(el)])));
  update();
  const ease = { duration: 260, easing: "cubic-bezier(.2, .8, .2, 1)" };
  roots.forEach((root, j) => {
    if (!root.isConnected) return;
    root.getAnimations().forEach((a) => a.id === "morph" && a.cancel());
    parts(root).forEach((el, k) => {
      const a = before[j].get(k), b = rect(el);
      if (!a) { if (k) el.animate([{ opacity: 0 }, { opacity: 1 }], { ...ease, id: "morph" }); return; }
      const sized = (Math.abs(a.w - b.w) > 1 || Math.abs(a.h - b.h) > 1) && !el.scrollTop && !el.scrollLeft, moved = !k && (Math.abs(a.x - b.x) > 1 || Math.abs(a.y - b.y) > 1);
      if (!sized && !moved) return;
      const from = { boxSizing: "border-box", flexShrink: 0 }, to = { boxSizing: "border-box", flexShrink: 0 };      // (never squeezed by its column while it moves: its scrolled parent keeps its place)
      if (sized) { Object.assign(from, { width: a.w + "px", height: a.h + "px", overflow: "hidden" }); Object.assign(to, { width: b.w + "px", height: b.h + "px", overflow: "hidden" }); }
      if (moved) { from.transform = `translate(${a.x - b.x}px, ${a.y - b.y}px)`; to.transform = "none"; }
      el.animate([from, to], { ...ease, id: "morph" });
    });
  });
}

// A card: its top (ID, states, where the text shows, the values of its keys) stays while its windows scroll; the middle
// one's values to fill in. Where it shows (translation/workshop.py where): four rows, always there, blank where a text has nothing:
// who says it, drawn as in the game, or what it is; where (a dot: the translation goes past its place there); when; where
// else. A row's first CTX_MOST places, the others behind "+N" (S.ctxOpen: "<key>|<row>" of those unfolded).
const CTX_ROWS = [["who", "what"], ["where"], ["when"], ["also"]], CTX_MOST = 3;
function ctxHtml(r) {
  return `<dl class="ctx" aria-label="${esc(t("ctx.title"))}">${CTX_ROWS.map((names) => {
    const gs = (r.where || []).filter((g) => names.includes(g.row)), row = names[0], open = S.ctxOpen.has(r.key + "|" + row), more = gs.length - CTX_MOST;
    return `<div class="cg${gs.length ? "" : " none"}"><dt>${esc(t("ctx." + (gs[0] || { row }).row))}</dt><dd>${gs.slice(0, open ? gs.length : CTX_MOST).map((g) =>
      `<span class="ct">${g.pic == null ? "" : `<img src="/gallery/${S.game}/who.${g.pic}.png" alt="">`}<b>${esc(ctxTitle(g.title, r))}</b>${
        g.over ? `<span class="dot bad" role="img" title="${esc(t("ctx.over"))}" aria-label="${esc(t("ctx.over"))}"></span>` : ""}${g.lines.map((l) => ` <span>${esc(ctxWord(l, r))}</span>`).join("")}</span>`).join("")}${
      more > 0 ? `<button type="button" class="ctog" data-g="${row}" aria-expanded="${open}" title="${esc(t(open ? "ctx.less" : "ctx.more"))}">${open ? "−" : "+" + more}<span class="sr"> ${esc(t(open ? "ctx.less" : "ctx.more"))}</span></button>` : ""}</dd></div>`;
  }).join("")}</dl>`;
}
// A bookmark per tab: the ribbon of a card marks its text (again: no more mark; on every card, not
// only the one in the middle), the button beside the filters slides back to it (slideTo);
// kept by the hub in the player's data (Workshop.marks: tab -> key; the browser's own storage does not outlive the hub's
// window).
const RIBBON = `<svg width="14" height="14" viewBox="0 0 16 16" stroke="currentColor" stroke-width="1.6" stroke-linejoin="round" aria-hidden="true"><path d="M4 1.8h8v12.4l-4-3-4 3z"/></svg>`;
const marks = () => S.marks || {};
const marked = (key) => marks()[tabKey()] === key;
function toggleMark(key) {
  const m = { ...marks() };
  if (m[tabKey()] === key) delete m[tabKey()]; else m[tabKey()] = key;
  S.marks = m;
  api("set_mark", { tab: tabKey(), key: m[tabKey()] || null }).then((all) => (S.marks = all)).catch((e) => toast(t("job.error", { e: e.message || e }), true));
  cardsShown().forEach((c) => {
    const r = S.rows[+c.dataset.i], on = !!r && m[tabKey()] === r.key, b = c.querySelector("button.mark"), tip = t(on ? "mark.unset" : "mark.set");
    c.classList.toggle("marked", on);
    if (b) { b.setAttribute("aria-pressed", on); b.title = tip; b.setAttribute("aria-label", tip); }
  });
  markGo();
}
function markGo() {                         // the button beside the filters: there is a bookmark in this tab
  const b = $("mark-go");
  if (b) b.disabled = !marks()[tabKey()];
}
async function goMark() {                  // (the strip slides there; too far, the middle of the way is cut)
  const key = marks()[tabKey()], at = () => S.rows.findIndex((r) => r.key === key);
  if (!key || !$("strip")) return;
  if (at() < 0 && S.rows.length < S.count) await loadRows(true, S.count);
  const i = at();
  if (i < 0) { toast(t("mark.hidden"), true); return; }   // (the filters hide it)
  if (key === S.selected) { centerOn(i, true); return; }
  select(key, null);
  slideTo(i);
}
// The strip slides to card i at one speed (MARK_SPEED cards a second, eased at both ends): from near, all the way; when that
// would take longer than MARK_TIME, the middle of the way is cut (a jump), the more cards cut the further it goes.
// 2026-11-26).
const MARK_SPEED = 14, MARK_TIME = 450;
function slideTo(i) {
  const g = geometry(), strip = g.strip, end = Math.max(0, Math.min(g.at(i), strip.scrollWidth - strip.clientWidth));
  const start = strip.scrollLeft, far = Math.abs(end - start), dir = Math.sign(end - start);
  cancelAnimationFrame(S.slide || 0);
  if (noMotion() || far < 1) { strip.scrollLeft = end; renderDeck(); settled(); return; }
  const speed = MARK_SPEED * g.pitch / 1000, way = Math.min(far, speed * MARK_TIME), time = way / speed, begin = performance.now();
  const ease = (u) => (u < .5 ? 2 * u * u : 1 - 2 * (1 - u) * (1 - u));
  S.target = i;
  const step = (now) => {
    const u = Math.min(1, (now - begin) / time), done = ease(u) * way;
    strip.scrollLeft = done <= way / 2 ? start + dir * done : end - dir * (way - done);
    if (u < 1) S.slide = requestAnimationFrame(step);
    else { S.slide = 0; strip.scrollLeft = end; renderDeck(); settled(); }
  };
  S.slide = requestAnimationFrame(step);
}
function cardInner(r, sel) {
  const bad = level(r);
  const head = `<div class="chead"><span class="k">${esc(r.key)}${bad ? `<span class="dot ${bad}" title="${esc(r.checks.map(checkText).join(" · "))}"></span>` : ""}</span>
    <div class="tags"><button type="button" class="mark" aria-pressed="${marked(r.key)}" title="${esc(t(marked(r.key) ? "mark.unset" : "mark.set"))}" aria-label="${esc(t(marked(r.key) ? "mark.unset" : "mark.set"))}">${RIBBON}</button>${isAligned() && r.english ? `<span class="tag e-${r.english.replace(" ", "-")}">${esc(t("eng." + r.english))}</span>` : ""}${gone(r) ? "" : `<span class="tag${r.translation === "to do" ? " todo" : ""}">${esc(t("tr." + r.translation))}</span>`}</div></div>${ctxHtml(r)}`;
  const live = sel && S.detail && S.detail.key === r.key ? S.detail.live : null;
  const vals = sel ? valsHtml(r) : "";
  return `<div class="ctop">${head}${vals && `<div class="vals">${vals}</div>`}</div><div class="cbody"><div class="cellsbox"${sel ? ' id="cells"' : ""}>${cardCells(r, live)}</div></div>`;
}
function bindCard(el, r, sel) {             // a card's arrow (where it shows) and bookmark; the middle one's values (the windows of every card again)
  el.querySelectorAll(".ctog").forEach((b) => (b.onclick = (ev) => {
    ev.stopPropagation();
    const k = r.key + "|" + b.dataset.g;
    if (S.ctxOpen.has(k)) S.ctxOpen.delete(k); else S.ctxOpen.add(k);
    morph(el, () => { el.querySelector(".ctx").outerHTML = ctxHtml(r); bindCard(el, r, false); }, MORPH_CARD);
  }));
  const mk = el.querySelector("button.mark");
  if (mk) mk.onclick = (ev) => { ev.stopPropagation(); toggleMark(r.key); };
  if (!sel) return;
  const vals = el.querySelector(".vals");
  if (!vals) return;
  valsKeys(vals);
  const keep = (v, value) => {              // (another name: what its buttons said of the one before goes, but the hero's gender)
    S.vals[v.id] = value;
    Object.keys(S.vals).forEach((k) => k.startsWith(v.id + "/") && k !== "hero/gender" && delete S.vals[k]);
    refreshCells();
  };
  vals.oninput = (ev) => { if (ev.target.dataset.val) keep(rowVars(r)[ev.target.dataset.val], ev.target.value); };
  vals.onclick = (ev) => {
    const b = ev.target.closest("button"), v = b && b.dataset.pick && rowVars(r)[b.dataset.pick];
    if (v) pickValue(b, v, (value) => keep(v, value)); else if (b) pressSide(r, ...b.dataset.side.split("/"));
  };
}
function drawVals(el, r) {                  // the values of the card in the middle over themselves: their buttons as its texts and what was chosen are now
  const box = el.querySelector(".vals");
  if (!box) return;
  redraw(box, valsHtml(r));
  valsKeys(box);
}
const valsKeys = (box) => box.querySelectorAll("[role=radiogroup]").forEach((g) => arrowList(g, "button:not(:disabled)", (b) => b.click(), true));
// While the strip slides (no freeze), a card that becomes the middle one, or no more, only changes
// its look (the one that leaves the middle: its windows glide back to their top); once the card chosen stops in the
// middle (settled), they are drawn again (its values to fill in), and its text's editor comes.
function lookSel(el, sel) {
  el.classList.toggle("sel", sel);
  el.onclick = sel ? null : () => move(+el.dataset.i - S.rows.findIndex((x) => x.key === S.selected));
  if (sel) return;
  el.removeAttribute("id");
  const c = el.querySelector("#cells"), b = el.querySelector(".cbody");
  if (c) c.removeAttribute("id");
  if (b && b.scrollTop) b.scrollTo({ top: 0, behavior: noMotion() ? "auto" : "smooth" });
}
function settled() {                        // the card chosen in the middle: what waited for it
  if (!$("strip") || !inMiddle()) return;
  renderDeck();
  if (S.valsGone) { S.valsGone = false; refreshCells(); }
  const w = S.waiting || [];
  S.waiting = [];
  w.forEach((f) => f());
}
const stopped = () => (inMiddle() ? Promise.resolve() : new Promise((f) => (S.waiting = S.waiting || []).push(f)));
function drawCard(el, r, sel, glide) {      // glide: from what it showed (a card that becomes the middle one, or no more)
  const body = el.querySelector(".cbody"), top = body && el._sel === sel ? body.scrollTop : 0;      // (drawn again: where its windows were scrolled to; one that becomes the middle one, or no more: from their top)
  const draw = () => {
    el._sel = sel;
    el.className = "card panel" + (sel ? " sel" : "") + (marked(r.key) ? " marked" : "");
    if (sel) el.id = "detail"; else el.removeAttribute("id");
    el.innerHTML = cardInner(r, sel);
    el.onclick = sel ? null : () => move(+el.dataset.i - S.rows.findIndex((x) => x.key === S.selected));
    bindCard(el, r, sel);
    const b = el.querySelector(".cbody");
    if (b && top) b.scrollTop = top;
    if (b && sel) b.onscroll = () => { const m = S.tabs[tabKey()]; if (m && m.selected === r.key && !S.restoreTop) m.top = b.scrollTop; };
  };
  if (glide) morph(el, draw, MORPH_CARD); else draw();
}
function renderCells() {                   // the windows of the card in the middle again (its translation as it is typed)
  const d = S.detail, r = d && S.rows.find((x) => x.key === d.key), box = $("cells");
  if (!r || !box) return;
  morph($("detail"), () => { box.innerHTML = cardCells(r, d.live); drawVals($("detail"), r); }, MORPH_CARD);
  if (S.findText) markFind();
  scrollBack();
}
function refreshCells() {                   // a value chosen, a button pressed: the windows of the cards in sight again
  const cards = cardsShown();
  morph(cards, () => cards.forEach((c) => {
    const r = S.rows[+c.dataset.i], box = c.querySelector(".cellsbox");
    if (r && box) box.innerHTML = cardCells(r, c._sel && S.detail && S.detail.key === r.key ? S.detail.live : null);
    if (r && c._sel) drawVals(c, r);
  }), MORPH_CARD);
  if (S.findText) markFind();
}
function renderDeck(how) {                 // how: "content" (the cards drawn again: values, rows), "layout" (their sizes and places: the window's size)
  const strip = $("strip"), lane = $("lane");
  if (!strip || !S.summary || !S.rows.length) return;
  const g = geometry(), n = S.rows.length, si = S.rows.findIndex((r) => r.key === S.selected), still = inMiddle();
  const sx = how === "layout" && si >= 0 ? Math.max(0, g.at(si)) : strip.scrollLeft;     // (a new size: the card in the middle stays there)
  const a = Math.max(0, Math.floor((sx - g.pad) / g.pitch) - 2), z = Math.min(n - 1, Math.floor((sx + strip.clientWidth - g.pad) / g.pitch) + 2);
  const kept = [...lane.children].filter((el) => el.dataset.i != null && +el.dataset.i >= a && +el.dataset.i <= z && el._row && S.rows[+el.dataset.i] && el._row.key === S.rows[+el.dataset.i].key);   // (a text saved: the same card, drawn again)
  let fresh = false;
  const draw = () => {
    const lw = g.left(n - 1) + g.w + g.pad + "px", cu = cardUnit() + "px";        // (at every frame of a scroll: nothing written that stays the same)
    if (lane.style.width !== lw) lane.style.width = lw;
    if (lane.style.getPropertyValue("--cu") !== cu) lane.style.setProperty("--cu", cu);
    if (sx !== strip.scrollLeft) { S.target = si; strip.scrollLeft = sx; }
    const have = new Map();
    [...lane.children].forEach((el) => {
      if (el.id === "grps") return;
      if (kept.includes(el)) have.set(+el.dataset.i, el); else el.remove();
    });
    for (let i = a; i <= z; i++) {
      const r = S.rows[i], sel = r.key === S.selected;
      let el = have.get(i);
      if (!el) {
        el = document.createElement("article"); el.dataset.i = i; el._row = r; lane.appendChild(el);
        if (S.entering && !noMotion()) el.animate([{ opacity: 0, transform: "translateY(10px)" }, { opacity: 1, transform: "none" }], { duration: 260, easing: "cubic-bezier(.2, .8, .2, 1)" });
      }
      const css = `left:${g.left(i)}px; top:${GROUP_TOP}px; width:${g.w}px`;
      if (el._css !== css) { el.style.cssText = css; el._css = css; }
      const saved = el._row !== r;
      el._row = r;
      const look = el.classList.contains("sel");                                // (its look: as drawn, or changed while the strip slides)
      if (el._sel != null && !how && !saved && !still) { if (look !== sel) lookSel(el, sel); }      // (drawn again once the strip stops: settled)
      else if (el._sel !== sel || look !== sel || how === "content" || saved) { drawCard(el, r, sel, !how && el._sel != null); fresh = true; }
    }
    S.entering = false;
    groupsDraw(g, a, z);
  };
  if (how) morph([...kept, ...$("grps").children], draw, MORPH_CARD); else draw();
  if (fresh && S.findText) markFind();
  markGo();
  const i = S.rows.findIndex((r) => r.key === S.selected);
  $("deck-prev").disabled = i <= 0;
  $("deck-next").disabled = i < 0 || i >= S.count - 1;
  posShow();
}
function groupsDraw(g, a, z) {               // the brackets of the groups in sight (kept from one drawing to the next: they glide), each label in sight
  const box = $("grps"), x0 = g.strip.scrollLeft, have = new Map([...box.children].map((el) => [el.dataset.k, el])), seen = new Set();
  S.groups.filter((x) => x.to >= a && x.from <= z).forEach((x) => {
    const k = x.from + ":" + x.to, left = g.left(x.from) - 8, width = g.left(x.to) - g.left(x.from) + g.w + 16;
    let el = have.get(k);
    if (!el) { el = document.createElement("div"); el.className = "grp"; el.dataset.k = k; el.innerHTML = "<span></span>"; box.appendChild(el); }
    seen.add(k);
    const L = left + "px", W = width + "px", span = el.firstChild, at = Math.max(16, Math.min(x0 + 72 - left, width - 376)) + "px";
    if (el.style.left !== L) el.style.left = L;
    if (el.style.width !== W) el.style.width = W;
    if (el.title !== x.label) el.title = x.label;
    if (span.textContent !== x.label) span.textContent = x.label;
    if (span.style.left !== at) span.style.left = at;
  });
  have.forEach((el, k) => seen.has(k) || el.remove());
}
function centerOn(i, smooth) {             // the card i in the middle (sliding there when it is near)
  if (S.slide) { cancelAnimationFrame(S.slide); S.slide = 0; }
  const g = geometry(), x = Math.max(0, Math.min(g.at(i), g.strip.scrollWidth - g.strip.clientWidth));
  if (Math.abs(g.strip.scrollLeft - x) < 1) { S.target = null; return; }
  S.target = i;
  const slide = smooth && !noMotion() && Math.abs(g.strip.scrollLeft - x) <= 4 * g.pitch;
  g.strip.scrollTo({ left: x, behavior: slide ? "smooth" : "auto" });
}
// Sideways (a trackpad's two fingers, the wheel with Shift): the strip follows the fingers; as soon as they leave the
// trackpad (its glide begins: what follows slows down, ignored) or stop, it goes to a text further for each swipe (one
// after the other, even while it still slides), further if they dragged it further (no glide that
// lasts after the fingers). A finger on a touch screen: where the strip stops, the card nearest the middle.
function swipeTarget(push, swipes) {
  const g = geometry(), x = g.strip.scrollLeft, cur = S.rows.findIndex((r) => r.key === S.selected), dir = Math.sign(push);
  const steps = swipes.filter((d) => Math.sign(d.sum) === dir && Math.abs(d.sum) > 24).length;
  let i = Math.round((x + g.strip.clientWidth / 2 - g.pad - g.w / 2) / g.pitch);
  if (dir && cur >= 0 && steps && (i - (cur + dir * steps)) * dir < 0) i = cur + dir * steps;
  return Math.max(0, Math.min(S.rows.length - 1, i));
}
function swipeEnd() {                       // the fingers left (or the wheel stopped): to the card
  clearTimeout(S.swipeT); S.swipeT = null;
  const swipes = S.swipes || [], push = S.push;
  S.swipes = []; S.push = 0;
  if (!swipes.length || !S.rows.length || !$("strip")) return;
  const i = swipeTarget(push, swipes);
  if (S.rows[i].key !== S.selected) select(S.rows[i].key, true); else centerOn(i, true);
  if (i >= S.rows.length - 5) loadRows(true);
}
function swipe(ev) {
  // A gesture keeps its direction from its first moves (a pause starts another): upward, a card's own scroll, never taken
  // for a swipe because the fingers drift a little sideways (the scroll of the cards, smooth).
  const now = performance.now(), ax = S.axis && now - S.axis.at < 120 ? S.axis : (S.axis = { x: 0, y: 0, dir: null });
  ax.at = now;
  if (!ax.dir) { ax.x += Math.abs(ev.deltaX); ax.y += Math.abs(ev.deltaY); if (ax.x + ax.y > 6) ax.dir = ax.x > ax.y * 1.2 ? "x" : "y"; }
  if (ax.dir !== "x" || !S.rows.length) return;
  ev.preventDefault();
  if (S.slide) { cancelAnimationFrame(S.slide); S.slide = 0; }        // (the fingers take over the slide to the bookmark)
  const d = ev.deltaX * (ev.deltaMode === 1 ? 40 : ev.deltaMode === 2 ? 800 : 1), seg = S.seg;
  const fresh = !seg || now - seg.at > 80 || Math.sign(d) !== Math.sign(seg.last) || (seg.glide && Math.abs(d) > 1.15 * Math.abs(seg.last) + .5);   // (a glide only slows down: what grows is the fingers again)
  if (fresh) { S.seg = { sum: 0, at: now, last: 0, peak: 0, slowing: 0, n: 0, glide: false }; (S.swipes = S.swipes || []).push(S.seg); }
  const g = S.seg;
  g.slowing = Math.abs(d) < Math.abs(g.last) ? g.slowing + 1 : 0;
  g.peak = Math.max(g.peak, Math.abs(d)); g.last = d; g.at = now; g.n++;
  if (!g.glide && g.n > 3 && g.slowing >= 3 && Math.abs(d) < .6 * g.peak) { g.glide = true; swipeEnd(); return; }   // (the fingers left: their glide is not followed)
  if (g.glide) return;
  S.target = null;
  $("strip").scrollLeft += d; g.sum += d; S.push = (S.push || 0) + d;
  clearTimeout(S.swipeT); S.swipeT = setTimeout(swipeEnd, 90);
}
// The wheel and a trackpad: wherever the pointer is on the card in the middle, its windows scroll when they are longer than it,
// and never another card comes, not even at their end; a card that shows everything, and anywhere beside it: from card to card (up,
// the one before; down, the one after; a notch or a trackpad's stroke: one card). A card that scrolls stops the stroke that
// brings it: the next notch, or stroke, is its own. Sideways (a trackpad's two fingers, the wheel with Shift): swipe().
const cardWheel = wheelSteps((d) => move(d));
function inMiddle() {                       // the card chosen is in the middle, not sliding there
  const i = S.rows.findIndex((r) => r.key === S.selected);
  if (i < 0 || !$("strip")) return false;
  const g = geometry(), x = Math.max(0, Math.min(g.at(i), g.strip.scrollWidth - g.strip.clientWidth));
  return Math.abs(g.strip.scrollLeft - x) < 2;
}
function wheelCards(ev) {
  const vals = ev.target.closest(".card.sel .vals");
  if (ev.ctrlKey || ev.shiftKey || !S.rows.length || Math.abs(ev.deltaX) > Math.abs(ev.deltaY) || (vals && vals.scrollHeight > vals.clientHeight)) return;      // (its values, too many for a low window: the browser scrolls them)
  const now = performance.now(), gap = now - (S.wheelAt || 0), card = $("lane").querySelector(".card.sel"), body = card && card.querySelector(".cbody");
  S.wheelAt = now;
  // (its place once it is in the middle: the card that comes counts while it slides; the arrows' zones at the sides: never on it)
  const g = geometry(), at = g.strip.getBoundingClientRect(), x = ev.clientX - at.left - (at.width - g.w) / 2, y = ev.clientY - at.top - GROUP_TOP;
  const on = body && ev.currentTarget === g.strip && x >= 0 && x <= g.w && y >= 0 && y <= card.offsetHeight && body.scrollHeight > body.clientHeight;
  if (!on) { ev.stopImmediatePropagation(); S.wheelGo = true; return cardWheel(ev); }
  const d = ev.deltaY * (ev.deltaMode === 1 ? 40 : ev.deltaMode === 2 ? 800 : 1), notch = Math.abs(d) >= 50 && gap > 25;
  if (!inMiddle() || (S.wheelGo && !notch && gap < 120)) return ev.preventDefault();      // (what is left of the stroke that brought it)
  S.wheelGo = false;
  if (body.contains(ev.target)) return;                       // (the browser scrolls it)
  ev.preventDefault();
  wheelBy(body, d, notch);                                     // (its top, its edges: as on its windows)
}
function stripStopped() {
  if (!S.rows.length || !$("strip")) return;
  const g = geometry(), x = g.strip.scrollLeft, touched = S.touched;
  S.touched = false;
  if (!touched) { if (S.target != null && Math.abs(x - Math.max(0, g.at(S.target))) < 2) S.target = null; return; }      // (its own slide, or a swipe's)
  S.target = null;
  const i = Math.max(0, Math.min(S.rows.length - 1, Math.round((x + g.strip.clientWidth / 2 - g.pad - g.w / 2) / g.pitch)));
  if (S.rows[i].key !== S.selected) select(S.rows[i].key, true); else centerOn(i, true);
  if (i >= S.rows.length - 5) loadRows(true);
}
function stripDone() { stripStopped(); settled(); }
function deckStrip() {                      // (the page's strip: its listeners)
  const strip = $("strip");
  let timer = null;
  strip.addEventListener("scroll", () => {
    if (!S.raf) S.raf = requestAnimationFrame(() => { S.raf = 0; renderDeck(); });
    if (!("onscrollend" in window)) { clearTimeout(timer); timer = setTimeout(stripDone, 160); }
  }, { passive: true });
  strip.addEventListener("scrollend", stripDone);
  strip.addEventListener("pointerdown", (ev) => { if (ev.pointerType !== "mouse") S.touched = true; }, { passive: true });
  [strip, $("deck-prev"), $("deck-next")].forEach((el) => { el.addEventListener("wheel", wheelCards, { passive: false }); el.addEventListener("wheel", swipe, { passive: false }); });     // (the arrows' zones too)
  $("deck-pos").onclick = posEdit;
  if (S.resize) S.resize.disconnect();
  let width = 0;
  S.resize = new ResizeObserver(() => {
    if (strip.clientWidth === width || !S.rows.length) return;
    width = strip.clientWidth;
    renderDeck("layout");
  });
  S.resize.observe(strip);
}
// The place under the strip: the text in the middle as it slides; a click, a number to type (Enter: that text).
function posShow() {
  const el = $("deck-pos");
  if (!el || el.querySelector("input")) return;
  const strip = $("strip");
  if (!S.rows.length || !strip) { el.textContent = ""; return; }
  const g = geometry(), i = Math.max(0, Math.min(S.rows.length - 1, Math.round((strip.scrollLeft + strip.clientWidth / 2 - g.pad - g.w / 2) / g.pitch)));
  const txt = t("deck.pos", { n: (i + 1).toLocaleString(LANG), count: S.count.toLocaleString(LANG) });
  if (el.textContent !== txt) el.textContent = txt;
}
function posEdit() {
  const el = $("deck-pos");
  if (!S.rows.length || el.querySelector("input")) return;
  const cur = S.rows.findIndex((r) => r.key === S.selected) + 1, [before, after] = t("deck.pos", { n: "\u0001", count: S.count.toLocaleString(LANG) }).split("\u0001");
  el.innerHTML = `${esc(before)}<input type="number" min="1" max="${S.count}" value="${cur}" aria-label="${esc(t("deck.go"))}">${esc(after || "")}`;
  const x = el.querySelector("input");
  let done = false;
  const go = async (ok) => {
    if (done) return; done = true;
    const n = Math.max(1, Math.min(S.count, Math.round(+x.value || cur)));
    el.innerHTML = ""; posShow();
    if (!ok || n === cur) return;
    if (n > S.rows.length) await loadRows(true, n);
    if (S.rows[n - 1]) select(S.rows[n - 1].key, true);
  };
  x.onkeydown = (ev) => { if (ev.key === "Enter") { ev.preventDefault(); go(true); } if (ev.key === "Escape") { ev.preventDefault(); go(false); } };
  x.onblur = () => go(true);
  x.focus(); x.select();
}
function deckEmpty() {
  S.rows = []; S.count = 0; S.selected = null; S.detail = null; S.groups = []; S.target = null;
  const lane = $("lane");
  if (!lane) return;
  [...lane.children].forEach((el) => el.id !== "grps" && el.remove());
  $("grps").innerHTML = ""; lane.style.width = ""; $("strip").scrollLeft = 0;
  $("deckmsg").hidden = true; $("deck-pos").textContent = ""; $("editside").innerHTML = "";
  $("deck-prev").disabled = $("deck-next").disabled = true;
}
function deckMessage(html) { deckEmpty(); const m = $("deckmsg"); if (m) { m.innerHTML = html; m.hidden = false; } }
function deckLoading(game) {                // cards still loading, as wide as the game's, a light sweeping across them (game: before it is chosen)
  const keep = S.selected;
  deckEmpty();
  S.selected = keep;                        // (the text chosen comes back with its rows)
  const strip = $("strip");
  if (!strip) return;
  const w = cardWidth(game), mid = (strip.clientWidth - w) / 2, h = isAligned(game) ? 440 : 300, cells = isAligned(game) ? 4 : 2;
  $("lane").insertAdjacentHTML("beforeend", [-1, 0, 1].map((k) => `<div class="card panel skcard${k ? "" : " sel"}" aria-busy="true" style="left:${mid + k * (w + CARD_GAP)}px; top:${GROUP_TOP}px; width:${w}px; height:${h}px">
    <span class="sk line"></span><span class="sk line short"></span><div class="skcells${cells > 2 ? " two" : ""}">${'<span class="sk"></span>'.repeat(cells)}</div></div>`).join(""));
  $("editside").innerHTML = skeleton.detail();
}

// --- the search (like Ctrl+F): it never filters; it goes to the first text of the list that holds the words, the
// arrows to the next or previous one (the server says which: their places in the list), the rows that hold them in
// colour, the words marked ---
const fold = (x) => x.replace(/\u00a0/g, " ").toLowerCase();
function markFind() {                     // the words of the search in the windows of the cards in sight; a card in blue when it holds them
  const term = fold(S.findText || "");
  cardsShown().forEach((c) => {
    const r = S.rows[+c.dataset.i], scope = c.querySelector(".cellsbox"), found = !!term && !!r && S.findKeys.includes(r.key);
    c.classList.toggle("found", found);
    if (!scope) return;
    scope.querySelectorAll("mark.find").forEach((m) => m.replaceWith(m.textContent));
    scope.normalize();
    if (!found) return;
    const walk = document.createTreeWalker(scope, NodeFilter.SHOW_TEXT), nodes = [];
    while (walk.nextNode()) nodes.push(walk.currentNode);
    nodes.forEach((n) => {
      let i = fold(n.nodeValue).indexOf(term), node = n;
      while (i >= 0) {
        const hit = node.splitText(i), rest = hit.splitText(term.length), m = document.createElement("mark");
        m.className = "find"; m.textContent = hit.nodeValue; hit.replaceWith(m);
        node = rest; i = fold(node.nodeValue).indexOf(term);
      }
    });
  });
}
function findCount() {          // (the count inside the box, on its right: the words typed make room for it)
  const el = $("find-count");
  if (el) {
    el.textContent = S.findText ? `${S.findAt.length && S.findPos >= 0 ? S.findPos + 1 : 0}/${S.findAt.length}` : "";
    $("search").style.paddingRight = el.textContent ? `${el.offsetWidth + 18}px` : "";
  }
  if ($("find-next")) $("find-next").disabled = $("find-prev").disabled = !S.findAt.length;
}
// Where it looks: this tab, or every tab (the other filters kept; the arrows go from tab to tab).
function findScope() {
  const b = $("find-scope");
  if (!b) return;
  b.textContent = t(S.findAll ? "find.in.all" : "find.in.file");
  b.classList.toggle("on", S.findAll);
  b.setAttribute("aria-pressed", S.findAll);
}
async function runFind(jump) {
  if ($("search")) S.findText = $("search").value;
  const r = S.findText ? await api("find", { game: S.game, language: S.language, ...S.filters, find: S.findText, all_files: S.findAll }) : { at: [], keys: [], files: [] };
  S.findAt = r.at; S.findKeys = r.keys; S.findFiles = r.files;
  if ($("strip")) markFind();
  if (jump && S.findAt.length) await findGo(1, true); else { S.findPos = S.findKeys.indexOf(S.selected); findCount(); }
}
async function findGo(step, here) {        // the next (step 1) or previous (-1) text that holds the words; here: this one counts
  if (!S.findAt.length) return;
  const tab = (f) => S.summary.files.findIndex((x) => x.id === f), cur = [tab(S.filters.file), S.rows.findIndex((r) => r.key === S.selected)];
  const order = S.findAt.map((i, j) => (tab(S.findFiles[j]) - cur[0]) || (i - cur[1]));      // (each hit against the text shown: before, here, after)
  let j;
  if (step > 0) { j = order.findIndex((o) => (here ? o >= 0 : o > 0)); if (j < 0) j = 0; }
  else { j = order.length - 1 - [...order].reverse().findIndex((o) => o < 0); if (j > order.length - 1) j = order.length - 1; }
  S.findPos = j;
  const at = S.findAt[j], key = S.findKeys[j], file = S.findFiles[j];
  if (file !== S.filters.file) {                      // (another tab: it opens there)
    S.filters.file = file; S.selected = key;
    renderFilters();
    await loadRows(false, at + 1, key);
    findCount();
    return;
  }
  if (at >= S.rows.length) await loadRows(true, at + 1);
  const row = S.rows[at];
  if (!row) return;
  await select(row.key, true);
  findCount();
}
// --- one text ---
async function select(key, smooth) {        // smooth: the strip slides to it (false: it is there at once; null: it stays, the caller moves it)
  // the values tried on a card (a name, a number...) go when it is no longer the one chosen: the
  // cards show their codes again once the strip stops
  if (key !== S.selected && Object.keys(S.vals || {}).length) { S.vals = {}; S.valsGone = true; }
  S.selected = key;
  const i = S.rows.findIndex((r) => r.key === key);
  const memo = S.tabs[tabKey()] = S.tabs[tabKey()] && S.tabs[tabKey()].selected === key ? S.tabs[tabKey()] : { selected: key, top: 0 };
  S.restoreTop = memo.top;
  renderDeck();
  scrollBack();
  if (i >= 0 && smooth !== null) centerOn(i, smooth);
  settled();                                // (already in the middle: at once)
  const d = await api("detail", { game: S.game, language: S.language, key });
  if (S.selected !== key || !$("strip")) return;
  S.detail = d;
  await stopped();                          // (the editor once the card is in the middle)
  if (S.selected !== key || !$("strip")) return;
  renderDetail();
  scrollBack();
}
function scrollBack() {                     // the card in the middle scrolled where it was left (once its windows are long enough again)
  const b = $("detail") && $("detail").querySelector(".cbody");
  if (!b || !S.restoreTop) return;
  b.scrollTop = S.restoreTop;
  if (Math.abs(b.scrollTop - S.restoreTop) < 2) S.restoreTop = 0;
}

// The keyboard under the editor (d.codes: Project.codes): the values the game fills in the text, its layout, then the special characters its font has; every key of the
// game always there, at its place, off where the game does not take it. A value's second button: the other forms of its name, the variants that go by it.
function keyboardHtml(d) {
  const tip = (k) => esc(k.on ? codeSaid(t(k.tip), "fr") : t("codes.off")), row = (title, html) => `<div class="krow"><span class="klbl">${esc(t(title))}</span>${html}</div>`;
  const key = (k, at) => `<button type="button" class="kkey" data-key="${at}"${k.on ? "" : " disabled"} title="${tip(k)}">${esc((k.put === "\n" ? "↵ " : k.put === "‧" || k.put === "^" ? k.put + " " : "") + (k.mark ? t(k.mark) : k.put))}</button>`;
  const more = (k, at) => k.more && k.more.length ? `<span class="kpair">${key(k, at)}<button type="button" class="kkey kmore" data-more="${at}" aria-haspopup="listbox" title="${esc(t("codes.more"))}" aria-label="${esc(`${k.put} : ${t("codes.more")}`)}">▾</button></span>` : key(k, at);
  const sp = (d.specials || []).filter((of) => of.length);
  const html = (d.codes || []).map(([title, keys], i) => row("codes." + title, `<div class="keys">${keys.map((k, j) => more(k, `${i}:${j}`)).join("")}</div>`)).join("") +
    (sp.length ? row("chars.special", sp.map((of) => `<div class="keys">${of.map((c) => `<button type="button" class="kkey" data-sp="${esc(c)}">${esc(c)}</button>`).join("")}</div>`).join("")) : "");
  return html && `<div class="keyboard">${html}</div>`;
}
// The list a value's second button opens: its forms, then its variants, each with what it means.
function pickCode(anchor, list, done) {
  const box = document.createElement("div"), group = (title, of) => of.length ? `<div class="vgroup">${esc(t(title))}</div><div${of[0].say ? "" : ' class="vforms"'}>${of.map((k) =>
    `<button type="button" role="option" class="mitem vrow" data-v="${list.indexOf(k)}"><span>${esc(k.say || k.put)}</span>${k.tip ? `<span class="muted">${esc(t(k.tip))}</span>` : ""}</button>`).join("")}</div>` : "";
  box.className = "modal dropdown";
  box.innerHTML = `<div class="menu panel vmenu" role="listbox" aria-label="${esc(t("codes.more"))}"><div class="vlist">${group("codes.forms", list.filter((k) => !k.say))}${group("codes.variants", list.filter((k) => k.say))}</div></div><button type="button" data-act="close" hidden></button>`;
  $("app").appendChild(box);
  underAnchor(box.querySelector(".menu"), anchor);
  const close = () => box.remove();
  box.querySelector("[data-act]").onclick = () => { close(); anchor.focus(); };
  box.onclick = (ev) => { if (ev.target === box) { close(); anchor.focus(); } };
  box.querySelectorAll("[data-v]").forEach((b) => (b.onclick = () => { close(); done(list[+b.dataset.v].put); }));
  arrowList(box.querySelector(".vlist"), ".vrow");
  box.querySelector(".vrow").focus();
}

function formHtml(form, src, view) {      // view: the English's form
  if (form.kind === "dialog") {
    const who = !foreign() && (form.who || (src.kind === "dialog" && src.who));
    return (who ? `<label class="blk"><span class="lbl">${esc(t("form.who"))}</span><input type="text" data-part="who" value="${esc(form.who)}"></label>` : "") +
      `<label class="blk"><span class="lbl yours">${esc(yourText())}<span class="count" id="count-chars"></span></span><textarea data-part="body" rows="4">${esc(form.body)}</textarea></label>`;
  }
  if (form.kind === "fields") {
    const count = `<span class="count" id="count-chars"></span>`, box = (v, i, name) => `<textarea data-field="${i}" rows="1" aria-label="${esc(name)}">${esc(v)}</textarea>`;
    if (form.fields.length === 1)                            // (a label: its box alone, as wide as a message's)
      return `<div class="blk"><span class="lbl yours">${esc(yourText())}${count}</span><div class="fields">${box(form.fields[0][1], 0, yourText())}</div></div>`;
    const en = Object.fromEntries((view && view.kind === "fields" ? view.fields : []).map(([n, v]) => [n, v]));      // (a name: a line a field, its English beside it)
    return `<div class="blk"><div class="ftable"><span></span><span class="lbl">${esc(t(isOriginal() ? "col.original" : "col.en_source"))}</span><span class="lbl yours">${esc(yourText())}</span>` + form.fields.map(([n, v], i) =>
      `<span class="muted small">${esc(fieldName(n))}</span><span class="ro-line">${esc(en[n] ?? "")}</span>${box(v, i, fieldName(n))}`).join("") + `</div><div class="fcount">${count}</div></div>`;
  }
  if (form.kind === "parts") {                                // the words between the codes, one box per place
    return `<div class="blk"><span class="lbl yours">${esc(yourText())}<span class="count" id="count-chars"></span></span><div class="fields">` +
      form.shown.map((i) => `<textarea data-piece="${i}" rows="${form.shown.length > 1 ? 2 : 4}">${esc(form.parts[i])}</textarea>`).join("") + `</div></div>`;
  }
  return `<label class="blk"><span class="lbl yours">${esc(yourText())}<span class="count" id="count-chars"></span></span><textarea data-part="text" rows="3">${esc(form.text)}</textarea></label>`;
}

// The English of a text as the editor shows a translation (its codes as readable text), above the box: read only.
function formView(form) {
  const line = (v) => `<div class="ro-line">${esc(v)}</div>`;
  if (form.kind === "dialog") return (form.who && !foreign() ? `<div class="ro-who">${esc(form.who)}</div>` : "") + line(form.body);
  if (form.kind === "fields") return line((form.fields[0] || ["", ""])[1]);
  if (form.kind === "parts") return form.shown.map((i) => line(form.parts[i])).join("");
  return line(form.text);
}

function formText(form) {              // what the English above the editor's box says, to copy it (a name's fields one a line)
  if (form.kind === "dialog") return form.body;
  if (form.kind === "fields") return form.fields.map(([, v]) => v).join("\n");
  if (form.kind === "parts") return form.shown.map((i) => form.parts[i]).join("\n");
  return form.text || "";
}
async function copyText(text, button) {
  try { await navigator.clipboard.writeText(text); }
  catch (e) {                                           // (a page the browser does not let write to the clipboard: the old way)
    const a = document.createElement("textarea"); a.value = text; document.body.appendChild(a); a.select(); document.execCommand("copy"); a.remove();
  }
  button.classList.add("done"); button.title = t("copied");
  setTimeout(() => { button.classList.remove("done"); button.title = t("copy"); }, 1200);
}

function readForm() {
  const f = JSON.parse(JSON.stringify(S.detail.form));
  const box = $("editside");
  if (f.kind === "dialog") { const w = box.querySelector("[data-part=who]"); if (w) f.who = w.value; f.body = box.querySelector("[data-part=body]").value.replace(/\r\n/g, "\n"); }
  else if (f.kind === "fields") box.querySelectorAll("[data-field]").forEach((i) => (f.fields[+i.dataset.field][1] = i.value.replace(/\r\n/g, "\n")));
  else if (f.kind === "parts") box.querySelectorAll("[data-piece]").forEach((i) => (f.parts[+i.dataset.piece] = i.value.replace(/\r\n/g, "\n")));
  else {
    f.text = box.querySelector("[data-part=text]").value;
    if (!f.text && EMPTY.test(S.detail.form.text || "")) f.text = S.detail.form.text;      // (left empty: still empty on purpose)
  }
  return f;
}
function fillForm(f) {                      // a form's values put back in the editor's boxes
  const box = $("editside"), set = (sel, v) => { const x = box.querySelector(sel); if (x && v != null) x.value = v; };
  if (f.kind === "dialog") { set("[data-part=who]", f.who); set("[data-part=body]", f.body); }
  else if (f.kind === "fields") f.fields.forEach(([, v], i) => set(`[data-field="${i}"]`, v));
  else if (f.kind === "parts") (f.shown || []).forEach((i) => set(`[data-piece="${i}"]`, f.parts[i]));
  else set("[data-part=text]", unEmpty(f.text));
}
// Dragon Warrior's text left empty on purpose ({empty} in the port's files): shown as nothing, kept as it is
// (not a code, just empty).
const EMPTY = /^\s*\{empty\}\s*$/, unEmpty = (x) => String(x ?? "").replace(/\{empty\}/g, "");

// One text: on the right of the page, outside its card, its editor with the English above the
// translation (as wide), its keyboard, its checks and its note.
function renderDetail() {
  const d = S.detail, e = d.entry || {}, r = S.rows.find((x) => x.key === d.key);
  if (!r) return;
  if (gone(r)) { morph($("editside"), () => ($("editside").innerHTML = `<p class="muted">${esc(t("deck.removed"))}</p>`)); return; }
  const aligned = isAligned();
  const said = d.source_view && formText(d.source_view).trim();      // (no English: nothing to copy)
  const table = d.form.kind === "fields" && d.form.fields.length > 1;            // (a name's fields: the English beside each)
  const english = table ? "" : d.source_view ? `<div class="blk"><span class="lbl">${esc(t(isOriginal() ? "col.original" : aligned && r.file !== "port" ? "col.en_source" : "col.source"))}</span><div class="ro${said ? "" : " empty"}">${said ? `<button type="button" class="copy" id="copy-en" title="${esc(t("copy"))}" aria-label="${esc(t("copy"))}"><svg width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5" aria-hidden="true"><rect x="5.5" y="5.5" width="8.5" height="8.5" rx="1.5"/><path d="M10.5 5.5V3.5A1.5 1.5 0 0 0 9 2H3.5A1.5 1.5 0 0 0 2 3.5V9a1.5 1.5 0 0 0 1.5 1.5h2"/></svg></button>` : ""}${formView(d.source_view)}</div></div>` : "<div></div>";
  let h = `<div class="editor"><div class="edsplit">${english}<div class="mineform">${formHtml(d.form.kind === "raw" ? { ...d.form, text: unEmpty(d.form.text) } : d.form, d.source_form, d.source_view)}</div></div>
    <div class="acts end">${S.unchanged === d.key ? `<span class="muted small" id="unchanged" role="status">${esc(t("save.same"))}</span>` : ""}<button type="button" class="btn small icon" id="revert" disabled title="${esc(t("revert"))}" aria-label="${esc(t("revert"))}"><svg width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M2.8 8.5A5.2 5.2 0 1 0 4.4 4.3"/><path d="M2.6 2.2v3.3h3.3"/></svg></button>
    <button type="button" class="btn btn-a small" id="savetext" data-pad="X">${key("X")}${esc(t("save.text"))}</button>
    ${Object.keys(e).length ? `<button type="button" class="btn small ghost" id="clear">${esc(t("clear"))}</button>` : ""}</div>
    ${keyboardHtml(d)}</div>`;
  h += `<div class="blk chkblk"><div class="lbl">${esc(t("checks"))}</div><div id="chklist" aria-live="polite">${checksHtml(d.checks)}</div></div>`;
  h += `<label class="blk notes"><span class="lbl">${esc(t("note"))}</span><input type="text" id="note" value="${esc(e.note || "")}"></label>`;      // (under the checks)
  morph($("editside"), () => ($("editside").innerHTML = h), ".editor, .ro, .mineform, textarea, .keyboard, .acts, .notes, .chkblk, .skel");      // (from one text's editor to the next: it glides)
  S.unchanged = null;
  $("note").onchange = () => change({ note: $("note").value });
  const on = (id, f) => { const x = $(id); if (x) x.onclick = f; };
  on("savetext", () => change({ text: readForm() }));
  on("clear", () => change({ clear: true }));
  // Back to the version saved (after a test): the editor and the card as they were, nothing sent.
  const typed = JSON.stringify(readForm());
  d.measure0 = d.measure0 === undefined ? d.measure : d.measure0;
  const dirty = () => {                     // (what is typed and not saved: kept for this text while the hub is open)
    const f = JSON.stringify(readForm()), b = $("revert");
    if (b) b.disabled = f === typed;
    if (f === typed) delete S.drafts[draftKey(d.key)]; else S.drafts[draftKey(d.key)] = JSON.parse(f);
  };
  on("revert", () => { delete S.drafts[draftKey(d.key)]; d.live = null; d.measure = d.measure0; placed(d, d.zone); renderDetail(); renderCells(); });
  on("copy-en", (ev) => copyText(formText(d.source_view), ev.currentTarget));
  const inputs = $("editside").querySelectorAll(".editor .mineform input, .editor .mineform textarea");
  $("editside").querySelectorAll(".editor textarea").forEach((x) => {     // a double click on its corner: the box at its first size again
    const corner = (ev) => { const b = x.getBoundingClientRect(); return ev.clientX > b.right - 20 && ev.clientY > b.bottom - 20; };
    x.addEventListener("dblclick", (ev) => { if (corner(ev)) morph(x, () => (x.style.height = x.style.width = "")); });
  });
  let timer = null;
  inputs.forEach((x) => {
    x.setSelectionRange(x.value.length, x.value.length);      // (a key pressed before any click: at the end)
    x.onfocus = () => (S.lastInput = x);
    x.onkeydown = (ev) => {
      if (ev.key !== "Enter" || ev.isComposing) return;
      if (ev.ctrlKey) { ev.preventDefault(); change({ text: readForm() }, 1); }                                     // saved, then the next text
      else if (!d.lines) ev.preventDefault();                                            // (the game breaks the lines itself there, or has room for one)
    };
    x.onpaste = (ev) => {
      if (d.lines) return;
      ev.preventDefault();                                                                  // (one pasted there: a space; a new bubble keeps its own)
      document.execCommand("insertText", false, ev.clipboardData.getData("text").replace(/\s*㈡\s*|\s*\n\s*/g, (m) => (m.includes("㈡") ? "\n㈡\n" : " ")));
    };
    x.addEventListener("input", () => {             // the counter, the checks and the translation's window as it is typed
      if ($("unchanged")) $("unchanged").remove();
      dirty();
      clearTimeout(timer);
      timer = setTimeout(async () => {
        const f = readForm(), m = await api("measure", { game: S.game, language: S.language, key: d.key, text: f });
        if (S.detail !== d) return;
        if (!(d.info && d.info.limit)) d.measure = m;
        placed(d, m.zone);
        if (m.text != null) d.live = m.given ?? m.text;
        if (m.checks) $("chklist").innerHTML = checksHtml(m.checks);
        counter(); renderCells();
      }, 150);
    });
  });
  S.lastInput = inputs[inputs.length - 1] || null;
  const draft = S.drafts[draftKey(d.key)];
  if (draft) { fillForm(draft); if (inputs[0]) inputs[0].dispatchEvent(new Event("input")); }     // (back to what was typed here)
  const insert = (code) => {
    const x = S.lastInput; if (!x) return;
    let a = x.selectionStart ?? x.value.length, z = x.selectionEnd ?? a;
    if (code.includes("㈡")) { while (/\s/.test(x.value[a - 1] || "")) a--; while (/\s/.test(x.value[z] || "")) z++; }      // (a new bubble, on a line of its own: no space around it)
    const at = code.indexOf("‸"), said = at < 0 ? "" : x.value.slice(a, z);                        // (a variant: what is selected is its first side, else the cursor goes there)
    if (at >= 0) code = code.slice(0, at) + said + code.slice(at + 1);
    x.value = x.value.slice(0, a) + code + x.value.slice(z); x.focus(); x.selectionStart = x.selectionEnd = a + (at < 0 ? code.length : at + said.length);
    x.dispatchEvent(new Event("input"));
  };
  const keyOf = (at) => { const [i, j] = at.split(":"); return d.codes[i][1][j]; };
  $("editside").querySelectorAll("[data-key]").forEach((b) => (b.onclick = () => insert(keyOf(b.dataset.key).put)));
  $("editside").querySelectorAll("[data-more]").forEach((b) => (b.onclick = () => pickCode(b, keyOf(b.dataset.more).more, insert)));
  $("editside").querySelectorAll("[data-sp]").forEach((b) => (b.onclick = () => insert(b.dataset.sp)));
  counter();
}

const checksHtml = (list) => (list.length ? list.map((c) => `<div class="chk ${c.level}"><span class="tag">${esc(t("lvl." + c.level))}</span> ${esc(checkText(c))}</div>`).join("") : `<div class="muted small">${esc(t("no.problem"))}</div>`);

// The translation's window is that of the place where it is the least at ease: another one, maybe, as it is typed.
function placed(d, zone) { const r = S.rows.find((x) => x.key === d.key); if (r && zone) r.zone = zone; }

// Beside "Your translation": what is typed / the room of its place in the game, then whether it fits there (Dragon Warrior: letters; DQ IV-VI: the width in the game's font, the lines
// when there are too many; a message the game breaks itself always does, the name of who speaks aside; a place not known: measured against the English beside it, and said).
function counter() {
  const el = $("count-chars"), d = S.detail;
  if (!el || !d) return;
  const limit = (d.info || {}).limit, m = d.measure || {}, said = [];
  let over = !!m.over;
  if (limit) {
    const n = readForm().text != null ? unEmpty(readForm().text).length : 0;
    over = n > limit;
    said.push(t("count.chars", { n, max: limit }));
  } else if (m.max != null) said.push(m.over === "room_lines" ? t("count.lines", { n: m.lines, max: m.max_lines }) : t(m.over === "who" ? "count.who" : "count.width", { n: m.width, max: m.max }));
  else if (m.auto && m.lines) said.push(t("count.lines", { n: m.lines, max: m.max_lines }));
  if (m.never) said.push(t("fit.never"));
  else if (m.auto && !over && !(m.lines <= m.max_lines)) said.push(!m.lines ? t("fit.auto") : isNes() ? t("fit.scroll") : t("fit.turns", { n: Math.ceil(m.lines / m.max_lines) }));
  else if (said.length) said.push(t(over ? "fit.no" : "fit.yes"));
  if (m.exact === false) said.push(t("fit.guess"));
  el.textContent = said.join(" · ");
  el.classList.toggle("over", over);
}

// A change saved in the pack: its row again, how far the language is (the list of languages too); then the same text,
// or the next one (step).
async function change(c, step, key) {
  const row = await api("change", { game: S.game, language: S.language, key: key || S.selected, change: c });
  S.unchanged = "text" in c && !step && sameEntry(row.before, row.entry) ? row.key : null;      // (nothing new in what was saved: renderDetail says it)
  if (!c.restore && !sameEntry(row.before, row.entry)) { const h = undoHistory(); h.past.push({ key: row.key, file: row.file, before: row.before, after: row.entry }); h.next = []; }
  if ("text" in c || c.clear) delete S.drafts[draftKey(row.key)];
  const i = S.rows.findIndex((r) => r.key === row.key);
  if (i >= 0) { S.rows[i] = row; S.groups = textGroups(S.rows); }
  if ((c.text || c.restore) && S.values) loadValues();     // (a name may have changed: the lists of values again)
  S.summary = await api("summary", { game: S.game, language: S.language });
  await facetsRead();
  if (S.findText) runFind(false);                     // (the text may hold the words now, or no more)
  const p = S.projects.find((x) => x.game === S.game), L = p && p.languages.find((l) => l.code === S.language);
  if (L) { L.percent = S.summary.percent; if (L.original) L.corrections = S.summary.table.reduce((n, x) => n + (x.translation === "corrected" ? x.count : 0), 0); renderTabs(); }
  renderFilters();
  countChecks();
  undoButtons();
  if (step) move(step, true); else if (S.rows.some((r) => r.key === row.key)) select(row.key);
}
// Undo and redo: the changes saved since the hub was loaded (all gone at the next loading), on
// every text of the translation shown; a change of another text than the one shown brings it there first (in its tab;
// the filters may hide it). Ctrl+Z, Ctrl+Y (or Ctrl+Shift+Z) outside the fields.
const sameEntry = (a, b) => JSON.stringify(Object.entries(a || {}).sort()) === JSON.stringify(Object.entries(b || {}).sort());
function undoHistory() { const k = `${S.game}|${S.language}`; return ((S.undo = S.undo || {})[k] = S.undo[k] || { past: [], next: [] }); }
function undoButtons() {
  if (!$("undo")) return;
  const h = undoHistory(), a = h.past[h.past.length - 1], b = h.next[h.next.length - 1];
  $("undo").disabled = !a; $("undo").title = t("undo") + (a ? " · " + a.key : "");
  $("redo").disabled = !b; $("redo").title = t("redo") + (b ? " · " + b.key : "");
}
async function undoRedo(back) {
  const h = undoHistory(), from = back ? h.past : h.next, to = back ? h.next : h.past, step = from[from.length - 1];
  if (!step || S.undoing) return;
  S.undoing = true;
  try {
    if (!(await goTo(step.key, step.file))) toast(t("undo.hidden"));
    delete S.drafts[draftKey(step.key)];
    await change({ restore: back ? step.before : step.after }, 0, step.key);
    to.push(from.pop());
  } catch (e) { /* (said by api) */ } finally { S.undoing = false; undoButtons(); }
}
async function goTo(key, file) {             // a text in the middle, in its tab (false: the filters hide it)
  if (key === S.selected) return true;
  if (file && file !== S.filters.file && S.summary.files.some((x) => x.id === file)) {
    S.filters.file = file; S.selected = key;
    renderFilters();
    await loadRows(false, 100000, key);
    return S.selected === key;
  }
  if (!S.rows.some((r) => r.key === key) && S.rows.length < S.count) await loadRows(true, S.count);
  if (!S.rows.some((r) => r.key === key)) return false;
  select(key, true);
  return true;
}

// --- the guide: how a text is written for this game ---
async function guide() {
  const p = S.projects.find((x) => x.game === S.game) || {};
  const part = p.game === "hub/ui" ? "hub" : p.method === "official-alignment" ? "dq456" : "dw";
  const lang = ((p.languages || []).find((l) => l.code === S.language) || {}).name || S.language;
  const sec = (title, body, cls) => `<section class="gsec${cls ? " " + cls : ""}"><h3>${esc(t(title))}</h3>${body}</section>`;
  const para = (k, cls) => `<p class="${cls || ""}">${esc(t(k))}</p>`;
  const rows = (list) => `<table class="simple guide">${list.map(([c, k]) => `<tr><td class="code">${c}</td><td>${esc(t(k))}</td></tr>`).join("")}</table>`;
  const chip = (c, label, cls) => `<code>${esc(c)}</code>` + (label ? ` <span class="chip ${cls || ""}">${esc(label)}</span>` : "");
  const rich = (k, vars) => {                 // a text with the workshop's own labels in bold ({done}, {todo}...)
    const names = Object.keys(vars || {});
    let out = esc(t(k, Object.fromEntries(names.map((n, i) => [n, `\u0001${i}\u0002`]))));
    names.forEach((n, i) => { out = out.split(`\u0001${i}\u0002`).join(`<b>${esc(vars[n])}</b>`); });
    return out;
  };
  const terms = (list) => `<dl class="gterms">${list.map(([a, html]) => `<dt>${esc(a)}</dt><dd>${html}</dd>`).join("")}</dl>`;
  let h = `<header class="ghead"><h2 class="t h2">${esc(t("guide.title"))}</h2><span class="muted">${esc([p.title, p.platform_name, lang].filter(Boolean).join(" · "))}</span></header>`;
  h += para(part === "hub" ? "guide.intro.hub" : "guide.intro", "lead");
  // 1. what the translator writes in the box
  if (part === "dq456") {
    const w = (c) => `{${codeWord(c, "fr")}}`, own = S.summary && S.summary.words.own, colon = own ? own.colon : ": ";
    const cond = (c, k, v = w("name")) => [chip(`⟨${v} ${codeWord(c, "fr")}${colon}…|…⟩`), "cond." + k];
    h += sec("guide.codes", rows([["↵", "guide.dq456.newline"], [chip("㈡", t("chip.bubble")), "guide.dq456.bubble"], [chip("㈢", t("chip.pause")), "guide.dq456.pause"],
      [chip(w("hero")), "guide.dq456.hero"], [chip(w("leader")), "guide.dq456.leader"], [chip(w("group")), "guide.dq456.group"], [chip(w("number")), "guide.dq456.number"],
      [chip(["name", "the_name", "a_name", "names", "name 2"].map(w).join(" ")), "guide.dq456.name"], [chip(`{${nameWord("", true, { "": "{hero}" }, "fr")}} ^`), "guide.dq456.capital"],
      [chip("♪ ♫ ★ Ⓓ"), "guide.dq456.special"], [chip("‧", t("chip.cut")), "guide.dq456.cut"]])) +
      sec("codes.variants", para("guide.dq456.variant") + rows([...["masculine", "feminine", "neuter", "plural", "bare", "vowel", "ends_s", "alone", "self"].map((c) => cond(c, c)),
        cond("= 1", "one", w("number")), cond("≤ 1", "one_none", w("number")), cond("feminine", "women", w("group")), ...(S.game === "mobile/dq4" ? [cond("sisters", "sisters", w("group"))] : []),
        [chip(`⟨${w("leader")} ${w("hero")}${colon}…|…⟩`), "cond.leads"]]) +
      para("guide.dq456.auto", "muted") + para("guide.keyboard", "muted"));
  } else if (part === "dw") {
    const of = isKana() ? ["hero", "enemy", "item", "spell", "amount", "wait", "pause"] : ["hero", "enemy", "a_enemy", "item", "a_item", "spell", "amount", "points", "amount_points", "s", "wait", "blank", "indent"];
    h += codeSaid(sec("guide.codes", rows([["↵", isKana() ? "guide.fc.newline" : "guide.dw.newline"], ...of.map((c) => [chip(`{${c}}`), "guide.dw." + c])]) + para("guide.keyboard", "muted")), "fr");
  } else {
    h += sec("guide.codes", para("guide.hub.codes"));
  }
  // 2. the characters the player sees, drawn with the game's own fonts in a window like the game's (from the player's files)
  if (part !== "hub") {
    const sets = await api("charset", { game: S.game, language: S.language }).catch(() => []);
    h += sec("guide.charset", para(sets.length ? "guide.charset.text" : "guide.charset.none", "muted") +
      (sets.length ? `<div class="charsets">` + sets.map((x) => `<figure class="charset"><figcaption class="lbl">${esc(t("guide.charset." + x.kind))}</figcaption><img src="${x.png}" alt="${esc(x.chars)}" class="${x.kind === "dialog" ? "pixel" : ""}"></figure>`).join("") + `</div>` : "") +
      (part === "dq456" ? para("guide.dq456.typo") + (S.language.startsWith("fr") ? para("guide.dq456.nbsp") : "") : para(isKana() ? "guide.fc.chars" : "guide.dw.chars")) + para("guide.charset.check", "muted"));
  }
  // 3. names in fields, the room of a text
  if (part === "dq456") h += `<div class="ggrid">${sec("guide.fields", para("guide.dq456.fields"))}${sec("guide.size", para("guide.dq456.size"))}</div>`;
  else if (part === "dw") h += sec("guide.size", para("guide.dw.size"));
  // 4. the list and the other languages
  const eng = { unchanged: t("eng.unchanged"), moved: t("eng.moved"), changed: t("eng.changed"), added: t("eng.added"), removed: t("eng.removed"), none: t("eng.no text") };
  const tr = { done: t("tr.done"), todo: t("tr.to do"), nothing: t("tr.nothing") };
  h += `<div class="ggrid">` + sec("guide.list", terms([...(part === "dq456" ? [[t("filter.english"), rich("guide.list.english", eng)]] : []),
      [t("filter.translation"), rich(part === "dq456" ? "guide.list.translation.dq456" : "guide.list.translation.scratch", tr)],
      [t("filter.checks"), rich("guide.list.checks", { problem: t("lvl.problem"), potential: t("lvl.potential") })],
      [t("guide.colors"), rich("guide.list.colors", { yours: yourText() })]])) +
    sec("guide.languages", `<p>${rich("guide.languages.text", { add: t("lang.add") })}</p>` + para("guide.languages.originals") + (part === "hub" ? "" : para("guide.languages.font", "muted"))) + `</div>`;
  modal(`<div class="guidebox">${h}</div>`, "wide");
}

// --- the view ---
// The text before or after the one in the middle (edit: straight into its editor); the next page comes when it is near.
async function move(step, edit) {
  const i = S.rows.findIndex((r) => r.key === S.selected);
  if (i < 0) return;
  if (i + step >= S.rows.length - 5) await loadRows(true);
  const next = S.rows[i + step];
  if (!next) return;
  await select(next.key, true);
  if (edit) { const x = $("editside").querySelector(".editor .mineform textarea, .editor .mineform input"); if (x) x.focus(); }
}

// --- Excel and packs: the whole translation as a workbook and back; the pack shared or received ---
async function excelExport() {
  const p = S.projects.find((x) => x.game === S.game);
  const dest = await api("choose_save", { title: t("xl.export"), name: `${p.title} - ${langName(S.language)}.xlsx` });
  if (!dest) return;
  try { const r = await runJob("excel_export", { game: S.game, language: S.language, dest, ui: LANG }, t("xl.export"), true); toast(t("exported", { where: r.file })); } catch (e) { /* in the task window */ }
}

async function excelImport() {
  status(t("reading"));
  const r = await api("excel_read", { game: S.game, language: S.language, title: t("xl.import") });
  status("");
  if (!r) return;
  if (!r.changes.length) { toast(t("xl.none") + (r.errors.length ? " · " + t("xl.errors", { n: r.errors.length, keys: r.errors.map((e) => e.key).join(", ") }) : ""), !!r.errors.length); return; }
  const box = modal(`<h2 class="t h2">${esc(t("xl.review"))}</h2><p class="muted small">${esc(t("xl.review.text", { n: r.changes.length }))}${r.errors.length ? " " + esc(t("xl.errors", { n: r.errors.length, keys: r.errors.map((e) => e.key).join(", ") })) : ""}</p>
    <div class="xlist">${r.changes.map((c, i) => `<label class="xitem"><input type="checkbox" data-i="${i}" checked><span class="k">${esc(c.key)}</span>
      <span class="xtexts"><span class="muted">${c.current ? esc(c.current) : "—"}</span><span>${esc(c.excel)}</span></span></label>`).join("")}</div>
    <div class="acts"><button type="button" class="btn btn-a" id="xl-all" data-pad="X">${key("X")}${esc(t("xl.take.all"))}</button><button type="button" class="btn" id="xl-some" data-pad="Y">${key("Y")}${esc(t("xl.take.chosen"))}</button></div>`, "wide");
  const take = async (list) => {
    if (!list.length) return;
    const done = await api("excel_apply", { game: S.game, language: S.language, changes: list.map((c) => ({ key: c.key, text: c.text })) });
    (S.undo = S.undo || {})[`${S.game}|${S.language}`] = null;         // (the history of before the workbook: no more)
    box.remove();
    toast(t("xl.taken", { n: done.done }));
    await loadProjects(S.game, S.language);
  };
  box.querySelector("#xl-all").onclick = () => take(r.changes);
  box.querySelector("#xl-some").onclick = () => take([...box.querySelectorAll("[data-i]:checked")].map((x) => r.changes[+x.dataset.i]));
}

function moreMenu() {
  const items = [{ value: "xl-export", label: t("xl.export") }, { value: "xl-import", label: t("xl.import") },
                 { value: "share", label: t("packs.share") }, { value: "import-pack", label: t("packs.import") }];
  dropdown($("more"), items, null, async (v) => {
    if (v === "xl-export") return excelExport();
    if (v === "xl-import") return excelImport();
    if (v === "share") { const d = await api("export_pack", { game: S.game, language: S.language, title: t("packs.share") }); if (d) toast(t("exported", { where: d })); return; }
    if (v === "import-pack") { const r = await api("import_pack", { title: t("packs.import") }); if (r) { toast(t("imported", { names: `${r.game} ${langName(r.language)}` })); (S.undo = S.undo || {})[`${r.game}|${r.language}`] = null; loadProjects(S.game, S.language); } }
  });
}

APP.views.translation = {
  hints: TOOL_KEYS.hints,
  pad: {
    ...TOOL_KEYS.pad,
    left: () => { if (document.activeElement && document.activeElement.closest(".editside, .toolbar, .fbar, .card")) return false; move(-1); return true; },
    right: () => { if (document.activeElement && document.activeElement.closest(".editside, .toolbar, .fbar, .card")) return false; move(1); return true; },
  },
  async show(args) {
    if (S.projects.length) { SIDE.can = new Set(S.projects.map((p) => p.game)); SIDE.go = (g) => openGame(g); }
    $("view").innerHTML = `<div class="workshop">${gameHead(t("nav.translation"), `<button type="button" class="btn dd" id="more">${esc(t("more"))}<span class="caret">▾</span></button>
          <button type="button" class="btn" id="guide" data-pad="START">${key("START")}${esc(t("guide.title"))}</button>${introButton()}`)}
      <div class="waitbox" id="w-wait" hidden></div><div class="wall" id="w-all">
      <div class="toolbar" id="toolbar">
        <div class="fbar" id="fbar">
          <button type="button" class="btn dd small filt sk-empty" id="f-filters"></button>
          <button type="button" class="btn small markgo" id="mark-go" disabled title="${esc(t("mark.go"))}">${RIBBON}<span>${esc(t("mark.go"))}</span></button>
          <span class="undos"><button type="button" class="btn small icon" id="undo" disabled aria-label="${esc(t("undo"))}"><svg width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5.5 3 2.5 6l3 3"/><path d="M2.5 6h7a4 4 0 0 1 0 8H7"/></svg></button>
          <button type="button" class="btn small icon" id="redo" disabled aria-label="${esc(t("redo"))}"><svg width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M10.5 3l3 3-3 3"/><path d="M13.5 6h-7a4 4 0 0 0 0 8H9"/></svg></button></span>
        </div>
        <div class="findbar"><div class="searchbox"><input type="search" id="search" class="search" placeholder="${esc(t("search"))}" aria-label="${esc(t("search"))}">
          <span class="muted small" id="find-count"></span></div>
          <button type="button" class="btn small" id="find-scope" title="${esc(t("find.in"))}" aria-label="${esc(t("find.in"))}"></button>
          <button type="button" class="btn small icon" id="find-next" disabled title="${esc(t("find.next"))}" aria-label="${esc(t("find.next"))}">↓</button>
          <button type="button" class="btn small icon" id="find-prev" disabled title="${esc(t("find.prev"))}" aria-label="${esc(t("find.prev"))}">↑</button></div>
      </div>
      <nav class="ftabs" id="ftabs" aria-label="${esc(t("file"))}">
        <button type="button" class="btn small icon" id="file-prev" title="${esc(t("file.prev"))}" aria-label="${esc(t("file.prev"))}"><svg width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M10 3 5 8l5 5"/></svg></button>
        <div class="ftab-list sk-empty" id="f-file" role="tablist"></div>
        <button type="button" class="btn small icon" id="file-next" title="${esc(t("file.next"))}" aria-label="${esc(t("file.next"))}"><svg width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="m6 3 5 5-5 5"/></svg></button>
      </nav>
      <div class="wmain"><div class="deckcol">
        <div class="deck" id="deck">
          <div class="strip" id="strip" aria-live="polite"><div class="lane" id="lane"><div class="grps" id="grps"></div></div></div>
          <div class="deckmsg" id="deckmsg" hidden></div>
          <button type="button" class="dnav" id="deck-prev" title="${esc(t("deck.prev"))}" aria-label="${esc(t("deck.prev"))}"><svg width="22" height="22" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M10 3 5 8l5 5"/></svg></button>
          <button type="button" class="dnav" id="deck-next" title="${esc(t("deck.next"))}" aria-label="${esc(t("deck.next"))}"><svg width="22" height="22" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="m6 3 5 5-5 5"/></svg></button>
        </div>
        <button type="button" class="deck-pos muted small" id="deck-pos" title="${esc(t("deck.go"))}"></button></div>
      <aside class="editside panel" id="editside" aria-label="${esc(t("your.text"))}"></aside></div></div>
    </div>`;
    $("deck-prev").onclick = () => move(-1);
    $("deck-next").onclick = () => move(1);
    deckStrip();
    $("mark-go").onclick = goMark;
    $("undo").onclick = () => undoRedo(true);
    $("redo").onclick = () => undoRedo(false);
    if (!S.marks) api("marks").then((m) => { S.marks = m; markGo(); cardsShown().forEach((c) => { const r = S.rows[+c.dataset.i]; c.classList.toggle("marked", !!r && m[tabKey()] === r.key); }); }).catch(() => {});
    deckLoading(args[0] ? args[0] + "/" : "");
    let timer = null;
    S.filters.search = "";                              // (the search never filters)
    $("search").value = S.findText;
    $("search").oninput = () => { clearTimeout(timer); timer = setTimeout(() => runFind(true), 300); };
    $("search").onkeydown = (ev) => { if (ev.key === "Enter") { ev.preventDefault(); clearTimeout(timer); (S.findText === $("search").value ? findGo(ev.shiftKey ? -1 : 1) : runFind(true)); } };
    $("find-next").onclick = () => findGo(1);
    S.findAll = store("hub.find.all") === "1"; findScope();
    $("find-scope").onclick = () => { S.findAll = !S.findAll; store("hub.find.all", S.findAll ? "1" : "0"); findScope(); if (S.findText) runFind(false); };
    $("find-prev").onclick = () => findGo(-1);
    findCount();
    $("guide").onclick = guide;
    $("more").onclick = moreMenu;
    await loadProjects(args[0] && args[1] ? args[0] + "/" + args[1] : null, args[2]);
  }
};

document.addEventListener("keydown", (ev) => {
  if (APP.current === "translation" && ev.ctrlKey && ev.key.toLowerCase() === "f" && $("search") && !document.querySelector(".modal")) {
    ev.preventDefault();                                // Ctrl+F: the search
    $("search").focus(); $("search").select();
    return;
  }
  if (APP.current !== "translation" || document.querySelector(".modal") || ["INPUT", "TEXTAREA", "SELECT"].includes(document.activeElement.tagName)) return;
  if (ev.ctrlKey && !ev.altKey && ["z", "y"].includes(ev.key.toLowerCase())) { ev.preventDefault(); undoRedo(ev.key.toLowerCase() === "z" && !ev.shiftKey); return; }
  if (ev.key === "ArrowRight") { ev.preventDefault(); move(1); }
  if (ev.key === "ArrowLeft") { ev.preventDefault(); move(-1); }
});
