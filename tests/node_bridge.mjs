// A long-lived Node process for the parity tests: one JSON request per line on stdin, one JSON answer per line
// on stdout. It imports the explorer's own modules (site/src), so the tests run the code the page runs.
import { createInterface } from "node:readline";
import { pathToFileURL } from "node:url";
import { join } from "node:path";

const src = process.argv[2];
const load = (name) => import(pathToFileURL(join(src, name)).href);
const sparql = await load("sparql.js");
const terms = await load("terms.js");
const canon = await load("canon.js");

// The page's engine: the pinned web.js and web_bg.wasm (argv[3] is their folder), loaded once on first use.
// engineAnswer repeats the worker's SELECT path: SPARQL JSON results, terms.fromJson, canon.digest.
let engine = null;
async function store(nquads) {
  if (!engine) {
    const { readFileSync } = await import("node:fs");
    const dir = process.argv[3];
    engine = await import(pathToFileURL(join(dir, "web.js")).href);
    engine.initSync({ module: readFileSync(join(dir, "web_bg.wasm")) });
  }
  const s = new engine.Store();
  s.load(nquads, { format: "application/n-quads", no_transaction: true });
  return s;
}
async function engineAnswer(nquads, sparql) {
  const s = await store(nquads);
  const json = JSON.parse(s.query(sparql, { use_default_graph_as_union: true, results_format: "application/sparql-results+json" }));
  const vars = json.head.vars;
  const rows = json.results.bindings.map((b) => vars.map((v) => terms.fromJson(b[v])));
  return { vars, rows: rows.length, cells: rows, sha256: await canon.digest(vars, rows), quads: s.size };
}

const calls = {
  usesService: (text) => sparql.usesService(text),
  usesFrom: (text) => sparql.usesFrom(text),
  undeclaredPrefixes: (text) => sparql.undeclaredPrefixes(text),
  withKnownPrefixes: (text, known) => sparql.withKnownPrefixes(text, known),
  starOrder: (text, vars) => sparql.starOrder(text, vars),
  queryForm: (text) => sparql.queryForm(text),
  refusal: (text) => sparql.refusal(text),
  quoted: (text) => terms.quoted(text),
  describeTarget: (value) => terms.describeTarget(value),
  base: () => terms.BASE,
  fromJson: (binding) => terms.fromJson(binding),
  // a stand-in for an engine term: the same fields, and toString giving the N-Triples form it was sent with
  fromTerm: (t) => terms.fromTerm(t && { ...t, datatype: t.datatype && { value: t.datatype }, toString: () => t.s }),
  canonicalLines: (vars, rows) => canon.canonicalLines(vars, rows),
  digest: (vars, rows) => canon.digest(vars, rows),
  toCsv: (vars, rows) => canon.toCsv(vars, rows),
  engineAnswer: (nquads, sparql) => engineAnswer(nquads, sparql),
};

process.stdout.write("ready\n");
for await (const line of createInterface({ input: process.stdin })) {
  const { fn, args } = JSON.parse(line);
  let reply;
  try {
    reply = { ok: await calls[fn](...args) };
  } catch (e) {
    reply = { error: String(e && e.message ? e.message : e) };
  }
  process.stdout.write(JSON.stringify(reply) + "\n");
}
