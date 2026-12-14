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

const calls = {
  usesService: (text) => sparql.usesService(text),
  queryForm: (text) => sparql.queryForm(text),
  refusal: (text) => sparql.refusal(text),
  quoted: (text) => terms.quoted(text),
  fromJson: (binding) => terms.fromJson(binding),
  // a stand-in for an engine term: the same fields, and toString giving the N-Triples form it was sent with
  fromTerm: (t) => terms.fromTerm(t && { ...t, datatype: t.datatype && { value: t.datatype }, toString: () => t.s }),
  canonicalLines: (vars, rows) => canon.canonicalLines(vars, rows),
  digest: (vars, rows) => canon.digest(vars, rows),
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
