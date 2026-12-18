"""发现率的分母：一笔交易只占一格，句子碎片不进分母。

2026-12-18 实测 `data/baseline/events_baseline.jsonl`（**11 行**，`baseline_audit.py` 当时报 `0/11 = 0.0%`）：

    4 行不是公司名，是抽取器从句子里剪下来的短语
        Integra LifeSciences → the product rights
        Glaukos              → certain real property adjacent
        LivaNova             → by a third party
        Integra LifeSciences → all
    2 对是同一笔交易的两种写法（各占一行）
        Haemonetics          → Vivasure / Vivasure Medical Limited
        Merit Medical Systems → View Point / View Point Medical

它们永远匹配不上任何一条事件——「没发现」不是因为雷达慢，是因为基准那一行根本没写标的，或者同一笔
被拆成了两行。按行算分母，真实的 **5 笔**被报成 11 格，而短写法（`Vivasure`）匹配不上事件库里的
`Vivasure Medical`，同一笔交易被报成「发现 1 次 + 漏报 1 次」。

判据写在 `tools/ops/baseline_targets.py` 一处，`build_baseline._clean`（写入）与 `baseline_audit`
（读入）都 import 它——两份抄写一定会漂（这份仓库已经因为抄第二份监测名单吃过一次）。
"""

from __future__ import annotations

import json
import pathlib
import sqlite3
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
TOOLS = ROOT / "tools" / "ops"
for p in (str(ROOT), str(TOOLS)):
    if p not in sys.path:
        sys.path.insert(0, p)

import baseline_audit as ba  # noqa: E402
import baseline_targets as bt  # noqa: E402
import build_baseline as bb  # noqa: E402

SCHEMA = """
CREATE TABLE intel_event (
    event_id TEXT PRIMARY KEY,
    event_type TEXT NOT NULL,
    title TEXT NOT NULL,
    event_date TEXT,
    source_published_at TEXT,
    first_detected_at TEXT NOT NULL,
    source_id TEXT NOT NULL DEFAULT '',
    entities_json TEXT NOT NULL DEFAULT '[]',
    discovery_phase TEXT
);
"""


def _db(tmp_path: pathlib.Path, events: list[dict]) -> pathlib.Path:
    db = tmp_path / "radar.db"
    conn = sqlite3.connect(db)
    try:
        conn.executescript(SCHEMA)
        for event in events:
            conn.execute(
                "INSERT INTO intel_event (event_id, event_type, title, event_date, source_published_at,"
                " first_detected_at, source_id, entities_json, discovery_phase) VALUES (?,?,?,?,?,?,?,?,?)",
                (event["event_id"], "acquisition", event["event_id"], event["event_date"],
                 event["published"], event["detected"], "sec_edgar",
                 json.dumps([{"name": event["acquirer"], "role": "acquirer"},
                             {"name": event["target"], "role": "target"}]),
                 "live"))
        conn.commit()
    finally:
        conn.close()
    return db


def _run(tmp_path: pathlib.Path, rows: list[dict], events: list[dict], capsys) -> str:
    db = _db(tmp_path, events)
    baseline = tmp_path / "events_baseline.jsonl"
    baseline.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    assert ba.main(["--baseline", str(baseline), "--db", str(db)]) == 0
    return capsys.readouterr().out


# --- 「像不像公司名」 -------------------------------------------------------

def test_the_four_sentence_fragments_from_the_real_baseline_are_rejected():
    for fragment in ("the product rights", "certain real property adjacent", "by a third party", "all"):
        assert bt.names_a_company(fragment) is False, fragment
        assert ba._incomplete({"company": "Integra LifeSciences", "target": fragment}) == "基准条目标的不像公司名"


def test_real_company_names_are_kept_including_ones_starting_with_an_article():
    for name in ("Vivasure Medical Limited", "View Point Medical", "Versah LLC and its wholly owned subsidiaries",
                 "iRhythm", "Advanced Cooling Therapy", "Vital Connect",
                 "The Cooper Companies", "The 3M Company", "新光维医疗", "Some Device Maker"):
        assert bt.names_a_company(name) is True, name
    for empty in ("", "   ", None, "..."):
        assert bt.names_a_company(empty) is False, repr(empty)


# --- 同一笔交易的两种写法 ---------------------------------------------------

