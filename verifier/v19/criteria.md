# Verifier v19 — Phase II Agent 02 / dual-directory portfolio + MX850

Created 2026-12-23 after the controlled regression exposed `docs/data/flagship-fleet/`. It preserves every v18 MX850 check and adds the real 200-record fleet. v18 remains the reproducible first-iteration criterion; v19 replaces its incomplete ten-product-only portfolio interpretation.

## Additional acceptance criteria

1. `INDEX.json` declares and contains 200 rows; 200 product dossiers and 200 research packages parse.
2. The audit reports 199 `verified`/`draft_passed`, one `draft_partial`, and 200 `unreviewed_draft`; deep-research completion remains zero under the stated rule.
3. Coverage is exactly: 165 with parameters, 11 with UDI, 76 with publication candidates, 49 with trial candidates, 3 with patent candidates, 127 fully OCR-extracted.
4. Totals reconcile to 1,000 source rows, 754 parameters and 2,353 verified claims. All source rows remain grade C.
5. All 200 have recorded source-PDF presence and text extraction; all 200 have generated PDF candidates. The fleet directory itself contains zero source PDFs, so cache existence is not misrepresented.
6. Product IDs, slugs, K numbers and non-empty UDI values have no programmatic duplicates. Semantic identity errors remain a manual-review limitation.
7. Priority-manufacturer matching yields 17 records. The earlier 18 count included a false-positive substring `BD` in `abdominal`; the bounded `\bBD\b` rule removes it.
8. Rule-based scope assignment yields 44 Agent 02 candidates, 34 Agent 01 candidates and 122 requiring review. These are queueing hints, not final clinical taxonomy.
9. The corrected portfolio audit links the fleet audit and explicitly distinguishes ten showcase dossiers from 200 fleet dossiers.
10. The final current and original-MX850 controlled-baseline regression logs both contain 82 passed, 8 skipped and 6 failed. No new failure is introduced by this research increment.
11. Every v19 run appends timestamp, command, exit code and values to `verifier/runs/phase-ii-agent02-v19.log`.

Run from repository root:

```bash
python3 verifier/v19/verify.py
```

Non-claims are unchanged: no merge, deployment, production refresh, independent review, direct MX850 algorithm validation or R.00.03 fix verification.
