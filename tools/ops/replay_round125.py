#!/usr/bin/env python3
"""重放 round 125 的四处改动（它们被一次 `git reset --hard` 清掉了）。

教训直接写在这里：`git reset --hard` 用来"规范化行尾"会**连未提交的改动一起丢弃**。
行尾问题只该用 `git add --renormalize` 或对具体文件转换，不该整树 reset。
"""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def patch(path: str, anchor: str, addition: str, *, label: str) -> None:
    target = ROOT / path
    text = target.read_text(encoding="utf-8").replace("\r\n", "\n")
    if addition.strip() in text:
        print(f"  {label}: 已存在")
        return
    if anchor not in text:
        print(f"  {label}: 锚点缺失 —— 未改")
        return
    target.write_text(text.replace(anchor, anchor + addition, 1), encoding="utf-8")
    print(f"  {label}: 已写入")


# 1) selfcheck：检查项 + 守护句
patch(
    "tools/selfcheck.py",
    '''    ("stall audit", [str(ROOT / "tools" / "stall_audit.py")],
     "有管道连续 3 晚报告成功但数量没变——可能是源没有新内容，也可能是源停了", False),''',
    '''
    # Round 125: the two-hour event sweep was installed and enabled, and **nothing reported whether it was actually sweeping**. A stopped sweep
    # looks exactly like a quiet two hours, because event arrivals are sparse either way. This reads the sweep ledger and fails when a source has
    # had no successful run within three cycles (6 h by default) - one missed cycle is lock contention, three is a stopped radar.
    ("event sweeps", [str(ROOT / "tools" / "ops" / "events_status.py"), "--max-age-hours", "6"],
     "两小时一次的事件扫描停了——某个源连续三个周期没有成功；事件本就稀疏，停摆与安静在别处长得一样", False),''',
    label="selfcheck.CHECKS",
)

patch(
    "tools/selfcheck.py",
    '    "deploy drift": "部署本身：仓库里的文件与正在跑的服务是否同一份",',
    '''
    # Round 125: "events stopped arriving" is the same sentence a quiet two hours makes, so this guard names the claim that would be false
    # if the sweep silently stopped.
    "event sweeps": "「雷达每两小时扫一次四个来源」——停摆时页面仍说它在盯，而这句话是假的",''',
    label="selfcheck.GUARDS",
)

# 2) 评审表
patch(
    "medradar/radar/checklist_review.py",
    '    Review("deploy stamp", "结构", "有", "DEPLOYED_SHA", "读一个文件的一个字段"),',
    '''
    # Round 125: the two-hour sweep was installed and enabled, and nothing reported whether it swept. The judgement reads the ledger the sweep
    # itself writes - a structural read (one JSONL row per source per run), not a guess from "events stopped arriving", because a quiet two
    # hours and a stopped radar look identical from the outside.
    Review("event sweeps", "结构", "有", "events_scan.jsonl", "读账本里每源最后一次成功的时刻，超过三个周期即判停摆"),''',
    label="checklist_review.REVIEWS",
)

