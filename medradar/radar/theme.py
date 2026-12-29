"""The visual layer for the server-rendered site.

Round 200. The site's stylesheet had grown to 136 lines with tokens and a dark scheme, but the *look* was the weak part: 15px system text
everywhere, cards separated from the page only by a hairline, dense tables with no reading rhythm, and a header that is a line of links. Nothing
was broken; it simply did not look like a product.

This module holds one stylesheet, kept separate from `pages.py` so a redesign is a reviewable diff of CSS rather than an edit buried in a
9,000-line renderer. Class names are additive: everything the existing pages already emit (`.card`, `.chip`, `.stat`, `.gap`, `.kv`, `table`,
`td.num`, …) keeps its contract, so no page has to change to benefit.

Design decisions, each one deliberate:

* **Fluid type** - `clamp()` on headings so a 1440px screen does not render 26px text next to a 960px column;
* **One accent** (teal) with three semantic neighbours (ok / warn / bad). Colour never carries meaning alone: every tinted element also has
  text or a border;
* **Tabular numerals** on every numeric cell, so columns line up and a reader can scan a table of counts;
* **Prose measure capped** at ~72ch for paragraphs, uncapped for tables - text should not run the width of a 1440px screen;
* **Focus rings kept** on every interactive element (`:focus-visible`), because removing them is the usual casualty of a redesign;
* **Print rules**: the site is used for research output, so tables lose their borders, links keep their text, and the header does not print;
* **No web fonts, no JS** - the page must still be one HTTP response that works without either.
"""

from __future__ import annotations

