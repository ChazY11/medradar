"""SHOWCASE-001 visual layer: additive overrides on top of theme.CSS.

Keeps the stable server-rendered classes (.card, .chip, .stat, .gap, table, ...)
working, while giving the public product one coherent editorial/technical look:
neutral paper, deep forest ink, one accent, thin rules, tabular numerals,
a real five-item navigation and a mobile-first header.
"""

CSS = """
/* ---------------------------------------------------------------- tokens */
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
  --mono:ui-monospace,SFMono-Regular,"SF Mono",Menlo,Consolas,monospace;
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
html{scroll-behavior:smooth}
body{background:var(--bg);color:var(--fg);font:15.5px/1.68 var(--font)}
.wrap{max-width:1220px;padding:0 28px}
main.wrap{padding-top:6px;padding-bottom:40px}
a{text-underline-offset:3px}
::selection{background:var(--accent-soft);color:var(--fg)}
h1,h2,h3,h4{text-wrap:balance}
h1{font-size:clamp(28px,3.4vw,40px);line-height:1.16;letter-spacing:-.025em;font-weight:740}
h2{font-size:clamp(19px,2vw,24px);letter-spacing:-.012em;margin:38px 0 14px;padding-bottom:10px;border-bottom:1px solid var(--line)}
h3{font-size:15px;letter-spacing:0;text-transform:none;color:var(--fg);font-weight:700;margin:22px 0 8px}
p{margin:0 0 12px}
.small{font-size:13px}
.muted{color:var(--muted)}

/* ---------------------------------------------------------------- header */
header{position:sticky;top:0;z-index:30;background:color-mix(in srgb,var(--bg) 92%,transparent);
  backdrop-filter:saturate(1.25) blur(12px);border-bottom:1px solid var(--line)}
header .wrap{display:flex;align-items:center;gap:22px;min-height:64px;padding-top:0;padding-bottom:0;flex-wrap:nowrap}
.brand{display:flex;align-items:center;gap:10px;font-weight:750;letter-spacing:-.02em;font-size:18px;color:var(--fg);white-space:nowrap;text-decoration:none}
.brand:hover{text-decoration:none}
.brand .mark{display:inline-block;width:19px;height:19px;border-radius:50%;border:2px solid var(--accent);position:relative;transform:none;background:transparent}
.brand .mark::after{content:"";position:absolute;width:5px;height:5px;border-radius:50%;background:var(--accent);left:50%;top:50%;transform:translate(-50%,-50%)}
.brand span{color:var(--muted);font-weight:500;font-size:11.5px;letter-spacing:.05em;text-transform:uppercase;margin-left:2px}
header nav{margin-left:auto;display:flex;align-items:center;gap:2px;flex-wrap:nowrap;font-size:14px}
header nav > a{padding:8px 12px;border-radius:6px;color:var(--fg-soft);white-space:nowrap;font-weight:520}
header nav > a:hover{background:var(--card-soft);color:var(--fg);text-decoration:none}
header nav > a.on{background:var(--accent-soft);color:var(--accent-ink);font-weight:680}
.nav-more{display:block;position:relative;margin:0;border:0;padding:0;background:transparent;border-radius:0}
.nav-more>summary{display:inline-flex;align-items:center;gap:4px;min-height:36px;padding:8px 12px;border:0;border-radius:6px;background:transparent;cursor:pointer;list-style:none;color:var(--fg-soft);font:inherit;font-weight:520;line-height:1.2}
.nav-more>summary::-webkit-details-marker{display:none}
.nav-more>summary::after{content:"▾";font-size:.72em;opacity:.65}
.nav-more[open]>summary::after{content:"▴"}
.nav-more>summary:hover,.nav-more[open]>summary{background:var(--card-soft);color:var(--fg)}
.nav-more-list{display:none;position:absolute;right:0;top:calc(100% + 9px);width:360px;padding:8px;background:var(--card);
  border:1px solid var(--line);border-radius:8px;box-shadow:0 16px 38px rgba(18,32,23,.16);z-index:60;
  grid-template-columns:1fr 1fr;gap:3px}
.nav-more[open] .nav-more-list{display:grid}
.nav-more-list a{display:block;padding:9px 11px;border-radius:5px;color:var(--fg-soft);font-size:13.5px;line-height:1.35;white-space:normal}
.nav-more-list a:hover{background:var(--card-soft);color:var(--fg);text-decoration:none}
.nav-more-list a.on{color:var(--accent-ink);font-weight:650;background:var(--accent-soft)}

/* ---------------------------------------------------------------- shared controls */
button,input,select,textarea{font:inherit;color:inherit}
input[type=search],input[type=text],input[type=number],select{padding:9px 11px;border:1px solid var(--line-strong);border-radius:5px;background:var(--card);min-height:42px}
button,.button{display:inline-flex;align-items:center;justify-content:center;gap:6px;min-height:42px;padding:9px 16px;border:1px solid var(--accent);border-radius:5px;
  background:var(--accent);color:#fff;font-weight:650;cursor:pointer;text-decoration:none}
button:hover,.button:hover{filter:brightness(1.08);text-decoration:none}
a.button.secondary{background:transparent;color:var(--accent-ink);border-color:var(--line-strong)}
:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
.card{background:var(--card);border:1px solid var(--line);border-radius:var(--radius);box-shadow:var(--shadow);padding:18px 20px}
.card:hover{box-shadow:var(--shadow-hover)}
.chip{border-radius:999px;padding:2px 9px;border:1px solid var(--line);background:var(--card-soft);font-size:12px}
.stat{background:var(--card);border-radius:var(--radius);border:1px solid var(--line);padding:16px}
.stat b{font-size:clamp(22px,2vw,28px);letter-spacing:-.02em}
.verdict{border-left:3px solid var(--accent);background:var(--card-soft);border-radius:0 6px 6px 0;padding:10px 14px;margin:18px 0;color:var(--fg-soft);font-size:14px}
.hero{padding-top:26px}
.hero h2{font-size:clamp(22px,2.4vw,30px);border:0;padding:0;margin:0 0 8px}
form.search{display:flex;gap:8px;align-items:center;flex-wrap:wrap}
form.search input[type=search],form.search input[type=text]{flex:1 1 320px;min-height:46px}
form.search button{min-height:46px}
.examples{display:flex;flex-wrap:wrap;gap:7px;align-items:center}
.examples a{border:1px solid var(--line);border-radius:999px;padding:4px 10px;background:var(--card);font-size:12.5px;color:var(--fg-soft);text-decoration:none}
.examples a:hover{border-color:var(--accent);color:var(--accent-ink)}
table{font-size:13.6px}
th{font-size:11.5px;letter-spacing:.05em;text-transform:uppercase;color:var(--muted)}
td,th{padding:9px 10px}
footer{border-top:1px solid var(--line);margin-top:46px;padding:24px 0 36px;color:var(--muted);font-size:12.5px;background:var(--bg-soft)}

/* ---------------------------------------------------------------- showcase home */
.showcase-hero{padding:54px 0 30px;border-bottom:1px solid var(--line);margin-bottom:26px;position:relative}
.showcase-hero::before{content:"";position:absolute;inset:0;pointer-events:none;opacity:.35;
  background-image:linear-gradient(var(--line) 1px,transparent 1px),linear-gradient(90deg,var(--line) 1px,transparent 1px);
  background-size:64px 64px;mask-image:linear-gradient(to bottom,rgba(0,0,0,.45),transparent 75%)}
.showcase-hero>*{position:relative}
.showcase-eyebrow{font-family:var(--mono);font-size:11.5px;letter-spacing:.14em;text-transform:uppercase;color:var(--muted);display:flex;align-items:center;gap:9px}
.showcase-eyebrow::before{content:"";display:inline-block;width:22px;height:1px;background:var(--accent)}
.showcase-title{font-size:clamp(34px,5vw,60px);line-height:1.08;letter-spacing:-.035em;margin:16px 0 18px;max-width:980px;font-weight:760}
.showcase-title em{font-style:normal;color:var(--accent-ink)}
.showcase-lede{font-size:clamp(16px,1.5vw,19px);line-height:1.65;max-width:760px;color:var(--fg-soft);margin:0 0 24px}
.showcase-search{display:flex;gap:8px;max-width:800px;margin:0 0 10px}
.showcase-search input{flex:1;min-width:0;min-height:52px;padding:0 16px;font-size:15px;background:var(--card);border:1px solid var(--line-strong);border-radius:6px}
.showcase-search button{min-height:52px;padding:0 22px;border-radius:6px}
.showcase-quick{font-size:12.5px;color:var(--muted);display:flex;flex-wrap:wrap;gap:6px 12px;align-items:center;margin:0 0 28px}
.showcase-quick a{color:var(--fg-soft);text-decoration:none;border-bottom:1px solid var(--line)}
.showcase-quick a:hover{color:var(--accent-ink);border-color:var(--accent)}
.showcase-routes{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:0;border-top:1px solid var(--line-strong);border-bottom:1px solid var(--line-strong);margin:8px 0 22px}
.showcase-route{display:flex;flex-direction:column;min-height:186px;padding:15px 20px 17px;color:var(--fg);text-decoration:none;border-left:1px solid var(--line);transition:background .15s ease}
.showcase-route:first-child{border-left:0;padding-left:0}
.showcase-route:last-child{padding-right:0}
.showcase-route:hover{background:var(--card-soft);text-decoration:none}
.showcase-route .num{font-family:var(--mono);font-size:11px;letter-spacing:.12em;color:var(--muted);margin-bottom:9px}
.showcase-route .rt{font-size:11.5px;letter-spacing:.06em;text-transform:uppercase;color:var(--accent-ink);font-weight:680;margin-bottom:7px}
.showcase-route h3{font-size:17px;line-height:1.35;margin:0 0 7px;font-weight:700;letter-spacing:-.01em}
.showcase-route p{font-size:12.8px;line-height:1.55;color:var(--muted);margin:0;flex:1}
.showcase-route .arrow{font-size:12.5px;color:var(--accent-ink);font-weight:650;margin-top:10px}
.showcase-meta{display:flex;flex-wrap:wrap;gap:18px 28px;align-items:baseline;font-size:12.5px;color:var(--muted)}
.showcase-meta b{color:var(--fg);font-weight:650}
.showcase-meta a{color:var(--accent-ink);font-weight:600;text-decoration:none}
.showcase-section-kicker{font-family:var(--mono);font-size:11px;letter-spacing:.1em;text-transform:uppercase;color:var(--muted);margin:32px 0 10px}

/* ---------------------------------------------------------------- research center */
.library-toc{display:block;margin:0;padding:0;width:auto;font-size:inherit}
.library-toc ol{display:block}
.library-toc a{overflow-wrap:anywhere}
@media(max-width:380px){.library-toc ol{columns:1}}

.library-head{padding-top:34px}
.library-tabs{display:flex;flex-wrap:wrap;gap:6px;margin:14px 0 18px}
.library-tabs a{display:inline-flex;align-items:center;gap:6px;padding:6px 11px;border:1px solid var(--line);border-radius:999px;background:var(--card);color:var(--fg-soft);font-size:12.8px;text-decoration:none}
.library-tabs a span{font-size:11px;color:var(--muted);font-variant-numeric:tabular-nums}
.library-tabs a:hover{border-color:var(--accent);color:var(--fg);text-decoration:none}
.library-tabs a.on{background:var(--accent);border-color:var(--accent);color:#fff;font-weight:650}
.library-tabs a.on span{color:rgba(255,255,255,.75)}
.library-featured{margin:4px 0 24px;padding:16px 0 20px;border-top:1px solid var(--line);border-bottom:1px solid var(--line)}
.library-featured .showcase-section-kicker{margin:0 0 10px}
.feature-grid{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:10px}
.feature-card{display:flex;flex-direction:column;min-height:172px;padding:14px;border:1px solid var(--line);border-radius:6px;background:var(--card);color:var(--fg);text-decoration:none}
.feature-card:hover{border-color:var(--accent);text-decoration:none;box-shadow:var(--shadow-hover)}
.feature-kicker{font-family:var(--mono);font-size:10px;letter-spacing:.08em;color:var(--muted);text-transform:uppercase;margin-bottom:7px}
.feature-card b{font-size:14px;line-height:1.4;font-weight:700;letter-spacing:-.01em;margin-bottom:6px;display:-webkit-box;-webkit-line-clamp:3;-webkit-box-orient:vertical;overflow:hidden}
.feature-sum{font-size:12px;line-height:1.5;color:var(--muted);flex:1;display:-webkit-box;-webkit-line-clamp:3;-webkit-box-orient:vertical;overflow:hidden}
.feature-go{font-size:12px;color:var(--accent-ink);font-weight:650;margin-top:8px}
@media(max-width:900px){.feature-grid{grid-template-columns:repeat(2,minmax(0,1fr))}}
@media(max-width:560px){.feature-grid{grid-template-columns:1fr}.feature-card{min-height:0}.library-tabs{flex-wrap:nowrap;overflow-x:auto;padding-bottom:3px}.library-tabs a{white-space:nowrap}}

.front-search button{white-space:nowrap;flex:0 0 auto}
@media(max-width:760px){
  .library-side{max-height:220px;overflow:auto;padding:10px 14px}
  .library-toc ol{columns:2;column-gap:16px}
  .library-toc li{break-inside:avoid}
}
.not-found-path{font-family:var(--mono);font-size:.88em;background:var(--card-soft);padding:1px 6px;border-radius:4px;overflow-wrap:anywhere}
/* ---------------------------------------------------------------- directory / discover */
.dir-head{padding:34px 0 8px;border-bottom:1px solid var(--line);margin-bottom:20px}
.dir-head .kicker{font-family:var(--mono);font-size:11.5px;letter-spacing:.12em;text-transform:uppercase;color:var(--muted)}
.dir-head h1{margin:8px 0 10px}
.dir-head p{max-width:760px;color:var(--fg-soft)}
.dir-search{display:flex;gap:8px;max-width:720px;margin:18px 0 6px}
.dir-search input{flex:1;min-width:0;min-height:48px}
.dir-search button{min-height:48px}
.dir-grid{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:10px;margin:12px 0 26px}
.dir-tile{display:flex;flex-direction:column;gap:4px;padding:14px;border:1px solid var(--line);border-radius:6px;background:var(--card);text-decoration:none;color:var(--fg);min-height:92px}
.dir-tile:hover{border-color:var(--accent);text-decoration:none}
.dir-tile b{font-size:14.5px;font-weight:650}
.dir-tile span{font-size:12px;color:var(--muted);line-height:1.45}
.dir-tile .tag{font-family:var(--mono);font-size:10.5px;color:var(--accent-ink);letter-spacing:.04em}
.dir-list{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px;margin:12px 0 24px}
.dir-row{display:flex;align-items:baseline;justify-content:space-between;gap:12px;padding:13px 15px;border:1px solid var(--line);border-radius:6px;background:var(--card);text-decoration:none;color:var(--fg)}
.dir-row:hover{border-color:var(--accent);text-decoration:none}
.dir-row .en{font-size:12px;color:var(--muted);margin-left:8px;font-weight:400}
.dir-row .go{color:var(--accent-ink);font-size:12.5px;white-space:nowrap}
.dir-note{padding:12px 15px;border-left:3px solid var(--accent);background:var(--card-soft);border-radius:0 6px 6px 0;color:var(--fg-soft);font-size:13px;max-width:900px}
.discover-result{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px;margin:18px 0}
.discover-card{padding:20px;border:1px solid var(--line);border-radius:6px;background:var(--card);text-decoration:none;color:var(--fg);display:block}
.discover-card:hover{border-color:var(--accent);text-decoration:none}
.discover-card .k{font-family:var(--mono);font-size:10.5px;letter-spacing:.1em;text-transform:uppercase;color:var(--muted)}
.discover-card h2{font-size:20px;border:0;margin:6px 0 6px;padding:0}
.discover-card p{font-size:13px;color:var(--muted);margin:0 0 12px}
.discover-card .go{font-size:12.5px;color:var(--accent-ink);font-weight:650}
.discover-links{display:flex;flex-wrap:wrap;gap:8px 16px;margin-top:10px}
.discover-links a{font-size:12.5px;font-weight:650;color:var(--accent-ink);text-decoration:none}
.discover-links a:hover{text-decoration:underline}

/* ---------------------------------------------------------------- mobile */
@media(max-width:900px){
  .showcase-routes{grid-template-columns:1fr}
  .showcase-route{min-height:0;border-left:0;border-top:1px solid var(--line);padding:15px 0}
  .showcase-route:first-child{border-top:0;padding-top:6px}
  .dir-grid{grid-template-columns:repeat(2,minmax(0,1fr))}
}
@media(max-width:900px){table{display:block;overflow-x:auto;max-width:100%;width:100%;-webkit-overflow-scrolling:touch}}
@media(max-width:760px){
  body{font-size:15px}
  .wrap{padding-left:16px;padding-right:16px}
  header .wrap{flex-wrap:wrap;min-height:0;gap:0;padding:0}
  .brand{width:100%;min-height:46px;padding:10px 16px 6px;font-size:17px}
  .brand span{display:none}
  header nav{margin:0;width:100%;max-width:100%;padding:0 8px 4px;display:flex;justify-content:space-between;align-items:center;gap:0;flex-wrap:nowrap;border-top:1px solid var(--line);font-size:13px}
  header nav > a,.nav-more>summary{min-height:44px;padding:0 6px;display:inline-flex;align-items:center;justify-content:center;font-size:12.6px;white-space:nowrap}
  .nav-more{display:block;position:relative}
  .nav-more-list{position:absolute;right:0;top:calc(100% + 4px);width:min(320px,calc(100vw - 24px));max-height:68vh;overflow:auto;grid-template-columns:1fr 1fr}
  .showcase-hero{padding:30px 0 20px;margin-bottom:18px}
  .showcase-title{font-size:clamp(30px,8.8vw,40px);letter-spacing:-.03em;margin:12px 0 14px}
  .showcase-lede{font-size:15.5px;margin-bottom:18px}
  .showcase-search{flex-direction:column;gap:8px}
  .showcase-search input,.showcase-search button{width:100%;min-height:48px}
  .showcase-quick{margin-bottom:20px}
  .showcase-meta{gap:8px 16px;font-size:12px}
  .dir-head{padding-top:22px}
  .dir-grid{grid-template-columns:1fr 1fr;gap:8px}
  .dir-tile{padding:12px;min-height:96px}
  .dir-list,.discover-result{grid-template-columns:1fr}
  .dir-search{flex-direction:column}
  .dir-search input,.dir-search button{width:100%}
  h1{font-size:clamp(25px,7vw,32px)}
  h2{font-size:19px;margin-top:30px}
  .card{padding:15px 16px}
  table{display:block;overflow-x:auto;max-width:100%;-webkit-overflow-scrolling:touch}
  .stat{padding:13px}
  .verdict{font-size:13px;padding:9px 11px}
  form.search{flex-direction:column;align-items:stretch}
  form.search input[type=search],form.search input[type=text],form.search button{width:100%;flex:1 1 auto}
}
@media(max-width:360px){
  header nav > a,.nav-more>summary{font-size:12px;padding:0 4px}
  .dir-grid{grid-template-columns:1fr}
}
@media print{
  header,.showcase-search,.showcase-routes{display:none!important}
}
@media(min-width:761px) and (max-width:820px){
  header nav > a,.nav-more>summary{padding-left:6px;padding-right:6px;font-size:12.8px}
}

@media (prefers-reduced-motion: reduce){
  html{scroll-behavior:auto}
  *,*::before,*::after{animation-duration:.01ms!important;animation-iteration-count:1!important;transition-duration:.01ms!important;scroll-behavior:auto!important}
}

/* PHASE II (2026-12-23): touch-target hit areas — inline links 21–25px and daily <summary> 30px at 390px. */
main a{padding-top:5px;padding-bottom:5px}
main summary,details.reading-src>summary{padding-top:5px;padding-bottom:5px}
"""


# Round 32/200: flagship filter chips and card CTA links get 36px touch targets.
CSS = CSS + "\n.fp-chip{min-height:36px;display:inline-flex;align-items:center}\n.fp-card-link{min-height:36px;display:inline-flex;align-items:center}\n"
