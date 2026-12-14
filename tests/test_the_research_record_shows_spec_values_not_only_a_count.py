"""§五.C / round 356 — the research record's 技术参数 section said only "提取到 N 条规格".

Measured on production 2026-12-14: /research lists P010015, P030036, P080003 … and every one showed
「技术参数 · 查过没有 · 从 N 段已归档段落抽到 0 条规格」; for the 21,630 K numbers in spec_counts with
specs > 0 the section said 「分段 N 段 · 提取到 N 条规格」 and nothing about the actual values. Round 356
reads the archived 510(k) sidecar again (same file /device uses) and puts the values — value, unit,
section — and the first source sentence into the section's facts. When the sidecar is not on this
machine the section says it only has counts instead of implying the device has no parameters.
"""

from __future__ import annotations

import json
import pathlib
import sqlite3
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

research = pytest.importorskip("medradar.radar.research")

SECTIONS = {
    "indications": "The device can be used to coagulate isolated vessels up to and including 7 mm in diameter.",
    "device_description": "Sonicision 7 Curved Jaw Cordless Ultrasonic Dissector 5 mm - 13 cm SCD7A13",
}


def _db(tmp_path: pathlib.Path) -> sqlite3.Connection:
    conn = sqlite3.connect(tmp_path / "radar.db")
    conn.row_factory = sqlite3.Row
    conn.executescript(
        "CREATE TABLE spec_counts (identifier TEXT, sections INTEGER, specs INTEGER, "
        "rejected INTEGER, computed_at TEXT, file_mtime TEXT);"
    )
    conn.execute("INSERT INTO spec_counts VALUES ('K212301', 2, 4, 0, '2026-12-14T00:00:00Z', '')")
    conn.commit()
    return conn


def _corpus(tmp_path: pathlib.Path) -> pathlib.Path:
    root = tmp_path / "corpus510k"
    root.mkdir()
    (root / "510k_summary_K212301.json").write_text(
        json.dumps({"identifier": "K212301", "sections": SECTIONS}), encoding="utf-8")
    return root


def test_the_section_shows_values_units_and_section_when_the_sidecar_is_present(tmp_path, monkeypatch):
    monkeypatch.setenv("MEDRADAR_CORPUS_DIR", str(_corpus(tmp_path)))
    conn = _db(tmp_path)
    section = research._specs_section(conn, "K212301")
    conn.close()
    assert section.status == "present" or section.status == "PRESENT"
    text = " ".join(section.facts)
    assert "7 mm" in text and "indications" in text
    assert "13 cm" in text and "device_description" in text
    assert "第一条原句" in text and "coagulate isolated vessels" in text


def test_without_the_sidecar_it_says_only_counts_are_available(tmp_path, monkeypatch):
    empty = tmp_path / "empty"
    empty.mkdir()
    monkeypatch.setenv("MEDRADAR_CORPUS_DIR", str(empty))
    conn = _db(tmp_path)
    section = research._specs_section(conn, "K212301")
    conn.close()
    text = " ".join(section.facts)
    assert "只能报计数" in text
    assert "提取到 4 条规格" in text


def _one_row(tmp_path, subject, specs=3):
    conn = sqlite3.connect(tmp_path / "radar.db")
    conn.row_factory = sqlite3.Row
    conn.executescript(
        "CREATE TABLE IF NOT EXISTS spec_counts (identifier TEXT, sections INTEGER, specs INTEGER, "
        "rejected INTEGER, computed_at TEXT, file_mtime TEXT);"
    )
    conn.execute("INSERT INTO spec_counts VALUES (?, 2, ?, 0, '2026-12-14T00:00:00Z', '')",
                 (subject, specs))
    conn.commit()
    return conn


def test_a_pma_record_does_not_talk_about_510k(tmp_path, monkeypatch):
    empty = tmp_path / "empty"
    empty.mkdir()
    monkeypatch.setenv("MEDRADAR_CORPUS_DIR", str(empty))
    conn = _one_row(tmp_path, "P030036")
    section = research._specs_section(conn, "P030036")
    conn.close()
    text = " ".join(section.facts)
    assert "PMA" in text and "SSED" in text
    assert "510(k)" not in text, "PMA 的档案不该被说成 510(k) 的归档正文"


def test_a_sidecar_that_yields_nothing_is_not_called_missing(tmp_path, monkeypatch):
    root = tmp_path / "corpus510k"
    root.mkdir()
    (root / "510k_summary_K999999.json").write_text(
        json.dumps({"identifier": "K999999", "sections": {"indications": "no numbers here"}}),
        encoding="utf-8")
    monkeypatch.setenv("MEDRADAR_CORPUS_DIR", str(root))
    conn = _one_row(tmp_path, "K999999", specs=5)
    section = research._specs_section(conn, "K999999")
    conn.close()
    text = " ".join(section.facts)
    assert "在盘上" in text and "本机没有" not in text


def test_the_research_section_counts_the_excluded_values_too(tmp_path, monkeypatch):
    root = tmp_path / "corpus510k"
    root.mkdir()
    (root / "510k_summary_K212301.json").write_text(json.dumps({
        "identifier": "K212301",
        "sections": {
            "device_description": "The Sonicision 7 is 13 cm long and ships in one box.",
            "indications": "In the study, 30 patients received 2 mL of the product.",
        }}), encoding="utf-8")
    monkeypatch.setenv("MEDRADAR_CORPUS_DIR", str(root))
    conn = _db(tmp_path)
    section = research._specs_section(conn, "K212301")
    conn.close()
    text = " ".join(section.facts)
    assert "13 cm" in text
    assert "另排除 1 条" in text
    assert "clinical statistics marker" in text
