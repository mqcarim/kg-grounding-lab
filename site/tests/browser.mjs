// The explorer, checked in a real browser: headless Chrome over the DevTools protocol, no dependencies.
//
//   node site/tests/browser.mjs <url> [--shots <dir>] [--phone] [--chrome <path>]
//   node site/tests/browser.mjs --dir _site [...]     serves the folder itself on a free local port
//   ... --dir _site --overlay site/src               serves the page's sources over a built site (no rebuild)
// KGLAB_SITE, when set, names the built site in place of --dir (the mutation copies have none of their own).
//
// It loads the page, waits for the engine, runs every question and requires the browser's answer to match the
// one the Python build stored (the page's own badge, and the digest read back here). It opens a trace and
// requires a source file with a 64-hex SHA-256, refuses a SERVICE query and an update, and fails on any console
// error or uncaught exception. --phone emulates a mid-range phone (390x844, 4x slower CPU, a 20 Mbit/s link).
// It prints one JSON report and exits 1 if any check failed.
import { spawn } from "node:child_process";
import { createServer } from "node:http";
import { mkdtempSync, mkdirSync, rmSync, writeFileSync, existsSync, readFileSync, statSync } from "node:fs";
import { tmpdir } from "node:os";
import { extname, join, normalize, resolve, sep } from "node:path";

const args = process.argv.slice(2);
const opt = (name) => {
  const i = args.indexOf(name);
  return i >= 0 ? args[i + 1] : undefined;
};
const VALUED = new Set(["--shots", "--chrome", "--dir", "--overlay"]);
let url = args.find((a, i) => !a.startsWith("--") && !VALUED.has(args[i - 1]));

// A static server for --dir, with the media types the page needs (WebAssembly must be application/wasm).
const TYPES = {
  ".html": "text/html; charset=utf-8",
  ".js": "text/javascript; charset=utf-8",
  ".css": "text/css; charset=utf-8",
  ".json": "application/json",
  ".svg": "image/svg+xml",
  ".wasm": "application/wasm",
  ".gz": "application/gzip",
  ".png": "image/png",
};
let server = null;
const siteDir = opt("--dir") && (process.env.KGLAB_SITE || opt("--dir"));
if (siteDir) {
  const root = resolve(siteDir);
  const overlay = opt("--overlay") ? resolve(opt("--overlay")) : null;
  server = createServer((req, res) => {
    const path = decodeURIComponent(new URL(req.url, "http://x").pathname);
    let file = normalize(join(root, path));
    if (!file.startsWith(root + sep) && file !== root) {
      res.writeHead(403).end();
      return;
    }
    if (existsSync(file) && statSync(file).isDirectory()) file = join(file, "index.html");
    if (overlay) {
      const mine = join(overlay, file.slice(root.length));
      if (existsSync(mine) && statSync(mine).isFile()) file = mine;
    }
    if (!existsSync(file)) {
      const missing = join(root, "404.html");
      res.writeHead(404, { "content-type": TYPES[".html"] }).end(existsSync(missing) ? readFileSync(missing) : "not found");
      return;
    }
    const body = readFileSync(file);
    res.writeHead(200, { "content-type": TYPES[extname(file)] || "application/octet-stream", "content-length": body.length });
    res.end(body);
  });
  await new Promise((r) => server.listen(0, "127.0.0.1", r));
  url = `http://127.0.0.1:${server.address().port}/`;
}
const phone = args.includes("--phone");
const shots = opt("--shots");
const CHROMES = [
  opt("--chrome"),
  process.env.CHROME,
  "C:/Program Files/Google/Chrome/Application/chrome.exe",
  "/usr/bin/google-chrome",
  "/usr/bin/chromium",
  "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
].filter(Boolean);
const chrome = CHROMES.find((p) => existsSync(p));
if (!url || !chrome) {
  console.error(!url ? "usage: node site/tests/browser.mjs <url> [--shots dir] [--phone]" : "no Chrome found; pass --chrome <path>");
  process.exit(2);
}

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
// GitHub Pages answers an IRI path with 404.html and status 404; the router then moves on. That one is expected.
const expected404 = (entry) => /status of 404/.test(entry.text) && /\/(id|vocab|nowhere)\//.test(entry.url || "");
const failures = [];
const check = (ok, what) => {
  if (!ok) failures.push(what);
  return ok;
};

// ------------------------------------------------------------------ Chrome and the protocol

const profile = mkdtempSync(join(tmpdir(), "kglab-chrome-"));
// Port 0: Chrome picks a free port, so two runs never collide. It prints the browser's socket on stderr
// ("DevTools listening on ws://...") and writes the port to DevToolsActivePort; either is enough.
const proc = spawn(chrome, [
  "--headless=new",
  "--remote-debugging-port=0",
  `--user-data-dir=${profile}`,
  "--no-first-run",
  "--no-default-browser-check",
  "--mute-audio",
  "--disable-gpu",
  "--disable-extensions",
  "about:blank",
], { stdio: ["ignore", "ignore", "pipe"] });
let chromeErr = "";
proc.stderr.setEncoding("utf8");
proc.stderr.on("data", (d) => { chromeErr = (chromeErr + d).slice(-4000); });

function devtoolsPort() {
  const said = /DevTools listening on ws:\/\/[^:]+:(\d+)\//.exec(chromeErr);
  if (said) return said[1];
  try {
    return readFileSync(join(profile, "DevToolsActivePort"), "utf8").split("\n")[0].trim() || null;
  } catch {
    return null;
  }
}

async function endpoint() {
  // A cold runner can take well over ten seconds to start Chrome.
  for (let i = 0; i < 300; i++) {
    if (proc.exitCode !== null) break;
    const port = devtoolsPort();
    if (port) {
      try {
        const list = await (await fetch(`http://127.0.0.1:${port}/json/list`)).json();
        const page = list.find((t) => t.type === "page");
        if (page) return page.webSocketDebuggerUrl;
      } catch {}
    }
    await sleep(100);
  }
  throw new Error(`Chrome did not open its DevTools port (exit ${proc.exitCode}). Chrome said:\n${chromeErr}`);
}

const ws = new WebSocket(await endpoint());
await new Promise((r) => ws.addEventListener("open", r, { once: true }));
let seq = 0;
const waiting = new Map();
const events = [];
ws.addEventListener("message", ({ data }) => {
  const msg = JSON.parse(data);
  if (msg.id && waiting.has(msg.id)) {
    const { resolve, reject } = waiting.get(msg.id);
    waiting.delete(msg.id);
    if (msg.error) reject(new Error(`${msg.error.message}`));
    else resolve(msg.result);
  } else if (msg.method) events.push(msg);
});
const send = (method, params = {}) =>
  new Promise((resolve, reject) => {
    const id = ++seq;
    waiting.set(id, { resolve, reject });
    ws.send(JSON.stringify({ id, method, params }));
  });

async function js(expression) {
  const r = await send("Runtime.evaluate", { expression, awaitPromise: true, returnByValue: true });
  if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description || r.exceptionDetails.text);
  return r.result.value;
}

async function until(expression, timeout = 30000) {
  const t0 = Date.now();
  while (Date.now() - t0 < timeout) {
    const v = await js(expression).catch(() => undefined);
    if (v) return v;
    await sleep(50);
  }
  throw new Error(`timed out after ${timeout} ms waiting for: ${expression}`);
}

async function shot(name) {
  if (!shots) return;
  mkdirSync(shots, { recursive: true });
  const { data } = await send("Page.captureScreenshot", { format: "png", captureBeyondViewport: false });
  writeFileSync(join(shots, `${name}.png`), Buffer.from(data, "base64"));
}

