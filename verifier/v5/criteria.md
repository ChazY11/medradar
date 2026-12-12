# Daily mobile reading acceptance criteria v5

Created: 2026-12-12. Scope: mobile-first daily reading and compact global navigation, stacked after research experience.

1. Use the actual production daily HTML and the changed shared CSS for verification; do not replace the daily content with a fixture.
2. At 390×844, the first real daily item starts no lower than 760px and its category, headline and Chinese summary are visibly readable. The measured baseline was 1147px with no visible item.
3. No editorial judgement, safety warning, evidence or list item is deleted. Normalized `main.textContent` must equal the production HTML's main text exactly. Only duplicated recommendation titles and empty presentational separators may change visual display.
4. All daily filter controls remain functional and expose their pressed/result states. The mobile menu opens, shows all nine secondary links, and never causes page-level horizontal overflow.
5. Desktop layout is unchanged by the mobile rules. Console errors, HTTP errors and failed resources are release blockers.
6. Existing navigation and homepage tests remain green. The shared stylesheet and dependent modules compile. No daily data logic, generation, semantics or route changes are introduced.
7. Delivery is a Draft PR stacked on #801, with no main push, merge or deployment. Every verifier run is timestamped under `verifier/runs/`.

Verification command: `python3 verifier/v5/verify.py`; browser evidence is recorded by `verifier/v5/browser.py` (see its module docstring for the command).
