# Verifier v23 — Phase II Agent 02 / TriClip G4

Created 2026-12-23. v23 adds the fifth product and leaves v22 unchanged. It checks original IFU evidence, dimensions, regulatory follow-up and mixed-generation clinical attribution, not deployment or clinical superiority.

## Acceptance criteria

1. Base and package parse; 16 sources and 19 parameters; unique source IDs, claim IDs and boundaries.
2. Exact US delivery models and UDI-DI values remain TCDS0301-NT/NTW/XT/XTW and 05415067047700/47724/47731/47755; G5 remains separate.
3. T13 is the original 56-page P230007C IFU, EL2140056 dated 2024-03-28, and identifies the implant as a TDS component without inventing a separate UDI.
4. NT/NTW/XT/XTW dimensions retain distinct arm width, arm/coaptation length, 120-degree grasping width and 180-degree implant width definitions.
5. TDS 109.5 cm / 16 Fr and TSGC 80.0 cm / 25 Fr remain separate.
6. IFU-based gripper, contraindication, patient-selection and sterilization/accessory boundaries are present.
7. T14 approval-letter requirements include model-level annual distribution data and five-year follow-up; the requirements are not represented as published five-year results.
8. T16 MRI values remain identified as HAS reporting of CE labeling, not as the US FDA IFU original.
9. CMS evidence keeps the primary 350-device-arm legacy/G4 mix and the full randomized 572-patient cohort, including 84 legacy and 197 G4 among 281 detailed T-TEER cases. No G4-only trial is claimed.
10. Full-cohort results are not mixed with the primary analysis or NEJM values.
11. Queue and portfolio record 16 sources, 19 parameters and four direct publications.
12. All structured source references resolve and the existing product structural gate passes.
13. The upgrade script is idempotent.
14. The full 15-file flagship test group records 223 collected, 200 passed, 8 skipped and 15 failed, identical to the controlled baseline containing original TriClip files.
15. Every run appends timestamp, command, exit code and values to `verifier/runs/phase-ii-agent02-v23.log`.

Run:

```bash
python3 verifier/v23/verify.py
```

Non-claims: no merge, deployment, independent implant UDI resolution, SSED-versus-NEJM reconciliation, published five-year results, G4-only trial, or HAS-to-FDA source substitution.
