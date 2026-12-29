# FDA device enforcement reports (openFDA) — source probe

Measured 2026-12-29 from the collector host (tc), unauthenticated openFDA API:

- Endpoint: `https://api.fda.gov/device/enforcement.json`
- `GET ...?limit=1&sort=report_date:desc` → HTTP 200, `meta.results.total` **40,821**,
  `meta.last_updated` **2026-12-16**, newest row `Z-0635-2027` (Integra LifeSciences,
  Class II, report_date 20261216).
- `GET ...?limit=1&sort=report_date:asc` → earliest `report_date` **2012-06-20**
  (`Z-1809-2012`). Years 2002–2011 answer 404 (no rows); the adapter treats 404 as an
  empty result, not a source failure.
- Counts by `classification`: Class I **3,721**, Class II **36,057**, Class III **1,042**.
- Counts by `report_date` year 2012..2026: 1310, 2249, 3059, 2495, 3246, 2615, 3757, 2801,
  3055, 2303, 2192, 2477, 3394, 2908, 2960 — every year is below openFDA's skip ceiling
  (25,000), so calendar-year scopes are safe for deliberate backfill.
- Incremental recent window: `report_date:[20260929 TO 20261229]` = **762** rows.

## Relation to `/device/recall.json`

A live cross-check of the newest row:

| field | enforcement | recall |
| --- | --- | --- |
| product recall number | `recall_number` Z-0635-2027 | `product_res_number` Z-0635-2027 |
| event number | `event_id` 100119 | `res_event_number` 100119 |

The recall endpoint does not publish FDA's classification; this endpoint does. The
enforcement row is stored as a separate observation source (`openfda_enforcement`,
`source_record_id = enforcement:<recall_number>`) and writes both official identifiers,
so the unified event layer joins it with `openfda_recall` rather than overwriting it.

## Time semantics

- `recall_initiation_date` → `event_at` (firm's action date)
- `report_date` → `published_at` (FDA enforcement-report publication date)
- `center_classification_date` → payload only (classification date, not publication)
- `first_observed_at` → ledger ingest clock; never fabricated from report date.

## Reproduction

```bash
curl -s 'https://api.fda.gov/device/enforcement.json?limit=1&sort=report_date:desc'
curl -s 'https://api.fda.gov/device/enforcement.json?limit=1&sort=report_date:asc'
curl -sG 'https://api.fda.gov/device/enforcement.json' --data-urlencode 'limit=1' \
  --data-urlencode 'search=recall_number:"Z-0635-2027"'
curl -sG 'https://api.fda.gov/device/recall.json' --data-urlencode 'limit=1' \
  --data-urlencode 'search=product_res_number:"Z-0635-2027"'
```

The adapter's `official_url` points at the openFDA row query (`recall_number:"..."`), which
is publicly reachable; `accessdata.fda.gov` pages were not relied on here.
