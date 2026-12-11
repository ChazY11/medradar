#!/usr/bin/env python3
"""Is the product still receiving data, or has a source been dead for weeks without anyone noticing?

Programme round 60 (self-audit). Measured on the box: `medradar-radar-health.service` had failed **1,236 times in three days** - essentially every
run - and the reason was three sources failing for weeks:

    source              consecutive failures   last success
    openalex                        2,296       never
    openfda_maude                     572       never
    draeger_official                  561       2026-11-19

Nothing surfaced it. The probe records the failure and its own note says `notification_channel: "none configured - failures are recorded here and
in the journal"`, the unit exits 1 every minute into a journal nobody reads, and the self-check never looked at unit state. A product that answers
"is this device safe" while three of its feeds have been dead for weeks is not a product with a small bug.

Two rules keep this from becoming noise:

* a source that was **already** broken when this check was written is listed below with its reason and reported as **known**, not as a failure -
  an always-red gate is one nobody reads, and I cannot fix an upstream that is refusing;
* a source that **breaks after** today fails the check, because that is news.

    python3 tools/source_freshness.py            # exit 0 all known-or-ok, 1 a source broke newly, 3 cannot read

State comes from the health probe's own state file, so this reads what the probe actually observed rather than re-probing the world.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

#: Sources that were already dead when this check was written. Measured 2026-12-05. Each carries why, so the next session can tell "known" from
#: "excused": the probe still reports them, the page still discloses the gap, and KNOWN_ISSUES K-23 tracks what each one needs.
KNOWN_DEAD: dict[str, str] = {
    # Every one of these says why, so "excused" is a reason and not a shrug: the probe still reports
    # it, the page still discloses the gap, and KNOWN_ISSUES K-23 tracks it.
    #
    # The counts are the ones measured 2026-12-05 while chasing each source to its own last message.
    # They are already stale: the ledger said 2,304 / 590 / 561 an hour later, because these keep
    # climbing until the fixes are deployed - the running release is built from 2026-11-23 and has
    # neither the BUDGET exclusion nor the ACCESS_REFUSED->BLOCKED rule. So read the number as "where
    # it stood when the reason was written", not as a live count; the live count is on /sources.
    "openalex": "2,304 consecutive failures, never succeeded - a counting bug charged a spent request "
                "budget to the source's health (fixed on the branch, bac8e3e0), and the free tier now "
                "returns whole windows (2424dccf); the remainder needs a key for `imaging_guidance` "
                "only (K-25, K-23)",
    "openfda_maude": "590 consecutive failures, 400 Bad Request on every window - the stranded-cursor "
                     "shape, fixed on the branch (6abca3cf / ab1b01cb); the bulk load is still the "
                     "only data until that deploys (K-23)",
    "draeger_official": "561 consecutive failures, last success 2026-11-19 - the site refuses automated "
                        "access (403). That is its answer, not our bug; it should read ACCESS_BLOCKED "
                        "after three refusals, and that rule is on the branch, not in the release "
                        "(K-23)",
}

DEFAULT_STATE = "/var/lib/medradar-radar-health/last.json"


def _sources(payload: dict) -> list[dict]:
    """Every `{source_id, status, consecutive_failures}` record anywhere in the probe's JSON, deduplicated."""
    found: dict[str, dict] = {}

    def walk(node) -> None:
        if isinstance(node, dict):
            source = node.get("source_id")
            if isinstance(source, str) and source:
                status = str(node.get("status") or "").upper()
                failures = node.get("consecutive_failures", node.get("failures"))
                entry = found.setdefault(source, {"source_id": source, "statuses": set(), "failures": 0})
                if status:
                    entry["statuses"].add(status)
                try:
                    entry["failures"] = max(int(entry["failures"]), int(failures or 0))
                except (TypeError, ValueError):
                    pass
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)

    walk(payload)
    out = []
    for entry in found.values():
        statuses = entry.pop("statuses")
        entry["failed"] = any(s in ("FAILED", "STALE") for s in statuses)
        out.append(entry)
    return sorted(out, key=lambda item: item["source_id"])


#: 上游不可用的形状。第 280 轮实测：`source_state.last_failure_message` 里存着真实错误——
#: europepmc `TransientHttpError: 503 … Search service is temporarily unavailable`，
#: openalex `RateLimited: 429 Too Many Requests`。旧报告只说「这个源今天之前是好的」，
#: 读者会去读采集器代码，而那两个小时该做的事是**等上游**。
_UPSTREAM_MARKERS = (
    "503", "502", "504", "429", "500",
    "temporarily unavailable", "Service Unavailable", "Too Many Requests",
    "RateLimited", "Timeout", "timed out", "Connection reset",
)


def classify_failure(message: str) -> tuple[str, str]:
    """把失败信息分成 `upstream`（等它）/ `blocked`（对方拒绝我们）/ `ours`（要改代码）/ `unknown`。"""
    text = str(message or "").strip()
    if not text:
        return "unknown", "没有记录失败原因"
    lowered = text.lower()
    if "403" in text or "access_blocked" in lowered or "forbidden" in lowered:
        return "blocked", text[:160]
    if any(marker.lower() in lowered for marker in _UPSTREAM_MARKERS):
        return "upstream", text[:160]
    return "ours", text[:160]


