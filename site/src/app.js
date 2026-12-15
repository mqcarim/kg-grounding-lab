// The explorer page: questions on the left, the answer in the middle, the trace on the right. The graph itself
// lives in worker.js; this file only asks it questions and draws what comes back.
import { digest } from "./canon.js";
import { FROM_NOTE, refusal, starOrder, undeclaredPrefixes, usesFrom, withKnownPrefixes } from "./sparql.js";

const BASE = "https://mqcarim.github.io/kg-grounding-lab/";
const PROV_GRAPH = `${BASE}id/graph/prov`;
const MAX_ROWS = 500;
const IRI = /^https?:\/\/[^\s<>"{}|\\^`]+$/; // what may be put between < and > in a query

const PREFIXES = [
  ["kgl:", `${BASE}ont#`],
  ["kgv:", `${BASE}vocab/`],
  ["org:", `${BASE}id/organisation/`],
  ["project:", `${BASE}id/project/`],
  ["graph:", `${BASE}id/graph/`],
  ["file:", `${BASE}id/file/`],
  ["node:", `${BASE}id/node/`],
  ["mention:", `${BASE}id/mention/`],
  ["activity:", `${BASE}id/activity/`],
  ["skos:", "http://www.w3.org/2004/02/skos/core#"],
  ["dct:", "http://purl.org/dc/terms/"],
  ["prov:", "http://www.w3.org/ns/prov#"],
  ["dcat:", "http://www.w3.org/ns/dcat#"],
  ["rdf:", "http://www.w3.org/1999/02/22-rdf-syntax-ns#"],
  ["rdfs:", "http://www.w3.org/2000/01/rdf-schema#"],
  ["xsd:", "http://www.w3.org/2001/XMLSchema#"],
];

const LICENCES = {
  "https://creativecommons.org/licenses/by/4.0/": "CC BY 4.0",
  "https://creativecommons.org/publicdomain/zero/1.0/": "CC0 1.0",
  "https://opendatacommons.org/licenses/by/1-0/": "ODC-By 1.0",
};

// IRIs the page shows by their local part: a project by its identifier in the source, a graph by its file.
const LOCAL = [
  [`${BASE}id/project/`, (id) => id.replace(/^wb-|^iati-/, "")],
  [`${BASE}id/graph/src-`, (id) => id.replace(/--/g, " / ")],
  [`${BASE}id/graph/codelist-`, (id) => id.replace(/--/g, " / ")],
  [`${BASE}id/organisation/`, (id) => id],
];

const NUMERIC = new Set(["integer", "decimal", "double", "float", "long", "int"].map((t) => `http://www.w3.org/2001/XMLSchema#${t}`));

const REPO = "https://github.com/mqcarim/kg-grounding-lab";

// A schema graph is a file of the repository written by hand: the ontology, or one vocabulary file.
function schemaFile(g) {
  if (g === `${BASE}id/graph/ontology`) return "ontology/kgl.ttl";
  const m = new RegExp(`^${BASE}id/graph/vocab-([a-z0-9-]+)$`).exec(g);
  return m ? `ontology/vocab/${m[1]}.ttl` : null;
}

const $ = (id) => document.getElementById(id);
const el = (tag, attrs = {}, ...kids) => {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (v === undefined || v === null || v === false) continue;
    if (k === "class") n.className = v;
    else if (k === "text") n.textContent = v;
    else n.setAttribute(k, v === true ? "" : v);
  }
  for (const kid of kids.flat()) if (kid !== null && kid !== undefined) n.append(kid);
  return n;
};

const fmtInt = new Intl.NumberFormat("en-GB");
// A number in exponent form (an xsd:double): six significant digits, so a small value never reads as 0.
const fmtSig = new Intl.NumberFormat("en-GB", { maximumSignificantDigits: 6 });
// A number too large for a double, written from its own digits so none is lost (two decimals at most; the cell's
// title holds the exact value).
// A number as its own digits, grouped: the fraction is cut at six places, never rounded, so 0.005 stays 0.005
// and 0.996 never reads as 1. Integers of any size keep every digit (a double would lose them past 2^53).
function groupDigits(text) {
  const m = /^([+-]?)(\d+)(?:\.(\d+))?/.exec(text.trim());
  if (!m) return text;
  const int = m[2].replace(/^0+(?=\d)/, "").replace(/\B(?=(\d{3})+(?!\d))/g, ",");
  const frac = (m[3] || "").slice(0, 6).replace(/0+$/, "");
  if (!frac && /^0*$/.test(m[2]) && /[1-9]/.test(m[3] || "")) return fmtSig.format(Number(text)); // 0.0000001234, not 0
  return `${m[1] === "-" ? "-" : ""}${int}${frac ? "." + frac : ""}`;
}
const fmtMs = (ms) => (ms < 1000 ? `${Math.round(ms)} ms` : `${(ms / 1000).toFixed(2)} s`);
const fmtBytes = (b) => (b >= 1e6 ? `${(b / 1e6).toFixed(1)} MB` : `${fmtInt.format(Math.round(b / 1e3))} kB`);

export function shorten(iri) {
  for (const [p, ns] of PREFIXES) if (iri.startsWith(ns) && iri.length > ns.length) return p + iri.slice(ns.length);
  return iri;
}

// ------------------------------------------------------------------ the worker

let worker;
let nextId = 1;
const pending = new Map();
let restarting = null; // while a stopped engine starts again: the promise of its readiness
const QUERY_LIMIT_S = 30;

// A query the reader stopped, or one that ran past the limit: not an error of the query itself.
class Stopped extends Error {}

async function ask(sparql) {
  if (state.stored) throw new Error(NO_ENGINE);
  if (restarting) await restarting;
  const id = nextId++;
  return new Promise((resolve, reject) => {
    pending.set(id, { resolve, reject });
    worker.postMessage({ type: "query", id, sparql });
  });
}

let kept = null; // the compiled engine and the graph's gzip bytes, from the first start
// A worker whose scripts are loaded, waiting: with it and the kept bytes, a restart needs no network at all.
let spare = null;
function makeWorker() {
  const w = new Worker(new URL("./worker.js", import.meta.url), { type: "module" });
  w.onmessage = ({ data }) => {
    if (data.type === "loaded") w.loaded = true;
  };
  return w;
}

function startEngine(manifest) {
  return new Promise((resolve, reject) => {
    worker = spare || makeWorker();
    spare = null;
    const t0 = performance.now();
    worker.onmessage = ({ data }) => {
      if (data.type === "loaded") return;
      if (data.type === "progress") return showProgress(data);
      if (data.type === "ready") {
        kept = { module: data.module, gz: data.gz }; // for a restart with no network
        spare = makeWorker();
        return resolve({ ...data, wall: performance.now() - t0 });
      }
      const waiting = pending.get(data.id);
      if (waiting) {
        pending.delete(data.id);
        if (data.type === "error") waiting.reject(new Error(data.message));
        else waiting.resolve(data);
      } else if (data.type === "error") reject(new Error(data.message));
    };
    worker.onerror = (e) => reject(new Error(e.message || "the query engine could not start"));
    worker.postMessage({ type: "open", graph: manifest.graph.path, sha256: manifest.graph.sha256, ...(kept || {}) });
  });
}

