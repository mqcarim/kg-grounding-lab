// The explorer page: questions on the left, the answer in the middle, the trace on the right. The graph itself
// lives in worker.js; this file only asks it questions and draws what comes back.
import { digest } from "./canon.js";
import { refusal } from "./sparql.js";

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
const fmtDec = new Intl.NumberFormat("en-GB", { maximumFractionDigits: 2 });
// A number too large for a double, written from its own digits so none is lost (two decimals at most; the cell's
// title holds the exact value).
function groupDigits(text) {
  const m = /^([+-]?)(\d+)(?:\.(\d+))?/.exec(text.trim());
  if (!m) return text;
  const int = m[2].replace(/^0+(?=\d)/, "").replace(/\B(?=(\d{3})+(?!\d))/g, ",");
  const frac = (m[3] || "").slice(0, 2).replace(/0+$/, "");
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

function startEngine(manifest) {
  return new Promise((resolve, reject) => {
    worker = new Worker(new URL("./worker.js", import.meta.url), { type: "module" });
    const t0 = performance.now();
    worker.onmessage = ({ data }) => {
      if (data.type === "progress") return showProgress(data);
      if (data.type === "ready") return resolve({ ...data, wall: performance.now() - t0 });
      const waiting = pending.get(data.id);
      if (waiting) {
        pending.delete(data.id);
        if (data.type === "error") waiting.reject(new Error(data.message));
        else waiting.resolve(data);
      } else if (data.type === "error") reject(new Error(data.message));
    };
    worker.onerror = (e) => reject(new Error(e.message || "the query engine could not start"));
    worker.postMessage({ type: "open", graph: manifest.graph.path, sha256: manifest.graph.sha256 });
  });
}

// One engine runs one query at a time and cannot be interrupted, so stopping a query means ending the engine and
// starting a new one: about a second, as the graph comes from the browser's cache.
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
    ` · ${fmtBytes(r.bytes)} downloaded · ${fmtBytes(r.heap)} of engine memory (WebAssembly) · SHA-256 checked`,
  );
}

function showProgress({ phase, loaded, total }) {
  const fill = $("engine-fill");
  const text = $("engine-text");
  if (phase === "download") {
    const share = total ? loaded / total : 0;
    fill.style.width = `${Math.round(10 + share * 60)}%`;
    text.textContent = `Downloading the graph: ${fmtBytes(loaded)}${total ? ` of ${fmtBytes(total)}` : ""} (gzip)…`;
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
  capped: false, // the query asked for one row more than is shown: a full table means there are more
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
    const shown = !Number.isFinite(n) ? term.v : Math.abs(n) >= 2 ** 53 ? groupDigits(term.v) : Number.isInteger(n) ? fmtInt.format(n) : fmtDec.format(n);
    return el("td", { class: "num", title: term.v }, shown);
  }
  if (varName === "graphs") {
    const n = term.v.split(" ").filter(Boolean).length;
    return el("td", { class: "num", title: term.v }, `${fmtInt.format(n)} file${n === 1 ? "" : "s"}`);
  }
  const td = el("td", {}, term.v);
  if (term.l && !term.l.startsWith("en")) td.append(el("span", { class: "lang", text: term.l }));
  return td;
}