CSS = """
:root{
  color-scheme:light;
  --bg:#f6f9ff; --bg-soft:#eef4fc; --fg:#0b2545; --fg-soft:#29415f;
  --muted:#5c7189; --line:#d7e3f2; --line-strong:#b4c8e0;
  --card:#ffffff; --card-soft:#f2f7ff;
  --accent:#0b5fd1; --accent-soft:#e3efff; --accent-ink:#0b4aa6;
  --ok:#0f766e; --warn:#b45309; --bad:#b42318;
  --shadow:0 1px 2px rgba(11,37,69,.05); --shadow-hover:0 5px 18px rgba(11,37,69,.10);
  --radius:6px; --radius-sm:4px;
  --font:"Segoe UI","PingFang SC","Hiragino Sans GB","Microsoft YaHei",-apple-system,BlinkMacSystemFont,system-ui,sans-serif;
  --measure:72ch;
  --mono:ui-monospace,SFMono-Regular,"SF Mono",Menlo,Consolas,monospace;
}
@media (prefers-color-scheme:dark){
  :root{
    --bg:#071426; --bg-soft:#0c1f38; --fg:#e8f2ff; --fg-soft:#bfd3ec;
    --muted:#93aac4; --line:#1e3854; --line-strong:#2f4e73;
    --card:#0d213a; --card-soft:#102a48;
    --accent:#66b3ff; --accent-soft:#15365c; --accent-ink:#bfe0ff;
    --ok:#5fd0b5; --warn:#f0b35e; --bad:#ff8f80;
    --shadow:0 1px 2px rgba(0,0,0,.35); --shadow-hover:0 2px 6px rgba(0,0,0,.5);
  }
}
@media (prefers-color-scheme:dark){
  :root{
    --bg:#071426; --bg-soft:#0c1f38; --fg:#e8f2ff; --fg-soft:#bfd3ec;
    --muted:#93aac4; --line:#1e3854; --line-strong:#2f4e73;
    --card:#0d213a; --card-soft:#102a48;
    --accent:#66b3ff; --accent-soft:#15365c; --accent-ink:#bfe0ff;
    --ok:#5fd0b5; --warn:#f0b35e; --bad:#ff8f80;
    --shadow:0 1px 2px rgba(0,0,0,.35); --shadow-hover:0 6px 20px rgba(0,0,0,.45);
  }
}

*{box-sizing:border-box}
html{-webkit-text-size-adjust:100%}
body{margin:0;background:var(--bg);color:var(--fg);font:16px/1.65 var(--font);
  -webkit-font-smoothing:antialiased;text-rendering:optimizeLegibility}
.wrap{max-width:1180px;margin:0 auto;padding:0 24px}
a{color:var(--accent);text-decoration:none;text-underline-offset:2px}
a:hover{text-decoration:underline}
:focus-visible{outline:2px solid var(--accent);outline-offset:2px;border-radius:4px}
hr{border:0;border-top:1px solid var(--line);margin:26px 0}

/* A keyboard reader should reach the content in one tab, not eleven. */
.skip{position:absolute;left:-9999px;top:0;background:var(--accent);color:#fff;padding:10px 16px;
  border-radius:0 0 10px 0;z-index:40}
.skip:focus{left:0}

/* ---------------------------------------------------------------- header */
header{position:sticky;top:0;z-index:20;background:color-mix(in srgb,var(--bg) 88%,transparent);
  backdrop-filter:saturate(1.4) blur(10px);border-bottom:1px solid var(--line)}
header .wrap{display:flex;align-items:center;gap:20px;padding-top:12px;padding-bottom:12px;flex-wrap:wrap}
.brand{display:flex;align-items:baseline;gap:9px;font-weight:750;letter-spacing:-.015em;font-size:17px;
  color:var(--fg)}
.brand .mark{display:inline-block;width:15px;height:15px;border-radius:5px;background:var(--accent);
  transform:translateY(2px)}
.brand span{color:var(--muted);font-weight:450;font-size:12.48px;letter-spacing:0}
nav{margin-left:auto;display:flex;gap:2px;flex-wrap:wrap;font-size:13.76px}
nav a{padding:7px 11px;border-radius:9px;color:var(--fg-soft);white-space:nowrap}
nav a:hover{background:var(--card-soft);text-decoration:none;color:var(--fg)}
nav a.on{background:var(--accent-soft);color:var(--accent-ink);font-weight:650}
@media (prefers-color-scheme:dark){nav a.on{color:var(--accent)}
/* Round 385. Desktop keeps one row: the toggle is hidden and its children are flattened back into the nav flow
   with `display:contents`, so nothing about the wide layout changed. */
.nav-more{display:contents}
.nav-more>summary{display:none}
.nav-more-list{display:contents}}

/* ---------------------------------------------------------------- headings */
h1{font-size:clamp(24px,3.2vw,33px);line-height:1.24;letter-spacing:-.02em;margin:0 0 10px;
  font-weight:750;max-width:var(--measure)}
h2{font-size:clamp(17px,1.9vw,20px);letter-spacing:-.01em;margin:40px 0 14px;font-weight:700;
  padding-bottom:8px;border-bottom:1px solid var(--line)}
h3{font-size:12.48px;margin:22px 0 9px;color:var(--muted);font-weight:700;letter-spacing:.07em;
  text-transform:uppercase}
h4{font-size:15px;margin:0 0 6px;font-weight:650}
p{margin:0 0 14px;max-width:var(--measure)}
p.lede{color:var(--fg-soft);font-size:clamp(15px,1.6vw,17px);line-height:1.6;margin:0 0 24px}

/* ---------------------------------------------------------------- hero */
/* The first screen carries one statement and one box. Generous top space, and nothing else competing for it. */
.hero{padding:26px 0 6px;margin:0 0 30px;border-bottom:1px solid var(--line)}
.hero h1{margin-bottom:12px}
.hero .lede{margin-bottom:20px}
.hero .examples{margin-bottom:26px}
@media(max-width:680px){.hero{padding-top:16px}}

/* ---------------------------------------------------------------- verdict */
/* The one sentence that answers "so what" before a wall of tables. Slightly larger than body, left rule instead of a box, so it reads as a
   statement rather than a card that can be skipped. */
.verdict{margin:4px 0 14px;padding:12px 0 12px 16px;border-left:3px solid var(--accent);
  font-size:clamp(15px,1.7vw,17px);line-height:1.62;color:var(--fg);max-width:var(--measure)}
.verdict b{font-weight:700;color:var(--accent-ink)}
@media (prefers-color-scheme:dark){.verdict b{color:var(--accent)}}

/* ---------------------------------------------------------------- search */
form.search{display:flex;gap:10px;margin:0 0 12px;flex-wrap:wrap}
input[type=search],input[type=text]{flex:1 1 280px;min-width:0;padding:14px 16px;font:inherit;
  border:1px solid var(--line-strong);border-radius:12px;background:var(--bg);color:inherit;
  transition:border-color .15s,box-shadow .15s}
input[type=search]:focus,input[type=text]:focus{outline:none;border-color:var(--accent);
  box-shadow:0 0 0 4px var(--accent-soft)}
button{padding:14px 24px;font:inherit;font-weight:650;border:0;border-radius:12px;
  background:var(--accent);color:#fff;cursor:pointer;transition:filter .15s,transform .05s}
button:hover{filter:brightness(1.07)}
button:active{transform:translateY(1px)}

.examples{font-size:13px;color:var(--muted);margin:0 0 34px;display:flex;flex-wrap:wrap;gap:7px;
  align-items:center}
.examples a{display:inline-block;padding:5px 11px;border:1px solid var(--line);border-radius:999px;
  color:var(--fg-soft);background:var(--card);transition:border-color .15s}
.examples a:hover{border-color:var(--accent);color:var(--accent-ink);text-decoration:none}

/* ---------------------------------------------------------------- blocks */
.second{margin:0 0 30px;padding:16px 18px;border:1px solid var(--line);border-radius:var(--radius);
  background:var(--card);box-shadow:var(--shadow)}
.second form{margin:10px 0 0}
.second input{padding:11px 14px}
.second button{padding:11px 18px}
.second .hint{font-size:13px;color:var(--muted);margin:0}

.grid{display:grid;grid-template-columns:repeat(6,1fr);gap:12px;margin:0 0 10px}
@media(max-width:900px){.grid{grid-template-columns:repeat(3,1fr)}}
@media(max-width:560px){.grid{grid-template-columns:repeat(2,1fr)}}
/* Round 552. **`.stats` had no rule at all, so every card in it stacked full-width.**
   Measured on `/company?q=ABBOTT` at 390px: three year cards — 「1 / 2027 年」「38 / 2026 年」「46 / 2025 年」 — each
   311px wide and 75px tall, **225px of a 844px screen for three digits**. `.grid` next to it has been a grid since it
   was written; `.stats` is the container two other pages use and it was simply never given a layout.

   `auto-fit` with a 92px floor puts three on a phone and five on a tablet without a media query, and a single card
   stretches rather than leaving a hole. */
.stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(92px,1fr));gap:10px;margin:0 0 16px}
.stats:empty{display:none}

.stat{border:1px solid var(--line);border-radius:var(--radius);padding:14px 15px;background:var(--card);
  min-width:0;transition:border-color .15s,box-shadow .15s}
.stat:hover{border-color:var(--line-strong);box-shadow:var(--shadow)}
.stat b{display:block;font-size:22px;font-weight:750;font-variant-numeric:tabular-nums;
  letter-spacing:-.02em;overflow-wrap:anywhere;line-height:1.25}
.stat span{color:var(--muted);font-size:12px;display:block;margin-top:2px}
.stat i{display:block;margin-top:5px;font-size:11px;font-style:normal;color:var(--warn);
  letter-spacing:.02em}

.card{border:1px solid var(--line);border-radius:var(--radius);padding:18px 20px;margin:0 0 16px;
  background:var(--card);box-shadow:var(--shadow)}
/* Round 555d. **A table link is 17px tall and a 44px row would stop the table being a table.**
   `ux-audit.mjs` counted 54 of them on `/trials` and 69 on `/map` — the NCT numbers, topic names and company links a
   reader touches most on those pages. Raising the row height is not an option: a 100-row table would double, and the
   density is the point of a table.

   So the *hit area* grows and the row does not. A pseudo-element inset by 8px vertically and 4px horizontally gives
   a 33px-tall target overlapping its neighbours' padding rather than its neighbours' text — the cells are 7px apart
   horizontally and 9px vertically, so the expanded areas touch without stealing each other's taps. `position:relative`
   on the link is what anchors the pseudo-element to it. */
@media(max-width:560px){
  table td a, table th a{position:relative}
  table td a::after, table th a::after{content:"";position:absolute;inset:-8px -4px}
}

/* Round 555c. A card heading that is a link is a destination, and it was 17px tall.
   `ux-audit.mjs` on /map found 16 of them — one per topic card, each the only way into a topic page from this view.
   `display:inline-block` is what lets the padding apply; the negative margin keeps the heading's own spacing so the
   card's rhythm does not change. Widths are already 100px+, so only the height needed fixing. */
.card h4 a{display:inline-block;padding:6px 0;margin:-6px 0}

.card h4{margin:0 0 8px}

.chip{display:inline-block;font-size:12px;padding:3px 10px;border:1px solid var(--line);
  border-radius:999px;color:var(--muted);white-space:nowrap;background:var(--card-soft)}
.chip.k{color:var(--fg);font-weight:650;border-color:var(--line-strong)}
.chips{display:flex;flex-wrap:wrap;gap:6px;margin:8px 0 0}

.tab{display:inline-block;font-size:12.48px;padding:6px 12px;margin:0 6px 6px 0;
  border:1px solid var(--line);border-radius:9px;color:var(--fg-soft);text-decoration:none;
  transition:border-color .15s}
.tab:hover{border-color:var(--accent);text-decoration:none}
.tab.on{color:var(--accent-ink);border-color:var(--accent);background:var(--accent-soft);font-weight:650}

/* ---------------------------------------------------------------- tables */
table{width:100%;border-collapse:collapse;font-size:13.76px;margin:4px 0 6px}
thead th{position:sticky;top:0;background:var(--bg)}
th,td{text-align:left;padding:9px 11px;border-bottom:1px solid var(--line);vertical-align:top}
th{color:var(--muted);font-weight:650;font-size:12px;letter-spacing:.04em;text-transform:uppercase;
  white-space:nowrap;border-bottom-color:var(--line-strong)}
tbody tr:hover{background:var(--card-soft)}
td.num{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
td.num.lead{font-weight:750;color:var(--accent)}
td.nw{white-space:nowrap}

/* ---------------------------------------------------------------- asides */
.gap{border-left:3px solid var(--warn);background:var(--card-soft);padding:12px 16px;
  border-radius:0 var(--radius-sm) var(--radius-sm) 0;font-size:13.76px;margin:0 0 12px;
  max-width:var(--measure)}
.gap b{color:var(--warn)}
.gap code{font-size:12px;color:var(--muted);font-family:var(--mono)}
.gap.ok{border-left-color:var(--ok)}
.gap.ok b{color:var(--ok)}

details{margin:10px 0;border:1px solid var(--line);border-radius:var(--radius-sm);padding:10px 14px;
  background:var(--card)}
summary{cursor:pointer;font-size:13.76px;color:var(--fg-soft);font-weight:650}
summary:hover{color:var(--fg)}
details pre{white-space:pre-wrap;word-break:break-word;font:12.5px/1.6 var(--mono);
  background:transparent;margin:12px 0 0;max-height:420px;overflow:auto}
code,kbd,samp{font-family:var(--mono);font-size:12.48px}

.muted{color:var(--muted)}
.small{font-size:12.48px}
.small.muted{line-height:1.55;max-width:var(--measure)}

.kv{margin:0;font-size:13.76px;max-width:var(--measure)}
.kv div{display:flex;gap:12px;padding:4px 0;border-bottom:1px dashed transparent}
.kv dt{color:var(--muted);min-width:104px;flex:0 0 auto}
.kv dd{margin:0}

.months{display:flex;gap:7px;align-items:flex-end;padding:10px 0 4px;overflow-x:auto}
.month{display:flex;flex-direction:column;align-items:center;gap:5px;min-width:34px}
.month .bar{width:22px;background:var(--accent);border-radius:4px 4px 0 0;opacity:.85;
  align-self:flex-end}
.bar{display:block;height:6px;border-radius:3px;background:var(--accent);min-width:2px}

/* ---------------------------------------------------------------- footer */
footer{border-top:1px solid var(--line);margin-top:56px;padding:24px 0 44px;color:var(--muted);
  font-size:12.48px;background:var(--bg-soft)}
footer .wrap{max-width:1180px}

/* ---------------------------------------------------------------- small screens */
@media(max-width:680px){
  body{font-size:15px}
  .wrap{padding:0 15px}
  /* Round 385. Measured 2026-12-07: twelve links in a `nowrap` scroller at 390 px gave each target about **32 px**,
   under the 44 px a thumb needs, with nine of them off-screen behind a scrollbar nobody knew was there. Three stay
   visible, the rest live behind <details> - no JavaScript, keyboard-operable, works with scripts blocked.
   `min-height:44px` is the floor for a tap target; the panel wraps instead of scrolling so nothing is hidden twice. */
nav{margin-left:0;width:100%;flex-wrap:wrap;gap:4px;padding-bottom:2px}
nav a{padding:0 12px;min-height:44px;display:inline-flex;align-items:center}
.nav-more{display:block;margin-left:auto}
.nav-more>summary{display:inline-flex;align-items:center;min-height:44px;padding:0 12px;border-radius:9px;
  cursor:pointer;color:var(--fg-soft);list-style:none}
.nav-more>summary::-webkit-details-marker{display:none}
.nav-more>summary::after{content:" ▾";font-size:.8em}
.nav-more[open]>summary::after{content:" ▴"}
.nav-more-list{display:none;width:100%;flex-wrap:wrap;gap:4px;padding-top:4px}
.nav-more[open] .nav-more-list{display:flex}
  h1{font-size:23px}
  th,td{padding:7px 7px}
  table{display:block;overflow-x:auto;-webkit-overflow-scrolling:touch}
  .stat b{font-size:19px}
  .card{padding:15px 16px}
}

/* ---------------------------------------------------------------- print */
@media print{
  header,nav,footer,form.search,.examples,.tab{display:none!important}
  body{background:#fff;color:#000;font-size:11pt}
  .card,.stat{border:1px solid #ccc;box-shadow:none}
  a{color:#000;text-decoration:underline}
  table{font-size:9.5pt}
  thead th{position:static}
}
/* ---- MedRadar Daily and the intel desk (rounds 357-360) ---------------------------------------------------- */
.daily-list{list-style:none;padding:0;margin:0}
/* Round 583. **A 20px link is a fine mouse target and a bad finger target.**
 * Measured 2026-12-09 at 390x844: the tracking block carried five links at 20px, against a 28px
 * touch minimum and a limit of six - one new company would have turned a pass into a violation.
 * Padding grows the hit area; the matching negative margin keeps the visual rhythm identical, so the
 * block does not get taller and no text moves. */
.track-hit{display:inline-block;padding:5px 0;margin:-5px 0}
.daily-item{border-left:3px solid var(--line-strong,#cbd5e1);padding:10px 0 10px 14px;margin:0 0 14px}
.daily-item.daily-hot{border-left-color:var(--accent,#0b5fd1)}
.daily-item.daily-calm{border-left-color:var(--line,#e2e8f0)}
.daily-item.daily-repeat{opacity:.72}
.daily-item h3{margin:2px 0 6px;font-size:1.05rem;line-height:1.35}
.daily-kind{margin:0;font-size:.78rem;letter-spacing:.04em;text-transform:none;color:var(--muted,#64748b)}
/* ---- round 546: one reading scale, and the headline at the top of it ---------------------------------------- */
/*
 * **Measured in Chrome at 390x844 against the live page, not inferred from the stylesheet.**
 *
 *   h3 (the news headline)   16.8px  rgb(100,116,139)   <- the muted grey
 *   body                     15px    rgb(15,23,42)
 *   every prose block        12.5px  (summary, judgement, gap, reading, metadata)
 *   one list item            363px   x 33 items = 21.8 screens
 *
 * Two defects came out of that measurement:
 *
 * 1. `.daily-item h3` set `font-size` and nothing else, so the colour came from the global `h3{color:var(--muted)}`.
 *    **The loudest sentence in the row was rendered in the quietest colour on the page** - a headline lighter than
 *    the 12.5px text beneath it. The global rule stays as it is (section headings on /sources and /ops depend on it);
 *    only the news row is corrected.
 *
 * 2. Five kinds of sentence shared one size: the judgement a reader pays for, the evidence it rests on, the stated
 *    gap, the source reading and the bookkeeping. Equal weight is not neutrality, it is a wall. Three levels now.
 */
.daily-item h3{margin:1px 0 7px;font-size:1.12rem;line-height:1.34;color:var(--fg);font-weight:700;
  letter-spacing:-.011em;
  /* Round 546b. **The global `h3` sets `text-transform:uppercase` and `.daily-item h3` never undid it.**
     Measured in Chrome: the DOM held 「FDA names finalists for home innovation challenge」 and the screen showed
     「FDA NAMES FINALISTS FOR HOME INNOVATION CHALLENGE」 across three lines on a 390px phone. All-caps with 0.07em
     tracking is a legible label for a two-word section heading and a hostile one for a sentence. Section headings on
     /sources and /ops keep the uppercase - it is the news headline that is a sentence. */
  text-transform:none}
/* Round 546e. **The base rule came last, so it beat the two rules that were meant to override it.**
   `.daily-item .small` and `.daily-item .daily-judgement` are both two classes (specificity 0,2,0), so source order
   decides - and the base declaration was written third. Measured in Chrome: the judgement rendered at **13.76px**,
   the same as the gap and the evidence, which is exactly the flat wall the round was meant to break.
   Base first, then the two overrides. The measurement that caught it was reading computed style per class on the live
   page; reading the stylesheet would have shown the right numbers in the wrong order. */
.daily-item .small{font-size:.86rem;line-height:1.56}
.daily-item .small.muted{color:var(--muted)}
.daily-item .daily-judgement{margin:0 0 6px;font-size:.95rem;line-height:1.62;color:var(--fg-soft)}
.daily-item .daily-evidence{margin:0 0 5px;font-size:.86rem;line-height:1.56;color:var(--muted)}

/* The day's counts and any lane warning, above the fold and outside the disclosure. */
/* Round 565. The verdict, kept out of the fold. It answers the only question a reader has on arrival — is anything
   new today — and until now it existed only inside 编辑说明, behind a disclosure about how the brief was built.
   Quieter than the day's counts, louder than the method prose that stays folded. */
.quietline{margin:0 0 14px;padding:9px 13px;border-radius:var(--radius-sm);font-size:.88rem;line-height:1.6;
  background:var(--card-soft);color:var(--fg-soft);border-left:3px solid var(--accent)}
.quietline b{color:var(--fg);font-weight:700}

/* Round 646. On a quiet day the page's first two blocks are both negative (「今天没有重要的新事」 and
   「3 路最近没有新数据」), and a director with ten minutes stops reading there — while the same page holds a
   $38M investment in a heart-failure startup. This is the one row worth opening, so it gets the accent as a
   left border and one step more weight than the explanation above it. */
.leadline{margin:0 0 16px;padding:10px 14px;border-radius:var(--radius-sm);font-size:.93rem;line-height:1.5;
  background:color-mix(in srgb,var(--accent) 7%,var(--card-soft));border-left:3px solid var(--accent)}
.leadline b{color:var(--fg);font-weight:700}

.dayline{margin:6px 0 10px;font-size:.9rem;color:var(--fg-soft);font-variant-numeric:tabular-nums}
.dayline b{color:var(--fg);font-weight:700}
.alertline{margin:0 0 12px;padding:9px 13px;border-radius:var(--radius-sm);font-size:.86rem;line-height:1.55;
  background:color-mix(in srgb,var(--warn) 10%,transparent);color:var(--fg-soft);
  border-left:3px solid var(--warn)}

/* The evidence sentence, folded. Round 546c: 146 characters of English was 86px of a 377px row on a phone.
   Round 548b: measured at 390px, the 「原句」 control was **28x18px** — eight of them on the page, and a thumb cannot
   hit 18px reliably. The padding grows the target to 30px without moving the text: negative margins cancel the box
   it adds, so line rhythm and the inline flow are unchanged. `display:inline-block` is what makes height apply at all;
   on an inline box it is ignored. */
details.reading-src{display:inline;margin:0;padding:0;border:0;background:transparent}
details.reading-src>summary{cursor:pointer;display:inline-block;font-size:inherit;color:var(--accent);
  font-weight:500;text-decoration:underline;text-underline-offset:2px;list-style:none;
  padding:7px 9px;margin:-7px -4px -7px -9px;min-height:30px;line-height:1}
details.reading-src>summary::-webkit-details-marker{display:none}
details.reading-src>summary::after{content:""}
details.reading-src[open]>summary{color:var(--muted);text-decoration:none}
details.reading-src>span{display:block;margin-top:4px;padding-left:10px;border-left:2px solid var(--line-strong)}

/* Round 546d. A repeat keeps its headline and summary; the explanation opens in place. 18 of 33 rows at 390px were
   ~6 screens of news the reader had already been told about. */
.daily-item.daily-repeat{opacity:1;border-left-color:var(--line)}
details.repeat-detail{margin:0;padding:0;border:0;background:transparent}
details.repeat-detail>summary{cursor:pointer;list-style:none;opacity:.78}
details.repeat-detail>summary::-webkit-details-marker{display:none}
details.repeat-detail>summary:hover{opacity:1}
details.repeat-detail>summary h3{display:inline}
/* A quiet marker after the summary so the row reads as "there is more here" rather than "this is all there is". */
details.repeat-detail>summary::after{content:" ▸ 展开这条的读数与依据";display:block;margin-top:5px;
  font-size:.78rem;color:var(--accent);font-weight:500}
details.repeat-detail[open]>summary::after{content:" ▴ 收起";opacity:.7}
details.repeat-detail[open]>summary{opacity:1;margin-bottom:8px}
.repeat-detail-body{border-left:2px solid var(--line);padding-left:12px;margin-left:2px}
.repeat-detail-body>*:first-child{margin-top:0}

/* Round 548. The reading column is one width and centred; the cards below it keep the full wrap.
   Measured before this: 996px rows carrying 559px sentences, 437px of dead space on the right of every paragraph. */
.reading{max-width:var(--measure);margin:0 auto}
.reading>h1{max-width:none}
.reading .daily-item{padding-left:14px}
@media (max-width:760px){.reading{max-width:none}}

/* Round 547. The selector is answered in the browser, so it has to look like something you can press — the site had
   no button style at all before this, because it had no buttons. 44px minimum height is the touch target rule the nav
   already follows (round 385). */
/* Round 557. Search and sort over rows the page already holds. Both are inside `.daily-filter-tools[hidden]`
   until the script runs, so a browser without JavaScript sees the page exactly as it was. */
/* Round 563. **Three rows for one control strip, because a `width:100%` child pushed the count off the line.**
   Measured at 1440px: the bar was **111px** tall in three rows — modes (307px, y=325), tools (602px, y=370), and the
   count alone at y=415 with `margin-left: 572px`. The count says 「33 条」, which is one word on a line of its own.

   Cause: `.daily-filter-tools` was given `width:100%` so it would own its line on a phone. On a wide screen that made
   it a full-width flex item, and `margin-left:auto` then pushed the count to the next line. The search field also took
   `flex:1 1 160px`, so it grew to 501px to search 33 rows.

   Wide screens get one row: the two groups sit inline at their natural width and the count keeps its `auto` margin.
   The phone breakpoint below still stacks them, which is what the original rule was for. */
.daily-filter{display:flex;flex-wrap:wrap;gap:7px;align-items:center;margin:0 0 16px}
.daily-filter-modes{display:flex;flex-wrap:wrap;gap:7px;align-items:center}
.daily-filter-tools{display:flex;flex-wrap:nowrap;gap:6px;align-items:center;flex:0 1 auto;width:auto}
.daily-filter-tools input[type="search"]{font:inherit;font-size:.86rem;flex:0 1 280px;width:280px;min-width:0;
  min-height:38px;padding:7px 11px;border:1px solid var(--line-strong);border-radius:8px;
  background:var(--card);color:var(--fg)}
.daily-filter-tools input[type="search"]:focus{outline:2px solid var(--accent);outline-offset:1px;border-color:var(--accent)}
.daily-filter-tools select{font:inherit;font-size:.86rem;min-height:38px;padding:7px 9px;
  border:1px solid var(--line-strong);border-radius:8px;background:var(--card);color:var(--fg-soft)}
@media(max-width:900px){
  /* Below this the modes alone need most of the line, so the tools take their own and the count follows them. */
  .daily-filter-tools{flex:1 1 100%;width:100%;flex-wrap:wrap}
  .daily-filter-tools input[type="search"]{flex:1 1 160px;width:auto}
}
@media(max-width:560px){
  .daily-filter-tools input[type="search"],
  .daily-filter-tools select{min-height:44px}
  /* Round 557b. **The empty-result message was rendered into a hidden element.**
     The count was hidden below 640px in round 547 to save a line, which was right when it only ever said 「33 条」 —
     the list says that. It stopped being right when the same element became the only place a local search reports
     「没有匹配「X」的条目」: on a phone, typing a term with no hits made the list go blank and said nothing at all.
     Shown again on small screens, small and after the tools, where it reads as a result rather than a caption. */
  .daily-filter-count{display:inline-block;margin-left:auto;font-size:.8rem}
}
.daily-filter button{font:inherit;font-size:.85rem;min-height:38px;padding:7px 12px;cursor:pointer;
  border:1px solid var(--line-strong);border-radius:999px;background:var(--card);color:var(--fg-soft);
  display:inline-flex;align-items:center;gap:5px;transition:background .12s,color .12s,border-color .12s}
.daily-filter button:hover{border-color:var(--accent);color:var(--accent)}
.daily-filter button[aria-pressed="true"]{background:var(--accent-soft);border-color:var(--accent);
  color:var(--accent-ink);font-weight:600}
.daily-filter button b{font-variant-numeric:tabular-nums;font-weight:700}
.daily-filter-count{margin-left:auto;font-size:.78rem;font-variant-numeric:tabular-nums}
@media (max-width:640px){
  .daily-filter button{min-height:44px;font-size:.88rem}
  /* Round 557b removed `display:none` here: the count became the only place a local search reports "no match". */
}

/* The disclosure itself: present, keyboard-operable, and quiet enough not to compete with the news. */
details.editor-notes{margin:2px 0 14px;padding:0;border:0;background:transparent}
details.editor-notes>summary{cursor:pointer;display:inline-flex;align-items:center;gap:5px;
  font-size:.83rem;color:var(--muted);font-weight:500;padding:5px 0;list-style:none}
details.editor-notes>summary::-webkit-details-marker{display:none}
details.editor-notes>summary::before{content:"▸";font-size:.8em;transition:transform .15s}
details.editor-notes[open]>summary::before{transform:rotate(90deg)}
details.editor-notes>summary:hover{color:var(--accent)}
details.editor-notes[open]>summary{margin-bottom:8px}
.editor-notes-body{border-left:2px solid var(--line-strong);padding-left:14px}
.editor-notes-body>*:first-child{margin-top:0}
.editor-notes-body>*:last-child{margin-bottom:0}
/* Round 555. **The date strip was 26px tall — the smallest targets on the page that a reader uses every day.**
   `ux-audit.mjs` reported `tinyTargets = 7` on `/daily`, and six of them were these: `padding: 2px 4px` around a
   12.48px label gives a 26px box. width had a floor of 44px; height had none.

   `inline-flex` is what makes `min-height` apply at all — on an `inline` box it is ignored — and it also centres the
   label in the taller box without touching the font size or the tabular figures. 46x42 fits six dates in the 311px a
   phone gives the list, so the strip stays one row. */
.daily-days{display:flex;flex-wrap:wrap;gap:4px;margin:8px 0 0;font-variant-numeric:tabular-nums}
.daily-day{display:inline-flex;align-items:center;justify-content:center;min-width:44px;min-height:30px;
  padding:2px 4px;border-radius:4px;
  font-size:.78rem;text-decoration:none;border:1px solid transparent}
@media(max-width:560px){
  .daily-day{min-width:46px;min-height:42px;font-size:.78rem}
}
.daily-day-on{background:var(--accent-soft,#e3efff);color:var(--accent-ink,#0b4aa6);border-color:var(--accent,#0b5fd1)}
.daily-day-off{background:transparent;color:var(--muted,#94a3b8);border-color:var(--line,#e2e8f0);
  text-decoration:line-through}
.voice-card h3{margin:0 0 .2rem}.voice-item{margin:.9rem 0 0;padding-top:.7rem;border-top:1px solid #2a3440}.voice-item h4{margin:.2rem 0 .3rem;font-size:.98rem}.voice-points{list-style:none;padding:0;margin:.3rem 0}.voice-point{margin:.3rem 0;line-height:1.55}.voice-tag{display:inline-block;padding:0 .38rem;border-radius:.25rem;font-size:.72rem;font-weight:600;margin-right:.35rem;vertical-align:.08em}.voice-tag-fact{background:#1e3a2b;color:#8fd6a8}.voice-tag-opinion{background:#2a2f45;color:#a9b6f0}.voice-tag-prediction{background:#3a2f1e;color:#e0bd7a}.voice-tag-lead{background:#33222f;color:#e0a0c0}.voice-tag-analysis{background:#232b33;color:#9fb6c7;border:1px dashed #3d4b57}.voice-legend{list-style:none;padding:0;margin:.4rem 0 1rem}.voice-legend li{margin:.15rem 0}.daily-day-backfill{border-color:#b08968;background:#3a2f26;color:#e8d5b7}
.intel-front-item{border-left:3px solid var(--accent,#0b5fd1);padding:6px 0 6px 12px;margin:0 0 12px}
.intel-status{display:inline-block;font-size:.74rem;padding:1px 7px;border-radius:999px;margin-left:6px;
  border:1px solid currentColor;white-space:nowrap}
.intel-done{color:#0f766e}
.intel-pending{color:#a16207}
.intel-mixed{color:var(--muted,#64748b)}
.intel-banner{background:#fff7ed;border:1px solid #fdba74;border-radius:8px;padding:10px 12px;margin:12px 0}
.intel-timeline{list-style:none;padding:0;margin:8px 0 0}
.intel-timeline li{position:relative;padding:0 0 14px 26px;border-left:2px solid var(--line,#e2e8f0);margin-left:6px}
.intel-timeline li:last-child{border-left-color:transparent}
.intel-tl-mark{position:absolute;left:-8px;top:0;background:var(--bg,#fff);line-height:1;font-size:1rem}
.intel-tl-done .intel-tl-mark{color:var(--accent,#0b5fd1)}
.intel-tl-expected .intel-tl-mark{color:var(--muted,#94a3b8)}
.intel-tl-expected{opacity:.78}
.intel-tl-date{display:inline-block;min-width:96px;font-variant-numeric:tabular-nums;
  color:var(--muted,#64748b);font-size:.86rem}
.intel-tl-label{font-weight:600}
.intel-toolbar{display:flex;flex-wrap:wrap;gap:10px;align-items:end;margin:10px 0 12px}
.intel-toolbar label{display:flex;flex-direction:column;font-size:.8rem;color:var(--muted,#64748b);gap:2px}
.intel-toolbar select,.intel-toolbar input{padding:3px 6px;border:1px solid var(--line-strong,#cbd5e1);
  border-radius:6px;background:var(--bg,#fff);color:var(--fg,#0f172a)}
tr.shared td{background:var(--accent-soft,#e3efff)}
tr.only td{background:transparent;color:var(--muted,#64748b)}
@media (prefers-color-scheme:dark){
  .intel-banner{background:#2a1f10;border-color:#7c4a12}
}

/* Daily mobile reading: preserve every sentence, but stop treating presentational HR/BR as content height.
   Measured on the production 2026-12-12 brief at 390×844: the first real item started at 1147px. */
@media(max-width:680px){
  header .wrap{padding-top:6px;padding-bottom:6px;gap:8px;flex-wrap:nowrap}
  header .brand span{display:none}
  header nav{margin-left:auto;width:auto;flex-wrap:nowrap;gap:0}
  header nav a,header .nav-more>summary{padding-left:8px;padding-right:8px;min-height:44px}
  header .nav-more-list{position:absolute;right:12px;top:58px;width:min(330px,calc(100vw - 24px));
    background:var(--card);border:1px solid var(--line-strong);padding:8px;box-shadow:var(--shadow-hover)}
  /* Direct text nodes between the duplicate B elements are only repeated `· trial` separators. Zero-size the
     reading container's otherwise-unused direct text, then restore each real child; class-specific typography wins. */
  .reading{font-size:0}
  .reading>*{font-size:16px}
  .reading>.crumbs{margin-bottom:7px;font-size:12.48px}
  .reading>h1{margin-bottom:7px;font-size:23px}
  .reading>.dayline{margin:4px 0 8px;line-height:1.45;font-size:.83rem}
  .reading>.quietline,.reading>.leadline{padding:8px 10px;margin-bottom:10px;line-height:1.45}
  .reading>.quietline{font-size:.88rem}
  .reading>.leadline{font-size:.93rem}
  .reading>hr,.reading>br{display:none}
  /* These direct B siblings repeat titles already present in daily-list. Hide only the duplicate recommendations;
     the alert, the full list and every evidence sentence remain. Browser acceptance checks the titles survive below. */
  .reading>b{display:none}
  .reading>.alertline{padding:8px 10px;margin-bottom:8px;line-height:1.4;font-size:.8rem}
  .reading>details.editor-notes{margin:0 0 8px}
  .reading>.daily-filter{margin-bottom:10px;gap:5px}
  .reading>.daily-filter .daily-filter-tools{flex:1 1 auto;width:auto;min-width:0;flex-wrap:nowrap}
  .reading>.daily-filter .daily-filter-tools input{min-width:0}
  .reading>.daily-filter .daily-filter-count{white-space:nowrap}
  .reading>p.small.muted{margin-bottom:8px}
}

/* Device reading order: the 16-question coverage card is a review index, not the product's first content.
   On the real K213799 page it occupied 1093px before the evidence timeline. Keep it after the main work. */
main:has(> .card a[href="#s1"]){display:flex;flex-direction:column}
main > .card:has(a[href="#s1"]){order:10}
/* ---------------------------------------------------------------- Research Center (/library) */
.library-head{padding:24px 0 6px;margin:0 0 16px;border-bottom:1px solid var(--line)}
.library-head .lede{margin-bottom:14px}
form.library-filters{align-items:center;margin:0 0 8px}
form.library-filters select{flex:0 1 170px;min-width:0;padding:12px 12px;font:inherit;border:1px solid var(--line-strong);
  border-radius:12px;background:var(--bg);color:var(--fg)}
form.library-filters select:focus{outline:none;border-color:var(--accent);box-shadow:0 0 0 4px var(--accent-soft)}
form.library-filters button{padding:12px 20px}
.report-list{list-style:none;padding:0;margin:6px 0 0}
.report-item{padding:20px 0 18px;border-top:1px solid var(--line)}
.report-item:first-child{border-top:0}
.report-meta{display:flex;flex-wrap:wrap;align-items:center;gap:8px;margin:0 0 7px}
.report-title{font-size:clamp(19px,2.2vw,25px);line-height:1.35;letter-spacing:-.015em;margin:0 0 8px;padding:0;border:0}
.report-title a{color:var(--fg)}
.report-title a:hover{color:var(--accent);text-decoration:none}
.report-summary{margin:0 0 8px;color:var(--fg-soft);max-width:var(--measure)}
.report-actions{display:flex;flex-wrap:wrap;gap:8px;margin:12px 0 4px}
.report-actions a{display:inline-block;padding:8px 14px;border:1px solid var(--line-strong);border-radius:10px;
  background:var(--card);font-size:14px}
.report-actions a:hover{border-color:var(--accent);text-decoration:none}
.library-report .report-head{padding:22px 0 8px;margin:0 0 18px;border-bottom:1px solid var(--line)}
.library-report .report-head .chips{margin:10px 0 8px}
.library-report a.chip{text-decoration:none}
.library-layout{display:grid;grid-template-columns:210px minmax(0,760px);gap:38px;align-items:start}
.library-side{position:sticky;top:82px;max-height:calc(100vh - 100px);overflow:auto}
.library-toc h2{font-size:11.5px;letter-spacing:.09em;text-transform:uppercase;color:var(--muted);
  margin:0 0 8px;padding:0;border:0}
.library-toc ol{list-style:none;padding:0;margin:0 0 12px;font-size:13.2px;line-height:1.45}
.library-toc li{margin:0 0 5px}
.library-toc li a{color:var(--fg-soft)}
.library-toc li a:hover{color:var(--accent)}
.library-toc .toc-l3{padding-left:12px;font-size:12.4px}
.library-toc .toc-l3 a{color:var(--muted)}
.library-content{min-width:0}
.library-prose{max-width:760px;font-size:16px;line-height:1.8}
.library-prose h2{font-size:clamp(19px,2vw,23px);line-height:1.35;margin:36px 0 12px;scroll-margin-top:80px}
.library-prose h3{font-size:16px;line-height:1.45;letter-spacing:0;text-transform:none;color:var(--fg);
  margin:24px 0 8px;scroll-margin-top:80px}
.library-prose h2:first-child{margin-top:4px}
.library-prose p,.library-prose li{max-width:72ch}
.library-prose ul,.library-prose ol{padding-left:1.35em}
.library-prose table{display:block;overflow-x:auto;max-width:100%;border-collapse:collapse;margin:16px 0 20px;
  font-size:13.6px;line-height:1.55}
.library-prose table th,.library-prose table td{border:1px solid var(--line);padding:8px 10px;vertical-align:top;text-align:left}
.library-prose table th{background:var(--card-soft);font-weight:650;white-space:nowrap}
.library-prose img{display:block;max-width:100%;height:auto;margin:18px 0 8px;border:1px solid var(--line);
  border-radius:10px;background:var(--card)}
.library-prose blockquote{margin:16px 0;padding:8px 16px;border-left:3px solid var(--accent);color:var(--fg-soft)}
.library-prose figure{margin:18px 0}
.library-prose code{font-family:var(--mono);font-size:.9em;background:var(--card-soft);padding:1px 5px;border-radius:5px}
.library-evidence,.library-limitations,.library-related{margin-top:38px;max-width:760px;scroll-margin-top:80px}
.library-sources{display:block;overflow-x:auto;max-width:100%;border-collapse:collapse;font-size:13px}
.library-sources th,.library-sources td{border:1px solid var(--line);padding:7px 9px;vertical-align:top;text-align:left}
.library-sources th{background:var(--card-soft);white-space:nowrap}
.library-limitations ul{padding-left:1.2em;color:var(--fg-soft)}
.library-related ul{padding-left:1.2em}
@media(max-width:860px){
  .library-layout{display:block}
  .library-side{position:static;max-height:none;overflow:visible;border:1px solid var(--line);
    border-radius:12px;padding:12px 16px;margin:0 0 22px;background:var(--card-soft)}
  .library-prose{font-size:15.5px}
}
@media(max-width:620px){
  form.library-filters select{flex:1 1 140px}
  form.library-filters button{flex:1 1 100%}
  .library-head{padding-top:14px}
}
"""


