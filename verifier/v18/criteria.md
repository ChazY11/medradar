# Verifier v18 — Phase II Agent 02 / MX850 evidence upgrade

Created 2026-12-23. This version measures a research dossier, not forecasting, production deployment or frontend behavior. Earlier verifier versions remain unchanged.

## Acceptance criteria

1. The MX850 base dossier and research package parse as JSON; source IDs and claim IDs are unique.
2. The upgrade has exactly 16 base sources and 20 key parameters; X10–X16 exist with real public URLs.
3. Every `source_ids` and `primary_source_id` reference in the research package resolves to the base source table.
4. The existing repository structural checker reports no FAIL for the MX850 base file. Warnings about incomplete legacy schema coverage are reported, not hidden.
5. C004 dimensions/weight are `verified`, cite official IFU X13 physical page 508 and TDS X14 page 11, and contain 11 kg and 544×388×217 mm.
6. K221348, K231671 and K251702 changes are explicit. K251702 includes R.00.01, FloTrac 867409, alarm changes and removal of M1019A/M1013A/M1014A.
7. The opposite K251702 transport statements are preserved as a conflict; no unconditional transport claim is allowed.
8. PMC11096657 data contain six exact studied models/software versions. Each device has 57 VT opportunities; Table 3 detected totals 282 and not-detected totals 60; false alarms total 1,717 over 205 patient-hours; per-device alarm-type counts reconcile.
9. The paper's narrative count 338 is retained as an internal discrepancy, not substituted for the Table 3 sum 282.
10. MX430 M.04.00-149 is explicitly separated from MX850. MX850 direct model studies remain empty.
11. The live probe shows ten current flagship routes at HTTP 200; the portfolio audit counts ten dossiers, eight in Agent 02 scope and two assigned to Agent 01.
12. Updated public prose no longer claims that the full IFU or subsequent 510(k) originals are still missing, and contains no GE/Philips manufacturer typo.
13. If the local research cache is present, the IFU and TDS PDF hashes, page counts and key physical-page text are checked against `source-document-manifest-v1.json`. If absent, the run fails with an acquisition instruction rather than claiming page-level verification.
14. Every run appends timestamp, command, exit code and measured values to `verifier/runs/phase-ii-agent02-v18.log`, including failed runs.

## Non-claims

No main merge, production deployment, production research refresh, PDF regeneration, independent audit, direct MX850 algorithm validation, product-level patent coverage, transport clearance or R.00.03 fix verification is claimed.

Run from repository root:

```bash
python3 verifier/v18/verify.py
```
