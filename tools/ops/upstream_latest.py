"""每个源**上游最后一个可用记录**是什么日期——用来区分「没数据」与「没跟上」。

为什么需要它（ENG-215 实测）
---------------------------
`openfda_510k` 判 DEGRADED（10 天），而上游 `decision_date` 最新也是 **2026-11-29**，我们库里同样是
2026-11-29——**我们已经追平**，只是上游自己没有更新的决定。

现在的判定是「最新事件距今多久 vs 该源实测节拍」。对**连续产出**的源（cninfo、hkex、MAUDE）正确；
对**批量发布**的源错误：FDA 的 510(k)/PMA 成批公布，一批几十条、然后一周多空档，中位间隔算出 1 天，
窗口 4 天，批间空档 10 天就判「陈旧」。

**正确的问题不是「距今多久」，而是「我们是否追平上游最后一个可用记录」。**

这个工具只做一件事：问上游要**一条**最新记录，输出日期。结果写进
`<radar>/cache/upstream_latest.json`，`source_registry.py` 读它做判定。

用法：
    python tools/ops/upstream_latest.py                    # 探测并写缓存
    python tools/ops/upstream_latest.py --show             # 只显示现有缓存
    python tools/ops/upstream_latest.py --only openfda_510k
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

#: 源 → (探测 URL, 日期字段)。只收录**能匿名、一次请求拿到最新一条**的上游。
#: 加新源的门槛：`limit=1&sort=<字段>:desc` 必须真的返回该源最新记录（ENG-215 就是这么验的）。
PROBES: dict[str, tuple[str, str]] = {
    "openfda_510k": ("https://api.fda.gov/device/510k.json?search=_exists_:decision_date"
                     "&sort=decision_date:desc&limit=1", "decision_date"),
    "openfda_pma": ("https://api.fda.gov/device/pma.json?search=_exists_:decision_date"
                    "&sort=decision_date:desc&limit=1", "decision_date"),
    "openfda_maude": ("https://api.fda.gov/device/event.json?search=_exists_:date_received"
                      "&sort=date_received:desc&limit=1", "date_received"),
    "openfda_recall": ("https://api.fda.gov/device/recall.json?search=_exists_:report_date"
                       "&sort=report_date:desc&limit=1", "report_date"),
}


def cache_path(base: str | Path | None = None) -> Path:
    root = Path(base or os.environ.get("MEDRADAR_RADAR_DIR", "/srv/medradar/data/radar"))
    return root / "cache" / "upstream_latest.json"


def _normalise(value: str) -> str:
    """上游日期有两种形状：`2026-11-29` 与 `20261129`。统一成 ISO。"""
    text = str(value).strip()
    if len(text) == 8 and text.isdigit():
        return f"{text[:4]}-{text[4:6]}-{text[6:8]}"
    return text[:10]


def probe(source_id: str, *, timeout: float = 30.0) -> tuple[str | None, str]:
    """返回 (上游最新日期 或 None, 说明)。**失败必须说清原因**，不能返回空当成功。"""
    url, field = PROBES[source_id]
    request = urllib.request.Request(url, headers={"User-Agent": "MedRadar/1.0 (upstream-latest)"})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            body = json.loads(response.read().decode())
    except urllib.error.HTTPError as error:
        return None, f"HTTP {error.code}"
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as error:
        return None, f"{type(error).__name__}: {str(error)[:60]}"
    results = body.get("results") or []
    if not results:
        return None, "上游返回 0 条"
    value = results[0].get(field)
    if not value:
        return None, f"返回里没有 {field}"
    return _normalise(value), f"{field} 最新"


def collect(*, only: str = "", base: str | Path | None = None) -> dict:
    state = load(base)
    targets = [only] if only else list(PROBES)
    for source_id in targets:
        if source_id not in PROBES:
            state[source_id] = {"at": _now(), "latest": None, "note": "没有配置探测（不在 PROBES 里）"}
            continue
        latest, note = probe(source_id)
        state[source_id] = {"at": _now(), "latest": latest, "note": note}
    save(state, base)
    return state


def load(base: str | Path | None = None) -> dict:
    try:
        value = json.loads(cache_path(base).read_text(encoding="utf-8") or "{}")
    except (OSError, json.JSONDecodeError):
        return {}
    return value if isinstance(value, dict) else {}


def save(state: dict, base: str | Path | None = None) -> bool:
    path = cache_path(base)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(state, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")
        return True
    except OSError:
        return False


def _now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="upstream_latest")
    parser.add_argument("--base", default="")
    parser.add_argument("--show", action="store_true")
    parser.add_argument("--only", default="")
    args = parser.parse_args(argv)

    if args.show:
        state = load(args.base or None)
        print(f"  {cache_path(args.base or None)}")
        for source_id in sorted(state):
            entry = state[source_id]
            mark = entry.get("latest") or "—"
            print(f"    {source_id:22s} 上游最新 {mark:12s} · {entry.get('note')} · 探测于 {str(entry.get('at'))[:19]}")
        if not state:
            print("    （空：先跑一次不带 --show 的探测）")
        return 0

    state = collect(only=args.only, base=args.base or None)
    print(f"  探测 {len(state)} 个源 · 缓存 {cache_path(args.base or None)}")
    for source_id in sorted(state):
        entry = state[source_id]
        print(f"    {source_id:22s} 上游最新 {entry.get('latest') or '—':12s} · {entry.get('note')}")
    failed = [s for s, e in state.items() if not e.get("latest")]
    if failed:
        print(f"  ! {len(failed)} 个源没探到：{', '.join(sorted(failed))}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