# Round 70/200: keep keyboard focus ring visible on search/text inputs (theme focus rule had outline:none).
CSS = CSS + "\ninput[type=search]:focus-visible,input[type=text]:focus-visible{outline:2px solid var(--accent);outline-offset:2px}\n"

# PHASE III round 46: Daily Intelligence 3.0 briefing cover. Scoped under .dv3-* so no other page or existing daily
# element changes; colours come from the light/dark theme variables above. Mobile: 2x2 readings, chips wrap.
CSS = CSS + """
.dv3-hero{max-width:100%;margin:14px 0 20px;border:1px solid var(--line);border-radius:14px;overflow:hidden;background:var(--card);box-shadow:var(--shadow)}
.dv3-top>div{min-width:0;max-width:100%}
.dv3-top{display:flex;gap:18px;justify-content:space-between;align-items:flex-start;padding:18px 20px 16px;background:linear-gradient(135deg,var(--accent-soft),var(--card) 72%);border-bottom:1px solid var(--line)}
.dv3-kicker{margin:0 0 4px;font-size:.72rem;letter-spacing:.12em;font-weight:700;color:var(--accent-ink)}
.dv3-date{margin:0;font-size:.84rem;color:var(--muted)}
.dv3-verdict{margin:4px 0;font-size:1.35rem;line-height:1.3;color:var(--fg);font-weight:750}
.dv3-sub{margin:0;font-size:.88rem;line-height:1.55;color:var(--fg-soft);max-width:46em}
.dv3-chips{display:flex;flex-wrap:wrap;gap:6px;justify-content:flex-end}
.dv3-chip{display:inline-block;padding:4px 10px;border:1px solid var(--line-strong);border-radius:999px;font-size:.78rem;line-height:1.5;color:var(--accent-ink);background:var(--card);text-decoration:none;white-space:nowrap}
.dv3-chip:hover{text-decoration:none;border-color:var(--accent);box-shadow:var(--shadow-hover)}
.dv3-kpis{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));border-bottom:1px solid var(--line)}
.dv3-kpi{padding:12px 16px;border-right:1px solid var(--line);display:flex;flex-direction:column;gap:1px}
.dv3-kpi:last-child{border-right:0}
.dv3-kpi b{font-size:1.5rem;line-height:1.2;font-variant-numeric:tabular-nums;color:var(--fg)}
.dv3-kpi span{font-size:.76rem;color:var(--muted)}
.dv3-kpi.dv3-hot b{color:var(--accent)}
.dv3-focus{padding:12px 20px 14px}
.dv3-focus-title{margin:0 0 6px;font-size:.78rem;font-weight:700;letter-spacing:.04em;color:var(--muted)}
.dv3-focus ol{list-style:none;margin:0;padding:0}
.dv3-focus li{display:flex;align-items:baseline;gap:8px;padding:5px 0;border-top:1px dashed var(--line);font-size:.9rem;line-height:1.5}
.dv3-focus li:first-child{border-top:0}
.dv3-focus-rank{flex:0 0 auto;font-size:.72rem;font-weight:700;color:var(--accent-ink);background:var(--accent-soft);border-radius:999px;padding:0 7px;line-height:1.6}
.dv3-focus-kind{flex:0 0 auto;font-size:.74rem;color:var(--muted);white-space:nowrap}
.dv3-focus a,.dv3-focus li>span:not(.dv3-focus-rank):not(.dv3-focus-kind):not(.dv3-focus-score){flex:1 1 auto;color:var(--fg);font-weight:600;text-decoration:none;min-width:0}
.dv3-focus a:hover{color:var(--accent);text-decoration:underline}
.dv3-focus-score{flex:0 0 auto;font-size:.74rem;color:var(--muted);font-variant-numeric:tabular-nums}
@media (max-width:760px){
  .dv3-top{flex-direction:column;gap:10px;padding:14px 14px 12px}
  .dv3-chips{width:100%;max-width:100%;justify-content:flex-start}
  .dv3-sub{max-width:100%}
  .dv3-verdict{font-size:1.2rem}
  .dv3-kpis{grid-template-columns:repeat(2,minmax(0,1fr))}
  .dv3-kpi:nth-child(2){border-right:0}
  .dv3-kpi:nth-child(-n+2){border-bottom:1px solid var(--line)}
  .dv3-focus{max-width:100%;padding:10px 14px 12px;overflow-wrap:anywhere}
  .dv3-focus li{flex-wrap:wrap;min-width:0}
  .dv3-focus a,.dv3-focus li>span:not(.dv3-focus-rank):not(.dv3-focus-kind):not(.dv3-focus-score){flex-basis:100%}
}
@media print{.dv3-hero{box-shadow:none;break-inside:avoid}}
"""

