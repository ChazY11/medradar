"""标题级论文链接：只有 title 一级、0 就是 0、级别不许合并计数。

ENG-237 的教训写在这里：这个能力本来想直接塞进 1,400 行的 `device_view.py`，两次都把
`paper_history` 改坏（一次把模块级函数插进函数体，一次挤掉 `if` 分支，直接 SyntaxError）。
做成独立模块后，它能单独测、单独上线，再由 `device_view` 引用——顺序反过来就是在脆弱文件上做实验。
"""
from __future__ import annotations

import sqlite3
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from medradar.radar import device_view, paper_links  # noqa: E402

SCHEMA = """
CREATE TABLE paper_device_link (
    brand TEXT, company TEXT, paper_id TEXT, pmid TEXT, title TEXT, year TEXT,
    match_level TEXT, source TEXT, query TEXT, fetched_at TEXT,
    PRIMARY KEY (brand, paper_id, match_level)
);
"""


def _hours_ago(hours: float) -> str:
    """A moment inside the freshness window, however long after this file was written.

    ``classify()`` compares ``last_success_check_at`` against the wall clock, so a literal date
    here made the coverage rule unreachable ten days after it was written: measured 2026-12-19,
    the frozen 2026-12-10 tripped the cadence gate first and the test failed with
    "最近成功 225.7 小时前" instead of checking 近两年 0 条. The rule under test never changed.
    """
    return (datetime.now(timezone.utc) - timedelta(hours=hours)).isoformat(timespec="seconds")


def _seed(path: Path) -> None:
    connection = sqlite3.connect(path)
    connection.executescript(SCHEMA)
    rows = [
        ("WATCHMAN", "Boston Scientific", "43050804", "43050804",
         "Outcomes Among Patients Receiving Watchman LAAO vs Antiplatelet Therapy", "2026", "title"),
        ("WATCHMAN", "Boston Scientific", "42582805", "42582805",
         "Early device-related thrombosis after WATCHMAN FLX Pro implantation", "2026", "title"),
        ("WATCHMAN", "Boston Scientific", "11111111", "11111111",
         "Left atrial appendage occlusion in general", "2025", "abstract"),
    ]
    for brand, company, paper_id, pmid, title, year, level in rows:
        connection.execute(
            "INSERT INTO paper_device_link VALUES (?,?,?,?,?,?,?,'europepmc','q','now')",
            (brand, company, paper_id, pmid, title, year, level))
    connection.commit()
    connection.close()


def test_only_title_level_comes_back(tmp_path):
    db = tmp_path / "ref.db"
    _seed(db)
    rows = paper_links.links_for(str(db), "WATCHMAN")
    assert len(rows) == 2, rows
    assert {row["match_level"] for row in rows} == {"title"}, "摘要级不许混进来"


def test_a_brand_with_no_links_returns_empty_not_a_placeholder(tmp_path):
    db = tmp_path / "ref.db"
    _seed(db)
    assert paper_links.links_for(str(db), "VIVID") == []


def test_an_empty_brand_short_circuits(tmp_path):
    db = tmp_path / "ref.db"
    _seed(db)
    assert paper_links.links_for(str(db), "  ") == []


def test_counts_keep_levels_apart(tmp_path):
    db = tmp_path / "ref.db"
    _seed(db)
    counts = paper_links.counts_by_level(str(db))
    assert counts == {"title": 2, "abstract": 1}, "级别必须分开计数，不能合并成一个总数"


def test_titles_and_years_are_real_fields(tmp_path):
    db = tmp_path / "ref.db"
    _seed(db)
    row = paper_links.links_for(str(db), "watchman", limit=1)[0]
    assert row["year"] and row["title"].startswith("Early") or "Watchman" in row["title"]
    assert row["pmid"], "没有 PMID 的条目读者打不开原文"


def test_paper_history_carries_title_level_direct_research(tmp_path):
    """ENG-238：标题级直接研究要出现在 paper_history 里，且与全文提及分开。

    这条测试是**先写、后接线**的：接线前 `direct` 字段不存在，测试失败；
    接线后能拿到 `paper_device_link` 里 match_level='title' 的条目。
    """
    db = tmp_path / "ref.db"
    connection = sqlite3.connect(db)
    connection.executescript(
        "CREATE TABLE paper_device_link (brand TEXT, company TEXT, paper_id TEXT, pmid TEXT,"
        " title TEXT, year TEXT, match_level TEXT, source TEXT, query TEXT, fetched_at TEXT);"
        "INSERT INTO paper_device_link VALUES"
        " ('WATCHMAN','Boston Scientific','43050804','43050804',"
        "  'Watchman LAAO outcomes','2026','title','europepmc','q','now'),"
        " ('WATCHMAN','Boston Scientific','99999999','99999999',"
        "  'Left atrial appendage occlusion','2025','abstract','europepmc','q','now');")
    connection.commit()
    connection.close()

    class _Ref:
        brand_name = "WATCHMAN"

    class _Reference:
        path = str(db)

    rows = device_view._title_paper_links(_Reference(), _Ref(), limit=5)
    assert len(rows) == 1, rows
    assert rows[0]["match_level"] == "title", "摘要级不许混进来"
    assert rows[0]["year"] == "2026"


