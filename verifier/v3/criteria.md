# Research reading experience acceptance criteria v3

Created: 2026-12-12. Scope: second, stacked slice of FRONTEND EXPERIENCE EVOLUTION-001.

1. The new reader consumes `research_pages.report()` and does not modify research generation, product facts, matching logic or evidence semantics.
2. A research record exposes identity, generated time, measured coverage, chapter navigation and a direct route back to device research before the long body.
3. Each chapter presents its status before facts. Gaps and unknowns remain visible and are never converted into reassuring absence claims.
4. Original URLs, quotations, document/section/page metadata and extracted values have dedicated progressive-disclosure presentation. Internal table names and keys remain available but are explicitly labelled as internal traceability, not original evidence.
5. Existing legacy records with only facts/table references work. New evidence dictionaries work. Empty sections, duplicate chapter ids, unknown fields, long URLs, unsafe protocols and missing subjects degrade honestly.
6. No external assets or JavaScript dependency is introduced. Desktop and mobile have no full-page horizontal overflow; keyboard-accessible native disclosures retain focus visibility and reduced-motion behaviour.
7. The existing research-page tests and new reader tests pass; the modified route and renderer compile. The stage-1 verifier remains reproducible.
8. Browser verification uses actual production research text migrated read-only into the new renderer, plus synthetic fixtures only in tests. Synthetic evidence is never presented as a production research result.
9. Delivery is a separate Draft PR stacked on `feat/frontend-experience-evolution-001`; no merge, deployment, direct main push or overwrite of parallel agents.

Verification command: `python3 verifier/v3/verify.py`. Every run is timestamped under `verifier/runs/`.
