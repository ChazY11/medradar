"""第 173 轮：57% 的事件「算不了延迟」，其中 700 条本来算得了。

实测 2026-12-09（`tc`）：

    改前  算不了 712 条（uspto_patents 400 · usaspending_procurement 300 · nih_reporter 12）
    改后  算不了  12 条（只剩 nih_reporter）

两处立场修正，都是我自己先前写错的：

1. **专利**：第 159 轮把 `source_published_at` 设成 None，理由是「授权日不是发布时间」。对**已授权专利**这条不成立——
   授权文本就是在授权日公开的。400 条事件因此被算成"算不了"，而它们一直算得了。
2. **采购**：改用 FPDS 记录的 `payload.last_modified_date`，并**标明它是下界**：真实公开时刻 ≤ 记录修改时刻，
   所以算出来的延迟是"我们最多慢了多少"，不是精确值。仍然**不**用 `available_at`（取快照那天）——那是第 160 轮
   造出「300 条全是 12 小时」的原因。
"""

from pathlib import Path


def test_a_granted_patent_is_published_on_its_grant_date():
    module = (Path(__file__).resolve().parents[1] / "medradar" / "intelligence" / "events"
              / "patents_events.py").read_text(encoding="utf-8")

    assert "source_published_at=date," in module, "授权日要进事件，否则专利的延迟永远算不了"
    assert "source_published_at=None" not in module, "第 159 轮的判断已修正"
    assert "grant date" in module or "授权日" in module


def test_procurement_latency_is_labelled_as_a_lower_bound():
    module = (Path(__file__).resolve().parents[1] / "medradar" / "intelligence" / "events"
              / "procurement.py").read_text(encoding="utf-8")

    assert "def _fpds_modified(" in module, "要用 FPDS 的记录修改时间"
    assert '"latency_basis": "lower_bound_from_fpds_last_modified"' in module, "下界必须写在事件里"
    # 取快照那天不是发布时刻
    assert "source_published_at=str(row.get(\"available_at\")" not in module
    assert "source_published_at=None" not in module


def test_the_fpds_helper_returns_aware_timestamps_or_nothing():
    import json
    import sys

    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from medradar.intelligence.events.procurement import _fpds_modified

    assert _fpds_modified({"payload": json.dumps({"last_modified_date": "2026-07-06 11:34:37"})}) \
        == "2026-07-06T11:34:37Z"
    # 已经带时区的原样保留
    assert _fpds_modified({"payload": json.dumps({"last_modified_date": "2026-07-06T11:34:37+00:00"})}) \
        == "2026-07-06T11:34:37+00:00"
    # 拿不到就是 None，不猜
    assert _fpds_modified({"payload": None}) is None
    assert _fpds_modified({"payload": "not json"}) is None


def test_the_media_lane_keeps_real_publication_times():
    """第 176 轮：B 网络三个抓取器合计只有 13 条事件，而行业媒体 RSS 里带**真实的 `pubDate`**。

    实测 2026-12-09 探测：MedCity News 200/30 条、DeviceTalks 200/3 条；GDELT 对本出口 IP 持续 429（限流按 IP），
    MassDevice / Fierce* 403 / 522。所以这条车道只收能取到的，并且**明确记下**哪些不行。

    两个必须守住的规矩（都有实测代价）：
    1. `pubDate` 是发布时间，不是取数时间——它进 `source_published_at`，相位由它导出。
    2. RSS 里 `-05`（缺分钟）是合法写法，但 `parsedate_to_datetime` 会读成 `-00:05`，**时间因此偏 5 小时**。
    """
    import sys
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(root))
    from medradar.intelligence.events.rss_media import _published, is_device_headline, parse

    # 1) 时区偏移必须被读懂
    assert _published("Tue, 08 Dec 2026 15:27:07 -05").utcoffset().total_seconds() == -5 * 3600
    assert _published("Tue, 08 Dec 2026 15:27:07 -0500").utcoffset().total_seconds() == -5 * 3600

    # 2) 器械词过滤：健康科技媒体大量报道药物与支付
    assert is_device_headline("Surgical robot wins FDA clearance") is True
    assert is_device_headline("Insurer raises premiums for 2027") is False

    # 3) 解析出的发布时间进事件
    xml = ("<rss><channel><item><title>Robotic catheter wins clearance</title><link>http://a</link>"
           "<pubDate>Tue, 08 Dec 2026 15:27:07 -05</pubDate></item></channel></rss>")
    events = parse(xml, feed={"source_id": "news_test", "name": "Test", "url": "http://x"})
    assert len(events) == 1
    assert events[0].source_published_at == "2026-12-08T15:27:07-05:00"
    assert events[0].event_type == "product_launch"


