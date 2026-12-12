# Frontend Experience Evolution acceptance criteria v2

Created: 2026-12-12. Scope: FRONTEND EXPERIENCE EVOLUTION-001, first vertical slice.

1. The production information architecture is audited in a real browser before implementation. The audit covers home, daily brief, intelligence reports, device search/detail, research index/detail, company, lineage, paper, map, areas, live events, sources, trials and comparison; desktop and mobile results are retained outside the source deliverable.
2. The home page leads with current intelligence and useful research paths, not corpus size. Product and company changes remain visible when the same window contains a larger number of patents or safety notices. This is a presentation rule over existing event types, not a new factual judgement.
3. Every event distinguishes the source/event date from MedRadar's first-detection time. Empty, partial, failed and old-record states never imply that nothing happened in the world.
4. Existing search, evidence, identity and navigation routes remain available. No external script, paid service, fabricated summary, generated alert or mock research result is introduced.
5. The inline browser module executes under Node with a fake DOM. A product launch must outrank a longer patent backlog for the lead position; a known malformed patent identity URL must not be emitted when the event's own correct URL is available; unsafe URLs stay blocked.
6. Both data lanes fail independently and clear their loading state. The server-rendered shell retains meaningful headings, search, daily-brief and research links without JavaScript.
7. The shared visual layer preserves existing class contracts, keyboard focus, reduced motion and content-addressed CSS. Text contrast meets WCAG AA for primary and secondary body text; interactive states remain visible.
8. Targeted legacy tests and the new frontend regression tests pass. `python -m compileall -q medradar/radar/front.py medradar/radar/theme.py` passes. Every verifier invocation appends its command, exit code and measurements under `verifier/runs/`.
9. Before handoff, the changed home page is rendered from the real application or a faithful local route in Chromium at 1440px and 390px. Console errors, failed local resources, horizontal overflow and the first-screen content position are measured. Screenshots are inspected, not merely produced.
10. Delivery stays on `feat/frontend-experience-evolution-001`; no direct main push, merge, deployment or overwrite of parallel research work. The PR records actual verification and any unrun production gate honestly.

Verification command: `python3 verifier/v2/verify.py`.
