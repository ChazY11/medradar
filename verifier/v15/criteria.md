# SHOWCASE-001 acceptance criteria — v15

Scope: GitHub brand, three-language README consistency, original assets, real production captures, GitHub Pages compatibility and generated-content safety. This version does not measure product forecasting or production-server behaviour.

1. English, Simplified Chinese and Turkish READMEs present Medical Device Intelligence and link to `https://medradar.icu/` and `https://medradar.icu/library`.
2. English and Chinese cover product, Research Center, documentation, preview, capabilities, real cases, methodology, architecture, quick start, sources, contribution, licence and Founder.
3. Current READMEs do not reuse the historical banner, RADAR-001/PRODUCT-001 hero framing or simulated-portfolio returns as promotion.
4. Historical research, negative results, limitations, licence and attribution remain linked. Generated status blocks remain valid.
5. Original banner, social-preview and product-flow SVGs are deterministic, XML-valid and accessible; architecture is labelled Illustration.
6. The Research Center preview is a genuine 1440×1000 production capture, resized to 1000×694 and JPEG-compressed without content edits. Its wrapper and manifest disclose processing; capture script reproduces original desktop/mobile PNGs and Social Preview PNG.
7. `docs/index.html` redirects without JavaScript, offers current-product fallbacks and preserves research/platform/explore/documentation/dashboard/report paths.
8. Site, showcase-asset, generated-status and tool-index freshness checks pass.
9. Local Markdown/HTML links in all three READMEs resolve. Production and case URLs are checked with `--external`; sandbox GitHub HTTP timeouts are reported, not hidden.
10. Updated Pages, release, generated-README and brand regression tests pass.

Non-claims: no PR merge, no production-server change and no claim that repository settings or Pages deployment changed before maintainer action.