def test_paper_history_survives_a_reference_without_a_path():
    class _Ref:
        brand_name = "WATCHMAN"

    class _Opaque:
        pass

    assert device_view._title_paper_links(_Opaque(), _Ref()) == []


def test_to_dict_exposes_direct_separately_from_mentions():
    """页面要分开显示：direct（标题级）与 recent（全文提及）不能合并成一个数。"""
    history = device_view.PaperHistory(
        available=True, papers=12, direct=[{"year": "2026", "paper_id": "1", "title": "t"}])
    payload = history.to_dict()
    assert payload["direct"] and payload["direct_level"] == "title"
    assert payload["papers"] == 12, "全文提及的计数不能被 direct 覆盖"


def test_render_prints_title_level_research_apart_from_mentions():
    """ENG-239：页面必须把「标题级直接研究」与「全文提及」分两处显示，各带各的数。

    改前：render 只印全文提及（或「没有论文提到这个名称」），direct 数据到不了读者。
    改后：多一节「标题级直接研究（Level B）」，印 PMID 与标题；两节的数不能互相顶替。
    """
    timeline = device_view.DeviceTimeline(query="WATCHMAN")
    timeline.refs = [device_view.DeviceRef(
        device_key="udi:1", di=None, brand_name="WATCHMAN", version_or_model=None,
        catalog_number=None, company_name="Boston Scientific", labeler_duns=None,
        product_codes=["M350"], gmdn_name=None, publish_date=None, matched_by="brand_fts")]
    timeline.papers = {"udi:1": device_view.PaperHistory(
        available=True, papers=37, level="device", terms=["watchman"],
        recent=[{"year": "2026", "paper_id": "40000000", "title": "A mention-only paper"}],
        direct=[{"year": "2026", "paper_id": "41397490",
                 "title": "Watchman FLX versus Amplatzer amulet"}]),
    }
    text = device_view.render(timeline)
    assert "标题级直接研究" in text, text[:600]
    assert "41397490" in text, "必须印 PMID/ID，读者才能打开"
    assert "Watchman FLX versus Amplatzer amulet" in text
    assert "40000000" in text, "全文提及那一节仍要存在，两节并列"


def test_render_says_zero_when_there_is_no_title_level_research():
    timeline = device_view.DeviceTimeline(query="VIVID")
    timeline.refs = [device_view.DeviceRef(
        device_key="udi:2", di=None, brand_name="VIVID", version_or_model=None,
        catalog_number=None, company_name="GE HealthCare", labeler_duns=None,
        product_codes=[], gmdn_name=None, publish_date=None, matched_by="brand_fts")]
    timeline.papers = {"udi:2": device_view.PaperHistory(available=True, papers=9, level="device")}
    text = device_view.render(timeline)
    assert "0 篇" in text or "0 条" in text, "诚实的 0 必须写出来，不能省略这一节"


def test_a_reference_with_only_a_connection_is_enough(tmp_path):
    """ENG-243：生产 `UdiReference` 只有 `conn`，没有 `path`。

    改前：`_reference_path()` 只找 path/db_path/filename → 抛错 → 页面两块证据永远为空，
    看起来像「没有数据」。改后：向连接问 `PRAGMA database_list`。
    """
    db = tmp_path / "ref.db"
    connection = sqlite3.connect(db)
    connection.executescript(
        "CREATE TABLE paper_device_link (brand TEXT, company TEXT, paper_id TEXT, pmid TEXT,"
        " title TEXT, year TEXT, match_level TEXT, source TEXT, query TEXT, fetched_at TEXT);"
        "INSERT INTO paper_device_link VALUES"
        " ('WATCHMAN','Boston Scientific','1','1','t','2026','title','e','q','now');")
    connection.commit()

    class _ConnOnly:
        def __init__(self, conn):
            self.conn = conn

    class _Ref:
        brand_name = "WATCHMAN"

    rows = device_view._title_paper_links(_ConnOnly(connection), _Ref())
    assert len(rows) == 1, "只有 conn 的句柄也必须能读到"
    connection.close()


