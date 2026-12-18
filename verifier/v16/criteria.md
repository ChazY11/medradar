# SHOWCASE-001 Research Center — v16

Created: 2026-12-19. Branch: `showcase/research-center`, base `main@67a9039c`.

v16 keeps every v15 acceptance criterion and corrects the verifier's title comparison to unescape rendered HTML before comparing it with manifest text. B03's `Johnson & Johnson` is escaped as `&amp;` in valid HTML; v15 incorrectly counted that as a render failure.

Run `python3 verifier/v16/verify.py`. Every invocation appends timestamp, command, exit code and measured values to `verifier/runs/research-center-v15.log` so the v15 baseline and v16 implementation trajectory remain contiguous and reproducible.

Acceptance remains: frozen 178-file/36-report corpus; complete editorial index; all report HTML/PDF/assets/anchors readable; truthful contributor and QC metadata; functional desktop/mobile/no-JavaScript reading aids; five browser widths with generated screenshots; all-PDF audit; focused regressions; documentation, PR and no deployment or self-merge.
