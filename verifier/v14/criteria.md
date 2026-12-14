# TOTAL ASSET INTEGRATION-001 — v14

Created: 2026-12-15. Branch: `integration/pdfium-fallback-001`, stacked on #1096 / v13.

## Slice under test

Add an optional pypdfium2/PDFium fallback after the standard-library extractor fails. Preserve the zero-dependency core, original failure on fallback failure, the existing readability thresholds, and an environment kill switch. Record which extractor produced accepted text.

## Acceptance

1. Existing stdlib success never invokes the fallback.
2. A failed stdlib extraction can use PDFium when installed; accepted text meets the same minimum-length and readable-letter thresholds and reports `pypdfium2/PDFium` in `PdfText.summary()`.
3. Missing PDFium, a native-parser exception, short text and unreadable text preserve the original failure and never crash the caller.
4. `MEDRADAR_PDFIUM_FALLBACK=0` disables the fallback. Non-PDF and encrypted inputs never invoke it.
5. Existing PDF and research tests, v13/v12 evidence gates, standard selftest and licence gate pass.
6. Every invocation appends timestamp, command, exit code and summaries to `verifier/runs/total-asset-integration-v14.log`.
7. The licensed upstream sample comparison is recorded separately with sample source/version and limitations. It is not an FDA production-corpus accuracy claim.

## Difference from v13

v13 exposes archived FDA sections. v14 validates and integrates the external parser used to recover documents that the stdlib extractor cannot read; it does not replace earlier evidence or production gates.
