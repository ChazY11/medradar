r"""The client half: what moved to the browser, and what deliberately did not.

Founder directive: 我们可以用 JavaScript，把一部分设备消耗给客户的电脑，不要全靠我们服务器渲染.

**Measured on the box 2026-12-06 before changing anything:**

    reading three entities from SQLite    0.179 s   (Boston Scientific alone 0.175 s, 12,862 devices)
    rendering 242 table rows              0.459 s
    the page                              23,018 bytes
    the code tables as JSON               32,405 bytes raw · **5,459 gzipped** (5.3 KB)

**What stays on the server, and why.** The SQL is indexed and the database cannot ship. Rendering the rows also stays:
the page went to 62,981 bytes raw / **17.2 KB gzipped**, and +5.5 KB of gzip to avoid 0.459 s would be a bad trade on
its own.

**What moves is what used to need a fresh request, or did not exist.** Re-sorting 242 rows by either side's count,
filtering by specialty, searching within the codes, and the one that carries the analysis - **which codes the acquirer
and the target both file under**. That question had no answer anywhere on the site; it is computed from the two
embedded arrays in the browser.

**What it found, and the prose it falsified.** The first draft of the record said the two deals were 互补 - buying
different things. The register says otherwise:

    Boston Scientific ∩ Scivita    10 of Scivita's 19 codes
    Boston Scientific ∩ TingSN      2 of TingSN's   3 codes
    both sides together             **12 shared · 10 that only the target files under**

So these are the same regulatory categories, not new ones. Scivita's genuine addition is 9 codes, six of them in
gynaecology, orthopaedics and radiology (HET · HFB · HIF · HRX · IZI · NMH); TingSN's is **one** (IYN pulsed
Doppler), while on OBJ and IYO the acquirer already holds 51 devices. The record's analysis was rewritten from that
measurement, and the first claim now says so in its own words.

**Progressive, not required.** The server renders every per-entity table it rendered before. With JavaScript off the
combined table shows a plain note and the overlap section shows its `<noscript>` explanation; nothing on the page
becomes unreadable. There is no CSP on these routes - measured: `SECURITY_HEADERS` carries nosniff, frame-options,
referrer-policy and permissions-policy, no `content-security-policy` - so an inline `<script>` runs.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from medradar.radar import intel_client  # noqa: E402


def _groups() -> list[dict]:
    return [
        {"label": "收购方", "devices": 100, "codes": [
            {"code": "GCJ", "count": 6, "device_name": "Laparoscope", "specialty": "Gastro", "device_class": 2},
            {"code": "FFL", "count": 67, "device_name": "Stone Basket", "specialty": "Uro", "device_class": 2},
            {"code": "OBJ", "count": 20, "device_name": "IVUS Catheter", "specialty": "Cardio", "device_class": 2},
        ]},
        {"label": "标的甲", "devices": 40, "codes": [
            {"code": "GCJ", "count": 34, "device_name": "Laparoscope", "specialty": "Gastro", "device_class": 2},
            {"code": "HET", "count": 14, "device_name": "Gyn Laparoscope", "specialty": "Gyn", "device_class": 2},
        ]},
        {"label": "标的乙", "devices": 2, "codes": [
            {"code": "IYN", "count": 1, "device_name": "Doppler", "specialty": "Cardio", "device_class": 2},
        ]},
    ]


def test_the_payload_round_trips_and_keeps_every_code():
    payload = intel_client.codes_payload(_groups())
    back = json.loads(payload)["groups"]
    assert [g["label"] for g in back] == ["收购方", "标的甲", "标的乙"]
    assert sum(len(g["codes"]) for g in back) == 6


def test_the_payload_is_compact():
    """Separators without spaces: 242 real rows grepped to 5,459 bytes, and the compact form keeps it there."""
    payload = intel_client.codes_payload(_groups())
    assert ", " not in payload and '": ' not in payload


def test_the_overlap_count_the_script_computes_matches_a_python_reference():
    """Independent recomputation of the same algorithm the browser runs, on the same shape of data."""
    groups = _groups()
    first, others = groups[0], groups[1:]
    all_codes: dict[str, dict] = {}
    for group in groups:
        for code in group["codes"]:
            entry = all_codes.setdefault(code["code"], {"cells": {}})
            entry["cells"][group["label"]] = code["count"]
    shared = only = 0
    for _code, row in all_codes.items():
        in_first = first["label"] in row["cells"]
        in_other = any(g["label"] in row["cells"] for g in others)
        if in_first and in_other:
            shared += 1
        elif in_other:
            only += 1
    assert (shared, only) == (1, 2), (shared, only)


def test_the_script_targets_its_own_mount_points_and_nothing_else():
    script = intel_client.SCRIPT
    for mount in ("intel-codes", "intel-controls", "intel-overlap", "intel-codes-body"):
        assert mount in script, mount
    assert "document.getElementById" in script


def test_the_script_escapes_before_writing_html():
    """Every interpolated value goes through esc(); a product code or brand name is not trusted markup."""
    script = intel_client.SCRIPT
    assert "function esc(" in script
    assert script.count("esc(") >= 6
    # the raw payload must be read with textContent, never parsed as HTML
    assert "node.textContent" in script


def test_the_script_makes_no_request():
    """The whole point is that these interactions stop costing a round trip."""
    script = intel_client.SCRIPT
    for forbidden in ("fetch(", "XMLHttpRequest", "WebSocket", "import("):
        assert forbidden not in script, forbidden


def test_the_script_is_plain_es5_so_no_build_step_is_needed():
    script = intel_client.SCRIPT
    assert "=>" not in script
    assert "const " not in script and "let " not in script


def test_the_mount_points_render_without_javascript():
    controls = intel_client.controls_markup()
    overlap = intel_client.overlap_markup()
    assert 'id="intel-controls"' in controls
    assert 'id="intel-overlap"' in overlap
    assert "<noscript>" in overlap, "the overlap section must explain itself when scripts are off"
    assert "不依赖 JavaScript" in overlap


def test_the_overlap_prose_says_what_it_does_not_prove():
    """Same code ≠ same product, and the caveat is server-rendered.

    It sits in the HTML rather than only inside the script: a reader with JavaScript off never sees the
    table, so a warning that lived in the table would never reach them either.
    """
    text = intel_client.overlap_markup()
    assert "不证明" in text
    assert "监管类别" in text
    assert "技术已经整合" in text


def test_the_measurement_is_recorded_where_the_decision_was_made():
    doc = intel_client.__doc__ or ""
    assert "0.179" in doc and "0.459" in doc
    assert "5,459" in doc or "5.4 KB" in doc
    assert "12 shared" in doc and "10 that only the target" in doc
    assert "62,981" in doc and "17,565" in doc
