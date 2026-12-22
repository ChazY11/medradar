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

import html
import re

#: The C1 range, which is where CP1252 bytes land when they are decoded as UTF-8.
C1_FLOOR = "\x80"
C1_CEILING = "\x9f"

#: Inline markup that sits *inside* a word on these feeds - ``2<sup>nd</sup>-line``,
#: ``<i>Escherichia coli</i>``. Collapsed to nothing so the word survives whole; any other tag
#: is a block boundary and becomes a space so two words on either side cannot be joined.
_INLINE_TAG = re.compile(
    r"</?(?:i|b|u|em|strong|sup|sub|scp|sc|tt|var|code)(?:\s[^>]*)?>",
    re.IGNORECASE,
)
#: Any remaining tag that starts with a letter. ``<=0.5`` and ``>=32`` start with ``<`` then a
#: non-letter, so they are left intact.
_TAG = re.compile(r"</?[A-Za-z][^>]*>")
_ZERO_WIDTH = re.compile(r"[\u200b\u200c\u200d\ufeff]")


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


def plain_text(value: object) -> str:
    """Reader-facing text: decode entities, strip HTML, drop zero-width, collapse spaces.

    A naive ``re.sub("<[^>]+>", " ")`` turns ``2<sup>nd</sup>-line`` into ``2 nd -line`` - the
    tag is gone but so is the word, and a search for ``2nd-line`` still misses the record.
    Inline tags collapse to nothing so a word split by markup stays whole; every other tag -
    including ``<span>`` and ``<small>``, which web pages use as layout wrappers and sometimes
    to hold a bare separator space - becomes a space, so two words cannot be glued together.
    Only tags that start with a letter are stripped, so ``P<0.05``, ``<=0.5`` and ``>=32``
    survive.
    """
    text = html.unescape(str(value or ""))
    text = _INLINE_TAG.sub("", text)
    text = _TAG.sub(" ", text)
    text = _ZERO_WIDTH.sub("", text)
    return " ".join(text.split())


__all__ = ["C1_CEILING", "C1_FLOOR", "clean_text", "plain_text"]