// ------------------------------------------------------------------ the run

const report = { url, profile: phone ? "phone" : "desktop" };
try {
  await send("Page.enable");
  await send("Runtime.enable");
  await send("Log.enable");
  await send("Network.enable");
  await send("Network.setCacheDisabled", { cacheDisabled: true });
  if (phone) {
    await send("Emulation.setDeviceMetricsOverride", { width: 390, height: 844, deviceScaleFactor: 3, mobile: true });
    await send("Emulation.setCPUThrottlingRate", { rate: 4 });
    await send("Emulation.setTouchEmulationEnabled", { enabled: true, maxTouchPoints: 5 });
    await send("Network.emulateNetworkConditions", {
      offline: false,
      latency: 60,
      downloadThroughput: (20 * 1024 * 1024) / 8,
      uploadThroughput: (5 * 1024 * 1024) / 8,
    });
  } else {
    await send("Emulation.setDeviceMetricsOverride", { width: 1440, height: 900, deviceScaleFactor: 1, mobile: false });
  }
  // A dark system: the page opens in the library theme unless the reader chose paper (checked below).
  const media = (scheme) => send("Emulation.setEmulatedMedia", { features: [{ name: "prefers-reduced-motion", value: "reduce" }, { name: "prefers-color-scheme", value: scheme }] });
  await media("dark");

  const t0 = Date.now();
  await send("Page.navigate", { url });
  // While the engine loads, the stored answer fills the wait (said to be stored); then the engine's own replaces it.
  let state = null;
  report.early_answer = false;
  for (const start = Date.now(); !state && Date.now() - start < 60000; await sleep(40)) {
    const seen = await js("({ x: window.__explorer || null, early: /stored by the Python build/.test(document.getElementById('result-meta').textContent) && document.querySelectorAll('#table-wrap tbody tr').length })").catch(() => ({}));
    if (seen.early) report.early_answer = seen.early;
    state = seen.x;
  }
  if (!state) throw new Error("timed out after 60000 ms waiting for the engine or a stated failure");
  report.ready_wall_ms = Date.now() - t0;
  report.engine = state;
  check(state.ready === true, `engine not ready: ${state.error}`);
  if (phone) check(report.early_answer > 0, "on the throttled phone the stored answer did not fill the wait for the engine");
  const manifest = await js("fetch('manifest.json').then(r => r.json())");
  check(state.quads === manifest.graph.quads, `browser holds ${state.quads} quads, manifest says ${manifest.graph.quads}`);
  await until("document.querySelector('.badge')", 20000);
  await shot(`${report.profile}-ready`);
  const navLeft = "Math.round(document.querySelector('.site-nav').getBoundingClientRect().left)";
  report.frame = { explorer: await js(navLeft) };
  report.first_screen = await js(`(() => ({ title: Math.round(document.getElementById('answer-title').getBoundingClientRect().top + scrollY),
    all: ((b) => (b && b.offsetParent ? b.textContent : null))(document.getElementById('rail-all')), engine: document.getElementById('engine-text').textContent }))()`);
  check(/[\d.]+ (kB|MB) graph \+ [\d.]+ MB engine downloaded/.test(report.first_screen.engine), `the download line leaves something out: ${report.first_screen.engine}`);
  if (phone) {
    check(report.first_screen.all === `All ${manifest.questions.length} questions`, `on a phone the button that lists every question is ${JSON.stringify(report.first_screen.all)}`);
    report.first_screen.card = await js("Math.round(document.querySelector('#table-wrap tbody tr').getBoundingClientRect().top + scrollY)");
    report.first_screen.source = await js("Math.round(document.querySelector('#table-wrap tbody td.trace-cell').getBoundingClientRect().bottom + scrollY)");
    report.first_screen.wide = await js("document.documentElement.scrollWidth - document.documentElement.clientWidth");
    check(report.first_screen.wide <= 0, `on a phone the page is ${report.first_screen.wide}px wider than the screen`);
    // The column names stay for screen readers; their cells must not reach past the screen, even clipped.
    report.first_screen.heads = await js("Math.round(Math.max(0, ...[...document.querySelectorAll('#table-wrap thead th')].map((t) => t.getBoundingClientRect().right)) - innerWidth)");
    check(report.first_screen.heads <= 0, `on a phone the hidden column names reach ${report.first_screen.heads}px past the screen`);
    check(report.first_screen.source < 667, `on a phone the first card's source line ends ${report.first_screen.source}px down, below a 667px screen`);
  }

  report.questions = [];
  for (const q of manifest.questions) {
    await js(`document.querySelector('.question-list button[data-id="${q.id}"]').click()`);
    const badge = await until(
      `(() => { const t = document.getElementById('answer-title').textContent; const b = document.querySelector('.badge');
         return t === ${JSON.stringify(q.title)} && b ? b.textContent : null })()`,
      20000,
    );
    const rows = await js("document.querySelectorAll('#table-wrap tbody tr').length");
    const same = badge.includes("Same answer");
    report.questions.push({ id: q.id, rows_expected: q.expected.rows, rows_shown: rows, badge });
    check(same, `${q.id}: ${badge}`);
    check(rows === Math.min(q.expected.rows, 500), `${q.id}: ${rows} rows shown, expected ${q.expected.rows}`);
  }

  // how the first answer reads: labels not raw IRIs, no English tags, one cell per column, no "null" anywhere
  await js(`document.querySelector('.question-list button[data-id="${manifest.questions[0].id}"]').click()`);
  await until("document.querySelector('.badge') && document.querySelector('#table-wrap tbody tr')");
  const look = await js(`(() => {
    const cells = [...document.querySelectorAll('#table-wrap tbody td')];
    const cols = document.querySelectorAll('#table-wrap thead th').length;
    return {
      raw_iris: cells.filter((td) => td.textContent.startsWith('http')).length,
      en_tags: [...document.querySelectorAll('#table-wrap .lang')].filter((s) => s.textContent.startsWith('en')).length,
      ragged: [...document.querySelectorAll('#table-wrap tbody tr')].filter((tr) => tr.cells.length !== cols).length,
      current: [...document.querySelectorAll('.question-list button')].map((b) => b.getAttribute('aria-current')),
    };
  })()`);
  check(look.raw_iris === 0, `${look.raw_iris} cells show a raw IRI`);
  check(look.en_tags === 0, `${look.en_tags} cells show an English language tag`);
  check(look.ragged === 0, `${look.ragged} rows do not have one cell per column`);
  report.header = await js(`(() => { const th = [...document.querySelectorAll('#table-wrap thead th')];
    return { tops: [...new Set(th.map((t) => Math.round(t.getBoundingClientRect().top)))], fills: [...new Set(th.map((t) => getComputedStyle(t).backgroundColor))] } })()`);
  if (!phone) check(report.header.tops.length === 1 && report.header.fills.length === 1, `the table header is not one band: ${JSON.stringify(report.header)}`);
  if (!phone) {
    report.page_scroll = await js(`(() => { const w = document.getElementById('table-wrap'); const t = w.querySelector('tbody tr:nth-child(60)');
      window.scrollTo(0, t.getBoundingClientRect().top + scrollY - 200); const th = w.querySelector('thead th').getBoundingClientRect().top;
      const out = { inner: w.scrollHeight - w.clientHeight, header_top: Math.round(th), page: Math.round(scrollY) }; window.scrollTo(0, 0); return out })()`);
    check(report.page_scroll.inner <= 1 && Math.abs(report.page_scroll.header_top) <= 1, `the answer scrolls inside a box, or its header does not stay: ${JSON.stringify(report.page_scroll)}`);
  }
  report.row_names = await js("(() => { const tr = document.querySelector('#table-wrap tbody tr'); return { label: tr.getAttribute('aria-label'), hint: tr.getAttribute('aria-describedby') && document.getElementById(tr.getAttribute('aria-describedby')).textContent } })()");
  check(report.row_names.label === null && /opens the file/.test(report.row_names.hint || ""), `a row's name and hint: ${JSON.stringify(report.row_names)}`);
  check(look.current.filter((c) => c === "true").length === 1 && look.current.every((c) => c === "true" || c === "false"), `aria-current: ${look.current}`);

  // the moment: the first question, its first row, the trace
  const first = manifest.questions[0].id;
  await js(`document.querySelector('.question-list button[data-id="${first}"]').click()`);
  await until("document.querySelector('#table-wrap tbody tr') && document.querySelector('.badge')");
  await shot(`${report.profile}-answer`);
  check(await js("Boolean(document.querySelector('#result-meta .invite-hint'))"), "the answer does not say that a row opens its source");
  report.tab_stops = await js("document.querySelectorAll('#table-wrap tbody [tabindex=\"0\"], #table-wrap tbody a:not([tabindex=\"-1\"])').length");
  check(report.tab_stops === 1, `the answer puts ${report.tab_stops} stops in the tab order, not one`);
  if (phone) {
    // each row is a card: its column names beside its values, nothing off the side, and 25 cards before a button
    report.cards = await js(`(() => { const td = document.querySelector('#table-wrap tbody td'); const tr = td.closest('tr');
      return { display: getComputedStyle(td).display, label: getComputedStyle(td, '::before').content, over: tr.getBoundingClientRect().right - document.documentElement.clientWidth,
               shown: [...document.querySelectorAll('#table-wrap tbody tr')].filter((r) => r.offsetParent).length, all: ((b) => (b && b.offsetParent ? b.textContent : null))(document.querySelector('.show-all')) } })()`);
    check(report.cards.display === "grid" && /cofinancier/.test(report.cards.label) && report.cards.over <= 0, `phone cards: ${JSON.stringify(report.cards)}`);
    report.cards.source = await js(`(() => { const c = document.querySelector('#table-wrap tbody td.trace-cell').getBoundingClientRect();
      const tall = Math.max(...[...document.querySelectorAll('#table-wrap tbody tr')].slice(0, 25).map((r) => r.getBoundingClientRect().height));
      return { width: Math.round(c.width), height: Math.round(c.height), tallest: Math.round(tall) } })()`);
    // one letter per line made cards 504 to 576 px tall; 400 leaves room for wider fonts (Ubuntu: 307)
    check(report.cards.source.width > 150 && report.cards.source.height < 60 && report.cards.source.tallest < 400, `phone card source line: ${JSON.stringify(report.cards.source)}`);
    check(report.cards.shown === 25 && /^Show all 221 rows$/.test(report.cards.all || ""), `phone cards before the button: ${JSON.stringify(report.cards)}`);
    // a finger reaches the small controls: each takes a touch 44 px tall, measured where the page says it is hit
    report.touch = await js(`(() => { const out = {}; const coarse = matchMedia('(pointer: coarse)').matches;
      for (const sel of ['.theme', '.show-all']) { const el = document.querySelector(sel); if (!el) { out[sel] = null; continue; }
        el.scrollIntoView({ block: 'center' }); const r = el.getBoundingClientRect(); const x = r.left + r.width / 2; let hit = 0;
        for (let y = Math.floor(r.top) - 30; y < r.bottom + 30; y += 1) if (el.contains(document.elementFromPoint(x, y))) hit += 1;
        out[sel] = hit; }
      return { coarse, ...out } })()`);
    check(report.touch.coarse, "the phone run does not match pointer: coarse, so the touch rules go untested");
    report.cards.beside = await js(`(() => { const a = document.querySelector('#table-wrap tbody td > a'); a.scrollIntoView({ block: 'center' });
      const r = a.getBoundingClientRect(); const td = a.parentElement.getBoundingClientRect(); const x = Math.min(r.right + 24, td.right - 4);
      const hit = document.elementFromPoint(x, r.top + r.height / 2); return { link: Math.round(r.width), cell: Math.round(td.width), hit: hit && hit.closest('a') ? 'link' : 'row' } })()`);
    check(report.cards.beside.hit === "row" && report.cards.beside.link < report.cards.beside.cell, `a tap beside a card's link: ${JSON.stringify(report.cards.beside)}`);
    report.cards.centre = await js(`(() => { const a = document.querySelector('#table-wrap tbody td > a'); const r = a.getBoundingClientRect();
      const hit = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2); return hit && hit.closest('a') ? 'link' : 'row' })()`);
    check(report.cards.centre === "row", "a tap on a card's link opens another page, not the trace");
    report.touch.nav = await js("Math.min(...[...document.querySelectorAll('.site-nav a')].map((a) => a.getBoundingClientRect().height))");
    check(report.touch.nav >= 44, `the page links are ${report.touch.nav}px tall to a finger`);
    for (const sel of [".theme", ".show-all"]) check(report.touch[sel] >= 44, `a finger gets ${report.touch[sel]} px on ${sel}, under 44`);
    await js("document.querySelector('.show-all').click()");
    report.cards.after = await js("[...document.querySelectorAll('#table-wrap tbody tr')].filter((r) => r.offsetParent).length");
    check(report.cards.after === 221, `Show all left ${report.cards.after} of 221 rows on screen`);
  }
  await js("document.querySelector('#table-wrap tbody tr').click()");
  const trace = await until(
    `(() => { const s = document.querySelector('#trace-body .sha'); const h = document.querySelector('#trace-body h3');
       const lic = document.querySelector('#trace-body .licence'); const facts = document.querySelectorAll('#trace-body .facts tr').length;
       return s && /^[0-9a-f]{64}$/.test(s.textContent) ? { file: h.textContent, sha256: s.textContent, licence: lic && lic.textContent, facts } : null })()`,
    20000,
  );
  report.trace = trace;
  check(Boolean(trace.licence), "trace shows no licence");
  check(trace.facts > 0, "trace shows no facts from the file");
  check(!(await js("document.querySelector('.invite-hint')")), "the invitation stays after a trace was opened");
  // a fixed file: the trace gives the command that fetches it from its publisher and hashes it
  const commands = await js("[...document.querySelectorAll('#trace-body .check-it .command code')].map((c) => c.textContent)");
  report.trace.check_it = commands;
  const [sh, ps] = commands;
  check(Boolean(sh) && sh.includes("bulk-data.iatistandard.org") && sh.endsWith("| shasum -a 256"), `no fetch-and-hash command for macOS and Linux: ${sh}`);
  check(Boolean(ps) && ps.includes("bulk-data.iatistandard.org") && ps.startsWith("(Get-FileHash -Algorithm SHA256"), `no fetch-and-hash command for Windows PowerShell: ${ps}`);
  await shot(`${report.profile}-trace`);
  report.trace.address = await js("location.hash");
  check(report.trace.address === `#${first}/row=1`, `the traced row's address is ${report.trace.address}`);
  if (phone) {
    const hash = `#${first}`;
    await js("history.back()");
    await until("document.getElementById('trace').hidden", 5000).catch(() => null);
    report.sheet_back = await js("({ hidden: document.getElementById('trace').hidden, hash: location.hash })");
    check(report.sheet_back.hidden && report.sheet_back.hash === hash, `Back on the trace sheet: ${JSON.stringify(report.sheet_back)}`);
    await js("document.querySelector('#table-wrap tbody tr').click()");
    await until("document.querySelector('#trace-body .sha')", 20000);
  }
  // the graphs the question reads for names: question I names countries from the lab's geography vocabulary
  report.trace.reads = await js(`(() => { const h = document.querySelector('#trace-body .reads-h'); if (!h) return null;
    const links = [...document.querySelectorAll('#trace-body .source dd a')].map((a) => a.getAttribute('href'));
    return { heading: h.textContent, links } })()`);
  check(Boolean(report.trace.reads) && report.trace.reads.links.some((h) => /\/blob\/[0-9a-f]{40}\/ontology\/vocab\/geography\.ttl$/.test(h)),
    `the trace does not show the vocabulary the question reads: ${JSON.stringify(report.trace.reads)}`);
  report.built_from = await js("(() => { const a = document.querySelector('#built-from a'); return a && { text: a.textContent, href: a.getAttribute('href') } })()");
  check(Boolean(report.built_from) && report.built_from.href.endsWith(manifest.build.commit) && report.built_from.text === manifest.build.commit.slice(0, 7),
    `the foot does not name the commit: ${JSON.stringify(report.built_from)}`);

  // an aggregate row: numbers set as numbers, and a trace that lists every file the row rests on
  const aggregate = manifest.questions.find((q) => q.expected.vars.includes("graphs"));
  await js(`document.querySelector('.question-list button[data-id="${aggregate.id}"]').click()`);
  await until("document.querySelector('.badge') && document.querySelector('#table-wrap tbody tr')");
  const numbers = await js("[...document.querySelectorAll('#table-wrap tbody td.num')].map((td) => td.textContent)");
  report.aggregate = { id: aggregate.id, numbers: numbers.slice(0, 4) };
  check(numbers.length > 0 && numbers.every((n) => /^[0-9]{1,3}(,[0-9]{3})*(\.[0-9]+)?$/.test(n)), `numbers not formatted: ${numbers.slice(0, 4)}`);
  check(numbers.some((n) => n.includes(",")), "no thousands separator in an aggregate");
  await js("document.querySelector('#table-wrap tbody tr').click()");
  report.aggregate.files = await until("(() => { const n = document.querySelectorAll('#trace-body .source .sha').length; return n > 0 ? n : null })()");
  check(report.aggregate.files >= 2, `an aggregate row traced to ${report.aggregate.files} file(s)`);
  const pairs = await js("(() => { const d = document.querySelector('#trace-body .source dl'); return [d.querySelectorAll(':scope > dt').length, d.querySelectorAll(':scope > dd').length] })()");
  check(pairs[0] >= 5 && pairs[0] === pairs[1], `the trace lists ${pairs[0]} names for ${pairs[1]} values`);

  // the keyboard: arrows move between rows, Enter opens the trace
  await js(`document.querySelector('.question-list button[data-id="${first}"]').click()`);
  await until("document.querySelector('.badge') && document.querySelector('#table-wrap tbody tr')");
  // on a phone the close button goes Back, which lands a moment later: wait for it before the keys
  await js("document.getElementById('trace-close').click()");
  await until("document.getElementById('trace').hidden && !(history.state && history.state.trace)", 5000);
  await js("document.querySelector('#table-wrap tbody tr').focus()");
  const key = async (k, code) => {
    await send("Input.dispatchKeyEvent", { type: "keyDown", key: k, code, windowsVirtualKeyCode: code === "ArrowDown" ? 40 : 13 });
    await send("Input.dispatchKeyEvent", { type: "keyUp", key: k, code });
  };
  await key("ArrowDown", "ArrowDown");
  check((await js("document.activeElement.dataset.row")) === "1", "ArrowDown did not move to the next row");
  await key("ArrowDown", "ArrowDown");
  await send("Input.dispatchKeyEvent", { type: "keyDown", key: "ArrowUp", code: "ArrowUp", windowsVirtualKeyCode: 38 });
  await send("Input.dispatchKeyEvent", { type: "keyUp", key: "ArrowUp", code: "ArrowUp" });
  check((await js("document.activeElement.dataset.row")) === "1", "ArrowUp did not move back a row");
  await key("Enter", "Enter");
  await until("document.querySelector('#table-wrap tbody tr[data-row=\"1\"].selected') && !document.getElementById('trace').hidden", 5000);
  // focus goes into the trace it opened, and Escape brings it back to the row
  check((await js("document.activeElement.id")) === "trace-close", "Enter on a row did not move focus into the trace");
  await send("Input.dispatchKeyEvent", { type: "keyDown", key: "Escape", code: "Escape", windowsVirtualKeyCode: 27 });
  await send("Input.dispatchKeyEvent", { type: "keyUp", key: "Escape", code: "Escape" });
  check(await js("document.getElementById('trace').hidden"), "Escape did not close the trace");
  check((await js("document.activeElement.dataset.row")) === "1", "Escape did not return focus to the row");

  // a landscape phone: the rail is taller than the screen, so a pick near its end must bring the answer into view
  await send("Emulation.setDeviceMetricsOverride", { width: 844, height: 390, deviceScaleFactor: 3, mobile: true });
  const last = await js("[...document.querySelectorAll('.question-list button')].at(-1).dataset.id");
  await js("(() => { const b = [...document.querySelectorAll('.question-list button')].at(-1); b.scrollIntoView({ block: 'end' }); b.click(); })()");
  await until(`location.hash === '#${last}' && document.querySelector('.badge')`);
  await until("Math.abs(document.getElementById('answer').getBoundingClientRect().top) < 2", 5000).catch(() => {});
  const answerTop = await js("document.getElementById('answer').getBoundingClientRect().top");
  check(answerTop >= -1 && answerTop < 390 - 120, `landscape: after a pick the answer starts at ${Math.round(answerTop)}px, out of view`);
  report.landscape = { answer_top: Math.round(answerTop) };
  await send("Emulation.setDeviceMetricsOverride", phone
    ? { width: 390, height: 844, deviceScaleFactor: 3, mobile: true }
    : { width: 1440, height: 900, deviceScaleFactor: 1, mobile: false });

  // a laptop: beside an open trace the table keeps a readable width (the rail gives way)
  if (!phone) {
    await send("Emulation.setDeviceMetricsOverride", { width: 1280, height: 720, deviceScaleFactor: 1, mobile: false });
    await js(`document.querySelector('.question-list button[data-id="${first}"]').click()`);
    await until("document.querySelector('.badge') && document.querySelector('#table-wrap tbody tr')");
    await js("document.querySelector('#table-wrap tbody tr').click()");
    await until("!document.getElementById('trace').hidden");
    report.laptop_trace = await js("({ table: Math.round(document.getElementById('table-wrap').getBoundingClientRect().width), rail: getComputedStyle(document.querySelector('.questions')).display })");
    check(report.laptop_trace.table >= 640, `at 1280x720 an open trace leaves the table ${report.laptop_trace.table}px`);
    await js("document.getElementById('trace-close').click()");
    await send("Emulation.setDeviceMetricsOverride", { width: 1440, height: 900, deviceScaleFactor: 1, mobile: false });
  }

  // short screens: the first card's source line (or a landscape table's first row) is on the first screen
  if (phone) {
    report.short_screens = {};
    for (const [width, height] of [[320, 568], [640, 360], [667, 375], [844, 390]]) {
      await send("Emulation.setDeviceMetricsOverride", { width, height, deviceScaleFactor: 2, mobile: true });
      await js(`document.querySelector('.question-list button[data-id="${first}"]').click()`);
      await until("document.querySelector('.badge') && document.querySelector('#table-wrap tbody tr')");
      await js("window.scrollTo(0, 0)");
      await sleep(150);
      const m = await js("(() => { const c = document.querySelector('#table-wrap tbody td.trace-cell').getBoundingClientRect(); const tr = document.querySelector('#table-wrap tbody tr').getBoundingClientRect(); return { row: Math.round(tr.top), source: Math.round(c.top), source_end: Math.round(c.bottom), wide: document.documentElement.scrollWidth - document.documentElement.clientWidth } })()");
      report.short_screens[`${width}x${height}`] = m;
      // a card's source line heads it; in a table the source is a cell of the first line, so the row's top counts
      check(m.source < height - 12 && m.wide <= 0, `at ${width}x${height} the first row's source line is not on the first screen: ${JSON.stringify(m)}`);
    }
    // phones: the four page links keep to one line (a font wider than this machine's scrolls them, never wraps them)
    report.nav = {};
    for (const width of [280, 320, 360, 390]) {
      await send("Emulation.setDeviceMetricsOverride", { width, height: 700, deviceScaleFactor: 2, mobile: true });
      await sleep(150);
      report.nav[width] = await js("(() => ({ lines: new Set([...document.querySelectorAll('.site-nav a')].map((a) => Math.round(a.getBoundingClientRect().top))).size, merges: document.querySelectorAll('.site-nav a')[2].innerText, wide: document.documentElement.scrollWidth - document.documentElement.clientWidth }))()");
      check(report.nav[width].lines === 1 && report.nav[width].wide <= 0 && /^(Proposed merges|Merges)$/.test(report.nav[width].merges), `at ${width} px the page links: ${JSON.stringify(report.nav[width])}`);
    }
    // a touch tablet: the table shows each row's source, and a tap on a link in a row opens the row's trace
    await send("Emulation.setDeviceMetricsOverride", { width: 820, height: 1180, deviceScaleFactor: 2, mobile: true });
    await js(`document.querySelector('.question-list button[data-id="${first}"]').click()`);
    await until("document.querySelector('.badge') && document.querySelector('#table-wrap tbody td.trace-cell .hint')");
    await js("window.scrollTo(0, 0)");
    await sleep(150);
    report.tablet = await js(`(() => { const h = document.querySelector('#table-wrap tbody td.trace-cell .hint'); const a = document.querySelector('#table-wrap tbody td > a'); a.scrollIntoView({ block: 'center' });
      const r = a.getBoundingClientRect(); const hit = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
      return { hint: h.getBoundingClientRect().width > 0 ? h.textContent : null, on_link: hit && hit.closest('a') ? 'link' : hit && hit.closest('tr') ? 'row' : String(hit && hit.tagName) } })()`);
    check(Boolean(report.tablet.hint) && report.tablet.on_link === "row", `a touch tablet's table: ${JSON.stringify(report.tablet)}`);
    await js("document.querySelector('#table-wrap tbody tr').click()");
    await until("!document.getElementById('trace').hidden");
    report.tablet.address = await js("location.hash");
    check(/\/row=1$/.test(report.tablet.address), `a tap on a tablet row: ${report.tablet.address}`);
    await js("document.getElementById('trace-close').click()");
    await until("document.getElementById('trace').hidden");
    await send("Emulation.setDeviceMetricsOverride", { width: 390, height: 844, deviceScaleFactor: 3, mobile: true });
  } else {
    // a small laptop and a tablet: a chosen row is scrolled to the top, clear of the table's sticky header
    report.under_header = {};
    for (const [width, height] of [[1024, 768], [820, 1180]]) {
      await send("Emulation.setDeviceMetricsOverride", { width, height, deviceScaleFactor: 1, mobile: false });
      await js(`document.querySelector('.question-list button[data-id="${first}"]').click()`);
      await until("document.querySelector('.badge') && document.querySelector('#table-wrap tbody tr')");
      await js("document.querySelectorAll('#table-wrap tbody tr')[3].click()");
      await until("!document.getElementById('trace').hidden");
      await sleep(900); // the scroll is smooth
      const m = await js("(() => ({ row: Math.round(document.querySelector('#table-wrap tbody tr.selected').getBoundingClientRect().top), head: Math.round(document.querySelector('#table-wrap thead th').getBoundingClientRect().bottom) }))()");
      report.under_header[`${width}x${height}`] = m;
      check(m.row >= m.head - 1, `at ${width}x${height} the chosen row is under the sticky header: ${JSON.stringify(m)}`);
      await js("document.getElementById('trace-close').click()");
      await until("document.getElementById('trace').hidden");
    }
    await send("Emulation.setDeviceMetricsOverride", { width: 1440, height: 900, deviceScaleFactor: 1, mobile: false });
  }

  // the user's own queries: ASK, CONSTRUCT, and a row from a derived graph
  const own = async (text, ready) => {
    await js(`(() => { const t = document.getElementById('sparql'); t.value = ${JSON.stringify(text)}; document.getElementById('run').click(); })()`);
    const got = await until(ready, 10000);
    check(!(await js("/\\b(null|undefined|NaN)\\b/.test(document.getElementById('table-wrap').innerText)")), `the answer to ${text.slice(0, 40)}… shows null, undefined or NaN`);
    return got;
  };
  report.ask = await own("ASK { ?s ?p ?o }", "(() => { const p = document.querySelector('#table-wrap .empty'); return p && p.textContent })()");
  check(/^Yes/.test(report.ask), `ASK said: ${report.ask}`);
  report.construct = await own(
    "PREFIX dct: <http://purl.org/dc/terms/> CONSTRUCT { ?p dct:title ?t } WHERE { ?p dct:title ?t } LIMIT 3",
    "(() => { const h = [...document.querySelectorAll('#table-wrap th')].map((t) => t.textContent); const n = document.querySelectorAll('#table-wrap tbody tr').length; return n ? { head: h, rows: n } : null })()",
  );
  check(report.construct.rows === 3 && report.construct.head.join() === "subject,predicate,object", `CONSTRUCT gave ${JSON.stringify(report.construct)}`);
  const amounts = await own(
    "PREFIX kgl: <https://w3id.org/kg-grounding-lab/ont#> CONSTRUCT { ?f kgl:amount ?a } WHERE { ?f kgl:amount ?a } LIMIT 2",
    "(() => { const n = document.querySelectorAll('#table-wrap tbody tr').length; return n === 2 ? document.querySelectorAll('#table-wrap tbody td.num').length : null })()",
  );
  check(amounts === 2, `CONSTRUCT amounts set as numbers: ${amounts} of 2`);
  report.from_note = await own("SELECT (COUNT(*) AS ?n) FROM <http://example.org/none> WHERE { ?s ?p ?o }", "(() => { const n = document.querySelector('#result-meta .from-note'); return n && n.textContent })()");
  check(/FROM is not applied/.test(report.from_note), `FROM was ignored without a word: ${report.from_note}`);
  const unbound = await own(
    "SELECT ?x ?y WHERE { VALUES ?x { 1 } OPTIONAL { ?x <http://e.org/p> ?y } }",
    "(() => { const td = document.querySelector('#table-wrap tbody td.unbound'); return td && td.textContent })()",
  );
  check(unbound === "—", `an unbound cell reads ${unbound}`);
  await own(
    "PREFIX kgl: <https://w3id.org/kg-grounding-lab/ont#> SELECT ?project ?g WHERE { GRAPH ?g { ?project kgl:financedBy ?o } } LIMIT 2",
    "document.querySelector('#table-wrap tbody tr') && document.querySelector('.badge')",
  );
  await js("document.querySelector('#table-wrap tbody tr').click()");
  report.derived = await until("(() => { const d = document.querySelector('#trace-body .source dl'); return d && d.textContent })()", 10000);
  check(/DerivedGraph|Kind/.test(report.derived), `a derived graph traced as: ${report.derived}`);

  // refusals
  const refuse = async (text) => {
    await js(`(() => { const t = document.getElementById('sparql'); t.value = ${JSON.stringify(text)}; document.getElementById('run').click(); })()`);
    return until("document.getElementById('refusal').textContent", 5000);
  };
  report.refused_service = await refuse("SELECT * WHERE { SERVICE SILENT <http://example.org/sparql> { ?s ?p ?o } }");
  check(/SERVICE/.test(report.refused_service), "SERVICE was not refused");
  report.refused_update = await refuse("PREFIX ex: <http://example.org/> INSERT DATA { ex:a ex:b ex:c }");
  check(/INSERT/.test(report.refused_update), "an update was not refused");

  // a double pick: the first query is younger than 300 ms, so it finishes and the engine is not restarted
  await js(`(() => { const b = document.querySelector('.question-list button[data-id="${manifest.questions[1].id}"]'); b.click(); b.click(); })()`);
  await until("document.querySelector('#table-wrap tbody tr') && document.getElementById('run').disabled === false", 10000);
  report.double_pick = await js("document.getElementById('engine-text').textContent");
  check(/downloaded/.test(report.double_pick) && (await js("document.getElementById('engine').classList.contains('ready')")), `a double pick restarted the engine: ${report.double_pick}`);

  // a query that never ends: Stop ends it, the engine starts again with no network and answers the next one
  const network = (offline) => send("Network.emulateNetworkConditions", phone
    ? { offline, latency: 60, downloadThroughput: (20 * 1024 * 1024) / 8, uploadThroughput: (5 * 1024 * 1024) / 8 }
    : { offline, latency: 0, downloadThroughput: -1, uploadThroughput: -1 });
  report.spare = await until("window.__explorer.spare()", 10000).catch(() => false);
  check(report.spare === true, "no spare worker had loaded its scripts before the network went");
  await network(true);
  await js(`(() => { const t = document.getElementById('sparql'); t.value = "SELECT (COUNT(*) AS ?n) WHERE { ?a ?b ?c . ?d ?e ?f . ?g ?h ?i }"; document.getElementById('run').click(); })()`);
  await until("document.querySelector('#result-meta .stop')", 5000);
  await js("document.querySelector('#result-meta .stop').click()");
  report.stopped = await until("(() => { const p = document.querySelector('#table-wrap .empty'); return p && /^Stopped/.test(p.textContent) && p.textContent })()", 5000);
  check(/you stopped it/.test(report.stopped), `Stop said: ${report.stopped}`);
  try {
    await until("document.getElementById('engine').classList.contains('ready')", 60000);
  } catch (e) {
    throw new Error(`after a stop the engine never came back: ${await js("document.getElementById('engine-text').textContent")}`);
  }
  report.after_stop = await own("ASK { ?s ?p ?o }", "(() => { const p = document.querySelector('#table-wrap .empty'); return p && /^Yes/.test(p.textContent) && p.textContent })()");
  check(/^Yes/.test(report.after_stop), `after a stop the engine answered: ${report.after_stop}`);
  report.restart = await js("document.getElementById('engine-text').textContent");
  check(/kept from the first load/.test(report.restart), `the restart did not reuse the first load: ${report.restart}`);
  await network(false);

  // the limits are stated on the page, in the footer
  report.limits = await js("[...document.querySelectorAll('.limits li strong')].map((e) => e.textContent)");
  check(report.limits.length === 5 && report.limits[0] === "Not complete.", `the page states its limits as ${JSON.stringify(report.limits)}`);
  report.scope = await js("document.getElementById('scope-text').textContent");
  check(report.scope.includes(`${manifest.scope.projects.toLocaleString("en-US")} projects`) && /in 13 countries of Eastern Africa, South Asia and Central Asia/.test(report.scope), `the scope reads: ${report.scope}`);
  await js("document.querySelector('.limits').scrollIntoView({ block: 'center' })");
  await shot(`${report.profile}-limits`);
  await js("window.scrollTo(0, 0)");

  // the paper theme, kept across a reload
  await js("document.getElementById('theme').click()");
  await js(`document.querySelector('.question-list button[data-id="${first}"]').click()`);
  await until("document.querySelector('.badge')");
  await shot(`${report.profile}-paper`);
  report.theme_switch = await js("(() => { const b = document.getElementById('theme'); return { text: b.textContent, label: b.getAttribute('aria-label'), pressed: b.getAttribute('aria-pressed') } })()");
  check(report.theme_switch.text === "Theme: paper" && /Switch to the library theme/.test(report.theme_switch.label) && report.theme_switch.pressed === null, `the theme switch: ${JSON.stringify(report.theme_switch)}`);
  await send("Page.reload");
  await until("window.__explorer && document.querySelector('.badge')", 60000);
  check((await js("document.documentElement.dataset.theme")) === "paper", "the paper theme was not kept across a reload");
  await js("document.getElementById('theme').click()");
  await js(`history.replaceState(null, "", "#${first}/row=2")`);
  await send("Page.reload");
  report.row_address = await until("window.__explorer && !document.getElementById('trace').hidden && document.querySelector('#table-wrap tbody tr.selected') && { row: document.querySelector('#table-wrap tbody tr.selected').dataset.row, file: (document.querySelector('#trace-body h3') || {}).textContent }", 60000);
  check(report.row_address.row === "1", `a row's address opened row ${report.row_address.row}, not row 2`);
  await js(`history.replaceState(null, "", "#${first}/row=40")`);
  await send("Page.reload");
  report.row_address.far = await until("window.__explorer && document.querySelector('#table-wrap tbody tr.selected') && (() => { const tr = document.querySelector('#table-wrap tbody tr.selected'); const r = tr.getBoundingClientRect(); return { row: tr.dataset.row, shown: Boolean(tr.offsetParent), top: Math.round(r.top), bottom: Math.round(r.bottom), height: innerHeight } })()", 60000);
  await sleep(600); // a phone scrolls the row in smoothly
  Object.assign(report.row_address.far, await js("(() => { const r = document.querySelector('#table-wrap tbody tr.selected').getBoundingClientRect(); return { top: Math.round(r.top), bottom: Math.round(r.bottom) } })()"));
  check(report.row_address.far.row === "39" && report.row_address.far.shown && report.row_address.far.bottom > 0 && report.row_address.far.top < report.row_address.far.height, `row 40's address: ${JSON.stringify(report.row_address.far)}`);
  // the address of another row, typed into this tab while a trace is open: the browser fires popstate first,
  // which must not strip the row from the new address before the router reads it
  await js(`location.hash = "#${first}/row=3"`);
  report.row_address.typed = await until(`(() => { const tr = document.querySelector('#table-wrap tbody tr.selected');
    return tr && tr.dataset.row === "2" && !document.getElementById('trace').hidden ? location.hash : null })()`, 20000).catch(() => null);
  check(report.row_address.typed === `#${first}/row=3`, `a row address typed into an open tab gave ${report.row_address.typed}`);
  await js("document.getElementById('trace-close').click()");
  await until("document.getElementById('trace').hidden && !(history.state && history.state.trace)", 5000);
  await js(`location.hash = "#${first}/row=9999"`);
  report.row_address.past = await until("(() => { const m = document.querySelector('#answer-note .moved'); return m && m.textContent })()", 20000);
  check(/no row 9999/.test(report.row_address.past), `a row past the end: ${report.row_address.past}`);
  await js("location.hash = '#no-such-question'");
  report.wrong_address = await until("(() => { const m = document.querySelector('#answer-note .moved'); return m && { notice: m.textContent, hash: location.hash } })()", 20000);
  check(report.wrong_address.hash === `#${first}`, `a wrong question address left the address at ${report.wrong_address.hash}`);
  // "Write your own" opens the query box; picking a question closes it again, so the rows come first
  await js("document.getElementById('write-own').click()");
  await until("document.getElementById('query-box').open");
  if (phone) {
    // on a phone the editor heads the answer and is on the screen, and a failed query says so where it is seen
    await sleep(400);
    report.own_phone = await js("(() => { const t = document.getElementById('sparql').getBoundingClientRect(); return { editor: Math.round(t.top), height: innerHeight, before: document.getElementById('query-box').compareDocumentPosition(document.getElementById('table-wrap')) & 4 ? 'query first' : 'rows first' } })()");
    check(report.own_phone.editor >= 0 && report.own_phone.editor < report.own_phone.height - 100 && report.own_phone.before === "query first", `own query on a phone: ${JSON.stringify(report.own_phone)}`);
    await js(`(() => { const t = document.getElementById('sparql'); t.value = "SELECT * WHERE { ?s ?p }"; document.getElementById('run').click(); })()`);
    report.own_phone.failure = await until("(() => { const f = document.querySelector('#table-wrap .failed'); if (!f) return null; const r = f.getBoundingClientRect(); return { top: Math.round(r.top), bottom: Math.round(r.bottom) } })()", 10000);
    await sleep(300);
    Object.assign(report.own_phone.failure, await js("(() => { const r = document.querySelector('#table-wrap .failed').getBoundingClientRect(); return { top: Math.round(r.top), bottom: Math.round(r.bottom) } })()"));
    check(report.own_phone.failure.top >= 0 && report.own_phone.failure.top < report.own_phone.height, `a failed query on a phone is off the screen: ${JSON.stringify(report.own_phone.failure)}`);
  }
  await js(`document.querySelector('.question-list button[data-id="${first}"]').click()`);
  await until("document.querySelector('.badge')");
  check(!(await js("document.getElementById('query-box').open")), "the query box stayed open after a question was picked");

  const words = await js("document.body.innerText");
  check(!/\b(null|undefined|NaN|\[object Object\])\b/.test(words), "the page shows null, undefined, NaN or [object Object]");

  // an IRI of the graph resolves: /id/... -> 404.html -> the explorer's description of that resource
  if (server) {
    await send("Page.navigate", { url: new URL("id/organisation/world-bank", url).href });
    report.describe = await until(
      "(() => { const b = document.querySelector('.badge'); const n = document.querySelectorAll('#table-wrap tbody tr').length; return b && n ? { title: document.getElementById('answer-title').textContent, rows: n, hash: location.hash.slice(0, 40) } : null })()",
      60000,
    );
    check(/World Bank/.test(report.describe.title) && report.describe.rows > 100, `the organisation IRI described as ${JSON.stringify(report.describe)}`);
    report.describe.meta = await js("document.getElementById('result-meta').textContent");
    check(/^rows 1–500 of [\d,]+/.test(report.describe.meta), `the cut is not said at the top: ${report.describe.meta}`);
    await js("document.querySelector('#table-wrap .show-more').click()");
    report.describe.next = await until("(() => { const m = document.getElementById('result-meta').textContent; return /^rows 501–/.test(m) && m })()", 20000);
    const here = await js("location.hash");
    await js(`[...document.querySelectorAll('#table-wrap tbody a.term-link')].find((a) => a.hash.startsWith('#describe=') && a.hash !== ${JSON.stringify(here)}).click()`);
    report.follow = await until(
      `(() => { const n = document.querySelectorAll('#table-wrap tbody tr').length;
         return location.hash !== ${JSON.stringify(here)} && n && document.querySelector('.badge') ? decodeURIComponent(location.hash).slice(10) : null })()`,
      20000,
    );
    // as w3id redirects an IRI (D-017): #describe= with the path relative to the base
    await send("Page.navigate", { url: new URL("#describe=id/organisation/er/r-015a53c89378946c", url).href });
    report.w3id = await until(
      "(() => { const n = document.querySelectorAll('#table-wrap tbody tr').length; const t = document.getElementById('answer-title').textContent; return n && document.querySelector('.badge') && /Uzbekistan/.test(t) ? { title: t, rows: n } : null })()",
      60000,
    );
    check(/National Electric Grid of Uzbekistan/.test(report.w3id.title) && report.w3id.rows > 1, `a w3id path described as ${JSON.stringify(report.w3id)}`);
    await send("Page.navigate", { url: new URL("id/no-such-thing/x", url).href.replace("/id/", "/nowhere/") });
    report.not_found = await until("document.body && /nothing at this address/i.test(document.body.innerText) && { links: document.querySelectorAll('nav a').length, theme: document.documentElement.dataset.theme }", 10000);
    check(report.not_found.links === 4, `the missing-page page has ${report.not_found.links} page links`);
  }

  // without the engine: the stored answers, each hashed against the build's digest, and the trace still works
  await send("Page.navigate", { url: new URL(`?precomputed#${first}`, url).href });
  report.stored = await until("window.__explorer && window.__explorer.mode === 'stored' && document.querySelector('.badge') && { why: window.__explorer.why, badge: document.querySelector('.badge').textContent, rows: document.querySelectorAll('#table-wrap tbody tr').length }", 30000);
  check(/Matches the build's digest/.test(report.stored.badge) && report.stored.rows > 0, `stored answers: ${JSON.stringify(report.stored)}`);
  check(!(await js("!!document.querySelector('#engine-fill') && performance.getEntriesByType('resource').some((r) => /graph\\.nq\\.gz|web_bg\\.wasm/.test(r.name))")), "the stored mode still downloaded the graph or the engine");
  await js("document.querySelector('#table-wrap tbody tr').click()");
  report.stored.trace = await until("(() => { const s = document.querySelector('#trace-body .sha'); return s && s.textContent })()", 10000);
  check(/^[0-9a-f]{64}$/.test(report.stored.trace), `the stored mode's trace shows no SHA-256: ${report.stored.trace}`);
  await shot(`${report.profile}-stored`);
  await js("document.getElementById('write-own').click()");
  await js("document.getElementById('run').click()");
  report.stored.own = await until("(() => { const p = document.querySelector('#table-wrap .empty'); return p && p.textContent })()", 10000);
  check(/need the query engine/.test(report.stored.own), `the stored mode's own query: ${report.stored.own}`);

  // the ontology's IRIs resolve to its page: every class and property has an anchor
  await js("localStorage.setItem('kglab-theme', 'paper')");
  await send("Page.navigate", { url: new URL("ont/#Project", url).href });
  report.ontology = await until(
    "(() => { const t = document.readyState === 'complete' && document.getElementById('Project'); return t && { terms: document.querySelectorAll('section.term').length, label: t.querySelector('h3').textContent } })()",
    20000,
  );
  check(report.ontology.terms >= 90 && /kgl:Project/.test(report.ontology.label), `ontology page: ${JSON.stringify(report.ontology)}`);
  report.frame.ontology = await js(navLeft);
  report.ontology.target = await js("(() => { const h = document.querySelector('#Project h3').getBoundingClientRect(); const f = document.getElementById('find').getBoundingClientRect(); return { name_top: Math.round(h.top), bar_bottom: Math.round(f.bottom) } })()");
  check(report.ontology.target.name_top >= report.ontology.target.bar_bottom, `the term's name is under the find bar: ${JSON.stringify(report.ontology.target)}`);
  check((await js("document.documentElement.dataset.theme")) === "paper", "the paper theme did not follow the reader to the ontology page");
  await js("localStorage.removeItem('kglab-theme')");
  // nothing saved and a light system: the page opens in the paper theme
  await media("light");
  await send("Page.reload");
  await until("document.readyState === 'complete' && document.getElementById('Project')", 20000);
  check((await js("document.documentElement.dataset.theme")) === "paper", "a light system setting did not open the paper theme");
  await media("dark");
  report.ontology.find = await js(`(() => { const i = document.getElementById('find-input'); i.value = 'milestone'; i.dispatchEvent(new Event('input'));
    const vis = (e) => !e.closest('[hidden]');
    return { sections: [...document.querySelectorAll('section.term')].filter(vis).length, toc: [...document.querySelectorAll('.ont-toc p a')].filter(vis).length,
             empty_headings: [...document.querySelectorAll('.ont-body h2')].filter(vis).filter((h) => { for (let n = h.nextElementSibling; n && n.tagName !== 'H2'; n = n.nextElementSibling) if (vis(n)) return false; return true }).length } })()`);
  check(report.ontology.find.sections > 0 && report.ontology.find.toc === report.ontology.find.sections && report.ontology.find.empty_headings === 0, `the ontology find box: ${JSON.stringify(report.ontology.find)}`);
  await js("(() => { const i = document.getElementById('find-input'); i.value = ''; i.dispatchEvent(new Event('input')); })()");
  await sleep(300);
  await shot(`${report.profile}-ontology`);

  // the merges: every group listed under the banner that says none is verified by hand, and nothing wider than the screen
  await send("Page.navigate", { url: new URL("er/", url).href });
  report.merges = await until(
    "(() => { const b = document.readyState === 'complete' && document.querySelector('.proposal'); return b && { groups: document.querySelectorAll('section.group').length, banner: b.textContent.trim().slice(0, 40), wide: document.documentElement.scrollWidth - document.documentElement.clientWidth } })()",
    20000,
  );
  check(report.merges.groups >= 50 && /^Applied, not verified by hand/.test(report.merges.banner), `merges page: ${JSON.stringify(report.merges)}`);
  check(report.merges.wide <= 0, `the merges page is ${report.merges.wide}px wider than the screen`);
  report.frame.merges = await js(navLeft);
  report.merges.layout = await js(`(() => { window.scrollTo(0, 2500); const f = document.getElementById('find').getBoundingClientRect().top;
    const out = { height: document.documentElement.scrollHeight, find_top: Math.round(f) }; window.scrollTo(0, 0); return out })()`);
  check(report.merges.layout.find_top >= 0 && report.merges.layout.find_top < 80, `the merges find box scrolls away: ${JSON.stringify(report.merges.layout)}`);
  if (phone) check(report.merges.layout.height < 20000, `the merges page is ${report.merges.layout.height}px tall on a phone`);
  check(report.frame.ontology === report.frame.explorer && report.frame.merges === report.frame.explorer, `the page links move between pages: ${JSON.stringify(report.frame)}`);
  report.merges.top = await js(`(() => { const k = document.querySelector('.kicker'); const rg = document.createRange(); rg.selectNodeContents(k);
    const t = document.getElementById('theme').getBoundingClientRect(); const w = rg.getBoundingClientRect();
    return { name_right: Math.round(w.right), name_bottom: Math.round(w.bottom), switch_left: Math.round(t.left), switch_top: Math.round(t.top) } })()`);
  check(report.merges.top.name_right <= report.merges.top.switch_left || report.merges.top.name_bottom <= report.merges.top.switch_top, `the page name runs under the theme switch: ${JSON.stringify(report.merges.top)}`);
  report.merges.find = await js(`(() => { const i = document.getElementById('find-input'); i.value = 'world bank'; i.dispatchEvent(new Event('input'));
    return { box: !document.getElementById('find').hidden, count: document.getElementById('find-count').textContent, shown: [...document.querySelectorAll('section.group')].filter((s) => !s.hidden).length } })()`);
  check(report.merges.find.box && report.merges.find.shown >= 1 && report.merges.find.shown < report.merges.groups && report.merges.find.count === `${report.merges.find.shown} of ${report.merges.groups}`,
    `the find box on the merges page: ${JSON.stringify(report.merges.find)}`);
  check(report.merges.find.shown <= 10, `"world bank" keeps ${report.merges.find.shown} merge groups: the find box matches publishers, not only names`);
  report.merges.none = await js(`(() => { const i = document.getElementById('find-input'); i.value = 'zzzzqq'; i.dispatchEvent(new Event('input'));
    const n = document.getElementById('find-none'); return n && !n.hidden ? n.textContent : null })()`);
  check(Boolean(report.merges.none), "the merges page says nothing when no group matches");
  await js("(() => { const i = document.getElementById('find-input'); i.value = ''; i.dispatchEvent(new Event('input')); })()");
  await sleep(300);
  await shot(`${report.profile}-merges`);

  await send("Page.navigate", { url: "about:blank" });
  await send("Fetch.enable", { patterns: [{ urlPattern: "*web_bg.wasm*" }] }); // hold the engine's download
  const held = events.length;
  await send("Page.navigate", { url: new URL(`#${first}`, url).href });
  await until("document.querySelector('#table-wrap tbody tr[tabindex]') && /stored by the Python build/.test(document.getElementById('result-meta').textContent)", 30000);
  await js("document.querySelector('#table-wrap tbody tr').click()");
  report.early_trace = await until("(() => { const s = document.querySelector('#trace-body .sha'); return s && { sha: s.textContent.length, engine: Boolean(window.__explorer), hash: location.hash } })()", 10000);
  check(report.early_trace.sha === 64 && !report.early_trace.engine && report.early_trace.hash === `#${first}/row=1`, `a stored row while the engine loads: ${JSON.stringify(report.early_trace)}`);
  const paused = events.slice(held).find((e) => e.method === "Fetch.requestPaused");
  if (paused) await send("Fetch.continueRequest", { requestId: paused.params.requestId });
  await send("Fetch.disable");
  await until("window.__explorer && window.__explorer.ready && document.querySelector('.badge.ok')", 60000);
  report.early_trace.after = await js("({ open: !document.getElementById('trace').hidden, row: (document.querySelector('#table-wrap tbody tr.selected') || {}).dataset?.row, hash: location.hash })");
  check(report.early_trace.after.open && report.early_trace.after.row === "0", `the trace opened from a stored row did not stay when the engine arrived: ${JSON.stringify(report.early_trace.after)}`);

  const errors = events.filter(
    (e) =>
      e.method === "Runtime.exceptionThrown" ||
      (e.method === "Runtime.consoleAPICalled" && e.params.type === "error") ||
      (e.method === "Log.entryAdded" && e.params.entry.level === "error" && !expected404(e.params.entry)),
  );
  report.console_errors = errors.map((e) => e.params.exceptionDetails?.exception?.description || e.params.entry?.text || JSON.stringify(e.params.args));
  check(errors.length === 0, `console errors: ${report.console_errors.join(" | ")}`);
} catch (e) {
  failures.push(String(e.message || e));
} finally {
  report.failures = failures;
  report.ok = failures.length === 0;
  console.log(JSON.stringify(report, null, 1));
  try {
    ws.close();
  } catch {}
  proc.kill();
  if (server) server.close();
  await sleep(300);
  try {
    rmSync(profile, { recursive: true, force: true });
  } catch {}
  process.exit(report.ok ? 0 : 1);
}