// One engine runs one query at a time and cannot be interrupted, so stopping a query means ending the engine and
// starting a new one: about a second, from the engine and graph bytes the first start kept, with no network.
function stopEngine(reason) {
  worker.terminate();
  for (const waiting of pending.values()) waiting.reject(new Stopped(reason));
  pending.clear();
  $("engine").classList.remove("ready");
  $("engine-text").textContent = "Starting the query engine again after a stopped query…";
  restarting = startEngine(state.manifest).then(
    (r) => {
      restarting = null;
      showReady(r);
    },
    (e) => {
      restarting = null;
      $("engine").classList.add("failed");
      $("engine-text").textContent = `The query engine could not start again: ${e.message}. Reload the page.`;
    },
  );
}

function showReady(r) {
  $("engine").classList.add("ready");
  $("engine-fill").style.width = "100%";
  $("engine-text").replaceChildren(
    el("strong", { class: "num", text: fmtInt.format(r.quads) }),
    ` quads loaded in `,
    el("strong", { class: "num", text: fmtMs(r.wall) }),
    " · SHA-256 checked",
    el("span", {
      class: "engine-detail",
      text: (r.reused ? " · engine and graph kept from the first load" : ` · ${fmtBytes(r.bytes)} graph + ${fmtBytes(r.engineBytes)} engine downloaded`) + ` · ${fmtBytes(r.heap)} of engine memory (WebAssembly)`,
    }),
    storedLink(),
  );
}

// For a browser short of memory: the same questions from the build's stored answers, with no engine.
function storedLink() {
  const a = el("a", { class: "lite", href: "?precomputed", text: "Stored answers only" });
  a.addEventListener("click", (e) => {
    e.preventDefault();
    location.href = `?precomputed${location.hash}`;
  });
  return a;
}

const downloads = {}; // bytes seen and expected, for the engine and for the graph, which download together

function showProgress({ phase, loaded, total }) {
  const fill = $("engine-fill");
  const text = $("engine-text");
  if (phase === "download" || phase === "engine") {
    downloads[phase] = { loaded, total };
    const parts = Object.values(downloads);
    const seen = parts.reduce((n, d) => n + d.loaded, 0);
    const all = parts.every((d) => d.total) ? parts.reduce((n, d) => n + d.total, 0) : 0;
    fill.style.width = `${Math.round(10 + (all ? seen / all : 0) * 60)}%`;
    text.textContent = `Downloading the query engine and the graph: ${fmtBytes(seen)}${all ? ` of ${fmtBytes(all)}` : ""}…`;
  } else if (phase === "load") {
    fill.style.width = "85%";
    text.textContent = "Checking its SHA-256 and loading every quad into the in-browser store…";
  }
}

// ------------------------------------------------------------------ state

const NO_ENGINE = "Your own queries and descriptions need the query engine, which is not running in this browser.";

const state = {
  manifest: null,
  stored: null, // the build's stored answers, when the engine is not running
  current: null, // the question shown, or null for the user's own query
  result: null,
  selected: -1,
  early: null, // the stored answers, shown while the engine loads
  engineReady: false,
  capped: false, // the query asked for one row more than is shown: a full table means there are more
  describing: null, // the describe query of the resource the address names, while it is the one shown
  ownOpened: false, // the box was opened by "Write your own", so picking a question closes it again
  page: null, // a description's statements: which 500 are shown, of how many
  keepTrace: false, // the engine has just taken over from stored rows while a trace was open
  titled: null, // the query text the title above the answer belongs to; any other text is the reader's own
};

// ------------------------------------------------------------------ rendering terms

// Where an IRI leads: a resource of this graph opens its own description, an ontology term its section of the
// ontology page. Anything else is not linked: the page never sends the reader to an address it cannot vouch for.
export function linkFor(iri) {
  if (iri.startsWith(`${BASE}ont#`)) return `ont/#${iri.slice(BASE.length + 4)}`;
  if (iri.startsWith(`${BASE}id/`) || iri.startsWith(`${BASE}vocab/`)) return `#describe=${encodeURIComponent(iri)}`;
  return null;
}

// How a term reads in a cell. The full value is always in the title (hover) and in the trace.
export function label(iri) {
  for (const [ns, keep] of LOCAL) if (iri.startsWith(ns)) return keep(decodeURIComponent(iri.slice(ns.length)));
  return shorten(iri);
}

function cellFor(term, varName) {
  if (!term) return el("td", { class: "unbound", text: "—" });
  if (term.k === "NamedNode") {
    const td = el("td", { class: LOCAL.some(([ns]) => term.v.startsWith(ns)) ? "id" : "iri", title: term.v });
    const href = linkFor(term.v);
    td.append(href ? el("a", { href, class: "term-link" }, label(term.v)) : label(term.v));
    return td;
  }
  if (term.k === "BlankNode") return el("td", { class: "iri", text: `_:${term.v}` });
  if (term.d && NUMERIC.has(term.d)) {
    const n = Number(term.v);
    const shown = !Number.isFinite(n) ? term.v : /^\s*[+-]?\d+(\.\d+)?\s*$/.test(term.v) ? groupDigits(term.v) : fmtSig.format(n);
    return el("td", { class: "num", title: term.v }, shown);
  }
  if (varName === "graphs") {
    const n = term.v.split(" ").filter(Boolean).length;
    return el("td", { class: "num", title: term.v }, `${fmtInt.format(n)} file${n === 1 ? "" : "s"}`);
  }
  const td = el("td", { class: /^\S{1,24}$/.test(term.v) ? "word" : null }, term.v); // a short code stays whole
  if (term.l && !term.l.startsWith("en")) td.append(el("span", { class: "lang", text: term.l }));
  return td;
}

