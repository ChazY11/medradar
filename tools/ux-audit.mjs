#!/usr/bin/env   node
/**
 * ux-audit.mjs — measure the pages a reader actually opens, in a real browser, and fail when one regresses.
 *
 * **Why this file exists.** Three rounds in a row (546 on `/daily`, 551 on `/`, 553 on `/trials`) fixed the same
 * defect: a screenful of editorial explanation standing in front of the intelligence, because `/` and `/trials` had
 * never been opened on a phone. Each was found by hand, after it had shipped. A fourth page would have been found the
 * same way.
 *
 * So the measurement moves into a tool. It drives the already-running Chrome over CDP — no Playwright, no npm
 * install, no new dependency — and reports, per page:
 *
 *   - screens           how tall the page is, in viewports
 *   - firstContent      y of the first row a reader came for, in px
 *   - proseBefore       characters of prose printed above that row
 *   - horizScroll       whether the document itself scrolls sideways (tables that scroll are fine)
 *   - tinyTargets       interactive elements under 28px tall, excluding inline links
 *
 * `--baseline FILE` compares against a recorded report and exits 2 on a regression, so this can gate a deploy.
 *
 * Usage:
 *   node tools/ux-audit.mjs                       # print a report for every page
 *   node tools/ux-audit.mjs --json out.json       # write it, to compare later
 *   node tools/ux-audit.mjs --baseline out.json   # fail on regression
 *   node tools/ux-audit.mjs --width 1440          # a different viewport
 */

import { writeFileSync, readFileSync, existsSync } from "node:fs";

// ---------------------------------------------------------------- arguments
const argv = process.argv.slice(2);
const arg = (name, fallback) => {
  const i = argv.indexOf(name);
  return i >= 0 && argv[i + 1] ? argv[i + 1] : fallback;
};
const HOST = arg("--host", "127.0.0.1:9222");
const BASE = arg("--base", "http://127.0.0.1:8791");
const WIDTH = Number(arg("--width", "390"));
const HEIGHT = Number(arg("--height", "844"));
const JSON_OUT = arg("--json", "");
const BASELINE = arg("--baseline", "");

const PAGES = [
  "/",
  "/daily",
  "/trials",
  "/intel",
  "/sources",
  "/areas",
  "/map",
  "/paper",
  "/company?q=ABBOTT",
];

// ---------------------------------------------------------------- CDP, by hand
let nextId = 1;
const pending = new Map();

function connect(url) {
  return new Promise((resolve, reject) => {
    const ws = new WebSocket(url);
    ws.addEventListener("open", () => resolve(ws));
    ws.addEventListener("error", (e) => reject(new Error("CDP connect failed: " + (e.message || "error"))));
    ws.addEventListener("message", (ev) => {
      let msg;
      try { msg = JSON.parse(ev.data); } catch { return }
      if (msg.id && pending.has(msg.id)) {
        const { resolve: done, reject: fail } = pending.get(msg.id);
        pending.delete(msg.id);
        if (msg.error) fail(new Error(msg.error.message || "CDP error"));
        else done(msg.result);
      }
    });
  });
}

function send(ws, method, params = {}) {
  const id = nextId++;
  return new Promise((resolve, reject) => {
    pending.set(id, { resolve, reject });
    ws.send(JSON.stringify({ id, method, params }));
    setTimeout(() => {
      if (pending.has(id)) { pending.delete(id); reject(new Error(method + " timed out")) }
    }, 30000);
  });
}

