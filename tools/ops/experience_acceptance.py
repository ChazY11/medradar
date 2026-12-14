#!/usr/bin/env python3
"""产品体验三条验收的可复现检查（只读 HTTP，不改任何数据）。

EVOLUTION-002 当前重点转向产品体验，三条：
  ① 站内中文搜索与统一搜索入口
  ② 已完成但页面上看不见的能力：范围开关 / 准入判定 / 事件-观测配对 / 研究记录 / 运维状态
  ③ 结果页中文化（保留英文原文 + 中文类别 / 一句话说明 / 状态标签）

这个脚本把「这三条是否还成立」变成一次可重放的检查：对真实站点发 GET，数关键词存在与否。
它测量的是页面文本，不是数据是否正确 —— 数据正确性由各自的工具与测试管。

    python3 tools/ops/experience_acceptance.py                     # 默认 https://medradar.icu
    python3 tools/ops/experience_acceptance.py --base http://127.0.0.1:8791

退出码 0 = 全部通过；1 = 有检查不通过。
"""
from __future__ import annotations

import argparse
import re
import sys
import urllib.parse
import urllib.request

_RETRY = 2


def _fetch(base: str, path: str) -> tuple[int, str, str]:
    """(status, 纯文本, 原始 HTML)."""
    url = base.rstrip("/") + path
    last: Exception | None = None
    for _ in range(_RETRY + 1):
        try:
            with urllib.request.urlopen(url, timeout=60) as response:
                raw = response.read().decode("utf-8", "replace")
                stripped = re.sub(r"<script.*?</script>|<style.*?</style>", "", raw, flags=re.S)
                text = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", stripped)).strip()
                return response.status, text, raw
        except Exception as error:  # noqa: BLE001 - a check script reports, it does not crash
            last = error
    return 0, f"ERR {type(last).__name__}: {last}", ""


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", default="https://medradar.icu")
    args = parser.parse_args()
    base = args.base
    checks: list[tuple[str, bool, str]] = []

    # ① 中文搜索：8 个中文类别词 + 1 个 K 号 + 1 个公司名，页面 200 且不是空壳
    for query in ("起搏器", "血糖仪", "呼吸机", "磁共振", "手术机器人", "内窥镜", "超声", "体温计",
                  "K260712", "Medtronic"):
        status, text, _ = _fetch(base, "/search?q=" + urllib.parse.quote(query))
        ok = status == 200 and len(text) > 1200 and ("四条线上" in text or "产品码" in text or "获批" in text or "美敦力" in text)
        checks.append((f"① /search?q={query}", ok, f"status={status} len={len(text)}"))

    # ② 看不见的能力
    status, ops, _ = _fetch(base, "/ops")
    checks.append(("② /ops 范围开关", status == 200 and "召回范围" in ops, f"status={status}"))
    checks.append(("② /ops 准入判定", "准入判定" in ops and "进事件流（FEED）" in ops, ""))
    checks.append(("② /ops 证据对账", "证据对账" in ops, ""))
    status, _text, daily_raw = _fetch(base, "/daily")
    checks.append(("② 导航里能到研究记录", status == 200 and 'href="/research">研究记录</a>' in daily_raw, f"status={status}"))
    status, research, _ = _fetch(base, "/research")
    checks.append(("② /research 列表说总数", status == 200 and "份研究记录" in research, f"status={status}"))
    status, device, device_raw = _fetch(base, "/device?q=K260372")
    checks.append(("② /device 给研究记录链接", status == 200 and "/research?q=K260372" in device_raw, f"status={status}"))
    # 2026-12-14 第 53 轮：K 号批文页（有 refs 的路径）现在也给研究记录计数 —— 第 52 轮修的。
    status, k_device, _ = _fetch(base, "/device?q=K263333")
    checks.append(("② /device?q=K263333 有「份公开研究记录」", status == 200 and "份公开研究记录" in k_device,
                   f"status={status}"))

    # ③ 结果页中文化（中文标签与英文原码同时出现）
    for path, needle in (
        ("/trials", "已完成（COMPLETED）"),
        ("/sources", "被限流（rate_limited_block）"),
        ("/preprints", "空记录（empty_record）"),
        ("/areas", "骨科（Orthopedic）"),
        ("/map", "CONFIRMED（已确认）"),
        ("/radar", "新发现（NEW）"),
        ("/daily", "今天最值得读"),
        ("/research/K263333", "PMA 批文（pma_approval）"),
        ("/search?q=" + urllib.parse.quote("磁共振"), "器械与公司"),
    ):
        status, text, _ = _fetch(base, path)
        checks.append((f"③ {path} 含「{needle}」", status == 200 and needle in text, f"status={status}"))

    # ④ 页面之间能走通（行上的编号/公司名不只是文本）
    status, _text, daily_raw = _fetch(base, "/daily")
    checks.append(("④ /daily 有 /device 链接", status == 200 and 'href="/device?q=' in daily_raw, f"status={status}"))
    status, _text, lineage_raw = _fetch(base, "/lineage?q=K263333")
    checks.append(("④ /lineage 链路 K 号有 /device 链接",
                   status == 200 and 'href="/device?q=K' in lineage_raw, f"status={status}"))
    status, _text, research_raw = _fetch(base, "/research/K263333")
    checks.append(("④ /research 详情有 /device 链接",
                   status == 200 and 'href="/device?q=K263333"' in research_raw, f"status={status}"))
    status, _text, search_raw = _fetch(base, "/search?q=" + urllib.parse.quote("磁共振"))
    checks.append(("④ /search 结果行有可点链接",
                   status == 200 and ('href="/company?q=' in search_raw or 'href="/paper?id=' in search_raw),
                   f"status={status}"))

    failed = 0
    for name, ok, detail in checks:
        print(f"  {'PASS' if ok else 'FAIL'}  {name}" + (f"  [{detail}]" if detail and not ok else ""))
        if not ok:
            failed += 1
    print(f"  合计 {len(checks)} 项 · 通过 {len(checks) - failed} · 失败 {failed}")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
