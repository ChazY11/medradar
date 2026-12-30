"""Visibly corrupted 510(k) OCR/font clauses must not become displayed technical specifications."""
from __future__ import annotations

import json
import sqlite3

from medradar.radar import research, specs

MOJIBAKE = (
    ":0:O: : :ß:ï: 4 ;! ! ! 533¸ÿø´ U3¸ÿò@J U3+@ + $&# & ?ÎÐí? 9/ 9í9 9 Ô 99í 99 "
    "ö+++++++ýÀ Ö+íÆ 99] +} Ä 9] +++} Ä10 ]]]] 4 s"
)
RANDOM_GLYPHS = (
    "{N] uPJsjqnB _C ]PysIdI=C2 v{6NKCvB=@-jO#=NT AHzr0AOf A A Mk3ug:vOU#Ls "
    "\\z[ M` ]\\ Uwgp#`oS kBd)n-YXu`C 1Z%o[G D @D Iq8jKqdU Ro, LiR ]z@Xl 3 L"
)
SPACED_LETTERS = (
    "6 X P P D U R I 5 H G 1 H D U O L J K W 3 K R W R W K H U D S M I D F H 5 h"
)
FONT_EQUALS = (
    "IS SAME =WITH THE INDICATION FOR =USE =OF EAR 2 BODY AND ONTOURING MODE OF THE ELLUMA "
    "= = = IO HOTAS = = IS =INTENDED =TO EMIT ENERGY =IN =THE VISIBLE AND INFRARED 6 ms"
)
SHORT_SPACED = "F P Q P 5 H G P :"


def test_known_garbled_shapes_are_counted_separately_from_implausible_values():
    for text, value, unit in (
        (MOJIBAKE, "4", "s"),
        (RANDOM_GLYPHS, "3", "L"),
        (SPACED_LETTERS, "5", "h"),
        (SHORT_SPACED, "5", "h"),
        (FONT_EQUALS, "6", "ms"),
    ):
        diagnostics = {}
        found = specs.extract_parameters(text, diagnostics=diagnostics)
        assert not found, (value, unit, found)
        assert diagnostics["excluded_unreadable"] >= 1
        assert diagnostics["rejected"] == 0
        assert diagnostics["excluded_statistics"] == 0
        example = next(item for item in diagnostics["unreadable_examples"]
                       if item["value"] == value and item["unit"] == unit)
        assert example["why"].startswith("garbled text:")


def test_valid_units_ranges_and_spaced_technical_lists_still_extract():
    for text, expected in (
        ("Charger DC24V/2.0A 29.4V /2.0A 24 VDC / 2 A.", "29.4"),
        ("6×10s, 2×30s, 6×60s, 5×120s, 4×180s, 6×300s Case #2:", "120"),
        ("10×12.5 mm, 15×25 mm, 25×30 mm, and 10×40 mm.", "25"),
        ("The device can be used to coagulate isolated vessels up to and including 7 mm in diameter.", "7"),
    ):
        diagnostics = {}
        found = specs.extract_parameters(text, diagnostics=diagnostics)
        assert any(item.value == expected for item in found), (text, found)
        assert diagnostics["excluded_unreadable"] == 0


def test_device_specs_accumulate_unreadable_hits_and_page_names_the_reason():
    result = specs.specs_from_sections("K253095", {"indications": RANDOM_GLYPHS})
    assert result.parameters == []
    assert result.unreadable == 1
    payload = result.to_dict()
    assert payload["count"] == 0
    assert payload["excluded_unreadable"] == 1
    assert payload["unreadable_examples"][0]["why"].startswith("garbled text:")
    from medradar.radar.pages import _rejected_block

    html = _rejected_block(payload)
    assert "因原句乱码 / 编码损坏被排除" in html
    assert "<b>1</b> 条" in html
    assert "这些不是已确认的规格" in html


def _radar(tmp_path, stored_specs: int):
    path = tmp_path / "radar.db"
    con = sqlite3.connect(path)
    con.row_factory = sqlite3.Row
    con.execute("CREATE TABLE spec_counts (identifier TEXT, sections INTEGER, specs INTEGER,"
                " rejected INTEGER, computed_at TEXT, file_mtime TEXT)")
    con.execute("INSERT INTO spec_counts VALUES ('K253095', 1, ?, 0, '2026-12-19T21:13:03Z', '')",
                (stored_specs,))
    con.commit()
    return con


def test_research_section_marks_all_garbled_candidates_unreadable_instead_of_present(tmp_path, monkeypatch):
    root = tmp_path / "corpus510k"
    root.mkdir()
    (root / "510k_summary_K253095.json").write_text(
        json.dumps({"identifier": "K253095", "sections": {"indications": RANDOM_GLYPHS}}), encoding="utf-8")
    monkeypatch.setenv("MEDRADAR_CORPUS_DIR", str(root))
    con = _radar(tmp_path, 1)
    section = research._specs_section(con, "K253095")
    con.close()
    assert section.status == research.UNKNOWN
    assert "乱码" in section.gap
    text = " ".join(section.facts)
    assert "保留未命中乱码规则的候选 0 条" in text and "另有 1 条数字命中" in text
    assert "示例值：3 L" not in text and "第一条原句" not in text
    assert section.evidence == [{"table": "spec_counts", "key": "K253095", "rows": 1,
                                  "usable": 0, "unreadable_candidates": 1}]


def test_research_section_keeps_readable_values_while_hiding_garbled_hits(tmp_path, monkeypatch):
    root = tmp_path / "corpus510k"
    root.mkdir()
    sections = {
        "device_description": "The sheath is 13 cm long and has a rotating actuator.",
        "indications": RANDOM_GLYPHS,
    }
    (root / "510k_summary_K253095.json").write_text(
        json.dumps({"identifier": "K253095", "sections": sections}), encoding="utf-8")
    monkeypatch.setenv("MEDRADAR_CORPUS_DIR", str(root))
    con = _radar(tmp_path, 2)
    section = research._specs_section(con, "K253095")
    con.close()
    assert section.status == research.PRESENT
    text = " ".join(section.facts)
    assert "13 cm" in text and "保留未命中乱码规则的候选 1 条" in text and "另有 1 条数字命中" in text
    assert "3 L" not in text
    assert section.evidence == [{"table": "spec_counts", "key": "K253095", "rows": 2,
                                  "usable": 1, "unreadable_candidates": 1}]