// ---------------------------------------------------------------- one page
const MEASURE = `(() => {
  const vw = window.innerWidth;
  const vh = window.innerHeight;
  const de = document.documentElement;

  // The first row a reader actually came for. Ordered by how specific the selector is, so a page with a list
  // reports its list rather than a stat card that happens to be first in the DOM.
  //
  // Round 554c. **/map was reported at 949 when its content started at 720.** The selector reached a table row
  // before it reached the technology diagram, so the first "content" it found sat *below* a 434px SVG that is itself
  // the page's main visual. That is the tool mis-measuring, not the page being slow — the same class of error as the
  // three bad measurements made by hand earlier in the session. Diagrams now count as content, and they come before
  // tables because a table below a diagram is the detail.
  const CONTENT = 'ol.daily-list > li, main svg, main .tech-map-wrap, main figure, main article, main table tbody tr, main .stat, main ul.small > li, main ol > li';
  const content = document.querySelector(CONTENT);
  const contentTop = content ? Math.round(content.getBoundingClientRect().top + window.scrollY) : null;

  // Prose printed above that row: the paragraphs a reader has to get past.
  const proseAbove = (y) => {
    if (y === null) return 0;
    let chars = 0;
    for (const el of document.querySelectorAll('main p, main div.gap')) {
      const top = el.getBoundingClientRect().top + window.scrollY;
      if (top >= y - 4) continue;
      // Skip anything that is itself content, and anything inside a collapsed disclosure.
      if (el.closest('details:not([open])')) continue;
      if (el.querySelector('table, ol, ul')) continue;
      chars += (el.textContent || '').trim().length;
    }
    return chars;
  };

  // Interactive elements too small to hit.
  //
  // Round 555b. **The exemption rule was wrong in a way that produced work.** WCAG 2.5.8 exempts a link *inside a
  // sentence* — 「最新 · 前一天 2026-12-08 →」 is a label and a link in one paragraph, and a thumb aiming at the end of
  // that line is aiming at the link. The first version compared character counts (parent text > link text + 8), so a
  // four-character lead-in 「最新 · 」 fell one character short of the threshold and was reported as a defect. Six of
  // the seven targets flagged on the daily page were the date strip, which *was* real and is now 42px; the remaining
  // two were this false positive.
  //
  // NOTE: this block lives inside a template literal. Never write a backtick, or a dollar-brace, in these comments -
  // both terminate or interpolate the string, and the resulting error points at a line far below the mistake. That
  // happened three times while writing this file.
  //
  // The honest test is structural: does the parent hold text outside the link? That is what "inside a sentence" means.
  // Table cells are excluded from the exemption on purpose — a link alone in a table cell is a data link, not prose,
  // and it is counted separately (tinyInTable) with its own limit, because a 44px row height would stop a table from
  // being a table.
  const hasSiblingText = (el) => {
    const p = el.parentElement;
    if (!p) return false;
    let text = '';
    for (const node of p.childNodes) {
      if (node.nodeType === 3) text += node.textContent;
    }
    return text.replace(/\s+/g, '').length >= 3;
  };
  const inTable = (el) => !!el.closest('td, th');
  // SVG nodes are drawn labels, not DOM controls: their size is set by the diagram's layout, and growing them
  // would redraw the diagram. They are reported but not counted, because the fix would be a different diagram.
  const inSvg = (el) => !!el.closest('svg');
  const targets = [...document.querySelectorAll('main a, main button, main summary')]
    .filter(el => el.getBoundingClientRect().height > 0)
    .filter(el => !inTable(el) || el.tagName !== 'A')
    .filter(el => !inSvg(el));
  const exempt = targets.filter(el => hasSiblingText(el));
  const counted = targets.filter(el => !hasSiblingText(el));
  const tiny = counted.filter(el => el.getBoundingClientRect().height < 28);
  // A link whose ::after expends its hit area counts as fixed: the box stays 17px, the target does not.
  const expanded = (el) => {
    const cs = getComputedStyle(el, '::after');
    return cs && cs.position === 'absolute';
  };
  const tableLinks = [...document.querySelectorAll('main td a, main th a')]
    .filter(el => !expanded(el))
    .filter(el => el.getBoundingClientRect().height > 0)
    .filter(el => el.getBoundingClientRect().height < 28);
  void exempt;

  const fontSizes = [...new Set([...document.querySelectorAll('main *')]
    .map(el => getComputedStyle(el).fontSize))].length;

  // Round 578. Characters behind a closed <details> element. Measured on the dated brief 2026-12-09: 12,097 of
  // 24,140 — half the brief. A fold is where the page puts the part a reader may not need; a page that keeps 50%
  // there is one where the reader's ten minutes may be spent opening things, or not spent at all.
  const foldedChars = [...document.querySelectorAll('details:not([open])')]
    .reduce((sum, d) => sum + (d.textContent || "").length, 0);

  return {
    screens: +(de.scrollHeight / vh).toFixed(1),
    docHeight: de.scrollHeight,
    firstContent: contentTop,
    // Round 577. **This field has been computed since the tool was written and never read.**
    //
    // The LIMITS.firstContent limit is 900 and it was the only opening-screen check. It is a hardcoded pixel count.
    // On a 1440x900 window the real viewport is **798px** (scrollbar, browser chrome), so a first row at 850 passed
    // the audit while sitting 52px below the fold. Worse, on 2026-12-09 the front page's first headline was at
    // **1046px** — past both numbers — and nothing noticed, because the audit only ran when someone remembered.
    //
    // The boolean is what the metric always meant: is the row the reader came for inside the opening screen?
    firstContentBelowFold: contentTop !== null && contentTop > vh,
    viewportHeight: vh,
    proseBefore: proseAbove(contentTop),
    horizScroll: de.scrollWidth > vw + 1,
    docScrollWidth: de.scrollWidth,
    viewportWidth: vw,
    tinyTargets: tiny.length,
    tinyExamples: tiny.slice(0, 4).map(el => (el.textContent || '').trim().slice(0, 14)),
    tinyInTable: tableLinks.length,
    interactive: counted.length,
    // Round 578. **The acceptance criterion is a duration and the audit measured pixels.**
    //
    // The founder's test is 「假设一家医疗器械企业的研发总监每天早晨只有10分钟时间…不进行任何搜索」. Measured
    // 2026-12-09 at 1440x900: the front page carried **6,244 visible characters** (10.4 min at 600 chars/min) and
    // 924 more folded away (11.9 min if opened). The filtered view carried 4,276 (7.1 min). Nobody had ever put
    // that number on the report, so no change could be judged against it.
    //
    // 600 chars/min is the conservative end of Chinese reading speed for prose; the number is a floor, not a target.
    // Folding counts separately because a reader who does not open a fold never spends that time — but a page whose
    // folds are 50% of its text (the dated brief measured 12,097 of 24,140) is one where the interesting half is
    // hidden.
    visibleMinutes: +((document.body.innerText || "").length / 600).toFixed(1),
    foldedChars: foldedChars,
    foldedShare: (() => {
      const vis = (document.body.innerText || "").length;
      const folded = foldedChars;
      return vis + folded ? +(100 * folded / (vis + folded)).toFixed(0) : 0;
    })(),
    fontSizes,
    scripts: document.scripts.length,
  };
})()`;

