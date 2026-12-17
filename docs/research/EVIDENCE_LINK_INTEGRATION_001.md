# EVIDENCE LINK INTEGRATION-001

Date: 2026-12-15. Branch: `integration/evidence-links-001`. Stacked on PR #1094.

## Asset finding

The research generator already queried valuable fields but discarded them when it converted rows into `Section.evidence`:

- `pdf_link_check`: URL, HTTP status, content bytes and checked-at time;
- `paper_device_link`: PMID, title, year and match level;
- `intel_event`: event id and original URLs inside `evidence_json`.

This change preserves those fields as structured evidence. The v11 reader renders them as original-source links and metadata while keeping internal table/key tracing separate.

## Safety contract

- FDA document links use `research._is_fda_source_url`, the document-host predicate. They do not use the separate intelligence-event predicate that requires a `source_url` query parameter.
- PubMed links are constructed only for numeric PMIDs. Missing or malformed identifiers remain visible without a link.
- Event links accept only HTTP(S), require a hostname and reject userinfo. Invalid JSON and unsafe schemes remain nonfatal and produce no source link.
- No identity, matching, collection or schema rule changes. No new source or external dependency.

## Verification

v12 targeted gate: 24 tests passed, including malformed-input negative controls. v11 compatibility: 55 tests passed. Research-related regression selection: 129 tests and 15 subtests passed. Standard selftest: 1,295 tests, OK, 3 skipped. Licence: PASS, 13 checks. The v11 Chromium gate also passed again with zero overflow, console errors and HTTP errors.

Every result, including the failing baseline and intermediate FDA-predicate failure, is appended under `verifier/runs/`.

## Deployment boundary

The code change affects newly generated or refreshed reports. Existing `research_report` rows do not gain fields retroactively. After an authorized merge/deploy, use the existing `research-refresh` path for a bounded subject first, inspect the resulting record, then decide whether a wider refresh is justified. No production refresh or deployment is performed by this branch.
