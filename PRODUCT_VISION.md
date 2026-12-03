# PRODUCT_VISION.md — what MedRadar is

## One sentence

**A medical-device intelligence site where every number can be traced to the FDA record behind it, and every gap says why it is a gap.**

## Who it is for

R&D staff, product managers, strategy and competitive-intelligence analysts at medical-device companies. They arrive with a name (a company, a
K number, a DI, a brand, a product code) and one question: *is there evidence here, and what does it say?*

## The product is the server-rendered site

`https://medradar.icu` — one HTTP response per page, numbers already in it, no JavaScript requirement, printable. The React workbench that
shipped beside it was retired on 2026-12-03 (see `DECISIONS.md`): its bundle called `/api/health` and `/api/search`, which this server never
served, so it could only ever show empty states.

## What a reader can do today (measured)

- Search a K number, DI, DUNS, model, brand, company, Chinese company name (美敦力 → Medtronic) or Chinese category (起搏器 → pacemaker), and be
  told which interpretation was used.
- Read a company: 45,433 devices, 121 clearances, 53,128 failure records, ≥200 trials (cap disclosed), patents, papers — with the caveat that
  it is one of 11 same-name registrations.
- Read a device: what cleared it, what the manufacturer wrote about it, what went wrong in the field, which papers produced it.
- See a product code's population (`/code?code=NKB`), a technology field (`/areas`), the lineage of a device family (`/lineage`), trials
  (`/trials`), the paper corpus (`/preprints`), source coverage and its gaps (`/sources`), operator state (`/ops`).

## What it refuses to be

- Not a market-share, sales or risk-rate estimator. Record counts are **not** sales, adoption or failure rates, and no page says otherwise.
- Not a real-time feed. Snapshots carry their build time; a stale number says when it was taken.
- Not a predictive model. Descriptive only; no ranking that implies a forecast.
- Not a demo. Demonstration data never appears on a reader path.

## The next 200 rounds, in one line each

M1 keep every endpoint bounded and cached (no request may trigger a full build). M2/M3 finish the page-by-page rebuild: one conclusion sentence
with denominators, breadcrumbs, and honest empty states. M4 analysis tools that answer questions rather than list tables. M5 maturity: an SSR
browser acceptance suite, mobile and accessibility passes, and operational drills.
