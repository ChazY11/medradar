# PDFIUM FALLBACK-001

Date: 2026-12-15. Branch: `integration/pdfium-fallback-001`. Stacked on PR #1096.

## Decision

Use pypdfium2/PDFium as an optional fallback after the standard-library extractor fails. Do not add PyMuPDF and do not add a core dependency.

The existing path remains first. PDFium is loaded lazily only after a failure, and `MEDRADAR_PDFIUM_FALLBACK=0` disables it. Native failure preserves the original reason. Accepted text must pass the existing minimum-length and readable-letter thresholds. `PdfText.summary()` identifies the actual extractor.

## Source and licence verification

- Upstream: `pypdfium2-team/pypdfium2`, inspected at commit `131befeb2768dae459dfc900ceace5f14dd92a86` (2026-12-12).
- Source inspected: `_helpers/page.py` rendering and `_helpers/textpage.py` text extraction. Text extraction calls PDFium's bounded-text API and decodes UTF-16LE; it is not a regular-expression PDF parser.
- pypdfium2 declares `Apache-2.0 OR BSD-3-Clause`; `LICENSES/` and `REUSE.toml` were inspected. PDFium and bundled third-party notices still have to ship with binary redistribution. This is not a legal opinion.
- PyMuPDF's current `COPYING` is GNU AGPL v3. The existing `tools/ocr_scan.py` decision to avoid pulling that dependency into an MIT project remains intact.

## Real sample evidence, with limits

FDA PDF downloads from this environment returned the official abuse-detection page rather than PDF bytes. No WAF bypass was attempted and no FDA-corpus accuracy claim is made.

For a real native-parser check, the licensed upstream sample `tests/resources/text.pdf` was obtained from the source archive at the commit above. Its SHA-256 is `6d2bef6d7b518c92af38bf134167a877884ea8c3c1f0a72b28327736402d2751`.

Before integration, the stdlib extractor returned `no_readable_text` for this sample. PDFium returned the readable text layer. After integration, the same file succeeds through the fallback, reports 530 normalized characters and identifies `pypdfium2/PDFium`. This is one upstream sample, not a MedRadar FDA accuracy benchmark.

The broader 14-file upstream fixture sweep included encrypted, empty, short and malformed controls. The existing gates still reject short or unreadable output; no claim that every fixture should be accepted is made.

## Verification

v14: 727 tests passed, including the real sample when explicitly supplied through `MEDRADAR_PDFIUM_SAMPLE`. Standard selftest: 1,295 tests, OK, 3 skipped. Licence: PASS, 13 checks. The baseline and pre-implementation failures are preserved in `verifier/runs/total-asset-integration-v14.log`.

## Rollout and rollback

No pyproject dependency is added. On a host with pypdfium2 already installed, the fallback is available automatically; on other hosts behavior is unchanged. Disable it with `MEDRADAR_PDFIUM_FALLBACK=0`. A production corpus rollout still needs a bounded sample comparison against actual archived FDA files on the authorized host before making any accuracy or coverage claim.
