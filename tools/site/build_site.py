#!/usr/bin/env python3
"""Build only the current MedRadar GitHub Pages compatibility gateway.

The four historical research pages and generated dashboard/report are frozen
archives. They are intentionally not regenerated here, so an old snapshot cannot
replace the current product entry. All paths remain under docs/ for existing
citations. Usage: python tools/site/build_site.py [--check].
"""
from __future__ import annotations

import argparse
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TARGET = ROOT / "docs" / "index.html"
PRODUCT = "https://medradar.icu/"
LIBRARY = "https://medradar.icu/library"
GITHUB = "https://github.com/ChazY11/medradar"


def gateway() -> str:
    return f'''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="refresh" content="0; url={PRODUCT}">
<title>Medical Device Intelligence &middot; MedRadar</title>
<meta name="description" content="MedRadar is proactive, evidence-linked technology intelligence for medical-device R&D, product management and strategic decisions. Continue to the live product or Research Center; historical research remains available at stable archive paths.">
<meta name="color-scheme" content="light dark">
<meta name="theme-color" content="#081120">
<link rel="icon" href="assets/brand/favicon.svg" type="image/svg+xml">
<link rel="stylesheet" href="assets/css/site.css">
<script src="assets/js/site.js" defer></script>
</head>
<body>
<a class="skip" href="#main">Skip to content</a>
<header class="site-header">
  <div class="wrap header-inner">
    <a class="brand" href="index.html" aria-current="page"><img src="assets/brand/mark.svg" alt="" width="26" height="26"><span>MedRadar</span></a>
    <button class="nav-toggle" type="button" aria-expanded="true" aria-controls="site-nav"><span class="nav-toggle-bars" aria-hidden="true"></span> Menu</button>
    <nav class="nav" id="site-nav" aria-label="Primary"><ul>
      <li><a href="{PRODUCT}">Live product</a></li>
      <li><a href="{LIBRARY}">Research Center</a></li>
      <li><a href="research/index.html">Research archive</a></li>
      <li><a href="documentation/index.html">Documentation</a></li>
    </ul></nav>
    <div class="header-actions"><a class="pill" href="{PRODUCT}">Medical Device Intelligence</a><a class="gh" href="{GITHUB}">GitHub <span aria-hidden="true">&#8599;</span></a></div>
  </div>
</header>
<main id="main">
  <section class="hero"><div class="wrap hero-inner">
    <div>
      <p class="eyebrow">MedRadar &middot; Medical Device Intelligence</p>
      <h1 class="display">Medical-device change, connected to evidence.</h1>
      <p class="hero-copy">Proactive technology intelligence for medical-device R&amp;D, product management and strategic decisions. This legacy GitHub Pages address now leads directly to the current product.</p>
      <div class="btn-row mt-m"><a class="btn btn--light" href="{PRODUCT}">Open the live product</a><a class="btn btn--outline-light" href="{LIBRARY}">Open the Research Center</a></div>
      <p class="hero-meta"><span class="hero-status">Redirecting to medradar.icu</span><span>If the redirect does not run, use either button above.</span></p>
    </div>
    <aside class="snap" aria-labelledby="gateway-title">
      <div class="snap-head"><h2 class="snap-title" id="gateway-title">Current destinations</h2><span class="snap-flag">LIVE</span></div>
      <div class="snap-row"><span>Daily technology intelligence</span><a href="{PRODUCT}">Open</a></div>
      <div class="snap-row"><span>Deep research publication</span><a href="{LIBRARY}">Open</a></div>
      <div class="snap-row"><span>Current source coverage</span><a href="https://medradar.icu/sources">Open</a></div>
      <p class="snap-foot">The formal product is <b>medradar.icu</b>.<br>GitHub Pages is a compatibility entry, not a second product site.</p>
    </aside>
  </div></section>
  <section class="section" id="research-archive"><div class="wrap">
    <div class="section-head"><p class="eyebrow">Stable research references</p><h2 class="section-title">The historical research record stays online.</h2>
      <p class="lede">Earlier event studies, replay artefacts, generated dashboards and negative results remain available at their established paths. They are historical research, not a description of the current product's positioning or validated predictive performance.</p></div>
    <div class="grid grid--2 mt-m">
      <article class="card"><h3 class="card-title"><a href="research/index.html">Research overview</a></h3><p>Methods, event-study caveats, public-time limits and published negative results.</p></article>
      <article class="card"><h3 class="card-title"><a href="platform/index.html">Historical platform record</a></h3><p>The earlier source inventory, capability matrix and measured implementation limits.</p></article>
      <article class="card"><h3 class="card-title"><a href="explore/index.html">Generated artefacts</a></h3><p>The legacy dashboard, static report, replay and research figures remain linked.</p></article>
      <article class="card"><h3 class="card-title"><a href="documentation/index.html">Documentation archive</a></h3><p>Reproduction routes and canonical repository documents for auditors and contributors.</p></article>
    </div>
    <div class="callout callout--plain mt-m"><h3>Direct legacy paths are unchanged</h3><p><a href="dashboard.html">dashboard.html</a> &middot; <a href="report.html">report.html</a> &middot; <a href="metrics.json">metrics.json</a>. For the current product, use <a href="{PRODUCT}">medradar.icu</a> and <a href="{LIBRARY}">medradar.icu/library</a>.</p></div>
  </div></section>
</main>
<footer class="site-footer"><div class="wrap">
  <div class="footer-top"><div><a class="footer-brand" href="index.html"><img src="assets/brand/mark.svg" alt="" width="26" height="26"><span>MedRadar</span></a>
    <p class="footer-mission">MedRadar is Medical Device Intelligence for R&amp;D, product and strategy teams. This GitHub Pages address is a compatibility gateway to the live product and Research Center; the historical research archive remains available for existing citations.</p></div>
    <div class="footer-cols">
      <nav aria-labelledby="f-product"><p class="footer-h" id="f-product">Product</p><ul><li><a href="{PRODUCT}">Live product</a></li><li><a href="{LIBRARY}">Research Center</a></li><li><a href="https://medradar.icu/sources">Source coverage</a></li></ul></nav>
      <nav aria-labelledby="f-archive"><p class="footer-h" id="f-archive">Research archive</p><ul><li><a href="research/index.html">Research overview</a></li><li><a href="platform/index.html">Platform record</a></li><li><a href="explore/index.html">Explore artefacts</a></li><li><a href="dashboard.html">Dashboard</a></li><li><a href="report.html">Static report</a></li></ul></nav>
      <nav aria-labelledby="f-evidence"><p class="footer-h" id="f-evidence">Evidence</p><ul><li><a href="documentation/index.html">Documentation</a></li><li><a href="{GITHUB}/blob/main/docs/METHODS.md">Method contract</a></li><li><a href="{GITHUB}/blob/main/docs/DATA.md">Data inventory</a></li><li><a href="{GITHUB}/blob/main/docs/product/KNOWN_LIMITATIONS.md">Known limitations</a></li></ul></nav>
      <nav aria-labelledby="f-repository"><p class="footer-h" id="f-repository">Repository</p><ul><li><a href="{GITHUB}">GitHub</a></li><li><a href="{GITHUB}/blob/main/CHANGELOG.md">Changelog</a></li><li><a href="{GITHUB}/blob/main/ROADMAP.md">Roadmap</a></li><li><a href="{GITHUB}/blob/main/CONTRIBUTING.md">Contributing</a></li></ul></nav>
    </div></div>
  <div class="footer-base"><p>Historical research data snapshot <b>2026-10-31</b> &middot; package <b>v0.5.0</b> &middot; MIT</p><p><a href="{GITHUB}/blob/main/docs/INDEX.md">Documentation index</a> &middot; <a href="{GITHUB}/blob/main/CHANGELOG.md">Changelog</a> &middot; research and education, not investment advice.</p></div>
</div></footer>
</body>
</html>
'''


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    expected = gateway()
    if args.check:
        if not TARGET.is_file() or TARGET.read_text(encoding="utf-8") != expected:
            print("stale page: docs/index.html")
            return 1
        print("1 gateway page up to date; four historical pages frozen")
        return 0
    TARGET.write_text(expected, encoding="utf-8", newline="\n")
    print(f"wrote docs/index.html ({len(expected.encode('utf-8')):,} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