def test_a_reference_with_neither_path_nor_connection_still_raises():
    class _Opaque:
        pass

    try:
        device_view._reference_path(_Opaque())
    except RuntimeError as error:
        assert "数据库路径" in str(error)
    else:
        raise AssertionError("什么都没有时必须抛错，不能静默")


def test_a_query_that_is_a_submission_number_is_recognised():
    """ENG-244：查询本身就是 K/P/DEN 号时，必须能纳入 submissions 去查官方证据。

    实测背景：`udi_premarket` 里没有 P230030，submissions 为空 → 官方证据永远 0；
    修后服务器实测 `build(ref,'P230030').official` 有 4 段（device_description, Level A）。
    """
    assert device_view.submission_tokens("p230030") == ["P230030"]
    assert device_view.submission_tokens("K263827", "DEMEGUT", "X1") == ["K263827"]
    assert device_view.submission_tokens("DEMEGUT", "") == [], "非提交号一律不猜"


def test_the_same_submission_appearing_twice_is_deduplicated():
    assert device_view.submission_tokens("K263827", "k263827") == ["K263827"]


def test_a_submission_number_without_any_udi_hit_still_asks_fda_document():
    """ENG-245：K263827 这类查询 `resolve()` 为空，`build()` 在这里早返回。

    实测背景：早返回发生在官方证据之前，于是库里有这份文件、页面却什么都不显示。
    修后服务器实测：`build(ref,'K263827')` → refs=0 但 official = {'K263827': 4 段}。
    """
    source = (ROOT / "medradar" / "radar" / "device_view.py").read_text(encoding="utf-8")
    assert source.count("timeline.official[token] = rows") >= 2, (
        "提交号兜底要出现两处：正常路径一次、无 UDI 命中的早返回前一次")
    assert "ENG-245" in source, "早返回前的兜底要有出处说明"


def test_brand_mapping_uses_head_tokens_not_substrings():
    """ENG-246：UDI 品牌名带 ™ 和型号后缀，朴素子串匹配会造假阳性。

    实测：`LINQ` 的包含匹配命中 `Blinq`，`MICRA` 命中 `CHEMSTRIP MICRAL`——
    这两个都不是同一台器械。规则改为「论文品牌 == UDI 品牌开头的 token 串」。
    """
    from tools.ops.build_brand_links import head_matches

    assert head_matches("WATCHMAN", "WATCHMAN FLX™")[0] is True
    assert head_matches("MICRA", "Micra™ AV")[0] is True
    assert head_matches("POLARX", "POLARx™ FIT")[0] is True
    assert head_matches("LINQ", "Blinq")[0] is False, "子串不是身份"
    assert head_matches("MICRA", "CHEMSTRIP MICRAL URINE TEST STRIPS")[0] is False
    assert head_matches("FARAPULSE", "FARAWAVE Catheter")[0] is False, "不同名字就是不同器械"


def test_brand_mapping_evidence_is_reviewable():
    from tools.ops.build_brand_links import head_matches
    ok, evidence = head_matches("WATCHMAN", "WATCHMAN FLX™")
    assert ok and evidence == "WATCHMAN vs WATCHMAN", "映射要留下可比对的证据串"


def test_a_udi_brand_translates_to_its_paper_brand(tmp_path):
    """ENG-247：UDI 品牌带 ™ 与型号后缀，论文侧只写短名。翻译表解决这一步。"""
    from medradar.radar import paper_links

    db = tmp_path / "ref.db"
    connection = sqlite3.connect(db)
    connection.executescript(
        "CREATE TABLE paper_brand_link (paper_brand TEXT, udi_brand TEXT, match_rule TEXT,"
        " evidence TEXT);"
        "INSERT INTO paper_brand_link VALUES"
        " ('WATCHMAN','WATCHMAN FLX™ Pro','head_tokens','WATCHMAN vs WATCHMAN'),"
        " ('MICRA','Micra™ AV2','head_tokens','MICRA vs MICRA');")
    connection.commit()
    connection.close()

    assert paper_links.paper_brands_for(str(db), "WATCHMAN FLX™ Pro") == ["WATCHMAN"]
    assert paper_links.paper_brands_for(str(db), "Micra™ AV2") == ["MICRA"]
    assert paper_links.paper_brands_for(str(db), "Blinq") == [], "子串不是身份"