function renderTable(result, { interactive = true } = {}) {
  const wrap = $("table-wrap");
  wrap.replaceChildren();
  if (result.kind === "ask") {
    wrap.append(el("p", { class: "empty", text: result.value ? "Yes: the pattern matches." : "No: the pattern does not match." }));
    return;
  }
  if (result.rows.length === 0) {
    const text = state.describing ? "The graph holds nothing under this identifier." : "No rows. The graph has nothing that matches this pattern.";
    wrap.append(el("p", { class: "empty", text }));
    return;
  }
  const hidden = new Set(traceColumns(result.vars).map(([, i]) => i));
  const traceable = hidden.size > 0;
  const clickable = traceable && interactive; // stored rows shown during the load do not open a trace yet
  const shown = result.vars.map((v, i) => [v, i]).filter(([, i]) => !hidden.has(i));
  const head = el(
    "tr",
    {},
    shown.map(([v]) => el("th", { scope: "col", text: v })),
    traceable ? el("th", { scope: "col", class: "trace-head", text: "source" }) : null,
  );
  const body = el("tbody");
  result.rows.slice(0, MAX_ROWS).forEach((row, i) => {
    const cells = shown.map(([v, j]) => {
      const td = cellFor(row[j], v);
      td.dataset.label = v; // a phone shows each row as a card, its column names beside its values
      return td;
    });
    // One row is in the tab order at a time (the arrow keys move between rows), and so are only its links.
    const tr = el(
      "tr",
      { "data-row": String(i), tabindex: clickable ? (i === 0 ? "0" : "-1") : null, "aria-describedby": clickable ? "row-hint" : null },
      cells,
      traceable ? el("td", { class: "trace-cell", "data-label": "source" }, ...sourceHint(row, result.vars)) : null,
    );
    if (clickable) for (const a of tr.querySelectorAll("a")) a.tabIndex = -1;
    body.append(tr);
  });
  if (clickable) {
    body.addEventListener("focusin", (e) => {
      const tr = e.target.closest("tr[data-row]");
      if (!tr) return;
      for (const other of body.querySelectorAll('tr[tabindex="0"]')) if (other !== tr) other.tabIndex = -1;
      for (const a of body.querySelectorAll('a[tabindex="0"]')) if (!tr.contains(a)) a.tabIndex = -1;
      tr.tabIndex = 0;
      for (const a of tr.querySelectorAll("a")) a.tabIndex = 0;
    });
    body.addEventListener("click", (e) => {
      if (e.target.closest("a")) return; // a link goes where it says; the row's trace is the rest of the row
      if (String(getSelection()).trim()) return; // the reader is selecting text to copy, not asking for a trace
      const tr = e.target.closest("tr[data-row]");
      if (tr) selectRow(Number(tr.dataset.row));
    });
    body.addEventListener("keydown", (e) => {
      const tr = e.target.closest("tr[data-row]");
      if (!tr) return;
      const i = Number(tr.dataset.row);
      if (e.key === "Enter" || e.key === " ") {
        e.preventDefault();
        selectRow(i);
        $("trace-close").focus({ preventScroll: true });
      } else if (e.key === "ArrowDown" || e.key === "ArrowUp") {
        e.preventDefault();
        const next = body.querySelector(`tr[data-row="${i + (e.key === "ArrowDown" ? 1 : -1)}"]`);
        if (next) next.focus();
      }
    });
  }
  const table = el("table", {}, el("thead", {}, head), body);
  wrap.classList.remove("wide");
  wrap.append(table);
  wrap.classList.toggle("wide", table.scrollWidth > wrap.clientWidth + 1);
  // On a phone the cards after the first 25 wait behind one button (the CSS shows it there only).
  const kept = Math.min(result.rows.length, MAX_ROWS);
  wrap.classList.toggle("collapsed", kept > 25);
  if (kept > 25) {
    const all = el("button", { type: "button", class: "show-all", text: `Show all ${fmtInt.format(kept)} rows` });
    all.addEventListener("click", () => {
      wrap.classList.remove("collapsed");
      all.remove();
    });
    wrap.append(all);
  }
  if (result.rows.length > MAX_ROWS) {
    const page = state.describing && state.page;
    if (page) {
      const next = el("button", { type: "button", class: "show-more", text: `Next ${fmtInt.format(MAX_ROWS)} rows` });
      next.addEventListener("click", () => describe(page.iri, page.offset + MAX_ROWS).then(() => $("answer").scrollIntoView({ block: "start" })));
      wrap.append(el("p", { class: "truncated" }, `These are ${fmtInt.format(MAX_ROWS)} of ${page.total !== null ? fmtInt.format(page.total) : "more"} statements. `, next));
    } else {
      const more = state.capped ? "more than " + fmtInt.format(MAX_ROWS) : fmtInt.format(result.rows.length);
      wrap.append(el("p", { class: "truncated", text: `Showing the first ${fmtInt.format(MAX_ROWS)} of ${more} rows.` }));
    }
  }
}

// Whether this reader has opened a trace before; until then the first row invites them to.
function traced() {
  try {
    return localStorage.getItem("kglab-traced") === "1";
  } catch {
    return false;
  }
}

function sourceHint(row, vars) {
  const graphs = graphsOf(row, vars);
  const one = (text) => [el("span", { class: "src" }, el("span", { class: "hint", text }), el("span", { class: "arrow", text: "→" }))];
  if (graphs.length === 0) return [el("span", { class: "hint", text: "no graph" })];
  if (graphs.length === 1) {
    const parts = label(graphs[0]).split(" / ");
    const publisher = parts[0] === "iati" ? parts[1] : parts[0];
    // A country code in the path tells apart files that share a name (worldbank / projects / UG / page-0000.json).
    const country = parts.slice(1, -1).find((x) => /^[A-Z]{2}$/.test(x));
    const text = parts.length > 1 ? `${[publisher, country, parts[parts.length - 1]].filter(Boolean).join(" · ")} ` : `${parts[0]} `; // a derived graph has one name
    return one(text);
  }
  return one(`${fmtInt.format(graphs.length)} files `);
}

function graphsOf(row, vars) {
  const graphs = new Set();
  for (const [v, j] of traceColumns(vars)) {
    const t = row[j];
    if (!t) continue;
    if (v === "g" && t.k === "NamedNode") graphs.add(t.v);
    if (v === "graphs") for (const g of t.v.split(" ")) if (IRI.test(g)) graphs.add(g);
  }
  return [...graphs].sort();
}

// The columns that name a graph: ?g for one graph per row, ?graphs for the space-separated list an aggregate
// row rests on.
function traceColumns(vars) {
  return vars.map((v, i) => [v, i]).filter(([v]) => v === "g" || v === "graphs");
}

// ------------------------------------------------------------------ questions

function renderQuestions() {
  const list = $("question-list");
  list.replaceChildren(
    ...state.manifest.questions.map((q) =>
      el(
        "li",
        {},
        el(
          "button",
          { type: "button", "data-id": q.id, "aria-current": "false" },
          el("span", { text: q.title }),
          el("span", { class: "q-meta", "data-meta": q.id, text: `${fmtInt.format(q.expected.rows)} rows` }),
        ),
      ),
    ),
  );
  list.addEventListener("click", (e) => {
    const b = e.target.closest("button[data-id]");
    if (!b) return;
    if (list.classList.contains("expanded")) toggleAll(false);
    choose(b.dataset.id);
    reveal();
  });
  // On a phone the row shows one question at a time; this button lists all of them.
  const all = $("rail-all");
  const toggleAll = (open) => {
    list.classList.toggle("expanded", open);
    all.setAttribute("aria-expanded", String(open));
    all.textContent = open ? "Show one at a time" : `All ${state.manifest.questions.length} questions`;
    cue();
  };
  all.addEventListener("click", () => toggleAll(!list.classList.contains("expanded")));
  // On a phone the questions scroll sideways: fade the right edge while more lies past it.
  const cue = () => {
    const row = !list.classList.contains("expanded");
    list.classList.toggle("more-right", row && list.scrollLeft + list.clientWidth < list.scrollWidth - 4);
    list.classList.toggle("more-left", row && list.scrollLeft > 4);
  };
  list.addEventListener("scroll", cue, { passive: true });
  addEventListener("resize", cue);
  toggleAll(false);
}

// While the engine loads: show which question will answer first, and say the answer is on its way.
function preview(hash) {
  const qs = state.manifest.questions;
  const q = qs.find((x) => x.id === hash) || (hash && hash !== "" ? null : qs[0]);
  if (!q) return null;
  for (const b of document.querySelectorAll(".question-list button")) b.setAttribute("aria-current", String(b.dataset.id === q.id));
  $("answer-title").textContent = q.title;
  $("answer-note").textContent = q.note;
  $("sparql").value = q.sparql;
  $("result-meta").replaceChildren(el("span", { class: "running", text: "The answer appears when the graph has loaded…" }));
  return q;
}