# PHASE III round 58: Daily Intelligence 3.0 step 2 — list rows become readable cards inside .reading.daily-v3 only.
CSS = CSS + """
.reading.daily-v3 .daily-item{background:var(--card);border:1px solid var(--line);border-left:4px solid var(--line-strong);border-radius:12px;padding:16px 18px 14px;margin:0 0 14px;box-shadow:var(--shadow);transition:border-color .15s ease,box-shadow .15s ease}
.reading.daily-v3 .daily-item:hover{border-color:var(--line-strong);box-shadow:var(--shadow-hover)}
.reading.daily-v3 .daily-item.daily-hot{border-left-color:var(--accent)}
.reading.daily-v3 .daily-item.daily-calm{border-left-color:var(--line-strong)}
.reading.daily-v3 .daily-item.daily-repeat{opacity:1;background:var(--card-soft)}
.reading.daily-v3 .daily-item .daily-kind{display:inline-block;margin:0 0 8px;padding:2px 10px;border-radius:999px;background:var(--accent-soft);color:var(--accent-ink);font-size:.74rem;font-weight:700;letter-spacing:.02em;line-height:1.6}
.reading.daily-v3 .daily-item .daily-kind:empty{display:none}
.reading.daily-v3 .daily-item .daily-judgement{background:var(--bg-soft);border-radius:8px;padding:8px 11px;margin:0 0 9px;color:var(--fg-soft)}
.reading.daily-v3 .daily-item .daily-evidence{color:var(--muted)}
.reading.daily-v3 .daily-item .small{line-height:1.62}
.reading.daily-v3 .daily-item a{overflow-wrap:anywhere}
@media (max-width:760px){
  .reading.daily-v3 .daily-item{padding:12px 13px 11px;border-radius:10px;margin-bottom:11px}
  .reading.daily-v3 .daily-item h3{font-size:1.04rem}
}
@media print{.reading.daily-v3 .daily-item{box-shadow:none;break-inside:avoid}}
"""