async function auditPage(ws, path) {
  const url = BASE + path;
  await send(ws, "Emulation.setDeviceMetricsOverride", {
    width: WIDTH, height: HEIGHT, deviceScaleFactor: 1, mobile: WIDTH < 720,
  });
  await send(ws, "Page.navigate", { url });
  // Wait for load: poll readyState instead of sleeping a fixed time.
  for (let i = 0; i < 60; i++) {
    const r = await send(ws, "Runtime.evaluate", { expression: "document.readyState", returnByValue: true });
    if (r.result && r.result.value === "complete") break;
    await new Promise(r2 => setTimeout(r2, 150));
  }
  const measured = await send(ws, "Runtime.evaluate", { expression: MEASURE, returnByValue: true });
  if (measured.exceptionDetails) {
    throw new Error(measured.exceptionDetails.text || "evaluate failed");
  }
  return { path, ...measured.result.value };
}

// ---------------------------------------------------------------- thresholds
// A page fails when a reader has to get past a screenful of prose, or when the document itself slides sideways.
const LIMITS = {
  proseBefore: 1200,      // characters of prose above the first real row
  firstContent: 900,      // px above which the first row is off the opening screen
  tinyTargets: 6,         // page-level controls under 28px (a link alone in a paragraph)
  tinyInTable: 40,        // links inside table cells - a 44px row would stop a table being a table
  fontSizes: 12,          // distinct sizes in main — more is noise, not hierarchy
};

// Round 556. **Hit-target size is a touch requirement; a mouse does not need 44px.**
//
// The desktop run at 1440x900 reported three failures — /trials 66, /areas 68, /map 141 — and every one was a link
// inside a table cell, which is exactly what the mobile rule was written for. On a 1440px screen those links are
// 17px tall and a mouse hits them without effort; the CSS that expands their hit area is inside a max-width: 560px
// query, so it is correctly absent there. Reporting it at 1440 is the tool asking the wrong question at the wrong
// width, not the page being wrong.
//
// WCAG 2.5.8 is scoped to pointer inputs that are imprecise. Below 720px the page is treated as touch and both target
// limits apply; above it, neither does.
const TOUCH = WIDTH < 720;

function violations(report) {
  const out = [];
  for (const page of report.pages) {
    for (const [key, limit] of Object.entries(LIMITS)) {
      if (!TOUCH && key.startsWith("tiny")) continue;
      const value = page[key];
      if (value === null || value === undefined) continue;
      if (value > limit) out.push({ path: page.path, metric: key, value, limit });
    }
    // Round 577. **The opening screen has a real boundary and the pixel limit did not use it.**
    //
    // `LIMITS.firstContent` is 900px; the measured viewport on a 1440x900 window is 798px. Anything between the two
    // passed. This check uses the viewport itself, which is the thing a reader's screen actually is, and it is the
    // condition the field `firstContentBelowFold` has encoded since the first version without anyone reading it.
    if (page.firstContentBelowFold) {
      out.push({
        path: page.path,
        metric: "firstContentBelowFold",
        value: page.firstContent,
        limit: page.viewportHeight ?? "viewport",
      });
    }
    if (page.horizScroll) out.push({ path: page.path, metric: "horizScroll", value: true, limit: false });
  }
  return out;
}

