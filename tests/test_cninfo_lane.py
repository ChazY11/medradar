"""第 174 轮：A 网络里第一条中国来源（巨潮）。

A 网络此前只有 `sec_edgar`（美国）与 `hkex_news`（香港）。**中国 A 股的器械公司完全看不见**——
而中国是全球第二大器械市场，510(k) 里频繁出现的安徽、杭州、苏州厂商，在本国公告了什么，我们一无所知。

实测 2026-12-09（`tc`）：

    POST http://www.cninfo.com.cn/new/hisAnnouncement/query
    全站 9 天窗口 12,057 条公告；searchkey=医疗器械 2.5 个月 391 条
    60 天窗口入库 31 条器械公告 · live 5 · 台账 OPERATIONAL 31 观测 · 31 事件
    真实样本：688410 山外山取得医疗器械变更注册文件 · 300869 康泰医学注册证变更
             688298 东方生物获得医疗器械注册证 · 688289 圣湘生物 · 688656 浩欧博

两条必须守住的规矩
------------------
1. **`searchkey` 是全站全文检索，不是行业过滤**：`searchkey=医疗器械` 会带回「云南神农农业产业集团」这类
   只是标题里出现该词的农业公司。所以标题里必须真的出现器械词才收。
2. **公告时间是交易所披露时间**（epoch 毫秒），是真实发布时间，所以这条车道能算延迟。
"""

from pathlib import Path

import pytest


def test_a_non_device_announcement_is_rejected():
    from medradar.intelligence.events.cninfo import is_device_announcement

    assert is_device_announcement("关于公司医疗器械注册证变更的公告") is True
    assert is_device_announcement("关于自愿披露全资子公司取得医疗器械变更注册（备案）文件的公告") is True
    # 实测里真的出现过：农业公司只是集团名里带「医疗器械」相关的字，标题里没有器械词
    assert is_device_announcement("2026年11月养殖业务主要经营数据公告") is False
    assert is_device_announcement("关于对外投资设立子公司的公告") is False


def test_the_event_type_comes_from_a_visible_word_list():
    from medradar.intelligence.events.cninfo import classify

    assert classify("关于公司医疗器械注册证变更的公告") == "regulatory_approval"
    assert classify("关于手术机器人获批上市的公告") == "product_launch"
    assert classify("关于签订战略合作协议的公告") == "corporate_change"


def test_the_highlighter_tags_are_stripped():
    from medradar.intelligence.events.cninfo import _clean_title

    assert _clean_title("取得<em>医疗器械</em>注册证") == "取得医疗器械注册证"


def test_the_lane_is_registered_and_scheduled():
    root = Path(__file__).resolve().parents[1]
    registry = (root / "tools" / "ops" / "source_registry.py").read_text(encoding="utf-8")
    script = (root / "deploy" / "intel" / "scan_events.sh").read_text(encoding="utf-8")
    # `NETWORKS` 住在 `medradar/radar/source_health.py`（运维工具反过来引用它，所以它是唯一来源）。
    # 本条断言原本读的是 `source_registry.py`，那里从来没有这个字典，于是它从写下那天起就必红——
    # 2026-12-19 实测：干净工作树上也失败。要求不变，只是改成读真正持有它的文件。
    health = (root / "medradar" / "radar" / "source_health.py").read_text(encoding="utf-8")

    assert '"cninfo_announcements"' in registry, "要进台账"
    assert '"A 商业与战略": ["sec_edgar", "hkex_news", "cninfo_announcements"]' in health, \
        "A 网络要包含这条中国来源"
    assert "scan_cninfo.py" in script, "要接进两小时扫描链"


def test_the_lane_paginates_and_queries_by_company_name():
    """第 175 轮：召回从 31 条提到 61 条（同 60 天窗口），靠两件事。

    1. **翻页**：巨潮单页上限 30 条，只取第 1 页会在长窗口里截断（实测 page=1/2/3 返回不同 id）。
    2. **按公司名检索**：`stock=` 参数在所有格式下都返回 0（300760,szse / szse_gem / sse,600000,shmb 全为 0），
       只能按公司名全文检索。种子名单里的公司**不做标题器械词过滤**——漏掉「关于获得Ⅲ类证」这类标题正是缺口。

    但"不做标题过滤"不等于"什么都收"：**公司在标题里必须出现**，否则全文检索会命中正文提到它的别家公告。
    """
    from pathlib import Path

    import sys

    root = Path(__file__).resolve().parents[1]
    module = (root / "medradar" / "intelligence" / "events" / "cninfo.py").read_text(encoding="utf-8")

    assert "page: int = 1" in module, "fetch 要能翻页"
    assert "def _events_any_title(" in module, "按公司名检索时不按器械词过滤"
    assert 'if name and name not in title:' in module, "但公司名必须出现在标题里"

    sys.path.insert(0, str(root))
    from medradar.intelligence.events.cninfo import SEED_COMPANIES

    assert len(SEED_COMPANIES) >= 20, f"种子名单太少（{len(SEED_COMPANIES)} 家）"
    assert "迈瑞医疗" in SEED_COMPANIES
    # 名单放在代码里（与 DEVICE_TOKENS 同类的词表），不放 config——放 config 要走数据清单，
    # 而 `check_licence --write-inventory` 在陈旧工作区上会删掉别的条目（实测）。
    assert not (root / "config" / "radar" / "cninfo_companies.json").exists()


