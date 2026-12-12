# FRONTEND EXPERIENCE EVOLUTION-001 — working record

Updated: 2026-12-12. Branch: `feat/frontend-experience-evolution-001`.

## Product decision

MedRadar's front page is a daily technical-intelligence desk, not an inventory dashboard. Product and company changes lead; safety, patents and literature remain visible in separate lanes. Research actions sit beside the lead story. Corpus counts move below the editorial content and retain a link to the coverage contract.

The visual system is an asymmetric editorial grid, forest/paper/sage colours, fine rules, compact metadata and explicit CJK fonts. No framework, web font, external script or new backend is introduced.

## Evidence before design

A real-browser production audit covered 21 page/viewport combinations: home, daily, intelligence, device, research index/detail, company, lineage, paper, map, areas, radar, sources, trials and comparison. All returned 200 in that audit; selected mobile pages had zero horizontal overflow.

Measured product problems:

- Arrival order allowed old Teleflex patents from 2021–2025 to fill the initial event lane while a current Stryker FDA-clearance report was outside the first response page.
- The previous `identity.url` for those patents contained a duplicated prefix (`USUS…`), while the event's own URL was correct.
- The research detail page exposed internal table names and row counts where a reader needed original evidence; this content is being changed by another agent and is not overwritten here.
- Existing navigation and daily research functions are useful but not connected to the front page's reading order.

## Stage 1 — implemented and verified

- Newspaper-style home with a real lead event, event-type summary, named event lanes and high-relevance literature.
- Product/company presentation priority uses existing event types. Existing importance breaks ties; specialist industry sources precede general press-release aggregators on a tie. This is disclosed as presentation order, not factual analysis.
- Both dates are labelled independently: source/event date and first detection.
- Device, research, comparison, map, daily and coverage links are available in the server shell.
- Literature topic links are presented as rule-based topic relations, never company-capability confirmation.
- A malformed patent identity URL is replaced only by the event's own correct URL when it contains the exact identifier; unsafe URLs remain blocked.
- Empty, loading and independently failing lanes remain explicit.
- Shared colours, type, content width and radius are modernised without changing existing component class names.

## Verification

`python3 verifier/v2/verify.py`: 45 targeted tests passed, compile check passed, light primary contrast 11.66, secondary 6.52, dark primary 13.41, no placeholder links.

`python3 -m medradar selftest`: 1,295 tests, OK, 3 skipped.

`python3 tools/governance/check_licence.py --summary`: PASS, 13 checks.

Chromium with the real generated route, shared CSS and read-only production API responses:

- desktop 1440px: no console errors, failed requests or HTTP errors; overflow 0; all loading states cleared;
- mobile 390px: the same; the more-navigation opens;
- search for K213799 reaches the real N Series Patient Monitors page;
- no-JavaScript page retains the heading, search, four research paths and daily links;
- the real lead was `Stryker wins FDA clearance for intravascular lithotripsy system` from `news_medtechdive`;
- no `USUS…` patent link remained.

Full `python3 -m pytest -q` was attempted twice and exceeded the 300-second tool budget at 5% progress; no full-pytest pass is claimed. The standard selftest and all targeted tests passed. CI must provide the remaining independent gate.

## Parallel-work boundary

This branch intentionally changes only `front.py`, `theme.py`, frontend tests, verifier v2 and this working record. It does not alter `research.py`, `research_pages.py`, `device_view.py`, lineage, company identity, evidence matching, data semantics, deployment or `main`.

## Next slices

1. Research reading: reusable summary → facts/specifications → evidence → unknowns presentation, coordinated around the active research-content work rather than overwriting it.
2. Daily brief: reduce operational prose before content while retaining source failures and coverage limitations.
3. Global navigation: expose research and device workflows by task, preserving all existing routes.
4. Long-text, empty-data and failed-source browser cases beyond the selected real examples.

## Stage 2 — research reading, implemented on a stacked branch

Branch: `feat/research-reading-experience-001`, based on stage 1. A separate presentation component, `research_experience.py`, reads the existing `research_pages.report()` payload. The existing `research_pages.detail_body()` remains the entry point and delegates only rendering; the route and missing-subject 404 are unchanged. `pages.py` is not modified.

The reader provides a product header, measured coverage line, chapter navigation, facts, explicit gaps, original evidence and a separate internal-trace disclosure. It supports legacy table/key records and newer `source_url` / `url`, quotation, document, section, page and parameter/value/unit fields. Unknown future fields stay visible as escaped text. Unsafe protocols never become links. Legacy Markdown emphasis is formatted after escaping.

Verification:

- v3: 13 tests passed, including the existing research-page suite, database-backed reading, the existing entry point, duplicate anchors, empty sections, unknown fields and unsafe URLs.
- v2 on the stacked tree: 45 tests passed.
- Standard selftest: 1,295 tests, OK, 3 skipped.
- Licence gate: PASS, 13 checks.
- Chromium used research text read from production HTML without inventing research content: P200029 desktop/mobile and K263007 desktop; all nine chapters and all existing gaps survived, with zero console errors, HTTP errors or page overflow.
- Current production records had no external source URL in the migrated HTML, so the browser evidence honestly reports zero external-source links. URL/quotation/specification rendering is covered by fixtures in unit tests, not claimed as a production evidence improvement.
- Screenshot review caught and fixed an inherited footer-style collision and literal Markdown emphasis before this record was written.

Next: daily-brief editorial compression and task-based global navigation. Research-content agents retain ownership of facts, evidence matching and record generation.

## Stage 3 — research discovery, added to the same stacked PR

The research directory now uses the existing latest-per-subject rows to offer text search and three explicit modes: all, has evidence indexes, and still has gaps. Full stored titles are retained. The copy states that an evidence index is not independent verification and that gaps are not a product-quality score.

Browser verification used all 50 rows read from the production research index. On desktop and 390px mobile: exact search for the first real subject returned one row, an impossible query returned zero with visible feedback, clearing restored all 50, and mode counts matched their row data. Without JavaScript all 50 remain visible. The first browser run caught `display:grid` defeating the native `hidden` state; an explicit hidden rule and a regression assertion were added before acceptance.

Final v4: 15 tests passed. Stacked v2/v3 remained green. Standard selftest: 1,295 tests, OK, 3 skipped. Licence: PASS, 13 checks.

Daily measurement was repeated with every disclosure initially closed. The first actual daily item starts at 917px on a 1000px desktop viewport but 1147px on an 844px phone viewport. This is the verified mobile-first-content issue for the next slice; it is not inferred from an artificially expanded audit page.

## Stage 4 — daily mobile reading

Branch: `feat/daily-mobile-reading-001`, stacked on research experience. Only mobile CSS changes were needed; daily generation and content logic were not touched. The shared mobile navigation removes the redundant brand subtitle, keeps all routes, and opens the secondary menu in a contained panel. The daily reading flow removes empty presentational separators and two duplicated recommendation titles only after checking that those titles remain in the actual daily list. Alerts, evidence and the complete list remain.

The reproducible browser gate (`verifier/v5/browser.py`) serves current production daily HTML with the worktree CSS. Final measurements at 390×844: first real item 713px (baseline 1147px), with its category, English headline and Chinese summary visible; all 41 list items remain; normalized main text exactly matches production; filter interaction works; all nine secondary navigation links open with zero page overflow. Desktop is unchanged. Console and HTTP errors are zero.

Final v5: 55 tests passed. Stacked v2 and v4 remained green. A local verification copy avoided shared-mount Git-index failures without changing source: standard selftest 1,295 tests, OK, 3 skipped; licence PASS, 13 checks. Every run is logged under `verifier/runs/`.

Next useful work: evaluate desktop navigation and device-detail task order against the same production-HTML method, rather than rewriting those pages by assumption.

## Stage 5 — device reading order

Branch: `feat/device-reading-order-001`, stacked on daily mobile. The device page's 16-question coverage card was measured at 1093px before the evidence timeline. It is now treated as a review index after the main work. The selector is the card's existing `#s1` link; no device markup, identity or matching logic changes.

`verifier/v6/browser.py` uses current production HTML for K213799 and K263007 with the worktree CSS. K213799 desktop: timeline 742px, specifications 1336px, review card 5914px. Mobile: timeline 989px, specifications 1734px, review card 7626px. K263007 desktop: timeline 889px, specifications 2201px, review card 7213px. In all three states the review card is visually after every other main child, exactly one card matches, normalized text equals the production document, and console/HTTP errors and horizontal overflow are zero.

v6: 55 tests passed. Stacked v2/v4 and the real daily v5 browser gate remained green. Standard selftest: 1,295 tests, OK, 3 skipped. Licence: PASS, 13 checks. Device business code is pinned by SHA-256 and unchanged.

This completes the planned front-door → daily → research discovery → research evidence → device-reading chain. All delivery remains in reviewable Draft PRs; production deployment is not claimed.

## Final integrated gate

The final stacked branch was additionally exercised in dark mode on home, daily, research detail and device detail. All four pages had measured 12.89:1 body contrast, zero horizontal overflow, zero console errors, zero HTTP errors and zero failed requests. The browser's pixel conversion was used for OKLCH colours after an initial measurement-script error; no visual defect was hidden.

GitHub check-runs were read from each actual head: #798, #801, #806 and #809 each have 15 completed checks, all successful. The earlier local full-pytest timeout is therefore not presented as a failure or as a local pass; the independent CI matrix is green.

Review order: #798 → #801 → #806 → #809. Production remains unchanged until an authorized merge/deploy.