def test_a_media_item_is_identified_by_its_own_link():
    """第 177 轮：`notice` 实体原来存的是 **feed 名**，于是同一 feed 的所有条目拿到同一个 `event_id`
    并互相覆盖——实测 news_mpo 10 条观测只剩 1 条事件。这与 MHRA / Health Canada 是同一个坑。

    同时修掉两个更小的问题：
    * 标题里的 HTML 实体要还原（`&#8217;` 是弯引号）；
    * `"ct "` 会把 `Project Operational` 判成器械（实测假阳性），必须写成 `ct scanner` / `ct scan`。
    """
    from medradar.intelligence.events.rss_media import is_device_headline, parse

    assert is_device_headline("Providers Need a Tool to Better Project Operational Costs") is False
    assert is_device_headline("CT scanner wins clearance") is True

    feed = {"source_id": "news_t", "name": "Trade", "url": "http://x", "device_only": "1"}
    xml = ("<rss><channel>"
           "<item><title>A&#8217;s device line</title><link>http://x/a</link>"
           "<pubDate>Tue, 08 Dec 2026 15:27:07 -05</pubDate></item>"
           "<item><title>B device line</title><link>http://x/b</link>"
           "<pubDate>Tue, 08 Dec 2026 15:27:07 -05</pubDate></item>"
           "</channel></rss>")
    events = parse(xml, feed=feed)
    assert len(events) == 2
    # 两条同 feed、同日的事件必须各有各的身份
    assert events[0].event_id != events[1].event_id
    assert "&#" not in events[0].title, "标题里的实体要还原"


def test_each_openfda_sub_source_records_its_own_success():
    """第 179 轮：`openfda_maude` 连续失败 3 次后恢复正常，台账却一直显示 DEGRADED。

    原因：成功只记在 `openfda` 这一行上，子源（510k / recall / maude / pma）只写进 jsonl 账本，
    从不更新 `source_state`。**一个恢复了的源永远显示"坏了"，比坏掉本身更误导人**——
    它会让下一个人去排查一个已经不存在的问题。

    实测：修前 `openfda_maude  DEGRADED  失败 3 · 最近成功 66.7 小时前`；
    修后 `OPERATIONAL  失败 0 · 最近成功 23:36`，全库 DEGRADED 归零。
    """
    from pathlib import Path

    scanner = (Path(__file__).resolve().parents[1] / "tools" / "ops"
               / "scan_regulatory.py").read_text(encoding="utf-8")

    assert "ObservationLedger" in scanner, "扫描器要自己写台账"
    assert "for source_id in sorted(buckets)" in scanner, "逐个桶（子源）记成功，而不是只记 openfda"
    assert "note_source_success(source_id" in scanner


def test_the_sixteen_megabyte_file_asks_whether_it_changed_first():
    """第 189 轮实测：Health Canada 的 open-data 文件 **16 MB**，而它支持条件请求。

        GET + If-None-Match: "6b176e49-f346cd" → 304 · 0 字节 · 0.05 秒

    扫描链每两小时跑一次，不协商就是每天约 190 MB 的无谓下载。这条测试钉三件事：
    ① 有 ETag 时必须带 `If-None-Match`；② 收到 304 必须复用本地副本而不是报错；
    ③ 拿不到 ETag 时照旧整份下载（不能因为优化把功能弄丢）。
    """
    import importlib
    import sys
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    text = (root / "medradar" / "intelligence" / "events" / "health_canada.py").read_text(encoding="utf-8")

    assert 'headers["If-None-Match"] = stored' in text, "有 ETag 时必须带条件请求头"
    assert "error.code == 304" in text, "304 必须被识别为「没变」"
    assert 'etag_path = Path(str(cache_path) + ".etag")' in text, "ETag 要落在缓存旁边"

    # 行为：伪造 304 时复用缓存，且不抛异常
    sys.path.insert(0, str(root))
    module = importlib.import_module("medradar.intelligence.events.health_canada")
    import urllib.error
    import tempfile

    with tempfile.TemporaryDirectory() as directory:
        cache = Path(directory) / "hc.json"
        cache.write_text('[{"NID": "1"}]', encoding="utf-8")
        (Path(str(cache) + ".etag")).write_text('"abc"', encoding="utf-8")

        original = module.urllib.request.urlopen
        seen_headers = {}

        def fake_urlopen(request, timeout=0):
            seen_headers.update(dict(request.header_items()))
            raise urllib.error.HTTPError(str(request.full_url), 304, "Not Modified", {}, None)

        module.urllib.request.urlopen = fake_urlopen
        try:
            # max_age_hours=-1 强制走网络：`0` 会让刚写好的缓存直接命中，请求根本发不出去
            # （第一版测试就是这么自己失效的）。
            rows = module.fetch(cache_path=cache, max_age_hours=-1)
        finally:
            module.urllib.request.urlopen = original

    assert rows == [{"NID": "1"}], "304 之后必须复用本地副本"
    assert any(key.lower() == "if-none-match" for key in seen_headers), "必须真的带上条件头"


