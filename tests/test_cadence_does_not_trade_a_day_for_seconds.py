"""Latency is the product. A cadence entry that saves seconds and costs a day is a bug.

第 313 轮实测（生产）：

    账本：news ... skipped by cadence: news_mdo：第 64 轮，每 12 轮一次 → 跳过
    cadence.toml：news_mdo = 12        ← 12 轮 × 2 小时 = 每 24 小时才跑一次
    而 `news` 这一步覆盖 **leads 车道的三路 RSS**（prnewswire / medtechdive / mdo）

后果（实测延迟）：
    news_medtechdive   33.02 小时
    news_prnews_health 一批 10.4 小时
    （那 0.21 小时的样本是恰好赶上第 12 轮——运气，不是设计）

成本（实测）：
    scan_news_leads.py 跑一次 **0.60 秒**，一次 dry 跑命中 3 条事件
    → 降频一天只省约 7 秒

这条测试守的是**比例**：任何"按轮次跳"的闸门，如果它守着一个每分钟级成本的步骤，
就不该出现在 cadence 表里。反过来，真正零产出的重活（专利 24 轮）应该留着。
"""

from __future__ import annotations

import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[1]
CADENCE = ROOT / "deploy" / "intel" / "cadence.toml"


def _config() -> dict[str, int]:
    """只要 `name = N` 这种行。**不用 tomllib**：CI 的 py3.10 没有它（3.11 才进标准库），
    实测这一行让 py3.10 的 offline suite 直接 ImportError。这个文件本来也只有这种行。"""
    pairs = re.findall(r"^([a-z_]+)\s*=\s*(\d+)\s*$", CADENCE.read_text(encoding="utf-8"), re.M)
    return {name: int(value) for name, value in pairs}


def test_the_leads_lane_is_no_longer_gated_to_once_a_day():
    """第 313 轮：删掉 `news_mdo = 12`。它把三路 RSS 压成 24 小时一次。"""
    assert "news_mdo" not in _config()


def test_the_heavy_zero_yield_sources_stay_throttled():
    """反向守卫：不许为了让延迟好看而把所有闸门都去掉。

    `uspto_patents` 与 `nih_grants` 是实测 90 天量级零新增的重活，留在表里是对的。
    """
    config = _config()
    assert config.get("uspto_patents") == 24
    assert config.get("nih_grants") == 24
    assert config.get("cninfo_companies") == 3


def test_every_remaining_gate_is_consulted_somewhere_real():
    """闸门名必须被代码真的查过，否则它跳过的是一条不存在的路——静默失效。

    实测三处落点各不相同：
      · `uspto_patents` / `nih_grants` → `deploy/intel/scan_events.sh` 的 step
      · `cninfo_companies`             → `medradar/intelligence/events/cninfo.py`（子闸门）
    所以守的是「在扫描脚本或扫描器里出现」，而不是「注册表里有」。
    """
    haystack = (ROOT / "deploy" / "intel" / "scan_events.sh").read_text(encoding="utf-8")
    haystack += (ROOT / "medradar" / "intelligence" / "events" / "cninfo.py").read_text(encoding="utf-8")
    for gate in _config():
        assert gate in haystack, gate