def test_the_concurrency_limit_was_measured_not_guessed():
    """第 194 轮：cninfo 的并发上限是量出来的，不是拍脑袋。

    tc 实测（60 天窗口，同一份名单）

        并发 6   → 14.7 s · 61 事件
        并发 10  →  7.4 s · 61 事件      ← 最优点
        并发 16  →  9.3 s · 60 事件      ← 变慢，说明已在被节流

    同时量清了这 29 秒的构成：检索（12 个请求）4.6 s / 61 事件；公司名单（60 个请求）11.9 s / 33 事件，
    **而两者合计只有 60 事件——这个窗口里公司名单没有带来净新增**。所以真正的余量在"公司名单要不要每轮都跑"，
    而不是继续加并发。
    """
    from pathlib import Path

    text = (Path(__file__).resolve().parents[1] / "medradar" / "intelligence" / "events"
            / "cninfo.py").read_text(encoding="utf-8")

    assert "workers: int = 10" in text, "默认并发应为实测最优值 10"
    assert "并发 16 → 9.3 s" in text, "测量结论要写在代码旁，否则下一个人会重新拍一个数"
    assert "不重试" in text, "节流下不重试是刻意的，不是遗漏"


# ---------------------------------------------------------------------------
# 2026-12-19：巨潮「读不到」不能冒充「看过了，没有公告」
#
# `cninfo.collect()` 的 `except` 吞掉每一个请求的错误；全部请求都失败时它返回空列表，
# 与「今天真的没有器械公告」长得一模一样。旧 `scan_cninfo.py` 无条件 `note_source_success`，
# 于是巨潮限流（第 174 轮见过 429）或整站 500 会被记成
# `consecutive_failures=0、last_success_check_at=此刻、found=0` 的健康运行——DATA_STRATEGY §2c
# 点名的静默零条。下面四件事必须钉住：分母、失败留痕、全失败不退成功、部分失败不宣称成功。
# ---------------------------------------------------------------------------

import importlib.util  # noqa: E402
import sqlite3  # noqa: E402
import sys  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
CNINFO_SCANNER = ROOT / "tools" / "ops" / "scan_cninfo.py"


def _load_cninfo_scanner():
    """按文件路径加载 `tools/ops/scan_cninfo.py`（它 `import version_row`，同目录要在 sys.path 里）。"""
    ops = str(CNINFO_SCANNER.parent)
    if ops not in sys.path:
        sys.path.insert(0, ops)
    spec = importlib.util.spec_from_file_location("scan_cninfo_under_test", CNINFO_SCANNER)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def _cninfo_event(title: str = "迈瑞医疗（300760）：关于取得医疗器械注册证的公告"):
    from medradar.intelligence.events.schema import Entity, Event, Evidence

    return Event(
        event_type="regulatory_approval",
        title=title,
        summary="测试用",
        entities=[Entity(role="subject", name="迈瑞医疗"),
                  Entity(role="notice", name="1220000001")],
        evidence=[Evidence(url="http://static.cninfo.com.cn/finalpage/2026-12-18/1220000001.PDF",
                           source_type="cninfo", published_at="2026-12-18T08:00:00+00:00", quote=title)],
        event_date="2026-12-18",
        event_date_precision="day",
        source_published_at="2026-12-18T08:00:00+00:00",
        discovery_phase="live",
        status="completed",
        confidence=0.9,
        extra={"announcement_id": "1220000001"},
    )


def test_collect_reports_the_denominator_and_every_failed_request():
    """没有分母就区分不了「全部请求失败」与「部分失败」——0 条仍然说不清是哪一种。"""
    from medradar.intelligence.events import cninfo as cninfo_module

    def refuse(*args, **kwargs):
        raise OSError("HTTP Error 429: Too Many Requests")

    report: dict = {}
    events = cninfo_module.collect(days=14, limit=30, max_pages=1, workers=2,
                                   companies=[], poster=refuse, report=report)
    assert events == []
    assert report["requests"] == 4, "2 个栏目 × 2 个关键词 × 1 页 = 4 个请求，分母要写实数"
    assert len(report["failures"]) == 4, "每个失败都要留痕"
    assert all("429" in why for why in report["failures"].values())