# 3) 扫描脚本：found/new/upd 解析
script = ROOT / "deploy" / "intel" / "scan_events.sh"
text = script.read_text(encoding="utf-8").replace("\r\n", "\n")
if "sum_of '新增'" not in text:
    text = text.replace(
        '''  stored=$(grep -oE '"?新增"?[: ]+[0-9]+' "$WORK/$label.log" | head -1 | grep -oE '[0-9]+$' || echo 0)
  updated=$(grep -oE '"?更新"?[: ]+[0-9]+' "$WORK/$label.log" | head -1 | grep -oE '[0-9]+$' || echo 0)
  note=$(grep -oE '命中[: ]+[0-9]+|去重(后)?[ ]*[0-9]+ 条|覆盖 [0-9]+/[0-9]+' "$WORK/$label.log" | head -2 | tr '\\n' ' ')''',
        '''  stored=$(sum_of '新增' "$WORK/$label.log")
  updated=$(sum_of '更新' "$WORK/$label.log")
  found=$(grep -oE '合计 [0-9]+ 命中' "$WORK/$label.log" | grep -oE '[0-9]+' | head -1 || echo 0)
  [ "${found:-0}" -gt 0 ] || found=$(grep -oE '去重后 ([0-9]+) 条' "$WORK/$label.log" | grep -oE '[0-9]+' | head -1 || echo 0)
  warn=$(grep -E '^[[:space:]]+!' "$WORK/$label.log" | head -1 | sed 's/^ *! *//' | cut -c1-60)
  note="found=${found:-0} new=${stored} upd=${updated}"
  [ -n "$warn" ] && note="$note · $warn"''',
        1,
    )
    if 'sum_of() {' not in text:
        text = text.replace(
            "record() {",
            '''# Sum every `<label> N` occurrence in a log. A run can report one per sub-source, and taking only the first under-counts.
sum_of() {
  grep -oE "$1[[:space:]]*[0-9]+" "$2" 2>/dev/null | grep -oE '[0-9]+$' | awk '{s+=$1} END {print s+0}'
}

record() {''',
            1,
        )
    if '"found": int(updated or 0)' not in text:
        text = text.replace(
            '''import json, sys
path, at, source, ok, stored, updated, note = sys.argv[1:8]
with open(path, "a", encoding="utf-8") as handle:
    handle.write(json.dumps({"at": at, "source": source, "ok": ok == "1",
                             "stored": int(stored or 0), "updated": int(updated or 0),
                             "note": note}, ensure_ascii=False) + "\\n")''',
            '''import json, sys
path, at, source, ok, found, stored, updated, note = sys.argv[1:9]
with open(path, "a", encoding="utf-8") as handle:
    handle.write(json.dumps({"at": at, "source": source, "ok": ok == "1",
                             "found": int(found or 0), "stored": int(stored or 0),
                             "updated": int(updated or 0), "note": note}, ensure_ascii=False) + "\\n")''',
            1,
        )
        text = text.replace(
            '  record "$label" "$([ "$status" -eq 0 ] && echo 1 || echo 0)" "$stored" "$updated" "$note"',
            '  record "$label" "$([ "$status" -eq 0 ] && echo 1 || echo 0)" "${found:-0}" "$stored" "$updated" "$note"',
            1,
        )
    script.write_text(text, encoding="utf-8")
    print("  scan_events.sh: 已写入 found/new/upd 解析")
else:
    print("  scan_events.sh: 已存在")

# 4) 测试
tests = ROOT / "tests" / "test_intelligence_events.py"
test_text = tests.read_text(encoding="utf-8").replace("\r\n", "\n")
if "test_the_sweep_status_notices_a_source_that_stopped" not in test_text:
    test_text += '''

def test_the_sweep_status_notices_a_source_that_stopped_and_tolerates_a_bom(tmp_path):
    """扫描停摆与"这两小时没有新事件"长得一样——所以必须由账本来区分。

    round 125：账本由 `Set-Content -Encoding utf8` 写过一次，BOM 让 `utf-8` 读取时**第一行 JSON 解析失败并被丢弃**，
    4 行只报 3 行，最新那个源凭空消失。这里锁住两件事：BOM 要能读，超过判据的源要被判为停摆（退出码 1）。
    """
    import json
    import subprocess
    import sys
    from datetime import datetime, timedelta, timezone
    from pathlib import Path as _P

    repo = _P(__file__).resolve().parents[1]
    ledger = tmp_path / "events_scan.jsonl"
    now = datetime.now(timezone.utc)
    rows = [
        {"at": (now - timedelta(minutes=5)).isoformat(), "source": "sec_edgar", "ok": True,
         "found": 2, "stored": 1, "updated": 0, "note": ""},
        {"at": (now - timedelta(hours=9)).isoformat(), "source": "hkex_news", "ok": True,
         "found": 0, "stored": 0, "updated": 0, "note": ""},
        {"at": (now - timedelta(hours=1)).isoformat(), "source": "news", "ok": True,
         "found": 0, "stored": 0, "updated": 0, "note": ""},
    ]
    ledger.write_text("\\n".join(json.dumps(r) for r in rows) + "\\n", encoding="utf-8-sig")

    proc = subprocess.run([sys.executable, str(repo / "tools" / "ops" / "events_status.py"),
                           "--ledger", str(ledger), "--max-age-hours", "6"],
                          capture_output=True, text=True, timeout=120, cwd=str(repo))
    assert "sec_edgar" in proc.stdout, "BOM 之后每一行都要能读出来\\n" + proc.stdout
    assert "hkex_news" in proc.stdout
    assert proc.returncode == 1, "hkex_news 九小时没有成功，必须判为停摆\\n" + proc.stdout

    fresh = subprocess.run([sys.executable, str(repo / "tools" / "ops" / "events_status.py"),
                            "--ledger", str(ledger), "--max-age-hours", "24"],
                           capture_output=True, text=True, timeout=120, cwd=str(repo))
    assert fresh.returncode == 0, "放宽到 24 小时后应当通过\\n" + fresh.stdout
'''
    tests.write_text(test_text, encoding="utf-8")
    print("  tests: 已写入")
else:
    print("  tests: 已存在")
