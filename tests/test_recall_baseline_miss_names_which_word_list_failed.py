"""「未发现」 印了同一个词，而 R20 的两条漏报是两种完全不同的事。

`docs/radar/RECALL_BASELINE_V0_RESULT.md` §三 写着：

    bsx-axonics-2024（并购）：SEC 8-K 的标题是原文格式，产品名常不在标题里。
    medtronic-hawkone-2024（安全通告）：MAUDE 的 device_name 与召回通告的产品名形态不同。
    这两类是**词表与标题形态对不上**，可以单独修

这个结论是**人手推的**：工具对两条都只打印 `✗ 未发现`，与「这家公司/这个产品在全库里根本没有」一模一样。
而这两种情况要做的事完全不同——一个是词表/标题形态，一个是数据源覆盖；而工具唯一印出来、也是创始人度量的那个
数就是发现率，一条漏报说不出自己属于哪一种，那个数就没法被改进。

所以未命中现在在同一次全库扫描里数出：只命中公司词的记录数、只命中产品词的记录数，据此给出 `miss_reason`：

    split_across_titles      两侧各自都命中，但没有一条标题同时含两者  → 标题形态，可修
    product_words_absent     只命中公司词                                → 产品写法不同
    company_words_absent     只命中产品词                                → 公司写法不同
    absent_from_corpus       两侧都是 0 条                               → 覆盖缺口

并各附一条例子标题（扫描顺序中最早的一条），让读者自己看那个形态。

合成台账实测（2026-12-20）：一条 8-K 标题含 Boston Scientific、一条召回标题含 Axonics、没有标题同时含两者；
另一条只有 Medtronic 召回、没有 HawkOne/atherectomy。修前两条都印 `✗ 未发现`（完全一样）；修后分别印
`词表各自都命中（公司词 1 条 / 产品词 1 条），但没有一条标题同时含两者` 与
`公司词命中 1 条，产品词 **0** 条`，各带一条例子标题。
"""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from tools.ops.recall_baseline import main, run, search

_SCHEMA = """
CREATE TABLE observation (observation_id TEXT, source TEXT, title TEXT,
                          first_observed_at TEXT, event_at TEXT, published_at TEXT);
CREATE TABLE intel_event (event_id TEXT, event_type TEXT, title TEXT,
                          first_detected_at TEXT, event_date TEXT);
"""

_BASELINE_FILE = Path(__file__).resolve().parents[1] / "docs" / "radar" / "RECALL_BASELINE_V0.json"


def _ledger(tmp_path: Path, observations: list[tuple], events: list[tuple] | None = None) -> Path:
    db = tmp_path / "radar.db"
    connection = sqlite3.connect(db)
    connection.executescript(_SCHEMA)
    connection.executemany("INSERT INTO observation VALUES (?,?,?,?,?,?)", observations)
    connection.executemany("INSERT INTO intel_event VALUES (?,?,?,?,?)", events or [])
    connection.commit()
    connection.close()
    return db


def _baseline(tmp_path: Path, events: list[dict]) -> Path:
    path = tmp_path / "baseline.json"
    path.write_text(json.dumps({"schema": "medradar.recall_baseline.v0",
                                "match_rule": {"scope": "corpus-wide", "same_event_days": 90},
                                "events": events}, ensure_ascii=False), encoding="utf-8")
    return path


_BOSTON_AXONICS = {"id": "bsx-axonics-2024", "date": "2024-01-08", "kind": "acquisition",
                   "company_any": ["Boston Scientific", "BSX"], "product_any": ["Axonics"],
                   "what": "Boston Scientific 宣布收购 Axonics"}

_MEDTRONIC_HAWKONE = {"id": "medtronic-hawkone-2024", "date": "2024-09-01", "kind": "safety_event",
                      "company_any": ["Medtronic"], "product_any": ["HawkOne", "atherectomy"],
                      "what": "Medtronic HawkOne 定向旋切导管召回/安全通告"}


def test_the_two_word_lists_matched_different_titles_is_told_apart_from_a_coverage_gap(tmp_path: Path):
    """The R20 shape: an 8-K naming the company and a recall naming the product, never in one title."""
    db = _ledger(tmp_path, [
        ("obs-1", "sec_filing", "Boston Scientific Corporation 8-K current report",
         "2026-01-05T00:00:00Z", "2026-01-05", "2026-01-05"),
        ("obs-2", "openfda_recall", "Axonics sacral neuromodulation system recall",
         "2026-02-01T00:00:00Z", "2026-02-01", "2026-02-01"),
    ])
    report = run(str(db), str(_baseline(tmp_path, [_BOSTON_AXONICS])))
    item = report["results"][0]

    assert item["found"] is False, "one row per word list is not a hit: the match needs both on one title"
    assert report["keyword_coverage"] == 0.0
    assert item["miss_reason"] == "split_across_titles"
    assert item["company_only_rows"] == 1
    assert item["product_only_rows"] == 1
    assert "Boston Scientific" in item["company_only_example"]
    assert "Axonics" in item["product_only_example"]


def test_a_company_the_corpus_never_mentions_is_a_coverage_gap(tmp_path: Path):
    db = _ledger(tmp_path, [("obs-1", "openfda_recall", "Something unrelated", 
                             "2026-03-02T00:00:00Z", "2026-03-02", "2026-03-02")])
    item = run(str(db), str(_baseline(tmp_path, [_BOSTON_AXONICS])))["results"][0]

    assert item["found"] is False
    assert item["miss_reason"] == "absent_from_corpus"
    assert item["company_only_rows"] == 0
    assert item["product_only_rows"] == 0
    assert item["company_only_example"] is None and item["product_only_example"] is None


