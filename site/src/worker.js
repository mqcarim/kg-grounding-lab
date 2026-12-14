// The graph runs here, off the page's thread: Oxigraph compiled to WebAssembly holds every quad in memory,
// and the page asks it questions by message. Nothing leaves the browser.
import init, { Store } from "./vendor/oxigraph/web.js";
import { queryForm, refusal } from "./sparql.js";
import { fromJson, fromTerm as term } from "./terms.js";

const JSON_RESULTS = "application/sparql-results+json";

let store = null;
let wasm = null;

const post = (msg) => self.postMessage(msg);
const now = () => performance.now();

async function fetchGz(url, phase) {
  const res = await fetch(url);
  if (!res.ok) throw new Error(`${url}: HTTP ${res.status}`);
  const total = Number(res.headers.get("content-length")) || 0;
  let seen = 0;
  const counted = res.body.pipeThrough(
    new TransformStream({
      transform(chunk, ctl) {
        seen += chunk.byteLength;
        post({ type: "progress", phase, loaded: seen, total });
        ctl.enqueue(chunk);
      },
    }),
  );
  const text = await new Response(counted.pipeThrough(new DecompressionStream("gzip"))).text();
  return { text, bytes: seen };
}

async function open({ graph, sha256 }) {
  const t0 = now();
  wasm = await init({ module_or_path: new URL("./vendor/oxigraph/web_bg.wasm", import.meta.url) });
  const t1 = now();
  const { text, bytes } = await fetchGz(graph, "download");
  const t2 = now();
  const digest = await sha256Hex(new TextEncoder().encode(text));
  if (sha256 && digest !== sha256) {
    throw new Error(`the graph file does not match its manifest (sha256 ${digest.slice(0, 12)}…, expected ${sha256.slice(0, 12)}…)`);
  }
  post({ type: "progress", phase: "load", loaded: 0, total: 1 });
  store = new Store();
  store.load(text, { format: "application/n-quads", no_transaction: true });
  const t3 = now();
  post({
    type: "ready",
    quads: store.size,
    bytes,
    chars: text.length,
    sha256: digest,
    ms: { engine: t1 - t0, download: t2 - t1, load: t3 - t2, total: t3 - t0 },
    heap: wasm.memory.buffer.byteLength,
  });
}

async function sha256Hex(bytes) {
  const buf = await crypto.subtle.digest("SHA-256", bytes);
  return [...new Uint8Array(buf)].map((b) => b.toString(16).padStart(2, "0")).join("");
}

function run(sparql) {
  const why = refusal(sparql);
  if (why) return { refused: why };
  const form = queryForm(sparql);
  const t0 = now();
  if (form === "construct" || form === "describe") {
    const quads = store.query(sparql, { use_default_graph_as_union: true });
    return {
      kind: "graph",
      vars: ["subject", "predicate", "object"],
      rows: quads.map((q) => [term(q.subject), term(q.predicate), term(q.object)]),
      ms: now() - t0,
    };
  }
  // SPARQL JSON results keep the projection order of SELECT, which the engine's Map rows do not
  const json = JSON.parse(store.query(sparql, { use_default_graph_as_union: true, results_format: JSON_RESULTS }));
  const ms = now() - t0;
  if ("boolean" in json) return { kind: "ask", value: json.boolean, ms };
  const vars = json.head.vars;
  return { kind: "select", vars, rows: json.results.bindings.map((b) => vars.map((v) => fromJson(b[v]))), ms };
}

self.onmessage = async ({ data }) => {
  try {
    if (data.type === "open") await open(data);
    else if (data.type === "query") post({ type: "result", id: data.id, ...run(data.sparql) });
  } catch (e) {
    post({ type: "error", id: data.id, message: String(e && e.message ? e.message : e) });
  }
};