def test_two_spellings_of_one_target_are_one_deal():
    for short, long in (("Vivasure", "Vivasure Medical Limited"), ("View Point", "View Point Medical")):
        assert bt.same_target(short, long) is True, (short, long)
        assert bt.same_target(long, short) is True, "the relation must be symmetric"
        assert bt.same_deal_rows("Haemonetics", short, "2026-01-09",
                                 "Haemonetics", long, "2026-01-09") is True


# --- 匹配判据：事件库里的标的名 vs 基准里的标的名 ---------------------------

def test_matches_target_accepts_leading_article_and_suffix_variants():
    """2026-12-18 实测：46 行基准里 8 行（17%）的标的名有另一种写法。

    只按 `canonical` 精确相等去匹配，事件库即使记了这笔交易也会被判成漏报
    （实测 `Enovis → LimaCorporate S` 被报成漏报，事件库里写的是 `LimaCorporate`）。
    """
    for left, right in (
        ("Aliso Building", "the Aliso Building"),
        ("Versah LLC", "Versah LLC and its wholly owned subsidiaries"),
        ("Novastep", "Novastep SAS"),
        ("LimFlow", "LimFlow S"),
        ("LimaCorporate", "LimaCorporate S"),
        ("Access Point EP", "Access Point Technologies EP"),
    ):
        assert bt.matches_target(left, right) is True, (left, right)
        assert bt.matches_target(right, left) is True, f"the relation must be symmetric: {(left, right)}"


def test_matches_target_rejects_different_or_empty_names():
    assert bt.matches_target("Vital Connect", "AcuFocus") is False
    assert bt.matches_target("", "AcuFocus") is False
    assert bt.matches_target("AcuFocus", "") is False


def test_the_audit_matches_an_event_spelled_without_the_suffix_or_article(tmp_path, capsys):
    """基准写 `LimaCorporate S`、事件库写 `LimaCorporate`（或反过来）——是同一笔交易，不是漏报。"""
    rows = [
        {"company": "Enovis", "target": "LimaCorporate S", "event_date": "2024-01-03", "split": "holdout"},
        {"company": "Inari Medical, Inc.", "target": "LimFlow S", "event_date": "2023-11-15", "split": "holdout"},
    ]
    events = [
        {"event_id": "e1", "event_date": "2024-01-03", "published": "2024-01-03T00:00:00+00:00",
         "detected": "2024-01-03T03:00:00+00:00", "acquirer": "Enovis", "target": "LimaCorporate"},
        {"event_id": "e2", "event_date": "2023-11-15", "published": "2023-11-15T00:00:00+00:00",
         "detected": "2023-11-15T03:00:00+00:00", "acquirer": "Inari Medical, Inc.", "target": "the LimFlow"},
    ]
    out = _run(tmp_path, rows, events, capsys)

    assert "2/2" in out.replace(" ", ""), f"alternate spellings must match, not be reported as misses:\n{out}"
    assert "100.0%" in out, out
    assert "漏报" not in out, f"nothing is a miss here:\n{out}"


def test_two_separate_deals_of_the_same_acquirer_stay_separate():
    """同一家相隔半年的两笔真交易，不能因为前四个字母一样就被并成一笔。"""
    assert bt.same_deal_rows("Merit Medical Systems", "View Point", "2025-12-01",
                             "Merit Medical Systems", "View Point Medical", "2026-04-01") is False
    assert bt.same_deal_rows("Merit Medical Systems", "View Point", "2026-04-01",
                             "Haemonetics", "View Point Medical", "2026-04-01") is False, "different acquirer"


def test_a_missing_date_falls_back_to_the_name_only():
    assert bt.same_deal(None, "2026-01-09") is True
    assert bt.same_deal("", "") is True
    assert bt.same_deal("2026-01-09", "2026-02-08") is True, "60 days apart is still the same window"
    assert bt.same_deal("2026-01-09", "2026-03-11") is False, "61 days apart is a different deal"