// After a pick, bring the answer into view when it is off the screen: on a landscape phone the rail is taller
// than the screen, and the answer would change out of sight.
function reveal() {
  const top = $("answer").getBoundingClientRect().top;
  if (top >= 0 && top < innerHeight - 120) return;
  const smooth = !matchMedia("(prefers-reduced-motion: reduce)").matches;
  $("answer").scrollIntoView({ block: "start", behavior: smooth ? "smooth" : "auto" });
}

const ownNote = () => [
  "Any SELECT, ASK, CONSTRUCT or DESCRIBE query over the whole graph. Name a graph with ",
  el("code", { class: "nowrap", text: "GRAPH ?g" }),
  " to make each row traceable.",
];

// On a phone the questions are a row that scrolls sideways: bring the one shown into it.
function showPicked() {
  const list = $("question-list");
  const b = list.querySelector('button[aria-current="true"]');
  if (!b || list.scrollWidth <= list.clientWidth) return;
  const off = b.getBoundingClientRect().left - list.getBoundingClientRect().left;
  if (off < 0 || off + b.offsetWidth > list.clientWidth) list.scrollLeft += off;
  list.dispatchEvent(new Event("scroll"));
}

function choose(id, { push = true, text = null } = {}) {
  const q = state.manifest.questions.find((x) => x.id === id) || null;
  state.current = q;
  for (const b of document.querySelectorAll(".question-list button")) b.setAttribute("aria-current", String(b.dataset.id === id));
  showPicked();
  $("answer-title").textContent = q ? q.title : "Your own query";
  $("answer-note").replaceChildren(...(q ? [q.note] : ownNote()));
  const shown = $("sparql").value;
  $("sparql").value = q ? q.sparql : text !== null ? text : shown && !state.manifest.questions.some((x) => x.sparql === shown) ? shown : ownDefault();
  if (!q) {
    state.ownOpened = !$("query-box").open; // the box was opened for the reader's own query: a question closes it
    $("query-box").open = true;
  } else if (state.ownOpened) {
    $("query-box").open = false;
    state.ownOpened = false;
  }
  const address = q ? `#${q.id}` : "#own";
  if (push && location.hash !== address) history.pushState(null, "", address);
  state.titled = $("sparql").value;
  return run();
}

// Everything the graph says about one resource, in both directions, each statement with the graph it sits in.
const ABOUT = (iri) => `{ VALUES ?subject { <${iri}> } GRAPH ?g { ?subject ?property ?object } }
  UNION
  { VALUES ?object { <${iri}> } GRAPH ?g { ?subject ?property ?object } }`;
export function describeQuery(iri, offset = 0) {
  return `# Every statement about this resource, and every statement that points to it.
SELECT ?subject ?property ?object ?g WHERE {
  ${ABOUT(iri)}
}
ORDER BY ?property ?subject ?object${offset ? `\nOFFSET ${offset}` : ""}
LIMIT ${MAX_ROWS + 1}`; // one more than is shown, so the page can say when there are more
}

async function describe(iri, offset = 0) {
  state.current = null;
  for (const b of document.querySelectorAll(".question-list button")) b.setAttribute("aria-current", "false");
  $("answer-title").textContent = label(iri);
  $("answer-note").textContent = `Everything the graph says about ${iri}, and what points to it. Click a row for the file each statement came from.`;
  const query = describeQuery(iri, offset);
  $("sparql").value = query;
  state.titled = query;
  state.describing = query;
  state.page = { iri, offset, total: null }; // which 500 statements are shown, and of how many
  if (!state.stored) {
    try {
      const n = await ask(`SELECT (COUNT(*) AS ?n) WHERE { ${ABOUT(iri)} }`);
      if ($("sparql").value !== query) return; // the reader has moved on
      state.page.total = Number(n.rows[0][0].v);
    } catch {}
  }
  // The name first (one cheap lookup), so the title is final before the rows arrive and never changes under them.
  if (!state.stored) {
    try {
      const named = await ask(`PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
PREFIX skos: <http://www.w3.org/2004/02/skos/core#>
PREFIX dct: <http://purl.org/dc/terms/>
SELECT ?name WHERE { <${iri}> skos:prefLabel|dct:title|rdfs:label ?name } ORDER BY ?name LIMIT 1`);
      if ($("sparql").value !== query) return; // the reader has moved on
      if (named.rows && named.rows[0] && named.rows[0][0]) $("answer-title").textContent = `${named.rows[0][0].v} · ${label(iri)}`;
    } catch {}
  }
  run();
}