def last_failure_messages(db_path: str | None = None) -> dict[str, str]:
    """从 `source_state` 取每个源最后一次失败的真实原因（只读）。"""
    path = db_path or os.environ.get("MEDRADAR_RADAR_DB") or "/srv/medradar/data/radar/radar.db"
    out: dict[str, str] = {}
    try:
        import sqlite3

        connection = sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=15)
        try:
            for source_id, message in connection.execute(
                    "SELECT source_id, last_failure_message FROM source_state"):
                if source_id and message:
                    out[str(source_id)] = str(message)
        finally:
            connection.close()
    except Exception:  # noqa: BLE001 - 读不到就不要拦住整个检查
        return {}
    return out


def audit(state_path: str) -> dict:
    path = Path(state_path)
    if not path.is_file():
        return {"verdict": "unknown", "reason": f"读不到健康探针的状态文件 {state_path}", "rows": []}
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        return {"verdict": "unknown", "reason": f"状态文件读不出来：{type(error).__name__}", "rows": []}

    rows = _sources(payload)
    if not rows:
        return {"verdict": "unknown", "reason": "状态文件里没有任何数据源记录——探针可能没跑完", "rows": []}

    broken = [row for row in rows if row["failed"]]
    known = [row for row in broken if row["source_id"] in KNOWN_DEAD]
    fresh = [row for row in broken if row["source_id"] not in KNOWN_DEAD]
    healthy = [row for row in rows if not row["failed"]]
    # An excuse outlives the problem it excuses unless something says otherwise, so this check must
    # start saying "delete that entry" once a deploy lands - otherwise the exemption hides the next
    # real breakage of the same source forever, which is the exact failure mode the list was invented
    # to avoid.
    #
    # Two of the three can recover and one cannot, and the difference is worth stating because I wrote
    # "every source in KNOWN_DEAD has a fix on the branch" and that was wrong for the third:
    #   openalex        a counting bug charged a spent budget to the source; fixed -> will stop failing
    #   openfda_maude   the window query returns 400; fixed -> will stop failing
    #   draeger         the vendor answers 403. **That will not change.** The only thing the branch
    #                   alters is the label - ACCESS_BLOCKED instead of a climbing FAILED - so
    #                   `recovered` can never fire for it, and that is correct rather than a gap in
    #                   this check.
    recovered = [row for row in rows
                 if row["source_id"] in KNOWN_DEAD and not row["failed"]]

    # 第 280 轮：把「真实错误」接进来，才能分出「上游不可用」与「我们坏了」。
    reasons = last_failure_messages()
    kinds = {row["source_id"]: classify_failure(reasons.get(row["source_id"], ""))[0]
             for row in fresh}
    verdict = "fail" if fresh else "pass"
    return {
        "verdict": verdict,
        "rows": rows,
        "healthy": len(healthy),
        "known": known,
        "fresh_breakage": fresh,
        "recovered": recovered,
        "failure_reasons": reasons,
        "failure_kinds": kinds,
        "summary": (f"{len(healthy)} 个源在正常更新 · {len(known)} 个已知失效（K-23）"
                    + (f" · **{len(recovered)} 个豁免已过时**（"
                       + ", ".join(r["source_id"] for r in recovered)
                       + " 现在正常了，从 KNOWN_DEAD 删掉）" if recovered else "")
                    + (f" · **{len(fresh)} 个新坏掉**：{', '.join(r['source_id'] for r in fresh)}" if fresh else "")),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="source_freshness", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--state", default=os.environ.get("MEDRADAR_HEALTH_STATE", DEFAULT_STATE))
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    result = audit(args.state)
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2, default=str))
    else:
        if result["verdict"] == "unknown":
            print(f"  说不了：{result['reason']}")
            return 3
        print(f"  {result['summary']}")
        for row in result.get("known", []):
            print(f"    已知失效 {row['source_id']}（连续 {row['failures']} 次）· {KNOWN_DEAD[row['source_id']]}")
        # 第 280 轮：说清「该等」还是「该改」。旧文案只有「这个源今天之前是好的」，
        # 读者会去读采集器，而实测那两个源是上游 503 / 429。
        reasons = result.get("failure_reasons") or {}
        for row in result.get("fresh_breakage", []):
            kind, detail = classify_failure(reasons.get(row["source_id"], ""))
            action = {
                "upstream": "上游不可用，等它（不是我们的采集器）",
                "blocked": "对方拒绝我们（403/access policy），换通道或停用",
                "ours": "看起来在我们这边，要读采集器",
                "unknown": "没有记录失败原因——探针只记了次数",
            }[kind]
            print(f"    新坏掉 {row['source_id']}（连续 {row['failures']} 次）· {action}")
            if detail:
                print(f"      最近一次失败：{detail}")
    return 0 if result["verdict"] in ("pass",) else (1 if result["verdict"] == "fail" else 3)


if __name__ == "__main__":
    sys.exit(main())