def test_exact_same_target_two_filing_dates_is_one_deal():
    """2026-12-18 实测的三对：同一收购方、同一标的名，8-K 公告日与 10-Q 交割日差 61 / 92 / 169 天。

    同一家把同一家公司买两次比「同一笔交易写了两个日期」罕见得多，所以归一后完全相同的标的名不看窗口。
    """
    for company, target, first, second in (
        ("iRhythm Holdings", "Vital Connect", "2026-08-05", "2026-10-05"),          # 61 天
        ("Stereotaxis, Inc.", "Access Point Technologies EP", "2024-09-30", "2024-12-31"),  # 92 天
        ("Stereotaxis, Inc.", "Robocath", "2026-04-14", "2026-09-30"),              # 169 天
    ):
        assert bt.same_deal_rows(company, target, first, company, target, second) is True, (company, target)
        assert bt.same_deal_rows(company, target, second, company, target, first) is True, "symmetric"


def test_two_spellings_far_apart_in_time_are_still_two_deals():
    """前缀写法（键不同）不吃上面那条：仍要日期相差 ≤60 天才算同一笔。"""
    assert bt.same_deal_rows("Merit Medical Systems", "View Point", "2025-12-01",
                             "Merit Medical Systems", "View Point Medical", "2026-04-01") is False


def test_audit_counts_two_filing_dates_as_one_deal_and_keeps_both_dates_matchable(tmp_path, capsys):
    """两行同一笔（两个日期）：分母一格；事件在**第二个**日期上（差 61 天）也必须算发现。"""
    rows = [
        {"company": "iRhythm Holdings", "target": "Vital Connect", "event_date": "2026-08-05", "split": "holdout"},
        {"company": "iRhythm Holdings", "target": "Vital Connect", "event_date": "2026-10-05", "split": "holdout"},
    ]
    events = [{"event_id": "e1", "event_date": "2026-10-05", "published": "2026-10-05T00:00:00+00:00",
               "detected": "2026-10-05T03:00:00+00:00", "acquirer": "iRhythm Holdings",
               "target": "Vital Connect"}]
    out = _run(tmp_path, rows, events, capsys)

    assert "1/1" in out.replace(" ", ""), f"two filing dates are one deal:\n{out}"
    assert "100.0%" in out, out
    assert "0/2" not in out.replace(" ", ""), out
    assert "2026-08-05 / 2026-10-05" in out, f"a reader must see both dates, untruncated:\n{out}"
    assert "同一笔交易的两种写法 1 组" in out, out


# --- 写入一侧：build_baseline._clean ---------------------------------------

def test_clean_drops_fragments_and_merges_the_two_spellings():
    rows = [
        {"company": "Integra LifeSciences", "target": "the product rights", "event_date": "2024-10-02",
         "citation_url": "https://www.sec.gov/x.htm"},
        {"company": "Glaukos", "target": "certain real property adjacent", "event_date": "2025-04-04"},
        {"company": "Haemonetics", "target": "Vivasure", "event_date": "2026-01-09",
         "citation_url": "https://www.sec.gov/a.htm"},
        {"company": "Haemonetics", "target": "Vivasure Medical Limited", "event_date": "2026-01-09",
         "citation_url": "https://www.sec.gov/b.htm"},
        {"company": "Merit Medical Systems", "target": "View Point", "event_date": "2026-04-01"},
        {"company": "Merit Medical Systems", "target": "View Point Medical", "event_date": "2026-04-01"},
        {"company": "iRhythm Holdings", "target": "Vital Connect", "event_date": "2026-10-05"},
    ]
    cleaned = bb._clean(rows)
    targets = [(r["company"], r["target"]) for r in cleaned]
    assert len(cleaned) == 3, targets
    assert ("Haemonetics", "Vivasure") not in targets or ("Haemonetics", "Vivasure Medical Limited") not in targets
    assert [c for c, _ in targets].count("Haemonetics") == 1, targets
    assert [c for c, _ in targets].count("Merit Medical Systems") == 1, targets
    assert all("product rights" not in t and "real property" not in t for _, t in targets), targets


def test_clean_keeps_both_rows_when_the_same_deal_has_two_filing_dates():
    """写入侧不能把第二个日期并掉：差 >60 天的那条日期就再也匹配不上（iRhythm 08-05 / 10-05 正好 61 天）。"""
    rows = [
        {"company": "iRhythm Holdings", "target": "Vital Connect", "event_date": "2026-08-05",
         "citation_url": "https://www.sec.gov/a.htm"},
        {"company": "iRhythm Holdings", "target": "Vital Connect", "event_date": "2026-10-05",
         "citation_url": "https://www.sec.gov/b.htm"},
    ]
    cleaned = bb._clean(rows)
    assert len(cleaned) == 2, cleaned
    assert sorted(r["event_date"] for r in cleaned) == ["2026-08-05", "2026-10-05"], cleaned