// The address says what to show: a question (#cofinanciers-east-africa), the box (#own) or a resource
// (#describe=<IRI>). Links inside answers only change the address.
export function parseHash(raw) {
  let hash = "";
  try {
    hash = decodeURIComponent(raw.replace(/^#/, ""));
  } catch {
    return { id: "", row: 0, bad: true }; // a malformed address: the first question, and a word about it
  }
  const m = /^(.*)\/row=(\d+)$/.exec(hash);
  return m ? { id: m[1], row: Number(m[2]) } : { id: hash, row: 0 };
}

function route({ push = true } = {}) {
  const { id: hash, row, bad } = parseHash(location.hash);

  if (hash.startsWith("describe=")) {
    const iri = hash.slice("describe=".length);
    if (IRI.test(iri)) return describe(iri);
  }
  // A query of the reader's own, carried in the address so it can be sent, bookmarked or reloaded.
  if (hash.startsWith("own=") && !bad) return choose("own", { push, text: hash.slice("own=".length) });
  const qs = state.manifest.questions;
  const known = qs.some((q) => q.id === hash) || hash === "own";
  const shown = choose(known ? hash : qs[0].id, { push });
  if ((!known && hash) || bad) {
    // A link to a question this build does not have: say so, and show the address of the one shown instead.
    history.replaceState(history.state, "", `#${qs[0].id}`);
    $("answer-note").prepend(el("strong", { class: "moved", text: "No question at this address, so here is the first one. " }));
  }
  if (known && row > 0) {
    shown.then(() => {
      const n = state.result ? Math.min(state.result.rows.length, MAX_ROWS) : 0;
      if (row > n) {
        history.replaceState(history.state, "", `#${hash}`);
        $("answer-note").prepend(el("strong", { class: "moved", text: `This answer has no row ${row}. ` }));
        return;
      }
      $("table-wrap").classList.remove("collapsed"); // a phone shows every card, so the row is on the page
      $("table-wrap").querySelector(".show-all")?.remove();
      selectRow(row - 1);
      // At once, not smoothly: a smooth scroll on load gives way to the browser's own scroll restoration. Under a
      // sheet the row goes to the top, beside a side trace to the middle.
      const sheet = matchMedia("(max-width: 70rem)").matches;
      document.querySelector(`#table-wrap tbody tr[data-row="${row - 1}"]`)?.scrollIntoView({ block: sheet ? "start" : "center" });
    });
  }
  return shown;
}

function ownDefault() {
  return `PREFIX kgl: <${BASE}ont#>
PREFIX dct: <http://purl.org/dc/terms/>

SELECT ?project ?title ?g WHERE {
  GRAPH ?g { ?project a kgl:Project ; dct:title ?title }
  FILTER(CONTAINS(LCASE(?title), "solar"))
}
ORDER BY ?title
LIMIT 50`;
}

// The parser reports "error at 3:14: expected …": the lead sentence says where, in words. A prefix the query
// uses without a PREFIX line, and the page does not know, is the likelier cause: that is said instead.
function failureLead(message, sparql = "") {
  const unknown = undeclaredPrefixes(sparql).filter((n) => !PREFIXES.some(([p]) => p === `${n}:`));
  if (unknown.length) {
    const names = unknown.map((n) => `${n}:`).join(", ");
    return `The prefix ${names} is not declared. Add a line such as PREFIX ${unknown[0]}: <http://example.org/ns#> at the top.`;
  }
  const at = /^error at (\d+):(\d+)/.exec(message);
  return at ? `The query has a syntax error at line ${at[1]}, column ${at[2]}.` : "The engine could not run this query.";
}

let runToken = 0;
let runStarted = 0;
const STOP_AFTER_MS = 300;
let running = false; // a query of the reader's is in the engine

// Runs the query in the box. A newer run makes an older one's answer stale: it is dropped, never drawn.
async function run() {
  const token = ++runToken;
  const sparql = $("sparql").value;
  const question = state.current && sparql === state.current.sparql ? state.current : null;
  state.capped = sparql.trimEnd().endsWith(`LIMIT ${MAX_ROWS + 1}`);
  if (state.current && !question) {
    // The reader changed a question's query: what runs is theirs, and the title and the rail say so.
    $("answer-title").textContent = `Your own query, edited from "${state.current.title}"`;
    $("answer-note").replaceChildren(...ownNote());
    state.titled = sparql;
    for (const b of document.querySelectorAll(".question-list button")) b.setAttribute("aria-current", "false");
    state.current = null;
  } else if (!question && state.titled !== sparql) {
    // Not a question, not the resource the address names, not the edit just titled: the reader's own query.
    $("answer-title").textContent = "Your own query";
    $("answer-note").replaceChildren(...ownNote());
    state.titled = sparql;
  }
  if (state.describing !== sparql) state.describing = null;
  // The reader's own query: on a phone its editor comes before the answer, as it is what they came to use.
  $("answer").classList.toggle("own", !question && !state.describing);
  if (!question && !state.describing) {
    const address = sparql === ownDefault() ? "#own" : `#own=${encodeURIComponent(sparql)}`;
    if (location.hash !== address) history.replaceState(history.state, "", address);
  }
  const why = sparql.trim() ? refusal(sparql) : "The box is empty. Write a query, or pick a question above.";
  $("refusal").textContent = why;
  if (!state.keepTrace) closeTrace();
  state.result = null;
  $("table-wrap").replaceChildren();
  if (why) {
    $("result-meta").replaceChildren();
    return;
  }
  // A new question while a slow query still runs: the engine would answer it only after the old one, so stop
  // that. A query younger than STOP_AFTER_MS is left to finish (its answer is dropped): a double click or a
  // quick change of mind should not cost a restart.
  if (running && !state.stored && performance.now() - runStarted > STOP_AFTER_MS) stopEngine("you asked another question");
  runStarted = performance.now();
  const stop = el("button", { type: "button", class: "stop", text: "Stop" });
  stop.addEventListener("click", () => stopEngine("you stopped it"));
  $("result-meta").replaceChildren(el("span", { class: "running", text: "Running in your browser…" }), state.stored ? "" : stop);
  const limit = setTimeout(() => {
    if (token === runToken && running) stopEngine(`it ran for ${QUERY_LIMIT_S} s, the limit on this page`);
  }, QUERY_LIMIT_S * 1000);
  const button = $("run");
  button.disabled = true;
  running = true;
  try {
    if (!state.engineReady && !state.stored) showEarly(question); // the stored rows, while the engine loads
    // A prefix the page prints (kgl:, dct:, prov: …) and the query forgot to declare is declared for it, and said.
    const sent = question ? { text: sparql, added: [] } : withKnownPrefixes(sparql, PREFIXES);
    const result = state.stored && question ? storedAnswer(question) : await ask(sent.text);
    if (token !== runToken) return;
    if (result.refused) {
      $("refusal").textContent = result.refused;
      $("result-meta").replaceChildren();
      return;
    }
    // SELECT * of the reader's own: the columns in the order the pattern names them, not the engine's sort.
    const order = !question && result.vars ? starOrder(sparql, result.vars) : null;
    if (order) {
      const from = order.map((v) => result.vars.indexOf(v));
      result.vars = order;
      result.rows = result.rows.map((r) => from.map((i) => r[i]));
    }
    const meta = await metaFor(result, question);
    if (sent.added.length) {
      meta.push(el("span", { class: "from-note", text: `Declared for you: ${sent.added.map((n) => `PREFIX ${n}:`).join(", ")}, as the page writes ${sent.added.length === 1 ? "it" : "them"}.` }));
    }
    if (token !== runToken) return;
    state.result = result;
    state.selected = -1;
    renderTable(result);
    $("result-meta").replaceChildren(...meta);
    // Below the rows, so it costs the first screen nothing.
    if (result.kind !== "ask" && result.rows.length) $("table-wrap").append(el("p", { class: "download-line" }, csvButton(result, question)));
    // Until the reader has opened a trace once, say that a row opens one.
    if (!traced() && document.querySelector("#table-wrap tbody tr[tabindex]")) {
      const verb = matchMedia("(pointer: coarse)").matches ? "Tap" : "Click";
      $("result-meta").append(el("span", { class: "invite-hint", text: `${verb} a row to see the file it came from ↓` }));
    }
  } catch (e) {
    if (token !== runToken) return;
    $("result-meta").replaceChildren();
    $("table-wrap").replaceChildren(
      e instanceof Stopped
        ? el("p", { class: "empty", text: `Stopped, because ${e.message}. The engine starts again in about a second; a query that joins every quad with every other one never ends here.` })
        : state.stored
        ? el("p", { class: "empty", text: e.message })
        : el("div", { class: "failed", role: "alert" }, el("p", { text: failureLead(e.message, sparql) }), el("details", {}, el("summary", { text: "The parser's own words" }), el("pre", { text: e.message }))),
    );
    // A failure off the screen is no answer at all: bring its first line into view.
    const said = $("table-wrap").firstElementChild.getBoundingClientRect();
    if (said.top < 0 || said.top > innerHeight - 60) $("table-wrap").firstElementChild.scrollIntoView({ block: "center" });
  } finally {
    clearTimeout(limit);
    if (token === runToken) {
      button.disabled = false;
      running = false;
    }
  }
}

// A stored question's rows as the Python build wrote them, in the shape the engine's answers take.
function storedAnswer(question) {
  const a = state.stored.questions[question.id];
  return { kind: "select", vars: a.vars, rows: a.rows, ms: null, stored: true };
}

// Every row the engine returned, not only the 500 on screen, as SPARQL 1.1 CSV results: a header of the
// variable names, IRIs and literals as their bare values, an unbound cell empty, CRLF row ends.
export function toCsv(vars, rows) {
  const cell = (t) => {
    const v = !t ? "" : t.k === "BlankNode" ? `_:${t.v}` : String(t.v);
    return /[",\r\n]/.test(v) ? `"${v.replaceAll('"', '""')}"` : v;
  };
  return [vars.map((v) => cell({ v })), ...rows.map((r) => r.map(cell))].map((r) => r.join(",")).join("\r\n") + "\r\n";
}

function csvButton(result, question) {
  const b = el("button", { type: "button", class: "download", text: `Download CSV (${fmtInt.format(result.rows.length)} rows)` });
  b.addEventListener("click", () => {
    const a = el("a", { href: URL.createObjectURL(new Blob([toCsv(result.vars, result.rows)], { type: "text/csv;charset=utf-8" })), download: `${question ? question.id : "query"}.csv` });
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  });
  return b;
}

async function metaFor(result, question) {
  const parts = [];
  if (result.kind !== "ask") {
    const n = result.rows.length;
    const page = state.describing && state.page && state.page.total !== null ? state.page : null;
    const text = page && page.total > MAX_ROWS
      ? `rows ${fmtInt.format(page.offset + 1)}–${fmtInt.format(page.offset + Math.min(n, MAX_ROWS))} of ${fmtInt.format(page.total)}`
      : n > MAX_ROWS
      ? `first ${fmtInt.format(MAX_ROWS)} of ${state.capped ? `more than ${fmtInt.format(MAX_ROWS)}` : fmtInt.format(n)} rows`
      : `${fmtInt.format(n)} row${n === 1 ? "" : "s"}`;
    parts.push(el("span", { class: "num", text }));
  }
  if (!question && usesFrom($("sparql").value)) parts.push(el("span", { class: "from-note", text: FROM_NOTE }));
  parts.push(result.stored
    ? el("span", { class: "num", text: "stored by the Python build" })
    : el("span", { class: "num" }, el("span", { class: "computed-words", text: "computed in your browser in " }), fmtMs(result.ms)));
  if (question && result.kind === "select") {
    const mine = await digest(result.vars, result.rows);
    const same = mine === question.expected.sha256 && result.rows.length === question.expected.rows;
    if (result.stored) {
      parts.push(el("span", { class: `badge ${same ? "ok" : "bad"}`, "data-digest": mine }, same ? "✓ Matches the build's digest" : "✗ Does not match the build's digest"));
      return parts;
    }
    parts.push(
      el(
        "span",
        {
          class: `badge ${same ? "ok" : "bad"}`,
          "data-digest": mine,
          title: `SHA-256 of the canonical rows, computed here: ${mine}\nStored by the Python build (pyoxigraph): ${question.expected.sha256}`,
        },
        same ? "✓ Same answer as the Python build" : "✗ Differs from the Python build",
      ),
    );
    const m = document.querySelector(`[data-meta="${question.id}"]`);
    if (m) m.classList.toggle("ok", same);
  } else if (result.kind !== "ask") {
    parts.push(el("span", { class: "badge plain", text: "No stored answer to compare with" }));
  }
  return parts;
}

// ------------------------------------------------------------------ trace

// The build's stored answers and provenance, when the trace must come from them: the engine is off, or still
// loading while its stored rows are on screen.
function storedBook() {
  return state.stored || (!state.engineReady && state.early) || null;
}

function selectRow(i) {
  const result = state.result;
  if (!result) return;
  state.selected = i;
  for (const tr of document.querySelectorAll("#table-wrap tbody tr")) tr.classList.toggle("selected", Number(tr.dataset.row) === i);
  // A traced row of a question has its own address, which a reader can send or reload.
  if (state.current) history.replaceState(history.state, "", `#${state.current.id}/row=${i + 1}`);
  const row = result.rows[i];
  const tr = document.querySelector(`#table-wrap tbody tr[data-row="${i}"]`);
  const subjects = row.filter((t) => t && t.k === "NamedNode" && t.v.startsWith(`${BASE}id/project/`)).map((t) => t.v);
  // Open first, then scroll: opening hides the question rail and pads the page, which moves the row; a scroll
  // measured before that would leave the row under the table's sticky header.
  const opened = openTrace(graphsOf(row, result.vars), subjects);
  if (tr && window.matchMedia("(max-width: 70rem)").matches) tr.scrollIntoView({ block: "start", behavior: "smooth" });
  return opened;
}

// keepAddress: on popstate the address is already the one the browser moved to (it may name a new row), so leave it.
function closeTrace({ keepAddress = false } = {}) {
  if (!keepAddress && /\/row=\d+$/.test(location.hash)) history.replaceState(history.state, "", location.hash.replace(/\/row=\d+$/, ""));
  $("trace").hidden = true;
  document.querySelector(".layout").classList.remove("tracing");
}

async function openTrace(graphs, subjects) {
  const body = $("trace-body");
  try {
    await showTrace(body, graphs.filter((g) => IRI.test(g)), subjects);
  } catch (e) {
    body.replaceChildren(el("p", { class: "more", text: `The provenance of this row could not be read: ${e.message}` }));
  }
}

async function showTrace(body, graphs, subjects) {
  for (const hint of document.querySelectorAll(".invite-hint")) hint.remove();
  try {
    localStorage.setItem("kglab-traced", "1");
  } catch {}
  const opening = $("trace").hidden;
  $("trace").hidden = false;
  document.querySelector(".layout").classList.add("tracing");
  // On a phone the trace is a sheet over the answer: one history entry, so Back closes it and stays put.
  if (opening && getComputedStyle($("trace")).position === "fixed") history.pushState({ trace: true }, "", location.href);
  if (graphs.length === 0) {
    body.replaceChildren(el("p", { class: "more", text: "This row names no graph, so the page cannot trace it to a file." }));
    return;
  }
  body.replaceChildren(el("p", { class: "more", text: "Reading the provenance graph…" }));
  const shown = graphs.slice(0, 12);
  // The graphs the question reads for names and codes: no row cites them, but the answer rests on them (the
  // build checks that the answer is the same with only these and the cited graphs visible).
  const reads = ((state.current && state.current.reads) || []).filter((g) => !graphs.includes(g));
  const byGraph = new Map();
  const book = storedBook();
  if (book) {
    for (const g of [...shown, ...reads]) if (book.prov[g]) byGraph.set(g, book.prov[g]);
  } else {
    for (const [g, o] of await provenance([...shown, ...reads])) byGraph.set(g, o);
  }
  const card = (g) => {
    const p = byGraph.get(g);
    return p ? sourceCard(p) : el("section", { class: "source" }, el("h3", { text: shorten(g) }), el("p", { class: "more", text: "No provenance record names this graph." }));
  };
  const cards = shown.map(card);
  if (graphs.length > shown.length) cards.push(el("p", { class: "more", text: `…and ${graphs.length - shown.length} more files.` }));
  if (reads.length) {
    cards.push(
      el("h4", { class: "reads-h", text: "The question also reads" }),
      el("p", { class: "more", text: "Names and codes come from these graphs. No row cites them, but the answer rests on them: the build gets the same answer with only these and the row's graphs in view." }),
      ...reads.map(card),
    );
  }
  if (subjects.length > 0) cards.push(el("p", { class: "more" }, el("a", { href: linkFor(subjects[0]), text: `Everything the graph says about project ${label(subjects[0])} →` })));
  if (shown.length === 1 && subjects.length > 0) {
    const p = byGraph.get(shown[0]);
    cards.push(await factsCard(shown[0], subjects[0], p && p.file ? "file" : "graph"));
  }
  body.replaceChildren(...cards);
}

// The provenance of each graph: its kind, the activity that made it, and for a source file its URL, licence,
// SHA-256, size and retrieval time. kglab.site.PROV_QUERY is the same query, run by the build for the stored answers.
async function provenance(graphs) {
  const values = graphs.map((g) => `<${g}>`).join(" ");
  const res = await ask(`PREFIX prov: <http://www.w3.org/ns/prov#>
PREFIX dcat: <http://www.w3.org/ns/dcat#>
PREFIX dct: <http://purl.org/dc/terms/>
PREFIX kgl: <${BASE}ont#>
SELECT ?g ?kind ?file ?url ?licence ?sha ?bytes ?when ?activity WHERE {
  VALUES ?g { ${values} }
  GRAPH <${PROV_GRAPH}> {
    ?g a ?kind .
    OPTIONAL { ?g prov:wasGeneratedBy ?activity }
    OPTIONAL {
      ?g prov:wasDerivedFrom ?file .
      ?file dcat:downloadURL ?url ; dct:license ?licence ; kgl:sha256 ?sha ;
            dcat:byteSize ?bytes ; prov:generatedAtTime ?when .
    }
  }
}`);
  const out = new Map();
  for (const r of res.rows) {
    const o = Object.fromEntries(res.vars.map((v, j) => [v, r[j] && r[j].v]));
    out.set(o.g, o);
  }
  return out;
}

function sourceCard(p) {
  const name = p.file ? decodeURIComponent(p.file.split("/").pop()) : shorten(p.g);
  if (!p.file) {
    const file = schemaFile(p.g);
    const commit = (state.manifest.build && state.manifest.build.commit) || "main";
    return el(
      "section",
      { class: "source" },
      el("h3", { text: shorten(p.g) }),
      el(
        "dl",
        {},
        el("dt", { text: "Kind" }),
        el("dd", { text: shorten(p.kind) }),
        el("dt", { text: "Made by" }),
        el("dd", { text: p.activity ? shorten(p.activity) : file ? "the lab, by hand" : "—" }),
        file ? [el("dt", { text: "File" }), el("dd", {}, el("a", { href: `${REPO}/blob/${commit}/${file}`, text: file }))] : null,
      ),
    );
  }
  const lic = LICENCES[p.licence] || p.licence;
  return el(
    "section",
    { class: "source" },
    el("h3", { text: name }),
    el(
      "dl",
      {},
      el("dt", { text: "Published at" }),
      el("dd", {}, el("a", { href: p.url, rel: "noopener noreferrer", target: "_blank" }, new URL(p.url).host)),
      el("dt", { text: "Licence" }),
      el("dd", {}, el("a", { class: "licence", href: p.licence, rel: "noopener noreferrer", target: "_blank" }, lic)),
      el("dt", { text: "SHA-256" }),
      el("dd", { class: "sha hash", text: p.sha }),
      el("dt", { text: "Size" }),
      el("dd", { class: "num", text: fmtBytes(Number(p.bytes)) }),
      el("dt", { text: "Retrieved" }),
      el("dd", { class: "num", text: p.when.replace("T", " ").replace("Z", " UTC") }),
      el("dt", { text: "Graph" }),
      el("dd", { class: "sha", text: shorten(p.g) }),
    ),
    checkIt(p),
  );
}

// The reader need not trust this page: each command fetches the file from its publisher and hashes it.
function copyButton(text) {
  const copy = el("button", { type: "button", class: "copy", text: "Copy" });
  copy.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(text);
      copy.textContent = "Copied";
    } catch {
      copy.textContent = "Select and copy";
    }
    setTimeout(() => (copy.textContent = "Copy"), 1600);
  });
  return copy;
}

