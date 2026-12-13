"""PRODUCT-QA #574: regulatory comparison scope must survive extraction and rebuilds."""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from medradar.radar import lineage
from tools import build_lineage, ocr_scan


PHILIPS_TABLE = (
    "1.3 Predicate Device Predicate Device 510(k) No. Company Device Name Product Code "
    "K231671 Philips IntelliVue Patient Monitor MX750 "
    "K180881 Edwards Lifesciences FloTrac System external measurement"
)


def test_philips_body_and_edwards_external_measurement_are_not_one_relation():
    rows = lineage.extract(
        PHILIPS_TABLE, "K251702", "predicate_comparison",
        subject_applicant="Philips Medizin Systeme Böblingen GmbH",
    )
    by_number = {row["predicate_k"]: row for row in rows}
    assert by_number["K231671"]["relation_type"] == lineage.REGULATORY_PREDICATE
    assert by_number["K180881"]["relation_type"] == lineage.EXTERNAL_MEASUREMENT_PREDICATE
    # Both are retained as regulatory evidence. The external module is neither discarded nor
    # silently relabelled as the monitor's technical predecessor.
    assert set(by_number) == {"K231671", "K180881"}


def test_unknown_applicant_does_not_invent_an_external_scope():
    rows = lineage.extract(PHILIPS_TABLE, "K251702", "predicate_comparison")
    assert all(row["relation_type"] == lineage.REGULATORY_PREDICATE for row in rows)


def test_relation_type_is_migrated_saved_and_read_back(tmp_path: Path):
    path = tmp_path / "lineage.db"
    old = sqlite3.connect(path)
    old.execute(
        "CREATE TABLE k510_lineage(subject_k TEXT, predicate_k TEXT, section_name TEXT,"
        " evidence TEXT, extracted_at TEXT, source TEXT)"
    )
    old.execute(
        "INSERT INTO k510_lineage VALUES ('K1', 'K2', 'predicate_device', 'old', 'date', 'corpus510k')"
    )
    old.execute(
        "INSERT INTO k510_lineage VALUES ('K213799', 'K043103', 'nightly', NULL, 'date', 'nightly_json')"
    )
    old.commit()
    old.close()
    connection = lineage.connect(str(path))
    columns = {row[1] for row in connection.execute("PRAGMA table_info(k510_lineage)")}
    assert "relation_type" in columns
    assert connection.execute("SELECT relation_type FROM k510_lineage").fetchone()[0] == (
        lineage.REGULATORY_PREDICATE
    )
    assert connection.execute(
        "SELECT relation_type FROM k510_lineage WHERE subject_k='K213799'").fetchone()[0] == (
        lineage.INDEXED_ASSOCIATION
    )
    rows = lineage.extract(PHILIPS_TABLE, "K251702", "predicate_comparison",
                           subject_applicant="Philips Medizin Systeme Böblingen GmbH")
    lineage.replace_subject(connection, "K251702", rows, extracted_at="2026-12-12")
    stored = {row["predicate_k"]: row["relation_type"]
              for row in lineage.predecessors(connection, "K251702")}
    assert stored["K180881"] == lineage.EXTERNAL_MEASUREMENT_PREDICATE
    statements = []
    connection.set_trace_callback(statements.append)
    connection = lineage.connect(str(path))
    connection.close()
    assert not any("update k510_lineage" in statement.lower() for statement in statements), (
        "the one-time migration must not write on subsequent connections")


def test_indexed_json_is_not_relabelled_a_document_claim(tmp_path: Path):
    connection = lineage.connect(str(tmp_path / "lineage.db"))
    lineage.import_json(connection, {"edges": {"K213799": [{"parent": "K043103"}]}},
                        extracted_at="2026-12-12")
    row = lineage.predecessors(connection, "K213799")[0]
    assert row["relation_type"] == lineage.INDEXED_ASSOCIATION
    connection.close()


def _write_subject(root: Path, number: str, sections: dict[str, str], applicant: str = "") -> None:
    (root / f"510k_summary_{number}.json").write_text(json.dumps({
        "identifier": number, "status": "text", "applicant": applicant,
        "sections": sections,
    }), encoding="utf-8")
    (root / f"510k_summary_{number}.txt").write_text("\n".join(sections.values()),
                                                     encoding="utf-8")


def test_builder_keeps_both_scopes_and_deletes_stale_false_edges(tmp_path: Path):
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    _write_subject(corpus, "K251702", {
        "applicant_identity": "Philips Medizin Systeme Böblingen GmbH\n" + PHILIPS_TABLE,
        "predicate_comparison": PHILIPS_TABLE,
    })
    # This false association was produced by an earlier, looser parser. A rebuild with no valid
    # claim must delete it rather than leaving it on the page forever.
    _write_subject(corpus, "K213799", {
        "applicant_identity": "Mindray Medical\nInterface discussion references K043103 only.",
    })
    _write_subject(corpus, "K263827", {
        "predicate_comparison": "No readable predicate number is present in this excerpt.",
    })
    db = tmp_path / "lineage.db"
    connection = lineage.connect(str(db))
    connection.execute(
        "INSERT INTO k510_lineage(subject_k, predicate_k, section_name, extracted_at, source)"
        " VALUES ('K213799', 'K043103', 'nightly', 'old', 'nightly_json')"
    )
    connection.close()

    assert build_lineage.main(["--corpus", str(corpus), "--db", str(db)]) == 0
    connection = lineage.connect(str(db))
    philips = {row["predicate_k"]: row["relation_type"]
               for row in lineage.predecessors(connection, "K251702")}
    assert philips["K231671"] == lineage.REGULATORY_PREDICATE
    assert philips["K180881"] == lineage.EXTERNAL_MEASUREMENT_PREDICATE
    assert lineage.predecessors(connection, "K213799") == []
    assert lineage.predecessors(connection, "K263827") == []
    assert lineage.scanned(connection, "K263827")["edges"] == 0
    connection.close()


def test_system_sample_k263007_keeps_its_direct_predicate():
    rows = lineage.extract("Predicate Device: K102081", "K263007", "predicate_device",
                           subject_applicant="Example Medical")
    assert [row["predicate_k"] for row in rows] == ["K102081"]
    assert rows[0]["relation_type"] == lineage.REGULATORY_PREDICATE


def test_ocr_selection_covers_shifted_digits_but_not_good_publisher_text():
    assert ocr_scan.needs_ocr({"status": "no_text_layer"})
    assert ocr_scan.needs_ocr({"status": "text", "text_was_shifted": True})
    assert not ocr_scan.needs_ocr({"status": "text", "text_was_shifted": False})
    assert not ocr_scan.needs_ocr({"status": "text"})
