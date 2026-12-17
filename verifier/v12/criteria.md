# TOTAL ASSET INTEGRATION-001 — v12

Created: 2026-12-15. Branch: `integration/evidence-links-001`, stacked on #1094 / v11.

## Slice under test

Preserve already-collected original-source fields when generating research records: validated FDA document URLs and check metadata, paper PMID/title links, and intelligence-event evidence URLs. Render them through the v11 progressive reader without changing identity, matching, collection or database schemas.

## Acceptance

1. Regulatory evidence retains the original URL, HTTP status, byte count and check time; a valid FDA URL is clickable.
2. Paper evidence retains PMID/title/year/match level. Only a numeric PMID produces a PubMed URL; missing or malformed identifiers do not invent links.
3. Event evidence retains event id/title/source and the first valid HTTP(S) evidence URL. Invalid JSON, missing URLs and unsafe schemes produce no source link and no crash.
4. Existing research loop, source-URL safety and v11 reader tests pass; standard selftest and licence gate pass with `--full`.
5. Every invocation appends timestamp, command, exit code and result summaries to `verifier/runs/total-asset-integration-v12.log`.
6. Local success is not a claim that stored production reports were regenerated or that production deployed. Existing stored reports require the existing `research-refresh` path after deployment.

## Difference from v11

v11 verifies historical frontend integration. v12 verifies that the underlying stored evidence contains the original-source fields that the reader can use; it does not replace v11 or any identity/production gate.
