<p align="center">
  <a href="https://medradar.icu/">
    <picture>
      <source media="(prefers-color-scheme: dark)" srcset="docs/assets/brand/showcase-banner-dark.svg">
      <img src="docs/assets/brand/showcase-banner-light.svg" alt="MedRadar — Medical Device Intelligence. Proactive technology intelligence for medical-device R&D, product and strategy teams." width="100%">
    </picture>
  </a>
</p>

<p align="center">
  <strong>Medical Device Intelligence</strong><br>
  Proactive, evidence-linked technology intelligence for medical-device R&amp;D, product management and strategic decisions.
</p>

<p align="center">
  <a href="https://medradar.icu/"><strong>Live Product</strong></a> ·
  <a href="https://medradar.icu/library"><strong>Research Center</strong></a> ·
  <a href="docs/INDEX.md">Documentation</a> ·
  <a href="#quick-start">Quick Start</a> ·
  <a href="README.zh-CN.md">中文</a> ·
  <a href="README.tr.md">Türkçe</a>
</p>

> See what is changing, understand how products are evolving, and follow each important claim back to its evidence.

## Live Product

**[Open MedRadar →](https://medradar.icu/)**

MedRadar is a working, server-rendered product for finding medical-device changes and investigating the products, companies and evidence behind them. Start with the daily intelligence desk, search a device identifier or company, or open a deep research report.

The live site distinguishes the date on a source record from the date MedRadar first detected it. Coverage gaps, uncertain identity and unavailable evidence are shown rather than silently filled.

## Research Center

**[Browse MedRadar Research →](https://medradar.icu/library)**

The Research Center publishes deep technical and strategic reports for medical-device R&amp;D, product and strategy readers. Reports connect product architecture, technology generations, regulatory evidence, clinical literature, competitive positioning and R&amp;D implications. Each report carries its own evidence boundary and review status.

## Documentation

- [Documentation index](docs/INDEX.md) — canonical reading map for the repository.
- [Product vision](PRODUCT_VISION.md) — users, product principles and non-goals.
- [Data contract](docs/product/DATA_CONTRACT.md) — source, time, identity and attribution semantics.
- [Methodology](docs/METHODS.md) and [assumptions](docs/ASSUMPTIONS.md) — research methods and their limits.
- [Known limitations](docs/product/KNOWN_LIMITATIONS.md) and [data coverage](docs/DATA.md) — what the evidence cannot support.
- [Contributing guide](CONTRIBUTING.md) — development and evidence-contribution workflow.

## Product Preview

<a href="https://medradar.icu/library"><img src="docs/assets/screenshots/product-library-desktop.png" alt="Real capture of the MedRadar Research Center with report search, filters, evidence dates and review status." width="100%"></a>

<a href="https://medradar.icu/"><img src="docs/assets/screenshots/product-home-desktop.png" alt="Real capture of the MedRadar daily intelligence desk, product and company research entry points, and recent evidence." width="100%"></a>

<sub>Real production captures from <a href="https://medradar.icu/">medradar.icu</a>, 19 December 2026, 1440×1000. No interface, data or text was composited or altered. The live product changes as new evidence arrives. <a href="docs/assets/ASSETS.md">Asset provenance</a>.</sub>

## Core Capabilities

| Status | Capability | What a reader can do |
|---|---|---|
| **Live** | Proactive industry discovery | Review newly detected product, company, safety, regulatory, patent and research signals, with source dates and first-detected dates kept separate. |
| **Live** | Product and technology research | Search regulatory identifiers, brands, product names and technology topics; inspect product records, evolution and linked evidence. |
| **Live** | FDA regulatory evidence | Follow 510(k), PMA, recall and related device records to official identifiers and available source documents. |
| **Live** | Company and competitor research | Investigate a company through its products, regulatory activity, associated research and competitive context. |
| **Live** | Papers and patent associations | Follow publication and patent links where available. Association strength and missing evidence are labelled; an assignee match is not presented as proof that a patent covers a device. |
| **Live** | Deep research publication | Read structured technical and strategic reports in the Research Center, including evidence dates, source links and review status. |
| **Limited by source coverage** | Cross-source intelligence | Coverage and validation vary by source and entity. Missing records are not converted into zeroes or confident conclusions. |
| **Historical research** | Event studies, replay and simulated portfolios | Preserved as research artefacts with negative results. They are not live product performance, validated forecasting or investment advice. |
| **Roadmap** | Broader and stronger evidence | Improve historical public-time recovery, entity resolution, source coverage and product-level evidence semantics. Roadmap items are not shipped claims. |

## Real Research Cases

These are live reports, not mock-up cards or placeholder case studies:

- **[FARAPULSE: catheter geometry, waveform platform and industrialisation barriers](https://medradar.icu/library/B01)** — a system-level look at pulsed-field ablation beyond the visible catheter shape.
- **[GE HealthCare CARESCAPE: from modular monitoring to a reconfigurable clinical acquisition platform](https://medradar.icu/library/A01)** — how modules, displays, software and central monitoring form a product architecture.
- **[GE HealthCare Voluson: technology and platform evolution](https://medradar.icu/library/D01)** — why hardware, software and commercial-configuration generations must be read separately.
- **[US medical-device M&amp;A, 2021–2026](https://medradar.icu/library/E01)** — technology acquisition, realised value and failure cases, with report-specific evidence boundaries.

## Evidence and Methodology

MedRadar is built around a simple rule: **an intelligence claim is only as useful as the evidence path behind it.**

1. **Keep identities explicit.** Regulatory identifiers, products, companies and associated works are different entities. Similar names are not proof of identity.
2. **Keep time fields separate.** Source-event dates, publication dates and MedRadar's first-detected time answer different questions.
3. **Keep provenance attached.** Readers can move from a record or report to the available official record, publication or filing.
4. **Keep uncertainty visible.** Partial coverage, capped collection, ambiguous attribution and missing documents remain labelled.
5. **Keep negative results.** Historical experiments and failed directions stay in the research record instead of being rewritten as marketing claims.

Read the [data contract](docs/product/DATA_CONTRACT.md), [method contract](docs/METHODS.md), [assumption register](docs/ASSUMPTIONS.md) and [known limitations](docs/product/KNOWN_LIMITATIONS.md) before reusing a result.

## Architecture

<picture>
  <img src="docs/assets/architecture/product-flow.svg" alt="Illustration of MedRadar's implemented flow from public evidence through identity and provenance to intelligence and decision surfaces." width="100%">
</picture>

<sub>Illustration, not a runtime telemetry diagram. It summarises the implemented repository flow; source coverage and validation still vary. Generated deterministically by <a href="tools/homepage/build_showcase_assets.py">tools/homepage/build_showcase_assets.py</a>.</sub>

The core is Python with a standard-library-first package, a server-rendered product, read-only evidence paths and reproducible research artefacts. Key entry points:

- [`medradar/radar/`](medradar/radar/) — live product, evidence adapters, research and publication surfaces.
- [`medradar/product/`](medradar/product/) — product identity, attribution, comparison and export contracts.
- [`medradar/intelligence/`](medradar/intelligence/) — source collection and event-processing infrastructure.
- [`docs/`](docs/INDEX.md) — product, data, method and historical research documentation.
- [`tests/`](tests/) and [`verifier/`](verifier/README.md) — regression suites and task-specific acceptance records.

## Quick Start

Requires Python 3.10–3.12.

```bash
git clone https://github.com/ChazY11/medradar.git
cd medradar
pip install -e '.[product]'

# Serve the product locally.
python -m medradar web --port 8787
# Open http://127.0.0.1:8787

# Run the offline demo from the committed snapshot.
medradar demo

# Run the offline test suite.
python -m pytest -q -o addopts=""
```

A clean clone does not contain the full production database. Live collection needs network access and is subject to each publisher's terms, availability and rate limits. See the [documentation index](docs/INDEX.md) and [data guide](docs/DATA.md) before rebuilding datasets.

## Data Sources

Source adapters and product integrations include:

| Source family | Examples | Evidence boundary |
|---|---|---|
| FDA and openFDA | 510(k), PMA, recalls, device identifiers and available FDA documents | A regulatory decision date is not automatically a public-posting timestamp. |
| Clinical research | ClinicalTrials.gov | Collection caps, study identity and first-posted dates must remain explicit. |
| Corporate evidence | SEC EDGAR filings and company disclosures | A company statement is evidence of what the company disclosed, not independent proof of every claim. |
| Scholarly works | PubMed and Crossref | Metadata, abstracts and full text are different evidence levels; association does not prove causation. |
| Patent publications | Public patent registries and publication services | Assignee, title and product-level coverage are different association strengths. |
| Industry and public-market disclosures | Public RSS/media adapters and CNInfo announcements | Source relevance, duplication and discovery time require separate handling. |

The [live coverage page](https://medradar.icu/sources) is the operational source of truth for current availability. The repository's [data inventory](docs/DATA.md) and [attribution notes](docs/ATTRIBUTION.md) describe dataset and publisher terms. NMPA coverage is not implied: where no usable source is loaded, MedRadar reports a gap rather than a zero.

## Historical Research and Negative Results

Earlier MedRadar work studied whether public evidence could anticipate medical-technology and market change. That work remains available for audit and reproduction:

- [Research overview](docs/RESEARCH.md), [case library](docs/CASES.md) and [calibration record](docs/CALIBRATION.md).
- [Legacy research site](https://chazy11.github.io/medradar/research/) and [generated research artefacts](https://chazy11.github.io/medradar/explore/).
- [Early-signal five-firm study](research/studies/early_signal_5firms/PHASE0_REPORT.md) — the lead-time gate returned **NO-GO**.
- [Market-to-R&amp;D experiments](experiments/reverse_rd_v2/) — added sources did not produce a demonstrated ranking gain under the frozen evaluation.
- [Known issues](KNOWN_ISSUES.md) and [learnings](LEARNINGS.md) — engineering and research failure records.

The historical snapshot lacks complete independent public-time evidence. Its event studies and simulated portfolios are in-sample research artefacts, not out-of-sample predictive validation, product revenue or investment advice.

## Contribution

Start with [CONTRIBUTING.md](CONTRIBUTING.md) and [good first issues](docs/GOOD_FIRST_ISSUES.md). High-value contributions include source adapters, company and product identity mappings, evidence corrections, reproducible research and documentation that makes uncertainty easier to inspect.

Do not remove a limitation or negative result to make a demo cleaner. Update the data or method contract before introducing a new metric, and include verification appropriate to the claim.

## Licence

MedRadar is available under the [MIT Licence](LICENSE). Source data and documents remain subject to their publishers' terms; see [attribution](docs/ATTRIBUTION.md) and [data notices](docs/DATA_NOTICE.md).

MedRadar provides research and intelligence infrastructure. It does not provide investment advice, clinical guidance or validated predictions of commercial success.

## Founder

**Chaz Yi / 易靖翔** — Founder &amp; Lead Developer of MedRadar; University College London undergraduate.

[GitHub](https://github.com/ChazY11) · [MedRadar](https://medradar.icu/) · [Research Center](https://medradar.icu/library)

<details>
<summary>Generated repository status (engineering metadata)</summary>

<!-- BEGIN GENERATED: status -->
<!-- generated: do not edit by hand; regenerate with tools/governance/gen_views.py -->
<!-- source-sha256: 8c684f3c7b83137f48c014692ce816ebd3a3c23583c34cf53a6e6123faa049b6 -->
<!-- payload-sha256: 18f6254cfd045f69a9ddcada7607c9adab232649e44a65127e792bfb4439d1e4 -->
**Project status** — generated from [`PROJECT_STATE.yaml`](PROJECT_STATE.yaml) at `2026-12-07T08:35:00+08:00` by `python tools/governance/gen_views.py`; edit the state file, never this block.

| Item | Value |
| --- | --- |
| Observed main head | [`8887eb5`](https://github.com/ChazY11/medradar/commit/8887eb5677215cfb2c42457ed28b0948c2024f21) — 2026-12-07 (may lag main; stale-by-design is a warning) |
| Verified baseline | `be0f5e4` (2,329 passed, 2,331 collected) |
| Release | 0.5.0 (unreleased) |
| Tests | 2,329 passed, 2 skipped, 0 failed (2,331 collected, offline) |
| Capabilities | 7 working · 6 draft · 1 retired |
| Research studies | 1 (0 with a public claim) |
| Data snapshot | 2026-12-04 — 59,860 events (local build; `data/` is gitignored) |
| Open PRs | 28 open (27 draft), 10 merged |
| Branch protection | not applied |

See [`docs/governance/GOVERNANCE.md`](docs/governance/GOVERNANCE.md) for the gates and [`docs/RESEARCH_INDEX.md`](docs/RESEARCH_INDEX.md) for the generated research index.
<!-- END GENERATED: status -->

</details>
