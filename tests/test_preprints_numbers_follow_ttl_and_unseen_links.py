"""Round 222: the preprints auditor was reading a different corpus from the page.

Measured on the production cache on 2026-12-31: 145 positive abstracts carried a
fetched_at_epoch older than paper_abstract.CACHE_TTL_SECONDS (30 days). The page uses
paper_abstract.lookup, so it correctly showed 298 downgraded / 145 unseen / 6 notices.
tools/preprints_audit.recompute read the raw dict and reported 443 downgraded / 0 unseen /
9 notices, and selfcheck called the page wrong. The same stale unseen list was the only
place /preprints printed bare PMCIDs: _bodyless_page escaped ten identifiers as plain text.
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def test_recompute_ignores_expired_abstracts_like_the_page(tmp_path):
    from tools.preprints_audit import recompute

    work = tmp_path / "radar"
    work.mkdir()
    now = time.time()
    day = 24 * 3600
    ids = ["a_fresh", "b_notice", "c_excerpt", "d_expired", "e_absent", "f_missing"]
    rows = [{"identifier": ident, "doi": "", "status": "failed"} for ident in ids]
    cache = {
        "a_fresh": {"identifier": "a_fresh", "abstract": "Background: real findings.",
                    "fetched_at_epoch": now - day},
        "b_notice": {"identifier": "b_notice", "abstract": "This retracts the article DOI: 10.1/x.",
                     "fetched_at_epoch": now - day},
        "c_excerpt": {"identifier": "c_excerpt", "abstract": "Open full text excerpt.",
                      "excerpt": True, "fetched_at_epoch": now - day},
        "d_expired": {"identifier": "d_expired", "abstract": "Old text past the 30-day TTL.",
                      "fetched_at_epoch": now - 31 * day},
        "e_absent": {"identifier": "e_absent", "abstract": "", "no_abstract": True},
    }
    (work / "bodyless.json").write_text(json.dumps({"rows": rows}), encoding="utf-8")
    (work / "paper_abstracts.json").write_text(json.dumps(cache), encoding="utf-8")

    counted = recompute(str(work))
    assert counted == {"total": 6, "downgraded": 2, "absent": 1, "excerpts": 1,
                      "unseen": 2, "notices": 1}, counted

    # The old raw-dict loop treated d_expired as a positive abstract (3 downgraded, unseen 1).
    # Tie the expectation to the production reader directly, not only to a literal above.
    from medradar.radar.paper_abstract import load, lookup
    seen = load(work)
    assert lookup(seen, identifier="d_expired") is None
    assert lookup(seen, identifier="a_fresh") is not None


def test_unseen_preprint_identifiers_are_links_not_bare_text(tmp_path, monkeypatch):
    from medradar.radar.pages import _bodyless_page, _paper_link

    monkeypatch.setenv("MEDRADAR_RADAR_DIR", str(tmp_path))
    # One fresh abstract is needed for the downgrade clause to render at all; the other two
    # records are the unseen remainder whose identifiers the page used to print bare.
    cache = {"a_fresh": {"identifier": "a_fresh", "abstract": "Background: real findings.",
                         "fetched_at_epoch": time.time()}}
    (tmp_path / "paper_abstracts.json").write_text(json.dumps(cache), encoding="utf-8")
    rows = [
        {"identifier": "a_fresh", "title": "Fresh abstract", "status": "failed", "published": "2026-11-30"},
        {"identifier": "PMC13678495", "title": "First unseen", "status": "failed", "published": "2026-12-01"},
        {"identifier": "PMC13693307", "title": "Second unseen", "status": "empty_record", "published": "2026-12-02"},
    ]
    payload = {"available": True, "total": 3, "by_status": {"failed": 2, "empty_record": 1},
               "rows": rows, "corpus": str(tmp_path), "shown": 3, "scanned": 3}
    html = _bodyless_page(payload, all_rows=rows)
    assert "还没有查过的，前 2 条" in html
    assert _paper_link("PMC13678495") in html
    assert _paper_link("PMC13693307") in html
    assert "PMC13678495（failed）" not in html, "the unseen identifier is still bare escaped text"
    assert "PMC13693307（empty_record）" not in html
