"""Every adapter that pages must declare how far it will go.

Why this file exists
--------------------
Three times now a source has been recorded as "blocked" when the truth was "its cursor walked past
the API's limit and nothing stopped it":

  openfda_maude   582 x 400   skip=25974 against a 25,000 ceiling, guard set at 40,000  (K-2/LEARNINGS)
  openalex      2,296 x 401   checkpoint held a page-2 cursor; paging needs a key      (K-25)
  openfda             0 x     no ceiling at all; today's product codes stay under 25,000 by luck

Each was found by reading a journal, months late. The check below is the structural half of the
fix: a module that pages with `skip` or a page number has to carry a `MAX_*` bound, so a new source
cannot be added without one, and the existing three cannot lose theirs silently.

The behavioural half lives in `test_maude_pagination.py` (the guard fires before the request). Both
are needed: a declaration that is never enforced is as useless as no declaration.

Forms accepted, because the codebase really uses all three:
  MAX_SKIP             a row offset ceiling            (openfda_recall, openfda, maude)
  MAX_ROWS_PER_SCOPE   a rows-this-cycle ceiling       (maude, nih_reporter)
  MAX_PAGES            a page-count ceiling            (crossref: 3 x 100 = 300 rows)
"""

from __future__ import annotations

import re
from pathlib import Path

ADAPTERS = Path(__file__).resolve().parents[1] / "medradar" / "radar" / "adapters"

#: A module pages if it puts `skip` in a request, or turns a cursor into an integer offset.
PAGES = re.compile(r'["\']skip["\']\s*:|skip\s*=\s*int\(cursor|page_number\s*=\s*int\(cursor')
#: Any of these is a declared bound.
CEILINGS = re.compile(r"^MAX_[A-Z_]+(?:\s*:\s*[^=]+)?\s*=\s*\d", re.MULTILINE)


def _pagers() -> list[Path]:
    return [path for path in sorted(ADAPTERS.glob("*.py"))
            if path.name != "__init__.py" and PAGES.search(path.read_text(encoding="utf-8"))]


def test_the_pager_list_is_not_empty():
    """A zero here would mean the regex broke, not that nothing pages."""
    assert _pagers(), "no adapter looked like a pager; the detection pattern is wrong"


def test_every_pager_declares_a_ceiling():
    offenders = []
    for path in _pagers():
        source = path.read_text(encoding="utf-8")
        if not CEILINGS.search(source):
            offenders.append(path.name)
    assert offenders == [], (
        "these adapters page but declare no MAX_* bound, so a cursor can walk past the API's "
        "limit and strand the source exactly like openfda_maude did for 582 attempts: %s"
        % ", ".join(offenders))


def test_the_declared_bounds_are_reported_for_review():
    """The numbers themselves, so a future reader can see what each source believes its wall is.

    Not an assertion: the ceilings differ per API (Crossref 3 pages, openFDA 25,000 rows) and a
    single threshold here would be a guess dressed as a rule.
    """
    lines = []
    for path in _pagers():
        source = path.read_text(encoding="utf-8")
        name = path.stem
        bounds = re.findall(r"^(MAX_[A-Z_]+)\s*=\s*(\d[\d_]*)", source, re.MULTILINE)
        page_size = re.search(r"^PAGE_SIZE\s*=\s*(\d[\d_]*)", source, re.MULTILINE)
        detail = ", ".join("%s=%s" % (key, value.replace("_", "")) for key, value in bounds)
        if page_size:
            detail += " (PAGE_SIZE=%s)" % page_size.group(1).replace("_", "")
        lines.append("  %-18s %s" % (name, detail or "(page-count bounded elsewhere)"))
    print("\n".join(lines))
    assert lines