# PHASE III round 59: Daily Intelligence 3.0 step 3 — the daily filter bar reads as one control surface.
CSS = CSS + """
.reading.daily-v3 .daily-filter{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:10px 12px;box-shadow:var(--shadow);gap:8px}
.reading.daily-v3 .daily-filter button[aria-pressed="true"]{font-weight:700;box-shadow:inset 0 0 0 1px var(--accent)}
.reading.daily-v3 .daily-filter-tools{gap:8px}
.reading.daily-v3 .daily-filter-tools input[type="search"],.reading.daily-v3 .daily-filter-tools select{border-radius:999px;background:var(--bg-soft);border-color:var(--line)}
.reading.daily-v3 .daily-filter-tools input[type="search"]{padding:7px 14px}
.reading.daily-v3 .daily-filter-tools select{padding:7px 12px}
.reading.daily-v3 .daily-filter-count{background:var(--accent-soft);color:var(--accent-ink);font-weight:700;border-radius:999px;padding:2px 10px}
.reading.daily-v3 details.editor-notes>summary{font-weight:600;color:var(--fg-soft)}
"""

# PHASE III round 59b: the always-visible personalised control surface (my_radar mounts into .mr-root and sets
# body.mr-enhanced, which hides .daily-filter). These higher-specificity rules scope to .reading.daily-v3 only.
CSS = CSS + """
.reading.daily-v3 .mr-root{display:block;background:var(--card);border:1px solid var(--line);border-radius:13px;padding:12px 14px;margin:14px 0 12px;box-shadow:var(--shadow)}
.reading.daily-v3 .mr-root .mr-tabs{display:inline-flex;gap:4px;padding:4px;background:var(--bg-soft);border:1px solid var(--line);border-radius:11px;max-width:100%}
.reading.daily-v3 .mr-root .mr-tabs .mr-btn{min-height:38px;padding:6px 14px;border-color:transparent;background:transparent;color:var(--fg-soft);border-radius:8px;font-weight:600}
.reading.daily-v3 .mr-root .mr-tabs .mr-btn[aria-pressed="true"],.reading.daily-v3 .mr-root .mr-tabs .mr-btn[aria-selected="true"],.reading.daily-v3 .mr-root .mr-tabs .mr-btn.mr-on{background:var(--accent);border-color:var(--accent);color:#fff}
.reading.daily-v3 .mr-root .mr-banner{border:1px solid var(--line);background:var(--bg-soft);border-radius:11px}
.reading.daily-v3 .mr-root .mr-searchbar input[type="search"],.reading.daily-v3 .mr-root .mr-searchbar select{border-radius:999px;background:var(--bg-soft);border-color:var(--line);color:var(--fg)}
.reading.daily-v3 .mr-root .mr-pills .mr-btn{border-radius:999px}
@media (max-width:760px){.reading.daily-v3 .mr-root{padding:10px 11px;border-radius:11px}}
"""