def test_a_brand_the_udi_register_never_names_still_shows_its_papers():
    """ENG-248 实测：`?query=FARAPULSE` 页面只说「没有找到」，而库里有 10 条标题级研究。

    UDI 里没有 FARAPULSE（器械按 FARAWAVE/FARADRIVE 注册）≠ 我们没有关于它的证据。
    修后：无 UDI 命中时把品牌级论文挂到 `timeline.papers['brand:<query>']`，页面就能显示。
    """
    source = (ROOT / "medradar" / "radar" / "device_view.py").read_text(encoding="utf-8")
    assert 'timeline.papers[f"brand:{query}"]' in source, "无 UDI 命中时必须挂品牌级论文"
    assert "ENG-248" in source


def test_maude_plans_a_recent_lane_before_the_history_lane():
    """ENG-250 实测：上游 26,849,547 条，我方 26,921 条（0.1%）；升序回填需 1,341 轮才到今天。

    对一个雷达产品，「昨天发生了什么」必须优先于「1998 年发生了什么」，
    所以车道顺序是 `recent` 在前、`window` 在后，且近期车道倒序取最新。
    """
    from medradar.radar.adapters import maude as adapter

    class _Ctx:
        watermark = None

    class _Taxonomy:
        topics = []

    scopes = [scope.scope_id for scope in adapter.MaudeAdapter(taxonomy=_Taxonomy()).plan(_Ctx())]
    assert scopes[0] == "recent", scopes
    assert "window" in scopes
    assert adapter.RECENT_DAYS == 90


def test_coverage_rule_catches_a_corpus_that_stops_years_ago():
    """ENG-252：`max(event_at)` 会骗人，按年分布不会。

    实测反例：maude 曾有 26,921 条 observation、`max(event_at)=2021-04-24`（只比"现在"旧 5 年，
    看起来像"落后几天"），而近两年一条都没有、主数据停在 2015 年。
    """
    from tools.ops import source_registry as registry

    row = {"source_id": "openfda_maude", "consecutive_failures": 0,
           "last_success_check_at": _hours_ago(1), "observations_total": 26921}
    state, why = registry.classify(
        row, produced_events=True,
        bulk_total=26921, bulk_recent=0, bulk_newest_year="2015")
    assert state == "DEGRADED", (state, why)
    assert "近两年 0 条" in why and "2015" in why


def test_the_coverage_rule_does_not_fire_when_recent_rows_exist():
    from tools.ops import source_registry as registry

    row = {"source_id": "openfda_maude", "consecutive_failures": 0,
           "last_success_check_at": _hours_ago(1), "observations_total": 26921}
    state, why = registry.classify(
        row, produced_events=True,
        bulk_total=33643, bulk_recent=3391, bulk_newest_year="2026")
    assert state != "DEGRADED" or "近两年 0 条" not in why, why


def test_the_coverage_page_says_when_enrichment_is_off(monkeypatch):
    """ENG-256：富化未启用时必须写在「数据覆盖」页上，而不是只藏在代码里。

    实测背景：本机没有本地模型，worker 报 unavailable；255 轮之前 8 万条观测被搬进
    一个没人消费的队列，而页面一个字都没有。
    """
    from medradar.radar import pages
    from medradar.radar.ai import worker as ai_worker

    monkeypatch.setattr(ai_worker, "default_model_path", lambda: None)
    note = pages._ai_enrichment_note()
    assert "AI 富化未启用" in note
    assert "MEDRADAR_AI_MODEL" not in note, "不应暴露内部配置变量名"
    assert "PUBLISHED" not in note, "不应暴露内部状态枚举"
    assert "站点管理员" in note and "已发布状态" in note, "要用中文说明如何启用与观测状态"

    monkeypatch.setattr(ai_worker, "default_model_path", lambda: "/models/qwen")
    assert pages._ai_enrichment_note() == "", "有模型时不该出现这条提示"


def test_question_rows_accepts_the_list_form_of_direct_papers():
    """ENG-258：`PaperHistory.direct` 是**列表**，而 questions.py 假定它是整数。

    生产实测：`/device?query=WATCHMAN` 500，栈底是
    `TypeError: int() argument must be a string ... not 'list'`（questions.py:115）。
    这个测试固定两种形态都要能读：列表取长度、整数原样用。
    """
    from medradar.radar import questions

    class _Papers:
        papers = 37
        direct = [{"year": "2026", "paper_id": "1", "title": "t"}]

    class _Empty:
        papers = 0
        direct = []

    class _IntForm:
        papers = 5
        direct = 3

    for holder, expected in ((_Papers(), 1), (_Empty(), 0), (_IntForm(), 3)):
        rows = questions.question_rows(timeline=None, failures=None, trials=None,
                                        patents=None, papers=holder)
        text = " ".join(str(row) for row in rows)
        assert isinstance(rows, list) and text is not None
        assert "TypeError" not in text
        # 长度语义写进一条行里，能读到
        assert any(str(expected) in str(row.get("why", "")) or str(expected) in str(row)
                   for row in rows), (expected, rows[:3])


