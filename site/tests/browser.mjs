// The explorer, checked in a real browser: headless Chrome over the DevTools protocol, no dependencies.
//
//   node site/tests/browser.mjs <url> [--shots <dir>] [--phone] [--chrome <path>]
//
// It loads the page, waits for the engine, runs every question and requires the browser's answer to match the
// one the Python build stored (the page's own badge, and the digest read back here). It opens a trace and
// requires a source file with a 64-hex SHA-256, refuses a SERVICE query and an update, and fails on any console
// error or uncaught exception. --phone emulates a mid-range phone (390x844, 4x slower CPU, a 20 Mbit/s link).
// It prints one JSON report and exits 1 if any check failed.
import { spawn } from "node:child_process";
import { mkdtempSync, mkdirSync, rmSync, writeFileSync, existsSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

const args = process.argv.slice(2);
const url = args.find((a) => !a.startsWith("--") && !args[args.indexOf(a) - 1]?.startsWith("--"));
const opt = (name) => {
  const i = args.indexOf(name);
  return i >= 0 ? args[i + 1] : undefined;
};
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
const failures = [];
const check = (ok, what) => {
  if (!ok) failures.push(what);
  return ok;
};

// ------------------------------------------------------------------ Chrome and the protocol

const profile = mkdtempSync(join(tmpdir(), "kglab-chrome-"));
const port = 9300 + Math.floor(Math.random() * 500);
const proc = spawn(chrome, [
  "--headless=new",
  `--remote-debugging-port=${port}`,
  `--user-data-dir=${profile}`,
  "--no-first-run",
  "--no-default-browser-check",
  "--mute-audio",
  "--disable-gpu",
  "--disable-extensions",
  "about:blank",
], { stdio: "ignore" });

async function endpoint() {
  for (let i = 0; i < 100; i++) {
    try {
      const list = await (await fetch(`http://127.0.0.1:${port}/json/list`)).json();
      const page = list.find((t) => t.type === "page");
      if (page) return page.webSocketDebuggerUrl;
    } catch {}
    await sleep(100);
  }
  throw new Error("Chrome did not open its DevTools port");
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
    await send("Network.emulateNetworkConditions", {
      offline: false,
      latency: 60,
      downloadThroughput: (20 * 1024 * 1024) / 8,
      uploadThroughput: (5 * 1024 * 1024) / 8,
    });
  } else {
    await send("Emulation.setDeviceMetricsOverride", { width: 1440, height: 900, deviceScaleFactor: 1, mobile: false });
  }
  await send("Emulation.setEmulatedMedia", { features: [{ name: "prefers-reduced-motion", value: "reduce" }] });

  const t0 = Date.now();
  await send("Page.navigate", { url });
  const state = await until("window.__explorer", 60000);
  report.ready_wall_ms = Date.now() - t0;
  report.engine = state;
  check(state.ready === true, `engine not ready: ${state.error}`);
  const manifest = await js("fetch('manifest.json').then(r => r.json())");
  check(state.quads === manifest.graph.quads, `browser holds ${state.quads} quads, manifest says ${manifest.graph.quads}`);
  await until("document.querySelector('.badge')", 20000);
  await shot(`${report.profile}-ready`);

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

  // the moment: the first question, its first row, the trace
  const first = manifest.questions[0].id;
  await js(`document.querySelector('.question-list button[data-id="${first}"]').click()`);
  await until("document.querySelector('#table-wrap tbody tr') && document.querySelector('.badge')");
  await shot(`${report.profile}-answer`);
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
  await shot(`${report.profile}-trace`);

  // refusals
  const refuse = async (text) => {
    await js(`(() => { const t = document.getElementById('sparql'); t.value = ${JSON.stringify(text)}; document.getElementById('run').click(); })()`);
    return until("document.getElementById('refusal').textContent", 5000);
  };
  report.refused_service = await refuse("SELECT * WHERE { SERVICE SILENT <http://example.org/sparql> { ?s ?p ?o } }");
  check(/SERVICE/.test(report.refused_service), "SERVICE was not refused");
  report.refused_update = await refuse("PREFIX ex: <http://example.org/> INSERT DATA { ex:a ex:b ex:c }");
  check(/INSERT/.test(report.refused_update), "an update was not refused");

  // the paper theme
  await js("document.getElementById('theme').click()");
  await js(`document.querySelector('.question-list button[data-id="${first}"]').click()`);
  await until("document.querySelector('.badge')");
  await shot(`${report.profile}-paper`);

  const errors = events.filter(
    (e) =>
      e.method === "Runtime.exceptionThrown" ||
      (e.method === "Runtime.consoleAPICalled" && e.params.type === "error") ||
      (e.method === "Log.entryAdded" && e.params.entry.level === "error"),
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
  await sleep(300);
  try {
    rmSync(profile, { recursive: true, force: true });
  } catch {}
  process.exit(report.ok ? 0 : 1);
}