function checkIt(p) {
  const day = p.when.slice(0, 10);
  if (new URL(p.url).search) {
    // An API response changes whenever the publisher updates a project: a fresh fetch rarely hashes the same.
    return el(
      "details",
      { class: "check-it" },
      el("summary", { text: "Check it yourself" }),
      el("p", { text: `This is a live API response, not a fixed file. The publisher updates it, so a fresh fetch usually hashes differently. The SHA-256 above names the bytes the build read on ${day}.` }),
    );
  }
  const shells = [
    ["macOS, Linux", `curl -sL '${p.url.replaceAll("'", "'\\''")}' | shasum -a 256`],
    ["Windows PowerShell", `(Get-FileHash -Algorithm SHA256 -InputStream (Invoke-WebRequest -UseBasicParsing -Uri '${p.url.replaceAll("'", "''")}').RawContentStream).Hash.ToLower()`],
  ];
  return el(
    "details",
    { class: "check-it" },
    el("summary", { text: "Check it yourself" }),
    el("p", {}, `Fetch the file from its publisher and hash it. If the publisher still serves the bytes it served on ${day}, you get `, el("code", { class: "sha", text: `${p.sha.slice(0, 8)}…${p.sha.slice(-8)}` }), ", the SHA-256 above."),
    ...shells.map(([shell, command]) => el("div", { class: "command", "data-shell": shell }, el("span", { class: "shell", text: shell }), el("code", { text: command }), copyButton(command))),
  );
}