def test_all_requests_failing_is_a_failure_not_a_zero_result_success(tmp_path, monkeypatch, capsys):
    module = _load_cninfo_scanner()

    def fake_collect(**kwargs):
        report = kwargs["report"]
        report["requests"] = 4
        report["failures"] = {
            "szse/医疗器械/p1": "HTTPError: HTTP Error 429: Too Many Requests",
            "sse/医疗器械/p1": "HTTPError: HTTP Error 429: Too Many Requests",
            "szse/医疗器械注册证/p1": "HTTPError: HTTP Error 429: Too Many Requests",
            "sse/医疗器械注册证/p1": "HTTPError: HTTP Error 429: Too Many Requests",
        }
        return []

    monkeypatch.setattr(module.cninfo, "collect", fake_collect)

    store = tmp_path / "radar.db"
    assert module.main(["--store", str(store), "--days", "14"]) == 1, \
        "全部请求都失败时必须非零退出，链上的 step 才会记 ok=false / FAILED+1"
    out = capsys.readouterr().out
    assert "记一次失败" in out
    assert "429" in out, "失败原因要打印出来，不能看起来像「没有公告」"

    with sqlite3.connect(store) as connection:
        state = connection.execute(
            "SELECT consecutive_failures, last_success_check_at, last_failure_message"
            " FROM source_state WHERE source_id = 'cninfo_announcements'").fetchone()
        failure_rows = connection.execute(
            "SELECT COUNT(*) FROM source_failure WHERE source = 'cninfo_announcements'").fetchone()[0]
        observations = connection.execute("SELECT COUNT(*) FROM observation").fetchone()[0]
    assert state is not None, "源必须已经登记，否则失败计数无处可记"
    assert state[0] == 1, "连续失败要 +1，否则健康页仍然显示 OK"
    assert state[1] is None, "读不到就不能写 last_success_check_at"
    assert "429" in (state[2] or ""), "失败原因要留在台账上"
    assert failure_rows == 1, "一次运行记一条失败，不能按请求数把连续失败吹成 4"
    assert observations == 0, "全部失败时不能写出看似正常的观测"


def test_a_healthy_run_with_no_device_announcements_is_still_a_success(tmp_path, monkeypatch):
    """站点读到了但标题都没命中（成功，0 条）≠ 站点读不到（失败）。"""
    module = _load_cninfo_scanner()

    def fake_collect(**kwargs):
        kwargs["report"]["requests"] = 4
        kwargs["report"]["failures"] = {}
        return []

    monkeypatch.setattr(module.cninfo, "collect", fake_collect)

    store = tmp_path / "radar.db"
    assert module.main(["--store", str(store), "--days", "14"]) == 0

    with sqlite3.connect(store) as connection:
        state = connection.execute(
            "SELECT consecutive_failures, last_success_check_at"
            " FROM source_state WHERE source_id = 'cninfo_announcements'").fetchone()
        failure_rows = connection.execute("SELECT COUNT(*) FROM source_failure").fetchone()[0]
    assert state is not None and state[0] == 0 and state[1], "读到了、只是没有命中，这是成功"
    assert failure_rows == 0


def test_a_partial_failure_still_stores_what_it_read_and_does_not_claim_full_success(tmp_path, monkeypatch):
    module = _load_cninfo_scanner()

    def fake_collect(**kwargs):
        kwargs["report"]["requests"] = 4
        kwargs["report"]["failures"] = {"sse/医疗器械/p1": "HTTPError: HTTP Error 500: Server Error"}
        return [_cninfo_event()]

    monkeypatch.setattr(module.cninfo, "collect", fake_collect)

    store = tmp_path / "radar.db"
    assert module.main(["--store", str(store), "--days", "14"]) == 0, "有请求读到了就照常入库"

    with sqlite3.connect(store) as connection:
        state = connection.execute(
            "SELECT consecutive_failures, last_success_check_at"
            " FROM source_state WHERE source_id = 'cninfo_announcements'").fetchone()
        observations = connection.execute(
            "SELECT COUNT(*) FROM observation WHERE source = 'cninfo_announcements'").fetchone()[0]
    assert observations == 1
    assert state is not None and state[0] == 1, "部分失败要留痕，不能被算成一次完整成功"
    assert state[1] is None, "部分失败不能把 last_success_check_at 写成本次"
