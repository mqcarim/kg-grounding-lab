// The explorer in the two other browser engines: Firefox (Gecko) and Safari's WebKit, through Playwright.
//
//   node site/tests/engines.mjs --dir _site [--engine firefox|webkit] [--shots <dir>]
//   node site/tests/engines.mjs <url> [...]
//   ... --dir _site --overlay site/src     serves the page's sources over a built site (no rebuild)
// KGLAB_SITE, when set, names the built site in place of --dir, and KGLAB_SITE_MODULES the site's node_modules
// (the mutation copies have neither of their own).
//
// browser.mjs checks the page in depth in Chrome. This runs the checks a second engine is most likely to break:
// the WebAssembly engine starts and holds every quad, every question gives the answer the Python build stored,
// a row traces to its file with a 64-hex SHA-256 and a licence, SERVICE and updates are refused, and nothing
// is written to the console as an error. WebKit runs as an iPhone (393x852, touch, mobile), so the card layout,
// the trace sheet and Back are checked where Safari users meet them; Firefox runs as a desktop.
// It prints one JSON report per engine and exits 1 if any check failed.
import { createServer } from "node:http";
import { existsSync, mkdirSync, readFileSync, statSync } from "node:fs";
import { extname, join, normalize, resolve, sep } from "node:path";
import { pathToFileURL } from "node:url";

const modules = process.env.KGLAB_SITE_MODULES;
const { devices, firefox, webkit } = modules
  ? await import(pathToFileURL(join(resolve(modules), "playwright", "index.mjs")).href)
  : await import("playwright");

const args = process.argv.slice(2);
const opt = (name) => {
  const i = args.indexOf(name);
  return i >= 0 ? args[i + 1] : undefined;
};
const VALUED = new Set(["--dir", "--engine", "--shots", "--overlay"]);
let url = args.find((a, i) => !a.startsWith("--") && !VALUED.has(args[i - 1]));
const shots = opt("--shots");
const ENGINES = { firefox, webkit };
const chosen = opt("--engine") ? [opt("--engine")] : Object.keys(ENGINES);
if (chosen.some((e) => !ENGINES[e])) {
  console.error(`unknown engine; pick one of ${Object.keys(ENGINES).join(", ")}`);
  process.exit(2);
}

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
    let file = normalize(join(root, decodeURIComponent(new URL(req.url, "http://x").pathname)));
    if (!file.startsWith(root + sep) && file !== root) return void res.writeHead(403).end();
    if (existsSync(file) && statSync(file).isDirectory()) file = join(file, "index.html");
    if (overlay) {
      const mine = join(overlay, file.slice(root.length));
      if (existsSync(mine) && statSync(mine).isFile()) file = mine;
    }
    if (!existsSync(file)) return void res.writeHead(404, { "content-type": TYPES[".html"] }).end("not found");
    const body = readFileSync(file);
    res.writeHead(200, { "content-type": TYPES[extname(file)] || "application/octet-stream", "content-length": body.length });
    res.end(body);
  });
  await new Promise((r) => server.listen(0, "127.0.0.1", r));
  url = `http://127.0.0.1:${server.address().port}/`;
}
if (!url) {
  console.error("usage: node site/tests/engines.mjs --dir _site [--engine firefox|webkit] [--shots dir]");
  process.exit(2);
}

// GitHub Pages answers an IRI path with 404.html and status 404; the router then moves on. That one is expected.
const expected404 = (text, where) => /404|Not Found/i.test(text) && /\/(id|vocab|nowhere)\//.test(where || "");