async function factsCard(graph, subject, what = "file") {
  if (storedBook()) return el("p", { class: "more", text: `What this ${what} says about the project needs the query engine${state.stored ? "" : ", which is still loading"}.` });
  const res = await ask(`SELECT ?p ?o WHERE { GRAPH <${graph}> { <${subject}> ?p ?o } } ORDER BY ?p ?o LIMIT 40`);
  const rows = res.rows.map((r) => el("tr", {}, el("td", { text: shorten(r[0].v) }), el("td", { text: r[1].k === "NamedNode" ? shorten(r[1].v) : r[1].v })));
  return el(
    "div",
    { class: "facts" },
    el("h4", { text: `What this ${what} says about project ${label(subject)}` }),
    el("table", {}, el("tbody", {}, rows)),
    res.rows.length === 40 ? el("p", { class: "more", text: "First 40 facts." }) : null,
  );
}

// ------------------------------------------------------------------ start

// "Not complete": the scope the build read from config/scope.toml, and its project count from the build report.
function showScope(scope) {
  if (!scope || !scope.projects) return;
  const list = (xs) => (xs.length < 2 ? xs.join("") : `${xs.slice(0, -1).join(", ")} and ${xs.at(-1)}`);
  const sectors = list(scope.sectors.map((s, i) => (i ? s.charAt(0).toLowerCase() + s.slice(1) : s)));
  $("scope-text").textContent =
    `The graph holds ${fmtInt.format(scope.projects)} projects approved or started in ${scope.from_year} or later, ` +
    `in ${fmtInt.format(scope.countries)} countries of ${list(scope.regions)}, ` +
    `in ${fmtInt.format(scope.sectors.length)} groups of sectors: ${sectors}.`;
}