def test_the_parse_cost_is_cached_not_repeated():
    """第 190 轮：条件请求把字节从 16 MB 降到 0 之后，**解析成了唯一成本**（16 MB `json.loads` ≈ 550 ms）。

    把解析结果按原文 mtime 绑定存一份：原文没变就直接用。

    实测（tc）：
        6 小时命中路径   550 ms → 199–212 ms
        304 路径         418 ms → 256–277 ms（修掉"先 touch 再读缓存"之后）

    顺序那条是真踩到的坑：`touch()` 把原文 mtime 刷新得比 pickle 新，缓存立刻判过期——
    做了缓存反而更慢（418 ms 比不做的 337 ms 还高）。
    """
    from pathlib import Path

    text = (Path(__file__).resolve().parents[1] / "medradar" / "intelligence" / "events"
            / "health_canada.py").read_text(encoding="utf-8")

    assert "_load_parsed(" in text and "_store_parsed(" in text, "解析缓存要读写都有"
    assert '.parsed"' in text or '".parsed"' in text, "缓存文件名要可辨识"
    # 顺序：304 分支必须先读解析缓存，再 touch
    branch = text.split("error.code == 304", 1)[1][:800]
    assert branch.index("_load_parsed(") < branch.index("path.touch()"), \
        "304 分支必须先读解析缓存再 touch，否则自己把缓存作废"
    # 原文更新过时解析缓存必须失效
    assert "parsed.stat().st_mtime < cache_path.stat().st_mtime" in text, "mtime 绑定是正确性的前提"
"""第 192 轮：测量闸门——别在别人的扫描里读自己的数。

三次实测代价（同一个形状：一个数配错了题）：

| 场合 | 读到的 | 真相 |
|---|---|---|
| 第 186 轮 | `import ledger` 88–196 ms | 扫描链正在跑；空闲后 77 ms |
| 第 191 轮 | 引擎可见 13,365 → **12,965（−400）** | 读的时候扫描正在写库；静态读仍是 13,365 |
| 第 183 轮 | 「走不到」15,529 / 18,924 | 两个不同目录的检出（缺 `.github/`） |
"""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_the_guard_knows_which_processes_make_a_measurement_invalid():
    """会写库或占满 CPU 的进程必须被认出来；否则闸门形同虚设。"""
    tool = (ROOT / "tools" / "ops" / "measure_guard.py").read_text(encoding="utf-8")

    for marker in ("scan_events.sh", "scan_cninfo.py", "scan_hkex.py", "company_index.py"):
        assert marker in tool, f"忙碌标记缺 {marker}"
    assert "getloadavg" in tool, "负载也要看，不能只看进程名"
    assert "非静默测量" in tool, "等不到安静时必须显式声明，而不是假装安静"
    assert "不可与空闲时的数直接比较" in tool, "要写清这个数不能怎么用"


def test_the_guard_runs_a_command_and_reports_the_verdict():
    """行为：跑命令、给耗时、给安静判定；参数里用 `--` 分隔。"""
    import subprocess
    import sys

    result = subprocess.run(
        [sys.executable, str(ROOT / "tools" / "ops" / "measure_guard.py"),
         "--wait", "1", "--", sys.executable, "-c", "print('ok')"],
        capture_output=True, text=True, timeout=120, cwd=str(ROOT))
    assert result.returncode == 0, result.stderr[-400:]
    assert "耗时" in result.stdout and "退出码 0" in result.stdout
    assert ("安静" in result.stdout) or ("非静默" in result.stdout)


def test_the_three_feeds_do_not_share_one_cache_file():
    """第 193 轮：三份 feed 的路径都以 `/feed/` 结尾，第一版短名算出来都是 `feed`。

    那意味着**把一个源的 ETag 发给另一个源**——条件请求会变成错答（对方返回 304，我们却拿别人的正文）。
    现在短名取主机名 + URL 哈希：三份必然不同。

    实测（tc）：
        第 1 次全量 1442 ms（3 事件）→ 第 2 次 304 765 ms（3 事件，内容一致）
        目录里 3 个 .etag + 3 个 .xml，互不覆盖
    """
    from pathlib import Path
    import sys

    root = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(root))
    from medradar.intelligence.events import rss_media

    urls = [feed["url"] for feed in rss_media.FEEDS]
    slugs = [rss_media._slug(url) for url in urls]
    assert len(set(slugs)) == len(urls), f"短名撞车：{slugs}"

    text = (root / "medradar" / "intelligence" / "events" / "rss_media.py").read_text(encoding="utf-8")
    assert "If-None-Match" in text, "必须带条件请求头"
    assert "error.code == 304" in text, "必须识别 304"
    assert "_ETAG_MEMORY" in text, "同一进程内重复取同一 feed 不该反复协商"