def test_clean_keeps_the_row_with_a_date_and_an_htm_source():
    rows = [
        {"company": "Haemonetics", "target": "Vivasure", "event_date": "",
         "citation_url": "https://www.sec.gov/a.txt"},
        {"company": "Haemonetics", "target": "Vivasure Medical Limited", "event_date": "2026-01-09",
         "citation_url": "https://www.sec.gov/b.htm"},
    ]
    kept = bb._clean(rows)
    assert len(kept) == 1, kept
    assert kept[0]["target"] == "Vivasure Medical Limited", kept
    assert kept[0]["event_date"] == "2026-01-09", kept


# --- 读入一侧：baseline_audit ----------------------------------------------

def test_the_two_spellings_count_as_one_deal_not_two(tmp_path, capsys):
    """短写法匹配不上事件时，不能把同一笔交易报成「发现 1 + 漏报 1」，分母也不能是 2。"""
    rows = [
        {"company": "Haemonetics", "target": "Vivasure", "event_date": "2026-01-09", "split": "holdout"},
        {"company": "Haemonetics", "target": "Vivasure Medical Limited", "event_date": "2026-01-09",
         "split": "holdout"},
    ]
    events = [{"event_id": "e1", "event_date": "2026-01-09", "published": "2026-01-09T00:00:00+00:00",
               "detected": "2026-01-09T03:00:00+00:00", "acquirer": "Haemonetics",
               "target": "Vivasure Medical"}]
    out = _run(tmp_path, rows, events, capsys)

    assert "1/1" in out.replace(" ", ""), f"one deal must be one denominator slot:\n{out}"
    assert "100.0%" in out, out
    assert "1/2" not in out.replace(" ", ""), f"the two spellings were counted as two deals:\n{out}"
    assert "漏报" not in out.split("发现率")[1].split("同一笔交易")[0], (
        f"the short spelling was reported as our miss:\n{out}")
    assert "同一笔交易的两种写法 1 组" in out, "the merge must be visible to a reader:\n" + out
    assert "Vivasure / Vivasure Medical Limited" in out, "both spellings are named, in file order:\n" + out


def test_a_merged_deal_that_is_missing_is_one_miss_not_two(tmp_path, capsys):
    rows = [
        {"company": "Merit Medical Systems", "target": "View Point", "event_date": "2026-04-01", "split": "holdout"},
        {"company": "Merit Medical Systems", "target": "View Point Medical", "event_date": "2026-04-01",
         "split": "holdout"},
    ]
    out = _run(tmp_path, rows, [], capsys)

    assert "0/1" in out.replace(" ", ""), out
    assert "0.0%" in out, out
    assert "漏报 1 条" in out, f"one deal is one miss:\n{out}"


def test_the_merged_deal_takes_the_earliest_first_detection_across_both_spellings(tmp_path, capsys):
    """两种写法各自命中一条事件时，取最早首见，不按行序。"""
    rows = [
        {"company": "Haemonetics", "target": "Vivasure", "event_date": "2026-01-09", "split": "holdout"},
        {"company": "Haemonetics", "target": "Vivasure Medical Limited", "event_date": "2026-01-09",
         "split": "holdout"},
    ]
    events = [
        {"event_id": "e_late", "event_date": "2026-01-09", "published": "2026-01-09T00:00:00+00:00",
         "detected": "2026-01-12T00:00:00+00:00", "acquirer": "Haemonetics", "target": "Vivasure"},
        {"event_id": "e_early", "event_date": "2026-01-09", "published": "2026-01-09T00:00:00+00:00",
         "detected": "2026-01-09T02:00:00+00:00", "acquirer": "Haemonetics", "target": "Vivasure Medical Limited"},
    ]
    out = _run(tmp_path, rows, events, capsys)

    assert "中位 2.0 小时" in out, f"the earliest first_detected_at must win:\n{out}"
    assert "1/1" in out.replace(" ", ""), out
    assert "2 条匹配事件" in out, "both candidate events must be named so a reader can check:\n" + out


