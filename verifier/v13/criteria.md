# TOTAL ASSET INTEGRATION-001 — v13

Created: 2026-12-15. Branch: `integration/document-evidence-001`, stacked on #1095 / v12.

## Slice under test

Use archived `fda_document_section` rows as readable evidence in research records. Preserve the document URL/id, canonical and actual section headings, character offsets and review snippet; prefer a small fixed set of engineering-relevant sections. Do not read or duplicate the full `body` column.

## Acceptance

1. A subject with archived sections keeps its aggregate row count and gains bounded work-level evidence entries with section, snippet, document id and character offsets.
2. `device_description`, `principles_of_operation`, `technological_characteristics`, `performance_testing` and `indications_for_use` precede other sections; ties follow the original character order. At most three excerpts are added.
3. A safe FDA document URL is clickable. Non-FDA or unsafe URLs never become links. Empty snippets remain explicit evidence records rather than fabricated quotes.
4. Existing v12 evidence links, research loop, source safety and v11 reader tests pass; standard selftest and licence gate pass with `--full`.
5. Every invocation appends timestamp, command, exit code and result summaries to `verifier/runs/total-asset-integration-v13.log`.
6. Existing production reports need the existing bounded refresh path after deployment. No production refresh or deployment is claimed.

## Difference from v12

v12 preserves source links for FDA checks, papers and events. v13 exposes the already-archived FDA section text and location, rather than only counting sections. It does not replace either earlier gate.
