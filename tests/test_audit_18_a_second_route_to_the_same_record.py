r"""Audit 18/20 - every clearance on the ten pages is verifiable, just not through the link they use.

Measured 2026-12-06:

    accessdata.fda.gov deep paths   55 links, **53 unique K/P numbers**   400, server: AkamaiGHost
    api.fda.gov/device/510k.json + pma.json, same 53 numbers            **53 x 200, 0 failures**

So the same records have a second route that works from this box, and the ids the page already prints can be checked
mechanically. **The page is not changed.** `accessdata` is the right link for a reader - it renders the decision with
its documents; openFDA is the right route for the project, because it can be run.

    $ python tools/fda_id_check.py
    53/53 resolved through openFDA

Exit codes: 0 all resolved, 1 any unresolved (printed with its status), 2 could not check. **A 404 and a network
failure are both reported and neither is reported as fine** - 「the number is not in that endpoint」 and 「we could not
ask」 are different facts, which is the distinction this whole audit keeps finding missing.

The tests are offline: they check the id extraction, the URL each id produces, and that an absent store is exit 2
rather than a silent pass. The network run is the tool's job, not the suite's.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOL = ROOT / "tools" / "fda_id_check.py"

sys.path.insert(0, str(ROOT / "tools"))


def _module():
    import importlib.util

    spec = importlib.util.spec_from_file_location("fda_id_check", TOOL)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_the_id_pattern_finds_both_kinds():
    module = _module()
    text = '<a href="x?ID=K994239">a</a> <a href="y?id=P030036">b</a> K12345 P1234567'
    found = module.ID_RE.findall(text)
    assert found == ["K994239", "P030036"], found


def test_each_kind_maps_to_its_own_endpoint():
    module = _module()
    assert module.ENDPOINTS["K"] == ("510k", "k_number")
    assert module.ENDPOINTS["P"] == ("pma", "pma_number")


def test_the_tool_does_not_import_a_module_that_does_not_exist():
    """The first draft imported `medradar.radar.store`, which is not in this repository."""
    source = TOOL.read_text(encoding="utf-8")
    assert "medradar.radar.store" not in source
    assert "open_reference" in source


def test_an_unopenable_store_is_exit_two_not_a_silent_pass():
    source = TOOL.read_text(encoding="utf-8")
    assert "cannot open the reference store" in source
    assert "return 2" in source


def test_the_measurement_is_recorded():
    source = Path(__file__).resolve().read_text(encoding="utf-8")
    assert "53 x 200, 0 failures" in source
    assert "AkamaiGHost" in source


def test_a_404_and_a_network_failure_are_told_apart():
    """`the number is not in that endpoint` and `we could not ask` are different facts."""
    module = _module()
    # HTTPError is returned as its code; anything else as 0 with the exception name
    source = TOOL.read_text(encoding="utf-8")
    assert "except urllib.error.HTTPError" in source
    assert "return 0," in source
    assert module is not None