def test_fragments_are_not_in_the_denominator_and_not_reported_as_misses(tmp_path, capsys):
    rows = [
        {"company": "Haemonetics", "target": "Advanced Cooling Therapy", "event_date": "2024-03-05",
         "split": "holdout"},
        {"company": "Integra LifeSciences", "target": "the product rights", "event_date": "2024-10-02",
         "split": "holdout"},
        {"company": "Integra LifeSciences", "target": "all", "event_date": "2026-10-05", "split": "holdout"},
    ]
    out = _run(tmp_path, rows, [], capsys)

    assert "0/1" in out.replace(" ", ""), f"the fragments shrank the denominator:\n{out}"
    assert "0/3" not in out.replace(" ", ""), out
    assert "基准不完整 2 条" in out, out
    assert out.count("基准条目标的不像公司名") == 2, out
    assert "漏报 1 条" in out, f"only the real deal is our miss:\n{out}"


# --- 标的名修剪：clean_target_name ----------------------------------------

def test_clean_strips_leading_qualifiers_and_trailing_clauses():
    assert bt.clean_target_name(
        "privately held Cubicure GmbH for total purchase price of $10.0 million") == "Cubicure GmbH"
    assert bt.clean_target_name("AMF Medical under the terms") == "AMF Medical"
    assert bt.clean_target_name("Hillrom for a purchase price of $10.0 million") == "Hillrom"
    assert bt.clean_target_name("MediFox-Dan Investment GmbH and its subs") == "MediFox-Dan Investment GmbH"
    assert bt.clean_target_name("  AMF   Medical  ") == "AMF Medical"


def test_clean_returns_empty_for_time_phrases_and_sentence_fragments():
    for phrase in ("in September 2020", "on January 1", "September 2020", "by the Company",
                   "from the NuVasive Merger", "the product rights", "by a third party", "", None):
        cleaned = bt.clean_target_name(phrase)
        assert cleaned == "" or bt.names_a_company(cleaned) is False, (phrase, cleaned)


def test_clean_does_not_touch_a_real_name_that_starts_with_an_uppercase_preposition():
    assert bt.clean_target_name("In Vivo Therapeutics") == "In Vivo Therapeutics"
    assert bt.clean_target_name("The Cooper Companies") == "The Cooper Companies"
    assert bt.clean_target_name("Advanced Cooling Therapy") == "Advanced Cooling Therapy"


def test_build_clean_trims_the_target_and_drops_time_phrases():
    rows = [
        {"company": "Baxter International", "target": "privately held Cubicure GmbH for total purchase price of $10",
         "event_date": "2024-01-08"},
        {"company": "Teleflex", "target": "in September 2020", "event_date": "2020-09-01"},
        {"company": "Teleflex", "target": "Hillrom for a purchase price of $10.0 million", "event_date": "2021-02-01"},
    ]
    cleaned = bb._clean(rows)
    assert {(r["company"], r["target"]) for r in cleaned} == {
        ("Baxter International", "Cubicure GmbH"),
        ("Teleflex", "Hillrom"),
    }, cleaned
    assert len(cleaned) == 2, cleaned


def test_the_audit_cleans_the_target_on_read(tmp_path, capsys):
    """旧文件里留着 `privately held …` 的行，读入后按修剪过的名字匹配并显示，不是永远漏报。"""
    rows = [{"company": "iRhythm Holdings", "target": "privately held Vital Connect", "event_date": "2026-10-05",
             "split": "holdout"}]
    events = [{"event_id": "e1", "event_date": "2026-10-05", "published": "2026-10-05T00:00:00+00:00",
               "detected": "2026-10-05T03:00:00+00:00", "acquirer": "iRhythm Holdings",
               "target": "Vital Connect"}]
    out = _run(tmp_path, rows, events, capsys)
    assert "1/1" in out.replace(" ", ""), out
    assert "100.0%" in out, out


# --- 判不了的两笔：同一收购方、同一窗口、不同标的名 -------------------------

