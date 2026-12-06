"""The ten US medtech groups, resolved to legal entities by WORD, not by substring.

Round 206-207. The first version of this script used `needle in name.lower()` and produced a number that
was 91% wrong:

    GE HealthCare   35 entities, 24,753 devices
        Highridge Medical, LLC        20,974   <- Highrid[ge Medical]
        EMERGE MEDICAL, INC.           1,561   <- EMER[GE MEDICAL]

Both contain the substring "ge medical". The real GE entities hold roughly 2,200 devices together, so the
group total was inflated five-fold by two unrelated companies. This is the same defect as the page's
`company_name LIKE '%q%'` - which is why the page answers `abbott` with a 14-device shell instead of the
1,876-device vascular division, and `baxter` with a name it truncated to "Co. KG".

The fix is to match whole words: split the legal name into tokens and require the needle's tokens to
appear consecutively. "Highridge Medical" tokenises to ['highridge', 'medical'] and never matches
['ge', 'medical'] at position 0.
"""

import os
import re
import sqlite3

DB = os.environ.get('MEDRADAR_REFERENCE_DB',
                     'file:/srv/medradar/reference_slim.db?mode=ro')

GROUPS = [
    ("Medtronic",            ["medtronic", "covidien", "tyco healthcare"]),
    ("Abbott",               ["abbott"]),
    ("J&J MedTech",          ["johnson & johnson", "depuy", "ethicon", "biosense webster",
                              "acclarent", "auris health", "mentor"]),
    ("GE HealthCare",        ["ge healthcare", "ge medical systems", "general electric",
                              "ge medical system"]),
    ("Siemens Healthineers", ["siemens healthineers", "siemens healthcare", "siemens medical",
                              "siemens ag"]),
    ("Stryker",              ["stryker", "howmedica", "wright medical"]),
    ("Becton Dickinson",     ["becton", "c.r. bard", "bard access", "carefusion"]),
    ("Baxter",               ["baxter", "hill-rom", "hillrom"]),
    ("Boston Scientific",    ["boston scientific", "guidant"]),
    ("Zimmer Biomet",        ["zimmer", "biomet"]),
]

SPLIT = re.compile(r"[^a-z0-9&]+")


def tokens(name: str) -> list[str]:
    return [t for t in SPLIT.split(str(name or "").lower()) if t]


def contains_phrase(name_tokens: list[str], phrase: str) -> bool:
    """True when `phrase`'s tokens appear consecutively in the name - a word match, not a substring."""
    needle = tokens(phrase)
    if not needle:
        return False
    span = len(needle)
    for start in range(len(name_tokens) - span + 1):
        if name_tokens[start:start + span] == needle:
            return True
    return False


def main() -> int:
    # A missing store is a fact to report, not a crash: this tool runs on a workstation as often as on
    # the box, and the first version died with a traceback that said nothing about which path it wanted.
    try:
        con = sqlite3.connect(DB, uri=True)
        rows = con.execute(
            "SELECT company_name, labeler_duns, device_count FROM udi_company "
            "WHERE device_count > 0 ORDER BY device_count DESC").fetchall()
        con.close()
    except sqlite3.Error as error:
        print('  cannot read the reference store: %s' % error)
        print('  looked for: %s' % DB)
        print('  set MEDRADAR_REFERENCE_DB to a readable store, or run this on the box.')
        return 3   # 3 = cannot say, the same code the other loopback tools use

    print('  %d legal entities with at least one device' % len(rows))
    print()
    for group, needles in GROUPS:
        hits = []
        for name, duns, count in rows:
            name_tokens = tokens(name)
            if any(contains_phrase(name_tokens, n) for n in needles):
                hits.append((count, name, duns))
        hits.sort(reverse=True)
        total = sum(h[0] for h in hits)
        print('  %-20s %2d entities, %7d devices' % (group, len(hits), total))
        for count, name, duns in hits[:6]:
            print('      %-48s %8d  DUNS %s' % (name[:48], count, duns))
        if len(hits) > 6:
            print('      ... and %d more' % (len(hits) - 6))
        print()

    print('  A group total is a sum of separate legal entities. FDA treats each as its own labeler,')
    print('  so it reads "everything these entities registered", not a group market position.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
