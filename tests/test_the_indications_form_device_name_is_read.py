"""`K212301` answered with the number itself: the FDA Indications form puts `Device Name` on its own line.

Founder directive CONVERGENCE-001 §五.B names this record. Measured in production 2026-12-14:

    /device?q=K212301  →  标题就是「K212301」（没有器械身份）
    corpus510k/510k_summary_K212301.txt, lines 36-38:
        Device Name
        Sonicisionm 7 Curved Jaw Cordless Ultrasonic Dissector; SonicisionM 7 Reusable Ultrasonic Generator; ...
    sections.device_description:  Sonicision 7 Curved Jaw Cordless Ultrasonic Dissector

`_corpus_identity` only recognised labelled shapes (`Trade/Device Name: <value>`) and the `Re: K…` shape.
The Indications-for-Use form writes the label without a colon and puts the name on the NEXT line, so every
one of those clearances fell back to the bare K number — a precise regulatory identifier that could not say
which device it is.
"""

from __future__ import annotations

import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

device_view = pytest.importorskip("medradar.radar.device_view")

K212301_HEAD = """U.S. Food & Drug Administration
10903 New Hampshire Avenue
Silver Spring, MD 20993
November 15, 2021
Indications for Use
Form Approved: OMB No. 0910-0120
See PRA Statement below.
510(k) Number (if known)
K212301
Device Name
Sonicisionm 7 Curved Jaw Cordless Ultrasonic Dissector; SonicisionM 7 Reusable Ultrasonic Generator; and SonicisionTM Reusable
Battery
Indications for Use (Describe)
The device can be used to coagulate isolated vessels up to and including 7 mm in diameter.
"""


@pytest.fixture()
def corpus(tmp_path: pathlib.Path) -> pathlib.Path:
    root = tmp_path / "corpus510k"
    root.mkdir()
    (root / "510k_summary_K212301.txt").write_text(K212301_HEAD, encoding="utf-8")
    (root / "510k_summary_K212301.json").write_text(
        '{"kind": "510k_summary", "identifier": "K212301", "status": "text", "text_chars": 900, '
        '"sections": {"device_description": "Sonicision 7 Curved Jaw Cordless Ultrasonic Dissector"}}',
        encoding="utf-8",
    )
    return root


def test_the_name_after_the_device_name_label_is_used(corpus: pathlib.Path):
    info = device_view._corpus_identity(corpus, "K212301")
    assert info is not None
    assert info.get("device_name"), "K212301 必须解析出器械名，不能只剩编号"
    assert "Sonicision" in info["device_name"]


def test_a_labelled_trade_device_name_still_wins(corpus: pathlib.Path):
    """原有 `Trade/Device Name:` 形状不能被新分支抢走。"""
    (corpus / "510k_summary_K160176.txt").write_text(
        "Re: K160176\nTrade/Device Name: Signia Stapler\nProduct Code: GDW\n", encoding="utf-8")
    (corpus / "510k_summary_K160176.json").write_text(
        '{"identifier":"K160176","status":"text","text_chars":100,"sections":{}}', encoding="utf-8")
    info = device_view._corpus_identity(corpus, "K160176")
    assert info and info["device_name"] == "Signia Stapler"


def test_the_branch_is_in_the_source():
    source = (ROOT / "medradar" / "radar" / "device_view.py").read_text(encoding="utf-8")
    assert '!= "device name"' in source
    assert 'split(";")[0]' in source