async function main() {
  const res = await fetch("manifest.json");
  if (!res.ok) throw new Error(`manifest.json: HTTP ${res.status}`);
  const manifest = await res.json();
  state.manifest = manifest;
  const commit = manifest.build && manifest.build.commit;
  if (commit) $("built-from").replaceChildren(" Built from commit ", el("a", { href: `${REPO}/commit/${commit}`, text: commit.slice(0, 7) }), ".");
  for (const n of document.querySelectorAll('[data-stat="files"]')) n.textContent = fmtInt.format(manifest.graph.files);
  showScope(manifest.scope);
  renderQuestions();
  const first = preview(parseHash(location.hash).id);
  // On a phone, a button back to the questions while they are out of view.
  const up = $("to-questions");
  up.addEventListener("click", () => {
    const b = document.querySelector('.question-list button[aria-current="true"]') || document.querySelector(".question-list button");
    $("question-list").scrollIntoView({ block: "center" });
    b.focus({ preventScroll: true });
  });
  let away = false;
  let lastY = scrollY;
  new IntersectionObserver(([e]) => {
    away = !e.isIntersecting && e.boundingClientRect.top < 0;
    if (!away) up.classList.remove("show");
  }).observe($("question-list"));
  addEventListener("scroll", () => {
    if (Math.abs(scrollY - lastY) < 8) return;
    up.classList.toggle("show", away && scrollY < lastY);
    lastY = scrollY;
  }, { passive: true });
  // On a phone the note shows two lines; a tap shows the rest.
  $("answer-note").addEventListener("click", () => $("answer-note").classList.toggle("open"));
  $("run").addEventListener("click", run);
  $("sparql").addEventListener("keydown", (e) => {
    if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) {
      e.preventDefault();
      $("run").click();
    }
  });
  $("write-own").addEventListener("click", () => {
    choose("own");
    // On a phone the editor heads the answer: bring it to the top of the screen, so Run is in reach.
    if (matchMedia("(max-width: 40rem)").matches) $("answer").scrollIntoView({ block: "start" });
    else reveal();
  });
  $("trace-close").addEventListener("click", () => (history.state && history.state.trace ? history.back() : closeTrace()));
  window.addEventListener("popstate", () => {
    if ($("trace").hidden || (history.state && history.state.trace)) return;
    // Back from the phone's sheet returns to the address of the row that is open: the row goes from it. An
    // address typed into the tab (another row, another question) is kept for the router, which reads it next.
    const open = state.current && `#${state.current.id}/row=${state.selected + 1}`;
    closeTrace({ keepAddress: location.hash !== open });
  });
  $("trace").addEventListener("keydown", (e) => {
    if ((e.key !== "ArrowDown" && e.key !== "ArrowUp") || !state.result || state.selected < 0) return;
    const next = state.selected + (e.key === "ArrowDown" ? 1 : -1);
    if (next < 0 || next >= Math.min(state.result.rows.length, MAX_ROWS)) return;
    e.preventDefault();
    selectRow(next);
  });
  document.addEventListener("keydown", (e) => {
    if (e.key !== "Escape" || $("trace").hidden) return;
    const back = $("trace").contains(document.activeElement);
    const toRow = () => back && document.querySelector(`#table-wrap tbody tr[data-row="${state.selected}"]`)?.focus();
    if (history.state && history.state.trace) {
      // The sheet's own history entry goes with it; the popstate handler closes it, then focus returns.
      addEventListener("popstate", toRow, { once: true });
      history.back();
      return;
    }
    closeTrace();
    toRow();
  });

  const engine = $("engine");
  const asked = new URLSearchParams(location.search).has("precomputed");
  if (asked || typeof WebAssembly !== "object") {
    await useStored(manifest, asked ? "you asked for them" : "this browser has no WebAssembly", asked);
    return;
  }
  // The stored answers come in beside the engine and fill the wait: a slow link shows an answer in seconds.
  loadStored(manifest).then(
    (stored) => {
      state.early = stored;
      showEarly(first);
    },
    () => {},
  );
  try {
    const r = await startEngine(manifest);
    state.engineReady = true;
    showReady(r);
    state.keepTrace = !$("trace").hidden; // a trace opened from the stored rows stays open
    window.__explorer = { ready: true, quads: r.quads, ms: r.ms, wall: r.wall, heap: r.heap, bytes: r.bytes, spare: () => Boolean(spare && spare.loaded) };
  } catch (e) {
    if (worker) worker.terminate();
    await useStored(manifest, `the query engine could not start (${e.message})`, false);
    return;
  }
  await route({ push: false });
  state.keepTrace = false;
  window.addEventListener("hashchange", () => route({ push: false }));
}

// Without the engine the page still answers the stored questions: from answers.json, which the build wrote and
// pinned by SHA-256 in the manifest. Each answer is still hashed here and compared with the build's digest, and
// a row still traces to its file, licence and SHA-256. Only new queries need the engine.
// The build's stored answers, checked against their SHA-256 in the manifest (fetched once, shared).
let storedOnce = null;
function loadStored(manifest) {
  storedOnce ||= (async () => {
    const p = manifest.precomputed;
    const res = await fetch(p.path);
    if (!res.ok) throw new Error(`${p.path}: HTTP ${res.status}`);
    const bytes = new Uint8Array(await res.arrayBuffer());
    const buf = await crypto.subtle.digest("SHA-256", bytes);
    const sha = [...new Uint8Array(buf)].map((b) => b.toString(16).padStart(2, "0")).join("");
    if (sha !== p.sha256) throw new Error("the stored answers do not match their SHA-256 in the manifest");
    return JSON.parse(new TextDecoder().decode(bytes));
  })();
  return storedOnce;
}

// While the engine loads, the question on screen shows the build's stored rows at once, said to be stored. They
// are replaced by the engine's own answer, with its check against the build's digest, as soon as it is ready.
function showEarly(question) {
  const early = state.early && question && state.early.questions[question.id];
  if (!early || state.engineReady || state.current !== question && $("answer-title").textContent !== question.title) return;
  state.current = question; // its rows trace, and a traced row gets the question's address
  state.result = { kind: "select", vars: early.vars, rows: early.rows, stored: true };
  state.selected = -1;
  renderTable(state.result);
  const n = early.rows.length;
  $("result-meta").replaceChildren(
    el("span", { class: "num", text: `${fmtInt.format(n)} row${n === 1 ? "" : "s"}` }),
    el("span", { class: "num", text: "stored by the Python build" }),
    el("span", { class: "running", text: "Your browser checks it against the build's digest once the engine has loaded…" }),
  );
}

async function useStored(manifest, why, asked) {
  const engine = $("engine");
  try {
    state.stored = await loadStored(manifest);
  } catch (e) {
    engine.classList.add("failed");
    $("engine-text").textContent = `The graph could not be loaded, and neither could the stored answers: ${e.message}`;
    window.__explorer = { ready: false, error: e.message };
    return;
  }
  engine.classList.add("stored");
  $("engine-fill").style.width = "100%";
  $("engine-text").replaceChildren(
    `Showing the answers the Python build stored, because ${why}. This page checks each one against the build's digest. Every row still traces to its file; only your own queries need the engine.`,
    asked ? " " : "",
    asked ? el("a", { href: location.pathname + location.hash, text: "Load the engine" }) : "",
  );
  window.__explorer = { ready: true, mode: "stored", why };
  route({ push: false });
  window.addEventListener("hashchange", () => route({ push: false }));
}

// A page that cannot start says so where the reader looks, not only in the console.
main().catch((e) => {
  $("engine").classList.add("failed");
  $("engine-text").textContent = `The page could not start: ${e.message}. Reload it; if that does not help, the site may be updating.`;
  window.__explorer = { ready: false, error: e.message };
});
