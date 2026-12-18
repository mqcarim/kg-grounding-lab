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
// ingest. On the way it checks what the owner relies on (the audit of 57372ca):
// - on an anchor it marks the rows, then presses the key the status line names to move on, and requires the
//   item to move on and the exported rows to be the keys pressed (B1);
// - a group left "not one" with no name ticked is exported, for the ingest to keep as unfinished (M1);
// - a verdict key pressed at once after the page moves on answers nothing (minor 1), nor does a double click
//   (the re-audit's N2);
// - once every row of an anchor is marked, N (the old key to move on) changes no row; a row selected with K
//   and marked again is named as changed (the re-audit's N1);
// - a second tab on the same pack stops, rather than overwrite what the first one gave (minor 5), and neither
//   exports nor imports until the pack is opened again (the re-audit's N3).
// It fails on any console error, uncaught exception or request that is not the page's own file, and prints one
// JSON report.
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
const lockout = async (p = page) => p.waitForTimeout(60 + await p.evaluate(() => LOCKOUT_MS));
const pressed = {};  // anchor id -> {row id: mark} as the keys gave them

// On an anchor whose rows are all marked: press the key the status line names, as the owner would.
async function followNext(id) {
  const said = await status();
  const key = /Next: (Enter|N)\b/.exec(said);
  if (!key) { report.errors.push("anchor " + id + ": the status names no key to move on: " + said); return; }
  const label = await page.locator("#nextkey").textContent();
  if (label !== key[1]) report.errors.push("anchor " + id + ": the Next button says " + label + ", the status " + key[1]);
  const before = await page.evaluate(() => pos);
  await page.keyboard.press(key[1] === "N" ? "n" : "Enter");
  if (await page.evaluate(() => pos) !== before + 1) report.errors.push("anchor " + id + ": " + key[1] + " did not move on");
}

// Answer the item shown, by its kind, with the keys the page names; returns the kind answered.
async function answer(n) {
  await lockout();
  const kind = await page.evaluate(() => items()[pos].kind);
  const rows = await page.evaluate(() => (items()[pos].rows || []).map((r) => r.id));
  const id = await page.evaluate(() => items()[pos].id);
  if (kind === "group") {
    if (n % 2) { await page.keyboard.press("x"); await page.keyboard.press("1"); await page.keyboard.press("n"); }
    else await page.keyboard.press("o");
  } else if (kind === "pair" || kind === "project-pair") await page.keyboard.press(n % 2 ? "d" : "s");
  else if (kind === "link") await page.keyboard.press(n % 3 === 2 ? "u" : n % 2 ? "w" : "c");
  else if (kind === "anchor") {
    if (!rows.length) await page.keyboard.press("s");
    else {
      pressed[id] = {};
      for (let i = 0; i < rows.length; i++) {
        const mark = i % 3 === 0 ? "yes" : i % 3 === 1 ? "no" : "unsure";
        await page.keyboard.press(mark[0]);
        pressed[id][rows[i]] = mark;
      }
      await page.keyboard.press("n");  // every row is marked: N must change none of them
      const now = await page.evaluate(() => verdicts[items()[pos].id].rows);
      if (JSON.stringify(Object.entries(now).sort()) !== JSON.stringify(Object.entries(pressed[id]).sort()))
        report.errors.push("anchor " + id + ": N changed a row after every row was marked");
      await page.keyboard.press("k"); await page.keyboard.press("u");  // select a row, and change it
      pressed[id][rows[0]] = "unsure";
      if (!/Row 1 changed from is it to unsure/.test(await status()))
        report.errors.push("anchor " + id + ": a changed row was not named: " + await status());
      await followNext(id);
    }
  }
  return kind;
}

async function exportTo(name) {
  const [download] = await Promise.all([page.waitForEvent("download"), page.keyboard.press("e")]);
  const path = join(out, name);
  writeFileSync(path, readFileSync(await download.path()));
  if (!/^[a-z-]+-verdicts-\d{4}-\d{2}-\d{2}-\d+\.jsonl$/.test(download.suggestedFilename()))
    report.errors.push("export named " + download.suggestedFilename());
  const lines = readFileSync(path, "utf8").split("\n").filter(Boolean).map((l) => JSON.parse(l));
  for (const l of lines) {
    if (pressed[l.item] && JSON.stringify(Object.entries(l.rows).sort()) !== JSON.stringify(Object.entries(pressed[l.item]).sort()))
      report.errors.push(name + ": the rows of " + l.item + " are not the keys pressed");
  }
  return lines.length;
}

