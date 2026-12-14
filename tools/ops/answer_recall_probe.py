#!/usr/bin/env python3
"""按器械族量召回：把「十个热词」换成每族自己的词。

第 338 轮实测：语料 +176 篇，十个通用热词的四线命中仍是 253——**样本饱和**，不是语料无效
（同期按族取词：harmonic scalpel 74 篇、ligasure 61、circular stapler 40）。

这个工具把评测本身做成可复现的东西：

    python tools/ops/answer_recall_probe.py --terms docs/radar/CORPUS_RECALL_TERMS.json
    python tools/ops/answer_recall_probe.py --terms ... --baseline docs/radar/CORPUS_RECALL_BASELINE.json

它读的是**生产页面的四线计数**（器械/试验/论文/专利），不是文件大小、不是状态码。
每条术语的四个数是四条线各自回答的，不合并、不相加——工具的合计只是"这一族一共命中多少条"，
不解释成"这一族有多重要"。

`--baseline` 给同族同词的修前数字，输出 delta；没有 baseline 时只报现状。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.parse
import urllib.request
from pathlib import Path

BASE = "https://medradar.icu"
LANE = re.compile(r"(devices|trials|papers|patents)\s*·\s*(\d+)\s*条")


def load_terms(path: str) -> dict[str, dict[str, object]]:
    plan = json.loads(Path(path).read_text(encoding="utf-8"))
    families = plan.get("families")
    if not isinstance(families, dict) or not families:
        raise SystemExit(f"术语集里没有 families：{path}")
    out: dict[str, dict[str, object]] = {}
    for name, group in families.items():
        if not isinstance(group, dict):
            continue
        terms = [str(term) for term in (group.get("terms") or []) if str(term).strip()]
        if not terms:
            continue
        out[name] = {"label": str(group.get("label") or name), "terms": terms}
    if not out:
        raise SystemExit(f"术语集里没有可用家族：{path}")
    return out


def lane_counts(html: str) -> dict[str, int]:
    """从 /answer 页面读四条线的计数。

    必须先**去掉标签**：页面把线名与数字放在不同的 `<b>` 里（`papers</b> · <b>74`），
    直接在原始 HTML 上跑正则会一条都读不到——第一版就是这样，20 个查询全报「读不到计数」。
    """
    text = re.sub(r"<[^>]+>", " ", html)
    text = re.sub(r"\s+", " ", text)
    return {name: int(value) for name, value in LANE.findall(text)}


def probe(term: str, *, base: str = BASE, timeout: int = 40) -> dict[str, object]:
    url = f"{base}/answer?q={urllib.parse.quote(term)}"
    request = urllib.request.Request(url, headers={"User-Agent": "MedRadar/1.0 (recall probe)"})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            html = response.read().decode("utf-8", "replace")
    except Exception as error:  # noqa: BLE001 - 一次探测失败不该中断整轮
        return {"term": term, "counts": {}, "total": 0, "error": f"{type(error).__name__}: {error}"}
    counts = lane_counts(html)
    return {"term": term, "counts": counts, "total": sum(counts.values()),
            "error": "" if counts else "页面里读不到四条线计数"}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Per-family recall probe over /answer")
    parser.add_argument("--terms", required=True)
    parser.add_argument("--baseline", default="")
    parser.add_argument("--base", default=BASE)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--write-baseline", default="", help="把本次结果写成 baseline JSON")
    args = parser.parse_args(argv)

    families = load_terms(args.terms)
    baseline: dict[str, dict[str, int]] = {}
    if args.baseline and Path(args.baseline).exists():
        raw = json.loads(Path(args.baseline).read_text(encoding="utf-8"))
        baseline = raw.get("terms") or {}

    report: dict[str, object] = {"families": {}, "errors": 0}
    for name, group in families.items():
        rows = []
        for term in group["terms"]:  # type: ignore[union-attr]
            result = probe(term, base=args.base)
            rows.append(result)
            if result["error"]:
                report["errors"] = int(report["errors"]) + 1
        total = sum(int(row["total"]) for row in rows)
        before = sum(baseline.get(str(row["term"]), {}).get("total", 0) for row in rows)
        report["families"][name] = {  # type: ignore[index]
            "label": group["label"], "rows": rows, "total": total, "before": before,
            "delta": total - before if baseline else None,
        }
        marker = ""
        if baseline:
            marker = f" · 修前 {before} → {total}（{total - before:+d}）"
        print(f"  {group['label']:<14} {len(rows):>2} 词 · 合计 {total:>5}{marker}", flush=True)
        for row in rows:
            counts = row["counts"] or {}
            detail = " ".join(f"{key}={value}" for key, value in counts.items()) or "（无计数）"
            error = f"  ⚠ {row['error']}" if row["error"] else ""
            print(f"      {row['term']:<30} {detail}{error}")

    grand = sum(int(item["total"]) for item in report["families"].values())  # type: ignore[union-attr]
    print(f"\n  六族合计命中 {grand} 条 · 读不到计数的查询 {report['errors']} 个")

    if args.write_baseline:
        payload = {"at": __import__("datetime").datetime.now(__import__("datetime").timezone.utc)
                   .strftime("%Y-%m-%dT%H:%M:%SZ"),
                   "terms": {str(row["term"]): {"counts": row["counts"], "total": row["total"]}
                             for item in report["families"].values()  # type: ignore[union-attr]
                             for row in item["rows"]}}
        Path(args.write_baseline).write_text(json.dumps(payload, ensure_ascii=False, indent=2),
                                            encoding="utf-8")
        print(f"  基线已写入 {args.write_baseline}")
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
