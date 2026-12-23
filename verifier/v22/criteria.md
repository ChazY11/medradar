# Verifier v22 — Phase II Agent 02 / Micra AV2

Created 2026-12-23. v22 adds the fourth product and leaves v21 unchanged. It checks regulatory, labeling, algorithm and legacy-evidence boundaries, not clinical efficacy or deployment.

## Acceptance criteria

1. Base and package parse; 21 sources and 18 parameters; unique source IDs, claim IDs and boundaries.
2. Exact identity remains MC2AVR1 / UDI-DI 00763000078645 / P150033/S161.
3. M18 is the original FDA PMA web record with receipt/decision dates and supplement metadata. It is not represented as the S161 approval letter or SSED.
4. M19 supplies the full official labeling webpage: VDD, rest AV synchrony, high-activity VVIR, right-ventricle-only use and contraindications. The 23 Fr introducer condition is not confused with the 20.1 Fr device body.
5. M20 records Auto+ A3, 40–70 bpm mode-switch lower rate, Auto PVAB/135 bpm and automatic atrial-sensing setup as separate engineering changes.
6. Vendor-unpublished algorithm/longevity claims and the review's lack of new clinical data remain explicit; no AV2 clinical superiority is claimed.
7. M21 is MC1AVR1-only expert consensus and explicitly was not an AV2 panel recommendation.
8. Six exact-model publications remain classified as review/modeling/case reports; no completed large randomized or long-term comparative outcome study is established.
9. Updated Chinese documents and the structured package remove the stale claim that there are no AV2-specific publications and retain the clinical-outcome limitation.
10. Queue and portfolio record 21 sources, 18 parameters and six exact-model publications.
11. All structured source references resolve and the existing product structural gate passes.
12. The upgrade script is idempotent.
13. The full 15-file flagship test group has 223 collected tests: current and original-Micra controlled baseline both record 200 passed, 8 skipped and 15 failed, with identical failure nodes. This is kept separate from the earlier 96-test trajectory.
14. Every run appends timestamp, command, exit code and values to `verifier/runs/phase-ii-agent02-v22.log`.

Run:

```bash
python3 verifier/v22/verify.py
```

Non-claims: no merge, deployment, S161 letter/SSED retrieval, full IFU/MRI-manual retrieval, independent validation of vendor-unpublished claims, or AV2 clinical superiority.
