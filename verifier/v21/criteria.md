# Verifier v21 — Phase II Agent 02 / Masimo Root 9695

Created 2026-12-23. v21 adds the third product and leaves v20 unchanged. It checks configuration identity, module provenance and evidence boundaries, not deployment or clinical efficacy.

## Acceptance criteria

1. Base and package parse; 10 sources and 19 parameters; unique source IDs, claim IDs and boundaries.
2. Target is Root 9695 with UDI 00843997011907/00843997013666, integrated NIBP/temperature, and explicitly external SpO2/gas/EEG sources.
3. Regulatory chain is K140188 → K142394 (Radius-7) → K151644 (internal temperature/NIBP). K142394 and K151644 use original FDA sources R10/R05.
4. K151644 module provenance includes Welch Allyn K101680 for temperature and Zoll R Series K090989 for NIBP; C016 uses R05, not R10.
5. ISA CO2 module road-ambulance use is separated from Root+ISA system exclusion.
6. Sketch 9899, Trace 9853 and Trace Renewal 4330 retain the activation/one-year-license and current-compatibility caveats.
7. C015 uses current FDA physical page 7 rather than creating a `#page=47` link; C019 uses physical page 4. C016 does not invent a physical-page link.
8. No direct Root platform clinical validation is claimed; MAUDE/recall/PubMed boundaries remain explicit.
9. Queue and portfolio record 10 sources/19 parameters and the Root 9695 target title.
10. Existing targeted flagship regressions remain 82 passed, 8 skipped and 6 failed after the Root change.
11. Every run appends timestamp, command, exit code and values to `verifier/runs/phase-ii-agent02-v21.log`.

Run:

```bash
python3 verifier/v21/verify.py
```

Non-claims: no merge, deployment, direct Root clinical validation, latest module-compatibility certification, current-order confirmation or patent coverage.
