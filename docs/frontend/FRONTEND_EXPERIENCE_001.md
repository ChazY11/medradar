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
