# Verifier v24 — Phase II Agent 02 / GE HealthCare B125M

Created 2026-12-23. v24 adds the first new dossier after the five-product upgrade batch. It checks identity/version separation, exact-model bench evidence, physical specifications and postmarket boundaries, not deployment or clinical efficacy.

## Acceptance criteria

1. Base, package and media index parse; eight sources and 15 parameters; unique source IDs, claim IDs and boundaries.
2. Current U.S. identity remains VSP4 ATO, catalog 6160000-104, UDI-DI 00195278490247 and K242562; MRI remains MR Unsafe.
3. K213490 and K242562 are original FDA records; their platform and modification evidence is not used to explain the VSP 3.0 paper.
4. Paper configuration is EK-Pro v14 / VSP 3.0, with explicit not-available/not-cleared U.S. boundary.
5. Bench results remain 56/57 VT, approximately 98.2%, 20 high-priority false alarms at 0.10/patient-hour, with settings, alarm types, playback design, GE funding and non-VSP4 limits.
6. Physical, power, module and environmental specifications retain vendor grades and the UDI-versus-brochure conflict.
7. Recall Z-0455-2026 preserves quantity, battery mechanism and component-change-control cause without assigning it to the paper device.
8. MAUDE total=1 remains a report snapshot, not an incidence estimate or proof of absence.
9. All structured source references resolve and the product structural gate passes.
10. Queue and portfolio record the new dossier and do not claim production deployment.
11. The build script is idempotent.
12. The full 15-file flagship group records 223 tests, 205 passed, 8 skipped and 18 failed. Only three new failure nodes are allowed: `test_product_audit_covers_ten_products`, `test_audit_includes_portfolio_and_image_registry`, and `test_products_index_is_frontend_ready`. The other 15 failure nodes remain the controlled baseline.
13. Every run appends timestamp, command, exit code and values to `verifier/runs/phase-ii-agent02-v24.log`.

Run:

```bash
python3 verifier/v24/verify.py
```

Non-claims: no production deployment, VSP 3.0 U.S. clearance, VSP4 clinical performance established by the paper, recall coverage of the paper device, or closure of all research gaps.
