// The verification packs' page, checked in a real browser (Playwright, pinned in site/package-lock.json, driving
// the system's Chrome):
//
//   node tools/labelling/tests/pack-browser.mjs --out <dir> [--shots <dir>] [--chrome <path>]
//
// For each committed pack in data/packs/v1/ it opens tools/labelling/pack.html from the file system, opens the
// pack, answers the first items of every sitting with the keyboard as the owner would (every kind of item: a
// group, a pair, an anchor with rows and one with none, a link, a project pair), exports, reloads the page,
// opens the pack again and requires the answers to be there (resume), then answers one more item and exports
// again. The exports go to <out>/<pack>-first.jsonl and <out>/<pack>-second.jsonl for the Python test to
// ingest. It fails on any console error, uncaught exception or request that is not the page's own file, and
// prints one JSON report.
import { createRequire } from "node:module";
import { existsSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const repo = resolve(here, "..", "..", "..");
const require = createRequire(join(repo, "site", "package.json"));
const { chromium } = require("playwright");

const args = process.argv.slice(2);
const opt = (name) => { const i = args.indexOf(name); return i >= 0 ? args[i + 1] : undefined; };
const out = opt("--out"), shots = opt("--shots");
const CHROMES = [opt("--chrome"), process.env.CHROME, "C:/Program Files/Google/Chrome/Application/chrome.exe",
  "/usr/bin/google-chrome", "/usr/bin/chromium", "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"].filter(Boolean);
const chrome = CHROMES.find((p) => existsSync(p));
if (!out || !chrome) {
  console.error("usage: node tools/labelling/tests/pack-browser.mjs --out <dir> [--shots <dir>] [--chrome <path>]"
    + (chrome ? "" : " (no Chrome found)"));
  process.exit(2);
}
mkdirSync(out, { recursive: true });
if (shots) mkdirSync(shots, { recursive: true });

const page_url = pathToFileURL(join(repo, "tools", "labelling", "pack.html")).href;
const PACKS = ["pack-a", "enrichment", "pack-b", "census"];
const report = { chrome, packs: {}, errors: [] };

const browser = await chromium.launch({ executablePath: chrome, headless: true });
const context = await browser.newContext({ acceptDownloads: true, viewport: { width: 1280, height: 900 } });
const page = await context.newPage();
page.on("console", (m) => { if (m.type() === "error") report.errors.push("console: " + m.text()); });
page.on("pageerror", (e) => report.errors.push("page: " + e.message));
const own = (u) => decodeURI(u).toLowerCase() === decodeURI(page_url).toLowerCase();
page.on("request", (r) => { if (!own(r.url())) report.errors.push("request: " + r.url()); });

const status = () => page.locator("#status").textContent();

// Answer the item shown, by its kind, with the keys the page names; returns the kind answered.
async function answer(n) {
  const kind = await page.evaluate(() => items()[pos].kind);
  const rows = await page.evaluate(() => (items()[pos].rows || []).length);
  if (kind === "group") {
    if (n % 2) { await page.keyboard.press("x"); await page.keyboard.press("1"); await page.keyboard.press("n"); }
    else await page.keyboard.press("o");
  } else if (kind === "pair" || kind === "project-pair") await page.keyboard.press(n % 2 ? "d" : "s");
  else if (kind === "link") await page.keyboard.press(n % 3 === 2 ? "u" : n % 2 ? "w" : "c");
  else if (kind === "anchor") {
    if (!rows) await page.keyboard.press("s");
    else {
      for (let i = 0; i < rows; i++) await page.keyboard.press(i === 0 ? "y" : "n");
      await page.keyboard.press("Enter");
    }
  }
  return kind;
}

async function exportTo(name) {
  const [download] = await Promise.all([page.waitForEvent("download"), page.keyboard.press("e")]);
  const path = join(out, name);
  writeFileSync(path, readFileSync(await download.path()));
  return readFileSync(path, "utf8").split("\n").filter(Boolean).length;
}

for (const pack of PACKS) {
  const file = join(repo, "data", "packs", "v1", pack + ".json");
  await page.goto(page_url);
  await page.evaluate(() => localStorage.clear());
  await page.goto(page_url);
  await page.setInputFiles("#open", file);
  await page.waitForFunction(() => document.getElementById("work").hidden === false);
  const sittings = await page.evaluate(() => pack.sittings.length);
  const kinds = new Set();
  let answered = 0;
  for (let s = 0; s < sittings; s++) {
    if (sittings > 1) await page.selectOption("#sitting", String(s));
    for (let n = 0; n < 4; n++) {
      kinds.add(await answer(n)); answered++;
      if (shots && n === 0) await page.screenshot({ path: join(shots, `${pack}-${s}.png`), fullPage: true });
    }
  }
  // reach the kinds the first items do not show: a group (one, and not one), an anchor with no row
  const extra = { "pack-a": [["group", 0], ["group", 1]], "pack-b": [["anchor-empty", 0]] }[pack] || [];
  for (const [want, n] of extra) {
    const at = await page.evaluate((w) => items().findIndex((it, i) => i > pos && (w === "anchor-empty"
      ? it.kind === "anchor" && !it.rows.length : it.kind === w)), want);
    await page.evaluate((i) => go(i), at);
    if (shots) await page.screenshot({ path: join(shots, `${pack}-${want}-${n}.png`), fullPage: true });
    kinds.add(want + ": " + await answer(n)); answered++;
  }
  const first = await exportTo(pack + "-first.jsonl");
  await page.reload();
  await page.setInputFiles("#open", file);
  await page.waitForFunction(() => document.getElementById("work").hidden === false);
  const resumed = await status();
  const kept = await page.evaluate(() => allItems(pack).filter((it) => isDone(it, verdicts[it.id])).length);
  await page.keyboard.press("f");
  kinds.add(await answer(0));
  const second = await exportTo(pack + "-second.jsonl");
  report.packs[pack] = { sittings, kinds: [...kinds], answered, exported_first: first, resumed, kept, exported_second: second };
  if (!/already answered in this browser/.test(resumed)) report.errors.push(pack + ": the reload did not resume");
  if (second <= first) report.errors.push(pack + ": the second export holds no more than the first");
}
await browser.close();
process.stdout.write(JSON.stringify(report, null, 1) + "\n");
process.exit(report.errors.length ? 1 : 0);
