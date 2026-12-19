# SHOWCASE-001 Research Center — v17 production integration

Created: 2026-12-19. Branch: `showcase/research-center`. Supersedes no prior gate; v16 standalone-renderer evidence remains valid.

## Additional acceptance

1. Serve the branch through real `pages_router(RadarService(empty_local_state))`, including production public shell and `/static/app.css`.
2. Index and D01 pass at 320, 375, 390, 430, 768 and 1440px without document-level horizontal overflow. Real global stylesheet loads and console/page/local-404 errors are zero.
3. Every one of 36 reports renders through production route at both 320 and 390px with correct identity, collapsed mobile TOC, PDF action and no document-level overflow.
4. Production GET filter and native no-JavaScript mobile TOC work. Existing v16 interactions and corpus integrity remain covered.
5. Integration screenshots are generated locally and ignored as data artefacts. Timestamped commands, exit codes and values append to `verifier/runs/research-center-v17.log`, including failures.
6. Defects caused by other scopes are reported separately; this gate does not patch public navigation or `theme.py`.
7. Focused tests and final PR CI pass. No deployment, merge or production database write.

## Difference from v16

v16 measures the real renderer in a minimal local document shell. v17 adds production router, public navigation and real global CSS, extends the floor to 320px and checks every report at two phone widths.
