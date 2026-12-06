"""Repair the CP1252 bytes that openFDA ships inside UTF-8 device text.

Why a module and not three copies
---------------------------------
openFDA's device records carry raw CP1252 bytes where the source text used typographic
characters. Sent as UTF-8 they land in the C1 control range: CP1252's 0x99 (``™``) arrives as
U+0099. Measured 2026-12-05 on the first 4,288 PMA rows: **1,566 trade names - 36.5% - carried
one**. It is not cosmetic - a search for ``AGENT`` does not match ``AGENT\\u0099``, and the
character renders as an invisible box wherever it appears.

The repair was first written inside ``tools/collect_pma.py``, which builds the JSONL. The adapter
that feeds the ledger did not have it, and neither did the projector that reads the ledger back
into `pma_approval` - so the projection reintroduced 123 dirty trade names into a table the JSONL
path had cleaned. Three copies is where a rule stops being a rule, hence this module: the collector
is a zero-dependency tool and keeps its own copy, but everything inside the package shares this one.
"""

from __future__ import annotations

#: The C1 range, which is where CP1252 bytes land when they are decoded as UTF-8.
C1_FLOOR = "\x80"
C1_CEILING = "\x9f"


def clean_text(value: object) -> str | None:
    """Return the text with CP1252 punctuation restored, or None for empty.

    Only strings that actually contain a C1 byte are re-encoded, so ordinary text - including CJK -
    passes through untouched. A missing value becomes None rather than '', because an empty string
    and an absent field should not look the same in a database.
    """
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    if not any(C1_FLOOR <= character <= C1_CEILING for character in text):
        return text
    try:
        return text.encode("latin-1", errors="ignore").decode("cp1252", errors="replace").strip() or None
    except (UnicodeError, LookupError):
        return text


__all__ = ["C1_CEILING", "C1_FLOOR", "clean_text"]
