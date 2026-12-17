"""PMA / PMA-supplement identifier parsing, with no FastAPI import.

Kept separate from `pma_identity.py` for the same reason `endpoint_args.py` is separate: the offline CI suite
runs without fastapi, and the whole `medradar.radar` package imports it — so a parser that lives only there
cannot be tested in the suite that would catch a regression.

The bug this fixes (founder directive CONVERGENCE-001 §五.B, measured 2026-12-14):

    /device?q=P230035S008   →  没有找到
    pma_approval            →  (P230035, S008, Boston Scientific, 2026-11-14)

The record was there. `PMA_QUERY` required `:` or `/` between base and supplement, so the FDA's own
concatenated form was treated as a plain string — a precise regulatory identifier answered "not found".
"""
from __future__ import annotations

import re

#: Accepted shapes — `P230035`, `P230035S008` (the FDA registry spelling), `P230035:S008`, `P230035/S008`,
#: `P230035:008`. Case-insensitive. K numbers (`K160176`) are a different namespace and must not match.
PMA_QUERY = re.compile(r"^([NP]\d{5,6})(?:(?::|/)(S?\d{1,4})|(S\d{1,4}))?$", re.IGNORECASE)


def pma_parts(value: str) -> tuple[str, str | None] | None:
    """`P230035S008` → ("P230035", "S008"); `P230035` → ("P230035", None); not a PMA → None."""
    match = PMA_QUERY.fullmatch(str(value or "").strip())
    if match is None:
        return None
    base = match.group(1).upper()
    supplement = match.group(2) or match.group(3)
    if supplement is None:
        return base, None
    supplement = supplement.upper()
    return base, supplement if supplement.startswith("S") else "S" + supplement


def pma_identifier(base: str, supplement: str | None = None) -> str:
    """The FDA concatenated PMA identifier (P230035S008), not the colon display form."""
    suffix = str(supplement or "").strip().upper()
    if suffix and not suffix.startswith("S"):
        suffix = "S" + suffix
    return str(base or "").strip().upper() + suffix


def pma_record_url(base: str, supplement: str | None = None) -> str:
    """FDA PMA detail URL, including the supplement suffix when present (#572)."""
    return ("https://www.accessdata.fda.gov/scripts/cdrh/cfdocs/cfPMA/pma.cfm?id="
            + pma_identifier(base, supplement))