def test_ambiguous_deals_are_paired_by_acquirer_and_window_only():
    deals = [
        [{"company": "Haemonetics", "target": "Advanced Cooling Therapy", "event_date": "2024-03-05"}],
        [{"company": "Haemonetics", "target": "Attune Medical", "event_date": "2024-03-05"}],
        [{"company": "Haemonetics", "target": "Vivasure Medical", "event_date": "2025-08-01"}],
    ]
    clusters = bt.ambiguous_deals(deals)
    assert len(clusters) == 1, clusters
    assert sorted(group[0]["target"] for group in clusters[0]) == ["Advanced Cooling Therapy", "Attune Medical"]


def test_ambiguous_deals_do_not_guess_when_a_date_is_missing():
    deals = [
        [{"company": "Haemonetics", "target": "Advanced Cooling Therapy", "event_date": ""}],
        [{"company": "Haemonetics", "target": "Attune Medical", "event_date": "2024-03-05"}],
    ]
    assert bt.ambiguous_deals(deals) == []


def test_undecidable_deals_stay_out_of_the_denominator_and_are_named(tmp_path, capsys):
    """Haemonetics 2024-03-05 的两个标的名：机器判不了是同一笔（改名）还是两笔，不进分母。"""
    rows = [
        {"company": "Haemonetics", "target": "Advanced Cooling Therapy", "event_date": "2024-03-05",
         "split": "holdout"},
        {"company": "Haemonetics", "target": "Attune Medical", "event_date": "2024-03-05", "split": "holdout"},
        {"company": "iRhythm Holdings", "target": "Vital Connect", "event_date": "2026-10-05", "split": "holdout"},
    ]
    events = [{"event_id": "e1", "event_date": "2026-10-05", "published": "2026-10-05T00:00:00+00:00",
               "detected": "2026-10-05T03:00:00+00:00", "acquirer": "iRhythm Holdings",
               "target": "Vital Connect"}]
    out = _run(tmp_path, rows, events, capsys)

    assert "1/1" in out.replace(" ", ""), f"the undecidable pair must not be in the denominator:\n{out}"
    assert "1/3" not in out.replace(" ", ""), out
    assert "100.0%" in out, out
    assert "判不了的交易 2 笔" in out, out
    assert "Advanced Cooling Therapy" in out and "Attune Medical" in out, (
        f"both spellings must be named so a human can decide:\n{out}")
    assert out.split("发现率")[1].split("判不了")[0].count("漏报") == 0, (
        f"an undecidable deal is not our miss:\n{out}")


def test_two_real_deals_far_apart_in_time_both_stay_in_the_denominator(tmp_path, capsys):
    rows = [
        {"company": "Merit Medical Systems", "target": "View Point", "event_date": "2025-12-01", "split": "holdout"},
        {"company": "Merit Medical Systems", "target": "View Point Medical", "event_date": "2026-04-01",
         "split": "holdout"},
    ]
    out = _run(tmp_path, rows, [], capsys)
    assert "0/2" in out.replace(" ", ""), out
    assert "判不了" not in out, out


# --- 判据只写一份 -----------------------------------------------------------

def test_the_rule_is_imported_by_both_sides_not_copied():
    audit = (TOOLS / "baseline_audit.py").read_text(encoding="utf-8")
    build = (TOOLS / "build_baseline.py").read_text(encoding="utf-8")
    for text, name, symbols in (
        (audit, "baseline_audit", ("ambiguous_deals", "clean_target_name", "matches_target", "names_a_company",
                                    "same_deal_rows", "target_key")),
        (build, "build_baseline", ("clean_target_name", "names_a_company", "same_deal_rows")),
    ):
        imported = text.split("from baseline_targets import", 1)
        assert len(imported) == 2, f"{name} must import the shared rule, not keep a second copy"
        head = imported[1].split(")", 1)[0]
        for symbol in symbols:
            assert symbol in head, f"{name} must import {symbol} from baseline_targets"
    assert "LEADING_FUNCTION_WORDS" not in audit and "LEADING_FUNCTION_WORDS" not in build, (
        "the word list must live in baseline_targets only")
    assert "def clean_target_name" not in audit and "def clean_target_name" not in build, (
        "the cleaner must live in baseline_targets only")
    assert ba.names_a_company is bt.names_a_company
    assert ba.same_deal_rows is bt.same_deal_rows
    assert ba.ambiguous_deals is bt.ambiguous_deals
    assert ba.clean_target_name is bt.clean_target_name