// Two verdicts at once, by key or by a double click: the second must answer nothing, as the next item has only
// just appeared.
async function doubleAnswer(how) {
  await lockout();
  const at = await page.evaluate(() => items().findIndex((it, i, all) => it.kind === "pair" && i + 1 < all.length
    && all[i + 1].kind === "pair" && !verdicts[it.id] && !verdicts[all[i + 1].id]));  // the next is open too
  await page.evaluate((i) => go(i), at);
  await lockout();
  if (how === "key") { await page.keyboard.press("s"); await page.keyboard.press("s"); }
  else await page.locator("#choices button").first().dblclick();
  const [moved, nextDone] = await page.evaluate(() => [pos, !!verdicts[items()[pos].id]]);
  if (at < 0) report.errors.push("no two open pairs in a row to answer twice " + how);
  else if (moved !== at + 1 || nextDone) report.errors.push("a second " + how + " at once answered the next item unseen");
}

// A second tab on the same pack: once the first gives a verdict, the second stops and keeps nothing of its own.
async function twoTabs(file) {
  const other = await context.newPage();
  other.on("pageerror", (e) => report.errors.push("second tab: " + e.message));
  await other.goto(page_url);
  await other.setInputFiles("#open", file);
  await other.waitForFunction(() => document.getElementById("work").hidden === false);
  await page.keyboard.press("f");
  await answer(0);  // the first tab gives a verdict: the second hears of it
  await other.waitForFunction(() => stale === true, null, { timeout: 5000 })
    .catch(() => report.errors.push("the second tab did not see the first tab's verdict"));
  await lockout(other);
  const before = await other.evaluate(() => JSON.stringify(verdicts));
  await other.keyboard.press("o"); await other.keyboard.press("s"); await other.keyboard.press("y");
  if (await other.evaluate(() => JSON.stringify(verdicts)) !== before) report.errors.push("the stale tab took a verdict");
  if (!/another tab/.test(await other.locator("#status").textContent())) report.errors.push("the stale tab did not say why");
  await other.locator("#choices button").first().click();  // nor by mouse
  if (await other.evaluate(() => JSON.stringify(verdicts)) !== before) report.errors.push("the stale tab took a click");
  const download = other.waitForEvent("download", { timeout: 1500 }).then(() => true, () => false);
  await other.keyboard.press("e");
  if (await download) report.errors.push("the stale tab exported");
  await other.setInputFiles("#import", join(out, "pack-a-first.jsonl"));
  await other.waitForTimeout(300);
  if (await other.evaluate(() => JSON.stringify(verdicts)) !== before || !/another tab/.test(await other.locator("#status").textContent()))
    report.errors.push("the stale tab imported");
  await other.evaluate(() => window.dispatchEvent(new Event("beforeunload")));
  const kept = await page.evaluate(() => Object.keys(JSON.parse(localStorage.getItem(storageKey()))).length);
  if (kept !== await page.evaluate(() => Object.keys(verdicts).length)) report.errors.push("the stale tab overwrote the first");
  await other.setInputFiles("#open", file);  // opened again, it reads what the first tab saved and may go on
  await other.waitForFunction(() => /items loaded/.test(document.getElementById("status").textContent), null, { timeout: 5000 })
    .catch(() => report.errors.push("the second tab did not open the pack again"));
  if (await other.evaluate(() => stale || Object.keys(verdicts).length) !== kept) report.errors.push("the reopened tab is not current");
  await other.close();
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
  if (pack === "pack-a") {  // a group left "not one" with no name ticked: exported, unfinished
    const at = await page.evaluate(() => items().findIndex((it, i) => i > pos && it.kind === "group"));
    await page.evaluate((i) => go(i), at);
    await lockout();
    await page.keyboard.press("x"); await page.keyboard.press("n");
    await doubleAnswer("key");
    await doubleAnswer("click");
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
  if (pack === "pack-a") await twoTabs(file);
  report.packs[pack] = { sittings, kinds: [...kinds], answered, exported_first: first, resumed, kept, exported_second: second };
  if (!/already answered in this browser/.test(resumed)) report.errors.push(pack + ": the reload did not resume");
  if (second <= first) report.errors.push(pack + ": the second export holds no more than the first");
}
await browser.close();
process.stdout.write(JSON.stringify(report, null, 1) + "\n");
process.exit(report.errors.length ? 1 : 0);