// ---------------------------------------------------------------- main
const listRes = await fetch(`http://${HOST}/json/list`);
const targets = await listRes.json();
const page = targets.find(t => t.type === "page");
if (!page) {
  console.error("no page target at " + HOST + " — is Chrome running with --remote-debugging-port?");
  process.exit(3);
}
const ws = await connect(page.webSocketDebuggerUrl);
await send(ws, "Page.enable");
await send(ws, "Runtime.enable");

const report = { at: new Date().toISOString(), base: BASE, width: WIDTH, height: HEIGHT, pages: [] };
for (const path of PAGES) {
  try {
    report.pages.push(await auditPage(ws, path));
  } catch (err) {
    report.pages.push({ path, error: String(err.message || err).slice(0, 120) });
  }
}
ws.close();

// ---------------------------------------------------------------- output
const pad = (s, n) => String(s).padStart(n);
console.log(`\n  UX audit · ${BASE} · ${WIDTH}x${HEIGHT}\n`);
console.log(`  ${"page".padEnd(22)} ${pad("screens", 7)} ${pad("first", 7)} ${pad("prose", 7)} ${pad("min", 6)} ${pad("fold%", 6)} ${pad("tiny", 5)} ${pad("fonts", 5)} ${pad("js", 4)}`);
console.log("  " + "-".repeat(72));
for (const p of report.pages) {
  if (p.error) { console.log(`  ${p.path.padEnd(22)} ${p.error}`); continue }
  console.log(`  ${p.path.padEnd(22)} ${pad(p.screens, 7)} ${pad(p.firstContent ?? "-", 7)} ${pad(p.proseBefore, 7)} ${pad(p.visibleMinutes ?? "-", 6)} ${pad(p.foldedShare ?? "-", 6)} ${pad(p.tinyTargets, 5)} ${pad(p.fontSizes, 5)} ${pad(p.scripts, 4)}`);
}

const bad = violations(report);
console.log();
if (bad.length === 0) {
  console.log("  no violations");
} else {
  for (const v of bad) console.log(`  ! ${v.path} ${v.metric} = ${v.value} (limit ${v.limit})`);
}

if (JSON_OUT) {
  writeFileSync(JSON_OUT, JSON.stringify(report, null, 2), "utf8");
  console.log(`\n  wrote ${JSON_OUT}`);
}

let regressed = [];
if (BASELINE && existsSync(BASELINE)) {
  const base = JSON.parse(readFileSync(BASELINE, "utf8"));
  const byPath = new Map(base.pages.map(p => [p.path, p]));
  for (const p of report.pages) {
    const b = byPath.get(p.path);
    if (!b || b.error || p.error) continue;
    // Screens may grow 10%; the first-content position may not grow at all beyond 100px of slack.
    if (p.screens > b.screens * 1.1 + 0.5) {
      regressed.push(`${p.path}: screens ${b.screens} -> ${p.screens}`);
    }
    if (b.firstContent !== null && p.firstContent !== null && p.firstContent > b.firstContent + 100) {
      regressed.push(`${p.path}: firstContent ${b.firstContent} -> ${p.firstContent}`);
    }
    if (p.proseBefore > b.proseBefore + 300) {
      regressed.push(`${p.path}: proseBefore ${b.proseBefore} -> ${p.proseBefore}`);
    }
    // Round 578. **The acceptance criterion is a duration, so growth in reading time is a regression.**
    //
    // An absolute limit would be wrong here: the dated brief is 20.1 minutes because it carries 44 items, and the
    // sources page is 21.9 because it is a reference document. Both are legitimate. What is not legitimate is either
    // one **getting longer** without anyone deciding to. A 20% rise against the recorded baseline is the threshold,
    // the same slack the screens check uses.
    if (b.visibleMinutes && p.visibleMinutes > b.visibleMinutes * 1.2 + 0.5) {
      regressed.push(`${p.path}: visibleMinutes ${b.visibleMinutes} -> ${p.visibleMinutes}`);
    }
  }
  console.log();
  if (regressed.length === 0) console.log("  no regression against " + BASELINE);
  else for (const r of regressed) console.log("  REGRESSED " + r);
}

process.exit(regressed.length ? 2 : (bad.length ? 1 : 0));
