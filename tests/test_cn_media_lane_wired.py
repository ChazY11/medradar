"""2026-12-19：中文行业媒体（器械之家）解析器在，但**扫描链里没有一步调用它**。

第 1358 号合入后，`medradar/intelligence/events/cn_media.py` 能从 qixieke.com 首页取到 15 条中文标题、
判出 5 条事件（美敦力 CEO 加大并购 / 影像巨头中国区裁员 / 迈瑞最新回应 / 佗道医疗牵手南大 /
器械巨头总部裁员 304 人）——而 `radar.db` 里这条车道的事件数是 **0**，因为
`deploy/intel/scan_events.sh` 从头到尾没有 cn_media。

一个只在你手工 import 时才产出的解析器不是一条来源。这些测试钉住三件事：

1. 链里真的跑了它（而且要能被 `events_scan.jsonl` 记账，所以输出里要有 `去重后 N 条`）；
2. 它写的是**观测 + 事件两层**——台账按 observation 计数判定 OPERATIONAL，只写事件会让源看起来"没采到"；
3. 时间是诚实的：列表页没有时间，取不到正文日期就留空（精度 unknown），不拿今天顶上。
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "tools" / "ops" / "scan_cn_media.py"


def _load_scanner():
    """按文件路径加载 `tools/ops/scan_cn_media.py`（它 `import version_row`，所以要把同目录放进 sys.path）。"""
    ops = str(SCRIPT.parent)
    if ops not in sys.path:
        sys.path.insert(0, ops)
    spec = importlib.util.spec_from_file_location("scan_cn_media_under_test", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_the_chain_calls_the_chinese_media_lane():
    script = (ROOT / "deploy" / "intel" / "scan_events.sh").read_text(encoding="utf-8")
    assert "scan_cn_media.py" in script, "cn_media 没有被两小时扫描链调用，事件数会一直是 0"
    # 记账：`step` 从 `去重后 N 条` 或 `合计 N 命中` 里读 found，否则成功的一轮在账本里是 found=0。
    assert "去重后 {len(merged)} 条" in SCRIPT.read_text(encoding="utf-8")


def test_the_lane_is_registered_in_the_media_network():
    from medradar.radar.source_health import NETWORKS, networks_of

    assert networks_of("cn_media_qixieke") == ["B 媒体与长尾"], "这是 B 网络里第一条中文行业媒体"
    assert "cn_media_qixieke" in NETWORKS["B 媒体与长尾"]
    registry = (ROOT / "tools" / "ops" / "source_registry.py").read_text(encoding="utf-8")
    assert '"cn_media_qixieke": {' in registry, "要有实测证据，否则下一个人会以为是设想"


def _event(title: str, *, url: str, event_date: str | None, phase: str = "live"):
    from medradar.intelligence.events.schema import Entity, Event, Evidence

    return Event(
        event_type="acquisition",
        title=title,
        summary="测试用",
        entities=[Entity(role="subject", name="美敦力")],
        evidence=[Evidence(url=url, source_type="press", published_at=event_date, quote=title)],
        event_date=event_date,
        event_date_precision="day" if event_date else "unknown",
        source_published_at=event_date,
        discovery_phase=phase,
        status="completed",
        confidence=0.45,
    )


def test_a_scan_writes_both_observations_and_events_and_is_idempotent(tmp_path, monkeypatch, capsys):
    module = _load_scanner()
    events = [
        _event("美敦力CEO：加大并购", url="https://www.qixieke.com/detailPage.html?id=3786-142",
               event_date="2026-12-18"),
        # 抓不到正文日期的线索：日期留空，精度 unknown——绝不拿今天顶上
        _event("器械巨头，总部裁员304人", url="https://www.qixieke.com/detailPage.html?id=3786-140",
               event_date=None),
    ]
    monkeypatch.setattr(module.cn_media, "collect", lambda **kwargs: (list(events), {}))

    store = tmp_path / "radar.db"
    assert module.main(["--store", str(store), "--limit", "2"]) == 0
    first = capsys.readouterr().out
    assert "新增 2" in first, "第一次扫描要写进 2 条事件"

    import sqlite3

    with sqlite3.connect(store) as connection:
        observations = connection.execute(
            "SELECT source_record_id, event_at, event_at_precision, first_observed_at"
            " FROM observation WHERE source = 'cn_media_qixieke' ORDER BY source_record_id").fetchall()
        event_rows = connection.execute("SELECT COUNT(*) FROM intel_event").fetchone()[0]
        state = connection.execute(
            "SELECT consecutive_failures, last_success_check_at FROM source_state"
            " WHERE source_id = 'cn_media_qixieke'").fetchone()

    assert len(observations) == 2, "台账按 observation 计数判定 OPERATIONAL，只写事件会让源看起来没采到"
    assert event_rows == 2
    by_id = {row[0]: row for row in observations}
    assert "qixieke:3786-142" in by_id, "观测身份用文章号（换域名/协议都不变）"
    assert by_id["qixieke:3786-142"][1] == "2026-12-18" and by_id["qixieke:3786-142"][2] == "day"
    assert by_id["qixieke:3786-140"][1] is None and by_id["qixieke:3786-140"][2] == "unknown", \
        "取不到正文日期就留空，不拿今天顶上（否则发现延迟变成谎言）"
    assert state is not None and state[0] == 0 and state[1], "要记一次成功，否则这条源在台账上永远从未成功"

    # 再跑一次：同一批线索不能变成第二批事件或第二次观测
    assert module.main(["--store", str(store), "--limit", "2"]) == 0
    second = capsys.readouterr().out
    assert "新增 0" in second, "扫描每两小时跑一次，必须是幂等的"
    with sqlite3.connect(store) as connection:
        assert connection.execute(
            "SELECT COUNT(*) FROM observation WHERE source = 'cn_media_qixieke'").fetchone()[0] == 2
        assert connection.execute("SELECT COUNT(*) FROM intel_event").fetchone()[0] == 2


def test_a_blocked_site_is_reported_not_swallowed(tmp_path, monkeypatch, capsys):
    module = _load_scanner()
    monkeypatch.setattr(module.cn_media, "collect",
                        lambda **kwargs: ([], {"cn_qixieke": "HTTPError 403 Forbidden"}))

    assert module.main(["--dry"]) == 0
    out = capsys.readouterr().out
    assert "! cn_qixieke：HTTPError 403 Forbidden" in out, "失败要说出来，不能看起来像「没有新闻」"