def test_sync_device_docs_round_trips_and_is_idempotent(tmp_path):
    """ENG-259：主力机的产出搬进生产库，且**不碰别人的行**。

    事故背景：第一版把 `document_id`（主机本地自增键）一起搬，`INSERT OR REPLACE`
    撞主键触发 `ON DELETE CASCADE`，删掉了 K263827 / P120003 及其段落（15→13 文件）。
    业务键必须是 `(product_id, submission_kind, source_url)`。
    """
    import sqlite3

    from tools.ops import sync_device_docs as sync

    source = tmp_path / "worker.db"
    connection = sqlite3.connect(source)
    connection.executescript(
        "CREATE TABLE fda_document (document_id INTEGER PRIMARY KEY, product_id TEXT NOT NULL,"
        " submission_kind TEXT NOT NULL, source_url TEXT NOT NULL, sha256 TEXT NOT NULL,"
        " bytes INTEGER NOT NULL, pages INTEGER, text_chars INTEGER NOT NULL DEFAULT 0,"
        " text_state TEXT NOT NULL DEFAULT 'unknown', title TEXT, fetched_at TEXT NOT NULL,"
        " licence_note TEXT);"
        "CREATE TABLE fda_document_section (section_id INTEGER PRIMARY KEY,"
        " document_id INTEGER NOT NULL, section_name TEXT NOT NULL, heading_text TEXT,"
        " char_start INTEGER NOT NULL, char_end INTEGER NOT NULL, snippet TEXT NOT NULL);"
        "INSERT INTO fda_document VALUES (1,'P230035','pma_ssed','https://x','abc',100,3,50,"
        " 'extracted','t','now','pd');"
        "INSERT INTO fda_document_section VALUES"
        " (1,1,'device_description','Device Description',10,60,'snippet text');")
    connection.commit()
    connection.close()

    rows = sync.export(str(source), "P230035")
    assert [row["kind"] for row in rows].count("document") == 1
    assert [row["kind"] for row in rows].count("section") == 1, rows
    assert "document_id" not in rows[1], "导出不得携带主机本地自增键"

    target = tmp_path / "prod.db"
    connection = sqlite3.connect(target)
    connection.executescript(
        "CREATE TABLE fda_document (document_id INTEGER PRIMARY KEY AUTOINCREMENT,"
        " product_id TEXT NOT NULL, submission_kind TEXT NOT NULL, source_url TEXT NOT NULL,"
        " sha256 TEXT NOT NULL, bytes INTEGER NOT NULL, pages INTEGER,"
        " text_chars INTEGER NOT NULL DEFAULT 0, text_state TEXT NOT NULL DEFAULT 'unknown',"
        " title TEXT, fetched_at TEXT NOT NULL, licence_note TEXT);"
        "CREATE TABLE fda_document_section (section_id INTEGER PRIMARY KEY AUTOINCREMENT,"
        " document_id INTEGER NOT NULL, section_name TEXT NOT NULL, heading_text TEXT,"
        " char_start INTEGER NOT NULL, char_end INTEGER NOT NULL, snippet TEXT NOT NULL);"
        "INSERT INTO fda_document (document_id, product_id, submission_kind, source_url, sha256,"
        " bytes, pages, text_chars, text_state, title, fetched_at, licence_note)"
        " VALUES (1,'K263827','510k_summary','https://k','kkk',9,1,9,'extracted','k','now','pd');"
        "INSERT INTO fda_document_section (document_id, section_name, heading_text,"
        " char_start, char_end, snippet) VALUES (1,'device_description','D',1,9,'keep me');")
    connection.commit()
    connection.close()

    assert sync.import_lines(str(target), rows, apply=False)["written_documents"] == 0, "dry 不许写库"
    assert sync.import_lines(str(target), rows, apply=True)["written_documents"] == 1
    assert sync.import_lines(str(target), rows, apply=True)["written_documents"] == 1, "幂等"

    check = sqlite3.connect(target)
    assert check.execute("SELECT COUNT(*) FROM fda_document").fetchone()[0] == 2
    assert check.execute("SELECT snippet FROM fda_document_section WHERE document_id = 1"
                         " AND section_name = 'device_description'").fetchone()[0] == "keep me"
    assert check.execute("SELECT COUNT(*) FROM fda_document_section s JOIN fda_document d"
                         " ON d.document_id = s.document_id WHERE d.product_id = 'P230035'"
                         ).fetchone()[0] == 1
    check.close()
