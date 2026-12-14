# TOTAL ASSET INTEGRATION-001 — v11

Created: 2026-12-15. Branch: `integration/total-asset-001`.

## Slice under test

Reintegrate the useful product behavior from stacked PRs #798, #801, #806 and #809 onto the current `main`, without reverting later homepage, research, evidence-safety, pagination or localization fixes.

## Acceptance

1. The historical front-door lead, research reader/directory, mobile daily reading and device reading-order tests pass on the integrated tree.
2. Current server-rendered homepage fallbacks and current research list filtering, counts, pagination, regulatory-source wording, device links, specification details and table glosses still pass.
3. Every changed Python file compiles and no Git conflict marker remains in the changed source.
4. `python3 -m medradar selftest` and `python3 tools/governance/check_licence.py --summary` pass in the full gate.
5. Every invocation appends command, UTC timestamp, exit code and measured output to `verifier/runs/total-asset-integration-v11.log`.
6. A green local result means integration readiness only. It is not a production deployment or independent Dot acceptance claim.

## Difference from v10

v10 checks exact device/product identity. v11 checks cross-PR asset integration and preservation of later behavior; it does not replace any identity, lineage, company-routing or production verifier.
