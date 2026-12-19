# Image and figure provenance

**Policy.** MedRadar does not ship fabricated imagery. Images are deterministic original assets or real captures. No stock photography, AI-generated imagery, mock-up UI or unsupported metrics are used.

## Regenerate

```bash
python tools/homepage/build_showcase_assets.py # banner, social source and product-flow illustration
python tools/site/build_site.py                # current gateway; historical pages stay frozen
python tools/homepage/capture_showcase.py      # production PNGs + social PNG + SHA-256 manifest
```

The builders support `--check`. The capture script writes `showcase-capture-manifest.json` with source/final URLs, UTC time, viewports and SHA-256 hashes. `tests/test_showcase_brand.py` and `tests/test_site.py` guard the result.

## Current SHOWCASE-001 assets

| File | Purpose | Source |
|---|---|---|
| `docs/assets/brand/showcase-banner-{light,dark}.svg` | Current README banner, light/dark GitHub variants | `tools/homepage/build_showcase_assets.py` |
| `docs/assets/brand/social-preview.svg` | 1280×640 Social Preview source | Same generator; capture script rasterises the handoff PNG |
| `docs/assets/architecture/product-flow.svg` | Product-flow summary explicitly labelled **Illustration** | Same deterministic generator |
| `docs/assets/screenshots/product-library-desktop.svg` | Real Research Center preview | 2026-12-19 production capture; 1440×1000 original resized to 1000×694 and JPEG-compressed, no content edits or compositing |

These original assets contain no third-party logos, generated-AI artwork, numerical performance claims or simulated product UI. GitHub Social Preview still requires a maintainer to upload the generated PNG manually. The SVG is committed; the PNG and original captures accompany the SHOWCASE-001 handoff and can be reproduced with the capture script.

`showcase-capture-manifest.json` records the original desktop/mobile PNG SHA-256 hashes, source/final URLs, UTC capture time and viewports. Original PNGs are supplied in the handoff archive rather than silently represented as committed binaries.

## Historical research assets

The previous `banner-dark.*`, architecture diagrams, research figures, dashboard/report screenshots and `docs/preview.png` remain unchanged for existing research references. Their snapshot facts, including 375,378 events and 2026-10-31, describe only the historical work. They are not current README hero assets.

## Licence and attribution

Original assets use the repository's MIT licence. System fonts only; no webfont is redistributed. Underlying data belongs to its publishers: openFDA, ClinicalTrials.gov, SEC EDGAR and the other named sources retain their own terms.
