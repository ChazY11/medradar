# SHOWCASE-001 Research Center — v15

Created: 2026-12-19. Branch: `showcase/research-center`, base `main@67a9039c`.

## Slice under test

Research Center index and report reading experience only. The 36 published reports and all source HTML/PDF/image assets are frozen inputs. Global navigation, `theme.py`, primary routes, report conclusions, evidence status, PDFs and production data are outside this branch's write scope.

## Acceptance

1. The source library remains byte-identical: 178 files, tree SHA-256 `498ad54b456ee4bd37d874060ccd35da0b51907a1087c36adb5a85319fe848b7`; the manifest contains exactly 36 published reports (A=6, B=10, D=10, E=10).
2. Every manifest report has a readable HTML body and corresponding PDF; all TOC targets and local image assets resolve. Missing source metadata remains visible rather than being repaired by the UI.
3. The default index contains a flagship editorial feature, recent releases, track/company discovery, server-side keyword and facet filters, reading time, evidence cutoff and direct PDF actions. All 36 reports remain reachable in a compact grouped directory rather than one undifferentiated list.
4. Report pages expose the unmodified title, summary, real `provenance.contributors`, publication/revision/evidence dates, reading time, quality flags, companies/products/technologies, body, sources, limitations and related reports. No peer-review or independent-verification claim is inferred from layout.
5. Reading aids include desktop and compact mobile TOCs, reading progress/current-section state, anchor sharing, copy link, back to top, image enlargement and source-return behavior. Core navigation, content, tables, images, PDFs and filters remain usable with JavaScript disabled.
6. CSS and JavaScript are locally namespaced under `mr-library`; no external font/script dependency is introduced. Keyboard focus, reduced motion, semantic headings, table scroll regions and mobile safe-area behavior are covered.
7. Browser verification covers 375, 390, 430, 768 and 1440 px: no document-level horizontal overflow, summary appears early on mobile, mobile TOC starts collapsed, controls work, console/page errors and local 404s are zero. Screenshots are generated under `docs/showcase-001/screenshots/`.
8. All 36 PDFs are audited for parse/page/text/blank-page/header/footer/page-number/title correspondence and representative first pages are visually inspected. Original PDFs are not overwritten. Content/source issues are separated from presentation defects.
9. Focused regression tests and this verifier pass. Every verifier invocation appends timestamp, command, exit code and measured values to `verifier/runs/research-center-v15.log`.
10. Delivery includes `docs/showcase-001/RESEARCH-UX.md`, runnable preview instructions, integration notes, PDF findings and known limitations. A PR is opened but not self-merged or deployed.

## Difference from v14

v14 verifies optional PDF text extraction. v15 is a separate publication-experience gate: it freezes the compiled research corpus and measures editorial discovery, long-form reading, mobile behavior and PDF correspondence without changing research content.
