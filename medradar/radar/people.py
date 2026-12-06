"""Tell a person's name from an organisation's when the registrar put both in one column.

Why this exists
---------------
ClinicalTrials.gov's `overallOfficials` field is free text, and sponsors routinely fill the
*name* column with their own department: "Johnson & Johnson Pharmaceutical Research & Development,
L.L.C. Clinical Trial" is a row about a company, filed where a person's name belongs.

Measured 2026-12-05 on 3,205 sponsor-name pairs: **165 are organisations, 5.1% of pairs** - but the
error is not spread evenly. Of 681 sponsors, **661 have no organisation names at all**, while twenty
have almost nothing else:

    Johnson & Johnson Pharmaceutical Research &   76 names -> 74 organisations (97%)
    Janssen-Ortho Inc., Canada                    14 names -> 14 organisations (100%)
    Ortho Biotech Products, L.P.                   9 names ->  9 organisations (100%)

So this is not a mild smell everywhere; it is a handful of pages that are almost entirely wrong. The
`/company` section shows those names as "the investigators these trials registered", which is the one
reading the record cannot support (CONSTITUTION 3).

The rule, and why order matters
-------------------------------
A degree or honorific ("MD", "PhD", "Prof.") is strong evidence *for* a person and outranks a weak
organisation word such as "medical" - otherwise "Scott Lee, MD" at a hospital becomes a hospital.
But a person token must not outrank everything: "Johnson" is a real surname, and it was swallowing
"Johnson & Johnson Pharmaceutical Research" until this module existed. The order is:

  1. a person token with no organisation token  -> a person
  2. any organisation token                     -> an organisation
  3. "Clinical Trial" in the name               -> the registrar's placeholder
  4. being identical to a sponsor that itself reads as an organisation -> an organisation

Keeping the tokens in sync
--------------------------
`tools/person_audit.py` carries its own copy because it must run on a box with no `medradar`
installed (Python 3.6, standard library only). That is a real boundary, not a duplicate to refactor
away - but the two must not drift, so a change here needs the same change there.
"""

from __future__ import annotations

import re

#: Corporate and institutional words. Punctuation is normalised away before comparison, so "Inc."
#: and "inc" collapse - both are listed only because the raw text varies.
ORGANISATION_TOKENS = frozenset({
    "inc", "llc", "ltd", "corp", "corporation", "company", "gmbh", "ag", "sa", "bv", "nv", "plc",
    "pty", "sarl", "spa", "university", "universitat", "universite", "hospital", "klinik",
    "klinikum", "clinic", "institute", "institut", "foundation", "center", "centre", "zentrum",
    "department", "dept", "division", "group", "holding", "holdings", "pharmaceuticals",
    "pharmaceutical", "orthopaedics", "orthopedics", "biotech", "medical", "research", "services",
    "systems", "labs", "laboratories", "laboratory", "therapeutics", "biosciences", "diagnostics",
})

#: Degrees, honorifics and initials that mark free text as a person.
PERSON_TOKENS = frozenset({
    "md", "phd", "dds", "dmd", "do", "mbbs", "msc", "ms", "ma", "mph", "rn", "bsn", "np", "pa",
    "prof", "professor", "dr", "mr", "mrs", "ms.", "miss", "sir", "jr", "sr", "ii", "iii", "iv",
})

_WORD = re.compile(r"[a-z][a-z.&'-]*")


def tokens_of(name: str) -> list[str]:
    """Words, lowercased, with periods removed so "L.L.C." and "llc" are the same token.

    Punctuation inside a word is not decoration in company names - "L.L.C.", "Inc.", "S.p.A.",
    "M.D." are all written with dots - so a tokeniser that keeps them produces `l.l.c` and then
    fails to match the very commonest forms. Measured: the first version of this kept the dots and
    classified "Centocor Ortho Biotech Services, L.L.C." as ... an organisation only because of
    `biotech`, which would not have been true for "Acme, L.L.C.".
    """
    lowered = (name or "").lower()
    tokens = []
    for match in _WORD.finditer(lowered):
        token = match.group(0).strip("&'-").replace(".", "")
        if token:
            tokens.append(token)
    return tokens


def looks_like_organisation(name: str, sponsor: str | None = None) -> str | None:
    """Return the reason a name is probably an organisation, or None if it reads like a person."""
    if not (name or "").strip():
        return None
    lowered = name.strip().lower()
    parts = tokens_of(name)
    person_hits = [token for token in parts if token in PERSON_TOKENS]
    org_hits = [token for token in parts if token in ORGANISATION_TOKENS]

    # Being identical to the lead sponsor is evidence only when the sponsor itself reads as an
    # organisation. An investigator can sponsor their own trial, and then the match is the same
    # human on both sides - measured: "Ashley Burch" was flagged that way, one self-sponsored trial.
    #
    # This runs BEFORE the person-token shortcut below, because "Johnson & Johnson" is a company
    # whose name contains a real surname: the shortcut would return "person" and the sponsor check
    # would never be reached.
    if sponsor:
        sponsor_lowered = sponsor.strip().lower()
        if lowered == sponsor_lowered and any(
                token in ORGANISATION_TOKENS for token in tokens_of(sponsor_lowered)):
            return "identical to the lead sponsor, which reads as an organisation"

    # A degree or honorific is evidence for a person, and it outranks a weak word like "medical".
    # It must NOT outrank every organisation word: "Johnson" is a surname, and treating any person
    # token as decisive let "Johnson & Johnson Pharmaceutical Research" through as a human being.
    if person_hits and not org_hits:
        return None

    if org_hits:
        return "organisation token %r" % org_hits[0]
    if "clinical trial" in lowered:
        # The registrar's own placeholder: a department filled its name plus "Clinical Trial".
        return "the registrar's '... Clinical Trial' placeholder"
    return None


def split_officials(names: list[dict], sponsor: str | None = None) -> tuple[list[dict], list[dict]]:
    """Partition official rows into (people, organisations), preserving input order."""
    people, organisations = [], []
    for row in names:
        if looks_like_organisation(str(row.get("person") or ""), sponsor):
            organisations.append(row)
        else:
            people.append(row)
    return people, organisations


__all__ = ["ORGANISATION_TOKENS", "PERSON_TOKENS", "looks_like_organisation", "split_officials",
           "tokens_of"]
