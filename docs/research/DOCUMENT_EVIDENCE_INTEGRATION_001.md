# DOCUMENT EVIDENCE INTEGRATION-001

Date: 2026-12-15. Branch: `integration/document-evidence-001`. Stacked on PR #1095.

## Asset finding

`fda_document_section` already stores `section_name`, actual `heading_text`, `char_start`, `char_end` and a bounded `snippet` for human review. Its parent `fda_document` stores the original URL and document identity. Research generation previously used only `COUNT(*)`; none of the readable evidence reached a research record.

The generator now adds at most three section excerpts after the aggregate count. A fixed order prefers device description, principles of operation, technological characteristics, performance testing and indications for use; ties retain original character order. This is a reading priority, not an inferred technical ranking.

## Safety and resource contract

- The query never selects `body`; review continues to use the bounded `snippet` field.
- Each entry retains document id, canonical/actual section labels, character offsets and original URL.
- `fda_document` and `fda_document_section` links use the FDA document-host predicate, as `pdf_link_check` does. Unsafe or non-FDA hosts never become links.
- Empty snippets stay empty; the reader does not invent a quotation.
- No schema, extraction, identity, collection or matching change and no external dependency.

## Verification

v13: 26 tests passed, including engineering order, location/link preservation, non-FDA rejection and empty-snippet controls. v12 compatibility: 24 passed. Research-wide selection: 131 tests and 15 subtests passed. Standard selftest: 1,295 tests, OK, 3 skipped. Licence: PASS, 13 checks. The v11 Chromium gate passed again with zero overflow, console errors and HTTP errors.

The run journal includes the initial missing-test baseline, the first fixture failure and all subsequent results under `verifier/runs/total-asset-integration-v13.log`.

## Deployment boundary

Existing stored reports do not change retroactively. After an authorized merge/deploy, refresh one representative subject with the existing `research-refresh` path and inspect its source links and excerpts before considering a broader refresh. No production deployment or refresh is performed by this branch.