function renderTable(result) {
  const wrap = $("table-wrap");
  wrap.replaceChildren();
  if (result.kind === "ask") {
    wrap.append(el("p", { class: "empty", text: result.value ? "Yes: the pattern matches." : "No: the pattern does not match." }));
    return;
  }
  if (result.rows.length === 0) {
    wrap.append(el("p", { class: "empty", text: "No rows. The graph has nothing that matches this pattern." }));
    return;
  }
  const hidden = new Set(traceColumns(result.vars).map(([, i]) => i));
  const traceable = hidden.size > 0;
  const shown = result.vars.map((v, i) => [v, i]).filter(([, i]) => !hidden.has(i));
  const head = el(
    "tr",
    {},
    shown.map(([v]) => el("th", { scope: "col", text: v })),
    traceable ? el("th", { scope: "col", class: "trace-head", text: "source" }) : null,
  );
  const body = el("tbody");
  result.rows.slice(0, MAX_ROWS).forEach((row, i) => {
    const tr = el(
      "tr",
      { "data-row": String(i), tabindex: traceable ? "0" : null, "aria-selected": "false" },
      shown.map(([v, j]) => cellFor(row[j], v)),
      traceable ? el("td", { class: "trace-cell" }, ...sourceHint(row, result.vars)) : null,
    );
    body.append(tr);
  });
  if (traceable) {
    body.addEventListener("click", (e) => {
      if (e.target.closest("a")) return; // a link goes where it says; the row's trace is the rest of the row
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
  wrap.append(el("table", {}, el("thead", {}, head), body));
  if (result.rows.length > MAX_ROWS) {
    const more = state.capped ? "more than " + fmtInt.format(MAX_ROWS) : fmtInt.format(result.rows.length);
    wrap.append(el("p", { class: "truncated", text: `Showing the first ${fmtInt.format(MAX_ROWS)} of ${more} rows.` }));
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
  if (graphs.length === 1) {
    const parts = label(graphs[0]).split(" / ");
    const publisher = parts[0] === "iati" ? parts[1] : parts[0];
    return [el("span", { class: "hint", text: `${publisher} · ${parts[parts.length - 1]} ` }), el("span", { class: "arrow", text: "→" })];
  }
  return [el("span", { class: "hint", text: `${fmtInt.format(graphs.length)} files ` }), el("span", { class: "arrow", text: "→" })];
}

function graphsOf(row, vars) {
  const graphs = new Set();
  for (const [v, j] of traceColumns(vars)) {
    const t = row[j];
    if (!t) continue;
    if (v === "g" && t.k === "NamedNode") graphs.add(t.v);
    if (v === "graphs") for (const g of t.v.split(" ")) if (g) graphs.add(g);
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
    choose(b.dataset.id);
    reveal();
  });
  // On a phone the questions scroll sideways: fade the right edge while more lies past it.
  const cue = () => list.classList.toggle("more-right", list.scrollLeft + list.clientWidth < list.scrollWidth - 4);
  list.addEventListener("scroll", cue, { passive: true });
  addEventListener("resize", cue);
  cue();
}

// While the engine loads: show which question will answer first, and say the answer is on its way.
function preview(hash) {
  const qs = state.manifest.questions;
  const q = qs.find((x) => x.id === hash) || (hash && hash !== "" ? null : qs[0]);
  if (!q) return;
  for (const b of document.querySelectorAll(".question-list button")) b.setAttribute("aria-current", String(b.dataset.id === q.id));
  $("answer-title").textContent = q.title;
  $("answer-note").textContent = q.note;
  $("sparql").value = q.sparql;
  $("result-meta").replaceChildren(el("span", { class: "running", text: "The answer appears when the graph has loaded…" }));
}

// After a pick, bring the answer into view when it is off the screen: on a landscape phone the rail is taller
// than the screen, and the answer would change out of sight.
function reveal() {
  const top = $("answer").getBoundingClientRect().top;
  if (top >= 0 && top < innerHeight - 120) return;
  const smooth = !matchMedia("(prefers-reduced-motion: reduce)").matches;
  $("answer").scrollIntoView({ block: "start", behavior: smooth ? "smooth" : "auto" });
}

function choose(id, { push = true } = {}) {
  const q = state.manifest.questions.find((x) => x.id === id) || null;
  state.current = q;
  for (const b of document.querySelectorAll(".question-list button")) b.setAttribute("aria-current", String(b.dataset.id === id));
  $("answer-title").textContent = q ? q.title : "Your own query";
  $("answer-note").textContent = q ? q.note : "Any SELECT, ASK, CONSTRUCT or DESCRIBE query over the whole graph. Name a graph with GRAPH ?g to make each row traceable.";
  const shown = $("sparql").value;
  $("sparql").value = q ? q.sparql : shown && !state.manifest.questions.some((x) => x.sparql === shown) ? shown : ownDefault();
  if (!q) $("query-box").open = true;
  const address = q ? `#${q.id}` : "#own";
  if (push && location.hash !== address) history.pushState(null, "", address);
  run();
}

// Everything the graph says about one resource, in both directions, each statement with the graph it sits in.
export function describeQuery(iri) {
  return `# Every statement about this resource, and every statement that points to it.
SELECT ?subject ?property ?object ?g WHERE {
  { VALUES ?subject { <${iri}> } GRAPH ?g { ?subject ?property ?object } }
  UNION
  { VALUES ?object { <${iri}> } GRAPH ?g { ?subject ?property ?object } }
}
ORDER BY ?property ?subject ?object
LIMIT ${MAX_ROWS + 1}`; // one more than is shown, so the page can say when there are more
}

async function describe(iri) {
  state.current = null;
  for (const b of document.querySelectorAll(".question-list button")) b.setAttribute("aria-current", "false");
  $("answer-title").textContent = label(iri);
  $("answer-note").textContent = `Everything the graph says about ${iri}, and what points to it. Click a row for the file each statement came from.`;
  const query = describeQuery(iri);
  $("sparql").value = query;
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
function route({ push = true } = {}) {
  let hash = "";
  try {
    hash = decodeURIComponent(location.hash.slice(1));
  } catch {} // a malformed address: show the first question

  if (hash.startsWith("describe=")) {
    const iri = hash.slice("describe=".length);
    if (IRI.test(iri)) return describe(iri);
  }
  const qs = state.manifest.questions;
  return choose(qs.some((q) => q.id === hash) || hash === "own" ? hash : qs[0].id, { push });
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

let runToken = 0;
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
    for (const b of document.querySelectorAll(".question-list button")) b.setAttribute("aria-current", "false");
    state.current = null;
  }
  const why = refusal(sparql);
  $("refusal").textContent = why;
  closeTrace();
  state.result = null;
  $("table-wrap").replaceChildren();
  if (why) {
    $("result-meta").replaceChildren();
    return;
  }
  // A new question while a query still runs: the engine would answer it only after the old one, so stop that.
  if (running && !state.stored) stopEngine("you asked another question");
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
    const result = state.stored && question ? storedAnswer(question) : await ask(sparql);
    if (token !== runToken) return;
    if (result.refused) {
      $("refusal").textContent = result.refused;
      $("result-meta").replaceChildren();
      return;
    }
    const meta = await metaFor(result, question);
    if (token !== runToken) return;
    state.result = result;
    state.selected = -1;
    renderTable(result);
    $("result-meta").replaceChildren(...meta);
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
        : el("div", { class: "failed", role: "alert" }, el("p", { text: "The engine could not run this query." }), el("pre", { text: e.message })),
    );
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

async function metaFor(result, question) {
  const parts = [];
  if (result.kind !== "ask") parts.push(el("span", { class: "num", text: `${fmtInt.format(result.rows.length)} row${result.rows.length === 1 ? "" : "s"}` }));
  parts.push(el("span", { class: "num", text: result.stored ? "stored by the Python build" : `computed in your browser in ${fmtMs(result.ms)}` }));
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

function selectRow(i) {
  const result = state.result;
  if (!result) return;
  state.selected = i;
  for (const tr of document.querySelectorAll("#table-wrap tbody tr")) tr.setAttribute("aria-selected", String(Number(tr.dataset.row) === i));
  const row = result.rows[i];
  const tr = document.querySelector(`#table-wrap tbody tr[data-row="${i}"]`);
  if (tr && window.matchMedia("(max-width: 70rem)").matches) tr.scrollIntoView({ block: "start", behavior: "smooth" });
  const subjects = row.filter((t) => t && t.k === "NamedNode" && t.v.startsWith(`${BASE}id/project/`)).map((t) => t.v);
  openTrace(graphsOf(row, result.vars), subjects);
}

function closeTrace() {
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
  $("trace").hidden = false;
  document.querySelector(".layout").classList.add("tracing");
  if (graphs.length === 0) {
    body.replaceChildren(el("p", { class: "more", text: "This row names no graph, so the page cannot trace it to a file." }));
    return;
  }
  body.replaceChildren(el("p", { class: "more", text: "Reading the provenance graph…" }));
  const shown = graphs.slice(0, 12);
  const byGraph = new Map();
  if (state.stored) {
    for (const g of shown) if (state.stored.prov[g]) byGraph.set(g, state.stored.prov[g]);
  } else {
    for (const [g, o] of await provenance(shown)) byGraph.set(g, o);
  }
  const cards = [];
  for (const g of shown) {
    const p = byGraph.get(g);
    cards.push(p ? sourceCard(p) : el("section", { class: "source" }, el("h3", { text: shorten(g) }), el("p", { class: "more", text: "No provenance record names this graph." })));
  }
  if (graphs.length > shown.length) cards.push(el("p", { class: "more", text: `…and ${graphs.length - shown.length} more files.` }));
  if (shown.length === 1 && subjects.length > 0) cards.push(await factsCard(shown[0], subjects[0]));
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
    return el(
      "section",
      { class: "source" },
      el("h3", { text: shorten(p.g) }),
      el("dl", {}, el("dt", { text: "Kind" }), el("dd", { text: shorten(p.kind) }), el("dt", { text: "Made by" }), el("dd", { text: p.activity ? shorten(p.activity) : "—" })),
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

async function factsCard(graph, subject) {
  if (state.stored) return el("p", { class: "more", text: "What this file says about the project needs the query engine." });
  const res = await ask(`SELECT ?p ?o WHERE { GRAPH <${graph}> { <${subject}> ?p ?o } } ORDER BY ?p ?o LIMIT 40`);
  const rows = res.rows.map((r) => el("tr", {}, el("td", { text: shorten(r[0].v) }), el("td", { text: r[1].k === "NamedNode" ? shorten(r[1].v) : r[1].v })));
  return el(
    "div",
    { class: "facts" },
    el("h4", { text: `What this file says about project ${label(subject)}` }),
    el("table", {}, el("tbody", {}, rows)),
    res.rows.length === 40 ? el("p", { class: "more", text: "First 40 facts." }) : null,
  );
}

// ------------------------------------------------------------------ theme

function setupTheme() {
  const root = document.documentElement;
  const b = $("theme");
  const apply = (t) => {
    root.dataset.theme = t;
    b.textContent = t === "library" ? "Paper" : "Library";
    b.setAttribute("aria-pressed", String(t === "paper"));
  };
  let saved = null;
  try {
    saved = localStorage.getItem("kglab-theme");
  } catch {}
  apply(saved === "paper" ? "paper" : "library");
  b.addEventListener("click", () => {
    const t = root.dataset.theme === "library" ? "paper" : "library";
    apply(t);
    try {
      localStorage.setItem("kglab-theme", t);
    } catch {}
  });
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
  setupTheme();
  const res = await fetch("manifest.json");
  if (!res.ok) throw new Error(`manifest.json: HTTP ${res.status}`);
  const manifest = await res.json();
  state.manifest = manifest;
  for (const n of document.querySelectorAll('[data-stat="files"]')) n.textContent = fmtInt.format(manifest.graph.files);
  showScope(manifest.scope);
  renderQuestions();
  try {
    preview(decodeURIComponent(location.hash.slice(1)));
  } catch {
    preview("");
  }
  $("run").addEventListener("click", run);
  $("sparql").addEventListener("keydown", (e) => {
    if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) {
      e.preventDefault();
      $("run").click();
    }
  });
  $("write-own").addEventListener("click", () => {
    choose("own");
    reveal();
  });
  $("trace-close").addEventListener("click", closeTrace);
  document.addEventListener("keydown", (e) => {
    if (e.key !== "Escape" || $("trace").hidden) return;
    const back = $("trace").contains(document.activeElement);
    closeTrace();
    if (back) document.querySelector(`#table-wrap tbody tr[data-row="${state.selected}"]`)?.focus();
  });

  const engine = $("engine");
  const asked = new URLSearchParams(location.search).has("precomputed");
  if (asked || typeof WebAssembly !== "object") {
    await useStored(manifest, asked ? "you asked for them" : "this browser has no WebAssembly", asked);
    return;
  }
  try {
    const r = await startEngine(manifest);
    showReady(r);
    window.__explorer = { ready: true, quads: r.quads, ms: r.ms, wall: r.wall, heap: r.heap, bytes: r.bytes };
  } catch (e) {
    if (worker) worker.terminate();
    await useStored(manifest, `the query engine could not start (${e.message})`, false);
    return;
  }
  route({ push: false });
  window.addEventListener("hashchange", () => route({ push: false }));
}

// Without the engine the page still answers the stored questions: from answers.json, which the build wrote and
// pinned by SHA-256 in the manifest. Each answer is still hashed here and compared with the build's digest, and
// a row still traces to its file, licence and SHA-256. Only new queries need the engine.
async function useStored(manifest, why, asked) {
  const engine = $("engine");
  try {
    const p = manifest.precomputed;
    const bytes = new Uint8Array(await (await fetch(p.path)).arrayBuffer());
    const buf = await crypto.subtle.digest("SHA-256", bytes);
    const sha = [...new Uint8Array(buf)].map((b) => b.toString(16).padStart(2, "0")).join("");
    if (sha !== p.sha256) throw new Error("the stored answers do not match their SHA-256 in the manifest");
    state.stored = JSON.parse(new TextDecoder().decode(bytes));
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
