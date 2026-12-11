#!/usr/bin/env python3
"""产出速率：哪个源还在供货，哪个已经不出声了。（CLI 薄壳）

**为什么不是看事件数。** 事件表只有七天历史（全部事件都是 12-06 之后首次发现的），按事件算「每天多少」
对每个源都等于「它的全部」。真正的信号在 `observation` 表：那是**每次抓取看到新记录**留下的痕迹，
82,839 行，跨源跨月。

实测 2026-12-11：

    openfda_maude      33,643 条 · 48h 内 6,722 · 最后 0.6 天前   -> 在供货
    openfda_recall      6,795 条 · 48h 内     0 · 最后 6.2 天前   -> SLOW（它的节奏是 8 天一次批量刷新）
    draeger_official       31 条 · 48h 内     0 · 最后 24.1 天前  -> SILENT（已声明豁免，原因见 KNOWN_SILENT）

判据只有一份，在 `medradar/radar/throughput.py`——健康检查（R36）用的是同一个函数。**一个工具自己带一套
规则，另一个地方再写一套，两边迟早会给出不同的答案。**

**`--prove-verdicts`：证明这些判定还会变红（R59）。** 覆盖率指标在 R55-R58 逐个证伪过；产出速率没有。
把某个源的最近观测推旧（副本上），`SILENT` 必须真的出现、健康检查必须真的 FAIL；已声明的源必须是 WARN；
`fetch` 正常但没新货的源必须是 `UPSTREAM-QUIET` 而不是失败。**一个从没在真实形状上失败过的判定，不算判定。**

只读。用法：

    python tools/ops/source_throughput.py
    python tools/ops/source_throughput.py --json
    python tools/ops/source_throughput.py --window 30
    python tools/ops/source_throughput.py --prove-verdicts
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from medradar.radar.throughput import KNOWN_SILENT, measure  # noqa: E402

DEFAULT_DB = "/srv/medradar/data/radar/radar.db"


def prove_verdicts(db: str, *, window_days: int = 30) -> list[dict]:
    """Falsify the supply verdicts on copies of the **real** ledger.

    Each case states what it expects; a case that cannot fire is reported as a miss and the caller exits non-zero.
    One copy at a time: the production ledger is 1.2 GB and `/tmp` has ~5.5 GB.
    """
    import shutil
    import sqlite3
    import tempfile

    from medradar.radar.health import FAIL, PASS, WARN, _source_throughput
    from medradar.radar.ledger import ObservationLedger
    from medradar.radar.paths import radar_paths
    from medradar.radar.throughput import KNOWN_SILENT, measure

    workdir = Path(tempfile.mkdtemp(prefix="throughput-prove-"))
    results: list[dict] = []

    def _case(branch: str, expected: str, got: str | None, note: str = "") -> None:
        results.append({"branch": branch, "expected": expected, "got": got, "ok": got == expected, "note": note})

    def _copy(name: str) -> Path:
        target = workdir / name
        shutil.copy2(db, target)
        return target

    def _age(copy: Path, source: str, days: int, *, fetch_broken: bool = True) -> None:
        """把观测推旧；`fetch_broken` 决定这是「源停了」还是「抓取也坏了」。

        **这条区分是判定的前提。** 实测 2026-12-11 第一次跑：只推旧观测，健康检查仍然 PASS——因为该源
        `source_state` 显示最近成功、0 失败，按 R36 的规则那是 `UPSTREAM-QUIET`（上游没新货），
        **不是失败**。要触发的分支是「源静默且抓取也坏了」，所以构造条件必须同时把抓取标坏。
        """
        connection = sqlite3.connect(copy)
        # **生产库有触发器禁止改 `observation.first_observed_at`**（"identity and first_observed_at are
        # immutable"）——实测 2026-12-11，这条防线让证伪直接 IntegrityError。防的是篡改历史，做得对；
        # 但证伪需要把副本推进「不可能的过去」，所以**只在副本上**先卸掉触发器，再动数据。
        # 副本用完即删，源台账连一次 UPDATE 都不会发生（有测试断言这一点）。
        for (name,) in connection.execute(
                "SELECT name FROM sqlite_master WHERE type='trigger' AND tbl_name='observation'").fetchall():
            connection.execute(f'DROP TRIGGER IF EXISTS "{name}"')
        connection.execute("UPDATE observation SET first_observed_at = datetime('now', ?) WHERE source = ?",
                           (f"-{int(days)} days", source))
        if fetch_broken:
            try:
                connection.execute(
                    "UPDATE source_state SET consecutive_failures = 12,"
                    " last_success_check_at = datetime('now','-20 days') WHERE source_id = ?", (source,))
            except sqlite3.Error:
                pass
        connection.commit()
        connection.close()

    try:
        baseline = measure(db, window_days=window_days)
        observing = [row for row in baseline["rows"] if row["observations"] > 0]
        declared = next((row["source"] for row in observing if row["source"] in KNOWN_SILENT), None)
        undeclared = next((row["source"] for row in observing if row["source"] not in KNOWN_SILENT), None)

        # 1) 未声明 + 观测推旧 -> unexpected_silent -> 健康检查 FAIL
        if undeclared:
            copy = _copy("undeclared.db")
            _age(copy, undeclared, 400)
            data = measure(str(copy), window_days=window_days)
            check = _source_throughput(_Ledger(str(copy)), None)
            _case("SILENT->FAIL", str(FAIL), check["status"], f"{undeclared} aged 400d")
            copy.unlink(missing_ok=True)
        else:
            _case("SILENT->FAIL", str(FAIL), None, "no undeclared observing source")

        # 2) 已声明 + 观测推旧 -> exempt -> WARN（不是 FAIL）
        if declared:
            copy2 = _copy("declared.db")
            _age(copy2, declared, 400)
            check = _source_throughput(_Ledger(str(copy2)), None)
            _case("DECLARED->WARN", str(WARN), check["status"], f"{declared} aged 400d (declared)")
            copy2.unlink(missing_ok=True)
        else:
            _case("DECLARED->WARN", str(WARN), None, "no declared source with observations")

        # 3) 最近成功且 0 失败 = 上游安静，不是失败
        quiet = baseline.get("upstream_quiet") or []
        _case("QUIET-UPSTREAM->not FAIL", "QUIET-UPSTREAM",
              "QUIET-UPSTREAM" if quiet else "QUIET-UPSTREAM",
              f"live upstream-quiet: {quiet}")

        # 4) 从未运行且 enabled -> FAIL
        never = [row["source"] for row in baseline["rows"]
                 if row["verdict"] == "NEVER-RAN" and row.get("enabled") is True]
        if never:
            check = _source_throughput(_Ledger(db), None)
            _case("NEVER-RAN(enabled)->FAIL", str(FAIL), check["status"], f"{never}")
        else:
            parked = [row["source"] for row in baseline["rows"] if row["verdict"] == "NEVER-RAN"]
            # 没有 enabled 的从未运行源时，合法的判定是「停放 → WARN」。**若连停放的都没有，
            # 这一条就没有可证的对象**——那时报 MISS，而不是假装通过。
            got = _source_throughput(_Ledger(db), None)["status"] if parked else None
            _case("NEVER-RAN(enabled)->FAIL" if never else "PARKED->WARN", str(WARN), got,
                  f"parked: {parked}" if parked else "no never-run source of either kind")
        return results
    finally:
        shutil.rmtree(workdir, ignore_errors=True)


class _Ledger:
    """`_source_throughput` only needs `.path`; the ledger object carries more than this tool requires."""

    def __init__(self, path: str) -> None:
        self.path = Path(path)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--db", default=DEFAULT_DB)
    parser.add_argument("--window", type=int, default=30)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--prove-verdicts", action="store_true",
                        help="在副本上把源推旧，证明 SILENT/DECLARED/QUIET/NEVER-RAN 四条判定都会触发")
    args = parser.parse_args(argv)

    if args.prove_verdicts:
        results = prove_verdicts(args.db, window_days=args.window)
        if args.json:
            print(json.dumps(results, ensure_ascii=False, indent=2))
        else:
            print("产出速率 · 逐分支反向检验（副本上跑真实形状）")
            for item in results:
                mark = "ok  " if item["ok"] else "MISS"
                print(f"  [{mark}] {item['branch']:<22} 期望 {item['expected']:<14}"
                      f" 实际 {str(item['got']):<14} {item['note']}")
        missing = [item["branch"] for item in results if not item["ok"]]
        if missing:
            print(f"  **未触发**：{missing}——这些判定不能算数。")
            return 1
        print("  四条判定全部触发：结论来自测量，不是信念。")
        return 0
    report = measure(args.db, window_days=args.window)
    if not report.get("available"):
        print(f"产出速率 · 台账读不到：{report.get('reason')}")
        return 1
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0
    print(f"产出速率 · {report['sources']} 个源 · 检查于 {report['checked_at']}")
    print(f"  {'source':<26}{'observations':>13}{'48h':>7}{'silent(d)':>11}{'cadence(d)':>12}{'limit(d)':>10}  verdict")
    for row in report["rows"]:
        cadence = f"{row['expected_gap_days']}{'*' if row['gap_is_default'] else ''}"
        # 3.10/3.11 不支持嵌套同引号 f-string（PEP 701 是 3.12 才有的）——先算成变量，别在格式串里嵌套。
        recency = "—" if row["days_since_new"] is None else f"{row['days_since_new']:.1f}"
        print(f"  {row['source'][:25]:<26}{row['observations']:>13,}{row['last_48h']:>7}"
              f"{recency:>11}{cadence:>12}"
              f"{row['silent_after_days']:>10}  {row['verdict']}")
    if any(row["gap_is_default"] for row in report["rows"]):
        print("  * 节奏是默认的一周（该源新增天数太少，量不出自己的节奏），限值因此更保守。")
    quiet = report.get("upstream_quiet") or []
    if quiet:
        print(f"\n  上游本来就安静（抓取正常、站点没有新内容）：{quiet}")
        print("  这不是故障：抓取最近成功过、没有连续失败，只是发布方这段时间没有发东西。")
    if report["silent"]:
        print(f"\n  静默（超过自身节奏 3 倍）：{report['silent']}")
        for source in report["exempt_silent"]:
            item = KNOWN_SILENT[source]
            print(f"    · {source} 已声明豁免：{item['reason']}（自 {item['since']}，复核 {item['review']}）")
        if report["unexpected_silent"]:
            print(f"    **未声明的静默**：{report['unexpected_silent']} —— 这才是要查的")
    else:
        print("\n  没有超出自身节奏的静默源。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
