"""一行「无权限」日志掩盖的不是噪音，是产物陈旧。

第 315 轮实测（2026-12-12，生产）：

    journal（每次重启 web 都有）：
      systemctl[3213257]: Failed to start medradar-map.service: Interactive authentication required.
    medradar-map 最后一次成功：
      Dec 09 23:21:55  [map] payload ready: /srv/medradar/data/radar/.technology-map.…json
    → 地图产物**三天没再算过**。以 root 手动 start 立刻成功（Result=success, exit 0）。

根因：`medradar-radar-web.service` 的 `ExecStartPost` 以 **medradar 用户**启动地图单元，
而 polkit 规则只放行了 `medradar-warm.service`（Round 82 为预热加的那条），地图单元从来没被放行。
`ExecStartPost` 前面带 `-`，所以失败被吞掉，只留一行看起来"无关紧要"的日志。

这不是"日志噪音"：它掩盖的是一个三天没更新的产物。这正是 AGENTS.md 第 6 条那一族——
**装上了、调度了、启动过，都不等于它在跑**。
"""

from __future__ import annotations

import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
RULES = ROOT / "deploy" / "ops" / "50-medradar-warm.rules"
WEB_UNIT = ROOT / "deploy" / "systemd" / "medradar-radar-web.service"


def _rules() -> str:
    return RULES.read_text(encoding="utf-8")


def test_the_polkit_rule_covers_the_map_unit():
    text = _rules()
    assert "medradar-map.service" in text
    assert "medradar-warm.service" in text


def test_the_rule_stays_narrow():
    """一个用户、一个动词、两个具名单元。不许写成"medradar 可以管理 unit"。"""
    text = _rules()
    assert 'subject.user != "medradar"' in text
    assert 'action.lookup("verb") != "start"' in text
    # 不能出现通配：把 unit 名换成变量后仍必须是显式比较
    assert "return polkit.Result.YES;" in text
    assert text.count("polkit.Result.YES") == 1


def test_the_web_unit_still_asks_for_both_payloads():
    """触发器仍在 web 单元里（这是设计），所以规则必须同时覆盖两个单元。"""
    unit = WEB_UNIT.read_text(encoding="utf-8")
    assert "medradar-warm.service" in unit
    assert "medradar-map.service" in unit
