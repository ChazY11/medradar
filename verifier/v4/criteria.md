# Research directory acceptance criteria v4

Created: 2026-12-12. Scope: discovery slice added to the stacked research-reading PR.

1. The directory uses only the existing latest-per-subject `reports()` result and preserves its route, subject links and empty-store explanation.
2. A user can filter by subject, product or company text and switch among all records, records with evidence indexes and records with unresolved gaps. The counts and empty-result message update truthfully.
3. Full stored titles remain available; evidence indexes are not called verified evidence, and gap counts are not framed as a product-quality score.
4. Every visible control works without a backend change. The emitted module passes JavaScript syntax validation; browser tests exercise text search, both modes, clearing and no-result recovery.
5. Desktop and 390px mobile have no horizontal overflow. Loading is unnecessary because all rows already exist; without JavaScript the full directory remains visible.
6. Existing v2/v3 acceptance remains reproducible. The directory and page entry compile, and the standard selftest/licence gates are rerun after the final tree is tracked.
7. Delivery remains in the same stacked Draft PR #801, with no main push, merge or deployment.

Verification command: `python3 verifier/v4/verify.py`; timestamp every result under `verifier/runs/`.
