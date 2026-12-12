# Device reading-order acceptance criteria v6

Created: 2026-12-12. Scope: device-detail task order, stacked after daily mobile.

1. Use current production HTML for K213799 and K263007 plus the worktree shared CSS. Do not create a device-content fixture.
2. The 16-question research-coverage card is uniquely identified by its existing `#s1` link and moves after the main device work. It remains fully available as a review index.
3. The evidence timeline and `#s1` specifications precede the review card in visual coordinates. DOM order alone is not accepted as proof.
4. Main text is identical to the production document after browser parsing; all cards, gaps, evidence links and unknown states remain present.
5. Desktop and 390px mobile have zero page-level horizontal overflow and zero console/HTTP errors. The selector matches exactly one card on each sampled page.
6. Existing homepage, navigation and daily tests remain green. No device identity, search, lineage, evidence matching, data semantics or route logic changes.
7. Delivery is a Draft PR stacked on #806, with no main push, merge or deployment. Every verification run is timestamped under `verifier/runs/`.

Verification commands: `python3 verifier/v6/verify.py` and `MEDRADAR_AUDIT_DIR=/tmp/medradar-v6 python3 verifier/v6/browser.py`.
