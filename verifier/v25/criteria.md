# Verifier v25 — Phase II Agent 02 / Philips IntelliVue MX430

Created 2026-12-23. v25 adds the second new dossier. It checks exact identity, software-version separation, arrhythmia/NIBP bench evidence, recall and MAUDE boundaries, not deployment or clinical efficacy.

## Acceptance criteria

1. Base, package and media index parse; eight sources and 16 parameters; unique source IDs, claim IDs and boundaries.
2. Exact identity remains 866061 / UDI-DI 00884838057562 / MWI. K090785 is not used as MX430-specific clearance evidence.
3. K161531 Rev.M.0 Alarm Advisor retains the no-automatic-recommendation/change boundary; K182979 X3 remains separate from M.04.00-149 and MX850.
4. Paper configuration remains M.04.00-149 with QRS 0.15 mV, ASY maximum 4 s, VT rate 100 bpm and six PVCs.
5. VT result remains 43/57 = 75.4%, with 304 false alarms over 205 patient-hours = 1.48/h, complete alarm types, synchronized playback, GE funding and non-MX850 limits.
6. NIBP determination time remains 48.88±3.03 s and median 50.56 s, with one failure at 30 mmHg and one at 240 bpm. Accuracy is not claimed; one device per model and simulation limits remain explicit.
7. Third-party physical specifications remain D-grade candidates, not Philips-original IFU.
8. Recall Z-3249-2024 preserves quantity, post-2024-04-26 scope, ground-bolt mechanism and nonconforming-material cause without generalizing to all M.04 devices.
9. MAUDE total=23 and the speaker-assembly case are not represented as failure rates; no patient adverse event is distinguished from device malfunction.
10. All structured source references resolve and the existing product structural gate passes.
11. Queue and portfolio record the new dossier and do not claim production deployment.
12. The build script is idempotent.
13. The full 15-file flagship group records 223 tests, 205 passed, 8 skipped and 18 failed, with no new failure nodes compared to the controlled baseline excluding MX430.
14. Every run appends timestamp, command, exit code and values to `verifier/runs/phase-ii-agent02-v25.log`.

Run:

```bash
python3 verifier/v25/verify.py
```

Non-claims: no production deployment, M.04.00-149 original IFU retrieval, clinical performance established by simulations, recall coverage of all M.04 devices, or closure of all research gaps.
