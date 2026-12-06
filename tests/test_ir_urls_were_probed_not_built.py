"""The ten investor-relations pages, each probed rather than constructed from the company name.

Round 278. The brief named 「公司 IR 页面」 as one of the first-hand sources, and it is the only one on these
pages that is not a government register. All ten were probed from the box on 2026-12-05:

    美敦力      200   https://www.medtronic.com/en-us/investors.html
    雅培        200   https://www.abbott.com/investors.html
    强生        200   https://www.jnj.com/investors
    GE 医疗     403   https://investor.gehealthcare.com/          host resolves, bot-blocked
    西门子医疗   200   https://www.siemens-healthineers.com/investor-relations
    史赛克      429   https://investors.stryker.com/               host resolves, rate-limited
    碧迪        200   https://investors.bd.com/
    百特        200   https://www.baxter.com/investors
    波士顿科学   200   https://investors.bostonscientific.com/
    捷迈邦美     200   https://investor.zimmerbiomet.com/

**Two plausible hosts were wrong and are not in the file**: `investors.gehealthcare.com` and
`investors.baxter.com` do not resolve at all (`NO RESOLVE` from `getent hosts`). A host built from the company
name would have shipped two dead links, and a dead link looks exactly like a blocked one until you check DNS.
Baxter's real page is `www.baxter.com/investors`; GE HealthCare's is `investor.` singular, not `investors.`.

The eight 200s and the two blocked hosts are recorded together in the `Group.ir_url` docstring, because "403"
and "wrong URL" are different facts and a future reader needs to know which one they are looking at.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from medradar.radar import groups  # noqa: E402
from medradar.radar.pages import group_page  # noqa: E402


def test_every_group_has_an_ir_url():
    missing = [g.key for g in groups.GROUPS if not g.ir_url]
    assert missing == [], missing


def test_no_url_points_at_a_host_that_does_not_resolve():
    """The two measured dead hosts must not reappear."""
    dead = ("investors.gehealthcare.com", "investors.baxter.com")
    for g in groups.GROUPS:
        for host in dead:
            assert host not in g.ir_url, (g.key, g.ir_url)


def test_every_url_is_https_and_has_a_host():
    for g in groups.GROUPS:
        assert g.ir_url.startswith("https://"), (g.key, g.ir_url)
        assert "." in g.ir_url.split("//", 1)[1].split("/", 1)[0], (g.key, g.ir_url)


def test_the_docstring_records_the_probe_results():
    """403 and "wrong URL" are different facts; the file must say which is which."""
    doc = (groups.Group.__doc__ or "") + str(
        [line for line in (Path(groups.__file__).read_text(encoding="utf-8").splitlines())
         if "ir_url" in line or "investor" in line.lower()])
    source = Path(groups.__file__).read_text(encoding="utf-8")
    assert "403" in source and "429" in source, "the blocked-but-real hosts are not recorded"
    assert "investors.baxter.com" in source, "the dead host that was rejected is not recorded"


def test_the_page_renders_the_ir_link():
    group = SimpleNamespace(label="美敦力", english="Medtronic", note="",
                            ir_url="https://www.medtronic.com/en-us/investors.html")
    html = group_page(data={
        "group": group, "available": True,
        "entities": [{"name": "M", "devices": 1}], "queries": [], "timeline": [],
        "devices": 1, "studies": 0, "reported": 0, "complete_keys": 0, "clearances": 0,
        "clearance_coverage": {}, "failures": {"total": 0},
        "patents": {"held": 0, "sample": 980}, "pma": {"numbers": 0, "available": True, "latest": []},
    })
    assert "www.medtronic.com/en-us/investors.html" in html
    assert 'target="_blank"' in html
    assert 'rel="noopener noreferrer"' in html


def test_a_group_without_an_ir_url_prints_no_dangling_line():
    group = SimpleNamespace(label="测试", english="x", note="", ir_url="")
    html = group_page(data={
        "group": group, "available": True,
        "entities": [{"name": "M", "devices": 1}], "queries": [], "timeline": [],
        "devices": 1, "studies": 0, "reported": 0, "complete_keys": 0, "clearances": 0,
        "clearance_coverage": {}, "failures": {"total": 0},
        "patents": {"held": 0, "sample": 980}, "pma": {"numbers": 0, "available": True, "latest": []},
    })
    assert "投资者关系页" not in html
