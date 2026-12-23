# Verifier v26 — Phase II Agent 02 / Mindray ePM10

Created 2026-12-23. v26 adds the third new dossier. It checks exact UDI/V2 identity, paper results, current-family separation and MAUDE-negative boundaries, not deployment or clinical efficacy.

## Acceptance criteria

1. Base, package and media index parse; seven sources and 12 parameters; unique source IDs, claim IDs and boundaries.
2. Exact identity remains ePM 10 / UDI-DI 06936415927196 / MHX / MR Unsafe.
3. K191769 and K200015 remain original FDA records; V2 matches the paper. K260098 and the current ePM 10M/12M/15M family are not used to explain V2 results.
4. Paper settings remain QRS 0.15 mV, ASY 5 s, VT rate 100 bpm and six PVCs.
5. VT result remains 44/57 = 77.2%, with 324 false alarms over 205 patient-hours = 1.58/h, complete alarm types, synchronized playback, GE funding and non-iPM12 limits.
6. Current-family specifications remain C-grade family evidence, not V2 proof.
7. Exact-brand MAUDE negative query remains a query result, not proof of absence or safety.
8. All structured source references resolve and the existing product structural gate passes.
9. Queue and portfolio record the new dossier and do not claim production deployment.
10. The build script is idempotent.
11. The full 15-file flagship group records 223 tests, 205 passed, 8 skipped and 18 failed, with no new failure nodes compared to the controlled baseline excluding ePM10.
12. Every run appends timestamp, command, exit code and values to `verifier/runs/phase-ii-agent02-v26.log`.

Run:

```bash
python3 verifier/v26/verify.py
```

Non-claims: no production deployment, V2 original IFU retrieval, clinical performance established by simulations, MAUDE-negative proof of no events, or closure of all research gaps.