def test_only_the_company_word_matching_names_the_product_side(tmp_path: Path):
    db = _ledger(tmp_path, [("obs-1", "openfda_recall", "Medtronic catheter recall",
                             "2026-03-01T00:00:00Z", "2026-03-01", "2026-03-01")])
    item = run(str(db), str(_baseline(tmp_path, [_MEDTRONIC_HAWKONE])))["results"][0]

    assert item["miss_reason"] == "product_words_absent"
    assert item["company_only_rows"] == 1
    assert item["product_only_rows"] == 0
    assert item["product_only_example"] is None


def test_only_the_product_word_matching_names_the_company_side(tmp_path: Path):
    db = _ledger(tmp_path, [("obs-1", "openfda_recall", "HawkOne atherectomy recall",
                             "2026-04-01T00:00:00Z", "2026-04-01", "2026-04-01")])
    item = run(str(db), str(_baseline(tmp_path, [_MEDTRONIC_HAWKONE])))["results"][0]

    assert item["miss_reason"] == "company_words_absent"
    assert item["product_only_rows"] == 1
    assert item["company_only_rows"] == 0
    assert item["company_only_example"] is None


def test_intel_event_titles_count_toward_the_same_diagnostic(tmp_path: Path):
    """A miss is a statement about the whole corpus, so both tables are counted in the same pass."""
    db = _ledger(tmp_path, [], events=[("ev-1", "recall", "Medtronic safety notice",
                                        "2026-05-01T00:00:00Z", "2026-05-01")])
    item = run(str(db), str(_baseline(tmp_path, [_MEDTRONIC_HAWKONE])))["results"][0]

    assert item["miss_reason"] == "product_words_absent"
    assert item["company_only_rows"] == 1
    assert item["company_only_example"] == "Medtronic safety notice"


def test_the_two_kinds_of_miss_no_longer_print_the_same_line(tmp_path: Path, capsys):
    db = _ledger(tmp_path, [
        ("obs-1", "sec_filing", "Boston Scientific Corporation 8-K current report",
         "2026-01-05T00:00:00Z", "2026-01-05", "2026-01-05"),
        ("obs-2", "openfda_recall", "Axonics sacral neuromodulation system recall",
         "2026-02-01T00:00:00Z", "2026-02-01", "2026-02-01"),
    ])
    baseline = _baseline(tmp_path, [_BOSTON_AXONICS, _MEDTRONIC_HAWKONE])

    assert main(["--db", str(db), "--baseline", str(baseline)]) == 0
    out = capsys.readouterr().out

    assert "未发现" in out, "the word stays: the event really was not found"
    assert "没有一条标题同时含两者" in out, "the company/product word lists matched different titles"
    assert "公司词与产品词在全库都是 **0** 条" in out, "nothing at all in the corpus for Medtronic HawkOne"
    lines = {line.split()[1]: line for line in out.splitlines() if line.startswith("  ✗ ")}
    assert "标题形态对不上" in lines["bsx-axonics-2024"]
    assert "覆盖缺口" in lines["medtronic-hawkone-2024"]
    assert " Boston Scientific" in lines["bsx-axonics-2024"], "the example title is the evidence on the line"


def test_a_found_event_is_unchanged_by_the_diagnostic(tmp_path: Path):
    """The counts are for a miss. A hit must still be a hit, and a single-sided row must never become one."""
    db = _ledger(tmp_path, [
        ("obs-1", "openfda_recall", "Masimo Rad-97 pulse oximeter recall",
         "2024-02-20T00:00:00Z", "2024-02-15", "2024-02-20"),
        ("obs-2", "openfda_recall", "Masimo other product recall",
         "2024-02-21T00:00:00Z", "2024-02-21", "2024-02-21"),
    ])
    masimo = {"id": "masimo-rad97-2024", "date": "2024-05-01", "kind": "safety_event",
              "company_any": ["Masimo"], "product_any": ["Rad-97"]}
    report = run(str(db), str(_baseline(tmp_path, [masimo])))
    item = report["results"][0]

    assert item["found"] is True and item["same_event"] is True
    assert item["observations"] == 1, "the company-only row is not a candidate"
    assert report["discovery_rate"] == 1.0


def test_the_sample_file_declares_the_miss_diagnostic_and_names_every_reason(tmp_path: Path):
    """`match_rule` is a claim to the reader; it drifted from the code once already. Pinned to the real file."""
    rule = json.loads(_BASELINE_FILE.read_text(encoding="utf-8"))["match_rule"]
    declared = rule["miss"]
    for reason in ("split_across_titles", "product_words_absent", "company_words_absent",
                   "absent_from_corpus"):
        assert reason in declared, f"the declaration never names {reason}"
    for field in ("company_only_rows", "product_only_rows"):
        assert field in declared, f"the declaration never names {field}"

    # And the tool actually emits those codes, from one ledger, for the four situations.
    db = _ledger(tmp_path, [("obs-1", "openfda_recall", "Medtronic catheter recall",
                             "2026-03-01T00:00:00Z", "2026-03-01", "2026-03-01")])
    connection = sqlite3.connect(db)
    connection.row_factory = sqlite3.Row  # `_ro` sets this; a row read by column name needs it
    item = search(connection, _MEDTRONIC_HAWKONE)
    connection.close()
    assert item["miss_reason"] in declared