# PHASE III round 60: official identifier chip next to the kind pill on Daily 3.0 cards (e.g. recall Z-0739-2027).
CSS = CSS + """
.reading.daily-v3 .daily-item .daily-tags{display:flex;flex-wrap:wrap;align-items:center;gap:6px;margin:0 0 8px}
.reading.daily-v3 .daily-item .daily-tags .daily-kind{margin:0}
.reading.daily-v3 .daily-item .daily-id{display:inline-block;padding:2px 10px;border-radius:999px;border:1px solid var(--line);background:var(--bg-soft);color:var(--fg-soft);font-family:var(--mono);font-size:.74rem;font-weight:700;line-height:1.6;letter-spacing:.01em;white-space:nowrap}
@media (max-width:760px){.reading.daily-v3 .daily-item .daily-id{white-space:normal;overflow-wrap:anywhere}}
"""

# PHASE III round 62: Daily 3.0 step 5 — collection-status and monitoring-coverage cards share one appendix frame.
CSS = CSS + """
.daily-v3-appendix{max-width:var(--measure);margin:22px auto 0;display:grid;gap:14px}
.daily-v3-appendix>section.card{margin:0;border:1px solid var(--line);border-radius:13px;background:var(--card);padding:16px 18px;box-shadow:var(--shadow)}
.daily-v3-appendix>section.card h2{margin:0 0 8px;padding:0;border:0;font-size:1rem;line-height:1.35;letter-spacing:.01em;color:var(--fg)}
.daily-v3-appendix>section.card p.small{line-height:1.62}
.daily-v3-appendix table.grid{display:table;width:100%;border-collapse:collapse;font-size:.86rem;margin:0;gap:0;grid-template-columns:none}
.daily-v3-appendix table.grid th,.daily-v3-appendix table.grid td{padding:7px 9px;border-bottom:1px solid var(--line);text-align:left;vertical-align:top}
.daily-v3-appendix table.grid tbody tr:last-child td{border-bottom:0}
.daily-v3-appendix .daily-days{gap:5px}
.daily-v3-appendix .daily-day{border-radius:999px}
@media (max-width:760px){.daily-v3-appendix{max-width:none;margin-top:16px;gap:11px}.daily-v3-appendix>section.card{padding:12px 13px;border-radius:11px}}
@media print{.daily-v3-appendix>section.card{box-shadow:none;break-inside:avoid}}
"""
