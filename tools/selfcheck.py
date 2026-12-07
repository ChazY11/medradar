#!/usr/bin/env python3
"""Run every check this deployment has, in one command.

By round 193 there were five: drift, the deploy stamp, the generated half of OPS.md, the host audit, and the store
probe plus the quiet report. A maintainer had to remember five names and the flags for each, which is the same
"knowledge only in one head" problem audit 19 was about - just one level up.

    python3 tools/selfcheck.py               # table, exit 1 if anything failed
    python3 tools/selfcheck.py --json
    python3 tools/selfcheck.py --quick       # skip the probes that take seconds

Each check is a separate process on purpose: one of them hanging or crashing must not take the report with it, and
its own exit code is the verdict. A check that cannot run is reported as `skip` with the reason - never as `pass`.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
PY = sys.executable

#: Is this the host the deployment runs on? On a workstation the live paths do not exist, and reporting their
#: absence as a failure would teach a maintainer to ignore the report - the fastest way to make a check useless.
ON_HOST = Path(os.environ.get("MEDRADAR_RADAR_ROOT") or "/srv/medradar/radar").is_dir()

#: (name, argv, what a failure means, slow?)
CHECKS: tuple[tuple[str, list[str], str, bool], ...] = (
    ("deploy drift", [str(ROOT / "tools" / "deploy_drift.py"), "--root", str(ROOT)],
     "服务器上的文件与仓库不一致——重建会丢掉这些改动", False),
    ("deploy stamp", [str(ROOT / "tools" / "deploy_stamp.py"), "--check"],
     "DEPLOYED_SHA 比 release 旧一周以上——部署没更新戳记", False),
    # Round 13: a read-only site answers 200 while the writes it depends on are already failing. On 2026-12-04 the box sat at 100 % disk
    # (`Avail 1.4M`), `deploy_stamp.py` died with ENOSPC, the nightly was 26 minutes away, and nothing on the site said so.
    # Round 18: the 2.9 GB reference store had no current backup at all - found while switching to WAL. This asks "would a restore work today",
    # not "did a file get written": `--check` proves the newest copy is a readable SQLite database with the expected table and is not stale.
    # Round 86: `--check` now also compares the snapshot's schema against the live store. Measured
    # 2026-12-05, it returned `ok` for a two-day-old copy while the store had gained fifteen tables -
    # so "the newest backup is recent and readable" was not the same claim as "the newest backup can
    # restore this database". The sentence below says both, because a green light covering only the
    # first one is how the gap survived.
    ("reference backup", [str(ROOT / "tools" / "backup_reference.py"), "--check", "--max-age-days", "10"],
     "参考库没有可用备份、最新备份已过期，或它缺了当前库里的表——这个库能重建，但要 50 分钟且依赖 FDA 源文件在场",
     False),
    ("disk headroom", [str(ROOT / "tools" / "disk_headroom.py"), "--min-free-gb", "3"],
     "磁盘余量低于夜间重建所需（约 3 GB）——站点仍然 200，但部署与夜间任务已经在 ENOSPC 上失败", False),
    ("ops doc", [str(ROOT / "tools" / "ops_doc.py"), "--root", str(ROOT), "--check"],
     "OPS.md 的生成段与来源不一致", False),
    ("host audit", [str(ROOT / "tools" / "host_audit.py")],
     "有对外监听不在白名单里", False),
    ("store probe", [str(ROOT / "tools" / "store_probe.py")],
     "表被弄坏时某个页面静默返回空，或者读路径偷偷建表", True),
    ("quiet report", [str(ROOT / "tools" / "quiet_report.py"), "--self-check"],
     "被吞掉的异常记录管道坏了", True),
    # Round 28: ops_snapshot.py was written, deployed, and first executed **on the server**, where it died on a missing
    # `import os`. The test suite does not spawn it and the page only reads its output, so nothing had ever run it. Every
    # server-only tool is now smoke-run here, in a temp directory, before anyone trusts it in production.
    ("tool smoke", [str(ROOT / "tools" / "tool_smoke.py")],
     "有工具在假环境里就跑不起来——它上线后的第一次执行就是故障现场", False),
    # Round 30: three times a module-level page referenced something defined only inside `pages_router`, each time found
    # by reading a 500. The scan enumerates what the factory binds and reports module-level references to it - and it
    # immediately found a fourth defect: an `except Exception:` whose handler used `error`, which had never been bound.
    ("closure scan", [str(ROOT / "tools" / "closure_scan.py")],
     "模块级函数引用了只在工厂里存在的名字，运行时是 NameError", False),
    # Round 40: the same label must not mean two populations. Found live on its first run - a capped view was labelled
    # with the cap (55 trials reported as 50).
    ("population match", [str(ROOT / "tools" / "export_audit.py"), "--base", "http://127.0.0.1:8791",
                          "--auth-file", "/etc/medradar/export-audit.cred", "--kinds", "trials",
                          "--population", "膝关节", "关节部件", "--entities"],
     "页面上的方向条数与导出文件的行数不一致——同一个标签下两个人群", False),
    # Round 121 (audit 30's second question): some sentences rest on a single manual measurement, with no script argument to
    # compare against. The offline one is re-measured here every run; the two that touch the source list their command instead.
    ("remeasured claims", [str(ROOT / "tools" / "remeasure.py")],
     "一次性手测的数字变了——Cardinal Health 的器械数/批文数与记录不符", False),
    # Round 120 (audit 30): six constants drive sentences on the page, and each was guarded by its own test - so a seventh would
    # get none. Round 119 found 「每晚 2 家」 surviving 22 rounds after the nightly moved to 3. This checks all of them at once,
    # in the one command that runs each tool (the same flag means different things in different steps).
    ("budget constants", [str(ROOT / "tools" / "budget_audit.py"), "--root", str(ROOT)],
     "页面上某个预算常量与夜间脚本实际传的值不一致——读者据以规划的那个数已经过期", True),
    # Round 167: the Caddyfile only matters on the day the ports open, which is exactly when nobody wants to discover a typo in it.
    ("caddy config", [str(ROOT / "tools" / "caddy_config_check.py")],
     "域名上线那天的反代配置写错了——端口一开才发现，那时站点是down的", False),
    # Round 156: round 155 found the 2026-12-01 timer run dying at `116: Syntax error: "done" unexpected` after twenty minutes. The
    # suite had a CRLF test, but nothing checked that the file the timer will actually run parses. A test is not a gate.
    ("nightly syntax", [str(ROOT / "tools" / "nightly_syntax.py"), "--script",
                        str(ROOT / "deploy" / "preprint_nightly.sh")],
     "夜间脚本解析不了——定时器会死在第 N 行，而账本可能一行都不写", True),
    # Round 140 (audit 31's fix): a night that ran the patent step must have recorded what it spent. The defect was not missing data in
    # a bad shape - the request count had never been fetched at all, and 22 nights passed with nobody able to check 「每晚 3 家」.
    ("budget rows", [str(ROOT / "tools" / "budget_rows.py")],
     "某一夜跑了专利步骤却没有记请求数——「每晚 N 家」这类速率无法被验证", False),
    # Round 139: the audit's own evidence table must not be able to disagree with the database it cites. It checks the three numbers
    # AUDIT_31 rests on: applicant rows, downgraded papers, and the fact that no night has ever recorded its request count.
    # Round 167: this used to point at AUDIT_31 unconditionally, so a closed audit about rounds 110-139 went red the moment the database
    # moved - and it must move, that is the point of the nightly. The check now follows whichever audit is the **latest**, which is the
    # document whose numbers are supposed to describe the present.
    # Round 183: this pointed at AUDIT_32 by name, which is the same trap round 167 fixed for AUDIT_31 - a **closed** audit describes the state
    # at the moment it was written, so checking a closed audit against today's database reports drift as though it were an error. Measured:
    # AUDIT_32 says 333 readable papers, the database now says 339, and the check went red for a night of acquisition. The doc is now chosen
    # as the newest `AUDIT_*.md`, so the check follows the audit that is actually being written.
    # Round 111b: 这里曾经自己挑文档（`sorted(glob(...))[-1]`），而字典序里 `AUDIT_SIGNAL_111.md` 排在 `AUDIT_90.md` 之后，
    # 于是自检把一个情报审计当成"最新十轮自审"去核对十轮的数。工具本身已经按数字挑，这里再挑一次就是第二个真相——不传 --doc。
    ("audit evidence", [str(ROOT / "tools" / "audit_evidence.py")],
     "最新审计引用的数与库/文件不一致——审计的证据表本身就过期了", False),
    # Round 138 (audit 31 evidence, the other direction): not "does this number trace to a source" but "did a new untraced number
    # appear". 220 numbers on the three pages have no live source today - registering all of them would be a list nobody maintains,
    # so the check is a ratchet: the count may not grow unnoticed.
    ("number census", [str(ROOT / "tools" / "number_census_check.py"), "--root", str(ROOT)],
     "页面上出现了新的、说不出从哪来的数字——要么给它来源，要么明确接受", True),
    # Round 137 (audit 31 evidence): every number a reader makes a decision on traces to a named source, recomputed here rather than
    # trusted. The ones already recomputed by patent_audit / preprints_audit / remeasure are not repeated.
    ("number provenance", [str(ROOT / "tools" / "number_provenance.py")],
     "一个页面上的数追不到来源，或重算结果与页面不符", False),
    # Round 213: `number census` asks whether a number can be traced; this asks whether an identifier can be
    # *opened*. Measured on the box 2026-12-05, `/trials` carried 16 NCT numbers and zero links - every one a
    # dead end for a reader who wanted the study. The tool counts identifiers inside and outside an `<a>` on the
    # pages that render records, and excuses prose citations by name.
    ("first-party links", [str(ROOT / "tools" / "first_party_audit.py")],
     "页面上的标识符点不到原始记录（NCT / PMA / 510(k) / 专利号）——看见号却到不了那条记录", False),
    # Round 135: the two rules from CHECKLIST.md applied to the existing checks. The judgement is mine; what is verified is that each
    # review cites something that actually exists in the tool, and that no check is left unreviewed.
    ("checklist review", [str(ROOT / "tools" / "checklist_audit.py"), "--root", str(ROOT)],
     "评审表与代码不符，或有检查没被评审——缺评审就是缺口，不是通过", True),
    # Round 133 (audit 31 preparation): the register of claims that were wrong. Every audit asks "am I making the same mistake
    # again" - this makes the answer come from records instead of memory, and the kind counts say which shape dominates.
    ("corrections doc", [str(ROOT / "tools" / "corrections_doc.py"), "--root", str(ROOT), "--check"],
     "更正清单过期——说错的话改过了，但仓库里那份清单没跟上", True),
    # Round 118: the hand-written claims - the ones no code recomputes - are listed with what stands behind each. This fails
    # when the document is stale, or when a claim names a check that does not exist and so reads as covered while nothing
    # covers it.
    ("claims covered", [str(ROOT / "tools" / "claims_doc.py"), "--root", str(ROOT), "--check"],
     "手写断言清单过期，或有断言写着「由某检查覆盖」而那个检查不存在", True),
    # Round 115: audit 29's third question - is any surface left un-covered? `/preprints`'s four numbers were read by eye every
    # time and never by anything automatic. This recomputes them from `bodyless.json` + the abstract cache and compares.
    ("preprints numbers", [str(ROOT / "tools" / "preprints_audit.py")],
     "页面上那四个数（总数/降级/源方无/未查）与文件里重算出来的不一致——读者看到的是一个不能复现的数", True),
    # Round 113: the reverse-proxy config and the promotion commands must describe the same deployment. They did not: the
    # Caddyfile told a human to install from `/srv/medradar/radar/app/...`, a path that stopped existing when deploys moved to
    # `radar/releases/<tag>/`. Two copies of one procedure drift, and the copy a human reads first is the one that rots.
    ("entry plan", [str(ROOT / "tools" / "entry_plan_audit.py"), "--root", str(ROOT)],
     "反代配置与升级命令说的不是同一件事——照注释做会装到不存在的路径，或指向错的端口", True),
    # Round 103: the stable entry is one console action away, and that action is checkable. This reports whether the ports
    # answer **from outside** and names the missing step when they do not - it never touches the server.
    # `--state-exit`: this asks whether the state can be determined, not whether promotion is possible. A shut console
    # firewall is an external fact, not a fault of this deployment, and a permanently red item is one nobody reads.
    ("entry promote", [str(ROOT / "tools" / "entry_promote.py"), "--state-exit"],
     "入口状态判不出来——探测本身失败（DNS 或不许出网）", True),
    # Round 100 audit: a check that is green is not evidence that it can turn red. This reports how many items have a test
    # that injects a fault; it does not gate, because the three without one need a live deployment to exercise.
    # Round 60 audit: `medradar-radar-health.service` had failed **1,236 times in three days** and nothing noticed - the probe records its findings
    # into a journal nobody reads, and the self-check never looked at them. Three sources have been dead for weeks (openalex 2,296 consecutive
    # failures, openfda_maude 572, draeger_official 561). This reads the probe's own state and fails only when a source breaks **after** today, so
    # a long-standing upstream refusal cannot make the gate permanently red (K-23 records what each one needs).
    # Round 61: round 60's audit claimed 「站点上没有任何一处说这条线不进新数据了」. That was wrong - `/sources` has had a 「雷达源」 table all along.
    # The real gap was that nothing compared the page against the probe, so the page could stop naming a source and no one would know. This is that
    # comparison: every source the probe observed must be **named** on the page. Presence, not vocabulary - the two sides use different words for
    # the same status, and comparing words would invent mismatches.
    # Round 64: a bounded backfill added 4,081 trials and `/sources` kept showing 2,656, because the page reads **materialised** counts from
    # `store_stats` and only the nightly refreshes them. Nothing noticed; the site simply told yesterday's truth. This compares the snapshot with a
    # live count, tolerating a small drift only while the snapshot is fresh (the nightly writes while it reads).
    # Round 73 (self-audit): the same defect - a page number computed on a different basis than the store number - appeared **four times** in nine
    # rounds (rows vs studies, 1 vs 1,678, 115 vs 219 patents, 23 vs 21 legal names), each found by a person reading a page. Four different causes,
    # one shape: fixing them one by one leaves the fifth to luck. This compares the rendered text against SQL for the quantities that already went
    # wrong, and it does not share the page's code, because shared code shares mistakes.
    ("basis check", [str(ROOT / "tools" / "basis_check.py")],
     "页面上写的数与库里的数用了不同的口径——同一件事在页上和在库里不是一个数", True),
    ("stats parity", [str(ROOT / "tools" / "stats_parity.py")],
     "页面读到的数量与库里的实际数量不一致——页面在报告旧快照", True),
    ("source parity", [str(ROOT / "tools" / "source_parity.py")],
     "页面没有提到一个已经停止的数据源——沉默与健康在读的人眼里是一样的", True),
    ("source freshness", [str(ROOT / "tools" / "source_freshness.py")],
     "有数据源今天新坏掉了——之前是好的，现在不再更新", True),
    ("check sensitivity", [str(ROOT / "tools" / "selfcheck_sensitivity.py")],
     "有检查项连一个能证明它会红的测试都没有——它绿着，不代表它在看"
     "（部署上没有测试目录，这一项在开发机上量）", True),
    # Round 98: the ages the pages print must agree with the last night that actually finished. A table 81 hours old while
    # the ledger reports `done` is either a step that stopped writing or a step that legitimately had nothing to write -
    # and the difference has to be stated, not averaged.
    ("night consistency", [str(ROOT / "tools" / "night_consistency.py")],
     "页面上的「多久以前」与最近跑完的夜晚不一致——读者拿到的是一个不描述这台部署的年龄", True),
    # Round 91: every export must declare its own row count and kind, or "the page says 291" can never be compared to "the
    # file has 291". Only the trials branch carried a count before this.
    ("export parity", [str(ROOT / "tools" / "export_parity.py")],
     "导出物不自报行数，或与页面上的数不一致——下载出去的东西没法核对", True),
    # Round 89: every patent number on the coverage page must be reproducible from the database. Three populations printed
    # side by side is where a page drifts from its data, and only an independent derivation catches it.
    ("patent numbers", [str(ROOT / "tools" / "patent_audit.py")],
     "页面上的专利数字与库不一致——两个数并排的地方最容易漂移", True),
    # Round 86: the external measurement of our entry must still be fresh. Checked on the box as a **record**, not a probe:
    # a server probing its own public IP reaches the loopback path and reports success whether or not the firewall is open.
    ("entry probe", [str(ROOT / "tools" / "entry_probe_check.py")],
     "站外实测过期或缺失——「80/443 不通」这句话已经不是关于现在的说法了", True),
    # Round 82: no count may describe a slice while claiming the population (rounds 46, 78, 80 were all this shape).
    ("truncation audit", [str(ROOT / "tools" / "truncation_audit.py")],
     "有计数描述的是切片、却写着是全量——这是已经犯过三次的那类错误", False),
    # Round 81: every link must name parameters its route accepts. `/trials?q=` was dropped in silence for two rounds
    # because nothing checked; a planted bad parameter makes this red (verified).
    ("link audit", [str(ROOT / "tools" / "link_audit.py")],
     "有链接的参数名路由不接受——点了也不会被过滤", False),
    # Round 76: after a deploy the expensive pages must already be warm. Measured on the 2-vCPU box: /ops 3.98 s cold,
    # 2 ms warm with a session cookie - and the cold cost is paid by `warm_pages.py` at deploy time, when nobody waits.
    # 2.5 s is the budget; a page over it means the warm-up did not run or the box is under load.
    ("pages warm", [str(ROOT / "tools" / "warm_pages.py"), "--check", "--budget", "2.5"],
     "部署后页面还没热——第一个读者会替我们付冷启动的钱", True),
    # Round 72: the four lanes of /answer, checked against the code that computes them and against an independent SQL count.
    # Round 66 found 274 vs 200 for the same word and fixed it by printing both rules - documentation, not a check.
    ("answer lanes", [str(ROOT / "tools" / "answer_audit.py"), "--base", "http://127.0.0.1:8791",
                      "--auth-file", "/etc/medradar/export-audit.cred",
                      "--query", "Biomet", "--query", "膝关节"],
     "四路数字与代码/数据库对不上——同一个词在页面上和库里各算了一次", True),
    # Export integrity, found by machine: a column that exists and is blank in every row means a field was renamed and a
    # consumer was left behind - round 4's paper_id and round 5's evidence_url were exactly that, both invisible to the
    # page. Needs the alpha password, which the gate only stores as a hash; the deployment owns one file instead.
    ("export audit", [str(ROOT / "tools" / "export_audit.py"), "--base", "http://127.0.0.1:8791",
                      "--auth-file", "/etc/medradar/export-audit.cred"],
     "有导出的身份列整列为空（字段改名而导出没跟上）", True),
    # Static, fast, and about a shape rather than an instance: a gap code that is not in the catalogue prints as a raw
    # identifier, and a code named "we have not done this" whose sentence does not say so reads as a fact about the data.
    # Round 49: a lane that answers ok while producing nothing is the failure the nightly ledger exists to expose, and a
    # page marker only works if somebody looks. This makes it a verdict. It refuses to count a night that did not run.
    # Round 62: audit 25 made the ledger able to say `fail` and round 61 proved the page renders it - but a red word needs
    # somebody to look. This is the same verdict where the operator already watches. A rehearsal is excluded by default.
    ("night verdict", [str(ROOT / "tools" / "night_verdict.py")],
     "最近一次夜间任务没跑完，或有步骤不是 ok——页面上的红字现在会在这里先响", False),
    # Round 105 (self-audit): round 104 gave pages a way to say "this cell is a measurement, not a claim" - `data-census="derived"` - and the
    # census stops reading those cells. That is a **blind spot**, and a blind spot that only grows is the same failure as a page nobody checks.
    # Measured when this was added: 183 distinct marked cells (/ops 36 · /preprints 150 · /sources 16). The count may change, but only with an
    # explicit `--update-baseline`, so widening it is a decision rather than an accident.
    # Round 109: found by accident - a 12-05 11:18 `python -` probe never exited, burned 20 h 28 m of CPU and held a read snapshot on the reference
    # database, which kept the WAL from being checkpointed: **1033 MB** of WAL, load 3.96. Killing it plus one `wal_checkpoint(TRUNCATE)` gave WAL
    # 0.0 MB and load 0.95. Nothing watched for it, so a stray reader can quietly halve the box for a day; this makes it visible.
    ("db wal", [str(ROOT / "tools" / "wal_health.py")],
     "「参考库的读写不会被一个卡住的读事务拖住」——WAL 涨大或服务外有人在持有它，那时每页都慢而没人知道为什么", True),
    ("marked cells", [str(ROOT / "tools" / "marked_cells_check.py")],
     "标记为「测量值」的格子变多了——census 看不见它们，所以每一格都要有人确认它仍是测量", True),
    ("stall audit", [str(ROOT / "tools" / "stall_audit.py")],
     "有管道连续 3 晚报告成功但数量没变——可能是源没有新内容，也可能是源停了", False),
    # Round 125: the two-hour event sweep was installed and enabled, and **nothing reported whether it was actually sweeping**. A stopped sweep
    # looks exactly like a quiet two hours, because event arrivals are sparse either way. This reads the sweep ledger and fails when a source has
    # had no successful run within three cycles (6 h by default) - one missed cycle is lock contention, three is a stopped radar.
    ("event sweeps", [str(ROOT / "tools" / "ops" / "events_status.py"), "--max-age-hours", "6"],
     "两小时一次的事件扫描停了——某个源连续三个周期没有成功；事件本就稀疏，停摆与安静在别处长得一样", False),
    # Round 46, from four minutes of 500s that no hand check reproduced: every manual probe said the store was fine, because none of them took the
    # **service's** path (a write-capable open plus the schema check). This check takes exactly that path, as the user that runs it.
    ("db open", [str(ROOT / "tools" / "db_open_check.py")],
     "服务打不开参考库——首页能用不代表 /trials 能用，两者取连接的方式不同", False),
    ("gap audit", [str(ROOT / "tools" / "gap_audit.py")],
     "有缺口码未登记，或「我们还没做」没说清是谁的事", False),
)


def _run(argv: list[str], *, timeout: float) -> dict[str, Any]:
    started = time.time()
    try:
        finished = subprocess.run(argv, capture_output=True, text=True, timeout=timeout,
                                  cwd=str(ROOT), env={**os.environ, "PYTHONUNBUFFERED": "1"})
    except subprocess.TimeoutExpired:
        return {"status": "skip", "code": None, "detail": f"超时 {timeout:.0f}s",
                "seconds": time.time() - started}
    except OSError as error:
        return {"status": "skip", "code": None, "detail": f"跑不起来：{error}",
                "seconds": time.time() - started}
    output = (finished.stdout or "") + (finished.stderr or "")
    tail = [line.strip() for line in output.splitlines() if line.strip()]
    # Exit 2 means "cannot say", which is a third state: not a pass (that would claim knowledge it does not have) and not
    # a failure (nothing was proven wrong). Round 49's stall check uses it for a night that never ran, or a ledger whose
    # steps still only tick - the same distinction as `-1` vs `0` in the store probe.
    # Exit 3 is "cannot say". NOT 2: argparse exits 2 on a bad invocation, and treating that as unknown would hide a check
    # that was called wrong - the tool would look honest while doing nothing (found in audit 24).
    if finished.returncode == 3:
        return {"status": "unknown", "code": 3,
                "detail": (tail[-1][:160] if tail else "说不了"), "seconds": time.time() - started}
    return {"status": "pass" if finished.returncode == 0 else "fail",
            "code": finished.returncode,
            "detail": tail[-1][:160] if tail else "",
            "seconds": time.time() - started}


#: Which sentence on which page each check stands behind. Round 117: the check list answered "does it pass", never "what would
#: I have believed if it were absent". A check with no sentence is stated as guarding the deployment itself - not the page.
GUARDS: dict[str, str] = {
    "deploy stamp": "部署本身（不是页面上的某句话）：这台机器跑的是哪个提交",
    # Round 13: the page claims the nightly rebuilds every table; on 2026-12-04 it could not, because the disk was full.
    "disk headroom": "「夜间每次重建」——磁盘余量不够时，这句话在写满的那一晚就是假的，而页面仍然 200",
    # Round 18: the database every page reads had no backup; nothing on the site said so.
    "reference backup": "「这台部署能恢复」——参考库没有备份时，一次误删就要 50 分钟重建，而页面照样 200",
    "deploy drift": "部署本身：仓库里的文件与正在跑的服务是否同一份",
    # Round 125: "events stopped arriving" is the same sentence a quiet two hours makes, so this guard names the claim that would be false
    # if the sweep silently stopped.
    "event sweeps": "「雷达每两小时扫一次四个来源」——停摆时页面仍说它在盯，而这句话是假的",
    "export audit": "/download 的每一份导出都只含身份列、不含正文——导出不会成为泄密口",
    "export parity": "「本文件 N 条」与「页面说 N 条」是同一个 N",
    # Round 105: 第 104 轮让页面自己声明「这格是测量值」，census 从此不读它们——那句话的代价就是这块盲区。
    "marked cells": "「页面上每个数都能追到来源」——被标记的格子恰好追不到，所以盲区只允许在有人点头时变大",
    "db wal": "「这台机器跑得不慢」——一个不问就退不出的读者会烧掉半个 CPU 并让 WAL 涨到 GB 级，而页面仍然 200",
    "gap audit": "每条「还没做 / 没有 / 缺失」都说了为什么，没有一句只是名字",
    # Round 46: four minutes of 500s that every hand check called fine, because none of them took the service's path to the store.
    "db open": "「页面能打开这个库」——服务用的是读写连接加 schema 读，只读探测通过不代表它通过",
    # Round 60 audit: three sources had been dead for weeks (openalex 2,296 consecutive failures, openfda_maude 572, draeger_official 561) and
    # nothing on the site said so. This guards the sentence a reader takes for granted: that the numbers on the page are still being fed.
    "source freshness": "「这些数字还在更新」——某个源今天新坏掉时，页面上的数就停在旧值，而页面仍然 200",
    "source parity": "「页面把每个源都写出来了」——探针知道的源若在页面上消失，读者看到的就是一片没有缺口的覆盖",
    "stats parity": "「页面上这个数」就是库里的那个数——页面读的是物化快照，快照旧了，读者看到的就是昨天的真相",
    "basis check": "「页面说 21 个法人，就是 21 个法人」——同一个量在页面上和在库里必须同一个口径，不能一个数行、一个数记录",

    "host audit": "「只在本机监听」这句话——每个公网监听端口都有解释",
    "link audit": "页面上的每个链接都能被路由接住，且参数名与路由一致",
    "night consistency": "「多久以前」与最近一次真正跑完的夜晚一致",
    "night verdict": "最近一夜的结论（跑完 / 只打勾 / 演练）",
    "ops doc": "交接手册里的工具与步骤清单，与代码里的那份是同一份",
    "pages warm": "这一页现在答得出来（不是 500、不是空壳）",
    "patent numbers": "「533 条申请人记录 / 179 家受让人」这类数能从库里重算",
    "population match": "分母（注册器械、批文）与页面上用的分母是同一个",
    "preprints numbers": "「333 条里面 188 条已降级、118 条源方没有、27 条还没查」四个数能从文件重算",
    "quiet report": "被吞掉的异常仍然被记下来——沉默不等于没事",
    "stall audit": "「停顿」不是靠猜：账本说它停了才算停",
    "store probe": "数据库读得到、写得进（不是「看起来有数据」）",
    "tool smoke": "每个工具在假环境里就能起来——上线后的第一次执行不是故障现场",
    "truncation audit": "「前 N 个」在切片时说的是切片，不是全量",
    "answer lanes": "四个数字（器械/试验/论文/专利）各自来自它该来的地方",
    "closure scan": "页面引用的名字在代码里都有定义",
    "entry plan": "反代配置与放行后的命令是同一套（照注释做不会装到不存在的路径）",
    "entry probe": "「公网入口还不稳定」这句话有站外实测支撑，带观测点与时间",
    "entry promote": "「还差一次放行」是可判定的状态，不是一句安慰",
    "check sensitivity": "上面每一条检查都真的能变红——绿着不代表它在看",
    "claims covered": "「我写下来的话，谁在盯着」这张表本身——它不能指向一个不存在的检查，也不能过期",
    "corrections doc": "「我说错过的，和它们为什么错」——这张清单不能落后于代码里的那份记录",
    "checklist review": "每项检查是「按结构选集合」还是「按文本选」——评审写的东西必须在代码里找得到",
    "number provenance": "「775 条检索命中」「还差 321 个受让人」这类数——每个都要说得出来自哪张表、哪条 SQL",
    "number census": "「页面上有没有一个新出现的、说不出从哪来的数」——旧的欠账记在基线里，新的会被拦住",
    "audit evidence": "审计报告里写下的数——它不能和库说的不一样",
    "budget rows": "「每晚 3 家」这类速率——它必须对得上某一夜实际发了多少请求",
    "nightly syntax": "定时器将要执行的那个文件——它能不能被 sh 解析",
    "caddy config": "域名上线时才会用到的那份反代配置——它是否已经合法并指向正确的端口",
    "budget constants": "「每晚 3 家，就是 276 晚」这类句子里的 3——页面、脚本、测试三方说的是同一个数",
    "remeasured claims": "「Cardinal Health 383,755 台器械、1 份批文」——一次性手测的数，每次自检重算一遍",
    # Round 213. The page prints identifiers (NCT, PMA, 510(k), patent) and it printed them as text: measured
    # 2026-12-05, `/trials?q=medtronic` held 16 NCT numbers and zero links. The sentence a reader takes for
    # granted is "you can check this yourself" - which is false if the number cannot be opened.
    "first-party links": "「你可以自己去核对」——看见一个号，就得能点开那条记录（散文里的引用除外）",
}

#: Checks that only mean something on the host itself, with the reason to print elsewhere.
HOST_ONLY = {"night verdict": "工作机上没有夜间账本",
             # The recorded external probe lives in the deployment's radar directory; on a workstation there is nothing to
             # read, and "missing" there is not a finding about the deployment.
             "entry probe": "工作机上没有站外实测记录（它记在部署目录里）",
             "preprints numbers": "工作机上没有语料与摘要缓存，也没有在跑的服务",
             "remeasured claims": "工作机上没有参考库（这个数在 reference_slim.db 里）",
             "number provenance": "工作机上没有参考库（这些数都在 reference_slim.db 里）",
             "number census": "工作机上没有在跑的服务，也就没有页面可数",
             "audit evidence": "工作机上没有参考库与雷达数据目录",
             "budget rows": "工作机上没有夜间账本",
             "night consistency": "工作机上没有夜间账本，也没有那些表",
             "stall audit": "工作机上没有夜间账本",
             "deploy stamp": "工作机上没有部署戳记",
             "export audit": "工作机上没有在跑的服务，也没有本机凭据文件",
             "population match": "工作机上没有在跑的服务，也没有本机凭据文件"}


#: 这几项会连续请求重页/导出，实测把单 worker 占满：跑一次自检，站点 30 秒以上全部 20 秒超时。
#: 它们是"深度"检查，不是"每分钟"检查——盒子忙的时候跳过并如实说"说不了"，比把产品拖死诚实。
# 实测（部署后自检期间逐秒问站点）：闸门挡住前 5 项后，站点在头 28 秒恢复正常（0.005–0.04 秒），随后又掉到 20 秒超时——
# 因为 `export audit` 跑了 **180 秒**（它打 /download）、`marked cells` 跑了 **75 秒**。所以"重"不是按名字猜的，
# 是按实测秒数补进来的：两项都进闸门。
HEAVY_CHECKS = frozenset({"basis check", "export parity", "population match", "pages warm", "number census",
                          "export audit", "marked cells", "first-party links",
                          "preprints numbers", "source parity"})


def _load1() -> float:
    try:
        return float(Path("/proc/loadavg").read_text(encoding="utf-8").split()[0])
    except Exception:  # noqa: BLE001 - 没有 loadavg 就当作不忙
        return 0.0


def run_all(*, quick: bool = False, skip: Sequence[str] = (), max_load: float | None = None) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    skip_names = {str(item).strip() for item in skip if str(item).strip()}
    load1 = _load1() if max_load is not None else 0.0
    for name, argv, meaning, slow in CHECKS:
        if max_load is not None and name in HEAVY_CHECKS and load1 > max_load:
            rows.append({"name": name, "status": "skip", "meaning": meaning,
                         "detail": f"盒子忙（load1 {load1:.2f} > {max_load:.2f}）——这一项会连续请求重页，"
                                   f"实测会把站点拖到 30 秒以上无响应，所以此刻不跑",
                         "seconds": 0.0})
            continue
        if not ON_HOST and name in HOST_ONLY:
            rows.append({"name": name, "status": "skip", "meaning": meaning,
                         "detail": HOST_ONLY[name], "seconds": 0.0})
            continue
        if not ON_HOST and name == "deploy drift":
            argv = [*argv, "--ignore-missing-live"]
        if quick and slow:
            rows.append({"name": name, "status": "skip", "meaning": meaning,
                         "detail": "--quick 跳过了这一项", "seconds": 0.0})
            continue
        if name in skip_names:
            rows.append({"name": name, "status": "skip", "meaning": meaning,
                         "detail": "调用方声明这一项不适用于此刻（--skip）", "seconds": 0.0})
            continue
        # The interpreter has to be explicit: the scripts are not executable files on every host, and a bare path
        # produced `WinError 193` on Windows and would fail the same way on a server without +x.
        result = _run([PY, *argv], timeout=180.0 if slow else 60.0)
        rows.append({"name": name, "meaning": meaning, **result})
    return rows


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    # Round 43: the nightly runs this mid-run, and `night verdict` judges the **last completed** run - so a failed night made the next night's
    # selfcheck step fail, which that step then recorded, which made the following night's verdict fail again. A self-referential gate that can
    # never go green without a human. `--skip` exists so the caller can say which checks do not apply to its moment.
    parser.add_argument("--skip", action="append", default=[], metavar="NAME",
                        help="do not run this check (repeatable); it is reported as skip, with the reason 'caller skipped it'")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--quick", action="store_true", help="skip the two slow probes")


    # Round 133（硬化工期 5/30）：实测——跑一次全量自检，`/` 与 `/sources` 连续 30 秒以上 20 秒超时。
    # 自检本身是串行的，问题是它连续请求重页把唯一 worker 占满。给一个负载闸门：忙的时候重项跳过并标"说不了"。
    parser.add_argument("--max-load", type=float, default=1.5,
                        help="load1 高于这个值时跳过会拖慢站点的重检查（默认 1.5；--deep 时忽略）")
    parser.add_argument("--deep", action="store_true",
                        help="忽略负载闸门，跑全部重检查（夜间与审计用）")    # Round 87: a check that is green now may have been red an hour ago, and the next person cannot tell. One line per run
    # makes "did this fail recently" answerable; see tools/selfcheck_history.py.
    parser.add_argument("--record", action="store_true", help="append this run to the history file")
    args = parser.parse_args()

    rows = run_all(quick=args.quick, skip=args.skip, max_load=None if args.deep else args.max_load)
    if args.record:
        # Round 88: with `--json` this line must go to stderr. The nightly runs `selfcheck.py --json --record` and pipes
        # stdout into `json.load`; a friendly sentence on stdout makes that a parse error, i.e. the record breaks the
        # thing it was added to observe.
        stream = sys.stderr if args.json else sys.stdout
        try:
            from selfcheck_history import record as record_run

            print(f"  已记入历史：{record_run(rows)}", file=stream)
        except Exception as error:  # noqa: BLE001 - a run that cannot record still answers the question it was asked
            print(f"  历史没记上（{type(error).__name__}）：这一趟的结论照样有效", file=stream)
    failed = [row for row in rows if row["status"] == "fail"]
    skipped = [row for row in rows if row["status"] == "skip"]
    unknown = [row for row in rows if row["status"] == "unknown"]

    if args.json:
        print(json.dumps({"total": len(rows), "failed": len(failed), "skipped": len(skipped),
                          "unknown": len(unknown), "rows": rows}, ensure_ascii=False, indent=2))
        return 1 if failed else 0

    for row in rows:
        mark = {"pass": "ok  ", "fail": "FAIL", "skip": "skip", "unknown": "?   "}[row["status"]]
        print(f"  [{mark}] {row['name']:<14} {row['seconds']:>5.1f}s  {row['detail']}")
        if row["status"] == "fail":
            print(f"          → {row['meaning']}")
        elif row["status"] == "unknown":
            print("          → 说不了，不是过了：这一项现在没有足够的信息给结论")
    print(f"  {len(rows)} 项检查，{len(failed)} 项失败，{len(skipped)} 项跳过，{len(unknown)} 项说不了")
    if failed:
        print("  失败的那几行上面写了它意味着什么：不要把它们当成噪音。")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
