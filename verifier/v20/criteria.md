# Verifier v20 — Phase II Agent 02 / Evita V800 evidence upgrade

Created 2026-12-23. v20 adds the second product without changing v19's MX850/fleet criteria. It measures research evidence only and does not claim deployment or clinical validation.

## Acceptance criteria

1. Evita base and research package parse; 14 sources and 26 key parameters; source IDs, claim IDs and boundaries are unique.
2. V13 and V14 are the original FDA K253647/K222024 PDF URLs. No key parameter still uses the V12 mirror as primary source.
3. K222024 records Infinity K093633, PC-based Cockpit → Embedded Control Display and optional GS500/PS500.
4. K253647 records decelerating flow as a setting rather than a new mode, SmartCare Java → MATLAB/Simulink with unchanged algorithm behavior, alarm-source/Autoset/decision-support changes, NTP/server updates and PS500 replacement interval 4 → 6 years.
5. Battery replacement interval is not conflated with 120/240-minute PS500 or 30/15-minute internal-battery runtime.
6. Flow evidence distinguishes p2 settings, p5 maximum performance 180 L/min BTPS, p5 waveform −180 to 180 L/min and p3 O2-therapy ranges. The package must not say the 180 performance value is merely a waveform misreading.
7. FDA non-clinical testing and no-required-clinical-data statements do not become clinical-superiority claims; direct model studies remain empty.
8. Source references resolve, the existing structural gate reports no FAIL for the Evita base, and public prose contains the same flow and migration boundaries.
9. The research queue records Evita as a verified research increment and the portfolio audit carries 14 sources/26 parameters.
10. Existing targeted flagship regressions remain at 82 passed, 8 skipped and 6 failed, identical to the controlled baseline.
11. Every run appends timestamp, command, exit code and measured values to `verifier/runs/phase-ii-agent02-v20.log`.

Run:

```bash
python3 verifier/v20/verify.py
```

Non-claims: no merge, deployment, production refresh, direct Evita clinical validation, independent SmartCare equivalence study, official-host IFU acquisition or patent coverage.