async function run(name) {
  const failures = [];
  const check = (ok, what) => {
    if (!ok) failures.push(what);
    return ok;
  };
  const phone = name === "webkit";
  const report = { engine: name, profile: phone ? "iPhone (393x852, touch)" : "desktop (1440x900)" };
  const browser = await ENGINES[name].launch();
  report.version = browser.version();
  const context = await browser.newContext(
    phone
      ? { ...devices["iPhone 15"], colorScheme: "dark", reducedMotion: "reduce", acceptDownloads: true }
      : { viewport: { width: 1440, height: 900 }, colorScheme: "dark", reducedMotion: "reduce", acceptDownloads: true },
  );
  const page = await context.newPage();
  const errors = [];
  let shooting = false;
  const ownStyle = (text) => shooting && /Refused to apply a stylesheet .* style-src/.test(text);
  page.on("pageerror", (e) => errors.push(`uncaught: ${e.message}`));
  page.on("console", (m) => {
    if (m.type() === "error" && !expected404(m.text(), m.location().url) && !ownStyle(m.text())) errors.push(`console: ${m.text()}`);
  });
  const shot = async (what) => {
    if (!shots) return;
    mkdirSync(shots, { recursive: true });
    // Playwright's WebKit screenshot injects a <style>, which the page's CSP refuses: that one refusal, and only
    // while a screenshot is taken, is the test's own (a run without --shots sees no refusal at all)
    shooting = true;
    try {
      await page.screenshot({ path: join(shots, `${name}-${what}.png`), caret: "initial" });
    } finally {
      shooting = false;
    }
  };
  // functions, never strings: the page's Content-Security-Policy refuses eval, and a test must not need it lifted
  const js = (fn, arg) => page.evaluate(fn, arg);
  const until = async (fn, arg, timeout = 30000) => {
    for (const t0 = Date.now(); Date.now() - t0 < timeout; await new Promise((r) => setTimeout(r, 50))) {
      const v = await page.evaluate(fn, arg).catch(() => undefined);
      if (v) return v;
    }
    throw new Error(`timed out after ${timeout} ms waiting for: ${String(fn).slice(0, 160)}`);
  };
  // the page's own click: on a phone the question list folds behind a button, and a trace hides the rail
  const press = (selector) => page.$eval(selector, (el) => el.click());
  const traceHidden = () => document.getElementById("trace").hidden;

  try {
    const t0 = Date.now();
    await page.goto(url);
    const state = await until(() => window.__explorer || null, undefined, 90000);
    report.ready_wall_ms = Date.now() - t0;
    report.engine_state = state;
    check(state.ready === true, `engine not ready: ${state.error}`);
    const manifest = await js(() => fetch("manifest.json").then((r) => r.json()));
    check(state.quads === manifest.graph.quads, `browser holds ${state.quads} quads, manifest says ${manifest.graph.quads}`);
    await until(() => document.querySelector(".badge"));
    await shot("ready");

    report.questions = [];
    for (const q of manifest.questions) {
      await press(`.question-list button[data-id="${q.id}"]`);
      const badge = await until((title) => {
        const b = document.querySelector(".badge");
        return document.getElementById("answer-title").textContent === title && b ? b.textContent : null;
      }, q.title);
      const rows = await js(() => document.querySelectorAll("#table-wrap tbody tr").length);
      report.questions.push({ id: q.id, rows_expected: q.expected.rows, rows_shown: rows, same: badge.includes("Same answer") });
      check(badge.includes("Same answer"), `${q.id}: ${badge}`);
      check(rows === Math.min(q.expected.rows, 500), `${q.id}: ${rows} rows shown, expected ${q.expected.rows}`);
    }

    // the moment: the first question, its first row, the trace with its file, licence and SHA-256
    const first = manifest.questions[0].id;
    await press(`.question-list button[data-id="${first}"]`);
    await until(() => document.querySelector(".badge") && document.querySelector("#table-wrap tbody tr"));
    if (phone) {
      report.layout = await js(() => {
        const td = document.querySelector("#table-wrap tbody td");
        const heads = [...document.querySelectorAll("#table-wrap thead th")].map((t) => t.getBoundingClientRect().right);
        return {
          wide: document.documentElement.scrollWidth - document.documentElement.clientWidth,
          display: getComputedStyle(td).display,
          heads: Math.round(Math.max(0, ...heads) - innerWidth),
        };
      });
      check(report.layout.wide <= 0, `the page is ${report.layout.wide}px wider than the phone`);
      check(report.layout.display === "grid", `rows are not cards on the phone: ${report.layout.display}`);
      check(report.layout.heads <= 0, `the hidden column names reach ${report.layout.heads}px past the screen`);
      await shot("answer");
      await page.tap("#table-wrap tbody tr >> nth=0");
    } else {
      await shot("answer");
      await page.click("#table-wrap tbody tr >> nth=0");
    }
    report.trace = await until(() => {
      const s = document.querySelector("#trace-body .sha");
      const lic = document.querySelector("#trace-body .licence");
      if (!s || !/^[0-9a-f]{64}$/.test(s.textContent)) return null;
      return {
        file: document.querySelector("#trace-body h3").textContent,
        sha256: s.textContent,
        licence: lic && lic.textContent,
        facts: document.querySelectorAll("#trace-body .facts tr").length,
      };
    });
    check(Boolean(report.trace.licence), "the trace shows no licence");
    check(report.trace.facts > 0, "the trace shows no facts from the file");
    report.trace.address = await js(() => location.hash);
    check(report.trace.address === `#${first}/row=1`, `the traced row's address is ${report.trace.address}`);
    // the answer is one stop in the tab order: the row just opened, and none of the others
    report.tab_stops = await js(() => [...document.querySelectorAll('#table-wrap tbody tr[tabindex="0"]')].map((tr) => tr.dataset.row));
    check(report.tab_stops.length === 1 && report.tab_stops[0] === "0", `rows in the tab order after a pick: ${report.tab_stops}`);
    await shot("trace");
    if (phone) {
      // the trace is a sheet on a phone; Back closes it and keeps the question
      await page.goBack();
      await until(traceHidden, undefined, 5000).catch(() => null);
      report.sheet_back = await js(() => ({ hidden: document.getElementById("trace").hidden, hash: location.hash }));
      check(report.sheet_back.hidden && report.sheet_back.hash === `#${first}`, `Back on the trace sheet: ${JSON.stringify(report.sheet_back)}`);
    } else {
      await page.click("#trace-close");
      await until(traceHidden, undefined, 5000);
      // the keyboard: arrows move between rows, Enter opens the trace, Escape closes it
      await page.focus("#table-wrap tbody tr >> nth=0");
      await page.keyboard.press("ArrowDown");
      check((await js(() => document.activeElement.dataset.row)) === "1", "ArrowDown did not move to the next row");
      await page.keyboard.press("Enter");
      await until(() => !document.getElementById("trace").hidden, undefined, 5000);
      await page.keyboard.press("Escape");
      check(await js(traceHidden), "Escape did not close the trace");
      // a click on another row moves the one tab stop there, away from the row the keys left it on
      await page.click('#table-wrap tbody tr[data-row="2"]');
      await until(() => !document.getElementById("trace").hidden, undefined, 5000);
      report.tab_stops_after_click = await js(() => [...document.querySelectorAll('#table-wrap tbody tr[tabindex="0"]')].map((tr) => tr.dataset.row));
      check(report.tab_stops_after_click.join() === "2", `rows in the tab order after a click on row 3: ${report.tab_stops_after_click}`);
      await page.click("#trace-close");
    }

    // refusals: the box is read-only and never calls out
    const ask = async (text) => {
      await page.$eval("#sparql", (t, v) => { t.value = v; }, text);
      await press("#run");
    };
    const refusal = () => document.getElementById("refusal").textContent;
    await ask("SELECT * WHERE { SERVICE SILENT <http://example.org/sparql> { ?s ?p ?o } }");
    report.refused_service = await until(refusal, undefined, 5000);
    check(/SERVICE/.test(report.refused_service), "SERVICE was not refused");
    await ask("PREFIX ex: <http://example.org/> INSERT DATA { ex:a ex:b ex:c }");
    report.refused_update = await until((before) => { const t = refusal(); return t && t !== before ? t : null; }, report.refused_service, 5000)
      .catch(() => js(refusal));
    check(/INSERT/.test(report.refused_update), "an update was not refused");
    // a query that does not parse is shown as a failure, with the parser's own words folded away
    await ask("SELECT WHERE {");
    report.parse_error = await until(() => {
      const f = document.querySelector("#table-wrap .failed, #answer .failed");
      const pre = f && f.querySelector("details pre");
      return f && pre && pre.textContent ? { lead: f.querySelector("p").textContent, words: pre.textContent.slice(0, 80) } : null;
    }, undefined, 10000).catch(() => null);
    check(Boolean(report.parse_error), "a query that does not parse shows no failure with the parser's words");
    // and a query of one's own runs on the live engine
    await ask("SELECT (COUNT(*) AS ?n) WHERE { GRAPH ?g { ?s ?p ?o } }");
    report.own_query = await until(() => {
      const c = document.querySelector("#table-wrap tbody td");
      return c && /^[0-9,]+$/.test(c.textContent) ? c.textContent : null;
    });
    check(/^[0-9,]+$/.test(report.own_query), `a query of one's own answered ${JSON.stringify(report.own_query)}`);
    // the prefixes the page prints are declared for a query that forgot them, and said so; the query is kept in
    // the address, and every row comes out as CSV
    const titles = "SELECT ?title WHERE { ?p a kgl:Project ; dct:title ?title } ORDER BY ?title LIMIT 3";
    await ask(titles);
    report.own_prefixes = await until(() => {
      const note = [...document.querySelectorAll("#result-meta .from-note")].map((n) => n.textContent).find((t) => /Declared for you/.test(t));
      return note && document.querySelectorAll("#table-wrap tbody tr").length === 3 ? { note, hash: location.hash } : null;
    });
    check(/PREFIX kgl:, PREFIX dct:/.test(report.own_prefixes.note), `undeclared prefixes: ${report.own_prefixes.note}`);
    check(report.own_prefixes.hash === `#own=${encodeURIComponent(titles)}`, `the own query's address is ${report.own_prefixes.hash}`);
    const [download] = await Promise.all([page.waitForEvent("download"), press(".download")]);
    const csv = readFileSync(await download.path(), "utf8").split("\r\n");
    report.csv = { file: download.suggestedFilename(), lines: csv.length, head: csv[0] };
    check(report.csv.file === "query.csv" && report.csv.head === "title" && report.csv.lines === 5 && csv[4] === "", `the CSV: ${JSON.stringify(report.csv)}`);
    // the theme switch changes the page and is remembered on the next visit
    const before = await js(() => document.documentElement.dataset.theme);
    await press(".theme");
    const after = await js(() => ({ theme: document.documentElement.dataset.theme, kept: localStorage.getItem("kglab-theme") }));
    await page.reload();
    await until(() => window.__explorer || null, undefined, 90000);
    report.theme = { before, after: after.theme, kept: after.kept, reloaded: await js(() => document.documentElement.dataset.theme) };
    check(before !== after.theme && after.kept === after.theme && report.theme.reloaded === after.theme, `the theme switch: ${JSON.stringify(report.theme)}`);
  } catch (e) {
    failures.push(`run stopped: ${e.message.split("\n")[0]}`);
  }
  report.console_errors = errors;
  check(errors.length === 0, `console errors: ${errors.join(" | ")}`);
  report.failures = failures;
  report.ok = failures.length === 0;
  await browser.close();
  return report;
}

const reports = [];
for (const name of chosen) reports.push(await run(name));
server?.close();
console.log(JSON.stringify(reports, null, 1));
process.exit(reports.every((r) => r.ok) ? 0 : 1);
